# Distinguishing Location Registration, Discovery, and Entity Providers in Backstage

## Lesson Objectives

After this lesson, you will be able to:

- Explain the steps through which data enters the Software Catalog from external sources.
- Distinguish between **Location registration**, **discovery**, and **entity providers** by purpose, operation, and data ownership.
- Configure static Locations in `app-config.yaml` and understand the workflow for registering a repository or `catalog-info.yaml` file from the Catalog Import UI.
- Configure GitHub Discovery to automatically find descriptors across an SCM organization.
- Describe how an entity provider synchronizes data from external systems using full/delta mutations.
- Distinguish providers from processors, understand Catalog Rules, readonly mode, and how to handle orphaned entities.
- Select the appropriate data ingestion mechanism for the **DEVOPS_BACKSTAGE** portal.

## 1. Why Are Multiple Ingestion Methods Needed?

Backstage's Software Catalog needs data about Components, APIs, Resources, Systems, Domains, Users, Groups, and other entities. This data may reside in Git repositories, HR management systems, CMDBs, cloud platforms, or internal systems that already track software.

Backstage does not require every organization to manually enter each entity into a separate database. Instead, the Catalog provides multiple ways to identify data sources and bring entities into the processing pipeline. Three common mechanisms are:

1. **Location registration:** tells the Catalog where one or more entity descriptor files are located. This is suitable when a team wants to register a specific repository or file.
2. **Discovery:** automatically finds descriptors within a configured source scope, such as scanning repositories in a GitHub organization by path and filters. This is suitable when the number of repositories is large or changes frequently.
3. **Entity provider:** fetches data from a source system, transforms it into Backstage entities, and synchronizes that entity set into the Catalog. This is suitable when the source data is not directly represented as `catalog-info.yaml` or requires business-specific data mapping.

These three approaches differ in **how sources are found**, **who is responsible for creating entities**, and **how data is updated/deleted**. They can coexist in a single Backstage app, provided ownership and conflict rules are clearly designed.

## 2. Viewing the Entire Ingestion Pipeline

To properly understand the three mechanisms, you need to separate **fetching data from the source** from **processing entities**. At a high level, the Catalog pipeline consists of the following steps:

```mermaid
flowchart TD
    A[Git / SCM / HR / CMDB / internal systems] --> B{Ingestion method}
    B --> C[Location: register URL or file]
    B --> D[Discovery provider: find descriptors automatically]
    B --> E[Entity provider: read and transform source data]
    C --> F[Entity descriptor or unprocessed entity]
    D --> F
    E --> F
    F --> G[Catalog processors]
    G --> H[Parse, validate, normalize, resolve references]
    H --> I[Catalog database]
    I --> J[Stitching and relation computation]
    J --> K[Software Catalog API and UI]
```

Input mechanisms deliver data to the Catalog; processors perform common processing steps; stitching finalizes entities and relations before the UI consumes them. An entity provider can directly emit transformed entities from a source system, yet those entities still pass through the processor pipeline before becoming complete entities in the Catalog.

### 2.1. Providers and Processors Are Not the Same Concept

| Component | Role | Examples |
| --- | --- | --- |
| **Input Location/provider** | Identifies the set of sources or raw entities to synchronize. | Static locations, dynamic location store, GitHub Discovery, HR entity provider. |
| **Processor** | Reads, parses, transforms, validates, or enriches entities in the pipeline. | `UrlReaderProcessor`, descriptor parsing processor, placeholder processor, or custom processors. |
| **Stitching** | Finalizes entities after processing and computes relations derived from metadata. | Creates `ownedBy`, `partOf`, `providesApi`, `dependsOn` from fields in `spec`. |

Discovery is typically an **entity provider** integrated with an SCM system. A processor does not decide on its own to scan an entire GitHub organization; it processes entities/locations already introduced into the pipeline. This is a common misconception when first learning the Catalog.

## 3. Location Registration — Explicitly Declaring Where Descriptors Live

### 3.1. What Is a Location?

A **Location** tells the Catalog how to access a source containing entity descriptors. The source is usually a URL pointing to `catalog-info.yaml`, another YAML file, or a repository that can be analyzed to find descriptors.

For example, the `orders-api` repository contains:

```text
orders-api/
├── catalog-info.yaml
├── README.md
├── mkdocs.yml
└── src/
```

The `catalog-info.yaml` file describes the `orders-api` Component, its owner, System, provided APIs, and dependent Resources. Location registration supplies the URL of the file or repository to the Catalog so the Catalog can read the descriptor and process the declared entities.

**Registering a Location does not mean users enter an entire entity into a form.** The registrant mainly provides the source address; the Catalog parses the source content, checks policies, and sends the entities into processing.

### 3.2. Registering a Component from the UI

In a Backstage app with Catalog Import configured, the standard workflow is:

1. Open **Create**.
2. Select **Register Existing Component**.
3. Enter the URL to the `catalog-info.yaml` file or repository containing the descriptor.
4. Select **Analyze** so the Catalog parses the source and displays the entities expected to be registered.
5. Verify the owner, kind, metadata, references, and warnings.
6. Select **Import** if the results are appropriate and the user has permission to proceed.
7. Open the Software Catalog, find the newly registered entity, and inspect its details page.

```mermaid
flowchart TD
    A[Create] --> B[Register Existing Component]
    B --> C[Enter file or repository URL]
    C --> D[Analyze]
    D --> E{Result valid and permitted?}
    E -->|Yes| F[Import / register Location]
    E -->|No| G[Fix descriptor or source]
    G --> D
    F --> H[Catalog processes entity]
    H --> I[Entity appears in Software Catalog]
```

If a repository does not yet have a descriptor, some import workflows may propose creating a pull request containing a sample file. The application team must review and merge the change according to the organization's source control process; creating a pull request does not mean the entity is immediately added to the Catalog.

### 3.3. Registering a Location via Static Configuration

The platform team can declare fixed sources in `app-config.yaml`:

```yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/orders-api/blob/main/catalog-info.yaml
```

`type: url` uses the Catalog's built-in URL reader processor. To read content from GitHub, Backstage needs a corresponding GitHub integration configured so it knows how to access the source. Similarly, for GitLab, Bitbucket, or other SCMs, the appropriate integration must be configured.

Static Locations are suitable for platform entities or small, stable sources, such as:

- Groups/Users managed in an organization repository.
- Key Systems or Domains maintained by the platform team.
- Sample entities for local development.
- Configuration sources that the organization wants to control directly in the Backstage deployment repository.

Locations declared in `catalog.locations` are static configuration sources. They **cannot be deleted via the Catalog Locations API**; removing them requires editing the configuration and redeploying the application.

### 3.4. File-Type Locations Are Only for Local/Testing Use

The Catalog supports `type: file` for reading files on the backend filesystem:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/all.yaml
```

The path is resolved relative to the backend's working directory; in a standard Backstage monorepo layout, this is typically `packages/backend/`. When running in a container, make sure the file is actually copied into the container and the path matches the container's working directory.

`type: file` is suitable for local development, testing, and example data. Do not use a filesystem path from a personal machine as a production source because other backends or containers may not have that file. Catalog documentation also notes that this file type does not support placeholders like `$text`, `$json`, and `$yaml` the way URL readers do.

### 3.5. Dynamic Locations via the Catalog API

The Catalog provides a Locations API to create, read, update, and delete dynamic Locations. For example, the API for creating a Location is `POST /locations`. The Catalog Import UI typically uses these analysis and source-registration endpoints.

Dynamic Locations are useful when:

- Developers self-register their own repositories.
- Catalog Import needs to record a new source without modifying backend configuration.
- An internal workflow needs to add a Location under granted permissions.

Unlike static Locations, dynamic Locations are managed via API. However, the API is still subject to Catalog access rules and policies; arbitrary URL registration should not be opened to all users if the backend can read sensitive internal addresses.

## 4. Discovery — Automatically Finding Entity Descriptors Within a Source Scope

### 4.1. What Problem Does Discovery Solve?

Manually registering each repository may work when an organization has a few dozen services, but it becomes difficult to maintain with hundreds or thousands of repositories. New repositories can be forgotten; descriptor files are moved or deleted while old Locations remain; and the platform team must handle repetitive requests.

**Discovery** automatically finds locations containing descriptors within a configured scope. For example, GitHub Discovery scans repositories in an organization or GitHub App, finds files matching `catalogPath`, applies filters, and feeds the discovered Locations into the Catalog.

Discovery is usually provided by an integration-specific entity provider. It does not infer all business information from source code on its own; the source still needs descriptors in Catalog format or mapping rules supported by the provider.

### 4.2. GitHub Discovery

GitHub Discovery is a classic example. To use it, the backend needs the module installed:

```bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-github
```

Then register the module in `packages/backend/src/index.ts`:

```ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-github'));
```

Add the provider configuration in `app-config.yaml`:

```yaml
catalog:
  providers:
    github:
      acmeProduction:
        organization: acme
        catalogPath: /catalog-info.yaml
        filters:
          branch: main
          repository: '.*'
        schedule:
          frequency: { minutes: 30 }
          timeout: { minutes: 3 }
```

In this example:

- `github` is the provider family provided by the GitHub integration.
- `acmeProduction` is the provider ID of the configured instance; it can be named following the `camelCase` convention.
- `organization` specifies the GitHub organization to scan.
- `catalogPath` specifies the descriptor file path within each repository. The default is usually `/catalog-info.yaml`; glob patterns like `/groups/**/*.yaml` can be used when searching for multiple files.
- `filters.branch` restricts the branch to read; `filters.repository` is a regular expression applied to repository names.
- `schedule.frequency` sets the discovery frequency; `schedule.timeout` caps the duration of a single run.

Multiple provider IDs can be declared for different organizations, branches, or scopes. Each provider ID should remain stable over time so the Catalog consistently manages the set of entities belonging to that provider.

### 4.3. Configuring Authentication for GitHub

Discovery requires permission to read repositories and descriptor contents. You can use a Personal Access Token or a GitHub App, depending on the organization's model. For a personal token, GitHub Discovery documentation notes the `repo` scope as the typical minimum needed to read components in private repositories. For a GitHub App, at least repository contents read access (`Contents: Read-only`) appropriate to the scan scope must be granted.

Example integration configuration using a token via an environment variable:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Never commit tokens into a repository. In production environments, prefer centrally managed credentials such as a GitHub App where appropriate, limit permissions and organizations, monitor rate limits, and maintain a rotation/revocation process.

### 4.4. Filtering Discovery Scope

Discovery can be scoped to avoid ingesting every repository:

```yaml
catalog:
  providers:
    github:
      acmeServices:
        organization: acme
        catalogPath: /platform/catalog-info.yaml
        filters:
          branch: main
          repository: '^(orders|payments|catalog)-.*$'
```

Other filter options depending on the provider/version may include topics, visibility, archived repositories, or validating that Locations exist. Check the documentation for the specific integration in use before applying them, as field names and support depend on the provider.

If an organization has thousands of repositories, avoid scanning too frequently. Each discovery run may call SCM APIs to list repositories and read descriptors; excessive frequency can exhaust rate limits, increase backend load, and impact other integrations. Start with a reasonable schedule, monitor logs/metrics, and tune for scale.

### 4.5. Event-Driven Discovery

Some integrations support webhook- or event-based updates; for instance, the GitHub provider can receive `push` and `repository` events when the Events backend and corresponding module are installed and configured. Event-driven mechanisms provide faster responsiveness than waiting solely for periodic scan schedules.

To use webhooks, you need to:

- Configure a webhook on the SCM pointing to the Backstage Events endpoint.
- Install the Events backend and the integration's event module.
- Verify webhook signatures/secrets and restrict sender sources.
- Still maintain an appropriate synchronization/reconciliation strategy to handle missed events or transient failures.

Not all providers support events. If an integration only has scheduled discovery, use a running schedule and monitor rate limits accordingly.

## 5. Entity Provider — Synchronizing Entities from a Source System

### 5.1. When Is an Entity Provider Needed?

Discovery fits when the source already has discoverable `catalog-info.yaml` files. However, many management systems do not store data in Catalog format. For example:

- An HR system stores employees, emails, departments, and direct managers.
- A CMDB stores applications, databases, cloud resources, and dependency relationships.
- An internal service management system stores service owners, tiers, SLAs, and statuses.
- A cloud platform stores accounts, clusters, or resource inventory.

If you want to reflect this data in Backstage, you can write an **entity provider** to call the source API, transform records into entity descriptors, and submit them to the Catalog. An entity provider is the integration layer responsible for the set of entities it manages.

For example, an HR system returns:

```json
{
  "employeeId": "E-1024",
  "displayName": "Nguyen An",
  "email": "an@example.com",
  "department": "Platform Engineering"
}
```

The provider can transform this into a User entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: nguyen-an
  title: Nguyen An
spec:
  profile:
    displayName: Nguyen An
    email: an@example.com
  memberOf:
    - platform-engineering
```

This is only a simplified mapping example. A real provider must handle stable identifiers, missing data, name/email changes, group memberships, source annotations, and personal data protection rules. Do not create User/Group entities manually if the organization already has another identity provider as its authoritative source.

### 5.2. What Does an Entity Provider Do?

A provider typically has the following responsibilities:

1. Read source configuration such as URL, organization, credentials, schedule, or instance ID.
2. Connect to the external system and fetch data via API, database, or events.
3. Transform source records into `DeferredEntity` objects or Catalog-compatible entities.
4. Attach required source management metadata and origin locations.
5. Submit mutations to the Catalog via `EntityProviderConnection`.
6. Manage errors, retries, execution schedules, logs, and metrics.

A provider can be triggered periodically or activated by webhooks/events. The provider's execution timing is decoupled from the Catalog's entity processing loop.

### 5.3. Provider Structure in the Backend

The Backstage CLI can scaffold a provider module skeleton:

```bash
yarn new --select catalog-provider-module
```

The CLI prompts for a module ID and generates a backend module package containing the provider class, configuration, scheduling, and tests. Typical structure:

```text
plugins/catalog-backend-module-inventory-provider/
├── config.d.ts
├── package.json
└── src/
    ├── index.ts
    ├── module.ts
    └── provider/
        ├── InventoryProvider.ts
        ├── InventoryProvider.test.ts
        └── readProviderConfigs.ts
```

The provider class implements the `EntityProvider` interface from `@backstage/plugin-catalog-node`. The module registers the provider with the Catalog via `catalogProcessingExtensionPoint`.

Example module registration:

```ts
import {
  coreServices,
  createBackendModule,
} from '@backstage/backend-plugin-api';
import { catalogProcessingExtensionPoint } from '@backstage/plugin-catalog-node';
import { InventoryProvider } from './provider/InventoryProvider';

export const catalogModuleInventory = createBackendModule({
  pluginId: 'catalog',
  moduleId: 'inventory-provider',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
        scheduler: coreServices.scheduler,
        processing: catalogProcessingExtensionPoint,
      },
      async init({ config, logger, scheduler, processing }) {
        const providers = InventoryProvider.fromConfig(config, {
          logger,
          scheduler,
        });
        processing.addEntityProvider(providers);
      },
    });
  },
});
```

This illustrates the structure under the modern backend module system. `InventoryProvider.fromConfig` and the provider class must be implemented within the package; the registration snippet alone does not establish a connection to the Inventory system.

### 5.4. Provider Name and Data Buckets

Each provider must return a stable name via `getProviderName()`. The Catalog uses this name to identify the entity set managed by the provider. Do not change this name arbitrarily across deployments, as doing so can cause the Catalog to treat the old and new providers as two separate sources.

A provider often manages one or more instances. For example, a single provider might sync HR production and HR sandbox as two instances with different IDs. Each instance needs a unique, stable provider name.

## 6. Full Mutation and Delta Mutation

An entity provider updates its entity set using `connection.applyMutation()`. There are two main mutation types.

### 6.1. Full Mutation — Replacing the Entire Entity Set

A full mutation sends the complete snapshot currently managed by the provider:

```ts
await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
});
```

The Catalog computes the diff between the new snapshot and the existing data in the provider's bucket. Entities still in the snapshot are added/updated; entities no longer present in the snapshot are removed from that bucket. This is suitable when the provider can fetch the entire source dataset on each sync.

### 6.2. Delta Mutation — Sending Only Changes

A delta mutation sends only new/updated entities and entities to be removed:

```ts
await connection.applyMutation({
  type: 'delta',
  added: newEntities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
  removed: removedEntities.map(entity => ({
    entity,
    locationKey: 'inventory-provider:' + providerId,
  })),
});
```

Delta fits sources that emit per-record change events, such as a webhook when an application is created or deleted. The provider must ensure events are processed idempotently, track ordering/cursors, and have a reconciliation strategy so changes are not missed.

### 6.3. Comparing Full and Delta

| Criterion | Full mutation | Delta mutation |
| --- | --- | --- |
| Data sent | Provider's entire snapshot | Only added/updated/removed entities |
| Deletion detection | Entities absent from the snapshot are removed from the bucket | Provider must explicitly supply the `removed` list |
| Best suited for | Source APIs supporting full queries or moderate entity counts | Event streams, webhooks, or sources with reliable change logs |
| Provider complexity | Usually simpler, easier to reconcile | Higher; must manage events, cursors, and idempotency |
| Risk | An incomplete snapshot can wipe entities from the bucket | Lost events can leave the Catalog out of sync with the latest state |

In both cases, a provider only modifies its own bucket. It is not permitted to arbitrarily delete entities belonging to other Locations or providers.

## 7. Location Keys, Source Annotations, and Conflict Handling

### 7.1. Location Keys Identify Entity Source Ownership

Each entity submitted to the Catalog by a provider should include a `locationKey`. This is an opaque string used to distinguish the source that created the entity and resolve conflicts when multiple sources emit the same entity reference (kind, namespace, name).

Example:

```ts
const locationKey = 'inventory-provider:' + providerId;

await connection.applyMutation({
  type: 'full',
  entities: entities.map(entity => ({
    entity,
    locationKey,
  })),
});
```

General rules:

- If the existing entity has no location key, the new entity may replace it according to the Catalog's conflict resolution mechanism.
- If the existing entity already has a location key, a new source can only overwrite it if the location key matches.
- If the entity does not exist yet, the Catalog stores the entity along with the submitting source's location key.

Therefore, a location key must be **unique per source and stable over time**. Do not generate a new random value on every run, and do not share a single key across independent provider instances.

### 7.2. Managed-by-Location and Origin-Location

Entities emitted by a provider must carry these annotations:

- `backstage.io/managed-by-location`: the location/source the provider uses to manage the entity.
- `backstage.io/managed-by-origin-location`: the origin location where the data was declared or fetched from.

Missing these annotations can cause the entity to be rejected or generate warnings in logs. For providers syncing from HR, a CMDB, or an internal API, choose a traceable value such as `hr-system:employees` or the endpoint/source URL following internal conventions.

Simplified example:

```ts
import {
  ANNOTATION_LOCATION,
  ANNOTATION_ORIGIN_LOCATION,
} from '@backstage/catalog-model';

const entity = {
  apiVersion: 'backstage.io/v1alpha1',
  kind: 'User',
  metadata: {
    name: 'nguyen-an',
    annotations: {
      [ANNOTATION_LOCATION]: 'hr-system:employees',
      [ANNOTATION_ORIGIN_LOCATION]: 'hr-system:employees',
    },
  },
  spec: {
    profile: {
      displayName: 'Nguyen An',
      email: 'an@example.com',
    },
    memberOf: ['platform-engineering'],
  },
};
```

This is an illustrative entity. A production provider must map `memberOf` to valid Group entities and ensure the identity source is approved by the organization.

## 8. Catalog Rules and Entity Registration Permissions

The Catalog has a **rules** mechanism to restrict which kinds are allowed to be ingested from a source. By default, the Catalog usually permits `Component`, `API`, and `Location`. To ingest other kinds such as `User`, `Group`, `System`, `Domain`, `Resource`, `Template`, or custom kinds, appropriate rules must be declared.

Example allowing common kinds across the entire Catalog:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location, User, Group, System, Domain, Resource]
```

When `catalog.rules` is declared, the new value **replaces** the default list; therefore, you must retain the default kinds that the organization still wants to ingest. Accidentally declaring only `Group` can cause Component/API entities to be rejected.

Rules can be scoped to individual Locations:

```yaml
catalog:
  rules:
    - allow: [Component, API, Location]
  locations:
    - type: url
      target: https://github.com/acme/org-data/blob/main/org.yaml
      rules:
        - allow: [User, Group]
```

In this example, the `org.yaml` source is allowed to supply User and Group entities; other Locations still follow the global rule. This is helpful when an organization wants to separate HR/organizational sources from component sources.

Rules are a policy for **which kinds are allowed to be ingested from a source**, not a replacement for authentication/authorization. Users still need permission to call the Location registration API; the backend still needs to restrict readable URL sources and the credentials used to access them.

## 9. Readonly Mode and Data Source Lifecycle

### 9.1. Catalog Readonly

If an organization wants the Catalog to reflect only sources configured by the platform team or managed by providers, it can enable:

```yaml
catalog:
  readonly: true
```

Readonly mode disables registering and deleting Locations via the Catalog Locations API. This fits a model where Backstage acts as a mirror of external data sources. However, plugins that rely on the Catalog API to create/update/delete Locations—such as the Catalog Import workflow—will no longer work as before.

Readonly does not mean the Catalog stops ingesting data. Static Locations and discovery/entity providers can still introduce entities through their pipelines. Check how each integrated plugin behaves before enabling this mode.

### 9.2. Orphaned Entities

An entity can become **orphaned** when its original source is no longer managed by the Catalog or when a descriptor is moved/deleted while the old Location has not been updated. By default, the Catalog automatically removes orphaned entities. If an organization wants to retain them for investigation or source migration, it can consider `catalog.orphanStrategy: keep`.

Example:

```yaml
catalog:
  orphanStrategy: keep
```

Do not enable `keep` merely to mask Location registration errors. Establish a process to detect, assign owners to, and clean up entities that no longer have a trusted source; otherwise, the Catalog will accumulate stale data.

### 9.3. Provider Removed from Configuration

When an entity provider that previously supplied data is removed from configuration, the Catalog may by default delete the entities managed by that provider. This behavior can be changed with:

```yaml
catalog:
  orphanProviderStrategy: keep
```

If you want to keep entities while pausing a provider, Catalog documentation recommends considering keeping the provider in configuration with a very long schedule interval instead of deleting the provider entirely. Before replacing a provider, identify the old provider's entity set, the new provider, the location key, and a migration plan to avoid losing data or creating duplicate entities.

## 10. Comparing the Three Mechanisms and How to Choose

| Criterion | Location Registration | Discovery | Entity Provider |
| --- | --- | --- | --- |
| Input | URL to file/repository or local file path | Source scope and search rules | API, database, events, or source system |
| Who defines the entity? | App/platform team writes the descriptor | App team writes the descriptor; discovery finds it automatically | Provider maps source data into entities |
| How sources are found | User or configuration specifies explicitly | Provider scans by filters/path | Provider queries the data source and reads records |
| Updates | Catalog re-reads Location on pipeline cycle | Discovery runs on schedule or events, updating found Locations | Full/delta mutations on schedule or events |
| Customization level | Low to moderate | Moderate, depends on integration | High, requires mapping code and operations |
| Best suited for | Few repositories/descriptors, specific sources | Many SCM repositories following descriptor conventions | HR, CMDB, inventory, systems not storing Catalog YAML |
| Primary responsibility | Descriptor owner and source registrant | Repository owner and platform team configuring provider | Integration/provider team and source data owner |

A practical decision for DEVOPS_BACKSTAGE:

- Use **Location** for shared configuration entities controlled by the platform team, or to allow application teams to register repositories via Catalog Import.
- Use **GitHub/GitLab discovery** when the organization has many repositories following the `catalog-info.yaml` convention.
- Use an **entity provider** to synchronize Users/Groups from HR or asset information from a CMDB/cloud if source data is not managed in repository descriptors.
- Use a **custom processor** when you need to transform or enrich entity data within the pipeline without managing an independent source snapshot/bucket.

## 11. Configuring and Operating the Catalog at Organizational Scale

### 11.1. Separating Data Sources by Ownership

Each source needs a clear owner:

| Data | Common Source of Truth | Content Owner | Suitable Mechanism |
| --- | --- | --- | --- |
| Component, API, Resource | Application repository | Application team | Location or discovery |
| User, Group, membership | HR/Identity provider | IAM/IT or HR | Identity provider or entity provider per architecture |
| System, Domain | Platform governance repo or architecture system | Platform team and business owners | Static Location or provider |
| Cloud resource | Cloud inventory/CMDB | Cloud/platform team | Entity provider or dedicated integration |

Do not let two sources write the same entity reference without clear precedence and handoff rules. When `kind`, namespace, and name collide, the Catalog must resolve conflicts by managing source, which can cause entities from another source to be ignored.

### 11.2. Tuning the Processing Interval

The Catalog runs a periodic entity processing loop. A suggested interval can be configured:

```yaml
catalog:
  processingInterval: { minutes: 45 }
```

This is the suggested minimum interval between processing runs for an entity; the Catalog may stretch the interval to distribute load. Setting it too low can exhaust rate limits of SCMs or source systems accessed by processors. Discovery providers have their own schedules, so both the discovery schedule and processing interval must be tuned to actual traffic.

### 11.3. Monitoring Ingestion Errors

When an entity does not appear, check in order:

1. Is the URL/file source accessible with the backend's credentials?
2. Does the descriptor have valid YAML syntax and entity structure?
3. Do Catalog Rules permit that kind?
4. Did the provider run and emit the Location/entity?
5. Did any processor log parsing, validation, placeholder, or policy errors?
6. Does the entity reference collide with an entity from another source?
7. Was the entity affected by orphan cleanup or a provider bucket change?

The Catalog can write processing errors to logs and emit Catalog error events via the Events plugin if configured. The platform team should monitor these errors so application teams know which entities failed ingestion and why.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Import succeeds but Component is not visible | Descriptor has no valid entity, rejected by policy, or parsing error. | Check Analyze results, backend logs, YAML, and Catalog Rules. |
| Backend cannot read GitHub URL | Integration not configured or credential lacks repository read access. | Configure GitHub integration, check PAT/GitHub App permissions and URL. |
| Static Location cannot be deleted via UI/API | Location is declared in `catalog.locations`. | Remove or edit the static config and redeploy the app. |
| New repository does not appear | Discovery not installed, wrong organization/path/filter/branch, or schedule hasn't run. | Check backend module, provider config, credentials, and scheduler logs. |
| Discovery misses descriptor in subdirectory | `catalogPath` only searches root or glob does not match. | Configure path/glob matching the actual file location. |
| Discovery hits rate limit | Scan schedule too frequent or large repository count. | Increase schedule interval, narrow filter scope, use GitHub App or event support if applicable. |
| HR entities do not appear | Provider not registered, connection error, missing annotations, or faulty mutation. | Check module registration, provider logs, source annotations, and mutations. |
| Old entities vanish after replacing provider | New provider has different ID/location key or old provider removed and orphan policy deleted data. | Plan provider bucket migration and review `orphanProviderStrategy`. |
| Duplicate-named entity ignored or cannot overwrite | Multiple sources emit the same entity reference with different location keys. | Designate a single source of truth or perform a controlled source ownership handoff. |
| Group/User rejected | Catalog Rules do not allow the kind or source is not permitted to provide it. | Add appropriate rules and check Location/provider policies. |
| `readonly: true` breaks Catalog Import | Readonly blocks registering/deleting Locations via API. | Use static/discovery/provider workflows or disable readonly per policy if dynamic import is required. |

## 13. Hands-On Exercise: Selecting Data Ingestion Mechanisms for DEVOPS_BACKSTAGE

### Prompt

The internal portal needs to ingest three groups of data:

1. Application repositories in the GitHub organization `acme` all have `catalog-info.yaml` at the root.
2. A governance repository contains Domain and System entities reviewed by the platform team.
3. An HR API provides a list of employees and departments; this data must become User/Group entities in the Catalog.

Propose a mechanism for each source, explain why, and outline the configuration/ingestion flow. Connecting real credentials is not required.

### Step 1. GitHub Repositories — Discovery

Choose GitHub Discovery because there are many repositories following a shared descriptor convention. Install `@backstage/plugin-catalog-backend-module-github`, register the module, and configure the organization, branch, path, filters, and schedule. Verify repository read permissions using a GitHub App or a token granted appropriate scopes.

### Step 2. Governance Repository — Location

Choose a static URL Location if the Domain/System source rarely changes and the platform team controls it directly in configuration. If application teams or administrators should register sources via the UI, use dynamic Locations and grant appropriate permissions. Ensure rules allow the Domain/System kinds on this source.

### Step 3. HR API — Entity Provider

Choose a custom entity provider because the HR API does not publish `catalog-info.yaml`. The provider reads employees/departments, maps them to User/Group entities, attaches source annotations, and sends full mutations by snapshot or delta mutations by events/change log. Establish HR as the source of truth for Users/Groups and prevent another manual source from writing duplicate entities.

### Step 4. Draw the Pipeline

```mermaid
flowchart TD
    GH[GitHub organization acme] --> DISC[GitHub Discovery]
    REPO[Governance repository] --> LOC[Static Location]
    HR[HR API] --> EP[HR Entity Provider]
    DISC --> CAT[Catalog processing]
    LOC --> CAT
    EP --> CAT
    CAT --> RULE[Validation and Catalog Rules]
    RULE --> DB[(Catalog database)]
    DB --> UI[Software Catalog]
```

### Step 5. Completion Criteria

- [ ] Distinguish between Location, discovery provider, and entity provider.
- [ ] Select the right mechanism for all three data sources and explain why.
- [ ] Identify where to configure `catalog.locations`, `catalog.providers`, and Catalog Rules.
- [ ] Describe the role of processors after an entity is ingested.
- [ ] Explain full/delta mutations and provider location keys.
- [ ] Identify how to protect credentials, restrict sources, and monitor errors.

### Self-Check Questions

**1. Is registering a URL to `catalog-info.yaml` considered discovery?**

No. That is registering a specific Location. Discovery scans a source scope according to rules to automatically find multiple descriptors.

**2. Does GitHub Discovery automatically generate owner metadata if a repository has no descriptor?**

You should not assume so. Discovery finds descriptor locations by path and filters. An entity needs valid content; some import workflows may propose a pull request to create a sample descriptor, but that is a separate workflow requiring review.

**3. Does an entity provider replace processors?**

No. A provider fetches and emits raw entities from a source system. Processors handle entities/locations after they enter the Catalog pipeline.

**4. When should full mutation be used instead of delta mutation?**

Full is appropriate when the provider can fetch a complete snapshot on every run. Delta is appropriate when the source emits per-record changes and the provider can accurately track added/updated/removed entities.

**5. Does `catalog.readonly: true` stop GitHub Discovery?**

No. Readonly blocks registering and deleting Locations via the Catalog API. Static sources and providers can still ingest entities through their respective mechanisms.

## References

- [Backstage — Catalog Configuration](https://backstage.io/docs/features/software-catalog/configuration/): static locations, processors, provider options, rules, readonly, and orphan strategy.
- [Backstage — Registering a Component](https://backstage.io/docs/getting-started/register-a-component/): the Analyze and Import workflow for an entity or repository.
- [Backstage — GitHub Discovery](https://backstage.io/docs/integrations/github/discovery/): installation, provider configuration, filters, schedule, webhooks, and rate limits.
- [Backstage — Custom Entity Providers](https://backstage.io/docs/features/software-catalog/external-integrations/entity-providers/): EntityProvider interface, module registration, full/delta mutations, and location keys.
- [Backstage — Catalog Locations API](https://backstage.io/docs/features/software-catalog/api/locations/): creating, reading, updating, and deleting Locations via API.
- [Backstage — Software Catalog](https://backstage.io/docs/features/software-catalog/): overview of how the Catalog receives, processes, and serves entities.

## Conclusion

Location registration, discovery, and entity providers are three ways to define data sources for the Software Catalog. **Location** fits when you know the exact URL or repository to register; **discovery** fits when you need to automatically find descriptors across an SCM scope; **entity provider** fits when you must sync and transform data from external systems. After entering the Catalog, data continues through processors, policies, the database, and stitching before appearing in the UI. Choosing the right mechanism, defining a single source of truth per entity, and monitoring source lifecycles will keep the DEVOPS_BACKSTAGE Catalog accurate, scalable, and easy to operate.
