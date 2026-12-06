# Creating Documentation in Development and Reading via TechDocs Reader

## Learning objectives

After this lesson, you can:

- Explain how TechDocs applies the docs-like-code model in Backstage.
- Create a minimal documentation structure with Markdown, `mkdocs.yml`, and `docs/index.md`.
- Declare `backstage.io/techdocs-ref` to link documentation with a Catalog entity.
- Use `@techdocs/cli` to preview documentation in a development environment.
- Distinguish the roles of the documentation engine, TechDocs backend, publisher, and TechDocs Reader.
- Open a Component's documentation from its entity page in Backstage.
- Distinguish local development builds from CI/CD build/publish workflows.
- Diagnose common errors when documentation does not appear or Reader cannot load content.

## 1. TechDocs brings technical documentation into the developer portal

In a software project, documentation is often scattered across wikis, personal drives, internal pages, or inside repositories. When source code changes, documentation elsewhere is easily forgotten. Developers must hunt for the right page, check the version, and determine whether the document applies to the service they are working on.

**TechDocs** solves this with the **docs-like-code** model: documentation is written in Markdown and stored in the same repository as the software. Development teams review documentation changes via Git, pull requests, and CI/CD pipelines just like reviewing source code. Backstage builds a documentation website from those files and displays it right on the Catalog entity page.

With the **DEVOPS_BACKSTAGE** module, TechDocs connects three parts of the developer portal experience:

- **Software Catalog** identifies the Component, owner, and documentation source location.
- **Repository** stores Markdown, MkDocs configuration, and change history.
- **TechDocs Reader** renders the documentation website inside the Backstage UI.

Developers can open a Component in the Catalog, choose the TechDocs tab, and read the documentation attached to that service. They do not need to remember a separate wiki URL or search in a system disconnected from ownership metadata.

## 2. Components of a TechDocs site

With default MkDocs configuration, a Component needs three basic parts:

| Component | Role |
| --- | --- |
| `mkdocs.yml` | Declares site name, navigation structure, and MkDocs settings |
| `docs/` | Directory containing Markdown pages and documentation assets |
| `docs/index.md` | Starting page of the site |

A minimal repository looks like:

~~~text
orders-api/
├── catalog-info.yaml
├── mkdocs.yml
├── docs/
│   ├── index.md
│   ├── getting-started.md
│   ├── architecture.md
│   └── operations/
│       └── troubleshooting.md
├── src/
└── ...
~~~

The folder name `docs` is a common convention, not mandatory. You can change the documentation folder using the `docs_dir` setting in `mkdocs.yml`. Whatever structure you use, paths in navigation must match actual file locations.

Documentation should live near the source code it describes. Examples include:

- Getting started and running the service.
- Architecture diagrams, dependencies, and data flows.
- API contracts and integration examples.
- Deployment, rollback, backup, and operational procedures.
- Troubleshooting steps and owner contacts.

## 3. Declaring MkDocs configuration

Create `mkdocs.yml` at the repository root:

~~~yaml
site_name: Orders API
site_description: Development and operations documentation for Orders API

nav:
  - Overview: index.md
  - Getting Started: getting-started.md
  - Architecture: architecture.md
  - Operations:
      - Troubleshooting: operations/troubleshooting.md

plugins:
  - techdocs-core
~~~

Fields to understand:

- `site_name`: name of the documentation website.
- `site_description`: short description of the site.
- `nav`: navigation tree displayed in Reader.
- `plugins`: MkDocs plugins used during build.
- `techdocs-core`: plugin integrating features and settings tailored for TechDocs.

In some Backstage configurations, TechDocs automatically adds the `techdocs-core` plugin if missing. Declaring it explicitly in the repository helps readers understand the site is prepared for TechDocs and makes configuration more predictable.

### 3.1. Creating the starting page

Create `docs/index.md`:

~~~markdown
# Orders API

Orders API receives and manages the order lifecycle.

## Documentation contents

- [Getting Started](getting-started.md)
- [System Architecture](architecture.md)
- [Troubleshooting](operations/troubleshooting.md)

## Owner

The Payments Platform team is responsible for developing and operating this service.
~~~

Also create `docs/getting-started.md`:

~~~markdown
# Getting Started with Development

## Prerequisites

- Node.js per project specification
- Repository access
- Environment variables for the development environment

## Running the service

1. Install dependencies.
2. Prepare local configuration.
3. Run the project's development command.
4. Call the health endpoint to confirm the service is up.

## Testing

Run unit tests and integration tests per instructions in the repository.
~~~

Navigation in `mkdocs.yml` and Markdown links must point to valid files. MkDocs reports an error if a page declared in navigation does not exist.

### 3.2. Organizing documentation by reader needs

An easy-to-use documentation structure typically starts with the questions readers need answered:

| Content group | Reader question |
| --- | --- |
| Overview | What does this service do? Who owns it? |
| Getting started | What do I need to run the service? |
| Architecture | How do components communicate with one another? |
| Development | How do I modify and test the source code? |
| Deployment | How do I deploy a new version to an environment? |
| Operations | How do I monitor, troubleshoot, and recover? |

Do not turn `index.md` into a long list of links without descriptions. The home page should tell readers what problem the service solves, where to start, and which team to contact for help.

## 4. Linking TechDocs with a Software Catalog entity

TechDocs needs to know which entity the documentation belongs to and where to fetch source files. For a Component with `catalog-info.yaml` at the repository root, add the annotation:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: Order lifecycle management service
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-platform
~~~

`backstage.io/techdocs-ref` is the annotation specifying the documentation source location that TechDocs uses to fetch files and build the site.

With `dir:.`, the documentation source lives in the same repository as the Catalog descriptor file, starting from the current directory. This is simple for docs-like-code because source code, metadata, and documentation are version-controlled together.

Other source reference forms can use URLs or locations supported by the source provider. When a repository is on a private SCM, the Catalog and TechDocs backend must be configured with integrations/credentials that have read permissions for the repository.

### 4.1. Annotation differs from Catalog location

These two settings solve two different problems:

- Catalog location helps Backstage find and ingest entity descriptors like `catalog-info.yaml`.
- `backstage.io/techdocs-ref` helps TechDocs find source files to build documentation for that entity.

A Component can appear in the Catalog without having a TechDocs site if the annotation is missing, wrong, or the source is inaccessible.

### 4.2. Checking entity reference and owner

When documentation is attached to a Component, verify:

- `metadata.name` matches the entity to register.
- The entity's namespace and kind match references used across the system.
- `spec.owner` points to a User or Group already in the Catalog.
- `backstage.io/techdocs-ref` points to the actual repository/path.
- The repository contains `mkdocs.yml` and the documentation directory.

Owner helps readers know who is responsible for updating content when the service changes APIs, architecture, or operational procedures.

## 5. Developing documentation on a local machine

While writing Markdown, you need to check navigation, theme, code blocks, images, and links before opening a pull request. TechDocs CLI provides the `serve` command to preview the site in a Backstage-like environment.

At the repository root, run:

~~~bash
npx @techdocs/cli serve
~~~

This command starts:

- A documentation engine preview server, by default on port `8000`.
- A Backstage preview app, by default on port `3000`.

The Backstage preview app uses a local TechDocs API to fetch content from the engine preview server. This lets you inspect how documentation renders inside a Backstage Reader-style UI rather than just viewing HTML served directly by MkDocs.

This preview app provides an environment close to Backstage for checking content. Appearance and behavior may differ from your organization's actual portal, especially if the app customizes themes, routes, or TechDocs addons.

### 5.1. Docker and local execution mode

By default, `techdocs-cli serve` uses Docker and the TechDocs image to ensure MkDocs and required plugins are available. The developer machine needs Docker running and able to pull images.

If you have already installed a compatible documentation engine and dependencies locally, you can run:

~~~bash
npx @techdocs/cli serve --no-docker
~~~

When using `--no-docker`, the CLI runs the engine in the current environment. You must install MkDocs, `mkdocs-techdocs-core`, and required plugins compatible with the project configuration yourself.

If you only want to run MkDocs's preview server without the Backstage preview app, the CLI also offers `serve:raw`. This command is useful for testing the engine alone, whereas `serve` should be used to verify the TechDocs Reader experience.

### 5.2. Edit and preview loop

Daily development workflow:

1. Open the service repository.
2. Edit files in `docs/` or `mkdocs.yml`.
3. Keep `techdocs-cli serve` running.
4. Open the Backstage preview at `http://localhost:3000`.
5. Check navigation, content, images, code blocks, and links.
6. Edit content and reload the page to inspect changes.
7. When finished, run a build check before committing.

If changes do not update, check CLI and engine logs. With Docker-based preview, the CLI uses the image currently on the machine and does not automatically pull a newer image on every run. If an old image causes reload errors or missing dependencies, update the image per the team's Docker management process.

## 6. Reading documentation via TechDocs Reader

TechDocs Reader is the documentation reading UI layer in Backstage. It is neither a Markdown authoring tool nor a documentation engine.

For new apps created with the default `@backstage/create-app` template, TechDocs is usually already installed and wired in both frontend and backend. If using an older or customized app, confirm the `@backstage/plugin-techdocs` frontend plugin, `@backstage/plugin-techdocs-backend` backend plugin, and that the entity page includes the TechDocs display component matching the app's frontend system.

When a user opens a TechDocs site, Reader sends a request to the `techdocs-backend` plugin with the entity identifier and current page path. The backend retrieves the generated site files from the publisher/storage and returns them for Reader to display in Backstage.

~~~mermaid
flowchart LR
    Repo[Git repository] --> Src[Markdown + mkdocs.yml]
    Src --> Engine[MkDocs / TechDocs engine]
    Engine --> Static[HTML + CSS + images + metadata]
    Static --> Store[(TechDocs publisher)]
    Reader[TechDocs Reader] --> Backend[techdocs-backend]
    Backend --> Store
    Backend --> Reader
    Reader --> User[Developer reads docs]
    Catalog[Software Catalog entity] --> Reader
~~~

Steps to read in Backstage:

1. Open **Catalog**.
2. Find the Component, e.g. `orders-api`.
3. Open the Component's entity page.
4. Select the **TechDocs** tab or section.
5. Use navigation to open getting started, architecture, development, or operations pages.

Reader identifies the site via the entity. Readers can navigate seamlessly from Component details, owner, and Catalog relationships to related documentation.

### 6.1. Reader displays generated sites

The TechDocs engine creates static files such as HTML, CSS, JSON, and images. TechDocs also needs metadata files like `techdocs_metadata.json` to display the site properly. Therefore, use `techdocs-cli` or the TechDocs container to produce output in the format TechDocs expects.

Reader fetches files via the backend, then applies transformers to adjust HTML before rendering. TechDocs strips JavaScript from HTML brought into Backstage for security reasons. Do not rely on arbitrary JavaScript in documentation for interactive features.

### 6.2. When does Reader fail to find documentation?

If the entity page has no TechDocs tab or Reader reports an error, check in order:

- Is the Component registered in the Catalog?
- Is the `backstage.io/techdocs-ref` annotation correct?
- Can the backend access the private source repository?
- Is `mkdocs.yml` in the location CLI/backend expects?
- Does `docs/index.md` exist?
- Has the site been generated and published?
- Is the backend reading from the right publisher/storage?

Being able to open Markdown in Git does not prove that a TechDocs site has been generated or that Reader can load it.

## 7. Configuring TechDocs in the development environment

TechDocs has three primary configuration groups:

| Setting | Role |
| --- | --- |
| `builder` | Selects where documentation is built: TechDocs backend or external pipeline |
| `generator` | Selects the documentation engine and how the engine runs |
| `publisher` | Selects where generated site files are stored |

A common basic configuration in `app-config.yaml`:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Meaning:

- `builder: local`: TechDocs backend builds the site, publishes to storage, and serves Reader.
- `generator.runIn: docker`: backend runs the generator inside the TechDocs Docker image.
- `publisher.type: local`: site is stored on the Backstage server's filesystem.

This configuration is convenient to begin development or experimentation. With `builder: local` and `publisher: local`, the first time Reader requests documentation, the backend can perform generation and save the site into the configured local directory.

### 7.1. Running the generator locally instead of Docker

In some development environments or containerized deployments, running Docker inside the Backstage container may not be suitable. You can configure the generator to run directly in the environment:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'local'
  publisher:
    type: 'local'
~~~

The environment must then have compatible dependencies installed, including MkDocs and `mkdocs-techdocs-core`. If documentation uses additional plugins or tools, those must also be present in the build environment.

Do not switch `runIn` to `local` expecting Backstage to automatically install missing packages. Manage Python, MkDocs, and plugin versions in the development/build environment.

## 8. Distinguishing local preview, local builder, and external builder

Three easily confused concepts:

| Execution mode | Purpose | Where site is built |
| --- | --- | --- |
| `techdocs-cli serve` | Preview while writing documentation | Developer machine |
| `techdocs.builder: local` | Backstage auto-generates on demand to serve an entity | TechDocs backend |
| `techdocs.builder: external` | Backstage reads site generated and published by an external pipeline | CI/CD pipeline |

`techdocs-cli serve` is a preview tool. Running it does not mean production Backstage uses local or external builder.

### 8.1. When is local builder appropriate?

The local builder is appropriate for:

- Trying out TechDocs on a newly installed Backstage instance.
- Developing modules or testing initial configurations.
- Small environments with low documentation volume and traffic.
- Debugging issues between Markdown source, MkDocs, and Reader.

It is a simple way to get an end-to-end experience without setting up dedicated storage and pipelines yet.

### 8.2. When is external builder appropriate?

For production environments, Backstage recommends generating documentation in CI/CD tied to the repository. The pipeline builds a static site and publishes it to storage like AWS S3, Google Cloud Storage, or Azure Blob Storage. The TechDocs backend reads the site from storage and returns it to Reader.

Benefits:

- Documentation builds are tied to specific commits and pull requests.
- Documentation errors can block the pipeline before release.
- The Backstage backend does not have to run the generator for documentation read requests.
- External storage can be shared across multiple Backstage instances.
- Build and serving can scale independently.

In the external configuration, TechDocs Reader is essentially an experience for reading sites already generated and stored in the publisher. Editing Markdown in Git does not immediately change the production site; the pipeline must generate and publish a new version.

## 9. Building and publishing documentation in CI/CD

TechDocs CLI has two main commands for pipelines:

- `generate`: creates a static site from source.
- `publish`: uploads the generated site to a storage publisher.

Example pipeline running in a Linux CI environment:

~~~bash
# Install TechDocs CLI and MkDocs dependencies
npm install -g @techdocs/cli
python -m pip install "mkdocs-techdocs-core==1.*"

# Generate site from repository source
techdocs-cli generate --no-docker --verbose

# Publish site to AWS S3
techdocs-cli publish \
  --publisher-type awsS3 \
  --storage-name "$TECHDOCS_S3_BUCKET_NAME" \
  --entity default/Component/orders-api \
  --skip-if-unchanged
~~~

In this example:

- `TECHDOCS_S3_BUCKET_NAME` is an environment variable provided by CI.
- `--entity` uses the `namespace/kind/name` format of the Catalog entity.
- `--skip-if-unchanged` allows skipping upload if generated content is unchanged compared to the already-published version.

The `generate` command automatically computes a content hash to identify site content. When using `--skip-if-unchanged` during publish, the CLI compares etags and skips unnecessary uploads.

### 9.1. Storage read and write permissions

In the external architecture:

- CI/CD needs **write** permission to publish the site.
- TechDocs backend needs **read** permission to retrieve the site and serve Reader.
- Backstage users access documentation through the backend according to system configuration.

Do not grant storage write permissions to the TechDocs backend if it only needs to read. Keep buckets/containers private and scope credentials strictly to each component's role.

### 9.2. Tying builds to documentation changes

Pipelines can run on changes to:

- Files in the `docs/` directory.
- `mkdocs.yml`.
- `catalog-info.yaml` if annotations or entity references change.
- Other source files included by MkDocs during builds.

A good documentation pipeline should:

1. Check out the exact commit.
2. Install version-pinned engine and plugins.
3. Generate the site.
4. Fail the pipeline on errors or critical warnings.
5. Publish the site under the exact entity.
6. Retain logs and commit/build identifiers for investigation when needed.

## 10. Checking documentation quality before bringing it into Reader

Before merging a pull request, verify both content and rendering:

| Item | What to confirm |
| --- | --- |
| Entry point | `docs/index.md` exists and provides orientation |
| Navigation | All paths in `mkdocs.yml` exist |
| Markdown links | Internal links point to the right pages |
| Images | Image files are in the repository and paths are valid |
| Code blocks | Languages are declared properly; examples are readable and runnable |
| Entity metadata | TechDocs annotation points to the right source |
| Ownership | Component has an appropriate owner |
| Build | TechDocs CLI generate succeeds |
| Reader | Site displays properly in Backstage preview |
| Secrets | No tokens, passwords, or sensitive data in documentation |

Technical documentation often contains terminal commands, internal URLs, architecture diagrams, and operational details. Review content just like source code: check accuracy, necessity, and intended audience permissions.

## 11. Common issues and troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| CLI reports `mkdocs.yml` not found | Running outside repository root or config file not yet created | Move to root containing `mkdocs.yml` |
| Build reports missing `docs/index.md` | Entry page not created or `docs_dir` points elsewhere | Create index or fix docs directory setting |
| Navigation reports page not found | Filename or path in `nav` is wrong | Cross-check paths with directory structure |
| Entity lacks TechDocs tab | Entity lacks annotation or frontend lacks TechDocs config | Check entity and frontend installation |
| Reader reports site not found | Not generated/published yet or wrong entity reference | Check tasks/pipelines, storage, and `--entity` |
| Reader cannot load private source | Backend lacks SCM integration or repository read credentials | Check repository read permissions |
| CLI preview fails to run | Docker not running or image missing | Start Docker or use `--no-docker` with installed dependencies |
| Markdown changes do not appear | Preview server did not reload or using old image | Check logs, restart preview, and update image if needed |
| Production site remains stale | Pipeline has not published a new version | Check triggers, generate, and publish jobs |
| MkDocs plugin stripped from build | Plugin not on TechDocs allowlist | Use supported plugin or configure controlled allowlist |
| Broken image or link in Reader | Relative path wrong for page/site location | Check URLs after build and navigation |
| Symlink breaks build | Symbolic link points outside source tree | Ensure symlink resolves inside the repository source |

Do not try to fix Reader errors by tweaking UI alone. Identify whether the fault is in source, engine, publisher, backend, or frontend before changing configuration.

## 12. End-to-end hands-on workflow

Complete this exercise with a Component named `orders-api`:

1. Create or open the Component's repository.
2. Confirm `catalog-info.yaml` has `backstage.io/techdocs-ref: dir:.`.
3. Create `mkdocs.yml` at the repository root.
4. Create the `docs/` directory and `docs/index.md`.
5. Add at least two pages, e.g. `getting-started.md` and `architecture.md`.
6. Update `nav` in `mkdocs.yml`.
7. Run `npx @techdocs/cli serve` at the repository root.
8. Open the Backstage preview at `http://localhost:3000`.
9. Verify Reader displays content and navigation properly.
10. Edit a Markdown section and check preview reload.
11. Run generate to confirm the site builds.
12. Commit changes and open a pull request per team workflow.
13. After merge, confirm the production pipeline published the site and reopen the Component in Backstage.

Expected result: The Component has a clear documentation source, the site builds successfully, and users can read documentation via TechDocs Reader.

## 13. Practice exercises

### Exercise A — Create a minimal TechDocs site

A repository already has a Component in the Catalog but has no documentation yet.

Requirements:

1. Create `mkdocs.yml` with `site_name` and `nav`.
2. Create `docs/index.md`.
3. Add the `backstage.io/techdocs-ref: dir:.` annotation.
4. Explain the role of each file in the structure.

### Exercise B — Preview in development environment

You have written documentation and want to inspect it in a Backstage-like UI before opening a pull request.

Requirements:

1. Run `npx @techdocs/cli serve`.
2. Describe the two servers started and their default ports.
3. Explain when to use `--no-docker`.
4. Distinguish `serve` and `serve:raw`.

### Exercise C — Find why Reader does not display

A Component appears in the Catalog but the TechDocs tab reports site not found.

Requirements:

1. Check the annotation and source path.
2. Check `mkdocs.yml` and `docs/index.md`.
3. Determine whether the site has been generated and published.
4. Check whether the backend has read permission to source/storage.
5. Diagram the request flow from Reader to `techdocs-backend`.

### Exercise D — Choose local or external builder

A team has 15 services and wants to deploy TechDocs to production running multiple Backstage replicas.

Requirements:

1. Analyze drawbacks of using the local filesystem publisher.
2. Propose CI/CD generating and publishing sites to object storage.
3. Distinguish storage permissions for CI and TechDocs backend.
4. Explain why Reader can remain unchanged when switching from local to external builder.

### Exercise E — Design a pull request for documentation

An API change makes examples in the documentation inaccurate.

Requirements:

1. Identify which pages need updating.
2. Propose a checklist for reviewing Markdown, navigation, and images.
3. Design a pipeline checking the build before merging.
4. Define how to verify new content appears in TechDocs Reader after publishing.

## 14. Key takeaways

TechDocs uses the docs-like-code model: Markdown documentation is stored with the repository, `mkdocs.yml` defines site/navigation, and `backstage.io/techdocs-ref` links the source with a Catalog entity. `techdocs-cli serve` supports previewing in development; the TechDocs engine generates the static site; the publisher stores the site; TechDocs Reader reads the site via `techdocs-backend` and displays it in Backstage.

Use local preview to catch issues early while writing documentation. When moving to production, build and publish in CI/CD, use appropriate storage, and scope credentials to required permissions. Documentation then becomes a reviewable, versioned asset accessible directly from the developer portal.

## Official reference documentation

- [TechDocs Overview](https://backstage.io/docs/features/techdocs/)
- [Creating and Publishing Documentation](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/)
- [Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
