# Organizing mkdocs.yml, Markdown, Images, and Navigation

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** TechDocs  
> **Objective:** Organize TechDocs source documentation following the docs-like-code model with MkDocs. This lesson guides how to structure `mkdocs.yml`, Markdown directories, images, and diagrams; build stable navigation; link pages and assets; configure required extensions; and validate documentation before building and displaying it in Backstage.

## 1. TechDocs and the docs-like-code model

TechDocs converts Markdown documentation living in the same repository as the software into a documentation website viewable from the entity page in Backstage Software Catalog. Development teams manage content with Git, review changes via pull requests, and release documentation along the component lifecycle.

A basic TechDocs source set has three parts:

- `catalog-info.yaml`: declares the entity and the annotation pointing to the documentation source.
- `mkdocs.yml`: configures the site, documentation directory, plugins, and navigation.
- `docs/`: contains Markdown, images, diagrams, and assets referenced by documentation pages.

Minimal example:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    └── index.md
~~~

`docs/index.md` is the minimal entry page. As documentation grows, split content by the tasks readers need to accomplish: getting started, architecture, development, operations, and reference. The directory structure and `nav` in `mkdocs.yml` should reflect the same organization.

In DEVOPS_BACKSTAGE, this organization lets the platform team provide a consistent documentation standard for services created from Software Templates, while allowing each component's owner to maintain documentation alongside source code.

## 2. Placing mkdocs.yml and pointing TechDocs to the right directory

In common usage, `mkdocs.yml` sits at the same level as `catalog-info.yaml`, and the default Markdown directory is `docs`.

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  description: Payment transaction processing API
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

With `backstage.io/techdocs-ref: dir:.`, TechDocs uses the directory containing `catalog-info.yaml` as the source. Inside that directory, `mkdocs.yml` is the configuration file and `docs/` is the content directory by default.

If you want to place documentation in a subdirectory to keep the repository root cleaner, place `mkdocs.yml` and `docs/` inside that directory and update the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation/
~~~

Example structure:

~~~text
payments-api/
├── catalog-info.yaml
├── src/
└── documentation/
    ├── mkdocs.yml
    └── docs/
        └── index.md
~~~

When using `url:` instead of `dir:`, TechDocs fetches source from an SCM URL in the provider's format. Only use this when documentation is genuinely managed in a separate location from the descriptor. For a URL pointing to a subdirectory in a repository, keep a trailing `/` so relative path resolution remains consistent.

Do not confuse `backstage.io/techdocs-ref` with `docs_dir`: the annotation specifies the source that TechDocs downloads; `docs_dir` in MkDocs specifies the directory containing Markdown inside that source.

## 3. Organizing the docs directory structure

A suitable structure for a service might look like this:

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── src/
├── README.md
└── docs/
    ├── index.md
    ├── getting-started/
    │   ├── index.md
    │   ├── local-development.md
    │   └── configuration.md
    ├── architecture/
    │   ├── index.md
    │   ├── system-context.md
    │   └── data-flow.md
    ├── development/
    │   ├── coding-guidelines.md
    │   ├── testing.md
    │   └── release-process.md
    ├── operations/
    │   ├── deployment.md
    │   ├── monitoring.md
    │   └── runbook.md
    ├── reference/
    │   ├── api.md
    │   ├── environment-variables.md
    │   └── troubleshooting.md
    └── assets/
        ├── images/
        │   ├── system-context.svg
        │   └── deployment-flow.png
        └── stylesheets/
            └── extra.css
~~~

Each folder group should have an `index.md` page serving as an introduction and linking to child topics. For example, `architecture/index.md` explains the overall architecture, then links to context diagrams and data flows.

Useful conventions:

- Use lowercase, unaccented filenames with words separated by hyphens.
- Place content close to the topic it describes.
- Separate operational runbooks from development guides.
- Place images and CSS in a dedicated assets directory.
- Do not place HTML build output inside `docs/`.
- Do not keep two files with the same name differing only in case, as Linux build systems are case-sensitive.

`README.md` at the repository root can still serve Git readers. For TechDocs, maintain a separate `docs/index.md`. A legacy mechanism that automatically copies README as the index exists in TechDocs configuration, but current documentation does not recommend relying on it.

## 4. Important fields in mkdocs.yml

MkDocs requires `site_name`; other fields are added as needed. A basic configuration may include:

~~~yaml
site_name: Payments API
site_description: Development and operations documentation for Payments API

docs_dir: docs
site_dir: site

nav:
  - Home: index.md
  - Getting Started:
      - Overview: getting-started/index.md
      - Local setup: getting-started/local-development.md
      - Configuration: getting-started/configuration.md
  - Architecture:
      - Overview: architecture/index.md
      - System context: architecture/system-context.md
      - Data flow: architecture/data-flow.md
  - Development:
      - Coding guidelines: development/coding-guidelines.md
      - Testing: development/testing.md
      - Release: development/release-process.md
  - Operations:
      - Deployment: operations/deployment.md
      - Monitoring: operations/monitoring.md
      - Runbook: operations/runbook.md
  - Reference:
      - API: reference/api.md
      - Environment variables: reference/environment-variables.md
      - Troubleshooting: reference/troubleshooting.md

plugins:
  - techdocs-core

markdown_extensions:
  - admonition
  - pymdownx.details
  - pymdownx.superfences
  - pymdownx.tabbed

extra_css:
  - assets/stylesheets/extra.css
~~~

| Field | Role |
| --- | --- |
| `site_name` | Name of the documentation website; required by MkDocs |
| `site_description` | Short description of the documentation |
| `docs_dir` | Directory containing Markdown; defaults to `docs` |
| `site_dir` | Directory for built HTML; defaults to `site` |
| `nav` | Navigation structure and page ordering |
| `plugins` | MkDocs plugins; in TechDocs usually includes `techdocs-core` |
| `markdown_extensions` | Extends Markdown syntax |
| `extra_css` | Additional CSS, path relative to `docs_dir` |
| `extra_javascript` | Additional JavaScript, path relative to `docs_dir` |

Directory-based configuration paths are resolved by MkDocs relative to the config file location or `docs_dir` depending on the field. Check each field's rules rather than assuming every path is relative to the repository root.

### 4.1. The techdocs-core plugin

In default TechDocs configuration, `techdocs-core` is automatically added to `mkdocs.yml` if missing. You can declare it explicitly so readers clearly see the site's configuration:

~~~yaml
plugins:
  - techdocs-core
~~~

Do not add duplicate plugins. If application configuration sets `techdocs.generator.mkdocs.omitTechdocsCorePlugin: true`, TechDocs will not inject the plugin automatically; in that case you must recheck the build configuration and features used by the documentation.

### 4.2. Output directory

`site_dir` defaults to `site`. This is rendered HTML, not documentation source. Normally only commit `docs/`, `mkdocs.yml`, and source assets; exclude the output directory from Git:

~~~gitignore
site/
~~~

TechDocs has its own publisher mechanism to store the generated website. Do not confuse MkDocs's local output directory with TechDocs's final storage location.

## 5. Designing clear and stable nav

`nav` defines the items displayed in the menu and their order. Paths in `nav` are always relative to `docs_dir`, not relative to the current Markdown file's directory.

Example:

~~~yaml
nav:
  - Home: index.md
  - Getting Started:
      - Overview: getting-started/index.md
      - Local setup: getting-started/local-development.md
  - Operations:
      - Deployment: operations/deployment.md
      - Runbook: operations/runbook.md
~~~

In this configuration, `getting-started/index.md` corresponds to `docs/getting-started/index.md` when `docs_dir` is `docs`.

MkDocs can automatically generate navigation by discovering all Markdown files in `docs_dir` if `nav` is omitted. Auto-generated navigation is sorted by filename; this is convenient for small docs but usually unsuitable for a multi-topic portal because ordering can shift when files are added.

For production documentation, declare `nav` explicitly to:

- Place important pages at the top.
- Group content by developer workflow.
- Keep ordering stable as files are added.
- Control which pages appear in the menu.
- Help reviewers spot navigation changes in pull requests.

### 5.1. Pages not in nav

A Markdown file may exist in `docs/` without appearing in the menu. For example, a glossary page or a document only opened via direct links.

MkDocs may warn about files omitted from `nav`. Depending on the MkDocs version, `not_in_nav` can be declared for files intentionally kept out of the menu. Check the engine version before using this option; do not suppress warnings if a file was actually forgotten from navigation.

If a page should not be built or published, use an appropriate exclude mechanism rather than merely omitting it from the menu. Hiding a page from nav is not equivalent to protecting content with authorization.

## 6. Linking between Markdown pages

MkDocs supports standard Markdown links. Use relative paths from the file being written to the target file.

Example from `docs/index.md` to a getting-started page:

~~~markdown
See the guide on [running the service locally](getting-started/local-development.md).
~~~

From `docs/getting-started/local-development.md` to the architecture page:

~~~markdown
Refer to the [architecture overview](../architecture/index.md).
~~~

Rules:

- Links to other pages use relative paths from the current Markdown file.
- Links to headings can include a fragment, e.g. `../architecture/index.md#system-context`.
- Check spelling, casing, and the `.md` extension.
- Do not use absolute paths starting with `/` unless the corresponding absolute links configuration has been enabled and verified.
- Do not point internal links to built HTML output in `site/`.

MkDocs converts links to Markdown files into HTML links matching the site structure during build. Absolute links are not rewritten automatically in many setups and may work locally yet break when published. Relative paths are the most portable option across local preview, Backstage, and storage.

## 7. Organizing Markdown so readers find information easily

Each page should address a specific goal. For example:

- `getting-started/local-development.md`: install tools, configure environment, and run the service.
- `architecture/data-flow.md`: describe request flow and dependencies.
- `operations/deployment.md`: release and deployment process.
- `operations/runbook.md`: symptoms, diagnosis, and recovery.
- `reference/environment-variables.md`: environment variables table.

Layout template for a guide page:

~~~markdown
# Running Payments API Locally

## Objective

After this guide, developers can run the service and call the health endpoint.

## Prerequisites

- JDK matching the project version.
- Package registry access.
- Local environment configuration.

## Steps

1. Clone the source code.
2. Create the local configuration file.
3. Start the service.
4. Check the health endpoint.

## Verification

Call the health endpoint and confirm the service status is UP.

## Troubleshooting

| Symptom | How to check |
| --- | --- |
| Cannot connect to database | Check local URL and credentials |
| Missing dependency | Check package registry permissions |
~~~

Authoring conventions:

- Each page has one clear level-1 heading.
- Level-2 and level-3 headings follow hierarchy; do not skip levels just to change font size.
- Use fenced code blocks and specify the language for syntax highlighting.
- Explain expected output after important commands.
- Use tables for parameters, environment variables, and error matrices.
- Place warnings before operations that can cause data loss or impact production.
- Split long guides into smaller pages and connect them through `nav`.

## 8. Using admonitions, tabs, and code blocks

`techdocs-core` provides common Markdown features for technical documentation. Admonitions highlight notes, warnings, or important information:

~~~markdown
!!! note "Note"
    Run the service with local configuration before connecting to shared environments.

!!! warning "Caution"
    Do not commit files containing passwords or API tokens.

!!! tip "Tip"
    Use the local profile to separate development configuration from production.
~~~

You can use details for expandable sections:

~~~markdown
??? info "Additional explanation"
    This section explains why the service requires a specific dependency.
~~~

Code blocks should specify the language:

~~~bash
./gradlew bootRun
~~~

Features like tabs or superfences depend on Markdown extensions and engine configuration. Before using uncommon syntax, verify `techdocs-core`, the build image version, and extensions allowed by TechDocs.

## 9. Storing images and static assets

Store images in the repository so documentation builds reproducibly without depending on external URLs. For example:

~~~text
docs/
├── index.md
├── architecture/
│   ├── index.md
│   └── data-flow.md
└── assets/
    └── images/
        ├── system-context.svg
        ├── deployment-flow.png
        └── local-setup.webp
~~~

Use Markdown syntax:

~~~markdown
![Context diagram of Payments API](../assets/images/system-context.svg)
~~~

Image paths are resolved from the Markdown file containing the reference. Since `data-flow.md` is in `docs/architecture/`, `../assets/images/system-context.svg` goes up one level then into `assets/images/`.

Format selection guide:

| Format | Suitable use case |
| --- | --- |
| SVG | Vector diagrams, icons, and illustrations needing scaling |
| PNG | UI screenshots, terminal output, or images requiring sharp edges |
| JPEG | Photos with many colors that do not need transparency |
| WebP | Raster images needing smaller size when pipeline and browsers support it |

### 9.1. Writing alt text and optimizing images

Alt text describes the image's meaning for screen reader users and when the image fails to load.

Good:

~~~markdown
![Request flow from API Gateway through Payments API to database](../assets/images/payment-request-flow.svg)
~~~

Not good:

~~~markdown
![image1](../assets/images/image1.png)
~~~

Before committing images:

- Crop out unrelated UI areas.
- Redact tokens, personal emails, customer data, and sensitive production details.
- Reduce file size and resolution if the image is too large.
- Use descriptive filenames.
- Verify the image is tracked by Git and included in the source archive downloaded by TechDocs.
- Credit source and license if the image was not created by the team.

Do not rely on images stored on a personal machine or URLs requiring login. When TechDocs builds in CI or on the backend, those assets may be inaccessible.

### 9.2. Images in monorepos and subdirectories

If each entity has its own documentation in a monorepo, keep images inside the same source tree of that entity. Do not reference images via paths pointing outside the source directory downloaded by TechDocs.

TechDocs requires symbolic links in the source tree to resolve inside that tree. This also applies outside `docs_dir`, because MkDocs extensions can read files from elsewhere in the repository. Use real files inside the source tree instead of symlinks pointing outside.

## 10. Architecture diagrams and Mermaid, PlantUML

Diagrams help readers understand dependencies, data flows, and deployment workflows. You can store pre-rendered SVG/PNG diagrams or diagram source code for easier review.

Mermaid example:

~~~mermaid
flowchart LR
  Client["Developer / Client"]
  Gateway["API Gateway"]
  Service["Payments API"]
  Database[("Payments DB")]

  Client --> Gateway
  Gateway --> Service
  Service --> Database
~~~

Do not assume every `mermaid` code fence is automatically rendered in TechDocs. Common setups include:

- Using the Mermaid TechDocs Addon to render in the browser.
- Using Kroki to render diagrams at build time.
- Using `markdown-inline-mermaid` with Mermaid CLI in a custom build image.

`markdown-inline-mermaid` is not in the default TechDocs-allowed extension list. If used, you must install the extension and required dependencies in the build image, declare the extension in `mkdocs.yml`, and explicitly allow it via `dangerouslyAllowAdditionalExtensions` or the corresponding CLI option.

PlantUML has support guides in TechDocs. Diagrams can be embedded directly in Markdown or referenced from `.puml`/`.pu` files. When using `!include`, ensure referenced files reside inside the downloaded source tree and the build image has the necessary dependencies.

### 10.1. Choosing how to store diagrams

| Storage approach | Advantages | Things to check |
| --- | --- | --- |
| Pre-rendered SVG/PNG | Easy to display, minimal plugin dependency at build time | Hard to review changes if only committing images |
| Mermaid/PlantUML source | Clear Git diffs, easy to update | Requires matching engine/addon and configuration |
| Kroki service | Supports many diagram languages | Must manage endpoint and outbound data sent to it |

If diagrams contain sensitive details such as internal network topology, endpoints, cluster names, or security flows, do not send content to a public rendering service. Use an organization-controlled renderer or commit pre-rendered images under an appropriate workflow.

## 11. CSS, themes, and UI assets

MkDocs allows adding CSS or JavaScript via configuration. For example:

~~~yaml
extra_css:
  - assets/stylesheets/extra.css

extra_javascript:
  - assets/javascripts/extra.js
~~~

With `docs_dir: docs`, these files correspond to:

~~~text
docs/
└── assets/
    ├── stylesheets/
    │   └── extra.css
    └── javascripts/
        └── extra.js
~~~

Do not add JavaScript purely for styling if standard CSS or Markdown meets the need. JavaScript executing in documentation pages increases the security surface and may be restricted by the TechDocs sanitizer or frontend.

TechDocs has its own frontend and theme. Do not assume you can replace the entire Material theme like a standalone MkDocs site; check theme options supported by TechDocs and the resulting UI after build. If CSS does not take effect, check relative paths, build logs, and sanitization limits before adding workarounds.

## 12. Plugins and Markdown extensions in the TechDocs environment

MkDocs has a broad plugin ecosystem, but TechDocs does not automatically permit every plugin declared in `mkdocs.yml`.

By default, TechDocs allows a restricted set of plugins, including `techdocs-core`, `search`, `material/search`, `redirects`, `group`, and `material/group`. Other plugins may be stripped and generate warnings during build.

If additional plugins are truly necessary, configure the allowlist in `app-config.yaml`:

~~~yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - audited-plugin
~~~

Similarly, Markdown extensions outside the default set may require `dangerouslyAllowAdditionalExtensions`.

Only allow plugins/extensions that have been audited. MkDocs plugins run during the build process and can make network requests or execute code; do not allow arbitrary plugins just for a visual effect. When a plugin is needed:

1. Identify the actual capability required.
2. Verify source, version, and dependencies.
3. Evaluate network behavior and filesystem permissions.
4. Put the plugin into a version-pinned build image.
5. Allow the exact plugin/extension name in configuration.
6. Inspect build output and warnings.

## 13. Checking navigation, links, and assets before publishing

A site can build successfully while still having broken links or missing images. Validate both structure and content.

Review checklist:

- `mkdocs.yml` is in the directory pointed to by `techdocs-ref`.
- `docs_dir` points to a directory containing `index.md`.
- Every path in `nav` exists and is relative to `docs_dir`.
- Pages meant to be read are added to nav or have clear internal links.
- Markdown links are relative to the source file's location.
- Anchors in links exist and match headings.
- Images exist in Git and use valid relative paths.
- Filenames and paths have matching case.
- No symlinks point outside the source tree.
- No secrets or production data appear in screenshots.
- Plugins and extensions are in the allowlist.
- Warnings about pages omitted from nav or non-existent links are resolved.

MkDocs has validation levels for navigation and links; in supported versions, you can configure warnings for missing links, invalid anchors, or files omitted from nav. Use strict mode during checks if the build image supports it, so important warnings fail the pipeline.

## 14. Previewing and building TechDocs documentation

Preview documentation before merging. TechDocs CLI can run a preview server that automatically reloads when content changes:

~~~bash
npx @techdocs/cli serve
~~~

Run the command in the entity's directory containing `mkdocs.yml`. Check:

- Home page displays properly.
- Navigation has the right order and nesting levels.
- Internal links navigate to the right pages.
- Images and diagrams render.
- Code blocks, admonitions, and tables render properly.
- No notable errors or warnings appear in build output.

You can use the TechDocs CLI generate command to verify the build artifact in the installed environment:

~~~bash
npx @techdocs/cli generate
~~~

When comparing with results on Backstage, check the TechDocs backend, generator image, publisher, and entity annotation as well. A successful preview in a local environment does not guarantee the production build has the same plugins or extensions; keep build image versions and dependencies consistent.

## 15. Common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| TechDocs cannot find configuration | `techdocs-ref` points to wrong directory | Check `dir:` or `url:` and `mkdocs.yml` location |
| Home page not found | Missing `docs/index.md` or wrong `docs_dir` | Create index and check `docs_dir` |
| Menu not in expected order | `nav` not declared | Declare navigation explicitly |
| MkDocs warns file not in nav | New Markdown file not added to nav | Add page or declare intentionally omitted from nav |
| Internal link opens wrong target | Absolute path used or relative path miscalculated | Use relative links from the source file |
| Image does not display | Wrong path, case mismatch, or file not committed | Check path from Markdown and Git status |
| Mermaid diagram shows raw code | Addon/extension not installed or not allowed | Configure Mermaid rendering method and build image |
| Plugin does not work | Plugin stripped by TechDocs allowlist | Audit and allow the exact plugin |
| Markdown extension does not run | Extension not installed or filtered out | Check build image and extension allowlist |
| CSS does not apply | Wrong `extra_css` path or file not inside `docs_dir` | Check relative path and build output |
| Build fails due to symlink | Link points outside source tree | Replace with a file inside the source tree |
| Local build differs from production | Different MkDocs, plugin, or image versions | Align generator and verify actual configuration |

## 16. Hands-on lab: create Payments API docs with navigation and images

### Objective

Create a TechDocs set for the Payments API component, including getting started, architecture, operations, images, and multi-level navigation.

### Step 1 — Create structure

~~~text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
└── docs/
    ├── index.md
    ├── getting-started/
    │   ├── index.md
    │   └── local-development.md
    ├── architecture/
    │   ├── index.md
    │   └── data-flow.md
    ├── operations/
    │   └── runbook.md
    └── assets/
        └── images/
            └── payment-flow.svg
~~~

### Step 2 — Configure annotation

In `catalog-info.yaml`, declare:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

### Step 3 — Write mkdocs.yml

~~~yaml
site_name: Payments API
site_description: Development and operations documentation for Payments API

docs_dir: docs
site_dir: site

nav:
  - Home: index.md
  - Getting Started:
      - Overview: getting-started/index.md
      - Local setup: getting-started/local-development.md
  - Architecture:
      - Overview: architecture/index.md
      - Data flow: architecture/data-flow.md
  - Operations:
      - Runbook: operations/runbook.md

plugins:
  - techdocs-core

markdown_extensions:
  - admonition
  - pymdownx.details
  - pymdownx.superfences
~~~

### Step 4 — Write home page and links

In `docs/index.md`:

~~~markdown
# Payments API

Documentation for developers and the operations team of Payments API.

## Getting Started

- [Overview](getting-started/index.md)
- [Local setup](getting-started/local-development.md)

## Architecture

- [Data flow](architecture/data-flow.md)

## Operations

- [Runbook](operations/runbook.md)
~~~

### Step 5 — Add image

In `docs/architecture/data-flow.md`:

~~~markdown
# Payment Processing Flow

Diagram describing request flow from gateway to service and database.

![Payment processing flow](../assets/images/payment-flow.svg)
~~~

Verify `payment-flow.svg` is committed and contains no sensitive information.

### Step 6 — Preview and verify

1. Run `npx @techdocs/cli serve` from the directory containing `mkdocs.yml`.
2. Open the home page and step through every nav item.
3. Open the data flow page and verify the image.
4. Try changing a link to a non-existent path to confirm validation catches the error.
5. Run a build in an environment close to the production generator.
6. Commit Markdown source, images, and `mkdocs.yml`; do not commit the `site/` directory.
7. Merge changes and check TechDocs from the Payments API entity in Backstage.

### Test matrix

| Case | Expected result |
| --- | --- |
| `techdocs-ref: dir:.` in right place | TechDocs loads source |
| `docs/index.md` exists | Home page is generated |
| `nav` points to existing files | Menu displays properly |
| Valid relative Markdown link | Navigates to the right page |
| Image inside source tree | Image is displayed |
| Link or image with wrong path | Build validation warns or fails per config |
| Mermaid without renderer | Code fence is not assumed to auto-render |
| Plugin outside allowlist | Stripped until audited and allowed |
| Symlink pointing outside source tree | TechDocs rejects source |
| Build completes | Documentation appears in entity's TechDocs |

## 17. Pre-release TechDocs checklist

- [ ] `catalog-info.yaml` has `backstage.io/techdocs-ref` in the right place.
- [ ] `mkdocs.yml` is in the source directory pointed to by the annotation.
- [ ] `site_name` is declared.
- [ ] `docs_dir` points to the Markdown directory.
- [ ] `docs/index.md` or corresponding index exists in docs_dir.
- [ ] `nav` has a clear page order and grouping.
- [ ] Every path in `nav` is relative to docs_dir and exists.
- [ ] Internal links use relative paths from the source page.
- [ ] Headings and anchors are verified.
- [ ] Images are stored in the repository with alt text and valid paths.
- [ ] Images are optimized and scrubbed of sensitive information.
- [ ] Diagrams use a configured and verified renderer.
- [ ] Plugins and Markdown extensions are in the audited allowlist.
- [ ] `extra_css` and additional assets have valid paths.
- [ ] No HTML build output is committed to source.
- [ ] No symlinks point outside the source tree.
- [ ] Preview and build have no critical warnings.
- [ ] Local/CI results match the production TechDocs generator.

## References

- [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/): structure of `mkdocs.yml`, `docs/`, `index.md`, and `techdocs-ref` annotation.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): `dir:`/`url:` values, source structure, PlantUML, Mermaid, and additional plugins.
- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): generator, plugin allowlist, Markdown extensions, and MkDocs options.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): previewing and generating documentation.
- [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/): `site_name`, `docs_dir`, `site_dir`, `nav`, CSS, and validation.
- [MkDocs — Writing Your Docs](https://www.mkdocs.org/user-guide/writing-your-docs/): organizing Markdown, navigation, and internal links.

> **Version note:** TechDocs uses MkDocs and `techdocs-core` according to the generator image version running in your environment. Some validation, navigation, and Markdown extension options are only available in newer MkDocs versions. Check the version in your build image and corresponding documentation before rolling out new configurations to production.
