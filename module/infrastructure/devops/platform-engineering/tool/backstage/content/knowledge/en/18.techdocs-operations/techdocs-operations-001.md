# Decoupling Documentation Generation in CI from Serving in Backstage

## 1. Goal of the Decoupled Architecture

In TechDocs, **generating documentation (generate/build)** and **serving documentation (serve/read)** are two separate responsibilities. Generating transforms Markdown along with MkDocs configuration into a static site. Serving retrieves the generated static site and renders it inside Backstage when a user opens the Docs page of a Catalog entity.

In the basic configuration, `techdocs-backend` can fetch the source itself, run the generator, publish the output, and return the documentation to the user. This approach is convenient during development or experimentation. When a portal has many services, large documentation sites, and multiple backend instances, building directly within the request flow increases load, wait times, and scaling complexity.

The architecture recommended by Backstage for production offloads the build step to the repository's CI/CD. CI validates the source, generates the static site, and publishes it to cloud storage. Backstage switches to `builder: external`; `techdocs-backend` only reads the site from storage and returns it to the TechDocs Reader. As a result, build load is distributed across repositories/CI runners, while the portal focuses on serving ready-made content.

In the **DEVOPS_BACKSTAGE** module, this organization allows the Software Catalog to remain the entry point for navigating to documentation, while each team owns its repository and publish pipeline. The Platform Team manages storage standards, access permissions, and shared TechDocs configuration.

## 2. Comparing Basic and Recommended Deployments

| Criterion | Basic (`builder: local`) | Recommended (`builder: external`) |
| --- | --- | --- |
| Where generation runs | `techdocs-backend` when a user opens Docs | Repository CI/CD or external build system |
| Where publishing runs | Backend publishes after generation | CI publishes after generation |
| Default storage location | Backend filesystem if using the local publisher | External storage such as S3, GCS, or Azure Blob Storage |
| Backend responsibility | Prepare, generate, publish, and read | Read the published site and serve the Reader |
| First-time doc load time | May have to wait for source fetch and build | Usually only needs to read existing static files |
| Scaling multiple backend instances | Local filesystem makes sharing and persistence difficult | Shared storage across instances |
| Best suited for | Local development, demos, and experimentation | Production and portals with many entities |

`builder: external` is not a different generator. It is a build strategy option that tells the TechDocs backend that an external process is responsible for building and publishing the site. If external is configured but CI has not published the site yet, Backstage will not build it as a fallback when a user opens Docs.

Example Basic configuration commonly used during development:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Example Recommended configuration used when CI/CD already publishes sites to S3:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

## 3. Architecture and Component Responsibilities

In the Recommended deployment, each component has clear boundaries:

| Component | Responsibility | Generates? | Serves to users? |
| --- | --- | --- | --- |
| Git repository | Stores Markdown, `mkdocs.yml`, `catalog-info.yaml`, and assets | No | No |
| CI/CD runner | Checks out source, validates, runs TechDocs CLI, and publishes | Yes | No |
| TechDocs CLI / generator | Generates the static site using the selected engine | Yes | Only local preview when using the serve command |
| Cloud storage | Stores the static site per entity | No | Should not be exposed directly to the Reader in the recommended model |
| `techdocs-backend` | Reads static files from publisher/storage, applies required processing, and serves API | No when using external builder | Yes, via backend API |
| TechDocs frontend/Reader | Calls backend and renders documentation in Backstage | No | Renders in the UI |
| Software Catalog | Provides entity identity and metadata/source reference | No | Serves as entry point to entity and Docs pages |

```mermaid
flowchart LR
    subgraph REPO[Repository]
      SRC[docs/ + mkdocs.yml]
      ENT[catalog-info.yaml]
    end
    subgraph CI[CI/CD]
      CHECKOUT[Checkout + validate]
      GEN[TechDocs CLI generate]
      PUB[TechDocs CLI publish]
    end
    STORE[(Cloud storage)]
    subgraph PORTAL[Backstage]
      CAT[Software Catalog]
      UI[TechDocs Reader]
      BE[techdocs-backend<br/>builder: external]
    end
    SRC --> CHECKOUT
    ENT --> CAT
    CHECKOUT --> GEN --> PUB --> STORE
    CAT --> UI
    UI --> BE
    BE --> STORE
    STORE --> BE --> UI
```

CI and Backstage do not need to share the same runtime or filesystem. The contract between them is **entity reference + publisher/storage location + TechDocs output format**.

## 4. Request Flow When a User Opens TechDocs

When a developer opens the Docs tab of `component:default/payments-api`, the TechDocs Reader frontend sends a request to `techdocs-backend`, including the entity identity and current page path. The backend uses the configured publisher to retrieve the required files from storage and returns the content to the Reader.

Read flow:

1. Catalog provides the entity reference and entity page.
2. The user selects Docs; TechDocs Reader identifies the entity and documentation path.
3. Reader calls the `techdocs-backend` API.
4. Backend queries the publisher/storage by entity path and file path.
5. Backend returns HTML, CSS, images, JSON, and required metadata.
6. Reader applies TechDocs transformers and renders the page inside Backstage.

During serving, TechDocs strips JavaScript from static HTML before injecting the content into Backstage for security reasons. Therefore, do not design documentation that depends on arbitrary custom JavaScript published inside the site.

Key takeaway: `techdocs-backend` remains the layer that serves content and connects to storage. Switching to the external builder does not mean the frontend reads the bucket directly or that the backend is removed.

## 5. Entity Source Reference and Site Identity

Each Catalog entity has an annotation indicating the documentation source:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

`dir:.` indicates that `mkdocs.yml` and documentation content are located in the same directory as `catalog-info.yaml`. When CI checks out the repository, the source directory must point to that directory containing `mkdocs.yml`.

For an entity with namespace `default`, kind `Component`, and name `payments-api`, the publish parameter is:

```text
default/Component/payments-api
```

The entity triplet order is `namespace/kind/name`, not `kind/namespace/name`. This value must match the Catalog entity the user opens. In a monorepo, each entity can have its own source directory and entity reference.

The `backstage.io/techdocs-ref` annotation and the `--entity` flag serve two different purposes: the annotation locates the source in the Catalog; `--entity` identifies where the site is published. Both contracts must be kept synchronized across repositories and CI.

## 6. Why Build in CI/CD?

Decoupling build from documentation read requests delivers operational benefits:

- **Do not block user requests with builds:** opening Docs for the first time does not require cloning the repository and running MkDocs.
- **Load distribution:** each repository builds on its own runner; runners can scale according to documentation change volume.
- **Pre-release validation:** CI can lint, validate links, and fail before a new site is published.
- **Permission separation:** CI has write access to storage; Backstage backend only needs read access.
- **Persistence:** static sites reside in shared storage rather than depending on a single pod's filesystem.
- **Multi-instance deployment:** every backend instance reads from the same published site.
- **Traceability:** builds can be tied to a commit SHA, pipeline run, and entity reference.

In return, the organization must operate pipelines, cloud storage, credentials, cleanup, and mechanisms to ensure every entity with documentation is published. The external builder does not trigger pipelines automatically; each repository needs an appropriate workflow.

## 7. Preparing the Source in CI

The pipeline must check out the correct branch/commit of the repository containing the documentation. Typical structure:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   └── operations.md
└── src/
    └── ...
```

Example checkout and file validation steps:

```yaml
steps:
  - name: Checkout source
    uses: actions/checkout@v4
    with:
      fetch-depth: 1

  - name: Validate TechDocs source
    run: |
      test -f catalog-info.yaml
      test -f mkdocs.yml
      test -f docs/index.md
```

If `backstage.io/techdocs-ref` points to `dir:./documentation`, pass `./documentation` as the source directory. If documentation resides in another repository, check out that repository into the workspace and use the exact path. Do not generate from the monorepo root when `mkdocs.yml` actually lives in a subdirectory.

## 8. Generating the Static Site with TechDocs CLI

CI installs TechDocs CLI and the documentation engine dependencies. Example with MkDocs:

```bash
npm install --global @techdocs/cli
python -m pip install 'mkdocs-techdocs-core==1.*'

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site
```

By default, TechDocs CLI uses Docker and the TechDocs container to provide the generator environment. `--no-docker` can be used if the runner already has the proper MkDocs, `mkdocs-techdocs-core`, and all required plugins installed. When choosing `--no-docker`, CI must explicitly manage Python/package versions so build results remain reproducible.

`generate` produces the static site along with `techdocs_metadata.json`. This metadata contains information such as content hash/etag for the CLI to compare content during the publish step. Keep the output of the generate step intact for publishing; do not copy sites from another build or manually edit metadata.

## 9. Publishing the Site to Storage

After `generate` succeeds, CI uses `techdocs-cli publish` to upload the output. AWS S3 example:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

Parameter meanings:

| Option | Purpose |
| --- | --- |
| `--publisher-type` | Selects `awsS3`, `googleGcs`, or `azureBlobStorage` matching the backend publisher |
| `--storage-name` | Bucket/container where the site is stored |
| `--entity` | Entity reference in `namespace/kind/name` format |
| `--directory` | Generated output directory, e.g., `./site` |
| `--skip-if-unchanged` | Skips upload when the new site's etag matches the already published site |

`--publisher-type` and the storage name must be compatible with `techdocs.publisher` in Backstage `app-config.yaml`. Sites are stored by entity path in storage; publishing with the wrong entity reference causes the backend to fail to find documentation at the location the Reader requests.

## 10. Configuring Backstage in External Mode

In Backstage `app-config.yaml`:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

When `builder` is `external`, the backend does not attempt to generate and publish when a user opens TechDocs. It reads the existing site from the publisher. For GCS or Azure Blob Storage, change `publisher.type` and the corresponding provider configuration.

This is the core configuration, not the complete credential setup. The Backstage runtime needs an AWS role/identity with read access to the bucket; CI needs a role/identity with write access. Do not place a shared admin access key in both environments purely for configuration convenience.

If a custom build strategy is used, behavior may differ from the default strategy. In standard configurations, `local` means the backend builds it itself; `external` means an external process handles the build.

## 11. Publisher as the Contract Between CI and Backstage

CI and backend must agree on publisher type, storage name, and entity path. Publishers support common storage backends:

| Publisher | Backend configuration | CLI flags |
| --- | --- | --- |
| AWS S3 | `type: awsS3`, `awsS3.bucketName` | `--publisher-type awsS3 --storage-name <bucket>` |
| Google Cloud Storage | `type: googleGcs`, `googleGcs.bucketName` | `--publisher-type googleGcs --storage-name <bucket>` |
| Azure Blob Storage | `type: azureBlobStorage`, `azureBlobStorage.containerName` | `--publisher-type azureBlobStorage --storage-name <container>` |
| Local filesystem | `type: local` | Not used as a multi-instance cloud CI/production model if backends must share sites |

Storage must be provisioned beforehand and configured in the correct region/container. CI does not create buckets automatically just by running `techdocs-cli publish`. The backend publisher needs to know where to read sites; the CLI needs to know the same location to write sites.

## 12. Separating CI Write Permissions from Backend Read Permissions

This is an important security boundary in the recommended architecture:

| Identity | System using it | Minimum permissions |
| --- | --- | --- |
| CI publisher role | GitHub Actions/Jenkins/CircleCI or other runners | Write/update objects in the assigned TechDocs bucket or prefix |
| Backstage reader role | `techdocs-backend` runtime | Read objects and published site metadata |
| Storage administrator | IaC/platform operations | Create buckets, encryption, lifecycle, access policies, and auditing |

With AWS, GitHub Actions OIDC can be used to assume short-lived roles. Backends running on EKS/ECS or AWS environments can use the corresponding workload role. With GCP/Azure, prefer Workload Identity Federation or environment-scoped managed identities.

Do not grant bucket-wide delete permissions to CI if it only needs to write sites for a subset of entities. If a pipeline needs to clean up old sites, separate cleanup permissions and scope them to a dedicated prefix/role. Do not make the bucket public just for frontend access; the recommended model has `techdocs-backend` read storage and serve the Reader.

## 13. AWS S3 and IAM Configuration Principles

Example publisher configuration:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Create two separate roles:

- `TechDocsPublisherRole`: CI can write objects to the TechDocs bucket/prefix; if using `--skip-if-unchanged`, the CLI also needs to read the metadata/etag required for comparison according to the publisher implementation.
- `BackstageTechDocsReaderRole`: the backend can read objects from the bucket/prefix and does not need write permissions.

Specific IAM permissions depend on the publisher implementation, bucket policy, encryption/KMS, and enabled features. If the bucket uses SSE-KMS, read/write roles may need corresponding KMS permissions. Check access-denied logs and official Cloud Storage documentation to grant the exact actions; do not copy `s3:*` or `Resource: *` policies into production.

## 14. CI/CD Integration for Multiple Repositories

Each repository containing documentation should have its own publish workflow or use a reusable workflow from the Platform Team. The workflow must know the corresponding entity reference.

GitHub Actions example with AWS OIDC:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

permissions:
  contents: read
  id-token: write

concurrency:
  group: techdocs-default-component-payments-api
  cancel-in-progress: false

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Generate TechDocs
        run: npx @techdocs/cli generate --source-dir . --output-dir ./site

      - name: Publish TechDocs
        env:
          TECHDOCS_S3_BUCKET_NAME: ${{ vars.TECHDOCS_S3_BUCKET_NAME }}
        run: |
          npx @techdocs/cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

This is an illustrative workflow; the AWS role needs a trust policy scoped to the specific repository/branch or environment. If invoking the CLI via `npx`, pin package versions per organizational standards instead of letting production builds unexpectedly change to the latest version. MkDocs dependencies must be installed if using `--no-docker`; this example leaves the CLI using Docker by default.

Per-entity `concurrency` prevents two workflows from publishing the same site simultaneously. When a repository contains multiple entities, generate the concurrency key and `--entity` per entity rather than using a single hardcoded value.

## 15. Operating Monorepos and Multiple Entities

In a monorepo, a single repository may contain multiple `catalog-info.yaml` files and multiple documentation sites. Each entity must define:

- The source directory containing `mkdocs.yml` and `docs/`.
- The exact entity reference in the Catalog.
- Trigger filters matching its docs/config directory.
- Its own storage path for the entity.
- Its own concurrency group to prevent workflows from overwriting each other's sites.

Example structure:

```text
platform-monorepo/
├── services/
│   ├── payments-api/
│   │   ├── catalog-info.yaml
│   │   ├── mkdocs.yml
│   │   └── docs/
│   └── customer-profile/
│       ├── catalog-info.yaml
│       ├── mkdocs.yml
│       └── docs/
└── .github/workflows/
    └── techdocs.yml
```

Workflows can determine changed entities from paths or use a reusable workflow accepting `source-dir` and `entity-ref`. Never publish the output of `services/payments-api` under the `customer-profile` entity simply because they share a repository.

## 16. Caching, Latency, and Consistency

With external storage, every time the Reader loads content it may trigger requests from the backend to cloud storage. If the bucket is far from the backend or the site contains many assets, load times can increase. Backstage allows configuring `techdocs-backend` to use a supported cache store to cache responses and reduce storage reads.

When designing caching:

- Measure actual latency before enabling cache or changing TTL.
- Determine the maximum acceptable duration for users to see stale documentation after a publish.
- Verify cache invalidation/expiry when the pipeline publishes a new version.
- Monitor hit ratio, storage errors, response size, and page load time.
- Do not cache indefinitely if documentation needs rapid updates or has differing access controls.

An entity's storage path is typically updated when the pipeline publishes a new site. If an older workflow finishes after a newer workflow, it may write stale content to the same entity path. Use concurrency/serialization and only publish from approved branches/commits to prevent stale builds from overwriting newer ones.

## 17. Migrating from Basic to Recommended

Do not switch `builder` to external before sites have been generated and published from CI. A safe migration path:

1. Verify every entity requiring TechDocs has a valid source reference, MkDocs config, and documentation.
2. Select cloud storage and create the bucket/container.
3. Configure the Backstage publisher to read the new storage; verify read credentials.
4. Create a CI workflow for a pilot entity; generate and publish the site.
5. Open the entity in Backstage and confirm the Reader reads the site from storage.
6. Roll out workflows to the remaining repositories/entities.
7. Verify all sites are published and no critical entity exists only on the local filesystem.
8. Change `techdocs.builder` from `local` to `external`.
9. Restart/roll out the Backstage backend and verify Docs pages.
10. Monitor storage errors, latency, cache, and pipelines during the transition period.
11. Once stable, revoke unnecessary storage write permissions from the backend.

If rollback is needed, you can temporarily switch `builder` back to local while investigating external storage, keeping in mind that the local builder can generate sites from current sources and use the configured publisher. Do not use rollback to mask persistently failing CI pipelines.

## 18. Troubleshooting Across the CI and Backstage Boundary

| Symptom | Layer to check | Common cause | Resolution |
| --- | --- | --- | --- |
| CI does not run when docs change | Workflow trigger | Path filter missing `docs/**`, `mkdocs.yml`, or descriptor | Add path/branch triggers |
| Generate cannot find config | Prepare/source directory | `--source-dir` points to the wrong directory without `mkdocs.yml` | Check checkout path and `techdocs-ref` |
| Build fails on MkDocs plugin | Generator | Plugin missing dependencies or not allowlisted | Pin/install approved plugins and inspect build logs |
| Publish reports access denied | CI identity | Role missing write or KMS permissions | Check OIDC trust, bucket policy, and KMS |
| Publish succeeds but Docs does not appear | Entity/storage contract | Wrong `--entity`, bucket, or publisher type | Match namespace/kind/name with backend config |
| Backend returns 404 | Reader/backend | Site not published yet or path does not exist | Check object path in storage |
| Backend returns 403 | Backend identity | Backend role missing read permissions | Grant read access to the right bucket/prefix |
| Page still shows old version | Pipeline/cache | Workflow has not published or cache has not expired | Check commit SHA, etag, publish logs, and cache TTL |
| One entity overwrites another's site | Pipeline mapping | Wrong hardcoded entity reference | Use entity mapping per repository/monorepo path |
| Multiple workflows overwrite each other | Concurrency | Concurrent publishes for the same entity | Use concurrency keys per entity and branch |
| Works locally but fails in CI | Environment parity | Different Python/MkDocs/plugin versions or Docker | Pin dependencies and use the same generator image |
| Backstage backend is slow reading docs | Storage/network | Distant bucket or many assets | Measure latency and configure appropriate caching |

The investigation order should be: **CI trigger → checkout/source directory → generate output → publish identity/path → storage object → backend publisher/read identity → Reader/cache**. Do not alter frontend routes when storage does not yet contain a site for the correct entity.

## 19. Lab Exercise

Set up the architecture that decouples generation from serving for Component `payments-api`:

1. Verify `catalog-info.yaml` has `backstage.io/techdocs-ref: dir:.` and entity reference `default/Component/payments-api`.
2. Inspect `mkdocs.yml`, `docs/index.md`, and navigation.
3. Create a test S3 bucket for TechDocs.
4. Create a CI role with permissions to publish sites to the required bucket/prefix; configure OIDC if using GitHub Actions.
5. Create a Backstage runtime role with read-only permissions to the site.
6. Add a workflow to check out source, generate with TechDocs CLI, and publish with the exact entity reference.
7. Run the workflow and verify static files along with `techdocs_metadata.json` appear in the storage path.
8. Configure Backstage `techdocs.builder: external` and `publisher.type: awsS3` with the bucket/region.
9. Open the Component's Docs page in Backstage and verify content is served through `techdocs-backend`.
10. Revoke write permissions from the backend role and confirm the Reader still works.
11. Modify a Markdown file, re-run the pipeline, and verify the new version appears.
12. Run two test workflows for the same entity to verify concurrency and stale build protection.
13. Temporarily misconfigure `--entity` or the bucket to observe errors, then restore the correct configuration.

Verification table:

| Item | Expected result to verify | Notes |
| --- | --- | --- |
| Source contract | Annotation and entity reference match | ... |
| CI generation | Pipeline generates static site successfully | ... |
| CI publish | Site is written to the correct bucket and entity path | ... |
| CI identity | Has only required write permissions | ... |
| Backend config | `builder: external`, publisher matches storage | ... |
| Backend identity | Has read-only permissions | ... |
| Reader | Docs page renders via Backstage backend | ... |
| Update flow | New docs commit is published and readable | ... |
| Concurrency | Workflow does not overwrite newer site with older build | ... |
| Cache/latency | Measured and handled appropriately | ... |

## 20. Production Checklist

Before operating TechDocs in a Recommended deployment, confirm:

- [ ] Every entity has a valid `backstage.io/techdocs-ref` and a clearly defined source directory.
- [ ] Repository CI/CD is responsible for preparing, generating, and publishing the site.
- [ ] Pipelines trigger when documentation, MkDocs config, or related metadata changes.
- [ ] Generator/CLI and MkDocs dependencies are version-pinned or use a controlled image.
- [ ] CI validates source, navigation, links, plugins, and static output before publishing.
- [ ] `techdocs-cli generate` produces valid output and `techdocs_metadata.json`.
- [ ] `techdocs-cli publish` uses the correct publisher type, storage name, entity reference, and output directory.
- [ ] Backstage sets `techdocs.builder: external` after CI publishing succeeds.
- [ ] Backend `techdocs.publisher` matches the storage used by CI.
- [ ] CI identity has minimal write permissions; backend identity has read-only permissions.
- [ ] Storage is not unintentionally public; `techdocs-backend` is the layer that reads and serves the Reader.
- [ ] OIDC/workload identity or short-lived credentials are used where supported by the provider.
- [ ] Pipelines have per-entity concurrency control and publish only from valid source branches/commits.
- [ ] A caching strategy exists based on latency metrics and freshness requirements.
- [ ] Logs capture commit SHA, pipeline run, entity reference, and publish results for traceability.
- [ ] Tested CI failures, access denied errors, wrong entity paths, stale caches, and backend read failures.
- [ ] Procedures exist for rollback, deleting old sites, and revoking credentials when needed.

Learners complete the topic **TechDocs Operations — Decoupling Documentation Generation in CI from Serving in Backstage** when they can explain the Basic/Recommended architecture, create a CI pipeline to generate/publish static sites, configure the external builder and cloud publisher for Backstage, separate CI write permissions from backend read permissions, and verify the Reader flow fetching documentation through `techdocs-backend`. This forms the foundation for **DEVOPS_BACKSTAGE** to serve documentation reliably, scalably, and with clear security boundaries when the portal runs in production.

## References

- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/)
- [Backstage — TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/)
- [Backstage — How to Migrate from Basic to Recommended](https://backstage.io/docs/next/features/techdocs/how-to-guides/)
