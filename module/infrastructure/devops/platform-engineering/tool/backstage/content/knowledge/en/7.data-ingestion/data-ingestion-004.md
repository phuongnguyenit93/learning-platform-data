# Connecting External Data Sources with the Appropriate Provider

> **Chapter: Data Ingestion.** In **DEVOPS_BACKSTAGE**, the Software Catalog must reflect software information and ownership managed in Git, identity systems, CMDBs, or internal platforms. Backstage offers several ways to ingest data: locations, integrations, entity providers, and processors. Choosing the right mechanism keeps data synchronized under control, avoids duplicates, and preserves authoritative sources.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between integrations, catalog locations, entity providers, and catalog processors.
2. Select the appropriate provider for a given data source and entity kind to synchronize.
3. Configure GitHub Discovery to discover descriptors in repositories.
4. Configure the GitHub Org provider to sync Users and Groups, while distinguishing identity sync from user login.
5. Design a scheduled or event-driven synchronization flow from an external system.
6. Understand full mutations, delta mutations, entity ownership, and data deletion behavior.
7. Handle pagination, rate limits, source errors, duplicate data, schema changes, and unresolved relations.
8. Establish security and operational criteria for portal integrations.

## 2. The Problem: Software Data Lives in Many Systems

An organization typically already has systems managing data before deploying Backstage:

- **GitHub/GitLab/Bitbucket/Azure DevOps:** repositories, descriptors, source code, and project metadata.
- **GitHub Organization, LDAP, or Microsoft Entra ID:** users, groups, and organizational structure.
- **CMDB or internal service registry:** systems, applications, resources, owners, and operational metadata.
- **Cloud/Kubernetes:** clusters, workloads, namespaces, and runtime status.
- **CI/CD and monitoring:** pipelines, releases, deployments, metrics, and health.

If all data is manually entered into many separate YAML files, information will quickly drift from the source of truth. For example, an employee switches teams in the identity system while dozens of Components still list the old Group as owner; a repository is archived while the entity remains; or the CMDB updates a service ID while the Catalog is unaware.

The goal of data ingestion is to **bring data from authoritative sources into Backstage's entity model**, then let the Catalog normalize, validate, link, and serve it to plugins.

```mermaid
flowchart LR
  GH["Git repositories"] --> P1["GitHub Discovery"]
  ID["Identity directory"] --> P2["Org / Directory Provider"]
  CMDB["CMDB / Service Registry"] --> P3["Custom Entity Provider"]
  P1 --> CAT["Backstage Catalog"]
  P2 --> CAT
  P3 --> CAT
  K8S["Kubernetes / Cloud"] --> OBS["Runtime integration"]
  CI["CI/CD / Monitoring"] --> OBS
  CAT --> UI["Developer Portal"]
  OBS --> UI
```

Catalog metadata and runtime data can appear together on the same entity page without needing to be ingested through the same mechanism. For example, the owner can come from a directory provider, the Component from a Git repository, and Pod status from the Kubernetes plugin.

## 3. Four Concepts to Distinguish

### 3.1 Integration: Connecting to and Accessing Sources

An integration provides the way Backstage communicates with an external system. Depending on the integration, it may provide a URL reader, API client, or credentials mechanism for plugins.

Example GitHub integration in `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

The token is an environment variable supplied to the backend by a secret store or deployment environment. Never commit real tokens to Git. This integration allows parts of Backstage to access GitHub as configured; on its own, it does not decide which repositories enter the Catalog.

### 3.2 Location: Pointing to a Specific Descriptor

A Location is a reference to a source that can contain entity descriptors, typically a URL to `catalog-info.yaml`:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments-service/blob/main/catalog-info.yaml
```

This fits when the number of locations is small, the list is statically managed, or you want to register a specific descriptor. The Catalog uses the URL reader and corresponding integration to read the file.

### 3.3 Entity Provider: Syncing a Set of Entities from an External Source

An entity provider sits at the boundary between a data source and the Catalog. The provider decides when to fetch data, how to paginate, how to transform records into entities, and how to submit changes to the Catalog.

Use a provider when you want to sync from a source system on a schedule or via events, such as:

- Scanning a GitHub organization to find repositories with `catalog-info.yaml`.
- Fetching Users/Groups from a GitHub Organization or directory.
- Transforming service records in a CMDB into Component/Resource entities.
- Syncing resources from an internal service registry.

A provider manages the set of entities it supplies. Therefore, the provider identifier must be stable and each entity should have a clear owning source.

### 3.4 Processor: Processing Entities in the Catalog Pipeline

A processor participates in the Catalog's entity processing loop. Processors can parse, validate, enrich metadata, create relations, or discover child entities according to designed logic.

Use a processor when you need to:

- Normalize or supplement fields based on already-ingested entities.
- Enforce rules for a kind or metadata.
- Handle a custom location type.

If the goal is to call an external API on a schedule to sync thousands of records, an Entity Provider is usually a better fit. Processors run inside the shared processing loop; a slow API call in a processor can slow down processing for all other entities.

### 3.5 Quick Comparison

| Mechanism | Primary Responsibility | Choose When |
|---|---|---|
| Integration | Provides connectivity, URL readers, and credentials | Plugins need access to Git/Cloud/Directory |
| Location | Registers a specific descriptor source | Source list is small and statically managed |
| Entity Provider | Discovers and syncs an entity set from an authoritative source | Periodic or event-driven sync is needed |
| Processor | Validates, transforms, enriches entities in the Catalog pipeline | Processing already-ingested entities or custom locations |

```mermaid
flowchart TD
  SRC["External data source"] --> CONN["Integration / API client"]
  CONN --> DISC["Entity Provider<br/>fetch and transform data"]
  DISC --> RAW["Input entities"]
  LOC["Catalog Location"] --> READ["URL reader / location processor"]
  READ --> RAW
  RAW --> PROC["Catalog processing pipeline"]
  PROC --> VAL["Validate + enrich + relations"]
  VAL --> DB["Catalog database"]
  DB --> API["Catalog API"]
  API --> UI["Portal UI"]
```

## 4. Choosing a Provider by Data Source Type

No single provider fits every system. Start by asking: what type of data does the external source manage, and which entity kinds does Backstage need to create?

| Data Source | Data to Bring into Catalog | Suitable Integration Approach | Notes |
|---|---|---|---|
| GitHub repositories | Components/APIs/descriptors in repos | GitHub Discovery provider | Scans repositories with catalog files by path/filters |
| GitHub Organization | Users and Groups | GitHub Org provider | Syncs organization structure, does not provide login |
| LDAP / Microsoft Entra ID | Users, Groups, and org relationships | Corresponding directory provider | Map attributes and namespaces |
| GitLab/Bitbucket/Azure DevOps | Descriptors or repo metadata | SCM integration/provider or location | Choose module matching SCM and version |
| CMDB / service registry | Components, Resources, Systems | Custom Entity Provider | Requires mapping and entity lifecycle management |
| Kubernetes | Runtime resources and workload status | Kubernetes plugin/integration | Separate runtime views from catalog ownership |
| CI/CD / Monitoring | Pipelines, deployments, metrics, health | Dedicated plugin/API integration | Typically displays operational state rather than creating new Components |

One source can supply multiple types of data. For instance, GitHub can supply descriptors for Components as well as Users/Groups via a separate provider. These two flows require separate configurations and access permissions.

## 5. Example 1: GitHub Discovery for Repositories

GitHub Discovery finds repositories within an organization or GitHub App and discovers descriptor files at configured paths. This is a good fit when many repositories follow a shared convention such as `catalog-info.yaml` in the root directory.

### 5.1 Installing the Backend Module

The GitHub entity provider is not included by default in every backend. Install the module:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

Register the module in `packages/backend/src/index.ts` under the new backend system:

```ts
const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));

// Other backend plugins...
backend.start();
```

If the backend already has `createBackend()` and the Catalog plugin registered, simply add the appropriate module to the existing setup. Do not create a second backend instance.

### 5.2 Configuring the GitHub Integration

In `app-config.yaml`:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Set `GITHUB_TOKEN` in the backend environment or secret manager. For private repositories, the token needs permission to read repository contents; GitHub integration documentation states the `repo` scope for a Personal Access Token. For a GitHub App, grant minimum required permissions, where `Contents: Read-only` is sufficient for reading component descriptors per the GitHub Discovery guide.

For large organizations, a GitHub App usually provides a clearer permission model and API rate limits. Verify permissions on the right organization and installation; having credentials in config does not prove the App is installed on the organization.

### 5.3 Configuring the Discovery Provider

Example:

```yaml
catalog:
  providers:
    github:
      acmeRepositories:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
          visibility:
            - private
            - internal
          topic:
            include:
              - backstage-catalog
            exclude:
              - archived-experiments
        schedule:
          frequency:
            minutes: 30
          timeout:
            minutes: 3
```

Explanation:

- `github` is the provider configuration group for GitHub Discovery.
- `acmeRepositories` is the provider ID you choose; keep it stable across deployments.
- `organization` specifies the organization to scan.
- `catalogPath` specifies the descriptor path inside repositories; common default is `/catalog-info.yaml`.
- `filters.branch` selects the branch. For example, `main`; branch filter values do not include slashes.
- `filters.repository` is a regular expression filtering repository names.
- `filters.topic` filters GitHub repository topics; e.g., accepting only repos with `backstage-catalog` and excluding repos with `archived-experiments`.
- `schedule.frequency` sets the run interval; `schedule.timeout` caps the duration of a single run.

The filters shown are illustrative examples. Choose patterns and topics based on real conventions, and avoid scanning the entire organization when only a subset of repositories is needed.

### 5.4 Verifying Discovery Results

1. Confirm the GitHub module is installed and the backend starts without errors.
2. Check that the integration points to the right GitHub host and credentials have read access.
3. Ensure the repository has a descriptor on the branch and path matching the config.
4. Check whether the repository satisfies the filters.
5. Wait for the first provider run or inspect scheduler/provider logs.
6. Open the Catalog and search for the entity by `metadata.name`.
7. Confirm the source location and owner/references are processed properly.

Discovery providers detect locations/entity descriptors. They do not fix YAML missing an owner or turn every repository into a valid Component. Repositories without a file at `catalogPath` or failing filters will not be discovered.

## 6. Example 2: GitHub Org Provider for Users and Groups

The GitHub Org provider fetches organizational data such as teams and members to create `Group` and `User` entities in the Catalog. This complements GitHub Discovery:

- GitHub Discovery: repository → descriptor → Component/API/Resource...
- GitHub Org: organization/team/member → Group/User.

**The GitHub Org provider is not an authentication provider.** It populates organizational data in the Catalog; users sign in to Backstage via a separately configured auth provider.

### 6.1 Installing the Module

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github-org
```

Register in the backend:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github-org'));
```

If also using GitHub Discovery, keep both modules in the same backend. They serve two distinct entity sources.

### 6.2 Configuring the Organization

Example:

```yaml
catalog:
  providers:
    githubOrg:
      - id: acme-production
        githubUrl: https://github.com
        orgs:
          - acme
        schedule:
          initialDelay:
            seconds: 30
          frequency:
            hours: 1
          timeout:
            minutes: 50
```

Points to note:

- `id` is a stable provider identifier; do not change it arbitrarily because entities are tied to the provider ID.
- `githubUrl` is GitHub.com or the corresponding GitHub Enterprise URL.
- `orgs` is the list of organizations to sync.
- `schedule` defines initial delay, run frequency, and timeout.
- The provider can configure page size and transformers to accommodate large organization datasets.

When syncing a single organization, Groups typically use the `default` namespace. When syncing multiple organizations, Group namespaces may be based on organization names to avoid name collisions. Verify entity refs after the first sync.

### 6.3 Permissions and Verification

The GitHub Org provider needs permission to read organization, team, and member data. For a PAT, check required scopes in the GitHub integration docs; for a GitHub App, verify App permissions and installation on the organization.

After running:

1. Open the Catalog and filter by kind `Group` and `User`.
2. Find Groups corresponding to GitHub teams.
3. Open a Group to inspect member lists and child groups.
4. Inspect User entities and mapped profile attributes.
5. Compare a Component's owner reference against the newly ingested Group entity.

If User/Group entities do not appear, check provider logs, organization permissions, and namespace configuration. Never manually create duplicate Groups to mask sync errors.

## 7. Example 3: Directory Providers and Identity Sources

Many enterprises manage users and groups in LDAP, Active Directory, or Microsoft Entra ID. In this case, use the corresponding integration provider/module to convert directory records into Users/Groups.

High-level flow:

```mermaid
sequenceDiagram
  participant DIR as LDAP / Entra ID
  participant INT as Directory integration
  participant PROV as Directory Entity Provider
  participant CAT as Backstage Catalog
  participant UI as Portal
  DIR->>INT: Users, groups, membership
  INT->>PROV: API/LDAP results
  PROV->>PROV: Map identity fields
  PROV->>CAT: Entity mutations
  CAT->>CAT: Validate + process relations
  UI->>CAT: Query Group/User
  CAT-->>UI: Entity data
```

Design steps:

- Identify source attributes for User: stable ID, display name, email, profile.
- Identify source attributes for Group: ID, display name, parent group, and membership.
- Define how source IDs map to `metadata.name` and namespace.
- Handle renames, team transfers, disabled accounts, and deleted groups.
- Designate an authoritative source if the same User/Group appears in multiple systems.
- Bring only necessary attributes into the Catalog; avoid syncing personal data that does not serve the portal.

Backstage provides integrations/providers for LDAP and Microsoft Entra ID depending on version/modules. Install the right backend module and follow that provider's configuration. Do not copy GitHub Org config to LDAP/Entra because schemas, authentication, and mappings differ.

**Distinguishing the two flows:**

| User/Group Sync | Sign-In (Authentication) |
|---|---|
| Creates User/Group entities in the Catalog | Authenticates users into Backstage |
| Supports ownership, membership, and discovery | Establishes app sessions/credentials |
| Uses directory/org entity providers | Uses auth providers |
| Does not automatically grant plugin permissions | Nor does it automatically grant all business permissions |

## 8. CMDB or Internal Service Registry Sources: Custom Entity Providers

If an internal system is the authoritative source for services/resources but lacks a built-in provider, you can write a custom Entity Provider to transform its data into Backstage entities.

### 8.1 Designing the Mapping Before Writing Code

Example CMDB response:

```json
{
  "serviceId": "svc-1042",
  "serviceName": "payments-api",
  "teamId": "team-payments",
  "serviceClass": "backend",
  "stage": "live",
  "repository": "https://github.com/acme/payments-api"
}
```

Mapping to Component:

| CMDB Field | Catalog Field | Rule |
|---|---|---|
| `serviceId` | Internal annotation | Preserve stable source ID for traceability |
| `serviceName` | `metadata.name` | Normalize into a stable entity name, check for duplicates |
| `teamId` | `spec.owner` | Map to an existing Group ref |
| `serviceClass` | `spec.type` | Map from an agreed value lookup table |
| `stage` | `spec.lifecycle` | Convert `live` to `production` per explicit rule |
| `repository` | `metadata.links` or annotation | Accept URLs only from approved hosts |

Do not copy source data into the Catalog blindly. Define which fields are authoritative, how to handle null values, deleted states, and conflicts with team-managed descriptors in Git.

### 8.2 Custom Provider Flow

```mermaid
flowchart TD
  A["CMDB / Service Registry API"] --> B["Entity Provider"]
  B --> C["Authenticate + fetch"]
  C --> D["Validate source records"]
  D --> E["Map to Backstage entities"]
  E --> F["Full / Delta mutation"]
  F --> G["Catalog processing"]
  G --> H["Catalog database"]
```

A provider needs:

1. **Stable identity:** a unique provider name so the Catalog can track entities owned by the provider.
2. **Source connectivity:** API client, authentication, timeouts, and pagination handling.
3. **Mapping:** transforms source records into schema-compliant entities.
4. **Mutation:** submits full snapshots or delta changes.
5. **Schedule/events:** selects sync cadence or handles incoming webhooks.
6. **Error handling:** logging, retry/backoff, data validation, and safeguards before entity deletion.

### 8.3 Entity Provider Mutation Examples

The following TypeScript snippet illustrates how to submit transformed snapshots to the Catalog. This is the core of the provider; module initialization, API client, and scheduler must be implemented according to your backend system/version.

```ts
import type { Entity } from '@backstage/catalog-model';
import type { EntityProviderConnection } from '@backstage/plugin-catalog-node';

async function publishSnapshot(
  connection: EntityProviderConnection,
  providerName: string,
  entities: Entity[],
): Promise<void> {
  await connection.applyMutation({
    type: 'full',
    entities: entities.map(entity => ({
      entity,
      locationKey: providerName,
    })),
  });
}
```

`type: 'full'` means the provider re-declares the entire entity set it owns. Previously owned entities absent from the new snapshot may be removed. Therefore, never invoke a full mutation with an empty array when the source API fails or returns partial results.

For small updates, a provider can send a delta:

```ts
await connection.applyMutation({
  type: 'delta',
  added: [
    {
      entity: newEntity,
      locationKey: providerName,
    },
  ],
  removed: [
    {
      entityRef: 'component:default/retired-service',
      locationKey: providerName,
    },
  ],
});
```

A delta mutation only adds/removes the specified entities. This is useful when the source provides webhooks/events or can accurately detect changed records. Exact mutation shapes and provider lifecycle APIs should be checked against the installed Backstage version.

### 8.4 Full, Delta, or Incremental?

| Type | Characteristics | Use When |
|---|---|---|
| Full | Resends complete snapshot; Catalog diffs new set against provider-managed set | Small/medium datasets where source can return a full snapshot |
| Delta | Sends only added/updated and removed entities | Source emits events or explicitly tracks changes |
| Incremental provider | Reads pages across multiple bursts with mark/sweep and backoff | Large datasets, long pagination, or cannot hold entire dataset in memory |

For large sources, full snapshots can consume significant memory and overload the processing queue. Delta is more efficient, though missing a delete event during Backstage downtime can leave Catalog state out of sync with the source. Incremental ingestion solves large paginated datasets using small ingestion bursts and a mark/sweep mechanism.

## 9. Choosing a Sync Strategy: Schedule and Events

### 9.1 Periodic Sync

Schedules fit sources without webhooks or when periodic full reconciliation is required.

Example GitHub Discovery running every 30 minutes:

```yaml
schedule:
  frequency:
    minutes: 30
  timeout:
    minutes: 3
  initialDelay:
    seconds: 30
```

Do not set overly short intervals if the source enforces rate limits or has many repositories. Measure run duration, API call counts, acceptable latency, and upstream limits.

### 9.2 Event-Driven Sync

For sources supporting webhooks, a provider can receive create/update/delete events and send corresponding delta mutations.

For example, GitHub Discovery supports events when configured with the appropriate Events backend module. Webhooks can emit `push`/`repository` events; the provider processes the event and updates the Catalog. Secure webhooks with a secret, verify signatures, and accept only required event types.

```mermaid
sequenceDiagram
  participant GH as GitHub
  participant WH as Webhook endpoint
  participant EV as Backstage Events
  participant EP as Entity Provider
  participant CAT as Catalog
  GH->>WH: push / repository event
  WH->>EV: Verify + publish event
  EV->>EP: Deliver topic
  EP->>EP: Fetch current source state
  EP->>CAT: Delta mutation
  CAT->>CAT: Process changed entities
```

Do not rely solely on webhooks. A periodic reconciliation schedule catches missed events, temporary endpoint outages, or provider interruptions.

### 9.3 Hybrid: Fast Events, Scheduled Reconciliation

A strategy well suited for portals:

- Events handle routine changes to minimize latency.
- Scheduled full/incremental sync reconciles state in case events were missed.
- Webhooks act purely as change signals; the provider re-queries the source for current state rather than trusting the full payload.
- Use idempotent mapping so repeated delivery of the same event does not create duplicate entities.

## 10. Managing Entity Lifecycle and Authoritative Sources

### 10.1 Every Entity Needs a Clear Owning Source

The Catalog tracks entities emitted by each provider. Avoid having two providers emit the same entity reference—for example, both GitHub Discovery and a CMDB provider creating `component:default/payments-api`.

Choose sources by data type:

- Git repositories own team-maintained technical metadata such as descriptions, tags, links, and `spec`.
- Directory providers own Users/Groups and memberships.
- CMDB owns resources or inventory metadata if it is the official source.
- Monitoring/CI integrations provide runtime and pipeline status via dedicated plugins.

If multiple sources must be combined, define which source owns which fields. One provider can create the base entity, while another processor or integration enriches data under rules that do not overwrite team-managed fields.

### 10.2 Deleting Entities When Records Leave the Source

A full mutation treats the new snapshot as the provider's entire current entity set. If a record disappears from the snapshot, the Catalog may remove the entity owned by that provider. A delta mutation removes specific entities via the `removed` list.

Therefore, guard against these situations:

- Source API returns empty due to an error, and the provider mistakes it for a valid snapshot.
- Pagination stops halfway, yet the provider submits a full mutation.
- Token permissions expire, leaving the provider able to read only part of an organization.
- A repository moves organizations or gets archived.
- A provider ID is renamed, causing the Catalog to treat it as a different source.

Before emitting a mutation with many removals, verify snapshot completeness, record counts, abnormal drop ratios, and source health. Consider threshold checks to reject suspicious snapshots or require confirmation for bulk deletions.

### 10.3 Provider ID and Orphan Strategy

A provider ID is a stable identifier. Do not rename a provider just to tidy configuration without a migration plan.

By default, entities created by a provider may be deleted by the Catalog when the provider is removed from configuration. Configuring `catalog.orphanProviderStrategy` changes how orphaned entities are handled, but should be chosen deliberately. Example:

```yaml
catalog:
  orphanProviderStrategy: keep
```

`keep` preserves entities created by an unconfigured provider when removed from configuration; this can leave stale data behind unless a cleanup process exists. Do not use this setting to mask a broken provider or lost authoritative source.

## 11. Controlling Catalog Rules and Permitted Entity Types

By default, the Catalog permits only a few basic kinds such as `Component`, `API`, and `Location`. When a provider needs to ingest `Group`, `User`, `Resource`, `System`, or `Template` into the Catalog, check `catalog.rules` and location/provider rules.

Example allowing additional required kinds:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Location
        - Template
        - Group
        - User
        - Resource
        - System
        - Domain
```

When `catalog.rules` is declared, the new list replaces the default list. Keep the core kinds the application still needs. For specific locations, narrower rules can be applied to accept only required kinds.

Kind allowance rules do not replace source authentication. You must still verify who can register locations, which providers can access external systems, and which entities are permitted into the Catalog.

## 12. Operations and Troubleshooting

| Symptom | Possible Cause | Checks |
|---|---|---|
| No GitHub entities appear | Module not registered, wrong provider config, or filter excludes repos | Backend startup logs, provider ID, branch, path, topics |
| GitHub API returns 401/403 | Token/App lacks permissions or wrong installation | Integration credentials, repo/org permissions |
| GitHub API rate limit | Scanning too many repos or schedule too frequent | API quota, schedule, page size, GitHub App |
| Users/Groups missing | GitHub Org provider not installed or lacks org permissions | Module, org list, provider logs, and token scopes |
| Users/Groups synced but cannot log in | Confusing entity provider with auth provider | Configure authentication separately |
| CMDB entities collide with Git entities | Two providers claim the same entity ref | Source-of-truth map, provider ownership |
| Mass entity deletion | Empty/partial snapshot, provider ID or scope changed | Inspect last fetch, pagination, mutations, and logs |
| Stale entities remain after source deletion | Provider didn't emit deletion or orphan strategy kept them | Check provider status and ownership |
| Owner does not resolve | Group/User not ingested yet or wrong namespace | Directory sync and entity references |
| Slow Catalog processing | Processor making slow upstream calls or queue overloaded | Processing latency, external calls in processors |
| Events do not update entities | Webhook not sent, wrong signature, or missing event module | Webhook deliveries, event topics, provider event logs |
| Data source timeout | Network, DNS, TLS, or upstream API issues | Connectivity from backend runtime, timeouts, and retries |

### 12.1 Layer-by-Layer Debugging Workflow

1. **Backend module:** verify the provider package is installed and registered in the backend.
2. **Integration:** check host, credentials, permissions, and reachability from the backend network.
3. **Provider configuration:** verify provider ID, organization/project, filters, path, and schedule.
4. **Data source:** confirm the API returns all records, pagination completes, and schema hasn't changed.
5. **Mapping:** verify entity ref, kind, namespace, owner, type, and required fields.
6. **Mutation:** inspect full/delta, added/removed, and deletion warnings.
7. **Catalog pipeline:** inspect processing errors, relation warnings, and processing latency.
8. **Frontend:** check the Catalog API/Network tab to verify the entity is stored and queryable.

Include request IDs/provider IDs in logs to trace events from fetch through mutation and processing. Never log tokens, webhook secrets, private keys, or full payloads containing personal data.

## 13. Hands-On Exercise: Choosing Providers for Three Data Sources

### Assignment

An organization wants to bring three groups of data into DEVOPS_BACKSTAGE:

- Repositories in GitHub Organization `acme` containing `catalog-info.yaml`.
- Teams and members in the same organization.
- An internal service list from a CMDB with a paginated API.

Design three separate ingestion flows.

### Part A — GitHub Repositories

1. Install `@backstage/plugin-catalog-backend-module-github`.
2. Configure the GitHub integration with required read-only credentials.
3. Add the GitHub Discovery provider, filtering organization `acme`, branch `main`, and path `/catalog-info.yaml`.
4. Choose a schedule appropriate for repository count and quota.
5. Verify Components are discovered in the Catalog.

### Part B — Organization Data

1. Install `@backstage/plugin-catalog-backend-module-github-org`.
2. Configure organization `acme` and a stable provider ID.
3. Grant read permissions for teams and members.
4. Wait for sync; verify Groups, Users, and memberships.
5. Confirm Component owner references resolve properly.

### Part C — CMDB

1. Define the service record schema, stable IDs, and mapping rules.
2. Design a custom Entity Provider with pagination and timeouts.
3. Choose full mutations for small snapshots, or an incremental provider if the dataset is large.
4. Handle deleted records, unexpected empty responses, and mid-pagination failures.
5. Propose logs, metrics, retry/backoff, and deletion safeguard thresholds.

### Deliverables

| Source | Provider | Entity Kind | Authoritative Source | Update Method |
|---|---|---|---|---|
| GitHub repos | GitHub Discovery | Component/API/... | Git repository | Schedule + optional events |
| GitHub org | GitHub Org | User/Group | GitHub organization | Schedule + optional events |
| CMDB | Custom Entity Provider | Component/Resource/System | CMDB | Paginated sync |

### Completion Criteria

- Explain why each provider was chosen.
- Do not confuse the GitHub Org provider with GitHub login.
- Establish stable provider IDs and clear entity ownership.
- Keep field mappings and entity references consistent.
- Define a schedule/event strategy and rate-limit handling.
- Guard against incomplete snapshots or mass deletions.
- Keep secrets out of source control and logs.

### Self-Check Questions

1. How does an Integration differ from an Entity Provider in responsibility?
2. When should static locations be used instead of GitHub Discovery?
3. How do GitHub Discovery and the GitHub Org provider produce different kinds of data?
4. Why is an Entity Provider generally better suited than a Processor for scheduled CMDB syncing?
5. Under what circumstances can a full mutation delete existing entities?
6. What risk does a delta mutation carry if a deletion event is lost?
7. When should an incremental entity provider be used?
8. Why does having User/Group entities in the Catalog not mean users can log in?
9. If two providers emit the same entity ref, what governance issue arises?

## 14. References

- [Backstage — External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/)
- [Backstage — GitHub Organizational Data](https://backstage.io/docs/integrations/github/org/)
- [Backstage — GitHub Locations and Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Custom Processors](https://backstage.io/docs/features/software-catalog/external-integrations/processors/)
- [Backstage — Incremental Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/incremental-entity-providers/)
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)

> **Version Note:** Backend modules, provider configurations, event support, and APIs may vary across Backstage versions. The GitHub Discovery and GitHub Org examples are based on current official documentation; for LDAP, Entra ID, GitLab, or internal systems, use the modules and schemas matching your deployed version. This exercise focuses on architectural choices and ingestion flows; a dedicated Content QA pass has not yet been performed.
