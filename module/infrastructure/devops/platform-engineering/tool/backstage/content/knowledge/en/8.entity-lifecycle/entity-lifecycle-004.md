# Handling Relations to Non-Existent Entities

## 1. Lesson Objectives

Backstage's Software Catalog describes software through entities and the relations between them. A Component can declare a Group as its owner, belong to a System, provide an API, or depend on a Resource. These references help the developer portal answer who owns a service, what components belong to a system, and which consumers are affected when an API changes.

A common issue is that **the source entity has been received by the Catalog, while the target entity it references does not yet exist in the Catalog**. For example, a Component declares its owner as `group:default/payments`, but the `payments` Group has not been synced yet; or a service declares a dependency on Resource `resource:default/orders-db` while the database descriptor has not yet been ingested.

This lesson guides you on identifying and handling such relations within the entity lifecycle. After this lesson, you will be able to:

- Distinguish a syntactically valid entity reference from a target entity that actually exists.
- Identify dangling references and understand their impact on navigation in the Catalog.
- Inspect source entities, target entities, relations, and processing status via the UI or Catalog API.
- Fix broken references, add missing entities, or adjust sync sources.
- Handle entity renaming, namespace migration, and retirement without leaving stale relations behind.
- Establish metadata quality checks to detect unresolved references.

In the **DEVOPS_BACKSTAGE** module, maintaining accurate relations makes the Software Catalog a reliable map for ownership, Software Templates, TechDocs, and DevOps integrations.

## 2. Entity References and Target Entities Are Two Different Things

### 2.1. A Reference Describes an Identifier

An entity is typically referenced using the structure:

```text
<kind>:<namespace>/<name>
```

Examples:

| Reference | Expected Entity |
| --- | --- |
| `component:default/payments-api` | Component `payments-api` |
| `group:default/payments` | Group `payments` |
| `system:default/checkout` | System `checkout` |
| `api:default/payments-api` | API `payments-api` |
| `resource:default/orders-db` | Resource `orders-db` |

A reference tells the Catalog **which entity is the intended target**. It does not create that entity on its own, nor does it guarantee that the target entity's data source has been registered or synchronized.

### 2.2. A Descriptor Can Reference an Entity That Does Not Yet Exist

For example, the following Component declares an owner, System, API, and Resource:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/checkout
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/orders-db
```

Suppose the Catalog has ingested Component `payments-api` but has not yet ingested Group `payments`, System `checkout`, API `payments-api`, or Resource `orders-db`. In that case, the source metadata contains the references, but several targets cannot yet be opened or explored as full entities.

Key points to remember:

- A reference can be syntactically valid yet point to an entity that has not been ingested.
- The Catalog does not automatically generate a Group, System, API, or Resource just because a Component mentions them.
- Metadata relations and target entity existence must be checked separately.
- Exact relation processing/rendering also depends on processors, providers, and the Catalog version; inspect actual responses rather than inferring solely from the YAML file.

### 2.3. Dangling References

A **dangling reference** is a reference from a source entity to a target entity that cannot be found in the Catalog at the time of inspection.

```mermaid
flowchart LR
    C["Component: payments-api<br/>Ingested"]
    G["Group: payments<br/>Does not exist yet"]
    S["System: checkout<br/>Does not exist yet"]
    R["Resource: orders-db<br/>Does not exist yet"]

    C -. "ownedBy" .-> G
    C -. "partOf" .-> S
    C -. "dependsOn" .-> R
```

The diagram illustrates a state where the source has metadata, but the targets have not been resolved by the Catalog. Dashed lines denote an illustrative status, not a separate relation type in Backstage.

When the target entity does not exist yet, users may see the reference in metadata or relation responses but cannot open a full entity page for that target. Once the target entity is ingested later, the Catalog can complete navigation and represent inverse relations via stitching. You do not need to manually add an inverse declaration to “compensate” for a missing entity.

## 3. Common Causes

### 3.1. Target Entity Is Not Yet Registered

The repository contains a Component descriptor, while the Group/User or Resource descriptor has not been added to the Catalog. This commonly occurs when onboarding a new service before the organizational directory or infrastructure catalog has been synced.

For example, the team created `catalog-info.yaml` for `payments-api`, but the Group sync job from the identity provider has not run yet.

### 3.2. Source Exists but Has Not Been Ingested

The target entity has a YAML file in Git, yet the Catalog does not know where the file is. Possible causes include:

- The Catalog location has not been registered.
- The entity provider has not been configured for that repository or organization.
- The provider has not run its next sync cycle yet.
- The location has a rule allowing only certain kinds, filtering out the target entity.
- The repository is private, and integration credentials cannot read the source.
- The descriptor path or branch is incorrect.

### 3.3. Reference Has the Wrong Kind, Namespace, or Name

For example, the file declares:

```yaml
spec:
  owner: group:default/payments
```

whereas the actual target entity is `group:platform/payments-platform`. These two references are not equivalent: they differ in namespace and name. Similarly, `user:default/payments` cannot substitute for Group `group:default/payments`.

When checking, compare all three parts: **kind, namespace, and name**. If namespace is omitted in an entity descriptor, the Catalog typically uses the default namespace `default`; inspect the actual entity rather than guessing.

### 3.4. Target Entity Was Renamed or Deleted

A team rename, a database replacement, or splitting a System into two new Systems can leave Components holding old references. If the old target entity was deleted from the Catalog, un-updated sources can produce dangling references.

This is a data lifecycle issue: renaming or deleting an entity must go hand in hand with a plan to update entities referencing it.

### 3.5. Provider Only Syncs Partial Data

A source may contain multiple entities while the provider only discovers a limited scope. For example, a provider reads service repositories without syncing Groups; or a location only allows Components and APIs while the source also contains Resources.

Check provider scope, kind allow rules, credentials, refresh schedules, and sync logs. Do not conclude an entity does not exist merely because it is not found in a single location.

## 4. Determining Whether the Target Entity Actually Exists

### 4.1. Searching in the Catalog UI

1. Open the **Catalog** page.
2. Search by the target entity name, e.g., `payments`.
3. Filter by the corresponding kind, e.g., Group.
4. Open the result and confirm its namespace, name, owner, and metadata.
5. If there are no results, check the Catalog locations/providers responsible for bringing that entity in.

Searching by display name can be misleading if multiple entities share the same name across different namespaces. When handling references, verify the full entity reference.

### 4.2. Checking the Source Entity via the Catalog API

Assuming a local backend running on port `7007`:

```bash
curl -i http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api
```

If the Component exists, the response returns entity metadata and may contain a `relations` field. Inspect the relations to see which references the Catalog currently records and where `targetRef` points.

You can extract only the fields you need using `jq`:

```bash
curl -s http://localhost:7007/api/catalog/entities/by-name/component/default/payments-api |
  jq '{name: .metadata.name, owner: .spec.owner, relations: .relations}'
```

### 4.3. Checking the Target Entity

Try querying the target entity by exact kind, namespace, and name:

```bash
# Group owner
curl -i http://localhost:7007/api/catalog/entities/by-name/group/default/payments

# System
curl -i http://localhost:7007/api/catalog/entities/by-name/system/default/checkout

# Resource
curl -i http://localhost:7007/api/catalog/entities/by-name/resource/default/orders-db
```

If the API returns the entity, inspect its content and relations. If not found, re-check the reference and ingestion source. A 404 response indicates the entity is absent at the queried endpoint/identifier; it does not by itself tell you whether the cause is a missing file, wrong namespace, or unsynced provider.

### 4.4. Distinguishing Missing Entities from Descriptor Processing Errors

| Symptom | Possible Meaning | Action |
| --- | --- | --- |
| Source entity returns normally; target API not found | Target reference is dangling or target uses a different identifier | Inspect source descriptor and target sources |
| Source entity has processing errors | Problem with the descriptor or a processor | Read processing errors and fix the offending source |
| Both source and target not found | Location/provider has not ingested the entities into the Catalog | Check source registration and read permissions |
| Target exists, but relation is missing | Wrong source field, unprocessed, or relation not emitted | Check kind schema, fields, and processors |
| Target exists in a different namespace | Reference uses the wrong namespace | Update the reference to the right entity |
| API returns new data, but UI is stale | UI/cache or refresh has not updated yet | Reload, check response, and sync timestamp |

A reference pointing to a non-existent entity does not necessarily mean the source entity's YAML has syntax errors. Read the processing status and API response to separate structural errors from missing target data.

## 5. Remediation Workflows by Scenario

### 5.1. Adding a Missing Target Entity

If the target entity is a valid part of the Catalog, create the descriptor or configure the corresponding provider.

Example adding the `payments` Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Payments development and operations team
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
  members: []
```

Then:

1. Place the descriptor in the authoritative repository or metadata management source.
2. Register the location or configure the entity provider so the Catalog can read the source.
3. Check credentials, branch, path, and rules allowing the Group kind.
4. Wait for or trigger a refresh per the active provider/location mechanism.
5. Find the Group in the Catalog and confirm its entity reference.
6. Reopen the source Component to verify the relation is properly processed/displayed.

Do not create a duplicate Group if the organization already has a corresponding Group synced from an identity provider. Fix the source or reference to align with the canonical entity instead.

### 5.2. Fixing an Incorrect Reference

If the target entity already exists but the reference in the Component is wrong, fix the metadata at the authoritative source.

Before:

```yaml
spec:
  owner: group:default/payment
```

After, if the canonical entity is `group:default/payments`:

```yaml
spec:
  owner: group:default/payments
```

After making the change, commit according to the repository's review workflow and wait for the Catalog to re-ingest the entity. Do not edit the Catalog database directly to force the relation; the next processing run may overwrite manual changes and break traceability.

### 5.3. Updating the Namespace

Suppose the actual Group is `group:platform/payments` instead of `group:default/payments`. Update the source entities referencing that Group:

```yaml
spec:
  owner: group:platform/payments
```

Check related Components, APIs, and Resources. If multiple repositories use the same old reference, search and fix them centrally via pull requests or metadata management workflows; do not fix just one entity and leave other dangling relations in the graph.

### 5.4. Removing an Obsolete Relation

If a dependency no longer exists, remove or replace the field generating the relation on the source entity.

For example, a Component no longer depends on the old database:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  dependsOn:
    - resource:default/payments-db-v2
```

After updating, the Catalog will reprocess metadata and reflect the new relations per the pipeline. Confirm no other valid entity still needs the old database before removing the reference. Deleting a `dependsOn` line does not replace the actual database decommissioning process.

### 5.5. Target Entity Is an External System Outside the Catalog

Not every external resource needs an entity. If the goal is merely to provide a link to a dashboard, admin page, or external documentation, using `metadata.links` or plugin-supported annotations may be more appropriate.

Example:

```yaml
metadata:
  links:
    - url: https://monitoring.example.com/services/payments-api
      title: Service dashboard
      icon: dashboard
```

If you need to model an external resource as a dependency with relations, create a Resource entity and manage its lifecycle. If you only need navigation, a link can be simpler and more accurate than a dummy entity with no data source.

## 6. Inverse Relations When the Target Does Not Exist Yet

### 6.1. Source Relations and Targets

A relation can be read in the form:

```json
{
  "type": "ownedBy",
  "targetRef": "group:default/payments"
}
```

`type` indicates the relation direction from the source entity; `targetRef` indicates the intended target entity. When the target has not been ingested by the Catalog, you cannot open a full Group entity from that reference.

When the Group is ingested and the reference matches, the Catalog can display the inverse relation from the Group back to the Component. Example:

```text
Component -- ownedBy --> Group
Group     -- ownerOf --> Component
```

Do not manually add `ownerOf` to a Group descriptor to compensate for a missing Group or fix a dangling relation. Make both source and target entities exist and declare relations using standard fields; the Catalog handles relations according to its model.

### 6.2. Relation Pairs to Check

| Source Field | Relation from Source | Inverse Relation on Target |
| --- | --- | --- |
| `spec.owner` | `ownedBy` | `ownerOf` |
| `spec.system` | `partOf` | `hasPart` |
| `spec.domain` on System | `partOf` | `hasPart` |
| `spec.dependsOn` | `dependsOn` | `dependencyOf` |
| `spec.providesApis` | `providesApi` | `apiProvidedBy` |
| `spec.consumesApis` | `consumesApi` | `apiConsumedBy` |
| `spec.members` on Group | `hasMember` | `memberOf` |
| `spec.parent` on Group | `childOf` | `parentOf` |

When a target does not exist yet, inspect the source relations first to know exactly which entity is being referenced. After the target appears, open the target and confirm the corresponding inverse relation.

## 7. Lifecycle of a Reference When Entities Change

### 7.1. When Creating a New Entity

A stable onboarding workflow should bring target entities and source entities into the Catalog in a controlled sequence:

1. Identify the foundational entities required, such as Group and System.
2. Ensure those entities already have canonical metadata sources.
3. Create the Component descriptor with accurate owner/system/API/resource references.
4. Register or sync the Component descriptor.
5. Check the entity and relations after processing.

If provider sources sync asynchronously, there may be a window where a Component appears before its Group or System is ingested. Recognize this as an incomplete sync state.

### 7.2. When Renaming an Entity

Renaming an entity changes its entity reference—for example, changing Group `group:default/payments` to `group:default/payment-platform`. Components still referencing the old name must be updated.

Safe workflow:

- Identify the old and new entity references.
- Find entities referencing the old reference.
- Update owner, membership, or relation fields in authoritative sources.
- Bring the new entity into the Catalog and confirm it exists.
- Sync source entities.
- Verify relations from both sides.
- Only remove the old entity after valid references have finished migrating.

Do not assume changing `metadata.name` automatically updates every file referencing that entity.

### 7.3. When Retiring an Entity

Before deleting a Group, System, API, or Resource, check dependent entities and decide how to:

- Transfer ownership to a new Group.
- Move Components to a replacement System.
- Update consumers to a new API version.
- Migrate dependencies to a new Resource.
- Remove references if the relation is no longer valid.
- Transition the entity into a deprecated state per organizational conventions before removing its source.

The Catalog reflects ingested metadata. Removing an entity from a source can make it disappear after the provider/location updates, but it does not replace decommissioning the service, database, or API in runtime environments.

### 7.4. Controlled Transition and Removal

```mermaid
flowchart TD
    A["Detect reference to missing entity"]
    B["Verify kind / namespace / name"]
    C{"Does target entity have a valid source?"}
    D["Add or restore target entity"]
    E["Fix reference on source entity"]
    F["Remove obsolete relation from metadata"]
    G["Refresh / sync Catalog"]
    H["Check source relation and target inverse"]
    I["Close issue"]
    A --> B --> C
    C -->|"Yes"| D
    C -->|"No, target outside Catalog"| E
    D --> G
    E --> G
    C -->|"Relation no longer valid"| F
    F --> G
    G --> H --> I
```

This diagram represents an operational decision flow. Before deleting an actual entity or dependency, coordinate with owners and follow the corresponding change process.

## 8. Automatically Detecting Unresolved References

### 8.1. Static Checks in Repositories

A script or CI job can:

1. Read entity descriptors within the repository/organization scope.
2. Collect references from fields such as `owner`, `system`, `domain`, `dependsOn`, `providesApis`, `consumesApis`, `members`, and `parent`.
3. Build the set of declared entity references.
4. Compare the target reference set against existing entities from canonical sources.
5. Report references lacking a target or targeting the wrong kind/namespace.

Static checks are only accurate when the full set of entity sources is known. If Groups/Users are managed by an identity provider and Resources come from an infrastructure provider, CI in a single repository lacks enough data to conclude a target does not exist.

### 8.2. Post-Ingestion Checks

A post-check job can query the Catalog API to retrieve processed entities and relations. For each `targetRef`, the job checks whether the target can be found via the entity-by-name endpoint. Results can be classified as:

- **Resolved:** target exists and matches the reference.
- **Missing:** target not found in the Catalog.
- **Wrong target:** same name, but wrong kind or namespace.
- **Stale:** reference points to a retired entity.
- **Out of scope:** target lies outside Catalog scope by design, so a link/annotation should be used instead.

The job should produce reports and assign them to owners to fix, rather than automatically deleting references or production entities.

### 8.3. Metadata Quality Policies

An organization can stipulate:

- Production Components must have an existing owner.
- Owners must be valid Groups/Users per the organizational model.
- Systems and Domains must have targets when the corresponding fields are declared.
- API/Resource dependencies must point to managed entities or have explicit exceptions.
- Old references must be updated within a grace period after renaming/deprecation.
- Pull requests modifying metadata must be reviewed by the owning team or platform team.

These rules should reflect actual conventions; do not force every Component to declare every relation if the product model does not need them.

## 9. Practical Scenarios and Remediations

| Scenario | Symptom | Remediation |
| --- | --- | --- |
| Group not yet synced | Component has an owner; Group not found | Check identity provider/entity provider or add Group from canonical source |
| System not yet registered | Component has `spec.system`; System missing in Catalog | Register System descriptor or fix reference |
| API declared but not ingested | Component has `providesApis`; API not found | Add API entity and verify definition |
| Database Resource renamed | Component still depends on old Resource | Update `dependsOn` to new Resource after verifying migration |
| Wrong namespace | Target has same name, but reference does not resolve | Use the entity reference with the correct namespace |
| Provider filters out kind | File contains Group, but location only allows Component/API | Adjust allow rules or use an appropriate provider |
| Private repository | Provider/location cannot read target file | Grant minimal integration credentials and check logs |
| Unmanaged external entity | Reference points to a system not registered in the Catalog | Use links/annotations or explicitly manage a Resource entity |
| Deprecated entity | Source still points to old target | Migrate references and perform cleanup after verification |

## 10. Hands-on Exercise: Fixing Missing Owner and Dependencies

### Context

The Catalog already has Component `orders-api` with metadata:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
spec:
  type: service
  lifecycle: production
  owner: group:default/orders
  system: system:default/fulfillment
  dependsOn:
    - resource:default/orders-db
```

However, when searching the Catalog, you only see the Component; Group `orders`, System `fulfillment`, and Resource `orders-db` are not found.

### Steps

1. Call the Catalog API to fetch Component `orders-api`; record `spec.owner`, `spec.system`, `spec.dependsOn`, and `relations`.
2. Call the API using the entity references for the Group, System, and Resource; determine which targets truly do not exist.
3. Check the canonical metadata source for each target: Group from the organizational directory, System from the platform repository, Resource from the infrastructure repo or provider.
4. If a target is valid but not yet ingested, register the location or configure the provider so the Catalog reads the source.
5. If a target was renamed, update the Component's reference to the canonical identifier.
6. If a dependency no longer exists, confirm with the owner and then remove or replace the reference in the source metadata.
7. Wait for/trigger refresh per the sync mechanism; verify targets can be queried via the API.
8. Open the Component and each target; check `ownedBy`/`ownerOf`, `partOf`/`hasPart`, and `dependsOn`/`dependencyOf`.
9. Document the root cause and fix to incorporate into the onboarding checklist.

### Completion Criteria

- Accurately identify which references are dangling.
- Distinguish un-ingested targets from incorrect references.
- Add/fix the right metadata source without creating duplicate entities.
- Catalog API locates targets after sync.
- Relations from the source and inverse directions on targets are verified.
- Do not edit the Catalog database directly to force relations.
- Do not leave secrets or sensitive connection details in descriptors.

### Self-Check Questions

1. Why can a syntactically valid reference still point to a non-existent entity?
2. When the target API returns 404, which causes need checking?
3. Why should you not declare inverse relations manually to compensate for a missing target?
4. When renaming a Group, which Components need to be updated?
5. When should you use a metadata link instead of creating an entity reference?
6. Why might static CI in a single repository not know about Groups/Users from an identity provider?

## 11. Principles for Handling Relations to Non-Existent Entities

- Check the target's full **kind, namespace, and name**.
- Verify source entity, target entity, and processing status independently.
- Bring missing entities into the Catalog through authoritative metadata sources, or fix broken references.
- Do not create dummy entities, edit the Catalog database directly, or manually declare inverse relations to mask errors.
- When renaming or deleting entities, migrate references first before cleaning up.
- Use the Catalog API to verify targets and relations on both sides.
- Automate metadata checks when entity volume grows, while assigning findings to owners for remediation.
- Only create relations to entities meaningful within the Catalog model; use links for resources outside management scope.

## References

- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): entity concepts, references, and Catalog usage.
- [Backstage — System Model](https://backstage.io/docs/features/software-catalog/system-model/): kinds and relationships between entities.
- [Backstage — Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): entity descriptor format and declaring references.
- [Backstage — Catalog Architecture](https://backstage.io/docs/features/software-catalog/architecture/): ingestion, processing, stitching, and storage.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): locations, providers, and data source configuration rules.
- [Backstage — Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): querying entities and inspecting Catalog data.
