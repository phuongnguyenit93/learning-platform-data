# Integrating Existing Tools Before Considering Broad Replacement

## 1. Why Should an IDP Start from the Existing Tool Ecosystem?

An **Internal Developer Platform (IDP)** is an internal product that enables developers to self-create services, provision resources, and deploy through **golden paths**. The platform typically connects service catalogs, source control, CI/CD, artifact registries, cloud/Kubernetes, secrets, identity, observability, security scanning, incident management, and cost governance systems.

An organization usually already operates many tools serving parts of the developer workflow before building an IDP. Source control offers repository templates; CI systems have pipeline libraries; cloud portals have resource catalogs; Kubernetes has operators; observability provides dashboards; ticketing handles approval workflows. Those tools may already solve parts of the job well, complete with APIs, data, and dedicated operations teams.

If an IDP rebuilds every function without understanding the existing ecosystem, the organization ends up with yet another portal, another database, another identity mapping, another integration, and another place developers must update status. A new UI layer does not automatically create self-service. Conversely, when an IDP integrates existing tools properly, developers move through a unified journey while specialized systems keep doing what they do best.

For instance, teams already use GitHub Enterprise or GitLab for repositories, Jenkins or GitHub Actions for builds, Harbor or a cloud registry for images, and Argo CD for deployments. The IDP does not need to replace source control, the CI engine, the registry, and the GitOps controller. It can provide a service creation journey, invoke APIs to create repositories, generate pipeline configs, register catalog entries, provision runtime identities, and track deployment status from existing systems.

The lesson **"Integrating Existing Tools Before Considering Broad Replacement"** belongs to the **Adoption and Rollout** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module. It develops an integration-first approach: inventorying the toolchain, mapping capabilities and ownership, selecting integration patterns, protecting sources of truth, handling identity/data contracts, evaluating buy/build/replace, and executing incremental migrations.

After this lesson, readers will be able to:

1. Inventory existing tools, workflows, owners, and dependencies.
2. Distinguish capability, product, system of record, and orchestration layer.
3. Determine which functions to keep, integrate, extend, or replace.
4. Design integrations via APIs, events, webhooks, adapters, and declarative configuration.
5. Define sources of truth and prevent dual-writes across systems.
6. Design identity, authorization, data mapping, idempotency, and error handling.
7. Measure integration costs versus replacement costs.
8. Plan pilots, migration paths, rollbacks, and decommissioning.
9. Evaluate adoption, reliability, operational toil, and developer experience post-integration.

> **Principle:** An IDP should orchestrate the experience and policies across the journey while leveraging existing specialized capabilities. Replace tools only when gaps, risks, or total costs are proven by evidence.

## 2. Distinguishing Tool, Capability, Workflow, and Source of Truth

A single product can deliver multiple capabilities; a single capability can be supported by multiple tools. Never decide to replace something based purely on product name or UI.

| Concept | Meaning | Example |
| --- | --- | --- |
| Tool/system | Technical product or service | GitLab, Jenkins, Vault, Kubernetes |
| Capability | Ability developers need | Create repository, build image, issue secret |
| Workflow | Sequence of steps producing an outcome | Create service through staging deployment |
| System of record | Authority storing canonical state | Identity directory, service catalog |
| Orchestrator | Coordinates multiple systems | IDP workflow engine |
| Adapter/connector | Translates contracts between IDP and tool | Git provider adapter |
| Control plane | Manages intent, policy, lifecycle | IDP API/catalog/policy |
| Execution plane | Executes work or runs workloads | CI workers, Kubernetes, cloud |

### 2.1. Start from Capability, Not Vendor

Ask what job developers need to accomplish: create a service, build artifacts, deploy, manage secrets, or observe runtime. Then identify where that capability currently lives and where gaps exist in the experience.

### 2.2. A Tool Can Retain a Specialized Role

The CI system can remain the authority for build execution; the artifact registry manages image digests; the identity provider manages principals; the IDP simply connects them into a journey. There is no need to copy all state into a new database.

### 2.3. An IDP Is Not a Monolithic Replacement Suite

An IDP is a product experience and orchestration layer. A strong IDP can provide a catalog, policies, workflows, and a developer portal while relying on specialized systems underneath. What matters is giving developers an understandable workflow while keeping ownership and authority unambiguous.

### 2.4. Distinguish UI from Capability

If two tools look similar in UI yet differ in APIs, lifecycles, permissions, and operational models, swapping the UI will not replace the capability. Conversely, you can keep backend tools and expose a unified interface.

## 3. Inventorying the Toolchain Before Designing Integrations

You cannot decide what to integrate or replace without knowing which tools are in use, who owns them, and how workflows actually run.

### 3.1. Inventory by Developer Journey

Inventory across the lifecycle:
- Plan/design: issue trackers, architecture repositories, docs.
- Source: Git hosting, code review, templates.
- Build/test: CI runners, test systems, quality gates.
- Artifact: container/package registries, signing.
- Provision: Terraform/Pulumi, cloud APIs, Kubernetes operators.
- Deploy: GitOps, CD tools, release management.
- Secrets/identity: IdP, Vault, cloud IAM, workload identity.
- Observe: logs, metrics, traces, dashboards, alerting.
- Secure: SAST, SCA, container scanning, policy-as-code, SBOM.
- Operate: incident management, on-call, change management.
- Govern: CMDB, service catalog, cost management, audit.

### 3.2. Inventory Record

| Field | Information to capture |
| --- | --- |
| Tool/capability | System name and what it does |
| Product owner | Accountable person/team for the product |
| Technical owner | Team operating and supporting it |
| User groups | Teams/personas currently using it |
| Workflow stage | Which journey steps are supported |
| Source of truth | Which data the system owns |
| API/events | Interfaces and limits |
| Identity model | Human/workload auth |
| Data classification | Data stored and shared |
| Availability/SLO | Reliability and support hours |
| Cost/license | Direct and operational costs |
| Constraints | Rate limits, regions, quotas, lifecycle |
| Pain points | Delays, duplicate work, manual steps |
| Exit/contract | Exports, portability, vendor dependency |

### 3.3. Gathering Evidence

Use:
- System usage and API telemetry.
- Ticket volume and support requests.
- CI/CD durations and failure logs.
- Provisioning lead time.
- User interviews and shadowing.
- Architecture/dependency diagrams.
- Contracts/licenses and support commitments.
- Incident history.
- Owner interviews.

Do not conclude a tool is "unused" simply because its web dashboard shows low traffic; traffic may go through service accounts or other integrations.

### 3.4. Shadow IT and Off-Catalog Workflows

Look for personal scripts, sample repositories, manually created cloud resources, custom webhooks, and approval spreadsheets. These can reveal unmet needs, while also introducing risk and missing ownership.

### 3.5. Distinguish Low Adoption from Poor Tool Fit

Low adoption can stem from:
- Nobody knowing the tool exists.
- Difficult access/onboarding.
- Poor UX or documentation.
- Tool not solving the right job.
- Low reliability.
- Obstructive policies/permissions.
- Tool serving only a small cohort.

Understand the root cause before replacing.

## 4. Mapping Capabilities to Existing Systems

A capability map highlights where functions already exist, where gaps sit, and where overlaps occur.

### 4.1. Sample Capability Matrix

| IDP capability | Existing tool that can support it | What the IDP should do |
| --- | --- | --- |
| Repository creation | Git hosting API/templates | Orchestrate and apply standards |
| CI pipeline | CI platform | Generate config, trigger, track status |
| Artifact build/sign | CI + registry/signing service | Bind digest and provenance |
| Service catalog | Catalog/CMDB | Resolve ownership, expose discovery |
| Provisioning | IaC engine/cloud/Kubernetes | Submit operations, track lifecycle |
| Secrets | Vault/cloud secret manager | Bind workload identity and secret references |
| Deployment | GitOps/CD system | Request rollouts, read health |
| Observability | Logs/metrics/traces tools | Bootstrap defaults and link resources |
| Security scanning | Scanner/SBOM/policy engine | Enforce gates, consume evidence |
| Incident/on-call | Incident management | Route owner and runbook context |
| Cost governance | Billing/FinOps platform | Bind labels, expose allocation |

### 4.2. Overlap Does Not Automatically Mean Duplication

An existing portal and an IDP may both display a service catalog, yet one serves as an enterprise inventory while the other serves as a lifecycle entry point. Clarify who owns each field and who merely displays a projection.

### 4.3. Gap Analysis

For each capability, mark:
- Available and fit.
- Available but limited.
- Missing.
- Duplicated.
- Unsupported integration.
- High operational burden.
- Security/compliance gap.

### 4.4. Do Not Equate Feature Checklists

A tool claiming "template support" may still fall short if it lacks versioning, approvals, auditing, or an API. Evaluate semantics and lifecycle, not just feature checkboxes.

## 5. Classifying Decisions: Keep, Integrate, Extend, Replace, or Retire

Not every capability warrants the same strategy.

| Decision | When appropriate | Example |
| --- | --- | --- |
| Keep | Tool does the job well without changes | Keep Git hosting |
| Integrate | Tool is solid but workflows are fragmented | IDP calls API to create repo |
| Extend | Tool lacks a small capability that can be added | Add plugin or pipeline library |
| Wrap | API/UX is awkward but backend is valuable | Build adapter with clean contract |
| Consolidate | Multiple tools duplicate a capability | Standardize on one supported CI service |
| Replace | Gaps/risks/TCO cannot be resolved reasonably | Replace legacy provisioning engine |
| Retire | Tool lacks owners or demand | Shut down duplicate portal post-migration |

### 5.1. Keep Is an Active Decision

Keeping a tool requires an owner, support, security patching, API lifecycle, and roadmap. "Not replacing" does not mean abandoning maintenance.

### 5.2. Integrate Before Replacing

If a tool has a stable API and meets requirements, integration usually validates value faster. After piloting, you may learn that only an adapter or UX adjustment is needed.

### 5.3. Extending Can Create Coupling

Plugins or custom scripts bridge gaps quickly, yet they require versioning, compatibility, ownership, and support. Never build unmaintained extensions.

### 5.4. Replacement Requires an Exit Plan

Plan data migration, resource ownership, contract compatibility, parallel runs, rollback, and decommissioning. Replacing a tool is never just swapping a portal URL.

### 5.5. Retire Only Once Dependencies Are Proven Gone

Check scheduled jobs, API clients, service accounts, webhook subscriptions, reports, and historical records before shutting down. A lightly used tool can still be a critical dependency for one workflow.

## 6. Integration-First Architecture for an IDP

The IDP should supply a control plane orchestrating the journey while existing tools execute capabilities behind explicit contracts.

~~~mermaid
flowchart TD
    Dev["Developer / Team"] --> Portal["IDP Portal / CLI"]
    Portal --> API["Self-service API"]
    API --> Auth["Identity and policy"]
    Auth --> Catalog["Service catalog / ownership"]
    API --> Workflow["Workflow orchestration"]
    Workflow --> SCM["Git provider"]
    Workflow --> CI["CI platform"]
    Workflow --> Provision["IaC / Cloud / Kubernetes"]
    Workflow --> Secrets["Secrets manager"]
    Workflow --> CD["GitOps / CD"]
    CI --> Registry["Artifact registry / signing"]
    CD --> Runtime["Runtime platform"]
    Runtime --> Observe["Observability platform"]
    SCM --> Status["Journey status and audit"]
    CI --> Status
    Provision --> Status
    CD --> Status
    Observe --> Status
~~~

### 6.1. Portal as Entry Point

The portal helps developers discover capabilities, submit required inputs, and monitor journeys. It should not store credentials or replace every specialized system.

### 6.2. API as the Self-Service Boundary

The backend verifies identity, tenant, ownership, quotas, and policies. UI/CLI are merely clients. Never rely on hidden fields or frontend validation to enforce security.

### 6.3. Workflow Orchestration Coordinates, Not Owns All State

The workflow engine stores operation state and correlation, yet source control still owns repository state; CI owns run state; providers own observed resource state; catalog owns service metadata. The IDP aggregates status with provenance.

### 6.4. Adapters Isolate Vendor-Specific Behavior

Each adapter maps an IDP capability contract to a specific API. It handles auth, pagination, rate limits, retries, error mapping, and vendor-specific fields. Workflows should not contain sprawling vendor-specific conditionals.

### 6.5. Async Operations as Default for Long Provisioning

Resource creation can take minutes. The API accepts requests, returns an operation ID, and workers execute and publish status/events. Clients poll or subscribe. Never hold HTTP requests open for the entire lifecycle.

## 7. Choosing the Right Integration Pattern

No single pattern fits all tools. Choose based on tool capabilities, latency, consistency, and ownership.

| Pattern | When suitable | Risks to manage |
| --- | --- | --- |
| Synchronous API | Fast lookup/validation | Timeouts and dependency availability |
| Asynchronous command | Long provisioning/deployment | Operation lifecycle and duplicates |
| Webhook | Receiving state changes | Signatures, replay, delivery ordering |
| Event stream | Multiple consumers and audit events | Schema evolution, ordering |
| Polling | Tool lacks webhooks | Rate limits and stale status |
| GitOps/declarative | Desired state managed via Git | Reconciliation and drift |
| Adapter/plugin | Standardizing vendor-specific APIs | Plugin lifecycle and compatibility |
| File import/export | Tool lacks APIs | Data freshness and manual sync |
| Human approval | Decisions needing authority | Queues/SLAs and audit |

### 7.1. Synchronous Request

Use for quick operations with bounded timeouts—for example, validating a repository name or reading quotas. Never block synchronously on lengthy provisioning in a single request.

### 7.2. Asynchronous Command

Each command carries an operation ID, idempotency key, requester, tenant, desired target, deadline, and state. Workers enforce retry policies and compensation for partial failures.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant IDP as IDP API
    participant Queue as Workflow queue
    participant Adapter as Tool adapter
    participant Tool as Existing tool
    Dev->>IDP: Submit command + idempotency key
    IDP->>IDP: Authenticate, authorize, persist operation
    IDP-->>Dev: 202 Accepted + operation ID
    IDP->>Queue: Enqueue command
    Queue->>Adapter: Execute scoped action
    Adapter->>Tool: Call provider API
    Tool-->>Adapter: Result / external ID
    Adapter-->>IDP: Operation event
    IDP-->>Dev: Updated status and deep link
~~~

### 7.3. Webhooks

Verify signatures, timestamps, replay protection, and source identity. Handle duplicate and out-of-order events. Webhooks are signals; for critical state, perform a read-after-event from the source.

### 7.4. Event-Driven Integration

Use events when multiple consumers care about repository created, build completed, deployment healthy, or resource retired. Events require schema versions, event IDs, sources, subjects, `occurredAt`, and correlation IDs.

### 7.5. Polling

When tools lack event support, poll with cursors, backoff, jitter, and per-tenant rate limits. Do not let polling exhaust API quotas needed directly by developers.

### 7.6. GitOps

For declarative configs, the IDP can open commits/PRs or update desired-state repositories. GitOps controllers still reconcile. Distinguish PR merged, sync requested, sync complete, and runtime healthy.

## 8. API Contracts and Adapter Design

A good adapter hides vendor specifics without obscuring critical semantics.

### 8.1. Capability Contract

Example repository contract:
- `createRepository`
- `getRepository`
- `configureBranchProtection`
- `createWebhook`
- `archiveRepository`
- `transferRepositoryOwnership`

Contracts must specify requests/responses, error codes, idempotency, pagination, rate limits, and permission scopes.

### 8.2. Canonical Model

The IDP can standardize fields:
- `logicalResourceId`
- `providerExternalId`
- `tenantId`
- `serviceId`
- `ownerTeamId`
- `environment`
- `lifecycleState`
- `sourceSystem`
- `sourceVersion`
- `observedAt`

Keep provider-specific attributes in an extension namespace or reference. Never strip semantics needed for security or compliance.

### 8.3. Error Mapping

Map vendor errors to stable platform errors:
- `INVALID_INPUT`
- `NOT_AUTHORIZED`
- `NOT_FOUND`
- `CONFLICT`
- `RATE_LIMITED`
- `DEPENDENCY_UNAVAILABLE`
- `TIMEOUT`
- `PARTIAL_SUCCESS`
- `UNSUPPORTED_CAPABILITY`

Preserve original provider codes in protected diagnostic context; do not expose raw stack traces to developers.

### 8.4. Idempotency

Idempotency keys must be scoped by tenant, principal, action, and target. Reusing a key with a different payload must conflict. Adapters must handle cases where the provider created the resource yet the response timed out.

### 8.5. Pagination and Rate Limits

Adapters must:
- Respect provider pagination.
- Honor retry-after/backoff.
- Bound concurrency.
- Separate quotas per tenant or account.
- Include circuit breakers.
- Cache lookups with appropriate TTLs.
- Track rate-limit headroom.

### 8.6. Adapter Conformance Tests

Every implementation should run against the same contract test suite to guarantee compatible behavior across different backend vendors.

## 9. Source of Truth and Avoiding Dual-Writes

Integrating multiple tools makes it easy for several places to edit the same field. When owners, branch protections, or deployment states diverge between portal and tool, systems drift.

### 9.1. Assigning Authority

| Data | Suggested source of truth | What the IDP does |
| --- | --- | --- |
| Human identity/group membership | Identity provider/directory | Resolve claims and authorize |
| Service owner/lifecycle | Service catalog/registry | Display and orchestrate update workflows |
| Repository/branch state | Git provider | Link, create, observe |
| Build/test status | CI platform | Trigger, track, summarize |
| Artifact digest/signature | Registry/signing system | Bind to deployments |
| Desired deployment | GitOps/config repository | Request changes and observe sync |
| Runtime observed state | Kubernetes/cloud provider | Read/reconcile |
| Secret values/versions | Secrets manager | Issue references/access grants |
| Vulnerability findings | Scanner/security platform | Aggregate findings and gate |
| Incident/on-call | Incident management system | Route and link context |
| Cost actuals | Billing/FinOps source | Attribute/show back |

### 9.2. IDP Holds Projections, Not Copies of Every Authority

You can cache projections for fast search/dashboards, provided they store source reference, `observedAt`, and sync status. Stale projections must never replace live authority for permission decisions.

### 9.3. Single Writer per Field

An authoritative field should have one primary writer. For example, Git provider policy automation owns branch protection; the IDP only requests updates via workflow. Do not let portal and CI both write without precedence.

### 9.4. Desired vs. Observed State

Store desired state, provider-applied state, and observed state separately when semantics differ. Reconciliation detects drift without overwriting fields from non-authoritative sources.

### 9.5. Conflict Resolution

When two sources conflict:
1. Identify field authority.
2. Check source versions and timestamps.
3. Inspect related operations/audits.
4. Flag the conflict.
5. Restrict risky actions if ownership/policy is unclear.
6. Fix the authoritative source.
7. Reconcile projections and providers.
8. Log audit trail.

Never use last-write-wins as a blanket rule for owners, cost centers, classification, or permissions.

## 10. Identity, Authorization, and Trust Between Tools

Integrations often rely on service accounts or OAuth clients. Overly broad scopes turn the IDP into a lateral-movement path across the entire toolchain.

### 10.1. Human Identity and Delegated Access

Use OAuth/OIDC delegation to act on behalf of users or platform workload identities. Select the model by audit and capability:
- User-delegated actions when the tool must record the human actor.
- Narrowly scoped platform service identities for automation.
- Separate approval identities for privileged actions.

Never share one global token across all workflows.

### 10.2. Workload Identities

Each adapter/worker holds its own identity per capability and environment. Credentials require audience, scopes, expiry, rotation, and revocation. A CI build identity should not automatically hold production deployment rights.

### 10.3. Authorization at the Destination

Checking permissions in the portal is insufficient. Destination tools or adapters must verify target scope and operation. Never trust client-supplied tenant IDs or repository paths.

### 10.4. Secret Storage

Store integration credentials in secrets managers—never in workflow YAML, repositories, or logs. Maintain inventory owners, expiry, rotation, break-glass procedures, and access audits.

### 10.5. Least Privilege and Blast Radius

A Git integration may only need to create repositories in one organization/project. A Kubernetes adapter should stick to namespace-scoped actions where possible. Cloud provisioning identities must be restricted by account, region, and resource types.

### 10.6. Credential Lifecycle

- Provision through approved processes.
- Rotate per policy.
- Detect expiry/revocation.
- Disable integrations when owners/tool accounts deactivate.
- Reconcile permissions after ownership transfers.
- Remove webhooks/app grants on decommission.

## 11. Data Mapping, Metadata, and Schema Evolution

Tools use different taxonomies: project/group, repository/team, namespace/cluster, environment/stage. The IDP needs explicit, versioned mappings.

### 11.1. Mapping Contract

Examples:
- IDP tenant → Git organization/project namespace.
- IDP service ID → catalog entity/repository metadata.
- Owner team ID → provider team/group.
- Environment → deployment target/cluster.
- Resource class → IaC module/profile.
- Data classification → storage/network policy profile.

Do not infer owners from repository names or environments from branch names without a governed contract.

### 11.2. Canonical IDs and External IDs

Keep logical IDs stable while storing external IDs from each tool. Renaming a repository must not break service identity. If a provider resource is recreated, the external ID changes while logical bindings and history update properly.

### 11.3. Schema Versioning

- Version canonical models and adapter contracts.
- Add fields as optional before making them required.
- Use timeboxed dual-read/dual-write during migrations.
- Backfill and validate.
- Deprecate old fields once consumers migrate.
- Never alter field semantics without bumping version.

### 11.4. Unknown Fields

Do not blindly pass all metadata through to providers. Reserved fields require authority; custom labels require namespacing, schemas, size limits, and privacy rules. Reject or quarantine unknown fields.

### 11.5. Data Minimization

Store only metadata needed for journeys, audits, and operations. Do not copy secrets, raw source code, customer payloads, or sensitive security findings into portal summaries unnecessarily.

## 12. Reliability and Failure Handling for Integrations

Because an IDP spans many systems, a single tool failure must never turn into a false success or stall the entire platform.

### 12.1. Dependency Classification

| Dependency | Behavior when unavailable |
| --- | --- |
| Identity provider | Block actions needing identity verification; allow safe degraded read-only |
| Service catalog | Do not create/update ownership without verified authority |
| Git provider | Queue operations or report unavailable; prevent duplicates |
| CI platform | Keep operation pending; never report deployment success |
| Registry | Never deploy unverified artifacts |
| Secrets manager | Never fall back to plaintext or static secrets |
| Cloud/Kubernetes | Async retries with budgets, idempotency, and cleanup |
| Observability | Resource may provision, but do not mark fully ready if telemetry is required |
| Ticket/approval system | Pause privileged workflows; show approver/queue |
| Billing source | Show cost as stale/unknown; do not guess |

### 12.2. Timeouts and Retries

Every adapter needs connect/read timeouts, bounded retries, exponential backoff, jitter, and retryable error classification. Never retry non-idempotent creates without reconciling outcomes first.

### 12.3. Circuit Breakers and Bulkheads

If the CI platform goes down, queue only CI-dependent journeys; do not let that worker pool starve provisioning or catalog capacity. Isolate queues/concurrency by dependency and tenant.

### 12.4. Partial Success and Compensation

If repo creation succeeds while catalog registration fails, record a partial state. Retry the catalog step or clean up the repo if policy dictates. Compensation does not always mean deletion; decide per lifecycle.

### 12.5. Reconciliation

Periodic reconciliation compares desired state, provider state, and IDP projections. It catches lost webhooks, stale status, orphan resources, and ownership mismatches. Never auto-resolve critical conflicts via last-write-wins.

### 12.6. Degraded Mode

Specify which actions remain allowed when a tool is unavailable. Read-only discovery can use cached projections; resource creation or production deploys require live authority. Display freshness and next actions.

## 13. Security and Supply-Chain Integration

The IDP should leverage existing security tooling while feeding results into policy gates with unambiguous semantics.

### 13.1. Source Scanning

Connect SAST, secret scanning, dependency scanning, and license checks to repositories/CI. Bind results to commit SHA, branch, and pipeline run. Stale scans do not prove a new revision is safe.

### 13.2. Artifact Provenance

Bind image/package digests to build identity, source revision, pipeline run, and signing attestations. Deployments should reference only artifacts passing required checks.

### 13.3. Policy Evaluation

The IDP can aggregate policy outcomes while tracking source and policy version. Distinguish:
- Scanner findings.
- Policy decisions.
- Approved exceptions.
- Runtime observations.
- Remediation status.

### 13.4. Do Not Duplicate Scanners

If an existing scanner meets coverage, evidence, and API needs, integrate it. Replace scanners only for clear gaps such as missing support, accuracy, coverage, or unacceptable cost/risk.

### 13.5. Security Event Routing

Findings must map to service owners and incident processes. Do not dump all findings into one shared queue lacking severity, owner, and SLA.

## 14. Observability and Journey Status Across the Toolchain

Developers need one unified view even though steps run across separate systems.

### 14.1. Correlation Model

Use:
- `journeyId`: entire developer journey.
- `operationId`: single provisioning/orchestration request.
- `resourceLogicalId`: resource within IDP.
- `providerExternalId`: ID inside target tool.
- `traceId`: distributed trace.
- `sourceEventId`: event from specialized system.

Propagate correlation context across APIs, queues, webhooks, and logs.

### 14.2. Status Aggregation

A journey can reflect states such as:
- Repository created.
- CI configured.
- Resource provisioning pending.
- Deployment syncing.
- Runtime healthy.
- Observability bootstrap pending.

Aggregated state needs strict semantics. "Succeeded" applies only when the definition of done is met, not when the first step finishes.

### 14.3. Dashboards and Deep Links

The portal can present summaries, timelines, and next actions with deep links to Git, CI, CD, registries, logs, and incidents. There is no need to replicate every specialist feature of every tool.

### 14.4. Data Freshness

Every projection needs `lastSyncedAt`/`observedAt` and source. If webhooks drop or polling lags, mark status stale. Never let outdated status create the illusion that everything is healthy.

### 14.5. Operational Telemetry

Monitor adapter latency/errors, provider rate limits, queue age, webhook delivery, reconciliation drift, credential expiry, and integration health by tenant/dependency.

## 15. Developer Experience: One Seamless Journey Across Many Tools

Integration succeeds when developers do not have to learn the internal anatomy of every system to finish their work.

### 15.1. One Entry Point, Many Specialist Systems

The portal/CLI can:
- Discover supported capabilities.
- Collect minimal inputs.
- Resolve ownership/defaults.
- Invoke workflows.
- Display progress and outcomes.
- Link to specialist tools when deep actions are needed.

### 15.2. Do Not Obscure Control

Developers still need to know:
- Where the repository lives.
- Which pipeline is running.
- Which resources were created.
- Which environment/region applies.
- Who the owner is.
- Cost/lifecycle expectations.
- Which approvals remain pending.

Good abstraction simplifies workflows without making resources invisible.

### 15.3. Unified Error Messages

Standardize error codes and actionable guidance while keeping diagnostic links to underlying tools. For example, "CI permission denied" should identify the pipeline identity and remediation step instead of returning "Internal error."

### 15.4. Avoid Portal Hopping

If developers must leave the portal to open five tools and re-enter the same parameters, integration has not reduced enough friction. Deep links help, yet common steps should be orchestrated or preconfigured.

### 15.5. Progressive Disclosure

New users see only essential inputs; experts can inspect advanced settings and specialist tools. Do not expose every provider knob in the default journey.

## 16. Governance and Ownership of Integrations

Every integration is an engineering product requiring an owner, lifecycle, support, and contract.

### 16.1. Integration Owner

Accountable for:
- Adapter implementation.
- Credential lifecycle.
- API compatibility.
- Error mapping.
- Rate limits/retries.
- Security reviews.
- Observability.
- Documentation.
- Deprecation/migration.

### 16.2. Tool Owner

The tool owner owns availability, permissions, API lifecycle, support, and change notifications. The integration owner needs clear contact/escalation paths.

### 16.3. Illustrative RACI

| Activity | Platform integration owner | Tool owner | Security | Product/journey owner |
| --- | --- | --- | --- | --- |
| Contract design | Responsible | Consulted | Consulted | Accountable |
| Credential approval | Responsible | Consulted | Accountable | Informed |
| Adapter release | Accountable | Consulted | Consulted | Informed |
| Tool outage | Consulted | Accountable | Informed | Informed |
| Journey outcome | Responsible | Consulted | Consulted | Accountable |
| Deprecation | Responsible | Responsible | Consulted | Accountable |

Adapt the RACI to your organization; never let an integration service account approve its own permissions.

### 16.4. Contract/Change Management

Track API versions, breaking changes, rate-limit adjustments, webhook schemas, maintenance windows, and deprecation dates. Tool owners must announce changes early enough for adapter owners to test.

### 16.5. Integration Catalog

The catalog should record tool, capability, owner, endpoint, auth model, data classification, scopes, version, SLO, support, and lifecycle state. Never store secret values in the catalog.

## 17. Deciding Build, Buy, Integrate, or Replace

Evaluations should compare options producing the same outcome, not just feature matrices.

### 17.1. The Options

- **Integrate:** use existing APIs/events and wire them into the journey.
- **Build adapter:** standardize contracts, auth, errors, and lifecycle.
- **Extend:** add plugins, modules, or workflows to the current tool.
- **Buy:** adopt a commercial product or managed service for the capability.
- **Build:** develop custom capabilities when differentiating or facing unique requirements.
- **Replace:** migrate off the current tool to another option.
- **Retire:** shut down capabilities/tools with no remaining demand or already replaced.

### 17.2. Evaluation Dimensions

| Dimension | Question |
| --- | --- |
| Functional fit | Does it satisfy the job and workflow? |
| API/automation | Does it have stable interfaces, events, and lifecycles? |
| Security | Do identity, audit, secrets, and isolation meet standards? |
| Reliability | What are SLOs, DR, support, and failure modes? |
| Developer experience | Does it reduce friction and handoffs? |
| Interoperability | Does it integrate with the existing ecosystem? |
| Portability | Can data/configs be exported? |
| Vendor risk | Lock-in, roadmap, licensing, and support? |
| TCO | Licenses, infra, engineering, operations, and failure costs? |
| Migration risk | How do data, identity, resources, and workflows transition? |
| Strategic fit | Is this capability a differentiator for the organization? |

### 17.3. When Integration Makes Sense

- Tool has a supported API.
- Capability meets requirements.
- Tool owner provides support and roadmap.
- Integration can enforce security and data boundaries.
- Developer journeys can unify through orchestration.
- Adapter costs less than operating a replacement.

### 17.4. When to Build

- Capability differentiates the developer workflow.
- No product satisfies core requirements.
- Organization holds long-term ownership and operational capability.
- Stable contracts and bounded scope are feasible.
- Superior TCO and risk are demonstrated.

Never build simply because an existing tool's API is poorly understood or lacks an integration owner.

### 17.5. When to Replace

- Tool is unsupported or carries unmitigable security risk.
- APIs/automation cannot support critical journeys.
- Reliability/support fails targets with no viable remediation.
- Data portability or governance cannot be met.
- Costs/licenses/operational burden exceed value.
- A new capability has a clear migration path and outcome.

### 17.6. When Not to Replace Yet

- Merely because the UI looks dated.
- Merely because one team prefers another vendor.
- Merely for technology standardization.
- Current tool performance is unmeasured.
- Integrations and downstream consumers are unknown.
- Replacement lacks an owner or support model.
- Data export/rollback plans are missing.

## 18. Calculating Total Cost of Integration vs. Replacement

Costs extend far beyond licenses or initial engineering effort. Integration incurs ongoing maintenance; replacement incurs switching costs and disruption risk.

### 18.1. TCO Model

\[
TCO = License + Infrastructure + Integration + Operations + Security + Support + Migration + ExpectedFailureCost
\]

### 18.2. Integration Costs

- Adapter development and maintenance.
- Credential provisioning/rotation.
- API version upgrades.
- Rate-limit handling.
- Monitoring and on-call.
- Data mapping/reconciliation.
- Contract testing.
- Vendor support dependencies.
- Tool-specific exception handling.

### 18.3. Replacement Costs

- New product/licenses/infrastructure.
- Rebuilding workflows and integrations.
- Data migration and validation.
- User training/change management.
- Parallel runs.
- Downtime or delivery disruption.
- Resource/identity transfers.
- Decommissioning and retention.
- Exit risk if the replacement also fails.

### 18.4. Expected Failure Cost

Estimate probability and impact of outages, security incidents, data loss, lock-in, or operational toil. Document assumptions and confidence. Avoid presenting a spurious exact expected-loss number when data is thin.

### 18.5. Opportunity Cost

If the platform team spends two quarters replacing a CI engine, it cannot spend that capacity on self-service provisioning or reliability. Weigh the other outcomes delayed.

### 18.6. Decision Record

Record the chosen option, rejected alternatives, assumptions, owner, budget, risk acceptance, review date, and triggers to revisit. Good decisions evolve when new evidence arrives.

## 19. Designing Migrations from Legacy Tools to Integration or Replacement

Migrations must cover workflows, data, identity, integrations, and ownership. Swapping an endpoint in the portal is only one step.

### 19.1. Dependency Inventory

Locate:
- API clients and service accounts.
- Webhooks and event subscriptions.
- Scheduled jobs.
- CI scripts and repository templates.
- Dashboards/reports.
- Secrets and certificates.
- Resource IDs and data references.
- Downstream consumers.
- Manual runbooks and support processes.

### 19.2. Migration Unit

Migrate by:
- Team/cohort.
- Repository/project.
- Environment.
- Resource class.
- Workflow type.
- Region/cell.
- Capability.

Choose a unit small enough to roll back and large enough to validate end-to-end behavior.

### 19.3. Target Readiness

Before migrating:
- APIs/contracts stabilized.
- Identities/scopes provisioned.
- Data mapping and sources of truth clear.
- Monitoring/alerts/runbooks ready.
- Backup/restore or export/import tested.
- Compatibility tests passing.
- Support owner assigned.
- Rollback criteria clear.

### 19.4. Shadow Mode

Run the new adapter in read-only or compare mode:
- Read resources from both source and target.
- Compare metadata and status.
- Compare policy/evaluation results.
- Inspect latency/error rates.
- Perform zero duplicate writes.
- Log mismatches and assign owners to resolve.

Shadow mode must never let two systems mutate the same resource.

### 19.5. Controlled Dual-Run

If running two systems in parallel is required:
- Only one system writes each field/resource.
- Designate the system of record per phase.
- Implement event replication/checkpoints.
- Enforce conflict detection.
- Define cutover timestamps and ownership epochs.
- Never perform non-idempotent dual-writes.

### 19.6. Cutover

1. Freeze or coordinate writes for the migration unit.
2. Drain/pause in-flight operations.
3. Export/snapshot state to transfer.
4. Import and verify counts/checksums/references.
5. Switch routing/credential authority.
6. Reconcile target with source/provider.
7. Run smoke and end-to-end tests.
8. Monitor SLOs, errors, queues, and support.
9. Revoke old write credentials once target stabilizes.
10. Record audit and notify the cohort.

~~~mermaid
flowchart TD
    Inventory["Inventory consumers and state"] --> Ready["Validate target, identity and contracts"]
    Ready --> Shadow["Shadow read and compare"]
    Shadow --> Match{"Parity and gates pass?"}
    Match -->|No| Fix["Fix mapping or stop migration"]
    Fix --> Shadow
    Match -->|Yes| Freeze["Freeze/drain source writes"]
    Freeze --> Transfer["Transfer state and ownership epoch"]
    Transfer --> Switch["Switch routing and writer authority"]
    Switch --> Verify["Verify outcomes, SLO and audit"]
    Verify --> Stable{"Stable within window?"}
    Stable -->|Yes| Revoke["Revoke old credentials and retire source"]
    Stable -->|No| Recover["Rollback or forward-fix by data boundary"]
~~~

### 19.7. Rollback and Forward-Fix

Rollback requires understanding data divergence, executed operations, and changed resources. Once the target receives new writes, reverting to source can lose data. Define the point-of-no-return; past it, forward-fix and reconcile rather than blindly rolling back.

## 20. Safely Decommissioning Legacy Tools

Old tools should not be turned off the moment one cohort migrates successfully.

### 20.1. Decommission Gates

- No active users/workflows remain in scope.
- No needed API clients or service accounts remain.
- Webhooks/subscriptions migrated.
- Data and audit retention satisfied.
- Exports/backups accessible.
- Resource ownership and support transferred.
- License/contract termination dates clear.
- Downstream consumers confirm no remaining dependencies.
- Security review confirms credential revocation.
- Rollback window has closed.

### 20.2. Archive and Delete

Archive repositories, configurations, logs, or audits per retention policy. Do not delete data merely to cut costs if legal holds or operational needs remain.

### 20.3. Revoking Credentials

After cutover and validation:
- Revoke old tokens, OAuth apps, and service accounts.
- Delete webhook secrets.
- Rotate potentially shared credentials.
- Verify no scheduled jobs use legacy identities.
- Watch auth failures to catch overlooked dependencies.

### 20.4. Communicating Retirement

Announce:
- Date new requests stop.
- Read-only date.
- Decommission date.
- Migration guide.
- Support contact.
- Exception process.
- Where historical records live.

## 21. Rolling Out Integrations in Waves

Do not integrate the entire toolchain at once. Each wave should deliver a complete outcome for a journey or cohort.

### 21.1. Suggested Waves

1. Inventory and contract discovery.
2. Read-only catalog/status integration.
3. One self-service workflow against one toolchain profile.
4. Pilot with design partners.
5. Expand cohorts and add capabilities.
6. Standardize integration catalog and operations.
7. Replace/retire tools only when evidence and migration readiness exist.

### 21.2. Readiness Gates

Before each wave:
- Tool owner and integration owner confirm.
- Auth scopes and secrets reviewed.
- Contract tests pass.
- Rate limits/capacity verified.
- Failure modes and degraded behavior tested.
- Observability and support ready.
- Developer docs and fallbacks prepared.

### 21.3. Release Rings

Roll adapters through sandbox, internal, pilot, and general availability rings. API breaking changes require canaries, version pinning, and rollbacks.

### 21.4. Do Not Scale Unstable Integrations

If an adapter creates duplicate resources or wrong statuses in the pilot, fix root causes before adding tenants. Expanding cohorts only enlarges the blast radius.

## 22. Metrics for Evaluating Integration-First Effectiveness

Measure developer outcomes, integration quality, and operational cost together.

### 22.1. Developer Outcomes

- Time-to-first-usable-service.
- Number of handoffs.
- Manual steps/interventions.
- Journey completion and repeat usage.
- Portal hopping/copy-paste.
- Developer satisfaction.
- Time spent waiting on approvals/provisioning.

### 22.2. Integration Quality

- Adapter success/error rate.
- p50/p95 API latency.
- Webhook delivery lag.
- Event processing lag.
- Polling/API quota consumption.
- Reconciliation mismatch rate.
- Credential expiry incidents.
- Contract compatibility failures.
- Partial operation and duplicate resource rates.

### 22.3. Operational Metrics

- On-call pages attributable to integrations.
- Mean time to detect/recover dependency outages.
- Queue age and retry volume.
- Manual reconciliation effort.
- Tool availability/SLO.
- Upgrade/deprecation lead time.
- Support tickets per journey.

### 22.4. Economics and Portfolio Health

- Cost per successful journey.
- Adapter maintenance hours.
- License utilization.
- Duplicate capability count.
- Integration coverage.
- Number of unsupported/manual workflows.
- Migration progress and rollback rate.
- Retired credentials/dependencies.

### 22.5. Illustrative SLOs

- 99% of integration operations carry correlation IDs and audit trails.
- 99% of provisioning commands create no duplicate resources on retry.
- Webhook lag p95 stays within targets agreed with tool owners.
- 100% of integration credentials have owners, scopes, and rotation paths.
- 100% of production adapters have contract tests and runbooks.
- Critical reconciliation drift detected within the freshness window.
- Journey completion improves without degrading security/operational guardrails.

Specific figures must reflect provider/tool SLOs and pilot baselines. Never set targets tighter than what dependency APIs or event delivery can sustain.

## 23. Case Study: Integrating an Existing Toolchain for Service Creation

### 23.1. Context

Northstar Retail runs:
- GitLab Enterprise for source repositories.
- Jenkins for CI pipelines.
- Harbor for container images.
- Argo CD for Kubernetes deployments.
- Vault for secrets management.
- Prometheus/Grafana for metrics and dashboards.
- An internal service catalog for ownership.

Developers file multiple tickets and copy configs from old services to create a new HTTP service. The platform team proposes building an IDP.

### 23.2. Discovery and Capability Mapping

The team discovers:
- GitLab API supports repo creation and branch protection configuration.
- Jenkins has shared pipeline libraries, though trigger/status APIs vary.
- Harbor exposes APIs and image digest metadata.
- Argo CD exposes application sync/health status.
- Vault supports Kubernetes auth and scoped policies.
- The service catalog has an API yet lacks some lifecycle events.
- Prometheus/Grafana expose provisioning APIs for dashboards.

### 23.3. Integration Strategy

- Portal/API serves as entry point and resolves tenant/owner.
- GitLab adapter creates repositories from approved templates.
- Jenkins adapter triggers pipelines and tracks runs.
- Harbor adapter binds image digests.
- Argo CD adapter requests syncs and reads health.
- Vault integration creates workload policies/secret references.
- Catalog adapter registers services and metadata.
- Observability integration bootstraps dashboards/alerts.

Jenkins, Harbor, Argo CD, and Vault are not replaced in the MVP.

### 23.4. Risks to Manage

- Jenkins status API lacks reliable events: use bounded polling.
- GitLab repo creation timeouts: reconcile via idempotency key/name binding.
- Argo CD sync success does not guarantee runtime health: inspect health state.
- Mis-scoped Vault policies: run security tests using workload identities.
- Dropped catalog webhooks: periodic reconciliation.
- Shared CI queue starved by preview workloads: per-team concurrency limits.

### 23.5. Pilot Scope

One HTTP service profile, three backend teams, staging environment, one GitLab group, one Jenkins folder, and one Argo CD project. Completion means healthy service, accurate owner, provenanced image digest, and discoverable endpoint/logs/metrics.

### 23.6. Illustrative Results

Post-pilot:
- Repository and catalog registration automated.
- Manual tickets dropped.
- Developers tracked journeys in the portal.
- Pipeline and deployment statuses linked via operation/correlation IDs.
- Two primary bugs surfaced: Jenkins rate limits and Vault policy mapping.
- No need to replace CI/CD tools within pilot scope.

Numbers above are illustrative examples. Real conclusions must rely on cohort telemetry, ticket data, and feedback.

### 23.7. Decision

Continue integrating Jenkins with bounded polling and better adapter rate-limit handling; standardize Vault policy mapping; open another cohort once contract/security tests pass. Re-evaluate the CI platform in a separate decision record if requirements or TCO shift.

### 23.8. Lessons

- Leveraging existing specialized capabilities lowers migration risk.
- IDPs create value in orchestration, policy, and developer journeys.
- Status must reflect real state from each tool.
- Adapters need owners, contract tests, and rate limits.
- Avoid broad replacement when integration already meets the outcome.

## 24. Exercise: Building an Integration-First Strategy for an IDP

**Context:** An organization uses GitHub Enterprise, GitHub Actions, Terraform Cloud, Kubernetes, Vault, Datadog, Jira Service Management, and an internal CMDB. Developers jump across multiple portals and tickets. The new IDP currently has only a beta service catalog and a self-service API.

### 24.1. Tasks

1. Inventory tools, capabilities, owners, and workflows.
2. Define sources of truth for identity, services, repos, builds, artifacts, deployments, secrets, and runtime.
3. Map current journeys and pain points.
4. Build a capability matrix and gap analysis.
5. Choose keep/integrate/extend/wrap/replace/retire per capability.
6. Design integration architecture and adapters.
7. Specify API/event/webhook/polling patterns.
8. Design identity, authorization, and secret lifecycles.
9. Build a canonical metadata model and external ID mappings.
10. Define idempotency, retries, partial failures, and reconciliation.
11. Design a pilot journey from service creation to healthy staging deployment.
12. Set SLOs/metrics and a support model.
13. Compare integration TCO against replacement.
14. Draft a migration/decommission plan for one tool if warranted.
15. Write contract, security, and resilience tests.

### 24.2. Solution Guidance

- Do not default to replacing every tool just to have one portal.
- Keep existing systems of record if authority and APIs suffice.
- Build adapters around capability contracts and keep vendor logic at the boundaries.
- Use async operations for provisioning/deploys.
- Protect sources of truth and avoid dual-writes.
- Replace only where gaps/risks/TCO are proven.
- Pilot one complete journey before expanding toolchain coverage.
- Measure developer outcomes alongside integration/operational costs.

## 25. Game Day: An Integrated Tool Suffers a Mid-Journey Outage

### 25.1. Hypothesis

"When a dependency like CI or source control becomes temporarily unavailable, the IDP reports accurate status, creates zero duplicate resources, preserves operation state, and resumes the journey once the dependency recovers."

### 25.2. Preparation

- Staging tenant and test service.
- Journey integrating Git provider, CI, registry, and deployment tool.
- Adapter metrics, operation store, event logs, and correlation IDs.
- Rate-limit/error simulation or test endpoint.
- Runbook for retry/reconcile/compensation.
- Stop condition for any cross-tenant or production impact.

### 25.3. Steps

1. Start a service creation journey.
2. Allow repository creation to succeed.
3. Cause the CI API to time out or return rate limits.
4. Verify the operation stays pending/retryable without claiming journey completion.
5. Resubmit the request with the same idempotency key.
6. Verify no duplicate repository or pipeline is created.
7. Restore CI and process retries within budget.
8. Monitor artifact digest and deployment state.
9. Drop a webhook status event.
10. Run polling/reconciliation and restore the projection.
11. Verify runtime health before marking complete.
12. Reconcile audit logs, identity scopes, and provider state.
13. Collect adapter latency/error/queue metrics.
14. Log action items and retest.

### 25.4. Passing Criteria

| What to prove | Evidence |
| --- | --- |
| Dependency isolation | CI outage does not starve catalog/provisioning workers |
| State accuracy | Journey never reports false success |
| Idempotency | Retries produce no duplicates |
| Recovery | Dependency recovers and workflow resumes |
| Reconciliation | Dropped webhooks recovered via polling/scans |
| Identity | Adapters use only granted scopes |
| Audit | Operations and source events correlate |
| Developer experience | Errors show clear next actions |
| Runtime verification | Completion relies on healthy observed state |
| Operations | Runbooks, alerts, and owners handle it |

## 26. Anti-Patterns in Toolchain Integration

### 26.1. Rebuilding Every Function Inside the Portal

Creates another duplicate toolset and raises maintenance costs. **Focus on orchestration and developer journeys**.

### 26.2. Calling Tool APIs Directly from the Frontend

Exposes credentials and weakens authorization checks. **Route through scoped backend adapters**.

### 26.3. One Admin Service Account for Every Tool

Wide blast radius and poor auditability. **Isolate identities per adapter/capability/environment**.

### 26.4. Dual-Writes Without a Source of Truth

Causes metadata drift and race conditions. **Enforce single writer per field and explicit authority**.

### 26.5. Syncing Everything into One Database

Creates stale copies and data governance burdens. **Store minimal projections with provenance**.

### 26.6. Treating Webhooks as Infinitely Reliable

Events can duplicate, arrive late, or drop. **Verify signatures and run periodic reconciliation**.

### 26.7. Polling Without a Rate Budget

Can exhaust provider quotas. **Use backoff, jitter, pagination, and per-tenant limits**.

### 26.8. Retrying Creates Without Idempotency

Generates duplicate repositories/resources. **Use idempotency keys and reconcile ambiguous outcomes**.

### 26.9. Aggregated Status Hiding Per-Tool State

Developers cannot see which step failed. **Provide timelines and source-aware status**.

### 26.10. Replacing Tools Just Because of Old UIs

Migration costs can exceed value. **Evaluate capability, APIs, risk, and TCO**.

### 26.11. No Integration Owner

Credentials expire and APIs shift with nobody handling them. **Assign owners, on-call, and lifecycles**.

### 26.12. Decommissioning Immediately After Pilot

Hidden consumers break. **Inventory, run parallel validation, and enforce decommission gates**.

### 26.13. Plugins Without Contracts or Versioning

Compatibility becomes unpredictable. **Enforce contract tests and release policies**.

### 26.14. Integrating Scanners Without Artifact Binding

Scan evidence may not belong to the deployed image. **Bind commit, digest, signer, and deployment revision**.

### 26.15. Portal Completely Hiding Specialist Tools

Developers lose visibility and control during debugging. **Combine unified summaries with deep links and provenance**.

## 27. Pre-Production Integration Checklist

1. Are capability and user outcome clear?
2. Have existing tools and owners been inventoried?
3. Is the source of truth defined for every field?
4. Do API/event contracts have support and versions?
5. Does the adapter have an owner and lifecycle?
6. Are human/workload identities narrowly scoped?
7. Are credentials stored/rotated/revoked securely?
8. Is tenant binding verified in backend/destination?
9. Do canonical models and external IDs map cleanly?
10. Are schema evolution and unknown-field rules set?
11. Are idempotency and duplicate handling implemented?
12. Are timeouts/retries/backoff/rate limits configured?
13. Are webhook signatures/replay/ordering handled?
14. Does polling enforce budgets and jitter?
15. Are partial success and compensation handled?
16. Are desired/observed/projection states separated?
17. Are reconciliation and drift detection active?
18. Do logs/metrics/traces carry correlation IDs?
19. Are error mappings and developer guidance ready?
20. Are secrets and sensitive data kept out of logs?
21. Is security/supply-chain evidence bound to the right artifact?
22. Do contract/integration/resilience tests pass?
23. Are degraded modes and fallbacks ready?
24. Are support/on-call/runbooks ready?
25. Are dependency SLOs and capacity verified?
26. Was the developer journey usability tested?
27. Are manual interventions measured?
28. Are costs/licenses/operations accounted for?
29. Is a migration/rollback/decommission plan ready?
30. Have tool owners and platform owners approved?

## 28. Pre-Replacement or Tool Retirement Checklist

1. Are gaps or risks in the current tool backed by evidence?
2. Were integration and extension evaluated?
3. Do alternatives meet functional/security/SLO requirements?
4. Does TCO account for engineering, operations, and failure costs?
5. Were vendor/license/support constraints reviewed?
6. Are data export and history retention covered?
7. Were API clients, service accounts, webhooks, and jobs inventoried?
8. Are resource ownership and external IDs mapped?
9. Is the migration cohort/unit clear?
10. Is source/destination writer authority clear?
11. Is shadow/parallel validation ready?
12. Are cutover and rollback/forward-fix plans ready?
13. Are in-flight operations handled?
14. Are user training and support ready?
15. Did downstream consumers confirm readiness?
16. Will old credentials be revoked?
17. Are data/archive/retention requirements covered?
18. Are decommission dates and communications set?
19. Are post-migration SLOs and adoption tracked?
20. Is there an exit/contingency plan for the replacement?

## 29. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, integrating existing tools is the practical path to delivering a unified developer journey without spawning duplicate systems. Start with a toolchain inventory and capability map, assign sources of truth and owners, then choose keep, integrate, extend, wrap, consolidate, replace, or retire based on evidence. An IDP typically creates value in orchestration, policy, metadata, lifecycle, and developer experience while specialized systems continue executing the capabilities they own well.

A reliable integration requires **clear contracts → owned adapters → least-privilege identities → single sources of truth → idempotency/retries/reconciliation → observability and audit → support/degraded modes → controlled migration/decommissioning**. The portal serves as a unified entry point, yet it should never obscure the target tool's state, authority, or specialization. When existing tools have sound APIs and operational fit, integrate first; build or replace incrementally by cohort with rollback and exit plans only when unmitigable gaps or unacceptable risk/TCO are proven.

The goal is letting developers get work done along a consistent golden path while the organization preserves its investments, ownership, and reliability across the existing ecosystem. Good integration reduces handoffs and context switching while clarifying which system owns which data, who answers when dependencies fail, and how to transition whenever a tool eventually needs replacement.
