# Tool Fragmentation, Repetitive Work, and Developer Waiting Time

In an organization with multiple software teams, **writing source code** is often only part of bringing a service into operation. Developers also have to find documentation, choose templates, request permissions, create repositories, configure CI/CD, provision databases, declare secrets, deploy, locate dashboards, and figure out who provides support when errors occur. If these steps span multiple systems with different interfaces and depend on specialized teams, the path to delivering value becomes fragmented.

Three types of friction often appear together:

1. **Tool fragmentation:** information and the means to execute work are scattered across disconnected tools, interfaces, and processes.
2. **Repetitive work:** the same technical and procedural steps are performed manually again and again for every service, environment, or team.
3. **Waiting time:** work stalls in queues, approvals, handoffs, or waiting for others to supply inputs.

This is a **developer experience and workflow flow** problem in Platform Engineering. An **Internal Developer Platform (IDP)** designed as an internal product can help developers self-create services, provision resources, and deploy through **service catalogs, templates, golden paths, and self-service APIs**, with built-in **guardrails**. However, before choosing a solution, it is essential to understand the problem and measure accurately where time is being lost.

## 1. What does tool fragmentation really mean?

A company may use Git hosting, a CI server, IaC tools, Kubernetes, a cloud console, a secrets manager, a ticketing system, a wiki, observability dashboards, and chat tools. Having multiple tools **is not inherently wrong**: specialized tools solve different needs.

Fragmentation becomes a problem when developers must manually stitch tools together into a complete workflow without a consistent entry point, shared data, or operational contract.

| Type of fragmentation | Manifestation | Impact on development teams |
| --- | --- | --- |
| **Information discovery** | Templates in repository A, guides in wiki B, permission rules in document C. | Time spent searching; high risk of using outdated information. |
| **Interaction interfaces** | Create services via scripts; request databases via tickets; check deploys in CI; inspect logs in another portal. | Must remember many locations and constantly context-switch. |
| **Identity and authorization** | Each system uses different permission groups or login methods. | Waiting for access grants; hard to know who can do what and in which environment. |
| **Data/metadata** | Service names, owners, and environments are recorded differently across Git, cloud, CMDB, and dashboards. | Hard to trace services, costs, dependencies, and accountable owners. |
| **Processes and standards** | Each team creates its own pipelines, naming conventions, alert configs, and secret handling. | Inconsistent configurations; difficult to roll out security updates broadly. |
| **Feedback/status** | Tickets marked "done" before resources are ready; workflows fail without showing users the cause. | Time spent asking for status, retrying incorrectly, or creating duplicates. |
| **Support and operations** | Unclear whether an incident belongs to application, platform, or cloud teams. | Circular handoffs and prolonged recovery times. |

### A fragmented journey

Suppose a developer wants to create the **payment-notification** API in the staging environment. They might have to:

1. Find a template in a repository shared months earlier.
2. Ask another team which pipeline to use for a new application.
3. Submit a ticket requesting a repository, permission groups, and a namespace.
4. Fill out another form to request PostgreSQL and wait for confirmation.
5. Track down an infrastructure specialist to learn how to declare secrets and internal networking.
6. Fix configurations multiple times because security standards were not communicated upfront.
7. Finish deploying, only to not know where dashboards, alerts, and runbooks live.

Each individual system may be working fine, yet the user's **end-to-end experience** remains poor. That is why evaluating an IDP by the number of integrated tools or individual component uptime is insufficient.

~~~mermaid
flowchart LR
    DEV["Developer"]
    WIKI["Wiki: search for guides"]
    GIT["Git: create repository"]
    TICKET["Ticket: request permissions and resources"]
    CHAT["Chat: ask specialists"]
    CI["CI/CD: build and deploy"]
    CLOUD["Cloud / runtime"]
    OBS["Logs / dashboard"]
    DEV --> WIKI --> GIT --> TICKET --> CHAT --> CI --> CLOUD --> OBS
    OBS -. "Hit an error: ask support again" .-> CHAT
~~~

The diagram illustrates a **broken journey**, not a mandatory architecture. Every arrow can involve switching systems, changing access credentials, re-entering data, or waiting on another team.

## 2. Where does repetitive work come from?

**Repetitive work** consists of steps that share a similar structure across executions yet still must be performed or copied manually. They are not necessarily useless: some checks are mandatory. The issue is that the same setup decisions and configurations must be recreated, verified, and debugged over and over.

Examples of tasks teams commonly repeat:

- Initializing directory structures, Dockerfiles, health checks, and test configurations for new applications.
- Copying CI/CD pipelines and manually editing environment variables, repositories, and registries.
- Naming resources and tagging owner, cost center, environment, and data sensitivity levels.
- Setting up workload permissions, secret references, network policies, and database configurations per existing rules.
- Creating dashboards, baseline alerts, repository links, and runbooks for newly deployed services.
- Re-entering the service name, owner, and environment across multiple forms that do not share data.
- Re-explaining the same process to every new developer or team.

### Distinguishing valuable work from standardizable work

| Work | Primary value | Appropriate approach |
| --- | --- | --- |
| Designing business logic and domain-specific data models | Creates product differentiation. | Keep decision authority with application teams; provide supporting environments. |
| Choosing production access rights for sensitive data | Manages real risk. | Standardize check criteria; approve exceptions by risk level. |
| Creating service scaffolding, pipelines, and default checks | Repeats a validated pattern. | Package into templates or golden paths. |
| Provisioning staging databases using standard resource plans | Declarable and machine-verifiable operation. | Provide self-service with clear quotas, permissions, and status. |
| Manually re-checking configurations that are easy to automate | Mostly re-validating a rule. | Move rules into CI, IaC, or a policy engine where feasible. |

Some organizations call repetitive, operational work that adds little differentiating value **toil**. Toil can exist in both application and operations teams. As the number of services grows, this burden typically scales with resource creations and changes unless the organization standardizes how they are done.

### Why "copy/pasting sample configs" does not solve it completely

Copying helps teams start quickly, but it also copies outdated assumptions. For example, a sample pipeline may reference an unsupported image, omit a new security check, or grant overly broad permissions. When a security rule changes, dozens of repositories created from old templates do not automatically receive that update.

Therefore, templates must be treated as a **product with versions, owners, tests, and upgrade policies**. A golden path must cover provisioning conditions, deployment, checks, and operations, rather than stopping at code generation.

## 3. Waiting time: the hidden part of the development lifecycle

The time to complete a task typically consists of:

- **Active/processing time:** when a person or system is actually performing a required step.
- **Waiting/queue time:** when a task is eligible to proceed but sits idle in a queue, awaiting a handoff, or waiting for a decision.
- **Rework time:** time spent fixing errors, supplying missing details, or redoing earlier steps due to unclear or changing requirements.

For a simple sequential flow:

\[
T_{\text{completion}} = T_{\text{processing}} + T_{\text{waiting}} + T_{\text{rework}}
\]

In practice, steps may run **in parallel**, tasks may be paused, or support hours may end; end-to-end duration is then determined by the **critical path of the process**, not by adding up all branch durations. Teams must agree whether to measure in **elapsed calendar time** or only **business hours** for valid comparisons.

### Illustrative example: why "a few hours of work" still takes days

The table below uses **hypothetical numbers to explain how measurement works**, not empirical results:

| Sequential step | Active processing | Waiting | Reason for waiting |
| --- | ---: | ---: | --- |
| Find guides and pick a template | 30 min | 0 | Unclear starting point. |
| Create repository and access permissions | 20 min | 2 hr | Ticket waiting on access approver. |
| Request staging database | 25 min | 4 hr | Request sitting in infrastructure queue. |
| Configure pipeline and deploy | 90 min | 1 hr | Waiting for configuration verification. |
| Policy checks and configuration fixes | 45 min | 2 hr | Requirements discovered too late. |
| Run and verify service | 30 min | 0 | Checking endpoints and logs. |
| **Total, sequential model** | **240 min (4 hr)** | **540 min (9 hr)** | **13 business hours** before completion. |

In this example, 9 out of 13 hours—roughly **69%**—is waiting. This high ratio does not prove every team wastes 69% of its time; it shows why we must measure the **entire journey** rather than asking only how long it takes to write a pipeline or run a provisioning command.

A task started late in the day can stretch overnight or over a weekend despite requiring only a few hours of actual work. If reporting elapsed calendar time, after-hours periods and calculation methods must be clearly stated.

### Types of waiting to distinguish

| Waiting type | Example | Signals to inspect |
| --- | --- | --- |
| **Queue waiting** | Database request ticket not yet picked up. | Time from submission to start of processing. |
| **Approval waiting** | Production deploy waiting for authorized sign-off. | Are approval rules clear; is the risk real; who decides? |
| **Dependency waiting** | Team A waiting for Team B to create a namespace before running a pipeline. | Which steps can be self-served or run in parallel? |
| **Information waiting** | Ticket missing owner, quota, or data classification, requiring follow-up questions. | Can forms/APIs validate inputs right at submission? |
| **Error-handling waiting** | Workflow reports failed without a clear cause. | Are there per-step statuses, error codes, and retry paths? |
| **Specialist-knowledge waiting** | Only one person knows how to configure networking. | Can that knowledge be captured in a golden path and verified docs? |

Not all waiting time should be eliminated. A mandatory check for a sensitive operation may be a legitimate control. The goal is to **reduce unnecessary waiting time** while still meeting legal, security, and reliability requirements.

## 4. How do these problems compound one another?

Tool fragmentation increases the number of handoff points. Unclear handoff inputs cause requests to be bounced back for missing details; repetitive work keeps support teams busy handling identical cases; long queues cause developers to repeatedly ask for status or switch to other tasks. When returning, they have to rebuild context for the original task.

~~~mermaid
flowchart TD
    F["Fragmented tools and data"]
    H["Multiple handoff points"]
    R["Re-entering data, repeating configs"]
    E["Requests missing info or misconfigured"]
    Q["Queues / waiting for responses"]
    C["Context switching, loss of focus"]
    D["Increased completion time"]
    F --> H
    F --> R
    R --> E
    H --> Q
    E --> Q
    Q --> C
    C --> D
    E --> D
~~~

The consequences go beyond "spending a few minutes clicking buttons":

**For developers,** focused time on business changes gets fragmented, onboarding new hires is difficult, and deploying becomes a task requiring specialist help.

**For platform/operations teams,** repetitive tickets pile up, urgent interruptions displace improvement work, knowledge lives only in private chats, and resource provisioning demand becomes hard to forecast.

**For the business,** time-to-market for features lengthens, control quality becomes inconsistent, and visibility into owners and infrastructure costs degrades. However, concrete impact should be measured on the organization's own processes before claiming an ROI figure.

## 5. Finding root causes before adding tools

An intuitive reaction is to build a portal aggregating all links. A portal can help with **discovery**, but if clicking "create database" still opens a ticket where a human re-enters data, the primary waiting time remains unresolved.

When diagnosing, ask questions across three layers:

| Layer | Questions to answer | Examples of root causes |
| --- | --- | --- |
| **User experience** | Where do users start? What must they know? Which steps cause confusion? | Outdated docs, no suitable template, errors with no remediation guidance. |
| **Process / accountability** | Who decides, who executes, and when is a request considered complete? | Ambiguous ownership, approving every request, multiple handoffs without SLAs. |
| **Systems / integration** | Are data, policies, and actions exposed via API or handled manually? | Missing APIs, lack of idempotency, inconsistent metadata, mismatched permissions. |

Common root causes can be grouped as:

1. **No supported standard path:** each team picks its own tools, structure, and deployment approach.
2. **Missing service contracts:** resource requests do not specify inputs, outputs, limits, errors, and lifecycle.
3. **Risk-blind approvals:** small staging requests go through the same process as critical production changes.
4. **Unproductized knowledge:** solutions reside in specialists' heads or hard-to-search chat threads.
5. **Missing ownership and shared data:** services, resources, teams, and permissions are not linked together.
6. **No end-to-end flow measurement:** each team measures internal processing time without seeing total user wait time.

### Chained "why" questioning technique

Example: "Creating a staging environment takes two days."

- **Why does it take two days?** Because the request waits for the infrastructure team to pick up the ticket.
- **Why is a ticket required?** Because users do not have permission to create resources directly.
- **Why not grant permission?** Because budget, network, and access limits need to be enforced.
- **Why aren't limits checked automatically?** Because there are no standardized resource plans or policy enforcement in a workflow.
- **What can be done?** Define appropriate staging plans, verify IAM/quotas/policies via API, and auto-provision when requests meet conditions.

This is only an *illustrative* causal chain. Actual conclusions must be verified with operators, queue data, and existing regulations. An owning team may be understaffed, or cloud systems may have long provisioning times; self-service alone will not eliminate every kind of delay.

## 6. Observing real journeys with value stream mapping

**Value stream mapping** documents the steps needed for a developer request to become a usable outcome. It turns complaints like "deploying takes forever" into concrete data and improvement hypotheses.

Process steps:

1. **Select one clear request type:** e.g., "create a new HTTP service and deploy it successfully to staging," rather than lumping all workflow types together.
2. **Define start and end points:** does it start when the user submits a valid request or when they open docs? Does it end when the pipeline turns green or when the endpoint is live and monitored? Agree before measuring.
3. **Follow several real requests:** interview and observe users across experience levels; record every system, owner, and handoff point.
4. **Collect timestamps:** request creation, processing start, return for clarification, approval, provisioning, deploy, verification; distinguish parallel steps.
5. **Tag active/wait/rework:** record causes, retry counts, tools visited, re-entered data, and stops due to missing permissions.
6. **Prioritize bottlenecks by impact:** frequency, total time lost, risk level, and standardizability, rather than just picking the loudest annoyance.
7. **Repeat after improvements:** compare the same journey type with the same measurement definitions to see whether the bottleneck was resolved or merely shifted elsewhere.

A simple observation table:

| Step | Responsible person/system | Inputs | Expected output | Active | Wait | Obstacles |
| --- | --- | --- | --- | --- | --- | --- |
| Pick template | Developer | Workload type, language | Application skeleton | Record | Record | Unsure which templates are supported |
| Request permissions and resources | Platform / IAM | Owner, environment, quota | Permissions + resources ready | Record | Record | Form missing fields, waiting for approval |
| Build and deploy | CI/CD | Repository, config | Staging release | Record | Record | Non-standard pipelines, vague errors |
| Operational check | Developer / SRE | Endpoint, logs, alerts | Supportable service | Record | Record | Missing dashboard/owner |

No specialized software is needed to start: spreadsheets, process diagrams, and data from ticketing/CI systems are usually enough to uncover major waiting points. Be sure not to base conclusions solely on a single edge case.

## 7. How do IDP capabilities address friction?

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the solution is viewed as an **internal product** serving developer journeys. IDP capabilities should be selected based on the real friction that needs solving.

| Observed problem | Matching IDP capability | Expected shift |
| --- | --- | --- |
| Unclear who owns a service or where docs live | **Service catalog** with owners, repositories, dashboards, runbooks, and metadata | Reduced time spent searching, investigating, and misrouting handoffs. |
| Service initialization involves many repetitive steps | Versioned **software templates** | Consistent scaffolding, tests, pipelines, and baseline configs. |
| Each team takes a different path from code to production | Workload-specific **golden paths** | Standard end-to-end workflow covering creation, checks, deployment, and operations. |
| Creating a database/namespace requires tickets | **Self-service API / workflow** | Structured requests, automated provisioning when compliant, and status tracking. |
| Policies discovered late, multiple fix rounds | **Guardrails / policy as code** | Early checks, specific error messages, and automation for within-limit requests. |
| Unclear where a task failed | **Workflow status and observability** | Visibility into failed steps, request IDs, retry paths, or support channels. |
| Changing shared templates easily breaks services | **Versioning, template testing, lifecycle management** | Controlled upgrades and visibility into which services run which versions. |
| Unclear what value the platform delivers | **Telemetry and user feedback** | Measurement of task completion effectiveness, reliability, and satisfaction. |

### Before and after: same request, different execution

~~~mermaid
flowchart TB
    subgraph BEFORE["Fragmented journey"]
      B1["Find docs and template"]
      B2["Submit permission/resource tickets"]
      B3["Copy pipeline, tweak configs"]
      B4["Wait for responses and fix errors"]
      B5["Deploy, then hunt for observability"]
      B1 --> B2 --> B3 --> B4 --> B5
    end
    subgraph AFTER["Golden path with self-service"]
      A1["Choose template and declare owner, environment"]
      A2["Authenticate + check policy/quota"]
      A3["Workflow creates repo, provisions resources, sets up pipeline"]
      A4["Deploy, verify, and publish catalog/dashboard"]
      A1 --> A2 --> A3 --> A4
    end
~~~

In the second journey, users still design business logic, own application quality, and handle out-of-standard requests. The IDP only **automates standardized decisions and actions**, while clarifying points that require human judgment.

### Example self-service contract for a resource

The following YAML is an **illustrative example**, not the standard format of any specific tool:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: DatabaseRequest
metadata:
  name: payments-staging-db
spec:
  owner: team-payments
  environment: staging
  engine: postgresql
  plan: small
  purpose: payment-notification
~~~

A workflow can:

1. Authenticate the requester, owning team, and provisioning permissions in staging.
2. Validate database engine, quotas, network config, and security policies.
3. Create a request with an identifier, status, and standardized error messages.
4. Invoke IaC or infrastructure APIs to provision the resource, track progress, and bind the owner.
5. Return connection details **without plaintext passwords**, referencing a secret and linking to catalog entries or usage docs.
6. Support safe retries, plan upgrades, and decommissioning when no longer needed.

The API should prevent creating two databases if a user resubmits the same request (**idempotency**). A "request received" status differs from "resource ready," especially when tasks execute asynchronously.

## 8. Avoid turning the IDP into a new bottleneck

Consolidating actions under a single portal can simplify the initial experience, but if every workflow goes through an unscalable API or only a small group is allowed to operate it, the bottleneck simply **moves**.

Design both the happy path and failure behavior:

| Risk after centralizing experience | Design considerations |
| --- | --- |
| Portal works while backend infrastructure fails | Display per-step status; return errors with causes instead of reporting success early. |
| Multiple users submit the same request | Idempotency keys, checks for existing resources, and bounded retries. |
| A workflow fails midway | Persist state, recover, or clean up partially provisioned resources; avoid assuming atomicity. |
| IDP services become unavailable | Set reliability targets, monitoring, runbooks, and appropriate recovery procedures. |
| Users need non-standard capabilities | Provide controlled exception or extension mechanisms; specify owners and risk reviews. |
| Automation grants overly broad permissions | Enforce least privilege, policies at API/IAM/admission layers, audit logging, and environment scoping. |
| Outdated templates produce misconfigurations | Versioning, testing, deprecation, and upgrade guidance for existing services. |

**Guardrails** are part of the self-service experience: they protect safety through clear rules, early feedback, and consistent enforcement mechanisms. Simply hiding a "create production database" button in the UI is insufficient if infrastructure APIs still allow users to bypass checks.

### Responsibility boundaries

The platform team can own operating APIs, workflows, templates, CI/IaC integrations, and support interfaces; application teams still own correctness and operations of their service's business logic. Security, SRE, and infrastructure teams participate in defining policies, resource capabilities, and operational standards. Responsibilities must be documented clearly so failures do not trigger "ticket ping-pong."

## 9. Properly measuring fragmentation, repetition, and waiting

Measurement should start from **a specific user journey**. Internal activity metrics for a single tool do not sufficiently reflect user success.

| Question | Suggested metric | Interpretation |
| --- | --- | --- |
| How long to get the first live service? | **Time to first successful deployment** | From a defined starting milestone to successful deployment meeting readiness criteria. |
| Where is waiting longest? | **Per-step queue/wait time** | Measured from when a request becomes eligible until a person/system starts processing it. |
| Are there too many handoffs? | **Handoff count and clarification rounds** | Separate mandatory handoffs from reducible ones. |
| How many places must users visit? | **Touchpoints or tool switches per journey** | Meaningful only when paired with completion rate and actual difficulty. |
| How much work is self-served? | **Self-service completion rate** | Percentage of valid requests completed without manual intervention outside the defined process. |
| Are workflows stable? | **Per-step success/failure/retry rate** | Distinguish input, policy, system, integration, and timeout errors. |
| Is it easy for users to finish? | **Task success, perceived ease, satisfaction** | Short surveys and post-task user observation. |
| Does the platform reduce operational load? | **Manual hours, repetitive tickets, support time** | Do not judge solely by closed tickets, as tickets may be bypassed or lose tracking. |
| Are standards still upheld? | **Policy compliance, owner coverage, audit completeness** | Speed improvements must accompany safety and traceability. |

### Minimal telemetry sample

Example event structure that can be recorded as a request transitions through states:

~~~json
{
  "request_id": "req-example-042",
  "operation": "create_staging_database",
  "template_version": "v2",
  "team": "team-payments",
  "phase": "provisioning",
  "status": "completed",
  "started_at": "2026-11-10T09:00:00Z",
  "finished_at": "2026-11-10T09:03:20Z",
  "result_type": "success"
}
~~~

This event is **example data**, not a real log. Timestamps for request submission, approval wait, per-step start, and completion can be added; steps can be linked via **request_id** to reconstruct the timeline. Do not include passwords, tokens, customer data, or sensitive information in telemetry; restrict read permissions and retention according to organizational policy.

When measuring:

- Record **failed, canceled, rejected, and abandoned requests**, not only successful ones.
- Track **median (p50)** and higher percentiles like **p90/p95**; averages can hide cohorts experiencing severe delays.
- Segment by environment, workload type, team tenure, and approval tier instead of comparing simple requests against complex ones.
- Separate **active user time**, **system processing**, **control waits**, **dependency waits**, and **rework** where data permits.
- Do not sum parallel steps as if they were sequential; use timelines or critical paths to calculate end-to-end lead time.
- Agree on the definition of "done": resource created, accessible, or successfully used by the application?
- Compare before/after across comparable request cohorts; supplement with qualitative feedback to identify why metrics shifted.

### The concept of flow efficiency

In a sequential workflow, **flow efficiency** can be viewed as the ratio between actual processing time and total elapsed time:

\[
\text{Flow efficiency} = \frac{T_{\text{active}}}{T_{\text{end-to-end}}}\times100\%
\]

Using the earlier example of 4 hours processing and 9 hours waiting, this ratio is roughly **31%**. The number is meaningful only when time classification is consistent; automated execution time, parallel steps, rework, and after-hours gaps may require more granular measurement in practice. A single percentage should not be enforced as a universal target for all task types.

## 10. Prioritizing improvements: which journey to pick first?

You do not need to build an entire IDP all at once. With limited resources, prioritize journeys that are **painful**, **highly repetitive**, **standardizable**, and **measurable in impact**.

A preliminary evaluation table:

| Candidate journey | Frequency | Main friction | Pilot solution | Success criteria |
| --- | --- | --- | --- | --- |
| Create a new HTTP service | High in orgs frequently adding services | Finding templates, copying pipelines, missing ownership | Template + golden path + catalog | New service runs in staging with operational info. |
| Provision staging database | High when teams need test environments | Tickets and unnecessary approval waits | Self-service API with plan/quota/policy | Resource ready, proper permissions, full audit trail. |
| Request production deploy access | Varies by org, high risk | Ambiguous approvals and accountability | Risk-tiered control process | Clear review times without bypassing mandatory controls. |
| Find owner during incident | Triggered by operational needs | Scattered metadata | Catalog integrated with Git/on-call/dashboards | Quickly locate accurate owner and runbook with fresh data. |

Prioritization can weigh four factors: **number of people affected**, **time and effort saved**, **risk reduction**, and **build/maintenance cost**. This is a discussion framework, not a rigid scoring formula for every organization.

### A small, measurable improvement experiment

Suppose the platform team selects "provision small staging PostgreSQL" because most similar requests currently wait in a manual queue.

**Before change:** record request volume, approval wait time, clarification loops, provisioning time, failure rate, and access-permission incidents.

**Intervention:** create a request form or API with owner, environment, and plan fields; policies defining auto-provisioning conditions; and a workflow that creates the resource, returns status, and provides usage guidance.

**After change:** re-measure the same request type, observe users performing it, check success rate, quota/permission errors, remaining support load, and incurred costs. If speed improves but many resources lack owners or go unreclaimed, the solution still lacks guardrails and lifecycle management.

A testable hypothesis looks like:

> "For standard-plan, authorized staging PostgreSQL requests, the self-service workflow reduces p50 and p90 resource provisioning wait times while maintaining quotas, ownership, access controls, and full audit trails."

Do not invent an assumed improvement percentage and treat it as a result. Actual improvement must be derived from pre- and post-experiment data.

## 11. Misconceptions and how to avoid them

| Misleading claim | Why it is inaccurate | Appropriate perspective |
| --- | --- | --- |
| "Fewer tools always means higher efficiency." | A monolithic system can be very hard to use; specialized tools work well when integrated. | Measure steps, effort, and outcomes on real journeys. |
| "Building a portal solves fragmentation." | A portal may only aggregate links while backends and workflows remain disconnected. | Build complete self-service experiences and surface status. |
| "Every manual task must be automated." | Some reviews, decisions, and exceptions require human judgment. | Automate standard parts; tier controls by risk. |
| "Removing approvals always speeds delivery." | Dropping controls can cause misconfigured permissions, data loss, or budget overruns. | Embed guardrails and replace repetitive approvals with automated checks where appropriate. |
| "Fewer tickets means less work." | Users might be struggling alone without support; low ticket volume does not prove low friction. | Combine completion rate, time, experience, and quality. |
| "Creating a repository means service creation is done." | Without deployment, permissions, logs, owner, or support paths, the service is not ready. | Define usable outputs and end-to-end completion criteria. |
| "One golden path fits every team." | Data workloads, batch jobs, HTTP services, and regulated apps have different needs. | Provide standard paths by cohort along with exception mechanisms. |
| "An IDP eliminates all waiting time." | Cloud provisioning, mandatory audits, organizational dependencies, or incidents still take time. | Measure each wait component and address the true root cause. |

## 12. Case study exercise

An organization has four backend teams. Whenever a new service is created, they need the infrastructure team to create a namespace, the security team to review permissions, and a senior engineer to help copy a pipeline. Teams maintain three different pipeline templates; sometimes a service reaches staging successfully but lacks a dashboard and has no clear owner during an incident.

Practice the following:

1. **Map the value stream:** list the steps from intent to create a service until the API works in staging with minimal observability. Mark every handoff.
2. **Classify friction:** which steps stem from tool fragmentation, which from repetitive work, and which mainly from waiting? A step may belong to multiple categories.
3. **Propose the first golden path:** pick a template, required input fields, namespace self-provisioning, access policy, and deployment criteria.
4. **Define automation boundaries:** which checks can be enforced automatically; which requests still require approval; who owns exceptions?
5. **Choose metrics:** at least one for time, one for task completion, one for reliability, and one for user experience.
6. **Define "done":** is the request complete when the repository is created, when the pipeline is green, or when the staging endpoint is usable with an owner and dashboard? Justify your choice.

A well-grounded proposal identifies **root causes, changed steps, control mechanisms, and how outcomes will be measured**, rather than merely listing more tools to install.

## 13. Key takeaways

- **Tool fragmentation** makes information hard to find, creates inconsistent data, multiplies handoffs, and hides end-to-end status; tool count is not the sole metric.
- **Repetitive work** wastes effort, risks copying flawed configurations, and inflates support volume; templates and golden paths can package standardized parts.
- **Waiting time** in queues, approvals, dependencies, and clarification loops can dominate total completion time even when technical execution time is small.
- **IDP as an internal product** combines service catalog, templates, self-service APIs, guardrails, operations, and user feedback to solve real journeys.
- **Measure before optimizing:** map workflows, distinguish active/wait/rework, define usable outputs, track p50/p90 and quality, and verify impact after changes.

**Self-review question:** In the most recent journey where your team had to wait on another team to create, provision, or deploy a service, what was the largest waiting step? What risk did that step exist to control, and how could that control be built into a self-service golden path?
