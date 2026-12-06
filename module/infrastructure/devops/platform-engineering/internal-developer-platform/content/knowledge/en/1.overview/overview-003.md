# Concept Map: Users, Platform Capabilities, Services, Environments, and Workflows

An **Internal Developer Platform (IDP)** is an internal product that helps developers self-execute tasks such as creating services, provisioning resources, deploying, and operating along standard paths. To build this platform consistently, an organization needs a shared **language describing its core objects**, rather than starting by picking a portal, CI/CD tool, or Kubernetes.

Five questions shape the concept map:

1. **Who** uses the platform and who is accountable for the results?
2. **Which capabilities** does the platform provide as self-service?
3. **Which services or resources** are created, modified, or operated?
4. **Which environments** are affected, and under what security and reliability limits?
5. **Which workflows** turn requests into verifiable outcomes?

These five concept groups connect **service catalogs, software templates, golden paths, self-service APIs, guardrails, observability, and lifecycle management**. This lesson focuses on the relationships between these groups, how they are represented in a platform model, and common confusions that turn an IDP into a disconnected collection of tools.

## 1. High-level map: from intent to outcome

| Question | Concepts | Illustrative example |
| --- | --- | --- |
| Who wants to act? | User, team, role, owner, machine identity | A developer on team-checkout creates a new service. |
| What can the platform do? | Capability, offering, API, template, golden path | Create an HTTP service, provision PostgreSQL, deploy to staging. |
| What is being changed? | Service, deployment, resource, dependency | The orders-api service uses PostgreSQL. |
| Where does it happen? | Environment, tenant, project, runtime, region | Staging in an approved project and cloud region. |
| How is it executed? | Workflow definition, workflow run, policy, approval | Check permissions, create repo, provision resources, deploy, and update catalog. |

~~~mermaid
flowchart TB
    subgraph A["Users and accountability"]
      U["Developer / Platform / SRE / Security"]
      T["Teams and service owners"]
    end
    subgraph B["Platform experience"]
      E["Portal / CLI / Self-service API"]
      C["Service catalog"]
      P["Capabilities"]
      G["Templates / golden paths"]
    end
    subgraph D["Managed objects"]
      S["Service"]
      V["Environment"]
      R["Resources / dependencies"]
    end
    subgraph X["Execution and controls"]
      W["Workflow / execution"]
      POL["Identity / policy / quota"]
      BACK["Git / CI-CD / IaC / runtime / observability"]
    end
    U -->|"submits request"| E
    T -->|"owns"| S
    E -->|"discovers"| C
    E -->|"uses"| P
    G -->|"recommends usage"| P
    P --> W
    W <--> POL
    W -->|"creates / updates"| S
    W -->|"provisions / modifies"| R
    W -->|"targets"| V
    W --> BACK
    S -->|"deploys to"| V
    S -->|"depends on"| R
    C -. "displays metadata" .-> S
    BACK -. "syncs status" .-> C
~~~

This is a **reference model**, not a mandatory architecture. A platform may use Git as a declarative interface instead of a portal; use pipelines instead of a dedicated workflow engine; and deploy to PaaS, Kubernetes, or virtual machines. The meaning of these relationships remains useful even as technologies change.

## 2. Users, actors, roles, and owners

The **users** group is not limited to developers clicking in a portal. It also includes approvers, operators, platform product owners, and machine identities acting on behalf of humans.

| Entity | Action or need | Scope of responsibility |
| --- | --- | --- |
| **Application developer** | Initialize repositories, provision resources, build, deploy, inspect logs. | Code quality, application behavior, and requesting appropriate resources. |
| **Tech lead / service owner** | Manage service lifecycle and reliability. | Technical decisions, ownership, documentation, cost, and assigned standards. |
| **Platform engineer** | Design APIs, templates, golden paths, workflows, and integrations. | Quality and operations of platform capabilities. |
| **SRE / operations** | Track reliability, incidents, and runtime capacity. | SLOs, observability, and operational support depending on org model. |
| **Security / compliance** | Define permissions, guardrails, and control evidence. | Policies and risk-based exception reviews. |
| **Platform product owner** | Understand internal user needs and prioritize improvements. | Product roadmap, adoption, experience, and feedback. |
| **Machine identity / workload identity** | Call cloud APIs, deploy, or read secrets under delegation. | Minimal technical permissions and auditability; never replaces a business owner. |

### Actor and owner are distinct relationships

An **actor** is the principal initiating or performing an action. An **owner** is the team or individual with long-term accountability for a service, resource, or capability.

For example, developer An submits a request to create `orders-api`. The request records An as the actor; the service owner is `team-checkout`; the workflow executes under the technical identity `platform-provisioner`. A production approver, if required, may be someone else entirely.

~~~yaml
# Illustrative example, not an official schema.
request:
  id: req-1042
  requestedBy: user-an
  actingTeam: team-checkout
  action: create-service
  targetService: orders-api
  environment: staging
execution:
  identity: platform-provisioner
ownership:
  serviceTeam: team-checkout
~~~

If every object uses a single `owner` field without conventions, the organization will struggle to answer: "Who requested this?", "Who approved it?", "Which account executed it?", and "Who is accountable when a resource is abandoned?"

### Permission models must be context-aware

Permissions typically depend on **actor + action + object + environment + context**. A developer may deploy their team's service to staging but cannot delete a production database. One member can belong to multiple teams; one team can own multiple services. Permissions should therefore never be inferred solely from an account name or service name.

**Authorization** checks whether an action is permitted; **ownership** establishes accountability for an object. Both concepts may draw from different data sources, but they must be linked via stable identifiers.

## 3. Platform capabilities: defined by user outcomes

A **platform capability** is an ability provided by the platform so users can achieve a concrete outcome. A capability should be named and contracted around **work intent**, not tied directly to tool names.

| Capability | Outcome received by the user | Execution components that may be used |
| --- | --- | --- |
| **Bootstrap service** | Repository, starter code, test structure, and pipeline links. | Git provider, scaffolder, catalog. |
| **Provision database** | Database with owner, quota, permissions, and secure connection info. | IaC, cloud database API, secrets manager. |
| **Deploy service** | A version running in the target environment with rollout status. | CI/CD, GitOps, Kubernetes, or PaaS. |
| **Expose endpoint** | Route, DNS, TLS, and appropriate access controls. | Ingress, API gateway, service mesh, or networking. |
| **Enable observability** | Logs, metrics, traces, alerts, and dashboard links. | Telemetry, log/metric/tracing platform. |
| **Manage resource lifecycle** | View, update, upgrade, and decommission resources. | Platform API, IaC, infrastructure systems. |

A well-designed platform capability has a **usage contract**:

1. **Purpose:** what task does it solve, and which user cohorts are supported?
2. **Inputs:** name, owning team, environment, workload, plan, and required parameters.
3. **Outputs:** under what criteria is the resource, service, or change considered complete?
4. **Constraints:** quotas, allowed environments, permissions, data policies, and supported options.
5. **Status and errors:** request ID, per-step status, actionable errors, and support path.
6. **Lifecycle:** how to create, read, modify, and decommission; retry behavior and duplicate prevention.
7. **Operations:** capability owner, version compatibility, support, and reliability targets.

For example, "Provision PostgreSQL" is not simply invoking an IaC module. It must publish capacity plans, environment scope, backups, networking, IAM, secrets, readiness state, costs, and procedures for modifying or deleting the resource.

### Capability, offering, template, and golden path

- **Capability** describes an ability by outcome: provision a database, deploy a service, create an environment.
- **Offering / plan** is a variant with explicit bounds: staging PostgreSQL on a small or medium plan.
- **Software template** is an initialization skeleton of code/config: e.g., an HTTP service with health checks, pipeline, and Dockerfile.
- **Golden path** is a recommended end-to-end journey: e.g., create an HTTP service, issue identity, run checks, deploy to staging, and open a dashboard.
- **Portal, CLI, API** are the interfaces used to invoke these capabilities.

One golden path can compose multiple capabilities; one capability can be reused across multiple golden paths. Separating these concepts prevents the platform from rewriting provisioning logic for every template.

## 4. Service, deployment, and resource are distinct objects

In everyday engineering, the word **service** is sometimes used for the source component, the deployment process, and running instances alike. For an IDP, these must be distinguished to avoid data ambiguity.

| Object | Meaning | Example |
| --- | --- | --- |
| **System / domain** | Group of components serving a business domain. | Checkout system. |
| **Service / component** | Logical software unit with its own function, owner, and lifecycle. | `orders-api`. |
| **Build artifact** | Releasable build output with a version or digest. | Container image version `1.8.2`. |
| **Deployment** | Running a specific version/configuration in an environment. | `orders-api` version `1.8.2` in staging. |
| **Runtime instance** | Actual process, pod, VM, or job executing the software. | Three `orders-api` pods. |
| **Resource** | Managed infrastructure supporting the application. | Database, bucket, queue, secret reference. |
| **Dependency** | Consumption relationship between a service and another resource/service. | `orders-api` calls `inventory-api` and reads PostgreSQL. |

A service can have multiple deployments. A deployment can comprise multiple instances. A service can use multiple resources; a resource can be shared across multiple services under policy. Hence, there is no mandatory equivalence of "one service = one pod = one database."

### Example: multiple deployments of one service

~~~mermaid
flowchart LR
    S["Service: orders-api"]
    D1["Deployment: orders-api / staging"]
    D2["Deployment: orders-api / production"]
    E1["Environment: staging"]
    E2["Environment: production"]
    R1["PostgreSQL: orders-staging"]
    R2["PostgreSQL: orders-prod"]
    S --> D1
    S --> D2
    D1 --> E1
    D2 --> E2
    D1 --> R1
    D2 --> R2
~~~

If staging runs version `1.9.0` while production remains on `1.8.2`, you cannot store a single `version` field on the logical service and treat it as the state of both environments.

### Object lifecycles

A service may pass through **proposed → initializing → active → deprecated → retired**. A resource has its own lifecycle **requested → provisioning → ready → updating → deleting → deleted**, along with error states. A deployment also has its own rollout status, health, and release history.

Never assume deleting a repository automatically deletes its database or data. When decommissioning a service, review owners, dependencies, shared resources, backups, retained data, DNS, secrets, alerts, and access permissions.

## 5. Environment is a logical context, not synonymous with a cluster

An **environment** defines where a workload is deployed and operated, as well as the applicable constraints: permissions, isolation level, data rules, quotas, costs, reliability, and permitted change types.

| Attribute | Development / test | Staging | Production |
| --- | --- | --- | --- |
| **Purpose** | Development and experimentation. | Pre-release integration verification. | Live operations. |
| **Data** | Usually synthetic or sanitized data. | Per testing needs and policies. | May hold real data with strict controls. |
| **Permissions** | Broader self-service within quotas. | Self-service with standard checks. | Restricted and risk-controlled. |
| **Reliability** | As needed; may be paused when idle. | Mirrors key test conditions. | Governed by business SLOs. |
| **Cost management** | Small plans, optionally with TTL. | Sized appropriately for testing. | Based on load, redundancy, and budget. |

These are common examples, not universal rules. Staging may process sensitive data and require production-grade controls.

### Separating environment names from physical deployment targets

A user may request "deploy to staging," while the system maps it to:

~~~text
Environment: staging
  -> cloud account / project
  -> allowed region
  -> cluster or PaaS runtime
  -> team namespace or application space
  -> corresponding network, identity, secrets, quotas, and policies
~~~

This mapping can change when the organization migrates clusters without forcing developers to relearn the entire workflow. However, critical requirements such as data residency, latency, isolation, or availability levels must be exposed in capability contracts when they affect system behavior.

### Environment and tenant

An environment describes deployment context; a **tenant** describes the boundary of users, organizational units, or teams requiring isolation. One tenant can have multiple environments; one environment can host multiple tenants if the platform provides proper isolation mechanisms. Do not assume every team gets its own cluster or every cluster equals one environment.

## 6. Workflow: from request to verifiable state

A **workflow definition** describes the steps, conditions, and policies of an operation. A **workflow run** is a specific execution instance with its own inputs, actor, target, timestamps, execution steps, and outcome.

Example:

- Workflow definition: `create-http-service`, version 3.
- Workflow run: `req-1042`, actor `user-an`, target `orders-api/staging`.
- Workflow steps: `validate-request`, `create-repository`, `provision-identity`, `provision-database`, `deploy`, `publish-catalog`.

A reference state model:

~~~text
requested -> validating -> accepted -> running -> succeeded
                |             |          |
              rejected      waiting     failed
                              |          |
                              +------> retrying -> running

cancel_requested -> canceled (if safely and successfully canceled)
~~~

These states are not a universal standard; what matters is distinguishing **request received**, **waiting**, **executing**, and **output genuinely ready**. Workflows can run asynchronously, include parallel steps, await approvals, or fail partially.

### Automation vs. orchestration

**Automation** performs a single task automatically, such as creating a repository or deploying a manifest. **Orchestration** coordinates multiple tasks across systems, managing dependencies, retries, and state. A workflow is the conceptual interface of a journey; it can be implemented via CI/CD pipelines, a workflow engine, GitOps, or a custom orchestrator.

### Questions a workflow contract must answer

1. Who is allowed to submit requests, and what constitutes valid input?
2. Which steps are automated, and which require policy checks or approvals?
3. When is a request complete: when the creation command is dispatched, when the resource is created, or when a live endpoint is responding?
4. Where do users inspect per-step status, error causes, and outputs?
5. Will retrying create duplicate resources or corrupt state?
6. How is a partially executed request canceled or rolled back?
7. How are decisions and changes recorded for audit?

A good IDP does not need to hide all technical details, but it must expose enough **status and next actions** so users do not have to repeatedly ping the platform team.

## 7. Relationships and cardinalities in the conceptual model

The relationships below should be agreed upon among Platform Engineering, application teams, SRE, and security:

| Relationship | Meaning | Points to clarify |
| --- | --- | --- |
| Team **owns** Service | Team accountable for maintaining the service. | Primary owner, support contact, handling team changes. |
| Team **owns** Resource | Team accountable for resource cost and lifecycle. | Distinct from creating actor or machine identity. |
| User **requests** WorkflowRun | Person submitting a change request. | Audit trail, permissions, team, and submission context. |
| Capability **exposes** Operation | Capability providing contracted operations. | API version, input/output, and completion criteria. |
| WorkflowRun **targets** Service/Environment | Execution instance acting on an object and context. | Prevents privilege escalation or wrong-environment changes. |
| Service **has** Deployment | A service has deployments across environments. | Per-environment version, status, and config. |
| Deployment **runs in** Environment | Deployment belongs to a logical context. | Physical target, quotas, policies. |
| Service **depends on** Resource/Service | Functional and resource dependencies. | Dependency direction, owner, sharing, deletion impact. |
| Catalog **indexes** Service | Discovery hub for metadata and links. | Data sources, freshness, actual state. |
| Policy **governs** Action | Constrains who can perform what under which conditions. | Enforcement points, exceptions, and evidence. |

~~~mermaid
flowchart TB
    TEAM["Team"] -->|"owns 1..n"| SVC["Service"]
    USER["User"] -->|"requests 0..n"| RUN["Workflow run"]
    CAP["Capability"] -->|"invoked by"| RUN
    RUN -->|"targets"| SVC
    RUN -->|"targets"| ENV["Environment"]
    SVC -->|"has 0..n"| DEP["Deployment"]
    DEP -->|"runs in"| ENV
    SVC -->|"uses 0..n"| RES["Resource"]
    CAT["Catalog"] -. "indexes" .-> SVC
    POLICY["Policy"] -. "governs" .-> RUN
    POLICY -. "constrains" .-> ENV
~~~

In practice, many-to-many relationships are common: a user belongs to multiple teams; a shared database serves multiple services; a golden path combines multiple capabilities. The diagram above is simplified for discussion, **not a literal database implementation schema**.

### Boundaries to verify during design

- **Service vs. deployment:** do not store all release information in a single field on the service, because environments can run different versions.
- **Capability vs. workflow run:** a capability is a long-lived platform offering; a run is a transient execution instance with its own history.
- **Owner vs. actor:** the person clicking the button, the approver, the execution account, and the team managing the object can all differ.
- **Environment vs. cluster:** a logical environment may map to multiple targets, or multiple environments may share isolated infrastructure.
- **Resource vs. consumer:** a resource may be shared; do not delete it while valid consumers remain.

## 8. End-to-end example: creating and deploying orders-api

Suppose **team-checkout** wants to create an **orders-api** service with PostgreSQL in **staging**.

| Concept group | Value in the request |
| --- | --- |
| **Actor** | `user-an`, member of `team-checkout`. |
| **Owner** | `team-checkout` owns `orders-api`; the platform team owns the associated capabilities. |
| **Capabilities** | `bootstrap-http-service`, `provision-postgresql`, `deploy-service`, `enable-observability`. |
| **Golden path** | Create an HTTP service with template, pipeline, resources, and baseline monitoring. |
| **Service** | `orders-api` as the logical software component. |
| **Environment** | `staging`, with appropriate networking, permissions, quotas, and policies. |
| **Resources** | PostgreSQL, workload identity, namespace/application space. |
| **Workflow run** | `req-1042` with steps and status tracking. |
| **Completion criteria** | Developable repo, ready resources, healthy deployment, accessible owner and dashboard. |

### Sequence from request to outcome

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as Platform API
    participant IAM as Identity / Policy
    participant WF as Workflow
    participant Git as Git / CI-CD
    participant Infra as IaC / Cloud / Runtime
    participant Cat as Service Catalog

    Dev->>API: Create orders-api for staging
    API->>IAM: Check permissions, quota, policies
    alt Invalid
      IAM-->>API: Reject with explanation
      API-->>Dev: Error / conditions to fix
    else Valid
      IAM-->>API: Allow
      API->>WF: Start run req-1042
      API-->>Dev: requestId + tracking link
      WF->>Git: Create repo from template
      Git-->>WF: Repo ready
      WF->>Infra: Provision database and workload identity
      Infra-->>WF: Resource ready
      WF->>Git: Build, test, deploy
      Git->>Infra: Release workload
      Infra-->>WF: Deployment healthy
      WF->>Cat: Register owner, service, environment, dashboard
      Cat-->>WF: Catalog entry ready
      WF-->>API: Workflow succeeded
      Dev->>API: View result for req-1042
      API-->>Dev: Endpoint, repo, dashboard, owner
    end
~~~

In reality, multiple steps may run in parallel, execute asynchronously, and await approvals. The diagram illustrates responsibilities across systems, not a mandatory sequence for every IDP.

### Declaring intent

A request can be expressed in YAML. This is a **hypothetical learning structure**, not an official API of any specific tool:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ServiceRequest
metadata:
  name: orders-api
spec:
  owner: team-checkout
  template:
    name: http-service
    version: "3"
  environment: staging
  dependencies:
    - capability: postgresql
      plan: small
  settings:
    exposure: internal
    observability: standard
~~~

The declaration expresses **intent**, while the platform decides or proposes physical resource details according to policy. Users still need to specify business-impacting requirements such as data residency region, security tier, or performance bounds when these cannot be safely inferred.

### Illustrative output

~~~json
{
  "requestId": "req-1042",
  "status": "succeeded",
  "serviceId": "orders-api",
  "owner": "team-checkout",
  "environment": "staging",
  "links": {
    "repository": "https://git.example.org/team-checkout/orders-api",
    "catalog": "https://platform.example.org/catalog/orders-api",
    "deployment": "https://platform.example.org/deployments/dep-2048",
    "dashboard": "https://observability.example.org/services/orders-api"
  }
}
~~~

These URLs are examples only. Reliable results must be grounded in **completion criteria**: the deployment is genuinely healthy, permissions and resources are ready, and owner metadata and links are accessible within the recipient's permissions.

## 9. Service catalog and metadata: where relationships converge

The **service catalog** lets developers discover services, owners, lifecycles, repositories, deployments, resource dependencies, and operational links. It is a **unified lookup point**, though not necessarily the source of truth for all data.

| Metadata | Object | Meaning |
| --- | --- | --- |
| `serviceId`, `name`, `description` | Service | Identification and search. |
| `ownerTeamId`, `supportContact` | Service, resource | Operational and cost accountability. |
| `repositoryUrl`, `sourceRevision` | Service, build | Link to specific source code. |
| `environmentId`, `region`, `tenant` | Deployment, resource | Execution scope and policy constraints. |
| `artifactDigest`, `deploymentVersion` | Build, deployment | Exact deployed version. |
| `resourceId`, `providerRef`, `plan` | Resource | Physical resource, configuration, and limits. |
| `workflowRunId`, `requestedBy`, `approvedBy` | Workflow / audit | Action and decision traceability. |
| `createdAt`, `updatedAt`, `observedAt` | Metadata / status | Distinguish creation, update, and observation timestamps. |
| `dashboardUrl`, `runbookUrl`, `onCall` | Service / deployment | Incident response information. |

### Desired state vs. observed state

**Desired state** is the declared target state—for instance, `orders-api` staging running three replicas. **Observed state** is the state recorded by the system—for instance, only two replicas currently healthy. A discrepancy should be treated as unconverged state or drift, not automatically marked as success.

Each attribute needs a reliable source of truth:

- Git/IaC typically holds declarative configuration and change history.
- CI/CD tracks builds, tests, and release timestamps.
- Runtime/cloud APIs reflect existing resources and workloads.
- IAM reflects actual permissions.
- The catalog aggregates links, owners, and discovery information.

For synchronized data, record the **source and observation timestamp**; stale data can lead to bad decisions during deployments and incident response.

## 10. Guardrails connect users, actions, and environments

Policy is not a single generic approval button for every task. A **policy/guardrail** is a rule determining whether a principal may perform an action on an object within a given context, along with accompanying conditions.

Example:

> A developer on `team-checkout` can self-provision a small PostgreSQL instance in staging when quota permits; for a production database holding sensitive data, additional controls for backups, encryption, permissions, and risk-based approval are required.

| Policy component | Question |
| --- | --- |
| **Actor** | Who is authenticated? Which team/role do they belong to? |
| **Action** | Create, deploy, read, modify, grant access, or delete? |
| **Object** | Which service, database, secret, environment, or capability? |
| **Context** | Staging/production, data region, budget, and risk level? |
| **Decision** | Allow, deny, require approval, or attach conditions? |
| **Evidence** | Reason, policy version, approver, and change log? |

Controls can be implemented in the UI, self-service API, CI/CD, IaC, cloud IAM, or admission policies. Important rules must be **enforced where authoritative control exists**, because users may interact via other APIs or tools. The UI helps explain policies but does not replace backend authorization.

Effective guardrails keep the standard path fast and safe: valid requests within bounds can run automatically; out-of-policy requests receive clear rejection reasons or an explicit exception workflow.

## 11. Ownership, tenancy, and shared dependencies

An IDP serving multiple teams must distinguish **owners**, **consumers**, and **sharing boundaries**. A resource requested by one team may serve multiple services or teams. For example, a shared PostgreSQL instance might have:

- A resource owner accountable for cost, backups, and lifecycle.
- One or more consuming services, each with its own owner.
- Separate access permissions per workload identity.
- Environment and data policies governing whether sharing is allowed.

Never assume the service that originally created a resource automatically has the right to delete a shared resource. Decommission workflows must check consumers, retention, and dependencies before teardown.

**Tenancy** can be defined by business unit, team, project, or account; **isolation** must be evaluated separately for identity, data, networking, runtime, and cost. Sharing a cluster does not necessarily mean sharing data and permissions, and having separate namespaces does not by itself prove complete isolation.

## 12. State management: request, resource, deployment, and service

A common modeling mistake is using a single `status` field to describe everything. Distinguish:

| Status | Applies to | Interpretation |
| --- | --- | --- |
| `requested` / `running` / `failed` / `succeeded` | Workflow run | Which step has the request reached, and did it complete per contract? |
| `provisioning` / `ready` / `deleting` | Resource | Has the resource been provisioned and is it currently usable? |
| `deploying` / `healthy` / `degraded` | Deployment/runtime | Does the release in the environment satisfy health checks? |
| `active` / `deprecated` / `retired` | Service | What lifecycle stage is the logical service in? |
| `operational` / `degraded` / `unavailable` | Capability | Is the platform capability currently serving users well? |

A service creation workflow may have `succeeded`, and hours later its deployment may become `degraded`. The catalog must display **current state** distinctly from the **historical outcome of an earlier request**.

### Retry, idempotency, and partial failure

Three questions when designing provisioning workflows:

1. **Resubmitted requests:** if a network timeout occurs and the developer clicks submit a second time, will the system create a duplicate database? Use a request ID or idempotency key and check for existing resources.
2. **Partial success:** the repository was created, but database provisioning failed. Status must accurately reflect each step and support safe retries or cleanup of incomplete resources.
3. **Out-of-band changes:** if a resource is modified directly in the cloud, how does the system detect drift and reconcile per policy?

Multi-system tasks should not be treated as atomic transactions. Some operations cannot be automatically rolled back without data consequences; explicit error-handling paths must be designed.

## 13. Measuring developer experience by object

A conceptual model helps attach metrics to the right context:

| Object | Suggested metrics | What we want to understand |
| --- | --- | --- |
| User/team | Task completion, perceived ease of use, support requests. | Are teams becoming more autonomous? |
| Capability | Success rate, latency, manual intervention count. | Is the capability reliable and useful? |
| Service | Coverage of owners, runbooks, alerts, and valid metadata. | Are services managed consistently? |
| Environment | Quota, cost, policy compliance, orphaned resources. | Is the environment safe and controllable? |
| Workflow | End-to-end p50/p90 duration, queue time, retry/failure/drop-off. | Which step is the bottleneck? |
| Deployment | Rollout success rate, lead time, rollback frequency. | Is the release path stable? |

Pick a specific journey to measure, such as **"create a new HTTP service and deploy to staging with minimal observability"**:

- **Start:** valid user request received.
- **Complete:** repository, pipeline, resources, healthy deployment, owner, and dashboard ready.
- **Context:** team, workload type, environment, template version.
- **Metrics:** end-to-end duration, per-step wait time, completion rate, error causes, satisfaction.
- **Quality controls:** permissions, quotas, ownership, audit, and security standards still met.

Software delivery metrics such as lead time for changes, deployment frequency, change failure rate, and failed deployment recovery time can add context, but are influenced by many factors outside the IDP. Do not attribute all changes in those metrics directly to the platform.

## 14. Principles for turning the map into IDP design

### 14.1. Name capabilities by outcome; keep backends replaceable

Action names like Create Service, Provision Database, and Deploy Release reflect user goals. The platform can swap out cloud providers, CI servers, or IaC modules underneath as long as the public contract is honored.

### 14.2. Separate declarative models from action history

Service definitions store owners, workload types, dependencies, and desired standards; workflow runs store the actor, inputs, timestamps, statuses, policy decisions, and results of **a single execution**. Do not merge them into one record and lose traceability.

### 14.3. Identify sources of truth and stable identifiers

Use `serviceId`, `teamId`, `environmentId`, and `resourceId` stable enough to preserve relationships even when display names change. The catalog can aggregate sources, but needs synchronization and conflict-resolution policies.

### 14.4. Write concrete completion criteria

Database creation success should mean a usable resource with proper permissions and connectivity, not merely that an IaC request was submitted. Deployment success must reflect defined rollout status or health criteria.

### 14.5. Design lifecycles and exceptions

Golden paths need versioning, upgrade paths, and support channels for special workloads. Resources need reclamation workflows. Permissions need verification and auditing. Designing only creation flows quickly accumulates orphaned services and resources.

### 14.6. Operate the platform as an internal product

Capabilities need owners, documentation, monitoring, alerts, runbooks, version management, and support channels. Users need to know where to report bugs, track progress, and give feedback. The platform also has reliability that must be managed just like the services it supports.

## 15. Common confusions

| Confusion | Resulting problem | Remedy |
| --- | --- | --- |
| Portal equals IDP | UI exists, yet tasks still require filing tickets. | Define end-to-end capabilities and workflows. |
| Service equals pod or deployment | Hard to distinguish environments, versions, and owners. | Separate logical services from deployments and runtimes. |
| Environment equals cluster | Hard to change execution targets or policies. | Define logical environments and infrastructure mappings. |
| Actor equals owner | Auditing and long-term accountability get conflated. | Separate `requestedBy`, `approvedBy`, execution identity, and owner. |
| Capability equals workflow run | Unclear how a long-lived feature differs from a single execution. | Distinguish capability contracts, definitions, and runs. |
| Catalog is the source of truth for all state | Stale data contradicting runtime and CI/CD. | Specify the authoritative source per field and observation timestamps. |
| A resource always belongs to a single service | Accidental deletion of shared resources. | Track owners and consumers separately. |
| Enforcing policies only via portal buttons | APIs or cloud can be invoked bypassing controls. | Enforce at authoritative enforcement points. |
| Workflow reports succeeded upon accepting a request | Users assume a usable resource already exists. | Define completion criteria and verify actual outcomes. |
| Building only creation flows | No way to upgrade or decommission resources. | Cover full lifecycles and error-handling paths. |

## 16. Application exercise

A company has three backend teams and one platform team. The payments team wants to create **billing-worker**, consuming events from a queue and writing to a database, with separate deployments in staging and production.

Map out:

1. **Users:** who submits the request, who owns the worker, who manages the shared queue, and who approves production?
2. **Capabilities:** what worker bootstrapping, queue permissions, database, deploy, observability, and lifecycle functions are needed?
3. **Service and resources:** distinguish `billing-worker` from deployments, the queue, the database, and other queue consumers.
4. **Environments:** how do staging and production differ in permissions, data residency, quotas, SLAs, and isolation?
5. **Workflow:** what are the steps, conditions, policy decisions, statuses, retries, and partial-failure handling?
6. **Outcome:** when can the workflow be reported complete? Only after repository creation, or when the worker is running, connected to resources, and emitting observability signals?
7. **Measurement:** select at least one speed metric, one completion metric, one policy metric, and one user experience metric.

If the final diagram cannot answer **who is allowed to act**, **who is accountable**, **which objects change**, **where**, **through which capabilities**, and **how completion is verified**, the model is still missing relationships that need clarification.

## 17. Key takeaways

- **Users, actors, and owners:** the requester, approver, execution identity, and accountable team can all be different.
- **Capabilities** are abilities with contracts for inputs, outputs, policies, and lifecycles; **templates** are starter skeletons; **golden paths** chain multiple capabilities into recommended journeys.
- **Services** are logical software components; **deployments** are versions/configurations running in an environment; **resources** are supporting infrastructure objects. They may have many-to-many relationships in some cases.
- **Environments** are logical contexts for deployments, permissions, data, and quotas, not necessarily equivalent to a cluster.
- **Workflow definitions** describe how work is done; **workflow runs** are specific executions with status, audit trails, retries, and error handling.
- **Catalogs** connect services, owners, data sources, and statuses; **guardrails** protect all authoritative execution paths.
- **Measure experience** along journeys from request to usable outcome, combining time, success rate, quality, and developer feedback.

**Self-review question:** When a developer says "I want to create a service and deploy it to staging," can you point to a concrete example for each group—**users, platform capabilities, services, environments, and workflows**—describe the relationships among them, and define the criteria for the platform to report "done"?
