# Defining the Value Proposition and Committed Scope of Capabilities

> **Chapter:** Platform Products  
> **Scope:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Defining the value development teams receive, selecting IDP service scope, and turning each capability into a clear, verifiable commitment.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **value proposition**, **platform capability**, and **service commitment**.
2. Select target user groups, priority jobs, and expected outcomes instead of starting from a list of technologies.
3. Define boundaries for **standard supported**, **conditionally supported**, and **unsupported** across golden paths, catalogs, templates, self-service APIs, and deployment workflows.
4. Write an IDP capability specification covering inputs, outputs, limits, accountabilities, timing expectations, policies, and support mechanisms.
5. Establish metrics and acceptance criteria to verify whether the product promise is fulfilled in practice.
6. Manage exceptions, version changes, quality degradation, and the lifecycle of published commitments.

## 1. Why Does an IDP Need a Clear Value Proposition and Scope Statement?

An Internal Developer Platform (IDP) may offer a service catalog, software templates, self-service resource APIs, deployment pipelines, guardrails, and observability tools. However, these components only matter if they help developers complete their work faster, with fewer errors and greater autonomy.

Compare two ways of introducing an IDP:

- "We provide a portal, Kubernetes, GitOps, Terraform, a service catalog, and over 20 templates."
- "For containerized HTTP services within supported scope, development teams can self-create a repository, provision a dev environment, and deploy their first build through a unified workflow; owner metadata, access controls, and operational guides are configured from the start."

The second message is far more useful because it names the **users**, **job**, **outcome**, and **applicability conditions**. Users can compare that promise against real experience; the platform team can plan, measure, and support within the right boundaries.

An IDP operated as an internal product must consistently answer three questions:

| Question | What must be defined | Example for HTTP services |
| --- | --- | --- |
| **What value do we create?** | Desired change in user experience and work outcomes | Reduce waiting when creating and deploying services |
| **What capabilities do we provide?** | Concrete actions the platform enables users to perform | Templates, namespace provisioning API, pipeline, catalog |
| **What do we commit to?** | Audience, conditions, limits, responsibilities, and service levels | Only specific runtimes, environments, quotas, and published policies are supported |

Failing to separate these three layers creates an **expectation gap**: users assume "self-service database" means any database engine in any environment, while the platform team only supports PostgreSQL in dev environments. That gap drives up support requests, encourages workarounds, and erodes trust in the IDP.

### 1.1. Distinguishing Product, Capability, Feature, Tool, and Commitment

| Concept | Nature | Examples |
| --- | --- | --- |
| **IDP as a product** | End-to-end experience enabling development teams to achieve outcomes | "From idea to deployable and operable service" |
| **Capability** | What users can accomplish thanks to the platform | "Create standard HTTP service" |
| **Feature** | Specific mechanism delivering the capability | Bootstrap form, template, resource provisioning endpoint |
| **Tool** | Underlying execution component | Git, CI/CD engine, IaC, orchestrator, registry |
| **Commitment** | What users are entitled to expect when meeting usage conditions | "Valid requests have clear status; errors return remediation guidance; supported by an owner" |

Having tools does not equal having a complete usable capability. Having a capability work once does not equal having a service commitment reliable enough for application teams to depend on long-term.

## 2. Starting from Users and the Outcomes They Need

An IDP's value depends on **user context**. Newly onboarded engineers need guided service creation; mature application teams may want APIs for automation; SREs need ownership traceability and operational readiness; security teams want policies enforced consistently.

To identify the right needs, ask:

1. **Who are the direct users?** Teams, roles, experience, tools, and workload types.
2. **What jobs do they need to complete?** Create services, request resources, deploy, find owners, handle incidents, or retire services.
3. **What is slowing them down?** Waiting on other teams, switching between tools, repeating configuration, missing information, or fear of violating policy.
4. **What outcomes prove improvement?** Task completion, shorter wait times, fewer misconfigurations, self-resolved errors.
5. **What non-negotiable constraints exist?** Permissions, data classification, operational requirements, quotas, budgets, approval workflows.

### 2.1. Writing Needs Using Jobs to Be Done

Simple structure:

> **When** [situation], **I want to** [perform job], **so that** [achieve outcome].

Example:

> When my team needs to build a new microservice, I want to pick an approved template, provision an environment, and deploy the first test build without manually coordinating with multiple teams, so that I can start implementing business logic with consistent operational configuration.

Two types of requirements emerge from this job:

- **User value:** fast start, autonomy, fewer manual steps, easy troubleshooting.
- **Organizational requirements:** every service must have an owner, source repo, proper access configuration, audit trail, log access, and cost policy.

Do not assume users actively seek out organizational governance requirements. The IDP must weave them into the journey clearly and reasonably to satisfy both user experience and governance needs.

### 2.2. Turning Needs into a Value Proposition Statement

Template:

> **For** [eligible group], **when** [job], **the IDP provides** [capability and experience], **helping** [outcome], **within** [conditions / limits]; **success is measured by** [metrics].

Illustrative example:

> For teams creating containerized HTTP services in standard dev environments, the IDP provides a self-service creation and deployment flow via templates and APIs; reducing time from request to first deployment and lowering provisioning ticket volume. Initial scope covers published runtimes, shared namespaces, and resource usage within team quotas.

This statement is immediately testable: do eligible teams actually complete the flow, where do they need help, and which steps fall outside the promise?

## 3. Connecting the Value Promise to Concrete Capabilities

Do not build a roadmap solely around integration counts. Link user outcomes to required capabilities and measurable evidence.

~~~mermaid
flowchart TD
    A["Pain: creating services requires waiting on many teams"] --> B["Value: self-completion with standard configuration"]
    B --> C["Capability: bootstrap service via golden path"]
    C --> D["Template + resource provisioning + CI/CD + catalog"]
    D --> E["Successful test deployment journey"]
    E --> F["Measure duration, completion rate, support, and errors"]
    F --> G["Adjust scope / commitments"]
    G --> C
~~~

A platform team can organize its value portfolio like this:

| User value | IDP capability | Usage interface | Evidence of value |
| --- | --- | --- | --- |
| Know what systems exist and who owns them | Service discovery | Service catalog / API | Accurate owner and runbook found |
| Start new services consistently | Service scaffolding | Software template / CLI | Sample service created and running |
| Avoid waiting on tickets for common resources | Resource self-service | Portal / API / workflow | Valid provisioning completes without intervention |
| Deploy safely and repeatably | Deployment golden path | CI/CD, GitOps, guides | Successful deploy, known rollback |
| Comply with policies with less effort | Built-in guardrails | Policy checks, IAM, quotas | Violations detected with clear remediation |
| Operate after deployment | Observability & operations | Dashboards, alerts, catalog, runbooks | Health, owner, and recovery process identified |

A capability may be exposed via portal, CLI, and API. Scope, policies, and outcome semantics must remain consistent across these surfaces; if the CLI provisions a resource forbidden by the portal, product boundaries break down.

## 4. Defining Scope: What Does the IDP Support?

**Scope** is the set of conditions under which the platform accepts responsibility for delivering a published capability. Scope spans multiple dimensions, not just feature names:

- **Users:** teams, org units, roles, permissions, and onboarding status.
- **Workloads:** HTTP services, workers, batch jobs, data pipelines; runtimes and scale.
- **Environments:** dev, test, staging, production; regions and cloud accounts.
- **Resource types:** databases, message queues, namespaces, secrets, storage; allowed versions and configurations.
- **Data classification:** test data, internal data, sensitive data, or regulated compliance data.
- **Quotas and limits:** CPU, memory, storage, connection counts, resource counts, budgets.
- **Lifecycle:** create, update, backup, restore, monitor, transfer ownership, delete.
- **Support model:** full self-service, assisted with approval, or handled via custom request.

Publishing "Self-service PostgreSQL available" without stating environments, versions, and backup responsibilities is not enough for users to decide whether to adopt it.

### 4.1. Tiering Promises by Support Level

| Capability status | Meaning to users | Platform team obligation |
| --- | --- | --- |
| **Standard supported (golden path)** | Eligible users can execute via the published flow | Provide guides, automation, policies, telemetry, support channel, and quality targets |
| **Conditionally supported (assisted / exception)** | Achievable upon review or human coordination | Publish review criteria, decision makers, expected response time, and special responsibilities |
| **Preview / beta** | Available for evaluation, with limited scope and stability | Publish limitations, breaking-change potential, and feedback path; do not imply production readiness |
| **Unsupported (out of scope)** | No commitment to provision or operate via IDP | Explain limitations and path to request demand or external integration when appropriate |

Do not frame "unsupported" as a user error. A legitimate exception can become a signal to expand the product once demand, risk, and cost are validated.

### 4.2. Example Scope Matrix for an HTTP Golden Path

**Hypothetical scenario:** The platform team rolls out its first golden path for HTTP services.

| Dimension | Standard support | Conditional support | Unsupported in initial release |
| --- | --- | --- | --- |
| Runtime | Java 21, Node.js 22 | Other runtimes after review | Runtimes without approved images or test pipelines |
| Environment | Dev, test | Staging after checks | Production during pilot |
| Workload | Stateless HTTP container | Background worker when template exists | Specialized stateful workloads |
| Resources | Namespace, log config, standard resource quota | Quota increase with approval | Unintegrated specialized databases |
| Data | Non-sensitive dev data | Internal data with extra controls | Data requiring strict isolation |
| Usage channel | Portal and API with shared policies | Reviewed template customization | Ad-hoc edits to platform policies |

Versions, limits, and scope in this table only illustrate how to communicate product boundaries. An organization must select them based on its real infrastructure and regulations, rather than copying defaults blindly.

### 4.3. Avoiding Vague Promises

Phrases like "fast deployment," "production-ready," "secure by default," or "24/7 support" mislead users when criteria are missing. Replace them with observable descriptions:

- "Self-create a service" → **Done when** repository, pipeline, catalog entry, and first test deployment succeed.
- "Safe deployment" → **Specific controls** including permission checks, no secrets in logs, image and quota policies, and rollback path.
- "Fast support" → **Channel, support hours, triage rules, and response expectations** by impact level.
- "Backups included" → **Which data is backed up, frequency, retention, restore permissions, and committed RPO/RTO if any**.
- "Self-service capable" → **Which tasks and request types are fully automated**, and which still require approval.

## 5. Turning Each Capability into a Product Commitment

For IDP capabilities that users depend on regularly, maintain a **capability contract** (an expectation agreement for the capability). This can be a documentation page, catalog metadata, or a manifest managed by the platform team. It describes what users can expect, rather than just listing UI buttons and endpoints.

A commitment should contain:

| Field | Questions to answer |
| --- | --- |
| **Name, purpose, owner** | What job does the capability solve, and which team is accountable? |
| **Audience and prerequisites** | Who can use it, and what accounts/permissions/conditions are required? |
| **Required inputs** | Parameters, metadata, quotas, data classification, and where config comes from? |
| **Outputs and completion criteria** | What resources/states do users receive; how do they know it succeeded? |
| **Supported / out-of-scope boundaries** | Which workloads, environments, regions, versions, and limits are committed? |
| **Error and retry behavior** | Are there error codes, statuses, remediation steps, duplicate handling, and rollback? |
| **Policies and accountabilities** | Policies, approvals, audit, resource owners, and user obligations? |
| **Service levels** | Appropriate SLIs/SLOs, measurement windows, support hours, escalation channels? |
| **Lifecycle and compatibility** | Versioning, change schedule, migration, deprecation, and resource deprovisioning? |
| **Cost / quotas** | Usage caps, allocation tags, budgets, who pays incurred costs? |

A critical point is the **definition of done**. For example, an API returning HTTP 202 only means the request was accepted for processing; it does not prove the namespace or database is ready to use. The contract must specify how to track asynchronous tasks and which state denotes completion.

### 5.1. Example: "Self-Service PostgreSQL for Dev/Test"

**Value proposition:** Application teams can self-provision a PostgreSQL instance for development or testing with consistent configuration, clear ownership, and explicit cost limits.

**Sample capability specification:**

| Item | Illustrative commitment |
| --- | --- |
| Users | Application teams with a workspace and resource-creation permissions |
| Scope | Published PostgreSQL versions, dev/test environments in supported regions |
| Prerequisites | Resource has owner, project label, budget, and available quota |
| Inputs | Name, environment, storage capacity, instance size, owner, expiration date |
| Outputs | Resource ID, internal endpoint, secret reference, ready status, usage dashboard |
| Success | READY state, connection check from authorized workload succeeds |
| Exclusions | Production SLA, cross-region HA, custom RPO/RTO recovery, other DB engines |
| Safety | Role-based IAM, network policy, appropriate encryption, audit, no passwords in standard responses |
| Operations | Displays status and errors; supports help, renewal, and deletion workflows |
| Cost | Quotas and cost labels enforced; expiring resources receive notice before reclamation |

Clarify **who operates the database**. If the IDP only runs the provisioning workflow while a separate database team handles backups and incidents, publish both points of contact instead of vaguely stating "managed by Platform."

### 5.2. Catalog-Usable Manifest Example

Illustrative example; **not a standard schema of any specific IDP tool**:

~~~yaml
apiVersion: platform.example.org/v1
kind: CapabilityOffering
metadata:
  id: postgres-devtest
  title: PostgreSQL self-service - dev/test
  owner: platform-team
spec:
  valueProposition: "Cap PostgreSQL dev/test khong can ticket thu cong"
  audience:
    - application-team
  supportTier: standard
  eligibleEnvironments:
    - dev
    - test
  supportedRegions:
    - region-a
  prerequisites:
    - "Nguoi yeu cau co quyen resource.create"
    - "Du quota va ngan sach"
  inputs:
    - resourceName
    - environment
    - storageGiB
    - owner
    - expiresAt
  outputs:
    - resourceId
    - state
    - endpoint
    - secretReference
  readyCondition: "state=READY and connectivityCheck=PASS"
  exclusions:
    - production
    - cross-region-replication
  limits:
    maxStorageGiB: 100
    requireExpiry: true
  support:
    channel: "#platform-help"
    hours: "business-hours"
    runbook: "https://docs.example.org/platform/postgres-devtest"
  lifecycle:
    version: "1"
    status: generally-available
    deprovisionSupported: true
~~~

Note that the example uses structural keys in English for easy mapping to a hypothetical API; explanations, chosen limits, support hours, and enforcement must still be tailored to reality.

**A manifest alone does not create a commitment.** Publish it only when workflows, documentation, policies, support channels, and measurement are ready to fulfill what is declared.

## 6. Operational Commitments: SLIs, SLOs, SLAs, and Accountabilities

Users need to know how reliably the IDP operates. To express this accurately, distinguish:

- **SLI (Service Level Indicator):** a quality measurement, such as provisioning request success rate or processing latency.
- **SLO (Service Level Objective):** an internal target for an SLI over a measurement window, e.g., "95% of eligible requests provisioned successfully within 20 minutes, measured monthly."
- **SLA (Service Level Agreement):** a formal agreement between parties, typically tied to obligations and remedies when missed; not synonymous with an SLO.

For an internal IDP, start with measurable **SLIs and SLOs**. Only use the term "SLA" if the organization actually has corresponding binding agreements.

### 6.1. Aligning SLOs with Journeys, Not Just Components

Illustrative examples:

| Capability | Recommended SLI | Hypothetical SLO | Measurement notes |
| --- | --- | --- | --- |
| Catalog search | Query success rate, search latency | 99.5% of valid queries succeed monthly | Technical success still requires verifying metadata accuracy |
| Bootstrap template | Rate of runs generating all artifacts and passing sample build | 97% of eligible runs succeed monthly | Separate platform errors, template bugs, and user code edits |
| Namespace provisioning | Time from request validation to READY state | 95% of valid requests ready within 15 minutes | Include actual downstream workflow wait times |
| IDP Portal/API | Rate of valid requests served | 99.9% over a 30-day rolling window | Healthy portal does not guarantee provisioning works |
| Progress visibility | Rate of long-running requests with queryable status | 99% of in-flight requests expose live status | Alert when requests get stuck |

Levels in this table are **not industry standards or mandatory commitments**. Targets must be chosen from baselines, user needs, and the cost of reliability.

With a 99.9% availability SLO over 30 days, the theoretical error budget for that time-based SLI equals roughly **43.2 minutes** of non-compliance. Clearly define which minutes count as errors; do not exclude downstream dependency failures just to make numbers look better.

### 6.2. Avoiding Commitments Beyond Your Control

An IDP can guarantee **pipeline generation from a template**, but not necessarily the uptime of an **application service** built by another team. An IDP can provision a cloud-managed database, yet not automatically own all backup, restore, and cross-region support terms.

A responsibility boundary matrix:

| Area | Default responsibility to publish | What must be clarified |
| --- | --- | --- |
| Templates and bootstrap policies | Platform team | Versions, template bugs, and upgrade path |
| Application code | Development team | Testing, business logic, runtime bugs |
| Shared pipelines | Platform team or DevEx team | Pipeline engine and supported configurations |
| Release decisions | Development team with org controls | Who approves, who rolls back, and when |
| Application runtime infrastructure | Per platform/SRE/cloud model | Infrastructure SLO differs from app SLO |
| Data storage resources | Per managed service/database team contract | Backup, retention, RPO/RTO, and restore duties |
| Multi-team incidents | Platform on-call point of contact | Incident detection, communication, and escalation |

A RACI or detailed responsibility chart may be needed in larger organizations. The core requirement: **users know who is accountable for which outcome** and the incident path.

### 6.3. Support Commitments Are Part of the Product

Beyond technical metrics, a capability should state:

- Request and incident intake channels: portal, tickets, chat, or on-call rotation.
- Support hours: business hours vs. 24/7, and for which severity levels.
- Impact classification: a full golden path outage differs from a single user error.
- Response expectations, status updates, and escalation paths.
- Self-help guides, runbook links, and announced maintenance/change windows.

Do not advertise "24/7" when the team only collects automated alerts without human on-call responders. Separate **24/7 automated monitoring** from **human support commitments**.

## 7. Integrating Guardrails into the Committed Scope

Guardrails enable users to self-serve within acceptable bounds. They must be designed alongside platform capabilities, not bolted on after access is opened.

| Guardrail | When enforced? | Information users need to see |
| --- | --- | --- |
| **Authentication / authorization** | Before viewing or creating resources | Which permissions are needed and how to request them |
| **Quotas / budgets** | During configuration and before provisioning | Max limit, current usage, options to downsize or request increase |
| **Policy-as-code** | When evaluating config or deployment | Violated policy, reason, example fix |
| **Safe template defaults** | During service creation | Applied configs and which fields may be overridden |
| **Audit / ownership** | Across the entire lifecycle | Who requested, who owns, change history |
| **Secret management** | When creating and consuming credentials | Secret reference path and access rules, never exposing secrets |
| **Resource lifecycle** | On creation, renewal, owner transfer, deletion | Expiration, dependencies, cost, reclamation impact |

### 7.1. Exceptions Must Be a Transparent Workflow

Not every need fits the golden path. When a team requires resources above quota or a specialized workload, the IDP should offer an exception path:

~~~mermaid
flowchart TD
    A["User submits request"] --> B{"Eligible / within quota?"}
    B -->|Yes| C["Run self-service golden path"]
    B -->|No| D["Display reason + options"]
    D --> E{"Reviewed exception type exists?"}
    E -->|Yes| F["Submit request, owner, and rationale"]
    F --> G["Security, cost, operations review"]
    G --> H{"Approved?"}
    H -->|Yes| I["Grant time-bound permission / resource"]
    H -->|No| J["Explain and suggest alternatives"]
    E -->|Not yet| J
    C --> K["Track status and outcomes"]
    I --> K
~~~

Exceptions should capture approver, rationale, scope, expiration or review date, audit trail, and operational accountability. Never open a "bypass all policies" switch just to inflate self-service rates.

If identical exceptions recur frequently, the platform team should consider expanding standard scope instead of maintaining a manual workaround indefinitely.

## 8. API Contracts and Self-Service Behavior

A capability is truly self-service only if users understand **how to start, monitor, troubleshoot, and complete** it. This is especially critical for asynchronous tasks like creating a database or namespace.

### 8.1. Resource Provisioning Flow Example

A hypothetical API might accept a request:

~~~http
POST /v1/resource-requests
Idempotency-Key: req-team-a-orders-db-001
Content-Type: application/json

{
  "offeringId": "postgres-devtest",
  "owner": "team-orders",
  "environment": "test",
  "storageGiB": 20,
  "expiresAt": "2027-03-01"
}
~~~

The response indicates the **request was accepted**, not yet that the resource is ready:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{
  "requestId": "r-6ac2",
  "state": "PENDING",
  "statusUrl": "/v1/resource-requests/r-6ac2"
}
~~~

Users query status and receive one of: pending, provisioning, ready, failed, or policy-denied. Example upon completion:

~~~json
{
  "requestId": "r-6ac2",
  "state": "READY",
  "resourceId": "db-orders-test-01",
  "endpoint": "orders-test.db.internal",
  "secretReference": "secret://team-orders/orders-test",
  "owner": "team-orders"
}
~~~

These snippets illustrate a contract, not an actual product's API. Real implementations must address security, error-code standards, async states, TTLs, response read permissions, and resource access constraints.

### 8.2. Behaviors That Must Be Consistently Committed

**Deduplication:** Implement proper idempotency or request identifiers, especially when networks drop and clients retry.

**Status tracking:** Provide request ID, progress state, error events, and history lookup. Users should not have to ask in chat "is my database ready yet?".

**Actionable errors:** For instance, "QUOTA_EXCEEDED: team using 90/100 GiB, requested 20 GiB" is far more helpful than "Internal Error." Never leak secrets or sensitive internals in messages.

**Cross-interface consistency:** Portal, CLI, and API enforce identical policies and states. UX differences must never create control bypasses.

**Deprovisioning and lifecycle:** If creation is supported, clarify whether updates, upgrades, renewals, owner transfers, and deletion are supported. Provisioning without deprovisioning accumulates cost and risk.

**Partial failure behavior:** If the repository was created but the database failed to provision, users need to know what exists, what can be retried, and how to clean up.

## 9. Selecting an MVP Scope That Can Be Delivered End-to-End

An IDP MVP should be one **complete, useful journey** for a defined user group, rather than disconnected features. A service-creation flow only ends when users can genuinely run or deploy according to the published goal.

How to scope:

1. **Choose a high-frequency or high-pain JTBD:** e.g., creating a new HTTP service.
2. **Capture baseline:** current lead time and manual touches, common errors, ticket volume.
3. **Select a narrow eligible slice:** one runtime, one environment, one quota tier.
4. **Define end-of-journey success:** service has repository, pipeline, catalog entry, and test deployment.
5. **Embed mandatory constraints from the start:** permissions, metadata, quotas, policies, and audit.
6. **Separate current commitments from roadmap:** advertise only capabilities that actually work and are supported.
7. **Run pilot and re-measure:** completions, duration, errors, manual interventions, costs, and feedback.
8. **Expand one dimension at a time:** add runtimes, environments, or resources as evidence and operational capacity permit.

Example decision table:

| Item | Include in MVP? | Defer / evaluate separately | Rationale |
| --- | --- | --- | --- |
| One standard HTTP template | Yes | Other runtimes | Limit variants while validating journey |
| Dev/test namespace provisioning | Yes | Production and custom configs | Control risk and cost |
| Policies, owner, quota, audit | Yes | — | Prerequisite for safe self-service |
| CI/CD to test deploy | Yes | Advanced progressive delivery | Need end-to-end journey outcome |
| Docs, status, errors, support | Yes | Broad UI customization | Build trust and usability |
| Multi-region HA, advanced backup | Only if in MVP promise | Separate review | Never implicitly accept unresourced liability |

Avoid two extremes: scoping an MVP so broadly that no journey is reliable, or stripping minimal security/operational controls just to demo something once.

## 10. Measuring Whether Value Was Delivered

Metrics should track the **promise**, **usage within eligible scope**, and **operational health**.

| Promise | Primary metric | Supporting / guardrail metrics |
| --- | --- | --- |
| Create services without waiting on tickets | Eligible self-service completion rate | Support touches per 100 requests; drop-off rate |
| Shorten startup time | p50/p75/p90 from request to first test deploy | Per-step durations, approval waits, retry errors |
| Reliable resource provisioning | Rate reaching READY within target time | Provisioning errors, orphaned resources, retry volume |
| Easy discovery and operations | Owner/runbook lookup accuracy, task feedback | Missing/stale metadata rate; recurring questions |
| Safe within bounds | Policy compliance rate, incident count | Security violations, quota overruns, incurred costs |
| Support as expected | Response and resolution times by severity | Escalation counts, post-support satisfaction |

### 10.1. Proper Denominators to Avoid Misreading "Adoption"

Suppose a month sees 100 service-creation requests:

- 70 requests fall within published golden path scope.
- 56 of the 70 eligible requests complete via self-service.
- 14 eligible requests require intervention or fail.
- The remaining 30 requests target unsupported runtimes or environments.

Then:

- **Self-service completion rate within eligible scope:** 56 / 70 = **80%**.
- **Request coverage by current scope:** 70 / 100 = **70%**.
- **Overall requests resolved completely via golden path:** 56 / 100 = **56%**.

Reporting only 80% hides the 30% unserved demand. Reporting only 56% hides strong progress inside the MVP slice. **All three numbers provide distinct perspectives** and inform whether to fix the current experience or expand scope.

### 10.2. Measurements Must Match Acceptance Criteria

Define events before instrumenting telemetry:

- **Start:** user initiates an eligible request, not when an internal job starts running.
- **Success:** outcome ready to use per contract, not merely HTTP 200 or 202.
- **Failure:** incomplete or errored request with root cause; do not exclude hard failures to inflate rates.
- **Manual intervention:** someone other than the requester manually provisions resources or fixes workflows.
- **Scope eligibility:** determined from request parameters and supported scope at submission time, including offering version.

Segment by new/returning users, runtime, environment, team, and version. Report sample sizes, measurement windows, and variance before drawing conclusions.

### 10.3. Do Not Equate Organizational Impact with Usage Counts

Portal logins, API calls, or created templates are activity signals. They do not automatically prove faster time to market or lower developer cognitive load.

To evaluate broader impact, combine:

- Interviews and post-task surveys after journey completion or failure.
- Time to first deployment and number of tool switches.
- Recurring support tickets, misconfiguration counts, and actual wait times.
- Software delivery metrics where baselines exist; avoid attributing every shift solely to the IDP since team size, product complexity, and architecture also influence them.

## 11. Managing Commitments as the Product Evolves

Every capability has a lifecycle. Adding a runtime, changing a template, or retiring a version can impact dozens of application teams. Commitments therefore require **owners, versions, and change processes**.

### 11.1. Lifecycle States Should Be Explicit

| State | Usage expectation | Platform team responsibilities |
| --- | --- | --- |
| **Experimental / preview** | Controlled trials; interfaces may change | Publish limits, pilot participants, feedback channel |
| **Generally available / supported** | Matches published scope with formal support | Maintain SLIs/SLOs, docs, incidents, owner, and roadmap |
| **Deprecated** | Remains operational during transition; migration encouraged | Announce reason, cutoff date, migration guide, remaining support scope |
| **Retired / removed** | Rejects new requests; legacy capability decommissioned per plan | Verify zero dependencies, clean up resources, retain needed records |

Flipping from supported to deprecated without an upgrade path leaves dependents stranded. Breaking changes require planning, impact analysis, and timely communication.

### 11.2. Establishing a Scope-Change Process

Responsible changes typically follow this sequence:

1. **Propose:** state demand, affected capability components, target users, and value.
2. **Assess:** evaluate security, reliability, cost, versioning, support, and accountability impacts.
3. **Test:** validate templates/APIs/workflows on committed scenarios; test failure and rollback paths.
4. **Update contract:** scope matrix, docs, catalog, quotas, SLIs/SLOs, and lifecycle status.
5. **Communicate:** describe change and impact, effective date, migration path, Q&A channel.
6. **Monitor post-release:** compare actual behavior against commitments, incidents, tickets, and feedback.
7. **Adjust:** fix root causes when SLOs slip or promises no longer fit.

Never delete a capability from the catalog simply because backend code was turned off; account for remaining consumers and deprovisioning obligations.

## 12. Applied Scenario: Defining the Platform's Promise

**Hypothetical scenario:** Anh Duong Corp has 18 product teams. Each quarter sees roughly 60 new service requests, mostly HTTP services for dev and test. The current flow requires filing tickets for repositories, requesting namespaces, stitching pipelines, and asking how to attach dashboards. Many teams report they "do not know which requests can be self-served."

The platform team initially wrote a backlog of: "Build developer portal," "Integrate Terraform," "Make 10 templates," "Add catalog." None of these specify what outcomes users will achieve.

### 12.1. Clarifying Needs and the Promise

The team observes three service-creation journeys and reviews ticket data. They find 70% of requests match a common HTTP service pattern, and delays come mainly from waiting for resource provisioning. They write:

> "Teams authorized to create HTTP services in dev/test can self-create a repository from a supported template, provision a namespace, and deploy their first test build, receiving an owner, pipeline, dashboard, and operational guide. Requests outside supported runtimes, quotas, or environments have a clear exception path."

That promise specifies users, conditions, and outcomes; the technical backlog is then ordered by the capabilities required to fulfill it.

### 12.2. Publishing Scope and Accountabilities

**Hypothetical pilot phase:**

| Item | Published commitment |
| --- | --- |
| Audience | Three onboarded pilot application teams |
| Workload | Stateless HTTP with two supported runtimes |
| Environment | Standard dev/test |
| Tasks | Create repository, metadata, namespace, pipeline, test deploy, dashboard |
| Limits | Per-team quota; production and stateful workloads out of scope |
| Success | Successful test deployment, log access, and owner |
| Platform incidents | Business-hours support channel, self-help docs, clear owner |
| Exceptions | Review form for larger quotas and specialized workloads |
| Lifecycle | Versioned template, upgrade path, change notifications |

The platform team applies the "supported" label only after testing happy paths, failures, rollbacks, and assigning support ownership. All SLO numbers must be grounded in actual measurement and operational capacity.

### 12.3. Validating Through User Behavior

Post-pilot, the team can observe:

- Do eligible users complete the journey on their own?
- Do newcomers find the right template and know the next step?
- Do any requests get stuck in "in progress" without clear reasons?
- Do users understand quota limits and how to request exceptions?
- Which tasks still force users to message the platform team despite docs claiming self-service?
- Do costs and unowned resources rise after lowering creation barriers?

If completion is high yet most teams need production or unsupported runtimes, the roadmap should evaluate expanding **coverage**. If coverage is high yet completion is low, prioritize fixing **reliability and UX** of existing capabilities.

## 13. Pre-Publication Checklist for an IDP Capability

Use this checklist during product reviews before expanding user access:

| Review question | Minimum evidence |
| --- | --- |
| Are users and JTBD concrete? | Verified segment, situation, and need |
| Is the promise tied to outcomes? | Expected outcomes and journey metrics |
| Is scope transparent? | In-scope/out-of-scope, environments, versions, quotas |
| Are outputs verifiable? | Ready condition, smoke test, or equivalent check |
| Can basic errors be self-resolved? | Status, error codes, retry guidance, runbook |
| Are guardrails consistently enforced? | IAM, policies, quotas, audit, secrets, ownership |
| Are support and escalation defined? | Owner, channel, hours, severity tiers, handling path |
| Is end-to-end measurement in place? | SLIs, windows, denominators, telemetry, baseline |
| Is there an exception path? | Review process and liability boundaries |
| Is the lifecycle complete? | Versioning, changes, upgrades, deprecation, resource reclamation |

If a critical criterion is missing, keep the preview label, narrow scope, or add prerequisites before making a formal support commitment.

## 14. Practice Exercise

A platform team plans to announce "Self-service database creation for all developers." In reality, only PostgreSQL in dev is automated, with default quotas, no request status tracking, no deletion flow, and users must message SREs to retrieve passwords.

Complete these tasks:

1. Rewrite the **value proposition** with segment, job, outcome, and conditions.
2. List **standard, conditional, and out-of-scope boundaries**, covering environments, database types, permissions, and data classifications.
3. Draft a **capability contract** with at least eight published fields.
4. Identify three **gaps between the promise and current capabilities**, proposing fixes before moving to supported status.
5. Define two **outcome metrics**, two **operational/guardrail metrics**, and start-end event definitions.
6. Describe how to handle requests from teams needing production with sensitive data, currently out of scope.

**Sample answer:** Narrow the promise to "provision dev PostgreSQL for authorized teams within available quotas." Keep preview status while adding READY/FAILED states, secure secret references, and deprovisioning; publish support owner and limits. Measure eligible completion rate without SRE help and time from start to passing connection check; monitor policy violations and unowned resources. For production with sensitive data, provide a separate review path instead of letting users bypass policies.

## 15. Key Takeaways

- **Value proposition** answers what outcome users achieve; **capability** answers what the platform enables them to do; **commitment** answers what is reliably supported under which conditions.
- IDP scope must be explicit across users, workloads, environments, resources, data, quotas, and lifecycle; distinguish standard, assisted, preview, and unsupported.
- A published capability requires an owner, inputs, outputs, completion criteria, errors, policies, support, metrics, and a change plan.
- Self-service is trustworthy only when users can travel from **request** to **ready-to-use outcome**, including status visibility, error recovery, and resource reclamation.
- Measure both **in-scope effectiveness** and **demand coverage**, alongside security, operational, and cost guardrails.
- Start with a narrow yet complete journey, expanding commitments in line with real capacity and user evidence; never let planned roadmap items be mistaken for production-ready services.

**Self-check question:** A team advertises that its IDP "supports production deployments" because the portal has a Deploy button, yet lacks rollback, an on-call owner, and defined support hours. What evidence and boundaries would you require before accepting this commitment?
