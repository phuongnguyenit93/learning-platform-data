# Building TechDocs in CI and Serving from Shared Storage

**Chapter: Hands-on Exercise**

This lesson belongs to the `DEVOPS_BACKSTAGE` service. Backstage combines Software Catalog, metadata ownership, Software Templates, and TechDocs to create a self-service developer portal. In the docs-as-code model, technical documentation is stored alongside the service or component repository, reviewed like code, and automatically built on changes. This hands-on exercise implements TechDocs using the **external builder** model: CI generates the static site and publishes it into shared object storage, while the Backstage TechDocs backend reads documentation from that storage to render it in the portal.

The desired outcome is a repeatable workflow: a developer edits documentation in Git, pull request checks validate the content, a pipeline on a protected branch builds TechDocs, publishes the right entity into shared storage, Software Catalog links the entity to its documentation, and users can open the TechDocs page in Backstage.

Bucket names, regions, entities, roles, and versions in the examples are illustrative values. During practice, substitute your lab resources and package versions compatible with your running Backstage version.

## 1. Deployment Model to Build

TechDocs provides a docs-as-code approach to managing documentation. Documentation typically lives in a repository's `docs` directory, MkDocs defines the site structure, and TechDocs plugins provide Backstage-specific integrations.

There are two common ways to generate documentation:

- **Local builder:** The TechDocs backend builds documentation on demand, then saves the result to the publisher.
- **External builder:** CI/CD builds documentation beforehand and publishes it to shared storage; the TechDocs backend only reads and serves pre-built documentation.

This exercise chooses the external builder because it fits shared portals: builds run inside controlled pipelines with logs and gates; the backend does not have to spawn build processes when users open pages.

~~~mermaid
flowchart LR
    A["Developer edits docs in Git"] --> B["Pull request checks"]
    B --> C["Protected branch merge"]
    C --> D["CI installs pinned tools"]
    D --> E["TechDocs CLI generates site"]
    E --> F["Validate generated site"]
    F --> G["Publish entity docs"]
    G --> H["Shared object storage"]
    I["Backstage Software Catalog"] --> J["TechDocs entity page"]
    H --> K["TechDocs backend"]
    K --> J
    I --> J
~~~

Components:

| Component | Role |
|---|---|
| Git repository | Stores `docs`, `mkdocs.yml`, and `catalog-info.yaml` |
| MkDocs | Converts Markdown and config into a static website |
| TechDocs Core | Provides TechDocs-specific plugins and integrations |
| TechDocs CLI | Generates and publishes the site in CI |
| CI/CD | Validates, builds, verifies, and publishes |
| Object storage | Stores built sites for multiple Backstage replicas to access |
| TechDocs backend | Reads the site from the publisher and serves it to the frontend |
| Software Catalog | Identifies entity, owner, and documentation source location |
| TechDocs frontend | Renders documentation on the entity page |

## 2. Preparing a Docs-as-Code Repository

Example repository for component `catalog-api`:

~~~text
catalog-api/
├── catalog-info.yaml
├── mkdocs.yml
├── package.json
├── package-lock.json
├── requirements-docs.txt
└── docs/
    ├── index.md
    ├── architecture.md
    ├── api/
    │   └── overview.md
    └── runbooks/
        ├── deployment.md
        └── incident-response.md
~~~

Meanings:

- `catalog-info.yaml` declares the entity for Software Catalog and the annotation pointing to docs.
- `mkdocs.yml` defines site name, navigation, and plugins.
- `docs/` contains Markdown content.
- `package.json`/`package-lock.json` pin TechDocs CLI and Node tool versions if the repository uses them.
- `requirements-docs.txt` pins Python/MkDocs plugin versions needed for generation when running without Docker.

Documentation can be placed in a separate repository or the service repository. What matters is that the source location is readable by the Software Catalog and CI publishes under the exact entity reference.

## 3. Declaring the Entity and TechDocs Annotation

Example `catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: catalog-api
  description: API serving product catalog data
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/catalog-platform
~~~

The `backstage.io/techdocs-ref` annotation indicates the documentation source location. The value `dir:.` means the current directory of the catalog location; TechDocs looks for the MkDocs config and `docs` folder from that location. If documentation resides elsewhere in the repository, point to the exact directory containing the MkDocs config.

The entity reference in the example is:

~~~text
default/component/catalog-api
~~~

This entity reference must be consistent in three places:

1. `kind`, `namespace`, and `name` in `catalog-info.yaml`.
2. The entity value passed to the publish command.
3. The entity opened by users in the Software Catalog.

If published under a different entity reference, the portal may fail to find documentation even though objects exist in the bucket.

## 4. Configuring MkDocs and TechDocs Core

Create `mkdocs.yml` at the repository root:

~~~yaml
site_name: Catalog API
site_description: Operational and development documentation for Catalog API
docs_dir: docs

nav:
  - Overview: index.md
  - Architecture: architecture.md
  - API: api/overview.md
  - Runbooks:
      - Deployment: runbooks/deployment.md
      - Incident Response: runbooks/incident-response.md

plugins:
  - techdocs-core
~~~

The `techdocs-core` plugin provides extensions and behaviors required for documentation compatibility with TechDocs. If adding other MkDocs plugins, check compatibility with your `techdocs-core` version and build environment.

Example `docs/index.md`:

~~~markdown
# Catalog API

Catalog API provides catalog data for internal applications.

## Components

- API service
- Database
- Cache
- Background indexer

## Related Documentation

See [architecture](architecture.md) and the [deployment runbook](runbooks/deployment.md).
~~~

Principles to apply:

- Navigation must point to real files.
- Relative links must work after MkDocs builds.
- Never put secrets, tokens, private keys, or production data into docs.
- Operational docs must have an owner and review date.
- Use pull requests to review changes affecting production operations.
- Do not rely on local file paths on a developer's machine.

## 5. Pinning Build Tools for Reproducible Results

CI must use controlled tool versions. If every pipeline run pulls the latest CLI or plugin version automatically, the same commit may produce different sites over time.

In the repository:

- Declare TechDocs CLI in `devDependencies` and commit `package-lock.json`.
- Pin `mkdocs-techdocs-core` and Python dependencies in `requirements-docs.txt` or a corresponding lockfile.
- Use organization-supported Node and Python versions.
- If using the Docker generator, pin the image by immutable tag or approved digest.
- Update tools in separate pull requests and re-run all checks.

`requirements-docs.txt` or the Python lockfile must specify exact versions tested with the organization's Backstage/TechDocs setup. Pick versions from the project's compatibility matrix, lock transitive dependencies per platform team processes, and commit the lockfile. Never use open version ranges or install `latest` in production pipelines.

## 6. Validating Documentation Before Publishing

Do not publish merely because the generate command returned exit code 0. CI should check:

- MkDocs config parses cleanly.
- Every file in navigation exists.
- Internal links and images resolve.
- No secrets or sensitive data are present.
- Site output contains the home page and required assets.
- Entity reference is valid.
- Build output originates from the current commit.

Minimal output verification:

~~~bash
test -s site/index.html
find site -maxdepth 2 -type f
~~~

This checks file existence, not link or content validity. Add a link checker matching MkDocs URL conventions and a secret scanning step prior to publishing.

If the repository uses relative links, verify paths after building rather than checking Markdown sources alone. A link may look valid in an IDE but break when rendered into a static site.

## 7. Generating TechDocs in CI

TechDocs CLI can generate sites using Docker or a pre-installed Python environment. This exercise chooses the non-Docker approach so CI directly controls Python dependencies:

~~~bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
~~~

Conditions:

- CI has installed Node dependencies from `package-lock.json`.
- Python and MkDocs dependencies have been installed from the lockfile.
- The source directory contains `mkdocs.yml` and `docs/`.
- Working directory is the repository root or the directory containing the MkDocs config.

If using the Docker generator, omit `--no-docker` and prepare a Docker runtime with an approved builder image. Using Docker helps isolate build dependencies; running without Docker lets the pipeline manage the Python environment directly. Pick one approach consistently and pin versions.

Do not run `generate` from an arbitrary directory and publish stale output. CI should create a clean output directory per run, tie outputs to the commit SHA, and publish only when all validations pass.

## 8. Publishing the Site to Shared Object Storage

Production Backstage typically needs a storage location readable by all TechDocs backend replicas. Object storage such as Amazon S3, Google Cloud Storage, or Azure Blob Storage are common choices.

Example using S3:

~~~bash
npx @techdocs/cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_S3_BUCKET" --entity default/component/catalog-api --directory ./site
~~~

Parameters:

| Parameter | Meaning |
|---|---|
| publisher-type | Publisher matching the storage type |
| storage-name | Shared bucket name |
| entity | Entity reference in `namespace/kind/name` format |
| directory | Generated site directory |

The publish command must run after generation and validation. Credentials are provided via CI identity; never write access keys into commands, config files, or repositories.

For GCS or Azure Blob Storage, select the corresponding publisher supported by your TechDocs version and configure the appropriate bucket/container and identity. Do not mix publisher configurations for multiple cloud providers in one production example.

## 9. Configuring the Backstage TechDocs Backend to Read from Storage

When using the external builder, the backend does not generate sites upon user request. It reads pre-published sites from the shared publisher.

Example `app-config.yaml` for S3:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET}
      region: ${AWS_REGION}
  cache:
    ttl: 3600
    maxAge: 3600
~~~

Key points:

- `builder: external` specifies sites are built outside the Backstage backend.
- `publisher.type` must match the storage type the backend needs to read.
- `bucketName` and `region` must point to the store where CI publishes.
- Environment variables must be configured in the backend runtime; do not commit credentials.
- Cache `ttl`/`maxAge` are examples illustrating caching. Choose values based on freshness needs and your actual Backstage version configuration.

The backend must have the TechDocs backend plugin installed and registered according to your Backstage version's backend structure. The frontend needs the TechDocs plugin/route and entity page integration. Keep Backstage packages on the same release line to avoid plugin version mismatch errors.

## 10. Sample CI Flow with GitHub Actions

The workflow below separates build/validation from publishing. Pull requests only build the site for verification and have no permissions to assume cloud identities; the publish job runs only after merging into the protected `main` branch. The site is passed between the two jobs via CI artifacts.

~~~yaml
name: Build and publish TechDocs

on:
  pull_request:
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'package.json'
      - 'package-lock.json'
      - 'requirements-docs.txt'
      - '.github/workflows/techdocs.yml'
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - 'package.json'
      - 'package-lock.json'
      - 'requirements-docs.txt'
      - '.github/workflows/techdocs.yml'

permissions:
  contents: read

concurrency:
  group: techdocs-default-component-catalog-api
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: npm

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install locked Node dependencies
        run: npm ci

      - name: Install locked documentation dependencies
        run: python -m pip install --requirement requirements-docs.txt

      - name: Generate TechDocs site
        run: npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site

      - name: Validate generated site
        run: |
          test -s site/index.html
          test -d site

      - name: Upload generated site
        uses: actions/upload-artifact@v4
        with:
          name: techdocs-site
          path: site/
          if-no-files-found: error

  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
          cache: npm

      - name: Install locked Node dependencies
        run: npm ci

      - name: Download generated site
        uses: actions/download-artifact@v4
        with:
          name: techdocs-site
          path: ./site

      - name: Configure cloud identity using OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Publish TechDocs
        env:
          TECHDOCS_S3_BUCKET: ${{ vars.TECHDOCS_S3_BUCKET }}
        run: npx @techdocs/cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_S3_BUCKET" --entity default/component/catalog-api --directory ./site
~~~

Action tags are illustrative. For production pipelines, pin actions by organization-approved commit SHAs, update periodically, and manage them via dependency review.

The concurrency group prevents two workflows from publishing the same entity simultaneously. If multiple repositories publish the same entity, establish a single owning source or shared coordination mechanism; concurrency only applies within the CI system enforcing it.

Adjust the workflow for the repository's Node/Python versions and CLI packaging. In particular, the CLI package must be pinned in the lockfile so `npx` does not download an arbitrary version on every run.

## 11. Separating CI and Backstage Backend Permissions

Do not share a single credential with bucket-wide read/write permissions for both the pipeline and Backstage.

Separate at least two identities:

| Identity | Required Permissions |
|---|---|
| CI publisher role | Write sites to allowed entity prefixes; only bucket permissions required by the publisher |
| Backstage backend role | Read objects and list prefixes required to serve TechDocs |
| Developer | Modify docs via Git review; no default permission to write directly to the bucket |
| Storage administrator | Manage bucket policy, lifecycle, encryption, and audit |

With GitHub Actions, prefer OIDC federation so CI receives temporary credentials from the cloud provider. Trust policies should restrict which repositories, branches, or environments can assume the role. Never grant publish roles to pull requests from forks or untrusted workflows.

For backends running on Kubernetes, prefer workload identity/IRSA or the cloud's equivalent identity mechanism instead of storing long-lived access keys in Secrets. If the platform requires secrets, manage them via a secret manager with rotation and least privilege.

## 12. Securing the Bucket and Documentation Data

TechDocs can contain architecture diagrams, internal endpoints, operational procedures, or non-public information. The bucket should never be made public just so the portal can display documentation.

Storage checklist:

- Block public access.
- Require TLS only.
- Encryption at rest; use a KMS key if policy requires.
- Enable bucket versioning or appropriate backups.
- Lifecycle rules for old versions and temporary data.
- Audit object read/write/delete operations.
- Separate buckets or prefixes across development, staging, and production.
- CI writes only within its assigned entity scope.
- Backend reads only the data it needs to serve.
- Never place secrets, private keys, tokens, or personal data in docs.

If using a CDN or static hosting, design access controls matching Backstage's authentication model. Do not create a public path bypassing the portal if documentation is classified as internal.

## 13. How TechDocs Locates and Displays Documentation

When a user opens an entity in the Software Catalog:

1. Frontend reads entity metadata, including the TechDocs annotation.
2. The TechDocs plugin calls the TechDocs backend for the entity reference.
3. The backend locates the corresponding site in the publisher.
4. The backend reads published content and returns it to the frontend.
5. Frontend renders navigation, converted Markdown pages, and assets.

The entity must exist in the Catalog with the right annotation. CI publish must use the matching entity reference. The backend must be able to access the bucket. If any of these links fail, users may see an empty TechDocs page or load errors even though the pipeline succeeded.

Object storage paths are an implementation detail of the publisher. Never hardcode object paths in the frontend; let the TechDocs backend manage reading sites by entity.

## 14. Caching and Documentation Freshness

After publishing a new version, users may not see it immediately due to caching in the backend, CDN, or browser.

Distinguish between:

- **Source revision:** the commit containing the documentation content.
- **Build revision:** the site generation run.
- **Publish time:** when objects are written to storage.
- **Backend cache:** cached data held by the backend.
- **Browser/CDN cache:** assets or responses cached upstream.

Recommendations:

- Print the commit SHA or build timestamp in pipeline logs.
- Track time from merge until the portal displays the new version.
- Set cache TTL according to freshness requirements and backend load.
- When troubleshooting stale docs, identify the cache layer before re-publishing.
- Avoid clearing the entire shared cache if only one entity has an issue.
- Have a way to inspect published objects directly without opening public access.

Cache TTL is not an exact SLA on update latency across all Backstage versions; test on your portal's actual configuration.

## 15. Preventing Concurrent Publishes and Inconsistent Site State

Multiple pipelines publishing the same entity can overwrite the site in completion order rather than commit order. For example, an older commit's build takes longer and publishes after a newer commit, reverting the portal to older documentation.

Safeguards:

- Assign one owning pipeline per entity.
- Serialize publishes using concurrency groups or shared locks.
- Before publishing, verify the commit/release is still an authorized revision to release.
- Prevent pipelines on feature branches from publishing to the production bucket.
- Log commit SHA, entity reference, and build ID.
- Enable bucket versioning/backups to assist object recovery on bad publishes.
- Verify the entire site finished generating before starting publish.

Object storage publishers may write many individual files; do not assume the entire site is replaced as an atomic transaction. If zero mixed-state visibility during updates is required, test the publisher/cache behavior of your installed version and design an appropriate promotion mechanism.

## 16. Rolling Back Documentation on a Bad Publish

TechDocs rollback differs from application deployment rollback. Documentation content is typically restored by rebuilding and republishing a known-good revision.

Procedure:

1. Identify the entity reference and commit currently displayed by the portal.
2. Find the last commit with valid documentation.
3. Revert the faulty commit or check out an approved revision in a recovery workflow.
4. Re-run generation and validation.
5. Republish the right entity to the bucket.
6. Verify the backend reads the new site.
7. Check caches and the entity page.
8. Record the build ID, commit, and recovery timestamp.

If bucket versioning is enabled, object versions can assist investigation or recovery; however, do not manually restore individual objects without understanding the site structure. The standard safe approach is to build and republish a complete site from a known-good source revision.

## 17. Observing Pipelines and TechDocs Operations

Monitor:

| Category | Metrics or Evidence |
|---|---|
| CI | Build duration, success/failure, queue time, commit SHA |
| Generate | MkDocs warnings/errors, broken links, output size |
| Publish | Upload duration, object count, permission errors |
| Catalog | Entity has valid annotation, updated source location |
| Backend | Request latency, storage read errors, cache hit/miss |
| Frontend | Entity page loads, missing pages/assets, console errors |
| Freshness | Time from merge until the portal displays the new version |
| Security | IAM denials, bucket access audits, secret scan findings |

Alert when an entity has no successful publish within the expected window, when storage returns `AccessDenied`, or when portal doc-read errors spike.

Do not monitor green pipelines alone. A pipeline can succeed while publishing to the wrong bucket or wrong entity. Cross-check source commit, entity reference, bucket, and portal page.

## 18. Troubleshooting Common Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Generate cannot find `mkdocs.yml` | Wrong `source-dir` or misplaced file | Check working directory and repo layout |
| `techdocs-core` plugin missing | Python dependency not installed or wrong environment | Check pip environment and lockfile |
| MkDocs reports nav file missing | Wrong path or filename case mismatch | Compare `nav` with `docs/` |
| Generate succeeds but site misses pages | File omitted from `nav` or wrong `docs_dir` | Check `mkdocs.yml` and output |
| Publish `AccessDenied` | CI role lacks permissions or wrong trust policy | Check OIDC subject, role, and bucket policy |
| Published to wrong entity | Entity reference does not match Catalog | Compare `namespace/kind/name` |
| Backstage does not display docs | Wrong annotation, backend plugin, or publisher config | Check entity metadata and backend logs |
| Only some assets return 404 | Incomplete publish, wrong path, or stale cache | Check object keys and network requests |
| Portal shows stale content | Cache or older workflow published afterward | Compare commit/build IDs and cache layers |
| Works locally, fails in CI | Different Node/Python versions or dependencies | Compare lockfiles and CI environment |
| Two publishes overwrite each other | Concurrent workflows targeting the same entity | Serialize publishes and verify revision |

When debugging, retain build/publish logs but scrub credentials, tokens, and sensitive request contents.

## 19. End-to-End Hands-on Exercise

Perform this in a lab repository and test bucket. Never use production buckets or grant public access.

### Part A – Prepare Source

1. Create a component repository with `catalog-info.yaml`, `mkdocs.yml`, and `docs/`.
2. Add the `backstage.io/techdocs-ref: dir:.` annotation.
3. Declare navigation and the `techdocs-core` plugin.
4. Add at least three pages: overview, architecture, and runbook.
5. Pin CLI and build dependencies in lockfiles.

Expected result: the repository has complete sources to generate the site with a consistent entity reference.

### Part B – Local Build

1. Install locked Node/Python dependencies.
2. Run TechDocs CLI `generate`.
3. Inspect `site/index.html`.
4. Check navigation, images, and internal links.
5. Fix warnings/errors before publishing.

Expected result: the `site` directory contains HTML and assets generated from the current source.

### Part C – Publish to Shared Storage

1. Create a dedicated lab bucket with public access disabled.
2. Create a CI identity with scoped write permissions.
3. Grant read permissions to the Backstage backend.
4. Run TechDocs CLI `publish` with the verified entity reference.
5. Verify objects appear under the corresponding prefix.

Expected result: the built site resides in shared storage without sharing files from a developer's machine.

### Part D – Configure and Verify Backstage

1. Configure TechDocs `builder: external`.
2. Configure the publisher pointing to the same bucket and region.
3. Register the TechDocs backend/frontend plugins matching your Backstage version.
4. Register the entity in the Software Catalog.
5. Open the entity page and select TechDocs.
6. Verify content, navigation, and assets load successfully.

Expected result: portal users can read the published documentation.

### Part E – Automate with CI

1. Create a workflow triggered when `docs`, `mkdocs.yml`, or `catalog-info.yaml` changes on the main branch.
2. Run validation on pull requests without granting publish permissions.
3. Use OIDC to issue temporary credentials for the publish job.
4. Generate and validate the site.
5. Publish the right entity.
6. Serialize workflows that may write to the same entity.
7. Record the commit SHA and build result.

Expected result: merging a documentation change produces a new TechDocs version in shared storage.

### Part F – Error Testing and Rollback

1. Open a pull request with navigation pointing to a non-existent file; verify validation fails and does not publish.
2. Produce a valid docs version and publish it.
3. Publish an erroneous change in the lab environment.
4. Revert to the good commit and rerun the pipeline.
5. Verify the portal shows the correct content after caches update.
6. Check logs and bucket audits to confirm no credentials are present.

Expected result: errors are blocked prior to publishing or can be recovered by building/publishing from a known-good revision.

## 20. Pre-Production Readiness Checklist

| Item | Passing Criteria |
|---|---|
| Repository | Contains `docs/`, `mkdocs.yml`, and `catalog-info.yaml` |
| Entity | TechDocs annotation points to the right source location |
| Build | CLI/MkDocs/plugins have pinned versions |
| Validation | Navigation, links, assets, and secret scans pass |
| CI | Only trusted branches/environments can publish |
| Identity | CI uses OIDC/temporary credentials |
| Storage | Bucket is private with encryption and auditing enabled |
| Publisher | Entity path and bucket match backend configuration |
| Backend | External builder and storage publisher are configured |
| Catalog | Entity exists and owner metadata is valid |
| Frontend | TechDocs page opens and assets load successfully |
| Concurrency | No concurrent publishes for the same entity |
| Recovery | Known-good source revision and republish workflow exist |
| Observability | Builds, publishes, read errors, and freshness are monitored |

## 21. Completion Criteria

The hands-on exercise meets requirements when learners demonstrate:

- Explaining how the external builder differs from the local builder.
- Organizing documentation as docs-as-code in the repository.
- Configuring MkDocs and TechDocs Core.
- Declaring the entity and TechDocs annotation accurately.
- Generating the site with TechDocs CLI in CI.
- Validating outputs before publishing.
- Publishing the site to shared object storage under the exact entity reference.
- Configuring the TechDocs backend to read from the same publisher.
- Separating CI write permissions from backend read permissions.
- Securing the bucket with private access, encryption, and auditing.
- Preventing untrusted pull requests from using publish permissions.
- Preventing concurrent publishes and identifying the currently served revision.
- Verifying the TechDocs page in the Software Catalog.
- Diagnosing generate, publish, backend, catalog, and cache errors.
- Rolling back documentation by rebuilding/republishing a good revision.
- Retaining logs and evidence of commit, entity, build, publish, and freshness.

TechDocs in the external builder model creates a clean docs-as-code flow: Git holds the source, CI handles generation and publishing, object storage provides a shared repository, and the TechDocs backend serves content in Backstage. When entity references, publishers, access permissions, and build workflows are configured consistently, teams can update documentation via self-service without sharing artifacts manually or having portal replicas rebuild documentation on demand.
