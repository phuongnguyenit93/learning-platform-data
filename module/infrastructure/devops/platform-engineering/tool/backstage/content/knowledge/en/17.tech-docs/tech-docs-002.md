# Connecting an Entity to Documentation with techdocs-ref

## 1. Lesson objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** to create a self-service developer experience. Software Catalog describes Components, APIs, Resources, Systems, Domains, Users, and Groups; TechDocs provides technical documentation attached to those entities.

The `backstage.io/techdocs-ref` annotation tells TechDocs where to fetch the source documentation for an entity. When declared properly, developers can open documentation directly from the Component's Catalog page, reading development guides, architecture, APIs, operations, and runbooks without having to hunt for files in the repository.

This lesson focuses on:

- Understanding the role of `backstage.io/techdocs-ref` in the entity descriptor.
- Choosing the right `dir:` or `url:` value based on documentation location.
- Organizing the repository, `mkdocs.yml`, and documentation directory.
- Configuring the TechDocs builder, generator, and publisher.
- Connecting TechDocs with monorepos, standalone documentation, and Software Templates.
- Distinguishing `techdocs-ref` from documentation reference annotations of other entities.
- Validating, securing, and troubleshooting when TechDocs does not display.

## 2. How does TechDocs connect to Software Catalog?

TechDocs does not guess which documentation belongs to a Component. The Catalog entity must declare an annotation under `metadata.annotations`. For example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  title: Payments API
  description: Payment transaction processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
~~~

The value `dir:.` indicates that the source documentation resides in the same directory as the `catalog-info.yaml` file. TechDocs uses this reference to locate `mkdocs.yml` and the documentation files, then builds or reads the published site depending on the configuration.

General flow:

~~~mermaid
flowchart TD
  Entity["Catalog entity<br/>catalog-info.yaml"]
  Ref["backstage.io/techdocs-ref"]
  Prepare["Prepare source<br/>read repository / directory"]
  MkDocs["mkdocs.yml + docs/"]
  Build{"TechDocs builder"}
  Local["Local builder<br/>TechDocs backend build"]
  CI["External builder<br/>CI/CD build + publish"]
  Storage["TechDocs publisher storage"]
  Reader["TechDocs reader in Backstage"]
  Entity --> Ref --> Prepare --> MkDocs --> Build
  Build -->|local| Local --> Storage
  Build -->|external| CI --> Storage
  Storage --> Reader
~~~

The annotation only identifies the source reference. For documentation to appear, the application still needs TechDocs frontend/backend installed and configured, an appropriate build/publish configuration, and valid documentation.

## 3. Recommended repository structure

TechDocs follows the **Docs Like Code** philosophy: documentation is written, reviewed, versioned, and released alongside the software source code. For most Components, place `catalog-info.yaml`, `mkdocs.yml`, and the documentation directory in the same folder:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── development.md
│   └── operations/
│       ├── deployment.md
│       └── runbook.md
├── src/
└── tests/
~~~

With this structure:

- `catalog-info.yaml` defines the entity and the TechDocs annotation.
- `mkdocs.yml` defines the site name, navigation, theme, and plugins.
- `docs/` contains the Markdown converted into the documentation website.
- `src/` and `tests/` contain the Component's source code and tests.

The `docs/index.md` file is the minimal starting page. Documentation can be divided by task so readers can quickly find the appropriate guide:

| Document | Recommended content |
| --- | --- |
| Overview | Purpose, scope, owner, dependencies, and status |
| Architecture | Diagrams, components, data flow, and design decisions |
| Development | Local setup, build, test, debug, and coding conventions |
| API | How to call the API, authentication, contracts, and examples |
| Deployment | Release process, environment configuration, and rollback |
| Operations | Dashboards, alerts, troubleshooting, incidents, and runbooks |

Not every Component needs all of these pages. Create navigation that reflects how developers use the software and maintain content alongside the code.

## 4. Declaring `backstage.io/techdocs-ref`

The annotation has two common reference forms:

- `dir:` — source documentation resides in a directory fetched alongside the location containing the entity descriptor.
- `url:` — source documentation is read from a URL of a supported source code management system.

### 4.1. `dir:.` — documentation in the same directory as the descriptor

This is the recommended approach in most cases:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

TechDocs looks for `mkdocs.yml` at the same level as `catalog-info.yaml`; documentation content usually lives in `docs/` per the MkDocs configuration.

### 4.2. `dir:./sub-folder` — documentation in a subdirectory

If a repository wants to keep the root clean or houses multiple software projects in a monorepo, documentation can be placed in a subdirectory:

~~~text
platform/
├── catalog-info.yaml
└── service-docs/
    ├── mkdocs.yml
    └── docs/
        └── index.md
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./service-docs
~~~

The specified directory must contain the MkDocs configuration file and the docs source according to the site configuration. Relative paths are resolved from the entity descriptor/location via the Catalog and TechDocs URL Reader mechanism; verify against the actual repository structure.

### 4.3. `url:` — documentation in another repository or location

If documentation is not co-located with `catalog-info.yaml`, use a URL reference. The URL structure depends on the SCM provider:

| SCM | Example URL reference |
| --- | --- |
| GitHub | `url:https://github.com/acme/platform-docs/tree/main/payments/` |
| GitLab | `url:https://gitlab.example.com/acme/platform-docs` |
| Bitbucket | `url:https://bitbucket.example.com/PLAT/platform-docs/src/main/payments/` |
| Azure DevOps | `url:https://dev.azure.com/acme/Commerce/_git/platform-docs` |

Example in descriptor:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: url:https://github.com/acme/platform-docs/tree/main/payments/
~~~

For a subdirectory within a repository, keep a trailing `/` in the URL so relative paths resolve consistently. The actual URL structure must match the host and format supported by the URL Reader/provider.

### 4.4. Choosing the appropriate reference

| Scenario | Recommended reference |
| --- | --- |
| Docs share root with `catalog-info.yaml` | `dir:.` |
| Docs reside in a subdirectory next to the descriptor | `dir:./sub-folder` |
| Docs are managed in another repository | `url:<SCM source URL>` |
| A Component in a monorepo has its own docs folder | `dir:./path/to/component-docs` if the descriptor and URL Reader at that location support that path |
| Standalone documentation site not tied to Component source code | Create a dedicated documentation entity and declare the reference on that entity |

Do not use the URL of a rendered TechDocs page as `techdocs-ref`. This reference points to the **source documentation**, not the published website URL.

### 4.5. Private repositories and source read permissions

The annotation does not contain credentials and does not grant repository read permissions. If the source resides in a private repository:

- With the local builder, the TechDocs backend needs to read the source via the SCM integration/URL Reader configured in Backstage.
- With the external builder, the CI runner needs permission to check out/read the repository.
- With the publisher, the CI runner needs write permission to storage; the TechDocs backend needs read permission for the published site.

These three permissions can belong to three different principals/runtimes. Never embed PATs, app private keys, or tokens into `techdocs-ref`, repository URLs, or `mkdocs.yml`. Use SCM integrations and the CI/runtime secret manager.

## 5. Creating `mkdocs.yml` and docs content

Minimal MkDocs configuration example:

~~~yaml
site_name: Payments API
site_description: Development and operations documentation for Payments API
nav:
  - Overview: index.md
  - Architecture: architecture.md
  - Development: development.md
  - Operations:
      - Deployment: operations/deployment.md
      - Runbook: operations/runbook.md
plugins:
  - techdocs-core
~~~

Example `docs/index.md`:

~~~markdown
# Payments API

Payments API receives and processes payment transactions for the Commerce platform.

## Getting Started

- Read the [architecture](architecture.md).
- Follow the [development guide](development.md).
- Check the [runbook](operations/runbook.md) during operations.
~~~

Notes:

- Paths in `nav` are relative to MkDocs's `docs_dir` documentation directory.
- `docs_dir` defaults to `docs`; if renamed, update `mkdocs.yml`.
- The `techdocs-core` plugin provides configurations/extensions suitable for TechDocs.
- Themes and Markdown extensions allowed by TechDocs may be used.
- When using additional plugins or extensions, check the TechDocs allowlist/sanitizer and generator configuration.

TechDocs can automatically add `techdocs-core` if missing under default settings, but declaring it explicitly in `mkdocs.yml` keeps the repository clear and consistent.

## 6. Configuring TechDocs backend: builder, generator, and publisher

Three key settings:

| Component | Responsibility | Common values |
| --- | --- | --- |
| `techdocs.builder` | Determines where documentation is built | `local`, `external` |
| `techdocs.generator` | Build tool/environment | MkDocs, Docker or local runtime |
| `techdocs.publisher` | Where the built site is stored | Local filesystem, GCS, S3, Azure Blob Storage |

Commonly supported publisher types include `local`, `googleGcs`, `awsS3`, and `azureBlobStorage`. Choose storage accessible from both the CI runner (when using external builder) and the TechDocs backend; read/write permissions must be granted to the right runtime.

### 6.1. Basic setup: backend builds documentation

Example:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

When a user opens a TechDocs page, the backend can fetch the source via `techdocs-ref`, run the generator, publish the result, and serve the documentation page. This configuration is convenient for initial development or testing.

If Backstage runs in a container, a Docker-based generator may create a Docker-in-Docker situation. Consider `generator.runIn: local` if the runtime already has MkDocs and its corresponding dependencies installed.

### 6.2. Recommended setup: CI/CD build and publish

In production environments, the recommended deployment is to build documentation in the repository's CI/CD and publish the site to external storage. Backstage reads the published site and acts as the server/display layer.

Example backend configuration:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

This example only illustrates the publisher structure; credentials, bucket, encryption, endpoint, and IAM permissions must follow your organization's AWS environment. For GCS or Azure Blob Storage, use the corresponding publisher per the documentation.

In the external model:

- CI/CD prepares the source, runs TechDocs CLI/generator, and publishes the site.
- The TechDocs backend does not build documentation itself when users open a page.
- `backstage.io/techdocs-ref` should still be present in the descriptor to indicate the entity has TechDocs and retain source information for appropriate build flows.
- With the default external builder, the backend does not use this annotation value to download source and build at page-load time; CI/CD is responsible for preparing source, building, and publishing.
- If the pipeline has not published the site yet, the TechDocs page may fail to find documentation in storage.

### 6.3. Comparing Basic and Recommended

| Criterion | Basic/local builder | Recommended/external builder |
| --- | --- | --- |
| Build location | TechDocs backend | Repository CI/CD |
| Build timing | When backend processes request/refresh per TechDocs mechanism | Per pipeline, commit, or trigger |
| Build resources | Loaded onto Backstage backend/runtime | Distributed across CI runners |
| Storage | Can be local for testing | Usually shared external storage |
| Scalability | Suitable for small scale/dev | Suitable for production and many repositories |
| Update responsibility | Backend performs the build | Repository owner maintains the pipeline |

Do not switch to `builder: external` before repository pipelines have published sites and the backend is configured to read from the right storage.

## 7. Integrating TechDocs into a Software Template

A good Software Template should pre-generate the TechDocs structure so a new Component has documentation from day one.

Skeleton:

~~~text
template-skeleton/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
~~~

`catalog-info.yaml`:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.component_id }}
  title: ${{ values.title }}
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

`mkdocs.yml`:

~~~yaml
site_name: ${{ values.title }}
site_description: Technical documentation for ${{ values.component_id }}
nav:
  - Overview: index.md
  - Development: development.md
  - Operations: operations.md
plugins:
  - techdocs-core
~~~

`docs/index.md`:

~~~markdown
# ${{ values.title }}

Documentation for Component ${{ values.component_id }}.

## Getting Started

Describe purpose, how to run locally, and where to find support.
~~~

The template should pass consistent values into the skeleton and validate fields such as component ID, title, and owner. After publishing the repository and registering the entity, TechDocs can find the source based on `dir:.`.

If the organization uses the external builder, the template must also create or reference the TechDocs publish pipeline. Creating `mkdocs.yml` and the annotation alone is not enough to get a site into external storage.

## 8. Standalone documentation and sharing a parent entity's documentation

### 8.1. Standalone documentation entity

Not every documentation set belongs to a Component with its own source code. For example, onboarding guides, platform standards, or shared process guides can be modeled as a documentation entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: platform-onboarding
  namespace: default
  title: Platform Onboarding
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: documentation
  lifecycle: production
  owner: group:default/platform-engineering
~~~

The documentation repository still needs `mkdocs.yml` and a docs folder. Register the entity in the Catalog so users can find the documentation as a standalone item.

### 8.2. Using another entity's TechDocs

A child entity can point to a parent entity's TechDocs documentation via the `backstage.io/techdocs-entity` annotation. For example, several Components in a System may want to share architecture documentation managed by the System:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: commerce-platform
  namespace: commerce
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  owner: group:commerce/platform-team
~~~

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: commerce
  annotations:
    backstage.io/techdocs-entity: system:commerce/commerce-platform
spec:
  type: service
  lifecycle: production
  owner: group:commerce/payments-team
  system: system:commerce/commerce-platform
~~~

Here `techdocs-entity` points to the entity that owns the TechDocs site. It differs from `techdocs-ref`, which specifies the documentation source to build for the entity itself. Use this approach when you want multiple entities to share one documentation set with a clear owner and lifecycle.

### 8.3. Deep linking to a page inside TechDocs

The `backstage.io/techdocs-entity-path` annotation can be used alongside `techdocs-entity` to open directly to a specific documentation path on the referenced entity. This is useful when a child Component wants to take users straight to the relevant section in the parent System's site.

Example:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:commerce/commerce-platform
    backstage.io/techdocs-entity-path: /payments/overview
~~~

The path must match the published site structure. Verify deep-link behavior with the TechDocs frontend version in use.

## 9. Repository link and edit documentation button

TechDocs can display links for users to open the source or propose documentation edits, depending on the SCM provider and configuration. In `mkdocs.yml`, you can declare:

~~~yaml
repo_url: https://github.com/acme/payments-api
edit_uri: edit/main/docs/
~~~

`repo_url` points to the repository; `edit_uri` specifies the edit path matching the SCM structure and branch. Verify the actual edit URL with your provider, branch protection, and user permissions.

For SCM hosts not among the automatically recognized providers, you may need to configure the corresponding integration in `app-config.yaml`. Do not put tokens or credentials into `repo_url` / `edit_uri`.

## 10. TechDocs security and content controls

TechDocs renders documentation into web content. Markdown source and MkDocs configuration must be reviewed like code:

- Do not commit passwords, tokens, private keys, or sensitive production data into docs.
- Control who has read access to the repository and TechDocs storage.
- Review additional MkDocs plugins/extensions before adding them to the generator.
- Only allow iframes from trusted hosts via sanitizer configuration when genuinely needed.
- Do not relax the HTML sanitizer or allowed URI protocols just to make a page render.
- Do not include admin URLs or sensitive operations in documentation without describing the required permissions.
- Separate public/internal/restricted content according to source authorization capabilities and Backstage architecture; do not assume hiding a tab acts as a data protection mechanism.

TechDocs uses HTML sanitization to reduce XSS risk. If allowing additional iframes, custom elements, or URI protocols, restrict the allowlist to necessary hosts/tags/attributes and evaluate the content source.

Example allowing iframes only from an organization-approved host:

~~~yaml
techdocs:
  sanitizer:
    allowedIframeHosts:
      - diagrams.example.com
~~~

TechDocs uses DOMPurify to sanitize HTML before display. Do not broaden `allowedIframeHosts`, custom elements, or URI protocols to wildcards; only add hosts/protocols truly needed for documentation.

## 11. Verifying and diagnosing TechDocs

### Ordered checklist

1. Has the entity been ingested by the Catalog and does it have the right kind/namespace/name?
2. Is the `backstage.io/techdocs-ref` annotation under `metadata.annotations`?
3. Does the `dir:`/`url:` value point to the directory containing `mkdocs.yml`?
4. Is the source location accessible from the backend/CI runner?
5. Are `mkdocs.yml` and at least one Markdown page present?
6. Are navigation paths and `docs_dir` correct?
7. Does the generator have the necessary engine/plugins installed?
8. Is the builder `local` or `external`; has the pipeline published yet?
9. Does the publisher have read/write storage permissions and the correct entity path?
10. Is the TechDocs frontend reader installed and configured?

### Common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No Docs tab | Missing annotation, TechDocs frontend not installed, or entity not refreshed | Check entity metadata and frontend plugin |
| Source not found | Wrong `dir:`/`url:`, path, or SCM permissions | Check descriptor location, host, branch, and SCM integration |
| `mkdocs.yml` not found | Reference points to the wrong directory | Point reference to the directory containing the MkDocs config |
| Build fails | MkDocs YAML, Markdown, plugin, or extension error | Check generator logs and verify configuration |
| Link in navigation returns 404 | Wrong path or file does not exist | Cross-check `nav` with files in `docs_dir` |
| Blank page with external builder | CI has not published or wrong publisher/storage | Check pipeline, bucket/object path, and permissions |
| Local builder fails inside container | Generator needs Docker but runtime does not support it | Configure local generator or provide appropriate Docker runtime |
| Documentation not updating | Site has not been rebuilt/republished or cache not refreshed | Check commits, pipeline, and storage metadata |
| Child entity not using parent entity's docs | `techdocs-entity` wrong reference or parent entity has no site | Check entity ref, namespace, and parent entity's TechDocs site |
| Wrong edit link | `repo_url` or `edit_uri` does not match SCM/branch | Update MkDocs config and verify the link |

### Generating and publishing with TechDocs CLI

In a pipeline, TechDocs CLI can be used to generate and publish sites per the organization's deployment guide. A conceptual flow:

~~~sh
techdocs-cli generate --no-docker --source-dir . --output-dir ./site
techdocs-cli publish --publisher-type awsS3 --storage-name backstage-techdocs --entity commerce/Component/payments-api --directory ./site
~~~

This is an illustrative example; flags and publisher credentials must be verified against the `@techdocs/cli` version and publisher in use. The `--entity` value follows `namespace/kind/name` order and is case-sensitive; in this example it is `commerce/Component/payments-api`. The pipeline must supply SCM context, storage credentials, and the exact entity reference. Do not print secrets directly on the command line if CI logs may retain them; prefer a secret store and the runner's credential mechanism.

## 12. Hands-on exercise

**Scenario:** The Commerce team has a `payments-api` repository. They want documentation managed alongside source code, displayed on the Component page, and built in CI/CD.

**Requirements:**

1. Create `catalog-info.yaml` for the Component and declare `backstage.io/techdocs-ref: dir:.`.
2. Create `mkdocs.yml` with Overview, Architecture, Development, and Operations navigation.
3. Create `docs/index.md` along with the pages referenced in navigation.
4. Verify the repository structure has `catalog-info.yaml`, `mkdocs.yml`, and `docs/` at the same level.
5. Configure the TechDocs backend in external mode with appropriate publisher storage.
6. Create a CI workflow running TechDocs CLI and publishing the site by entity reference.
7. Verify TechDocs reader can open the page for `component:commerce/payments-api`.
8. Make a Markdown change, run the pipeline, and verify the new content appears.
9. Create a standalone documentation entity for Platform Onboarding or have a Component share a parent System's docs.
10. Verify SCM/storage permissions and ensure no secrets exist in documentation or logs.

**Completion criteria:** Catalog entity has a valid annotation; TechDocs locates the source; MkDocs builds successfully; pipeline publishes the site to storage; TechDocs page displays the right content and updates after new commits.

## 13. Pre-production checklist

- [ ] Each entity needing TechDocs has a valid `backstage.io/techdocs-ref`.
- [ ] `dir:` points to the directory containing `mkdocs.yml`; `url:` uses a supported SCM format.
- [ ] `mkdocs.yml` and `docs/` are managed in the same repository or a location with a clear owner.
- [ ] Navigation does not reference non-existent files.
- [ ] TechDocs frontend and backend are installed/configured.
- [ ] Builder mode matches the organization's build approach.
- [ ] External builder has a CI/CD publish pipeline for each repository.
- [ ] Publisher storage has proper read/write permissions, backups, and retention.
- [ ] Entity reference in publish command uses correct namespace/kind/name.
- [ ] New templates pre-generate a TechDocs skeleton if needed.
- [ ] Entities sharing docs have appropriate `techdocs-entity` and deep links.
- [ ] `repo_url`/`edit_uri` match branch and SCM provider.
- [ ] Content contains no secrets or sensitive data.
- [ ] Sanitizer/iframe/extension allowlists are restricted.
- [ ] Build, publish, and documentation updates are checked in CI.

## 14. Key takeaways

`backstage.io/techdocs-ref` is the bridge between a Catalog entity and **source documentation**. Use `dir:.` when documentation lives in the same directory as `catalog-info.yaml`; use `dir:./sub-folder` for a subdirectory; use `url:` when source resides in another repository/location in a supported SCM format. The source directory needs `mkdocs.yml` and Markdown content. TechDocs can build in the backend with the local builder or build/publish from CI/CD with the external builder. By mastering source references, generators, publishers, and entity relations, DEVOPS_BACKSTAGE can bring technical documentation directly to the right Component, System, and owner.

## References

- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs FAQ](https://backstage.io/docs/features/techdocs/faqs/)
