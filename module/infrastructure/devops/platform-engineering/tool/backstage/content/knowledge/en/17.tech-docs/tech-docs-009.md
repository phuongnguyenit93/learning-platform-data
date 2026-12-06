# Checking Links, Static Assets, and Documentation Metadata

## Learning objectives

After this lesson in the **TechDocs** chapter of **DEVOPS_BACKSTAGE**, you can:

1. Verify documentation source structure, MkDocs configuration, and annotations connecting TechDocs to Catalog entities.
2. Detect internal links with invalid paths, missing anchors, pages omitted from navigation, and fragile absolute links.
3. Manage images, diagrams, PDFs, downloadable files, and other static assets in documentation.
4. Distinguish Software Catalog metadata, metadata in mkdocs.yml, per-page front matter, and metadata generated during build.
5. Use techdocs-cli to preview, generate, and publish documentation.
6. Organize link, asset, metadata, and entity reference checks in CI/CD.
7. Handle renamed pages, documentation paths in subdirectories, shared documentation, and rendering errors in TechDocs Reader.

## 1. Why check links, assets, and metadata together?

In DEVOPS_BACKSTAGE, TechDocs brings technical documentation close to Components, APIs, Systems, and Resources in Software Catalog. Developers can open deployment guides, runbooks, architecture diagrams, or incident response procedures right from the entity page.

Documentation can build cleanly and still fail to be useful if:

- A link to another guide returns 404.
- A link to a heading no longer exists after renaming a section title.
- An image or PDF was left out of the source directory.
- A page exists but does not appear in navigation.
- The entity points to the wrong repository or documentation directory.
- Documentation is published under a different entity reference than the one users open.
- Site name, page titles, owner, or repository links are inconsistent.

Therefore, TechDocs quality should be verified across three layers:

| Layer | What to check | Key question |
| --- | --- | --- |
| Links | Markdown links, anchors, navigation, external URLs | Do readers reach the right page or resource? |
| Static assets | Images, SVGs, PDFs, sample files, downloads | Are files packaged and served at valid paths? |
| Metadata | Catalog annotations, MkDocs config, page metadata, build metadata | Was the site built from the right source and attached to the right entity? |

A good verification workflow checks both the source repository and the generated site. Inspecting Markdown files alone cannot prove URLs are rewritten correctly after build or that assets are actually present in output.

## 2. TechDocs source structure to verify

A common layout places documentation in the same repository as the Component:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture/
      overview.md
      data-flow.md
    operations/
      deployment.md
      incident-response.md
    images/
      architecture.svg
      deployment-flow.png
    downloads/
      api-contract.pdf
      sample-config.yaml
~~~

Each file has a distinct role:

- catalog-info.yaml describes the entity in Software Catalog and points to the TechDocs source.
- mkdocs.yml configures site name, navigation, documentation folder, and plugins.
- docs/ contains Markdown pages and static assets.
- docs/index.md is the default entry page in this example.
- Subdirectories organize documentation and keep relative paths easy to reason about.

MkDocs defaults to using docs as docs_dir. You can rename this folder in mkdocs.yml; when doing so, navigation and paths must be verified against the updated setting.

### 2.1. Checking the entry point

At minimum, there must be an entry page MkDocs can render. Usually that is docs/index.md. Some configurations can also use README.md as the index page per MkDocs rules.

Do not merely check whether the file exists. Verify:

- The file is written in Markdown supported by the engine.
- Content has a title and sufficient description for readers to orient themselves.
- The page links to key topics.
- Filename and path match navigation.
- The page is not excluded from build by exclude_docs settings or equivalent rules.

### 2.2. Symlinks must stay inside the source tree

TechDocs checks symbolic links across the entire source tree. Symlinks must resolve to files or directories inside the downloaded source tree; if they point outside that tree, TechDocs rejects the build.

This also applies to symlinks outside docs_dir because some MkDocs extensions can read files elsewhere in the repository. Before introducing symlinks into documentation, verify their actual targets in the CI environment, especially across Windows and Linux where path handling and case sensitivity can differ.

## 3. Metadata connecting Catalog entity to TechDocs

TechDocs needs to know which entity the documentation belongs to and where source files live. The primary link is declared in catalog-info.yaml annotations.

Example Component:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  namespace: default
  title: Payments API
  description: Payment transaction processing API
  tags:
    - backend
    - payments
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
~~~

The backstage.io/techdocs-ref annotation tells TechDocs where to fetch source files to generate documentation. In the structure above, dir:. means mkdocs.yml and the docs directory sit at the same level as catalog-info.yaml.

### 3.1. Forms of techdocs-ref

| Value | Meaning | Suitable structure |
| --- | --- | --- |
| dir:. | Docs reside in the same folder as catalog-info.yaml | catalog-info.yaml, mkdocs.yml, and docs/ at same level |
| dir:./documentation | mkdocs.yml and docs/ reside inside documentation folder | Repository with dedicated docs directory |
| url:<location> | Docs source resides at a separate location URL | Docs separated from entity's repository |

Example when docs reside in a subdirectory:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:./documentation
~~~

Corresponding directory tree:

~~~text
payments-api/
  catalog-info.yaml
  src/
  documentation/
    mkdocs.yml
    docs/
      index.md
~~~

When the documentation source is in another repository or location, you can use the url: form matching location references supported by Backstage's URL Reader. Exact URL syntax depends on the provider, such as GitHub, GitLab, Bitbucket, or Azure DevOps. When pointing to a subdirectory via URL, keep a trailing / so relative path resolution remains consistent.

Do not use the URL of a rendered TechDocs HTML page as techdocs-ref. This annotation must point to the source repository/location so TechDocs can fetch source files and generate the site.

### 3.2. Entity reference and publish location

TechDocs sites are stored under the entity triplet:

~~~text
namespace/kind/name
~~~

Example:

~~~text
default/Component/payments-api
~~~

When running publish, the --entity value must match the entity's namespace, kind, and name in the Catalog. If an entity omits namespace, the default namespace is default. Storage keys are case-sensitive; use the exact values from catalog-info.yaml.

A common mistake is building docs for default/Component/payments-api while publishing to default/Component/payment-api or another namespace. The publish command may succeed yet the TechDocs page users open still shows no matching site.

### 3.3. Shared documentation across multiple entities

If multiple Components share documentation owned by a parent entity, declare the annotation:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:default/payments-platform
~~~

The current entity then references the entity owning the TechDocs site. To deep-link directly to a specific page in the shared documentation, add:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-entity: system:default/payments-platform
    backstage.io/techdocs-entity-path: /runbooks/on-call/
~~~

This avoids duplicating the same documentation across multiple Components. Verify the entity reference exists and has the right namespace/kind/name. If the specified path does not exist in the target entity's site, the deep link will lead to an unexpected page or navigation error.

### 3.4. Selecting a documentation engine

The backstage.io/techdocs-engine annotation allows selecting an engine per entity if that engine is registered in the TechDocs backend.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
    backstage.io/techdocs-engine: mkdocs
~~~

MkDocs is the default engine. TechDocs also currently offers the Zensical module in experimental status. If an unregistered or uninstalled engine is chosen, generation fails. If a custom engine is not needed, omit the annotation and use techdocs.generator.defaultEngine from app-config.yaml.

The engine used for generation must be consistent across local environments, CI, and the backend. If CI generates with Zensical while the Backstage backend lacks the matching engine, or site metadata was built by a different engine than configured on the backend, serving documentation may fail.

## 4. Distinguishing documentation metadata layers

Multiple types of metadata coexist in a TechDocs site. Do not cram everything into Catalog annotations or confuse the site name with the entity name.

| Where declared | Examples | Role |
| --- | --- | --- |
| catalog-info.yaml metadata | name, namespace, title, description, tags | Identifies and describes the entity in Catalog |
| catalog-info.yaml spec | owner, type, lifecycle | Ownership relationships and software classification |
| Catalog annotation | backstage.io/techdocs-ref | Specifies documentation source |
| Catalog annotation | backstage.io/techdocs-entity | References entity owning shared documentation |
| Catalog annotation | backstage.io/techdocs-engine | Selects a registered engine |
| mkdocs.yml | site_name, site_description, nav | Site configuration and navigation |
| mkdocs.yml | repo_url, edit_uri | Links to repository and edit location |
| Markdown front matter | title, summary, authors, date | Per-page metadata |
| techdocs_metadata.json | site_name, engine, etag | Metadata produced during generation |

### 4.1. Catalog entity metadata

metadata.title and metadata.description describe the entity in the Catalog. They help users recognize the Component and understand its purpose.

spec.owner, spec.type, and spec.lifecycle serve the Software Catalog model. For example, a Component has owner group:default/payments and lifecycle production. These values do not automatically become site_name or individual Markdown page titles.

### 4.2. MkDocs site metadata

Example mkdocs.yml:

~~~yaml
site_name: Payments API Documentation
site_description: Development, operations, and troubleshooting guide for Payments API
docs_dir: docs

repo_url: https://github.com/acme/payments-api
edit_uri: edit/main/docs/

nav:
  - Overview: index.md
  - Architecture:
      - Overview: architecture/overview.md
      - Data flow: architecture/data-flow.md
  - Operations:
      - Deployment: operations/deployment.md
      - Incident response: operations/incident-response.md

plugins:
  - techdocs-core
~~~

site_name is the documentation site name. site_description describes the site. nav defines the menu structure. repo_url and edit_uri help generate links back to the repository or edit location if supported by the provider and TechDocs configuration.

TechDocs may automatically add the techdocs-core plugin to the MkDocs configuration if omitted, depending on backend config. Even so, declaring the plugin explicitly in the repository helps readers see which integrations the site uses.

### 4.3. Per-page Markdown metadata

MkDocs supports YAML front matter at the top of files:

~~~markdown
---
title: Deploying Payments API
summary: Steps to deploy the service to staging and production environments
authors:
  - Platform Engineering
date: 2026-11-30
---

# Deploying Payments API

Guide content...
~~~

MkDocs determines a page's title in priority order: title in nav, title in front matter, first level-1 heading, then filename. Thus, a title declared in nav overrides the title in front matter.

Front matter metadata can be consumed by themes or extensions. Do not assume every field automatically displays in the TechDocs UI; verify the theme and extensions in the running version.

### 4.4. Build-generated metadata

TechDocs CLI generate produces techdocs_metadata.json in the output site. This file can contain site_name, engine, and etag/content hash to identify generated content.

Do not edit this file manually. When source or engine changes, re-run generate so metadata reflects the new output. If CI uses --etag to attach a commit SHA, ensure that value corresponds to the exact built source tree.

## 5. Checking internal links between pages

MkDocs supports standard Markdown links and automatically rewrites relative links to corresponding HTML pages when generating the site.

Example structure:

~~~text
docs/
  index.md
  architecture/
    overview.md
    data-flow.md
  operations/
    deployment.md
~~~

From index.md, link to the architecture page:

~~~markdown
[System architecture](architecture/overview.md)
~~~

From architecture/overview.md, link to the deployment page:

~~~markdown
[See deployment guide](../operations/deployment.md)
~~~

Use relative paths calculated from the current Markdown file. This is a safe convention because MkDocs adjusts links when generating the site and when served under Backstage's TechDocs subpath.

### 5.1. Avoid internal links starting with /

Error-prone example:

~~~markdown
[Deployment](/operations/deployment.md)
~~~

Under default MkDocs behavior, absolute paths are not rewritten automatically like relative links and may work locally yet break when deployed under a subpath.

Prefer:

~~~markdown
[Deployment](../operations/deployment.md)
~~~

MkDocs 1.6 provides validation.links.absolute_links: relative_to_docs to treat links starting with / as relative to docs_dir. Only use this when the actual engine/version supports it and TechDocs config permits it. Otherwise, relative paths remain the most portable choice.

### 5.2. Checking anchors to headings

Example:

~~~markdown
[Verify access permissions](../operations/deployment.md#kiem-tra-quyen-truy-cap)
~~~

MkDocs generates anchors from heading text, typically lowercasing, replacing spaces with hyphens, and normalizing unsupported characters. If a heading changes, old anchors may cease to exist.

When renaming page titles or headings:

- Search for internal links pointing to the old anchor.
- Update links across pages in the same site.
- Check links from documentation of other Components.
- Maintain redirects or permalinks if old URLs were shared widely.

You can enable permalinks in the toc extension to display link icons next to headings, making it easier for readers to copy exact URLs.

### 5.3. Navigation and links are not the same

nav in mkdocs.yml defines the site-wide navigation menu. A Markdown file not listed in nav can still be built and accessed via direct links, though it will not appear in the menu or previous/next navigation.

Therefore, verify two separate things:

1. Every file intended to be built exists inside docs_dir.
2. Every important page is listed in nav or clearly linked from another page.

Example:

~~~yaml
nav:
  - Overview: index.md
  - Guides:
      - Installation: getting-started.md
      - Configuration: configuration.md
  - Operations:
      - Backup: operations/backup.md
~~~

If operations/backup.md is renamed to backup-and-restore.md without updating nav, MkDocs can warn about a non-existent path. This is an error CI should catch before publishing.

### 5.4. Links inside raw HTML

MkDocs does not parse or rewrite links inside raw HTML the way it processes Markdown links. If documentation needs internal links, prefer standard Markdown syntax.

If HTML is unavoidable:

~~~html
<a href="../operations/deployment.md">Deployment guide</a>
~~~

Authors must verify paths manually after build because MkDocs does not guarantee validation or conversion of those links. Avoid raw HTML when Markdown meets the requirement.

## 6. Checking external links

External links typically point to:

- Vendor API documentation.
- GitHub/GitLab repositories and Pull Requests.
- Monitoring dashboards.
- CI/CD pipelines.
- Runbooks or incident management systems.
- RFCs, ADRs, and architecture documents.

Example:

~~~markdown
[Kubernetes Documentation](https://kubernetes.io/docs/)
[Payments API Repository](https://github.com/acme/payments-api)
[Staging Dashboard](https://grafana.example.com/d/payments-staging)
~~~

MkDocs checks relative links to documentation files better than external URLs. Verifying whether an external HTTPS URL remains reachable requires a separate CI check or periodic verification step.

### 6.1. Checking external URLs in CI

You can use a standalone link checker tool to send HTTP requests and verify external URL statuses. This tool is not an automatic feature of TechDocs.

The process should:

- Extract HTTP/HTTPS links from Markdown.
- Check status codes and redirects.
- Enforce timeouts so pipelines do not hang indefinitely.
- Allowlist internal hosts requiring VPN or authentication.
- Exclude links with signed tokens, one-time URLs, or endpoints blocking bots.
- Report broken links along with source file and line number.
- Never print credentials or query tokens into logs.

Do not immediately fail pipelines when an external host experiences a transient timeout. Use bounded retries or mark checks inconclusive. Links to internal documentation still need verification in an environment with appropriate access.

### 6.2. Standardizing schemes and URLs

Use HTTPS for external services where supported. Verify:

- URLs are not truncated or containing unencoded spaces.
- No username/password is embedded in the URL.
- No access token or API key is placed in query strings.
- Dashboard URLs do not depend on an individual user's session.
- Repository links use the officially configured hostname.
- Links can open from a developer's browser, not just from the CI network.

### 6.3. Redirects and old links

When a page is renamed or moved to another folder, links from other pages or external sources may still point to the old URL.

TechDocs supports the mkdocs-redirects plugin to create redirect maps for renamed or moved pages within the same site. The plugin can notify readers the old page is no longer maintained and forward them to the new page.

External redirects are not supported this way. If a redirect is configured to an external URL outside the site, readers are routed back to the documentation index page.

Example redirect map:

~~~yaml
plugins:
  - techdocs-core
  - redirects:
      redirect_maps:
        old-deployment.md: operations/deployment.md
        runbook/incident.md: operations/incident-response.md
~~~

Before using the plugin, verify it is installed in TechDocs's engine/container and permitted in MkDocs configuration. If the plugin cannot be installed, keep a forwarding page at the old path linking to the new content.

## 7. Managing images and static assets

MkDocs copies non-Markdown files inside docs_dir into the site output. Therefore, images, PDFs, diagrams, sample files, and other assets should be placed in the documentation tree so they are included in output.

Example:

~~~text
docs/
  index.md
  images/
    architecture.svg
    request-flow.png
  downloads/
    api-contract.pdf
    sample-values.yaml
  diagrams/
    deployment.mmd
~~~

### 7.1. Embedding images

Markdown example:

~~~markdown
![Payments API Architecture](images/architecture.svg)

![Request processing flow](images/request-flow.png)
~~~

Relative paths are resolved from the current Markdown file. If the file is docs/architecture/overview.md, a link to docs/images/architecture.svg must be ../images/architecture.svg.

Use descriptive alt text describing the image content to support accessibility and help readers when images fail to load.

### 7.2. Providing downloadable files

For PDFs, sample configuration files, or reference documents, use download links:

~~~markdown
[Download API contract](downloads/api-contract.pdf){: download }

[Download sample configuration](downloads/sample-values.yaml){: download="sample-values.yaml" }
~~~

TechDocs supports the download attribute in Markdown extension syntax. You can specify a download filename. Test in the actual TechDocs Reader because download behavior depends on browsers and how the site is served.

Do not place sensitive documents or secrets in docs_dir just to provide downloadable files. Every asset published with the site becomes accessible to anyone with permission to read the site.

### 7.3. Verifying assets in build output

After generating, verify files were copied to the output directory:

~~~text
site/
  index.html
  architecture/
    overview/
      index.html
  assets/
  images/
    architecture.svg
  downloads/
    api-contract.pdf
  techdocs_metadata.json
~~~

Exact output structure is determined by MkDocs and the theme. Do not hardcode that every file sits under the same assets directory; inspect the actual paths referenced in generated HTML.

A useful asset checklist:

- File exists inside docs_dir.
- Relative link points properly from the source page.
- Filename matches exact casing.
- File is copied into output site.
- Generated HTML references the exact URL.
- File size is reasonable and downloadable from TechDocs Reader.
- File contains no secrets or out-of-scope data.

### 7.4. Optimizing images and large files

Overly large image resolutions slow page loading. Before committing:

- Resize images to display dimensions.
- Prefer SVG for vector diagrams where appropriate.
- Compress PNG/JPEG files.
- Split huge PDFs into smaller documents if possible.
- Do not commit large videos or binaries when better storage options exist.
- Use stable, lowercase, hyphenated filenames.

If an asset resides at an external URL outside the repository, TechDocs does not bundle that file as an internal asset. Readers depend on external host availability and the URL may expire or be blocked.

### 7.5. JavaScript and dynamic content

TechDocs generates static files such as HTML, CSS, and images. By TechDocs architecture, JavaScript is stripped from site output before serving in Backstage for security reasons.

Therefore, do not design documentation relying on custom JavaScript embedded in Markdown pages to run when readers open the site. If interactive content is needed, use a supported TechDocs Addon or extension properly configured for your Backstage version.

## 8. Checking MkDocs configuration and validation

MkDocs can warn when navigation points to non-existent files, pages are omitted from nav, internal links are broken, or anchors are missing.

With MkDocs 1.6 and later, validation levels can be configured in mkdocs.yml:

~~~yaml
validation:
  nav:
    omitted_files: warn
    not_found: warn
  links:
    not_found: warn
    anchors: warn
    absolute_links: warn
    unrecognized_links: warn
~~~

These settings help catch:

- Files present in docs_dir but absent from nav.
- Files declared in nav that do not exist.
- Relative links pointing to non-existent Markdown files.
- Missing anchors on the target or current page.
- Absolute links liable to break on deployment.
- Relative links unrecognized by MkDocs.

If you want MkDocs 1.6 to treat links starting with / as relative to docs_dir, configure:

~~~yaml
validation:
  links:
    absolute_links: relative_to_docs
    anchors: warn
    not_found: warn
    unrecognized_links: warn
~~~

Only apply this when the actual MkDocs version in the engine supports it. Validation values and behaviors can differ across older versions.

### 8.1. Strict mode

MkDocs CLI has a strict option. When enabled, the build halts if any warning occurs:

~~~bash
mkdocs build --strict
~~~

This is a dedicated check when the build environment has the matching MkDocs and plugins installed. With TechDocs, also run TechDocs CLI generate to verify the exact pipeline and plugins Backstage uses.

Do not assume MkDocs strict mode checks all external URLs. External link checking should be organized as a separate CI step.

### 8.2. MkDocs settings may be restricted by TechDocs

TechDocs backend enforces an allowlist on MkDocs configurations and permitted extensions. A key or plugin valid in standalone MkDocs may not be accepted in TechDocs unless supported/configured.

Before adding a new plugin or key:

- Check if the plugin is part of techdocs-core or the current engine.
- Check whether the configuration is permitted by TechDocs.
- Verify container/engine versions in CI and backend.
- Only relax the allowlist with reviewed configuration if genuinely needed.
- Do not enable dangerouslyAllow options merely to silence warnings without understanding impact.

## 9. Previewing and generating the TechDocs site

TechDocs CLI helps inspect documentation in a Backstage-like environment.

### 9.1. Local preview

Run from the directory containing catalog-info.yaml and mkdocs.yml:

~~~bash
npx @techdocs/cli serve
~~~

The serve command creates a preview environment closer to TechDocs Reader than viewing Markdown in an editor. By default, CLI uses Docker and techdocs-container to provide dependencies; `--no-docker` can be used when the local environment already has the right engine and plugins installed.

Verify:

- Navigation has all items in the right order.
- Internal links open the right pages.
- Anchors jump to the right headings.
- Images and PDFs load.
- Pages have appropriate titles/metadata.
- Repository and edit page links point to the right host/branch.

### 9.2. Generating the site

Generate example:

~~~bash
npx @techdocs/cli generate --source-dir . --output-dir ./site
~~~

Add --no-docker if engine/dependencies are installed in the execution environment:

~~~bash
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
~~~

Generate selects the engine in order: --engine parameter, entity's backstage.io/techdocs-engine annotation, then default MkDocs. Output contains the static site and techdocs_metadata.json.

### 9.3. Inspecting output

After generating, verify:

- Index page is rendered.
- Every page in nav has corresponding HTML.
- Images and downloadable files are present in output.
- Relative links have been rewritten.
- No placeholders or paths pointing to missing files remain.
- techdocs_metadata.json contains expected entity/site/engine metadata.
- The entity triplet used for publishing matches the Catalog.

You can inspect HTML output with a browser or a static file server. Do not just open HTML files via file:// if the site relies on base paths, search plugins, or TechDocs APIs to function properly.

## 10. Publishing and verifying TechDocs on Backstage

In the recommended architecture, CI/CD generates the site and publishes it to object storage such as AWS S3, Google Cloud Storage, or Azure Blob Storage. The TechDocs backend serves content from storage in read-only/external mode.

Example publishing to Google Cloud Storage:

~~~bash
npx @techdocs/cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
~~~

For AWS S3 or Azure Blob Storage, replace publisher-type and storage name per configuration. The CI runner needs appropriate credentials to write to the bucket/container.

--skip-if-unchanged skips uploading if the current site's etag matches the published version. Generate automatically computes a content hash if no other etag is passed.

### 10.1. When should CI run?

Workflows should trigger when documentation source changes. Monitor:

- docs/**.
- mkdocs.yml.
- catalog-info.yaml.
- Images, diagrams, PDFs, and static assets.
- Scripts or plugins configuring documentation builds.

If a workflow only watches docs/**/*.md, changes to mkdocs.yml or new images might fail to trigger publishing.

For Pull Requests, run validation and generate without publishing the production site. Only publish from approved branches according to your organization's release process.

### 10.2. Example CI steps

~~~yaml
steps:
  - name: Checkout source
    uses: actions/checkout@v4

  - name: Generate TechDocs
    run: |
      npx @techdocs/cli generate \
        --no-docker \
        --source-dir . \
        --output-dir ./site

  - name: Verify generated assets
    run: |
      test -f site/techdocs_metadata.json
      test -f site/index.html
      test -f site/images/architecture.svg
~~~

This is an illustrative skeleton. Install the matching engine and plugins in the runner, check actual output paths per the generated site, and add an external link checker step if your organization requires verifying external URLs.

Publish is a separate step, running only after validation/generate succeeds and write storage access is available.

## 11. Redirects, deep links, and shared documentation

### 11.1. Preserving old links after moving a page

When renaming or moving an important page:

1. Find other pages linking to the old path.
2. Update relative links within the repository.
3. Update nav.
4. Create a redirect map if the site includes the mkdocs-redirects plugin.
5. Check links from other entities and externally shared documentation.

Example:

~~~yaml
plugins:
  - techdocs-core
  - redirects:
      redirect_maps:
        old-api-guide.md: api/reference.md
        old-runbook.md: operations/incident-response.md
~~~

Redirects only forward readers within the TechDocs site. Do not use redirect maps as a URL shortener or proxy to external systems.

### 11.2. Deep linking to another entity's documentation

If a child Component uses a parent System's TechDocs, verify:

- The backstage.io/techdocs-entity annotation points to the right entity.
- The target entity already has a generated/published TechDocs site.
- The backstage.io/techdocs-entity-path annotation points to a real path if declared.
- The entity reference uses exact namespace/kind/name.

When documentation moves, update entity-path and related links. Otherwise, the Component page may show the TechDocs tab yet open to the wrong location.

## 12. Checking metadata and content before merging

A metadata checklist can be included in pull request reviews:

| Field | Check |
| --- | --- |
| metadata.name | Exact entity name and not unintentionally changed |
| metadata.namespace | Exact namespace; if omitted defaults to default |
| metadata.title | Clear entity title consistent with Catalog |
| metadata.description | Description matches service scope |
| spec.owner | Valid owner entity in Catalog |
| backstage.io/techdocs-ref | Points to right source directory or URL |
| backstage.io/techdocs-entity | Target entity exists if sharing documentation |
| backstage.io/techdocs-entity-path | Target path exists if deep-linking |
| backstage.io/techdocs-engine | Engine is registered if declared |
| site_name | Clear site name |
| site_description | Description matches site content |
| nav | No missing key pages or pointers to deleted files |
| repo_url | Right repository host/project |
| edit_uri | Right branch and docs path |
| page title | No duplicates or missing titles on key pages |

Do not manually author Catalog-managed annotations such as backstage.io/managed-by-location or backstage.io/orphan. Those annotations have Catalog lifecycle semantics and are normally added by the system.

## 13. Troubleshooting by symptom

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Entity lacks TechDocs tab | Missing techdocs-ref or techdocs-entity | Check annotations in Catalog entity |
| TechDocs cannot load source | Wrong techdocs-ref, URL reader cannot read host or path | Cross-check source location and integration |
| mkdocs.yml not found | Annotation points to wrong directory | Check dir path and file location |
| Home page blank or errored | Missing index.md or wrong nav | Check docs_dir and entry point |
| Page missing from menu | File not declared in nav | Add page to nav or link from another page |
| Internal link returns 404 | Wrong relative path or file renamed | Recalculate path from source page and update link |
| Anchor does not work | Heading changed or anchor written incorrectly | Check heading ID generated by MkDocs |
| Absolute link breaks after deploy | Path starting with / not rewritten | Use relative path or matching validation config |
| External link times out | External host unreachable from CI | Check network, allowlist, or retries |
| Image fails to render | Asset missing, wrong casing, or wrong path | Check source file and HTML output |
| PDF fails to download | Wrong link or asset outside docs_dir | Check output and download attribute |
| Redirect does not work | Plugin not installed or wrong redirect map | Check engine dependencies and map |
| Shared docs open wrong entity | Wrong techdocs-entity | Verify entity reference |
| Engine not registered | Annotation or defaultEngine selects uninstalled engine | Install module or switch to a registered engine |
| Old site still displays | CI has not published, wrong entity triplet, or storage not updated | Check etag, publish logs, and entity path |
| CI generate succeeds yet Backstage cannot read | Storage credentials/path or builder mode mismatch | Check publisher config and techdocs.builder |

### 13.1. Entity has annotation but no documentation

Verify the entity was ingested properly by the Catalog. Then confirm techdocs-ref, that the source repository has mkdocs.yml and a docs entry point, and URL Reader permissions.

If using the external builder, the annotation should still exist in the descriptor so Backstage knows the entity has TechDocs. In the external builder model, the annotation is not used by the backend to generate docs itself; the site is generated and published from CI.

### 13.2. Build succeeds yet links are broken

Check separately:

- MkDocs warnings in logs.
- Relative Markdown links.
- Anchor links.
- Links inside raw HTML.
- Absolute links starting with /.
- External links unreachable from CI.
- URLs that redirect or require authentication.

A successful build is not proof that every external link works.

### 13.3. Asset exists in source yet is missing from site

Verify the asset sits inside docs_dir. Files at the repository root outside docs_dir are not automatically copied into the site merely because Markdown links to them.

If using an MkDocs extension reading files outside docs_dir, also verify paths and symlinks. Every symlink must resolve inside the source tree. After generating, confirm the actual file is present in the output directory.

## 14. Complete verification workflow for DEVOPS_BACKSTAGE

A documentation review workflow for Component Payments API can follow these steps:

1. Check catalog-info.yaml: entity name, namespace, owner, title, description, and techdocs-ref.
2. Check mkdocs.yml: site_name, docs_dir, nav, repo_url, edit_uri, and engine/plugins.
3. Check docs/index.md and all pages referenced by nav.
4. Scan Markdown links, anchors, and internal file paths.
5. Check images, diagrams, PDFs, and sample files inside docs_dir.
6. Run a dedicated link checker for external URLs.
7. Run techdocs-cli serve to view the site in a Backstage-like environment.
8. Run techdocs-cli generate in CI.
9. Inspect output HTML, static assets, and techdocs_metadata.json.
10. Publish to storage under the exact entity triplet.
11. Open the Component in Backstage and inspect the TechDocs tab, navigation, images, downloads, and key links.
12. Record issues and require owner updates before merging/releasing.

### 14.1. Minimum test matrix

| Case | Expected result |
| --- | --- |
| Link to page in same folder | Opens right page |
| Link to page in parent folder | Opens right page after build |
| Link to heading | Scrolls to right anchor |
| Link to non-existent file | CI reports error or warning per policy |
| Page in docs missing from nav | CI warns or reviewer confirms intentional |
| External link returns 404 | External checker reports exact URL and source file |
| SVG/PNG image | Displays in TechDocs Reader |
| PDF download | Browser downloads right file |
| Asset with case mismatch | CI detects mismatch before deployment |
| Wrong entity ref | Publish validation fails or site missing on target entity |
| Entity uses parent System docs | TechDocs opens right entity and path |
| Moved old page | Redirect or forwarding page works |

## 15. Production checklist

- [ ] catalog-info.yaml accurately identifies entity and owner.
- [ ] backstage.io/techdocs-ref points to the right source location.
- [ ] mkdocs.yml sits in the right place relative to techdocs-ref.
- [ ] docs_dir and index page exist.
- [ ] nav does not point to non-existent files.
- [ ] Important pages all have navigation or incoming links.
- [ ] Relative Markdown links use valid paths.
- [ ] Anchors are re-verified after heading changes.
- [ ] Raw HTML links are checked manually or with an appropriate checker.
- [ ] External URLs are checked separately in CI.
- [ ] Images, SVGs, PDFs, and sample files reside inside docs_dir.
- [ ] Asset paths match exact casing.
- [ ] Downloadable files contain no sensitive data.
- [ ] Symlinks do not point outside the source tree.
- [ ] Custom JavaScript is not assumed to run inside TechDocs.
- [ ] site_name and site_description are clear.
- [ ] repo_url and edit_uri point to the right repository/branch/path.
- [ ] Selected engine is registered in backend/CI.
- [ ] techdocs-cli generate succeeds.
- [ ] techdocs_metadata.json is generated.
- [ ] Publish uses exact namespace/kind/name.
- [ ] Backstage Reader displays the right site and assets.
- [ ] Redirect map is updated when pages move.
- [ ] CI only publishes to production after validation passes.

## 16. Hands-on exercise

Team Payments has Component payments-api with repository:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    architecture/
      overview.md
    operations/
      deployment.md
      incident-response.md
    images/
      payment-flow.svg
    downloads/
      api-contract.pdf
~~~

A recent change renamed operations/deployment.md to operations/release.md. After the change, the home page still links to the old path, navigation has not been updated, the payment-flow.svg image does not render, and the Component in the Catalog opens TechDocs for another entity.

Perform the following:

1. Verify metadata.name, namespace, owner, and backstage.io/techdocs-ref.
2. Check mkdocs.yml, docs_dir, and nav.
3. Fix the relative link from index.md to operations/release.md.
4. Verify anchor links to headings in the release page.
5. Verify paths to payment-flow.svg and the PDF file.
6. Update navigation to reflect the new structure.
7. Add a redirect for the old deployment path if the plugin is supported.
8. Verify the entity triplet during generate/publish.
9. Run techdocs-cli serve and generate.
10. Inspect site output and reopen the TechDocs tab in Backstage.

**Reference hints:**

- For docs in the same repository, prefer backstage.io/techdocs-ref: dir:.
- The relative link from index.md to operations/release.md is operations/release.md.
- Links from child pages must calculate relative paths from the source file.
- Assets must reside inside docs_dir and be copied into the generated site.
- Redirect maps only handle internal paths within the TechDocs site.
- Publish uses the exact namespace/kind/name of payments-api.
- Check backstage.io/techdocs-entity if the Component is pointing to another entity's documentation.

## 17. Key takeaways

- TechDocs uses Catalog annotations to locate source, MkDocs to generate sites, and backend/storage to serve content.
- backstage.io/techdocs-ref defines source location; dir:. is the standard choice when docs sit next to catalog-info.yaml.
- catalog-info.yaml, mkdocs.yml, Markdown front matter, and techdocs_metadata.json are distinct metadata layers.
- nav controls the menu; files omitted from nav can still be generated but will not appear in navigation.
- Use relative Markdown links so MkDocs rewrites paths properly upon deployment.
- MkDocs 1.6 provides validation for nav, missing links, anchors, and certain absolute/unrecognized links.
- External link checking requires a separate CI step; do not assume TechDocs builds reach every external URL.
- Non-Markdown files in docs_dir are copied to site output.
- The download attribute creates static file download links.
- Symlinks must resolve inside the source tree; TechDocs rejects symlinks pointing outside.
- backstage.io/techdocs-entity and backstage.io/techdocs-entity-path support shared documentation and deep links.
- Use techdocs-cli serve to preview, generate to build the site, and publish to push the site to storage.
- Always verify the entity triplet and site output after publishing.

## References

1. [Backstage — Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/) — structure of mkdocs.yml, docs directory, index.md, TechDocs source, and symlinks.
2. [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/) — techdocs-ref, shared documentation, deep links, redirects, and download links.
3. [Backstage — Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/) — backstage.io/techdocs-ref and backstage.io/techdocs-entity.
4. [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/) — serve, generate, publish, engine, etag, and entity triplet.
5. [Backstage — Configuring CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/) — generate and publish workflow from CI/CD.
6. [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/) — static files served, storage, and TechDocs architecture.
7. [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/) — generator, builder, and engine configuration.
8. [MkDocs — Writing Your Docs](https://www.mkdocs.org/user-guide/writing-your-docs/) — relative links, navigation, images, media, and page metadata.
9. [MkDocs — Configuration](https://www.mkdocs.org/user-guide/configuration/) — validation for navigation, links, anchors, and absolute paths.
10. [MkDocs — CLI](https://www.mkdocs.org/user-guide/cli/) — strict mode and build options.
