# Updating Descriptors and Verifying When Data Takes Effect

## Learning Objectives

After this lesson in the **Entity Lifecycle** chapter, you will be able to:

1. Update `catalog-info.yaml` through the proper authoritative source and review workflow.
2. Describe the milestones from when a change is merged until the final entity appears in the Catalog API.
3. Distinguish an entity provider's sync schedule from the Catalog's processing and stitching cycles.
4. Use the Catalog API to request a refresh and re-read the entity to confirm the data has taken effect.
5. Investigate stale data, un-updated relations, processing errors, and entity identity changes.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog is the metadata aggregation layer enabling developers to find services, APIs, owners, Systems, documentation, and dependencies. The metadata source typically lives alongside source code in Git, such as a `catalog-info.yaml` file. When the file changes, the information does not necessarily appear immediately on the portal: Backstage must detect the change, ingest the entity, and run processing and stitching before the final entity is served. This lesson guides you on updating the right source and verifying the exact point when the data takes effect.

## 1. The Descriptor Is the Declarative Source; the Catalog Serves Processed Data

A Component can be declared with a descriptor like this:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  title: Invoice API
  description: API for issuing and querying invoices
  annotations:
    backstage.io/techdocs-ref: dir:.
    github.com/project-slug: example-org/invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
  dependsOn:
    - resource:default/invoice-db
```

This file is a declarative contract maintained by the owning team. The Catalog reads the file from a configured location or provider, then processes it to produce the final entity. The final entity may contain fields not written directly in the descriptor, such as `relations`, UID, ETag, location management annotations, and processing status.

Therefore, when you need to change an owner, description, lifecycle, or dependency, update the descriptor at the authoritative source. Do not edit the final entity directly in the Catalog database to change a Git-managed value: the next ingestion run may overwrite it from the source, while also bypassing review and audit workflows.

## 2. Descriptor Update Workflow

For descriptors managed in Git, a standard workflow is:

1. Open the exact repository, branch, and `catalog-info.yaml` path used by the Catalog.
2. Confirm the current entity ref (`kind:namespace/name`) and referenced entities.
3. Edit the fields that need changing, leaving out-of-scope metadata untouched.
4. Validate YAML syntax, descriptor schema, and reference values.
5. Create a pull request, review the change per the team's workflow, and merge into the branch tracked by the location/provider.
6. Wait for the Catalog source to detect the change, then verify processing and the final entity.

Some Backstage applications may display an **Edit** button on the entity page. When Git integration and edit permissions are configured, this button can direct users to edit the source file or create a change in Git. Even when initiated from the portal, the change must still be saved to the authoritative source and follow the organization's review process.

### Confirming the Right File and Branch

A repository can have multiple descriptors or multiple branches. Before editing, check:

- What `metadata.name`, `metadata.namespace`, and `kind` does the open entity have?
- Which URL/path do the annotations or location metadata indicate the descriptor comes from?
- Which branch, directory, or file does the Catalog location point to?
- Does the provider monitor the exact repository and branch you just updated?
- Is there a duplicate descriptor with the same `kind`, namespace, and name from another source?

If you edit a file that is not ingested by the Catalog, the portal will not change. If multiple descriptors share the same identity, the Catalog may process only one source and record the others as duplicates; eliminate ambiguity at the source rather than repeatedly editing copies.

## 3. Milestones from Commit to Effective Data

Backstage processes entities through three main stages: **ingestion → processing → stitching**. This is why the merge timestamp and the time the final entity updates can differ.

```mermaid
sequenceDiagram
  actor Dev as Developer
  participant Git as Git repository
  participant Provider as Location / Entity Provider
  participant Catalog as Catalog Processing
  participant Stitch as Stitching
  participant API as Catalog API
  participant UI as Portal UI

  Dev->>Git: Commit and merge catalog-info.yaml
  Git-->>Provider: Change detected per provider mechanism
  Provider->>Catalog: Update raw entity
  Catalog->>Catalog: Validate and run processors
  Catalog->>Stitch: Send entity, relations, and errors
  Stitch->>API: Persist final entity
  API-->>UI: Return processed entity
  UI-->>Dev: Display new data
```

### T0 – Change Saved at the Source

T0 is when the commit or change is merged into the branch the Catalog is expected to monitor. At this milestone, Git has the new data, but you cannot yet conclude that the Catalog has read it.

If the change is still on a personal branch or an unmerged pull request, the source monitored by the provider may still return the old descriptor. Record the commit SHA, branch, and merge time as a reference baseline.

### T1 – Provider or Location Detects the Change

The entity provider decides how and when to fetch data from external sources. Providers may run on a schedule, react to events, webhooks, or use an integrated system's sync mechanism. Some location providers monitor location database changes; others actively scan sources on their own schedule.

There is no universal scan schedule across all providers. Check the configuration and implementation of the provider in use. A successful Git merge does not automatically mean the provider has emitted an update event.

### T2 – Processing Completes

The raw entity is passed through policies and processors. These steps may validate the schema, normalize data, enrich annotations, emit child entities, create relations, or record processing errors.

A syntactically valid YAML descriptor can still fail to produce expected results if an entity ref is wrong, the kind is disallowed, a `spec` field is invalid, or a processor encounters an error.

### T3 – Stitching Produces the Final Entity

Stitching combines the processed entity, relations, managed metadata, and error information into the final entity. The Catalog API serves the final entity once this process completes. This is the appropriate milestone for confirming that a change has taken effect in the Catalog.

### T4 – UI Renders the Update

After the Catalog API returns new data, the UI may need a page reload or query refresh. Caches in the frontend, plugins, or proxies may also cause users to see stale data briefly. Therefore, for accurate verification, read from the Catalog API first before checking how the UI displays it.

## 4. Do Not Confuse Provider Schedule, Processing, and Stitching

These mechanisms have distinct responsibilities:

| Mechanism | Responsibility | What It Does Not Guarantee |
| --- | --- | --- |
| **Entity provider / location** | Feeds new, updated, or deleted entities from authoritative sources into the Catalog | Does not guarantee the entity has finished processing and stitching |
| **Processing loop** | Runs policies and processors on ingested raw entities | Does not determine when all external sources are scanned |
| **Stitching worker** | Aggregates processed entity, relations, and errors into the final entity | Does not replace fetching new data from the source |
| **Frontend/plugin refresh** | Re-reads data to update the UI | Does not change the Git source or fix processing errors |

For example, `catalog.processingInterval` controls the Catalog's processing loop interval. It is not a universal sync schedule for all Git, LDAP, CMDB, or custom providers. Each provider decides how and when to emit changes. Lowering the processing interval does not necessarily make Git get scanned faster, but it can increase processing load and external system calls made by processors.

When setting expectations for update latency, consider provider schedules, processing load, stitching time, and frontend caching. Do not promise a fixed number without measuring in a real environment.

## 5. Requesting an Entity Refresh

The Catalog API provides the `POST /refresh` endpoint to request an entity refresh by `entityRef`. The endpoint lives under the Catalog API base path, typically `/api/catalog`.

Example request body:

```json
{
  "entityRef": "component:default/invoice-api"
}
```

Example API call:

```bash
curl -X POST "https://portal.example.com/api/catalog/refresh" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"entityRef":"component:default/invoice-api"}'
```

The token must be issued according to Backstage's identity and permission mechanisms; the example uses an environment variable to avoid writing real tokens into commands. Base URL and authentication requirements depend on the environment.

**A refresh is only a request for the Catalog to refresh the relevant entity.** A successful response does not prove the final entity has finished updating at the moment the response is returned. You still need to re-read the entity via the Catalog API and verify the expected fields.

Refresh also does not fix descriptors, merge pull requests, or force a custom provider to fetch data from an external system if that provider does not support such a mechanism. If the source has not changed or the provider has not emitted a new raw entity, the final entity may still retain its previous data.

## 6. Verifying the Final Entity via the Catalog API

The Catalog API returns **final entities**—the result after processing and stitching rather than the initial raw entity. The endpoint to read an entity by identifier takes the form:

```text
GET /api/catalog/entities/by-name/{kind}/{namespace}/{name}
```

Example:

```bash
curl "https://portal.example.com/api/catalog/entities/by-name/component/default/invoice-api" \
  -H "Authorization: Bearer $BACKSTAGE_TOKEN"
```

When verifying, cross-check the following sections:

| Field | What to Verify |
| --- | --- |
| `kind`, `metadata.namespace`, `metadata.name` | Correct entity and expected identity |
| `metadata.title`, `metadata.description`, `metadata.tags` | Edited metadata appears |
| `metadata.annotations` | Source annotations have new values; location-management annotations reflect the actual source |
| `spec.owner`, `spec.lifecycle`, `spec.system` | Declared fields are updated |
| `relations` | `ownedBy`, `partOf`, `dependsOn`, `providesApi`, or `consumesApi` relations reflect the new descriptor |
| `status` | Whether there are processing errors or warnings to resolve |

If you only need to verify specific fields, the Catalog API supports filtering and field selection on appropriate endpoints. For thorough checks, fetch the full entity so you do not miss relations or error details.

### Example Owner Change

Before update:

```yaml
spec:
  owner: group:default/team-billing
```

After merging the change:

```yaml
spec:
  owner: group:default/team-finance
```

Once the change takes effect, the final entity should have `spec.owner` pointing to `group:default/team-finance` and an `ownedBy` relation with the matching `targetRef`. The `team-finance` Group entity must also exist so the owner page navigates properly.

If `spec.owner` is updated but the relation is not as expected, check processing errors, the target entity, and custom processors. Do not manually alter `relations` in the response or the database.

## 7. Validating Before Waiting for the Catalog

Before merging, check:

1. YAML parses cleanly with no indentation or data-type errors.
2. `apiVersion` and `kind` are correct for the entity.
3. `metadata.name` and `metadata.namespace` follow naming conventions.
4. `spec` fields match the kind's descriptor format.
5. Entity refs such as owner, System, API, and Resource follow `kind:namespace/name`.
6. Target entities exist or are registered in the same sync flow.
7. Annotations point to the right repository, documentation, or resources.
8. The change does not introduce secrets into the descriptor or public metadata.

The Catalog API provides the `POST /validate-entity` endpoint to validate an input entity against the schema. This is a useful validation layer in developer tooling or CI, though it does not replace verifying whether a provider ingests the right source or whether target relations actually exist after processing.

## 8. Entity Identity Changes Require Special Handling

An entity ref is formed from `kind`, `metadata.namespace`, and `metadata.name`. Example:

```text
component:default/invoice-api
```

Changing `metadata.title` or `description` keeps the entity ref unchanged. Changing `metadata.name`, `metadata.namespace`, or `kind` changes the entity ref. This is an identity change in the Catalog, not merely editing a display label.

When changing identity, you need to:

- Determine the new entity ref and update every descriptor referencing the old ref.
- Update links in documentation, plugin mappings, template outputs, and external systems if any.
- Check whether other sources are still emitting the old entity ref.
- Track both the old and new entities in the Catalog, and handle removing the old source via location/provider workflows.
- Notify consumers using the Catalog API or links if the old ref was shared.

Do not use direct entity deletion APIs as a substitute for fixing the source managing the entity. An entity still emitted by an active location/provider may reappear on the next sync. Only delete orphaned entities or remove sources using the proper workflow.

## 9. Investigating When Data Has Not Taken Effect

| Symptom | Where to Check | Remediation |
| --- | --- | --- |
| Merged in Git, but Catalog is still stale | Branch, location URL, provider schedule/events | Confirm the right branch/file and that the provider detected the change |
| Refresh returned success, but API is still stale | Processing and stitching | Re-read later; check processing errors and job status |
| New entity does not appear | Location/provider, validation, allowed kinds | Confirm source registration, allowed kind, and valid refs |
| `spec.owner` updated, but relation is old | Processing, target Group entity, custom processors | Check target ref, processing errors, and final entity |
| Entity appears, but has processing errors | Backend processing status/logs | Fix YAML, policy, processor, or external source errors |
| UI is stale, but Catalog API is updated | Browser cache, frontend queries, plugin cache | Reload the UI or refresh cache per configuration |
| Old entity still exists after renaming | Old location/provider source and old entity ref | Update all references and remove the old source properly |
| Change is only in a pull request | Branch tracked by the Catalog | Merge into the configured branch or adjust the location |

### Recommended Investigation Flow

```mermaid
flowchart TD
  A["Descriptor changed"] --> B{"Merged to the right branch?"}
  B -- "No" --> C["Complete review/merge"]
  B -- "Yes" --> D{"Provider/location received change?"}
  D -- "No" --> E["Check location, provider schedule, webhooks, and logs"]
  D -- "Yes" --> F{"Any processing errors?"}
  F -- "Yes" --> G["Fix schema, refs, policies, or processors"]
  F -- "No" --> H{"Final entity API updated?"}
  H -- "No" --> I["Check stitching and Catalog status"]
  H -- "Yes" --> J{"UI updated?"}
  J -- "No" --> K["Check caching and frontend/plugin queries"]
  J -- "Yes" --> L["Confirm change is effective"]
```

This investigation path separates source errors, sync errors, processing errors, and rendering errors. Conclude that a change has taken effect only when the final entity in the Catalog API reflects the expected data.

## 10. Monitoring Update Latency and Reliability

For widely used portals, the Platform Engineering team should measure the time from when a change is merged until the final entity reflects it.

One way to measure:

1. Record the commit SHA and merge timestamp (T0).
2. Record when the provider/location detects or emits the raw entity (T1), if the integration provides events/logs.
3. Record when processing/stitching finishes or when the API first returns the new data (T2/T3).
4. Compute total latency `T3 - T0`; break down provider latency and processing latency separately when data is available.
5. Track p50/p95 percentiles, update success rates, processing errors, and entities stale beyond internal thresholds.

Not every provider supplies detailed timestamps for every milestone. If unavailable, start by comparing the merge time against when the Catalog API first returns the new value, then add observability to providers and the backend.

Do not set a universal SLA before measuring load and configuration. `processingInterval`, `stitchingStrategy.pollingInterval`, provider schedules, Git rate limits, and Catalog size all affect actual latency. Setting intervals too low can increase load or hit rate limits without resolving bottlenecks at the provider.

## 11. Hands-on Exercise

**Context:** Component `invoice-api` currently has owner `team-billing`, lifecycle `production`, and depends on `invoice-db`. The team decides to transfer ownership to `team-finance`, update the description, and add a relation to the `customer-api` API.

**Requirements:**

1. Write the `spec` section before and after the update in `catalog-info.yaml`.
2. List the checks to perform before creating the pull request.
3. Draw or describe milestones T0, T1, T2, and T3 from merge to final entity.
4. Write the `POST /api/catalog/refresh` request with the exact entity ref.
5. Write the `GET /api/catalog/entities/by-name/component/default/invoice-api` request and identify the fields to compare.
6. Describe how to troubleshoot if the new owner appears in `spec` while the relation has not updated.
7. Propose a metric to measure p95 latency from merge until the Catalog API returns the new data.

**Completion criteria:** Learners identify the right authoritative source, do not edit the final entity directly, distinguish a refresh request from refresh completion, and gather evidence from the Catalog API before announcing that the change has taken effect.

## 12. Self-Check Questions

1. Why is merging a pull request not enough to conclude an entity has updated in the Catalog?
2. How does an entity provider differ in responsibility from the processing loop?
3. Does `catalog.processingInterval` control the scan schedule of every provider?
4. Does `POST /refresh` guarantee the final entity is already updated when the response returns?
5. Why should you read the final entity from the Catalog API after requesting a refresh?
6. How does changing `metadata.name` differ from changing `metadata.title`?
7. Why should you not delete an entity maintained by a location/provider via direct deletion?

**Hints:** providers decide when to fetch and emit data; processing handles raw entities; stitching builds final entities; processing interval does not replace provider schedules; refresh is a processing request; Catalog API returns final entities; name belongs to the entity ref whereas title is a display label; entities emitted by an active source can reappear if deleted without addressing the source.

## References

- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/) — ingestion, processing, stitching, and when final entities appear.
- [Backstage – Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/) — reading final entities, querying by entity ref, refreshing, and validating.
- [Backstage – Refresh Entity API](https://backstage.io/docs/features/software-catalog/api/refresh-entity/) — requesting a refresh for an entity via `entityRef`.
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/) — locations, providers, processing interval, and stitching strategy.
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/) — choosing entity providers, processors, and incremental providers.
- [Backstage – Update a Component](https://backstage.io/docs/next/getting-started/update-a-component/) — editing `catalog-info.yaml` and updating a component via Git.

The examples in this lesson are reference flows. Change detection mechanisms, provider schedules, API permissions, and sync latency should be verified against your provider, Backstage version, and organization's actual configuration.
