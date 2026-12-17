# Behavior change

## Learning objectives

After completing this lesson, learners can:

- Explain behavior change and the connection among individual behavior, information security culture, and risk governance.
- Translate a broad awareness goal into a specific, observable, and measurable behavior.
- Analyze capability, opportunity, motivation, and contextual factors that cause a behavior to occur or not occur.
- Design interventions suited to target audiences, job duties, and risks to mitigate.
- Combine training, communication, process design, tools, feedback, and behavioral reinforcement.
- Measure behavior change, retention, and risk impact using quality data.
- Govern behavior change programs fairly, responsibly, and with respect for privacy.

## 1. What is behavior change in information security culture?

**Behavior change is the process of helping individuals and groups transition from current ways of acting to safer actions suited to their responsibilities and work context, and sustaining those actions over time.** In information security governance, the goal is not merely for employees to know a rule, but for them to be able to apply—and actually apply—that rule while working.

An employee may know not to share passwords yet still send one via chat due to an urgent handover, inconvenient shared tools, or a manager demanding immediate action. Repeating the message "do not share passwords" will not solve the root cause in this case. The organization must examine access provisioning, collaboration tools, emergency workflows, time pressure, and manager behavior.

In another example, employees are encouraged to report suspicious emails. If the report button is hard to find, no response arrives after submission, or reporters were previously criticized for "causing bother," employees may ignore emails even after spotting unusual signs. To raise reporting rates, the organization must make the action easy to perform, respond promptly, and reinforce trust that reporting is useful.

Behavior change therefore involves individuals, teams, processes, technology, and how leadership demonstrates priorities. Security culture takes shape through what people routinely do, what gets rewarded, what gets overlooked, and how the organization reacts to mistakes.

## 2. Distinguishing awareness, knowledge, intention, and behavior

Culture programs often measure attendance counts or test scores. Those data points are helpful, yet they do not prove behavior has changed.

| Concept | Meaning | Example |
|---|---|---|
| Awareness | Recognizing that a risk or rule exists. | An employee knows phishing emails can steal login credentials. |
| Knowledge | Understanding indicators, principles, and handling steps. | An employee knows how to check domains, senders, and unusual requests. |
| Attitude | How an individual evaluates and feels about the behavior. | An employee believes reporting suspicious emails is their responsibility. |
| Intention | Planning to perform the behavior in a specific situation. | An employee intends to use the report button upon seeing a suspicious email. |
| Behavior | Actual observable or recorded action. | An employee submits a report via the designated channel before interacting with the email. |
| Outcome | Impact of the behavior on controls or risk. | The email is analyzed early and blocked before accounts are compromised. |

Someone can score high on knowledge yet fail to act due to missing time, tools, or permissions. Conversely, someone may perform the right behavior thanks to a well-designed process even without recalling the names of every concept. Programs must measure multiple layers—especially behavior and outcomes—rather than relying solely on knowledge tests.

## 3. Starting from risks and target behaviors

Programs should not start with a generic slogan like "raise security awareness." Identify which risks must be reduced and which behaviors can influence those risks.

### Identifying risks to influence

Information sources may include:

- Incidents and near misses.
- Audit results, control assessments, and compliance findings.
- Reports from SOC, service desk, and support teams.
- Controlled phishing simulation or awareness check results.
- Workplace observations and employee interviews.
- Feedback from customers, vendors, and business owners.
- Data on access permissions, file sharing, data handling, and system changes.

For example, repeated incidents of sending files to wrong external recipients point to data handling and recipient-checking risks. The risk to influence is unintended data disclosure; the target behavior may be verifying recipients and sharing permissions before sending, and using controlled links instead of attachments where appropriate.

### Writing clear target behaviors

A target behavior should specify:

- **Who:** the group or role required to act.
- **When:** the situation triggering the behavior.
- **What:** the observable action.
- **How:** the tool or process to use.
- **Correctness criteria:** conditions under which the behavior qualifies as proper.
- **Why:** the risk or control objective supported by the behavior.

Vague example: "Employees need to be careful with data."

Clearer example: "Before sharing a file containing customer data outside the organization, the employee verifies the recipient, confirms the sharing purpose, uses an approved channel, and sets access permissions strictly within scope."

Behaviors must be concrete enough for managers to coach, practitioners to know what to do, and the program to evaluate execution.

### Selecting a few priority behaviors

Avoid trying to change too many behaviors at once. Prioritize behaviors clearly tied to risk, feasible to change, and measurable. Rank by impact, frequency, organizational control, difficulty of change, and required resources.

## 4. Diagnosing behavioral drivers

Before picking solutions, understand why current behavior occurs. The same unsafe behavior can stem from different causes across different groups or situations.

### The COM-B model

COM-B is a behavioral diagnostic framework viewing behavior as influenced by three factor groups:

- **Capability:** does the individual possess the knowledge, skills, and physical/mental ability to perform the behavior?
- **Opportunity:** do the environment, tools, time, processes, resources, and social influences enable the behavior?
- **Motivation:** does the individual want to act, believe it matters, and have a habit of doing it?

A behavior often requires all three factors. Someone who knows how to report suspicious emails (capability) and wants to report (motivation) yet cannot find the report button (opportunity) may still fail to act.

| Factor | Diagnostic question | Example barriers |
|---|---|---|
| Capability | Does the practitioner know how and have the skill? | Unable to spot spoofed MFA prompts; unfamiliar with reporting workflow. |
| Opportunity | Do processes and environment support it? | Clunky tools, missing permissions, overly tight turnaround times, conflicting workflows. |
| Motivation | Does the practitioner have reasons and habits to act? | Believes reporting is pointless; managers prize speed over safety; old habits persist. |

COM-B helps avoid blaming everything on "lack of awareness." If the main barrier is a tool or workflow, more training may yield minimal change.

### Analyzing behavioral chains

Situations can be analyzed with these questions:

1. What happens immediately before the behavior (trigger/cue)?
2. What action does the individual take?
3. What immediate outcome does the action produce?
4. Does that outcome reinforce or discourage repeating the behavior?
5. How do processes, tools, or other people influence it?

For example, an employee uses a colleague's account to finish urgent work. The trigger is a tight deadline; the behavior is using another person's credentials; the immediate reward is finishing the task; the long-term consequence is lost traceability and higher abuse risk. If the organization only reminds staff "do not share accounts" without providing an emergency access workflow, the behavior will likely persist.

### Gathering diagnostic data

Combine multiple methods:

- Short interviews and appropriate anonymous surveys.
- Real-work observation with clear consent and scope.
- Analyzing process and tool telemetry.
- Reviewing incidents, near misses, and support feedback.
- Discussions with managers and frontline staff.
- Small pilots to test hypotheses about barriers.

Do not merely ask "do you comply?" because self-reported answers suffer from social desirability bias. Compare against actual behaviors and verifiable data while respecting privacy.

## 5. Segmenting audiences and contexts

A generic message or training module may not suit every role. Staff handling customer data, software engineers, finance staff, administrators, and executives face different decisions and risks.

Segment by:

- Role and access permissions.
- Types of data or systems managed by the group.
- Level of interaction with customers, vendors, and external parties.
- Work environment: office, remote, field, shift-based.
- Experience, skills, and language.
- Frequency of encountering risky situations.
- Ability to influence controls or decisions.

Examples:

| Group | Target behavior | Context to note |
|---|---|---|
| Office staff | Verify recipients and sharing permissions before sending data. | Deadline pressure, email, and collaboration tools. |
| Finance staff | Independently verify payment account changes per workflow. | Urgent requests, executive impersonation, segregation of duties. |
| Software engineers | Keep secrets out of source code; use managed secret vaults. | Pipelines, repositories, test environments, and release pressure. |
| Administrators | Use controlled personal/privileged accounts with session logging. | Incident on-call, emergency access, and production changes. |
| Managers | Allocate time and model secure behaviors. | Performance targets, resource allocation, and leadership messaging. |
| Support staff | Verify identity before resetting credentials. | Urgent calls, user impersonation, and identity attributes. |

Segmentation is not meant to stereotype a group as "weak" or "high-risk." Its purpose is tailoring support to actual duties, authority, and barriers.

## 6. Selecting behavior change interventions

Once barriers are identified, choose fitting interventions. Effective programs combine multiple measures rather than relying on training alone.

### Training and skill practice

Suitable when knowledge or skills are lacking. Content must match work scenarios, with practice and feedback. For example, support staff practice identity verification in mock calls; engineers practice spotting and remediating exposed secrets in test repositories.

### Process design

Suitable when processes are vague, conflicting, or make secure behavior difficult. Add recipient confirmation checks, independent approvals, pre-release gates, or emergency access flows.

### Tool and environment design

Suitable when behavior is hindered by interfaces or tools. Examples: prominent suspicious-email report buttons; restricted default sharing settings; pipelines blocking secrets before code merge; systems auto-expiring temporary permissions.

### Timely prompts and cues

Prompts or cues appearing near the moment of decision support behavior. For example, before sharing data externally, the interface prompts checking recipients and data classification. Reminders should be short, contextual, and avoid alert fatigue.

### Feedback and reinforcement

Fast, concrete, respectful feedback helps practitioners know which actions are right and why. For instance, after reporting a suspicious email, employees receive confirmation and learn their report helped the security team analyze a threat.

### Social norms and role modeling

Manager and peer behavior strongly shapes what feels normal. Leadership must model behavior, follow processes, and avoid telling staff to bypass controls for deadlines.

### Removing perverse incentives

If productivity quotas reward fast processing at any cost, staff may skip verification steps. Adjust targets, time allocations, permissions, and recognition so secure behavior is not viewed as a hurdle.

## 7. Intervention design frameworks

### COM-B and Behaviour Change Wheel

After diagnosing capability, opportunity, and motivation, select corresponding interventions:

| Primary barrier | Potentially suitable interventions | Example |
|---|---|---|
| Lack of knowledge/skills | Education, coaching, guided practice. | Practicing spotting spoofed password reset requests. |
| Lack of opportunity or tools | Redesigning environments, workflows, resources, and permissions. | Placing a report button inside the email client. |
| Lack of motivation or habits | Prompts, feedback, goals, role modeling, and reinforcement. | Prompting password manager usage when creating new accounts. |
| Unsupportive processes and norms | Changing rules, leadership actions, assignments, and social environment. | Managers stop asking for data over personal channels. |

### EAST

EAST suggests designing behavioral interventions around four principles:

- **Easy:** reduce steps and make secure behavior effortless to perform.
- **Attractive:** make signals and feedback noticeable and meaningful.
- **Social:** leverage positive norms and peer influence.
- **Timely:** place support at the moment of decision.

For example, to boost suspicious email reporting: make the report button easy to find (Easy), acknowledge reports immediately (Attractive), share stories of teams stopping threats (Social), and show guidance directly inside the email app (Timely).

EAST is a design framework, not a substitute for root-cause diagnosis. An attractive intervention that fails to fix missing permissions or broken workflows can still fail.

### Nudge and application boundaries

A nudge is a small shift in how choices are presented to make desired behaviors more likely without removing legitimate individual options. Example: defaulting sharing permissions to restricted and asking users to expand intentionally when justified.

Nudges must be transparent, aligned with legitimate interests, and non-deceptive. Avoid coercive designs or hiding choices. For severe risks, nudges do not replace mandatory technical controls like MFA, authorization, or independent approvals.

## 8. Designing a cyclical behavior change program

A program needs objectives, baselines, interventions, measurement, and improvement loops. It can follow this cycle:

```mermaid
flowchart TD
    A[Identify risks and target behaviors] --> B[Diagnose capability, opportunity, motivation]
    B --> C[Segment audiences and contexts]
    C --> D[Design interventions and metrics]
    D --> E[Small-scale pilot]
    E --> F[Evaluate data and feedback]
    F --> G{Is intervention effective and safe?}
    G -->|Not yet| H[Refine hypothesis/intervention]
    H --> D
    G -->|Yes| I[Roll out and reinforce]
    I --> J[Measure retention and risk impact]
    J --> K[Review, improve, and repeat]
```

### Step 1: Identify the problem

Describe risks, events, and current behaviors with data. Avoid attributing causes without evidence.

### Step 2: Define target behaviors

State audiences, triggers, actions, and correctness criteria. Pick a manageable number of priority behaviors.

### Step 3: Diagnose barriers

Use COM-B, interviews, observation, data, and workflow analysis to find causes. Check whether barriers involve capability, opportunity, motivation, or a combination.

### Step 4: Design interventions and hypotheses

Write testable hypotheses. Example: "If the suspicious email report button is placed directly on the toolbar and staff receive prompt feedback, pre-interaction reporting rates will rise."

### Step 5: Establish baselines and evaluation criteria

Measure current behavior, data quality, and related outcomes. Pre-define metrics, timeframes, comparison groups, and success conditions.

### Step 6: Pilot small

Deploy within a limited group or scope. Monitor side effects, feedback, usability, and group differences.

### Step 7: Evaluate and adjust

Compare outcomes against baselines or suitable comparison groups. Determine whether the intervention changed behavior, whether it persists, and whether unintended impacts appeared.

### Step 8: Scale and reinforce

Roll out systematically, train managers, embed into workflows, and maintain prompts and feedback. Do not treat a brief communication campaign as a long-term change program.

### Step 9: Evaluate retention

Re-measure after an interval, check whether behavior reverts to old levels, and identify needed adjustments to tools, workflows, or messaging.

## 9. Combining training with job design

Training is a vital tool, though not a cure-all for every barrier. Content must link to target behaviors and be backed by the work environment.

### Role-based training

- General staff: recognizing common scenarios, protecting credentials, and reporting suspicious signs.
- Data-handling staff: classifying, sharing, storing, and deleting data per workflow.
- Finance/HR staff: verifying requests, protecting sensitive data, and applying segregation of duties.
- Engineers and administrators: protecting secrets, change controls, privileged access, and secure operations.
- Managers: allocating resources, leading by example, responding to reports, and curbing pressures driving workarounds.
- Executives: integrating information security into decisions, risk appetite, and accountability mechanisms.

### Scenario-based learning

Scenarios should mirror real decisions with multiple options and feedback explaining consequences. For instance, learners handle an urgent vendor bank account change request, spot spoofing cues, and verify via an independent channel.

### Practice and feedback

Post-learning, participants need opportunities to practice behaviors in suitable settings, get feedback, and correct errors. Multiple-choice quizzes cannot substitute for practicing with tools or workflows.

### Embedding into work

Secure behaviors should sit at natural decision points: when sharing files, granting access, releasing software, processing payments, verifying customers, or closing incidents. If a behavior exists only in courses without a place in workflows, retention will be low.

## 10. Role of leadership and direct managers

Employees watch how managers act to discern what is truly prioritized. If leadership talks about security while routinely asking to skip approvals, official messages lose credibility.

Managers must:

- Follow workflows properly and explain why when needed.
- Allocate time and resources for secure behaviors.
- Never reward speed achieved by bypassing controls.
- Encourage early reporting and give constructive feedback.
- Avoid shaming or blaming people reporting good-faith mistakes.
- Discuss barriers and propose tool/process improvements.
- Track behaviors against clear goals without excessive surveillance.
- Recognize high-performing teams and share scalable practices.

Senior leadership must embed culture goals into governance, monitor trends, and resolve conflicts between business targets and security controls. When a behavior is needed yet employees lack permissions, time, or tools, improving those rests on the whole organization.

## 11. Creating a safe reporting and learning environment

Reporting culture is central to security culture. Organizations must encourage early reporting of incidents, near misses, process flaws, and suspicious behaviors.

### Distinguishing errors, risky behavior, and intentional acts

- **Unintentional errors:** unintended slips possibly caused by missing info, poor UX, or pressure.
- **Risky behavior:** choosing shortcuts or non-compliance despite knowing risks—usually requiring investigation into incentives and context.
- **Intentional violations:** deliberate actions breaking rules or causing harm—requiring handling per policy and appropriate process.

Never classify a behavior from one event alone. Consider evidence, context, history, awareness level, and intent. Responses must be fair and consistent.

### Post-report feedback

Reporters should receive confirmation, next-step guidance if needed, and appropriate status updates. Sensitive investigative details need not be disclosed, yet reporters should know their report was received and acted upon.

### Blameless learning

When mistakes occur, teams should examine workflows, tools, training, pressures, and controls. This approach does not excuse intentional misconduct; its goal is separating root causes to choose proper responses.

## 12. Reinforcing and sustaining behaviors

New behaviors can surface during a campaign and vanish once reminders stop. Design mechanisms so behaviors become natural parts of work.

Ways to reinforce:

- Tie behaviors to checkpoints in workflows or tools.
- Use short checklists at decision points.
- Deliver contextual prompts instead of repeating generic blasts.
- Give timely feedback highlighting positive impact.
- Have managers and peers model the behavior.
- Provide periodic practice and experience-sharing opportunities.
- Recognize concrete secure behaviors, not just training attendance.
- Review emerging barriers when workflows or technologies shift.
- Embed behaviors into work instructions, onboarding, and handover procedures.

### Habits and cues

Habits form when recurring cues trigger actions in stable settings. For example, before granting access, managers always verify purpose, scope, and expiration. Placing those three fields at the top of the IAM form and making them mandatory for sensitive permissions helps turn checking into a natural step.

### Avoiding reminder fatigue

Too many irrelevant or repetitive alerts cause users to tune out. Prioritize prompts at high-risk decision points, trim duplicate alerts, and monitor feedback. Whenever tools can safely block dangerous actions, do not rely on reminders alone.

## 13. Measuring behavior change

Program evaluation must distinguish delivered activities, acquired knowledge, actual behavior, and risk impact.

### Measurement layers

| Layer | Question | Example metrics |
|---|---|---|
| Reach/participation | Who did the program reach? | Percentage of target group participating. |
| Learning | Did knowledge/skills improve? | Pre/post practical score changes. |
| Behavior | Does the target behavior happen more often? | Rate of reporting suspicious emails before interaction. |
| Control effectiveness | Do behaviors/controls lower incident likelihood? | Rate of data-sharing requests properly verified. |
| Risk outcome | Did risks or impacts decrease? | Misdirected data incidents per comparable transaction volume. |
| Sustainability | Is the behavior maintained? | Rate of compliant behavior after 3 or 6 months. |

Layers relate to one another without substituting for each other. High participation does not prove strong behavior; better behavior may not drop incident counts overnight if exposure grows or the threat landscape shifts.

### Setting behavioral metrics

A behavioral metric must define:

- Which behavior counts as correct.
- Which groups and situations fall in scope.
- Numerator, denominator, or frequency calculation.
- Data sources and observation limits.
- Baseline, target, and evaluation window.
- Owner and response plan if results fall short.
- Privacy protections and data usage boundaries.

For example, "suspicious email reporting rate" must separate duplicate reports, simulated emails, post-click reports, and pre-interaction reports. A high rate may reflect strong reporting culture, or simply heavy simulation volume or duplicate submissions. Interpret data in context.

### Counter-metrics

Counter-metrics catch side effects. Examples:

- Reporting rises, yet false/duplicate reports also surge.
- Turnaround speeds up, yet verification bypasses rise.
- Training completion is high, yet real behavior stays unchanged.
- Blocked shares rise, yet legitimate work faces excessive friction.

When counter-metrics worsen, adjust the intervention instead of blindly pushing the primary metric.

## 14. Designing program effectiveness evaluations

Understanding whether interventions drove change requires baselines and sound comparisons.

### Pre- and post-measurement

Measure behavior before rollout, then re-measure using identical definitions and scope. Log concurrent changes—such as new tools, staffing shifts, or parallel campaigns—that could affect outcomes.

### Comparison groups

Where fair and appropriate, pilot with early-rollout and later-rollout groups. Never withhold vital security controls purely to form a control group. Phased rollouts let every group receive protections within reasonable timelines.

### Qualitative and quantitative

Metrics reveal the scale of change; interviews and observation explain why change happened. Combining both prevents misreading single figures.

### Tracking long-term impact

Re-measure after campaigns conclude. If behaviors slide back, examine whether prompts, manager support, or tool changes must persist. Impact on incidents may take longer to observe.

### Avoiding overstating causality

If incidents drop after a course, do not automatically credit the course as the sole cause. Technology, attack volume, or workflows may have shifted. Reports must state methodology, limits, and confounding factors.

## 15. Ethics, fairness, and privacy

Behavior change programs may draw on surveys, tool telemetry, simulations, and observation. Ensure measurement serves security improvement without creating excessive surveillance.

Principles to apply:

- Transparency regarding purpose, data types, scope, and result usage.
- Collect only data strictly needed for evaluation.
- Restrict access permissions and data retention periods.
- Never publish individual rankings that shame staff or encourage concealment.
- Account for differences in accessibility, language, devices, and work conditions.
- Provide feedback and appeal mechanisms if data is inaccurate or assessments unfair.
- Never rely on a single simulation result to conclude an individual lacks competency or acted with malicious intent.
- Separate behavior improvement goals from misconduct investigations governed by separate rules and authority.

Group-level results often fit culture improvement better, while individual data should only be used with valid grounds, purpose, and access rights. Consult legal, HR, and data protection teams whenever programs involve personal data or employee monitoring.

## 16. Governing a behavior change program

A program needs an owner, objectives, resources, approval workflows, and reporting.

| Role | Responsibilities |
|---|---|
| Executive sponsor | Set priorities, model behavior, resolve conflicts, and fund resources. |
| Program owner | Design plans, coordinate units, manage timelines, and evaluate outcomes. |
| Information security/GRC | Link behaviors to risks, controls, and governance objectives. |
| HR/Learning & Development | Embed content into onboarding, training, and competency building. |
| Internal Communications | Craft messaging, channels, and cadence. |
| Direct managers | Enable work conditions, model behavior, give feedback, and support teams. |
| Process/tool owners | Remove barriers, refine workflows, and build point-of-work support. |
| Data owner/Privacy/Legal | Govern measurement data, privacy, and compliance obligations. |
| Employees | Participate, report barriers, and practice responsible behaviors. |

### Program records

Maintain:

- Objectives and target risks.
- Target behaviors and audiences.
- Barrier diagnostic findings.
- Baselines, metrics, targets, and evaluation methods.
- Intervention plans, owners, deadlines, and resources.
- Training, communication, and job-aid materials.
- Pilot results, feedback, and design revisions.
- Outcome reports, limitations, and next actions.
- Data, privacy, and retention decisions.

### Linking to risk governance

Programs should connect with risk or control registers where relevant. If a target behavior forms part of a control, identify which controls rely on it, the control owner, and evidence proving execution. When behavior fails to improve, revisit risks and technical controls rather than simply adding courses.

## 17. Integrated example: increasing suspicious email reporting

An organization discovers many staff forward suspicious emails to peers for opinions or delete them without reporting. Security wants to speed up early detection.

### Current behavior and risk

Current behavior is handling emails informally or asking colleagues instead of using the reporting channel. Risk is delayed analysis of malicious emails, wider user interaction, and SOC blind spots.

### Barrier diagnosis

- Capability: some staff are unsure which emails warrant reporting.
- Opportunity: the report button is buried; guidance sits on a rarely visited intranet page.
- Motivation: users assume reporting takes too long or yields no response.
- Context: support teams juggle heavy volumes and process email rapidly.

### Interventions

1. Place the report button prominently in the email client.
2. Display brief guidance right when users click report.
3. Send receipt confirmation and relevant feedback after triage.
4. Train teams frequently receiving external mail using realistic scenarios.
5. Have direct managers lead by example and remind teams to use standard channels.
6. Analyze duplicate reports to improve tools rather than blaming users.

### Measurement

| Metric | Purpose |
|---|---|
| Percentage of suspicious emails reported via standard channel | Measure target behavior adoption. |
| Time from email receipt to report | Measure timeliness. |
| Rate of reporting before interaction | Measure preventive behavior. |
| Rate of reports triaged by SOC within SLA | Measure organizational response capacity. |
| Rate of duplicate or unrelated reports | Monitor quality and side effects. |
| Email-related incidents detected early | Track outcomes, accounting for threat shifts. |

### Reinforcement

Post-pilot, the organization reviews feedback, refines the UI, and embeds the report button into onboarding. Results are reported by group and trend, safeguarding personal data and avoiding public leaderboards of simulation clickers.

## 18. Integrated example: reducing out-of-scope data sharing

A business team routinely sends customer data sheets to partners via email attachments. Policy requires verifying recipients and approving shares, yet the team finds the workflow slow and struggles to tell which document version may be sent.

### Analysis

- Capability: staff are unclear on classifying data and picking sharing permissions.
- Opportunity: tools hide data labels; duplicate file copies proliferate; approval workflows are hard to locate.
- Motivation: fast customer response metrics are stressed; security checks feel secondary.

### Interventions

- Standardize data labels and partner-sharing templates.
- Default access to invited recipients only; restrict downloads where appropriate.
- Embed recipient and purpose confirmation into sharing tools.
- Build a fast-track approval flow tiered by data sensitivity and partner type.
- Run hands-on training with wrong-recipient scenarios.
- Adjust team KPIs so speed achieved by skipping controls is not rewarded.

### Evaluation

Track sharing rates via approved channels, percentage of files with proper access settings, out-of-scope sharing incidents, and legitimate workflow turnaround times. If turnaround slows excessively, redesign the workflow rather than asking staff to skip checks.

## 19. Common mistakes in behavior change programs

- **Equating training attendance with behavior change:** learners finish courses while real work habits stay unchanged.
- **Blaming "lack of awareness":** overlooking tool, workflow, permission, and workload barriers.
- **Overly vague target behaviors:** unclear how to observe or measure them.
- **Identical messaging for every group:** content fails to match roles and real scenarios.
- **Relying solely on communications:** failing to remove friction or fix workflows making secure actions hard.
- **No feedback loop:** practitioners cannot tell if their actions helped or need adjustment.
- **Managers not modeling behavior:** official messages clash with leadership actions.
- **Wrong metrics:** measuring only clicks or test scores while ignoring real reporting and handling.
- **Punishing too quickly:** staff hide mistakes and delay reporting.
- **Piloting without baselines:** impossible to tell if changes are meaningful.
- **Failing to track retention:** behaviors improve during campaigns then slip back.
- **Ignoring side effects:** new controls slow legitimate work or spawn new workarounds.
- **Excessive surveillance:** collecting unneeded personal data and eroding trust.
- **Disconnecting from risk:** creating busywork without identifying which risks were reduced.

## 20. Applied exercise

An enterprise has numerous remote teams. Over the past six months, the organization logged several cases of staff sharing customer data files via public links. Staff received data classification training, yet incidents persist. Collaboration tools allow generating public links in one click; managers often demand urgent file sends, and no fast-track approval flow exists for verified partners.

**Tasks:**

1. Describe the risk and define the target behavior to change.
2. Analyze causes using COM-B: capability, opportunity, and motivation.
3. Segment audiences and identify groups with distinct contexts.
4. Propose at least three interventions, including one process or tool change.
5. Write a testable behavior change hypothesis.
6. Define baselines, behavioral metrics, outcome metrics, and counter-metrics.
7. Design a small pilot, feedback collection, and scaling criteria.
8. Specify privacy protections and safeguards against concealing mistakes.
9. Outline roles of leadership, managers, information security, and tool owners.

**Analysis guidance:**

- Do not blame lack of knowledge alone since staff already completed training; examine tools, workflows, and time pressure.
- Target behaviors can cover verifying classification, recipients, and sharing permissions before generating links.
- Set restricted default permissions, surface label-based warnings, and create a fast-track approval workflow for valid cases.
- Metrics should track compliant sharing rates, out-of-scope public links, legitimate turnaround times, and user feedback.
- Check whether new safeguards push staff toward personal channels or unmanaged tools.
- Report results by group and trend; never publish individual lists to apply pressure.

## Key takeaways

- Behavior change is the process of helping individuals and groups adopt and sustain safe actions in real work contexts.
- Awareness, knowledge, attitude, intention, behavior, and outcomes are distinct layers; completing training does not prove behavior changed.
- Start from risks and concrete, observable target behaviors with clear audiences and triggers.
- Diagnose barriers across capability, opportunity, and motivation before picking interventions.
- Combine training, process design, tools, prompts, feedback, social norms, and leadership role modeling.
- Pilot, measure baselines, assess impact, and refine before scaling.
- Measure behavior, outcomes, retention, and counter-metrics rather than attendance or test scores alone.
- Programs must be transparent, fair, privacy-respecting, and encouraging of good-faith reporting.
- Link behaviors to risk registers, control registers, and owner accountability to prove governance impact.

Sustainable behavior change happens when people have the capability, enabling conditions, and motivation to perform secure actions in daily work. When programs start from real risks, address the right barriers, receive leadership role modeling, and measure both behaviors and outcomes, information security culture shifts from slogans into sustained organizational practice.
