# Data Boundaries Between the Catalog and Authoritative Source Systems

## Learning Objectives

After this lesson in the **Architecture** chapter, you will be able to:

1. Explain the role of the **Software Catalog** in Backstage and why the Catalog database must not be treated as the source of truth for all information.
2. Identify the system responsible for each data type: software metadata, users/groups, documentation, source code, and operational status.
3. Describe the **ingestion → processing → stitching → Catalog API** pipeline, including *eventual consistency* and entity provenance.
4. Design read paths, update paths, synchronization, and conflict resolution so every piece of data has one clear owner.
5. Distinguish ownership metadata in the Catalog from actual access permissions; choose when to read from the Catalog versus querying source systems from a plugin.

The **DEVOPS_BACKSTAGE** module aims to build a developer portal with Backstage that combines the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps plugins into a self-service experience. Data boundaries are a cross-cutting architectural decision: if you get where data is stored and edited wrong, an ostensibly unified portal will display conflicting, stale, and hard-to-govern data.

## 1. The Catalog Is an Aggregator, Not the Owner of All Data

Suppose the `invoice-api` page in Backstage displays the service name, owner, repository, pipeline status, Kubernetes namespace, and documentation. Each piece of information has **different authoritative sources**:

- Component name, description, lifecycle, system relations: typically declared in `catalog-info.yaml` alongside the repository.
- User identities, group names, memberships, and organizational hierarchy: typically sourced from an IdP, LDAP, Microsoft Entra ID, or an HR system chosen by the organization.
- Source code, default branch, and pull requests: owned by the Git hosting service.
- Pipelines and CI/CD runs: owned by the CI/CD system.
- Deployments, pods, and runtime state: owned by Kubernetes or the execution platform.
- Metrics, logs, traces, and alerts: owned by their respective observability systems.
- TechDocs documentation content: typically Markdown in Git; the TechDocs publishing pipeline serves the built documentation.

The Catalog stores a **normalized representation** of entities and relationships needed for discovery, finding owners, and linking tools. It provides a convenient API for the UI, search, and plugins. The Catalog **does not replace your Git host, metrics store, HR system, or Kubernetes controller**.

A useful guiding rule:

> The source system determines the value of the data it manages; the Catalog determines how the necessary metadata is represented and linked within the developer portal experience.

Here, the **source of truth** is the system responsible for updating and resolving disputes over a value. A **read model** is aggregated data optimized for querying. The Catalog database primarily serves as a read model for metadata collected from external sources, though it also manages internal ingestion/processing state and location registrations.

## 2. Field-Level Boundaries

You cannot simply conclude that "Git is the source of truth for everything" or "IdP is always the source of truth." You must assign an **authoritative source per entity kind and per field**, especially when multiple systems hold overlapping information.

| Portal information | Recommended authoritative source | What does the Catalog store? | Proper way to change it |
| --- | --- | --- | --- |
| `Component` name, description, `type`, `lifecycle` | YAML metadata in the repository | Processed `Component` entity | Pull request modifying `catalog-info.yaml` |
| Primary owner of a service | Service ownership process; typically `spec.owner` in Git | Entity ref and `ownedBy` relation | Hand over responsibility, edit YAML, review |
| Existence, name, and members of `Group` / `User` | Designated organizational system, e.g., IdP/LDAP/HR | Synced `Group`, `User` entities and relations | Edit in the org system, wait for entity provider sync |
| Source code location | Repository / repository governance metadata | URL, annotation, or entity ref for locating it | Edit in authoritative metadata source; repo moves require link updates |
| Pipeline status, latest commit | CI/CD and Git | Typically only identifying metadata for plugins to query | View or act in CI/CD/Git via authorized APIs |
| Current pods and deployment status | Kubernetes / execution platform | Only stable metadata mapping the service | Read live via integration plugin; never manually update in Catalog |
| Runbook / TechDocs content | Documentation files in Git | Annotation pointing to documentation source | Edit docs via Git; pipeline builds and publishes |
| Alerts, SLOs, logs, and metrics | Monitoring/observability | Service identifier or integration URL | Query observability system for timely data |
| Deployment or repo creation permissions | Portal policies **and** target system permissions | Information supporting permission decisions, if permitted | Update policies, IdP, and Git/cloud permissions via governance workflows |

This is a **recommended division of responsibilities**, not a mandatory layout for every organization. If an enterprise manages all ownership in a CMDB, the CMDB can be the authoritative source for ownership; in that case, design the provider/processor accordingly and avoid maintaining two independent places authorized to edit the same owner field.

### Questions to Identify the Authoritative Source

For every field surfaced on the portal, the architecture team should document:

1. **Who creates and is accountable for this value?** Application team, org admin, platform team, or operational tool?
2. **Where are edits permitted?** Git pull request, HR system, CI/CD API, or dashboard?
3. **How frequently does the data change?** Quarterly, every pull request, every deployment, or every second?
4. **What latency is acceptable?** Are minutes acceptable, or must it reflect immediately?
5. **Who may view and who may act?** Is the data sensitive or tied to administrative privileges?
6. **When two sources disagree, which wins?** Are precedence rules and remediation channels defined?

If these questions cannot be answered, adding the field to the Catalog risks creating another hard-to-maintain copy.

## 3. Data Flow: From Origin to Backstage Page

The Backstage Catalog operates through key stages: **entity providers** load raw data (*ingestion*), **policies/processors** validate and enrich it (*processing*), and the **stitcher** merges results into final entities served via the **Catalog API**.

```mermaid
flowchart LR
  subgraph ORIGINAL["Authoritative sources"]
    GIT["Git: catalog-info.yaml"]
    ORG["IdP / LDAP: User, Group"]
    CMDB["CMDB / other registry"]
  end
  GIT --> INGEST["Entity providers / Locations"]
  ORG --> INGEST
  CMDB --> INGEST
  INGEST --> RAW[("Raw entities")]
  RAW --> PROCESS["Policies + Entity Processors"]
  PROCESS --> RES["Processed entities + relations + errors"]
  RES --> STITCH["Stitching"]
  STITCH --> FINAL[("Final catalog entities")]
  FINAL --> API["Catalog API"]
  API --> UI["Catalog UI / Search / Plugins"]

  GIT2["Git / CI"]
  K8S["Kubernetes"]
  OBS["Monitoring"]
  UI -. "Plugin queries dynamic data" .-> GIT2
  UI -. "Via protected backend/API" .-> K8S
  UI -. "Via protected backend/API" .-> OBS
```

### 3.1 Ingestion: Loading Entities with Clear Provenance

An **entity provider** fetches entities from a configured source, normalizes them into Backstage's format, and reports additions, updates, or deletions to the Catalog. Providers can run on a schedule or react to events depending on implementation.

Common sources include:

- **Locations in Git**: URLs pointing to descriptor files, registered via the portal or backend config.
- **Organizational system providers**: reading `Group`/`User` from an IdP or LDAP via integration.
- **Custom providers**: transforming data from an internal registry, CMDB, or custom system into entities.

The provider owns **input entity provenance**: it manages the set of entities it ingests. Backstage tracks which provider owns each entity and **prevents two providers from emitting the same entity ref**. This differs from `spec.owner`, which indicates **the business team responsible for a component**.

### 3.2 Processing: Validating, Enriching, and Emitting Relations

Newly ingested entities undergo basic validation and enter the processing loop. Policies and processors can:

- Validate entity format and constraints.
- Interpret `spec.owner` or `spec.system` to emit `ownedBy` or `partOf` relations depending on entity kind.
- Attach provenance or integration annotations.
- Emit child entities, relations, or processing errors.

Processors run inside the Catalog processing loop and are invoked repeatedly on schedule. Therefore, avoid turning processors into places that continuously call high-latency external APIs. External sources needing their own sync schedules fit **entity providers** better; continuously changing runtime state fits **direct-query plugins** better.

### 3.3 Stitching: Producing Reader-Ready Data

The stitcher combines processed entities, relations, and errors into the final representation. The Catalog API serves **final entities**, not raw unprocessed YAML files directly. The frontend and plugins query this API to look up entities, owners, and relations.

Architectural consequences:

- Returned entities can contain **derived fields** or relations not explicitly declared verbatim in the source file.
- Writing a file at the source does not mean the Catalog API reflects it instantaneously.
- If a processing run fails, the previous successful entity version may remain visible alongside errors depending on the case; operators must inspect processing status rather than assuming "the entity page exists, so the data is fresh."

## 4. An Example with Two Distinct Sources of Truth

Suppose a Git repository declares a service with `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: Invoice issuance and lookup service
  annotations:
    backstage.io/source-location: url:https://github.com/example-org/invoice-api/
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing
```

Meanwhile, groups and memberships are synced from the IdP as `Group`/`User` entities. These are two independent datasets:

- The **Git repository** is authoritative for "who does this service declare as its owner?" and `Component` metadata.
- The **IdP** is authoritative for "does `team-billing` currently exist and who are its members?".
- The **Catalog** connects them via refs and relations so users can click from the service to the team page.

For example, `spec.owner: group:default/team-billing` is interpreted by a processor into an `ownedBy` relation. It **does not automatically create a real group**. If `group:default/team-billing` has not been synced or was renamed, the relation may point to a nonexistent entity (*dangling relation*), leaving users with broken links.

### Boundaries of Three Types of "Owner"

| Term | Question it answers | Example |
| --- | --- | --- |
| **Provider ownership** | Which provider has authority to ingest/remove this raw entity in the Catalog? | Git location provider manages `component:default/invoice-api` |
| **Software ownership** | Which team is responsible for maintaining the service? | `spec.owner: group:default/team-billing` |
| **Authorization** | What may the signed-in user view or execute? | Allowed to view Catalog but not deploy to production |

These three concepts do not substitute for one another. Specifically, **`spec.owner` is responsibility-routing metadata, not permission to deploy, read secrets, or modify repositories**.

### Entity Provenance and Edit Links

When an entity is fetched from a location, Backstage may attach system-managed annotations:

- `backstage.io/managed-by-location`: the location from which the entity was fetched.
- `backstage.io/managed-by-origin-location`: the initial registered location that led to creating the entity; may differ from the direct location when chained.
- `backstage.io/view-url` and `backstage.io/edit-url`: enable viewing/editing source metadata when suitably populated.
- `backstage.io/source-location`: points to the entity's source code; source location may differ from descriptor location.

`managed-by-*` annotations are added by the Catalog for corresponding location flows and **are not fields authors should populate arbitrarily**. Also, do not assume `managed-by-location` is always a Git file URL: location type and target depend on the integration source.

## 5. Read Path Differs from Write Path

The architecture must clearly separate the **read path** and **write path**:

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant UI as Backstage UI
  participant Catalog as Catalog API
  participant Git as Git (source metadata)
  participant CI as Git workflow / CI
  Dev->>UI: Look up invoice-api and owner
  UI->>Catalog: GET entity / relations
  Catalog-->>UI: Processed aggregate
  UI-->>Dev: Service page
  Dev->>UI: Request owner change
  UI->>Git: Open PR updating catalog-info.yaml
  Git-->>Dev: PR link for review
  Dev->>Git: Review and merge per permissions
  Git-->>CI: Metadata change
  Note over Git,Catalog: Provider/processor sync is not instantaneous
  Catalog-->>UI: Updated entity on next processing cycle
```

**Read:** the UI queries the Catalog API to retrieve a unified entity model, avoiding simultaneous queries across multiple sources just to render a service list.

**Write:** when a developer changes the owner or description of a Git-managed service, the proper operation is to **open a pull request updating the source file**, pass review, and let synchronization update the Catalog. Software Templates or plugins can help create the PR, yet final changes must flow through the authoritative source.

For group data from an IdP, renaming a group or changing membership must follow the IdP's workflow. Backstage can offer navigation links or authorized workflows, but should never create a manual Group override just to shadow the organizational provider.

**Never design a write path that directly edits final entities in the Catalog database.** Re-ingestion/reprocessing will overwrite the change, and direct edits bypass source-system governance and review controls.

## 6. When to Keep Metadata in the Catalog vs. Reading Dynamic Data

Ask: does the user need to **understand what a service is and where it connects**, or **know its exact status right this second**?

| Data | Appropriate implementation | Reason |
| --- | --- | --- |
| Owner, lifecycle, component type, domain, system | Entities and relations in the Catalog | Relatively stable, needed for search and navigation |
| Repository links, CI project ID, monitoring service ID | Governed annotations/metadata or mapping conventions | Helps plugins know which external system to query |
| Latest commit, open PRs | Plugin calling Git API or data updated by an appropriate plugin | Changes frequently |
| Running pipelines | Plugin fetching from CI/CD via integration backend | Requires near-real-time status |
| Replica count, failing pods, rollout | Kubernetes plugin or platform API | Runtime state, not organizational structure |
| Latency, error rate, logs, and traces | Observability plugin and monitoring systems | High-frequency data with dedicated permissions and query windows |
| Service standards, runbooks, architecture | TechDocs from documentation files | Needs revision history, review, and release control |

For instance, when a service has `spec.lifecycle: production`, this means the service is **classified** as being in the production lifecycle stage; it **does not mean** Kubernetes currently has healthy pods, deployments are succeeding, or uptime meets SLOs.

If an organization wants deployment information attached to an entity, store stable mapping keys like namespace, service name, or project ID in governed metadata. Plugins use those keys to query the source system with appropriate permissions. Never sync thousands of per-second pod status records into Catalog metadata.

### Pattern for a Plugin Reading the Authoritative Source

```text
1. Read entity component:default/invoice-api from the Catalog API.
2. Extract the annotation identifying the CI project or workload.
3. Verify viewer authentication/permissions in the plugin's backend.
4. Call the corresponding CI/CD or Kubernetes API.
5. Display status along with data source, fetch timestamp, and drill-down links.
6. If the external API fails: show "unable to fetch status" instead of implying "healthy."
```

This is a **conceptual flow**. Exact mapping annotations and APIs depend on the plugins and tools chosen by the organization. Backstage does not automatically guarantee identical real-time status, caching, auditing, or permissions across all plugins.

## 7. Eventual Consistency and Data Freshness

The Catalog operates via asynchronous ingestion and processing steps. Consequently, there is **sync lag** between the source and the final entity. Actual lag depends on the provider, polling/sync schedule, processing speed, external source errors, entity count, and deployment configuration.

Distinguish three milestones:

- **T0 – Source changed:** a pull request is merged, the IdP updates a group, or the CMDB modifies a record.
- **T1 – Ingested:** the entity provider/location detects the change and emits the new data.
- **T2 – Visible:** processing/stitching completes, and the Catalog API returns the updated entity.

```text
Source (T0) ---- ingest (T1) ---- process/stitch (T2) ---- UI
                |                |
         detection latency   processing latency
```

Operations relying on the Catalog must tolerate potentially stale data. Do not assume that immediately after merging a PR, calling the Catalog API returns the new value. If an operation is safety-critical or mutating, **verify state and permissions directly against the target system before acting**.

### Easily Confused States

1. **Source changed, but page hasn't updated:** the provider hasn't scanned yet or the processing cycle hasn't finished.
2. **Page still shows an entity despite a source error:** a failed processing attempt might not overwrite the last good snapshot; inspect processing errors.
3. **Relation changed, but target entity doesn't exist:** the owner ref is syntactically valid, yet the corresponding Group entity hasn't synced or its name mismatches.
4. **Entity marked orphan or missing:** the registered source/path changed, or the provider deleted the entity. Orphan handling depends on configuration and ingestion path.

There is no single "freshness" SLA applicable to every portal field: metadata can tolerate a few minutes of lag, whereas deployment status prior to a rollback usually requires a live query.

## 8. Handling Missing Sources, Conflicts, and Deletions

### 8.1 Two Sources Declaring the Same Entity

Suppose an internal provider emits `group:default/team-billing`, while the IdP provider also emits the same ref. This is a conflict over **entity emission ownership** between providers. Never treat the Catalog as a tool that merges two records in arbitrary order.

Resolution: designate one authoritative provider for `Group`; other sources only enrich information via designed, rule-governed mechanisms, or use distinct namespaces/refs when the underlying models truly differ. Ref mappings must be stable and avoid naming collisions across the organization.

### 8.2 Git and Organizational System Disagree on Owner

Suppose `catalog-info.yaml` declares `team-billing`, but after a reorganization the IdP only has `team-finance`.

- **Do not manually insert Group data into the Catalog** to make the old owner appear valid.
- Confirm the ownership handover and new owning group with the responsible stakeholders.
- Open a PR changing `spec.owner` in Git; sync the Group entity from the IdP.
- Once both sources update, verify `ownedBy` and owner links on the service page.
- Detect issues early by monitoring for dangling owner relations and alerting metadata stewards.

### 8.3 Deleting a Source vs. Deleting a Relation

The Catalog has two distinct concepts:

**A provider removes a raw entity from the set it manages.** Backstage may remove that entity and child entities emitted by it if no remaining root keeps them alive.

**A processor or parent entity stops discovering a child entity.** The child entity may be tagged with `backstage.io/orphan: 'true'`. Depending on version and configuration, orphans may be auto-cleaned or retained for administrator action; never assume removing a line from `targets` always equals immediate entity deletion.

Verify the exact behavior for your Backstage version and `catalog.orphanStrategy` setting. Deleting a file from Git, unregistering a location, removing an entity from a provider, and dropping a reference are **different operations**.

### 8.4 External Source Unreachable

If Git, the IdP, or a CMDB has a transient outage, a provider sync may fail. The right policy is not always bulk-deleting entities over a single API timeout. Integrations should distinguish:

- **Failed to fetch data:** network error, credential issue, quota limit, or timeout.
- **Source confirms entity deletion:** intentional change leading to removal.
- **Invalid data:** parse/validation error requiring notification to the owner to fix.

For custom providers, define retry behavior, backoff, retaining the last successful sync state, and controlled deletion. Avoid treating an empty list returned due to an error as a command to delete all entities.

## 9. Security and Identity Boundaries

The Catalog surfaces valuable context, yet it does not replace access control systems. Answer three distinct questions clearly:

1. **Who is signed in?** Backstage auth/identity with the IdP resolves identity per sign-in configuration.
2. **Who may read or interact with Backstage features?** The permission framework and policies govern actions checked by plugins/backend.
3. **Who may access resources outside Backstage?** Git, CI/CD, Kubernetes, cloud, and observability systems must enforce credential/token scopes and permissions at the target source.

For example, someone may see owner `group:default/team-billing` on a Catalog page without being a member of that group; and being a member of that group does not inherently grant production deploy rights.

Never place access tokens, passwords, private keys, or secrets in `catalog-info.yaml`, annotations, or TechDocs content. The Catalog and its APIs/plugins may be readable by many users and systems depending on policy. For endpoints returning sensitive data, enforce authorization in the backend and target system; hiding a UI button does not secure an API.

When plugins display CI or Kubernetes status, consider:

- Caller/task identity and per-system read permissions.
- Least-privilege tokens, lifecycle/rotation, and revocation capability.
- Filtering sensitive fields from responses, logs, and error messages.
- Auditing the actor and intent for infrastructure-mutating actions.

## 10. Designing Data Contracts Between Layers

A durable integration requires an explicit **data contract**: source, identifier key, structure, latency, permissions, and failure behavior.

| Contract attribute | Question to lock down | `invoice-api` example |
| --- | --- | --- |
| **Entity identity** | How is each record uniquely identified? | `component:default/invoice-api` |
| **Authority** | Who is allowed to edit each field? | `spec.owner` via PR; Group from IdP |
| **Provenance** | Where does the data originate? | Repository location and metadata URL |
| **Ingestion** | Who ingests, on schedule or event-driven? | Location in Git; IdP provider on schedule |
| **Transformation** | What gets validated/enriched? | Derive `ownedBy` relation from `spec.owner` |
| **Freshness** | Expected latency and how is it measured? | Measure time from PR merge to API owner update |
| **Conflict** | What if refs collide or data conflicts? | Single provider for Group; change owner via workflow |
| **Delete** | How is removal performed and approved? | Review registered locations before removing entities |
| **Security** | Who can read/write/integrate? | Portal permissions + Git/IdP permissions |
| **Observability** | Where are sync failures tracked? | Provider logs/events, entity processing status, metrics |

For external data sources, use an **entity provider** when proactively syncing entity sets by schedule, webhook, or pagination; use a **processor** when validating, transforming, or emitting relations inside the processing loop; and use a **direct plugin/backend API** when high-freshness runtime data is needed.

### Checklist for a New Integration

- [ ] One clear data owner exists for each critical entity/field.
- [ ] Stable identifier mapping exists between source systems and `kind:namespace/name`.
- [ ] Handling is defined for duplicate entities, failing sources, and invalid values.
- [ ] Sync latency metrics and processing error observability are in place.
- [ ] Update workflows go through the authoritative source with review/audit where needed.
- [ ] Plugins enforce execution permissions at the backend and external systems.
- [ ] Processes exist for renaming, transferring ownership, and decommissioning entities when services retire.

## 11. End-to-End Scenario: Transferring Service Ownership

**Scenario:** the Billing team hands over `invoice-api` to the Finance team. Catalog currently displays `team-billing`; the IdP already has `team-finance`. The requirement is to transfer ownership while preserving an audit trail.

| Step | Actor and data source | Expected outcome |
| --- | --- | --- |
| 1 | Org admin verifies `team-finance` in IdP | Group exists with valid members |
| 2 | Org provider syncs `Group` into Catalog | Entity `group:default/team-finance` is queryable |
| 3 | Service owner opens a Git PR updating `spec.owner` | Review history and handover rationale captured |
| 4 | PR merges; location/provider detects updated file | Raw `Component` updates |
| 5 | Processor resolves owner; stitcher updates final entity | `ownedBy` points to `team-finance` |
| 6 | User opens the service page in Backstage | Owner, team links, and contacts are accurate |
| 7 | Platform team reviews permissions in Git/CI/CD | Execution rights in target tools reflect the handover |

Important detail at step 7: **changing `spec.owner` does not automatically migrate Git or Kubernetes permissions**. If organizational workflows should automate that, implement separately authorized steps with impact review and auditing.

### When Step 5 Has Not Updated

Trace the failure along exact boundaries:

1. **In Git:** was the PR merged? Is the file on the right branch and path, with valid YAML syntax?
2. **In location/provider:** can the URL and integration read the updated content? Any credential, rate limit, or timeout errors?
3. **In processing:** are there validation warnings, relation errors, entity ref issues, or processing failures?
4. **In stitching/API:** does the Catalog API already return the new owner? If the API has it but the UI looks old, check caching or frontend state.
5. **In the org source:** has the `team-finance` entity been ingested by its provider? Does the `kind:namespace/name` ref match?

Inspecting stage by stage pinpoints the fix. Never manually patch the Catalog database to paper over a sync failure.

## 12. Architecture Practice Exercise

**Problem:** An enterprise uses GitHub for `catalog-info.yaml`, an IdP for groups, Jenkins for CI/CD, Kubernetes for running apps, and Prometheus for metrics. Design the `invoice-api` page in Backstage to show the owner, documentation, CI status, current deployment, and error rate.

**Requirements:**

1. Build a table for each field: authoritative source, display location, read path, write path, and required freshness.
2. Draw diagrams for two flows: **syncing metadata into the Catalog** and **plugin reading operational status**.
3. Write a sample `catalog-info.yaml` for `invoice-api` containing `spec.owner`, `spec.lifecycle`, `spec.system`, TechDocs reference, and source location. Include no secrets.
4. Describe the ownership transfer workflow when IdP and Git update at different times.
5. Propose at least three sync monitoring signals: provider errors, processing latency, missing entities/owners, and Catalog update lag.

**Evaluation criteria:** each field has exactly one accountable source; fast-changing data comes from appropriate live systems; write paths are governed; users see clear error states when external sources fail; ownership transfer does not implicitly grant extra execution privileges.

## 13. Self-Check Questions

1. Why should the Catalog API not be treated as the place to directly edit metadata ingested from Git?
2. At what boundary of responsibility do an `entity provider` and a `processor` differ?
3. How does `provider ownership` differ from `spec.owner`?
4. Why verify that the Group exists even when `spec.owner` holds a syntactically valid ref?
5. When a pipeline is running, should a plugin query the Catalog or CI/CD, and why?
6. What can happen if a provider mistakes an API error for an empty entity list?
7. Why does changing an owner in the Catalog not automatically grant deployment permissions?

**Hints:** the Catalog is a read-model layer; providers ingest raw entities from authoritative sources; processors validate/enrich; provider ownership governs ingestion while service ownership governs responsibility; a ref can point to a nonexistent entity; live status belongs to CI/CD; mistaken deletion can wipe entities; authorization must be enforced at the backend and target systems.

## References

- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/) — Catalog model scope and external boundaries.
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, errors, orphans, and entity deletion.
- [Backstage – External integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — choosing between entity providers, processors, and incremental providers.
- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — entities, metadata, `spec`, and ownership fields.
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — provenance, source location, TechDocs, and orphans.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — reading final entities.
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/) — organizational data, eventual consistency, and processor caveats.

Examples in this lesson are illustrative architectures. Actual provider behavior, orphan handling, authentication/permissions, and plugin behavior may vary by Backstage version and deployment configuration; verify against official documentation before operating.
