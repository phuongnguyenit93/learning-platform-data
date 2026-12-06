# The Role of Docs-as-Code in Backstage

## 1. What is Docs-as-Code?

**Docs-as-code** (documentation managed like source code) is the practice of writing and maintaining technical documentation directly in the software repository. Content is typically written in Markdown, stored alongside source code, modified through Git, reviewed via pull requests, and released through automated pipelines.

Instead of leaving documentation scattered in a wiki disconnected from the service lifecycle, docs-as-code brings documentation into the same development workflow: whoever changes an API updates the API documentation; the team changing deployment procedures updates the runbook; templates for creating a new service pre-generate the documentation structure; CI validates and publishes documentation after changes are merged.

In the **DEVOPS_BACKSTAGE** module, Backstage combines Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service developer portal. Docs-as-code provides the content management workflow; **TechDocs** turns Markdown into a documentation site readable from the Catalog entity page. As a result, developers can find documentation for the right service and know which team is responsible for maintaining it.

## 2. Why should documentation live alongside source code?

Technical documentation often becomes outdated when updated in a system separate from the code. Docs-as-code reduces that gap by placing content changes in the same pull request as technical changes.

| Problem when documentation is separated | How docs-as-code solves it |
| --- | --- |
| API changes but documentation does not | A pull request can update the API contract and usage guide together |
| Unclear who is responsible | Repository has CODEOWNERS, review rules, and Catalog owner |
| Hard to know change history | Git stores commits, diffs, reviews, and approvers |
| No checks before publishing | CI can lint Markdown, check links, and build the site |
| Documentation not tied to the service | TechDocs links the site to a Catalog entity via an annotation |
| Each service formats docs differently | Software Templates pre-generate a shared structure and conventions |
| Users have to search across multiple wikis | The Backstage entity page displays documentation right next to metadata and ownership |

Docs-as-code does not mean every document in the organization must sit next to source code. General onboarding documentation, enterprise-wide architecture, or shared policies can belong in a separate repository. What matters is still having a source of truth, an owner, a review process, and links to the subject the documentation describes.

## 3. What is TechDocs and its role in Backstage?

TechDocs is the built-in docs-as-code solution in Backstage. Engineers write content in Markdown and configure MkDocs; TechDocs generates a static documentation site for users to read directly inside Backstage.

TechDocs provides these key capabilities:

- Find and read technical documentation from the entity page in Software Catalog.
- Generate a documentation site for a Component or a standalone documentation entity.
- Use MkDocs and the `techdocs-core` plugin to provide navigation, search, and a reading interface.
- Build the site in the backend or in CI/CD depending on the build architecture.
- Store static output on the filesystem or supported cloud object storage.
- Extend the experience using TechDocs Addons and appropriate extensions.

TechDocs is not a place to edit Markdown directly. Writers edit source in the repository, review through Git, and run build/publish; Backstage displays the generated result. This gives documentation a history and control workflow similar to source code.

## 4. Components of a TechDocs documentation set

A basic structure in a Component's repository:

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

| Component | Role |
| --- | --- |
| `catalog-info.yaml` | Defines the entity and the annotation pointing to the TechDocs source |
| `mkdocs.yml` | Declares site name, description, navigation, theme, and plugins used |
| `docs/` | Contains Markdown and image/file assets for the documentation |
| `docs/index.md` | Default entry page of the documentation site |
| `techdocs-core` | MkDocs plugin that adds integration capabilities with TechDocs |

The folder name `docs` is a common convention, not mandatory. You can change `docs_dir` in the MkDocs configuration, but you must ensure the paths in `nav` and the source annotation match.

## 5. Connecting a Catalog entity to documentation via annotation

TechDocs needs to know where the source documentation is located. The entity descriptor uses the `backstage.io/techdocs-ref` annotation to specify the source.

Example when documentation sits alongside `catalog-info.yaml`:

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
  system: system:default/commerce-platform
```

`dir:.` means TechDocs pulls content from the directory containing `catalog-info.yaml`. Therefore, `mkdocs.yml` and the docs folder are typically siblings of the Catalog descriptor file.

If documentation is in a subdirectory, you can use e.g. `dir:./documentation`. If the source is provided via URL, you can use the `url:<URL>` form according to the reader/provider type supported by Backstage. Ensure the backend has read access to that source and the URL points to the actual documentation content.

This annotation only specifies the source location. It does not generate documentation on its own, guarantee a successful build, or grant repository read permissions. You need a valid `mkdocs.yml`, Markdown content, and build/publish process.

## 6. MkDocs configuration and navigation

`mkdocs.yml` declares how MkDocs builds the site. Minimal example:

```yaml
site_name: Payments API
site_description: Development and operations documentation for Payments API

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

Navigation determines the order and structure of the table of contents on the site. Every path in `nav` must point to a file located inside `docs_dir`. If you add a Markdown file without updating navigation, the content may not appear in the menu as expected.

TechDocs currently adds `techdocs-core` automatically to the MkDocs configuration if not already present, unless backend configuration disables this behavior. Even so, explicitly declaring the plugin in the repository helps readers understand what build environment the docs require and makes configuration easier to control.

Do not add arbitrary MkDocs plugins without reviewing security. Plugins execute during documentation builds and can run code or make network calls. TechDocs checks a plugin/extension allowlist; only expand the allowlist for plugins that have been evaluated.

## 7. The docs-as-code workflow through Git

A documentation change should go through a workflow similar to a source code change:

```mermaid
flowchart TD
    A[Developer edits Markdown] --> B[Commit to branch]
    B --> C[Pull request]
    C --> D[Review by owner / CODEOWNERS]
    D --> E[CI lints and builds TechDocs]
    E --> F{Checks pass?}
    F -- No --> B
    F -- Yes --> G[Merge to main branch]
    G --> H[CI generates static site]
    H --> I[Publish to storage]
    I --> J[TechDocs backend reads site]
    J --> K[Displayed in Backstage]
```

Typical steps include:

1. Developer edits Markdown, images, navigation, or code examples in the repository.
2. Open a pull request to review content alongside related technical changes.
3. CODEOWNERS or the owner team verifies the accuracy and operability of the guide.
4. CI checks Markdown, links, MkDocs structure, and builds the documentation.
5. After merge, the pipeline generates the static site and publishes it to storage.
6. TechDocs Reader fetches the site from `techdocs-backend` to display it on the entity page.

The key point is that documentation can be reviewed alongside code. For example, a pull request that changes an API endpoint should update API usage, authentication requirements, and request/response examples; reviewers can catch out-of-date documentation before the change is merged.

## 8. Local build and external build in TechDocs

TechDocs has two primary builder strategies:

| Configuration | How it works | When appropriate |
| --- | --- | --- |
| `builder: local` | `techdocs-backend` builds the docs when a user opens the site, publishes the output, and serves the content | Local development, experimentation, or simple setups |
| `builder: external` | Backstage only reads the static site already generated and published by an external process, usually CI/CD | Production, multiple repositories, or environments requiring independent builds |

Basic configuration to get started:

```yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
```

In this configuration:

- The backend is responsible for preparing the source, running the generator, and publishing the output.
- `runIn: docker` runs MkDocs inside the TechDocs container.
- `publisher.type: local` stores the site on the backend's filesystem.

This is an easy way to experiment, but building on documentation read requests can increase load and latency on the Backstage backend. For production, Backstage documentation recommends building in CI/CD and having the backend serve published content.

## 9. Recommended production architecture

In the production architecture, each repository has a pipeline that builds documentation after the source is updated. Static output is stored in cloud object storage; `techdocs-backend` reads files from storage and returns them to TechDocs Reader.

```mermaid
flowchart LR
    GIT[Git repository<br/>docs + mkdocs.yml] --> CI[CI/CD pipeline]
    CI --> GEN[TechDocs CLI / MkDocs generator]
    GEN --> OUT[Static site<br/>HTML / CSS / images / metadata]
    OUT --> STORE[(S3 / GCS / Azure Blob)]
    UI[Backstage TechDocs Reader] --> BE[techdocs-backend]
    BE --> STORE
    BE --> UI
```

Backend configuration switches to external builder:

```yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
```

The example above only shows the builder strategy and publisher type. You must configure bucket, region, authentication, and storage options according to the actual provider in `app-config.yaml`; do not use the abbreviated example as-is for a complete production configuration.

Benefits of external builds:

- Building documentation does not consume CPU/RAM on the Backstage backend.
- CI can validate documentation before publishing.
- Build workers can scale independently by repository count.
- Static output is stored in durable storage shared across multiple backend instances.
- Backstage focuses on reading and serving content.

In return, you must operate the pipeline, storage, access permissions, and documentation version cleanup process. If storage is far from the backend, caching may be needed to reduce latency.

## 10. Generator and documentation engine

TechDocs separates the builder from the generator. The builder decides **where** documentation is built; the generator decides **which tool** converts source into a site.

Common generator options:

| Configuration | Meaning |
| --- | --- |
| `techdocs.generator.runIn: docker` | Run the generator inside a Docker container |
| `techdocs.generator.runIn: local` | Run the generator from the locally installed environment |
| `techdocs.generator.dockerImage` | Specify a custom generator image when running with Docker |
| `techdocs.generator.defaultEngine` | Select the default engine if the entity does not declare an engine |

MkDocs is the default engine, integrated with `mkdocs-techdocs-core`. Backstage documentation also currently describes the Zensical engine as experimental, installed via a separate module. An entity can select an engine with the `backstage.io/techdocs-engine` annotation; if absent, the backend uses `techdocs.generator.defaultEngine`, then falls back to MkDocs.

Example selecting an engine on an entity:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
```

Do not select an engine just because the configuration accepts an engine name. The corresponding generator must be installed and registered; otherwise, the build will fail. When using an experimental engine, check support and compatibility before adopting it organization-wide.

## 11. Publisher and static site storage

The publisher determines where generated output is stored and where the TechDocs backend reads it back from. Commonly supported publishers include:

| Publisher type | Storage location |
| --- | --- |
| `local` | Filesystem of the Backstage/TechDocs backend |
| `awsS3` | Amazon S3 bucket |
| `googleGcs` | Google Cloud Storage bucket |
| `azureBlobStorage` | Azure Blob Storage |

With the local publisher, output is typically located in the TechDocs backend's static directory or a path specified by `techdocs.publisher.local.publishDirectory`. Local storage is suitable for experimentation or a single simple backend; when running multiple instances, shared storage or an appropriate external publisher is needed so instances read the same data.

With cloud storage, you must configure the bucket/container and credentials. Prefer cloud platform workload identity/roles or short-lived credentials whenever possible; avoid storing long-lived access keys in source repositories. The TechDocs backend should have read access to the site, the CI publisher should have write access to the site, and you should not make buckets public just so Backstage can display documentation.

## 12. CI/CD to generate and publish TechDocs

In the external architecture, the pipeline typically performs three tasks: checkout source, generate site, and publish output.

Example general commands:

```bash
# Install the CLI and corresponding engine/plugin in the CI image
npm install --global @techdocs/cli
pip install 'mkdocs-techdocs-core==1.*'

# Generate static site from the current repository
techdocs-cli generate --no-docker --source-dir . --output-dir ./site

# Publish output to configured storage
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
```

This is an example for S3; publisher type, storage name, and credential environment variables must match the storage provider. Check the `techdocs-cli` reference for the version in use to confirm supported options. `generate` produces static output and a content hash; `--skip-if-unchanged` skips uploading if the content has not changed.

A GitHub Actions workflow can run when documentation or MkDocs config changes:

```yaml
name: Publish TechDocs

on:
  push:
    branches: [main]
    paths:
      - 'docs/**'
      - 'mkdocs.yml'
      - 'catalog-info.yaml'

jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      - uses: actions/checkout@v4

      - name: Install TechDocs tools
        run: |
          npm install --global @techdocs/cli
          pip install 'mkdocs-techdocs-core==1.*'

      - name: Generate documentation
        run: techdocs-cli generate --no-docker --source-dir . --output-dir ./site

      - name: Authenticate to cloud storage
        run: echo 'Configure the cloud provider workload identity here'

      - name: Publish documentation
        run: |
          techdocs-cli publish \
            --publisher-type awsS3 \
            --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
            --entity default/Component/payments-api \
            --directory ./site \
            --skip-if-unchanged
```

The workflow above is an illustrative skeleton. The authentication step must be replaced with an action/OIDC flow suited to the actual cloud account and bucket; do not use `echo` in place of real authentication. With multiple repositories, derive the entity reference from controlled metadata/pipeline inputs instead of hardcoding the same entity for every workflow.

## 13. Adding TechDocs to Software Templates

Software Templates should pre-generate documentation so every new service has a consistent starting point. The skeleton can contain:

```text
template-skeleton/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── architecture.md
    ├── development.md
    └── operations.md
```

Descriptor rendered from the template:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.name }}
  description: ${{ values.description }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
```

The template can also create `mkdocs.yml` with `site_name`, `site_description`, and default navigation. Once the repository is published and the Component is registered in the Catalog, TechDocs can fetch the source via the annotation.

For documentation to actually appear in Backstage, the instance needs the TechDocs frontend/backend and an appropriate builder/publisher strategy. The template only creates source files; it does not by itself ensure CI publish or storage is ready.

## 14. Displaying documentation on the entity page

When an entity has the `backstage.io/techdocs-ref` annotation and the site has been built/published, the TechDocs plugin displays the content attached to that entity. Users can open the Docs tab or TechDocs route from the Component page depending on how the frontend app is configured.

Benefits of attaching documentation to an entity:

- Users find documentation directly from the Component instead of remembering a wiki URL.
- Ownership in the Catalog helps identify the team responsible for fixing content.
- Repository, runbooks, and documentation sit side-by-side on the developer portal.
- Software Templates can generate standardized documentation and navigation right when a service is initialized.
- Search can index TechDocs content according to Backstage Search configuration.

An entity with an annotation but no published site yet may show a no-documentation state or a loading error. Check build/publish and storage before changing frontend routes.

## 15. Ownership, review, and documentation quality

Docs-as-code is only effective when maintenance responsibilities are clear. Owners should be defined for each type of documentation:

| Content | Suggested owner | Required review |
| --- | --- | --- |
| Getting started/development | Team owning the Component | Developer on the team |
| Architecture/design decisions | Service owner/architect | Reviewer who understands the system and dependencies |
| API usage/contract | API owner | Consumer or API reviewer |
| Deployment/runbook | Operations team/service owner | On-call operator or SRE |
| Security procedures | Security owner | Security reviewer |
| Shared platform standards | Platform Team | Impacted teams |

You can use `CODEOWNERS` to require reviews by docs folder, branch protection to enforce CI checks, and PR templates to ask whether code changes require documentation updates.

A content review checklist should ask:

- Is the guide still accurate for the current code/config version?
- Can commands be copy/pasted and run in the described environment?
- Are prerequisites, required permissions, and how to verify results clearly stated?
- Do internal/external links still work?
- Does it contain any tokens, passwords, private keys, or sensitive data?
- Are the owner and last verification time clear?

Do not treat a successful Markdown build as proof that documentation is accurate. CI checks structure and links; reviewers are responsible for verifying content and operability.

## 16. Security in the TechDocs pipeline

TechDocs builds content from repositories, which can execute MkDocs plugins and extensions. Treat documentation and build configuration as inputs that affect the backend/CI.

- Do not place secrets in Markdown, `mkdocs.yml`, `catalog-info.yaml`, or committed images.
- Do not leak SCM/storage credentials into the output site or logs.
- Only allow MkDocs plugins/extensions that have been evaluated; build plugins can execute code or make network calls.
- Keep `techdocs.generator.mkdocs.dangerouslyAllowAdditionalPlugins` and `dangerouslyAllow*` options minimal; only expand the allowlist after reviewing plugins and configs.
- Use isolated CI runners with least privilege; do not grant broad production permissions to a pipeline that only needs to publish docs.
- Restrict bucket write access to the CI identity and bucket read access to the TechDocs backend; do not open public storage if unnecessary.
- Ensure symlinks in the source tree do not point outside the repository tree; TechDocs rejects builds when symlinks escape the source tree.
- Use TLS and control network access when the backend reads repositories or cloud storage.
- If documentation has sensitive internal content, control access to both the source repository, storage, and Backstage; do not assume TechDocs automatically provides per-file ACLs.

Backstage TechDocs Reader strips JavaScript from static output before displaying it for security reasons. Therefore, do not design documentation around arbitrary custom JavaScript in published pages.

## 17. Preview, troubleshooting, and operations

You can preview documentation during local development using the TechDocs CLI:

```bash
cd /path/to/repository
npx @techdocs/cli serve
```

The CLI supports live-reload preview to check Markdown and navigation while writing. For build/publish errors, check layer by layer:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Docs not visible on entity | Missing annotation or TechDocs frontend not configured | Check `backstage.io/techdocs-ref` and plugins |
| Build cannot find source | `dir:` or URL reader points to wrong target | Verify annotation and SCM read permissions |
| `mkdocs.yml` not found | File is in the wrong directory relative to `techdocs-ref` | Place next to descriptor or fix source path |
| Navigation missing pages | `nav` does not reference the file or path is wrong | Check `mkdocs.yml` and `docs_dir` |
| Plugin stripped from build | Plugin is not in the allowlist | Use a supported plugin or review to expand allowlist |
| Build fails due to symlink | Symlink points outside the source tree | Fix symlink so target stays inside the repository |
| CI publish succeeds but Backstage cannot read | Publisher/backend use different bucket or entity reference | Check `--entity`, storage name, region, and publisher config |
| Backend cannot find site | Not published yet or publisher path mismatch | Check output site and storage object path |
| Stale docs after merge | Pipeline didn't run on path filter or published wrong entity | Check workflow triggers, branch, and entity identity |
| Slow page load | Storage far from backend or missing cache | Check latency and configure appropriate caching |

An effective investigation order is: **source repository → annotation → MkDocs config → generator/build log → publisher/storage → TechDocs backend → frontend entity page**. This lets you pinpoint whether the failure is in content, build, publish, or display.

## 18. Hands-on lab

Integrate TechDocs for a `payments-api` Component in a test Backstage environment:

1. Add `docs/index.md`, `docs/architecture.md`, and `docs/operations.md` to the repository.
2. Create `mkdocs.yml` with `site_name`, navigation, and `techdocs-core`.
3. Add the `backstage.io/techdocs-ref: dir:.` annotation to `catalog-info.yaml`.
4. Confirm `spec.owner` points to an existing Group in the Catalog.
5. Run `npx @techdocs/cli serve` to preview content and navigation.
6. Check links, images, code blocks, and ensure content contains no secrets.
7. Try the basic configuration with `builder: local` in the development environment.
8. Set up CI to run `techdocs-cli generate` and publish to test storage.
9. Switch the backend to `builder: external` and verify TechDocs Reader loads the published site.
10. Add the docs structure to a Software Template so new Components have default documentation.
11. Open the entity page in Backstage, verify the Docs tab and owner link.
12. Create a controlled error (wrong nav or missing file), observe the CI/build error, then restore it.

Result recording table:

| Item | Result to verify | Notes |
| --- | --- | --- |
| Source | `docs/`, `mkdocs.yml`, `catalog-info.yaml` in correct locations | ... |
| Catalog annotation | `backstage.io/techdocs-ref` points to correct source | ... |
| MkDocs | Navigation and `techdocs-core` valid | ... |
| Local preview | CLI serve displays content properly | ... |
| CI generation | Pipeline builds successfully | ... |
| Publisher | Static site written to storage under correct entity | ... |
| External builder | Backend can read published site | ... |
| Entity page | Docs tab displays content properly | ... |
| Governance | Owner/review/checks defined | ... |

## 19. Checklist and completion criteria

Before putting TechDocs into production for a Component, confirm:

- [ ] Documentation is managed in a repository with a clear source of truth and owner.
- [ ] Documentation changes go through Git review/pull requests like code changes.
- [ ] Repository has `mkdocs.yml` and a docs directory with `index.md`.
- [ ] Navigation points to existing files and site structure is easy to navigate.
- [ ] `techdocs-core` is installed/added per generator configuration.
- [ ] Catalog entity has a valid `backstage.io/techdocs-ref` annotation.
- [ ] Owner metadata points to a valid User/Group.
- [ ] Builder strategy is chosen appropriately: local for testing, external/CI for production.
- [ ] Generator/engine is installed and compatible with the MkDocs configuration.
- [ ] Publisher storage is configured and backend/CI have appropriate permissions.
- [ ] CI builds/publishes the correct entity reference and triggers when docs change.
- [ ] MkDocs plugins/extensions are reviewed; allowlist is not expanded arbitrarily.
- [ ] No secrets exist in source, logs, or static output.
- [ ] Symlinks do not escape the source tree.
- [ ] TechDocs Reader displays documentation from the entity page and content is searchable/readable.
- [ ] Processes exist for review, updates, preview, and handling stale documentation.

Learners complete the topic **TechDocs — The Role of Docs-as-Code in Backstage** when they can explain docs-as-code, the structure of `docs/` and `mkdocs.yml`, linking entities with `backstage.io/techdocs-ref`, distinguishing local/external builders, setting up CI to publish static sites, and surfacing documentation on the entity page. This is the foundation for **DEVOPS_BACKSTAGE** to turn technical documentation into an owned, reviewed, and discoverable part of the software development lifecycle.

## References

- [Backstage — TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Backstage — Getting Started with TechDocs](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — Documentation Engines](https://backstage.io/docs/features/techdocs/engines/)
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/)
