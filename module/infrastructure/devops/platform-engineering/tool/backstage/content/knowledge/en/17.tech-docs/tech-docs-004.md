# Understanding Preparing, Generating, and Publishing Steps

## 1. What steps make up the TechDocs workflow?

For a documentation page to appear in Backstage, three main steps are performed: **preparing the source (prepare), generating the documentation site (generate), and publishing the site (publish)**. Each step has its own inputs, outputs, and responsibilities.

In the **DEVOPS_BACKSTAGE** module, TechDocs connects repository documentation with Software Catalog and the entity page. Developers write Markdown along with MkDocs configuration in the source repository; the pipeline fetches the right source, builds the static site, and publishes it to storage; `techdocs-backend` reads the published site so TechDocs Reader can display it to users.

| Step | Inputs | Work | Outputs |
| --- | --- | --- | --- |
| **Prepare** | Catalog entity, `backstage.io/techdocs-ref`, repository or source directory | Locate source, check out/read files, and prepare workspace | Source tree with `mkdocs.yml` and documentation |
| **Generate** | Source tree, MkDocs config, allowed engine and plugins | Run MkDocs/Zensical to build static site | HTML, assets, search data, and metadata in output directory |
| **Publish** | Output directory, entity reference, storage credentials | Upload site to the corresponding publisher | Static site stored under the entity's namespace/kind/name |

```mermaid
flowchart LR
    A[Catalog entity + techdocs-ref] --> B[Prepare source]
    B --> C[Repository / docs workspace]
    C --> D[Generate: MkDocs / Zensical]
    D --> E[Static site output]
    E --> F[Publish]
    F --> G[(S3 / GCS / Azure Blob)]
    G --> H[techdocs-backend]
    H --> I[TechDocs Reader]
```

In the recommended CI/CD architecture, the repository pipeline handles prepare, generate, and publish. Backstage backend primarily reads the static site from storage. In local/basic configurations, the backend can handle prepare, generate, and publish itself when a user opens a documentation page.

## 2. Preparing the entity and documentation source

Before running the pipeline, you must know which entity the documentation belongs to and where the source resides. A Catalog entity usually declares the annotation:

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

`backstage.io/techdocs-ref` specifies the TechDocs source location. `dir:.` means the documentation source is in the directory containing the `catalog-info.yaml` descriptor. If documentation is in a subdirectory, it can point to `dir:./documentation`.

For sources stored in SCM, the annotation can point to a repository URL in the `url:<URL>` format supported by the TechDocs source reader. Ensure the host is in SCM integrations and credentials have permission to read private repositories.

The annotation does not replace `mkdocs.yml` or Markdown content. It only tells TechDocs where to fetch the source. If the source lacks an MkDocs configuration or required documentation files, the generate step will fail.

## 3. Distinguishing source directory, repository URL, and entity reference

Three values frequently appear in pipelines but carry different meanings:

| Value | Example | Meaning |
| --- | --- | --- |
| Source directory | `.` or `./docs-project` | Directory on the runner containing `mkdocs.yml` and docs source to generate |
| TechDocs source reference | `dir:.` or `url:https://github.com/acme/payments-api` | Annotation indicating where documentation source is located |
| Entity reference for publish | `default/Component/payments-api` | Catalog entity identifier determining where the site is stored in the publisher |

`--source-dir` is a filesystem path on the runner, not a Git URL. `--entity` is not a repository URL; it identifies which entity the site belongs to. The order in `--entity` is **namespace/kind/name**, e.g. `default/Component/payments-api`.

Entity values in the publish command are case-sensitive. If the entity does not declare a namespace in the Catalog descriptor, use `default`. Do not invert the order to `Component/default/payments-api`.

## 4. Preparing the repository structure

A minimal repository can be organized as follows:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       ├── deployment.md
│       └── troubleshooting.md
└── src/
    └── ...
```

`mkdocs.yml` sits in the source directory passed by the pipeline to `techdocs-cli generate`. `docs/` is the default content directory of MkDocs, unless `docs_dir` is changed in configuration. `catalog-info.yaml` holds the entity reference and `backstage.io/techdocs-ref` annotation.

Example MkDocs config:

```yaml
site_name: Payments API
site_description: Development and operations guide for Payments API

nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Development: development.md
  - Operations:
      - Deployment: operations/deployment.md
      - Troubleshooting: operations/troubleshooting.md

plugins:
  - techdocs-core
```

Before generating, verify all paths in `nav` exist under `docs_dir`. Unreferenced Markdown files may still be processed depending on MkDocs settings, but will not appear in the desired menu location.

## 5. The Prepare step in TechDocs backend

In the local backend flow, the TechDocs **Preparer** fetches source based on `backstage.io/techdocs-ref` and prepares files for the generator. There are two main preparer types:

| Preparer | How it works | Characteristics |
| --- | --- | --- |
| Common Git Preparer | Performs `git clone` on the repository | Works with cloneable Git repository URLs; depends on Git and network/credential access |
| URL Reader | Uses SCM provider APIs to download source files | Usually faster, avoids cloning full Git history, and is recommended when the provider is supported |

The preparer is responsible for fetching source; it does not render Markdown into HTML. If using URL Reader, configure SCM integrations and repository read credentials. If using the Git preparer, the backend needs access to the Git host and appropriate authentication for private repositories.

In the external CI/CD architecture, the checkout step is typically performed by the CI runner using `actions/checkout`, `git clone`, or an equivalent step. The pipeline then has the prepared source directory and calls TechDocs CLI directly; there is no need to invoke `techdocs-backend`'s preparer again.

## 6. The Prepare step in CI/CD

CI usually starts by checking out the exact repository and branch/commit to build. GitHub Actions example:

```yaml
steps:
  - name: Checkout documentation source
    uses: actions/checkout@v4
    with:
      fetch-depth: 1

  - name: Verify source files
    run: |
      test -f catalog-info.yaml
      test -f mkdocs.yml
      test -f docs/index.md
```

`fetch-depth: 1` is sufficient for many pipelines that only need to build content at the current commit. If the workflow needs Git history, tags, or version metadata, adjust checkout depth as needed.

If documentation resides in a separate repository, check out that repository into a specific directory and pass that directory to `--source-dir`. Ensure the descriptor and entity reference come from the right source. For a monorepo with multiple components, each site needs its own source directory and entity reference; do not publish the same output to multiple entities if the content does not belong to the same entity.

## 7. Validating source before generating

Several errors can be caught before running the generator:

- `catalog-info.yaml` exists and declares the right `kind`, `metadata.name`, and `metadata.namespace`.
- `backstage.io/techdocs-ref` points to the right directory/repository.
- `mkdocs.yml` is inside the source directory.
- `docs_dir` and all files in `nav` have valid paths.
- Images, downloads, and relative links point to existing assets.
- No secrets exist in Markdown, YAML, or assets.
- MkDocs plugins/extensions are permitted by TechDocs or have been reviewed and allowlisted.
- The source tree contains no symlinks pointing outside the repository tree.

TechDocs may strip plugins or extensions not on the allowlist during build. Only expand `dangerouslyAllowAdditionalPlugins` or `dangerouslyAllowAdditionalExtensions` for vetted components; MkDocs plugins can execute code or make network calls during build.

## 8. The Generate step: turning Markdown into a static site

The generator receives the source tree and runs the documentation engine. MkDocs is the default engine; TechDocs also supports Zensical via the corresponding module. The generator produces HTML, CSS, permitted JavaScript, images, search data, and metadata for TechDocs Reader to display.

TechDocs CLI provides the command:

```bash
techdocs-cli generate
```

Key options:

| Option | Meaning | Default |
| --- | --- | --- |
| `--source-dir` | Directory containing `mkdocs.yml` and docs source | `.` |
| `--output-dir` | Directory containing the generated site | `./site/` |
| `--no-docker` | Run engine/plugins in current environment instead of Docker | Off |
| `--docker-image` | Custom generator image | Engine-specific image |
| `--engine` | Select engine, overriding the entity's engine annotation | Per annotation, then MkDocs |

Example:

```bash
techdocs-cli generate \
  --source-dir . \
  --output-dir ./site
```

By default, the CLI uses Docker and the TechDocs container to ensure generator dependencies are installed properly. If using `--no-docker`, the runner must install the right MkDocs/Zensical and required plugins itself. Do not add `--no-docker` merely to avoid Docker if the runner environment has not been prepared.

## 9. Selecting a documentation engine

TechDocs CLI selects the engine in order:

1. The `--engine` argument if passed.
2. The `backstage.io/techdocs-engine` annotation in `catalog-info.yaml`.
3. The default engine, `mkdocs`.

Example entity selecting MkDocs:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
```

If the organization uses Zensical and has registered the corresponding generator:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: zensical
```

The engine must be installed and registered in the build/backend environment. If an entity or default config selects an engine without a corresponding generator, the build will fail. TechDocs records the engine used in the site's `techdocs_metadata.json`.

## 10. Verifying Generate output

After a successful generate command, inspect the output directory:

```text
site/
├── index.html
├── architecture/
│   └── index.html
├── development/
│   └── index.html
├── operations/
│   └── deployment/
│       └── index.html
├── assets/
├── search/
└── techdocs_metadata.json
```

This is an illustrative structure; folder and file names depend on navigation, engine, and plugins. `techdocs_metadata.json` stores site information and metadata for TechDocs, including the content hash/etag generated by the CLI to compare content during publish.

Before publishing, check:

- `site/index.html` exists and is non-empty.
- Pages in navigation have been generated.
- Images and assets were copied into output.
- No sensitive source files or credentials appear in output.
- Metadata reflects the right engine and site.
- Previewing the site with a local server or `techdocs-cli serve` yields accurate results.

Do not edit files directly in `site/` to fix content. Edit Markdown or `mkdocs.yml` in source and re-run generate; output will be regenerated.

## 11. The Publish step: uploading the static site to storage

Publish uploads the output directory to a publisher that the Backstage backend can read. The CLI supports publisher types such as AWS S3, Google Cloud Storage, and Azure Blob Storage.

General syntax:

```bash
techdocs-cli publish \
  --publisher-type <awsS3|googleGcs|azureBlobStorage> \
  --storage-name <bucket-or-container> \
  --entity <namespace/kind/name> \
  --directory ./site
```

AWS S3 example:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site
```

Required parameters:

| Option | Values | Explanation |
| --- | --- | --- |
| `--publisher-type` | `awsS3`, `googleGcs`, `azureBlobStorage` | Publisher type; must match `techdocs.publisher.type` on backend |
| `--storage-name` | Bucket or container | Target storage name; bucket for AWS/GCS, container for Azure |
| `--entity` | `namespace/kind/name` | Entity the site belongs to; case-sensitive |
| `--directory` | `./site` | Generated output directory; defaults to `./site/` |

Storage paths are organized as `namespace/kind/name/<files>`. For example, `default/Component/payments-api`. If published under the wrong entity reference, the TechDocs backend will look in a different path and users may see a page with no documentation.

Publish does not create the bucket/container for you. Storage must already exist, the publisher must have write credentials, and the backend must have corresponding read permissions.

## 12. Storage authentication and CI/backend permissions

The CI publisher and Backstage reader have two distinct responsibilities:

| Component | Required permissions |
| --- | --- |
| CI/CD identity | Write/update sites for assigned entities or prefixes |
| TechDocs backend identity | Read published sites from the bucket/container |
| Storage administrator | Create buckets/containers, lifecycle policies, encryption, and access policies |

Prefer workload identity or cloud provider short-lived credentials. On AWS, CI can use OIDC to assume a role; on GCP/Azure, use Workload Identity Federation or managed identities per environment. Avoid storing long-lived access keys in Git repositories or `app-config.yaml`.

Do not open buckets publicly just for TechDocs to display content. The backend should read storage using its own identity; CI only needs write permission on required prefixes. If internal documentation requires restricting readers, control source repository, storage, and Backstage permissions according to your organization's deployment model.

## 13. Skipping upload when content is unchanged

`techdocs-cli generate` automatically calculates the site's content hash/etag and writes it to `techdocs_metadata.json`. When publishing with `--skip-if-unchanged`, the CLI compares the local etag against the published etag. If they match, the upload is skipped to save time and bandwidth.

Example:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

This option is useful when a pipeline runs on every source change even if documentation content did not actually change, such as a code-only commit. The etag must come from the corresponding generate step; do not copy `site/` from another build and assume metadata still reflects the content accurately.

## 14. End-to-end CI/CD pipeline

GitHub Actions example for a repository containing docs and Component `payments-api`:

```yaml
name: Generate and publish TechDocs

on:
  push:
    branches:
      - main
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

jobs:
  techdocs:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Prepare source
        uses: actions/checkout@v4
        with:
          fetch-depth: 1

      - name: Install TechDocs CLI
        run: npm install --global @techdocs/cli

      - name: Generate documentation
        run: techdocs-cli generate --source-dir . --output-dir ./site

      - name: Configure cloud identity
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.TECHDOCS_PUBLISH_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}

      - name: Publish documentation
        env:
          TECHDOCS_S3_BUCKET_NAME: ${{ vars.TECHDOCS_S3_BUCKET_NAME }}
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

This is a reference skeleton for AWS. You must configure OIDC trust between GitHub Actions and the AWS role, write permissions on the right bucket/prefix, region, and corresponding repository secrets/variables. For GCS or Azure Blob Storage, replace the authentication step and `--publisher-type` per provider.

If the repository contains multiple entities or is a monorepo, create a job/site for each entity with its own source directory and `--entity`. Do not let two pipelines concurrently publish different content to the same entity/prefix without concurrency control or serialization.

## 15. Configuring TechDocs backend to read published sites

When CI/CD is responsible for generate/publish, the backend should use the external builder:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

This example illustrates the configuration pattern; specific credential/auth options depend on the AWS SDK and runtime environment. The backend needs read permission on the bucket, while the CI role needs write permission. Publisher type and storage name in the CLI must match the bucket configured on the backend.

With `builder: external`, the TechDocs backend does not generate documentation when users open a page; it reads the already published static site. If the pipeline has not run or published under the wrong entity, the backend cannot generate a fallback output.

## 16. Local/basic flow for development

When first trying TechDocs, you can let the backend generate documentation itself:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

In this configuration, the backend uses a preparer to fetch source, the generator runs the engine, and the local publisher stores output on the filesystem. This is a quick way to experiment without needing cloud storage or a CI pipeline yet.

To preview content alone while writing, you can use:

```bash
npx @techdocs/cli serve
```

`serve` provides a preview in an environment close to TechDocs; `serve:raw` runs the engine's preview server (e.g., MkDocs) directly. These commands are for content development and do not replace the production generate/publish pipeline.

## 17. Common issues by step

| Step | Symptom | Possible cause | Resolution |
| --- | --- | --- | --- |
| Prepare | Source not found | Wrong `techdocs-ref` or wrong source directory | Check annotation and checkout path |
| Prepare | `git clone`/URL Reader denied | SCM credentials lack permission or host not configured | Check SCM integration and repository access |
| Prepare | `mkdocs.yml` not found | `--source-dir` points to wrong directory | Point to directory containing MkDocs config |
| Prepare | Missing entity identity | Descriptor lacks kind/name/namespace or wrong entity ref | Check Catalog entity and default namespace |
| Generate | MkDocs reports missing file in nav | Wrong navigation path or file not committed | Fix `mkdocs.yml`/docs tree |
| Generate | Plugin stripped from build | Plugin not in TechDocs allowlist | Only allowlist audited plugins |
| Generate | Docker image fails to run | Runner lacks Docker or cannot pull image | Check Docker daemon, registry, and image |
| Generate | Engine not registered | Selected engine has no corresponding generator | Install/register engine or select MkDocs |
| Generate | Output site empty/missing index | Build failed or wrong output dir | Check generator logs and `--output-dir` |
| Publish | Access denied | CI identity lacks write permission | Grant write permission on right bucket/prefix |
| Publish | Uploaded to unexpected path | `--entity` has wrong namespace/kind/name | Match entity descriptor, remember case-sensitivity |
| Publish | CLI rejects publisher | Invalid `--publisher-type` or outdated CLI | Check CLI version and publisher support |
| Publish | Slow upload despite unchanged content | `--skip-if-unchanged` not used or etag mismatch | Regenerate and enable skip flag |
| Reader | Backstage cannot find site | Backend bucket/container or entity path differs from pipeline | Match publisher config and entity reference |
| Reader | Page shows stale version | Pipeline didn't run, publish failed, or cache | Check workflow runs, storage objects, and cache |

The investigation order should be **annotation/entity → source checkout/preparer → MkDocs config → generator output → publisher credentials/path → backend storage config → TechDocs Reader**. This pinpoints the exact failing stage rather than changing multiple settings at once.

## 18. Pipeline security and operations

The TechDocs pipeline processes content and plugins supplied by repositories. Apply these principles:

- Runners should only have read access to source and write access to the required storage prefix.
- The backend only needs read access to the site; do not share CI write credentials.
- Use OIDC/workload identity instead of long-lived access keys if the provider supports it.
- Do not print environment variables, tokens, Authorization headers, or credential responses to logs.
- Do not commit secrets into Markdown, `mkdocs.yml`, `catalog-info.yaml`, or static output.
- Audit MkDocs plugins and extensions; do not expand the allowlist just to silence build warnings.
- Review external URLs, links, images, and content included in the static site.
- Control concurrency so older builds do not overwrite sites from newer commits.
- Retain build logs and commit SHAs to trace which source version a site was published from.
- Establish procedures for revoked documentation or deleted repositories, including cleaning up static sites from storage if needed.

If documentation contains internal information, read access must be managed consistently across the source repository, cloud storage, and Backstage. Do not assume a private bucket automatically ensures every Backstage user has appropriate permissions; define how the backend serves content and the portal's permission model.

## 19. Hands-on lab

Set up a TechDocs pipeline for Component `payments-api`:

1. Verify `catalog-info.yaml` has `kind: Component`, `metadata.name: payments-api`, and the right `backstage.io/techdocs-ref` annotation.
2. Prepare `mkdocs.yml` along with `docs/index.md`, `architecture.md`, and `operations.md`.
3. Verify navigation and relative links.
4. Check out the repository in the CI runner; confirm the source directory contains the MkDocs config.
5. Install TechDocs CLI and select the appropriate engine.
6. Run `techdocs-cli generate --source-dir . --output-dir ./site`.
7. Inspect `site/index.html`, assets, and `techdocs_metadata.json`.
8. Identify the entity reference as `default/Component/payments-api`.
9. Configure test publisher storage and CI workload identity.
10. Run `techdocs-cli publish` with the right publisher type, storage name, entity, and directory.
11. Configure the Backstage backend with `builder: external` and the publisher pointing to the same storage.
12. Open TechDocs Reader for the entity and verify the site is read from storage.
13. Run the pipeline again without changing docs and verify `--skip-if-unchanged`.
14. Test an intentionally wrong entity reference or missing file in navigation to observe stage-specific errors; then restore.

Recording table:

| Item | Result to verify | Notes |
| --- | --- | --- |
| Entity source | Annotation and entity reference accurate | ... |
| Prepare | Runner fetches right repository/branch/directory | ... |
| Generate | Engine generates static site successfully | ... |
| Output validation | HTML, assets, and metadata exist | ... |
| Publish | Site uploaded to the right entity path | ... |
| Storage access | CI can write, backend can read | ... |
| External builder | TechDocs Reader displays published site | ... |
| Skip unchanged | Upload skipped when etag matches | ... |
| Security | No secrets in logs or site output | ... |

## 20. Checklist and completion criteria

Before operating a TechDocs pipeline, confirm:

- [ ] Catalog entity exists, has kind/name/namespace, and a valid `backstage.io/techdocs-ref` annotation.
- [ ] Source directory, source reference, and entity reference used for publishing are clearly distinguished.
- [ ] Repository has `mkdocs.yml`, docs directory, and `index.md`.
- [ ] Prepare step checks out/reads the right source, branch, and commit.
- [ ] SCM reader/preparer has read access to private sources when needed.
- [ ] Navigation, relative links, images, and referenced files are valid.
- [ ] Documentation engine is installed/registered and consistent between CI and backend.
- [ ] `techdocs-cli generate` uses the right `--source-dir`, `--output-dir`, and engine.
- [ ] Generator output contains valid HTML, assets, and `techdocs_metadata.json`.
- [ ] `--entity` uses the right `namespace/kind/name` order and exact casing.
- [ ] Publisher type/storage name match the TechDocs backend configuration.
- [ ] CI identity has least-privilege write access; backend identity has least-privilege read access.
- [ ] `--skip-if-unchanged` is enabled if the pipeline may publish repeatedly without content changes.
- [ ] Backend uses `builder: external` when CI/CD handles generate/publish.
- [ ] Logs/commit SHA/correlation exist to trace prepare, generate, and publish errors.
- [ ] Plugins/extensions are audited; no secrets appear in source, logs, or static output.
- [ ] Errors tested for source, build, credentials, storage path, and reading site from the entity page.

Learners complete the topic **TechDocs — Understanding Preparing, Generating, and Publishing Steps** when they can explain the roles of Preparer, Generator, and Publisher; prepare source from Catalog annotations or CI checkout; run `techdocs-cli generate`; verify output; publish under the exact entity reference; and configure Backstage to read the published site. This is the foundational workflow for **DEVOPS_BACKSTAGE** to deliver reproducible, controlled technical documentation discoverable directly from Software Catalog.

## References

- [Backstage — TechDocs Concepts: Preparing, Generating and Publishing](https://backstage.io/docs/features/techdocs/concepts/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Documentation Engines](https://backstage.io/docs/features/techdocs/engines/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
