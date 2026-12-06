# Identifying User Segments and Their Jobs-to-be-Done

## 1. Why Must We Start with the Users of an Internal Developer Platform?

An **Internal Developer Platform (IDP)** is a product serving users across an engineering organization. It may provide a service catalog, service initialization templates, self-service APIs, deployment workflows, runtime environments, and guardrails. However, a list of features cannot answer the most important question: **who needs the platform, in what context, and what job are they trying to get done?**

For example, a platform team successfully launches a developer portal and adds a "Create Kubernetes namespace" button. If a developer's actual job is "create a service that can receive requests, is monitored, and deploys safely," that button only solves a single technical step. The developer still has to find a template, configure a pipeline, request permissions, register DNS, and ask someone else how to enable alerts. The feature exists, yet the *end-to-end job* remains incomplete.

For an IDP, product thinking leads to three interconnected questions:

1. **Who are the users?** Which groups interact directly with the platform, which groups are responsible for operating or approving, and which groups are affected by the outcomes?
2. **What job do they need to get done?** What event triggers the job, what is the expected outcome, and where are the current barriers?
3. **How do we know they have succeeded?** With what level of autonomy, time, reliability, and safety do users complete the task?

After this lesson, learners can map IDP user segments, write *Jobs-to-be-Done* (JTBD) statements, investigate current journeys, prioritize needs, and connect them to platform capabilities with measurable acceptance criteria.

## 2. Distinguishing Users, Internal Customers, and Stakeholders

An IDP user is not necessarily just an application developer writing application code. Each group interacts with different parts of the service lifecycle and has a different definition of "success."

| Group | Typical Goal | Jobs to Get Done | Common Obstacles |
| --- | --- | --- | --- |
| **Service-owning developer** | Deliver valuable changes to runtime environments | Create services, run tests, provision dependencies, deploy, view logs, and troubleshoot errors | Having to stitch together multiple systems, ticket dependencies, and tribal knowledge |
| **New team member** | Contribute their first change | Find the right repository, documentation, environment, permissions, and deployment path | Not knowing where to start; documentation diverges from reality |
| **Tech lead / system owner** | Keep services consistent and maintainable | Choose standard structures, define owners, control changes and upgrades | Hard to detect configuration drift across multiple services |
| **SRE / on-call responder** | Detect and recover from incidents quickly | Find owners, dashboards, runbooks, recent changes, and remediation actions | Missing metadata, alerts, and connected investigation paths |
| **Platform engineer** | Provide reusable infrastructure capabilities | Build and maintain templates, APIs, pipelines, policies; track self-service errors | Repeated custom requests, heavy manual support, hard to know who uses what |
| **Security / compliance** | Consistently reduce risk | Define controls, review evidence, handle exceptions, and maintain traceability | Late checks, scattered configurations, lack of visibility into exception lifecycles |
| **Engineering manager / technical leadership** | Improve delivery effectiveness and optimize costs | See bottlenecks, platform usage, and improvement outcomes | Having tool counts without metrics on user outcomes |

These are **hypothetical groups to start discovery**, not a fixed list for every organization. A company may also need data engineers, ML engineers, QA, mobile engineers, or implementation partners depending on its product types and operating model.

### 2.1. Three Roles to Separate

- **Direct user:** performs actions on the portal, CLI, API, pipeline, or catalog. Example: a developer creating a service themselves.
- **Contributor / gatekeeper:** provides capabilities, approves exceptions, or enforces policies. Example: SRE defining observability standards; security defining access boundaries.
- **Beneficiary / sponsor:** cares about overall effectiveness, cost, and risk. Example: an engineering manager deciding whether to invest in a golden path.

One person may hold multiple roles. A platform engineer is both a product builder and a user of the platform's own resource provisioning APIs. During interviews, you must identify **which role the person is speaking from**.

### 2.2. Segmenting by Work Context, Not Just Job Title

The job title "backend developer" is not enough to explain needs. Two developers with the same title can have very different experiences if one just joined the team while the other is on-call for a service handling sensitive data. Useful segmentation axes include:

| Segmentation Axis | Discovery Question | Impact on Platform Experience |
| --- | --- | --- |
| Familiarity | Is the user performing this task for the first time or daily? | Step-by-step guidance vs. high-speed CLI/API; explanatory error messages |
| Lifecycle stage | Initializing, developing, operating, migrating, or decommissioning a service? | Different entry points, tools, and required data access |
| Workload type | HTTP API, background worker, event consumer, batch, or data/ML? | Different templates, operational contracts, and scaling requirements |
| Risk level | Experimental service or system with strict compliance requirements? | Different safe defaults, policies, approvals, and audits |
| Team autonomy | Does the team self-manage infrastructure or rely on the platform team for support? | Depth of self-service, responsibility boundaries, and support paths |
| Task frequency | Done every day or a few times a year? | Optimize for fast execution vs. discoverability and error prevention |

When segmenting, keep only the axes that **change user needs or design decisions**. If two groups share the same conditions, obstacles, and success criteria, merge them to avoid creating too many personas that do not help with prioritization.

## 3. Finding "Jobs-to-be-Done" Using the JTBD Framework

**Jobs-to-be-Done (JTBD)** describes the progress a user wants to make in a specific context. It helps the platform team understand the goal behind a feature request.

Distinguish three levels:

| Level | Example | Meaning |
| --- | --- | --- |
| Solution request | "I need a create database button in the portal." | One way a user envisions a solution |
| Technical task | "Provision a PostgreSQL instance and connection details." | A single step to execute |
| End-to-end job | "When starting a stateful feature, I want a secure, connected, and monitored data store so I can test and deploy without waiting for manual provisioning." | The outcome the user actually wants to achieve |

A clear JTBD statement follows this structure:

> **When** [situation/trigger], **I want to** [progress to achieve], **so I can** [valuable outcome].

Examples suited to an IDP:

- **Service initialization:** "When the team starts a new API, I want an organization-standard service running in a test environment, so I can focus on writing business logic right away."
- **Resource provisioning:** "When a service needs an event queue, I want to request the resource with appropriate limits, permissions, and connection configuration, so I can run integration tests without going through multiple ticket handoffs."
- **Deployment:** "When a change passes checks, I want to deploy and track the result through a traceable workflow, so I can release safely with a clear rollback path."
- **Incident handling:** "When receiving an alert on-call, I want to quickly see the owner, recent changes, and operational signals, so I can isolate the root cause and restore the service."
- **Auditing:** "When needing to prove a workload complies with policy, I want to retrieve configurations and change history with clear provenance, so I can verify compliance without manually collecting data across multiple systems."

### 3.1. Three Dimensions of a Job

When digging deeper, examine all three:

1. **Functional:** what does the user need to finish, with what inputs and outputs?
2. **Emotional:** at which step does the user need less anxiety, fewer interruptions, or more confidence?
3. **Social / collaborative:** who needs to know, coordinate, trust, or accept the outcome?

For instance, "deploy safely" includes running the pipeline successfully (functional), trusting that rollback is possible (emotional), and having evidence for both the on-call responder and the approver (collaborative).

**Note:** A JTBD is not synonymous with a UI user story. A user story like "As a developer, I want to see a Deploy button" may be useful when implementing a feature, but stopping there makes it easy for the platform team to optimize a single screen while the outcome "safely ship changes to the target environment" remains unachieved.

### 3.2. Core Jobs, Supporting Steps, and Responsibility Boundaries

A large job usually involves multiple steps: discovering how to proceed, preparing permissions, configuring, executing, verifying outcomes, monitoring, and handling exceptions. For example, "create and bring a new service to a test environment" can be broken down into:

```mermaid
flowchart TD
    A[Choose appropriate service type and standards] --> B[Initialize source code and owner]
    B --> C[Provision environment, secrets, and dependencies]
    C --> D[Run build, tests, and policy checks]
    D --> E[Deploy]
    E --> F[Verify endpoints, logs, and alerts]
    F --> G{Meets readiness criteria?}
    G -->|Yes| H[Hand over to owning team]
    G -->|No| I[Diagnose, fix, or roll back]
    I --> D
```

An IDP can automate some steps, standardize others, and provide a guided path for the rest. The goal is a **seamless job experience**, not necessarily hiding every underlying system behind a single interface.

## 4. Discovering Real Needs Instead of Guessing from the Platform Team's Perspective

A strong discovery program combines **qualitative evidence** (motivations, barriers, context) and **quantitative evidence** (frequency, duration, errors, drop-off points). Isolated conversations asking "what features do you want?" easily lead to a fragmented list of requests.

### 4.1. Prepare a Clear Hypothesis

Example: "Teams creating new services are slowed down mainly because they have to coordinate across multiple groups to obtain environments and access permissions."

From this hypothesis, plan participant recruitment with sufficient diversity: someone who recently created a service, someone who does it frequently, someone new, someone who experienced failures, someone responsible for approving/provisioning resources, and someone currently on-call. The number of interviews depends on diversity and the data collected; there is no fixed number that guarantees representativeness.

### 4.2. Observe a Recently Completed Job

Ask based on **real events**, not just impressions:

1. When was the last time you created or deployed a service? Why did the job come up?
2. Where did you start? Which pages, tools, or documents did you open?
3. At which step did you have to stop to ask someone else, request permissions, or wait on a ticket?
4. Were there any steps you skipped, did manually, or handled with a personal script? Why?
5. When did you consider the job finished? How did you verify it?
6. Did any error or exception force you to change paths? Who helped resolve it?
7. Next time you do this, what needs to be easier, faster, or more reliable?

Interviewers should ask to walk through pull requests, tickets, pipeline logs, documentation, or operational screens **when permitted**, while stripping out sensitive data. Do not ask participants to provide secrets, tokens, or production data. Document actual events and handoff counts across teams rather than only recording opinions like "the pipeline is hard to use."

### 4.3. Triangulate Across Multiple Evidence Sources

| Source | What It Reveals | Limitations to Note |
| --- | --- | --- |
| Event-based interviews | Goals, rationale for choices, less visible obstacles | Participants may misremember timings and sequences |
| Task observation / shadowing | Actual steps, context switches, workarounds | Behavior may change while being observed |
| Tickets and support channels | Recurring request types, wait times, escalation points | Misses users who gave up or solved things on their own |
| Portal/API/pipeline telemetry | Action funnels, success rates, durations, common errors | Does not explain motivation or satisfaction on its own |
| Repositories, catalogs, and inventory | Service scale, owner/template/policy coverage | Missing or stale metadata can skew conclusions |
| Short post-task surveys | Usability and friction while the experience is still fresh | Prone to respondent bias |

For example, data shows a template is rarely used. Interviews are needed to determine whether the template fails to fit the workload, is hard to find, lacks permissions, or users simply have no need for it yet. **Low click counts do not automatically mean low value.**

### 4.4. Record Assumptions and Confidence Levels

Each finding should include: user segment, situation, need statement, evidence (e.g., interview sessions or ticket clusters), observed frequency, impact, and unknowns. Distinguish:

- **Observation:** "In observed sessions, participants opened three systems to determine database permissions."
- **Interpretation:** "Users lack a clear path to request and track permissions."
- **Solution hypothesis:** "A self-service API with progress notifications could reduce context switching."

Separating these three layers prevents turning a technical choice into a "validated need."

## 5. Mapping User Journeys and Bottlenecks

A *user journey* describes the actual sequence of steps to complete a JTBD, including tools outside the IDP, manual actions, and human helpers. Do not draw only portal screens: users care about the outcome of the entire journey.

Example for the JTBD "create and deploy a new API to a test environment":

| Stage | User Actions | Potential Bottlenecks | Expected Outcome from the IDP |
| --- | --- | --- | --- |
| Discover | Find suitable template, operational requirements, and owner | Not knowing which standards are still supported | Service catalog and guidance by workload type |
| Initialize | Create repository, boilerplate code, CI | Copying configs from old services, missing metadata | Versioned templates, owner registration, and default configurations |
| Provision dependencies | Request namespace, database, secrets, permissions | Tickets routed across multiple teams, no visibility into progress | Guardrailed self-service API with clear request status |
| Validate | Run build/test/security checks | Late feedback, cryptic error messages | Consistent checks, actionable errors |
| Deploy | Push build to environment | Divergent pipelines, hard to identify failed steps | Traceable deployment golden path with rollback capability |
| Verify | Check endpoints, metrics, logs, alerts | Missing dashboards or unconfigured alerts | Pre-linked operational signals and readiness criteria |

For each step, record at least six attributes: **actor, inputs, action, dependent system or person, duration/obstacles, completion evidence**. Explicitly note ownership handoffs: which system or team is responsible when a resource request is rejected or a pipeline fails?

### 5.1. Do Not Neglect Post-Deployment Journeys

Many IDPs are well designed for initialization but deliver poor value in day-to-day operations. Additional journeys to investigate include:

- **Configuration changes:** update configuration safely, understand impact, and recover if errors occur.
- **Incidents:** from alert to owner, runbook, dashboard, deployment history, and remediation actions.
- **Upgrades:** migrate runtime/template/policy versions and detect compatibility issues.
- **Handover:** change ownership when a team or service shifts responsibility.
- **Decommissioning:** disable deployments, revoke permissions/resources, update the catalog, and retain appropriate evidence.

Discovery findings do not necessarily lead to a new portal. In some cases, an existing CLI works effectively and the real issue is access permissions, missing guidance, or lack of status tracking.

## 6. From User Segments to Actionable JTBDs

A useful needs map connects **segment + situation + outcome + evidence + platform capability**. Illustrative example:

| Segment and Situation | Priority JTBD to Investigate | Success Signals | Supporting IDP Capabilities |
| --- | --- | --- | --- |
| Developer starting a new API | Have a compliant service running in a test environment | Process completion; complete owner, checks, and dashboards | Software templates, service catalog, standard pipeline |
| Developer adding a data dependency | Obtain the resource and secure connection matching needs | Time from request to usable state; fewer support requests | Resource API, policy, secret integration, quota |
| Tech lead managing multiple services | Know which services have drifted and need upgrades | Percentage of services with accurate owner and metadata; ability to find and remediate drift | Catalog, scorecards, template updates |
| SRE handling an alert | Quickly identify error scope and responsible owner | Investigation time; instances missing owner/runbook | Catalog linking telemetry, changelogs, runbooks |
| Security reviewing compliance | Have trustworthy policy evidence and exception history | Percentage of configs checked, completeness of audit trail | Policy as code, role-based permissions, exception reports |

**Distinguish capability from tool:** "guardrailed database provisioning" is a capability; it can be implemented via portal, CLI, API, or a combination. Choose the interface based on usage context: newcomers need discovery and guidance, while bulk operators need automation.

### 6.1. Example of a Complete JTBD Profile

The platform team can store a need profile as structured text. The following example is an **illustrative discovery document**, not a mandatory schema for an IDP product:

```yaml
job_id: provision-managed-database
user_segment: "Service-owning developer needing data storage"
trigger: "New service requires a database in a test environment"
desired_outcome: >
  Have an operational database with appropriate resource limits,
  secure connectivity, and visibility into status tracking.
current_workaround:
  - "Submit a ticket requesting database provisioning"
  - "Send direct messages to ask for progress and connection details"
success_criteria:
  - "User knows which step the request is currently in"
  - "Resource and connection permissions are verified working"
  - "Owner, usage limits, and troubleshooting guidance are available"
guardrails:
  - "Verify permissions based on workload identity"
  - "Apply default quotas and security policies"
  - "Record audit trail of provisioning, changes, and revocation"
evidence_to_collect:
  - "Completion time of the current task"
  - "Frequency of rejected requests or manual support interventions"
unknowns:
  - "Proportion of cases requiring custom configurations"
```

When analyzing the `unknowns` field, two distinct needs may emerge: the majority want instant standard configurations; a minority need custom configurations and approvals. The two needs should have a **standard path** and a **clear exception path**, rather than forcing everyone to wait like the most complex case.

## 7. Prioritizing Segments and Defining the Golden Path

An IDP rarely solves every need from day one. Prioritize jobs that are both common and painful, and that can be improved with reusable capabilities. Do not treat "the group making the loudest requests" as automatically having the highest value.

### 7.1. A Practical Prioritization Method

Evaluate each JTBD against the following criteria:

| Criterion | Diagnostic Question |
| --- | --- |
| **Frequency / reach** | How many teams encounter this job, and how often? |
| **Friction severity** | How much waiting, error, context switching, cost, or risk does it cause? |
| **Value when solved** | Does it help teams ship changes to environments, reduce incidents, or fulfill critical obligations? |
| **Standardizability** | Can a reusable safe path be created for multiple teams, or is each case highly bespoke? |
| **Feasibility** | What dependencies, operational costs, and skills are required? |

You can use a qualitative low/medium/high scale or score 1–5 and discuss; scores only make decisions transparent. **Mandatory safety, security, or regulatory requirements** must be treated as constraints, not ignored merely because they occur infrequently.

Illustrative example, not yet based on organizational metrics:

| JTBD | Reach | Pain | Standardizability | Next Discovery Choice |
| --- | --- | --- | --- | --- |
| Create a new HTTP API | High | High | High | Pilot the first golden path |
| Provision a test environment | High | High | Medium–high | Investigate automation boundaries and permissions |
| Configure a special GPU workload | Low | High | Low | Design a clear exception request path |
| Find owner during an incident | Medium–high | High | High | Improve catalog metadata and observability links |

### 7.2. A Golden Path Must Solve a Complete Job

A **golden path** is a supported, streamlined path with safe defaults for completing a common class of work. For example, for an HTTP API: select template → register owner → create repository → run checks → provision test environment → deploy → view dashboard. A good golden path needs:

- **Clear entry point:** know when the path is appropriate and what scope it supports.
- **Sensible defaults:** CI, logging, metrics, least-privilege permissions, and owner metadata preconfigured where appropriate.
- **Actionable feedback:** report the failing step, likely cause, and where to get support.
- **Extensibility:** users can apply valid configurations or submit exceptions with transparent status visibility.
- **Clear accountability:** the platform team owns the golden path contract; the service team owns the code and service operations as agreed.

Do not turn a golden path into a rigid mandate for every workload. If it fails to meet a validated need, record the case to improve the path or provide a controlled alternative. A "standard" path that causes excessive manual work will drive development teams to bypass the system.

## 8. Turning JTBDs into Verifiable Product Requirements

Once a need is selected, move from "we need self-service" to an **experience contract**: who is allowed to request, with what inputs, what policies are checked, what outputs are returned, and how errors are handled.

For example, for the job "provision a test database," a capability specification might include:

| Component | Question to Answer |
| --- | --- |
| Preconditions | The user owns a registered service and has permission to create resources in the target environment |
| Inputs | Service, environment, database type, allowed resource tier, duration or retention policy |
| Automated handling | Check permissions, quotas, policies; provision; record owner and outcome; provide secure secret reference mechanism |
| Outputs | Request ID, status, created resource, connection verification method, monitoring links, and support documentation |
| On failure | Contextual error message; safe retry capability; no orphaned resources lacking traceability |
| Exceptions | Request workflow with justification, approving owner, and decision status |
| Accountability | Platform team is accountable for provisioning capability; service team is accountable for policy-compliant usage |

An asynchronous API can return a `request_id` so users can track progress; the portal, CLI, and automation can all share the same contract. There is no need to force every action into a graphical interface.

### 8.1. Write Outcome-Based Acceptance Criteria

Avoid criteria like "has a create database form" or "has guide documentation" when they do not prove the JTBD is solved. Instead, verify:

- Can a user from the target group complete the task independently under realistic permissions and test data conditions?
- Do they know when the request succeeds, fails, or requires approval?
- Does the result include complete owner metadata, policies, and required observability links?
- Do failure, duplicate provisioning, recreation, and revocation scenarios behave clearly?
- Can the user get contextual support without having to guess which team is responsible?

These questions connect user experience with operational reliability. Self-service delivers lasting value only when it reduces both developer time and the platform team's support burden and risk.

## 9. Measuring Outcomes by Job and by User Segment

Measuring the number of service catalog entries, portal clicks, or templates created shows platform *activity*, but is insufficient to validate value. Combine task, experience, usage, and safety metrics.

| Question | Reference Metric | How to Interpret |
| --- | --- | --- |
| Did users finish the job? | **Task completion rate** = completed tasks / valid started tasks | Clearly define "started" and "completed," and exclude invalid test requests |
| How long did it take? | **Time to first successful deploy** from initialization start to verified successful deploy | Track percentiles (e.g., P50, P90) and segment by workload type |
| Where were they blocked? | Approval/provisioning wait time; percentage of tasks requiring manual support | Separate system processing time from human wait time |
| Are users adopting the path? | Percentage of eligible new services using the golden path | Consider alongside path coverage; do not force valid exceptions into the denominator |
| Do they trust the path? | Post-task ease rating, abandonment reasons, sampled interviews | Combine responses with actual behavior; avoid interpreting a single score in isolation |
| Does it increase operational risk? | Provisioning failure rate, policy violation configurations, overdue exception requests | Measure alongside speed metrics to catch unintended trade-offs |
| Did platform load decrease? | Repeat tickets per task, support hours, manual operation errors | Avoid hiding burden shifted from the platform team to another team |

For example: if initialization time drops but the rate of services missing owners or alerts rises, that improvement is not sustainable. Conversely, if speed does not increase but support inquiries drop sharply, that can still be significant progress.

### 9.1. Designing Reliable Measurements

For before/after comparisons, clearly define the **start point**, **end point**, **eligible group**, and **data sources**. Record a baseline before releasing changes whenever possible, and capture context such as service count, workload types, complexity, and concurrent organizational changes.

Track both success rates and abandonment. A pipeline that only measures successful deployments misses people who could not obtain permissions to start. Segmenting metrics by newcomer/experienced user, template, and risk level prevents averages from looking good while one group is left behind.

Delivery metrics such as deployment frequency and change lead time can also provide context, but they are influenced by architecture, ways of working, and business requirements. Do not attribute all fluctuations in them solely to the IDP.

## 10. End-to-End Example: From Need Discovery to First Release

Suppose an organization has multiple application teams and is investigating creating a new HTTP API. This is a **hypothetical practice scenario**, not representative of a specific system.

**Step 1 — Observation.** Developers describe copying an old repository, asking for CI/CD documentation, submitting tickets for environment provisioning, and wiring up dashboards themselves. Teams with personal scripts move faster, but outputs lack consistency. The real need has not yet been expressed as a single feature.

**Step 2 — Define segment and JTBD.** Primary users are developers creating and owning APIs; tech leads care about architectural standards; SREs need operational signals; security sets guardrails. Core JTBD:

> When the team starts a new HTTP API, I want an organization-standard service that runs and is observable in a test environment, so I can start developing business logic without manually assembling platform steps.

**Step 3 — Set MVP boundaries.** The first golden path supports only one HTTP API type, one test environment, and one common set of dependencies. Other workloads are guided to currently supported paths or the exception workflow. This scope allows validating end-to-end value before expanding template count.

**Step 4 — Define outputs.** An authorized user can create a repository from the template, see the service in the catalog with its owner, run mandatory checks, deploy successfully, and open dashboards/logs via preconfigured links. On failure, the system points out the step to fix or the support contact.

**Step 5 — Observed trial.** Invite representative newcomers and experienced users to perform the real task in a test environment; record duration, help requests, errors, points where they fall back to old scripts, confidence levels, and policy completeness. Compare against a baseline with the same task definition. Expand only when the end-to-end job is demonstrably smoother and safer.

Key takeaway: a template that generates a repository in seconds does not prove success on its own; the entire journey to a **running, owned, and observable service** is the true JTBD outcome.

## 11. Common Mistakes When Identifying Needs

| Mistake | Consequence | How to Adjust |
| --- | --- | --- |
| Lumping everyone into a single "developer" persona | Mixes experiences of newcomers, on-call responders, and automation users | Segment by situation, frequency, responsibility, and risk level |
| Asking "what feature do you want?" and building a backlog | Easily prioritizes the loudest proposed solutions | Investigate recent jobs, reasons, and outcomes before choosing features |
| Asking only current portal users | Misses people who lack access or gave up | Include CLI/API users, ticket submitters, and non-users |
| Treating self-service as removing all approvals | Increases risk and responsibility conflicts | Automate standard cases; clarify policies, quotas, and exception workflows |
| Optimizing day one while forgetting day two | Services are easy to create but hard to operate, upgrade, or decommission | Discover the full lifecycle, especially incidents and changes |
| Measuring clicks or template counts as final value | Features are launched while jobs still require support | Measure task completion, duration, errors, autonomy, and safety |
| Treating interview results as absolute proof | Choices are skewed by small samples and inaccurate memory | Triangulate with behavior, tickets, telemetry, and other user groups |
| Treating every exception as user error | Dev teams work around the system and lose trust in the platform | Classify valid exceptions, track causes, and improve the golden path |

## 12. Minimum Outputs After a Discovery Cycle

Before designing the IDP backlog, the platform team should produce a package sufficient for stakeholders to verify assumptions together:

1. **User segment map:** segments, usage contexts, permissions, responsibilities, and impact of each group.
2. **Evidence-backed JTBD list:** triggers, desired outcomes, obstacles, frequency, observation sources, and unknowns.
3. **Current journey:** steps, tools, handoffs, wait times, errors, and workarounds.
4. **Prioritized opportunity list:** selection rationale, supported scope, safety conditions, dependencies, and exceptions.
5. **Experiment hypothesis:** minimum golden path, acceptance criteria, baseline, outcome metrics, and evaluation cohort.

### Self-Check Questions

- If you remove specific tool names from a request, can you still describe the job and outcome the user wants?
- Do a new user and an experienced operator follow the same journey? Which differences warrant dedicated design?
- Which parts of the job should be automated, which should be guided, and which cases must go through controls?
- If portal adoption increases while support tickets do not decrease, what hypotheses need verification?
- How do you know a golden path both saves developer time and maintains security and operability standards?

**Practice exercise:** Choose a real job in your organization, such as "create a new service," "add a queue," or "identify the owner during an incident." Pick two user segments with different contexts; write one JTBD for each, map the current journey, document three evidence-backed bottlenecks, and propose one small experiment along with two outcome metrics and one safety metric. The exercise is complete when every proposal traces back to **user, situation, job, and evidence**.

For the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** product, this needs map serves as the input for selecting the service catalog, software templates, self-service APIs, policies, and platform operating model. The quality of an IDP is judged by how completely, independently, reliably, and safely specific user groups accomplish their jobs within agreed guardrails.
