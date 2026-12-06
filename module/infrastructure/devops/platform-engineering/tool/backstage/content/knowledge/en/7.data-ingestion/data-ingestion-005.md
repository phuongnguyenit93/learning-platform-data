# Distinguishing Ingestion, Processing, and Stitching in Backstage Software Catalog

## Learning Objectives

After this lesson, you will be able to:

1. Explain the distinct roles of **ingestion**, **processing**, and **stitching** in the Backstage Software Catalog data pipeline.
2. Trace an entity from its original source such as **catalog-info.yaml**, a Git repository, or an external system to a queryable record in the Catalog.
3. Distinguish between **Location**, **Entity Provider**, **Entity Processor**, and a Catalog-processed entity.
4. Explain how metadata such as **spec.owner**, **spec.system**, and **spec.dependsOn** build context and relationships among components.
5. Diagnose failures at the right stage: source not discovered, descriptor processing failure, invalid reference, or incomplete entity stitching.
6. Design an ingestion flow with clear provenance, maintainability, security, and alignment with the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps plugins.

> **DEVOPS_BACKSTAGE Context:** This module focuses on a developer portal combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience, while practicing plugin development, DevOps tool integration, identity management, and secure portal deployment. The quality of these experiences depends on accurate collection, processing, and consolidation of data.

## 1. The Big Picture: How Data Flows from Source to Catalog

The Software Catalog is not simply a list of YAML files. It is a system that collects, normalizes, links, and stores information about software entities across an organization, such as:

- **Component:** a service, website, library, or software unit.
- **API:** an API provided or consumed by components.
- **System:** a group of related components forming a larger system.
- **Domain:** a business or technical domain.
- **Group** and **User:** teams and individuals with ownership.
- **Resource:** infrastructure resources or supporting assets.

An entity can be declared in a repository's **catalog-info.yaml**, discovered via a **Location**, synchronized by an **Entity Provider**, or produced from an integrated data source. Once accepted by the Catalog, the entity passes through a processing chain to become structured data that can link with other entities and be queried from the portal.

Conceptually, the pipeline has three main stages:

1. **Ingestion:** locates and introduces sources/entities into the Catalog's management scope.
2. **Processing:** reads, validates, normalizes, enriches, and transforms entities through processors and policies.
3. **Stitching:** combines processing outputs into the final entity, aggregating relationships and state required for storage and querying.

```mermaid
flowchart LR
    SRC[Repository / Git / external systems] --> ING[Ingestion]
    LOC[Location / Entity Provider] --> ING
    ING --> RAW[Entity descriptor / input data]
    RAW --> PROC[Processing pipeline]
    PROC --> VALID[Valid entity + enriched data]
    VALID --> STITCH[Stitching]
    STITCH --> FINAL[Final entity + relations]
    FINAL --> DB[(Catalog database)]
    DB --> UI[Catalog UI / API / plugins]
```

These three stages are closely connected yet answer three different questions:

- **Ingestion:** How does the Catalog know where to fetch data from?
- **Processing:** What does the fetched data mean, is it valid, and what information needs to be added?
- **Stitching:** How are processed results merged into consistent entities and relationships?

Never use the phrase "ingested" to conclude an entity is ready to appear in the UI. A successfully registered source can still fail at descriptor reading, validation, processing, or stitching.

## 2. Ingestion: Accepting Data Sources and Discovering Entities

### 2.1. Purpose of Ingestion

Ingestion identifies the **data sources** the Catalog will track and how entities enter the pipeline. Sources can be:

- A directly registered **catalog-info.yaml** file.
- A Git repository containing descriptors for one or more entities.
- A list of repositories discovered from GitHub, GitLab, or another SCM.
- An HR or identity management system supplying Users and Groups.
- An infrastructure system supplying Resources, clusters, or workloads.
- An internal service supplying data via API.

Ingestion is not responsible for ensuring all metadata is completely accurate. It focuses on **discovering and accepting input data**, while identifying which source owns or provides those entities.

### 2.2. What Is a Location?

In the Catalog, a **Location** describes a place or source that can be read to find entity descriptors. Example URL pointing to a YAML file:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: payment-api-catalog
spec:
  type: url
  target: https://git.example.org/platform/payment-api/blob/main/catalog-info.yaml
```

**A Location is an entity that directs where to look for data. It is not the Component itself** representing the `payment-api` service.

A Location can point to a descriptor file or a source capable of discovering additional entities. Whether the URL is readable depends on the location type, integration, URL reader, and corresponding access permissions.

Locations can be registered via API or configured under **catalog.locations** in **app-config.yaml**, depending on how the organization manages sources.

Illustrative configuration example:

```yaml
catalog:
  locations:
    - type: url
      target: https://git.example.org/platform/payment-api/blob/main/catalog-info.yaml
```

When using static configuration, define who can edit the location list, how new URLs are reviewed, and the process for removing old locations. A configured list of URLs does not guarantee every file at those URLs is valid.

### 2.3. What Is an Entity Provider?

An **Entity Provider** is a component that supplies entities to the Catalog from a data source. Providers are useful when a source has many entities, changes frequently, or needs scheduled/event-driven synchronization.

Examples:

| Provider or Data Source | Data Supplied | Usage |
| --- | --- | --- |
| SCM organization provider | Repositories and descriptors in a Git org | Discovering services across many repositories |
| LDAP/identity provider | Users, Groups, memberships | Syncing identities and ownership |
| Cloud inventory provider | Clusters, databases, buckets, resources | Surfacing infrastructure resources |
| Internal service registry | Service list and owners | Syncing catalog from an internal system |
| Kubernetes integration | Workloads and deployment metadata | Linking workloads to components with proper mapping |

A provider is responsible for fetching data from the source system and reporting the entities it manages. For providers supporting incremental or full updates, the provider must also communicate changes and when entities no longer belong to that source.

A well-designed provider needs:

- Stable identifiers for each entity.
- Rules for mapping source data to Backstage entities.
- A clear sync schedule or event-handling mechanism.
- Handling for source errors, timeouts, rate limits, and missing data.
- Rules for updating/deleting entities when source data changes.
- Ownership boundaries to avoid accidentally deleting entities managed by other providers.

**Providers vs. Locations:** A Location typically describes where to read descriptors; a provider actively integrates with a source system and supplies the set of entities it manages. Both can bring entities into the Catalog, but suit different source types and operational models.

### 2.4. Choosing Location or Entity Provider?

| Scenario | Suitable Approach | Rationale |
| --- | --- | --- |
| A few known repositories, rarely changing | Explicit Location | Simple, easy to review and track |
| Hundreds of repositories, new repos added continually | SCM discovery provider | Eliminates manual per-repo registration |
| Users/Groups come from an IdP or LDAP | Dedicated provider | Syncs memberships and organizational hierarchy |
| Service data comes from an internal registry | Custom provider | Maps existing data source into Catalog entities |
| A team needs tight control over specific descriptors | Location or approved registration flow | Clear source boundary and reviewable |

Do not adopt a provider solely because there are many entities. Evaluate whether the source has a stable API, mappable data, controllable sync, and clear accountability for source quality.

## 3. Processing: Reading, Validating, and Enriching Entities

### 3.1. What Does Processing Solve?

After the Catalog receives an entity descriptor or data from a provider, that data must be turned into entities conforming to Backstage's model. The processing pipeline performs tasks such as:

1. Reading descriptors and parsing YAML/JSON.
2. Checking entity structure and fields against schemas.
3. Applying entity policies to determine whether an entity meets Catalog rules.
4. Running installed entity processors to normalize or enrich information.
5. Handling references/annotations and potentially discovering related entities or additional sources to read.
6. Recording processing errors so operators can diagnose issues.

Processors are pipeline extension points. One processor may inspect, enrich, or transform data; another may discover additional entities from referenced sources. Specific hook/API details and execution order depend on the Backstage version and installed processors.

### 3.2. How Do Entity Policies and Entity Processors Differ?

Two concepts are frequently confused:

- **Entity Policy** enforces acceptance/validation rules on entities. For example, rejecting an entity missing a valid identifier or violating mandatory organizational conventions.
- **Entity Processor** performs processing work on entities. For example, normalizing data, reading annotations, parsing relationships, or discovering referenced entities.

| Component | Focus | Example |
| --- | --- | --- |
| Entity Policy | Is the entity accepted according to rules? | Reject an entity missing `metadata.name` or using an unpermitted kind |
| Entity Processor | What needs to be processed/added? | Parse `spec.owner`, read location annotations, or discover related descriptors |
| Processing engine | Coordinates policies/processors | Passes entities through the processing chain and records outcomes |

Policies and processors work together but do not replace each other. Adding a processor does not automatically provide complete data governance policies.

### 3.3. Example of a Component Going Through Processing

Suppose the `payment-api` repository has the descriptor:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

During processing, the Catalog conceptually performs these steps:

- Parse YAML and identify entity kind as `Component`.
- Normalize entity reference, namespace, and metadata according to Catalog rules.
- Validate required fields and organizational policies.
- Parse the TechDocs annotation to identify documentation location.
- Record owner pointing to `group:default/payments`.
- Record system pointing to `system:default/checkout`.
- Prepare data and references so the stitching step can build the final entity and relations.

If `metadata.name` is invalid, YAML has syntax errors, or a policy rejects the entity, processing cannot produce a valid outcome. If the referenced Group or System is not yet in the Catalog, the Component can still be processed and relations can hold the entity reference to that target, though the target entity does not yet exist for navigation or full context display. Check relations on the final entity and the target entity's state rather than assuming every missing reference drops the Component.

### 3.4. Processors Can Discover Other Entities

A descriptor can reference other files or entities. For instance, a Location can lead to additional descriptors, or an annotation can indicate a documentation location. Appropriate processors can read referenced sources and feed related entities into the pipeline.

This forms a graph of data sources:

```mermaid
flowchart TD
    ROOT[Root Location] --> A[payment-api catalog-info.yaml]
    A --> COMP[Component payment-api]
    A --> DOC[TechDocs source]
    ROOT --> B[Group descriptor]
    B --> GROUP[Group payments]
    ROOT --> C[System descriptor]
    C --> SYSTEM[System checkout]
    COMP --> REF[owner/system references]
    REF --> GROUP
    REF --> SYSTEM
```

Not every annotation or URL is automatically read. Only reference types supported by an active processor or integration are processed. Referenced sources must also satisfy access permissions, allowlists, and security policies.

### 3.5. Processing Errors and Invalid Data

Common errors include:

- Invalid YAML syntax or encoding.
- Entity missing `apiVersion`, `kind`, or `metadata.name`.
- `kind` or `spec` violating the schema.
- Source URL unreachable or permission denied.
- Annotation formatted in a way unsupported by the processor.
- Processor unable to reach an external API or encountering rate limits.
- Entity policy rejecting the data.
- Custom processor throwing an exception or returning an invalid result.

Distinguish between an **entity processing error** and an **entity not found in the source**. In the first case, input data exists but processing failed; in the second, ingestion/provider may not have discovered the source or entity yet.

## 4. Stitching: Consolidating Entities and Creating Queryable Relations

### 4.1. What Is Stitching?

Stitching is the stage where the Catalog combines processed outputs into the **final entity** for storage and querying. Conceptually, it aggregates all pieces produced by the processing pipeline, including normalized metadata and relationships identified from the entity or processors.

An input entity can be enriched by multiple processors. Stitching turns those outputs into one consistent representation while building/updating relationships with other entities in the Catalog.

Stitching is not another "YAML file read." It operates on **processing outputs** and builds the final data shape used by the Catalog.

### 4.2. Why Is Stitching Needed?

Suppose `payment-api` declares:

```yaml
spec:
  owner: group:default/payments
  system: checkout
  dependsOn:
    - component:default/payment-ledger
```

These fields express references. Portal users need to query:

- Group `payments` owns `payment-api`.
- `payment-api` belongs to system `checkout`.
- `payment-api` depends on `payment-ledger`.
- From the Group page, trace back to all Components managed by the team.
- From the System page, discover all components belonging to that system.

Stitching helps turn these declarations/references into a consistent set of relations on the final entity, allowing the UI and API to query both directions of a relationship when supported.

### 4.3. Entity Fields and Relations

Distinguish between **fields declared in `spec`** and **relations generated by the Catalog**.

| Entity Declaration | Meaning | Commonly Represented Relations |
| --- | --- | --- |
| `spec.owner: group:default/payments` | Team responsible for the Component | Component `ownedBy` Group; Group `ownerOf` Component |
| `spec.system: checkout` | Component belongs to System `checkout` | Component `partOf` System; System `hasPart` Component |
| `spec.dependsOn: [component:default/payment-ledger]` | Component depends on another Component | `dependsOn` and corresponding inverse relation |
| `spec.providesApis` | Component provides an API | Relation to API entity |
| `spec.consumesApis` | Component consumes an API | Relation to API entity |

Exact relation names and inverse relations depend on the entity model, processors, and Catalog version. Inspect the actual final entity and relations in your project's API/UI during implementation.

Example Group entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Payment platform engineering team
spec:
  type: team
  children: []
```

And System entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: checkout
  description: Checkout processing system
spec:
  owner: group:default/payments
```

For navigation relations to Group or System to work completely, the target entity must be ingested and have the matching entity reference. A Component declaring `owner: group:default/payments` does not automatically create Group `payments` if that Group has not been ingested from a valid source.

### 4.4. Stitching and Consistency States

Relation display and navigation also depend on whether the target entity exists in the Catalog. When a target entity is ingested or updated, the Catalog can reprocess and re-stitch related entities on refresh cycles. For example:

1. `payment-api` is ingested first.
2. Processing recognizes owner as `group:default/payments`.
3. Group `payments` is not yet in the Catalog.
4. The Component can still be saved and relations can hold the reference to the Group, though the target Group entity does not yet exist to navigate to or show full context.
5. Once a provider brings the Group into the Catalog and the pipeline reprocesses related entities, relations can be updated.

This illustrates that the Catalog operates asynchronously. Between refresh cycles, the UI may not immediately reflect the latest upstream change. Do not design workflows assuming "once a URL is registered, every relation is ready immediately."

## 5. Comparing the Three Stages on One Example

Suppose a new repository `payment-api` is created in Git and contains `catalog-info.yaml`.

| Stage | Input | Main Work | Expected Output | Typical Failure |
| --- | --- | --- | --- | --- |
| Ingestion | Repository URL, Location, or provider data | Discover and accept source/entity | Entity descriptor enters Catalog pipeline | Provider hasn't run, wrong URL, missing SCM permission |
| Processing | YAML/JSON descriptor | Parse, validate, apply policies, run processors, enrich data | Processed entity, metadata, and references prepared | Invalid YAML, schema/policy fail, processor error |
| Stitching | Processing outputs from processors | Consolidate data, resolve relations, build final representation | Final entity and relations stored for querying | Unresolved reference, related data missing, or update pipeline incomplete |

You can summarize the outcome by the question each stage answers:

- Ingestion answers: **"Where does the Catalog find this data?"**
- Processing answers: **"Is this data valid and what does it mean?"**
- Stitching answers: **"How does the final data connect to the rest of the Catalog?"**

## 6. Tracking Provenance and Data Ownership

### 6.1. Entity Source and Ownership

An entity can come from multiple sources. For example, a Component is described in a repository, a Group is synced from an identity provider, and a System comes from an internal service registry.

Distinguish two concepts:

- **Business/technical ownership:** who is responsible for the service, usually expressed via `spec.owner`.
- **Ingestion/source ownership:** which provider or location is responsible for supplying the entity to the Catalog.

These two types of ownership are not the same. `spec.owner` does not determine which provider has permission to update/delete the entity; provider ownership governs data source management and record lifecycle in the Catalog.

When designing sources, document:

| Data | Recommended Source of Truth | Where Ingested | Accountable Party |
| --- | --- | --- | --- |
| Component metadata | `catalog-info.yaml` in repository | Location or SCM provider | Service-owning team |
| Groups and memberships | IdP/LDAP or internal directory | Identity/Group provider | IAM or identity admin team |
| System/Domain | Service registry or governed repo | Location/provider | Platform architecture |
| CI/CD status | CI/CD tool | Dedicated backend plugin or provider | Platform/DevOps team |
| TechDocs content | Documentation in repository | TechDocs pipeline | Service-owning team |

The Catalog typically acts as a **consolidated index** for the portal, while the source of truth for individual fields may reside in other systems. Avoid manually editing an entity in the Catalog if the authoritative data lives in a repository or IdP, as the next sync will overwrite it.

### 6.2. Updating and Deleting Entities

When an entity changes at the source, ingestion/providers must detect the change so the pipeline reprocesses it. When an entity is no longer supplied by a source, the Catalog needs to know that source stopped owning the entity so it can manage removal or retention based on remaining sources.

Example:

- A pull request changes `spec.owner` from `group:default/payments` to `group:default/commerce`.
- The SCM provider detects the new commit and updates the entity descriptor.
- The Catalog reprocesses the entity and updates the owner relation.
- Component and Group pages reflect the new relationship once the pipeline completes.

If an entity is supplied by multiple sources, understand provider/location ownership semantics before deleting a source. Do not assume removing one URL always deletes an entity immediately, or that deleting an entity is safe while another provider still supplies it.

### 6.3. Preventing Two Sources from Writing the Same Data

If `catalog-info.yaml` declares owner `payments` while an HR provider updates owner using a different mapping, the organization must establish which source has authority over that field.

Controls may include:

- Designating a source of truth per entity type or field.
- Specifying which provider creates the entity and which only supplies related entities.
- Using policies/processors to check for conflicting data.
- Routing metadata changes through pull requests and owner review.
- Monitoring duplicate entity reference errors and identity collisions.

Entity identifiers must be stable. Typically an entity is identified by the triplet `kind`, `namespace`, `name`; two sources creating the same triplet may either refer to the same entity or conflict depending on source management.

## 7. End-to-End Data Flow Example for DEVOPS_BACKSTAGE

Suppose the platform team wants to bring the payments service into the Catalog, sync owners from a directory, and display operational documentation.

### 7.1. Component Source from Repository

The `payment-api` repository contains:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-api
  description: Payment processing API
  annotations:
    backstage.io/source-location: url:https://git.example.org/platform/payment-api
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: checkout
```

The SCM provider or Location finds the descriptor. Ingestion places the entity into the Catalog pipeline.

### 7.2. Group Source from Directory

Another provider syncs the team:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
spec:
  type: team
  children: []
```

The provider maps the directory team to a Group entity. You must define how namespace, group name, members, and sync cadence are mapped. Avoid using email or display name as an identifier if the source system has a more stable ID.

### 7.3. Processing and Stitching

- The Component descriptor is parsed and schema-validated.
- The Group descriptor is parsed and schema-validated.
- Entity policies verify whether data complies with organizational conventions.
- Processors handle supported fields and references.
- Stitching creates final entities and relations among Component, Group, and System once referenced entities are present.
- The Catalog stores entities so Component and Group pages can query them.

### 7.4. TechDocs and DevOps Plugins

TechDocs has its own documentation pipeline to build and store content. The annotation on the Component points to the documentation location, but ingesting the Component does not mean the docs have built successfully.

Similarly, a CI/CD plugin can read pipeline status from a backend integration. The Catalog provides the Component identity and metadata so the plugin knows which service is being viewed; fetching pipeline status is a separate integration flow. Avoid mixing CI status into static metadata if that data changes continuously and has its own source of truth.

```mermaid
flowchart TD
    REPO[Git repository<br/>catalog-info.yaml + docs] --> SCM[SCM provider / Location]
    DIR[Identity directory] --> IDP[Group provider]
    SCM --> ING[Ingestion]
    IDP --> ING
    ING --> PROC[Processing]
    PROC --> STITCH[Stitching]
    STITCH --> CAT[(Software Catalog)]
    CAT --> UI[Component / Group pages]
    REPO --> DOCBUILD[TechDocs build and publish]
    DOCBUILD --> DOCS[TechDocs storage]
    UI --> DOCS
    CI[CI/CD system] --> API[DevOps backend integration]
    UI --> API
```

This diagram shows related yet independent flows: Catalog ingestion builds the entity index; TechDocs builds documentation; DevOps plugins query the CI/CD system. The portal links them through metadata and APIs.

## 8. Observing the Pipeline and Diagnosing Failures

### 8.1. Checking from the Input Source

When an entity does not appear in the Catalog, start from the input:

1. Does the URL/repository exist and is it reachable?
2. Is the Location registered, or is the provider running?
3. Did the provider discover the right repository/entity?
4. Does the descriptor file have the exact name and path expected by the integration?
5. Does the provider have authentication, rate-limit, or network errors?

If ingestion never discovers the entity, processing and stitching have no data to work on.

### 8.2. Checking Processing

If the source was discovered but the entity is invalid:

- Check YAML/JSON parsing.
- Check `apiVersion`, `kind`, `metadata.name`, `namespace`, and `spec`.
- Check policy/schema errors.
- Check custom processors, annotations, and referenced URLs.
- Check external source read permissions and backend logs.

The Backstage Catalog UI typically surfaces entity info and relevant processing errors. For deeper investigation, inspect backend logs and entity status via the Catalog API according to project operational permissions.

### 8.3. Checking Stitching and Relations

If the Component appears but its page does not show the expected owner, System, or dependencies:

- Verify the entity reference uses the right `kind:namespace/name`.
- Verify the target entity (Group/System/API/Component) has been ingested and processed.
- Inspect the actual relations on the final entity.
- Check whether any custom processor/policy modifies or drops data.
- Wait for an appropriate refresh cycle or trigger a refresh via supported procedures, then re-verify.

For example, `spec.owner: payments` may be interpreted under the default namespace; writing `group:default/payments` explicitly helps readers recognize the exact kind and namespace the descriptor intends to reference.

### 8.4. Failure Table by Stage

| Symptom | Suspected Stage | First Check |
| --- | --- | --- |
| New repository not discovered | Ingestion | SCM provider, repository filters, token permissions, sync schedule |
| Location reports URL read error | Ingestion | URL, Location type, integration, and access permissions |
| Entity missing despite YAML file existing | Ingestion or processing | Did the provider find it; then check parsing/policies |
| Entity reports YAML/schema error | Processing | Descriptor content, schema, and entity policies |
| Processor timeout or API 429 | Processing | Processor logs, timeouts, retry/backoff, rate limits |
| Component exists but owner navigation/display is broken | Stitching or reference | Group entity, owner ref, and relations on final entity |
| Owner updated in repo but UI is stale | Ingestion/refresh/processing/stitching | Last sync time, processing state, and cache/UI |
| Location deleted but entity persists | Source ownership/lifecycle | Is the entity still supplied by another provider/location |
| Duplicate entity identity | Ingestion/ownership | Multiple sources creating the same `kind/namespace/name` |
| Component exists but TechDocs has no content | TechDocs pipeline | Docs source, builder/publisher, storage, and annotation |
| CI plugin cannot find service | Mapping/integration | Component ref, annotations/mapping, and backend API |

## 9. Designing a Reliable Ingestion Pipeline

### 9.1. Define the Source of Truth

For every data field, designate the ultimately responsible system. For instance, owner may be managed in the repository, Group membership by the IdP, and deployment status by CI/CD.

Never let two sources write the same field without precedence rules. When conflicts occur, there must be a way to determine which data is correct and who resolves it.

### 9.2. Use Stable Identifiers

Entity references must stay stable across syncs. Avoid arbitrarily changing `metadata.name` because other Components, APIs, or plugins may reference that entity. If renaming is necessary, plan updates for all related references and links.

### 9.3. Design Resilient Providers

Providers should handle:

- Temporary API unavailability.
- Rate limits and retries with backoff.
- Partial source record failures while remaining records stay valid.
- New entities, modified entities, and entities removed from the source.
- Repeated syncs without creating duplicate entities.
- Observability into last run time, discovered entity counts, and error counts.

Periodic sync needs a frequency matched to change rate and API limits. Infrequently changing data does not need constant polling; critical data may warrant events or shorter intervals.

### 9.4. Keep Processor Responsibilities Focused

Custom processors should focus on a single testable responsibility. Avoid cramming sync logic, calls to multiple systems, ownership mapping, and permission checks into one processor.

If external API calls are required, account for timeouts, retries, appropriate caching, concurrency limits, and traceable logging. Do not let a slow API stall the entire entity processing pipeline.

### 9.5. Protect Sources and Credentials

- Allow only approved sources; restrict arbitrary URL registration.
- Never put tokens/secrets in entity annotations or `catalog-info.yaml`.
- Grant repository read credentials following the principle of least privilege.
- Prevent processors from accessing arbitrary sensitive internal addresses; control URL readers and egress.
- Treat Catalog data as metadata visible to many users; do not ingest confidential data.
- Verify plugin/backend permissions both when reading external sources and when serving data.

## 10. Relationship to Software Templates, TechDocs, and Ownership Metadata

Ingestion, processing, and stitching form the data foundation for many features:

| Feature | How It Depends on the Catalog | What to Control |
| --- | --- | --- |
| Software Catalog UI | Displays final entities and relations | Entities have accurate sources, metadata, and relations |
| Ownership | Uses `spec.owner` and Group entities | Groups are synced, owner references are valid |
| Software Templates | Can create repo/descriptor and add entity to Catalog | Template generates valid metadata and source is registered/discovered |
| TechDocs | Component metadata points to docs location | Annotations, repository docs, and TechDocs build/publish |
| CI/CD plugins | Use entity ref/annotations to map services to pipelines | Stable mapping and authorized backend integration |
| Search and discovery | Finds entities via processed metadata | Complete metadata, consistent names and tags |

Example when a Software Template creates a new service:

1. Scaffolder creates the repository.
2. The template generates `catalog-info.yaml` with `kind`, `metadata.name`, `spec.owner`, and required metadata.
3. The template registers the location or a provider discovers the repository via the configured mechanism.
4. Ingestion accepts the descriptor.
5. Processing validates and enriches the entity.
6. Stitching builds the final entity and relations.
7. The Component appears in the Catalog; TechDocs and other plugins can then consume that metadata.

A template task reporting success does not mean the entity has already appeared in the Catalog. Track both flows: **resource creation** and **entity ingestion**.

## 11. Hands-On Exercise: Tracing a Component from Git to Catalog

**Scenario:** An organization has a `payment-api` repository, a `payments` team, a `checkout` system, and a CI/CD pipeline. The developer portal needs to display the Component, owner, System, documentation, and pipeline links.

**Tasks:**

1. Identify the source for `payment-api`: static Location or SCM provider? Document URL, read permissions, and update cadence.
2. Write a Component descriptor with appropriate `owner`, `system`, `lifecycle`, `type`, and TechDocs annotation.
3. Identify the sources supplying Group `payments` and System `checkout`. Record the source of truth for each entity.
4. Describe the necessary processing steps: parsing, schema/policy, processors, references, and potential errors.
5. Draw the expected relations among `payment-api`, `payments`, `checkout`, and another dependency.
6. List what to verify on the final entity after stitching: metadata, owner/system relations, and dependency relations.
7. Simulate three errors: unreachable Git URL, non-existent owner Group, and invalid YAML schema. Classify each error into the right stage.
8. Describe how to update an owner and how to remove a repository from the Catalog without losing entities still managed by another source.
9. Explain how to confirm TechDocs built and the CI plugin read the right pipeline; explain why neither guarantees Catalog ingestion succeeded.

Notes template:

```markdown
# Catalog ingestion trace

- Entity: component:default/payment-api
- Source of truth: ...
- Ingestion mechanism: Location / Entity Provider
- Source URL or system: ...
- Refresh/update strategy: ...

| Stage | Input | Operation | Expected output | Failure signal |
| --- | --- | --- | --- | --- |
| Ingestion | ... | ... | ... | ... |
| Processing | ... | ... | ... | ... |
| Stitching | ... | ... | ... | ... |

Expected relations:
- payment-api → owner → payments
- payment-api → part of → checkout
- payment-api → depends on → ...

Ownership and lifecycle:
- Component metadata owner: ...
- Provider/source owner: ...
- Update path: ...
- Removal behavior: ...

Verification:
- Entity visible: ...
- Processing errors: ...
- Relations: ...
- TechDocs: ...
- CI/CD mapping: ...
```

### Self-Assessment Criteria

- Distinguish Location from Component and Entity Provider.
- Identify inputs and outputs for each stage.
- Do not equate `spec.owner` with ingestion source ownership.
- Explain why a Component can exist even if its referenced Group is not resolved yet.
- Inspect relations on the final entity, not just the source YAML.
- Track Catalog, TechDocs, and CI/CD flows separately.
- Have a strategy for updates/deletions and conflicting data sources.

## 12. Connecting to Upcoming Topics

Once you understand ingestion, processing, and stitching, you can design reliable data sources and metadata for **DEVOPS_BACKSTAGE**. Subsequent lessons can dive deeper into entity providers, custom processors, policies, relation modeling, Catalog refresh, and integrating data from Git/SCM, identity providers, cloud inventories, or DevOps systems.

Always trace an entity backward from the portal page to its source, then forward through the stages to explain why the final data has its current shape. This tracing habit pinpoints root causes whenever the Catalog is missing entities, shows wrong owners, lacks relations, or holds stale data.

## References

The following official Backstage pages describe the Catalog model, entity sources, and extension points. Verify specific APIs against your deployed Backstage version:

- [Backstage Software Catalog](https://backstage.io/docs/features/software-catalog/): entity model, locations, ingestion, and Catalog.
- [Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/): entity descriptor structure and metadata/spec fields.
- [Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): entity lifecycle in the Catalog.
- [Catalog Backend](https://backstage.io/docs/features/software-catalog/configuration/): Catalog configuration and data sources.
- [External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/): approaches for integrating data sources and extending the Catalog.
