# Reading managed-by-location and origin-location Annotations in Backstage

## 1. Objectives and Context

The Software Catalog does not just store entity contents; it also tracks **where an entity was brought into the Catalog from and which source currently manages it**. This provenance information is especially useful when an entity is loaded from a Git repository, an intermediate Location, Backstage startup configuration, or an external system via an Entity Provider.

Backstage represents this information using two system annotations:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

The curriculum title for this lesson refers to the second annotation in short as “origin-location”. **The official key name in Backstage is `backstage.io/managed-by-origin-location`**; there is no equivalent standard `backstage.io/origin-location` key in the current list of well-known annotations.

This lesson belongs to the **Entity Lifecycle** chapter of the `DEVOPS_BACKSTAGE` module. Upon completion, you will be able to:

1. Read and interpret both provenance annotations on a Catalog-processed entity.
2. Distinguish the location directly providing the entity from the initially registered location that led to its creation.
3. Recognize when both values are equal and when they differ due to delegation or bootstrapping.
4. Understand the location reference format and avoid parsing the string incorrectly.
5. Use provenance to locate metadata sources, investigate errors, and choose the right update or unregister action.
6. Distinguish these two annotations from `backstage.io/source-location`, `backstage.io/view-url`, and `backstage.io/edit-url`.

## 2. Location References and Provenance in the Catalog

### 2.1. A Location Is the Entry Point of Data

The Backstage Catalog ingests entities through registered sources. A source can be:

- A URL pointing to a descriptor file in Git.
- A `Location` entity pointing to one or more other descriptors.
- A static configuration entry in `app-config.yaml`.
- A data source supplied by an Entity Provider, such as HR, LDAP, or an asset management system.

The Catalog processes entities through ingestion, processing, and stitching before returning the complete entity via the API. During this process, the Catalog records managing-source information so the entity lifecycle can be tracked.

A **location reference** has the general format:

```text
<type>:<target>
```

Examples:

```text
url:https://github.com/acme/payments/blob/main/catalog-info.yaml
file:/workspace/backstage/catalog/payment-api.yaml
bootstrap:bootstrap
```

`type` indicates the location type; `target` is the value depending on that type. Targets may contain colons, such as `https://`, so never assume splitting on `:` always produces exactly two parts.

A location reference is a source identifier used by the Catalog during entity ingestion and management. It is not necessarily an HTTP URL, nor is it guaranteed to point to a single file.

### 2.2. Two Distinct Provenance Questions

When inspecting an entity, separate two questions:

| Annotation | Question Answered | Meaning |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Which source currently manages/provides this entity directly? | The location from which the entity was fetched in the current processing flow |
| `backstage.io/managed-by-origin-location` | Which initial source registration led to this entity entering the Catalog? | The root location that initiated the ingestion chain |

In a simple flow, a URL location is registered directly via the Catalog without going through bootstrap or an intermediate Location, so both annotations usually hold the same value. If the source was registered from `app-config.yaml` or the initial location points to another `Location`, the direct source and the origin source can differ.

You can remember them as:

- **Managed by**: “Where is the entity directly fetched and managed from?”
- **Managed by origin**: “Which initial registration caused the entity to appear?”

Here, `origin` refers to the registration source in the Catalog, not the Git origin remote, commit author, source-code repository, or where physical infrastructure was provisioned.

## 3. Reading Each Annotation

### 3.1. `backstage.io/managed-by-location`

Example:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

This annotation holds the location reference of the source from which the Catalog fetched the entity. The Catalog adds it automatically when fetching an entity from a registered location; in regular descriptor YAML, authors **do not need to declare** this key themselves.

One location can supply multiple entities, so this is a many-entities-to-one-source relationship. Do not infer that each entity must have its own separate location.

When viewing this annotation, use it to:

- Identify the URL/file or provider supplying data for the entity.
- Find where source metadata needs to be edited.
- Distinguish an entity supplied by an intermediate location from one registered directly.
- Aid investigation into why an entity was re-updated or disappeared after a source changed.

### 3.2. `backstage.io/managed-by-origin-location`

Example:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

This annotation holds the location reference of the **initial registration** that led to the entity's creation. In simple cases, it equals `backstage.io/managed-by-location`. When a registered location declares or delegates to another location, the two values can differ:

- `managed-by-location` indicates the direct source providing the entity descriptor.
- `managed-by-origin-location` keeps the trail of the location that started the registration chain.

A common case is `bootstrap:bootstrap`: the root location is registered from `app-config.yaml` of a Backstage installation, which then leads to child files or locations. The final entity may be managed directly from a child URL while still retaining the bootstrap location as its origin.

### 3.3. Do Not Manually Write System Annotations in Regular Descriptors

For entities fetched by the Catalog from a registered Location, the two provenance annotations are attached by the Catalog itself. Do not copy example values into `catalog-info.yaml` to “force” the Catalog to accept a particular source; doing so confuses author-declared metadata with Catalog-managed metadata.

There is one technical exception to distinguish: a **custom Entity Provider** creating entities itself instead of having the Catalog read from a regular Location. Per current provider development guidelines, each `DeferredEntity` emitted by a provider must include both appropriate location annotations. For example, a provider might use a custom location reference like `hr-user:https://hr.example.com/api/users` to represent the HR data source. This is the provider code's responsibility, not a reason for authors of regular `catalog-info.yaml` files to add these keys manually.

## 4. When Both Annotations Match vs. When They Differ

### 4.1. Directly Registering a Single File

Suppose an operator directly registers a descriptor URL via the Catalog, without a parent location or bootstrap:

The entity `Component:default/payment-api` is read directly from that file. In the processed entity, the provenance annotations may look like:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

The two values match because there is no intermediate location in the registration flow. This is the most common scenario when a repository directly registers `catalog-info.yaml`.

### 4.2. Root Location Delegating to a Child Location

Suppose a root location is registered from `locations.yaml`, whose content points to a descriptor in a service repository:

```yaml
# locations.yaml (example describing the registration source)
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payments-catalog
spec:
  type: url
  targets:
    - https://github.com/acme/payments/blob/main/catalog-info.yaml
```

When the Catalog processes the root location and follows it to `catalog-info.yaml`, the `payment-api` entity can carry two different values:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

Reading the result:

1. The descriptor for `payment-api` was fetched directly from the URL in the `payments` repository.
2. Bringing it into the Catalog started from the `locations.yaml` location in the `platform-catalog` repository.
3. `managed-by-location` points to the direct source.
4. `managed-by-origin-location` preserves the initial registration source.

This example illustrates delegation; the exact location reference string depends on how the location was registered and which provider type Backstage uses.

### 4.3. Bootstrapping from app-config.yaml

Suppose a URL is declared in Backstage's static configuration:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments/blob/main/catalog-info.yaml
```

A location initialized from installation configuration may carry the origin reference:

```text
bootstrap:bootstrap
```

The final entity may have:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: bootstrap:bootstrap
```

This shows that the Git file is the entity's direct source, while Backstage's installation configuration is where registration originated. Thus, when changing or removing the source, operators need to understand both the direct location and the origin location.

## 5. Practical Usage and Inspection

### 5.1. Reading from an Entity in the Catalog

Open the entity page in Backstage, view the metadata/annotations section or the entity JSON returned by the Catalog API. Look up these exact two keys:

```text
metadata.annotations["backstage.io/managed-by-location"]
metadata.annotations["backstage.io/managed-by-origin-location"]
```

Record both values before performing administrative actions. Do not look at just one URL and assume it is the source-code repository or the only place where the entity can be modified.

### 5.2. Tracing Back to the Metadata Source

When `managed-by-location` is `url:...`, open that location using an appropriate Git tool or browser, then find the entity descriptor matching `kind`, `metadata.namespace`, and `metadata.name`. If the value is `file:...`, it may be a local file in a development or test environment. If it is `bootstrap:bootstrap` or a provider-specific scheme, inspect that source's configuration or logic to understand how it is retrieved.

After identifying the direct location, compare it with the origin:

- If they match: the flow usually goes straight from the registered source to the entity.
- If they differ: locate the intermediate `Location`, bootstrap entry, or provider that initiated the flow.
- If the scheme is unfamiliar: locate the corresponding provider/location handler; do not assume it is an HTTP URL.

### 5.3. Using Provenance When Updating an Entity

If displayed metadata is wrong or stale:

1. Read both annotations and identify the direct location.
2. Find the source file or provider generating the entity.
3. Fix the descriptor at the authoritative source, or fix the upstream system if the entity is synced by a provider.
4. Let the Catalog reprocess according to that source's refresh/schedule/event mechanism.
5. Re-read the entity after processing finishes to verify the new metadata and check for processing errors.

Do not edit provenance annotations directly via the entity API as a substitute for fixing the source. When the Catalog reprocesses, annotations may be regenerated from the registered location/provider.

## 6. Annotations in a Custom Entity Provider

### 6.1. The Provider Is Responsible for Declaring the Source

An Entity Provider fetches data from an external system and converts it into entities for Catalog processing. Examples: a provider syncing Users from HR, Groups from LDAP, or Resources from cloud inventory. In this flow, there is no `catalog-info.yaml` fetched directly by the Catalog to infer the location automatically.

Therefore, every `DeferredEntity` emitted by a provider must include both provenance annotations:

- `backstage.io/managed-by-location`
- `backstage.io/managed-by-origin-location`

The provider chooses a location reference fitting the data source. For instance, a provider syncing employees from an HR API might use:

```text
hr-user:https://hr.example.com/api/users
```

Condensed TypeScript example:

```typescript
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
  UserEntity,
} from '@backstage/catalog-model';

const sourceRef = 'hr-user:https://hr.example.com/api/users';

const user: UserEntity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'User',
  metadata: {
    name: 'alex-nguyen',
    annotations: {
      [ANNOTATION_LOCATION]: sourceRef,
      [ANNOTATION_ORIGIN_LOCATION]: sourceRef,
    },
  },
  spec: {
    profile: {
      displayName: 'Alex Nguyen',
      email: 'alex@example.com',
    },
    memberOf: [],
  },
};
```

In this example, both annotations are equal because the provider fetches the entity directly from a single HR source. If a provider has its own source hierarchy, the origin value should reflect the appropriate initiating location. Do not use fake URLs or unexplainable values; the location reference should help operators identify the real source.

### 6.2. `locationKey` Is Not the Provenance Annotations

When calling `EntityProviderConnection.applyMutation`, each entity can carry a `locationKey`. This is an opaque key used for **conflict resolution and identifying the provider's management bucket**, not a user-facing annotation.

| Concept | Purpose | Example |
| --- | --- | --- |
| `managed-by-location` | Records the direct location reference in entity metadata | `hr-user:https://hr.example.com/api/users` |
| `managed-by-origin-location` | Records the root location reference leading to the entity | `hr-user:https://hr.example.com/api/users` |
| `locationKey` | Internal key for the provider to identify which bucket an entity belongs to during mutations | `hr-user:production` |

Providers should use a `locationKey` that is stable and unique per provider instance. If two providers emit the same entity reference (kind, namespace, name), the location key helps the Catalog prevent another provider from overwriting an entity that does not belong to its bucket.

### 6.3. Full Sync and Delta Sync

A provider can update its bucket using two mutation types:

- **Full mutation** replaces the entire set of entities managed by the provider with a new snapshot. Suitable when the provider can read all data from the external system.
- **Delta mutation** only adds/updates new entities and removes disappeared ones. Suitable for event-driven or webhook sources.

When a provider removes an entity from its bucket, the Catalog may delete that entity along with child entities generated during processing if no other source retains them. Thus, provider deletion logic should rely on authoritative source data and be tested carefully.

## 7. Distinguishing from Source-Code or Link Annotations

The two provenance annotations are easily confused with other keys:

| Annotation | Meaning | Question Answered |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Location directly managing/providing the entity | Where does the Catalog get entity metadata from? |
| `backstage.io/managed-by-origin-location` | Initial registered location leading to the entity | Where did the registration flow start? |
| `backstage.io/source-location` | Source code location of the entity, usually a Component | Where does the software's source code live? |
| `backstage.io/view-url` | Canonical URL to view entity metadata | Where do I view the source descriptor/metadata? |
| `backstage.io/edit-url` | URL to edit the metadata source | Where do I edit the descriptor? |

Example of a Component managed from a central catalog repository while actual source code lives in a service repository:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/source-location: url:https://github.com/acme/payments/
    backstage.io/view-url: https://github.com/acme/platform-catalog/blob/main/payments.yaml
    backstage.io/edit-url: https://github.com/acme/platform-catalog/edit/main/payments.yaml
```

This is an example illustrating field meanings, not an instruction to manually write the two `managed-by` annotations into regular descriptors. `source-location`, `view-url`, and `edit-url` serve different purposes and may be declared by an organization when appropriate.

## 8. Location Lifecycle and Unregister Impact

### 8.1. Fix the Source First, Not the Trail

If an entity has incorrect metadata, update the file or upstream system managed by the location. Then let the Catalog refresh or the provider re-run. Both provenance annotations are generated by the Catalog/provider based on the source; editing them manually does not change the real source and may be overwritten on the next processing run.

### 8.2. Distinguishing Static Locations from Dynamically Registered Locations

Locations can be statically configured in `app-config.yaml` or dynamically registered via the Catalog API/UI:

- **Static locations** in `catalog.locations` are managed by installation configuration. Backstage documentation explicitly states they cannot be removed via the Catalog locations API; to remove the source, delete the corresponding entry from the config and redeploy.
- **Dynamic locations** registered via the Catalog can be removed using the corresponding unregister mechanism. Before removing, inspect the origin and child entities generated from that location.
- **Entity Providers** manage their own buckets; update or remove entities through provider mutations rather than treating them as ordinary URL Locations.

### 8.3. Removing One Location Can Affect Multiple Entities

A root location can lead to a `Location` entity and multiple Components/APIs/Resources in child files. Removing the root source can cause the Catalog to delete all entities generated from that branch, provided no other source retains them. Do not look only at the open entity and assume unregistering affects only a single record.

Conversely, if an entity is no longer referenced by a parent source, it can become an **orphan**. The Catalog may add the annotation `backstage.io/orphan: 'true'` to indicate this state. This is another Catalog-managed annotation; do not write it manually into descriptors. Depending on `catalog.orphanStrategy`, orphaned entities may be kept or automatically cleaned up by policy.

Directly deleting an entity still managed by an active location/provider usually does not resolve the root source: it may be reprocessed and reappear on the next refresh. Before deleting, identify the managing source and update/remove that source using the proper mechanism.

### 8.4. Safe Pre-Unregister Workflow

1. Record the full entity reference: kind, namespace, and name.
2. Read both `managed-by-location` and `managed-by-origin-location`.
3. Determine whether the root location leads to other entities.
4. Check whether the entity is managed by another location or provider.
5. Confirm with the source owner and assess the impact on child entities.
6. Update configuration, Location descriptors, or upstream data at the authoritative source.
7. Wait for the Catalog to process, then inspect orphan status, the entity graph, and the final result.

## 9. Troubleshooting

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Both annotations have the same value | Entity was registered directly from a single location | Normal result when there is no delegation |
| Both annotations differ | Intermediate Location or bootstrap registration exists | Trace back the origin to find the initiating source; check the direct location for the descriptor |
| Value does not start with `url:` | Source uses another location type or a provider-specific scheme | Identify the location/provider type; do not assume it is a URL |
| Target contains multiple `:` characters | URL or target has its own format | Parse per `<type>:<target>` convention; do not use a naive split into exactly two parts |
| Entity Provider emits entity, but Catalog does not display it | Missing required location annotations or provider not sending valid mutations | Check both annotations, `locationKey`, provider logs, and processing errors |
| Entity changes then reverts to old value | Authoritative source has not been updated or provider still syncs stale data | Fix upstream source; check refresh schedule and latest mutation |
| Entity reappears after deletion | Location/provider still manages and emits the entity | Remove or update the managing source before deleting the entity |
| Unregistering one location removes many entities | Location was the root of multiple entities processed from child files | Restore/re-register the source if needed, then redesign Location boundaries |
| Entity has `backstage.io/orphan: 'true'` | No parent source keeps the entity active | Verify whether the entity is still needed, then reclaim or delete per orphan policy |

## 10. Hands-on Exercise

A Backstage portal has three sources:

- `app-config.yaml` registers the central catalog Location.
- The central Location references `catalog-info.yaml` of `payment-api`.
- An Entity Provider syncs Users from the HR system.

Complete the following:

1. Predict both annotations for `payment-api` in the direct registration case.
2. Explain why the origin value can be `bootstrap:bootstrap` when registration starts from installation configuration.
3. Distinguish `managed-by-location` from `managed-by-origin-location` when the central catalog references a service repository.
4. Describe the two annotations the HR Entity Provider needs to attach to User entities.
5. Explain the role of `locationKey` and why it does not replace location references in annotations.
6. Identify which action is needed to stop syncing a User or remove the central Location.
7. Explain why `backstage.io/source-location` cannot replace `managed-by-location`.

**Completion criteria:** Accurately read both the direct source and registration origin, distinguish location from source code URL, know which annotations are added by the Catalog, and assess lifecycle impact before unregistering or deleting entities.

## Official References

- [Backstage – Well-known Annotations on Catalog Entities](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Backstage – Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/)
- [Backstage – Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/)

## 4. When Both Annotations Match vs. When They Differ

### 4.1. Directly Registering a Single File

Suppose `app-config.yaml` directly registers a descriptor:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payments/blob/main/catalog-info.yaml
```

The entity `Component:default/payment-api` is read directly from that file. In the processed entity, the provenance annotations may look like:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
```

The two values match because there is no intermediate location in the registration flow. This is the most common scenario when a repository directly registers `catalog-info.yaml`.

### 4.2. Root Location Delegating to a Child Location

Suppose a root location is registered from `locations.yaml`, whose content points to a descriptor in a service repository:

```yaml
# locations.yaml (example describing the registration source)
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payments-catalog
spec:
  type: url
  targets:
    - https://github.com/acme/payments/blob/main/catalog-info.yaml
```

When the Catalog processes the root location and follows it to `catalog-info.yaml`, the `payment-api` entity can carry two different values:

```yaml
metadata:
  name: payment-api
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: url:https://github.com/acme/platform-catalog/blob/main/locations.yaml
```

Reading the result:

1. The descriptor for `payment-api` was fetched directly from the URL in the `payments` repository.
2. Bringing it into the Catalog started from the `locations.yaml` location in the `platform-catalog` repository.
3. `managed-by-location` points to the direct source.
4. `managed-by-origin-location` preserves the initial registration source.

This example illustrates delegation; the exact location reference string depends on how the location was registered and which provider type Backstage uses.

### 4.3. Bootstrapping from app-config.yaml

A location can originate from the configuration of a Backstage installation. In that case, the origin reference may be:

```text
bootstrap:bootstrap
```

If the bootstrap location leads to a Git URL, the final entity may have:

```yaml
metadata:
  annotations:
    backstage.io/managed-by-location: url:https://github.com/acme/payments/blob/main/catalog-info.yaml
    backstage.io/managed-by-origin-location: bootstrap:bootstrap
```

This shows that the Git file is the entity's direct source, while Backstage's installation configuration is where registration originated. Thus, when changing or removing the source, operators need to understand both the direct location and the origin location.

## 5. Practical Usage and Inspection

### 5.1. Reading from an Entity in the Catalog

Open the entity page in Backstage, view the metadata/annotations section or the entity JSON returned by the Catalog API. Look up these exact two keys:

```text
metadata.annotations["backstage.io/managed-by-location"]
metadata.annotations["backstage.io/managed-by-origin-location"]
```

Record both values before performing administrative actions. Do not look at just one URL and assume it is the source-code repository or the only place where the entity can be modified.

### 5.2. Tracing Back to the Metadata Source

When `managed-by-location` is `url:...`, open that location using an appropriate Git tool or browser, then find the entity descriptor matching `kind`, `metadata.namespace`, and `metadata.name`. If the value is `file:...`, it may be a local file in a development or test environment. If it is `bootstrap:bootstrap` or a provider-specific scheme, inspect that source's configuration or logic to understand how it is retrieved.

After identifying the direct location, compare it with the origin:

- If they match: the flow usually goes straight from the registered source to the entity.
- If they differ: locate the intermediate `Location`, bootstrap entry, or provider that initiated the flow.
- If the scheme is unfamiliar: locate the corresponding provider/location handler; do not assume it is an HTTP URL.

### 5.3. Using Provenance When Updating an Entity

If displayed metadata is wrong or stale:

1. Read both annotations and identify the direct location.
2. Find the source file or provider generating the entity.
3. Fix the descriptor at the authoritative source, or fix the upstream system if the entity is synced by a provider.
4. Let the Catalog reprocess according to that source's refresh/schedule/event mechanism.
5. Re-read the entity after processing finishes to verify the new metadata and check for processing errors.

Do not edit provenance annotations directly via the entity API as a substitute for fixing the source. When the Catalog reprocesses, annotations may be regenerated from the registered location/provider.
