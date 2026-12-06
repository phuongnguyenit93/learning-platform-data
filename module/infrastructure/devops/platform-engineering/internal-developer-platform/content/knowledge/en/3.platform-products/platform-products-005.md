# Choosing a Minimal Viable Integration Layer Instead of Rebuilding Every System

> **Chapter:** Platform Products  
> **Scope:** Internal Developer Platform (IDP) in Platform Engineering.  
> **Focus:** Designing an integration layer just thick enough for developers to self-create services, provision resources, and deploy along a golden path, while leveraging existing systems and maintaining guardrails, operability, and experience measurement.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why an IDP is a **product of user experience and self-service capabilities**, not rebuilding Git, CI/CD, Kubernetes, IAM, or observability systems from scratch.
2. Identify proper **integration boundaries** based on developer jobs, expected outcomes, and platform support conditions.
3. Compare approaches: links/guides, plugins, templates, API calls, workflow orchestration, dedicated adapters, and building new services.
4. Design a thin integration layer with request contracts, permission checks, async state, error handling, idempotency, and audit trails.
5. Split responsibilities among portal/CLI/API, the IDP control plane, and underlying specialized systems.
6. Assess cost, complexity, risk, vendor coupling, and failure blast radius before deciding to build or reuse.
7. Select the minimal technical slice to get one **golden path** working end-to-end with measurable user value.
8. Identify when an integration layer is needed and when to deliberately **avoid** creating a new abstraction.

## 1. Why Are IDPs Often Overbuilt?

An organization already operates source control, CI/CD, Infrastructure as Code (IaC), identity management, cloud or Kubernetes, secret stores, and observability. When building an Internal Developer Platform, platform teams can get pulled into creating:

- A new pipeline engine even though existing CI/CD works well enough.
- A new resource management system storing separate state instead of using cloud/IaC APIs and existing reconciliation.
- A custom identity or authorization scheme out of sync with the authoritative source.
- Separate log, metric, and trace dashboards instead of deep-linking to active observability tools.
- A service catalog duplicating data from CMDB, Git repos, or governed metadata sources.
- An overly generic template engine that turns into a second programming language few understand.

These additions introduce new code, access paths, incidents, data stores, upgrades, and on-call duties. Developers' initial needs are often much simpler: **I want to create a standard new service with an environment, pipeline, owner, logs, and error handling without knowing every backend system**.

A good IDP bridges the gap between **user job intent** and **specialized systems**. Add new layers only where essential capabilities or integrations are missing to finish the job.

### 1.1. Defining a "Minimal Viable Integration Layer"

This is the smallest set of interfaces, orchestration mechanisms, policies, and status evidence needed for users to complete **a specific job** across existing capabilities.

"Minimal" does not mean stripping mandatory controls. For a self-service provisioning journey, minimal **still requires** authentication, authorization, quotas, audit, ownership, async state, and deprovisioning. Conversely, it does not necessarily require a custom portal, a new workflow engine, or a separate state database if existing systems already fulfill the experience contract.

**Sanity-check rule:** If we remove the component we plan to build, can users still complete the job safely, with support and verifiable outcomes? If yes, seriously consider not building it yet.

### 1.2. Distinguishing "Having a System" from "Having the Capability Users Need"

| Existing system | What it already does well | Gaps the IDP can fill |
| --- | --- | --- |
| Git hosting | Repositories, versioning, pull requests, repo permissions | Bootstrap repo with standard template and owner, register in catalog |
| CI/CD | Run build, test, release workflows | Provide template pipelines, parameterize environments, surface clear status |
| IaC engine | Create/update resources declaratively | Let users request valid configs, enforce quotas, track progress |
| Kubernetes/cloud | Schedule workloads, manage infra and resources | Constrain choices, enforce safe defaults, query resources by team |
| IAM/SSO | Identity, authentication, roles, permission policies | Map self-service action permissions to existing policies |
| Secret manager | Controlled secret storage and delivery | Return secret references, never leak secret values via portal/API |
| Observability platform | Collect/query telemetry, alerting | Generate template dashboards/links/runbooks tied to services |
| Service catalog | Component directory, metadata, owners, links | Add service creation/extension actions, keep metadata synced |

This table guides assessment; a specific tool may already include those integration features. Prefer native tool features before writing a separate layer.

## 2. Start from the Job, Not an Architecture Diagram

A platform product centers on **what developers need to do**, not "how many microservices the IDP should have."

Take one Jobs to Be Done (JTBD):

> When starting a new HTTP service, I want to self-create a repository, configure build/deploy, request a dev environment, and view an operational dashboard along one clear path, so I get a first test deployment without filing multiple tickets.

Before designing integrations, document:

| Question | Example |
| --- | --- |
| Eligible users? | Onboarded app teams authorized to create dev/test HTTP services |
| Completion outcome? | Repo has owner, pipeline passes, deployment healthy, log access works |
| Mandatory conditions? | Quotas, IAM, image policy, cost tags, audit, supported runtime |
| Existing systems? | Git hosting, CI/CD engine, IaC modules, cluster, telemetry platform |
| What is missing? | Unified starting point, valid parameters, step coordination, status |
| Boundaries? | Production and stateful workloads not yet supported |
| How is success measured? | Self-service completion rate, p75 from start to test deploy, per-step errors |

This clarifies what needs integrating: **parameterized scaffolding, calling existing APIs, passing resource IDs, recording metadata, displaying status, and returning errors to users**. Nothing here proves a need to rebuild the build system or scheduler.

### 2.1. Model from Intent to Execution

~~~mermaid
flowchart TD
    A["JTBD: Create HTTP service running in dev"] --> B["Outcome contract + scope"]
    B --> C["Select golden path"]
    C --> D["Source / pipeline template"]
    C --> E["Provision environment and permissions"]
    C --> F["Register catalog + dashboard"]
    D --> G["Existing Git + CI/CD"]
    E --> H["Existing IaC + IAM + cloud"]
    F --> I["Existing catalog + observability"]
    G --> J["Ready service + evidence"]
    H --> J
    I --> J
~~~

Each arrow is a decision point: is calling the underlying system directly sufficient, is orchestration needed, what state must be stored, and who owns failures?

## 3. Five Integration Levels from Light to Heavy

Not every action justifies a new backend. Try the least costly level that satisfies the job, policies, and supportability.

| Level | Approach | Best fit when | Unresolved gaps |
| --- | --- | --- | --- |
| **1. Guide / deep link** | Task page linking directly to existing tool | Users already have access; simple action, few parameters | No unified status across steps |
| **2. Template / plugin / config** | Repo templates, pipeline templates, standard forms/plugins | Errors come from config copying; native tool is strong enough | Cross-system workflows stay fragmented |
| **3. Controlled API calls** | Form/CLI invokes existing API with proper delegation | Single clear-outcome action, few steps, stable API | Long-running tracking, multi-step rollback |
| **4. Thin workflow orchestration** | Coordinates a few API calls, policy checks, state, compensation | Multi-step job with dependencies and failure modes | Adds orchestration operational duties |
| **5. Build new capability** | Dedicated service or control plane for missing core capability | Existing tools fail mandatory requirements across many use cases | Long-term cost, migration, on-call, safety |

Moving down the table increases testing, integration, maintenance cost, and complexity. There is no rule to "always pick level 1": a long-running permission or provisioning flow needing monitoring and consistency may genuinely require level 4.

### 3.1. Examples to Avoid Overbuilding

**Need:** During an incident, the on-call engineer wants to open the service's dashboard immediately. If the catalog holds reliable owners and dashboard URLs, **an action link** on the service page suffices. No custom metric aggregator needed.

**Need:** Bootstrap a new repo with standard layout. If the Git provider supports template repos, creation APIs, and webhooks, all you need is a template, a metadata form, and catalog registration—not a custom source-control service.

**Need:** Provision dev/test PostgreSQL with quotas, policies, and multi-step async provisioning. Workflow orchestration may be justified, while database creation still relies on existing managed services/IaC.

### 3.2. Signs You Need to Step Up Integration

Increase integration depth when evidence shows:

- Users jump across multiple systems manually copying IDs and parameters.
- Steps are ordered, fail partially, and require retries/cleanup.
- Action permissions must be enforced consistently across portal, CLI, and API.
- Users need end-to-end status to know **whether the job finished**.
- Policies must execute before invoking underlying tools.
- Missing audit trails, owners, or reconciliation create operational risk.
- A reusable layer substantially reduces effort across multiple journeys.

Increasing integration merely so "the architecture looks complete" is never sufficient reason.

## 4. Reference Architecture for a Thin Integration Layer

A practical design separates three planes: **user experience**, **decision/orchestration**, and **specialized execution**.

~~~mermaid
flowchart TB
    subgraph UX["IDP Product Interfaces"]
      P["Portal / Software templates"]
      C["CLI / Self-service API client"]
      D["Docs / Service catalog"]
    end
    subgraph IDP["Just-Enough IDP Integration Layer"]
      A["Authn/Authz + eligibility checks"]
      B["Request contract + validation"]
      W["Workflow / status / audit"]
      M["Integration adapters as needed"]
    end
    subgraph SYSTEMS["Specialized Systems"]
      G["Git / Repositories"]
      X["CI/CD / GitOps"]
      I["IaC / Cloud / Kubernetes"]
      S["IAM / Secrets"]
      O["Catalog / Observability"]
    end
    P --> B
    C --> B
    D --> P
    B --> A
    A --> W
    W --> M
    M --> G
    M --> X
    M --> I
    M --> S
    M --> O
~~~

This is a **conceptual diagram**, not a requirement to deploy each box as a separate microservice. For an MVP, a portal plugin and an existing workflow may suffice. At scale, certain components may split out for reliability or security isolation.

### 4.1. What Should Each Layer Own?

| Layer | Should own | Should not reflexively own |
| --- | --- | --- |
| Portal/CLI | Discovery, parameter input, guidance, status tracking, outcome explanation | Approval/permission logic enforced solely on the client |
| IDP integration | Self-service contracts, input validation, policy checks, orchestration, audit, per-job status | Replacing schedulers, repo managers, metric stores |
| Adapter | Translating intent to specialized tool APIs/manifests/configs | An entire new business domain model with no users |
| Specialized tools | Executing domain work, storing authoritative resource state | End-to-end golden path UX outside their remit |

Data ownership principle: **keep one authoritative source of truth per state type**. The IDP can store task IDs and references without duplicating entire infra manifests, build logs, or telemetry charts.

### 4.2. "Thin" Is Not Measured by Lines of Code

A few-hundred-line plugin embedding admin credentials without audit is riskier than a larger workflow service with proper authorization. Conversely, dozens of services wrapping a few simple APIs hurts maintainability.

Better measures are:

- Number of new operational responsibilities introduced.
- Number of new state stores and sync mechanisms.
- Number of new credential paths, secrets, and trust boundaries.
- Ability to swap underlying tools while preserving user outcomes.
- Ease of debugging, recovery, upgrades, and handoffs.
- Proven value relative to maintenance cost.

## 5. Boundaries for Build, Buy, Reuse, and Integrate

Every platform team needs an **existing capability matrix** before building. Outcomes can be keep as-is, configure further, integrate, extend, or plan replacement.

| User need | Evaluate first | When to consider building |
| --- | --- | --- |
| Create repo from standard layout | Template repos, Git provider API | Provider lacks mandatory rules, current approach unsafe or unscalable |
| Run build, test, and deploy | Pipeline templates and existing CI/CD | Essential capability missing, unaddressable via plugins/actions, clear evidence |
| Provision namespace | Kubernetes API / IaC modules via workflow | Need cross-system self-service contract coordinating policy and state |
| Manage secrets | Secret manager and workload identity | Build only permission/reference mapping; rarely build a new secret vault |
| Find service metadata | Existing catalog, Git metadata, CMDB | No authoritative source for managed entities; planned replacement |
| View logs and metrics | Deep links or embeds from observability | Data/identity correlation unsupported by current tools |
| Multi-step resource requests | Existing workflow engine, job controller | No engine meets required state/retry/reconciliation guarantees |
| Identity management | Existing SSO and IAM | Build policy mapping or entitlement workflows, never rebuild authn |

### 5.1. Integration Decision Matrix

For each candidate, evaluate at least:

1. **Job fit:** Does the existing tool already enable the outcome?
2. **Permission boundary fidelity:** Can authorization be scoped by user/team, environment, and resource?
3. **Observability:** Are status, error codes, events, and audit trails sufficient?
4. **Technical contract:** Are APIs/SDKs stable with clear versioning, rate limits, retries, pagination, and webhooks?
5. **Maintenance cost:** How hard are adapter or wrapper updates when tools evolve?
6. **Reliability:** Do dependencies meet needed SLOs; is there a recovery path on failure?
7. **Portability:** Is there a genuine requirement to swap tools or support multiple providers?
8. **Testability:** Can automated tests and pilots prove end-to-end journey completion?

A solid decision record logs considered options, choice rationale, tracked assumptions, and revisit triggers.

### 5.2. Minimize Abstractions to Avoid Custom Lock-In

Abstractions help when stabilized around user needs. Intent-level API examples:

- "Create standard dev environment for service A."
- "Deploy version B to test environment."
- "Provision dev/test PostgreSQL within quota."
- "Look up owner, dashboard, and runbook for service C."

These actions outlast CI/CD job names or cloud resource IDs. However, avoid building a generic "Provision any resource on any cloud via arbitrary JSON" interface before demand and variance management exist.

**Place abstractions where users need stability.** Never paper over real differences in backups, data types, consistency, quotas, IAM, or cost just to force a uniform form.

## 6. Designing User-Action-Level Contracts

A thin integration layer still demands explicit contracts. For each self-service action, answer at minimum:

| Component | Question |
| --- | --- |
| Intent | What job is the user trying to complete? |
| Eligibility | Who may invoke it, in which environments and conditions? |
| Inputs | Minimal required inputs; can values be pulled from the catalog? |
| Validation | How are types, names, owners, quotas, policies, and dependencies checked? |
| Outputs | Are request ID, resource ID, status, and result links returned? |
| Completion | When is it considered READY / DEPLOYED / FAILED? |
| Retry | Do retries create duplicate resources? |
| Error | Which error codes are returned, and how can users fix them? |
| Audit | Who requested, approved, modified, canceled, and accessed what? |
| Lifecycle | Are updates, cancellations, deletions, renewals, and reclamation supported? |
| Support | Owner, runbook, incident channel, and support hours? |

### 6.1. Do Not Equate HTTP Status with Job Outcome

Hypothetical API design example:

~~~http
POST /v1/developer-services
Idempotency-Key: team-orders-order-api-dev-v1
Content-Type: application/json

{
  "templateId": "http-service",
  "name": "order-api",
  "owner": "team-orders",
  "environment": "dev",
  "runtime": "java"
}
~~~

If the journey spans repo creation, namespace provisioning, and deployment, it executes asynchronously:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/requests/req-17
Content-Type: application/json

{
  "requestId": "req-17",
  "state": "PENDING",
  "statusUrl": "/v1/requests/req-17"
}
~~~

A 202 response means only **the system accepted the request for processing**. Completion requires evidence, such as a passing pipeline and healthy deployment.

~~~json
{
  "requestId": "req-17",
  "state": "READY",
  "service": "order-api",
  "owner": "team-orders",
  "repositoryUrl": "https://git.example.org/team-orders/order-api",
  "environment": "dev",
  "deploymentUrl": "https://cd.example.org/apps/order-api-dev",
  "catalogUrl": "https://developer.example.org/catalog/order-api",
  "observabilityUrl": "https://observe.example.org/d/order-api"
}
~~~

These endpoints and payloads illustrate design patterns, **not an actual product's API**.

### 6.2. Error Contracts Must Enable Action

Instead of "Something went wrong," users need to know which step failed and how to act:

~~~json
{
  "requestId": "req-17",
  "state": "FAILED",
  "failedStep": "provision-namespace",
  "error": {
    "code": "QUOTA_EXCEEDED",
    "message": "Project da vuot quota CPU cho environment dev",
    "action": "Giam cau hinh hoac yeu cau tang quota",
    "documentationUrl": "https://docs.example.org/platform/quotas"
  },
  "completedSteps": [
    "create-repository",
    "register-service"
  ]
}
~~~

Returning completed steps tells users and support whether cleanup or retry is needed. However, **never expose secrets, sensitive data, or internal stack traces** in public error payloads.

## 7. Workflow Orchestration: Enough to Complete, Without Building a Second Engine

For multi-step journeys, the IDP may need orchestration:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API / Workflow
    participant Git as Git Provider
    participant Infra as IaC / Cloud
    participant CD as CI/CD
    participant Cat as Service Catalog
    Dev->>IDP: Request HTTP service creation
    IDP->>IDP: Authn, permissions, quota, policies
    IDP-->>Dev: Request ID + PENDING status
    IDP->>Git: Create repo from template
    Git-->>IDP: Repository ID
    IDP->>Infra: Provision namespace per manifest
    Infra-->>IDP: Namespace READY
    IDP->>CD: Trigger pipeline
    CD-->>IDP: Deploy succeeded
    IDP->>Cat: Register service and owner
    Cat-->>IDP: Catalog entry
    IDP-->>Dev: READY + links
~~~

This is a simplified learning flow; real implementations adjust ordering and rollback points per dependency. For example, a catalog entry may be created early in an onboarding state to track progress, then switched to active once the service is ready.

### 7.1. Before Building a Workflow Orchestrator, Check What Exists

Existing options may include:

- CI/CD engine workflows.
- Platform automation/job controllers.
- Pull-request-driven IaC pipeline systems.
- Event-driven functions or workflow services already operated by the org.
- Built-in orchestration features in a developer portal.

Evaluate whether existing tools support **durable execution, retries, timeouts, state, authorization, audit, rollback/compensation, observability, and versioning** at the needed level. If they do, do not build a new engine.

### 7.2. Partial Failures Require Explicit Decisions

Suppose the repository succeeds while namespace creation fails due to quota. Two valid options exist:

- **Controlled retention:** Mark the service onboarding/failed, indicate the missing namespace, and allow adjusting quota and resuming. Ideal when the repo is useful and recreating it risks losing work.
- **Compensate:** Delete artifacts created by the request if safe, permitted, and free of user data; return clear cleanup results.

Never blindly delete a repository on rollback once a user may have pushed code. Cross-system workflows rarely share ACID transactions; design compensating steps around actual impact and ownership.

### 7.3. Minimum Operational Properties

| Property | Purpose | Common implementation |
| --- | --- | --- |
| Idempotency | Retries do not duplicate resources | Per-request key, request-to-resource mapping |
| Bounded retries | Survive transient failures | Backoff, classify retryable errors, max attempts |
| Timeouts & stuck states | Prevent infinite hangs | Deadlines, timeout state, alerts |
| Reconciliation | Compare desired vs. actual state | Poll provider state, fix safe drift |
| Step-level visibility | Pinpoint failing step | Per-step events, downstream system IDs |
| Audit | Trace actors and changes | Actor, action, policy decision, resource ref |
| Cleanup / deprovision | Prevent orphaned resources | Owner, TTL, finalizers, or deprovision flow |
| Rate limiting / quotas | Control load and cost | Consistent policy, backpressure, retry-storm protection |

A custom-written workflow service inherits every one of these responsibilities—a critical factor when weighing build vs. reuse.

## 8. Data Boundaries and Sources of Truth

Every data copy risks drift. An IDP often needs to display or link state from multiple systems without owning all their data.

| Information | Suggested source of truth | What the IDP should do |
| --- | --- | --- |
| Repositories & code history | Git provider | Store ref, URL, repo creation status |
| Build/deploy runs | CI/CD or GitOps engine | Store run ID, links, summary status |
| Live infra & resources | Cloud/Kubernetes/IaC state per org process | Reference resource IDs and reconcile |
| Identities & groups | IAM/SSO | Verify permissions, never store passwords |
| Secrets | Secret manager | Store secret references, never values |
| Service owners & metadata | Service catalog or designated ownership store | Sync in right direction, flag missing/bad data |
| Metrics, logs, traces | Observability platform | Deep-link, standardize relevant names/labels |
| Request & orchestration state | Chosen workflow engine | Query request ID, steps, errors, deadlines |

**Sources of truth must be defined per data domain**, not forced onto one tool. If caching or indexing is needed, publish staleness bounds and reconciliation behavior when caches diverge from sources.

### 8.1. When Should State Live in the Integration Layer?

Store only what cannot be safely reconstructed from providers, such as:

- Request IDs and idempotency keys.
- Requester identity, checked permissions, and contract version.
- Relationship map among artifacts produced by one journey.
- Per-step state for resume or compensation.
- Audit events and final outcomes.
- Expiration timestamps for warnings and reclamation.

Store state only with clear purpose; avoid copying entire repos, manifests, logs, and metrics into the IDP database. Every copy creates storage, security, sync, retention, and deletion burdens.

## 9. Guardrails Must Sit at Trusted Execution Boundaries

A portal may hide the "Deploy production" button, yet if the underlying CLI or API grants equivalent access, that is not a security control.

Principles:

1. **Authenticate via shared systems:** SSO, OIDC, or existing auth; avoid separate accounts/passwords without strong justification.
2. **Authorize by action and scope:** Which team can create which resource, in which environment, within which quota?
3. **Validate policies server-side and at execution points:** Never trust client-submitted data; provider-side policies should serve as final defense where feasible.
4. **Use least-privilege identities:** Scope IDP permissions per operation; avoid one shared cluster-admin token for all requests.
5. **Never distribute secrets in standard responses:** Prefer secret references or workload identity.
6. **Audit across systems:** Know requester, evaluated policy, executed action, and affected resources.
7. **Manage exceptions with a lifecycle:** Approver, rationale, scope, expiration, and periodic reviews.

### 9.1. Control Checkpoint Diagram

~~~mermaid
flowchart LR
    U["Developer / CLI / Portal"] --> I["IDP API"]
    I --> V["Validate input + authz + quota"]
    V --> W["Approved workflow"]
    W --> P["Provider policy enforcement"]
    P --> R["Resource"]
    V -->|Invalid| E["Clear error + remediation"]
    P -->|Denied| E
    W --> A["Audit + status"]
    P --> A
~~~

If a privileged service account must invoke downstream tools, constrain its scope, enforce authorization at trusted boundaries, log audit trails, and check whether the provider supports user impersonation or delegated permissions. Never pass admin privileges via user form fields.

### 9.2. Guardrails Can Simplify Integration

A workflow supporting only a few approved presets is often safer and easier to run than an API accepting arbitrary parameters. For example, "Dev/test PostgreSQL" might offer three instance sizes, fixed quotas, and a TTL; the backend simply invokes an existing IaC module.

Intentional constraints shrink the matrix of cases to test, support, and maintain. Expand offerings under control when demand justifies it rather than accepting arbitrary manifests.

## 10. Designing Thin, Replaceable Adapters

A good adapter translates **product contracts** into **provider calls**. It need not expose every provider knob to users.

Intent-level function examples:

~~~text
requestDevelopmentEnvironment(service, owner, size, expiresAt)
getProvisioningStatus(requestId)
deprovisionEnvironment(resourceId, reason)
~~~

Underneath, this may call an IaC pipeline or cloud API. The stable contract surface covers valid inputs, success/error definitions, owners, quotas, and lifecycle.

### 10.1. What Responsibilities Belong in an Adapter?

- Transform inputs and attach authenticated context.
- Invoke APIs/SDKs or open pull requests per org workflow.
- Map provider statuses and errors to consistent product error codes.
- Handle rate limits, timeouts, and bounded retries.
- Return references instead of copying full data payloads.
- Emit telemetry and correlation IDs for two-way tracing.
- Version changes when provider APIs evolve.

### 10.2. What Adapters Must Never Do Silently

- Bypass policies to make requests succeed.
- Turn provider errors into "success" before resources are READY.
- Create secrets or accounts silently without owners or controls.
- Hide real differences between production and dev/test systems.
- Maintain shadow state copies without reconciliation.
- Embed team-specific business logic absent from the contract, making behavior unpredictable.

### 10.3. Illustrative TypeScript Contract Example

~~~typescript
type EnvironmentRequest = {
  serviceId: string;
  ownerTeam: string;
  environment: "dev" | "test";
  size: "small" | "medium";
  expiresAt: string;
};

type ProvisioningResult =
  | { state: "PENDING" | "PROVISIONING"; requestId: string }
  | { state: "READY"; requestId: string; resourceId: string }
  | { state: "FAILED"; requestId: string; code: string; retryable: boolean };

interface EnvironmentProvider {
  request(input: EnvironmentRequest, idempotencyKey: string):
    Promise<ProvisioningResult>;
  getStatus(requestId: string): Promise<ProvisioningResult>;
}
~~~

This is an illustrative interface, insufficient for production: real systems must validate server-side context, handle cancellation/deprovisioning, versioning, authorization, and limit configs. The key point is that capability consumers are shielded from specific Terraform, Kubernetes, or cloud provider APIs.

### 10.4. Avoid Multi-Provider Adapters When Only One Provider Exists

"Vendor agnostic" sounds appealing but carries cost. If the org runs one provider with no migration plan, build contracts for **current needs** while keeping adapters clean enough to swap later. Do not immediately write mock implementations or unproven generic models.

When two real providers have divergent semantics, explicitly examine what cannot be abstracted away: backups, consistency, networking, identity, lifecycle, SLOs, and cost. A contract must never promise guarantees a weaker provider cannot uphold.

## 11. Keeping Experience Consistent Across Portal, CLI, and API

Users may reach the same capability in three ways:

| Interface | Best suited for | Must stay consistent |
| --- | --- | --- |
| Portal | Onboarding, discovery, offering selection, tracking | Permissions, scope, parameter rules, errors, status |
| CLI | Repetitive engineer tasks or local automation | Contract, validation, idempotency, status lookup |
| API | CI/CD automation or internal apps | Same permissions and limits as portal, audit, versioning |

Do not triplicate control logic. Portal and CLI can act as **clients of the same contract**, while the backend enforces shared policies. If an underlying tool already provides trustworthy policy enforcement, reuse it as long as no bypasses exist.

### 11.1. The Service Catalog Is for Finding Actions, Not a Second Data Silo

An "order-api" record in the service catalog can display:

- Existing repository and pipeline.
- Owner and environments.
- Dashboards, runbooks, and dependencies.
- Relevant actions: "Deploy to dev," "Provision test database," "View change history," "Request quota increase."

Clicking an action passes trusted metadata into the workflow, which re-verifies permissions per context. No duplicate service catalog copy is needed just to host action buttons.

## 12. Calculating Full-Lifecycle Cost of the Integration Layer

A tiny adapter today can become a long-term burden once API changes, permissions, incidents, releases, state storage, and migrations accumulate.

Use a Total Cost of Ownership (TCO) model over an evaluation horizon:

\[
TCO_H =
C_{\text{discovery}}+
C_{\text{build}}+
C_{\text{integration}}+
C_{\text{maintenance},H}+
C_{\text{operations},H}+
C_{\text{support},H}+
C_{\text{infra},H}+
C_{\text{change},H}
\]

Where \(H\) is the horizon (e.g., 12 or 24 months); terms must share units or convert transparently.

| Approach | Upfront cost | Long-term obligations | Main risks |
| --- | --- | --- | --- |
| Deep links + docs | Low | Keep links, permissions, and docs accurate | Fragmented journey |
| Templates + plugins | Low to medium | Template versions, CI/CD, metadata | Drift, upgrade bugs, missing lifecycle |
| API adapters | Medium | API versioning, error handling, authz, support | State divergence, lock-in |
| Orchestration on existing workflow | Medium to high | Workflow state, retries, cleanup, ops | Multi-step failures, dependencies |
| Custom workflow engine/control plane | High | Durable execution, state store, SLOs, incidents, migrations | Complexity, duplicating existing capabilities |

Cost descriptions are relative, not market prices or fixed rules. Reusing existing tools also entails license fees, API limits, and dependency risks; evaluate against real needs.

### 12.1. The "Is a New Wrapper Worth It?" Exercise

Suppose users need to view service logs. A deep link from the catalog to observability costs 2 person-days to build and 0.5 person-days/month to maintain. A custom aggregated dashboard costs 25 person-days to build and 3 person-days/month to maintain, excluding infra.

12-month labor TCO (illustrative data):

| Approach | Build | 12m Maintenance | Total |
| --- | ---: | ---: | ---: |
| Catalog deep link | 2 days | 6 days | 8 person-days |
| Custom dashboard | 25 days | 36 days | 61 person-days |

The **53 person-day** gap in this scenario does not mean deep links always win. If research proves users must correlate multiple sources that existing tools cannot combine, a dashboard may deliver commensurate value. Absent evidence, starting with a deep link lowers risk.

### 12.2. Hidden Costs of a "Unified UI"

Every custom screen can bring:

- Permission modeling and data masking.
- API wiring, caching, synchronization, and retention.
- Loading, failure, empty states, and pagination.
- Functional and accessibility testing.
- Tracking API versions, schema shifts, and bug fixes.
- Docs, training, support, and on-call once users depend on it.

A feature-heavy page does not automatically create more value than an accurate link into a specialized tool.

## 13. Deciding with an "Incremental Value vs. Incremental Cost" Matrix

To avoid architectural taste debates, list options and incremental value at each integration tier.

Hypothetical example: "Help teams create an HTTP service with repository, namespace, pipeline, and dashboard."

| Option | What users gain | Remaining bottleneck | Relative effort | Initial conclusion |
| --- | --- | --- | --- | --- |
| Guide page + links | Know tools and step order | Re-entering info, multiple tickets | Low | Useful for discovery, not yet self-service |
| Template + repo-creation action | Standard code and pipeline | Namespace still manual | Low–medium | Viable first slice |
| Template + quota-checked namespace workflow | Repo, environment, test deploy, status | Production unsupported | Medium | Enough for first dev/test golden path |
| Portal + generic control plane for all workloads | Broad projected scope | Many exceptions, hard operations | Very high | Lacks immediate evidence |
| Replace CI/CD/IaC and observability | Full control if achievable | Huge migration risk and cost | Very high | Unjustified by current JTBDs |

Pick the first option that **achieves end-of-journey success criteria with guardrails**, then track unserved cases to expand with evidence.

### 13.1. Simple Weighted Scoring Table

Each option can be scored 1–5 across criteria:

- Incremental value over current workflow.
- End-to-end completion potential.
- Safety and observability.
- Demand-data confidence.
- Build and maintenance cost (higher score = lower cost).
- Reuse of currently operated capabilities.
- Change risk and on-call load (higher score = lower risk).

Scoring enables transparent debate; it **must never** justify policy bypasses or omitting mandatory security controls. Document assumptions and decision makers.

## 14. End-to-End Example: HTTP Service Creation via Minimal Integration

**Hypothetical scenario:** Lam Son Corp operates stable Git, CI/CD, Kubernetes, IaC modules, SSO, service catalog, and monitoring. Roughly 25 new service requests arrive monthly, mostly stateless HTTP on dev/test. Developers currently file two tickets and copy pipelines from old repos.

The platform team considers building a portal with a custom workflow engine, repo manager, custom dashboards, and generic cloud abstraction. After observing journeys, they narrow the target:

> Developers on onboarded teams can create a standard HTTP service with repository, pipeline, dev namespace, owner metadata, and observability links, deploying their first test build without manual platform-team intervention.

### 14.1. Gap Analysis

| Step | What exists | What is missing? | Minimal integration |
| --- | --- | --- | --- |
| Find path | Docs and service catalog | Unclear which template fits | One task page + selection criteria |
| Create source | Git provider + template repos | Name/owner entry, metadata registration | Template action calling Git API |
| Provision namespace | IaC module + Kubernetes | Self-service authz, quota, status | Thinly wrapped API triggering IaC workflow |
| CI/CD | Engine + sample pipelines | Unified env/namespace variables | Pipeline template and input params |
| First deployment | CD engine | Trigger, result check | Trigger and run link, status callback |
| Find logs/metrics | Observability | Link to right service | Consistent labels and deep link |
| Service governance | Catalog with API | Entry missing owner/links | Automated metadata registration |

### 14.2. Input Contract Asking Only What Is Truly Needed

~~~yaml
# Illustrative config, not a specific IDP schema
apiVersion: developer.example.org/v1
kind: CreateHttpServiceRequest
metadata:
  name: order-api
spec:
  owner: team-orders
  runtime: java
  targetEnvironment: dev
  resources:
    size: small
  observability:
    preset: standard
~~~

Values like runtime, size, and environment come from supported sets. Namespaces, pipelines, labels, quotas, network policies, and dashboard URLs should be generated or derived by rule; never force users to specify platform internals that can be safely decided automatically.

### 14.3. Minimal Workflow Steps

1. Authenticate user via SSO and confirm authorized team membership.
2. Validate unique service name, valid owner, supported runtime, and quota.
3. Call Git template action/API to create repo and required metadata.
4. Trigger supported IaC module via workflow to create namespace and permissions.
5. Connect pipeline template, run build and test deploy to dev.
6. Register/update service catalog with owner, repo, environment, and links.
7. Return READY once test deployment passes; on error, show failed step, cause, retry guide, and created artifacts.
8. Attach dev resource expiration/cleanup rules per org policy.

The team can implement this with existing plugins and tool workflows—no need to build a custom workflow engine right away.

### 14.4. Support Boundaries

**In pilot scope:** stateless HTTP, approved runtimes, dev environment, small quota, onboarded teams. **Out of scope:** production, stateful workloads, special networking, data requiring extra controls. Out-of-scope requests route through a review channel with an owner and response expectation, never silently dropping guardrails.

### 14.5. Illustrative Benefits and Metrics

Suppose the pilot sees 20 eligible journeys: 16 start via the IDP, and 14 complete without manual platform intervention.

- **In-scope adoption:** 16 / 20 = **80%**.
- **Completion rate of IDP-started journeys:** 14 / 16 = **87.5%**.
- **Share of all eligible demand resolved via self-service:** 14 / 20 = **70%**.

These three metrics capture different angles; never label 87.5% as "all demand served." Also track p75 time from start to first deploy, remaining tickets, policy errors, unowned resources, and integration-layer TCO.

A pilot with high completion yet slow duration due to unstable namespace provisioning should prioritize fixing workflows/telemetry before expanding to more clouds or runtimes.

## 15. When Does a Minimal Integration Layer Become Too Thin?

Being too thin also fails. These signs indicate missing functionality:

| Symptom | Why it is insufficient | Integration to add |
| --- | --- | --- |
| Portal just links to IaC, users still wait on tickets | Self-service job incomplete | Resource workflow with permissions and quotas |
| API returns 200/202, user cannot tell when resource is ready | Missing outcome contract | Request status, ready check, tracking links |
| Workflow creates three artifacts with no failure cleanup | Orphaned resource risk | Idempotency, state, compensation/reconciliation |
| UI checks permissions while backend API stays open to all | Policy bypass | Boundary and provider-level authz |
| Owner metadata copied to two stores that drift | Unclear source of truth | Sync and explicit ownership |
| CLI and portal enforce different rules | Inconsistent usage | Shared contract and policy |
| Users do not know who supports the capability | Missing operational accountability | Owner, docs, runbook, escalation channel |
| Provider API churn breaks templates | Unmanaged dependency | Stable adapter, versioning, contract tests |

**Intentionally thin** means cutting unnecessary pieces while preserving journey completeness and promised accountability.

## 16. Anti-Patterns Worth Recognizing

### 16.1. "The Portal Is the Complete Product"

A polished portal packed with plugins where every action dumps users into tickets or external scripts creates a UI veneer, not real self-service. Measure end-to-end job completion.

### 16.2. "The New Platform Must Replace Existing Tools"

Rebuilding CI/CD, secret managers, or monitoring drives costs and engineering complexity far beyond initial demand. Consider replacement only with verified functional gaps or risks, after factoring migration costs.

### 16.3. "Everything Goes Through One Universal API"

An API abstracting every resource on every cloud must expose endless special cases; users still need provider knowledge or get stuck with lowest-common-denominator limits. Build scoped offerings abstracted around jobs.

### 16.4. "Mirror Every System's State into One Giant Database"

Copying Git, IaC state, Kubernetes state, pipeline runs, logs, and metrics into the IDP creates sync, security, and storage headaches. Store needed references, idempotency, and orchestration state; query the rest from governed sources.

### 16.5. "Calling the API Means Done"

Provisioning can fail after request acceptance. Missing status, retries, cleanup, or error messages shifts burden from tickets to incidents. Define success at usable outputs.

### 16.6. "Enforcing Permissions in the Form"

Hiding options in the portal is not security. Enforce permissions server-side and at trusted execution systems; never share one unchecked admin token across all users.

### 16.7. "Future-Proofing for Every Hypothetical Case"

Building adapters for three unused clouds, plugins for 12 unused runtimes, or a generic control plane in the MVP is dead weight. Keep designs extensible, yet implement only evidence-backed cases.

### 16.8. "Integration Is Just Writing Connectors, No Owner Needed"

Every adapter and workflow adds a dependency. Without owners, runbooks, SLOs, upgrade procedures, and tests, an upstream API break can halt multiple golden paths with nobody accountable.

## 17. Phased Rollout and Value Measurement

A sequence suited to platform products:

| Stage | Activities | Transition criteria |
| --- | --- | --- |
| **1. Discover** | Pick JTBD, capture baseline, audit existing tools/capabilities | Value gap, scope, and users identified |
| **2. Design boundaries** | Write capability contract, list options light to heavy | Architecture decision and accepted risks |
| **3. Build MVP vertical slice** | Combine minimal templates, APIs, and workflow for one golden path | Real users complete end-to-end |
| **4. Add operations** | IAM, policies, audit, idempotency, status, runbooks, SLIs | Failures visible, controlled, and actionable |
| **5. Pilot** | Test with eligible teams, measure journeys, cost, support | Outcomes improve, guardrails hold |
| **6. Selective scale** | Fix friction first; add runtimes/providers on demand | TCO and ops load stay acceptable |
| **7. Lifecycle management** | Versioning, deprecation, migration, stale state/adapter cleanup | No abandoned dependents |

### 17.1. Right Metrics for the Integration Layer

| Metric | Question | Notes |
| --- | --- | --- |
| Self-service completion rate | Do eligible users finish jobs without manual help? | Denominator is in-scope journeys |
| p75 time to outcome | How long from start to usable state? | Do not measure engine runtime alone |
| Step-level error rate | Which adapter/orchestration step bottlenecks? | Separate validation, provider, policy, user errors |
| Support tickets per 100 requests | Does integration cut manual requests? | Investigate root causes and user groups |
| Resources missing owner/TTL | Does self-service raise risk? | Operational guardrail |
| Per-workflow maintenance cost | Heavy time spent fixing/releasing/on-call? | Include upstream tool and adapter failures |
| Right-capability discovery rate | Do users know where to start? | Mis-clicks or abandonment signal UX issues |
| Metadata & link accuracy | Does catalog point to valid owners/runbooks? | Source of truth and freshness |

### 17.2. Designing Telemetry Events

Example structured event:

~~~json
{
  "event": "developer_journey_completed",
  "journey": "create_http_service_dev",
  "offeringVersion": "1",
  "requestId": "req-17",
  "team": "team-orders",
  "eligible": true,
  "usedSelfService": true,
  "completedWithoutManualHelp": true,
  "durationSeconds": 1320,
  "failedSteps": 0
}
~~~

In production systems, enforce data and retention policies; never log secrets, unnecessary PII, or sensitive payloads in telemetry. Start, completion, failure, and step events can be split for funnel analysis.

## 18. Practice Exercise: Choosing an Integration Layer for Four Needs

A company operates these systems:

- Git hosting with an API to create repositories from templates.
- CI/CD engine with pipeline templates and trigger API.
- Kubernetes/IaC modules for dev/test.
- Shared SSO/IAM, secret manager, and policy engine.
- Service catalog holding owners, repo links, and dashboard URLs; metadata occasionally missing.
- Observability platform with dashboards keyed by service ID.

The IDP team has only four engineers. They receive these requests:

**A.** Developers want to open a service's logs within two clicks from the catalog.

**B.** Developers want to create a standard Java repo and pipeline without manual copying.

**C.** Developers want to self-create a dev environment with namespace, permissions, and quota, currently requiring tickets.

**D.** An executive proposes building a new CI/CD engine so "the IDP has full functionality."

### Tasks

1. Write a JTBD and definition of done for A, B, and C.
2. Select integration level 1–5 from Section 3 for each need; justify via current UX gaps.
3. Identify which specialized systems remain sources of truth.
4. For C, propose request fields, two mandatory policies, a state model, and partial-failure handling.
5. Suppose a month has 50 environment requests, 70% standard dev/test. If 60% of eligible requests use self-service and 90% succeed, estimate monthly completions.
6. Specify what evidence is needed before deciding to build a new CI/CD engine.
7. Propose four pilot acceptance metrics and two conditions forcing scope adjustment or narrowing.

### Suggested Answers

- **A — level 1:** If the catalog holds accurate dashboard URLs and observability supports log search by service ID, a deep link or open-logs action suffices. Prioritize metadata hygiene if links break.
- **B — level 2–3:** Templates and actions invoking Git/CI APIs to create repos and pipelines and register owners. Do not build new Git or CI/CD engines.
- **C — level 4:** Workflow enforcing IAM/quotas, invoking IaC modules, returning request ID, status, and READY outcome; handling errors, idempotency, audit, and cleanup. MVP can cover one dev/test offering.
- **D:** Replacing existing CI/CD demands proof of unfixable limitations, user impact, integration alternatives, TCO, migration, risk, and ops impact; wanting "full functionality" is not a product problem.

For C:

\[
50\times0.70\times0.60\times0.90=18.9
\]

Roughly **19 self-service completions per month** is an illustrative forecast. Eligible denominator is 35 requests. Pilot metrics can cover in-scope completion rate, p75 from request to READY, per-step provisioning errors, and unowned or over-quota resources. If policy bypasses occur or workflows routinely get stuck unrecoverably, halt expansion, fix root causes, and reassess commitments.

## 19. Pre-Build Integration Layer Decision Checklist

| Question | Required evidence |
| --- | --- |
| Is the JTBD clear? | Users, job, obstacles, outcomes |
| What do existing tools support? | Capability matrix of Git, CI/CD, IaC, IAM, catalog, observability |
| Can we start with links, templates, or plugins? | Lightest option tried or ruled out with clear rationale |
| Are there multi-step flows and partial failures? | Dependency map, retry/cleanup, status |
| Are input/output contracts clear? | Scope, ready condition, error codes, lifecycle |
| Are permissions and policies enforced reliably? | Server-side authz, IAM/provider guardrails, audit |
| Are data sources of truth defined? | Resource refs, owner metadata, sync rules |
| Does it add new operational burden? | TCO, owner, SLO, support, versioning, on-call |
| Can adapters be swapped or removed? | Dependencies and migration path documented |
| Tested end-to-end journey with real users? | Pilot, outcomes, per-step errors, feedback |
| Are post-self-service costs and risks measured? | Quotas, TTL, cleanup, orphaned resources |
| Are stop/exit criteria defined? | Failure thresholds, risk, TCO, review criteria |

## 20. Key Takeaways

- **An IDP is a product delivering capabilities and experience**, not a mandate to rebuild Git, CI/CD, IaC, IAM, secrets, catalogs, or observability.
- Start from **JTBDs and success criteria**. Choose the lightest integration level that completes the specific journey, including required policies and operations.
- Separate interfaces, orchestration/contracts, and specialized systems. Keep sources of truth where they belong; store only state the integration layer must own.
- A self-service API has value when users understand outcomes, status, errors, retries, and lifecycle; HTTP 202 never equals done.
- Guardrails, authz, quotas, audit, and secret management must execute at trusted boundaries. Minimal code never justifies skipping controls.
- Calculate **full-lifecycle TCO** and support duties before building new adapters, workflow engines, or custom UIs.
- Expand capabilities using journey data, demand coverage, and operational health—not plugin or component counts.

**Self-check question:** If teams already have stable CI/CD and observability yet must open three tools and file a ticket to deploy to dev, which pieces would you add to the IDP first? What would convince you that workflow orchestration is needed instead of just a template and deep link?
