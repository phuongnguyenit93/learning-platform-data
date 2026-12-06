# Distinguishing Unregistering a Location from Deleting Entity Data

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Entity Lifecycle  
> **Objective:** Understand how the Software Catalog ingests and maintains entities from authoritative data sources; choose the right operation when needing to stop tracking a location, remove an entity from the Catalog, or delete definitions from a repository in the Backstage ecosystem.

## 1. Why Distinguish Between These Operations?

In Backstage, an entity displayed in the Software Catalog is typically generated from an external data source: a YAML file in Git, a registered Location, static configuration in `app-config.yaml`, or an entity provider integrated with GitHub, LDAP, or other systems. The Catalog continuously synchronizes data from these sources to build a processed, queryable entity representation.

When a component no longer needs to appear in the Catalog, identify the actual goal:

1. Do you need to stop tracking the **location** feeding data into the Catalog?
2. Do you need to remove an **entity record** from Catalog data?
3. Do you need to delete the **source definition** such as `catalog-info.yaml`, a repository, or an actual resource in another system?

These three actions affect different layers. Unregistering a location changes data source registration in the Catalog. Deleting an entity removes an entity record from the Catalog. Deleting a definition file affects the source of truth in Git. Deleting a repository, database, or workload is a change in an external system outside the Catalog and requires its own workflow.

A direct deletion on an entity still maintained by another source is usually not durable: the next processing cycle can bring the entity back. Conversely, unregistering a root location can remove more child entities than expected if all of them were emitted solely by that location.

## 2. Entity Lifecycle Model in the Software Catalog

The Catalog can be understood as a **continuously updated mirror** from authoritative data sources. It is not the sole original store for all metadata.

High-level processing flow:

~~~mermaid
flowchart TD
  Source["Authoritative source<br/>Git / app-config / external system"]
  Location["Location or Entity Provider"]
  Ingest["Ingestion<br/>receive raw data"]
  Process["Processing<br/>validate, transform,<br/>emit entities and relations"]
  Stitch["Stitching<br/>assemble final entity"]
  Catalog[("Catalog database")]
  API["Catalog REST API"]
  UI["Catalog UI / Plugin"]

  Source --> Location
  Location --> Ingest
  Ingest --> Process
  Process --> Stitch
  Stitch --> Catalog
  Catalog --> API
  API --> UI
~~~

Three main stages:

- **Ingestion:** an entity provider brings raw data into the Catalog. The provider manages the set of entities that it emitted.
- **Processing:** policies and processors validate, normalize, transform entities, emit relations or child entities, and record processing errors.
- **Stitching:** combines the processed entity with relations and error status to create the final entity returned by the Catalog API.

An entity only appears in the API after passing through processing and stitching. When the source file changes, the Catalog reprocesses to update the record. When the source is removed, the provider or entity processing graph determines which data is retained.

### 2.1. Location, Location Entity, and Described Entity

These concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Location registration | Registering a source address for the Catalog to ingest | URL to catalog-info.yaml in Git |
| Location entity | Entity of kind Location describing one or more targets | Location file with spec.targets |
| Component/API/Resource entity | Described software or resource entity | component:default/payments-api |
| Source of truth | Where the original definition is maintained | YAML file in repository or source system |
| Catalog record | Record ingested, processed, and stitched by the Catalog | Entity returned by the Catalog API |

A registered URL can create a root Location, and that Location entity can then point to multiple files containing Components, APIs, or Resources. Each entity can in turn lead to other entities via processors or the processing graph.

~~~mermaid
flowchart TD
  Registered["Location registration<br/>Root URL"]
  Root["Location entity"]
  A["Component<br/>payments-api"]
  B["Component<br/>identity-service"]
  C["API<br/>payments-api"]
  Registered --> Root
  Root --> A
  Root --> B
  A --> C
~~~

The arrows above depict source-generation relationships in the pipeline, not business `dependsOn` relationships between components. This source graph is used by the Catalog to know which entities are still retained by a parent.

## 3. Unregistering a Location

Unregistering a location removes a location registration from the Catalog. This operation is typically appropriate when the organization no longer wants the Catalog to monitor a URL or a subtree of data ingested from that location.

Example: a team registered a URL pointing to `catalog-info.yaml` in the `legacy-checkout` repository. After transferring ownership to a different Catalog provider system, the team wants to stop registering the old URL. They can unregister the location from the Catalog.

What happens:

- The location registration is removed from the Catalog.
- Entities brought in by the provider from that location are evaluated for removal.
- Child entities are deleted only if, after removing the root, no other parent/source retains them.
- The `catalog-info.yaml` file in Git remains intact unless the user deletes the file separately.
- Repositories, source code, TechDocs sources, and infrastructure resources are not deleted by unregistering.

### 3.1. One Location Can Generate Multiple Entities

Example repository structure:

~~~text
commerce-platform/
├── catalog-info.yaml
├── payments/
│   └── catalog-info.yaml
├── identity/
│   └── catalog-info.yaml
└── apis/
    ├── payments-api.yaml
    └── identity-api.yaml
~~~

The root file may declare a Location pointing to child files:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-platform-catalog
spec:
  type: url
  targets:
    - ./payments/catalog-info.yaml
    - ./identity/catalog-info.yaml
    - ./apis/payments-api.yaml
    - ./apis/identity-api.yaml
~~~

When registering the root location, the Catalog can ingest the Location entity and the referenced entities. If an operator unregisters the root location, the entire group of entities emitted by that root may be deleted from the Catalog if no other root keeps them.

This is why a location should be viewed as an **entry point of a data tree**, not just a single URL.

### 3.2. An Entity Can Be Referenced by Multiple Sources

The Catalog's source graph can have multiple parents pointing to the same entity. For example, `identity-api` is referenced from two different locations.

~~~mermaid
flowchart TD
  L1["Location A"] --> A["Component payments-api"]
  L1 --> API["API identity-api"]
  L2["Location B"] --> B["Component identity-service"]
  L2 --> API
~~~

If only Location A is unregistered, the `identity-api` entity can still be retained because Location B maintains it. The Catalog only deletes an entity when no other parent/source retains it.

Before unregistering a location, identify child entities, related locations, and whether entities are shared across multiple sources. Do not infer deletion scope from a single entity page.

### 3.3. Locations Statically Declared in app-config

Not every location is managed through the Locations API. Example:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://git.example.com/platform/payments/blob/main/catalog-info.yaml
~~~

Locations statically declared in `app-config.yaml` cannot be deleted via the Locations API. To stop tracking them, edit the source configuration, remove the corresponding entry, and redeploy Backstage per the organization's configuration workflow.

This differs from locations registered by users via the Catalog UI or API. Identify the source managing the location before attempting to unregister.

## 4. Deleting an Entity Directly from the Catalog

The Catalog REST API provides an endpoint to delete an entity by `metadata.uid`:

~~~http
DELETE /api/catalog/entities/by-uid/{uid}
~~~

This endpoint deletes an entity record by the Catalog's internal UID. Backstage documentation recommends this operation for orphaned entities—those no longer retained by any parent/source.

**Do not use explicit delete to remove an entity continuously updated by a location or provider.** If the source remains and keeps emitting that entity, the Catalog can re-ingest and reprocess it; the entity will reappear.

Example:

1. `payments-api` is still registered from a URL pointing to `catalog-info.yaml` in Git.
2. An operator calls `DELETE /entities/by-uid/{uid}`.
3. The entity is deleted from the Catalog at that moment.
4. The location still exists and keeps supplying the file.
5. The next processing cycle can recreate `payments-api`.

This behavior often causes confusion when operators expect deleting a record to make the entity vanish permanently.

### 4.1. UID vs. Entity Reference

Two common identifiers:

| Identifier | Example | Used For |
| --- | --- | --- |
| Entity reference | component:default/payments-api | Identifying an entity by kind, namespace, and name |
| metadata.uid | Catalog-assigned UUID | Identifying an entity record in the Catalog API, including DELETE by UID |

Do not use `metadata.name` or the entity reference in place of the UID in the `DELETE /entities/by-uid/{uid}` endpoint. Before calling the endpoint, fetch the entity via the Catalog API to get the exact `metadata.uid`.

The API returns `204 No Content` for a delete-by-UID operation even if that UID does not exist. Thus, a 204 status only indicates the request was processed per the endpoint contract; to confirm the entity is gone, query the Catalog again afterward.

### 4.2. When Is Explicit Delete Appropriate?

Explicit delete is typically appropriate for:

- Entities that are orphaned and need to be cleaned up from the Catalog.
- Entities created by a processor whose generating source has stopped emitting them.
- Entities with no remaining parent references that need removal after verification.
- Leftover records needing cleanup per Catalog governance workflows.

If the entity still has a parent, fix the source or remove the parent/reference first. Then wait for the Catalog to process so the entity becomes orphaned or is removed by policy, before using explicit delete if needed.

## 5. What Is an Orphaned Entity?

An entity becomes an orphan when the Catalog no longer sees a source relation from the parent that emitted it and no other parent retains the entity.

Example:

- Location A points to `payments-api`.
- A maintainer removes the `payments-api` target line from Location A.
- After the Catalog reprocesses Location A, the source edge to `payments-api` is removed.
- If no other location/provider references `payments-api`, the entity becomes an orphan.

The Catalog attaches the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/orphan: 'true'
~~~

An orphaned entity is not necessarily deleted the instant it loses its parent. The Catalog may keep the entity until explicit delete, automatic cleanup per configuration, or until another parent references the entity again.

### 5.1. The `orphanStrategy` Policy

The Catalog's default configuration automatically deletes orphaned entities. If you want to keep them for investigation or manual handling, configure:

~~~yaml
catalog:
  orphanStrategy: keep
~~~

With `keep`, orphaned entities remain present and can be displayed with an orphan indicator for operators to handle. This policy can be useful during source migrations or when investigating unlinked metadata.

Do not keep orphans indefinitely without a review process. Stale entities can cause the Catalog to display outdated information, creating confusion about owners or dependencies.

### 5.2. Orphans and Source Read Errors Are Two Different States

If a source file is deleted, a URL is unreachable, or YAML has syntax errors, the Catalog may record processing errors. This is not necessarily orphaning.

| Situation | Meaning | Action |
| --- | --- | --- |
| Parent stops emitting child entity | Source edge is cut; entity may become orphaned | Check parent and orphan policy |
| Source file is unreadable | Ingestion/processing error; Catalog may retain previous entity state and report errors | Check URL, access permissions, Git integration, and syntax |
| Entity emitted by provider, then provider signals removal | Provider emits a deletion event for the entity from its bucket | Identify the provider and affected child entities |
| Entity deleted directly while source still exists | Catalog can recreate the entity on the next processing run | Handle the location/source first |

Do not use entity deletion to hide a Git access error or YAML parse error. Fix the source error so the Catalog can resync accurate data.

## 6. How Entity Providers and Processors Affect Deletion

Backstage distinguishes two important extension mechanisms:

- **Entity providers** ingest entities from external sources and manage their own entity set. When a provider emits an event removing an entity from its set, the Catalog performs eager deletion on that entity and auxiliary data produced during processing, if no other parent retains them.
- **Processors** process ingested entities and can transform entities, emit relations, or emit child entities. Processors are not directly responsible for deleting/unregistering entities; when a parent stops emitting a child entity, the Catalog may mark the child entity as orphaned.

Some common sources:

| Source | Common Mechanism | What to Check When Removing |
| --- | --- | --- |
| Manually registered URL | Location provider | Location ID, child entity tree, and other co-referencing sources |
| catalog.locations in app-config | Static location provider | Remove config entry and redeploy |
| GitHub/GitLab discovery | Integration entity provider | Provider identity, discovery config, and bucket scope |
| LDAP/SCIM or org discovery | Integration-specific provider/processor | Identity source, memberships, and orphan policy |
| Custom processor | Processing pipeline | Parent/child edges, emitted entities, and orphan strategy |

If an entity provider previously supplied entities but is later removed from configuration, the Catalog has a policy to automatically remove entities managed by that provider. You can configure `orphanProviderStrategy: keep` if you need to retain those entities in the Catalog during a transition:

~~~yaml
catalog:
  orphanProviderStrategy: keep
~~~

`orphanProviderStrategy` applies to entities belonging to a provider that is no longer configured. It differs from `orphanStrategy`, which applies to entities orphaned by losing parent edges in the processing graph. These two settings are not interchangeable.

## 7. Comparing Operations and Choosing the Right Approach

| Goal | Appropriate Operation | Result in Catalog | External Source |
| --- | --- | --- | --- |
| Stop tracking a manually registered URL | Unregister location | Location registration removed; entities maintained solely by this root may be deleted | Git file remains |
| Stop tracking a static URL in app-config | Edit catalog.locations, redeploy | Static location is no longer supplied | Git file remains |
| Remove an orphaned entity | Explicit delete by UID | Entity record deleted from Catalog | Source file handled separately |
| Remove a component from source of truth | Delete/edit descriptor in Git, update Location if needed | Catalog reprocesses; entity may become orphan or be deleted per source/policy | Definition file deleted or changed |
| Delete a Git repository | Use Git provider or repository management workflow | Catalog receives source changes per ingest/provider mechanism | Repository and contents deleted per Git permissions |
| Delete a real database or workload | Cloud/Kubernetes/database workflow | Catalog does not delete runtime resources automatically | Real resource deleted in respective system |
| Refresh entity after source changes | Refresh entity | Catalog requested to reprocess entity | Does not delete location or files |

Remember that "deleting from Catalog" does not mean "deleting from Git," and "deleting from Git" does not mean "deleting running resources." The Catalog manages metadata and relations; infrastructure lifecycles remain with their respective deployment and operations systems.

## 8. Checking Locations and Entities Before Acting

Before unregistering or deleting, gather at least the following information:

1. Entity reference: `kind:namespace/name`.
2. Entity `metadata.uid` if explicit delete is needed.
3. Location registration currently providing the entity.
4. Location type: URL, file, or provider-managed source.
5. Parent entity and child entities generated from the location.
6. Other locations/providers that may co-provide or reference the entity.
7. Source of truth of the descriptor file and responsible owner.
8. Impact on Catalog UI, plugins, TechDocs, and related workflows.

### 8.1. Listing Locations

The Catalog API supports:

~~~http
GET /api/catalog/locations
~~~

The response includes location details such as `id`, `target`, and `type`. `id` is the identifier used when calling `DELETE /locations/{id}`.

To find locations associated with a specific entity, the API provides an endpoint by entity reference:

~~~http
GET /api/catalog/locations/by-entity/{kind}/{namespace}/{name}
~~~

Example:

~~~http
GET /api/catalog/locations/by-entity/component/default/payments-api
~~~

Actual paths may vary depending on `backend.baseUrl` and deployment configuration. Endpoints require appropriate access permissions; in environments using the permission framework, the caller must be authorized for the corresponding action.

### 8.2. Reading an Entity and Its UID

You can fetch an entity by UID:

~~~http
GET /api/catalog/entities/by-uid/{uid}
~~~

Or by entity reference:

~~~http
GET /api/catalog/entities/by-name/component/default/payments-api
~~~

Inspect the response to check:

- `metadata.uid`;
- `metadata.name`, `metadata.namespace`, `kind`;
- `metadata.annotations`, especially `backstage.io/orphan`;
- `relations`;
- source/processing status information if present in the entity response or UI.

If checking whether entities are orphaned, you can query:

~~~http
GET /api/catalog/entities/by-query?filter=metadata.annotations.backstage.io/orphan=true
~~~

Do not rely solely on an entity still appearing in the UI to conclude it is still retained by a source. Check annotations, ancestry/locations, and processing status.

## 9. Safe Location Unregister Workflow

Scenario: the Platform team stops managing an old Catalog URL. Definition files in Git must still be kept so the team can re-register or migrate to a new provider.

Workflow:

1. Identify the location registration to remove using `GET /locations`.
2. Inspect `target`, `type`, and location ID.
3. Look up entities provided by the location.
4. Inspect entity ancestry and other parents/sources.
5. Confirm with owners of each child entity that they are aware of stopping tracking.
6. Check whether the location is a static config in `app-config.yaml`.
7. If registered via API/UI, unregister the location per governance procedures.
8. If it is a static location, edit the config and redeploy.
9. Re-query the Catalog to confirm entities no longer retained by other sources have disappeared or reached the expected state.
10. Verify Git files remain intact if the goal was only to unregister.

### 9.1. Example Location Deletion API

After confirming the exact location ID, the API uses:

~~~http
DELETE /api/catalog/locations/{id}
~~~

The endpoint returns `204 No Content` on success. This operation mutates the Catalog; execute it only after verifying the location and scope of affected entities. Do not use the entity UID in place of the location ID.

If a location has many child entities, expect that removing the root may remove multiple entities. If an entity is still retained by another root, it may continue to exist.

### 9.2. Unregistering from the UI

In the Catalog UI, the action typically starts from the entity's action menu by selecting unregister. The UI may indicate that the entity is provided by a root location and warn about the scope of impact. Button names and confirmation flows vary across Backstage versions.

Before confirming, read the displayed location/root details. If the goal is only to remove one child entity, consider editing the target in the Location and source descriptor before removing the entire root location.

## 10. Workflow for Deleting an Orphaned Entity

Scenario: a repository removed a component from a Location, the Catalog reprocessed it, and the entity no longer has any parent referencing it. The entity is marked orphaned and needs cleanup.

Workflow:

1. Query the entity by reference and read `metadata.uid`.
2. Confirm the `backstage.io/orphan: 'true'` annotation.
3. Verify parents/locations no longer retain the entity.
4. Verify the entity is not supplied by another provider or location.
5. Confirm the source descriptor was handled via the Git workflow.
6. Check the `catalog.orphanStrategy` policy.
7. If the policy keeps orphans (`keep`), perform explicit delete after owner confirmation.
8. Call `DELETE /entities/by-uid/{uid}` with the exact UID.
9. Re-query the entity by reference; confirm no result remains.
10. Check logs/audit events and notify the owner if organizational policy requires it.

Example:

~~~http
DELETE /api/catalog/entities/by-uid/11111111-2222-3333-4444-555555555555
~~~

The UID above is an illustrative placeholder; do not use it in real environments. The API returns `204 No Content` even when the entity does not exist, making the post-delete query critical.

If the entity is not orphaned and still has an updating parent/source, address the source first. Repeatedly calling explicit delete does not resolve the reason the entity keeps being recreated.

## 11. Deleting Source Definitions and Impact on TechDocs and Software Templates

### 11.1. Deleting `catalog-info.yaml`

If the goal is to remove a component from the metadata system, change the source of truth:

- Delete the descriptor in Git or update the descriptor to remove the entity.
- If the descriptor is referenced by a Location entity, update `spec.targets` accordingly.
- If the file is automatically discovered by a provider, check discovery rules and sync cycles.
- Wait for the Catalog to re-ingest/reprocess and confirm the entity is removed or orphaned per policy.

Deleting the file without checking the Location/provider can cause source read errors rather than the intended removal. In particular, if a file becomes unreadable due to Git permissions or network issues, the Catalog may show processing errors; do not mistake that for a successful unregistration.

### 11.2. TechDocs Are Not Deleted Along with Catalog Entities

If an entity has TechDocs linked, unregistering a location or deleting the entity affects only the Catalog. Markdown documentation in Git, published artifacts, and objects stored in TechDocs storage are not automatically deleted with the entity.

If you want to remove documentation from the docs system, check separately:

- documentation sources in the repository;
- TechDocs build/publish pipelines;
- artifact storage locations (e.g., object storage);
- documentation links and caches;
- the organization's documentation archival or deletion workflow.

An entity disappearing from the Catalog may cause navigation links to TechDocs to vanish, while documentation artifacts still remain.

### 11.3. Software Templates Do Not Delete Created Artifacts

A Software Template can create repositories, component descriptors, pipelines, and other resources. Deleting a Template entity from the Catalog does not automatically delete repositories or resources created from previous runs.

Similarly, unregistering a component entity does not automatically stop Kubernetes Deployments, delete databases, or revoke credentials. Those actions belong to separate teardown/retirement workflows with owner checks and data protection policies.

## 12. Troubleshooting and Common Pitfalls

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| Entity deleted, but entity reappears | Location/provider still emits the entity | Check locations, providers, and ancestry |
| Location unregistered, but entity remains | Another parent/source co-maintains the entity, or it is a static location | Look up other locations, providers, and app-config |
| Entity disappeared, but Git file remains | Location registration was removed | Re-register the location if needed |
| Entity has orphan annotation | Parent stopped emitting entity and no other parent exists | Check orphanStrategy and source |
| Entity reports processing error | Unreadable file, invalid YAML, or integration failure | Check URL, Git permissions, parser, and logs |
| DELETE returns 204, but entity remains | Entity maintained by another source or already re-ingested | Re-query, inspect ancestry and providers |
| Cannot delete static location via API | Location comes from catalog.locations | Edit app-config and redeploy |
| Removing root location causes multiple components to vanish | Child entities were supplied solely by that root | Re-register location or edit root per plan |
| TechDocs still accessible after entity disappears | Documentation artifacts have an independent lifecycle | Check TechDocs pipeline and storage |
| Component disappears, but workload still runs | Catalog only manages metadata | Perform retirement workflow in Kubernetes/cloud |

### 12.1. Checklist for Diagnosing a Reappearing Entity

When an entity was deleted but later reappears:

1. Look up locations by entity reference.
2. Check `catalog.locations` in deployment configuration.
3. Check which entity provider manages the entity.
4. Check whether a parent entity still emits that entity.
5. Check whether processors/discovery rediscover the entity.
6. Compare the deletion timestamp against processing/refresh runs.
7. Take the right action at the maintaining source instead of repeating explicit deletes.

## 13. Hands-on Exercise: Unregistering a Location While Keeping the Source Repository

### Objective

Create a root Location pointing to two components in a test repository, then unregister the location and observe changes in the Catalog. The exercise does not delete repositories or workloads.

### Step 1 — Create Sample Data

Create the root `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: training-platform
spec:
  type: url
  targets:
    - ./payments/catalog-info.yaml
    - ./identity/catalog-info.yaml
~~~

Create component file `payments/catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: training-payments
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform
~~~

Create component file `identity/catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: training-identity
spec:
  type: service
  lifecycle: experimental
  owner: group:default/platform
~~~

Relative paths must match the location type and how Backstage reads files from the repository. Use a URL to a real repository in the lab if the environment does not support local file locations.

### Step 2 — Register the Location

- Open Catalog Import or use the `POST /locations` endpoint per lab permissions.
- Choose the location URL pointing to the root Location file.
- Optionally use `?dryRun=true` to analyze and inspect which entities the location will supply before persisting the registration.
- Confirm `training-payments` and `training-identity` appear in the Catalog.

### Step 3 — Record Source Relationships

- Query `GET /locations` and save the location ID, target, and type.
- Use `GET /locations/by-entity/component/default/training-payments` to identify the associated location.
- Open the entity page and inspect ancestry/orphan status if exposed by the UI.
- Record the child entities of the root Location.

### Step 4 — Unregister the Location

- Confirm the location ID and affected entities.
- Remove the location via the UI or `DELETE /locations/{id}` in the lab environment.
- Re-query the Catalog.
- Verify entities provided solely by this location have disappeared.
- Verify YAML files in Git remain intact.

### Step 5 — Re-register and Test Orphaning

- Re-register the location so the components appear.
- Edit the Location file and remove the `training-identity` target.
- Wait for the Catalog to reprocess.
- Observe whether the `training-identity` entity becomes orphaned or is cleaned up per policy.
- If the lab sets `orphanStrategy: keep`, use explicit delete by UID after confirming the entity is orphaned.
- Re-add the target to test whether the entity can be reclaimed.

### Expected Results

| Observation | Result |
| --- | --- |
| After registering location | Location and both Components appear in the Catalog |
| After unregistering root | Entities maintained solely by that root are removed from the Catalog |
| Repository after unregister | Descriptor files still exist |
| After removing one target | Child entity may become orphaned |
| After explicit delete of orphaned entity | Entity record is removed from the Catalog |
| After source emits entity again | Entity can be re-ingested and reappear |

## 14. Pre-Unregister and Pre-Delete Checklist in Production Environments

- [ ] Determine whether the goal is to stop tracking a location, delete a Catalog entity, or delete source/resources.
- [ ] Identify the source type: user-registered location, static config, entity provider, or processor.
- [ ] Record the location ID, target, and entity reference.
- [ ] Retrieve the exact `metadata.uid` if using explicit delete.
- [ ] Inspect ancestry and all parents/sources retaining the entity.
- [ ] Assess the scope of child entities that may be deleted when removing a root.
- [ ] Check whether the entity is co-referenced by multiple locations/providers.
- [ ] Identify owners and notify responsible teams.
- [ ] Check `orphanStrategy` and `orphanProviderStrategy`.
- [ ] Distinguish orphans from source access or parse errors.
- [ ] Do not use explicit delete for entities still updated by an active source.
- [ ] Re-query the Catalog after the operation to verify results.
- [ ] Inspect TechDocs, repositories, Software Template outputs, and runtime resources separately if retirement includes them.
- [ ] Log the operation per organizational audit/change-management policies.

## References

- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): ingestion, processing, stitching, orphaning, implicit deletion, and explicit deletion.
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/): entity query endpoints, refresh, Locations API, and delete entity by UID.
- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): static locations, readonly mode, `orphanStrategy`, and `orphanProviderStrategy`.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): metadata sources and registering components.
- [Backstage — Unregistering and deleting a component](https://backstage.io/docs/next/getting-started/unregister-delete-component/): illustrative UI workflow for unregistering and deleting.

> **Version note:** Catalog UI, permissions, and exact entity provider/processor behavior can change across Backstage versions. The endpoints and configurations in this lesson are based on current Software Catalog documentation; check the documentation for the version pinned in your repository before applying in production.
