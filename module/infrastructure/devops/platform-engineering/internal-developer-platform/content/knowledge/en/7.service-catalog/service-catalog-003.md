# Storing Owners, Repositories, Documentation, and Deployment Environments

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **software catalog** must link four groups of information: **owners**, **source repositories**, **documentation**, and **deployment environments**.
2. Design a metadata, identity, and relationship model that helps developers find the right people, right code, right guides, and relevant deployment state.
3. Distinguish **declared**, **synced**, and **runtime-observed** data; choose an appropriate authoritative source for each field.
4. Illustrate a service record using the Backstage model, while understanding the limits of fields and structures not included in the default schema.
5. Build processes to maintain, validate accuracy, enforce access control, and measure metadata quality in an **Internal Developer Platform (IDP)**.

## 1. Why Do These Four Groups of Information Belong in One Place?

Imagine a new developer assigned to fix a bug in **checkout-api**. The service name might be found in Git, yet practical questions remain unanswered:

- **Who is accountable?** Which team owns it technically, who is on call for incidents, and where do you contact them?
- **Where is the code?** Which repository is the authoritative source? Is the service in a monorepo or its own repo? Which pipeline builds the running version?
- **What should I read first?** Where are the architecture docs, API contract, developer guide, runbook, and recovery procedures?
- **Where is it running?** Which environments exist, what version is deployed, and which environment has errors or configuration drift?

Having to look up each piece in isolated systems increases the time required to understand a service. Information also easily contradicts itself: the README points to an old team, Kubernetes is running a newer image than the wiki states, and the dashboard uses a different service name.

The software catalog serves as a **unified information lookup hub**, connecting a service's logical identity to authoritative data sources. The catalog does not have to store a copy of every Git, CI/CD, or Kubernetes record. It needs to help users find the right entity and navigate to trustworthy data with clear provenance and freshness.

This is part of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module: designing the IDP as an **internal product** so developers can self-create services, provision resources, deploy along **golden paths**, comply with **guardrails**, operate the platform, and measure developer experience. When every service consistently links its owner, source code, docs, and environments, self-service journeys have the context they need to operate.

## 2. Starting with a Stable Service Identity

Before storing metadata, answer: **"What does a catalog record represent?"** A logical component does not always correspond one-to-one with a repository, a Kubernetes workload, or a deployment environment.

Examples:

- Repository **commerce-services** contains two independent applications: **checkout-api** and **pricing-worker**. You may need **two Component entities** pointing to the same repo with different code paths.
- **checkout-api** runs in **dev**, **staging**, and **production**, each with multiple replicas. Typically this remains **one logical Component** with multiple deployment records.
- After migrating a repository to a new Git organization, the identity `component:default/checkout-api` can remain intact if the component's boundary and responsibility have not changed.

An initial data model:

| Field / Field Group | Content to Represent | Illustrative Example |
|---|---|---|
| **Entity reference** | Unique, stable identifier in the catalog | `component:default/checkout-api` |
| **Display name, description** | Readable name, business purpose | "API validating shopping cart and creating orders" |
| **Owner reference** | Primary accountable group | `group:default/checkout-team` |
| **System, lifecycle, type** | Context and lifecycle stage | `commerce`, `production`, `service` |
| **Source repository** | Repo URL and, when needed, module path | `example-org/commerce-services`, `services/checkout` |
| **Documentation links** | Overview page, API spec, runbook, ADRs | URLs to managed docs |
| **Deployment references** | Links to applications, workloads, and environments | app ID `checkout-api` in `staging`, `production` |
| **Provenance / freshness** | Source, sync timestamp, verification state | Git, CI/CD, Kubernetes, timestamps |

Establish a **canonical identity** for the service and link aliases and technical names to that identity. Do not change identity merely because a release name, image tag, cluster, or repository URL changes.

~~~mermaid
flowchart LR
    C[Catalog component: checkout-api] -->|ownedBy| T[Group: checkout-team]
    C -->|sourceCode| G[Git: commerce-services / services/checkout]
    C -->|documentation| D[Docs / OpenAPI / Runbook]
    C -->|deployment| DEV[Dev deployment]
    C -->|deployment| STG[Staging deployment]
    C -->|deployment| PRD[Production deployment]
    PRD -->|observability| O[Logs / Metrics / Traces]
    PRD -->|delivery| P[CI/CD or GitOps]
~~~

The `sourceCode`, `documentation`, and `deployment` edges in the diagram express **logical links**. They are not implicitly built-in relation names in every catalog product; real implementations must use the chosen schema and plugins.

## 3. Owners: Recording Accountability That Survives Org Changes

### 3.1. Who Is the Owner?

An **owner** is the accountable point of contact for a component's lifecycle, information quality, and changes. In a multi-team organization, the owner should be a **team or group** with an identifier in the organizational system, rather than an individual's name in free-text descriptions.

Distinguish common roles:

| Role | Responsibility | Can It Overlap with Owner? |
|---|---|---|
| **Service owner** | Technical direction, maintaining the service, confirming docs and metadata | Is the primary owner |
| **On-call / incident responder** | Receiving alerts and mitigating incidents on schedule | Yes, though can rotate or be handled by an SRE team |
| **Repository maintainer** | Reviewing code, merging, and administering repo permissions | May be in the same team or another group |
| **Platform team** | Operating the IDP, templates, metadata ingestion, platform pipelines | Usually not the owner of every service |
| **Business stakeholder** | Setting priorities and assessing business impact | Usually not the technical owner |
| **Security contact** | Advising/approving specific security requirements | Does not replace operational accountability |

**The last committer, repository creator, or someone who deployed once is not automatically the owner.** Ownership information must be confirmed through organizational processes.

### 3.2. Storing Owner as a Controlled Reference

In the Backstage model, a `Component` typically represents the owner via `spec.owner` pointing to a `Group` or `User`; for example:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
~~~

When a user opens the component, the catalog must resolve `group:default/checkout-team` to the corresponding group entity. Group information can be synced from the identity provider or org directory: display name, mission description, links to support channels, and publicly visible members.

A string value in YAML should not be treated as proof that the team accepts responsibility. An ownership verification workflow may require:

1. The requester selects a group from an approved directory.
2. The system verifies that the group exists and the requester has permission to register a service under it.
3. For owner transfers or adopting legacy services, the receiving team confirms the change.
4. The catalog records the decision source and update timestamp, and monitors for nonexistent owners.

### 3.3. One Primary Owner, Multiple Supporting Relationships

Multiple teams may contribute to a component; however, there must be **one clear primary point of accountability** for support workflows. Information such as secondary owner, escalation contact, on-call schedule, or approvers can reside in extended metadata or separate integrations. Each field needs a definition: who updates it, which source is authoritative, and when to use it.

For instance, the checkout dev team handles design/implementation; the SRE team handles overnight incidents; the platform team owns the Kubernetes cluster. Do not put all three teams into an uncategorized owner string without distinguishing roles.

### 3.4. Team Transfers and Org Changes

Transferring ownership requires at minimum: a transfer proposal, acceptance by the receiving team, updated code/deployment access policies, updated on-call and runbooks, and catalog link checks. Maintain an audit log showing when the change occurred and who approved it. Changing the owner in the catalog does not automatically transfer Git or Kubernetes permissions; both flows must be coordinated.

If an owner group is deleted or renamed, detect **dangling references** and display a status requiring action. Assigning a random team increases the risk of missed incidents.

## 4. Source Repositories: From Catalog to the Exact Code to Edit

Repository information must help developers open the right code to read, edit, and inspect change history.

### 4.1. Fields to Consider

| Information | Purpose | Notes |
|---|---|---|
| SCM provider and repository URL | Open source code, PRs, and commit history | Use canonical URLs if available |
| Repository identity | Preserve links across URL changes or renames | Depends on Git provider capabilities |
| Module/subproject path | Distinguish multiple components in a monorepo | Example: `services/checkout` |
| Default branch | Identify where normal changes land | Sync from Git; avoid hardcoding |
| Build/release pipeline | Identify where artifacts are released | Link to CI/CD or GitOps |
| Artifact/image registry | Trace deployed builds | Do not use image tags as service IDs |
| CODEOWNERS / review rules | Understand code reviewers | Supporting evidence; does not replace catalog owner |

**Monorepo example:** both `checkout-api` and `pricing-worker` point to `example-org/commerce-services`, but one entity points to `services/checkout` and the other to `workers/pricing`. A shared repo link is still helpful; linking directly to the subdirectory reduces navigation time.

### 4.2. Repository Does Not Equal Deployment State

The latest commit on the main branch is not necessarily deployed to production. Conversely, a workload may run an image built from an earlier commit or a pinned tag. To trace "what version is running in production," correlate CI/CD, artifact registry, GitOps, and runtime data rather than inferring from the repository URL.

Details like **commit SHA, artifact digest, and release ID** are strong technical identifiers for linking the chain:

`commit → build → artifact → release → deployment`

In particular, container image digests are far more deterministic than mutable tags. Store fields corresponding to real authoritative sources; do not assume every tool shares identical identifiers.

## 5. Documentation: Turning the Catalog Page into a Starting Point for Work

A single README URL is rarely enough for onboarding, API changes, and incident response. Categorize documentation by **user task**.

| Document Group | Question Answered | Updated By |
|---|---|---|
| **Overview / Getting started** | What does the service do? How do I run it locally? | Service owner |
| **Architecture / ADR** | Why is it designed this way, and what key relationships matter? | Technical team, reviewers |
| **API contract** | What are the endpoints, schemas, events, and contract versions? | API owning team |
| **Runbook** | When errors occur, which dashboards/logs do I check and what steps do I take? | Service owner and on-call responders |
| **Deployment / rollback guide** | What are the release, rollback, and pre-check procedures? | Owner and platform/SRE |
| **SLO / dashboard / alerts** | Where is operational quality tracked? | Owner and observability team |
| **Security / data classification** | What data is sensitive, and what handling rules apply? | Owner and security team |

Documentation can live alongside source code (docs-as-code), in a separate docs system, or be built via plugins. The catalog should manage **paths, types, context, and ownership**, avoiding manual duplication that causes conflicting copies.

### 5.1. Docs-as-Code and Ownership

With docs-as-code, code PRs can include updates to docs, API specs, or runbooks; CI checks links and structure. If docs reside outside Git, designate a maintainer and review reminders. Operational docs must be easily accessible during an incident, even when the on-call responder did not write the service.

### 5.2. Documentation Must Have Trust Signals

Not every URL returning HTTP 200 is still accurate. You can check:

- Whether the link works and authorized users can open it.
- Whether the document matches the right component and API version.
- When the owner last confirmed it; whether critical runbooks have been rehearsed.
- Whether outdated docs redirect or are marked deprecated.

Clearly label document types so a developer picks "Production Runbook" during an incident instead of accidentally opening "Local Development Guide."

## 6. Deployment Environments: Modeling Multi-Dimensional Reality

In an IDP context, environment info tells developers **where the service is being released and operated**, which pipelines, dashboards, or deployment apps to open, and who has permission to act.

### 6.1. Distinguishing Concepts

| Concept | Example | Do Not Confuse With |
|---|---|---|
| **Logical component** | `checkout-api` | A single Pod or a single release |
| **Environment** | `development`, `staging`, `production` | A fixed cluster or namespace across all orgs |
| **Deployment target** | Cluster, namespace, cloud account, region | The entire logical environment |
| **Release / artifact** | Build 2026.12.01, image digest, commit SHA | Component name |
| **Runtime workload** | Kubernetes Deployment, ECS Service, VM process | Git declaration |
| **Deployment operation** | Release, rollback, or sync run | Post-deploy system state |

A `production` environment may span multiple regions and clusters. A single cluster may also host multiple environments separated by namespaces or policies. Therefore, do not design a single string field `environment: prod` and treat it as the entire deployment topology.

### 6.2. Metadata Needed for a Deployment Reference

| Field | Example | Potential Source |
|---|---|---|
| Canonical component ref | `component:default/checkout-api` | Catalog |
| Environment name and target ID | `production`, `prod-ap-southeast` | Deployment controller / inventory |
| Cluster / namespace / region | `cluster-a`, `commerce`, `ap-southeast-1` | Kubernetes/cloud inventory |
| Application/workload ID | `checkout-api` | Argo CD, Flux, Kubernetes, CI/CD |
| Artifact digest, commit/revision | `sha256:...`, Git SHA | Registry, build provenance, deployment |
| Desired vs. observed revision | Desired version / actual running version | GitOps controller, runtime |
| Health / sync status | Healthy, Degraded; Synced, OutOfSync | Controller/observability |
| Deployed at / observed at | Last release / observation timestamp | CI/CD, controller |
| Dashboard/logs access | Environment-specific URL | Observability integration |
| Source + last-sync time | Source and when the catalog refreshed | Ingestion pipeline |

**Healthy/Synced states are point-in-time observations from a designated source**, not immutable service attributes. Do not infer that production is healthy merely because the descriptor says `lifecycle: production`; lifecycle is a **component management stage**, whereas health is a **runtime state**.

### 6.3. Declared Data vs. Observed Data

Suppose GitOps wants to deploy `checkout-api` revision **A** to staging, but the controller observes the workload running revision **B**. A good catalog displays **desired revision = A**, **observed revision = B**, **sync = OutOfSync**, along with the source and refresh timestamp. Showing only "deployed A" can mislead developers.

Some systems only report release records logged by CI/CD without runtime verification. In that case, clearly label it "last successful deployment record" rather than asserting "current running version."

### 6.4. Extensible Environment Models

Depending on complexity, three common patterns exist:

1. **Links to deployment portals:** the catalog stores URLs to Argo CD/CI/CD/Kubernetes pages per environment. Easy to implement, but little aggregated data.
2. **Syncing a dedicated deployment table:** the catalog or plugin stores `component ↔ environment ↔ workload` relationship records refreshed via integrations. Enables filtering, status display, and stale-data warnings.
3. **Dedicated entity modeling:** if broadly needed and schema-supported, model entity kinds or relations for deployment targets, environments, and applications. Weigh operational and authorization complexity.

In Backstage, the default `Component` entity **does not have a standardized `spec.environments` field to represent all deployment states**. Multi-environment info is typically handled by annotations, plugins, integrations, or extended entity kinds. Do not invent this field and assume Backstage will automatically parse and display statuses accurately.

## 7. Metadata Example: Declared vs. Synced Data

Suppose **checkout-api** belongs to system **commerce**, lives in a monorepo, and is maintained by **checkout-team**. The following YAML illustrates a Backstage `Component` entity and metadata that can be declared alongside source code.

~~~yaml
# Example: catalog-info.yaml, placed alongside source code
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Validates shopping cart and creates orders
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://example.org/git/commerce-services/tree/main/services/checkout
      title: checkout-api source code in monorepo
      icon: github
    - url: https://example.org/docs/checkout-api/runbook
      title: Operational Runbook
    - url: https://example.org/apis/checkout/openapi.yaml
      title: OpenAPI contract
    - url: https://example.org/deployments/checkout-api
      title: checkout-api deployment portal
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

Meaning of the example:

- `spec.owner` and `spec.system` express accountability and architectural context; the corresponding Group and System entities must exist.
- `github.com/project-slug` is a common annotation for GitHub plugins to identify the repository; in a monorepo, the **subpath** is provided via a separate link.
- `backstage.io/techdocs-ref: dir:.` points TechDocs to the directory relative to the descriptor according to project config. Plugins, doc-generation pipelines, and doc structure must be set up separately; the annotation alone does not build docs.
- `metadata.links` directs users to docs, APIs, and deployment tools. URLs containing `example.org` are placeholder data and must be replaced in use.
- `providesApis` and `dependsOn` are declared relationships, not runtime measurements. Referenced entities must be registered for the relationship graph to be complete.

**Never put access tokens, passwords, connection strings, private keys, or secrets in catalog YAML.** For environment-specific configs, manage secrets via a vault/secret manager and enforce permissions at the resource provider.

### 7.1. Dynamic Deployment Data Should Be Synced Separately

An internal integration could return the following illustrative payload for the catalog page. This is a **hypothetical JSON contract designed by the platform team**, not a default Backstage API or schema:

~~~json
{
  "componentRef": "component:default/checkout-api",
  "deployments": [
    {
      "environment": "staging",
      "targetId": "staging-cluster-a/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-a1b2c3",
      "syncStatus": "Synced",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z",
      "deploymentUrl": "https://example.org/deployments/staging/checkout-api"
    },
    {
      "environment": "production",
      "targetId": "prod-cluster-b/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-9012ab",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z",
      "deploymentUrl": "https://example.org/deployments/production/checkout-api"
    }
  ]
}
~~~

From this, the UI can render a status table highlighting a production version mismatch and linking to the controller to investigate why. Do not manually commit `syncStatus` into Git: that value fluctuates and must come from the system observing deployments.

Environment, target, and revision identifiers are example data; each organization needs a stable ID convention plus policies governing who can view cluster or infrastructure details.

## 8. Choosing Authoritative Sources per Field

In practice, one tool rarely provides every piece of metadata accurately. The IDP should define a **per-field source of truth**, sync mechanisms, and conflict resolution rules.

| Data | Candidate Authoritative Source | Maintenance Mechanism |
|---|---|---|
| Owner | Group Directory + service owner confirmation | Validate group ref and approve owner transfers |
| Description, tags, system | Owner-managed descriptor in Git | Review via PR and CI checks |
| Repository and default branch | SCM provider | Discovery or webhooks and rename reconciliation |
| Module location in monorepo | Owner-managed descriptor / build config | Validate paths when structure changes |
| Docs/ADR/API contract | Docs-as-code, API registry, or docs portal | CI link checks, owner review, versioning |
| Runbook and on-call | Runbook repo / incident management | Check reachability and responders |
| Environments, workloads, regions | Deployment inventory / Kubernetes / cloud | Timestamped synchronization |
| Builds, releases, artifacts | CI/CD, artifact registry, GitOps | Trace provenance from commit to deployment |
| Health, sync, SLOs | Controllers and observability | Update at appropriate cadence, show freshness |

If the SCM shows the repo belongs to team A, the directory shows group A is disbanded, and the on-call schedule lists team B, do not automatically overwrite the owner to B. You need a **conflict detection mechanism** that surfaces source details and requests confirmation per ownership policy.

For multi-source fields, consider tracking:

- **Source identity:** originating system and source record key.
- **Observed/synced time:** when the data was measured and when the catalog read it.
- **Verification state:** whether confirmed by the owner or only auto-discovered.
- **Conflict status:** which fields conflict and require resolution.

~~~mermaid
flowchart LR
    G[Git descriptor + repo] --> I[Catalog ingestion]
    T[Group directory] --> I
    D[Docs + API registry] --> I
    P[CI/CD + GitOps + Kubernetes] --> I
    O[Observability + on-call] --> I
    I --> V[Normalize identity and map sources]
    V --> Q[Validate + detect conflicts]
    Q --> C[Catalog API + entity graph]
    C --> U[Developer Portal]
    U -. Report wrong info .-> Q
~~~

Understand this flow as a conceptual architecture. Depending on the tooling, some links may be queried directly from plugins when a user opens the page rather than persisted permanently in the catalog database.

## 9. Updating Metadata Throughout the Service Lifecycle

### 9.1. Creating New Services via Golden Paths

When a developer selects a self-service template to create a new service, the workflow can:

1. Verify that the service name, owner group, and system exist.
2. Create the repository or monorepo folder, assign permissions, and configure standard CI/CD.
3. Generate `catalog-info.yaml` with identity, owner, description, source links, and docs structure.
4. Generate starter documentation: README, local run guide, API scaffold, and sample runbook.
5. Register the descriptor into the catalog and verify the entity is actually ingested.
6. Connect deployment data once the app appears in the deployment controller, displaying per-environment state.
7. Return the catalog page, repository, pipeline, and next-step guidance.

Successful repo creation does not prove all resources and pipelines are ready. Workflows should report step-by-step status, store an operation ID, and support safe retries.

### 9.2. Onboarding Existing Services

For legacy services, avoid requiring an immediate deployment-system migration just to enter the catalog:

1. Discover applications from SCM, runtime, or inventory.
2. Reconcile canonical IDs to avoid creating two entities for one service.
3. Locate and confirm the owner; log missing docs or access gaps.
4. Attach existing repositories, docs, pipelines, and environment links.
5. Register the descriptor or integrate providers, then verify links and references.
6. Create a backlog to improve standards such as runbooks, SLOs, and CI/security scans without claiming compliance before evidence exists.

### 9.3. Changes and Retirement

- **Repo/monorepo path change:** update links, annotations, build configs, and CI checks; consider old redirects.
- **Owner transfer:** execute handover, update group ref, repo/deploy permissions, on-call, and audit logs.
- **Adding environments/regions:** sync new targets, verify environment classification and visibility rules.
- **API or runbook changes:** update metadata/docs in the same PR or via the standard publishing system.
- **Deprecate/retire:** record lifecycle, check consumers and dependencies; retain info needed for historical traceability per retention policy before removing from the catalog when appropriate.

## 10. Automated Quality Checks and Guardrails

Storing these four groups of information requires **clear quality contracts**. Good guardrails tell developers which fields are mandatory, which are missing, and where to fix them.

| Check | How to Perform | Recommended Enforcement |
|---|---|---|
| Duplicate identity or invalid schema | Validate descriptor and canonical ref | Block registration |
| Nonexistent owner / unauthorized to adopt | Query directory and policy; check transfer | Block registration or mark pending verification |
| Missing valid repository | Check URL and access per policy | Block if org-developed component |
| Missing description/starter docs | Check fields and docs structure | Warn or block depending on component kind |
| Production missing runbook/on-call | Check links and operational requirements | Block readiness promotion or report gap |
| Broken docs/API links | Check URLs and validate doc types | Warn with assigned owner to fix |
| Deployment ref mismatch | Match canonical ID and controller mapping | Warn on conflict; do not misassign automatically |
| Stale runtime status | Check `observedAt` / freshness per source type | Display "stale/unknown"; do not treat as Healthy |
| Sensitive info in descriptor | Secret scanning, data classification policy | Block and require removal |

A **hypothetical organizational quality rule** for CI or custom validators (not built-in Backstage configuration):

~~~yaml
catalogQualityPolicy:
  identity:
    uniqueEntityRef: true
  components:
    required:
      - metadata.name
      - metadata.description
      - spec.owner
      - spec.lifecycle
    ownerMustResolveToGroup: true
    repositoryLinkRequiredFor:
      - service
      - worker
  productionReadiness:
    requireRunbookLink: true
    requireOnCallReference: true
  deploymentStatus:
    showUnknownWhenStale: true
    maxAgeMinutes: 15
~~~

`maxAgeMinutes: 15` is only an illustrative parameter for a frequently updated source. In practice, select thresholds based on sync cadence, criticality, and usage; do not apply one fixed duration to all data.

**Distinguish two severity levels:** missing data that makes **the entity untrustworthy or leaves ownership unknown** can block registration; missing advanced documentation can be surfaced on a scorecard for teams to improve over time. For production services, strictness can be higher, but running services should not be abruptly deleted from the catalog simply for missing metadata.

## 11. Security and Information Access Control

A catalog aids discovery, yet can expose infrastructure details if every field is visible to everyone.

- **Separate metadata read access from action execution rights.** Developers may view deployment status, while only authorized users can deploy, rollback, or modify configurations; authorization checks must run in CI/CD or execution controllers.
- **Hide unnecessary sensitive data.** Never store secrets or tokens; consider restricting visibility of internal IPs, account/cluster identifiers, sensitive data-zone details, or production dashboards.
- **Respect origin permissions.** A link to Git or docs does not imply the user can open it. Catalog APIs and plugins must also enforce policies when returning sensitive content.
- **Audit significant changes.** Owner transfers, deployment mapping changes, and source-of-truth updates must be traceable.
- **Verify against live observed sources before major actions.** Never use stale metadata as sole evidence to rollback, delete resources, or block traffic.

A good experience gives developers enough context to work while clearly indicating which fields are restricted or require access requests, instead of throwing vague errors.

## 12. Presenting Information on the Service Page for Usability

A catalog page can organize information by user task sections:

| Display Section | Priority Information | User Task |
|---|---|---|
| **Overview** | Name, description, system, lifecycle, owner, support channel | Understand the service and find the right contact |
| **Source & Delivery** | Repo, monorepo path, pipeline, releases | Read/edit code, check builds, trace releases |
| **Documentation** | Getting started, architecture, OpenAPI, runbook | Onboarding and incident response |
| **Deployments** | Environments, targets, desired/observed revision, health, timestamp | Compare state across dev/staging/prod |
| **Dependencies & APIs** | Dependent components/resources, provided/consumed APIs | Understand change impact |
| **Metadata quality** | Missing fields, stale sources, broken refs, "propose edit" link | Improve information quality |

Do not cram every attribute onto the initial view. The overview should let users **identify the owner, description, and action paths at a glance**. Revision details or infrastructure targets belong in the Deployments section, with environment filters and timestamps.

### Example: Post-Release Incident Response

When checkout error rates spike in production:

1. The SRE searches for `checkout-api` and sees the primary owner and on-call channel.
2. Opens **Deployments → production**, checking health, sync status, and last observed timestamp.
3. Compares the running revision/artifact against the latest release, opening the related pipeline and Git changes.
4. Opens the dashboard, logs, traces, and runbook scoped to the right environment.
5. Executes a rollback according to authorized procedures and permissions, then monitors the controller, telemetry, and status updates.

The catalog connects sources and reduces lookup friction. It does not replace telemetry, deployment controllers, or authorization systems.

## 13. Measuring Metadata Quality and Developer Experience

The IDP module views the platform as an **internal product**, so metrics must combine data quality and task completion.

| Metric | Calculation or Measurement | What It Reflects |
|---|---|---|
| **Valid owner rate** | Entities with resolvable owner group / total in-scope entities | Clear accountability exists |
| **Linked repository rate** | Source-bearing services with valid repo URL/ID / total services in that group | Developers can find code |
| **Core documentation completeness** | Production services with required runbook/API/overview / total production services | Support and onboarding readiness |
| **Deployment mapping coverage** | In-scope workloads in independent inventory mapped to components / total valid workloads | Ability to connect runtime to catalog |
| **Status freshness** | Deployment records updated within policy window / total records | Observed status is trustworthy |
| **Broken link rate** | Broken or mis-permissioned links / total tested links | Navigability |
| **Time to find owner and code** | Median time from receiving a task to identifying the right person/repo | Reduction in developer friction |
| **Task completion rate** | Users finding the right docs, pipeline, or environment in tests/surveys | Real impact on work |

**Example:** An inventory detects 80 application workloads considered eligible for mapping; 68 workloads map cleanly to canonical component refs. Deployment coverage is **68 / 80 = 85%**. Do not take the denominator from workloads already present in the catalog, as that hides uncataloged items.

Metrics must clearly define scope: are jobs, ephemeral workloads, or third-party components counted? Is a multi-region component counted per component or per workload? Denominator definitions determine the meaning of the results.

Do not measure success solely by the number of populated metadata fields. A catalog with 100% owner strings where most groups are disbanded still fails to help developers resolve incidents.

## 14. Pragmatic Rollout Roadmap

1. **Choose an initial scope:** e.g., production services in a system with high support volume.
2. **Standardize entity identity and owner groups:** distinguish components, repos, and workloads; establish owner transfer rules.
3. **Define minimum schema:** owner, source repo, core docs, deployment links; separate required from optional fields.
4. **Integrate authoritative sources:** directory for groups, SCM for repos, docs portal/TechDocs for docs, CI/CD or GitOps/controllers for deployments.
5. **Build guardrails and fix workflows:** PR validation, reference checks, stale warnings, "propose edit" links.
6. **Test against real tasks:** have a new developer find a repo, an SRE find a runbook and owner, and a release manager compare staging/prod states.
7. **Measure and iterate:** track completeness, freshness, broken links, and task completion time; expand to the next system.

The platform team owns **the experience, integrations, and validation mechanisms**, while service owners must maintain knowledge about their services. Without both halves, the catalog degrades into a stale directory.

## 15. Hands-On Exercise

**Context:** A company has a monorepo `commerce-services` containing `checkout-api` and `pricing-worker`. Checkout runs in dev, staging, and production; production has two regions. The catalog currently lists owner `old-commerce-team`, while Git CODEOWNERS lists `checkout-team`; a runbook URL has changed; GitOps reports production region A is running an older revision than the desired revision.

**Requirements:**

1. Choose canonical identities for both components and identify which fields are shared vs. distinct when sharing a monorepo.
2. Propose how to verify and execute an official owner transfer without inferring ownership solely from CODEOWNERS.
3. Propose minimum documentation metadata for production `checkout-api` and broken-link checks.
4. Model the number of deployment records needed to distinguish dev, staging, production region A, and region B.
5. Explain how the catalog page should display desired/observed revisions and freshness when one region has revision drift.
6. Select two guardrails and three metrics reflecting information quality.

**Suggested Solution:** The two components have independent identities, sharing the repository URL but differing in module paths and potentially owner/system. Owner transfer requires confirmation from the receiving team, syncing permissions and on-call schedules, and recording an audit trail. Production checkout needs an overview, API contract, runbook, dashboard, and release path. If each target is one deployment record, there are e.g. **four records** (dev, staging, prod-A, prod-B); exact counts depend on real target structure. The drifted region must be shown as `OutOfSync` with controller source and timestamp, never masked by a generic "production OK" status. You can measure valid owners, broken links, and deployment coverage against an independent inventory.

## 16. Self-Check Questions

1. Why should a Kubernetes Deployment name not be used as the primary identity of a Component?
2. How do owner and on-call differ? What steps are required when an owning team changes?
3. For a monorepo, is the repository URL enough for a developer to find the exact code of a component?
4. Why does the latest Git commit not tell you which version is running in production?
5. In Backstage, does `spec.lifecycle: production` prove that the production service is Healthy?
6. When a controller loses connectivity for an hour, how should the catalog display health/sync status?
7. When a document has a valid URL (HTTP 200) yet describes an outdated API, what type of check is missing?
8. Why should permission to read deployment info be separated from permission to execute a rollback?

## Conclusion

A useful software catalog must help developers quickly answer: **who owns the service, where the code lives, which documentation to trust, and which environments the application is deployed to**. To achieve this, metadata fields require stable identities, clear relationships, authoritative sources, and lifecycle-aware update mechanisms.

In an **Internal Developer Platform**, these four information groups form the knowledge layer supporting **templates, self-service APIs, golden paths, guardrails, and platform operations**. Effectiveness is demonstrated when developers find the right people and information, understand true deployment states, and complete tasks with less friction, while catalog data remains verifiable and fixable as systems evolve.
