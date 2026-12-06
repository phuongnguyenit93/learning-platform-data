# Distinguishing an Internal Developer Platform from an Internal Developer Portal

In many organizations, the two terms **Internal Developer Platform** and **Internal Developer Portal** appear side by side, and both are even abbreviated as **IDP**. They are closely related, yet they describe **two different scopes**. Without distinguishing them, an organization can easily invest in a polished lookup interface and expect all provisioning, deployment, authorization, and operational tasks to solve themselves automatically.

An **Internal Developer Platform** is an **internal product that delivers real capabilities** so development teams can self-create services, provision resources, deploy, observe, and manage lifecycles along supported **golden paths**. A platform includes self-service contracts, execution workflows, infrastructure integrations, guardrails, and operational accountability.

An **Internal Developer Portal** is **an access and interaction point** that helps developers discover information, locate services and owners, read documentation, use templates, check statuses, or trigger self-service tasks. A portal can be a crucial part of the IDP experience, but it **does not represent the entirety of the platform's capabilities**.

Keep the relationship in mind:

> **The platform provides the capabilities and fulfillment commitments; the portal helps humans discover and use those capabilities.**

This distinction does not hinge on whether a portal has a "Create service" button. A portal can initiate complex workflows; a platform can serve users through an API, CLI, or Git without needing a portal. The boundary lies in **the end-to-end outcomes delivered and who is accountable for those outcomes**.

## 1. The two concepts from a user's perspective

Suppose a developer wants to create the **orders-api** service, provision PostgreSQL for staging, and deploy the first release.

If the organization only has a website listing a service directory, wikis, repository links, and ticket forms, the developer may find information faster. Yet they still have to wait for a human to provision the database, locate a pipeline template, and verify each step. That can be **a useful portal**, but the self-service journey remains incomplete.

If the organization provides an API or CLI that accepts valid requests, enforces policies, creates the repository, provisions the database, configures the pipeline, deploys, and returns status, the developer can complete the journey without touching a webpage. That is **true IDP capability**, even if no portal has been built yet.

If the portal connects to those APIs and workflows, the developer can pick a template, submit a request, monitor progress, open dashboards, and find owners in a unified experience. That is where **the portal and platform complement each other**.

| Question | Internal Developer Platform | Internal Developer Portal |
| --- | --- | --- |
| **Primary purpose** | Deliver standardized development, provisioning, deployment, and operational capabilities. | Help users discover information and interact with existing capabilities. |
| **Expected output** | Services or resources safely created, modified, deployed, and managed. | Information located, tasks initiated, statuses and links displayed. |
| **Scope** | API contracts, workflows, IaC, CI/CD, runtimes, guardrails, operations, UX. | UI, navigation, catalog, search, documentation, forms, dashboards, integrations. |
| **Access points** | Portal, CLI, API, declarative Git, or combinations thereof. | Usually a web interface, sometimes with companion widgets or tools. |
| **Unit of action** | Capability: create service, provision database, deploy release, decommission resource. | UI journey: find service, pick template, submit request, track progress. |
| **Source of truth for status** | Workflows, APIs, cloud, Git, CI/CD, and runtimes; may aggregate status. | Reads or aggregates data from the platform and related systems. |
| **Guardrails** | Must be enforced at authoritative points: API, IAM, CI, IaC, admission, etc. | Can guide, filter options, and surface errors; should not be the sole enforcement layer. |
| **Operational accountability** | Guarantee platform capabilities, execution workflows, and service commitments. | Guarantee access experience, usability, search, navigation, and information freshness. |
| **Success criteria** | Users complete tasks quickly, reliably, with few handoffs, and within policy. | Users find what they need and interact easily and effectively. |

**There is no rigid split by technology.** A portal product may ship workflow plugins, APIs, or repository scaffolding features. When those components produce operable outcomes with clear accountability, they are contributing to realizing **platform capabilities**. Tool names alone do not define product scope.

## 2. Three real-world models: portal, platform, and their combination

To avoid confusing interface with capability, classify by **what actually happens when a user submits a request**.

### 2.1. Portal primarily for discovery

The portal hosts a service catalog, documentation pages, template listings, owners, and dashboard links. When users need a database, the portal points them to file a ticket. When they need to deploy, it links to a CI/CD page they must configure themselves.

**Value:** finding information, understanding system structure, centralizing links, and reducing time spent asking others. **Limitation:** underlying execution and workflows may remain fragmented, repetitive, and dependent on manual support.

### 2.2. Platform consumed via API, CLI, or Git

The platform publishes a contract such as "provision small staging PostgreSQL." Developers submit requests via CLI or declarative pull requests. The system authenticates, enforces quotas, runs IaC, tracks status, and returns the result.

**Value:** true self-service, automatable inside pipelines, and suitable for machine workflows. **Limitation:** without discovery, docs, and owner lookup, developers must already know commands, schemas, or access points beforehand.

### 2.3. Portal as the unified interface for the platform

The portal presents the catalog, templates, and self-service journeys. Selecting "Create service" calls platform APIs/workflows; policies, provisioning, and deployment execute underneath. The portal receives a request ID to display progress, errors, and outcomes.

**Value:** combines automation with an approachable, consistent experience. **Challenge:** requires managing integrations, data sources, and UI-to-backend contracts; avoid letting the portal mask errors or real state.

~~~mermaid
flowchart LR
    subgraph P1["Portal mainly for discovery"]
        U1["Developer"] --> UI1["Catalog / Docs / Links"]
        UI1 --> TICKET["Tickets or external manual steps"]
    end
    subgraph P2["Platform without a portal"]
        U2["Developer / Pipeline"] --> API2["CLI / API / Git"]
        API2 --> WORK2["Policy + Workflow + Infrastructure"]
    end
    subgraph P3["Portal + Platform"]
        U3["Developer"] --> UI3["Portal: Discover / Request / Track"]
        UI3 --> API3["Platform API"]
        API3 --> WORK3["Policy + Workflow + Infrastructure"]
        WORK3 -. "Status / Results" .-> UI3
    end
~~~

These three models are **viable configurations**, not three mandatory maturity stages. For a small team, good APIs and templates may suffice. For a multi-team organization, a catalog and portal often reduce discovery and support costs significantly.

## 3. Where the portal sits in an IDP architecture

A reference architecture can be divided into four areas of responsibility:

1. **Experience layer:** portal, CLI, and user-facing entry points.
2. **Capability / control layer:** self-service APIs, request management, identity, authorization, policies, quotas, workflows, and metadata.
3. **Execution layer:** Git providers, CI/CD, IaC, cloud APIs, secrets managers, runtimes, and observability.
4. **Product operations:** experience measurement, reliability, support, versioning, documentation, and continuous platform improvement.

~~~mermaid
flowchart TB
    DEV["Developer / Team / Automation"]
    subgraph EXPERIENCE["Experience layer"]
      PORTAL["Developer Portal"]
      CLI["CLI / Git declarative"]
    end
    subgraph CONTROL["Platform capabilities / control"]
      CAT["Catalog + metadata API"]
      API["Self-service API + contracts"]
      IAM["Identity, authorization, policy, quota"]
      WF["Workflow orchestration + status"]
    end
    subgraph EXEC["Execution layer"]
      GIT["Git + CI/CD + GitOps"]
      IAC["IaC + Cloud + Databases"]
      RUN["Runtime + Observability"]
    end
    OPS["Product operations: SLO, support, telemetry, feedback"]

    DEV --> PORTAL
    DEV --> CLI
    PORTAL --> CAT
    PORTAL --> API
    CLI --> API
    API <--> IAM
    API --> WF
    WF --> GIT
    WF --> IAC
    WF --> RUN
    GIT -. "metadata / status" .-> CAT
    IAC -. "resources / owner" .-> CAT
    RUN -. "deployment / health" .-> CAT
    OPS -. "measure / improve" .-> PORTAL
    OPS -. "operate" .-> API
~~~

Components may be deployed together or split across systems. What matters is the **contract of responsibilities**:

- The portal provides the experience, presentation data, navigation, and user interaction.
- The Platform API validates inputs, checks permissions, manages requests, and publishes a stable contract.
- Workflows orchestrate steps and reflect status, including partial failures.
- Execution systems modify resources or deploy software.
- The catalog and observability help users locate objects, owners, statuses, and error-resolution paths.

**Do not rely solely on the portal UI to protect resources.** If the underlying API still accepts invalid actions, hiding a button in the UI is not an effective guardrail.

## 4. Which features typically belong to the portal?

A developer portal commonly offers the following experiences:

| Portal experience | What task do users solve? | Conditions to be useful |
| --- | --- | --- |
| **Service catalog** | Find services, owners, domains, repositories, dependencies, and lifecycle states. | Reliable metadata with defined sources and update mechanisms. |
| **Search & navigation** | Find docs, runbooks, dashboards, APIs, or contacts. | Permission-aware search, quality indexing, valid links. |
| **Documentation / TechDocs** | Learn how to use golden paths, APIs, standards, and troubleshoot errors. | Documentation tested and updated alongside platform changes. |
| **Template gallery** | Choose a service template suited to the workload. | Displays version, owner, support tier, and usage constraints. |
| **Action forms** | Declare details to create a service, provision resources, or deploy. | Inputs validated and mapped to backend contracts. |
| **Workflow status** | Track requests, understand errors, know next steps. | Includes request ID, per-step status, and live backend data. |
| **Deployment / runtime views** | View running versions, CI links, logs, metrics, and alerts. | Integrates status sources with timestamps, distinguishing desired/observed. |
| **Standards / scorecards** | Check whether a service has an owner, docs, SLOs, alerts, and mandatory policies. | Transparent rules and links to remediation steps. |
| **Feedback & support** | Report UX bugs, suggest improvements, or ask for help. | Dedicated team triaging, prioritizing, responding, and tracking. |

A portal does not need every feature to be valuable. For example, an organization suffering from "nobody knows who owns services" might start with a catalog and search. An organization needing self-service provisioning might start with APIs and add a portal when appropriate.

### The service catalog is not the entire platform

The catalog is a highly visible component in a portal. It typically stores service names, owners, repos, APIs, dependencies, environments, runbooks, and dashboards. Yet a successfully created catalog record **does not prove** that the service is built, deployed, secured, monitored, or provisioned to standard.

For example:

| Catalog state | Actual state | Interpretation |
| --- | --- | --- |
| Record for `orders-api` exists with complete owner. | No deployment yet. | Service is registered, but not yet running. |
| Deployment link exists. | Rollout is failing. | Portal must show runtime errors, not report "healthy" by default. |
| Database reference exists. | Database is still provisioning. | Resource is not yet ready for the application to connect. |
| Dashboard link exists. | Dashboard has no data or lacks access permissions. | Observability experience is still incomplete. |

The catalog should expose the **source and observation timestamp** for critical information. Git, CI/CD, IAM, and runtimes can serve as distinct sources of truth for different data types; the portal aggregates and guides users to them.

## 5. Which capabilities make up the platform?

An IDP is evaluated by **journeys with clear outcomes**. Rather than asking "Have we installed Terraform, Backstage, or Kubernetes yet?", ask "Which tasks can developers complete end-to-end with minimal manual dependencies?"

### Creating services via a golden path

The journey to create an HTTP service typically includes: picking a template, validating inputs, creating a repository, declaring an owner, configuring pipeline and runtime, registering in the catalog, and setting up health checks, logging, and deployment paths. The portal may render the form; **the platform must guarantee that real changes occur and are verifiable**.

### Provisioning resources by contract

A capability like "Provision staging PostgreSQL" needs to define allowed plans, quotas, IAM, backups, networking, secrets, lifecycle, cost, and completion criteria. Clicking "Request database" is only the starting point. The expected outcome is a **usable** resource within policy boundaries.

### Deploying and managing releases

The platform standardizes builds, tests, policy checks, artifact delivery to runtimes, rollout monitoring, and rollback paths. The portal may display versions and release status; backend workflows must ensure actual execution.

### Security and governance

Platform capabilities must enforce permissions, quotas, policy as code, auditing, and environment boundaries. The portal helps users understand options and rejection reasons, but API/cloud access must be protected independently.

### Platform operations

The platform bears responsibility for API reliability, workflows, infrastructure integrations, template compatibility, support, and incident handling. A healthy UI does not imply that provisioning capabilities are healthy.

**Note:** parts of platform capability may be built directly inside the portal system itself. That is an implementation choice and does not alter the distinction between the **user interface** and **end-to-end capability commitments**.

## 6. A concrete task: "Create a new service"

Consider a request from a developer on `team-checkout`: create **orders-api** using PostgreSQL in staging, deploy its first version, and establish operational information.

### Case A: portal only links to tools

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Developer Portal
    participant Ticket as Ticket system
    participant Infra as Platform/Infra team
    participant CI as CI/CD

    Dev->>Portal: Search for template and guides
    Portal-->>Dev: Links to repository, ticket, docs
    Dev->>Ticket: Request database/namespace
    Ticket->>Infra: Wait for someone to pick up
    Infra-->>Dev: Resource provisioned
    Dev->>CI: Configure and run pipeline manually
    CI-->>Dev: Deploy result
~~~

**The portal helped with wayfinding**, yet the user still had to open tickets, wait, coordinate, and manually stitch results together. The task may succeed, but multiple handoff points remain intact.

### Case B: portal connected to platform self-service capabilities

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant Portal as Developer Portal
    participant API as Platform API
    participant Policy as Identity / Policy
    participant Work as Workflow
    participant Git as Git / CI-CD
    participant Infra as IaC / Cloud / Runtime
    participant Cat as Catalog

    Dev->>Portal: Choose HTTP template, orders-api, staging
    Portal->>API: Submit CreateServiceRequest
    API->>Policy: Authenticate, check permissions, quota, guardrails
    alt Fails conditions
        Policy-->>API: Reject with reason
        API-->>Portal: Error + fix steps / exception path
        Portal-->>Dev: Display next action
    else Valid
        Policy-->>API: Allow
        API->>Work: Start workflow run
        API-->>Portal: Request ID + status accepted
        Portal-->>Dev: Progress tracking link
        Work->>Git: Create repository and pipeline
        Work->>Infra: Provision database, identity, runtime
        Infra-->>Work: Resource ready
        Work->>Git: Build, test, deploy staging
        Git->>Infra: Deliver release to environment
        Infra-->>Work: Deployment healthy
        Work->>Cat: Record owner, service, deployment, dashboard
        Work-->>API: Complete with result links
        Dev->>Portal: Check request
        Portal->>API: Fetch status
        API-->>Portal: Succeeded and results
        Portal-->>Dev: Repository, endpoint, dashboard, owner
    end
~~~

**Design note:** the workflow above is illustrated linearly; in reality, many steps run asynchronously or in parallel. Outputs should be based on verified state rather than reporting success merely because an execution command was accepted.

### Comparing observable outcomes

| Criterion | Link-only portal | Portal backed by platform |
| --- | --- | --- |
| User starting point | Search for links and guides. | Pick a golden path from the catalog. |
| Providing information | May re-enter across multiple forms/tickets. | Declare once under a reusable contract. |
| Permission/policy checks | Scattered, often discovered late. | Checked upfront and at critical enforcement points. |
| Resource provisioning | Waiting or manual execution. | Workflow auto-provisions within bounds; exceptions follow a dedicated path. |
| Progress tracking | Multiple tools, asking support staff. | Request ID, per-step status, actionable errors. |
| Completion criteria | May vary by each team's interpretation. | Contract explicitly defines repo, resources, deploy, and operational info. |
| Post-creation operations | Users hunt for owners and dashboards themselves. | Service, owner, resources, and deployments linked in catalog. |

Value comes from **connecting the journey and executing with accountability**. A portal makes the journey easier to use, but it cannot replace the required backend automation.

## 7. Self-service contracts: the vital bridge between layers

The portal and platform should communicate through a **versioned contract**. It defines valid inputs, identity, permissions, outputs, statuses, errors, and task lifecycles. This lets users perform the exact same action via the portal or CLI/API under consistent protections.

An **illustrative** declaration example, not a mandatory universal schema:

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
  options:
    exposure: internal
    observability: standard
~~~

The Platform API can return a **request ID** immediately upon acceptance:

~~~json
{
  "requestId": "req-1042",
  "operation": "create-service",
  "status": "accepted",
  "statusUrl": "https://platform.example.org/requests/req-1042"
}
~~~

Upon completion, the status transitions to **succeeded** and returns links to the service, repository, deployment, and dashboard. On failure, the response must state the failed step, cause, retryability, and required action. The `example.org` addresses are illustrative only.

### Important contract obligations

1. **Consistent authorization:** the same request must not bypass policies just because it arrives via CLI instead of the portal.
2. **Idempotency:** if a user or UI retries after a timeout, the backend must prevent duplicate repositories, databases, or namespaces.
3. **Asynchronous states:** `accepted` or `running` is not `succeeded`; the portal should accurately display progress.
4. **Partial failures:** the repository may be created while the database fails; the backend must track this and support safe retries or remediation.
5. **Secret safety:** never return plaintext passwords/tokens in workflow history or logs; use secret references and proper access controls.
6. **Cancellation and decommissioning:** define how to cancel in-flight tasks and update or delete resources while checking dependencies and data retention policies.
7. **Versioning:** when changing APIs or templates, manage compatibility across the portal, CLI, and other consumers.

A portal can build a great UI on top of this contract; the quality and correctness of **execution** must still be verified in the backend.

## 8. Service catalog: a prime example of the portal-platform intersection

The catalog is often seen as "the core feature of a portal" because users interact with it through a search page. Yet making a catalog trustworthy requires **backend platform work**:

- Creating and updating metadata when services are initialized, change owners, or retire.
- Syncing repositories, artifacts, deployments, resources, dashboards, and runbooks from their respective sources.
- Defining the source of truth per attribute along with observation timestamps.
- Enforcing read permissions on sensitive information by user/tenant.
- Monitoring for records missing owners, broken links, retired services, or stale metadata.

Conceptual metadata example:

~~~yaml
# Illustrative data only; not a mandatory schema for any specific catalog.
serviceId: orders-api
displayName: Orders API
ownerTeam: team-checkout
lifecycle: active
repository: https://git.example.org/team-checkout/orders-api
deployments:
  - environment: staging
    desiredVersion: "1.9.0"
    observedVersion: "1.9.0"
    health: healthy
    observedAt: "2026-11-20T09:30:00Z"
  - environment: production
    desiredVersion: "1.8.2"
    observedVersion: "1.8.2"
    health: healthy
    observedAt: "2026-11-20T09:28:00Z"
~~~

A **service** is a logical component; a **deployment** is a version and configuration in an environment; a **resource** is a database/queue/runtime used by the service. Merging them into one object causes the portal to display incorrect versions or statuses.

### Does the catalog need to be the source of truth for all data?

Not necessarily. A sensible design can draw from:

| Attribute | Appropriate source | Portal role |
| --- | --- | --- |
| Owner, service type, docs | Team-declared metadata or a designated governance system. | Display, search, flag records missing owners. |
| Build/test history | CI/CD and artifact registry. | Link pipelines and statuses. |
| Current deployment and health | Runtime, GitOps controller, cloud, or monitoring. | Display status with observation timestamps. |
| Action permissions | Identity provider, IAM, or policy system. | Present valid options; backend enforces authorization. |
| Existing resources | Cloud APIs and IaC state, properly reconciled. | Locate resources and associate them with services/owners. |

A polished service directory with stale metadata increases investigation time and erodes developer trust. **Data source quality and sync pipelines are platform responsibilities**, even if users only see the portal page.

## 9. Guardrails: the portal helps explain rules, the platform enforces them

Suppose a user has permission to create a small PostgreSQL instance in staging but cannot create a production database containing sensitive data.

The portal can hide inappropriate options, display quotas, explain reasons, or route to an exception request workflow. However, if the backend permits calling the production database creation API directly without checks, the system remains unsafe.

| Layer | What can it do? | Points to watch |
| --- | --- | --- |
| **Portal UI** | Validation, option guidance, quota and policy notices. | UI supports UX; it is not the sole security boundary. |
| **Platform API** | Authentication, authorization by actor/action/object/environment, request validation. | Every entry point must pass through appropriate policies. |
| **Workflow** | Pre-execution condition checks, recording decisions and audits. | Requires safe retries without skipping checks on resume. |
| **IaC / CI/CD / policy as code** | Validate infrastructure configs, images, permissions, release policies. | Same rules applied across related execution paths. |
| **Cloud IAM / runtime admission** | Enforce permissions and configurations at execution points. | Prevents bypassing via alternative access paths. |
| **Observability / audit** | Detect out-of-band changes and violations. | Distinguish post-hoc detection from upfront prevention. |

Effective guardrails ensure **standard requests self-serve rapidly** while **exceptions receive clear review**. Do not turn every low-risk staging operation into a manual approval queue, nor drop necessary controls just to boost portal success metrics.

## 10. A product with a portal is not necessarily a complete platform

Sometimes an organization installs a portal framework—such as **Backstage**—and calls the entire system an IDP. Backstage provides developer portal capabilities like a catalog, templates, and a plugin ecosystem; depending on configuration and integrations, a portal built on it can trigger self-service tasks. However, installing a product **does not automatically provide** policy-compliant database provisioning, stateful deployments, quotas/IAM, recovery workflows, or resource ownership.

To assess whether a solution has reached platform capability, test a concrete scenario:

> Can a new developer create an HTTP service, provision a staging database, and get a working deployment end-to-end along a supported path? When it fails, can they see the status, the accountable owner, and how to proceed?

If the answer is "they have to ask specialists and work outside the system," gaps remain. The portal may still deliver standalone value, but actual self-service capabilities should be described honestly.

### Tools are components, not product architecture

| Tool / technology | What role can it play? | What it does not guarantee on its own |
| --- | --- | --- |
| Developer portal framework | Catalog, UI, templates, docs, plugins. | Complete workflows and governance over all resources. |
| CI/CD | Builds, tests, releases, and automated steps. | Discoverability, ownership, and lifecycle of all resource types. |
| Kubernetes / PaaS | Application deployment runtime. | Service creation experience, org policies, and end-to-end support. |
| Terraform / IaC | Declarative resource provisioning. | Self-service contracts, approvals, status, and UX without integration. |
| Secrets manager / IAM | Secrets and identity/permission management. | Automatically defining provisioning, usage, and revocation flows per journey. |
| Observability stack | Collecting metrics, logs, traces, alerts. | Linking owners, docs, and support processes in the catalog without integration. |

An IDP's value lies in **turning components into capabilities with contracts, experiences, and accountable owners**, not merely increasing the number of plugins or dashboards.

## 11. Who owns the portal, and who owns the platform?

Organizationally, the portal may be built by the same Platform Engineering team or by a dedicated Developer Experience group. Splitting teams is not mandatory; what must be separated are **product and operational responsibilities**.

| Responsibility | Common duties |
| --- | --- |
| **Portal / developer experience** | Search, navigation, catalog UI, forms, docs, error UX, and accessibility. |
| **Platform capability owners** | Designing APIs, contracts, policies, workflows, IaC/CI/CD integrations, runtimes, and lifecycles. |
| **Service catalog / metadata owners** | Defining schemas, sources of truth, syncing, ownership, and data quality. |
| **Security / compliance** | Defining policies and evidence requirements; reviewing exceptions. |
| **SRE / infrastructure** | Operating infrastructure components, reliability standards, on-call, and incident response per model. |
| **Platform product owner** | Identifying target users, prioritizing journeys, collecting feedback, and measuring impact. |
| **Application teams** | Developing business logic, operating their services, adhering to chosen contracts. |

### Incident handling example

A developer clicks "Provision database" and the portal displays an error. There are at least three possibilities:

1. **The portal failed to call the API:** could be client auth, network, UI, or integration failure.
2. **The API rejected a syntactically valid request that violated policy:** this is an intentional decision; the portal must clearly explain unmet conditions and remediation paths.
3. **The workflow accepted the request, but cloud provisioning failed:** requires checking backend/IaC/cloud, preserving the request ID, and providing status and retry options.

Never collapse all three into a generic "Something went wrong, contact the platform team" message with no context. Users need to know **where the error occurred, what the task already created, and what the safe next step is**.

## 12. Operating two layers and managing reliability

A portal may render normally while the provisioning API is down. Conversely, APIs and workflows may be running smoothly while the portal is unreachable. Therefore, distinguish **interface availability** from **journey completion capability**.

| Level | Operational signals | Meaning for users |
| --- | --- | --- |
| **Portal** | Uptime, UI errors, search latency, catalog rendering. | Can users access and interact with the UI? |
| **Platform API** | Availability, authorization/error rates, latency, quotas. | Can valid requests be submitted? |
| **Workflow** | Queue time, success/failure rate, retries, stuck executions. | Are requests progressing and completing? |
| **Execution systems** | IaC/cloud errors, CI/CD failures, runtime readiness. | Are resources and deployments ready to use? |
| **End-to-end** | Time to first deployment, self-service completion, user satisfaction. | Are users actually achieving their goals? |

Provide a way to show degraded status per capability. For example, if search/catalog works while "Provision PostgreSQL" is failing, the portal can show an accurate notice, status of existing requests, and expected update times when reliable data exists, instead of reporting the whole platform as "healthy."

### Version management

When backend schemas or workflow states change, the portal/CLI are consumers that must maintain compatibility. When software templates change, services created from older templates **are not automatically upgraded**. A version lifecycle, changelogs, deprecation strategy, and migration guides are required.

This reinforces that an IDP is a **continuously operated internal product**: it has users, owners, a backlog, support policies, and ongoing improvement needs just like any other software product.

## 13. How do measuring portal quality and platform value differ?

A common measurement mistake is using **portal visits** as proof of **developer productivity**. Visit counts may show UI traffic, but they do not reflect wait times, self-service capability, or operational reliability.

### Portal-layer metrics

| Metric | Question to answer | Interpretation limits |
| --- | --- | --- |
| Search success rate | Do users find the right service, doc, or owner? | Must define "found right result," not just count queries. |
| Task navigation time | How long from entering the portal to finding the needed action? | Getting to a form quickly does not guarantee fast backend completion. |
| Form completion / abandonment | Do users fill out and submit requests successfully? | Counting submissions alone misses downstream failures. |
| Documentation usefulness | Do guides help users resolve tasks independently? | Combine qualitative feedback with practical observation. |
| Catalog freshness / ownership coverage | Is data up to date and are owners identifiable? | Populated fields do not guarantee accurate data. |
| Accessibility / usability feedback | Can new users and users with varied needs operate it easily? | Combine task observation with UX testing. |

### Platform-layer and end-to-end journey metrics

| Metric | Question to answer | Notes |
| --- | --- | --- |
| Time to first successful deployment | How long from valid request until the service runs and meets criteria? | Agree on start point, completion criteria, and environment. |
| Provisioning lead time | How long until a requested resource is usable? | Separate approval wait time from system processing. |
| Self-service completion rate | What share of requests finish without manual handoffs outside the standard flow? | Include failures, cancellations, and abandonments in an appropriate denominator. |
| Workflow success / retry / stuck rate | Are tasks reliable, and which step fails? | Categorize input, policy, integration, and infrastructure errors. |
| Guardrail compliance | Do resources have proper owners, quotas, IAM, backups, and audits? | Speed must not come at the expense of mandatory controls. |
| Developer satisfaction | Do users find workflows easy, autonomous, and transparent in status? | Combine system telemetry with interviews. |
| Platform reliability | Do delivered capabilities meet commitments? | Distinguish portal uptime from request completion capability. |

### Example of measuring a journey properly

Select the journey **"Create a new HTTP service and deploy to staging with logging, owner, and dashboard"**.

- **Start point:** a valid request is submitted via portal or CLI.
- **Completion point:** repo, pipeline, database (if requested), healthy deployment, catalog entry, and observability links are ready.
- **Context:** owning team, workload type, environment, template version, and policy version.
- **Measurements:** end-to-end p50/p90 duration, success rate, wait time, retries, per-step errors, satisfaction.
- **Comparison:** measure before/after on comparable requests; do not attribute all application release-velocity changes directly to the platform.

Metrics across both layers complement each other. If many users abandon forms, the portal may need UX fixes. If forms submit smoothly yet resources wait for hours, examine workflows, approval policies, and backends. If both are fast yet services lack backups or owners, guardrails have gaps.

## 14. Should you start with the portal or the platform?

The answer depends on the organization's **biggest pain point** and ability to deliver early value—not on a tool's popularity.

| Situation | Sensible priority | What must be demonstrated |
| --- | --- | --- |
| Many services, hard to find owners and doc links. | Catalog, search, metadata, and portal experience. | Users locate accurate owners, repos, and dashboards faster; data stays fresh. |
| Staging database creation requires many tickets. | Self-service capabilities, policies, workflows, and APIs first. | Resources provision safely with status visibility and lower wait times. |
| Teams copy pipelines and configs inconsistently. | Templates, golden paths, standard CI/CD, and upgrade mechanisms. | Newly created services meet standards and deploy successfully. |
| Solid platform APIs exist, but few know how to use them. | Portal, documentation, onboarding, and API discovery. | Higher task completion rate without specialist help. |
| Few services, one team on simple infrastructure. | Lightweight API/CLI, templates, and concise docs may suffice. | Benefits of a dedicated portal outweigh build and operating costs. |
| A portal exists, yet every action opens a ticket. | Pick one high-frequency task to build a true self-service workflow. | Can go from request to output without routine manual handoffs. |

### Product-oriented improvement roadmap

**Step 1 — Pick a concrete journey.** E.g., "create HTTP service and deploy to staging." Observe how users do it today, wait times, permissions, errors, and handoff points.

**Step 2 — Standardize the capability contract.** Define inputs, outputs, policies, quotas, statuses, retries, versioning, and decommissioning. No need to start with complex UI.

**Step 3 — Automate what can be standardized.** Integrate Git, CI/CD, IaC, identity, and runtimes; test failure cases, retries, approvals, and appropriate rollbacks.

**Step 4 — Design fitting access points.** CLI/API for users and automation; portal for discovery, picking templates, tracking progress, viewing results, and getting support when needed.

**Step 5 — Operate and improve with data.** Measure task completion, lead time, policy compliance, catalog accuracy, reliability, and developer feedback. Expand to other journeys once value is evidenced.

The sequence is flexible: if the biggest pain is finding information, build the catalog early. Every investment, however, should tie to **a real need and verifiable outcomes**.

## 15. Common pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Renaming an internal website to "IDP" and calling it done. | Provisioning and deployment still require tickets. | Evaluate by capabilities and end-to-end journeys. |
| Assuming a portal is mandatory to have a platform. | Investing in UI before backends deliver value. | Start with API/CLI/Git and add a portal later if helpful. |
| Treating plugin count as platform maturity. | Many integrations, yet fragmented and hard-to-maintain workflows. | Select plugins based on journeys and contracts. |
| Holding authorization logic solely in the portal. | Direct API/cloud calls can bypass controls. | Enforce policies in backends, IAM, and execution points. |
| UI reports success right after backend accepts the request. | Resource is not yet usable; workflow may fail. | Distinguish accepted, running, waiting, failed, and succeeded. |
| Catalog has no update mechanism. | Owners, dependencies, and deployments are wrong or stale. | Define sources of truth, sync, reconciliation, and alerts. |
| Never upgrading a template. | Security flaws and outdated configs get replicated. | Versioning, testing, deprecation, and upgrade guidance. |
| Using portal visits as the sole KPI. | Blind to wait times, self-service rates, and infrastructure errors. | Measure both portal UX and platform outcomes. |
| No owner for workflows/capabilities. | Incidents bounce between teams; developers lack support. | Clarify accountability, runbooks, on-call, and escalation paths. |
| Forcing every workload onto one golden path. | Users must break rules or build shadow workarounds. | Segment needs and provide controlled exception mechanisms. |

## 16. Case study exercise: evaluating an existing "developer portal"

Company A has a portal displaying 200 services along with repositories and owners. The portal also offers a "Create backend service" button. Clicking it creates a repository from a template, but developers still must file two tickets for a database and a namespace, then configure pipelines and dashboards themselves.

**Analysis prompts:**

1. Which existing features belong to the **portal** layer, the **platform** layer, or both? Explain by output outcomes rather than button labels.
2. At which step should the "Create backend service" journey be considered complete to fit organizational goals? Is having only a repository enough?
3. Choose the two highest-impact manual tasks. Define a minimal self-service contract for each: inputs, outputs, policies, statuses, and lifecycle.
4. Describe how the portal submits requests and receives a request ID, per-step statuses, and actionable errors. If the backend fails after the repository is created, what should the user see?
5. Distinguish guardrails explained by the UI from guardrails that must be enforced at API/IAM/CI/IaC layers.
6. Propose three **portal** metrics and three **platform** metrics to measure change, including at least one end-to-end metric and one policy-compliance metric.
7. Identify the teams owning the portal, provisioning capabilities, catalog metadata, and incident handling.

A strong answer describes **user-visible behavior and state**, the systems actually performing **execution and enforcement**, and **how readiness is verified**.

## 17. Key takeaways

- **An Internal Developer Platform** is an internal product providing capabilities from service creation, provisioning, and deployment through operations, complete with contracts, guardrails, and support accountability.
- **An Internal Developer Portal** is an experience hub for discovering catalogs, documentation, templates, self-service actions, progress, and outcomes. A portal can be part of a platform without encompassing all of it.
- **Portals can run workflows; platforms can exist without portals.** Distinguish them by end-to-end outcomes and accountability, not by button counts or tool names.
- **Self-service APIs and workflows** connect user requests to Git, CI/CD, IaC, cloud, and runtimes; they must expose status, errors, retries, idempotency, and completion criteria.
- **Catalogs** support discovery; **policies/guardrails** must be enforced at authoritative points; **observability** links system status to user journeys.
- **Measure both layers:** portals are evaluated on search, navigation, forms, and information quality; platforms on task completion, speed, reliability, controls, and real experience.

**Self-review question:** If your organization already has a developer portal with a catalog and templates, what else must happen so a developer can **self-create a service with a database and deploy it to staging successfully**? Distinguish steps occurring in the portal from platform execution commitments, then propose how to measure the results.
