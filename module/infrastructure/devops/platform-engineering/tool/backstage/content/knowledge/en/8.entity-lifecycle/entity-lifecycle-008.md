# Reconciling the Catalog with Sources of Truth and Checking Data Quality

## 1. Why Reconcile the Software Catalog?

The Software Catalog is only useful when the information inside accurately reflects what teams develop and operate. A Component might appear in the Catalog even though its owner changed; a System may have been renamed; a repository may be archived while the entity remains; an API reference might point to a non-existent entity. Without checks, the developer portal gradually becomes a stale directory, causing users to contact the wrong team, rely on wrong dependencies, or read outdated documentation.

In the **DEVOPS_BACKSTAGE** module, the Catalog connects ownership metadata with Software Templates, TechDocs, and DevOps integrations. Therefore, Catalog quality directly impacts the self-service experience: templates must produce valid owners, Component pages must point to the right repositories and documentation, and CI/CD plugins must attach status to the right entities.

To sustain quality, the platform team needs two continuous practices:

- **Reconciling with sources of truth:** identify which system holds authority over each metadata field and verify the Catalog accurately reflects that source.
- **Checking data quality:** verify entities have valid structure, unique identities, resolvable owners and relations, sufficient information, and up-to-date freshness.

The Catalog should not be treated as a place for ad-hoc manual edits to all data. It is an aggregation point providing a unified view from managed sources. When discrepancies are found, fix them at the authoritative source and let the Catalog re-ingest via the corresponding mechanism.

## 2. Identifying the Source of Truth for Each Data Type

A source of truth is the place recognized by the organization as authoritative for a piece of information. Not all metadata of an entity must come from the same system. For instance, the repository can be the source of truth for `metadata.name`, `spec.type`, and `spec.lifecycle`; the IAM system for User/Group lists; a CMDB or cloud inventory for certain Resources; and the CI/CD system for build/deployment status.

| Data | Candidate Source of Truth | How Catalog Receives Data |
| --- | --- | --- |
| Component metadata, description, type, lifecycle | `catalog-info.yaml` in the service repository | Location, discovery, or appropriate provider |
| Owner, User, Group, membership | Identity directory or organizational governance repository | Entity provider or centrally managed descriptors |
| Domain and System | Platform catalog repository or architecture registry system | Static location, provider, or descriptor |
| API contract | Repository containing OpenAPI/AsyncAPI definitions | API entity and URL/source reference |
| Cloud resources, databases, queues | CMDB, cloud inventory, or infrastructure system | Entity provider integrating that source |
| Build/deployment status | CI/CD or deployment platform | Plugin/backend integration; usually dynamic data outside entity descriptors |
| Technical documentation | Source repository or published documentation | TechDocs and reference metadata |

For every field, clearly document **who owns it, who can edit it, who syncs it, and update frequency**. If `catalog-info.yaml`, a provider, and manual edits all try to dictate `spec.owner`, teams will struggle to know which value wins during conflicts.

A simple ownership matrix can be agreed upon as follows:

| Field | Data Owner | Source of Truth | Action on Drift |
| --- | --- | --- | --- |
| `metadata.name` | Service team | Service repository | Fix descriptor or follow rename workflow |
| `spec.owner` | Service team and platform governance | Repository or directory per organizational convention | Fix at designated source; verify Group/User exists |
| `spec.lifecycle` | Service team | Service repository or release governance | Update lifecycle to match actual stage |
| Group membership | IAM/HR team | Identity directory | Resync via provider |
| Deployment status | Operations team | CI/CD or deployment platform | Refresh data via integration |

No single matrix fits every company. What matters is preventing two sources from having write authority over the same field without clear precedence rules.

## 3. Understanding the Catalog as a View Built from Data Sources

In most Backstage deployments, entities enter the Catalog from descriptors, locations, or entity providers. The Catalog reads, validates, processes, enriches metadata, and builds relations so the frontend can search and browse the software graph.

```mermaid
flowchart LR
    G[Git repositories<br/>catalog-info.yaml] --> I[Catalog ingestion]
    D[Identity directory] --> P[Entity provider]
    C[Cloud / CMDB] --> P
    I --> S[Catalog processing<br/>validate / process / stitch]
    P --> S
    S --> DB[(Catalog database)]
    DB --> UI[Software Catalog UI / API]
    CI[CI/CD platform] --> X[Operational plugin API]
    X --> UI
```

The Catalog database stores the processed view for fast querying. Relations such as `ownedBy`, `partOf`, `dependsOn`, and `providesApi` are formed from entity data and stitching. Deployment statuses or pipeline runs typically come from operational systems via plugins; do not treat a Catalog entity as a real-time record of every runtime metric.

This leads to a core principle: **do not directly edit Catalog-processed data to fix upstream discrepancies**. Fix the descriptor, provider, or authoritative system, then trigger/wait for ingestion and verify the result. Editing a view-only mirror means the next sync may overwrite the edit or reintroduce drift.

## 4. Two Main Ingestion Models: Locations and Entity Providers

Backstage has multiple mechanisms for bringing entities into the Catalog. Two common groups have distinct lifecycles:

| Mechanism | How It Works | Best Suited For |
| --- | --- | --- |
| Catalog locations | Register a URL/file or `Location` entity for the Catalog to read descriptors | `catalog-info.yaml` in Git, metadata managed by service teams |
| Entity providers | Plugins/providers discover data from external systems and submit entity mutations to the Catalog | Identity directories, cloud inventories, organization-wide discovery, or source APIs |

### Locations and Descriptor Lifecycles

A location points to where the Catalog reads descriptors—for example, `catalog-info.yaml` inside a service repository; the Catalog processes entities from that location. When the source changes, the Catalog refreshes to read new content. When a location is removed, entities depending solely on that location may become orphaned; inspect and handle them per organizational lifecycle policies.

### Entity Providers and Ownership of Entity Sets

An Entity Provider fits when an external system is the source of truth and an entity set must be synced over time. Providers connect to the Catalog through `EntityProviderConnection` and submit mutations. Conceptually:

- **Full mutation:** the provider publishes the entire set of entities it manages; entities previously supplied by the provider but absent from the new set may be removed from the provider-owned slice.
- **Delta mutation:** the provider publishes only additions and removals relative to the previous state.

This enables the Catalog to reflect a Group deleted from a directory or a Resource no longer existing in inventory. Design providers so entity identities are stable and mutations accurately represent the dataset owned by the provider. Never send a full mutation containing only partial data while the provider manages many other entities, as omitted entities may be removed from the Catalog.

Providers should not arbitrarily overwrite entities owned by another source. Design ownership and origins clearly, avoiding having both a location and a provider manage the same entity reference without controlled merging rules.

## 5. Reconciling via Stable Entity References

Before comparing data fields, identify the exact same entity on both sides. Backstage identifies entities using:

```text
<kind>:<namespace>/<name>
```

Examples:

```text
component:default/payments-api
group:default/platform-team
system:default/commerce-platform
```

Do not use `metadata.title`, display names, or repository URLs as primary comparison keys because those values can change or lack uniqueness. When comparing, normalize kind and namespace per Backstage entity reference rules; an omitted namespace is typically treated as `default`.

| Case | Reconciliation Result |
| --- | --- |
| `component:default/payments-api` in both source and Catalog | Same entity |
| `component:payments/payments-api` vs. `component:default/payments-api` | Two different entities because namespaces differ |
| `component:default/payments-api` vs. `resource:default/payments-api` | Two different entities because kinds differ |
| `payments-api` vs. full reference | Requires kind/namespace context to normalize before comparing |

In plugin code, use helpers from `@backstage/catalog-model` such as `parseEntityRef` and `stringifyEntityRef` to parse/normalize references. Avoid manual string splitting with `split`, as shorthand references may require default kinds or namespaces.

## 6. Data Quality Dimensions to Check

Catalog quality is more than valid YAML. An entity may parse cleanly yet lack an owner, point to a non-existent Group, use a non-standard type, or hold stale data.

| Quality Dimension | Check Question | Example Error |
| --- | --- | --- |
| Validity | Does the descriptor match the schema and allowed kinds? | Invalid `spec.lifecycle` structure or kind blocked by rules |
| Uniqueness | Is the entity reference unique? | Two sources both declare `component:default/payments-api` |
| Completeness | Are required fields per organizational standards present? | Production Component lacks owner or description |
| Referential integrity | Do references resolve to existing entities? | `spec.owner` points to an un-ingested Group |
| Consistency | Does metadata across sources carry the same meaning? | Repository says owner is Payments Team, while directory shows Platform Team |
| Freshness | Is data updated within SLA? | Component still exists after repository was archived |
| Accuracy | Do values reflect reality? | Lifecycle is `production` while service is already retired |
| Traceability | Are the source and responsible updater known? | Entity lacks identifiable repository/data owner |

Not every field is mandatory for every kind. For instance, `owner` may be mandated by the organization for production Components, while experimental entities have different policies. Define rules by entity type and lifecycle rather than applying a single contextless checklist of fields.

## 7. Checking Schemas, Policies, and Required Metadata

The Catalog processes entities using configured schemas and policies/processors. Beyond technical validation, organizations often need additional quality rules such as:

- Components must have `spec.owner`, and the owner must point to a managed Group/User.
- Production Components must have `spec.system`, `spec.lifecycle`, and a clear description.
- `spec.type` must belong to the published taxonomy.
- Repository or TechDocs annotations must follow organizational conventions if plugins depend on them.
- Entities with `dependsOn`, `providesApis`, or `consumesApis` must reference existing target entities.

Sample descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
  annotations:
    github.com/project-slug: acme/payments-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
```

The annotations in the example are only appropriate if the portal's GitHub and TechDocs integrations are configured accordingly. The presence of an annotation does not guarantee the repository exists or documentation builds cleanly; those require verification via separate integrations.

Policies/processors can validate or normalize entities at ingestion time. However, avoid stuffing every business rule into processors when teams need early feedback for authors. Checks that can run in pull requests should be placed in CI or template validation so creators receive feedback before Catalog ingestion.

## 8. Reconciling Sources and Catalog by Discrepancy State

When comparing a source-of-truth snapshot against the Catalog, classify findings into states with distinct actions:

| State | Meaning | Action |
| --- | --- | --- |
| Present and matching | Entity exists on both sides and owned fields match | Keep as-is; continue checking freshness |
| Missing in Catalog | Source has entity, but Catalog does not yet | Check location/provider, reader, schema, and ingestion errors |
| Missing in source | Catalog still has entity, but source of truth deleted/retired it | Verify deletion, check orphan/provider mutation, and clean up per policy |
| Field drift | Same entity, but field values differ | Identify field owner, fix at source of truth, and re-ingest |
| Duplicate identity | Multiple sources declare the same entity reference | Choose one owning source or design clear merging |
| Invalid relation | Owner/System/API/Resource reference fails to resolve | Add target entity or fix broken reference |
| Stale source | Source has not been updated within the specified timeframe | Contact data owner and handle per SLA |

Not every difference is drift needing a fix. Some fields are generated by the Catalog or processors, such as stitched relations, `metadata.uid`, `metadata.etag`, `metadata.generation`, `metadata.updatedAt`, or location/origin annotations. When comparing, compare only fields governed by the source of truth. Avoid treating Catalog-derived or internal fields as data the repository must sync back.

## 9. Controlling Duplicate, Orphaned, and Unmanaged Entities

### Duplicate Entities

An entity reference is a logical identifier. If two locations or providers emit entities with the same `kind`, `namespace`, and `name`, the Catalog may report conflict errors or reject one source. Find the true owning source and avoid registering duplicate descriptors through multiple ingestion paths.

### Orphaned Entities

In the Catalog, an entity can become *orphaned* when it is no longer referenced by an appropriate root location. For example, a `catalog-info.yaml` was previously read via a Location, and the repository or root location was deleted. Backstage can mark the entity with the `backstage.io/orphan` annotation to signal this state.

Orphaned does not mean **missing an owner**. An entity can have a valid `spec.owner` and still be orphaned because the location source no longer exists. Conversely, an entity lacking `spec.owner` can still be ingested from a valid location.

When an orphan is detected:

1. Verify whether the repository/location was deleted or had its URL changed unexpectedly.
2. Check whether the entity was moved to another provider or source.
3. Contact the data owner to decide whether to restore the source, re-register, or retire the entity.
4. Delete only after confirming the entity is no longer needed and lifecycle rules allow it.

For Entity Providers, the provider is responsible for reflecting its managed entity set via full/delta mutations. When an entity no longer belongs to the source, the appropriate mutation updates the provider-owned set. Do not use orphan cleanup as a substitute for proper provider sync logic.

## 10. Freshness, Drift, and Update SLAs

A valid entity that is outdated is still low-quality data. Organizations should set freshness SLAs by source type:

| Source | Example Suggested SLA | Signal to Monitor |
| --- | --- | --- |
| Git descriptor | Updated after every metadata-changing merge; ingestion finishes promptly per system capacity | New commit exists while Catalog holds old values |
| Identity directory | Synced on schedule agreed with IAM | Departed User/Group still appears in Catalog |
| Cloud/CMDB inventory | Per platform inventory cycle | Deleted Resource still has an entity |
| CI/CD status | Per deploy or webhook/event | Service page shows overly stale build run |

Specific SLA numbers must be based on change frequency, system load, and business requirements; do not apply the same interval to directory data, Git descriptors, and real-time deployment status.

To detect drift, run a periodic job reading snapshots from sources of truth and the Catalog API, normalizing entity references, comparing fields with clear ownership, and surfacing discrepancies. Reports should include snapshot timestamp, source, entity reference, drifting fields, and data owner for remediation.

## 11. Example Data Quality Check Logic

A simple quality check can verify required fields for a Component. This is plain TypeScript illustrating the logic; in a real application, fetch entities via the Catalog API or exported snapshots and use types/schemas matching your Backstage version.

```ts
type ComponentRecord = {
  kind: string;
  metadata: {
    name: string;
    namespace?: string;
    description?: string;
  };
  spec?: {
    type?: string;
    lifecycle?: string;
    owner?: string;
    system?: string;
  };
};

type QualityIssue = {
  entityRef: string;
  field: string;
  message: string;
};

function checkComponent(entity: ComponentRecord): QualityIssue[] {
  if (entity.kind.toLocaleLowerCase('en-US') !== 'component') {
    return [];
  }

  const namespace = entity.metadata.namespace ?? 'default';
  const entityRef = `component:${namespace}/${entity.metadata.name}`;
  const issues: QualityIssue[] = [];

  if (!entity.metadata.description?.trim()) {
    issues.push({
      entityRef,
      field: 'metadata.description',
      message: 'Component needs a clear description',
    });
  }

  if (!entity.spec?.type?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.type',
      message: 'Component needs a type from the taxonomy',
    });
  }

  if (!entity.spec?.owner?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.owner',
      message: 'Component needs to declare an owner',
    });
  }

  if (!entity.spec?.lifecycle?.trim()) {
    issues.push({
      entityRef,
      field: 'spec.lifecycle',
      message: 'Component needs to declare a lifecycle',
    });
  }

  return issues;
}
```

The snippet above only checks completeness of certain fields. It does not verify whether the owner exists, whether `type` belongs to the taxonomy, whether entity references are valid, whether the System is ingested, or whether data is fresh. Those checks require looking up Catalog snapshots/relations or the corresponding sources of truth.

Example output report:

| Entity reference | Field | Issue | Data owner |
| --- | --- | --- | --- |
| `component:default/payments-api` | `spec.owner` | Owner not declared | Payments Team |
| `component:default/storefront` | `spec.system` | System reference fails to resolve | Commerce Team |
| `component:default/daily-sales-aggregation` | Freshness | Source snapshot is older than SLA | Data Engineering |

Quality gates should classify errors by severity:

- **Error:** duplicate identity, invalid schema, unresolved required owner reference, or data risking wrong actions.
- **Warning:** missing description, non-conforming tags, or freshness approaching SLA.
- **Info:** metadata change synced, entity retired, or a field inapplicable to the entity type.

Do not block every change over a single warning. Define clear failure conditions by entity type and lifecycle.

## 12. Reconciliation and Remediation Workflow

An operational workflow can follow these steps:

```mermaid
flowchart TD
    A[Select source of truth and data owner] --> B[Collect source snapshot]
    B --> C[Read Catalog snapshot]
    C --> D[Normalize entity references]
    D --> E[Compare fields owned by source]
    E --> F[Run validity / completeness / relations / freshness]
    F --> G{Any discrepancies?}
    G -- No --> H[Record result and track SLA]
    G -- Yes --> I[Classify drift and severity]
    I --> J[Assign data owner to fix source of truth]
    J --> K[Ingest / refresh / provider mutation]
    K --> L[Verify Catalog and relations]
    L --> H
```

Step-by-step details:

1. **Lock scope:** select entity kinds, namespaces, and sources to check.
2. **Capture snapshots:** collect data from Git, directory, CMDB, or providers and the Catalog API at comparable timestamps.
3. **Normalize:** build full entity references, normalize values per schema, and exclude internal/derived fields from comparison.
4. **Reconcile:** compare fields owned by the source being audited.
5. **Run quality rules:** check validity, uniqueness, completeness, relations, freshness, and traceability.
6. **Classify and assign:** assign issues to data owners, recording source, timestamp, and required action.
7. **Fix at source:** update descriptors, directories, or inventories; do not manually edit Catalog records as a root fix.
8. **Resync:** refresh locations, wait for provider runs, or trigger provider mutations per integration design.
9. **Verify:** re-read entities, relations, and ingestion status to confirm discrepancies are resolved.

Prioritize errors affecting owners or self-service permissions over presentational issues like missing tags. Changing an owner requires review as it can impact operational accountability and approval flows.

## 13. Integrating Quality Checks into the Development Workflow

Do not wait until an entity is ingested into production to discover a broken descriptor. Place checks at multiple points:

| Stage | Appropriate Check | Feedback |
| --- | --- | --- |
| Service repository pull request | YAML parse, schema, required metadata, type taxonomy, owner format | Comment/check status for authors to fix before merge |
| Software Template | Require owner, type, lifecycle; generate compliant descriptors | Creators cannot submit form with missing metadata |
| Catalog ingestion | Entity policies, processors, relation stitching, and ingestion errors | Block or flag invalid data |
| Scheduled reconciliation | Compare source snapshots with Catalog, check freshness and orphans | Drift reports sent to data owners |
| Platform dashboard | Track % entities with owners, ingestion errors, stale data, and orphans | Platform team tracks quality over time |

Metrics to track:

- Percentage of Components with valid owners.
- Percentage of Components with System and lifecycle per policy.
- Count of unresolved entity references.
- Count of duplicate or orphaned entities awaiting handling.
- Age of the latest snapshot per source/provider.
- Latency from source change to Catalog reflection.
- Ingestion error counts by source and kind.

Metrics must be clearly defined. For example, valid owner rate must measure both field presence and that the owner entity resolves—not merely counting non-empty `spec.owner` strings.

## 14. Checklist and Completion Criteria

Before considering Catalog data high quality, confirm:

- [ ] Every entity type/field has a defined source of truth and data owner.
- [ ] No two sources co-own a single field without precedence rules.
- [ ] Entities are compared using canonical `kind:namespace/name` references.
- [ ] Internal or derived Catalog fields are not treated as upstream data requiring reverse sync.
- [ ] Descriptors conform to schema and the organization's type/lifecycle taxonomy.
- [ ] Entity references are unique; no unhandled duplicate identities exist.
- [ ] Owner, System, API, Resource, and dependency references resolve.
- [ ] Orphaned entities are investigated and handled per lifecycle; no uncontrolled bulk deletions.
- [ ] Providers use full/delta mutations matching their owned entity sets.
- [ ] Freshness and sync latency stay within per-source SLAs.
- [ ] Discrepancies are fixed at the source of truth, then re-ingested/refreshed and re-verified.
- [ ] Quality gates exist across pull requests/templates/ingestion and scheduled reconciliation.

Learners complete the topic **Entity Lifecycle — Reconciling the Catalog with Sources of Truth and Checking Data Quality** when they can identify metadata sources of truth, distinguish locations from entity providers, compare entities by stable references, detect drift/orphans, and build a verified remediation workflow. This forms the foundation for **DEVOPS_BACKSTAGE**'s Software Catalog to maintain reliable ownership and effectively power Software Templates, TechDocs, and DevOps integrations.
