# Phishing simulation

## 1. What is phishing simulation?

**Phishing simulation** is a controlled testing activity in which an organization creates simulated scenarios resembling certain indicators of phishing emails, messages, or web pages to evaluate participants' ability to recognize, report, and handle them. The objective is to help employees recognize risks, practice safe responses, and improve the human protection program within the information security system.

A simulation program may send simulated messages to an approved group, observe behaviors at the minimum level required—such as opening the message, clicking the simulated link, or using the phishing report button—and then provide appropriate guidance. Simulations must use controlled infrastructure and content, deploy no malware, collect no real passwords, and never lead participants into transactions with real-world consequences.

For example, employees receive a simulated email announcing an internal document that needs review. The link leads to an organization-controlled training page explaining the indicators to notice and how to report. The system records click events as necessary to evaluate trends, without requesting or storing real passwords. Participants immediately receive guidance on checking the sender, link address, and unusual nature of the request.

In the **SECURITY_GOVERNANCE_RISK** module, phishing simulation is a measure supporting security culture and human risk management. Results must be connected to awareness, reporting processes, email controls, incident response, and training improvements; a single click rate should never be used alone to conclude that an individual or the entire organization carries high risk.

## 2. Objectives of a simulation program

Phishing simulations can support the following objectives:

- Assessing the ability to recognize phishing indicators in a work context.
- Checking whether employees know how to report suspicious emails or messages.
- Evaluating the susceptibility of specific groups, processes, or communication channels.
- Testing processes for receiving, triaging, and handling phishing reports.
- Identifying training needs by role and scenario.
- Measuring behavioral change across consistently designed simulation rounds.
- Testing coordination among employees, the service desk, SOC, and response teams.
- Providing aggregated data to improve policies, tools, and processes.

The primary goal is improving defensive capability and early reporting. Simulations are not a contest to catch people "falling into traps," not the sole tool for evaluating individual performance, and not a substitute for technical controls such as multi-factor authentication, email filtering, browser protection, or identity management.

## 3. Distinguishing phishing simulation from real phishing

| Characteristic | Phishing simulation | Real phishing |
|---|---|---|
| Purpose | Training, process testing, and control improvement | Deceiving recipients to steal information, funds, access, or data |
| Approval | Has defined scope, owner, timeframe, and approver | Lacks valid authorization from the organization or recipient |
| Infrastructure | Controlled domains, landing pages, and measurement systems | Infrastructure controlled or compromised by attackers |
| Data | Collects minimum simulation events | May attempt to harvest credentials or sensitive data |
| Impact | Bounded, with stop plans and support | Can cause financial, data, and operational damage |
| Outcome | Includes explanation and learning guidance | May lead to continued exploitation or data reuse |

Participants do not necessarily know the exact timing of a campaign, but the organization needs appropriate governance and communication mechanisms so the activity is conducted lawfully, proportionately, and without harm. Approved simulations must be distinguishable from real phishing emails so employees do not lose trust in internal communication channels.

## 4. Principles of responsible design

A simulation program must follow these principles:

1. **Clear learning objective:** each campaign must test one or more specific behaviors.
2. **Approved scope:** define groups, channels, timing, vendors, and responsible owners.
3. **Minimal impact:** avoid disrupting work, causing panic, or creating real consequences.
4. **No secret collection:** never request or store real passwords, OTP codes, tokens, keys, or sensitive data.
5. **No harmful payloads:** never use malware, exploits, malicious macros, or executable files.
6. **Privacy protection:** minimize data collection, restrict access, and enforce retention limits.
7. **No shaming participants:** never publish lists of clickers or use results to name and shame.
8. **Support channels available:** participants can report errors, request explanations, or seek support post-simulation.
9. **Stop capability:** maintain a kill switch, contact points, and procedures when campaigns cause unintended effects.
10. **Measuring to improve:** use results to refine content, training, and technical controls.

Simulations must not impersonate government agencies, law enforcement, healthcare organizations, or specific individuals in ways that cause panic or real harm. Sensitive topics such as job loss, illness, funerals, family crises, or personal emergencies must be avoided. Do not use discriminatory, threatening content or exploit private circumstances.

## 5. Defining target behaviors and participant groups

Before choosing a scenario, define the behaviors to observe. Examples:

- Recognizing sender domains that do not match the organization.
- Inspecting link destinations before opening.
- Refusing to submit credentials through links in emails.
- Verifying payment or account change requests via an independent channel.
- Reporting suspicious messages using the official button or process.
- Avoiding forwarding suspicious emails in ways that further expose content.
- Contacting the service desk or SOC after clicking a link or submitting details.

Participant groups can be segmented by role and exposure level:

| Group | Risk context | Learning focus |
|---|---|---|
| Office staff | Emails, shared documents, meeting invites, and internal notices | Verifying senders, links, and attachments |
| Finance/accounting | Invoices, payments, payee account changes | Verifying via independent channels and following approval workflows |
| Human resources | Employee records, recruitment, payroll | Protecting personal data and verifying access requests |
| System administrators | Technical alerts, access requests, and vendor notices | Checking sources, limiting privileges, and reporting anomalies |
| Leadership/managers | Meeting schedules, reports, approval requests | Verifying authorized requests and countering impersonation |
| Customer support teams | Support tickets, complaints, and customer documents | Verifying identity, protecting data, and reporting phishing signs |

Do not assume a group is high-risk solely based on job title. Combine actual duties, access permissions, data types, and risk assessment results. If a group is too small, report data must be aggregated to prevent identifying individuals outside stated purposes.

## 6. Program governance and approvals

A campaign requires an owner, objective, scope, scenario, measurement method, schedule, and response plan. Before sending a simulation, obtain approval at minimum for:

- Learning objectives and behaviors evaluated.
- Participating groups and excluded groups.
- Simulation channel, content, domain, and landing page.
- Vendor or platform used.
- Data collected, purpose, access permissions, and retention period.
- Post-simulation notification, support, and training methods.
- Campaign stop criteria and who holds authority to stop it.
- Plan if the email is treated as a real incident.
- Result reporting method and report recipients.

### 6.1. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Executive sponsor | Sponsors the program, approves objectives and resources |
| Security awareness/program owner | Designs campaigns, manages schedules, content, and results |
| CISO/security governance | Ensures alignment with policy, risk appetite, and oversight mechanisms |
| SOC/incident response | Receives reports, distinguishes simulations from real phishing, handles incidents |
| HR/People team | Advises on personnel impact, communications, and fairness principles |
| Legal/Privacy/Compliance | Reviews data processing basis, notices, contracts, and usage limits |
| IT/email administrator | Configures platform, ensures safe delivery, and handles necessary allowlisting |
| Business owner/manager | Confirms groups, work context, and training needs |
| Vendor manager | Manages simulation vendors and their evidence |
| Internal audit/assurance | Conducts independent assessments when within assigned scope |

One person may hold multiple roles in smaller organizations, but authorities for approval, operation, data access, and result evaluation must be clearly defined. Campaign operators must not unilaterally expand scope or alter objectives after approval.

### 6.2. Reference RACI

| Activity | Program owner | Security/SOC | HR/Legal/Privacy | Business owner | Executive sponsor |
|---|---|---|---|---|---|
| Define objectives | R | C | C | C | A |
| Approve scope | R | C | C | C | A |
| Design scenario | R | C | C | C | I |
| Review privacy | C | C | A/R | I | I |
| Operate campaign | A/R | C | I | I | I |
| Receive reports | I | A/R | I | I | I |
| Analyze results | A/R | C | C | C | I |
| Approve improvements | R | C | C | C | A |

R = Responsible; A = Accountable; C = Consulted; I = Informed. Organizations must tailor the matrix to their actual structure.

## 7. Selecting channels and scenario types

Simulations can focus on one or more channels, but they must start from risks and target behaviors.

### 7.1. Email simulation

Email is commonly used to test recognition of senders, domains, links, attachments, and unusual requests. Scenarios should use safe synthetic content, link to organization-controlled landing pages, and never ask users to sign in with real credentials.

### 7.2. SMS or messaging simulation

Messaging simulations help assess request verification, shortened links, and sender identity. Clearly define participating groups, personal versus corporate devices, rules protecting phone numbers, and ways to avoid unexpected charges or messages.

### 7.3. QR-code simulation

QR codes can be used in simulated documents or notices to test whether users check the source before scanning. Landing pages must be controlled, avoid excessive device data collection, and not redirect to unapproved external websites.

### 7.4. Voice or social engineering exercise

Phone or direct interaction simulations can have stronger impact than emails. Conduct them only with separate approval, clear scope, non-threatening/non-pressuring scripts, and an immediate stop mechanism. Never impersonate authorities, relatives, or personal emergencies.

Not all channels need to be deployed at once. Start with the channel matching priority risks, then expand once processes, support capacity, and data protections are ready.

## 8. Designing safe simulation scenarios

Good scenarios reflect common indicators without creating real-world consequences. They can be structured as follows:

1. **Learning objective:** behavior to assess.
2. **Scenario context:** relevant and non-sensitive work context.
3. **Observable cues:** signs participants can spot.
4. **Simulation action:** safe action recorded, such as clicking a simulated link or reporting the email.
5. **Learning response:** immediate explanation after the action.
6. **Measurement:** metrics to collect.
7. **Safeguards:** excluded groups, stop timing, data limits, and support.

### 8.1. Cues to include in learning content

- Mismatched sender domain or address.
- Urgent action request without a verifiable reason.
- Link destination differing from display text.
- Requests for passwords, OTPs, or payment information.
- Files or documents outside expected workflows.
- Requests to change payee bank accounts or vendor details.
- Greetings, signatures, or phrasing inconsistent with context.
- Messages asking to bypass normal approval processes.

### 8.2. Content to avoid

- Threats of job loss, pay cuts, disciplinary action, or negative performance impact.
- Spoofed notices of illness, accidents, funerals, or family crises.
- Exploiting health, religion, politics, personal finances, or private circumstances.
- Impersonating government agencies, law enforcement, or healthcare institutions.
- Requesting real passwords, OTPs, recovery codes, or customer data.
- Downloading files containing macros, scripts, exploits, or malware.
- Initiating transactions, changing payment accounts, or sending data externally.
- Pressuring participants to bypass real-world security procedures.

### 8.3. Example of a neutral scenario

A simulated message notifies recipients that a new process guide document has been shared. The content contains several cues for recipients to inspect: the sender address does not belong to the internal domain and the displayed link differs from its destination. If users choose to report, the system logs the reporting behavior. If users click, the simulated landing page explains the cues and instructs how to verify before opening links.

This example tests the ability to verify work communications without requiring participants to enter credentials or download files.

## 9. Designing landing pages and learning feedback

The landing page after a simulated action is a critical training moment. Content should:

- Inform users that this was an organization-approved simulation.
- Respectfully explain the learning objective.
- Point out observable cues in the message.
- Guide safe actions for next time.
- Explain how to report suspicious emails or messages.
- Provide support contacts if the participant took an action causing concern.
- Avoid displaying sensitive data or comparing individuals with peers.

Feedback should appear promptly, concisely, and with examples. Avoid phrasing such as "you failed" or "you are the weak link." It can be phrased as: "This was a phishing simulation. Before opening links, check the sender, domain, and destination; if unsure, use the Report Phishing button."

When participants report correctly, recognize the positive behavior. A thank-you or acknowledgment that the report was received can be sent; avoid revealing whether a campaign is running in other groups.

## 10. Campaign deployment process

### Step 1. Define objectives and risk basis

Choose behaviors to improve based on risk assessments, incidents, real phishing reports, prior training results, and environmental changes. Avoid running campaigns solely because it is on the schedule without defining an objective.

### Step 2. Define groups and scope

Record participating groups, size, units, channels, timing, and excluded groups. Identify influencing factors such as new hires, leave, shifts, shared devices, or teams handling special situations.

### Step 3. Review privacy and personnel impact

Define data collected, processing basis, access holders, retention periods, reporting methods, and usage boundaries. Consult HR, Legal, Privacy, or appropriate representatives per internal regulations.

### Step 4. Design scenario and safeguards

Select a neutral context, learning cues, simulated actions, and feedback. Confirm there are no harmful payloads, no secret collection, and no real transactions.

### Step 5. Approve and conduct technical checks

Approve content, scope, schedule, domain, landing page, platform, and stop plan. Test internally to verify links, rendering, logging, reporting, and error handling.

### Step 6. Notify operational teams on a need-to-know basis

SOC, service desk, IT, and incident managers need to know how to distinguish simulated activity from real phishing within permitted bounds. Do not share recipient lists or scenario details more broadly than needed.

### Step 7. Execute the campaign

Send per approved schedule; monitor delivery status, landing pages, reports, and feedback. Stop if unintended effects, widespread confusion, or signs of impact on live systems occur.

### Step 8. Provide feedback and training

Display the learning landing page, deliver appropriate guidance, and provide supplemental training as needed. Ensure participants know how to report real emails.

### Step 9. Analyze results

Evaluate metrics by group and objective, accounting for measurement limitations, confounding factors, and representativeness. Do not draw conclusions from a single metric.

### Step 10. Improve and report

Document lessons, update training programs, reporting workflows, email configurations, and future testing plans. Report aggregated results to the appropriate audience.

~~~mermaid
flowchart TD
    A[Select objective from risk] --> B[Define groups and scope]
    B --> C[Review privacy and impact]
    C --> D[Design scenario and safeguards]
    D --> E[Approve and run technical checks]
    E --> F[Notify operational teams on need-to-know]
    F --> G[Deploy and monitor]
    G --> H[Feedback and training]
    H --> I[Analyze results]
    I --> J[Improve and report]
~~~

## 11. Protecting privacy and participant data

Simulation results may relate to employees and their behaviors. The organization must define purpose, processing basis, data scope, and access permissions prior to deployment.

### 11.1. Data minimization principle

Collect only what is needed for the objective, for example:

- Campaign ID and participant group.
- Send timestamps and delivery status as needed.
- Reporting or simulated interaction events.
- Role or unit group at an aggregated level.
- Training completion status.

Do not collect passwords, OTPs, tokens, personal mailbox contents, customer data, or unrelated content. If the platform can log IPs, device details, or granular identifiers, evaluate necessity, notice, access restrictions, and retention limits.

### 11.2. Access control

Individually identifiable results should only be viewed by roles with a valid business need, such as program managers or authorized training support teams. Executive reports should generally use aggregated data over sufficiently large groups to prevent identifying individuals.

### 11.3. Retention and destruction

Define retention periods for campaign data, training records, and approval evidence. When the purpose or retention limit expires, delete or anonymize per policy. If retained for trend comparison, prefer aggregated data or pseudonymized identifiers.

### 11.4. Fairness and support

Do not use a single link click as the sole basis for discipline or performance evaluation. Consider role, context, accessibility, timing, content quality, and technical factors. Participants must have a channel to ask questions, report incidents, or request data review.

## 12. Distinguishing automated interactions from user behavior

Email security gateways, secure portals, preview bots, and link scanners may automatically open or inspect URLs. Therefore, open or click counts do not always reflect human behavior.

When designing measurement:

- Determine whether the platform detects bots or link scanners.
- Use metrics capable of separating automated interactions from users when technically grounded.
- Do not treat email open pixels as the sole reliable metric.
- Check unusual events, timestamps, and interaction sequences.
- Document measurement limitations in reports.
- Do not attempt to bypass device or platform protections merely to improve statistical accuracy.

If reliable separation is impossible, reports should label figures as recorded interactions rather than claiming all reflect human behavior.

## 13. Effectiveness metrics

A strong program evaluates multiple behaviors and outcomes. Metrics may include:

| Metric | Interpretation | Limitations to note |
|---|---|---|
| Delivery rate | Percentage of messages logged as delivered | Does not prove users received or saw them |
| Report rate | Percentage of participants reporting the simulated message | Requires defining denominator and handling duplicate reports |
| Click rate | Percentage with logged click events | May be inflated by link scanners or preview bots |
| Interaction rate | Percentage performing defined simulated actions | Must clearly describe the action and measurement method |
| Time to report | Time from sending to first valid report or individual report | Depends on user work hours and sending cadence |
| Training completion | Post-simulation learning completion rate | Completion does not equate to behavioral change |
| Repeat interaction | Rate of repeating behavior across comparable rounds | Requires consistent definitions and accounting for scenario differences |
| Correct reporting quality | Extent to which reports include sufficient info via the right channel | Avoid encouraging sensitive data inclusion in reports |
| Incident handling time | Time for SOC/service desk to receive and triage reports | Must separate simulations from real phishing |

### 13.1. Do not use click rate as the sole metric

Click rate is easy to understand but does not fully reflect defensive capability. Someone may click, then recognize the cues and report immediately; someone else may not click yet also not know how to report. Report rate and time to report can demonstrate more positive defensive behaviors.

Do not set a "zero click rate" target if doing so makes employees afraid to report or hide mistakes. An environment with many reliable reports can reflect a healthier security culture, even when campaigns still record some interactions.

### 13.2. Defining the denominator

When reporting percentages, state clearly whether the denominator is successfully delivered messages, eligible participants, or users with an actual opportunity to interact. Handle accounts on leave, bounced emails, duplicate users, excluded groups, and automated events.

Example:

\[
\text{Report rate} =
\frac{\text{Number of participants submitting a valid report}}
{\text{Number of eligible participants}}
\times 100\%
\]

The organization must define "valid report" and "eligible" consistently across campaigns.

## 14. Analyzing results and comparing over time

Do not directly compare two campaigns if scenarios, participant groups, timing, channels, or measurement methods differ substantially. When comparing, examine:

- Are the participant groups comparable?
- Do scenarios have comparable difficulty and cues?
- Did delivery methods, timing, or the environment change?
- Did the platform change bot or link-scanner detection?
- Had participants received prior training?
- Were there changes in reporting workflows or email tools?
- Did rates change substantively or due to differing denominators?

### 14.1. Group analysis

Results can be aggregated by unit, role, or exposure level if groups are large enough and analysis is approved. The goal is identifying where extra support is needed, not labeling individuals or creating punitive leaderboards.

### 14.2. Combining quantitative and qualitative data

Numbers should be paired with:

- Participant feedback on instruction clarity.
- Frequently asked questions after the simulation.
- Reasons employees do not report or do not know the reporting channel.
- Time taken by SOC/service desk to process reports.
- Real phishing incidents and related lessons.
- Effectiveness reviews of email security and payment verification workflows.

This analysis helps determine whether issues lie in awareness, process design, tools, or workload pressure.

## 15. Post-simulation training

Training should tie to concrete, immediately applicable behaviors:

1. Check sender name and domain.
2. Hover or preview link addresses safely.
3. Do not enter passwords or OTPs via links in unverified messages.
4. Verify payment or account change requests via known independent channels.
5. Use the Report Phishing button or official reporting process.
6. If clicked or details submitted, report immediately and follow SOC/IT instructions.
7. Do not casually delete or forward messages that may serve as evidence.

### 15.1. Needs-based training

Finance teams may need lessons on verifying payee account changes; system administrators need content on access requests and tokens; customer support needs to recognize customer or vendor impersonation. Content must fit the role without assuming every employee faces the same scenarios.

### 15.2. Spaced learning

A single campaign rarely creates lasting change. Combine microlearning, short guides, reporting drills, reminder messages, and onboarding content. Frequency should be reasonable to avoid fatigue or eroding trust in internal emails.

## 16. When participants report real phishing

A simulation program must not undermine real incident reporting workflows. When employees submit reports, SOC or service desk should:

- Acknowledge via official channels and issue a reference ticket if appropriate.
- Verify whether the message is a simulation or genuinely suspicious.
- Never ask employees to forward credentials or sensitive data.
- If it is real phishing, trigger the incident response process.
- If it is a simulation, recognize positive reporting behavior and respond appropriately.
- If undetermined, handle cautiously as a report requiring verification.

Do not publish lists of reporters or state that a message is "definitely a simulation" before verification. While status is unclear, prioritize protective handling.

## 17. Handling unintended campaign incidents

Campaigns can cause unintended impacts, for example:

- An employee forwards the simulation to customers or partners.
- A user reports the campaign as a real incident and SOC opens an incident.
- The landing page malfunctions or redirects incorrectly.
- Messages reach excluded groups.
- Participant data is accessed out of scope.
- Simulation domains are blocked or misunderstood by a third party.
- Content causes distress or disrupts business operations.

Plans must define:

1. Reporting contact and who holds authority to stop.
2. Kill switch activation conditions.
3. How to halt sending and disable landing pages if needed.
4. Notification channels for SOC, IT, HR, Legal/Privacy, and business owners.
5. How to handle collected data and preserve required evidence.
6. How to explain to affected participants.
7. Post-mortem review and decision on whether to resume the campaign.

If there are signs of data exposure or system compromise, trigger the real incident response process; do not treat it merely as a simulation error.

## 18. Managing simulation vendors

If using an external platform or vendor, evaluate:

- What data is sent to the vendor.
- Data storage and processing locations.
- Subprocessors and support access permissions.
- Administrative authentication and access control mechanisms.
- Encryption, logging, retention, and data deletion.
- Incident notification and handling procedures.
- Data export, auditability, and service termination capabilities.
- Domains, email infrastructure, and delivery configurations used.
- Ability to configure limits, excluded groups, and campaign stops.

Do not grant mailbox read permissions or collect data beyond simulation goals. Contracts must specify processing purpose, security, audit rights, incident notification, retention limits, and data deletion.

## 19. Practical example: internal document email simulation campaign

### 19.1. Context and objectives

An enterprise aims to improve recognition of emails sharing documents from unknown sources and increase reporting via the Report Phishing button. The campaign is approved for a group of office staff; excluding service accounts, shared mailboxes, employees on extended leave, and teams engaged in another incident exercise.

### 19.2. Safe scenario

The simulated message has neutral content regarding a work guidance document. Learning cues include a sender address outside the internal domain and a link destination differing from its display text. The link leads to an organization-controlled landing page that requires no login and downloads no files.

### 19.3. Recorded behaviors

- Reporting the message via official channels.
- Clicking the simulated link.
- Completing post-simulation guidance content.
- Time to report as needed to evaluate the workflow.

No passwords, OTPs, or mailbox contents are collected. Personal data has restricted access, and leadership reporting is aggregated by group.

### 19.4. Illustrative results

Suppose 400 participants are eligible; 380 messages are logged as delivered; 76 participants submit valid reports; 38 participants have click events identified as human interaction after filtering bots per platform capability; 35 complete guidance immediately after the simulation.

| Metric | Illustrative result | Interpretation |
|---|---:|---|
| Delivery rate | 380/400 = 95% | 20 undelivered cases should be excluded from appropriate denominators |
| Report rate | 76/380 = 20% | A portion of recipients used the reporting channel |
| Click rate | 38/380 = 10% | Account for automated interaction detection limits |
| Training completion | 35/38 = 92.1% | Most interacting users completed guidance |

These numbers only illustrate calculations and are not universal benchmark thresholds. The organization must also examine duplicate reports, timing, groups, report quality, and user feedback.

### 19.5. Improvement actions

- Clarify how to use the Report Phishing button on desktop and mobile devices.
- Add domain and link verification guidance into onboarding.
- Review failed deliveries to check mail configurations.
- Improve SOC triage and report intake turnaround times.
- Run the next round with a different objective, keeping measurement consistent enough to track trends.

Results must not be used to publish names of clickers or label a unit as "weak." If a group has a low reporting rate, investigate root causes across awareness, tools, and workflows before deciding on supplemental training.

## 20. Phishing simulation plan template

The YAML below illustrates a campaign management record. IDs, dates, counts, and thresholds are synthetic data for learning purposes.

~~~yaml
campaign:
  campaign_id: PHISH-SIM-2026-01
  title: Document sharing email recognition simulation
  program_owner: Security awareness team
  service_name: SECURITY_GOVERNANCE_RISK
  objective:
    - Assess ability to recognize unusual senders and links
    - Increase reporting behavior via official channels
  status: Approved

scope:
  channel: Email
  eligible_groups:
    - Office staff
  excluded_groups:
    - Service accounts
    - Shared mailboxes
    - Teams participating in another incident exercise
  planned_population: 400
  send_window:
    start: 2026-12-10
    end: 2026-12-12

scenario:
  scenario_id: SCN-DOC-SHARE-01
  context: Work guidance document notification
  learning_cues:
    - Sender address outside internal domain
    - Link destination mismatches display text
  landing_page: Organization-controlled learning page
  credential_collection: false
  malicious_payload: false
  external_transaction: false

privacy:
  data_collected:
    - Campaign ID
    - Participating group
    - Report event
    - Simulated interaction event
    - Event timestamp
  prohibited_data:
    - Password
    - OTP
    - Access token
    - Personal mailbox contents
  access_roles:
    - Program owner
    - Authorized security analyst
  retention_period: Per internal data retention policy
  reporting_level: Aggregated by eligible group

safeguards:
  - Do not use threatening content or exploit private circumstances
  - Do not impersonate government or healthcare agencies
  - Do not use malware or executable files
  - Provide explanatory and instructional landing page
  - Maintain kill switch and incident handling contact
  - Do not publish individual lists

approvals:
  - role: Security governance
    status: Approved
  - role: HR and privacy review
    status: Approved
  - role: Business owner
    status: Approved
  - role: Executive sponsor
    status: Approved

metrics:
  - delivery_rate
  - report_rate
  - click_rate_with_measurement_limitations
  - time_to_report
  - training_completion

stop_conditions:
  - Impact on customers or partners
  - Sent accidentally to excluded groups
  - Malfunctioning landing page or link
  - Suspected out-of-scope data access
  - SOC or incident manager requests halt

post_campaign:
  analysis_owner: Security awareness team
  report_audience:
    - Security leadership
    - HR
    - Business owners
  actions:
    - Improve phishing reporting instructions
    - Supplement role-based training
    - Review SOC report intake process
  next_review: Upon completing campaign analysis
~~~

Actual records must be approved per organizational workflow and use confirmed dates, groups, platforms, and retention periods. Do not include credentials or unnecessary personal data in records.

## 21. Reporting results to management

Reports should help management understand improvement levels and necessary actions. Content should include:

- Campaign objectives and scope.
- Eligible groups and successfully delivered counts.
- Definitions, denominators, and limitations of each metric.
- Report, interaction, and training completion rates.
- Trends compared to equivalent campaigns.
- Groups needing extra support at an appropriate aggregated level.
- Issues in report intake and handling workflows.
- Participant feedback and unintended impacts.
- Improvement actions, owners, and deadlines.

Do not rank individuals or units by a single rate. If analyzing small groups is needed, consider individual identifiability and usage purpose. Leadership reports should focus on defensive capability, process quality, and risk trends.

## 22. Common mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Measuring only click rate | Fails to reflect reporting or safe handling capability | Use multiple metrics and assess report quality |
| Using fear-inducing content | Undermines trust and harms participants | Choose neutral, respectful contexts |
| Collecting passwords or OTPs | Creates data risk and unsafe habits | Never collect secrets; use simulated landing pages |
| Lacking scope approval | Causes confusion with real phishing or affects unplanned groups | Approve objectives, groups, channels, schedule, and safeguards |
| Not notifying SOC/service desk | Operations may treat simulation as a real incident without context | Provide identification guidance on a need-to-know basis |
| Naming and shaming clickers | Reduces reporting willingness and creates blame culture | Report aggregated data and use results for learning |
| Treating all clicks as user behavior | Distorted data from bots or link scanners | State measurement limits and filter automated events where justified |
| Using role-mismatched scenarios | Mismeasures capability and sparks negative reactions | Design around work context |
| No learning landing page | Participants do not know cues and handling steps | Provide immediate, specific, respectful feedback |
| No kill switch | Hard to stop when campaigns cause unintended impacts | Designate stop authority, conditions, and emergency channel |
| Failing to handle real phishing reports | Real incidents could be missed | Maintain verification and incident response workflows |
| Running simulations without improving controls | Shifts entire burden onto users | Combine training with email security, MFA, and verification workflows |

## 23. Practical exercise

An enterprise plans a phishing simulation campaign for 600 employees. The goal is to improve recognition of payment account change requests and increase reporting of suspicious emails. The enterprise has finance, procurement, HR, engineering, and customer support teams. SOC currently receives reports via the Report Phishing button without a clear SLA.

Perform the following:

1. Define distinct behavioral objectives for the finance group and remaining groups.
2. Propose scope, excluded groups, and approving roles.
3. Design a neutral scenario that creates no real transactions or account changes.
4. Define learning cues and landing page feedback.
5. List data to be collected and data prohibited from collection.
6. Propose at least four metrics and define denominators.
7. Specify handling of link scanners, duplicate reports, and accounts on leave.
8. Design SOC workflow to distinguish simulations from real phishing.
9. Set campaign stop conditions and reporting for unintended incidents.
10. Propose improvement actions, owners, and deadlines.

**Analysis guidance:** For the finance team, objectives should focus on independent verification when payment detail change requests arrive, without creating real payment or account change requests. Other groups can focus on checking senders, links, and reporting. Scenarios need approval, controlled landing pages, and zero credential collection. Measure report rate, click/interaction rate with stated limits, time to report, and training completion. SOC needs a way to verify reports and continue treating unverified messages as real phishing. Post-campaign, analyze over sufficiently large groups, improve the report button, SLA, and role-based training.

## 24. Pre-approval checklist for phishing simulation

- [ ] Learning objectives and behaviors to measure are defined.
- [ ] Risk basis and participant groups are described.
- [ ] Scope, timing, channel, and excluded groups are approved.
- [ ] Scenario fits the role and avoids exploiting sensitive circumstances.
- [ ] Domains, links, and landing pages are under organizational control.
- [ ] No malware, exploits, dangerous macros, or real transactions.
- [ ] No real passwords, OTPs, tokens, or sensitive data are collected.
- [ ] Privacy, processing basis, access, and retention limits are reviewed.
- [ ] SOC, service desk, and IT know how to handle within necessary scope.
- [ ] Explanatory landing page and safe-action guidance are in place.
- [ ] Kill switch, stop conditions, and emergency contacts exist.
- [ ] Metrics have definitions, denominators, and measurement limits.
- [ ] Reports do not name and shame or rank individuals.
- [ ] Post-campaign training and improvement plan exist.
- [ ] Vendors and platforms are assessed if used.
- [ ] Results and lessons are archived per policy.

## 25. Conclusion

Phishing simulation is a controlled training and assessment tool to improve recognition, reporting, and handling of deceptive messages. A responsible program must start from behavioral objectives and risks, define scope with approvers, design safe scenarios, protect participant data, coordinate with SOC, and deliver timely learning feedback. Effectiveness must be evaluated across multiple metrics—especially reporting quality and handling capability—rather than click rate alone. When results translate into role-based training, workflow improvements, and stronger technical controls, simulations contribute to building a sustainable information security culture.
