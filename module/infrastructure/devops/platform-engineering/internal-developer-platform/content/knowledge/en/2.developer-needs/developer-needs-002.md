# Investigating the Journey from Project Creation to Operations and Service Decommissioning

## 1. Viewing the Internal Developer Platform Across the Full Service Lifecycle

An **Internal Developer Platform (IDP)** is an internal product that helps development teams create services, provision resources, and deploy through standard paths while maintaining security, reliability, and operability requirements. To design a useful IDP, the platform team must understand the **actual journey** a service goes through: from the moment a product team decides to build a capability until the service is decommissioned and related resources are reclaimed.

An experience that "creates a project in one minute" does not guarantee a good developer experience. A service may be created quickly but then take days to get an environment, leave no one knowing who owns alerts, require support for every deployment, or become impossible to decommission because data dependencies are unclear. These obstacles usually sit **between** multiple tools and multiple teams, not just inside the portal UI.

*Journey research* answers four questions:

1. **What job is the user trying to get done at each point in time?** For example: getting the first API running, handling an incident, or reclaiming resources after replacing a service.
2. **Which steps and systems do they actually go through?** For example: service catalog, repository, tickets, CI/CD, cloud console, dashboards, support chat.
3. **Where do waiting, errors, context switching, or loss of autonomy occur?** Who makes decisions, and what evidence confirms completion?
4. **How should the IDP's standard path change the journey?** Which capabilities should be standardized, self-service, automated, guided, or retain an explicit approval workflow?

The expected outcome of this lesson is an **evidence-backed end-to-end journey map**, linked to IDP improvement opportunities, responsibility boundaries, and outcome metrics.

## 2. Defining the Units of Investigation: Project, Service, and Lifecycle

Before interviewing, align on definitions to avoid measuring the wrong thing:

| Concept | Meaning in Research | Example |
| --- | --- | --- |
| **Project** | An effort or body of work to deliver value, which may produce multiple components | Project to build an order processing workflow |
| **Service** | A software unit with a lifecycle, owner, dependencies, and operational characteristics | `order-api` receiving requests and returning responses |
| **Workload** | An execution unit in a given environment | HTTP API deployment, worker, batch job |
| **Environment** | A runtime context with specific permissions, data, reliability, and policies | Development, staging, production |
| **Dependent resource** | Infrastructure and services used by a workload | Database, queue, secret, storage, DNS |
| **Owner** | The person or team responsible for defining and maintaining the lifecycle | Payments team owns `payment-api` |

A project can contain multiple services; a service runs in multiple environments; an environment uses multiple resources. Do not equate "create repository" with "create an operationally ready service," or "delete deployment" with "fully decommission a service."

### 2.1. Stages to Investigate

You can use the following lifecycle map as a starting framework. This is a **discovery model**, not a rule that every service must pass through steps in a single fixed order.

```mermaid
flowchart TD
    A[Need arises and build approach chosen] --> B[Initialize project, repository, and register owner]
    B --> C[Provision environment, permissions, and dependent resources]
    C --> D[Develop, test, and integrate]
    D --> E[Deploy and verify readiness]
    E --> F[Operate, observe, and respond to incidents]
    F --> G[Change, upgrade, and scale]
    G --> F
    F --> H{Service still needed?}
    H -->|Yes| F
    H -->|No| I[Stop receiving traffic and handle dependencies]
    I --> J[Archive, reclaim resources, and close records]
```

In practice, the lifecycle has many branches: experiments canceled early; services transferred to another team; services migrated across regions; an application split into multiple services; emergency incidents leading to rollbacks; or data retained after a system stops running. Therefore, the map must capture both **common flows** and **important exception branches**.

### 2.2. Defining Journey Start and End Points

Express scope as observable events:

- **Start of initialization investigation:** when a team has decided a new service is needed and begins looking for how to create it.
- **End of initialization:** when the first workload runs successfully in the target environment, with an owner and minimal operational signals, not merely when the repository is created.
- **Start of a change cycle:** when the team starts a defined change, such as updating a runtime or adjusting configuration.
- **End of a change cycle:** when the change is applied or rolled back and system health is confirmed.
- **Start of decommissioning:** when an approved decision is made to stop providing the capability and plan dependency handling.
- **End of decommissioning:** when traffic has been shifted or stopped, data has been handled per policy, appropriate resources and permissions have been revoked, catalog/inventory reflects the final state, and evidence is stored.

These definitions allow measuring duration without hiding waiting steps before or after IDP usage.

## 3. Planning Investigation Around Real Work

**Do not start by asking "What button do you want in the portal?"** Start from a real job the participant has performed and identify the context, goal, and actual actions.

### 3.1. Selecting Segments and Cases to Investigate

A research round should have intentional diversity across two dimensions:

| Dimension | Cases to Include | Why It Matters |
| --- | --- | --- |
| Users | New developer, experienced developer, tech lead, SRE/on-call, platform engineer, security or data owner when relevant | Each role sees different parts of the journey and has different success conditions |
| Lifecycle | Recent service creation, frequent deployment, operations with incidents, upgrades/migrations, service decommissioning or resource reclamation | Avoids day-one bias and neglecting operational responsibilities |
| Workloads | APIs, background workers, event consumers, batch jobs, and other types with real value | Tests the limits of templates and golden paths |
| Risk | Experiments, internal services, services processing sensitive data, or high-reliability systems | Reveals differences in policies, permissions, and approvals |
| Platform usage | Portal users, CLI/API users, personal script users, ticket-heavy users, drop-offs | Captures people not yet getting value from the IDP |

No fixed interviewee count fits every organization. Start with a small group representing diverse experiences, then add more until key barriers are clear or an unrepresented group emerges. Document the sampling method; **a handful of interviews does not automatically represent the entire company**.

### 3.2. Preparing Evidence Before Observation

With proper authorization and access limits, triangulate with:

- Tickets for environment creation, permission requests, database provisioning, DNS, certificates, or secrets.
- Pull requests and commits related to templates, pipelines, and deployment configurations.
- CI/CD logs, deployment history, and provisioning API request states.
- Dashboards, alerts, runbooks, incident records, and post-incident reviews.
- Service catalog, owner metadata, dependency relationships, and resource reports.
- Decommissioning procedures, data retention/deletion decisions, and revocation evidence.

When observing, **do not collect tokens, private keys, secrets, or customer data**. Record timestamps, statuses, error types, and action steps; for sensitive logs, use anonymized identifiers or aggregated data in accordance with organizational rules.

### 3.3. Event-Based Question Set

An interview can begin with: "Walk me through the last time you did this, from when the need came up to when you confirmed it was done." Then probe deeper:

1. What triggered the work? Who decided to do it, and how urgent was it?
2. What was the first step? Where did you look for guidance, templates, owner info, or tools?
3. Which systems did you use? Did you have to copy information between tools?
4. At which step did you have to wait or ask someone else? Was the wait due to missing permissions, pending approval, or system processing?
5. What error messages did you encounter? How did you resolve them? Did you fall back to an informal workaround?
6. What evidence convinced you the job was complete and the system was safe to use?
7. After handover, who took responsibility for monitoring, upgrades, recovery, and costs?
8. If the system is no longer needed, who can shut it down? What dependencies make that hard?

Questions should be anchored to a specific recent task rather than asking participants to imagine ideal features.

## 4. Techniques for Recording the Current Journey (*As-Is Journey*)

A useful journey map must describe what users **actually do**, including steps outside the platform team's scope. For each stage, record these fields:

| Field to Record | Question | Example |
| --- | --- | --- |
| Trigger | What starts this step? | Need a new API for a feature |
| People & accountability | Who executes it, and who is ultimately accountable? | Developer creates service, tech lead confirms owner |
| Action | What does the user do in practice? | Copy an old repository, edit pipeline, open a ticket |
| Touchpoint | Which system or channel is used? | Git, portal, chat, service desk, cloud console |
| Inputs/outputs | What is needed and how do they know it's done? | Owner metadata, endpoint URL, dashboard |
| Time | Execution time, wait time, rework time? | Ticket wait longer than configuration time |
| Pain points / risks | Getting stuck, unclear permissions, error-prone steps? | Cannot identify who provisions secrets |
| Evidence | From observation, logs, tickets, or interviews? | Corresponding log timestamps and tickets |
| Sentiment | Is the user confident, confused, or anxious? | Hesitant to deploy because rollback is unclear |

Distinguish **active execution time**, **wait time**, **rework time**, and **approval wait time**. If a process takes 2 days while hands-on work is only 20 minutes, improvements focused solely on automating the task may fail to resolve the bottleneck.

### 4.1. Separating Frontstage Flow and Backstage Processes

A developer may see only a "Request environment" button, while behind the scenes there are policy checks, quota allocation, cloud project creation, IAM grants, network setup, namespace creation, cost tracking tags, and result notifications. This is where a **service blueprint** with swimlanes helps:

```mermaid
flowchart LR
    A[Developer: request environment] --> B[Portal or CLI: validate inputs]
    B --> C[Self-service API: create request_id]
    C --> D[Policy and quota: check]
    D --> E{Eligible?}
    E -->|Yes| F[Provisioner: create resources]
    E -->|Exception| G[Review and approval workflow]
    G -->|Approved| F
    G -->|Rejected| H[Notify reason and next options]
    F --> I[Catalog, telemetry, and audit: update]
    I --> J[Developer: verify result]
```

When building the blueprint, each backstage step needs a responsible system, an error owner, an output contract, and handling for partial completion. A good experience requires users to **see meaningful progress** and know what to do when a request is rejected or fails.

## 5. Initialization Stage: From Idea to Owned Service

At the initial stage, developers need to identify the right service type and initialize the necessary components. The starting point may be a business requirement, a new integration event, or the need to extract functionality from an existing system.

### 5.1. Jobs Users Want to Get Done

> When starting to build a new feature that needs its own service, I want to find the right supported path and create a service foundation with a clear owner, so the team can develop without guessing operational standards.

Investigate these actions:

| Step | Discovery Question | Signs of Poor Experience |
| --- | --- | --- |
| Find right standard | How do users decide between API, worker, or batch? | Asking in chat, searching multiple outdated docs, copying incompatible services |
| Choose template | Which template is recommended, and does it have version, owner, and support history? | Unclear which template is still active; template misses required checks |
| Create repository | How are naming, access permissions, structure, and pipelines initialized? | Creating components manually one by one or editing multiple places repeatedly |
| Register in service catalog | What owner, team, runtime, criticality, and link metadata are recorded? | Repository exists but nobody can find the service or owner |
| Verify outcome | Can users run tests, access docs, and know the next step? | "Created successfully" yet no idea how to deploy |

### 5.2. Expected Stage Outputs

The output is not just a repository. A properly initialized service typically has: a consistent identifier, an owner, run instructions, a supported template or baseline, working initial checks, a known pipeline location, and instructions for requesting environments. Specific requirements vary by workload, but must be clear before the user clicks create.

**Discovery test:** ask a newcomer to create a service based on a prepared mock requirement. Observe where they look for guidance, whether they understand the options, whether they hit permission denials, and when they consider the task finished. Do not guide them if the goal is to measure self-discoverability.

## 6. Resource Provisioning Stage: Guardrailed Self-Service

A new service often needs environments, databases, queues, storage, secrets, identities, networking, or DNS. Typically, developers know they need a dependency but do not know who can provision it, which permissions apply, or how to check status.

### 6.1. The Job and Journey Branches

> When a service needs a resource to run in an authorized environment, I want to request the appropriate resource and see its result and protection status, so I can continue development without relying on hard-to-trace manual exchanges.

Document three branches:

1. **Standard path:** request falls within quota and policy, is automatically provisioned, and returns a verifiable result.
2. **Valid rejection path:** information is wrong or permissions are insufficient; user receives a specific reason and remediation steps.
3. **Exception path:** need is justified but exceeds standard configuration; has an approving owner, expiration/timeline, and decision audit trail.

Key questions: Who confirms workload ownership? When quota needs an increase, who handles it? If partial provisioning fails, is there safe cleanup or retry? Can users request cancellation? Are resources tagged for cost and retention?

### 6.2. Status Visibility and Recoverability

A reliable self-service API must clarify asynchronous operation status. Illustrative example of a **request status contract**, not a mandatory schema:

```json
{
  "request_id": "req-demo-042",
  "service": "checkout-api",
  "environment": "staging",
  "resource_type": "managed_database",
  "status": "IN_PROGRESS",
  "step": "VALIDATING_POLICY",
  "requested_by": "team-checkout",
  "next_action": "none",
  "status_url": "/requests/req-demo-042"
}
```

When observing users, check whether they understand the status, know which requests may be retried, know where outputs live, and can contact the responsible person if a request times out. If the portal only shows "Request submitted" and stops updating, the platform is still shifting the tracking burden onto the user.

### 6.3. Provisioning-Specific Metrics

Measure time from valid request to resource **ready for use**, request success rate, retry rate, unassisted completion rate, and rejection reasons. Segment by resource type and risk level; a production database has different safeguards than a test queue.

## 7. Development, Verification, and Deployment Stage

After initialization and dependency provisioning, users move to writing code, running checks, building artifacts, and deploying. A journey stopping at "green pipeline" misses the critical outcome: **the service is verified working properly in the target environment**.

### 7.1. Milestones to Observe

| Milestone | What the User Needs to Finish | Completion Evidence |
| --- | --- | --- |
| Local development | Run the application and needed dependencies | Followable instructions, runnable tests |
| Change verification | Know which tests, scans, and reviews are needed | Check reports, actionable error feedback |
| Build artifact | Produce an artifact linked to commit and configuration | Artifact/version with clear identifier and provenance |
| Deployment | Select environment, execute valid workflow | Deployment with status, history, and executor |
| Verification | Check health, endpoints, metrics, and errors | Readiness confirmation signals against predefined criteria |
| Error recovery | Stop, retry, or roll back in a controlled manner | Known previous version, rollback outcome, and responsible party |

Ask developers how they know they "can deploy," "deployment is done," and "deployment is safe." Observe failures caused by permissions, secrets, environment variables, inconsistent configurations, or differences between template pipelines and real pipelines.

### 7.2. Golden Paths and Off-Path Cases

A **golden path** is a supported path with good defaults that reduces repetitive work for a common class of workloads. Example: service template → CI checks → identified artifact → deployment pipeline → dashboard links. A good golden path is not just a file-generating template; it helps users complete the job seamlessly across steps.

During investigation, distinguish:

- Steps done manually due to a **missing platform capability**.
- Steps done manually because **defaults do not fit** the workload.
- Steps kept manual intentionally because **human approval or accountability is required**.
- Steps bypassed because **guidance has poor discoverability**, even though the capability exists.

Accurate classification helps the platform team choose the right improvement: API, template, documentation, policy, UI feedback, or operational support.

## 8. Operations Stage: The Journey After the First Deploy

Most of a service's lifecycle happens **after** the first deployment. Developers and SREs must monitor, investigate, change configurations, resolve alerts, update dependencies, practice recovery, and adjust capacity. If an IDP optimizes only creation, the platform easily becomes a collection of starter templates without sustainable operational support.

### 8.1. Operational Responsibility Handover

Researchers need to clarify the organization's responsibility model: what application teams own, to what level the platform team operates shared infrastructure, and how far SRE participates in on-call and response. Do not assume that "having a platform means the platform team handles all incidents."

| Situation | What Users Need to Know | Common Bottlenecks |
| --- | --- | --- |
| Alert fires | Which service, which environment, what impact, who is on-call? | Alert has no owner attached or lacks a runbook |
| Post-deploy error | Which change just went out, where are logs/traces/metrics? | Having to manually stitch CI, catalog, and observability together |
| Out of quota / traffic spike | Current limits, how to request changes, and cost risks? | Urgent ticket needed; status unknown |
| Expiring secret or certificate | Who is notified, replacement and verification workflow? | Ambiguous ownership; alerts sent only to one individual |
| Shared infrastructure incident | Status channel, impact scope, update cadence? | Cannot distinguish service failure from platform failure |
| Adding dashboards or logs | Required baseline, access permissions, and retention? | Manual setup lacks standards or misses data |

### 8.2. An Incident Handling Journey

Focus on the journey from **initial signal to recovery and learning**, rather than merely counting dashboards. Example:

```mermaid
flowchart TD
    A[Receive alert or error report] --> B[Identify service, owner, and impact]
    B --> C[Open dashboards, logs, traces, recent changes]
    C --> D{Remediation action identified?}
    D -->|Yes| E[Execute controlled action or rollback]
    D -->|No| F[Coordinate with SRE, platform, or dependent teams]
    F --> C
    E --> G[Confirm service recovery]
    G --> H[Record incident, preventive actions, and update runbook]
```

In research, observe who switches contexts, where permissions must be requested, which dashboards lack environment labels, whether runbooks are still accurate, and whether users know when to escalate. Measure time to find the owner, time to diagnostic data, permission wait time, and time to recovery confirmation. Incident metrics must be evaluated alongside severity and incident type to avoid apples-to-oranges comparisons.

### 8.3. Reliability Targets and Operational Health

For appropriate workloads, the catalog can link SLIs/SLOs, runbooks, dashboards, deployment history, on-call responders, and escalation paths. However, **not every service needs the same SLO or 24/7 on-call rotation**. Investigate service criticality and business requirements before applying standards.

## 9. Change, Upgrade, and Ownership Transfer Stage

The operational journey also includes periodic tasks and infrequent but high-risk events: runtime upgrades, database replacements, deployment region changes, architecture shifts, secret rotation, transferring a service to another team, or raising security requirements.

### 9.1. Investigating Template and Runtime Upgrades

A template that was good on service creation day can still become outdated. Ask: Where do teams learn which versions are supported? Is drift detection available? Who provides migration guides? Can changes be tested in staging and rolled back? Do updates affect permissions, policies, or data schemas?

For example, a service was created from an older `http-api` template version. The IDP might have scorecards or notifications about required changes. Yet the success metric is not the number of notifications sent; it is the **percentage of users completing the upgrade safely**, the time required, and the number of post-change errors.

### 9.2. Ownership Transfer Is a Separate Journey

When teams reorganize, a service does not automatically change responsibility just because a team name in the repository changes. A handover journey may include:

1. Identify old owner, new owner, and in-scope services/dependencies.
2. Verify access permissions for repositories, pipelines, environments, secrets, alerts, and on-call channels.
3. Transfer runbooks, incident history, SLOs, and cost accountability.
4. Update the catalog, approving teams, and support escalation paths.
5. Verify the new owner can perform a required operational task.

If the last step is unverified, "catalog owner updated" may still be an incomplete handover. This is a classic example of the gap between **metadata change** and **user job completion**.

## 10. Decommissioning Stage

Decommissioning is often neglected, even though it determines cost reduction, attack surface reduction, and policy-compliant data retention. **Stopping traffic, deleting workloads, and deleting all data are distinct actions.** You cannot apply a single "Delete" button to every case.

### 10.1. Job to Be Done

> When a service has been replaced or is no longer needed, I want to shut it down in a controlled way, handle dependencies and data per policy, reclaim resources, and update accountability, so I do not cause unintended disruption or retain unnecessary risk and cost.

Research participants are not just portal users: service owners, dependent teams, SREs, security, data owners, and retention teams may all be involved.

### 10.2. Minimum Questions Before Decommissioning

| Topic | Question to Verify | Evidence / Output |
| --- | --- | --- |
| Decision | Who has authority to confirm the service is no longer needed? | Decision record and accountable owner |
| Dependencies | Which clients, event consumers, jobs, DNS, or services still use it? | Dependency map, notification/redirection results |
| Traffic | Can traffic be drained, set to read-only, canaried, or redirected first? | Traffic metrics and confirmation no required clients remain |
| Data | Which data must be retained, migrated, exported, or deleted per policy? | Retention decision, confirmation from data owner |
| Recoverability | During transition, is rollback or backup needed? | Recovery plan and retention period |
| Resources | Which compute, database, queue, storage, DNS, secret, and identity resources need revocation? | Inventory reconciled against actual state |
| Access & security | Are there tokens, accounts, roles, or pipelines retaining access after shutdown? | Access revocation record and policy state |
| Monitoring & cost | How are alerts, dashboards, on-call, budgets, and cost tags handled? | Post-closure operational/cost data |
| Catalog & records | Is the service marked decommissioned while preserving needed historical links? | Lifecycle metadata, owner, and decision record |

### 10.3. Safe Decommissioning Workflow

A sample journey includes the following milestones. Each company can add or reorder steps depending on criticality and data policies:

```mermaid
flowchart TD
    A[Propose and approve decommissioning plan] --> B[Verify owner, dependencies, data, and retention period]
    B --> C[Notify stakeholders and prepare rollback plan]
    C --> D[Stop new traffic or migrate clients to replacement service]
    D --> E{Dependencies or traffic still remaining?}
    E -->|Yes| F[Investigate and handle remaining dependencies]
    F --> E
    E -->|No| G[Shut down workload as planned]
    G --> H[Retain, migrate, or delete data per approved decision]
    H --> I[Reclaim remaining resources, permissions, and configs]
    I --> J[Reconcile inventory, alerts, costs, and update catalog]
    J --> K[Store evidence and close request]
```

**Do not use automation to autonomously decide irreversible data deletion.** An IDP can guide, check dependencies, coordinate approvals, and execute authorized actions. Retention policies, backups, legal holds, or business requirements must be verified before irreversible actions.

### 10.4. Handling Edge Cases

Branches to investigate include: former owner left the company; uncataloged clients still calling the API; shared databases; queues with unprocessed messages; storage subject to regulatory retention; secrets shared between two workloads; stopped workloads whose IAM roles still hold permissions; or resources created outside the IDP. For each branch, define **who decides, how safety is proven, and the rollback path**.

Do not measure success simply by "number of deleted services." A complete decommissioning must satisfy business goals, data protection, and actual resource reconciliation.

## 11. Sample Journey Map: An Order Processing Service

Suppose a product team needs to create `order-events-worker` to consume order events. This is a **hypothetical scenario** used to illustrate the research method, not representative of a specific company's process.

| Stage | Users and Goals | Hypothetical Current Journey | Pain Points / Risks | IDP Opportunities and Success Signals |
| --- | --- | --- | --- | --- |
| Discover | Developer chooses workload type | Asks platform team which template to use | Doesn't know which workers are supported | Catalog publishes workload types, limits, and supporters; user selects path independently |
| Create | Developer and tech lead set up service | Copies old repository, edits CI manually, skips owner registration | Stale configs, missing metadata | Standard worker template, automatic owner registration; first tests and pipeline work |
| Provision dependencies | Developer needs queue and secret | Submits ticket and asks status in chat | Unknown SLA, permissions, and configs | Self-service request with status, quota, policy; queue ready and test connection succeeds |
| Deploy | Developer deploys to staging | Edits custom pipeline, checks logs in multiple places | Hard to isolate errors; rollback unclear | Golden path returns deployment, logs, and readiness checks; deployments are traceable |
| Operate | On-call handles growing backlog | Searches owner, dashboards, and runbooks in separate systems | Slow to identify failing queue and version | Catalog links owner, backlog dashboard, and deploy history; faster investigation |
| Upgrade | Tech lead upgrades runtime | Each service plans independently | Hard to tell which versions remain supported | Support status, migration guide, verified upgrade success |
| Decommission | Owner replaces worker with new event platform | Stops deployment and forgets queue and IAM role | Leftover messages, permissions, costs, and stale docs | Workflow checks consumers/messages, handles retention, revokes, reconciles, and updates catalog |

This table itself is a **research hypothesis**: pain points must be verified via behavior, tickets, telemetry, or observation before becoming development priorities. Avoid labeling a step as "painful" just because it looks complex to the platform team.

## 12. From Journey Map to IDP Capability Design

Each opportunity should be described in terms of **user outcome** before choosing a technical solution. Example:

| Validated Finding | Real Need | Possible Capability Needed | Boundary to Keep Clear |
| --- | --- | --- | --- |
| Newcomers copy old repos because standard templates are unknown | Find and start a supported workload | Service catalog, templates, and guidance | Do not blindly pick a workload mismatched to purpose |
| Queue provisioning tickets lack status | Know where a request stands and when it is usable | Self-service API and tracking | Permissions, quotas, and exception mechanisms |
| Post-deploy health signals cannot be found | Verify results, investigate on failure | Golden path linking telemetry and runbooks | Application owner remains accountable for service behavior |
| Teams do not know which services are outdated | Upgrade safely and systematically | Catalog metadata, scorecards, support notices | Upgrades can impact APIs and data |
| Decommissioned services leave orphaned resources | Close lifecycle and reconcile | Decommissioning workflow, inventory, policy | Data owners decide retention; never delete data erroneously |

When assigning a problem to the IDP, define the **responsible subsystem**: portal or CLI is only the entry point; API receives requests; provisioner executes; policy checks; catalog stores metadata; observability provides signals; humans handle exceptions or sensitive decisions. Do not design a product that hides boundaries so thoroughly that users do not know whom to contact when errors occur.

### 12.1. Prioritizing Bottlenecks by Value and Risk

Evaluate each bottleneck by:

1. **Frequency and reach:** how many teams and executions are affected?
2. **Harm/friction:** how severe are waiting, rework, errors, context switching, or abandonment?
3. **Operational and security impact:** does it increase risk of data loss, outages, or lack of control?
4. **Standardizability:** can a reusable path be provided for many cases?
5. **Cost and dependencies:** how many systems must change and who will operate them long-term?

Mandatory policy requirements are **constraints**, not to be ignored due to low frequency. Quantitative priority scores only assist discussion; they do not replace accountable decisions by stakeholders.

## 13. Measuring Experience Across the Lifecycle

Measuring IDP effectiveness requires combining **task outcomes**, **sentiment**, **path coverage**, and **operational health**. Developer experience cannot be inferred solely from portal login counts or created service counts.

### 13.1. Measurement Table by Stage

| Stage | Reference Outcome Metrics | Data to Collect and Cautions |
| --- | --- | --- |
| Initialization | Time to first successful deploy; service onboarding completion rate | Start when the user genuinely initiates the need; end with running, verified service |
| Provisioning | Time from valid request to usable resource; self-service success rate | Separate technical processing from approval waits; segment by resource type |
| Deployment | Successful deploy rate; recovery time after failed deploy; help requests | Distinguish pipeline success from workload health verification |
| Operations | Time to find owner/runbook; time to diagnostic data; incidents missing metadata | Segment by severity and on-call hours |
| Upgrades | Percentage of workloads upgraded before EOL; upgrade duration; post-upgrade error rate | Do not assume all services share the same support deadline |
| Decommissioning | Time from decision to lifecycle closure; resource/permission reconciliation rate; residual cost post-closure | Separate services barred from data deletion from workflow backlogs |
| Whole journey | Unassisted task rate; post-task satisfaction; total wait steps and handoffs | Pair measurement data with interviews to understand causes |

**Watch the denominator:** "80% of services use templates" can be misleading if most workloads are not supported by templates. Measure golden path eligibility coverage, number of tasks started, abandonments, and failure causes.

### 13.2. Defining Events for Funnel Measurement

Depending on architecture, an IDP can emit task-level events; below is a reference taxonomy example:

```yaml
journey: service_creation
events:
  - name: service_creation_started
    fields: [journey_id, service_type, team_id, timestamp]
  - name: service_template_selected
    fields: [journey_id, template_id, template_version, timestamp]
  - name: service_registered
    fields: [journey_id, service_id, owner_id, timestamp]
  - name: first_deploy_verified
    fields: [journey_id, service_id, environment, timestamp]
  - name: service_creation_abandoned
    fields: [journey_id, reason_category, timestamp]
```

Use `journey_id` to correlate steps across multiple systems where permitted. Capture minimal data, enforce appropriate access and retention policies; never put secrets or business payloads into journey telemetry. Where full event instrumentation is not possible, supplement with sampled observations and aggregated logs/tickets.

Completion rate can be defined as:

\[
\text{Completion rate} = \frac{\text{Valid started journeys reaching completion milestone}}{\text{Valid started journeys}} \times 100\%.
\]

Define how to handle unfinished journeys, intentional cancellations, test repeats, or journeys exceeding the observation window. Dropping all failed journeys from the denominator makes numbers look better while stripping them of meaning.

### 13.3. Measuring Before and After a Change

To evaluate an improvement, establish a baseline for the same workload type, user segment, and completion criteria. Track median and high percentiles of duration (e.g., P50/P90) along with success rates. If self-service shortens queue provisioning time while increasing erroneous quota allocations, adjust the design before scaling.

Deployment or recovery time metrics can be influenced by organizational factors, workload scale, and review processes; do not attribute all changes to the IDP without examining context.

## 14. Validating the Future Journey Design (*To-Be Journey*)

After understanding the current journey, the platform team can design a target journey. The new map must clarify **entry points, self-service steps, controls, status feedback, exception handling paths, and responsibilities** at every stage.

### 14.1. Example Before-and-After Transformation

| Touchpoint | Hypothetical Current State | Target Journey | How to Verify |
| --- | --- | --- | --- |
| Create service | Copy code and ask where to register owner | Select suitable template, create repository and catalog entry | Newcomer completes and owner is accurate |
| Provision resources | Submit ticket then ask in chat | Self-service API with status and error remediation guidance | Shorter wait time and fewer status inquiries |
| Deploy | Custom pipelines, hard-to-find logs | Path with checks, outcomes, and rollback path | Deploy/tests complete, errors are diagnosable |
| On-call | Find owner by asking colleagues | Catalog links owner, runbook, dashboards, and deploys | On-call finds right place and can act |
| Decommission | Delete workload, leave orphaned resources | Workflow checks dependencies, data, revokes, and closes record | Reconciliation shows no out-of-policy resources/permissions |

### 14.2. Testing with Users Before Scaling

A testing workflow can include: picking a priority JTBD, building a simulation or prototype, inviting representative users to perform the task, observing behavior, recording friction, and iterating. If running a live pilot, define support paths, rollback conditions, and who owns operating the path after launch.

For example, testing service decommissioning in a **test environment with non-sensitive data** verifies dependency discovery and separates reversible actions from actions requiring approval. Do not use production data to validate an unproven prototype.

### 14.3. Accepting a Journey Based on Outcomes

A target journey should only be considered an improvement when:

- The target user segment completes the job independently under realistic permission conditions.
- Steps and error messages are clear enough for users to know status and next actions.
- Permissions, policies, quotas, audits, retention, and operational accountability are enforced where needed.
- The system handles major error branches or provides clear support/exception paths.
- Improvements are confirmed by task data and user feedback.

## 15. Common Pitfalls in Service Journey Research

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Investigating only repository creation | Misses waiting for environments, deployment, operations, and decommissioning | Map the lifecycle through resource and accountability closure |
| Asking only current portal users | Misses IDP non-users or drop-offs | Include CLI/API, tickets, personal scripts, and non-adopters |
| Drawing an ideal process from docs | Misses workarounds and actual handoffs | Observe past real cases; triangulate with logs/tickets |
| Collecting opinions without recording evidence | Hard to distinguish isolated cases from widespread issues | Record source, timestamp, context, and finding confidence |
| Measuring only system execution time | Overlooks approval and support wait times | Separate active time, wait time, rework, and handoffs |
| Equating self-service with no controls | Increases risk of wrong permissions, resources, and data | Separate standard, rejected, and exception flows |
| Auto-deleting services when no traffic is seen | Can lose data or break infrequently used dependencies | Verify owner, dependencies, retention, and decision authority |
| Counting only templates, catalog entries, or new buttons | Unknown whether users can actually complete jobs | Measure end-to-end completion, duration, and support burden |
| Not defining error owners | Tickets bounce between app, SRE, and platform teams | Specify step owners and escalation paths |
| Failing to monitor post-launch changes | Golden path drifts from needs and becomes a burden | Maintain feedback mechanisms, drop-off analysis, and periodic updates |

## 16. Output Artifacts and Practice Exercise

A complete discovery round should leave behind a dataset usable for product decisions, not just presentation diagrams:

1. **Scope and user segments:** workload types, environments, roles, start times, and completion criteria.
2. **As-is map:** lifecycle steps, actors, touchpoints, active/wait times, incidents, sentiment, and evidence.
3. **Service blueprint:** what users see, which backstage systems run, who approves, who supports, and how errors propagate.
4. **Bottleneck list:** event description, impact, frequency, affected groups, root cause hypotheses, and evidence confidence.
5. **To-be map:** standard flows, exceptions, policies, dependencies, decision rights, and platform/service team responsibilities.
6. **Measurement and experiment plan:** event definitions, denominators, baselines, acceptance criteria, and pilot participants.

### Sample Finding Record

```yaml
finding_id: journey-deploy-07
phase: deployment
segment: "New developer on HTTP API-owning team"
observed_situation: "First deployment to staging"
observation: >
  Participant had to ask the on-call platform engineer to locate
  the right pipeline and interpret deployment permission errors.
evidence:
  - "Observed research session with consent"
  - "Support tickets with the same issue type"
impact: "Increased wait time and support dependency"
hypothesized_cause: "Missing path and understandable error feedback"
proposed_experiment: >
  Link pipeline, required permissions, and error remediation guidance
  directly inside the service catalog for the test workload.
success_signals:
  - "Higher rate of first deployments without support"
  - "Reduced time from start to verified deployment"
guardrail: "Maintain existing permission requirements and mandatory checks"
```

This is an illustrative research template. If a claim lacks logs or observation, mark it as a hypothesis rather than presenting it as a confirmed finding.

### Exercise: Investigate a Service End-to-End

Select a familiar service or workload type in your organization (or use a simulated service if lacking access to live systems). Complete these steps:

1. Identify three participants representing **creation/deployment**, **operations**, and **decommissioning decisions**; one person may cover multiple roles if appropriate.
2. Write at least one *JTBD* for initialization, one for operations, and one for decommissioning.
3. Draw the as-is journey from initial request to closure: steps, responsible parties, systems, wait times, and evidence. Mark failure or exception branches.
4. Choose three significant bottlenecks; for each, record observation source, root cause hypothesis, impact, and change risk.
5. Propose a to-be slice small enough to test: which IDP capability is added or adjusted, what output confirms the user finished the job, and who handles exceptions.
6. Define **two outcome metrics** and **one guardrail metric**. Example: time to first deploy, independent task completion rate, and rate of workloads missing owner/runbook.

**Self-check:** If measurements show faster service creation while decommissioning still leaves orphaned resources, does the current map cover the full lifecycle? When users say "resource provisioning is slow," have you separated machine runtime, permission waits, and approval waits? If the catalog lists a new owner, do you have evidence that this owner can actually resolve an incident?

Within **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, these investigation findings form the foundation for designing the service catalog, software templates, self-service APIs, policies, platform operations, and developer experience. An Internal Developer Platform is an effective internal product when users can **bring services into operation, maintain, evolve, and decommission them** with clear accountability, transparent feedback, and appropriate controls across the entire lifecycle.
