# Syncing Data from Git, Identity Systems, and Deployment Platforms

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a **software catalog** in an Internal Developer Platform (IDP) must aggregate data from **Git/SCM**, **identity systems**, and **deployment platforms** instead of asking developers to re-enter everything.
2. Distinguish declared data, organizational governance data, and runtime-observed data; choose **authoritative sources per field**.
3. Design pipelines for ingestion, normalization, identity reconciliation, conflict resolution, updates, and handling disappearing records.
4. Describe sync patterns using webhooks, polling, reconciliation, and APIs; apply idempotency, access control, data validation, and resilience.
5. Design integration examples inside IDP golden paths while setting KPIs for coverage, freshness, accuracy, and developer experience.

## 1. The Problem: One Service, Many Sources of Information

A company runs a service called **checkout-api**. Relevant information lives in many places:

- Git stores the repository, service descriptor file, source code, reviewer lists, default branch, and commit history.
- The enterprise identity system stores groups and members, active status, and organizational group identifiers.
- Deployment tools such as CI/CD, GitOps, or Kubernetes store deployed applications, clusters, namespaces, revisions, and timestamped operational status.
- Documentation, incident, and observability systems store runbooks, dashboards, SLOs, and on-call schedules.

If a software catalog only receives manual one-time entries, after a few owner changes, repository moves, or releases, it becomes a stale directory. Conversely, if every catalog page load must synchronously call all source systems, the experience becomes slow, prone to cascading failures, and complicated by permission mismatches.

**Catalog synchronization** is the process of bringing information from disparate sources into a **unified entity model** that supports search, relationship browsing, provenance inspection, and navigation to execution tools. The goal is not to clone all raw source data, but to provide **trustworthy context so developers make the right decisions**.

This topic belongs to the **Service Catalog** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. The module treats the Internal Developer Platform as an **internal product** enabling developers to self-create services, provision resources, deploy via golden paths, apply guardrails, operate the platform, and measure experience. A well-synced catalog is the knowledge bridge connecting those journeys.

### A Common Scenario

A developer looks up `checkout-api` on the portal and sees the owner `old-checkout-team`. Git was moved to a new repository, the identity system reports the old group is disabled, and GitOps is running a revision different from the latest commit. These three sources are not necessarily equally "wrong":

1. **Disabled old group** is a signal that ownership needs verification/transfer.
2. **Repository path** must be updated per the authoritative source identifier.
3. **Running revision differing from latest commit** can be completely normal when production has not yet rolled out the newest commit.

The catalog must present the accurate **meaning and source** of each field rather than forcing them into a single "latest" value.

## 2. Three Groups of Data Sources and Their Responsibilities

| Source | Typical Data | Questions It Answers Well | What Not to Infer |
|---|---|---|---|
| **Git/SCM** | Repository, descriptor, module path, owner-declared metadata, source code, branch, commit | "Where is the service designed and developed?" | Latest commit is already running in production |
| **Identity system (IdP/directory)** | Groups, users, stable IDs, memberships, account status, optional org attributes | "Does this group/person exist and remain active?" | Anyone with Git access is the technical owner |
| **Deployment platform** | Environment, workload, target, application, release, desired/observed revision, health, sync | "What is desired and running on this target?" | One workload maps 1-to-1 to a single Component |
| **Supplementary sources** | API registry, docs, telemetry, on-call, provisioning, IaC | "Where are contracts, dependencies, docs, and ops?" | One supplementary source suffices as truth for every field |

### Three Distinct Types of Data

**Declared data** describes **intent**: which system the service belongs to, which team is designated accountable, and which APIs or resources it uses. This is typically metadata living beside source code and reviewed via PRs.

**Organizational data** describes identities and structure: whether a group exists, its current group ID, and whether accounts are active. It validates ownership references without defining service business responsibilities itself.

**Observed data** describes **state at a point in time**: how many replicas Kubernetes has, whether GitOps is Synced or OutOfSync, and which artifact digest is running. It requires timestamps and freshness tracking, and must not be hardcoded in descriptors.

For example, `lifecycle: production` in service metadata is a **lifecycle stage**, distinct from `environment: production` as a **deployment target**, and distinct from `health: Healthy` as a **runtime measurement**. Conflating the three misleads users about system state.

## 3. Sync Architecture: From Data Sources to the Service Page

A pipeline can be envisioned as follows:

~~~mermaid
flowchart LR
    G["Git descriptor / SCM events"] --> IG["Git ingestion"]
    U["Identity provider / Group directory"] --> IU["Identity ingestion"]
    P["CI/CD / GitOps / K8s / Cloud"] --> IP["Deployment ingestion"]
    IG --> N["Normalize ID & schema"]
    IU --> N
    IP --> N
    N --> R["Reconcile fields / provenance"]
    R --> V["Validate / policy / quarantine"]
    V --> C["Catalog entities & relations"]
    C --> X["Search index / API / Portal"]
    X --> A["Developer: discover and self-serve"]
    A -.->|Report wrong info| R
~~~

These blocks represent a **conceptual architecture**. An implementation may use catalog processors, providers, plugins, internal events, and separate databases; not everything must live in a single service.

| Layer | Responsibility | Key Technical Requirements |
|---|---|---|
| **Connector/ingestion** | Read changes and snapshots from sources | Secure credentials, pagination, retries, rate limits |
| **Normalization** | Transform source data into canonical entities, fields, and relations | Namespace/name rules, aliases, schema |
| **Reconciliation** | Merge multiple sources onto the same entity | Deduplication, field ownership, provenance, conflicts |
| **Validation** | Check references, policies, trustworthiness | Clear error reasons; prevent bad records from breaking the whole catalog |
| **Catalog store/graph** | Serve entities and relationships for traversal | Reliable queries, history/audit where needed |
| **Search/index** | Support search by name, description, team, system | Derived data with indexing lag |
| **Portal/integration** | Display owner, repo, docs, environments | Authorization and source/timestamp labels |

**Design principle:** The catalog must hold a stable identity for the service while sources supply portions of its profile. Do not use Kubernetes Deployment names or Git URLs as the sole universal logical ID.

## 4. Syncing from Git: Source of Service Descriptions and Code

Git is where developers already work daily, making it ideal for **catalog-as-code**: service metadata lives in the repository, updates via pull requests, and gets validated in CI.

### 4.1. Data to Pull from Git

- Descriptor file (e.g., `catalog-info.yaml`) containing name, description, tags, owner ref, system, lifecycle, APIs, and dependencies.
- Canonical repository URL, default branch, and path to the component's actual directory.
- Paths to documentation, API specs, runbooks, and pipelines declared by the owner or discovered from valid configs.
- Commit and PR info to trace **who changed what metadata and when**.
- SCM integration hooks for managing permissions, review policies, and repository renames.

One repository can contain multiple components; one component can span multiple repos. Hence **repo ↔ component** relationships must be modeled explicitly, especially in monorepos.

### 4.2. Backstage `catalog-info.yaml` Example

The snippet below is sample data only; URLs and group names must be replaced with organizational values:

~~~yaml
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
  links:
    - url: https://example.org/git/commerce-services/tree/main/services/checkout
      title: Checkout source code in monorepo
    - url: https://example.org/docs/checkout-api
      title: Technical Documentation
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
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

Meaning:

- `Component` is the **logical service**, not a Pod or a single deploy.
- `spec.owner` points to a group verified separately against the directory; a string in Git does not prove the group exists.
- `github.com/project-slug` is an annotation commonly used by GitHub plugins to identify the repository. Submodule paths must be represented separately when a repo contains multiple services.
- `example.org` URLs are illustrative only. The catalog must validate links and permissions appropriately.
- Relations to `pricing-api`, `orders-db`, and `checkout-public-api` are complete only when targets are registered or discovered by integrations.

In Backstage, **location or provider/discovery** configuration determines whether this file is ingested. **Putting a file in Git does not mean the catalog automatically reads it.**

### 4.3. Two Ways to Bring Repositories into the Catalog

**Approach A — catalog-as-code with registered locations.** The catalog source knows specific paths to descriptors; when files change, ingestion re-reads on schedule or provider triggers.

**Approach B — organization-wide SCM discovery.** A provider enumerates eligible repositories per policy, scans for descriptors by convention, and registers/syncs entities. Scope must be restricted by project/organization to avoid reading every repo or ingesting uncontrolled data.

Both approaches can be combined. Do not auto-create a Component for every repository if it is only a docs repo, shared library, or multi-service monorepo. Define criteria for "what gets registered" via schema and ownership.

### 4.4. Change Flow in Git

A typical lifecycle:

1. Developer edits `catalog-info.yaml` in a pull request.
2. CI validates YAML/schema, canonical ID, owner ref, system, API refs, links, and internal rules.
3. Reviewers approve and merge. When needed, policy requires the incoming owner to confirm team transfers.
4. A webhook or next polling cycle notifies ingestion of the change.
5. The connector fetches **current content from the trusted source at a known revision**, normalizes, and updates the entity.
6. The search index refreshes; the catalog page reflects changes alongside source and sync timestamp.

**Webhooks are typically change signals, not necessarily the full authoritative payload.** To prevent stale overwrites when events arrive late or out of order, workers can fetch current state from the Git API or check verifiable commit SHAs/versions before applying.

### 4.5. Handling Git Repo Renames or Deletions

When a repo is renamed, do not change the entity ref just because the URL changed: keep `component:default/checkout-api` if responsibility boundaries remain unchanged, and update the repo link and old aliases.

When a repo disappears, verify whether the service actually retired or merely moved SCMs, renamed, or hit a permission error. Do not immediately delete a production entity from the catalog if workloads are still running and owners need lookup access. Set a **source_missing/needs_review** state in the sync layer, verify, and follow retirement policies.

## 5. Syncing from Identity Systems: Groups, Users, and Ownership

Most organizations have a directory or identity provider (IdP) managing users and groups. Depending on the system, data is accessed via SCIM, Graph API, LDAP, or dedicated providers.

### 5.1. Distinguishing Identity from Accountability

**The directory tells you whether a group is real and active; the catalog tells you which group is designated to own a service.** The two must be joined by a stable identifier.

For instance, Group `checkout-team` might rename its display name to "Order Experience." If the provider has an **immutable external ID**, maintain that mapping so a display-name change does not spawn a new group. In the catalog, canonical refs need alias/migration rules if `metadata.name` itself changes.

| Group/User Metadata | Candidate Source | Purpose |
|---|---|---|
| External stable ID | Identity provider | Join records and detect renames |
| Group name/display name | Directory | Display and search |
| Membership and parent groups | Directory | Org navigation and authorization support where appropriate |
| Active/disabled state | Directory | Detect invalid/defunct owners |
| Contact/escalation link | Directory or ops system | Route to the right contact path |
| Component `spec.owner` | Validated service descriptor | Designate accountable group |
| On-call schedule | Incident management | Who is currently on duty; may differ from owner |

Do not use "last committer," "repo creator," or "Git admin account" to automatically replace the owner. Those facts only assist investigations when ownership is missing.

### 5.2. Process for Fetching and Mapping Identities

1. Connector reads groups/users within permitted scope, using pagination or incremental sync tokens if supported.
2. Normalizes **external ID**, canonical `Group/User` ref, display name, status, and membership relations.
3. Maps groups to catalog IDs consistently; stores aliases and external IDs to survive renames.
4. Audits Components whose `owner` points to missing, disabled, or unconfirmed groups.
5. Routes conflicts into an ownership resolution workflow; only after the receiving team confirms should authoritative ownership update.

In Backstage, `Group` and `User` entities can be supplied by catalog entity providers and processors. Exact mapping depends on the installed integration; never assume any SCIM or directory provider automatically builds the right structure in every deployment.

### 5.3. Example Group Model in Backstage

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: checkout-team
  description: Technical owning team for checkout
spec:
  type: team
  children: []
~~~

This is an **illustrative entity shape**—it does not mean an organization should manually write a Group file for every team. With directory providers, groups are usually synced from the identity system; rules must prevent manual declarations and directory providers from creating duplicates or conflicts.

### 5.4. Permissions and Personal Data

- Connectors must use least-privilege access; pull only fields actually needed for owner lookup or operations.
- Never copy passwords, tokens, credentials, or sensitive HR attributes into the catalog.
- Clearly define who may view member lists, personal emails, org charts, or on-call schedules.
- Viewing groups and memberships does not grant permission to deploy or access databases.
- When users leave or accounts lock, sync must follow data policies without erasing required ownership/audit history in violation of retention rules.

A **successfully synced group** still does not guarantee someone is actively supporting the service. Separate owner ref, contact link, and on-call integration.

## 6. Syncing from Deployment Platforms: Desired State and Observed State

For developers, deployment info answers: which environments exist for this service, which version is being orchestrated, are there sync or health issues, and where is the dashboard?

### 6.1. Do Not Conflate Identifiers

| Object | Example | Role |
|---|---|---|
| **Logical component** | `component:default/checkout-api` | Component with clear responsibility and owner |
| **Environment** | `dev`, `staging`, `production` | Distinguish purpose and policy tiers |
| **Deployment target** | Cluster, namespace, cloud account, region | Concrete deployment destination |
| **Application/workload** | Argo CD Application, Kubernetes Deployment | Object managed by a controller |
| **Build/release** | Commit SHA, artifact digest, release ID | Content identity and release history |
| **Desired revision** | GitOps target revision | Intended state |
| **Observed revision/health** | Observed running revision, timestamped health | Actual system state |

One Component can deploy across multiple environments/regions; one repo can build multiple Components; one production environment can span multiple clusters. Therefore connectors need **explicit mappings** from workloads or deployment apps to canonical Components.

### 6.2. Common Deployment Sources

**CI/CD** usually knows builds, artifacts, test results, and release jobs. A "deploy job succeeded" record **is insufficient to conclude the workload is currently Healthy**.

**GitOps controllers** usually know which revision an app desires and the sync/health status reported by the controller. Those fields carry tool-specific semantics and must carry observation timestamps.

**Kubernetes/cloud inventories** provide namespaces, workloads, replicas, images, labels, annotations, endpoints, and runtime status. These states change faster than Git metadata.

**Infrastructure as Code / provisioning** shows which component was provisioned a database, queue, storage, or permissions; having provisioned access does not prove the app is actively using that resource.

### 6.3. Linking Workloads to Components

You can prioritize in this order:

1. **Explicit canonical ref:** workload carries an annotation/label or registration record pointing to a known catalog entity.
2. **ID from provisioning workflow:** service-creation workflow stores the correlation between component, application ID, and target.
3. **Governed mapping rules:** e.g., namespace + application name + team; use only when collisions are prevented.
4. **Heuristic/guess:** based on repo, chart, or deployment name. Mark `unverified` and require confirmation; never silently assert accuracy.

Never auto-bind Team A's production workload to Team B's Component merely because names look alike. When two candidates match, log a **conflict** and retain the previously verified link if policy permits.

### 6.4. Dynamic Deployment Data Example

Suppose an internal integration returns the following JSON. This is an **illustrative contract**, not a default Backstage schema:

~~~json
{
  "componentRef": "component:default/checkout-api",
  "deployments": [
    {
      "environment": "staging",
      "targetId": "staging-cluster-a/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-abc123",
      "observedRevision": "commit-abc123",
      "syncStatus": "Synced",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z"
    },
    {
      "environment": "production",
      "targetId": "prod-cluster-b/commerce",
      "applicationId": "checkout-api",
      "desiredRevision": "commit-abc123",
      "observedRevision": "commit-98f765",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "source": "gitops-controller",
      "observedAt": "2026-12-01T08:00:00Z"
    }
  ]
}
~~~

This result **does not prove production is failing**. It merely shows that at observation time, the controller sees a different revision than desired while reporting health as Healthy. The portal should display both states, the timestamp, and a link to the orchestrator so users can verify.

### 6.5. Stale Statuses

If a connector fails to fetch runtime data beyond the policy threshold, the UI should show **"Unknown / stale data"** with `lastObservedAt`; never keep asserting "Currently Healthy" from an expired record.

Thresholds depend on the source: Git metadata may only need updating after merges, whereas sync/health for incident triage requires shorter intervals. Do not apply one blanket freshness threshold to every field.

## 7. Canonical Identity and Provenance: The Key to Joining Three Sources

Because each source uses different names, ingestion must solve **entity resolution**. Examples:

| Source | Raw Value | Must Map To |
|---|---|---|
| Git | repo `example-org/commerce-services`, path `services/checkout` | `component:default/checkout-api` |
| Group directory | external group ID `grp-001`, display name "Checkout Team" | `group:default/checkout-team` |
| GitOps | application `checkout-prod` in cluster `prod-a` | Component `checkout-api` + production target |
| Kubernetes | `Deployment/checkout` in namespace `commerce` | Deployment record for verified Component |
| Catalog YAML | `spec.owner: group:default/checkout-team` | Owner relation resolvable to group |

Source names do not always match catalog names. Maintain durable mapping rules using **external stable IDs** or confirmed correlation records whenever possible.

### 7.1. Authoritative Source per Field

| Field / Info | Usually Sensible Primary Source | Cross-Check Source |
|---|---|---|
| Component name, description, tags | Descriptor reviewed by service owner | SCM/repo metadata |
| System/domain and logical lifecycle | Descriptor + org taxonomy | Inventory, system owner |
| Designated owner | Descriptor + ownership confirmation workflow | Directory confirming group is active |
| Group name, membership, active status | Directory provider | Contact/on-call integration |
| Repository URL/default branch | SCM provider | Descriptor link |
| Component ↔ deployment mapping | Registration/provisioning record or approved map | Labels/annotations, GitOps, inventory |
| Desired revision | GitOps controller/deployment config | CI/CD release records |
| Observed revision, health/sync | Timestamped runtime/controller | Telemetry and job history |
| Runbook, API spec | Docs-as-code or official registry | Link checks, service owner |

**There is no "single source of truth for all metadata."** When two sources differ, the answer depends on field semantics: Git may be right about desired config while the controller is right about observed state.

### 7.2. Field-Level Provenance

An illustrative model for normalized data:

~~~json
{
  "entityRef": "component:default/checkout-api",
  "field": "repositoryUrl",
  "value": "https://example.org/git/commerce-services",
  "source": "scm-provider",
  "sourceRecordId": "repository-415",
  "sourceRevision": "2026-12-01T08:10:00Z",
  "syncedAt": "2026-12-01T08:10:20Z",
  "verification": "authoritative"
}
~~~

This is a **custom structure to explain provenance**, not a default Backstage entity schema or API. Organizations can store it in a separate sync database or extended metadata fields. `sourceRevision` merely illustrates a version identifier; Git typically uses commit SHAs, directories may use versions/cursors, and another source may use timestamps.

For reconciliation, also store **conflict status, conflicting source, responsible reviewer, and verification timestamp**. Do not store only a single entity-wide `updatedAt`, because fields sync at different cadences from different sources.

## 8. Sync Strategies: Events, Polling, Snapshots, and Reconciliation

Sources vary in how they notify changes. Combine multiple mechanisms:

| Mechanism | Strengths | Limitations / Caveats | When to Use |
|---|---|---|---|
| **Webhook/event** | Fast reaction to changes | Can be lost, duplicated, delayed, or out of order | Git push/merge, releases, group changes if provider supports |
| **Cursor polling** | Easy cadence and retry control | Introduces lag, consumes API quota | Directories, SCM, deployment APIs |
| **Snapshot/full scan** | Catches missed events | Resource-heavy; risks false deletions if incomplete | Periodic reconciliation |
| **Watch/stream** | Tracks continuous runtime changes | Must handle reconnects, compaction, stale cursors | Kubernetes and rapidly changing sources |
| **On-demand fetch** | Fresh data on page view | Latency and source dependency at query time | Health, release status, or highly volatile data |

No single mechanism fits every source. Webhooks wake up the pipeline; periodic snapshots catch missed updates. For runtime data, show the latest observed snapshot and allow querying the source directly when users need maximum freshness.

### 8.1. At-Least-Once Delivery, Idempotency, and Update Ordering

In event-driven systems, the same event can arrive multiple times. Connectors should:

1. Track **event ID** and source; deduplicate when the provider supplies stable IDs.
2. Use `sourceRecordId` and version/revision for **idempotent upserts**.
3. Never overwrite newer data with older events; when ordering is uncertain, re-fetch current snapshot from the source.
4. Commit checkpoints/cursors only after successful persistence per source protocol to avoid dropping events.
5. Retry transient failures with backoff and jitter; respect rate limits.
6. Quarantine schema-invalid records so valid entities continue syncing.

**Idempotency does not mean true exactly-once processing.** The practical goal is that replaying an event yields the same final state without creating duplicate entities or relations.

### 8.2. Snapshots and Deletion Detection

If a full-scan connector returns 30% fewer records because a token expired or pagination failed, **never treat the missing 30% as deleted**. You must:

- Confirm the scan completed fully before processing absences.
- Distinguish `source_missing`, `source_unreachable`, `permission_denied`, and `confirmed_deleted`.
- Apply grace periods/confirmation workflows before retiring critical entities.
- Cross-check existence in other sources: a service may still be running even if its Git repo moved.
- Retain audit trails and required data per retention policy before permanent deletion.

When a group is deleted from the directory, the catalog should raise a **dangling owner reference** alert and trigger an ownership transfer—never delete all Components previously owned by that group.

### 8.3. Versioning and Eventual Consistency

The `Git merge → catalog ingestion → search indexing → UI display` chain is typically **asynchronous**. A new service may register its descriptor successfully yet not immediately appear in UI search.

Self-service workflows should track meaningful states such as:

~~~text
REQUESTED -> SOURCE_CREATED -> DISCOVERING -> INGESTED
          -> REFERENCES_VALIDATED -> INDEXED -> READY

FAILED / NEEDS_REVIEW: with error details, retryable step, and owner to act
~~~

This is an **illustrative state machine for an IDP workflow**, not a universal catalog standard. Report READY only after the entity is queryable and key refs resolve, rather than as soon as Git returns success.

## 9. Example Reconciliation Logic Across Three Sources

Suppose the pipeline receives:

1. Git descriptor: component ref `checkout-api`, owner `checkout-team`, lifecycle `production`.
2. Directory: external ID for `checkout-team` exists, group is active.
3. GitOps: deployment `checkout-prod` in production is serving image digest `sha256:abc...` and reports `OutOfSync`.

Sync targets may include one **Component**, one **Group**, and one or more **deployment records**, with an owner relation and workload mapping. This process must never erase the owner from Git to overwrite it with an on-call team name from GitOps.

Illustrative pseudocode showing update handling; this is a conceptual algorithm, not production code:

~~~python
def reconcile_component(git_record, directory, deployments, catalog):
    component_id = resolve_canonical_component(git_record)
    validate_descriptor(git_record)

    # Owner is declared; directory verifies the group still exists.
    owner_ref = normalize_group_ref(git_record["owner"])
    owner_state = directory.lookup(owner_ref)
    if owner_state is None or not owner_state["active"]:
        report_issue(component_id, "OWNER_NOT_VALID", owner_ref)

    # Write only fields for which the Git descriptor is the authoritative source.
    catalog.upsert_fields(
        component_id,
        git_record["metadata"],
        source="git-descriptor",
        revision=git_record["commit"]
    )

    # Deployments are linked via explicit, verified mappings.
    for deployment in deployments:
        if verified_component_mapping(deployment) != component_id:
            report_issue(component_id, "UNVERIFIED_DEPLOYMENT_MAPPING")
            continue
        catalog.upsert_deployment(
            component_id,
            deployment,
            source="deployment-controller",
            observed_at=deployment["observedAt"]
        )

    catalog.record_sync_result(component_id)
~~~

This code demonstrates **field-level ownership separation**: Git updates design metadata, the directory verifies the group, and the deployment source writes runtime data. A real implementation must handle transactions/concurrent upserts, concurrency, idempotency, version ordering, authorization, rollbacks, and independent source failures.

### Notable Conflict Scenarios

| Scenario | What Not to Do | Proper Handling |
|---|---|---|
| Git owner points to disabled group | Auto-assign owner to last committer | Flag for verification, find accountable group, and audit transfer |
| Git repo renamed | Create a new Component from the new repo name | Keep canonical component ID; update URL and aliases |
| GitOps reports older revision than Git HEAD | Declare the deployment failed | Display desired/observed with timestamps; check release policy |
| One workload matches two Components | Pick randomly by closest name | Quarantine mapping; request owner verification |
| Temporary Git API failure | Delete unreadable entities | Keep prior data with stale warning; retry |
| Directory returns partial groups | Delete all unseen groups | Verify full scan completion, permissions, and cursor |
| Workload vanishes while repo remains | Auto-mark Component deprecated | Separate deployment state from service lifecycle |

## 10. Embedding Sync into Developer Journeys and Golden Paths

### 10.1. Creating a New Service

An IDP golden path can:

1. Developer selects template `rest-api`, component name, system, and owner group from the directory.
2. Backend checks requester permissions, duplicate canonical IDs, naming rules, quotas, and resource policies.
3. Scaffolder creates repository/module, CI/CD pipeline, starter docs, and `catalog-info.yaml`.
4. Git ingestion detects descriptor; directory verifies owner; catalog creates Component and relations.
5. Upon deployment, controller integration connects the workload to the Component via the created mapping.
6. Portal presents entity URL, repo, docs, pipeline, and environments with source/freshness indicators.
7. If registration or indexing fails, workflow returns specific errors and supports idempotent retries.

**Repository creation**, **catalog registration**, and **deployment** are distinct steps. One step succeeding does not prove the entire journey is complete.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal as IDP Portal
    participant Git as Git/SCM
    participant IdP as Directory
    participant Cat as Catalog
    participant Deploy as Deployment Platform
    Dev->>Portal: Choose template and owner group
    Portal->>IdP: Verify group/permissions per policy
    IdP-->>Portal: Group valid
    Portal->>Git: Create repo + catalog descriptor
    Git-->>Portal: Source/revision
    Git-->>Cat: Event or discovery
    Cat->>Git: Read current descriptor
    Cat->>IdP: Resolve owner reference
    Cat-->>Portal: Entity ingested/indexed
    Portal->>Deploy: Execute authorized deploy workflow
    Deploy-->>Cat: Mapping, revision, observed state
    Portal-->>Dev: Catalog, repo, environment links
~~~

This diagram illustrates a **conceptual flow**, not built-in APIs of a specific product. In practice, directory entities may be pre-ingested so the catalog does not call the IdP in real time when resolving owners.

### 10.2. Onboarding Existing Services

For a service already running on Kubernetes before the IDP existed:

1. Discovery locates workloads, related repos, and pipelines; checks whether they form one logical Component.
2. Matches against existing entities by ID, owner, aliases, and mappings to prevent duplicate registration.
3. Owner confirms name, description, Group, system, and documentation.
4. Adds descriptors or catalog provider entries without forcing immediate migration to standard pipelines.
5. Verifies relations, source freshness, deployment targets, and access controls.
6. Tracks missing runbooks, SLOs, or CI/security scans in an upgrade backlog per guardrails; never claims production readiness without evidence.

The catalog helps **bring legacy systems into discoverability and visibility first**, then incrementally adopt golden paths based on risk and practical priorities.

## 11. Security, Access Control, and Data Policies

Multi-source syncing increases the volume of technical metadata visible on the portal. Design data protections upfront:

- **Connector credentials:** use least-privilege service accounts/tokens; store in a secret manager; rotate and audit; never put tokens in descriptors or docs.
- **Webhooks:** verify signatures or provider-supported auth; prevent replays and validate origin. Never blindly trust unverified payloads.
- **API sync:** scope readable orgs/repos/tenants/clusters; respect rate limits and control egress.
- **Sensitive metadata:** never ingest passwords, private keys, database connection strings, tokens, private HR data, or raw configs containing secrets.
- **Catalog read permissions:** if data comes from restricted sources, enforce authorization across search, entity pages, graphs, facets, and APIs—not just hiding fields in UI.
- **Execution permissions:** seeing a `Deploy` button or production mapping grants no operational permission. CI/CD, IAM, provisioning, and controllers must still enforce authorization.
- **Retention policies:** define retention windows for snapshots, audits, and user data; minimize unnecessary copying of personal data.
- **Quarantine:** invalid or suspected spoofed records must never overwrite critical fields like owner or deployment targets.

### Webhook Trust Boundaries

Even when a Git event is cryptographically verified, the payload content still requires **schema validation and policy checks**. Someone with commit access to one repository does not necessarily have authority to declare another team as owner or bind sensitive production resources. Critical enforcement must sit in authoritative systems, not only in the UI.

## 12. Operating Sync Pipelines and Handling Errors

Reliable sync requires visibility into **which sources are working, when they last succeeded, how many entities failed, and why**.

### 12.1. Designing Connector States

Track distinct states:

- `HEALTHY`: connector synced successfully within target SLA.
- `DEGRADED`: errors occurred, yet partial data processed.
- `STALE`: last successful sync exceeded SLA threshold.
- `AUTH_FAILED`: invalid credentials or insufficient permissions.
- `RATE_LIMITED`: provider quota exceeded; backoff required.
- `SCHEMA_ERROR`: some records failed validation.
- `NEEDS_RECONCILIATION`: conflicts or out-of-sync events detected.

These names are **illustrative connector-management states**, not Backstage standard enums. On service pages, display source and `lastSyncedAt` so users know whether metadata is fresh.

### 12.2. Diagnostic Runbook

| Symptom | Likely Cause | Check and Action |
|---|---|---|
| New service missing | Descriptor undiscovered, schema error, index lag | Check location/provider, validation, ingestion, then search index |
| Owner shows "unknown" | Wrong group ref, directory unsynced, disabled account | Check canonical group ref, connector, and owner-adoption workflow |
| Service appears twice | Repo renamed, duplicate providers, different namespaces, wrong mapping | Reconcile canonical ID, aliases, source priority; avoid blind deletion |
| Deploy status stuck for hours | GitOps/K8s connection failed, missing mapping, expired auth | Inspect connector health, `lastObservedAt`, target mapping |
| Broken repo link | Repo moved orgs or permissions changed | Sync SCM identity, update links/redirects, verify ACLs |
| Many entities vanish at once | Incomplete snapshot or missing permissions | Halt deletion jobs; verify pagination/credentials/snapshot |
| Duplicate webhooks delivered | Provider retries or lost consumer ACKs | Use event ID, source revision, and idempotent upserts |
| Git owner differs from on-call group | Two distinct concepts or stale data | Separate primary owner from on-call; verify accountability |
| Runtime shows different version from Git | Desired/observed mismatch or unreleased change | Display both states separately with timestamps and source links |

### 12.3. Process for Fixing Incorrect Data

A developer notices an outdated owner and clicks **"Report wrong info"** on the service page. The portal should create an issue carrying the entity ref, field, source, and error description, routing to the right fix location:

1. If `description`/owner declaration is wrong: owner opens a PR editing the descriptor or starts an ownership transfer workflow.
2. If the Group record is wrong: identity admins fix it in the directory and await verified sync.
3. If deployment mapping is wrong: platform/SRE fixes mapping rules in provisioning or integration config.
4. Once the authoritative source updates, ingestion refreshes, marks the issue resolved, and verifies UI display.

Never allow users to edit copies directly in the search index as if it were the source of truth; the next reindex will overwrite temporary edits.

## 13. Measuring Sync Effectiveness from an IDP Product Perspective

Metrics should reflect both **data trustworthiness** and **developers' ability to find accurate info and finish tasks**.

| Metric | Formula / Definition | What to Know |
|---|---|---|
| **Catalog coverage** | Valid services with canonical Component / services in independent inventory | Are active services being missed? |
| **Owner resolution rate** | Components with resolvable, active owner group / Components requiring owner | Are accountability contacts usable? |
| **Deployment mapping coverage** | In-scope workloads mapped to right Component / total valid workloads | Is runtime connected to catalog? |
| **Connector freshness** | Sources or entities synced within SLA per data type / total | Is data fresh enough to trust? |
| **Sync success/error rate** | Successful or failed sync runs / total runs | Is ingestion reliable? |
| **Reconciliation backlog** | Overdue conflicts/unresolved refs | How much metadata debt remains? |
| **Duplicate entity rate** | Logical duplicates after reconciliation / total inspected entities | Is identity mapping sound? |
| **Time to visible** | Median time from descriptor merge to entity searchable | Do golden paths respond fast enough? |
| **Time to find owner** | Time for a developer to identify the right owner from the catalog | Does sync create real work value? |
| **Task success** | Share of service/repo/deploy lookup tasks completed correctly in tests | Is developer experience improving? |

**Example:** A runtime inventory excludes ephemeral jobs and identifies **120 in-scope application workloads**. The catalog accurately maps **102 workloads** to canonical Components. Deployment mapping coverage equals **102 / 120 = 85%**. The denominator must be determined independently from already-synced records, otherwise metrics get artificially inflated.

Beyond percentages, track **percentile latency** (P50/P95), auth failures, rate limiting, event backlogs, and stale detection time. Operational dashboards should separate whole-connector outages from single-entity failures.

### Misleading KPIs to Avoid

- **High entity count** can result from duplicates or junk imports.
- **100% sync success rate** may merely show every API call returned 200 while misconfigured scope skips half your repositories.
- **100% populated owner strings** does not guarantee owner groups are still active.
- **Zero deployment errors** does not prove workloads are Healthy if the observation source is stale.

Good KPIs tie to **clear scope definitions, independent ground-truth inventories, and concrete remediation actions when metrics drop**.

## 14. Phased Implementation Roadmap

A platform team can roll out incrementally to reduce risk:

1. **Choose priority use cases:** developers need owner, repo, and deploy environments for production services; SREs need runtime records for the right targets.
2. **Define canonical entity model:** Component, Group, System, API, Resource, and deployment mappings; define namespaces, aliases, lifecycles, and relations.
3. **Assign authoritative sources per field:** never lump design, org, and runtime data under one "default" owner.
4. **Launch Git ingestion first:** PR-validated descriptors, controlled auto-discovery or registration, tracking ingestion/indexing.
5. **Integrate directory:** sync scoped Groups/Users, verify owner refs, handle disabled groups and ownership transfers.
6. **Integrate one deployment platform:** e.g., GitOps and Kubernetes for a pilot system; map only workloads with reliable identifiers.
7. **Add reconciliation and observability:** provenance, timestamps, stale warnings, retries, snapshot scans, conflict queues, auditing.
8. **Embed in golden paths and legacy onboarding:** new services auto-register; legacy services go through identity reconciliation, owner review, and deployment linking.
9. **Test with real tasks, then scale:** find owner, repo, production state, handle repo renames and directory group changes; measure speed and accuracy.

Do not import every repository, group, and cluster in one shot before defining identity rules. A pilot with accurate metadata, clear provenance, and working error-correction flows provides a far stronger foundation for expansion.

## 15. Case Study Exercise

**Context:** A company has 90 Git repositories, 18 groups in its directory, and 140 workloads in Kubernetes. One monorepo `commerce-services` holds three Components. Service `checkout-api` transferred teams from `old-checkout-team` to `checkout-team`. The old group is disabled, yet the descriptor still points to it. The GitOps application name is `checkout-prod`, differing from the Component name. A Git webhook was delivered twice; during the recent full scan, the SCM API returned only 70% of repositories due to token expiration.

**Requirements:**

1. Design canonical IDs and mappings so the monorepo holds three Components without creating duplicates.
2. Identify the authoritative source for description, group active state, repo URL, owner declaration, desired revision, and observed health.
3. Describe a safe owner transfer process without inferring ownership from the latest committer.
4. Propose how to handle duplicate webhooks, API errors, and the 70% snapshot without losing active entities.
5. Explain how to verify `checkout-prod` genuinely represents `checkout-api` without relying solely on name matching.
6. Design the display when GitOps last reported Healthy yet observation data has exceeded its freshness threshold.
7. Select at least four sync-health metrics and two developer experience metrics.

**Suggested Solution:** The three Components have separate entity refs, sharing the repository ref while differing in module paths. Description and owner declaration are controlled by owners in the descriptor; the directory is authoritative for group active state; the SCM provider for repo URL; GitOps/controllers for timestamped desired/observed revisions and health. Owner transfers require confirmation from the receiving team, updated descriptors and operational permissions, and an audit trail. Use event IDs or source revisions for idempotent upserts. Never perform deletions from an incomplete snapshot; verify credentials, pagination, and scan completeness before reconciling. `checkout-prod` should be linked via a verified annotation or registration mapping. When data is too old, display "stale/unknown" with `lastObservedAt`. Monitor coverage, owner resolution, deployment mapping, freshness, duplicates/conflicts, plus time-to-visible, time-to-find-owner, or task success.

## 16. Self-Check Questions

1. Why does one Git repository not always correspond one-to-one with one catalog Component?
2. What is the difference between `spec.lifecycle: production`, `environment=production`, and `health=Healthy`?
3. When a descriptor's owner points to an inactive group, what can the directory confirm and what still requires human/workflow decisions?
4. Why should a Git webhook not be treated as the final source of state when events can arrive delayed?
5. If Git HEAD is commit A while production GitOps runs commit B, is that necessarily an error?
6. How do you prevent a failing snapshot from wiping hundreds of entities from the catalog?
7. Why are **field-level** provenance and timestamps needed instead of one entity-wide `updatedAt`?
8. If one workload matches two Components, why must you not automatically pick the first Component?
9. Why is the search index not the right place to fix root metadata?
10. In a golden path workflow, when can you confirm a service is genuinely discoverable in the catalog?
11. Which permissions must remain separate when syncing group memberships vs. displaying deployment details?
12. If a connector reports zero errors yet catalog coverage drops, what else should you inspect?

## Conclusion

Syncing from **Git, identity systems, and deployment platforms** turns the software catalog into a reliable lookup hub for **services, owners, source code, and operational reality**. Achieving this requires clear canonical identities, per-field authoritative sources, provenance, timestamps, conflict handling, and safe fallback behavior when sources lack data or lose connectivity.

In an **Internal Developer Platform**, synchronization pipelines connect the **service catalog with templates, self-service APIs, golden paths, guardrails, resource provisioning, and deployment**. Quality is measured not merely by ingested record count, but by whether developers find the right info, know how trustworthy it is, and complete their work with fewer steps.
