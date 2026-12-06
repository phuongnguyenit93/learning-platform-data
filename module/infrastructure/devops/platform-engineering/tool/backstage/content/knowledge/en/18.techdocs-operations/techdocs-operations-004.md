# Publishing Documentation with Consistent Entity Identity

> **Chapter: TechDocs Operations.** In **DEVOPS_BACKSTAGE**, technical documentation must appear on the exact Catalog page of the corresponding service, API, or resource. TechDocs uses the entity's `kind`, `namespace`, and `name` triplet to locate published sites. If the Catalog descriptor, CI variables, and storage path use different values, the pipeline may build successfully while users still see a blank TechDocs page or open the wrong documentation. This lesson covers maintaining a unified identity across the Catalog, source repository, CI/CD, and publisher storage.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain Backstage entity identity and distinguish it from `title`, `owner`, or repository URL.
2. Declare the `backstage.io/techdocs-ref` annotation matching the documentation source location.
3. Prepare `catalog-info.yaml`, `mkdocs.yml`, and the Markdown directory for a TechDocs site.
4. Distinguish between TechDocs Basic deployment and Recommended deployment.
5. Configure the TechDocs backend to read documentation built and published by CI.
6. Use `techdocs-cli generate` and `techdocs-cli publish` with the exact entity triplet.
7. Design pipelines for single repositories and monorepos containing multiple entities.
8. Understand case-sensitivity rules for `--entity` and normalize storage paths.
9. Handle entity renames, namespace changes, and documentation source moves.
10. Verify content is published to the right entity and troubleshoot common errors.

## 2. Entity Identity Is the Key to a TechDocs Site

TechDocs binds a site to an entity in the Software Catalog. Entity identity is determined by three fields:

- `kind`: entity type, e.g., `Component`, `API`, `Resource`.
- `metadata.namespace`: namespace containing the entity; defaults to `default` if omitted.
- `metadata.name`: unique technical name within the namespace and kind.

Descriptor example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  title: Payments Service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Entity references in the Catalog are typically written as:

```text
component:default/payments-service
```

Whereas `techdocs-cli publish --entity` takes the entity triplet in a different order:

```text
default/Component/payments-service
```

Both notations represent the same entity:

| Field | Value in descriptor | Entity reference | CLI `--entity` |
|---|---|---|---|
| Kind | `Component` | `component` | `Component` |
| Namespace | `default` | `default` | `default` |
| Name | `payments-service` | `payments-service` | `payments-service` |

Do not use `metadata.title`, `spec.owner`, repository name, or `site_name` in place of entity identity. `title` is purely a display name; `owner` can change; repositories can be moved; the triplet must match the entity managed by the Catalog.

### 2.1 One Entity Has Its Own TechDocs Path

Publishers store sites using the entity triplet structure:

```text
<namespace>/<kind>/<name>/<generated-site-files>
```

For example, the Payments Service site may be stored under the prefix:

```text
default/component/payments-service/
```

Different entities have separate prefixes:

| Entity | Modern standard storage prefix |
|---|---|
| `component:default/payments-service` | `default/component/payments-service/` |
| `component:default/orders-service` | `default/component/orders-service/` |
| `api:default/payments-api` | `default/api/payments-api/` |
| `component:platform/payments-service` | `platform/component/payments-service/` |

Thus, two entities with the same `metadata.name` but different namespaces or kinds still have separate sites. Conversely, if two pipelines publish the same triplet, they write to the same site and can overwrite each other's content.

### 2.2 Default Namespace Must Be Handled Consistently

If a descriptor does not declare `metadata.namespace`, the Catalog uses the `default` namespace. CI must use `default` in `--entity`, rather than leaving an empty namespace variable that produces an invalid path.

Explicitly declare the namespace in descriptors and use the same value in pipelines so readers can cross-reference easily. If an organization uses multiple namespaces, never assume every entity belongs to `default`.

## 3. Linking an Entity to Source Documentation with `techdocs-ref`

The `backstage.io/techdocs-ref` annotation points to the source location TechDocs uses to prepare documentation. It is the link from the Catalog entity to `mkdocs.yml` and the Markdown directory.

Distinguish values that are often confused:

| Value | Answers the question | Example |
|---|---|---|
| `backstage.io/techdocs-ref` | Where to fetch documentation source? | `dir:.` or `url:https://github.com/acme/docs/tree/main/` |
| CLI `--entity` | Which Catalog entity owns this site? | `default/Component/payments-service` |
| `site_name` in MkDocs | What title does the site display? | `Payments Service` |

Changing the source URL does not automatically change entity identity. Changing `--entity` publishes the site into a different entity's storage prefix.

### 3.1 Source in the Same Repository as the Entity

This is the recommended configuration in most cases:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

`dir:.` means the documentation source lives alongside `catalog-info.yaml`; `mkdocs.yml` is a sibling file and source directories reside beneath that directory.

Repository structure:

```text
payments-service/
├── catalog-info.yaml
├── mkdocs.yml
├── src/
├── deploy/
└── docs/
    ├── index.md
    ├── architecture.md
    └── operations/
        └── runbook.md
```

Keeping docs close to code allows API, architecture, and operational changes to be reviewed in the same pull request as the service.

### 3.2 Source in a Subdirectory

To keep the repository root cleaner, `mkdocs.yml` and `docs` can be placed in a subdirectory:

```text
payments-service/
├── catalog-info.yaml
└── documentation/
    ├── mkdocs.yml
    └── docs/
        ├── index.md
        └── runbook.md
```

Annotation:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation
```

The specified directory must contain `mkdocs.yml`; MkDocs's `docs_dir` setting determines the corresponding Markdown content location.

### 3.3 Source in Another Repository

Some organizations store docs in a separate repository. In that case, use a URL reader reference with the `url:` prefix.

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: url:https://github.com/acme/platform-docs/tree/main/payments/
```

The exact URL depends on the source provider. For example:

- GitHub: `repository/tree/branch` URL.
- GitLab: project or branch URL.
- Bitbucket: `project/repository/source/branch` URL.
- Azure DevOps: `organization/project/repository` URL.

When the URL points to a subdirectory, append a trailing `/` so relative path resolution works reliably. Ensure `mkdocs.yml` and the `docs` directory exist at that location.

The URL reader downloads an archive from the source hosting provider instead of cloning the full Git history, typically reducing the amount of data transferred.

### 3.4 `techdocs-ref` When Using the External Builder

Even when `techdocs.builder` is set to `external`, the entity descriptor still requires the `backstage.io/techdocs-ref` annotation so Backstage recognizes that TechDocs is enabled on the entity.

In the external build model, CI uses the source repository to generate and publish the site. TechDocs backend only reads the published site from storage; the annotation is no longer an instruction for the backend to fetch sources and build on demand.

### 3.5 Using `techdocs-entity` to Point to a Dedicated Documentation Entity

If a Component shares documentation managed by a separate documentation entity, the `backstage.io/techdocs-entity` annotation can redirect the Component's TechDocs page to the entity hosting the documentation.

Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-service
  annotations:
    backstage.io/techdocs-entity: component:default/payments-platform-docs
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

The target documentation entity must exist in the Catalog and have its site published under its own triplet. Use this intentionally when multiple entities genuinely share a single doc set; if each service has its own documentation, publish directly under the service's own identity.

## 4. Preparing an MkDocs Project

TechDocs uses a documentation engine to turn Markdown into a static site. MkDocs is the default engine; other engines must be installed and configured according to the Backstage version.

### 4.1 `mkdocs.yml`

Minimal configuration example:

```yaml
site_name: Payments Service
site_description: Architecture and operations documentation for Payments Service

nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations:
      - Runbook: operations/runbook.md

plugins:
  - techdocs-core
```

`techdocs-core` is the plugin bundling the Markdown features and extensions supported by TechDocs. By default, TechDocs automatically adds this plugin if omitted; automatic injection can be disabled in backend config.

### 4.2 Markdown Content

At minimum, an entry page `docs/index.md` is required:

```markdown
# Payments Service

Payments Service processes payment transactions and integrates with
partner systems.

## Documentation

- [Architecture](architecture.md)
- [Runbook](operations/runbook.md)
```

When adding new pages, update `nav` in `mkdocs.yml` so they appear in navigation.

### 4.3 Validating the Source Tree

- Ensure `mkdocs.yml` resides in the directory referenced by `techdocs-ref`.
- Ensure `docs_dir` points to the right Markdown directory.
- Ensure `index.md` exists.
- Check all relative links in `nav`.
- Symbolic links in the source tree must resolve within the source tree; TechDocs refuses to build if a symlink escapes the tree.
- Do not include tokens, passwords, private keys, connection strings, or secrets in docs.

## 5. Choosing How to Build and Publish

TechDocs supports two main deployment models.

### 5.1 Basic Deployment

In the Basic model:

- `techdocs.builder: local`: TechDocs backend fetches source, generates the site, publishes to storage, and serves content.
- `techdocs.generator.runIn: docker`: generator runs inside `techdocs-container`.
- `techdocs.publisher.type: local`: generated files are stored on the Backstage backend's filesystem.

Basic development configuration:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
  publisher:
    type: local
```

This is convenient when getting started or experimenting with a single Backstage instance. In production, building during reader requests can increase backend load and wait times.

### 5.2 Recommended Deployment

In the Recommended model:

1. Repository CI/CD checks out the source.
2. CI runs `techdocs-cli generate`.
3. CI publishes the static site to object storage.
4. Backstage TechDocs backend reads files from storage and serves the TechDocs Reader.

Backend configuration switches to the external builder:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
```

Publishers support options such as local filesystem, Google Cloud Storage, AWS S3, and Azure Blob Storage. Detailed configuration depends on the provider and plugin version.

With `builder: external`, the backend does not automatically generate and publish sites when users open pages. CI/CD must publish the complete site before the entity is considered ready.

### 5.3 Distinguishing Builder, Generator, and Publisher

| Component | Responsibility | Examples |
|---|---|---|
| Builder | Determines where the build happens | `local`, `external` |
| Generator | Runs the documentation engine | Docker, local MkDocs |
| Publisher | Stores the generated site | `local`, `googleGcs`, `awsS3`, `azureBlobStorage` |

Do not confuse `generator.runIn: local` with `builder: external`. `runIn` only selects the runtime environment for the engine when a build occurs; `builder` determines whether the backend builds itself or only reads already-published sites.

## 6. Publishing with TechDocs CLI

TechDocs CLI provides two primary steps: `generate` and `publish`.

### 6.1 Generate

In the source directory containing `mkdocs.yml` and `docs`:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir . \
  --output-dir ./site
```

- `--source-dir`: location of the MkDocs project.
- `--output-dir`: where to save the generated static site.
- `--no-docker`: runs the engine and dependencies in the current CI environment instead of Docker.

If CI uses Docker, `--no-docker` can be omitted while ensuring the runner has permissions to run Docker. Pick one method consistently with a tested build environment.

### 6.2 Publish

Example publishing to AWS S3:

```bash
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME" \
  --directory ./site \
  --skip-if-unchanged
```

Example publishing to GCS:

```bash
npx @techdocs/cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_GCS_BUCKET" \
  --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME" \
  --directory ./site \
  --skip-if-unchanged
```

`--entity` is a required parameter and must represent the exact entity owning the site. The order is `namespace/kind/name`. If namespace is absent from the descriptor, use `default`.

`--skip-if-unchanged` compares the etag in `techdocs_metadata.json` with the published version; if content is unchanged, the CLI skips uploading. By default, `generate` computes a content hash of the generated site. `--etag` can be passed if an organization prefers a specific input identifier, such as commit SHA.

### 6.3 Syncing Variables with the Catalog Descriptor

Example workflow variables for Payments Service:

```yaml
env:
  ENTITY_NAMESPACE: default
  ENTITY_KIND: Component
  ENTITY_NAME: payments-service
```

These values must originate from the same data source as `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
```

In a Software Template, the Scaffolder can render the entity name into the workflow file from the same parameter used to generate `metadata.name`. Do not hardcode a separate entity name in CI if the template allows users to enter the service name.

Recommended pre-publish validation:

1. Parse the descriptor to extract `kind`, `namespace`, and `name`.
2. Apply the `default` namespace if the field is absent.
3. Compare against CI variables.
4. Fail the pipeline if any of the three values mismatch.
5. Publish only after identity validation succeeds.

## 7. Pipeline for a Single Repository

A repository typically owns one entity and one TechDocs site. The workflow can trigger when `docs/**`, `mkdocs.yml`, or `catalog-info.yaml` changes.

GitHub Actions example:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - "docs/**"
      - "mkdocs.yml"
      - "catalog-info.yaml"
  workflow_dispatch:

permissions:
  contents: read
  id-token: write

jobs:
  publish:
    runs-on: ubuntu-latest
    env:
      TECHDOCS_S3_BUCKET: ${{ vars.TECHDOCS_S3_BUCKET }}
      TECHDOCS_CLI_VERSION: ${{ vars.TECHDOCS_CLI_VERSION }}
      ENTITY_NAMESPACE: default
      ENTITY_KIND: Component
      ENTITY_NAME: payments-service
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.AWS_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: "22"

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install TechDocs CLI
        run: npm install --global "@techdocs/cli@$TECHDOCS_CLI_VERSION"

      - name: Install MkDocs dependencies
        run: python -m pip install "mkdocs-techdocs-core==1.*"

      - name: Generate
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site

      - name: Publish
        run: >
          techdocs-cli publish
          --publisher-type awsS3
          --storage-name "$TECHDOCS_S3_BUCKET"
          --entity "$ENTITY_NAMESPACE/$ENTITY_KIND/$ENTITY_NAME"
          --directory ./site
          --skip-if-unchanged
```

This illustrates pipeline structure; choose Node, Python, TechDocs CLI, and MkDocs plugin versions compatible with your Backstage app and organization lockfiles. In production, pin versions instead of letting the runner install an arbitrary latest release.

`TECHDOCS_S3_BUCKET`, `TECHDOCS_CLI_VERSION`, `AWS_ROLE_ARN`, and `AWS_REGION` are configured in CI variables. The example uses OIDC to assume a short-lived AWS role; configure the role's trust policy for the right repository/branch and grant write permissions only to the target bucket/prefix. Never commit long-lived credentials into workflows.

## 8. Publishing Multiple Entities in a Monorepo

A monorepo may contain multiple entities, each with its own `catalog-info.yaml` and documentation source.

Example:

```text
platform-monorepo/
├── payments/
│   ├── catalog-info.yaml
│   ├── mkdocs.yml
│   └── docs/
│       └── index.md
├── orders/
│   ├── catalog-info.yaml
│   ├── mkdocs.yml
│   └── docs/
│       └── index.md
└── shared/
    └── diagrams/
```

Each entity requires:

- A unique entity triplet in the Catalog.
- A source directory containing its MkDocs project.
- A separate `generate` invocation with its own `--source-dir`.
- A separate `publish` invocation with its own `--entity`.

Example:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir ./payments \
  --output-dir ./site/payments

npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "default/Component/payments-service" \
  --directory ./site/payments

npx @techdocs/cli generate \
  --no-docker \
  --source-dir ./orders \
  --output-dir ./site/orders

npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --entity "default/Component/orders-service" \
  --directory ./site/orders
```

Do not publish Payments Service's site under Orders Service's entity triplet. Also do not reuse a single output directory to publish sequentially for two entities without isolating each generation's output.

### 8.1 One Entity Should Not Have Concurrent Competing Pipelines

If the same entity has multiple workflows publishing to one triplet simultaneously, whichever workflow finishes last can overwrite the site uploaded by another workflow.

To avoid races:

- Designate a single primary publishing pipeline per entity.
- Use concurrency groups keyed by entity triplet.
- If docs are aggregated from multiple sources, merge them into one MkDocs site before publishing.
- Record commit SHA and pipeline run in build metadata to trace the currently served version.

### 8.2 Shared Documentation

If multiple services need a shared guide, consider creating a dedicated documentation entity, publishing one site under that entity's identity, and referencing it from related pages. Use the redirect annotation only when it is genuinely one shared site; do not duplicate the same site across multiple entity triplets without an operational reason.

## 9. Case Sensitivity Rules and Storage Paths

This is a common source of failures where the pipeline builds successfully but TechDocs Reader cannot find the site.

### 9.1 `--entity` Must Match the Descriptor

The CLI argument accepts the entity triplet in `namespace/kind/name` order and is case-sensitive. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: PaymentsService
```

The triplet passed to the CLI matches the descriptor values:

```bash
--entity "default/Component/PaymentsService"
```

Do not arbitrarily convert `Component` to `component` or `PaymentsService` to `payments-service` in CI variables assuming they are identical inputs. Extract the exact entity values to avoid mismatches between validation and publish steps.

### 9.2 Storage Paths in Modern Versions

Starting with TechDocs `0.11.0`, URL access became case-insensitive, matching how the Catalog handles entity refs. Modern TechDocs CLI defaults to publishing under lowercase triplets to maintain stable paths.

The CLI flag `--legacyUseCaseSensitiveTripletPaths` makes the CLI publish using the case-preserving prefix. Use it only if the backend is also configured with `techdocs.legacyUseCaseSensitiveTripletPaths: true` to read storage in that legacy manner. Do not enable this option on modern systems without a specific compatibility requirement.

Legacy configuration example in `app-config.yaml`:

```yaml
techdocs:
  legacyUseCaseSensitiveTripletPaths: true
```

The default value is `false`. Once storage has been migrated to lowercase prefixes, disable legacy mode in both the CLI and backend.

### 9.3 Upgrading from Legacy Storage

Systems upgraded from older TechDocs versions may still have sites stored under case-sensitive prefixes. The CLI provides a `migrate` command to copy content to lowercase triplets:

```bash
techdocs-cli migrate \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET" \
  --verbose
```

After verifying the new sites are readable and Backstage runs a compatible version, old copies can be cleaned up with `--removeOriginal`. This deletes old data; back up, inspect the bucket, and verify migration results before running it.

Do not include the migration command as part of routine daily publish pipelines. For systems already using modern paths, continue using `generate` and `publish`.

## 10. Renaming Entities or Moving Namespaces

`kind`, `namespace`, and `name` form the entity's identity. When any of these three fields changes, the entity identity changes and the TechDocs storage prefix changes as well.

Rename example:

```text
Before: component:default/payments-service
After:  component:default/payment-api
```

Transition plan:

1. Confirm the new entity in the Catalog and the updated descriptor.
2. Update CI variables or the descriptor-parsing step.
3. Rebuild docs and publish under the new triplet.
4. Open TechDocs from the new entity and verify all assets, navigation, and images.
5. Update links, references, and internal docs pointing to the old entity.
6. Delete the old prefix only after verifying no consumers or needed links remain.

Do not change `metadata.title` expecting to move storage paths. Title is not identity. Changing only title keeps the site under the same entity triplet.

## 11. Verifying a Successful Publish

A successful upload alone does not prove the right entity is displaying the right documentation. Check along the chain:

1. **Catalog descriptor:** `kind`, `namespace`, `name`, and `backstage.io/techdocs-ref` are valid.
2. **Source:** `mkdocs.yml`, `docs/index.md`, navigation, and assets exist.
3. **Generate:** `techdocs-cli generate` completes with site output and `techdocs_metadata.json`.
4. **Publish:** CLI uses the right bucket, publisher type, entity triplet, and output directory.
5. **Storage:** object prefix matching the triplet contains `index.html`, assets, and metadata.
6. **Backstage:** open the target entity page, select TechDocs, and verify content.
7. **Freshness:** compare commit/etag with the latest pipeline run.
8. **Isolation:** open another entity and verify its site was not overwritten.

Use the preview CLI before publishing:

```bash
npx @techdocs/cli serve
```

This runs a preview in a Backstage-like environment to check navigation, themes, and assets before uploading.

## 12. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Entity has no TechDocs tab | Missing `backstage.io/techdocs-ref` or `backstage.io/techdocs-entity` annotation | Check entity descriptor and refresh Catalog |
| Generate cannot find MkDocs config | `--source-dir` does not contain `mkdocs.yml` | Point to the right source directory |
| Build succeeds but Reader reports site not found | `--entity` has wrong `namespace/kind/name` | Cross-check triplet with descriptor |
| Site appears under another entity | CI variables hardcoded or pulled from wrong parameter | Parse/validate identity before publishing |
| Namespace path becomes empty | Descriptor omits namespace and CI does not fall back to `default` | Apply the `default` namespace |
| Old URLs only work with exact casing | Storage created using legacy paths | Check TechDocs version and migration plan |
| Site does not update after merge | Pipeline did not trigger or published from wrong branch | Check branch/path filters and artifacts |
| Publish succeeds but docs are stale | Builder is `external` and CI has not uploaded new version | Check pipeline and bucket object timestamp/etag |
| Two entities show identical content | Two pipelines share `--entity` or prefix | Separate entity triplets and output directories |
| Monorepo publishes only one service | Workflow only generates root or lacks matrix | Run separate generate/publish per entity |
| Broken image links | Wrong relative path or `docs_dir` | Check paths in MkDocs source |
| Navigation missing new page | `nav` not updated | Add entry to `mkdocs.yml` |
| Build rejected due to symbolic link | Symlink points outside the source tree | Move target inside source tree or replace link |
| CI lacks bucket write permissions | Credential/role missing permissions or wrong bucket | Check identity and minimum write permissions |
| CLI and backend produce different paths | Legacy triplet option/config mismatch | Align publisher/backend and disable legacy mode once migrated |

## 13. Lab Exercise: Publishing TechDocs for Payments Service

### Scenario

**DEVOPS_BACKSTAGE** has Component `payments-service`, namespace `default`, kind `Component`. Source code and docs reside in the same repository. CI must publish documentation to S3 for Backstage to serve in a Recommended deployment.

### Part A — Standardize the Entity Descriptor

Create `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
  title: Payments Service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

### Part B — Create Documentation Source

Create `mkdocs.yml`:

```yaml
site_name: Payments Service
nav:
  - Overview: index.md
  - Architecture: architecture.md
plugins:
  - techdocs-core
```

Create the `docs/` directory containing `index.md` and `architecture.md`.

### Part C — Configure Backstage Backend

Configure TechDocs to use the external builder and the same publisher bucket:

```yaml
techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
```

Ensure the backend has read access to object storage and CI has write access to the target bucket/prefix.

### Part D — Publish from CI

1. Check out the repository on the release branch.
2. Install a TechDocs CLI version compatible with the Backstage app.
3. Install `mkdocs-techdocs-core` and required dependencies.
4. Generate the site from the source directory.
5. Publish with `--entity default/Component/payments-service`.
6. Verify the `default/component/payments-service/` prefix in storage.
7. Open the Component in Backstage and inspect the TechDocs page.

### Part E — Identity Testing

| Change | Expected result |
|---|---|
| Change `metadata.title` | Site remains bound to the same entity triplet |
| Change `metadata.name` | CI publishes under the new triplet |
| Change `namespace` | Storage prefix changes according to namespace |
| Omit `namespace` | Pipeline uses `default` |
| Change `ENTITY_KIND` to `API` | Publishes to `API` prefix; must match real entity kind |
| Two pipelines publish same triplet | Pipelines must be serialized or consolidated |
| Two entities in monorepo | Each entity has its own source/output/prefix |

### Completion Criteria

- Entity identity is derived from `kind`, `namespace`, and `name`.
- `techdocs-ref` annotation points to the correct source directory or repository URL.
- `mkdocs.yml` and `docs/index.md` build cleanly.
- CI generates and publishes under the right entity triplet.
- Backend uses the matching publisher and builder mode.
- Storage prefix matches the entity opened in the Catalog.
- Pipeline handles default namespaces and casing consistently.
- No two publishers race to write the same entity site.
- Verified TechDocs page and assets after publishing.

### Self-Check Questions

1. Why should `metadata.title` not be used as the TechDocs key?
2. How does the entity reference `component:default/payments-service` differ from the CLI triplet?
3. When should you use `dir:.`, `dir:./sub-folder`, and `url:`?
4. Why is `techdocs-ref` still needed when `techdocs.builder` is `external`?
5. How do Basic and Recommended deployments differ?
6. Why does a monorepo need separate output directories for each entity?
7. What information does `--skip-if-unchanged` rely on?
8. Why must `--entity` exactly match the descriptor?
9. How do lowercase storage paths relate to legacy case-sensitive triplets?
10. When renaming an entity, how should the TechDocs site be migrated?

## 14. References

- [Backstage — TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Configuring CI/CD to generate and publish TechDocs sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/next/features/techdocs/how-to-guides/)
- [Backstage — TechDocs FAQ](https://backstage.io/docs/next/features/techdocs/faqs/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)

> **Version note:** Publisher configuration names, engines, CLI flags, and storage behavior depend on the deployed TechDocs version. Examples use MkDocs and AWS S3 for illustration; GCS or Azure Blob Storage can be substituted. Check `techdocs-cli --help` and the corresponding publisher configuration in your Backstage app before rolling pipelines out to production. This lesson focuses on entity identity and publishing; a dedicated domain Content QA review has not yet been performed.
