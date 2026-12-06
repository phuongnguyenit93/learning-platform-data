# Declaring Static Catalog Locations in Backstage

## 1. What Is a Catalog Location?

The Software Catalog needs to know **where to read entity descriptors from** before it can display Components, APIs, Resources, Systems, Domains, Groups, or Users. A *catalog location* is a source address that the Catalog can access to read one or more descriptors in a supported format.

In Backstage, this source can be declared directly in backend configuration using `catalog.locations`. Locations declared this way are called **static locations** because they are part of the deployment configuration. When the backend starts with that configuration, the Catalog registers and begins processing the specified sources.

In the **DEVOPS_BACKSTAGE** module, static locations are useful for bootstrapping platform metadata such as Groups, Domains, Systems, and core Components of the developer portal. Once the Catalog ingests the right sources, entity pages can display ownership, system relationships, APIs, Resources, and TechDocs links. Software Templates and DevOps plugins can then rely on the same metadata model.

A location is not the entity itself, nor is it the browser URL of a Catalog page. It is the **entry point of the ingestion process**: a file path or URL containing an entity descriptor, or a `Location` entity describing other descriptors to read.

## 2. Declaring Static Locations in app-config.yaml

Static locations are typically declared in the `catalog.locations` section of the `app-config.yaml` used by the backend:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/components/payments-api/catalog-info.yaml

    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org/platform-team.yaml
```

Each entry has two basic properties:

| Property | Meaning | Examples |
| --- | --- | --- |
| `type` | Type of location reader to use | `url`, `file` |
| `target` | URL or source path the backend should read | YAML file URL, local file path |

With `type: url`, `target` points to a resource readable through Backstage's URL reader mechanism. The source can be a public YAML file or a URL belonging to an integrated Git system. With `type: file`, `target` points to a file on the filesystem that the backend process has permission to read.

The `raw.githubusercontent.com` example above uses raw file URLs for illustration. For private GitHub repositories, you must configure the GitHub integration and appropriate repository read credentials in the backend. Never put tokens into URLs or commit tokens into `app-config.yaml`.

### Where Should Static Locations Be Placed?

`catalog.locations` is a Catalog backend configuration. If the repository uses the standard Backstage structure with `packages/backend`, place the configuration in the config file actually loaded by the backend, usually the root `app-config.yaml` and environment override files. Do not place this configuration in a file read only by the frontend and expect the backend to pick it up.

When changing the static locations list in a deployed environment, deliver the new configuration to the backend and perform a rollout/restart per operational procedures so the process reloads the config. Ensure all backend instances use consistent configuration.

## 3. Pointing Directly to an Entity Descriptor

If a YAML file contains only a single entity, a static location can point directly to that file. Example `catalog-info.yaml` for a Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
spec:
  type: service
  lifecycle: production
  owner: group:default/platform-team
```

Location declaration:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/payments-api/main/catalog-info.yaml
```

The Catalog reads the descriptor, checks its structure, and processes the `Component` entity through the configured ingestion pipeline. For the owner relation to resolve, the `Group` entity `group:default/platform-team` must also be recognized by the Catalog from a valid source.

For local files in a development environment, `type: file` can be used:

```yaml
catalog:
  locations:
    - type: file
      target: ../../examples/catalog-info.yaml
```

The path here is only an example; it must be adjusted to match the filesystem and how the backend process runs in the repository/container. The backend needs to be able to read the file at that exact path. A path existing on a developer's laptop does not mean it exists inside the production container.

`file` locations are suitable for fixtures, local examples, or file sources deployed alongside the backend. For organizational metadata that needs long-term management, a Git source or controlled catalog repository is usually easier to review and audit.

## 4. Using a Location Entity to Group Multiple Descriptors

When a repository contains many entity descriptors, it is not necessary to add every URL to `app-config.yaml`. You can create a **Location entity** as a manifest listing the targets for the Catalog to read.

Example `org-catalog.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Location
metadata:
  name: commerce-catalog
  description: Entity list for Commerce Platform
spec:
  type: url
  targets:
    - ./groups/commerce-team.yaml
    - ./systems/commerce-platform.yaml
    - ./components/storefront/catalog-info.yaml
    - ./components/checkout-api/catalog-info.yaml
    - ./apis/checkout-http.yaml
    - ./resources/payments-db.yaml
```

The static location only needs to point to this manifest:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
```

Backstage processes the `Location` entity, then reads the targets listed in `spec.targets`. For relative URLs, targets are resolved relative to the Location source containing them. This allows a repository to organize descriptors into folders while maintaining a single root registration point.

A `Location` entity is itself an entity in the Catalog. Therefore, if rules are configured to restrict allowed entity kinds, you must allow `Location` when the static target is a Location descriptor, while also allowing the actual kinds contained in the underlying targets.

### How Do Static Locations and Location Entities Differ?

| Concept | Where Declared? | Role |
| --- | --- | --- |
| Static location | `catalog.locations` in backend configuration | Registers a fixed input source when the backend runs |
| `Location` entity | YAML file with `kind: Location` | Lists one or more other descriptor targets |
| Domain/business entity | YAML file with `kind: Component`, `API`, `Group`, ... | Describes software, organization, or resources managed by the Catalog |

You can think of `catalog.locations` as the list of starting points, the `Location` entity as a list of child sources, and the business entities as the final data being ingested.

## 5. Restricting Ingested Entity Types with Rules

A static location can declare `rules` to limit the kinds allowed to be read from that source. For example, an organizational catalog source contains Group, System, Component, API, and Resource:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
      rules:
        - allow:
            - Location
            - Group
            - User
            - Domain
            - System
            - Component
            - API
            - Resource
```

The `allow` list should match the descriptors actually present in the source. Do not expand the allowlist by copying every possible kind if the repository does not use them. If the source has no `Location` entity, there is no need to allow that kind just because an example includes it.

Rules help control which entity types are accepted from a location; they do not replace URL validation, repository access permissions, or user permission checks. A trusted source still needs to be managed through reviews and access controls.

## 6. Choosing Proper URL Sources and Git Integrations

For sources hosted in Git, the URL must point to content the backend can read. You can use raw file URLs or repository URLs supported by built-in URL readers. Do not use arbitrary web UI page URLs if the reader does not support that format.

Example GitHub integration and static location configuration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/org-catalog.yaml
```

This is an illustrative example for the GitHub integration. `GITHUB_TOKEN` must be supplied from a secret manager or backend environment variable and have only the repository read permissions needed. Depending on the version and URL reader, specific supported GitHub URL formats may vary; follow the URL reader conventions of the Backstage version in your repository.

When choosing a Git source, consider:

- Which branch or ref is the official source, such as `main` or a release branch.
- Who has permission to edit descriptors and who reviews changes to owner/lifecycle metadata.
- Whether the URL stays stable if the repository is renamed or moved.
- Whether the token has least-privilege read access and how it is rotated.
- Whether the backend can reach the Git host through the deployment environment's network/proxy.

A static location pointing to a ref that advances with branch commits can pick up new content when the Catalog refreshes per backend mechanics. For strict release processes, clearly define the branch/ref and how ingestion is verified after each change.

## 7. Ingestion Workflow from Location to Entity

Declaring a new location only initializes the data source. The Catalog must still read, parse, and process descriptors before entities can be queried.

```mermaid
flowchart TD
    A[Backend loads app-config.yaml] --> B[Register static catalog location]
    B --> C[Location reader reads URL or file]
    C --> D[Parse YAML and determine entity kind]
    D --> E[Validate and run entity processors]
    E --> F[Stitch relations and metadata]
    F --> G[Save entity to Catalog database]
    G --> H[Frontend Catalog displays entity]
    C -->|Read error| X[Ingestion error]
    D -->|Invalid YAML or schema| X
    E -->|Processor or policy fail| X
```

At a high level, the workflow includes these stages:

1. **Registration:** the backend registers the location from configuration.
2. **Read:** the URL/file reader retrieves source content.
3. **Parse:** YAML content is parsed into entity descriptors.
4. **Validate/process:** the Catalog verifies structure and runs processors to normalize, enrich, or enforce rules.
5. **Stitch relations:** relations such as `ownedBy`, `partOf`, and `dependsOn` are created from references.
6. **Persist and query:** entities are stored in the Catalog backend and served to the frontend via the Catalog API.

Therefore, seeing a registered location does not mean every underlying entity was ingested successfully. You must check the ingestion status and actual entities.

## 8. Organizing Catalog Repositories for Multiple Teams

For large portals, a centralized catalog repository can be dedicated to Groups, Domains, Systems, and shared metadata, while each service repository manages its own `catalog-info.yaml`.

Example layout:

```text
platform-catalog/
├── org-catalog.yaml
├── groups/
│   ├── platform-team.yaml
│   └── commerce-team.yaml
├── domains/
│   └── commerce.yaml
├── systems/
│   └── commerce-platform.yaml
└── resources/
    └── shared-postgres.yaml

payments-api/
└── catalog-info.yaml

storefront/
└── catalog-info.yaml
```

The backend can declare a static location pointing to `org-catalog.yaml` and required root locations. Service repositories can be registered via other workflows such as Scaffolder, discovery providers, or additional static locations. Avoid unintentionally registering the same descriptor through multiple sources, as multiple locations pointing to one entity can cause source ownership errors or complicate lifecycle management.

A useful principle is defining the **source of truth** for each metadata group:

- Organizational groups and shared Domains/Systems can be managed by the platform team in the catalog repository.
- Component metadata can live alongside the service's source code repository so owners update it within the same code changes.
- Metadata owned by external systems can be synchronized via providers instead of manual duplication.

There is no single repository layout that fits every organization. What matters is having clear ownership and update workflows.

## 9. Static Locations and Other Ingestion Methods

Static locations fit known sources managed alongside backend configuration. The Catalog also offers other registration/discovery methods depending on plugins and versions.

| Ingestion Method | When Appropriate | Characteristics |
| --- | --- | --- |
| Static `catalog.locations` | Bootstrap sources, platform metadata, fixed source lists | Changed via backend configuration and deployment workflow |
| `Location` entity | Grouping multiple descriptors under one manifest | A single root source can reference multiple targets |
| Registering locations via API/Scaffolder | Users create new services and need to register metadata | Suitable for controlled self-service workflows |
| Catalog entity provider/discovery | Syncing entities from Git, cloud, or external systems | Provider manages source discovery and updates via its own mechanism |

Do not add a new static location for every service created daily if that list changes continuously. With self-service workflows, a Software Template can create a repository and register `catalog-info.yaml` via the appropriate API/flow; with a large number of repositories, providers/discovery can reduce manual URL management.

Static locations also do not automatically scan an entire Git organization. They only read declared targets and targets referenced by Location entities. If you need pattern-based or organization-wide repository discovery, use the appropriate provider/discovery mechanism instead of assuming a root URL will automatically find every file.

## 10. Security and Governance for Static Locations

A static location can cause the backend to access URLs or the filesystem. Therefore, declared sources must be treated as part of the system's trust boundary.

- Only add URLs from Git hosts or domains approved by the organization; review `catalog.locations` changes like infrastructure configuration changes.
- Prevent untrusted users from controlling arbitrary URLs fetched by the backend. Control domains, network egress, and URL reader integrations to reduce the risk of accessing unintended internal resources.
- For private repositories, use least-privilege read credentials managed by a secret store; never embed tokens in query strings or URLs.
- For `file` locations, restrict paths to permitted directories, ensure the backend process only reads necessary files, and never point to files containing secrets.
- Only allow necessary entity kinds via `rules`; enforce ownership/review for descriptors and owner-change workflows.
- Never write passwords, tokens, private keys, or sensitive personal data in entity metadata, annotations, or tags.
- Monitor ingestion errors and source changes, while ensuring logs avoid printing credentials or sensitive responses from Git providers.

Catalog location rules control which entity types are ingested; they are not portal permission policies. Which data users can view or act upon also depends on Backstage's authentication, authorization, and plugin permission policies.

## 11. Common Errors and Troubleshooting

| Symptom | Possible Cause | Verification and Resolution |
| --- | --- | --- |
| Location is not registered | Invalid YAML config, config not loaded by backend, or wrong `catalog.locations` placement | Check the config used at startup and backend logs |
| URL returns `404` | Wrong owner/repository/branch/path or file moved | Open the source URL with appropriate permissions, verify file existence, and fix target |
| URL returns `401`/`403` | Private repository or token lacks read permission | Check Git integration and backend token minimum permissions |
| File location cannot be read | Wrong path in container or backend user lacks permission | Check runtime path and filesystem permissions |
| YAML is readable but entity does not appear | Invalid schema, kind not allowed, or processor error | Review ingestion errors, fix descriptor, and update location rules |
| Location entity does not load child targets | Wrong path in `spec.targets` or relative targets resolved from another source | Check base URL/path and read permissions for each target |
| Component appears but owner relation is empty | Group/User not ingested yet or wrong reference | Register the owner entity and fix `spec.owner` |
| Location added but Catalog still shows stale data | Backend hasn't loaded new config or ingestion/refresh hasn't finished | Check rollout, logs, and Catalog refresh state |
| Same entity appears from multiple sources | Multiple locations/providers point to the same descriptor | Pick a single source of truth and remove redundant registrations |
| Static location points to repo but doesn't find all files | Static locations do not scan an entire organization automatically | List targets via a Location entity or use a provider/discovery |

When investigating, check in this order: **configuration loaded → location registered → reader accesses source → descriptor parsed/validated → entity stored → relations stitched**. This order helps isolate the exact failing layer.

## 12. Hands-On Practice: Declaring Static Locations

Practice in a Backstage development environment or test repository:

1. Create a test catalog repository with one Group, one System, and one Component descriptor.
2. Place the descriptors in separate folders and create `org-catalog.yaml` with `kind: Location` referencing each file.
3. Add a static location of `type: url` in `catalog.locations` pointing to `org-catalog.yaml`.
4. If using a private repository, configure the Git integration with a read-only test credential; do not put tokens in YAML files.
5. Start/roll out the backend to load the config and observe location registration logs.
6. Open the Catalog, locate the Group, System, and Component; verify `spec.owner`, `spec.system`, and relations.
7. Test restricting `rules` to allow only necessary kinds; verify the outcome with a descriptor whose kind is outside the allowlist.
8. Test changing one target to an invalid path to observe ingestion errors, then restore the valid target.
9. Check Git status and confirm no secrets or sensitive local files were committed.

Example practice configuration:

```yaml
catalog:
  locations:
    - type: url
      target: https://raw.githubusercontent.com/acme/platform-catalog/main/org-catalog.yaml
      rules:
        - allow: [Location, Group, System, Component]
```

The example above allows only the kinds used in this exercise. If the manifest includes API, Resource, Domain, or User entities, add those exact kinds to the allowlist.

Record your results:

| Item | Outcome to Verify | Notes |
| --- | --- | --- |
| Static location | Backend registers the exact URL/file | ... |
| Location entity | Child targets are read | ... |
| Entity ingestion | Group, System, Component appear in Catalog | ... |
| Relations | Owner and System resolve properly | ... |
| Rules | Kinds outside allowlist are rejected per config | ... |
| Security | No tokens appear in Git or logs | ... |

## 13. Checklist and Completion Criteria

Before using static locations in a real environment, confirm:

- [ ] `catalog.locations` is placed in the configuration file actually loaded by the backend.
- [ ] Each location declares the correct `type` and `target`.
- [ ] URLs point to readable files; file locations exist in the backend's runtime filesystem.
- [ ] Private repository sources are accessed via proper backend Git integration/credentials.
- [ ] Location entities are used when grouping multiple descriptors and targets resolve properly.
- [ ] `rules` allow the exact entity kinds to ingest, including `Location` when the source is a Location descriptor.
- [ ] Owner, System, API, and Resource entities referenced by Components are also ingested.
- [ ] No multiple sources unintentionally register the same entity.
- [ ] Ingestion errors are checked after adding or modifying sources.
- [ ] URLs/paths, network egress, file permissions, and secrets are managed according to security policies.
- [ ] Static location config changes go through review and the backend deploy/rollout process.

Learners complete the topic **Data Ingestion — Declaring Static Catalog Locations** when they can add a URL/file source to `catalog.locations`, use a `Location` entity to organize multiple descriptors, configure appropriate rules, and verify entities and relations appear in the Catalog. This is an important bootstrapping step for **DEVOPS_BACKSTAGE** to maintain a Software Catalog with clear data sources, reliable ownership, and solid integration with Software Templates, TechDocs, and DevOps tools.
