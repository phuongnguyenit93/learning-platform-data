# Diagnosing Build, Publish, Path, and Stale Content Errors

## 1. Scope and Troubleshooting Approach

Multiple components participate every time TechDocs renders documentation: the Software Catalog identifies the entity and documentation source; the source reader or CI checkout fetches the repository; MkDocs/Zensical builds the static site; the publisher writes the site to filesystem or cloud storage; `techdocs-backend` reads files and TechDocs Reader renders them in Backstage. A failure in any link of this chain can manifest identically in the UI—such as a blank Docs page, a 404, missing images, or stale content.

In the **DEVOPS_BACKSTAGE** module, TechDocs attaches documentation to Components and other Software Catalog entities. When developers report that documentation fails to update or will not open, determine which stage failed before changing configuration. This lesson provides an investigation workflow spanning Catalog/source, build, publish, storage, backend/Reader, and caching.

Primary error categories:

| Category | Common symptoms | First component to inspect |
| --- | --- | --- |
| Catalog/source | Documentation source not found, entity lacks Docs | `catalog-info.yaml`, `backstage.io/techdocs-ref`, SCM reader |
| Build/generate | MkDocs fails, missing files, stripped plugin, empty site | `mkdocs.yml`, `docs/`, generator image/engine |
| Publish | Upload denied, wrong bucket/container, or wrong entity path | TechDocs CLI, cloud credentials, publisher config |
| Path/entity | Reader returns 404 despite green pipeline | `namespace/kind/name`, casing, bucket root path |
| Serve/read | Backend 403/404/5xx, only some instances fail | `techdocs-backend`, publisher, and storage permissions |
| Stale content | Pipeline green yet portal still displays previous version | Commit/branch, etag, entity path, concurrency, cache |

## 2. Identify the Running Architecture Before Investigating

First determine `techdocs.builder` and `techdocs.publisher.type` in the Backstage runtime configuration:

```yaml
techdocs:
  builder: 'external' # or 'local'
  publisher:
    type: 'awsS3' # e.g., local, googleGcs, azureBlobStorage
```

| Configuration | Behavior | Investigation direction |
| --- | --- | --- |
| `builder: local` | `techdocs-backend` prepares, generates, and publishes when users open pages | Check backend logs, source reader, Docker/MkDocs, and publisher |
| `builder: external` | Backend only reads sites generated and published by CI/CD | Check pipeline, output, CLI publish, storage, and backend read permissions |

Basic/local example:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

Recommended/external example:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_S3_BUCKET_NAME}
      region: ${AWS_REGION}
```

Do not inspect CI logs to assume a build ran under a `local` config; conversely, do not wait for the backend to build on demand when configured as `external`. If `builder` was switched to `external` before pipelines published sites, the Reader has no data to display.

In a Basic/local setup, the `local` publisher writes to the backend's filesystem. If Backstage runs multiple pods, each pod may have its own filesystem; the pod serving a request might lack a site built on a different pod. Production deployments typically use shared external storage to avoid this.

## 3. Gather Facts Before Making Changes

For every incident, collect enough context to compare the pipeline against Backstage:

| Fact | Example | Used to verify |
| --- | --- | --- |
| Entity reference | `component:default/payments-api` | Which entity is being opened |
| `techdocs-ref` | `dir:.` or `url:https://github.com/acme/payments-api` | Which source is fetched |
| Repository/branch/commit | `acme/payments-api`, `main`, SHA | Whether pipeline built the right revision |
| Source directory | `services/payments-api` | Whether `mkdocs.yml` resides in this directory |
| Engine and version | MkDocs, Zensical, image tag | Whether local and CI share the same environment |
| CLI version | `techdocs-cli --version` | Same semantics/options during generate/publish |
| Builder/publisher | `external` / `awsS3` | Which model backend uses to read |
| Storage identity/path | bucket, root path, entity triplet | Whether CI writes and backend reads the same place |
| Pipeline run and timestamp | Job URL, publish time | Whether a latest job exists for the viewed commit |
| Backend instance/log correlation | pod, request ID, HTTP status | Which instance failed the site read request |

Never include tokens, access keys, `Authorization` headers, or secrets in tickets/logs during collection. Mask credential values before sharing configuration snippets.

## 4. Quick Triage Workflow

Follow this order:

1. Open the target Catalog entity and check `kind`, `namespace`, `name`, and the `backstage.io/techdocs-ref` annotation.
2. Determine Basic/local vs. Recommended/external.
3. If external, locate the latest pipeline for the right repository, branch, and commit; confirm both `generate` and `publish` jobs succeeded.
4. Check that the source directory contains `mkdocs.yml`, the docs directory, and `index.md`.
5. Run preview/generate at the same commit to separate source errors from CI errors.
6. Confirm output contains `index.html`, assets, and `techdocs_metadata.json`.
7. Check publish targets: publisher type, storage name, root path, and entity triplet.
8. Confirm new objects/site exist in storage and CI identity holds write access.
9. Confirm Backstage backend uses the matching publisher/storage and holds read access.
10. Investigate cache/Reader only once the canonical site in storage is confirmed correct.

```mermaid
flowchart TD
    A[Docs fail to open or show stale content] --> B{Correct Catalog entity / techdocs-ref?}
    B -- No --> C[Fix entity source / annotation]
    B -- Yes --> D{builder = local?}
    D -- Yes --> E[Check backend prepare + generator logs]
    D -- No --> F[Check CI checkout + generate + publish]
    E --> G{Valid site output?}
    F --> G
    G -- No --> H[Fix source / MkDocs / engine]
    G -- Yes --> I{Published to right storage/entity path?}
    I -- No --> J[Fix publisher / credentials / path]
    I -- Yes --> K{Backend reads canonical site?}
    K -- No --> L[Check publisher config / IAM / network]
    K -- Yes --> M{Reader still shows old version?}
    M -- Yes --> N[Check metadata / cache / concurrency]
    M -- No --> O[Done]
```

## 5. Catalog Entity and `backstage.io/techdocs-ref` Errors

TechDocs requires a Catalog entity with a valid identity and source reference. Example:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
```

Check the following:

- `kind`, `metadata.name`, and `metadata.namespace` must match the entity the user is opening.
- If namespace is omitted, the Catalog defaults to `default`.
- `dir:.` points to the directory containing `catalog-info.yaml`; `mkdocs.yml` and docs sources must be in the matching location.
- `dir:./documentation` is valid only when the `documentation` subdirectory actually holds the MkDocs config/source.
- With `url:`, verify the URL, SCM integration, and private repository read permissions.
- The annotation must exist on the actually ingested entity, not merely on an unmerged branch.

If the Catalog displays stale entity data, refresh the location/provider or check ingestion per your organization's workflow. Fix descriptors in the source of truth and let the Catalog re-ingest; do not attempt to patch processed records directly.

## 6. Missing Source Files When TechDocs Fetches the Repository

A subtle cause is `.gitattributes` excluding documentation files from archives used by the TechDocs source reader. Check for `export-ignore` rules:

```gitattributes
docs/** export-ignore
mkdocs.yml export-ignore
```

If these files are excluded from Git archives, the backend may see only part of the repository or miss `mkdocs.yml`/Markdown files. Remove or adjust rules so files needed by TechDocs are included in source archives.

If CI performs a full Git checkout while the local backend prepares sources via archives, the two environments can behave differently. Compare the actual source tree each environment receives rather than checking only the developer's local files.

## 7. Checking Source Structure and MkDocs Paths

A minimal source tree requires:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
```

Common errors:

| Error | Symptom | Fix |
| --- | --- | --- |
| `mkdocs.yml` not in source directory | Generator reports config not found | Fix `--source-dir` or file placement |
| Missing `docs/index.md` | Home page does not exist or Reader returns 404 | Create `docs/index.md` and list it in `nav` |
| `docs_dir` points to wrong path | MkDocs cannot find Markdown/assets | Check `docs_dir` in `mkdocs.yml` |
| `nav` points to non-existent file | Build reports missing page/file | Fix path or add the corresponding file |
| Filename casing mismatch | Works locally on Windows, fails on Linux CI | Align exact casing in Git and `nav` |
| Broken relative image/link | Page builds yet images/links break | Check relative paths from the Markdown file |
| Symlink escapes source tree | TechDocs rejects build | Move target inside repository tree or replace symlink with valid asset |

File paths on Linux CI runners are typically case-sensitive, whereas Windows/macOS developer machines may hide these errors. For example, `Architecture.md` and `architecture.md` should not be treated as the same file.

TechDocs rejects symlinks pointing outside the source tree; this rule also applies outside `docs_dir` because MkDocs extensions may read files elsewhere in the repository. Inspect symlinks before debugging the generator.

## 8. MkDocs `nav` or Missing Page Errors

MkDocs `nav` must point to real files inside the docs directory. Example:

```yaml
site_name: Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations: operations.md
plugins:
  - techdocs-core
```

If `docs/architecture.md` is renamed without updating `nav`, the generator emits errors or warnings depending on configuration. Fix the source and rebuild. Never edit HTML inside `site/` to mask navigation errors.

Do not rely on legacy fallback behavior copying `README.md` to `index.md`. Newer versions should not be assumed to synthesize `index.md` for a repository; add `docs/index.md` explicitly. A `legacyCopyReadmeMdToIndexMd` option exists for backward compatibility, but Backstage documentation marks it as discouraged and notes it can break `edit_uri` behavior.

## 9. Stripped Plugins or Markdown Extensions

TechDocs inspects MkDocs plugins in `mkdocs.yml`. By default, a fixed set of plugins is permitted; other plugins may be stripped from config with a warning before build. Thus, a build may succeed while plugin functionality is absent.

Example plugins list:

```yaml
plugins:
  - techdocs-core
  - redirects
  - my-custom-plugin
```

If `my-custom-plugin` is disallowed or missing from the generator image, check:

1. Is the plugin installed in the Docker image or `--no-docker` environment?
2. Is the plugin on TechDocs's allowlist?
3. Is the plugin version compatible with MkDocs and `techdocs-core`?
4. Does the plugin require additional top-level keys or Markdown extensions?
5. Do CI and local use the same image/package set?

You can extend `dangerouslyAllowAdditionalPlugins` or `dangerouslyAllowAdditionalExtensions` in generator config, or pass the corresponding CLI flags. Allowlist only audited plugins because MkDocs plugins execute during builds and can run code or make network calls. Never widen allowlists merely to silence warnings.

## 10. Docker, Generator Image, and Engine Errors

When `techdocs.generator.runIn: docker` is set or the CLI defaults to Docker, the generator depends on the Docker daemon, image, and network access to the registry.

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cannot connect to Docker daemon | Runner/backend lacks Docker socket or daemon | Check Docker service and access permissions |
| Image pull denied | Private registry or missing credentials | Check login, `pullOptions.authconfig`, and image path |
| Image lacks needed plugin | Default image used while source requires custom plugin | Use custom image with pinned dependencies and proper entrypoint |
| `--no-docker` build differs from local | Differing Python/MkDocs/plugin versions | Pin versions and install identical dependency sets |
| Wrong engine selected | Annotation or `--engine` differs between CI/backend | Align `backstage.io/techdocs-engine`, `--engine`, and generator modules |
| Stale Docker image on preview | `techdocs-cli serve` uses cached local image | Pull updated image or pin an explicit image version |

Engine selection precedence is: `--engine`, then the `backstage.io/techdocs-engine` annotation, then defaulting to MkDocs. The engine must be installed/registered in the build environment and backend. A site generated with a different engine than expected by the backend can cause output or metadata mismatches.

If `techdocs-cli serve` fails to pick up documentation changes, current CLI documentation notes that `serve` does not auto-pull newer Docker images and reuses the cached local image. For the default MkDocs image, update the local image via:

```bash
docker pull spotify/techdocs
```

If using Zensical or a custom image, pull that exact image instead of assuming `spotify/techdocs`.

## 11. Previewing and Reproducing Build Errors Locally

To reproduce MkDocs errors, check out the exact repository/commit and run:

```bash
npx @techdocs/cli serve
```

This launches a Backstage preview alongside the documentation engine. Typically the preview app runs on port `3000` and the engine server on port `8000`. To run only the engine's raw preview server:

```bash
npx @techdocs/cli serve:raw
```

Useful options:

```bash
# Clear engine build cache during preview
npx @techdocs/cli serve --parameter-clean

# Treat MkDocs warnings as errors to catch issues early
npx @techdocs/cli serve --parameter-strict

# Print more verbose logs
npx @techdocs/cli serve --verbose
```

`--parameter-clean` helps when suspecting stale engine preview cache. `--parameter-strict` turns warnings into build failures so issues are fixed prior to publishing. Legacy `--mkdocs-`-prefixed options are deprecated; prefer the newer options in your installed CLI's reference.

If an error occurs only in CI, reproduce using the exact commit, engine, CLI version, and plugin dependencies. A local build in a different environment does not prove the pipeline will succeed.

## 12. Inspecting Output After Generate

Before publishing, verify the output directory structure:

```text
site/
├── index.html
├── architecture/
│   └── index.html
├── assets/
└── techdocs_metadata.json
```

This is an illustrative layout; actual output depends on navigation and engine. Verify:

- `site/index.html` exists and is non-empty.
- Pages declared in `nav` were generated.
- Required images, CSS, and assets exist in output.
- `techdocs_metadata.json` was created by TechDocs CLI/container.
- No secrets or internal build files that should not be published are present.
- The site previews cleanly at the target commit.

TechDocs relies on the CLI/container output format and metadata. Never fabricate `techdocs_metadata.json`, copy old metadata into new output, or hand-edit HTML inside `site/`.

## 13. Publish Errors: Wrong Publisher, Bucket, or Container

The publish command must match Backstage's publisher configuration:

```bash
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site
```

Check these parameters:

| Flag | Must match |
| --- | --- |
| `--publisher-type` | Backend `techdocs.publisher.type`, e.g., `awsS3`, `googleGcs`, `azureBlobStorage` |
| `--storage-name` | S3/GCS bucket or Azure container for the target environment |
| `--entity` | Exact `namespace/kind/name` entity reference |
| `--directory` | Generated output directory, typically `./site` |
| Bucket root path | Custom prefix must match between CLI and backend |

If CI publishes to `techdocs-staging` while the backend reads `techdocs-production`, the pipeline remains green yet the Reader cannot find the new site. Compare runtime app config against the pipeline's actual environment variables/secrets/variables rather than only repository config files.

## 14. Authentication and Storage Permission Errors

CI publisher needs write permissions; `techdocs-backend` needs read permissions. Never share a single admin credential between both.

| Error | Possible cause | What to check |
| --- | --- | --- |
| `AccessDenied` / HTTP 403 on publish | CI identity lacks object write permissions | IAM role, bucket policy, OIDC trust, and prefix |
| Cannot read bucket/container | Backend identity lacks read permissions | Role/managed identity and storage policy |
| S3 KMS encryption error | Bucket requires SSE-KMS but publisher unconfigured or role lacks KMS permissions | `sse`, KMS key policy, and encrypt/decrypt permissions |
| Bucket does not exist | Wrong name or wrong account/region | `bucketName`, account ID, region, and account credentials |
| Azure authentication fail | Wrong account name/key or service principal | `AZURE_TENANT_ID`, `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, and container |
| GCS permission denied | Service account lacks appropriate object permissions | Workload identity/service account and bucket IAM |
| Private Docker image pull fail | Generator image registry requires auth | `docker login` or `techdocs.generator.pullOptions` |

When running behind a proxy, inspect `HTTP_PROXY`, `HTTPS_PROXY`, and `NO_PROXY`. TechDocs CLI supports routing publishes through a proxy with `NODE_USE_ENV_PROXY=1` and corresponding proxy variables. Ensure storage hosts are neither accidentally excluded in `NO_PROXY` nor blocked by the proxy.

Never pass access keys or secrets on command lines that could be captured in shell history. Prefer OIDC/workload identity, secure environment injection, or cloud SDK credential providers.

## 15. Wrong Entity Path and Case Sensitivity Issues

TechDocs stores sites by entity triplet:

```text
namespace/kind/name/<files>
```

Example:

```text
default/Component/payments-api/index.html
```

Common mistakes:

- Using the wrong order `kind/namespace/name` instead of `namespace/kind/name`.
- Omitting namespace and failing to fall back to `default` when the entity omits namespace.
- Publishing `default/component/payments-api` in a legacy environment where the backend looks for legacy-cased paths.
- Using `payments-api` in the Catalog while publishing the site for `payment-api`.
- Monorepo pipelines hardcoding the same entity reference across multiple source directories.
- CLI and backend using different bucket root paths.

Keep entity references aligned with the Catalog descriptor. CLI documentation still requires passing the exact triplet to `--entity` and notes that the value is case-sensitive. Since TechDocs `v0.11.0`, Reader URL access supports case-insensitive triplet paths matching the Catalog; however, older systems may still have objects stored under legacy-cased paths.

### Upgrading from Legacy Storage Paths

If upgrading from TechDocs prior to `v0.11.0` where legacy sites exist in external storage under case-sensitive triplets, you may need the CLI `migrate` command to copy objects to their lowercase paths:

```bash
techdocs-cli migrate \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --verbose
```

Run migration only when upgrading a system containing legacy data; do not run it simply because a new entity returns 404. Back up/inventory storage first and consult the documentation for your exact version. Once the migrated sites are verified accessible, `--removeOriginal` deletes original paths during migration; this is a destructive operation, so run it only after having backups and a rollback plan.

`techdocs.legacyUseCaseSensitiveTripletPaths: true` can temporarily preserve legacy behavior before migration completes, though it is not recommended long term.

## 16. Reader Returns 404, 403, or 5xx

Once a site is generated and published, investigate the backend by status code:

| Result | Possible meaning | Investigation direction |
| --- | --- | --- |
| `404 Not Found` | Site/object missing at the path backend is reading | Entity triplet, bucket root path, publisher type, publish pipeline |
| `403 Forbidden` | Backend identity lacks permission to read objects | IAM/storage ACLs, account/region, KMS decrypt permissions |
| `5xx` | Backend, SDK, storage network, or cache service error | Backend logs, storage status, proxy, timeouts, and cache store |
| Only one pod errors | Pods use differing configs/identities or local filesystems | Compare rollout configs, service accounts, and shared storage |
| HTML loads yet assets 404 | Wrong relative/base path or publish missed assets | Inspect `site/`, MkDocs base URL, and object paths |

TechDocs Reader calls `techdocs-backend`; never let the frontend access private buckets directly just to work around backend errors. The backend is the centralized layer for reading storage and applying TechDocs serving logic.

## 17. Stale Content Despite Green Pipeline

When the Reader still shows an older version, do not start by clearing the cache. First verify whether the canonical site in storage is genuinely the new version.

### Step 1: Verify the Latest Pipeline

- Did the workflow trigger when `docs/**`, `mkdocs.yml`, or the descriptor changed?
- Did the job run on the merged branch/commit rather than an older branch?
- Did an older workflow run finish after the latest run?
- Do the source directory and entity reference match the target repository/component?

### Step 2: Verify Generate

- Does the output contain the updated content?
- Was `techdocs_metadata.json` generated during this exact run?
- Did the pipeline reuse `site/` or metadata from a stale artifact?
- Is a fixed/unchanged `--etag` being passed even though the source changed?

### Step 3: Verify Publish

- Did publish target the right bucket/container and entity triplet?
- Do objects in storage show an updated timestamp/metadata?
- Did `--skip-if-unchanged` skip uploading because local and remote etags matched?
- Did a concurrent older workflow finish publishing after the newer workflow and overwrite the site?

### Step 4: Verify Backend and Cache

- Is the backend reading the right publisher/bucket/root path?
- Can `techdocs-backend` read the new metadata from storage?
- Is the cache store healthy and comparing canonical metadata properly?
- If an external CDN/reverse proxy sits in front, is its cache policy retaining old HTML/assets?

### Step 5: Verify Reader

- Is the Reader viewing the right entity reference?
- Does the Docs link point to an old entity or a homonymous entity in another namespace?
- Open another page or a freshly modified asset to distinguish stale HTML from stale assets.

If storage still holds the old version, the fault lies upstream of the cache: fix CI triggers, source, output, entity path, or publish. Clearing cache cannot materialize a new site that was never published.

## 18. Confusion Around `--skip-if-unchanged` and Etags

`techdocs-cli generate` writes a content hash/etag into `techdocs_metadata.json`. When publishing with `--skip-if-unchanged`, the CLI compares the local etag against the remote one and skips upload if they match.

Example:

```bash
techdocs-cli generate --source-dir . --output-dir ./site

techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

If documentation changed yet the pipeline reused `site/` or `techdocs_metadata.json` from an older artifact, the etag may fail to reflect the new source. Regenerate from a clean source checkout and verify output before publishing. While investigating, you can publish without `--skip-if-unchanged` after verifying output correctness; do not arbitrarily delete remote sites.

If passing `--etag` manually, ensure that value changes whenever documentation sources change. In most pipelines, relying on the automatic content hash avoids manual etag management bugs.

## 19. TechDocs Cache and External Caches

TechDocs supports asset caching when using an external publisher. Configuring `techdocs.cache` requires a valid cache store under `backend.cache`. Example:

```yaml
backend:
  cache:
    store: redis
    connection: ${REDIS_URL}

techdocs:
  cache:
    ttl: 3600000
    readTimeout: 1000
```

`ttl` is in milliseconds. TechDocs frontend invalidates automatically by comparing the build timestamp in cached metadata against canonical metadata in storage; thus, a long TTL does not necessarily mean users stay stuck on stale versions. `readTimeout` is how long the backend waits on the cache store before proceeding as a cache miss; configuration docs specify a default of 1000 ms.

When suspecting cache issues:

1. Verify canonical objects/metadata in storage are updated.
2. Check connectivity to the backend cache store.
3. Inspect `techdocs.cache.ttl` and `readTimeout`.
4. Compare the build time/etag metadata received by the Reader against storage.
5. Inspect CDN/reverse proxy/browser caches if external layers sit in front of TechDocs.

Do not slash TTL or disable caching in production on the basis of a single stale page load. Measure latency and pinpoint which cache layer returned stale data before changing settings.

## 20. PlantUML, HTML, and Content Stripped for Security

Some content builds cleanly yet fails to render as expected because TechDocs restricts HTML/JavaScript to protect readers.

For instance, PlantUML `svg_object` emits an HTML `<object>` tag and is blocked by TechDocs because it can introduce malicious content. Use `svg_inline` instead:

```yaml
markdown_extensions:
  - plantuml_markdown:
      server: http://plantuml.internal
      format: svg_inline
```

This is an illustrative example; server and extension settings must match your environment. Never attempt to enable arbitrary `<object>` HTML or JavaScript to bypass TechDocs Reader protections.

TechDocs also governs MkDocs plugins and Markdown extensions. If an extension is stripped, check generator warnings and allowlists before assuming a Reader bug.

## 21. Symptom-to-Cause Matrix

| Symptom | Likely cause | First check |
| --- | --- | --- |
| Docs tab or site missing | Missing annotation/TechDocs frontend or entity has no docs | Catalog entity and `backstage.io/techdocs-ref` |
| `Config file mkdocs.yml does not exist` | Wrong source directory or missing file | `--source-dir`, repository tree |
| Documentation not found during prepare | `.gitattributes export-ignore` drops source or URL reader misses files | `.gitattributes`, SCM integration |
| MkDocs reports file in `nav` missing | Wrong `nav` or renamed file | `mkdocs.yml`, `docs/` |
| Plugin inactive despite green build | Plugin stripped by TechDocs allowlist | Generator warnings and plugin config |
| Local preview misses edits | Stale local Docker image or preview cache | Pull image, `--parameter-clean` |
| CI generate passes yet publish fails | Credential/storage/publisher mismatch | IAM, bucket/container, publisher type |
| Publish passes yet Reader 404s | Wrong entity triplet or bucket root path | `--entity`, backend publisher config |
| Reader 403 | Backend lacks read or KMS decrypt permissions | Runtime identity and storage policy |
| Only one pod reads docs | Inconsistent local filesystem/config/identity | Pod configs and shared storage |
| Page has HTML yet images 404 | Wrong asset path or incomplete publish | Output tree and relative links |
| Pipeline green yet content stale | Wrong branch, skipped etag, workflow race, or wrong entity published | Commit SHA, etag, object timestamps |
| 404 only after upgrade | Legacy case-sensitive storage paths or MkDocs behavior changes | Version, triplet migration, `nav`/`index.md` |
| Build fails on symlink | Symlink points outside source tree | `find`/repository symlink targets |
| PlantUML not rendering | Using `svg_object` or disallowed extension | `format: svg_inline`, plugin allowlist |

## 22. Safe Recovery Procedure

Once root cause is identified, recover with minimal blast radius:

1. Fix descriptor, Markdown, or MkDocs config in the source repository.
2. Run preview/build on the target commit to confirm the error is resolved.
3. Run the generate pipeline and inspect output/metadata.
4. Republish to the exact entity and storage path.
5. Confirm new objects exist in storage.
6. Open Docs via Backstage and verify the Reader.
7. Monitor backend logs, pipeline logs, and cache behavior after publishing.

If published to the wrong entity or bucket, fix the mapping first and publish the right site. If a new build fails while an older valid site exists, retain the old site until the new build is verified; never delete an entire prefix to "clean up" unless you have an explicit rollback/restore plan.

When upgrading legacy TechDocs storage paths, back up the bucket and run migration per CLI docs first. `--removeOriginal` deletes original files during migration; use it only after confirming lowercase paths are accessible and full backups exist.

## 23. Lab Exercise

Set up a test environment for Component `payments-api`, then simulate and resolve these failures:

1. Remove `mkdocs.yml` from the source directory; run `npx @techdocs/cli serve` and read the missing-config error.
2. Add a non-existent file path to `nav`; run `techdocs-cli generate` and fix navigation.
3. Add an `export-ignore` rule for `docs/**` on a test branch; confirm backend/source archives can miss documentation, then remove the rule.
4. Declare an MkDocs plugin not on the allowlist; observe the warning and decide whether to install/allowlist after review.
5. Publish with a wrong entity reference; confirm the site lands at a different path and Reader cannot find it.
6. Attempt publishing with read-only credentials; observe the permission error, then grant write access scoped to the prefix for the CI role.
7. Edit Markdown, run a fresh generate, and publish with `--skip-if-unchanged`; inspect etag/output.
8. Trigger two concurrent workflows for the same entity; verify concurrency prevents the older build from overwriting the newer one.
9. If external cache is present, inspect canonical metadata, TTL, and cache store before modifying cache config.
10. Restore valid source/config and confirm Reader displays updated content via `techdocs-backend`.

Results recording table:

| Scenario | Observed symptom | Identified root cause | Fix |
| --- | --- | --- | --- |
| Missing MkDocs config | ... | ... | ... |
| `nav` points to wrong file | ... | ... | ... |
| Source excluded by `export-ignore` | ... | ... | ... |
| Plugin stripped | ... | ... | ... |
| Published to wrong entity | ... | ... | ... |
| Storage permission failure | ... | ... | ... |
| Stale content after publish | ... | ... | ... |
| Cache/Reader stale | ... | ... | ... |

## 24. Production Checklist

Before closing a TechDocs incident as resolved, confirm:

- [ ] Verified whether `builder` is `local` or `external` and traced the corresponding flow.
- [ ] Catalog entity exists and `backstage.io/techdocs-ref` points to the right source.
- [ ] Entity reference uses exact `namespace/kind/name` and proper casing for storage/version.
- [ ] Source archive/checkout includes `mkdocs.yml`, docs, assets, and required files without `export-ignore` exclusions.
- [ ] `--source-dir`, `docs_dir`, `nav`, and relative links are accurate.
- [ ] `docs/index.md` exists; not relying on legacy README fallback.
- [ ] All symlinks stay inside the source tree.
- [ ] Engine, Docker image, MkDocs, `techdocs-core`, and plugin versions match between CI and local.
- [ ] Stripped plugins/extensions have been investigated; allowlists opened only after audit.
- [ ] Generate creates a valid site and fresh `techdocs_metadata.json`.
- [ ] Publish uses the right publisher type, bucket/container, root path, entity, and output directory.
- [ ] CI identity has write permissions; backend identity has read and required KMS permissions.
- [ ] If using `--skip-if-unchanged`, etag is computed from fresh output rather than reused stale artifacts.
- [ ] No older workflow overwrites newer builds; per-entity concurrency is configured.
- [ ] Backend reads the right storage and Reader queries the right entity.
- [ ] Caching is inspected only after verifying canonical data in storage is updated.
- [ ] External CDN/proxy layers inspected if caching exists outside Backstage.
- [ ] Case-sensitive path migration backed up and `--removeOriginal` withheld until verified.
- [ ] Logs and tickets contain no credentials, tokens, or sensitive data.
- [ ] Pipeline run, commit SHA, entity reference, and storage path are recorded for publish traceability.

Learners complete the topic **TechDocs Operations — Diagnosing Build, Publish, Path, and Stale Content Errors** when they can isolate faults stage by stage, reproduce builds via TechDocs CLI, inspect output, verify publisher/storage/entity paths, interpret backend errors, and distinguish canonical data from cache. The goal is enabling **DEVOPS_BACKSTAGE** operators to diagnose, recover safely, and avoid wiping caches or data before pinpointing the root cause.

## References

- [Backstage — Troubleshooting TechDocs](https://backstage.io/docs/features/techdocs/troubleshooting/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)
