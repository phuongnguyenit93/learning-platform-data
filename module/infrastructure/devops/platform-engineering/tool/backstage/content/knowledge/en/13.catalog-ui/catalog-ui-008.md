# Verifying the Experience When Metadata Is Missing or Integrations Are Unconfigured

## Learning Objectives

After this lesson in the **Catalog UI** chapter, you can:

1. Verify the Catalog list page and entity detail page when optional metadata is missing.
2. Distinguish empty data from entities that failed processing, are pending processing, or are hidden by filters.
3. Identify why an integration tab/card does not appear when a plugin, backend, annotation, or data source is not ready.
4. Inspect TechDocs, Kubernetes, API docs, and SCM links across configuration layers.
5. Design empty states and missing-data messages that help users understand the next step.

In the **DEVOPS_BACKSTAGE** module, the Software Catalog is the starting point for developers to find services, owners, APIs, documentation, and DevOps tools. Real-world data is not always complete: a Component may lack a description, tags, or documentation links; a plugin might not be installed yet; the backend might not be connected to a cluster; or an annotation linking to an external system might not be declared. This lesson guides you through testing the user experience in those situations and pinpointing the exact layer that needs attention.

## 1. Viewing the Catalog UI as the Result of Multiple Layers

An entity page does not depend solely on its descriptor. The user experience is produced by multiple coordinating layers:

```mermaid
flowchart TB
  SOURCE["Descriptor / Entity Provider<br/>metadata, relations, annotations"]
  CATALOG["Catalog Backend<br/>ingestion, processing, stitching"]
  ENTITY["Final Entity"]
  FRONT["Catalog Frontend<br/>list, filters, entity page"]
  EXT["Frontend Extensions<br/>cards, tabs, actions"]
  BACK["Backend Integrations<br/>API, credentials, permissions"]
  SYSTEM["External Systems<br/>Git, Kubernetes, CI/CD, TechDocs storage"]
  USER["Developer Experience"]
  SOURCE --> CATALOG
  CATALOG --> ENTITY
  ENTITY --> FRONT
  ENTITY --> EXT
  EXT --> BACK
  BACK --> SYSTEM
  FRONT --> USER
  EXT --> USER
```

When expected information does not appear, identify which layer it belongs to:

| Layer | Examples | Signs When Missing |
| --- | --- | --- |
| Source metadata | description, tags, spec.owner, annotations | A field or link has no value |
| Catalog processing | YAML, schema, entity references, processors | Entity is pending, failed, or has processing errors |
| Frontend extension | TechDocs, Kubernetes, API docs tabs, custom cards | Tab/card is not installed or does not match filter |
| Backend integration | Catalog API, TechDocs backend, Kubernetes backend, SCM integration | UI may render but fails to fetch data |
| External system | Git provider, cluster, pipeline, object storage | Connectivity, credentials, permissions, or source data issues |
| Authorization | Permission policies and permissions on target systems | User cannot see or execute an action |

A missing tab does not automatically mean the entity is wrong. A rendered card with no data does not prove the backend is connected successfully either. Testing should record expected states at each layer.

## 2. Preparing a Test Entity with Minimal Metadata

To test behavior when optional metadata is missing, create a valid Component while intentionally omitting fields such as description, tags, system, and integration annotations.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api-sparse
  namespace: default
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
```

This example retains the required Component fields (spec.type, spec.lifecycle, spec.owner) and omits optional metadata. team-billing should be an existing Group in the Catalog to verify complete owner linking.

Compare with a Component that has rich metadata:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  namespace: default
  title: Invoice API
  description: Invoice issuance and lookup API
  tags:
    - java
    - spring-boot
  annotations:
    github.com/project-slug: example-org/invoice-api
    backstage.io/techdocs-ref: dir:.
    backstage.io/kubernetes-id: invoice-api
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
  system: billing-platform
```

Having both entities lets you compare the UI in the same environment. Do not add a root `status` field into the descriptor to fake processing states; Catalog processors populate `status` in the final entity based on processing results.

### Distinguishing Required vs. Optional Fields

For kind Component, `spec.type`, `spec.lifecycle`, and `spec.owner` are required per the descriptor format. `spec.system`, `spec.providesApis`, `spec.consumesApis`, `spec.dependsOn`, `metadata.description`, `metadata.tags`, and `metadata.annotations` are common optional fields.

This creates two distinct testing categories:

- **Missing optional metadata:** the entity can still be processed and displayed; the UI must present remaining information clearly.
- **Missing required fields or invalid schema:** the entity may fail to process successfully; inspect Catalog errors rather than treating this as a normal empty state.

Do not intentionally omit `spec.owner` from a Component just to test empty-state UI, because that is a descriptor error. To test a non-existent owner link, keep a syntactically valid `owner` field pointing to an unregistered Group; that is a different scenario from omitting the owner field.

## 3. Verifying the Catalog List Page

The Catalog index page typically displays entities alongside filters for kind, type, owner, lifecycle, tag, namespace, and processing status. Initial filter settings can hide an entity from the current list even when the entity exists.

In the default experience described by Backstage documentation, the initial list commonly filters by Kind = Component, Owner = Owned, and Processing Status = normal. Depending on version and frontend config, initial values may vary.

### When an Entity Does Not Appear

Check step by step:

1. Switch Owner from Owned to All so results are not scoped to the signed-in user's ownership.
2. Switch Kind to the target entity type, or view all kinds if supported by the UI.
3. Check Namespace; the entity might live outside `default`.
4. Clear lifecycle, type, tag, and search string filters.
5. Check Processing Status; the list shows only normal entities if the filter is set that way.
6. Verify whether the entity actually exists in the Catalog API.

For example, a Component owned by `team-billing` will not appear in Owned mode if the current User does not belong to that Group. That is ownership filtering behavior, not evidence that the Component was deleted.

### When Table Columns Are Empty

The Component list page typically includes columns such as Name, System, Owner, Type, Lifecycle, Description, Tags, and Actions. Several fields are optional. Confirm that:

- Name can still identify the entity.
- Owner and Type reflect declared metadata.
- System is blank if the Component does not declare `spec.system`.
- Description and Tags have no values when omitted from the descriptor.
- View/Edit actions appear or operate only according to configuration, integrations, and current permissions.

Do not fill empty slots with placeholder strings like `healthy`, `production-ready`, or a default owner. If a field is important to the organization, report missing metadata and guide the owner to add it at the authoritative source.

### Configuring Default Filters

In the new frontend system, filters and the Catalog page are configured via extensions in `app-config.yaml`. Example changing the initial Kind filter:

```yaml
app:
  extensions:
    - catalog-filter:catalog/kind:
        config:
          initialFilter: component
    - catalog-filter:catalog/list:
        config:
          initialFilter: all
```

You can disable certain default filters:

```yaml
app:
  extensions:
    - catalog-filter:catalog/lifecycle: false
    - catalog-filter:catalog/tag: false
    - catalog-filter:catalog/processing-status: false
```

This is new frontend system configuration. Apps still using the legacy frontend system customize `CatalogIndexPage` differently; do not copy new frontend extension configuration into a legacy app without checking the version.

## 4. Verifying the Entity Detail Page

When opening a Component, inspect each area of the page:

| Area | Typical Data | When Metadata or Integration Is Missing |
| --- | --- | --- |
| Header | Entity name/title, kind, tags, actions | May fall back to entity name if title is missing; must never show `undefined` |
| About | Description, owner, lifecycle, type, system, domain | Optional fields may be blank; owner needs separate verification |
| Relations | Owner, System, API, dependencies, subcomponents | Undeclared relations will be absent; missing targets need investigation |
| Links | Links to docs, repository, dashboard | No links when metadata or integration mappings are undeclared |
| TechDocs | Technical documentation | Tab or docs page may be absent if TechDocs is not enabled |
| Kubernetes | Workloads and cluster status | Present only when plugin, backend, annotations, and cluster data align |
| API docs | Contracts and providers/consumers | Requires API entities, relations, and matching frontend extension |

The Entity Presentation API can render friendly names based on `metadata.title` or `spec.profile.displayName`. When those are absent, the UI still needs a stable fallback derived from the entity reference. When writing custom cards, use `EntityDisplayName` or `useEntityPresentation` rather than manually formatting ref strings everywhere.

### Relations and Owners

When a Component declares `spec.owner`, the Catalog generates an `ownedBy` relation to the User or Group. If the owner entity does not exist yet, users cannot open the owner profile page or may see incomplete relation info. Inspect both entities and `targetRef`.

Open the Relations section and use Catalog Graph to inspect relation direction. Kind, Relations, Max Depth, and Direction filters help narrow the diagram. When no relations are declared, the UI must not infer dependencies from repository names or tags.

## 5. Distinguishing Missing Metadata from Processing Errors

This is the most critical distinction when testing the experience. An entity missing a description can still be valid; an entity missing a required field may fail to appear in the Catalog altogether.

| State | Meaning | How to Check |
| --- | --- | --- |
| Optional metadata absent | Entity is still valid, just missing display info | Open final entity and compare against descriptor |
| Relation target missing | Reference does not resolve to a target entity | Check the referenced Group/System/API/Resource |
| Pending | Entity discovered or queued but not finished processing | Check Catalog status and wait time |
| Failed | YAML/schema/processor error prevented processing | Read processing errors and raw entity |
| Orphan | Entity lost management link from parent source | Check location/provider and entity emission source |
| Valid entity filtered out | UI filter excludes the entity | Clear filters and re-query |

### Pending and Failed

The Catalog Unprocessed Entities plugin provides a UI for inspecting pending or failed entities:

- Pending: entity is awaiting processing or was discovered but not finished yet.
- Failed: entity has parse or validation errors preventing processing completion.
- Raw view: inspect the input entity definition as JSON for troubleshooting.

This plugin is not always pre-installed. In the new frontend system, you need backend module `@backstage/plugin-catalog-backend-module-unprocessed`, frontend package `@backstage/plugin-catalog-unprocessed-entities`, and route `page:catalog-unprocessed-entities` enabled. Without this page, inspect logs/backend events or the Catalog API with admin permissions.

Example enabling the route:

```yaml
app:
  extensions:
    - page:catalog-unprocessed-entities
```

In the legacy frontend system, the route is registered manually. The configuration above is for the new frontend system.

### Missing Relation Targets Are Soft Errors

A relation like `ownedBy` or `dependsOn` may point to an entity not yet ingested. This is normally a data-model soft error and should not cause a processor to throw and reject the entire entity. Keep the Component visible, indicate the unresolved relation clearly, and guide users to add the target entity or fix the reference.

If the owner Group has not synced yet, check the organization provider and the Group's namespace. If `spec.owner` has the wrong kind, namespace, or name, fix the descriptor at the authoritative source. Do not create a dummy Group just to silence warnings.

## 6. Checking When Plugins or Integrations Are Unconfigured

An integration typically requires several conditions to hold simultaneously. Use the matrix below to isolate issues:

| Condition | Verification Question |
| --- | --- |
| Frontend plugin | Is the package installed and the extension/tab loaded? |
| Entity filter | Does the tab/card filter by kind, annotation, or specific fields? |
| Descriptor metadata | Does the entity have the annotation, relation, or link the plugin needs? |
| Backend plugin | Is the corresponding backend API installed and registered? |
| Integration config | Are host, endpoint, cluster locator, storage, or provider configured? |
| Credentials and permissions | Are tokens, service identity, permissions, and network access valid? |
| External data | Does the repository, cluster, pipeline, docs, or API actually have data? |
| Frontend authorization | Does the user have permission to view or run that action? |

### Example 1: TechDocs Not Ready

TechDocs renders documentation attached to an entity. For the full experience, check:

1. Frontend TechDocs extension/plugin is installed and shown on the entity page.
2. Backend `@backstage/plugin-techdocs-backend` is registered.
3. Appropriate builder, generator, and storage are configured.
4. Entity has `backstage.io/techdocs-ref` annotation or supported TechDocs reference mechanism.
5. Repository contains `mkdocs.yml` and documentation folder (default `docs/`) with `index.md`.
6. Build/publish pipeline has generated the site and pushed it to storage readable by the backend.

Example annotation:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

If the annotation is missing, the entity may not be treated as having TechDocs. If the annotation is present but the tab does not appear, check extension/filters and frontend system. If the tab appears but docs fail to load, check backend, build pipeline, storage, and access permissions. Do not conclude TechDocs works simply because the tab is visible.

### Example 2: Kubernetes Tab Does Not Appear

The Kubernetes plugin usually adds a tab to the entity page when related Kubernetes resources exist. Visibility depends on annotations and filter configuration; the backend also needs cluster connectivity to query workloads.

Example annotations:

```yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: invoice-api
    backstage.io/kubernetes-namespace: billing
```

Verify:

- Frontend package `@backstage/plugin-kubernetes` is installed.
- Backend `@backstage/plugin-kubernetes-backend` is installed and registered.
- Entity has `backstage.io/kubernetes-id` or the configured linking mechanism.
- Workloads in the cluster carry matching labels per Kubernetes plugin conventions.
- Cluster locator discovers the cluster, auth strategy is valid, and service account has read permissions.
- The `entity-content` filter does not exclude this entity.

Example filter for the new frontend system:

```yaml
app:
  extensions:
    - entity-content:kubernetes/kubernetes:
        config:
          filter:
            metadata.annotations.backstage.io/kubernetes-id:
              $exists: true
```

Missing the annotation can cause the filter to hide the tab. Having the annotation while the backend or cluster is unconfigured can show the tab without loading workloads. Both cases need distinct messaging.

### Example 3: Repository Link Does Not Appear

Some SCM plugins or cards use annotations like `github.com/project-slug` to identify the repository. If the annotation is missing, the plugin does not know which repository to query. If the annotation exists but access fails, verify:

- `integrations.github` or matching integration has the right host.
- Backend/plugin has credentials to read the repository.
- Repository slug, host, and URL match the SCM instance.
- Token or GitHub App has read permissions on the repository.
- Network and rate limits permit requests.

Do not generate repository links by guessing from `metadata.name`; an entity name may not match its repository name.

### Example 4: API Docs Has No Content

API docs requires an API entity with a valid contract and matching provider/consumer relations. If a Component has not declared `providesApis` or `consumesApis`, the related APIs list may be empty. If the API entity exists but `spec.definition` is missing or unreadable, the tab may have no contract content.

Verify:

1. The API entity exists in the Catalog with valid `spec.type`, `spec.lifecycle`, `spec.owner`, and `spec.definition`.
2. Components declare relations to the API if providers/consumers should be displayed.
3. The API docs frontend plugin is installed and its extension is loaded.
4. The card/tab filter matches the API or Component kind to display.

## 7. Checking Entity Page Configuration and Extension Filters

In the new frontend system, the entity page is assembled from extensions such as cards and content tabs. An extension can appear only for matching entities through a `filter`.

Example filter displaying a card only for Components with a GitHub annotation:

```yaml
filter:
  kind: component
  metadata.annotations.github.com/project-slug:
    $exists: true
```

Predicate queries support operators like `$exists`, `$in`, `$all`, `$any`, `$not`, and `$contains`. Use filters to limit cards/tabs to the right entity types and avoid empty tabs across unrelated assets.

Example organizing tab groups and setting display titles on the entity page:

```yaml
app:
  extensions:
    - page:catalog/entity:
        config:
          showNavItemIcons: true
          groups:
            - overview:
                title: Overview
                icon: dashboard
            - operations:
                title: Operations
                icon: verified
            - documentation:
                title: Documentation
                icon: description
```

String icon names must exist in the app's Icons API / icon bundles. If icons are not installed, do not treat this example as a complete runnable configuration.

In the legacy frontend system, entity pages are usually composed in React code with dedicated components and conditionals. When troubleshooting, identify which frontend system the app uses before modifying extensions or routes.

## 8. End-to-End Experience Testing Workflow

Follow this sequence so UI issues are not confused with data issues:

1. **Select fixtures:** one complete Component and one valid Component missing optional metadata.
2. **Inspect Catalog index:** search for the entities, clear Owner/Kind/Namespace/Processing Status filters, and check empty columns.
3. **Open entity page:** record Header, About, Relations, Links, and tabs.
4. **Compare against descriptor:** confirm which fields actually exist, which are missing, and which annotations are declared.
5. **Read final entity:** compare metadata, spec, relations, and status from the Catalog API.
6. **If the entity is missing:** check Unprocessed Entities, pending/failed states, locations/providers, and processing errors.
7. **Inspect each integration:** frontend extension, entity filter, annotation, backend, credentials, permissions, and external data.
8. **Test another user's permissions:** confirm ownership filters and authorization do not mislead users into thinking an entity vanished.
9. **Evaluate empty states:** do messages explain the cause and concrete next action?
10. **Record results:** note entity ref, environment, user/role, config state, expected result, and actual result.

### Test Case Matrix

| ID | Data or Configuration | Expected Result | What to Verify |
| --- | --- | --- | --- |
| UI-01 | Component with complete metadata | Header, About, owner, relations, and matching integrations display | Baseline |
| UI-02 | Missing description and tags | Entity still displays; description/tag areas blank or have clear empty state | No `undefined` shown |
| UI-03 | Missing `spec.system` | Component still displays; no System link | System is not inferred |
| UI-04 | Owner Group does not exist yet | Entity processed per Catalog policy; relation target needs investigation | Group ref, namespace, processing |
| UI-05 | Missing `spec.owner` | Component fails validation per descriptor format | Unprocessed/Failed, not treated as optional metadata |
| UI-06 | Entity pending | Does not appear as normal entity until processing finishes | Pending state and timing |
| UI-07 | Invalid YAML syntax | Entity does not appear; processing/parse error exists | Raw entity and error |
| UI-08 | Missing TechDocs annotation | TechDocs is not considered enabled for entity | Annotation and filter |
| UI-09 | Has TechDocs annotation but not built/published | Tab/link may show but content not ready | Backend, generator, storage |
| UI-10 | Missing Kubernetes annotation | Tab may be hidden by filter | Entity annotation and filter |
| UI-11 | Has Kubernetes annotation but backend not connected to cluster | No workloads or appropriate load error shown | Backend, cluster locator, auth |
| UI-12 | Missing GitHub project slug | SCM card/link cannot determine repository | Annotation and integration |
| UI-13 | API entity missing contract | API definition content not shown | `spec.definition` and processing |
| UI-14 | Owner filter is Owned, user not in owner group | Entity not in filtered list | Switch Owner to All |
| UI-15 | User lacks permission | Action hidden/disabled or rejected by backend per design | Frontend UX and backend enforcement |

## 9. Designing Empty States and Missing-Data Messages

A good empty state must answer three questions:

1. **What is missing?** Metadata, related entity, plugin, backend config, or external system data?
2. **What is the impact?** Is one information block unavailable, or has the entity not been processed by the Catalog yet?
3. **Who can fix it and where?** Does the owner edit the descriptor, does the Platform team configure a plugin, or does an administrator grant permissions?

### Examples of Appropriate Messages

| Scenario | Recommended Message |
| --- | --- |
| Missing description | "No description for this component yet. The owner can add `metadata.description` in the descriptor." |
| No System | "Component is not assigned to a System yet. Add `spec.system` if it belongs to a registered system." |
| Unresolved owner | "Referenced Group/User was not found. Verify the entity ref and organization sync source." |
| TechDocs not enabled | "Documentation is not configured for this entity yet. Declare a TechDocs source and publish the site." |
| Kubernetes not connected | "Kubernetes data is not ready. Check annotations, backend, and cluster configuration." |
| Processing failed | "The Catalog could not process this entity. Open error details to fix the descriptor or data source." |
| No results for filters | "No entities match the current filters. Try changing Owner, Kind, or Namespace." |

### Display Principles

- Keep valid information visible so users still understand what the entity is.
- Use clear fallbacks for titles/display names; avoid `null`, `undefined`, or raw exceptions.
- Hide tabs when an entity is outside an integration's scope if an empty tab adds no value.
- Show an "unconfigured" state when users need to know a capability can be enabled but is not ready yet.
- Distinguish "no data", "no permission", and "cannot connect".
- Point remediation instructions to the authoritative source; do not let users edit provider-managed metadata directly.
- Never show fabricated data such as a passing pipeline, healthy pods, or published docs when the backend has not verified it.

## 10. Distinguishing UI Issues from Catalog and External System Issues

When a card or tab is blank, use this diagnostic table:

| Observation | Likely Layer with Issue | Verification Step |
| --- | --- | --- |
| Entity missing from Catalog | Filter or Catalog ingestion | Clear filters, check locations and unprocessed entities |
| Entity present but owner blank | Descriptor or Group/User provider | Inspect `spec.owner`, relations, and target entity |
| Entity has owner ref but clicking gives 404 | Missing User/Group entity | Check organization sync and namespace |
| Tab does not appear | Frontend plugin or filter | Check package, extension, entity kind, and annotation |
| Tab appears but loading/error | Backend plugin or external integration | Check backend logs, credentials, endpoints, and permissions |
| Tab has data for wrong entity | Mapping/annotation/selector | Check ID, labels, namespace, and resource selector |
| UI stale while Catalog API is fresh | Frontend query/cache | Reload page, check cache and plugin queries |
| One user sees entity, another does not | Owner filter or permissions | Compare identity, ownership refs, and policies |

The Catalog API is a useful reference point when determining the final data received by the frontend. Compare its response against the descriptor and external system state to tell whether the fault occurred before or after the Catalog.

## 11. Hands-on Exercise

**Context:** The portal has Component `invoice-api`, but its description, System, TechDocs, and Kubernetes integration are incomplete. The Platform team wants to determine what developers will see and which configurations need to be added.

**Requirements:**

1. Create a valid Component with `spec.type`, `spec.lifecycle`, and `spec.owner`, without description, tags, System, or integration annotations.
2. Open the Catalog index, inspect default filters, and confirm the entity can be hidden when the Owner filter does not match.
3. Open the entity page and record the About, Relations, Links, TechDocs, and Kubernetes areas.
4. Add the TechDocs annotation without publishing the site yet; inspect the difference between the tab appearing and documentation loading.
5. Add `backstage.io/kubernetes-id` without configuring the backend/cluster; inspect messages and logs.
6. Remove `spec.owner` to create an invalid descriptor; inspect how to locate the error in Unprocessed Entities or backend logs.
7. Restore the owner and point it to a non-existent Group; inspect the soft error and owner page.
8. Draft empty-state proposals for three scenarios: missing metadata, unconfigured integration, and processing failed.

**Completion criteria:** learners distinguish optional metadata from required fields; clear filters before concluding an entity disappeared; inspect frontend/backend/annotations/credentials/data sources; and craft error messages pointing the right person to remediation.

## 12. Self-Check Questions

1. Why might a Component missing from the Catalog list not actually be deleted?
2. Which Component fields are required by the descriptor format?
3. How does missing a description differ from missing `spec.owner`?
4. How do a pending entity and a failed entity differ?
5. Why can a missing Group entity make the owner experience incomplete?
6. Which layers could cause a Kubernetes tab not to appear?
7. What should you check if a TechDocs annotation exists but docs cannot be read?
8. Why is it important to distinguish "unconfigured", "no data", and "no permission"?

**Hints:** check filters first; Component requires type, lifecycle, and owner; missing description is optional metadata whereas missing owner is a schema error; pending is waiting while failed has processing errors; owner needs a User/Group entity; Kubernetes needs frontend, backend, annotation, cluster, and permissions; TechDocs needs source, build, backend, and storage; empty states must state the true cause.

## References

- [Backstage – Software Catalog](https://backstage.io/docs/features/software-catalog/) — how the Catalog displays and integrates tooling.
- [Backstage – Viewing the Catalog](https://backstage.io/docs/getting-started/viewing-catalog/) — initial filters, information columns, and entity operations.
- [Backstage – Catalog Customization](https://backstage.io/docs/features/software-catalog/catalog-customization/) — filters, entity pages, extensions, and new frontend system config.
- [Backstage – Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — required/optional fields and Component structure.
- [Backstage – Entity Presentation](https://backstage.io/docs/features/software-catalog/entity-presentation/) — fallbacks and how entity names are displayed.
- [Backstage – Viewing Entity Relationships](https://backstage.io/docs/getting-started/viewing-entity-relationships/) — Relations and Catalog Graph.
- [Backstage – Unprocessed Entities](https://backstage.io/docs/next/features/software-catalog/unprocessed-entities/) — pending/failed states and raw entities; check version support.
- [Backstage – Catalog FAQ](https://backstage.io/docs/features/software-catalog/faq/) — handling soft errors and behavior when Users/Groups are missing.
- [Backstage – Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/) — annotations, MkDocs, and publishing workflow.
- [Backstage – Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/) — frontend/backend plugins and filters for the Kubernetes tab.

Configuration examples in this lesson mainly use the new frontend system. Backstage apps using the legacy frontend system need corresponding route, page, and extension registrations. Packages, APIs, and UI behavior may change across releases; verify documentation for your exact version before applying.
