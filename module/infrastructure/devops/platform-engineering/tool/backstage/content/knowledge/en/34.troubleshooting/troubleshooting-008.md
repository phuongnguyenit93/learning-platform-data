# Handling TechDocs Failing to Build, Failing to Publish, or Serving Stale Content

In the `DEVOPS_BACKSTAGE` module, TechDocs turns documentation co-located with source code into documentation pages attached to Software Catalog entities. Developers can open runbooks, architecture docs, operational guides, and onboarding docs directly from a service page. This pipeline spans multiple components: Catalog identifies the entity and doc source; MkDocs with `techdocs-core` generates the site; CI or the TechDocs backend performs the build; the publisher stores artifacts; the TechDocs backend serves files; and the frontend renders the content.

When a TechDocs page is blank, fails to build, or keeps displaying stale content, you must pinpoint which step broke. A local build succeeding on a developer's laptop does not prove artifacts were published; a successful upload does not prove the backend is reading from the right bucket/prefix; a valid Catalog entity does not prove `backstage.io/techdocs-ref` points to the right folder. This lesson provides an end-to-end diagnostic workflow from source to browser, explaining how to verify each layer and recover safely without leaking credentials.

## 1. Diagnostic Objectives

After this lesson, you will be able to:

- Distinguish source/catalog, MkDocs generation, publish, storage, backend serving, and browser/cache errors.
- Verify that entity refs and `backstage.io/techdocs-ref` point to the right documentation.
- Build TechDocs locally using the exact same dependency versions as CI.
- Read logs to pinpoint MkDocs, plugin, Python package, Docker, or missing-file errors.
- Inspect publishers and object storage read/write permissions.
- Confirm new artifacts are published for the right entity, branch, and commit.
- Investigate pages returning stale content, 404 assets, or broken navigation.
- Design CI publishing with provenance, execution ordering, and least privilege.
- Recover layer by layer and verify users actually receive the updated version.

## 2. Understanding the TechDocs Flow Before Investigating

```mermaid
flowchart TD
    A[Git repository<br/>docs + mkdocs.yml] --> B[Catalog entity]
    B --> C[techdocs-ref / entityRef]
    A --> D[MkDocs + techdocs-core]
    C --> D
    D --> E[Generated site artifact]
    E --> F[Publisher<br/>local / object storage]
    F --> G[TechDocs backend]
    G --> H[TechDocs frontend]
    H --> I[Browser / CDN cache]
```

Key stages:

1. The repository contains Markdown files, images, `mkdocs.yml`, and TechDocs dependencies.
2. Software Catalog creates an entity, e.g., `default/component/payments-api`.
3. The `backstage.io/techdocs-ref` annotation specifies where the entity's doc source lives.
4. MkDocs reads the source with `techdocs-core` to generate a static site.
5. The publisher stores the site keyed by entity identity into configured storage.
6. TechDocs backend reads the artifact and serves content to the frontend.
7. Browsers or CDNs may cache certain responses/static assets.

A failure in one step does not necessarily break earlier or later steps. Check in order: source -> entity -> build -> publish -> storage -> backend -> browser.

### 2.1. Distinguishing Local Builder from External Builder

TechDocs typically supports two build architectures:

| Mode | Where Builds Run | Best Fit | Risks to Check |
|---|---|---|---|
| Local builder | TechDocs backend builds docs on demand or per the active version's backend mechanism | Development, testing, or small portals | Backend needs runtime/build dependencies; multiple replicas need shared storage/cache and adequate capacity |
| External builder | CI/CD builds the site and publishes to storage; backend mainly serves artifacts | Production, controlled builds with provenance | Pipeline must publish for the right entity/commit; backend and CI must share the exact publisher/storage contract |

Do not confuse `techdocs.builder` with `techdocs.generator.runIn`. `builder` selects the overall build orchestration (local vs. external); `generator.runIn` controls where the MkDocs generator runs when generator config applies (such as Docker vs. local). Exact field names and support depend on your installed Backstage/TechDocs version.

## 3. Initial Symptom Classification

| Symptom | First Layer to Check | Evidence to Gather |
|---|---|---|
| Entity has no TechDocs tab/route | Catalog entity and frontend route | Entity kind/namespace/name, annotation, plugin route |
| Page reports documentation not found | `techdocs-ref`, build artifacts, and publisher | EntityRef, source path, storage lookup, backend response |
| Build fails | MkDocs/Python/plugins/source | Exit code, stack trace, dependency versions, missing files |
| Build succeeds, no new page appears | Publish/CI artifact | Built commit, published entity, upload outcome |
| Publish fails with AccessDenied/403 | Publisher identity/IAM | Principal, bucket/container, object prefix, KMS permissions |
| Publish succeeds, portal still 404 | Backend storage config/identity | Whether backend reads the right bucket/prefix/region and entityRef |
| Portal still serves stale content | CI ordering, entityRef, cache/CDN | Commit marker, artifact timestamp, response headers, publish order |
| Main page loads, images/CSS fail | Relative links/base path/static assets | Browser network requests, generated site paths |
| Navigation/sidebar wrong | `mkdocs.yml`, nav, and source tree | MkDocs build output, nav entries, case-sensitive paths |

Record timestamp, entityRef, repository, branch, commit SHA, build ID, publisher type, storage location, and failing URL before changing configuration.

## 4. Checking the Catalog Entity and Documentation Source

### 4.1. Verify Entity Identity

A TechDocs entity is keyed by its entity reference consisting of namespace, kind, and name. For example:

```text
default/component/payments-api
```

Repository names or Deployment names do not automatically determine the `entityRef`. Verify the entity ingested by the Catalog has the exact `kind`, `metadata.namespace`, and `metadata.name`. If the actual entity is `payments-api-prod` while the pipeline publishes under `payments-api`, artifacts are stored under a different identity and the entity page will not find them.

### 4.2. Inspect `catalog-info.yaml`

Example Component entity with docs in the repository root:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payments processing API
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
```

`dir: .` specifies the source directory relative to the location/repository processed by the Catalog per Backstage config. If `mkdocs.yml` and docs sit in a subdirectory, point the annotation to the exact folder containing the TechDocs config/source per repository layout. Do not switch the annotation to another URL before verifying the Catalog location.

Check:

- Catalog entity uses the right repository and branch/location.
- `backstage.io/techdocs-ref` annotation exists and points to the right path.
- `mkdocs.yml` sits where the TechDocs generator expects it.
- CI publish uses the exact `entityRef` matching the Catalog.
- No duplicate entities share the identity while pointing to different doc sources.

### 4.3. Entity Refresh Is Not a Build

Refreshing the Catalog updates metadata/annotations from the source location. It does not necessarily rerun MkDocs or publish artifacts. If an annotation changed recently, verify the entity ingested the new value, then trigger the build/publish pipeline. Do not hit Refresh repeatedly expecting it to fix an un-published CI job.

## 5. Checking Documentation Structure and MkDocs

A simple repository layout may look like:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── requirements.txt
└── docs/
    ├── index.md
    ├── architecture.md
    ├── operations/
    │   └── runbook.md
    └── assets/
        └── architecture.png
```

Example `mkdocs.yml`:

```yaml
site_name: Payments API
site_description: Architecture and operations for Payments API
docs_dir: docs
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Operations:
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
```

`requirements.txt` should declare `mkdocs-techdocs-core` and any plugins/themes actually used by the docs. Pin tested versions in the repository rather than letting local machines and CI resolve differing latest versions.

### 5.1. Common Structural Errors

- Missing `mkdocs.yml` or placed in the wrong folder.
- `docs_dir` pointing to a non-existent folder.
- `nav` pointing to renamed files or mismatched casing.
- Markdown includes/imports referencing files outside the build context.
- Images or downloadable files using absolute paths incompatible with the site base path.
- Plugins declared in `mkdocs.yml` missing from `requirements.txt`.
- Incompatible MkDocs/Python/plugin versions.
- `techdocs-core` missing from the plugins list.
- Broken YAML/Markdown syntax or invalid plugin configuration.

On Linux containers, filenames are case-sensitive. `Runbook.md` vs. `runbook.md` may work on a developer's Windows machine yet fail in Linux CI.

## 6. Reproducing Build Failures Locally or on CI Runners

### 6.1. Check Tools and Dependencies

In the docs repository, record versions:

```bash
python --version
python -m pip --version
node --version
npx @techdocs/cli --version
```

If using a Python virtual environment:

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Do not install packages into global Python on shared runners if the pipeline can isolate dependencies. Compare Python, MkDocs, `mkdocs-techdocs-core`, theme, and plugin versions between local and CI.

### 6.2. Run MkDocs Strict Mode to Surface Warnings

```bash
mkdocs build --strict --clean
```

`--strict` treats warnings as errors to catch broken links/nav/plugin issues early; `--clean` wipes stale output prior to building. If strict build fails, read the first warning and fix source/config. Do not turn off strict mode merely to make the pipeline green if warnings reflect broken links or skipped docs.

### 6.3. Use TechDocs CLI to Simulate the Generator

The TechDocs CLI can generate the site in an environment close to the TechDocs workflow. Example with a project-pinned CLI:

```bash
npx @techdocs/cli generate \
  --no-docker \
  --source-dir . \
  --output-dir ./site
```

Depending on version, the CLI may support or require Docker; check `npx @techdocs/cli generate --help` and run the exact mode CI uses. If production builds via Docker, check Docker daemon, image pulls, filesystem mounts, and source directory permissions. If CI builds via local Python, ensure installed dependencies match the production pipeline.

After building, verify the output includes `index.html`, pages declared in `nav`, assets, and metadata generated by TechDocs. A leftover `site/` directory from an earlier run does not prove the new build succeeded; use a clean workspace or delete output beforehand.

### 6.4. Analyze Build Logs

Read from the first error in sequence:

1. Checkout/source path: right commit, right subdirectory, and all files present?
2. Python/MkDocs bootstrap: did dependency installation succeed?
3. Plugin loading: any import errors or version conflicts?
4. Config parsing: is `mkdocs.yml` valid with right keys/plugins?
5. Nav/link resolution: do files exist with exact casing?
6. Page generation: any macro/include/plugin runtime errors?
7. Output: was the site freshly generated with expected pages?

Preserve exit code, logs, and commit SHA. Do not save only the tail of the log, because tracebacks usually explain the cause higher up.

## 7. Checking TechDocs Backend Configuration

### 7.1. Example External Builder with Object Storage

In production, a common pattern is CI building and publishing while the backend serves artifacts from object storage. Conceptual S3 example:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

This is a condensed configuration snippet; the full structure depends on Backstage version and publisher package. Use a workload identity/role for backend reads and a separate CI identity for publishing. Never commit access keys into `app-config.yaml`.

For local development, you may use the `local` publisher per supported config and paths of your installed version. The local publisher is suited for testing; if the backend runs multiple replicas or nodes, instance-local filesystems may not be shared, causing Instance A to serve docs while Instance B returns 404.

### 7.2. Cross-Check Builder Against Pipeline

| Backend Config | Required Pipeline Action | Drift Indicator |
|---|---|---|
| `builder: local` | Backend has generator runtime and read/build access to sources | CI publish goes unused or external artifacts land elsewhere |
| `builder: external` | CI builds and publishes artifacts before users access them | Pages return 404 if pipeline builds without publishing |

When switching from local to external builder, deploy the publish pipeline and configure the publisher before switching the backend. Changing `builder` alone without published external artifacts prevents TechDocs from generating pages.

### 7.3. Inspect Backend Runtime

Check TechDocs backend logs when opening entity docs:

- Which publisher type is the backend using?
- Do bucket/container, region/endpoint, and prefix match the environment?
- Does the `entityRef` received by the backend match `default/component/payments-api`?
- Can the backend read the objects and required metadata?
- Are credentials/roles expired or policy-denied?
- Are there TLS, DNS, timeout, proxy, or network egress errors?
- Do all backend replicas share identical config and access rights?

Never paste tokens, secrets, or signed URLs into public tickets/logs. Mask credentials and sensitive data when sharing logs.

## 8. Build Succeeds, Yet Publish Fails

Build and publish are independent outcomes. CI should track both separately:

| Stage | Evidence of Success |
|---|---|
| Checkout | Right commit SHA and source path |
| Generate | MkDocs/TechDocs CLI exit code 0; fresh site artifact created |
| Validate | `index.html`, nav pages, assets, and metadata exist |
| Publish | Publisher returns success; object storage receives artifact for exact entity |
| Verify | Backend reads updated artifact and portal renders right commit |

### 8.1. Common Publish Failures

- CI identity lacks `PutObject`/upload or equivalent permissions.
- Wrong bucket/container or region.
- S3-compatible endpoint requires path-style addressing or custom TLS config.
- KMS encryption requires encrypt/data-key permissions missing on CI role.
- Network egress/firewall blocks runner access to storage.
- Publisher type in CLI differs from backend publisher.
- `entity`/namespace/kind/name in publish command mismatches Catalog.
- Artifact directory points to the wrong path or is empty.
- Publish race: an older job finishes after a newer job and overwrites new artifacts.

### 8.2. Least-Privilege Permissions for Publisher and Backend

Separate the two identities:

| Identity | Required Permissions |
|---|---|
| CI publisher | Write/replace objects within permitted TechDocs prefixes; read metadata if publisher requires |
| TechDocs backend | Read/list objects within served docs scope |
| Cleanup job (if any) | Delete stale objects within approved prefixes; isolate from regular publish if possible |

For S3, policies typically grant object write to CI and object read to the backend; `ListBucket`, multipart upload, or KMS permissions depend on the publisher implementation. Scope resources/prefixes narrowly. Never grant `s3:*` across an entire bucket/account to bypass an `AccessDenied` error.

Check the actual identity of the CI/backend process—not just a developer's local identity. For Kubernetes workloads, prefer IAM Roles for Service Accounts / workload identity or equivalent over static access keys.

### 8.3. Verify Publish Command Against Exact CLI Version

The TechDocs CLI exposes a `publish` command with flags for publisher, storage, and entity; flag names/order vary by version. Before editing pipelines, check:

```bash
npx @techdocs/cli publish --help
```

Ensure the publish command uses:

- The exact same publisher type as the backend (`awsS3`, `googleGcs`, `azureBlobStorage`, or configured type).
- Environment-matching storage/bucket/container.
- Exact `entityRef`, e.g., `default/component/payments-api`.
- The output directory from the current build run.
- Credentials injected securely into the job.

Do not copy a publish command from another project without verifying the CLI version and publisher config of the active repository.

## 9. Sample CI Pipeline for TechDocs

The GitHub Actions example below illustrates generate/validate gates and invokes standardized repository publish scripts. The publish script should invoke the pinned TechDocs CLI version with the right publisher/entity arguments; credentials come from OIDC/workload roles or secret stores rather than hardcoding in the workflow.

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'requirements.txt'
      - 'catalog-info.yaml'
      - '.github/workflows/techdocs.yml'
  workflow_dispatch:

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
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.sha }}

      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - uses: actions/setup-node@v4
        with:
          node-version: '20'

      - name: Install MkDocs dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt

      - name: Build documentation
        run: |
          mkdocs build --strict --clean

      - name: Validate output
        run: |
          test -s site/index.html
          test -f mkdocs.yml

      - name: Configure publisher identity
        run: ./scripts/configure-techdocs-publisher-identity.sh

      - name: Publish entity docs
        env:
          TECHDOCS_ENTITY: default/component/payments-api
          TECHDOCS_COMMIT: ${{ github.sha }}
        run: ./scripts/publish-techdocs.sh
```

This is a template workflow, not a drop-in file: `configure-techdocs-publisher-identity.sh` and `publish-techdocs.sh` must be implemented to match your cloud/provider and TechDocs CLI version. If using `mkdocs build` to generate `site/`, the publish script must publish `site/`; if using TechDocs CLI `generate`, standardize the output directory across steps. Pin actions by commit SHA per your organization's supply-chain policy rather than relying solely on major tags.

### 9.1. Preventing Stale Artifacts from Overwriting Newer Artifacts

A race condition can occur when two jobs run closely together:

1. Job A builds an older commit and runs slowly.
2. Job B builds a newer commit and publishes first.
3. Job A finishes late and overwrites the newer docs with the older artifact.

Mitigate this risk by:

- Publishing only from designated branches/releases.
- Serializing publishes per entity using concurrency groups or locks.
- Checking before upload that the current commit is still an authorized release revision.
- Writing commit SHA, build ID, and timestamp into release artifact/metadata.
- Preventing reruns of older commits from overwriting docs when a newer revision exists.
- Keeping publish audit logs to trace which artifact was uploaded.

`cancel-in-progress: false` in the example prevents cancelling an active publish mid-upload; still verify your CI provider's concurrency semantics to understand how pending jobs queue. For multi-branch setups, design explicit branch locks/queues and promotion policies.

## 10. TechDocs Page Serves Stale Content

When the page continues showing old content, do not start by wiping the entire bucket or restarting all backends. Verify whether the updated artifact reached storage and whether the backend reads the right entity/prefix.

### 10.1. Verify Which Commit Was Actually Built

Cross-check:

- Commit SHA in CI checkout.
- Commit SHA/branch in build logs.
- Whether Markdown files actually changed in that commit.
- Whether `mkdocs.yml` and docs source are inside the build context.
- Published `entityRef`.
- Timestamp/build ID of the latest successful publish.

If the pipeline builds from `main` while changes sit on an unmerged feature branch, stale content is expected. If the pipeline checks out the right commit yet targets the wrong source directory, MkDocs may build a different folder and still exit 0.

### 10.2. Verify Exact Entity and Storage

Common mapping mistakes:

- Catalog entity is `default/component/payments-api`, while pipeline publishes `default/component/payment-api`.
- CI publishes under namespace `production`, while entity lives in `default`.
- Frontend opens a renamed entity while publisher still writes artifacts under the old name.
- Backend reads the dev bucket while CI publishes to the prod bucket (or vice versa).
- Multiple Backstage environments share one bucket/prefix and overwrite each other.

Compare `entityRef` from Catalog, publish arguments, CI publisher config, and backend publisher config. Never assume bucket names match merely because two environments share the same plugin name.

### 10.3. Distinguish Storage Staleness from Caching

| Evidence | Likely Cause | Next Step |
|---|---|---|
| Object storage still holds old timestamp/ETag | Publish never ran, uploaded to wrong prefix, or failed | Inspect publish logs and identity |
| Storage holds new artifact, backend returns old content | Backend reads wrong prefix/region, backend cache, or replica config drift | Inspect backend config/logs and cache behavior |
| Backend response is fresh, browser renders old content | Browser/CDN/service-worker cache or stale asset URL | Inspect response headers, hard reload, and CDN cache policy |
| Main page is fresh, images/CSS are stale or 404 | Relative asset paths, base URL, or cache keys | Inspect Network tab and generated site paths |

### 10.4. Controlled Cache Verification

1. Open the page in a private window or hard-reload to rule out local browser cache.
2. Inspect the Network tab: URL, status code, response headers, `ETag`, `Last-Modified`, `Cache-Control`, and response body.
3. Call the endpoint through the same Backstage backend bypassing the browser if an approved verification method exists.
4. Compare responses across backend replicas if running multiple instances.
5. Purge CDN/cache only for the exact entity/path after proving storage/backend already hold the new artifact.

Never append random query strings or wipe the entire CDN cache as a default fix; doing so hides publish bugs and causes load spikes.

## 11. Broken Images, Links, and Navigation After Publish

Builds may succeed while sub-pages or assets still break.

Check:

- `nav` points to files existing within `docs_dir`.
- Relative links resolve from the source page without escaping the docs root.
- Images are committed to the repository and paths preserve exact casing.
- No references point to developer-local absolute paths.
- Plugins/themes do not emit URLs tied to local hostnames.
- Reverse proxy base URLs/paths do not mangle static asset paths.
- Downloadable files are copied into the generated site.
- Browser does not block mixed content or cross-origin requests.

Example Markdown using relative paths:

```markdown
![Architecture diagram](assets/architecture.png)

[Deployment runbook](operations/runbook.md)
```

In the Network tab, filter by `Img`, `CSS`, `JS`, and `Doc` to spot 404/403 requests. Inspect the generated `site/` directory before blaming the publisher; if a file is missing from output, the bug lies in source/build/nav.

## 12. Required Observability and Logging

A TechDocs pipeline should record:

| Field | Meaning |
|---|---|
| `entity_ref` | Entity owning the documentation |
| `repository` / `source_location` | Documentation source |
| `branch` / `commit_sha` | Built revision |
| `build_id` | Pipeline/generator run |
| `generator_version` | TechDocs CLI, MkDocs, Python, and plugin versions |
| `build_status` / `build_duration` | Generation outcome and elapsed time |
| `publish_status` / `publisher_type` | Upload outcome and storage target |
| `artifact_timestamp` / `etag` | Trace of published artifact |
| `backend_instance` | Instance serving the request |
| `request_id` / `response_status` | Request correlation when users open docs |

Never put tokens, secrets, signed URLs, or sensitive content into metrics/logs. Avoid using `commit_sha`, request IDs, or unbounded `entityRef` values as metric labels if they cause high cardinality; those fields belong in structured logs/traces.

### 12.1. Suggested Alerts

- Builds fail on designated branches/releases.
- Publish fails or returns `AccessDenied`.
- Time from docs commit to successful publish exceeds thresholds.
- Production entity lacks fresh artifacts after consecutive publish runs.
- TechDocs backend 5xx/404 spikes.
- Backend cannot read storage or credentials near expiration.
- Published artifact carries an older commit SHA than the promoted revision.

"Docs stale" alerts must know the expected revision. If a repository had no documentation changes, do not alert simply because artifact timestamps are old.

## 13. Symptom-Based Runbooks

### A. Entity Does Not Display TechDocs

1. Confirm entity ingested cleanly in Catalog.
2. Check kind/namespace/name and `backstage.io/techdocs-ref`.
3. Confirm the frontend includes the TechDocs route/plugin.
4. Check Catalog location/repository permissions.
5. If entity looks right, move on to build/publish checks.

### B. Build Failed

1. Capture commit SHA, build ID, and full logs.
2. Reproduce using identical Python/MkDocs/plugin versions.
3. Inspect `mkdocs.yml`, `docs_dir`, `nav`, plugins, and relative paths.
4. Run `mkdocs build --strict --clean` or TechDocs CLI `generate`.
5. Fix source/dependencies and rerun on a test branch.
6. Publish only when output is freshly built and validation passes.

### C. Build Passed, Publish Failed

1. Verify output directory and `entityRef`.
2. Verify publisher type/storage config aligns between CLI and backend.
3. Inspect CI principal, IAM/RBAC, bucket/prefix, region, KMS, and network.
4. Test write permissions with the pipeline's identity in a test environment.
5. Republish the exact commit's artifact after fixing policies.

### D. Publish Passed, Portal Returns 404

1. Cross-check `entityRef` and storage prefix.
2. Verify the backend uses the right publisher, bucket/container, and region.
3. Check backend read permissions, network, TLS, and logs.
4. Compare backend replicas for config drift.
5. Verify entity objects/metadata exist in storage per publisher layout.

### E. Portal Serves Stale Content

1. Verify CI built the right new commit.
2. Verify publish targeted the right entity and completed after the build.
3. Check storage timestamp/ETag or artifact marker.
4. Check backend reads the right storage without holding stale cache.
5. Check browser/CDN caches and response headers.
6. Purge only the exact path if needed, after verifying storage/backend.

### F. Rollback

If a newly published artifact breaks rendering or navigation:

1. Preserve the broken artifact and build logs for investigation.
2. Republish the last verified artifact or revert the docs commit via the standard pipeline.
3. Never delete the shared bucket or prefix.
4. Confirm the backend serves the rolled-back artifact and browsers load cleanly.
5. Record the new commit/ETag and notify the entity owner.

## 14. Practice Exercise: Fixing Un-Updated TechDocs

Suppose `payments-api` recently merged changes to `docs/operations/runbook.md`, yet the portal continues displaying the old guide.

**Step 1 — Record.** Save `entityRef` `default/component/payments-api`, page URL, merge time, commit SHA, and a screenshot of the stale content.

**Step 2 — Check Catalog.** Confirm the entity points to repository `acme/payments-api`, annotation `backstage.io/techdocs-ref: dir: .`, and namespace `default`.

**Step 3 — Check CI.** Confirm the workflow triggered on `docs/**`; checked out the merged commit; `mkdocs.yml` sets `docs_dir: docs`; build output contains the new runbook content.

**Step 4 — Check Publish.** Confirm the publish job used the exact `entityRef`, right publisher type, and a role authorized to write the `payments-api` prefix. Match build ID/commit SHA with upload logs.

**Step 5 — Check Storage/Backend.** Verify the fresh artifact exists in the storage read by the production backend. If CI published to the staging bucket while production backend reads the production bucket, fix the environment mapping.

**Step 6 — Check Cache.** If the backend reads fresh content while browsers see stale content, inspect `ETag`, `Cache-Control`, CDN, and hard-reload. Purge the exact entity path if policy requires.

**Step 7 — Confirm Recovery.** Reopen the entity page, visit the runbook and related images, and match content against the new commit. Log a release record with `entityRef`, commit, build ID, publisher, and timestamp when users see the updated version.

## 15. Anti-Patterns to Avoid

- **Refreshing Catalog repeatedly to force builds:** Catalog refreshes metadata, not generators/publishers.
- **Watching only green builds:** a build does not prove publish or serving succeeded.
- **Using external builder without a publish pipeline:** the backend has no artifacts to serve.
- **Local publisher on multi-replica backends:** each instance sees a separate filesystem.
- **Sharing overly broad credentials:** enlarges blast radius if CI/backend is compromised.
- **Disabling TLS verification:** masks CA errors and introduces MITM risk.
- **Publishing wrong `entityRef`:** artifacts exist, yet the target entity cannot find them.
- **Publishing from old branches/commits:** overwrites fresh content.
- **Unserialized publishes:** slower old jobs finish later and overwrite new artifacts.
- **Purging entire buckets/CDNs:** disrupts other entities' docs and hides root causes.
- **Putting tokens in frontend/catalog metadata:** leaks credentials.
- **Testing only on Windows:** misses case-sensitive paths and Linux container differences.

## 16. TechDocs Acceptance Checklist

### Source and Catalog

- [ ] `EntityRef` is accurate and unique.
- [ ] `backstage.io/techdocs-ref` points to the right source directory.
- [ ] `mkdocs.yml`, `docs_dir`, `nav`, and asset paths are valid.
- [ ] `techdocs-core` and plugins/themes are pinned and installed properly.
- [ ] Repository/branch/commit are captured in build records.

### Build

- [ ] Local/CI builds use controlled dependency versions.
- [ ] `mkdocs build --strict --clean` or TechDocs CLI `generate` passes.
- [ ] Output directory is freshly generated with `index.html`/pages/assets.
- [ ] No warnings ignored regarding links, nav, or plugins.

### Publish and Storage

- [ ] Builder mode matches CI/backend architecture.
- [ ] Publisher type, bucket/container, region, and prefix match.
- [ ] CI identity holds only required write permissions; backend holds only required read permissions.
- [ ] Publish uses the exact `entityRef` and current build output.
- [ ] Concurrent publishes cannot overwrite newer artifacts with older ones.
- [ ] Artifact metadata/ETag/timestamp are traceable.

### Backend and Browser

- [ ] Backend reads fresh artifacts from the right storage.
- [ ] Backend replicas share identical config and network access.
- [ ] Entity page opens docs cleanly; links, images, CSS, and navigation return no 404s.
- [ ] Cache/CDN policy is appropriate; stale content is not held beyond intended TTLs.
- [ ] Rollback runbook and accountable owner are documented.

TechDocs is truly up to date only when the entire path from source to browser works seamlessly. Verify `entityRef` and source annotations first, reproduce builds with CI-identical dependencies, verify publish with the right identity, confirm the backend reads the new artifact, and only then address caches. Separating build, publish, and serving reveals the true cause, avoids over-privileging permissions or wiping shared storage, and ensures developers read documentation matching the released commit.
