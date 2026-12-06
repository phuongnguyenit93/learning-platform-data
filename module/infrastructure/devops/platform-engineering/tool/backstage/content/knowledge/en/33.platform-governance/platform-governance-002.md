# Surveying Needs and Selecting Priority User Journeys

> **Chapter:** Platform Governance. **Module:** DEVOPS_BACKSTAGE — building a developer portal with Backstage, combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; developing plugins, integrating DevOps tools, managing identity, and deploying the portal securely. This lesson guides you through surveying real needs, mapping developer journeys, and selecting a high-value journey to implement first.

## 1. Why Survey Before Building the Portal?

Backstage offers many capabilities: Software Catalog, Software Templates, TechDocs, Search, plugins, and integrations with DevOps systems. However, installing numerous features does not automatically create a good experience. A portal is only valuable when it helps users complete specific tasks with fewer waiting steps, fewer errors, and less reliance on manual work.

Teams often start with a wishlist of features: creating templates, displaying CI/CD dashboards, opening documentation pages, or adding observability plugins. This approach risks addressing isolated symptoms while missing the end-to-end workflow. For example, developers struggling to create a new service might lack a template, or it might be due to unstandardized processes for repository provisioning, cloud permissions, owner approvals, and secrets.

A needs survey must answer:

- Who is trying to complete which job?
- Where do they start, and what information do they need?
- Which systems do the current steps take place in?
- Who do they have to wait on, where do they request access, or how many times do they re-enter the same data?
- Which step fails most often, and what is the consequence?
- Which tasks are repetitive and can be standardized?
- Which parts can Backstage improve, and which dependencies must be addressed in other systems?
- How will outcomes be measured after deployment?

The goal is to select a user journey with a clear problem, supporting data, improvement potential through the portal, and a scope small enough to pilot.

## 2. Distinguishing Users, Stakeholders, and Internal Customers

The platform team is not the only user of Backstage. The portal can serve multiple groups with different goals.

| Group | Common tasks | Typical needs |
|---|---|---|
| Application developer | Create services, find owners, read docs, deploy | Self-service, clear guidance, minimal waiting |
| Tech lead | Standardize architecture and service quality | Templates, golden paths, policies, and compliance status |
| SRE/Operations | Investigate incidents, find dependencies and runbooks | Accurate catalog, ownership, observability, and links |
| Security engineer | Verify permissions, risks, and security posture | Trustworthy metadata, audits, policies, and evidence |
| Platform engineer | Provide shared capabilities | Real demand, adoption, and operability |
| Engineering manager | Track capabilities and bottlenecks | Lead time, ownership coverage, and developer experience |
| Product owner/architect | Manage domains, systems, and APIs | Service relationships, lifecycle, and discoverability |
| Support/On-call | Identify services and accountable contacts | Find owners, escalation paths, and operational docs |

One person can be both a user and a stakeholder. Developers using templates are direct users; managers allocate time and set priorities; security teams set constraints; the platform team is responsible for operations. Distinguishing these roles prevents confusing approvers with those who actually experience the problem.

### 2.1. Who Should Be Invited to the Survey?

Select representatives across:

- Teams of varying sizes and maturity levels.
- New services and long-running legacy services.
- Different languages/runtimes and deployment environments.
- Newly onboarded developers and tenured developers.
- Frequent golden-path users and those avoiding them.
- People directly handling manual steps or approvals.

Do not interview only platform-friendly groups. Teams that rarely use the portal may be encountering the most critical problems.

## 3. Defining Research Objectives

Before sending out surveys or scheduling interviews, write a short research brief.

A good brief includes:

| Component | Details to define |
|---|---|
| Business goal | Organizational outcome to improve, e.g., reducing service creation lead time |
| Research question | What needs to be understood, e.g., why developers must open multiple tools to create a service |
| Target users | User groups and sampling criteria |
| Scope | Journey or workflow being studied |
| Out of scope | Issues excluded from the current study |
| Method | Interviews, surveys, observation, analytics, or document review |
| Evidence | Types of data to collect |
| Decision | Decisions to be made after the research |
| Owner/timeline | Accountable person and deadline |

Example research question: "What steps must a developer take from having a service idea to its first deployment, and which steps cause the most waiting or errors?"

This question is solution-neutral. It does not assume the answer must be "add more Software Templates."

### 3.1. Hypotheses Are Not Facts

You can document initial hypotheses:

- Developers spend too much time finding owners and repositories.
- New services require manually creating repetitive configurations.
- Onboarding documentation does not match current workflows.
- Access permissions are granted via multiple separate tickets.

Each hypothesis must be tested through interviews, observations, tickets, or system data. Do not use the number of people agreeing in a meeting to conclude a problem is widespread.

## 4. Choosing Appropriate Survey Methods

Combine qualitative and quantitative methods to understand both root causes and scale.

| Method | Question answered | Strengths | Limitations |
|---|---|---|---|
| Interview | Why do users encounter problems? | Uncovers root causes, exceptions, and sentiment | Small sample, requires careful synthesis |
| Contextual observation | How do users actually perform the work? | Reveals actions, workarounds, and wait times | Time-consuming, requires consent |
| Survey | How widespread is the problem? | Collects broad feedback | Leading questions introduce bias |
| Analytics | What characterizes current behavior? | Measures trends and funnels | Cannot explain why |
| Support/ticket review | Which errors and requests recur? | Evidence from real incidents | Tickets may be incomplete or skewed toward loud issues |
| Workshop | How do teams' perspectives differ? | Aligns terminology and dependencies | Vocal participants can dominate |
| Artifact review | How are processes and policies currently documented? | Reveals gaps between docs and reality | Documentation may be outdated |

A small study might start with 6–10 representative interviews, observe 2–4 journeys, and run a short survey to validate prevalence. This is a reference scale, not a statistical threshold for every organization.

### 4.1. Interviews First, Surveys Second

Interviews help capture the users' exact language and uncover problems the research team had not considered. Afterward, use surveys to check which problems are most common, which teams are affected, and how frequently they occur.

Sending a survey too early with a feature list invented by the platform team constrains answers to pre-selected options.

### 4.2. Observing Real Work

Ask participants to perform a recent task or walk through a real case. Observe:

- Where do they start?
- How do they search for information?
- Do they switch across multiple tabs/tools?
- Do they copy/paste data between systems?
- Who do they have to message, or what approvals do they wait on?
- Are there undocumented errors or steps?
- What workarounds do they use?

Never ask participants to expose secrets, tokens, customer data, or sensitive production content.

## 5. Preparing the Interview Guide

Questions should focus on recent behavior and concrete evidence rather than general opinions.

### 5.1. Opening Questions

1. Tell me about the last time you created a new service.
2. What request did you start from, and how did you know what to do?
3. Which tools or teams did you have to work with?
4. Which step took the most time?
5. Who did you have to ask for help, and how long did you wait?
6. Were there steps you had to repeat or data you entered multiple times?
7. When was the last time the process failed? What happened?
8. What documentation or checklists did you use? What parts were outdated?
9. If you don't use the official process, what workarounds do you use?
10. What tells you a service is ready for operation?

### 5.2. Journey-Specific Questions

**Finding services and owners**

- When you need to modify an unfamiliar service, how do you find its repository and owner?
- Do you trust the metadata in the Catalog? Why or why not?
- If an owner or dependency is wrong, where do you report and fix it?

**Creating a new service**

- In what order do you have to create the repository, pipeline, namespace, secrets, and dashboards?
- Which parts are reusable?
- Which approvals are mandatory, and which are merely habitual?

**Reading documentation and operations**

- During an incident, where do you look for runbooks and dependencies?
- Which documentation is most often missing or outdated?
- How do you identify the on-call person?

**DevOps integrations**

- Which tools do you check for build, deploy, and security status?
- Do you have to leave the portal to complete tasks?
- Which actions require separate permissions or audits?

### 5.3. Avoiding Leading Questions

| Leading question | Neutral phrasing |
|---|---|
| Would you like a Software Template to create services? | Walk me through the steps you took the last time you created a service. |
| Wouldn't the Catalog help you find owners faster? | When you need to find an owner, how do you do it and how long does it usually take? |
| Would you like a deploy dashboard in the portal? | When checking a deployment, which tools do you open and what information do you need? |
| Do you find the current documentation hard to use? | Tell me about the last time you needed a guide and couldn't find it right away. |

Do not ask users to evaluate a solution before understanding the problem. Ask about past events, frequency, impact, and how they handled them.

## 6. Designing Short, Analyzable Surveys

Surveys measure frequency, scope, and impact. Keep them short, explain their purpose, and allow participants to skip non-applicable questions.

Example questions:

| Question | Answer type |
|---|---|
| In the past 90 days, how many times did you create a new service? | 0 / 1 / 2–5 / more than 5 |
| When creating a service, how many tools do you typically use? | 1 / 2–3 / 4–5 / more than 5 |
| Which steps most often cause waiting? | Select up to 2 + Other |
| How long does it usually take from request to first deploy? | Time range |
| Do you know the owner of the services you maintain? | Yes / No / Unsure |
| How much do you trust the accuracy of the Catalog? | 1–5 scale |
| Have you used TechDocs in the past month? | Yes / No |
| Would you like to describe a workaround you currently use? | Open-ended, optional |

### 6.1. Choosing Scales

- Use time ranges instead of asking users to recall exact minutes if they are hard to measure.
- Include "Not applicable" and "I don't know" options.
- Avoid mixing two concepts in a single question.
- Place behavioral questions before satisfaction questions.
- Allow open-ended responses to uncover issues outside the predefined list.

### 6.2. Avoiding Survey Bias

- Do not send the survey only to existing Backstage users.
- Do not phrase questions with a desired answer implied.
- Do not let managers track individual responses when the goal is experience research.
- Report the response rate and non-responding groups.
- Distinguish "never used" from "no need to use."

## 7. Building Personas and Jobs To Be Done

Personas in platform engineering should be based on tasks, context, and responsibilities, not irrelevant demographic details.

Example personas:

| Persona | Context | Goal | Pain points |
|---|---|---|---|
| New service developer | Just received a request to create a service | Have a working repo, pipeline, and environment | Unfamiliar with internal standards and waits on multiple teams |
| Existing service maintainer | Updating a service created by another team | Find owner, docs, and dependencies | Incomplete or stale metadata |
| On-call engineer | Investigating an alert | Identify service, runbook, and responder | Information scattered across multiple tools |
| Platform operator | Supporting multiple teams | Provide shared golden paths | Repetitive requests, hard to track adoption |

### 7.1. Job To Be Done

Describe a job using the structure:

**When** [context], **I want to** [desired progress], **so I can** [meaningful outcome].

Example:

"When tasked with building a new API, I want to initialize the service according to organizational standards and clearly see what steps remain, so I can deploy safely without asking multiple teams about platform configuration."

A job describes the outcome the user needs to achieve, without prescribing a solution. "I want a Backstage template" is a solution request, not a job.

### 7.2. Distinguishing Personas from Role Permissions

Personas help clarify needs; roles/permissions define permitted actions. Do not infer production permissions solely because a user belongs to the "developer" persona. Permissions must follow organizational identity, policies, resources, and approvals.

## 8. Mapping the User Journey

A journey map describes the entire process from trigger to outcome. Each step should capture actions, tools, information, sentiment, duration, errors, and dependencies.

Example new service creation journey:

~~~mermaid
journey
    title Create a new service from request to first deploy
    section Initialization
      Receive request and internal standards: 3: Developer
      Find owner and system: 2: Developer
    section Resource Creation
      Create repository: 3: Developer
      Request permissions and secrets: 1: Developer
      Create pipeline and environment: 2: Developer
    section Verification
      Run build and security checks: 3: Developer
      Read operational docs: 2: Developer
    section Release
      First deployment: 3: Developer
      Register owner and runbook: 2: Developer
~~~

Scores in the diagram only illustrate sentiment; replace them with evidence from interviews and observations.

### 8.1. Lanes to Record

| Lane | Question |
|---|---|
| Trigger | What initiates the journey? |
| User action | What actions does the user perform? |
| Touchpoint | Do they use the portal, Git, CI/CD, tickets, or chat? |
| Information | What inputs/outputs do they need? |
| Wait time | Which person or system are they waiting on? |
| Pain point | What causes errors, confusion, or repetition? |
| Emotion/confidence | Where are they confident versus uncertain? |
| Backend process | Which system or team handles processing behind the scenes? |
| Policy/control | Which approvals, identity checks, or security gates apply? |
| Outcome | What evidence proves the step is complete? |

### 8.2. Distinguishing Active Time from Wait Time

A step taking 30 minutes does not necessarily mean 30 minutes of hands-on work. The user might work for 5 minutes and wait 25 minutes for approval. Separate active time, wait time, rework time, and failure recovery to pinpoint the true bottleneck.

### 8.3. Current-State vs. Desired-State Journeys

Draw two maps:

- **As-is:** the real current workflow, including workarounds.
- **To-be:** the improved workflow, clearly showing what Backstage handles and what other systems remain responsible for.

Do not draw the to-be state as if all approvals, security controls, and dependencies vanish. The portal should make the workflow transparent and self-service, not bypass mandatory controls.

## 9. Identifying Pain Points and Root Causes

Every pain point must be backed by evidence and tied to impact.

Example:

| Pain point | Required evidence | Impact |
|---|---|---|
| Cannot find owner | Interviews, misrouted tickets, entities missing owners | Slow bug fixes and escalations |
| Manual repo/pipeline setup | Observations, execution time, recurring config errors | Long lead times, configuration drift |
| Stale onboarding docs | Search terms, feedback, execution errors | Slow onboarding, high support volume |
| Cannot see deploy status | Number of dashboards opened, time spent finding status | Context switching and slow decisions |
| Manual access provisioning | Ticket volume, approval wait times | Bottlenecks and difficult auditing |

### 9.1. Evidence-Based Five Whys

Example: "Developers wait two days to deploy":

1. Why? Waiting for environment access permissions.
2. Why? Permissions must be granted manually.
3. Why? There is no clear mapping between service owners and permission policies.
4. Why? The Catalog lacks owner metadata or identity mappings.
5. Why? The onboarding process does not require metadata verification.

These are only root-cause hypotheses. Verify them against tickets, policies, IAM workflows, and practitioners. Do not stop at the answer "we need another plugin."

### 9.2. Separating Symptom, Cause, and Solution

- Symptom: developers do not know which team owns a service.
- Possible cause: the Catalog lacks owners, data is out of sync, or Group references fail to resolve.
- Candidate solution: improve ownership metadata, provider sync, and UI discoverability.

Select a solution only after identifying the cause; do not assume every problem requires a new plugin.

## 10. Scoring and Selecting Priority Journeys

After synthesizing research, compile a list of journey candidates. Choose explainable criteria and apply them consistently.

An illustrative scoring model:

| Criterion | Weight | Question |
|---|---:|---|
| User impact | 25% | Does the issue severely impact the ability to complete work? |
| Frequency/reach | 20% | How many people encounter it and how often? |
| Time/cost reduction | 15% | How much active time, wait time, or rework can be reduced? |
| Strategic alignment | 15% | Does it support platform/golden-path goals? |
| Feasibility | 10% | Can it be implemented with current resources and dependencies? |
| Evidence confidence | 10% | How reliable is the research data? |
| Risk/manageability | 5% | Are security, permission, and operational risks controllable? |

Score each criterion on a 1–5 scale. For risk/manageability, a higher score means lower risk or better controls in place. Weights can be adjusted to fit organizational strategy, but must be locked before ranking.

Formula:

\[
Score = \sum_{i=1}^{n} Weight_i \times \frac{Rating_i}{5}
\]

If weights are entered as percentages, their sum must equal 100%. Scores support structured comparison; they do not replace the accountable owner's judgment.

### 10.1. Illustrative Scoring Example

Suppose research identifies three journey candidates:

| Journey | Impact | Reach | Time/cost | Alignment | Feasibility | Evidence | Risk | Normalized score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Create new service to first deploy | 5 | 4 | 5 | 5 | 3 | 4 | 3 | 88% |
| Find owner and runbook during incident | 5 | 5 | 3 | 4 | 4 | 5 | 4 | 88% |
| Check build/deploy status | 3 | 4 | 3 | 3 | 5 | 4 | 5 | 72% |

The scores above are hypothetical data to illustrate the calculation. The first two journeys tie in score but have different profiles. Examine dependencies, criticality, and pilot readiness to choose. For instance, if Catalog ownership is severely missing and impacts incident response, the find-owner/runbook journey might be prioritized first even though it does not create a new template.

### 10.2. Hard Constraints Before Ranking

A journey must not be selected as a pilot if:

- There is no accountable owner.
- It depends on a system lacking integration permissions or approval.
- It risks granting permissions beyond policy.
- Baselines or outcomes cannot be measured.
- There is no safe rollback/disable mechanism.
- Source data is unreliable and there is no remediation plan.

A high total score cannot offset an unresolved hard constraint.

### 10.3. Distinguishing Priority from Dependencies

A journey may offer high value yet require foundational capabilities first. For example, automated service creation requires catalog ownership, template parameters, Git provider integration, a permission model, and CI/CD actions. Build a dependency map and choose a pilot that can be rolled out incrementally.

## 11. From Priority Journey to Backstage Capabilities

Once a journey is chosen, map pain points to appropriate capabilities. Do not force every step into Backstage when another system is the primary execution engine.

| User need | Supporting capability | Dependencies to verify |
|---|---|---|
| Find services and owners | Software Catalog, Search, ownership relations | Complete metadata, Group/User sync |
| Create standardized services | Software Templates / Scaffolder | SCM integration, permissions, actions, secrets |
| Find technical documentation | TechDocs, Search, entity links | Docs source, build/publish pipeline |
| View build/deploy status | CI/CD plugin or integration | APIs, identity, data freshness |
| Find dependencies and APIs | Catalog relations, API entities | Descriptor quality and schema |
| Request environment access | Portal workflow/plugin can orchestrate | IAM/approval system and auditing |
| Track security posture | Plugin/integration displaying status | Scanner source, policy, and access control |
| Find runbooks during incidents | Catalog ownership, TechDocs, links | Maintained on-call metadata and docs |

Backstage typically acts as the portal/orchestration layer and catalog context. CI/CD, SCM, IAM, cloud, and observability systems continue performing their specialized responsibilities.

### 11.1. Example Mapping of the Service Creation Journey

| Current step | Pain point | Capability/pilot |
|---|---|---|
| Find service standards | Scattered documentation | TechDocs/guided documentation |
| Create repository | Repetitive config entry | Software Template |
| Declare owner/system | Metadata easily omitted | Template generates catalog-info.yaml |
| Create pipeline | Manual configuration | Scaffolder action triggers CI/CD workflow |
| Grant permissions | Approval delays, hard to trace | Integration with IAM approval workflow |
| First deployment | Unclear next steps | Pipeline status link and deployment guide |
| Operational handover | Missing runbook | Template checklist and TechDocs |

The pilot may start by automating only the repository, catalog descriptor, and pipeline skeleton. Production permissions can still follow separate approvals if policy requires.

## 12. Designing the Pilot and MVP Scope

A priority journey should be turned into a pilot with clear boundaries.

The MVP must define:

- Participating personas and teams.
- Trigger and target outcome.
- Steps handled inside the portal.
- Steps still handled by other systems/teams.
- Inputs/outputs for each step.
- Integration owners.
- Permissions and approvals.
- Failure path and support path.
- Baseline and success metrics.
- Pilot duration and stop criteria.

### 12.1. Selecting the Pilot Group

Pick a few teams with representative workloads, engaged owners, and the capacity to provide feedback. Avoid selecting only teams whose infrastructure mirrors the platform team's; the pilot must test realistic variations.

### 12.2. Setting Guardrails

Examples:

- Templates must not write secrets into repositories.
- New services must have valid owners.
- Repository creation must follow naming conventions.
- Pipelines must run security checks.
- Actions with write permissions must be scoped and audited.
- If provisioning fails, users see the status and how to retry safely.
- Retrying an action must not create duplicate resources.

### 12.3. Failure Paths

Every self-service step must specify:

- Which errors are retryable?
- Are retries idempotent?
- Could any resources be partially created?
- Who can resume or clean up?
- Can the request be cancelled?
- Where do users view status and correlation IDs?

A golden path does not only describe the happy path; it must help users recover when an automated step fails.

## 13. Measuring Before-and-After Results

Do not rely solely on plugin count or portal visits. Measure journey outcomes.

| Category | Suggested metric | Interpretation |
|---|---|---|
| Speed | Lead time from request to first deploy | End-to-end duration |
| Effort | Active time and repeated data entries | Actual user effort |
| Waiting | Approval/provisioning wait time | Bottlenecks outside user actions |
| Quality | Template/pipeline success rate, rework | Workflow stability |
| Adoption | Percentage of journeys completed via portal | Whether users adopt the golden path |
| Discoverability | Time to find owner/runbook | Ease of finding information |
| Ownership | Percentage of Components with valid owners | Catalog quality |
| Support | Repeated tickets/questions per journey | Support cost |
| Security | Policy violations and mis-scoped access grants | Effectiveness of guardrails |
| Satisfaction | Post-completion feedback | User perception and confidence |

### 13.1. Establishing a Baseline

Measure before rollout:

- Monthly frequency of the journey.
- Median and p90 lead time.
- Active time and wait time.
- Failure and rework rates.
- Frequency of asking the platform team for help.
- Valid owner metadata coverage.
- Satisfaction and confidence levels.

Use the same metric definitions before and after. If measurement methods change, document it clearly to avoid invalid comparisons.

### 13.2. Measuring Adoption in Context

A template with many runs does not guarantee successful production services. Measure the funnel from start, scaffold completion, build, deploy, to a service having an owner/docs/runbook. Distinguish repeat users returning because the workflow works well from users retrying due to errors.

### 13.3. Combining Quantitative and Qualitative Data

Metrics reveal what changed; interviews and follow-ups explain why. After the pilot, interview both users who finished quickly and those who abandoned the flow to identify failure modes and unmet needs.

## 14. Research Governance and Privacy

Developer surveys must be transparent in purpose and protect participants.

- State clearly that research is used to improve workflows, not to evaluate individual performance.
- Collect only necessary data.
- Never record secrets, tokens, customer data, or sensitive content.
- Anonymize/pseudonymize feedback when reporting.
- Restrict access to interview recordings/transcripts.
- Set retention and deletion timelines for research data.
- Obtain consent before recording audio/video or observing screens.
- Do not publish identifiable quotes without permission.
- Separate voluntary feedback from operational telemetry.

Portal telemetry must have appropriate notices, retention, and access policies. Never turn research analytics into an individual productivity surveillance tool.

### 14.1. Access Control and Security Review

If a journey involves creating repositories, provisioning secrets, deploying, or accessing cloud resources, involve security/IAM owners from the start. Define actors, scopes, approvals, audit events, and revocation mechanisms. Never let self-service experiences create a bypass around policy.

## 15. Priority Journey Selection Workshop

Host a workshop with representative developers, platform engineers, SREs, security, and engineering leads.

### Reference Agenda (90 Minutes)

| Duration | Activity | Output |
|---:|---|---|
| 0–10 min | Objectives and scope | Agreed research questions |
| 10–25 min | Share evidence | Verified pain points |
| 25–45 min | Journey mapping | As-is journey |
| 45–60 min | Root causes and dependencies | Root causes, blockers |
| 60–75 min | Scoring candidates | Scoreboard and hard constraints |
| 75–85 min | Select pilot | Journey, persona, scope |
| 85–90 min | Owners and next steps | Decision record |

### 15.1. Workshop Rules

- Every pain point must have evidence or be marked as a hypothesis.
- Separate problem statements from solution ideas.
- Record minority opinions and unresolved risks.
- Use silent scoring before discussion to reduce dominance by vocal participants.
- If scores tie, compare dependencies, risks, and measurability.
- Record the decision maker and the rationale.

### 15.2. Facilitating Multi-Team Workshops

Teams may have different workflows, runtimes, and maturity levels. Do not adopt the workflow of the team with the most attendees as the default standard. Before finalizing the journey:

- Compare shared steps with team-specific steps.
- Record exceptions by service type, environment, and policy.
- Separate shared platform issues from local workflow issues.
- Identify dependency owners when a step involves SCM, IAM, cloud, or security teams.
- Select a pilot that is representative yet narrow enough to measure and support.
- Explicitly document cases excluded from the pilot and how they will be revisited in the next cycle.

If teams disagree on priorities, return to evidence, frequency, impact, and hard constraints. You can select one shared journey as the foundation and keep specialized steps as extensions with clear owners.

## 16. Sample Research Brief and Decision Record

~~~yaml
research:
  name: developer-portal-journey-discovery
  objective: Identify the highest-value developer journey to improve
  scope:
    module: DEVOPS_BACKSTAGE
    journeys:
      - service-discovery
      - create-service
      - documentation-and-operations
      - deployment-status
  participants:
    personas:
      - application-developer
      - tech-lead
      - sre
      - platform-engineer
      - security-engineer
  methods:
    - interview
    - contextual-observation
    - survey
    - workflow-artifact-review
  evidence:
    - active-time
    - wait-time
    - failure-rate
    - rework
    - ownership-completeness
  privacy:
    collect_secrets: false
    pseudonymize_feedback: true
    retention_days: 90
decision:
  selected_journey: create-service
  rationale: "Illustrative value and feasibility assessment"
  pilot_owner: platform-team
  success_metrics:
    - first-deploy-lead-time
    - scaffold-success-rate
    - valid-owner-coverage
  hard_constraints:
    - least-privilege
    - approval-policy
    - auditability
~~~

This is a reference template, not a mandatory Backstage schema. Organizations can store decision records in work tracking systems or platform governance documentation.

## 17. Lab Exercise: Surveying and Selecting a Journey for the Backstage Portal

### Objectives

- Identify personas and stakeholders.
- Gather evidence from interviews, surveys, and workflow observations.
- Map the as-is journey and pinpoint pain points.
- Score multiple journey candidates.
- Select a pilot suited to Backstage capabilities.
- Define baselines, success metrics, and guardrails.

### Prerequisites

- A group of 3–5 people including platform engineers and representative developers.
- At least two different service groups for comparison.
- A recent service creation or incident handling workflow sample.
- Authorized access to review tickets/lead times.
- No secrets, customer data, or unnecessary personal information.
- A facilitator and a note-taker to record evidence.

### Practice A — Prepare Research

1. Select 2–3 journey candidates, such as finding an owner, creating a new service, or finding a runbook.
2. Write research questions for each journey.
3. Define personas, participant criteria, and methods.
4. Draft a neutral question guide.
5. Finalize feedback storage and retention timelines.

### Practice B — Interviews and Observation

1. Interview developers about the last time they completed the journey.
2. Ask for a walkthrough of real actions or redacted artifacts.
3. Record active time, wait time, tool switching, and rework.
4. Capture pain points using evidenced quotes/behaviors.
5. Flag unverified hypotheses.
6. Interview additional stakeholders on policies and dependencies.

### Practice C — Build Journey Map

1. Draw the trigger and outcome.
2. List each user action.
3. Record touchpoints, system owners, and backend processes.
4. Record wait times, failures, workarounds, and emotions.
5. Separate as-is from to-be.
6. Identify steps Backstage can support and steps requiring other integrations.

### Practice D — Prioritize

1. Choose criteria and weights before scoring.
2. Score each journey on impact, reach, time/cost, alignment, feasibility, evidence, and risk.
3. Flag hard constraints.
4. Build a dependency map.
5. Select one pilot journey and document the rationale.
6. Document unselected journeys and conditions for re-evaluation.

### Practice E — Define Pilot

1. Select the pilot team and owner.
2. Identify supporting Backstage capabilities.
3. Identify dependent systems.
4. Define success metrics and baseline.
5. Define security/permission guardrails.
6. Write failure paths, support paths, and a rollback/disable plan.
7. Set a post-pilot review date.

### Research Log

| Evidence | Source | Observation | Confidence level | Action |
|---|---|---|---|---|
| Active time | Walkthrough | Record actual measurements | High/medium/low | Verify |
| Wait time | Ticket/workflow | Record waiting duration | High/medium/low | Find dependency |
| Rework | Interview/PR | Record repeated steps | High/medium/low | Identify root cause |
| Ownership gap | Catalog sample | Record missing/wrong entity owners | High/medium/low | Assess metadata |
| Documentation gap | Search/interview | Record unfindable content | High/medium/low | Review TechDocs |
| Tool switching | Observation | Record number of tools switched across | High/medium/low | Map integration |

Do not fabricate numbers. Record the source, collection date, and sample scope.

## 18. Deliverables and Acceptance Criteria

| Deliverable | Acceptance criteria |
|---|---|
| Research brief | Includes objective, scope, personas, methods, and decision |
| Interview/survey guide | Neutral questions focusing on recent behavior |
| Evidence log | Includes source, timestamp, scope, and confidence |
| Persona/JTBD | Grounded in evidenced jobs and contexts |
| As-is journey map | Includes actions, touchpoints, wait times, pain points, and backend dependencies |
| Root-cause analysis | Separates symptoms, causes, and solutions |
| Prioritization matrix | Includes weights, ratings, hard constraints, and rationale |
| Selected journey | Includes persona, trigger, outcome, and owner |
| Backstage capability map | Capabilities mapped to specific pain points and dependencies |
| Pilot plan | Includes scope, metrics, baseline, guardrails, and failure paths |
| Decision record | Records decision, accountable owner, and rationale |

### 18.1. Non-Negotiable Conditions

- Do not choose a journey simply because it is easy to demo or a plugin already exists.
- Do not use a small survey to claim organization-wide representation.
- Do not treat a feature request as proof of a root cause.
- Do not bypass security/IAM approvals.
- Do not launch a pilot if baselines or outcomes cannot be measured.
- Do not treat portal visit counts as the final outcome.

## 19. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Starting from a plugin list | Feature-rich portal that fails to fix bottlenecks | Start from jobs and journeys |
| Interviewing only Backstage fans | Misses groups not using the portal | Select a diverse sample |
| Asking "do you want a template?" | Leads answers toward a preset solution | Ask about their last service creation |
| Measuring only active time | Overlooks approval and wait times | Measure active, wait, rework, and recovery |
| Drawing to-be ignoring policy | Pilot cannot be deployed in reality | Map approval/security dependencies |
| Scoring without clear weights | Ranking based on gut feel | Lock rubric and weights upfront |
| High score overrides hard risks | Selects an unsafe journey | Apply hard constraints before scoring |
| Measuring only portal adoption | Unknown whether outcomes improved | Measure end-to-end success and lead time |
| Relying only on qualitative feedback | Unknown prevalence | Combine surveys, analytics, and tickets |
| Relying only on analytics | Cannot understand why | Combine with interviews and observations |
| Collecting unnecessary PII/secrets | Privacy and trust risks | Data minimization, pseudonymization |
| Overly broad pilot | Hard to isolate causes and roll back | Pick one journey, one pilot group |
| Missing decision owner | No one accountable to adjust priorities | Decision record and accountable owner |

## 20. Self-Check Questions

1. Why is it necessary to survey needs before choosing plugins or Software Templates?
2. Distinguish between users, stakeholders, and approvers.
3. How do interviews, surveys, and contextual observations complement one another?
4. Why is the question "do you want a template?" leading?
5. How does a Job To Be Done differ from a solution request?
6. Which lanes should a journey map capture?
7. How does active time differ from wait time and rework?
8. How do you verify a root cause instead of stopping at a symptom?
9. Why are hard constraints needed before scoring?
10. When must weights and rating scales be finalized?
11. When are Software Catalog, Scaffolder, and TechDocs appropriate for a pain point?
12. Why should Backstage not replace IAM or CI/CD policies?
13. Which metrics prove a journey has improved?
14. How do you protect the privacy of research participants?
15. What evidence is required before accepting a pilot?

**Reference answers:** (1) To solve real jobs rather than maximizing feature count. (2) Users perform the work; stakeholders influence or care about results; approvers hold authority over decisions or permissions. (3) Interviews explain why, surveys measure prevalence, observations uncover real behaviors/workarounds. (4) It assumes a solution and limits responses. (5) A job describes desired progress; a solution request specifies an implementation. (6) Trigger, action, touchpoint, information, wait, pain point, backend process, policy, and outcome. (7) Active is hands-on work; wait is waiting time; rework is redoing tasks. (8) Use Five Whys alongside tickets, workflows, policies, and observations. (9) Because risk/permission blockers cannot be offset by high benefit scores. (10) Before scoring and viewing results. (11) Catalog for discoverability/ownership, Scaffolder for service creation, TechDocs for entity-linked docs. (12) IAM/CI/CD remain responsible for granting permissions and enforcing specialized policies. (13) Lead time, success rate, rework, wait time, ownership coverage, and support demand. (14) Data minimization, consent, pseudonymization, access control, and retention. (15) Research evidence, journey map, scoring, selected pilot, baseline, guardrails, and decision record.

---

**Operating principle:** prioritize journeys based on real jobs, evidence, and developer impact. Map both actions and wait times; separate causes from solutions; apply security and ownership hard constraints before ranking. Only launch a pilot with a clear owner, baseline, outcome metrics, dependency map, and failure paths.
