# Identifying Authoritative Data and Interface-Serving Projections

## 1. The Problem: One Service Has Many Truths Across Many Systems

An **Internal Developer Platform (IDP)** is an internal product enabling developers to self-serve services, provision resources, and deploy via **golden paths**. To deliver a unified experience, an IDP commonly displays a service detail page containing owner, repository, documentation, pipeline status, running environments, cost, quotas, and recent operations.

Yet that information **does not come from a single place**:

- **Directory/identity provider** knows which teams a user currently belongs to.
- **Service catalog or Git metadata** knows which team owns a service.
- **Git** stores source code and desired configuration.
- **CI/CD** knows which build or release ran and its result.
- **IaC state/cloud management APIs** provide managed resource addresses and provisioning status.
- **Kubernetes/GitOps** knows applied configurations and workload Ready conditions.
- **Observability** knows error rates, latency, and application status at measurement time.
- **IDP operation store** knows whether a self-service request was accepted, what step it reached, and whether it completed.

If everything is copied into a single `services` table and treated as the **sole source of truth**, the platform may report "Application healthy" while deployments fail, grant permissions to someone who left a team, or create duplicate databases because a catalog record lagged.

This lesson in the **Architecture** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** focuses on two concepts:

1. **Authoritative data (source of truth):** the place responsible for confirming or deciding a specific piece of information within clear scope and time bounds.
2. **Interface-serving projection (read model):** data copied, transformed, aggregated, or indexed from one or more sources so portals, CLIs, and APIs can read it quickly and clearly.

The goal is not to build one giant database holding everything, but to **organize data ownership and synchronization paths** so developers get a consistent experience while each system remains accountable for truth within its domain.

> **Foundational principle:** "Source of truth" is not a blanket label applied to an entire product. You must identify the **authoritative source for each attribute, operation, environment, and point in time**. Projections exist for reading and discovery; they do not automatically become writable authorities or sources for security decisions.

## 2. Distinguishing Authoritative Sources from Projections

### 2.1. Authoritative Data

A source is considered **authoritative** for an attribute when the organization has defined:

- **Who has permission to write and approve** that value?
- **What validation rules** and change lifecycle apply?
- **How to read the latest trustworthy version**?
- **How to audit, correct, and recover** if the source suffers an outage?
- **When multiple places conflict**, which place holds the final decision?

For example: if service owners are managed via metadata files in Git under code review, Git may be the authoritative source for the `owner` field. The catalog importer reads metadata from Git and indexes it for search. Conversely, if an organization allows changing owners via the catalog API and Git only receives exports, then **the catalog write API and its database** may be the authoritative source. You cannot assert Git always wins or catalog always wins without an explicit architectural decision.

### 2.2. Read-Serving Projections

A projection is a **view optimized for a specific user journey**. Examples include:

- A search index for finding services by name, team, domain, or tag.
- A "My Services" list joining metadata with view permissions.
- A service detail page aggregating repository, docs, pipelines, and environments.
- An operation timeline assembled from workflow steps and provider events.
- A deployment status dashboard linking Kubernetes, GitOps, and metrics.
- Quota/cost reports or golden path adoption statistics per team.

Projections may live in **PostgreSQL read tables, materialized views, search engines, caches, or in-memory views**, depending on load and requirements. Technology choice does not change their nature: projections **are built from other sources**, follow refresh rules, and tolerate bounded lag.

### 2.3. Comparing the Two Roles

| Attribute | Authoritative Source | Projection / Read Model |
| --- | --- | --- |
| Purpose | Record/decide a fact within its owned domain | Serve fast, convenient UX queries |
| Writers | Authorized owners, domain APIs, or controllers | Importers, projectors, CDC consumers, indexing jobs |
| Update style | Enforces invariants and business rules | Processes events, periodic syncs, rebuilds |
| Consistency level | Per origin contract | Often eventually consistent or snapshot-based |
| Error remediation | Fix value at the source via proper workflow | Fix pipeline or rebuild from source; never hand-edit as new truth |
| Access control | Per domain data security model | Requires separate authorization/filtering to avoid leaks |
| Usage | Making sensitive context-dependent decisions | Display, search, aggregation, investigation support |
| Recoverability | Per source backups/audits and recovery mechanisms | Can be rebuilt from sources and checkpoints |

**A projection can be accurate as of its last sync yet outdated right now.** Therefore, the UI must understand data freshness, versions, and provenance—especially when displaying rapidly changing state.

## 3. Selecting Authoritative Sources by Data Type

Do not start with a list of "which database is master." Build a table by **concept and attribute**, then assign accountability.

| Data or Attribute | Typical Authoritative Source | Projection in IDP | Rules to Watch |
| --- | --- | --- | --- |
| User active status, group membership | Identity provider/directory | User/team summary for portal | Stale copies must never implicitly grant permissions |
| Service ID, display name, owner, lifecycle | Organization-designated metadata source: Git or catalog write model | Service search index, service detail | Must have one formal ownership-transfer flow |
| Team contact, on-call, escalation | Designated directory/on-call system | Owner card, support links | Do not infer provisioning rights from contact info |
| Template ID, version, input schema | Template registry/versioned source | Form model, template search | Operations must pin selected versions |
| Source code, repository settings | Git provider | Repo link, default branch, commit | Links/index may lag behind Git |
| Build/test results | CI engine | Build badge, run summary | Distinguish commit, artifact, and release |
| Image/binary artifacts | Artifact registry | Immutable artifact digest, provenance link | Do not rely solely on mutable tags |
| IaC configuration | Versioned IaC source | Module/profile summary | Define owners for each resource group |
| IaC state/addresses | IaC state backend | State/run reference, external binding | Never expose raw state containing secrets |
| Cloud resource existence/phase | Cloud provider management API | Database/VM summary, last observed status | Create accepted does not mean resource Ready |
| Kubernetes actual conditions | Kubernetes API/controllers | Workload status, ready replica count | Conditions must match observed generation |
| GitOps desired revision/sync | Git and GitOps controller | Deployment revision and sync summary | `Synced` differs from `Healthy` |
| Operation/request history | IDP operation store | Operation list, timeline, progress view | Operation success differs from runtime health |
| Policy definitions/versions | Administered policy registry | Policy descriptions, action help | Decisions must record policy version |
| Approvals | Designated approval system | Pending approval badge, approver link | Never trust client-submitted `"approved"` flags |
| Quota reservations and usage | Quota ledger/concurrency control | Remaining quota display | Never use stale dashboard counts to reserve slots |
| Incurred costs | Designated billing/cost source | Cost dashboard by owner/project | Billing data normally arrives delayed |
| Service availability/SLO | Monitoring and runtime telemetry sources | Health chart, incident banner | Requires measurement window and metric freshness |

**Never equate IaC state with completely accurate runtime status.** IaC state records managed resource mappings and the results of its runs; live resources can change out-of-band. When determining whether a database is available, inspect authoritative provider status or observability signals built for that purpose.

### 3.1. Example: "Owner" Has Two Distinct Meanings

- **Service owner:** the team accountable for code, operations, and cost, stored in catalog/Git metadata.
- **Developer membership:** whether a user belongs to that team, confirmed by the identity directory.

Both fields may appear on the catalog page, yet their **authority sources differ**. When a developer clicks "Delete team database", the API must verify membership and policy using sufficiently fresh data—never a browser-submitted team name and a day-old synced index.

### 3.2. "Authoritative" Can Shift Along the Journey

For an environment creation action, the **operation store** is authoritative for the progress and result of **that creation run**. For "is the environment healthy right now?", the authority is runtime/cluster observability. For "which image should the environment run?", the authority may be Git desired configuration. All three can report different states **without contradiction**, because they answer **three different questions**.

## 4. Field-Level Ownership Mapping

Many IDPs go wrong by assigning ownership at too coarse an entity level. For instance, a `services` table may store `ownerTeam`, `repositoryUrl`, `lastBuildStatus`, `activeEnvironment`, and `runtimeHealth`. If the entire table is treated as "catalog-owned", it becomes hard to tell which values are manually edited, which are synced, and which are purely observational.

Record metadata at the **field/field-group level**:

| Field on Service Page | Source | Who Writes to Source | Target Freshness/SLA | Projection Update Method |
| --- | --- | --- | --- | --- |
| `serviceId`, `name` | Catalog metadata source | Service owner via review workflow | Upon onboarding/rename | Git event/import |
| `ownerTeam` | Catalog metadata source | Team authorized to transfer ownership | Upon ownership change | Event or rescan |
| `verifiedTeamMembership` | Identity directory | IAM/group admins | Fresh enough for sensitive AuthZ | API lookup or strict TTL cache |
| `repositoryUrl` | Catalog source/Git | Repo owner/importer | After repo creation or move | Git event + reconcile |
| `latestBuildStatus` | CI | Pipeline | Upon run completion | Webhook/poll CI |
| `deployedArtifactDigest` | CD/Git desired config | Release workflow | Per release revision | Git/CD event |
| `observedImageDigest` | Kubernetes | Controller/observer | Per monitoring interval | Watch/poll, timestamp |
| `databaseAvailable` | Database provider API | Provider | Within published read model SLA | Poll/event |
| `currentErrorRate` | Monitoring | Telemetry pipeline | Per measurement window | Metrics query/rollup |
| `operationStatus` | IDP operation store | Workflow | Near real-time for UX | DB read/event projection |

Adding a **field ownership registry** to architecture or documentation helps clarify who edits fields, who approves migrations, who handles mismatched metrics, and how contracts are tested.

### The "Single Authoritative Writer" Principle

For any editable field, pick one primary write path. If a team edits `owner` in the catalog UI while a bot also writes `owner` from Git without a clear sync direction, the two will **overwrite each other**. Multiple clients may exist, provided they go through **the same authoritative API/source or arbitrated change process**.

## 5. Architectural Overview: Write Path, Read Path, and Projections

An IDP can logically separate its **write model** and **read model**. This aligns with **CQRS (Command Query Responsibility Segregation)** without forcing separate databases or separate services.

~~~mermaid
flowchart TB
    Dev["Developer / Portal / CLI"] --> Command["Self-service command API"]
    Dev --> Read["Catalog / dashboard query API"]
    Command --> Auth["AuthN, AuthZ, policy"]
    Auth --> Ops["IDP operation + desired state"]
    Ops --> Outbox["Durable outbox / event"]
    Outbox --> WF["Workflow / provider adapters"]
    WF --> Git["Git / CI / CD / IaC"]
    WF --> Cloud["Cloud / Kubernetes"]
    Git --> Events["Events, CDC, webhooks, polling"]
    Cloud --> Events
    Ops --> Events
    IdP["Identity directory"] --> Events
    Metadata["Catalog metadata source"] --> Events
    Events --> Projector["Projectors + schema mapping + dedup"]
    Projector --> ReadStore["Read tables / search index / cache"]
    ReadStore --> Read
    Read --> Dev
    Observability["Runtime telemetry"] --> Read
    Read -. "Fresh read for sensitive operation" .-> Auth
~~~

The diagram highlights three points:

1. **Command path** passes through authentication, policy, and **authoritative write sources**, never writing directly to a search index as if it were a business database.
2. **Projection pipeline** consumes external events/sources to build one or more read models.
3. **Query path** uses read models for fast responses; for risky decisions, the backend re-reads authoritative sources or uses properly designed reservations/transactions.

The arrow from query API to observability illustrates **combining read models with live queries**. Not everything needs pre-indexing; fast-changing or stale-sensitive data can be fetched on demand with clear timeouts and degraded UX.

### 5.1. Separating Read Paths Does Not Mean Eventual Consistency Everywhere

The IDP can use strong consistency for **operation creation**, **quota reservation**, **idempotency**, and sensitive owner updates in write stores. Search-page projections can accept eventual consistency. Consistency levels depend on **use cases and invariants**, not technology alone.

## 6. Designing Projections Around User Journeys

A good read model starts from concrete developer questions rather than blindly mirroring authoritative entities.

### 6.1. Search Index: Fast Service Discovery

A search projection may include `serviceId`, `displayName`, aliases, owner, domain, tags, lifecycle, repository link, and docs link. Fields are normalized for full-text search, filtering, autocomplete, and faceting.

**Never** place access tokens, cloud database connection strings, Terraform state, or full logs into search indexes. Search data may be visible to broader audiences than source databases, so classify data carefully.

### 6.2. Service Detail: Aggregating Multi-Source Data

A detail page can show:

| UI Block | Origin | How to Render When Data Is Missing |
| --- | --- | --- |
| Name, description, owner | Catalog metadata source | Metadata not found; show remediation link |
| Repository, docs, runbook | Git/catalog | Link unverified or sync pending |
| Latest build | CI | No builds yet / syncing / CI unavailable |
| Staging deployment | GitOps/Kubernetes | Applying revision / error / not yet observed |
| Database resources | Cloud inventory/IaC bindings | `Pending`, `Ready`, `Unknown`, or not managed |
| SLO and error rate | Observability | Data expired; do not assert `Healthy` |
| Recent self-service actions | IDP operation store | No operations or unauthorized to view |

Notably, **`Unknown` is not `False`**. When Kubernetes/CI is unreachable, never turn an unknown state into "app is down" or "no deployment exists."

### 6.3. "My Services": Identity-Aware Projection

A "My Services" list may combine `ownerTeam` from the catalog, team membership from the directory, and service ACLs. Still, distinguish:

- **UX suggestion list:** can use projections/cached membership with advertised freshness.
- **Viewing sensitive metadata and running actions:** must be verified by the backend against policy and current permissions, never relying solely on appearing in the list.
- **Recently revoked accounts:** authorization must use invalidation/TTL strategies or query the authority directly rather than relying on an old read index.

### 6.4. Operation Timeline: Event-Based Projection

One action might trigger repository creation, IaC apply, GitOps sync, smoke tests, and catalog registration. Developers do not need thousands of log lines, yet they need a **clear timeline**, e.g.:

- 10:00: API accepted request.
- 10:00: Policy permitted and quota reserved.
- 10:01: Git repository ready.
- 10:02: Database still provisioning.
- 10:04: Database available.
- 10:06: GitOps applied revision.
- 10:07: Smoke test passed.
- 10:07: Operation completed.

The **operation store** is authoritative for workflow history. A UI projection can sort steps and attach links; never conclude "succeeded" solely because a final event arrived from a provider.

## 7. Data Models for Sources and Projections

Designing two distinct schemas clarifies responsibilities.

### 7.1. Authoritative Metadata Record

Example of a logical entity whose ownership is defined at the metadata source:

~~~yaml
# Illustrative service metadata; not a mandatory schema.
apiVersion: idp.example.internal/v1
kind: Service
metadata:
  id: payments/billing-api
  revision: metadata-42
spec:
  name: billing-api
  ownerTeam: payments
  system: payment-platform
  lifecycle: production
  repository: https://git.example.internal/payments/billing-api
  documentation: https://docs.example.internal/payments/billing-api
~~~

The organization must define **who can edit fields** and which revisions update. If Git manages metadata, the revision can be a commit SHA or mapped version; there is no need to invent a distributed transaction spanning Git and the catalog.

### 7.2. Service Detail Projection with Field Provenance

~~~json
{
  "serviceId": "payments/billing-api",
  "projectionSchemaVersion": 3,
  "indexedAt": "2026-12-01T03:10:00Z",
  "metadata": {
    "name": "billing-api",
    "ownerTeam": "payments",
    "lifecycle": "production",
    "source": "catalog-metadata",
    "sourceRevision": "metadata-42",
    "observedAt": "2026-12-01T03:08:00Z"
  },
  "build": {
    "status": "PASSED",
    "commitSha": "commit-a1b2",
    "source": "ci",
    "sourceRunId": "build-603",
    "observedAt": "2026-12-01T03:09:00Z"
  },
  "deployment": {
    "desiredRevision": "git-c914",
    "observedRevision": "git-c913",
    "phase": "RECONCILING",
    "source": "gitops",
    "observedAt": "2026-12-01T03:09:40Z"
  },
  "runtimeHealth": {
    "phase": "UNKNOWN",
    "source": "monitoring",
    "observedAt": null,
    "reason": "NO_RECENT_DATA"
  }
}
~~~

This is an **illustrative** schema. Fields explaining data freshness include:

- **`source`:** where the data originated, not just which API returned it.
- **`sourceRevision`:** which version of the source record.
- **`observedAt`:** when the source or observer checked actual conditions.
- **`indexedAt`:** when the projection was written or built.
- **`projectionSchemaVersion`:** which read-model schema built this record.
- **`phase`/`condition`:** normalized state distinguishing `Unknown` from `Ready`/`Failed`.

Note: **a recent `indexedAt` does not guarantee a recent `observedAt`.** A projector replaying an old event will still stamp the current `indexedAt`. The UI must use actual observation timestamps and source revisions when displaying freshness.

### 7.3. Simple Schema for Field-Level Provenance

Provenance can be separated from content with a structure like:

~~~sql
-- Illustrative DDL for metadata lineage; not a complete production schema.
CREATE TABLE projection_field_lineage (
    service_id            TEXT NOT NULL,
    field_path            TEXT NOT NULL,
    source_system         TEXT NOT NULL,
    source_entity_id      TEXT NOT NULL,
    source_revision       TEXT,
    source_observed_at    TIMESTAMP,
    projected_at          TIMESTAMP NOT NULL,
    projector_version     TEXT NOT NULL,
    PRIMARY KEY (service_id, field_path)
);
~~~

Not every field needs its own SQL row. Smaller systems can store provenance per group (metadata, build, deployment, health), as long as it remains traceable which source is authoritative.

## 8. Projection Mechanisms: Events, CDC, Polling, and Snapshots

### 8.1. Events and Webhooks

Sources emit events when metadata changes, CI runs finish, deployments change phases, or operations update. Projectors consume events and update read models.

**Strengths:** low update latency, less polling. **Risks:** duplicate, late, out-of-order, or lost events during integration outages. Therefore, events are often **signals to sync**, not always final authoritative proof to write state.

### 8.2. Change Data Capture (CDC)

CDC reads committed changes from a source database log and streams them into events/read models. Useful when syncing write stores to search indexes and supported by the source.

**Note:** CDC does not bypass authorization or schema contracts. Do not let IDP consumers read arbitrary internal databases while bypassing owners, data-protection policies, and schema compatibility.

### 8.3. Transactional Outbox

When the IDP writes an operation and needs to emit an event for projectors, a gap exists: the database committed, but the message was not sent. One solution writes the **operation and outbox event in the same transaction**, then a dispatcher publishes the event.

- Guarantees operations do not "lose their publish signal" if the API crashes mid-flight.
- Does not by itself guarantee single consumption.
- Projectors must deduplicate and tolerate retries.

### 8.4. Polling / Periodic Sync

For providers with only read APIs or unreliable webhooks, sync jobs scan changes by timestamp/cursor or sync periodic snapshots. Required controls:

- Per-provider rate limits and retry/backoff.
- Pagination and incremental cursors/checkpoints.
- Access control and data-volume caps.
- Handling deleted resources.
- Bounded maximum sync durations.

### 8.5. Full Snapshots and Rebuilds

Search indexes can corrupt or projection schemas change. You need the ability to **rebuild read models from authoritative sources** and reconcile against current data, rather than treating the index as the sole copy.

| Mechanism | When to Use | Considerations |
| --- | --- | --- |
| Domain events/webhooks | Metadata/operations change frequently | Dedup, ordering, missed events |
| CDC | Replicating write-model changes | Schema evolution, privacy, retention |
| Polling | Provider lacks reliable events | Freshness and API quotas |
| Reconciliation scan | Fix drift between read model and authority | Detects orphans, missing, stale records |
| Full snapshot rebuild | Migrations or index corruption | Processing resources, versioning/cutover, atomic alias swap |

In practice, systems often combine **events for fast updates + periodic reconcile/snapshots to heal missed events**.

## 9. Handling Duplicate, Late, and Out-of-Order Events

In distributed systems, never assume "the last event received is the newest." Suppose CI runs build `100` (`FAILED`) and build `101` (`PASSED`), and webhook `101` arrives before webhook `100`. If the projector uses last-write-wins based on **arrival time**, the service page displays `FAILED` even though the newer run passed.

Explicitly define:

1. **Aggregate key:** which service, environment, pipeline, or operation does the event belong to?
2. **Version/sequence:** does the source provide run numbers, revisions, commits, `updatedAt`, or event sequences?
3. **Update preconditions:** accept only newer source records, or the same version with valid supplemental data.
4. **Duplicate detection:** event ID or composite `source + entity + revision/sequence`.
5. **Out-of-order handling:** buffer events, compare versions, or re-query the source to verify.
6. **Deletion semantics:** tombstones and delete versions so old events cannot resurrect deleted entities.
7. **Recovery:** on gaps or uncertainty, run a resync against the authoritative API.

~~~mermaid
sequenceDiagram
    participant Source as CI / Git / Provider
    participant Bus as Event bus / webhook
    participant Projector as Projection worker
    participant Index as Read model
    participant Read as IDP query API

    Source->>Bus: Event run 101 PASSED
    Bus->>Projector: run 101
    Projector->>Index: Upsert if source version newer
    Source->>Bus: Delayed event run 100 FAILED
    Bus->>Projector: run 100
    Projector->>Index: Reject older version
    Read->>Index: Query latest build
    Index-->>Read: run 101 PASSED + observedAt
~~~

**One nuance:** a higher run number does not always mean "currently deployed to production." A new CI build and a running release can belong to two distinct state streams. Do not collapse all events into one `latestStatus` field; keep keys for **`service + branch/commit + pipeline kind`** and, where needed, **`environment + deployment revision`**.

## 10. Consistency and Freshness: Choosing Based on Action Risk

Not every UI needs live reads on every field. Yet certain decisions are unsafe when based on stale data.

### 10.1. Common Consistency Levels

- **Strong / read-after-write within write model:** suitable for recording operations, reserving quotas, transactional owner transfers, or updating idempotency records.
- **Eventual consistency:** suitable for search indexes, service lists, onboarding stats, and some dashboards.
- **Bounded staleness:** the system commits to or monitors that replicas do not lag beyond a defined threshold.
- **Version/cut snapshot consistency:** a page/report reads data at a consistent revision or watermark, avoiding mixing incompatible versions.
- **Live read with timeout:** queries provider/authority when users need fresh state, with fallbacks and `Unknown` display when unverifiable.

Choose levels based on **the consequence of stale data**, not a blanket desire for every screen to be "real-time."

### 10.2. Read Source Selection Matrix per Action

| Action | Can Use Projection? | What Extra Checks Are Needed? |
| --- | --- | --- |
| Search service by name/tag | Yes | Read permission filtering, freshness indicator when needed |
| View docs and runbooks | Yes | Policy-scoped links; staleness tolerable |
| View latest build | Yes | Run/commit version and `observedAt` |
| View deployment health | Yes if freshness suffices | If stale, show `Unknown` or live fetch with timeout |
| Provision staging database | Not solely from catalog | AuthZ, atomic quota reservation, provider/resource lookup |
| Change owner team | Never write to index | Go through authoritative write API, versions/approvals |
| Delete production environment | Never use projection as sole proof | Verify permissions, retention, external resource IDs, and current state |
| Approve sensitive change | Never rely on expired membership cache | Recheck identity/approval/policy per rules |
| Estimate reference costs | Yes | Mark billing cycle and reporting lag |
| Track newly created operation | Read from operation source or read-your-writes | Never 404 just because projector has not run |

### 10.3. Read-Your-Writes for Self-Service Experience

A common UX bug: developer submits POST to create a service, API returns **`202 Accepted`**, portal immediately redirects to the search page, yet the service isn't listed because the search projector lags. Users think the action failed and click "Create" again.

Solution:

1. API returns **`operationId`** and status URL right after writing the operation.
2. Portal navigates to the **authoritative operation page**, independent of instant search index updates.
3. Show temporary metadata from the operation with status "Registering in catalog."
4. Once the catalog holds the entity with matching ID/revision, the portal links to the service detail page.
5. If sync errors occur, keep the operation and progress; never recreate resources to "fix" indexing.

**Read-your-writes** can be delivered by reading the write store directly, optimistic UI marked pending, or consistency tokens, while always separating **persisted intent** from **resource Ready**.

## 11. Source Revisions, Watermarks, and Staleness Indicators

### 11.1. A Single Timestamp Is Insufficient

At least three timestamps exist:

- **Source `updatedAt`/`observedAt`:** when the source changed or verified actual conditions.
- **Event `receivedAt`:** when the projector received the signal.
- **Projection `indexedAt`:** when the read model was written or built.

If an old event replays today, `indexedAt` is brand new while the state is obsolete. You need the **source's version/revision and last observed time**.

### 11.2. Pipeline Watermarks

Each source partition or aggregate can maintain a **watermark**: sequence number, commit offset, or last successfully processed cursor. For key-ordered events, projectors can ensure updates never move backward.

Example projector status record:

~~~json
{
  "projection": "service-search-v3",
  "source": "catalog-metadata",
  "partition": "payments",
  "lastAppliedRevision": "metadata-42",
  "lastSuccessfulSyncAt": "2026-12-01T03:10:00Z",
  "hasDetectedGap": false,
  "projectionSchemaVersion": 3
}
~~~

If a provider lacks meaningful sequences or clocks across sources drift, never compare timestamps across systems blindly. Use **the source's own ETag/version**, or perform a full refresh swapping snapshots with IDP-generated versions.

### 11.3. Presenting Staleness to Users

A helpful UI distinguishes:

- **Ready:** data verified sufficiently fresh per criteria and matching desired revision.
- **Reconciling:** desired and observed revisions do not match yet, or provisioning is still running.
- **Degraded:** source confirmed an error/degradation.
- **Stale:** record exists but exceeds expected refresh window.
- **Unknown:** no recent evidence or source unreachable.
- **Not configured:** service has not declared the corresponding resource.

Examples:

| Display | Honest Meaning |
| --- | --- |
| "Deployment Ready, updated 20 seconds ago" | Recent evidence from health source |
| "Applying revision 72 (observed revision 71)" | Not yet converged |
| "Status unverified — last data 15 minutes ago" | Insufficient current info |
| "No production environment declared" | Missing desired resource, not runtime down |
| "Operation completed at 10:00; runtime currently Degraded" | Request history differs from current health |

Time thresholds should only be advertised once measured and operationally achievable.

## 12. Conflicting Sources of Truth: Classify the Dispute Before Resolving

Some conflicts are real write collisions, while others look different simply because they answer different questions.

### 12.1. Multi-Writer Conflicts

For instance, `ownerTeam` in Git is `payments` while the catalog UI just updated it to `finance`. If both can write without precedence rules, sync jobs overwrite each other back and forth.

**Fix:** establish an authoritative write path, `expectedRevision`, and migration routing all owner changes through one approved write path.

### 12.2. Projection Lag Discrepancies

Git metadata changed owner to `finance`, while the search index still shows `payments`. This is **replication lag**, not two co-equal authorities.

**Fix:** projectors update by revision, surface freshness, alert if lag exceeds thresholds, and never use stale indexes for permission decisions.

### 12.3. Desired State vs. Observed State

GitOps desired image is a new version, while the Kubernetes workload runs an older one. This is **ongoing reconciliation** or a convergence failure, not a metadata conflict requiring "picking a winning record."

**Fix:** display both desired revision and observed revision, conditions, and causes; never edit the catalog page to hide drift.

### 12.4. Operation History vs. Runtime Health

Service creation succeeded yesterday; today the service has a high error rate. Both records can be accurate because **their timestamps and concepts differ**.

**Fix:** separate operation history pages from runtime status widgets, linking them via deployment/resource references.

### 12.5. Resolving True Conflicts

An arbitration policy should specify:

1. **Field owner** and authoritative write API.
2. **`expectedRevision`** or compare-and-swap to prevent lost updates.
3. **Reconciliation rules** when multiple sources legitimately contribute (e.g., costs across accounts): that is aggregation, not overwriting.
4. **Change history**, actor, reason, timestamp, and approval.
5. **Source remediation workflow**, followed by projection rebuild; never treat symptoms by hand-patching the index.

Never use "last updated record wins" when timestamps come from unsynchronized clocks or the newer record lacks authority.

## 13. Read Data Security: Projections Must Preserve Authorization Boundaries

Projections often aggregate multiple sources. One record may combine internal-public fields, owner-only fields, and sensitive fields restricted to platform on-call.

### 13.1. Enforce Read Authorization in the Query API

- Verify callers when querying the read API, not just on portal page load.
- Apply **row-level/field-level filtering** by team, role, environment, and classification.
- Watch out for search snippets, autocomplete, facet counts, exports, and logs, which can leak data even when detail pages are blocked.
- Never treat appearing in a cached team projection as sole proof to unlock sensitive resources.
- Never send the entire projection to the browser and hide unauthorized fields only via JavaScript.

For instance, someone may view a service's name, description, and internal public docs, yet not its database external IDs, detailed policy rules, or admin console URLs.

### 13.2. Avoid Indexing Secrets

**Never store** in catalog/search projections:

- Access tokens, API keys, kubeconfigs, private keys.
- Database passwords or credential-bearing connection strings.
- Raw Terraform state that may contain sensitive values.
- Log contents containing customer data or secrets.
- Full HR/user directory fields unnecessary for finding services.

Instead, store **references** to secret managers, provider consoles, or logs guarded by target-system authorization. Even URLs can be sensitive if they carry signed tokens or temporary access query strings.

### 13.3. Deletions and Revoked Access

Suppose a developer leaves the `payments` team. The identity directory removes membership, while a "my services" projection stays cached until the next day.

- The UI may show a stale list if design tolerates bounded staleness; make this behavior explicit.
- Action APIs must **reject** requests once the user loses rights in the authoritative auth source.
- Issued signed links/tokens must have expirations and revocation mechanisms where required.
- When an entity is deleted, projectors must handle tombstones, deindexing, and retention so unauthorized data is no longer displayed.

Projection lag must never serve as an excuse to bypass authorization.

## 14. End-to-End Flow: From Creating a Service to Portal Display

### 14.1. Context

A developer in team **`payments`** creates service **`billing-api`** on staging. The golden path sets up a repository, CI pipeline, PostgreSQL, and Kubernetes deployment. While the workflow runs, the portal must display reliable progress, while the service catalog indexes the service for search.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant API as IDP Command API
    participant Operation as Authoritative operation store
    participant WF as Workflow / adapters
    participant Git as Git metadata source
    participant CI as CI / CD
    participant Cloud as Cloud / Kubernetes
    participant Events as Event / CDC / polling
    participant Projector as Projector
    participant Read as Service read model
    participant Query as IDP Query API

    Dev->>API: Create billing-api staging
    API->>Operation: Persist operation + desired inputs
    API-->>Dev: 202 + operationId
    Operation-->>WF: Durable trigger
    WF->>Git: Create repo and service metadata
    Git-->>WF: Repo ID + metadata revision
    WF->>CI: Build and deploy
    CI-->>WF: Build / release run ID
    WF->>Cloud: Ensure DB and workload
    Cloud-->>WF: External IDs + conditions
    WF->>Operation: Update steps and completion evidence
    Git-->>Events: Metadata changed
    CI-->>Events: Build status event
    Cloud-->>Events: Resource status / observed data
    Events->>Projector: Consume, deduplicate, verify versions
    Projector->>Read: Upsert service detail and search
    Dev->>Query: Search billing-api
    Query->>Read: Read projection with ACL filtering
    Read-->>Query: Metadata + provenance + freshness
    Query-->>Dev: Search/detail result
    Dev->>API: GET /operations/{id}
    API->>Operation: Read authoritative operation
    Operation-->>API: Progress / result
    API-->>Dev: Operation status
~~~

**Important:** developers can look up operations **even before** the entity appears in the search index. If the query model lags, the portal should show "registering in catalog" rather than "service does not exist."

### 14.2. Asynchronous Update Timeline

| Illustrative Time | Event | Source of Truth | What Portal Should Show |
| --- | --- | --- | --- |
| T+0 | API accepts request | Operation store | Operation `PENDING` |
| T+10s | Repo created | Git | Repo ready; catalog may not have indexed yet |
| T+30s | Database provisioning | Cloud API | Resource `PROVISIONING` |
| T+1m | CI build passes | CI | Build result by commit |
| T+3m | Database available | Cloud API | DB Ready per `observedAt` |
| T+4m | Deployment not yet Ready | Kubernetes/GitOps | `Reconciling`/`Degraded` per conditions |
| T+5m | Workload Ready, smoke test passes | Observer + operation | Operation `SUCCEEDED` |
| T+5m20s | Search index updates service | Catalog projection | Service appears in search |

Timings are illustrative only, not real SLAs. Notice that **operation success and search visibility do not necessarily coincide**. If product requirements demand search visibility before completion, include that condition in the completion contract and track it explicitly.

## 15. When Projections Go Wrong: Rebuilds, Reconciliation, and Disaster Recovery

A search index or materialized view can drift due to mapping bugs, lost events, consumer outages, schema migrations, or direct source edits.

### 15.1. Separate Fixing the Source from Fixing the Projection

If `ownerTeam` is wrong **at the authoritative source**, fix the source with proper permissions/approval and emit an event. If the source is right yet the index is wrong, fix the projector or rebuild. **Never hand-edit the index** and consider the issue solved; the next sync will overwrite it or corrupt related fields.

### 15.2. Safe Rebuild Procedure

1. Identify the **source and schema version** for the projection to rebuild.
2. Take an authorized snapshot/cursor and record the watermark.
3. Build the **new versioned index/table** alongside the serving one if scale permits.
4. Backfill data from sources in controlled order/partitions.
5. Apply deltas/events emitted after the snapshot using appropriate checkpoints.
6. Verify row/entity counts, sample field mappings, ACLs, tombstones, and freshness.
7. Cut over traffic/queries to the new read model via alias/routing or rollback-capable migration.
8. Monitor errors/lag, keep rollback capability, and clean up the old version per retention.

Do not take down the entire portal just to rebuild a non-critical widget if safe data can still be served or degraded states clearly surfaced.

### 15.3. Reconciliation Catches Missing and Orphan Records

Event-driven sync can miss deletions. Periodic reconciliation compares:

- Service exists at authority but missing in index: **missing projection**.
- Entity remains in index after deletion at source: **stale/orphan projection**.
- Differing owner/version: **mismatch** requiring source lookup.
- Links pointing to decommissioned repos/resources: **dangling references** to classify.

Be careful: a source lookup returning `503` does not mean the entity was deleted. Never bulk-deindex just because a provider is temporarily unreachable; distinguish **authoritative not-found** from **unknown due to query error**.

## 16. Measuring Read Model Accuracy and Freshness

Projection reliability must be measured as a product capability. An index returning fast queries with persistently stale info erodes developer trust.

| Metric | Meaning | Action When Unhealthy |
| --- | --- | --- |
| Source-to-projection lag | Time from source update until read model applies that version | Inspect queues/projectors and event sources |
| Oldest unapplied event age | Oldest event awaiting processing | Alert on backlog or stuck partition |
| Projection freshness | Time since last verified source observation | Flag stale, refresh source |
| Read query latency | p50/p95/p99 query times | Tune indexes/caching/queries |
| Projection error rate | Rate of event mapping/apply failures | Check schema evolution, poison events |
| Rebuild duration | Time to build complete index | Recovery capacity |
| Missing/orphan entity rate | Divergence from authoritative snapshot | Reconciliation, tombstones |
| ACL test failures | Rate of unauthorized access test failures | High-priority security remediation |
| Unknown health proportion | Share of services lacking sufficiently fresh health data | Improve telemetry or UX |
| User-reported incorrect metadata | Tickets about wrong owners/links/statuses | Improve ownership workflows or importers |
| Time-to-service-discoverable | From service creation to appearing in search | Measure onboarding experience |
| Submit-to-ready | From request to verified Ready resources | Measure golden path outcome, separate from index lag |

### 16.1. Journey-Specific SLOs

**Illustrative** examples:

- 99% of owner metadata changes appear in the search index within 2 minutes, with healthy sources and event pipelines.
- 95% of service searches respond within a latency threshold agreed upon by the IDP team.
- A service creation operation appears **immediately** in the status API after `202 Accepted` is returned, even before catalog indexing finishes.
- If runtime health lacks reliable observations for over 60 seconds, the UI flips to **`Unknown`/`Stale`** rather than keeping a `Healthy` badge indefinitely.

Thresholds must derive from operational data and product needs, not arbitrary universal rules.

### 16.2. Distinguish Freshness SLOs from Runtime SLOs

A projection can update instantaneously while the application is down. Conversely, the application can run fine while portal health indicators go stale because the metrics pipeline broke. Both need dedicated dashboards and owners:

- **Data pipeline SLO:** information reflects sources accurately, freshly, and rebuildably.
- **Application runtime SLO:** applications serve requests successfully with proper latency and correctness.

A "Healthy" badge in the catalog is meaningful only when stating **source, measurement window, conditions, and freshness**.

## 17. Testing Correctness, Security, and Schema Evolution

### 17.1. Required Testing Layers

1. **Source contract tests:** schemas and read/write permissions of authoritative sources.
2. **Mapping unit tests:** raw records/events to canonical models, especially missing/null/unknown cases.
3. **Version ordering tests:** duplicate, out-of-order, and delayed events; older revisions never overwrite newer ones.
4. **Deletion/tombstone tests:** deleted entities do not reappear when old events replay.
5. **Read-your-writes tests:** `POST` returns operation ID and `GET` operation works even before the projector runs.
6. **Authorization tests:** search, autocomplete, facet counts, service detail, and exports never leak sensitive fields/rows.
7. **Source outage tests:** UI marks `stale`/`unknown`, never turning `503` into "does not exist."
8. **Rebuild tests:** backfill + deltas + cutover preserve all records and expose no unauthorized data.
9. **Schema evolution tests:** producer adds fields, changes enums, drops fields, or bumps projection versions.
10. **Data quality tests:** missing owners, invalid resource bindings, broken links, and duplicate service IDs.
11. **Concurrency tests:** two concurrent operations changing owner/quota preserve invariants.
12. **Performance tests:** search queries, pagination, index cardinality, and projection throughput at scale.

### 17.2. Commonly Overlooked Failure Matrix

| Scenario | Correct Expectation |
| --- | --- |
| User leaves team while catalog membership cache is stale | Action API never permits based on stale cache |
| Source metadata changed owner, index lagged | Search may lag briefly; policy still queries authority |
| Older CI run event arrives after newer run | Latest build does not regress with clear version semantics |
| Kubernetes provider times out | Health shows `Unknown`/`Stale`, never defaults to `Healthy` |
| Newly created operation lacks catalog entity yet | Status API still serves the operation |
| Service delete event arrives before older update | Tombstone prevents entity resurrection |
| Read model version changes mid-rebuild | Queries never mix incompatible schemas |
| Search index contains another team's objects | Authorization checks and filters fields/rows |
| Provider returns `503` during inventory reconcile | Do not assume all resources were deleted |
| IaC state lists resource, cloud inventory unsynced | Show reconciliation-needed status; do not auto-duplicate |
| Query API caches previously terminal operation record | Operation endpoint uses appropriate consistency source/policy |
| Billing dashboard updates slowly | Show billing period and lag; never label numbers "real-time cost" |

## 18. Scale-Appropriate Implementation Patterns: Start Simple, Then Expand

### 18.1. MVP Stage

A small IDP does not need complex CQRS infrastructure on day one. It can use:

- **One write API + database** for operations, template selections, and IDP-owned metadata.
- **One clear service metadata source**, such as Git, a catalog write model, or an internal service.
- **One projector worker** syncing metadata into read tables/search indexes.
- **One query API** returning permission-filtered data with freshness.
- **Live lookups with timeouts** for time-sensitive states like Kubernetes Ready.
- **Periodic reconciliation jobs** fixing missing/orphan records.
- **Simple field ownership registry** preventing anyone from mistakenly editing projections as authoritative sources.

With few services, even a read-model table inside the same database as the operation store may suffice. **Separating logical ownership matters more than premature physical infrastructure separation.**

### 18.2. Scaling Across Teams, Environments, and Regions

Additional components may become necessary:

- Dedicated search engine handling high-volume full-text, filters, and facets.
- Per-source projectors (Git, CI, Kubernetes, cloud, metrics) with isolated error handling.
- Event/CDC pipelines with partitions, offsets, checkpoints, retries, and dead-letter queues.
- Bounded staleness SLOs per field/resource class.
- Environment/region-scoped views preserving canonical service IDs.
- Read-model versioning, blue-green index cutovers, and automated rebuilds.
- Row/field-level security integrated with policy/identity systems.
- Clear lineage/provenance to debug corrupted data.
- Data quality reporting and self-service paths to fix metadata at the source.
- Protections against event storms and consumer overload.

**Avoid unbounded fan-out** on every service page request: if the query API synchronously calls 12 external systems, a single slow provider makes the UI unusable. Precompute projections for stable fields, lazy-load widgets needing live data, and apply timeouts/fallbacks by criticality.

## 19. Architecture Exercise: Designing a "Service 360" Page

**Context:** A company has 200 services across 25 teams. The IDP needs a **Service 360** page showing owner, repository, latest build, staging/production deployments, PostgreSQL bindings, health/SLO, month-to-date cost, and recent operations. Users can search by team, tag, or lifecycle and click **Create New Environment** directly from the page.

### 19.1. Tasks

1. Build a **field ownership matrix**: authoritative sources for owner, membership, build, image, GitOps revision, observed state, database resource, cost, and operations.
2. Diagram the **command path** for creating an environment and **query path** for Service 360, separating write and read models appropriately.
3. Design at least three projections: search index, service detail, and operation timeline. Which fields, sources, and acceptable staleness apply to each?
4. Choose **events/webhooks, CDC, polling, or snapshots** per source. Explain handling sources without events.
5. Define schemas storing **`sourceRevision`, `sourceObservedAt`, `indexedAt`, `projectionSchemaVersion`, and `lastSuccessfulSyncAt`**.
6. Handle CI run 102 arriving before run 101, and a delete event arriving before an older update event.
7. Design UX when a developer just created a service but the search index does not list it yet.
8. Authorize the service page by team; prevent sensitive data leakage in search snippets, facet counts, and exports.
9. Design **rebuild/cutover** for the search index when bumping schema version from 2 to 3.
10. Pick at least four projection reliability metrics and two developer experience metrics.

### 19.2. Solution Hints

A sound design:

- **Service owner** comes from Git/catalog metadata source; **membership** from directory; **build** from CI; **desired deployment** from Git; **actual deployment** from Kubernetes/GitOps; **operations** from IDP operation store; **cost** from billing source.
- Projectors use source revisions/event IDs to update **search index** and **service detail read model**. Periodic reconciliation guards against lost events.
- Query API enforces authorization before returning sensitive fields; privileged actions like deleting a database **recheck authority and policy** rather than trusting cached views.
- The operation page reads the authoritative operation store immediately after `202`. Catalog can show "syncing."
- CI events update by **run sequence within pipeline/branch scope**; delete events carry tombstones/versions so stale updates never resurrect entities.
- Runtime health carries `observedAt` and staleness thresholds; if metrics pipelines break, display `Unknown` rather than keeping `Healthy` forever.
- Rebuilds create index v3 in parallel, backfill from sources, apply deltas from checkpoints, validate ACLs/data quality, and atomically swap aliases.
- Measure source-to-projection lag, missing/orphan records, read latency, stale health proportion, time-to-discoverable, and tickets about inaccurate metadata.

## 20. IDP Data Architecture Review Checklist

Before shipping a new read model to the portal, ask:

1. **Data meaning:** does this field describe intent, operation history, or current reality?
2. **Authority:** which system and team hold write/decision authority for this value?
3. **Ownership granularity:** are boundaries set by entity or by field/field group?
4. **Source revision:** is there a version/ETag/commit/generation to identify newer data?
5. **Projection schema:** does the query model serve a clear UX goal without blindly copying data?
6. **Write path:** do create/update/delete commands hit authoritative APIs rather than writing straight to indexes?
7. **Freshness:** do fields include `observedAt`, `indexedAt`, sync watermarks, and appropriate SLOs?
8. **Consistency:** do permission/quota/deletion actions avoid relying on stale data?
9. **Event handling:** are dedup, ordering, tombstones, replay, and lost-event recovery designed?
10. **Security:** are row/field filtering, search snippets/facets/exports, secrets, and privacy checked?
11. **Failure semantics:** are `Unknown`, `Stale`, `Not Found`, `Degraded`, and `Ready` distinguished?
12. **Read-your-writes:** can users see their operations even when the catalog index lags?
13. **Rebuild:** is there a source to rebuild projections plus cutover/rollback procedures?
14. **Observability:** are there dashboards for lag, missing/orphan records, error rates, ACL failures, and data quality?
15. **DevEx:** does the read model help developers find the right service, identify owners, and know next actions?
16. **Governance:** when adding fields or changing authority, who approves and notifies producers/consumers?

## 21. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, authoritative data and interface-serving projections carry distinct responsibilities. **Authoritative sources** define who may change a value and what evidence is trustworthy; **projections** join, index, and present data from multiple sources so the service catalog, self-service API, and developer portal remain fast and intuitive.

A sound data architecture does not force every piece of information into one database. Instead, **define authority by field and purpose → use stable identifiers and versions → separate command paths and query paths → build projections with provenance and freshness → guard against duplicate or late events → authorize read data → monitor, reconcile, and rebuild when drifted**.

As a result, developers can discover services, use golden paths, track resources, and self-serve deployments with a consistent experience, while the platform team knows **which values to trust, which may lag, and when to re-verify before taking critical actions**.
