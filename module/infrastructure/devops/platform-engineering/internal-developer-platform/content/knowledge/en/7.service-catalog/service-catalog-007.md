# Handling Duplicate Records, Missing Owners, and Stale Information

## Learning Objectives

After this lesson, you will be able to:

1. Identify different types of **duplicate records**, **missing or invalid owners**, and **stale metadata** in a software catalog.
2. Design workflows to detect, verify, and merge duplicate entities without losing source code links, relationships, docs, or necessary history.
3. Build processes to confirm and transfer **service ownership** when the catalog lacks an owner, has a broken group reference, or points to a disbanded group.
4. Measure and manage **per-field data freshness**, distinguishing unchanged valid data from unsyncable data.
5. Embed data hygiene mechanisms into the Internal Developer Platform (IDP) lifecycle, including self-service, guardrails, operations, and developer experience metrics.

## 1. Why Data Quality Determines Service Catalog Value

A software catalog can list hundreds of services and still fail to help developers work effectively:

- Searching **checkout-api** returns three records with the same name, leaving users unsure which is the active production service.
- An API suffers an outage, yet the service page shows **owner: unknown** or points to a disbanded group; nobody is accountable.
- Dashboards, repositories, and runbooks point to old URLs; users waste time clicking dead links.
- Deployment status still shows **Healthy** from a sync hours ago, misleading readers into thinking it is current.
- `dependsOn` relationships point to deleted entities, producing incomplete or wrong change impact analysis.

These problems directly undermine **discoverability and system comprehension**. The more a catalog is used in onboarding, incident response, API changes, and resource self-service, the more severe the consequences of bad data become.

This lesson belongs to the **Service Catalog** chapter of **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. In this module, the **Internal Developer Platform is an internal product** enabling developers to create services, provision resources, and deploy via golden paths with self-service APIs, guardrails, and operational mechanisms. Catalog quality is part of product UX: developers must be able to **trust the information**, find the right contacts, and know how to fix wrong data.

**Principle:** metadata hygiene is an **ongoing operational loop**, not a one-time data-entry campaign. Git, identity systems, CI/CD, cloud, and Kubernetes continue changing right after the catalog is built.

## 2. Three Problem Categories and Scenarios to Distinguish

| Category | Symptom | Likely Causes | Risk |
|---|---|---|---|
| **Duplicate entities** | Two records point to the same logical component | Two ingestion providers, manual import overlapping discovery, repo rename | Noisy search; split ownership and relations |
| **Same name, distinct entities** | Two services share a name across namespaces | Different teams/scopes or different entity kinds | Incorrect merge erases system boundaries |
| **Missing owner** | Owner field blank or undeclared | Legacy onboarding, template missing parameter | No clear support contact |
| **Invalid owner** | Ref points to missing or disabled group | Org restructure, wrong namespace, group rename | Hard to hand over accountability |
| **Unconfirmed owner** | Group exists but has not accepted service | Auto-assigned from repo/permissions | Creates false sense of security |
| **Stale info** | Repo URL or runbook moved | Renames, missing sync, or unmaintained | Navigation fails |
| **Stale status** | Health or revision past observation SLA | Connector lost auth, rate limited, polling stopped | Mistaking old data for live runtime state |
| **Stale relationships** | API/dependency points to retired entity | Missing deprecation workflow, identity change | Inaccurate blast-radius estimates |

Crucially, **classify before acting**:

- Two entities sharing a name is **insufficient** to prove a logical duplicate.
- A group existing in the directory is **insufficient** to prove it accepted ownership.
- Metadata unchanged for a long time is **not automatically wrong**: a stable service description can remain valid for years.
- A failing source **does not mean** the objects it previously reported have been deleted.

The system must explicitly represent **unknown, unverified, stale, and conflict** states rather than paper over gaps with guesses.

## 3. Data Foundation: Canonical Identity and Authoritative Sources

Before deduplicating or resolving owners, agree on **what one catalog record represents**.

### 3.1. A Component's Identity Is Not Its Repo URL or Workload Name

Examples:

- Repository **commerce-services** holds two applications **checkout-api** and **pricing-worker**: two distinct Components are likely needed.
- Component **checkout-api** has Deployments in dev, staging, and production: typically still one logical Component.
- Repository **checkout-api** moves from an old Git org to a new one: a URL change does not necessarily change Component identity.
- Two teams both have a service named **gateway**: namespaces or ID conventions are needed to avoid collisions.

In the Backstage model, full entity references follow:

~~~text
kind:namespace/name

component:default/checkout-api
component:payments/gateway
component:commerce/gateway
group:default/checkout-team
resource:default/orders-db
~~~

An identifier **kind + namespace + name** distinguishes entities inside the catalog. Even when two sources emit the same ref, verify whether they truly describe the same object or are colliding on identity.

### 3.2. Source of Truth per Field

| Data | Candidate Authoritative Source | Cross-Check Signals |
|---|---|---|
| Canonical Component ID | Platform-defined registry/catalog contract | Repo path, application mapping, aliases |
| Description, tags, logical lifecycle | Owner-reviewed descriptor in Git | Docs, owner reviews |
| Designated owner | Descriptor and ownership confirmation workflow | Directory, on-call, and CODEOWNERS |
| Group existence, active state | Identity provider/directory | Org management groups |
| Repository URL and default branch | SCM provider | Descriptor links, redirects |
| Deployment and observed revision | GitOps, CI/CD, Kubernetes per their semantics | Artifact registry, telemetry |
| Runbook and API docs | Docs-as-code or official docs source | Link checker, owner reviews |
| Service–resource relations | Declarations, IaC, and discovery with provenance | Telemetry or owner attestation |

There is no single **authoritative source for every field**. Git may be right about the owner declared in the descriptor; the directory is right about whether the group is active; the deployment controller is right about observed state at a point in time. When they conflict, do not let the newest timestamp blindly overwrite everything.

### 3.3. Provenance and Confidence

For every key field or link, the catalog should know:

- **source:** whether data came from descriptor, directory, SCM, CI/CD, or another source.
- **sourceRecordId:** identifying key in the origin record.
- **sourceRevision:** commit SHA, version/cursor, or equivalent change marker.
- **observedAt:** when the source observed the state.
- **syncedAt:** when ingestion stored/received the data.
- **verifiedBy / verifiedAt:** who or what process confirmed it, if applicable.
- **qualityState:** valid, disputed, needs verification, stale, or unknown.

This is a **recommended data-quality model**, not necessarily standard fields in an out-of-the-box Backstage installation. It can reside in a catalog ingestion/quality service or a dedicated plugin.

## 4. Detecting Duplicates: More Than Comparing Names

Examine this result list:

| Entity | Source | Repo/Workload | Owner |
|---|---|---|---|
| `component:default/checkout-api` | Git descriptor | `example-org/commerce-services/services/checkout` | `checkout-team` |
| `component:default/checkout-service` | Kubernetes discovery | Deployment `checkout-api` in production | `commerce-team` |
| `component:legacy/checkout-api` | Manual import | Old repo `example-org/checkout-api` | `old-team` |
| `component:payments/gateway` | Git descriptor | `payments/gateway` | `payments-team` |
| `component:commerce/gateway` | Git descriptor | `commerce/gateway` | `commerce-team` |

The first three rows **might** represent the same logical component undergoing repo/owner migration, or they might include a separate workload or retired version. The two `gateway` rows merely share a name and are almost certainly **two distinct components** that must remain separate if their scopes are independent.

### 4.1. Common Causes of Duplicates

1. **Two sources ingest the same object:** catalog-as-code and auto-discovery both register a service without source precedence rules.
2. **Repo renamed/moved:** the new name spawns a new entity while the old record lingers.
3. **Monorepo:** a tool auto-creates one Component per repo while teams register multiple child Components.
4. **Misconfigured deployment mapping:** every Pod, replica, or environment workload turns into its own logical Component.
5. **Namespace/canonical ID change:** the old record wasn't retired when the new one appeared.
6. **Non-idempotent retries or ingestion:** reprocessing the same payload produces redundant records/relations.
7. **Genuinely distinct objects:** two services share a display name; this is a **name collision**, not necessarily a duplicate.

### 4.2. Three Match Confidence Tiers

| Tier | Evidence | Action |
|---|---|---|
| **Authoritative ID match** | Same immutable external ID or verified registry ID | May merge sources onto one entity per policy |
| **Multi-signal match** | Repo ID + module path + deployment mapping + owner align | Propose a merge; require verification if conflicts exist |
| **Weak match** | Only matching name, tags, similar URL, or owner | Flag candidate; **never auto-merge** |

An identical repo ID with two different module paths does not prove two Components are the same. Similarly, two services sharing one database does not make them the same entity.

### 4.3. Detection via Stable Keys

Build a mapping table linking canonical entities to source keys:

~~~text
canonicalRef                        source       sourceKey
component:default/checkout-api     git          repo:415/path:services/checkout
component:default/checkout-api     deployment   app:prod/checkout
component:default/checkout-api     import       import-record:271
component:default/pricing-worker   git          repo:415/path:workers/pricing
~~~

**`sourceKey` must be namespaced by provider/tenant** to avoid ID collisions across organizations or clusters. If one `sourceKey` maps to two `canonicalRef`s, treat it as a conflict to investigate—do not silently pick the later record.

### 4.4. Duplicate Candidate Suggestion Algorithm

A pipeline can:

1. Normalize canonical refs, source IDs, Git repo IDs, subpaths, and deployment mappings.
2. Group records by **high-discriminating keys**; never group by display name alone.
3. Compare corroborating evidence: confirmed owner, system, APIs, lifecycle, rename history.
4. Separate **exact/verified**, **candidate**, and **unrelated** groups.
5. Route conflicting candidates to accountable maintainers; log rationale and decisions.
6. Execute merges in a controlled way that preserves history, relationships, and old paths.

Conceptual pseudocode:

~~~python
def classify_duplicate(left, right):
    # Two records share the same verified stable source ID.
    if (left.tenant == right.tenant
            and left.source_id
            and left.source_id == right.source_id):
        return "VERIFIED_SAME_SOURCE_OBJECT"

    # Same repo alone is insufficient: monorepos hold multiple components.
    same_repo = left.repo_id and left.repo_id == right.repo_id
    same_module = left.module_path == right.module_path
    if same_repo and same_module and left.module_path:
        return "REVIEW_AS_POSSIBLE_DUPLICATE"

    # Name match is weak evidence.
    if left.display_name == right.display_name:
        return "NAME_COLLISION_REVIEW"

    return "NO_MATCH_FOUND"
~~~

This function **only classifies candidates**—it does not perform merges and is not production code. A real system must evaluate source namespaces, external ID changes, access controls, historical aliases, possible coexistence of two logical versions, and evidence confidence.

## 5. Merging Duplicate Entities Without Losing Data

Once owners verify that two records describe the same logical Component, the next step is **picking the canonical ref and migrating references safely**.

### 5.1. Deciding Which Record to Keep

Evaluate:

- Which ID has long-standing usage in templates, source code, CI/CD, and the catalog?
- Which ID follows namespace conventions, has a confirmed owner, and has fewer consumers impacted by renaming?
- Are bookmarks, API refs, dependency graphs, dashboards, or automated tooling relying on the old ID?
- Does one record hold unique metadata the other lacks?
- Are associated permissions or audit records needed for retention?

**Do not automatically pick the newest record.** The goal is preserving a **stable canonical identity** without breaking users or dependent systems.

### 5.2. Step-by-Step Merge Plan

~~~mermaid
flowchart TD
    A["Detect possible duplicate records"] --> B["Collect source IDs and evidence"]
    B --> C{"Owner verifies same entity?"}
    C -->|No| D["Keep separate; fix naming or mapping"]
    C -->|Unclear| E["Mark candidate and require review"]
    C -->|Yes| F["Choose canonical ref"]
    F --> G["Inventory affected refs/links/relations"]
    G --> H["Plan mapping, aliases, and migration"]
    H --> I["Execute audited updates"]
    I --> J["Verify search, links, graph, and workflows"]
    J --> K["Retire old alias/record per policy"]
~~~

A thorough procedure should include:

1. **Snapshot pre-merge state:** entity metadata, source mappings, inbound/outbound relations, owners, URLs, and decision history.
2. **Verify authoritative sources:** avoid merging while providers are failing or missing permissions.
3. **Create a field-level merge plan:** descriptions from owners; active group from directory; repo from SCM; deployment health from controller—never use "largest `updatedAt`" across all fields.
4. **Update inbound/outbound references:** dependencies, API consumers/providers, system memberships, links, bookmarks, and related workflow configs.
5. **Preserve aliases or redirects** if supported, so users following old links reach the new address.
6. **Post-merge verification:** logical entity count, search results, ref resolution, owner, deployment mappings, and navigation.
7. **Safely retire the old record:** only after refs are updated or forwarding is in place and retirement criteria are met.

In catalog-as-code, edits to descriptors or authoritative mappings must happen in the **source of truth**, typically via pull request—not by patching a derived record in the search index and calling it done.

### 5.3. When Not to Auto-Merge

- Two Components in different namespaces have distinct accountability boundaries despite sharing a name.
- A monorepo produces multiple independent applications.
- An old service and a new service run side-by-side during migration with distinct APIs or contracts.
- One Resource is a logical database while the other is a physical cluster; they relate, but are different object kinds.
- There is no reliable source-ID linkage or owners have not confirmed.

Display "**possible duplicate — review needed**" with evidence and an owner contact rather than making a risky automatic merge.

## 6. Missing Owners: Separating Missing Metadata from Missing Accountability

An **owner** in the catalog is the accountable party for a component, typically a stable **Group**. It may differ from the latest coder, on-call responder, cluster operator, or security approver.

Distinct states to separate:

| State | Example | Meaning | Remediation |
|---|---|---|---|
| **MISSING** | No `spec.owner` | No owner declared | Identify accountable team |
| **UNRESOLVED_REF** | `group:default/checkout-old` does not exist | Declared, but fails to resolve | Check typo, namespace, provider, rename |
| **INACTIVE_GROUP** | Group existed, now disabled | Owner invalid per directory | Ownership handover workflow |
| **UNVERIFIED** | Group active, not confirmed | Owner may be misassigned | Owner attestation |
| **CONFLICT** | Git says team A, handover doc says team B | Sources disagree | Determine authoritative source; confirm handover |
| **TEMPORARY_STEWARD** | Interim team coordinating remediation | Official owner not yet confirmed | Set due date and accountable steward |
| **VERIFIED** | Group resolves and accepts accountability | Primary owner confirmed | Periodically re-verify based on risk |

These labels are **illustrative quality-governance states**, not built-in Backstage enums.

### 6.1. Why Owners Cannot Be Pulled Automatically from CODEOWNERS

Git `CODEOWNERS` serves **code review**; repo admin rights serve **repository administration**; on-call schedules serve **incident paging**. They may overlap with one team, but not always:

- SREs may cover on-call for multiple development teams.
- Platform owns CI/CD while the service belongs to a commerce team.
- A monorepo has folder-specific `CODEOWNERS` where each Component has a different owner.
- A team retains historical Git access long after handing off the app.

These signals help find **owner candidates**. Official ownership must be confirmed via organizational workflow.

### 6.2. Ownership Verification Workflow

A practical flow:

1. **Detect the issue** from missing owner, unresolved group ref, inactive group, or user feedback.
2. **Gather evidence** from repo, `CODEOWNERS`, commit history, on-call systems, system owners, and handover records.
3. **Propose a receiving team** with rationale, service scope, and open gaps.
4. **Request confirmation** and verify operational readiness: docs, repo/deploy permissions, on-call, escalation.
5. **Update the authoritative source** such as catalog descriptor and group rules; audit who decided and when.
6. **Verify outcome:** Group exists, is active, accepted accountability, and links/operational permissions are updated.
7. **Re-monitor** if teams reorganize, component boundaries shift, or owners flag wrong info.

### 6.3. Temporary Stewards Must Not Masquerade as Confirmed Owners

While locating a primary owner, an organization may assign a **temporary steward** (e.g., system manager or onboarding coordinator) to track the ticket. However, you must:

- Explicitly display **"Owner unconfirmed"**, never silently substitute `platform-team`.
- Attach the remediation owner and due date.
- Scope steward permissions; coordinating remediation does not imply deploy rights or app ownership.
- Prioritize high risk, especially production services handling sensitive data.

If every ownerless service defaults to the platform team, the catalog looks fully owned on paper while the platform team shoulders unrealistic accountability without operational knowledge.

### 6.4. Example Valid Owner in Descriptor

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  description: Validates shopping cart and creates orders
  tags: [checkout, commerce]
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
~~~

This is a Backstage Component declaration. A matching Group and directory/provider workflow are still needed for verification. **Writing `spec.owner` alone neither proves the team accepted accountability nor syncs Git, deployment, or on-call permissions.**

### 6.5. An Illustrative Policy Rule

~~~yaml
# Custom quality policy example designed by a platform team.
# Not built-in Backstage policy syntax.
catalogQuality:
  productionComponent:
    requireOwnerGroup: true
    ownerMustResolve: true
    requireOwnershipAttestation: true
    remediationPriority: high
  ownershipTransfer:
    requireIncomingTeamAcknowledgement: true
    trackAuditDecision: true
    requireAccessHandoverChecklist: true
~~~

For **new** services on golden paths, missing-owner checks can block registration or readiness gates. For **legacy services serving production**, do not delete them from the catalog just for lacking an owner; flag the risk, assign remediation, and retain existing support links.

## 7. Stale Information: Not Every Field Has the Same Shelf Life

**Stale** means data is insufficiently fresh against a defined criterion. It **differs** from "confirmed wrong":

- An old repo URL returning 404 can be flagged **broken**.
- A disabled group in the directory is an **invalid owner**.
- A "Healthy" status observed six hours ago under a five-minute freshness SLA is **stale**—current health is unknown.
- Architecture docs untouched for two years may still be valid if the team reviewed them and the architecture didn't change.

### 7.1. Distinguish Change, Observation, Sync, and Verification Times

| Timestamp Field | Meaning | Example |
|---|---|---|
| **sourceUpdatedAt / revision** | When the origin source changed | Git commit SHA or directory version |
| **observedAt** | When runtime state was observed | 10:00 UTC |
| **syncedAt** | When the catalog received/saved the record | 10:00:30 UTC |
| **indexedAt** | When the search index recorded the update | 10:01 UTC |
| **verifiedAt** | When an owner/authority confirmed correctness | Runbook verification date |

Never infer `verifiedAt` from `syncedAt`. A connector can re-fetch stale metadata every minute while **its content remains wrong**. Conversely, an older file verified by its owner as still accurate remains trustworthy.

### 7.2. Per-Field Freshness Policies

| Data Group | Sample Check Policy | When Threshold Exceeded |
|---|---|---|
| Description, tags, system | Periodic review or upon functional change | Prompt owner verification |
| Owner/group active | Directory sync and check on org changes | Alert unknown/inactive owner |
| Repo URL and path | Check after rename/move, scheduled link checks | Fix source mapping/redirect |
| Runbook, docs, API specs | Link checks; review on major changes or policy cadence | Flag broken/unverified with maintainer |
| Dependencies | Reconcile descriptor, IaC, API registry, and bounded telemetry | Mark `needs-review`; do not blindly delete edges |
| Deployment/health | Threshold per controller cadence and criticality | Display Unknown/Stale with last observed time |
| Search index | Track lag from successful ingest to index | Diagnose index lag; do not claim READY prematurely |

**Policy thresholds must fit context.** A five-minute limit for health works for a fast-polling source, not for architecture docs. For systems needing second-level accuracy, the catalog page can link to or query the runtime source directly.

### 7.3. Computing Freshness for a Status

Suppose the current time in the same timezone is **10:30 UTC**. The controller reported state at **10:00 UTC**; the policy threshold is **5 minutes**. The observation age is 30 minutes, so the catalog must show **stale**:

~~~text
age = now - observedAt
isStale = age > freshnessLimit

age = 30 minutes
freshnessLimit = 5 minutes
isStale = true
~~~

Never conclude a deployment has failed merely because the observation is stale. The accurate user message is **"Current status unknown (last observed 10:00 UTC)"**. If the controller exposes health via an official path, link to it for direct inspection.

### 7.4. Never Mistake Source Errors for Entity Deletion

A Git full scan returning 70% of repos due to API quota exhaustion is **not** a signal that the other 30% were deleted. A directory returning no groups due to an expired token does not mean groups vanished.

A safe procedure:

1. Flag **scan incomplete / source unavailable** on pagination, permission, or timeout errors.
2. Retain the latest successful snapshot with a stale warning.
3. Retry with backoff and rate limiting; investigate auth failures.
4. Process absences only after a **complete snapshot** and proper deletion rules.
5. For critical entities, enforce a grace period and owner review before catalog retirement.

### 7.5. Lifecycle Status and Historical Data

**Deprecated**, **retired**, **temporarily unavailable**, and **source missing** are distinct concepts. A deprecated service may still have production consumers; a deleted repo may still have running workloads; a workload missing in one cluster may have migrated to another.

Define a retirement workflow: check owners, dependencies, consumers, environments, migration docs, and retention policies before deleting entities or relationships.

## 8. Data Quality Issue Model and Remediation Queue

To drive systematic improvement, the catalog should maintain a **quality signal** or **issue record** per problem, separate from core entity data:

~~~json
{
  "issueId": "catalog-quality-842",
  "entityRef": "component:default/checkout-api",
  "kind": "OWNER_INACTIVE",
  "severity": "high",
  "state": "NEEDS_REVIEW",
  "evidence": [
    {
      "source": "identity-directory",
      "recordId": "group-104",
      "observedAt": "2026-12-01T08:00:00Z"
    }
  ],
  "proposedAction": "Confirm new owning team and update descriptor",
  "remediationOwner": "group:default/commerce-stewards",
  "detectedAt": "2026-12-01T08:02:00Z",
  "dueAt": "2026-12-05T00:00:00Z"
}
~~~

**This is an illustrative IDP-designed JSON payload**, not a default Backstage API. `remediationOwner` coordinates data cleanup and does not replace the Component's primary owner.

### 8.1. Sensible Issue States

~~~text
DETECTED -> TRIAGED -> NEEDS_REVIEW -> REMEDIATING -> VERIFYING -> RESOLVED
                            |                             |
                            +---- DISMISSED_WITH_REASON --+
                            |
                            +---- BLOCKED / ESCALATED
~~~

An issue can be closed as a **false positive** with evidence—for example, two Components sharing a name across distinct namespaces and responsibilities. Store the dismissal reason so subsequent scans do not repeatedly recreate the same alert while evidence remains unchanged.

### 8.2. Risk-Based Prioritization

| Scenario | Suggested Priority | Rationale |
|---|---|---|
| Critical production service without valid owner | **High** | No accountable contact during incidents |
| Production workload mapped to wrong Component/owner | **High** | Risks taking actions on the wrong resource |
| Production health data expired during an active incident | **High** | Operational decisions could rely on stale state |
| Duplicate records fragmenting API consumers | **Medium–high** | Broken impact analysis and search |
| Broken onboarding doc link on low-traffic service | **Medium** | Causes dev friction, low real-time impact |
| Two synonymous aliases in search tags | **Low** | Degrades search tidyness; batch-fixable |

This is an example tiering; organizations should weigh **criticality, environment, blast radius, age, and task urgency**. Avoid setting severity from a single field like lifecycle.

## 9. Designing Fix Workflows from the Catalog Page

A developer who sees two `checkout-api` pages or an owner who left the team should be able to report the problem right from the entity page.

~~~mermaid
flowchart LR
    U["Developer / SRE"] -->|Report wrong data| P["Catalog Portal"]
    P --> Q["Create quality issue with entity ref"]
    Q --> D{"Issue type?"}
    D -->|Duplicate| M["Identity reconciliation"]
    D -->|Owner| O["Ownership attestation"]
    D -->|Stale| S["Check source / freshness"]
    M --> V["Fix at authoritative source"]
    O --> V
    S --> V
    V --> I["Ingestion / validation / indexing"]
    I --> C["Verify entity, relations, links"]
    C -->|Pass| R["Close issue with audit"]
    C -->|Fail| Q
~~~

### 9.1. Information to Capture in Error Reports

- Canonical entity ref and catalog URL.
- Issue type, suspected wrong field or relation.
- Currently displayed value, suggested value (if known), and evidence.
- Data source, timestamp, and environment for runtime issues.
- Reviewer and appropriate contact channel.

Never ask users to paste tokens, passwords, or secret-bearing logs into issue forms. If an issue references sensitive infrastructure details, restrict issue visibility to match source permissions.

### 9.2. Fixing at the Authoritative Source

| Issue | Where to Fix | Post-Fix Verification |
|---|---|---|
| Wrong description/lifecycle/tags | Owner-managed catalog descriptor or metadata registry | PR merged, ingested, search indexed |
| Owner needs team transfer | Owner transfer workflow and descriptor | Active group, receiving team, ops rights, audit |
| Repository moved | SCM mapping/descriptor link | Canonical repo ID, paths, and redirects |
| Outdated runbook | Docs repository or docs portal | Accessible link, matches environment |
| Wrong deployment mapping | Provisioning record or controller integration | Workload mapped to right Component and target |
| Search shows duplicate entities | Identity mapping and descriptor/provider sources | Single logical identity, valid refs/aliases/links |
| Stale health | Connector/controller and freshness policy | Fresh observations, accurate provenance |

Editing the search index directly only patches a derived copy; the next sync overwrites it. Standard workflows must route users to the **repository, directory, or integration** authoritative for that field.

## 10. Guardrails in Golden Paths and Legacy Onboarding

### 10.1. When Developers Create a New Service

Golden paths can:

1. Verify canonical ID and aliases do not collide with existing Components.
2. Use a directory group picker, checking active status and requester permissions.
3. Generate a descriptor with description, system, owner, repository, docs, and minimum metadata.
4. Create repository, pipeline, and resources via a workflow with an **idempotency key**.
5. Ingest, verify owner and dependency refs, and index; report READY only when the entity is queryable.
6. Link resources and deployments to the canonical Component, storing provenance and sync timestamps.

For instance, if a requester enters an already-used name like **checkout-api**, the portal should display **"Service name already exists"** with permitted details and a link to the existing entity rather than spawning a second entity with the same identity.

### 10.2. When Onboarding Existing Services

Legacy services often lack owners and docs. A pragmatic approach:

- **Discover:** collect inventories from Git, CI/CD, Kubernetes, cloud, and related sources.
- **Match:** correlate canonical IDs, repo/module paths, and evidence-backed deployment mappings.
- **Verify:** confirm owner, system, lifecycle, APIs, and runbooks.
- **Register:** register entities or complete descriptors, preserving sources and audit trails.
- **Improve:** track missing standards like SLOs, runbooks, or CI security scans in a backlog.

Do not block **visibility of a running service** merely because it does not yet meet every new standard. Show the service with an "incomplete metadata" quality state while blocking sensitive actions per policy.

### 10.3. Distinguishing Blocking Checks from Warnings

| Check | New Service | Existing Running Service |
|---|---|---|
| Unresolved duplicate canonical ID | Block duplicate creation | Keep current state; route to remediation |
| Invalid owner | Block registration/readiness per policy | Flag high risk; assign verification |
| Missing runbook link | May block production readiness | Attach quality issue and remediation plan |
| Stale health data | Never assert healthy deployment | Display Unknown/Stale and check connector |
| Unresolved relation | Block for critical required relations; warn for others | Warn with owner and verification criteria |

Guardrails should return errors with **cause, fix instructions, and support contact**. Never coerce uncertain data into a green "PASS" just to push a workflow forward.

## 11. Technical Operational Rules to Prevent Recurring Errors

### 11.1. Idempotent Ingestion and Source Boundaries

When the same Git event arrives twice, ingestion must process the same source revision and identity without duplicating entities. When providers change, define **source ID**, **version**, **upsert key**, and conflict rules.

For webhooks, verify signatures and prevent replays; for polling, use cursors/checkpoints; for full scans, process deletions only after confirmed complete scans. Retry with backoff and logging, never letting one schema-invalid record halt the entire catalog.

### 11.2. Never Use Last-Write-Wins Across Different Meanings

If Git lists **team A**, the directory says team A is inactive, and deployment labels list team B, overwriting the owner with whichever timestamp is latest is often wrong. Instead:

1. Identify **which field is being discussed**: primary owner, active group, or on-call.
2. Record each value's source and confidence level.
3. Flag a verification conflict when sources disagree.
4. Change the official owner only after the receiving team confirms per policy.

### 11.3. Separate Unknown Data from Negative Assertions

| State | Accurate Interpretation |
|---|---|
| **No dependencies declared** | Descriptor has not declared any dependencies |
| **No runtime calls observed** | No calls seen within the observed telemetry window |
| **No dependencies exist** | Strong claim; requires additional proof |
| **Owner missing** | No owner declared |
| **Owner invalid** | Reference exists but fails validation |
| **Not deployed in environment** | Trustworthy inventory confirms no deployment exists |
| **Deployment status unknown** | Insufficient current data to conclude |

This distinction is vital for automation. **Missing data does not equal negative evidence**, especially when connectors or permissions fail.

### 11.4. Consistent Access Control

- Only authorized users may edit descriptors/owners or confirm merges; log audits.
- Read rights for metadata, graphs, search results, and facets must obey visibility policies.
- An alias or retired record must never leak a hidden entity to unauthorized users.
- Never place secrets, tokens, connection strings, or unnecessary personal data in quality issues.
- Viewing a catalog page does not grant rights to deploy, rollback, or delete resources.

## 12. Metrics for Evaluating Catalog Quality

Because the IDP is managed as an **internal product**, KPIs should combine data quality with developer task effectiveness.

| Metric | Formula / Definition | What Decision Does It Inform? |
|---|---|---|
| **Duplicate rate** | Logical Components with unresolved duplicate candidates / total in-scope logical Components | Does identity/discovery need fixing? |
| **Duplicate resolution time** | Time from detection to verified resolution | Is the review workflow bottlenecked? |
| **Valid owner coverage** | Components with resolvable, active, confirmed owner group / total Components needing owner | Is accountability reliable? |
| **Owner issue age** | Median/P95 age of open owner issues | Is legacy onboarding progressing? |
| **Metadata freshness coverage** | In-scope records/fields within threshold / total policy-governed records/fields | Are sources fresh enough? |
| **Broken reference rate** | Relations pointing to unresolvable targets / total checked relations | Is the graph navigable? |
| **Broken link rate** | Broken or unauthorized required URLs / total checked URLs | Is opening docs/repos smooth? |
| **Reconciliation backlog** | Open conflict/duplicate/stale issues by priority | What catalog operational debt exists? |
| **Time to find owner** | Median time for developer/SRE to identify the right team | Does the catalog reduce lookup friction? |
| **Task completion rate** | Users finishing tasks to find services, docs, deployments in tests / total tasks | Does data genuinely help? |

### 12.1. Example Owner Coverage Calculation

An independent inventory identifies **120 production Components** in scope requiring an owner. Among them:

- **100** Components have an active Group and confirmed owner.
- **12** Components have an owner ref, but the group is inactive or unconfirmed.
- **8** Components have no owner.

Therefore:

~~~text
Valid owner coverage = 100 / 120 * 100% = 83.33%
Owner not confirmed or invalid = 12 / 120 * 100% = 10%
Owner missing = 8 / 120 * 100% = 6.67%
~~~

Do not report **112/120** as verified owner coverage, because 12 owner refs fail the criteria. Separate "missing," "invalid," and "unverified" on remediation dashboards.

### 12.2. Defining Denominators to Avoid Vanity KPIs

- **Coverage:** use an independent inventory, not just entities already in the catalog.
- **Duplicates:** count by **logical object** or verified candidate groups; do not count every name collision as a duplicate.
- **Freshness:** stratify by field and source; never apply one threshold to docs and health alike.
- **Resolution time:** measure from detection to verified outcome, not simply when a ticket is marked Done.
- **Task success:** validate via realistic developer tasks, avoiding equating high click counts with success.

## 13. Operational Runbook for Three Failures

### 13.1. Scenario: Two `checkout-api` Records Found

**Signal:** Search returns `component:default/checkout-api` and `component:legacy/checkout-api`, both showing similar URLs.

**Steps:**

1. Pull identities, ingestion sources, repo IDs/paths, deployment mappings, owners, and sync timestamps.
2. Check whether they are two independent services, two coexisting versions, or one service ingested twice.
3. Contact owners/source stewards to confirm identical logical identity.
4. Choose the canonical ref; list affected API/dependency refs and bookmarks to migrate.
5. Fix at descriptors/provider mappings; maintain aliases/redirects per policy.
6. Verify search returns only the right logical entity and links/refs resolve properly.

**Do not:** delete an entity merely because it has fewer fields; it may hold relationships the other lacks.

### 13.2. Scenario: Owner Group Disbanded

**Signal:** Directory marks `old-checkout-team` disabled, while the Git descriptor still keeps the old `spec.owner`.

**Steps:**

1. Open an **INACTIVE_GROUP** issue prioritized by criticality; display "Owner needs verification."
2. Inspect system managers, `CODEOWNERS`, on-call, and handover history to draft a proposal.
3. Ask `checkout-team` to confirm adoption alongside a checklist for repo, CI/CD, deploy, and on-call rights.
4. Once confirmed, update the source of truth and related permissions; log an audit entry.
5. Verify the group ref resolves, the service page displays the right contact, and old ownership is cleared from key workflows.

**Do not:** reassign `spec.owner` to the platform team merely to silence alerts.

### 13.3. Scenario: Catalog Reports Healthy from Yesterday

**Signal:** Health record has an `observedAt` past the freshness limit, yet `healthStatus` remains Healthy.

**Steps:**

1. Display **Unknown/Stale**, the last observed timestamp, and the controller source.
2. Check connector credentials, API quotas, polling/watch jobs, queue backlogs, and target mappings.
3. Restore sync; avoid deleting entities due to source disconnection.
4. Compare fresh state against the runtime source; alert on-call if the system is actually degraded.
5. Log root cause, recovery time, and tune connector monitoring if needed.

**Do not:** flip status to Unhealthy without evidence; stale indicates **missing current data**, not a failure diagnosis.

## 14. Quality Improvement Roadmap in an IDP

A platform team can roll out in stages:

1. **Pick a focus set of services:** prioritize production and high-onboarding/incident-volume systems.
2. **Standardize canonical IDs and source ownership:** define one logical Component, aliases, repo/module paths, and deployment mappings.
3. **Standardize data states:** missing, invalid, unverified, stale, conflict, and verified; attach severities and remediation owners.
4. **Add core checks in CI/ingestion:** schemas, ref resolution, active owner groups, critical links, event idempotency, and duplicate source-ID checks.
5. **Build a remediation queue:** report errors from portal, triage, review, fix sources, verify outcomes, and audit.
6. **Apply per-field freshness:** directory, declared metadata, docs, and runtime each get appropriate cadences; failing connectors show Unknown/Stale.
7. **Wire into golden paths:** new services enforce valid owners, unique identities, minimal docs, and automated resource mapping.
8. **Onboard legacy in waves:** owner review, identity reconciliation, metadata updates, then readiness improvements rather than dropping services from the catalog.
9. **Measure real value:** owner coverage, duplicate backlog, link/ref quality, time-to-find-owner, and developer task completion rates.

A trustworthy catalog typically starts with **a few clear, maintained, and automatically verifiable rules**, rather than hundreds of mandatory fields nobody verifies.

## 15. Hands-On Exercise: Cleaning Up the Commerce System Catalog

**Context:** An organization has 150 Components, some created via templates and the rest onboarded from legacy systems.

- `checkout-api` appears in two namespaces; one came from Git, one from Kubernetes discovery.
- The Git repo moved from `old-org/checkout` to `new-org/commerce-services/services/checkout`.
- Group `legacy-commerce` was disabled; `CODEOWNERS` suggests `checkout-team`, though that team hasn't confirmed adoption.
- `orders-db` has an unresolved dependency ref after a namespace change.
- The checkout runbook returns 404; the dashboard works, yet deployment health is timestamped two hours ago.
- The latest Git full scan stopped at 60% due to API rate limits.

**Requirements:**

1. Classify the issues into **duplicate candidate, ownership, stale, broken link, broken reference, and connector failure**.
2. List the evidence required before concluding the two `checkout-api` records are one logical Component.
3. Pick a canonical ID and describe how to migrate aliases, links, and dependencies safely.
4. Design an owner transfer workflow from `legacy-commerce` to the new team, distinguishing proposer from confirmer.
5. Propose how to handle the 404 runbook, unresolved dependency, and stale health; specify what updates at which source.
6. Explain why the 40% missing repositories from the failed full scan **must not be deleted**.
7. Identify two guardrails for new services and two remediation policies for legacy production services.
8. Choose at least three data quality KPIs and two developer experience KPIs.

**Suggested Solution:** Cross-check stable repo ID, module path, deployment mapping, API refs, and owner review before merging. Keep one agreed canonical ref, update inbound refs, source mappings, and old redirects—never decide purely on shared names. The incoming group must confirm ownership and receive repo, deploy, and on-call rights; `CODEOWNERS` is only supporting evidence. Fix the runbook in docs source, resource ref in descriptor/IaC mapping, and stale health at the controller/connector while displaying Unknown with timestamp. Incomplete full scans have no authority to mark absent entities deleted. Measure valid-owner coverage, duplicate backlog, freshness, broken-ref rate, time-to-find-owner, and task completion.

## 16. Self-Check Questions

1. Are two entities sharing a name across two different namespaces guaranteed to be duplicates?
2. Why are repo ID and module path usually more valuable than display name when finding duplicate candidates?
3. In a monorepo, what consequences follow from "merging all Components in the same repo into one"?
4. Which relationships and docs must be verified after changing a canonical entity ref?
5. How do missing owner, unresolved owner, and inactive owner differ?
6. Why are `CODEOWNERS` or on-call schedules insufficient proof of official technical ownership?
7. Should a temporary steward be displayed as a confirmed owner? Why or why not?
8. How should a health record with an expired observation timestamp still reading Healthy be displayed?
9. When should metadata that has not changed for a long time not be considered stale?
10. Why does a successful sync timestamp not equal the timestamp an owner verified content?
11. If a full scan from a source returns only partial data, why must absent records not be auto-deleted?
12. Can last-write-wins work for every metadata field? Give a counterexample.
13. Why do growing entity counts or high owner-string coverage fail to prove catalog quality?
14. Which steps in a golden path prevent duplicate, missing-owner, and stale-info errors from recurring?

## Conclusion

Duplicate records, missing owners, and stale metadata are three common reasons software catalogs become hard to use and untrustworthy. Solving them requires **stable canonical identities**, reconciliation against authoritative sources, **ownership verification**, per-data-type freshness, and a fix workflow with clear owners, evidence, and audits.

In an **Internal Developer Platform**, catalog quality directly shapes the ability to **discover services, use templates, self-provision resources, deploy along golden paths, and operate safely under guardrails**. Trustworthy data does not mean the catalog never encounters errors; it means users **can see confidence levels, know who can fix problems, and proceed with work without relying on false precision**.
