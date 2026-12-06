# Configuring External Builder and Shared Storage

## Learning Objectives

After completing this lesson in the **TechDocs Operations** chapter, you will be able to:

1. Distinguish between TechDocs Basic and Recommended deployments.
2. Configure `techdocs.builder: external` so Backstage reads sites built externally.
3. Organize a CI/CD pipeline using `@techdocs/cli` to generate and publish documentation.
4. Select shared storage such as AWS S3, Google Cloud Storage, or Azure Blob Storage.
5. Separate pipeline write credentials from `techdocs-backend` read credentials.
6. Align entity references, buckets/containers, root paths, and access permissions between CI/CD and Backstage.
7. Operate caching, updates, stale documentation cleanup, and troubleshoot common errors.

In the **DEVOPS_BACKSTAGE** module, TechDocs brings technical documentation close to the Software Catalog so developers can read operational guides, architectures, and runbooks for each service. When the portal is deployed across multiple backend instances or Kubernetes pods, storing sites on each instance's local disk makes scaling and data persistence difficult. This lesson guides shifting the build process to CI/CD and using object storage as shared storage for all of Backstage.

## 1. Why Are External Builder and Shared Storage Needed?

TechDocs generates a static website from Markdown documentation in a repository. A built site typically consists of HTML, CSS, images, static assets, and metadata required by the TechDocs Reader for rendering. There are two ways to organize the build process.

| Characteristic | Basic setup | Recommended setup |
| --- | --- | --- |
| Where build runs | `techdocs-backend` when a user opens a page or requests docs | Repository CI/CD pipeline |
| Builder | `techdocs.builder: local` | `techdocs.builder: external` |
| Default storage | Backend filesystem | Shared object storage |
| Backend role | Prepare source, generate, publish, and read docs | Read published site and serve Reader |
| Storage write permission | Backend needs publish permissions | CI/CD pipeline needs publish permissions |
| Multi-pod scalability | Must share/mount filesystem and handle persistence | Instances read from the same storage |
| Update timing | When backend executes an on-demand build | When pipeline runs after repository changes |

In the Basic setup, when TechDocs Reader requests a documentation page, `techdocs-backend` can fetch the source, run the generator, publish the site, and return the content. This is convenient to start experimenting, but building documentation increases backend load and couples page load times to build times.

In the Recommended setup, the repository's CI/CD is responsible for generating the site. The pipeline then writes the static files to a bucket or container. Backstage only reads those already-published files. This model is better suited when there are many repositories, multiple pods, and a need to update documentation independently of the backend lifecycle.

```mermaid
flowchart LR
  subgraph Repo["Service repository"]
    MD["docs/*.md"]
    MK["mkdocs.yml"]
    CI["CI/CD pipeline"]
    MD --> CI
    MK --> CI
    CI --> GEN["techdocs-cli generate"]
    GEN --> SITE["Static site"]
  end
  SITE -->|"publish / write"| STORE[("Shared object storage<br/>S3 / GCS / Azure")]
  subgraph Portal["Backstage deployment"]
    READER["TechDocs Reader"]
    BACKEND["techdocs-backend<br/>builder: external"]
    CACHE["Optional cache"]
    READER --> BACKEND
    BACKEND <--> CACHE
    BACKEND -->|"read / fetch"| STORE
    BACKEND --> READER
  end
  DEV["Developer"] --> READER
```

Two permission flows must be clearly separated:

- CI/CD has permissions to write and update documentation in the assigned storage area.
- `techdocs-backend` has read permissions to serve documentation to users.

There is no need to grant publish permissions to every Backstage pod once pipelines handle publishing. Separating permissions in this way reduces blast radius if a backend instance is compromised and clarifies which component is responsible for updating content.

## 2. Components in the External Build Flow

| Component | Responsibility |
| --- | --- |
| Source repository | Stores `catalog-info.yaml`, `mkdocs.yml`, `docs/` directory, images, and documentation assets |
| TechDocs Preparer | Fetches source from SCM; may use URL Reader or Git clone depending on build approach |
| Documentation engine | Generates static site; defaults to MkDocs, other supported engines can be configured |
| `@techdocs/cli` | Tool to run locally, generate sites, and publish from CI/CD |
| Object storage | Stores generated sites so multiple pipelines/backend instances can access them |
| `techdocs-backend` | Reads sites from storage and returns files to TechDocs Reader |
| TechDocs Reader | Renders documentation in the Backstage UI |

With the external builder, generation occurs in CI/CD. `techdocs-backend` does not automatically download Markdown and rebuild every time a user opens documentation. The pipeline must ensure the site has been published successfully before users expect the new version to appear in the portal.

### Entity Reference as the Site Identifier Key

Each site is associated with an entity in the Catalog. The publish command uses the entity triplet in the order:

`<namespace>/<kind>/<name>`

Example: `default/Component/invoice-api`.

These values must match the entity in `catalog-info.yaml`. If namespace is not declared, use `default`. In particular, the value passed to `techdocs-cli publish --entity` is case-sensitive. Do not use the repository name instead of the entity name if the two values differ.

Object paths in storage are organized by the entity triplet:

```text
<bucket-or-container>/
└── default/
    └── Component/
        └── invoice-api/
            ├── index.html
            ├── search/
            ├── assets/
            └── techdocs_metadata.json
```

This is a conceptual representation of the site prefix; actual files depend on the engine, plugins, and documentation content. When publishing, the CLI uses the entity reference to select the right storage location. The backend also uses that entity reference to read the corresponding site.

## 3. Preparing the Entity and Source Documentation Structure

Before switching to the external builder, verify the repository has a valid documentation structure. The recommended structure places `catalog-info.yaml` and `mkdocs.yml` at the same level, then stores content inside `docs/`.

```text
invoice-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── operations/
│   │   └── runbook.md
│   └── assets/
│       └── architecture.png
└── .github/
    └── workflows/
        └── techdocs.yml
```

Example `catalog-info.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: invoice-api
  description: Invoice management API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/team-billing
```

The `backstage.io/techdocs-ref: dir:.` annotation indicates that the documentation source resides in the same location as the descriptor. This is the recommended choice in most repositories following the docs-like-code philosophy.

If `mkdocs.yml` and `docs/` are located in a subdirectory, use the corresponding annotation, such as `backstage.io/techdocs-ref: dir:./documentation/`.

If documentation resides in a different repository or location from `catalog-info.yaml`, you can use `url:` pointing to a location supported by SCM integration. Verify the URL against the exact provider and branch/path. Do not declare `dir:.` if `mkdocs.yml` does not actually exist in the referenced directory.

Minimal `mkdocs.yml` example:

```yaml
site_name: Invoice API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

Ensure `docs/index.md` exists. TechDocs requires complete MkDocs configuration and source assets to build. If using additional plugins or extensions, verify they are compatible with TechDocs and installed in the CI environment.

## 4. Configuring Backstage to Use the External Builder

In Backstage's `app-config.yaml`, set `techdocs.builder` to `external` and declare the publisher matching where CI/CD publishes sites.

AWS S3 example:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: 'company-techdocs'
      region: ${TECHDOCS_AWS_REGION}
      bucketRootPath: '/documentation'
```

In this configuration:

- `builder: external` instructs the backend to read sites generated externally.
- `publisher.type` selects the implementation used to read files from storage.
- `bucketName` is the shared bucket for TechDocs sites.
- `region` specifies the bucket's AWS region.
- `bucketRootPath` is an optional root prefix to group sites under a logical directory.

If `bucketRootPath` is used, the publish pipeline must also use the same root path. If one side publishes to `/documentation` while the backend reads from the bucket root, TechDocs will report documentation not found even though objects exist.

When the builder is external, Backstage's generator configuration does not dictate how CI builds the site. The pipeline chooses its own runtime environment for the engine: it can use the TechDocs container or install the engine and plugins directly on the runner. The `techdocs.generator.runIn` option only matters when the backend performs local builds.

### Configuration for Google Cloud Storage

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'googleGcs'
    googleGcs:
      bucketName: 'company-techdocs'
      projectId: 'platform-project'
      bucketRootPath: '/documentation'
```

The Google Cloud client can use Application Default Credentials from the Backstage runtime environment, such as Workload Identity or `GOOGLE_APPLICATION_CREDENTIALS`. If credentials are in a file, mount the file into the backend and reference it using `$file` configuration; avoid committing service account keys into the repository.

### Configuration for Azure Blob Storage

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'azureBlobStorage'
    azureBlobStorage:
      containerName: 'company-techdocs'
      credentials:
        accountName: ${TECHDOCS_AZURE_STORAGE_ACCOUNT}
```

Azure can use workload identity/service principal depending on environment configuration. If using a connection string or account key for testing, inject the value from secrets and do not store it directly in Git. With the external publisher, the backend only needs read permissions on the blob/container to serve documentation.

### Comparing Publishers

| Publisher | `publisher.type` | Storage name | Common authentication |
| --- | --- | --- | --- |
| Local filesystem | `local` | Publish directory | Filesystem permissions |
| Google Cloud Storage | `googleGcs` | Bucket name | Application Default Credentials / service account |
| AWS S3 | `awsS3` | Bucket name | IAM role, workload identity, or AWS credential provider |
| Azure Blob Storage | `azureBlobStorage` | Container name | Managed identity, service principal, or suitable credentials |

Local filesystem is useful for single-instance development. In multi-pod environments, the local publisher is only suitable if a shared persistent filesystem is consistently mounted and operated across all instances. Object storage is usually simpler to scale, back up, manage lifecycle, and scope permissions.

## 5. Separating Storage Read and Write Permissions

Shared storage is a critical security boundary. Do not grant the same full-access credentials to both the Backstage backend and every pipeline.

| Component | Required permissions | Purpose |
| --- | --- | --- |
| CI/CD publisher | List, create/upload, and delete old objects within assigned prefix | Publish new documentation versions and clean up obsolete files |
| `techdocs-backend` | List/read objects | Locate and serve files to TechDocs Reader |
| Developer reading docs | Backstage access per portal policy | Read documentation through the backend |
| Storage administrator | Manage bucket/container and IAM | Configuration, backup, retention, and storage incidents |

### AWS S3

With AWS S3, minimum permissions are typically separated as follows:

| Operation | Typical IAM action |
| --- | --- |
| Backend reads bucket metadata/list | `s3:ListBucket` |
| Backend reads site | `s3:GetObject` |
| CI uploads site | `s3:PutObject` |
| CI cleans up old objects on republish | `s3:DeleteObject`, `s3:DeleteObjectVersion` |

Resource scope should be restricted to the TechDocs bucket and prefix. The CI publisher needs write/delete permissions to update sites; the backend reader only needs read access. If the bucket has versioning or retention policies enabled, verify how object/version deletion interacts with those policies.

Illustrative IAM configuration example; adjust ARN and prefix for your actual bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListTechDocsBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": ["arn:aws:s3:::company-techdocs"]
    },
    {
      "Sid": "ReadTechDocsObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::company-techdocs/documentation/*"]
    }
  ]
}
```

This is a read policy for the backend. Create a separate policy for the CI publisher adding `PutObject` and the required object deletion permissions. Do not attach the writer policy to the portal's service account.

### Google Cloud Storage

Create a dedicated bucket for TechDocs. Use a service account or workload identity for the publish pipeline; use a read-only identity for the Backstage backend. Built-in roles or custom roles can be used, ensuring read object permissions and write/delete object permissions match each side accurately.

### Azure Blob Storage

With Azure Blob Storage, the external reader backend can use the `Storage Blob Data Reader` role. The CI publisher needs permissions to write and delete blobs, typically via `Storage Blob Data Owner` or an equivalent custom role. Prefer Managed Identity or Workload Identity Federation when supported by the platform.

### Credential Principles

- Never share the same access key between CI and Backstage backend.
- Prefer IAM roles, workload identity, or federation over long-lived access keys.
- Store credentials in the cloud or CI provider's secret manager.
- Scope permissions to the environment's bucket/container and prefix.
- Rotate credentials and revoke permissions when a pipeline or service account is no longer in use.
- Do not log credentials, request headers, or configuration files with resolved secrets.

## 6. Configuring CI/CD to Generate and Publish Sites

Each repository containing documentation should have a workflow triggered when relevant files change. The pipeline consists of four steps:

1. Check out the repository.
2. Install `@techdocs/cli`, the documentation engine, and required plugins.
3. Generate the static site.
4. Publish the site to storage using the exact entity reference.

Basic commands:

```bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish --publisher-type awsS3 --storage-name company-techdocs --entity default/Component/invoice-api --directory ./site --awsBucketRootPath /documentation --skip-if-unchanged
```

The `--no-docker` flag requires the CI runner to already have the engine and required dependencies installed. Without this flag, TechDocs CLI uses the appropriate container to build documentation. Choose one approach consistently and pin CLI, MkDocs, and plugin versions for reproducible builds.

### GitHub Actions Example with AWS

The workflow below illustrates publishing after changes to documentation or TechDocs configuration. GitHub OIDC can be used to assume a role instead of static access keys if the AWS account and trust policy are configured.

```yaml
name: Publish TechDocs
on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'
      - '.github/workflows/techdocs.yml'
permissions:
  contents: read
  id-token: write
jobs:
  publish:
    runs-on: ubuntu-latest
    env:
      TECHDOCS_BUCKET: company-techdocs
      TECHDOCS_ENTITY: default/Component/invoice-api
      AWS_REGION: ap-southeast-1
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/techdocs-publisher
          aws-region: ${{ env.AWS_REGION }}
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          python -m pip install 'mkdocs-techdocs-core==1.*'
      - name: Generate documentation
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site
      - name: Publish documentation
        run: techdocs-cli publish --publisher-type awsS3 --storage-name "$TECHDOCS_BUCKET" --entity "$TECHDOCS_ENTITY" --directory ./site --awsBucketRootPath /documentation --skip-if-unchanged
```

Bucket, entity, region, and role ARN names in this example are illustrative values. Replace them with real environment details. The role's trust policy should restrict which repositories, organizations, branches, or GitHub Environments are allowed to publish.

If using access keys instead of OIDC, place keys in GitHub Actions Secrets and expose them as environment variables only in the publish job. Do not hardcode keys in YAML or print them in step outputs.

### Why Use `--skip-if-unchanged`?

The `techdocs-cli generate` command computes a content hash/etag in `techdocs_metadata.json`. When publishing with `--skip-if-unchanged`, the CLI compares the etag against the stored version and skips uploading if content is unchanged. This reduces pipeline duration and bandwidth.

This flag does not replace proper triggers. If the workflow fails to run when `mkdocs.yml`, images, or Markdown files change, the site will not be updated. Include every file affecting the build in the workflow's path filters.

### Choosing Appropriate Triggers

| Change | Should pipeline run? |
| --- | --- |
| Files in `docs/**` | Yes |
| `mkdocs.yml` | Yes |
| Images, diagrams, downloadable files referenced by docs | Yes |
| Documentation build dependencies or plugins | Yes |
| `catalog-info.yaml` changing entity name/namespace or TechDocs reference | Yes |
| Code changes unrelated to docs | Policy-dependent; can be skipped to save CI |

If the entity reference changes, plan the migration of the site to the new prefix and handling of the old site. Changing `--entity` in the workflow without checking storage paths can prevent the new documentation page from finding the published site.

## 7. Aligning Entity, Publisher, and Storage Path

A site renders only when both the pipeline and Backstage point to the exact same location. Verify four values:

| Value | Where declared | Example |
| --- | --- | --- |
| Entity triplet | `catalog-info.yaml` and `--entity` | `default/Component/invoice-api` |
| Publisher type | Backend `techdocs.publisher.type` and CLI `--publisher-type` | `awsS3` |
| Storage name | Backend bucket/container config and CLI `--storage-name` | `company-techdocs` |
| Root path/prefix | Backend `bucketRootPath` and CLI root path option | `/documentation` |

Values must match on both sides. Check capitalization of `kind` and `namespace/name` as well. If the pipeline publishes to a different prefix, Backstage may return 404 even though objects exist in the bucket.

### Manual Verification Procedure

1. Open `catalog-info.yaml`, note `metadata.name`, `metadata.namespace`, and `kind`.
2. Format those values into the string `namespace/kind/name`.
3. Check the Backstage backend's publisher type.
4. Check bucket/container and root path in backend config.
5. Inspect the CI publish command to confirm identical parameters.
6. Verify the storage object prefix matches the entity.
7. Confirm `index.html` and `techdocs_metadata.json` objects have been published.
8. Open the TechDocs page in Backstage and verify the backend reads the right site.

## 8. Operating Multiple Backstage Instances

When running multiple pods, all instances serving TechDocs must share the same publisher configuration and data store. Do not let each pod use an independent local directory.

### Multi-Pod Model

```mermaid
flowchart TB
  CI1["CI: invoice-api"] --> STORE[("Shared TechDocs bucket")]
  CI2["CI: payment-api"] --> STORE
  CI3["CI: customer-api"] --> STORE
  STORE --> B1["Backstage pod 1<br/>reader"]
  STORE --> B2["Backstage pod 2<br/>reader"]
  STORE --> B3["Backstage pod 3<br/>reader"]
  LB["Load balancer"] --> B1
  LB --> B2
  LB --> B3
  USERS["Developers"] --> LB
```

Shared storage provides the following benefits:

- Pods can restart or be replaced without losing documentation sites.
- Every backend instance reads the exact same published version.
- Scaling pod count up or down requires no local directory synchronization.
- Lifecycle, backup, retention, and site deletion can be managed centrally.
- Each repository's pipeline publishes independently without needing access to Backstage's filesystem.

If you still choose the local publisher in production, you must have a shared persistent volume mounted consistently across every instance, proper read/write permissions, and a backup strategy. Mounting a local volume to a single pod does not create shared storage across the entire deployment.

## 9. Caching and Storage Read Performance

In the Recommended setup, `techdocs-backend` fetches files from object storage when users open pages. Network distance, provider latency, image sizes, and request volume can increase load times.

Backstage supports configuring a cache store for the backend. If storage is in a different region or receives frequent repeated requests, caching can reduce object storage reads and improve response times.

When designing caching:

1. Choose a TTL suited to documentation publish frequency.
2. Ensure backend instances use a compatible shared cache store when running distributed.
3. Monitor hit/miss rates, latency, and storage read errors.
4. Verify when the cache expires following a new publish.
5. Avoid excessively long TTLs if teams expect updated documentation immediately after merge.

`--skip-if-unchanged` reduces storage writes when content has not changed; backend caching reduces reads. These are two optimizations at different stages of the data flow.

Do not resolve stale content by deleting the entire bucket. First inspect the object prefix, etag, cache TTL, and entity triplet. Deleting all storage can wipe out documentation for other services.

## 10. Content Security and Access Permissions

Internal documentation may contain architectures, runbooks, dashboard URLs, and operational procedures. Therefore, buckets/containers should not be made public just so TechDocs Reader can load files.

The recommended architecture is:

- Keep buckets/containers private.
- Grant read permissions only to `techdocs-backend`.
- Grant publish permissions only to authenticated CI/CD identities.
- Have users access docs through Backstage and the portal's authentication/authorization mechanisms.
- Scope CI permissions by repository, branch, environment, and storage prefix.

If you allow TechDocs Reader to read directly from storage, you must handle per-group access control, URL issuance, and public exposure risks yourself. Do not enable public access just to bypass backend credential errors.

### Controlling Plugins During the Build

Documentation build pipelines may install MkDocs plugins or Python extensions. Plugins execute within the build environment and can make network requests or run arbitrary code. Therefore:

- Allow only reviewed and version-pinned plugins.
- Do not run builds with broad production credentials.
- Use isolated runners and restrict network egress where appropriate.
- Do not allow pull requests from forks to receive publish secrets.
- Separate test/dry-run build jobs from production publish jobs.
- Publish only from protected branches or environments.

The external builder offloads build compute from the Backstage backend; it does not automatically make the pipeline secure. CI runners and installed plugins still must be managed as part of your supply chain.

## 11. Migrating from Basic to Recommended

Do not switch the builder to external until pipelines have already published sites and the backend can read storage. Switching too early causes Backstage to stop building docs on demand while object storage lacks the corresponding sites.

Migration procedure:

1. Inventory entities with TechDocs and identify each site's entity triplet.
2. Provision a dedicated bucket/container and pick a region close to the backend.
3. Configure separate IAM/roles for the CI publisher and Backstage reader.
4. Configure `techdocs.publisher` in Backstage; you may keep the local builder during preparation.
5. Add CI generate/publish workflows for each repository.
6. Run pipelines and verify objects appear under the correct prefixes.
7. Verify TechDocs pages read sites from storage.
8. Once critical repositories publish reliably, switch `techdocs.builder` to `external`.
9. Monitor 404 errors, read permissions, latency, and build/publish counts.
10. After confirming stability, remove no-longer-needed storage write permissions from the Backstage backend.

If there are many repositories, roll out by team or environment. Maintain rollback capability during the transition, but avoid having two build flows overwrite the same entity site without clear rules.

## 12. Troubleshooting

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| TechDocs reports site not found | Pipeline has not published or wrong entity triplet | Verify entity triplet, bucket prefix, and `index.html` object |
| Pipeline publish succeeds but Backstage returns 404 | Backend reading wrong bucket/container or root path | Compare publisher type, storage name, and `bucketRootPath` |
| Access denied during publish | CI missing upload/list/delete permissions | Check IAM role, token, and prefix policy |
| Backstage cannot read site | Backend missing `GetObject`/read blob permissions | Check read-only identity and bucket policy |
| Only some entities fail | Namespace, kind, or name mismatch | Cross-check Catalog entity against entity triplet |
| Old site still appears | Pipeline did not run, etag unchanged, or cache still valid | Check triggers, publish output, etag, and cache TTL |
| One pod succeeds, another fails | Inconsistent config or credentials across pods | Compare config, identity, and networking across instances |
| Build fails in CI | Missing `mkdocs.yml`, dependencies, or plugins | Run `techdocs-cli serve` or `generate` in the repository |
| Docs missing certain files | Files excluded from source archive or marked `export-ignore` | Check archive, Git attributes, and `techdocs-ref` |
| Broken image links or subpages | Wrong relative paths or site structure | Check `nav`, `assets`, and output inside site directory |
| Publish accidentally deletes content | Multiple pipelines share prefix or duplicate entity ref | Check storage prefixes and entity mappings |

### Testing Builds Locally

Clone the repository and run:

```bash
npx @techdocs/cli serve
```

This command previews the site in an environment close to TechDocs/Backstage. To test only the engine, use `techdocs-cli serve:raw`. When a build fails, read the MkDocs error before checking storage; storage is only involved in publish and read steps.

### Inspecting Archive Contents

In some cases, the URL Reader fetches source via archives provided by the SCM provider. If documentation files are marked `export-ignore` in `.gitattributes`, the archive may omit those files. TechDocs may build an incomplete site or fail to find `mkdocs.yml`. Inspect the source archive and the `backstage.io/techdocs-ref` annotation.

### Checking Metadata and Entity Path

The publish command expects the entity in `namespace/kind/name` format. If the entity does not declare a namespace, use `default`. Do not alter the casing of `kind` or `name` when publishing. Verify the exact triplet and root path before deleting or republishing a site.

## 13. Production Operations Checklist

- [ ] `techdocs.builder` is set to `external` after publish pipelines operate reliably.
- [ ] Backstage backend and CI/CD use the same publisher type.
- [ ] Bucket/container is shared storage, independent of any single pod's local filesystem.
- [ ] Entity triplet in CI matches the Catalog entity.
- [ ] Root path matches between CLI and backend config.
- [ ] Bucket/container is not public.
- [ ] CI publisher has write and old-object cleanup permissions in the assigned prefix.
- [ ] Backstage backend has read-only object permissions.
- [ ] Credentials are injected from secret manager or workload identity.
- [ ] Workflows run when docs, `mkdocs.yml`, or related metadata change.
- [ ] Engine, CLI, and plugin dependencies are version-pinned.
- [ ] Build validation runs before publishing.
- [ ] Caching/monitoring matches storage latency.
- [ ] Backup, retention, and per-entity site deletion procedures exist.
- [ ] Forks/untrusted pull requests cannot access publish credentials.
- [ ] Alerts exist for build failures, publish failures, read errors, and abnormal 404 spikes.

## 14. Lab Exercise

**Scenario:** A Backstage portal runs three pods on Kubernetes. Each pod currently stores TechDocs on its own filesystem. When a pod restarts, some sites become unreadable. The Platform team wants to migrate to the external builder and a single shared bucket.

**Requirements:**

1. Create a dedicated bucket/container for TechDocs.
2. Select the publisher type and configure `techdocs.builder: external`.
3. Create two separate identities: CI publisher with write permissions; Backstage backend with read permissions.
4. Update `catalog-info.yaml` with `backstage.io/techdocs-ref: dir:.`.
5. Create a CI workflow to check out code, install TechDocs CLI/engine, generate the site, and publish by entity triplet.
6. Inspect the object prefix in storage and confirm `index.html` and `techdocs_metadata.json` exist.
7. Open the TechDocs page through Backstage and confirm the site is read from shared storage.
8. Deploy the configuration across all three pods and verify every pod reads the same site.
9. Modify a Markdown file, re-run the pipeline, and verify updated content appears.
10. Test with an unauthorized user/identity lacking storage read access and confirm the bucket remains private.
11. Enable `--skip-if-unchanged`, run the pipeline with unchanged content, and verify upload is skipped.

**Completion criteria:** All three pods serve the same site; CI can publish; backend is read-only; entity path and root path match; bucket is not public; documentation changes reflect after pipeline runs; no credentials appear in repositories or logs.

## 15. Self-Check Questions

1. How does `builder: external` change the responsibilities of `techdocs-backend`?
2. Why is local filesystem unsuitable when each Backstage pod has its own volume?
3. What different permissions do the CI publisher and Backstage reader require?
4. In what order does `techdocs-cli publish --entity` take values?
5. Which CLI option must `bucketRootPath` stay synchronized with?
6. Which metadata does `--skip-if-unchanged` use to decide whether to skip upload?
7. Why should you not make a bucket public to serve TechDocs?
8. Which repository changes should trigger the publish pipeline?
9. When pipeline publish succeeds but Backstage returns 404, what should you check first?
10. Why should MkDocs plugins be reviewed and version-pinned in CI?

**Hints:** external builder reads already-published sites; object storage lets multiple pods share data; CI has write/delete while backend has read-only; entity is `namespace/kind/name`; root path must match between CLI and backend; etag/content hash enables skipping uploads; keep bucket private and let backend serve as the read layer; trigger on docs/config changes; check entity triplet, publisher, and prefix; build plugins can execute code inside the runner.

## References

- [Backstage – TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/) — Basic and Recommended deployments, rationale for shared storage, and reader/publisher permission separation.
- [Backstage – TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/) — builder, publisher, bucket, credentials, and root path.
- [Backstage – Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) — prepare, generate, and publish pipelines.
- [Backstage – Using Cloud Storage for TechDocs](https://backstage.io/docs/features/techdocs/using-cloud-storage/) — GCS, AWS S3, and Azure Blob Storage configuration.
- [Backstage – TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/) — generate, publish, entity path, and skip-if-unchanged commands.
- [Backstage – TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/) — Preparer, Generator, Publisher, and Build Strategy.
- [Backstage – TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/) — migrating from Basic to Recommended and configuring `techdocs-ref`.
- [Backstage – TechDocs Troubleshooting](https://backstage.io/docs/features/techdocs/troubleshooting/) — source, archive, MkDocs, and preview errors.

Examples in this lesson illustrate external builder configuration with MkDocs and common object storage providers. Option names, credential providers, CLI flags, and IAM permissions may vary by Backstage version or cloud provider; consult the documentation for your exact release and your environment's security policies before deploying.
