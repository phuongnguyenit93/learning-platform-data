# Distinguishing Builder, Generator, and Publisher

## 1. Lesson objectives

In the **DEVOPS_BACKSTAGE** module, Backstage combines **Software Catalog**, ownership metadata, **Software Templates**, and **TechDocs** into a self-service developer experience. TechDocs turns Markdown documentation managed alongside source code into a documentation website discoverable from the entity page in the Catalog.

When configuring TechDocs, three components are often confused: **builder**, **generator**, and **publisher**. They handle three distinct decisions:

- **Builder:** decides who coordinates building the documentation: the TechDocs backend or an external process such as CI/CD.
- **Generator:** chooses the engine and execution environment to convert source documentation into a static site.
- **Publisher:** chooses where to store the generated site so the TechDocs backend can serve it to readers.

Confusing these three components can result in a valid MkDocs config with no build pipeline, a successful build published to the wrong storage, or a backend looking for a site in a location where nothing was ever uploaded.

After this lesson, learners can distinguish the three responsibilities, understand the Basic/local and Recommended/external flows, configure engines/runtimes/storage, design generate/publish pipelines, and diagnose failures across the exact Prepare, Generate, Publish, and Read stages.

## 2. Three components answer three questions

| Component | Question to answer | Primary configuration | Examples |
| --- | --- | --- | --- |
| **Builder** | Who orchestrates build and publish? | `techdocs.builder` | `local`, `external` |
| **Generator** | Which engine is used and where does it run? | `techdocs.generator` | MkDocs, Zensical; Docker or local runtime |
| **Publisher** | Where is the built site stored? | `techdocs.publisher` | Local filesystem, GCS, S3, Azure Blob Storage |

Imagine source documentation consisting of `mkdocs.yml` and a `docs/` folder. The builder determines whether the backend or CI/CD initiates the workflow. The generator reads Markdown, applies themes/plugins, and produces HTML, CSS, JavaScript, and static assets. The publisher stores the resulting files in storage under the entity identifier used by TechDocs.

~~~mermaid
flowchart LR
  Source["Source docs<br/>mkdocs.yml + docs/"]
  Builder["Builder<br/>orchestrate"]
  Generator["Generator<br/>engine + runtime"]
  Site["Generated static site"]
  Publisher["Publisher<br/>storage adapter"]
  Storage["Storage<br/>local / GCS / S3 / Azure"]
  Reader["TechDocs reader"]
  Source --> Builder --> Generator --> Site --> Publisher --> Storage --> Reader
~~~

Builder, generator, and publisher work together but do not replace each other. Switching the builder from `local` to `external` does not switch MkDocs to another engine; changing `generator.runIn` from Docker to local does not move building from the backend to CI/CD; changing the publisher only changes where the site is stored, without generating a site if no generator runs.

## 3. Builder: where the build process is orchestrated

The builder is configured via `techdocs.builder` in `app-config.yaml`. With the default strategy, there are two main values:

- `local`: the TechDocs backend handles preparing source, invoking the generator, publishing the site, and serving the result.
- `external`: the TechDocs backend assumes the site has already been built and published by another process; the backend only reads static files from the publisher.

### 3.1. Local builder — Basic setup

~~~yaml
techdocs:
  builder: 'local'
~~~

When a user opens an entity's TechDocs page, the backend may perform these steps:

1. Read `backstage.io/techdocs-ref` to determine the source documentation.
2. Prepare the source from the repository or location.
3. Invoke the generator to build the site.
4. Invoke the publisher to store the output.
5. Read the site from storage and return the content to the TechDocs frontend.

This model is convenient for quick starts because no separate pipeline is needed per repository. In exchange, the backend performs the build work and requires CPU, memory, filesystem resources, source read permissions, and storage write permissions.

### 3.2. External builder — Recommended setup

~~~yaml
techdocs:
  builder: 'external'
~~~

In this model, each repository or pipeline is assigned responsibility for:

1. Checking out source documentation.
2. Running the TechDocs generator/CLI.
3. Publishing the site to the storage used by the TechDocs backend.

The TechDocs backend does not attempt to generate and publish the site when a user opens a page. It reads the static site already present in the publisher. Therefore, the pipeline must run successfully before users can view the new documentation version.

This is the recommended model for production in TechDocs documentation because build work is distributed across CI/CD, dependencies and permissions can be controlled per repository, and build load on the Backstage backend is reduced.

### 3.3. Comparing local and external

| Criterion | `builder: local` | `builder: external` |
| --- | --- | --- |
| Where build is orchestrated | TechDocs backend | CI/CD or process outside Backstage |
| Timing | When backend handles request/refresh per default strategy | Per pipeline trigger |
| Source checkout | Backend performs Prepare | CI runner checks out |
| Generate | Backend invokes generator | CI runner invokes CLI/engine |
| Publish | Backend invokes publisher | Pipeline invokes CLI/publisher |
| Reading experience | Backend builds then serves site | Backend reads already-published site |
| Suitability | Local development, experimentation, small scale | Production, many repositories, standardized pipelines |
| Owner responsibility | Maintain source and TechDocs config | Maintain source along with build/publish pipeline |

### 3.4. Do not confuse builder with generator runtime

These two settings control two different aspects:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
~~~

- `builder: local`: the TechDocs backend orchestrates the build.
- `generator.runIn: docker`: the generator runs inside a Docker container.

If `runIn` is changed to `local`, the backend is still the builder; only how the engine is executed changes. MkDocs and required dependencies must be installed in the backend environment.

## 4. Generator: engine and site generation environment

The generator is responsible for turning source documentation into a static site. It processes Markdown, navigation, themes, plugins, images, diagrams, and configured extensions.

### 4.1. Documentation engine

The engine determines the site-generation tool. TechDocs uses **MkDocs** by default. Engines can be extended via corresponding modules, such as **Zensical** in supported TechDocs versions.

~~~yaml
techdocs:
  generator:
    defaultEngine: 'mkdocs'
~~~

If an organization installs and registers the Zensical engine module, it can set the default engine:

~~~yaml
techdocs:
  generator:
    defaultEngine: 'zensical'
~~~

An entity can also select an engine via the `backstage.io/techdocs-engine` annotation if that engine is registered in the backend:

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-engine: zensical
~~~

The annotation only selects the engine; it does not automatically install the engine package, Docker image, or dependencies. The backend/CI runner must have the corresponding generator.

### 4.2. Runtime: Docker or local

`techdocs.generator.runIn` determines whether the generator runs in Docker or directly in the current environment:

| Value | Behavior | Requirement |
| --- | --- | --- |
| `docker` | Runs TechDocs generator in a container | Runtime has a Docker daemon and permission to create containers |
| `local` | Runs MkDocs in the current environment | Python, MkDocs, `mkdocs-techdocs-core`, and compatible plugins/dependencies installed |

Docker example:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
    dockerImage: 'spotify/techdocs'
~~~

`dockerImage` specifies a custom generator image. This option applies to the MkDocs engine when `runIn` is `docker`; other engines may have their own image configurations.

Example running MkDocs directly:

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'local'
~~~

When choosing the local runtime, install the exact dependency versions in the backend environment. Example for a Python environment:

~~~sh
python -m pip install mkdocs-techdocs-core
~~~

Graphviz, PlantUML, or other packages may also be needed if documentation uses corresponding plugins. Dependencies must be version-pinned and installed in the image/runtime used to run TechDocs.

### 4.3. Docker-in-Docker

If the Backstage backend runs in Docker and the generator uses Docker, the backend container needs access to a Docker daemon to launch the TechDocs container. This situation is commonly called Docker-in-Docker or Docker socket passthrough, depending on deployment.

Options:

- Keep `runIn: docker` and configure appropriate Docker permissions/runtime.
- Use `runIn: local` and install all generator dependencies inside the Backstage image.
- Switch to `builder: external` so CI runners handle generation.

Do not mount the Docker socket with broad permissions just to get TechDocs running without evaluating security boundaries. Access to the Docker daemon can equate to host-level control in many environments.

### 4.4. Engine and runtime are two different layers

| Engine | Runtime | Meaning |
| --- | --- | --- |
| MkDocs | Docker | MkDocs runs inside techdocs-container or a custom image |
| MkDocs | Local | MkDocs runs directly on the backend/CI runner |
| Zensical | Runtime supported by the Zensical module | Configured per module/engine; do not assume all MkDocs options apply identically |

Do not confuse `defaultEngine` with `runIn`: one field chooses the generation tool; the other chooses where the generator executes.

## 5. Publisher: where the generated site is stored

The publisher is the storage and retrieval layer for the static site. It does not parse Markdown or generate HTML; the publisher takes the output directory from the generator and stores it under the entity identifier.

Common publishers:

| Publisher type | Storage location | Suitable for |
| --- | --- | --- |
| `local` | Filesystem of the TechDocs backend | Development or a simple single instance |
| `googleGcs` | Google Cloud Storage bucket | Production on GCP or infrastructure using GCS |
| `awsS3` | Amazon S3 bucket | Production on AWS |
| `azureBlobStorage` | Azure Blob Storage container | Production on Azure |

### 5.1. Local publisher

~~~yaml
techdocs:
  publisher:
    type: 'local'
    local:
      publishDirectory: '/var/lib/backstage/techdocs'
~~~

The local publisher stores sites on the backend's filesystem. This is a simple choice for local development or single-instance environments. With multiple replicas, each pod/container's local filesystem may not be synchronized; a site published on one instance may not exist on another.

If using the local publisher in production, you must manage persistent volumes, read/write permissions, backups, and consistency across backend replicas. In multi-instance architectures, external object storage is usually more suitable.

### 5.2. Google Cloud Storage

~~~yaml
techdocs:
  publisher:
    type: 'googleGcs'
    googleGcs:
      bucketName: backstage-techdocs
~~~

The backend needs read access to the published site; the builder/pipeline needs write access. Grant IAM following least privilege and use appropriate workload identity/service accounts instead of committing service account keys into repositories.

### 5.3. AWS S3

~~~yaml
techdocs:
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

A pipeline using the external builder needs permission to upload objects to the allowed bucket/prefix. The TechDocs backend needs permission to read objects and necessary metadata. IAM roles/workload identity can be used; avoid sharing static access keys in templates or source repositories.

### 5.4. Azure Blob Storage

~~~yaml
techdocs:
  publisher:
    type: 'azureBlobStorage'
    azureBlobStorage:
      containerName: backstage-techdocs
~~~

Details of authentication, account, and endpoint configuration depend on the publisher/version. Grant read access to the TechDocs backend and write access to the CI publisher scoped to the appropriate container.

### 5.5. Publisher is the shared contract between builder and reader

With the local builder, the backend both publishes and reads the site through the configured publisher. With the external builder, the pipeline publishes and the backend reads from the same storage. Therefore, both sides must agree on publisher type, bucket/container or filesystem path, the entity reference used as the storage key, read/write permissions, region/endpoint, and retention/cleanup rules.

If CI publishes to bucket A while the backend reads from bucket B, the pipeline may succeed while the TechDocs page still reports that no site was found.

## 6. Combined configurations: Basic and Recommended

### 6.1. Basic setup for development

~~~yaml
techdocs:
  builder: 'local'
  generator:
    runIn: 'docker'
  publisher:
    type: 'local'
~~~

Flow:

1. Developer opens the Docs tab on an entity.
2. TechDocs backend reads source via `techdocs-ref`.
3. Local builder asks the generator to run MkDocs in Docker.
4. Generator builds the site.
5. Local publisher stores the site on the backend filesystem.
6. Backend returns the site to the TechDocs reader.

The advantage is fewer components to set up. The limitation is that the backend bears the build workload and local storage is not automatically shared across multiple instances.

### 6.2. Recommended setup for production

Backend:

~~~yaml
techdocs:
  builder: 'external'
  publisher:
    type: 'awsS3'
    awsS3:
      bucketName: backstage-techdocs
      region: ap-southeast-1
~~~

CI/CD:

~~~sh
npx @techdocs/cli generate --no-docker --source-dir . --output-dir ./site
npx @techdocs/cli publish \
  --publisher-type awsS3 \
  --storage-name backstage-techdocs \
  --entity commerce/Component/payments-api \
  --directory ./site \
  --skip-if-unchanged
~~~

In this example, the CI runner has checked out the repository into the current directory and installed `@techdocs/cli`, MkDocs, and `mkdocs-techdocs-core`. The pipeline must also supply AWS credentials securely. The `--entity` value uses `namespace/kind/name` order; use the exact entity reference registered in the Catalog.

Flow:

1. A commit changing docs or `mkdocs.yml` triggers the pipeline.
2. Runner checks out source.
3. Generator builds the site in the `site` directory.
4. Publisher uploads the site to S3 under the entity triplet.
5. TechDocs backend with `builder: external` reads the site from the publisher.
6. Developer opens the published documentation on the entity page.

`--skip-if-unchanged` allows the CLI to skip uploading when generated content has not changed per the CLI's hash/etag mechanism. This helps reduce pipeline time and bandwidth.

### 6.3. Why does the Recommended setup require CI/CD?

When `builder: external`, the TechDocs backend does not build on behalf of repositories. If a pipeline is not created or does not publish, the publisher has no new version for the reader to display.

Each repository needs a process that checks out the right source/branch, installs compatible engine/plugins, generates the site, publishes under the right `namespace/kind/name`, and uses credentials with write permission to the right bucket/container. The pipeline can be triggered only when docs or build configuration changes.

## 7. Role of techdocs-ref across the three components

`backstage.io/techdocs-ref` is the annotation pointing to the source documentation for an entity. It is directly tied to the **Prepare** step when downloading source for generation.

~~~yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
~~~

In the local builder, the TechDocs backend uses this reference to locate the source. In the external builder, the CI pipeline usually checks out source from its own repository context; the backend mainly reads the published static site. Even so, the annotation remains meaningful as source metadata and is recommended to keep on the entity.

Do not use `techdocs-ref` to point to a bucket URL or built HTML page. Source reference and storage location are two separate concepts:

| Value | Stage | Examples |
| --- | --- | --- |
| `backstage.io/techdocs-ref` | Prepare/source | `dir:.` or SCM URL |
| `techdocs.builder` | Orchestration | `local` or `external` |
| `techdocs.generator` | Generate | MkDocs/Zensical and runtime |
| `techdocs.publisher` | Publish/read | Local, GCS, S3, Azure |

## 8. Access permissions and security across each stage

No single credential is inherently needed across the entire flow. Each runtime has a specific responsibility:

| Runtime | Resources to access | Required permissions |
| --- | --- | --- |
| TechDocs backend with local builder | SCM source, generator runtime, publisher storage | Read source; run generator; write and read site |
| CI runner with external builder | Source repository, generator dependencies, publisher storage | Check out source; run generator; upload site |
| TechDocs backend with external builder | Publisher storage | Read published site |
| Developer | Backstage and documentation systems per policy | Read permitted entities/sites |

Principles:

- Do not embed PATs, cloud access keys, or private keys into `techdocs-ref`, `mkdocs.yml`, or the repository.
- Use secret managers, workload identity, or appropriate service accounts for CI/backend.
- Separate CI storage write permissions from TechDocs backend read permissions if the platform supports it.
- Restrict bucket/container permissions by prefix and environment where possible.
- Control MkDocs dependencies/plugins; the generator processes repository content so plugins and documentation sources must be reviewed.
- Protect the local publisher's filesystem and avoid mounting storage with overly broad permissions.
- TechDocs frontend sanitizes HTML before display; do not disable the sanitizer to fix rendering issues.

With the external builder, security depends on both the pipeline and storage. Anyone with permission to modify the publish workflow can alter the site content developers read; enforce branch protection, code review, and CI secret protection.

## 9. Choosing a model for DEVOPS_BACKSTAGE needs

| Context | Builder | Generator | Publisher | Rationale |
| --- | --- | --- | --- | --- |
| Developer testing TechDocs locally | `local` | Docker or local | `local` | Easy to start, minimal infrastructure dependencies |
| Backstage running in Docker without a Docker daemon inside | `local` | `local` | Local or external storage | Avoids Docker-in-Docker; must install all MkDocs dependencies |
| Production portal with many repositories | `external` | CI runner with version-pinned engine | GCS/S3/Azure | Distributes builds, backend only reads sites |
| Organization with teams using custom MkDocs plugins | `external` | Custom CI image or managed engine | External storage | Each pipeline controls dependencies |
| Some teams lack CI pipelines while others are standardized | Custom/hybrid build strategy | Local or CI depending on entity | External storage | Gradual transition without forcing all repos to the same maturity |

### Hybrid build strategy

TechDocs supports customizable build strategies. An organization can build locally for new repositories or teams without pipelines yet, while building externally for production repositories with standardized CI/CD.

This is not a built-in third builder value in default configuration. You must implement a custom build strategy using the TechDocs API in use and define rules selecting local/external per entity. Implement only when there is a clear operational need and tests for both flows.

## 10. Common issues by component

| Symptom | Component to check | Cause and resolution |
| --- | --- | --- |
| Open Docs but backend does not build | Builder | Using `external` while pipeline has not generated/published yet |
| Backend errors when opening Docs | Builder/Prepare | Wrong `techdocs-ref`, SCM integration, or source read permission |
| `mkdocs.yml` not found | Prepare | Reference points to wrong directory or repo checkout missing file |
| Generator fails to start | Generator runtime | Docker daemon unreachable or local dependencies missing |
| MkDocs plugin not recognized | Generator engine/environment | Plugin not installed in Docker image or CI environment |
| Build succeeds but reader reports no docs | Publisher | Pipeline published to wrong bucket/container/entity triplet or backend reads different storage |
| CI publish gets AccessDenied | Publisher credentials | Runner lacks object write permission or wrong region/container |
| Backend cannot read site | Publisher credentials | Backend lacks object read permission or storage config mismatch |
| Docs stale despite successful pipeline | Pipeline/publisher/cache | Published under wrong entity key, branch, or pipeline did not upload new content |
| Only one backend replica sees docs | Local publisher | Filesystem is not shared across replicas |
| Local build differs from CI | Generator | Different engine/plugin versions, dependencies, or configuration |
| Zensical not selected | Generator engine registration | Module not installed/registered or wrong annotation/default engine |

### Ordered diagnostic process

1. **Builder:** confirm whether the backend is using `local` or `external`.
2. **Prepare:** check the entity reference and source path.
3. **Generator:** confirm engine, version, runtime, and dependencies.
4. **Build output:** verify the site directory contains HTML and required assets.
5. **Publisher:** confirm matching storage type, bucket/container, and entity triplet.
6. **Credentials:** verify read/write permissions for the respective runtime.
7. **Reader:** verify the TechDocs backend/frontend can read the site from storage.
8. **Cache/refresh:** confirm the new version has been published and the reader is not serving stale data.

Do not fix a publisher error by changing the generator, or fix a build error by adding storage permissions when logs show MkDocs never ran. Identify the exact failing stage before changing configuration.

## 11. Hands-on exercise

**Scenario:** DEVOPS_BACKSTAGE has 120 Components. Initially teams used the TechDocs local builder and local publisher. When the portal scaled to multiple replicas, documentation became inconsistent across instances. The organization wants to migrate gradually to CI/CD builds and an S3 publisher.

**Requirements:**

1. Explain the responsibilities of builder, generator, and publisher in the current configuration.
2. Propose a Basic configuration so developers can still test documentation locally.
3. Design a production configuration with `builder: external` and `publisher.type: awsS3`.
4. Choose the engine and runtime for CI runners; pin MkDocs/plugin versions.
5. Write a pipeline comprising checkout, generate, and publish using TechDocs CLI.
6. Identify the AWS permissions required for the CI runner and TechDocs backend.
7. Point out where `backstage.io/techdocs-ref` is used in both models.
8. Design how to migrate repositories one by one to the external builder and verify pipeline publishing before switching the backend.
9. Create tests for generate failures, AccessDenied on publish, and wrong entity triplet.
10. Propose a rollback approach if a team is not ready to maintain a pipeline.

**Completion criteria:** Learners accurately explain the three responsibilities; local/external configs are not confused; CI builds the site and publishes under the right entity key; backend reads the right storage; credentials are scoped per runtime; the transition does not lose already-published documentation.

## 12. Configuration review checklist

- [ ] `techdocs.builder` is chosen deliberately (`local` or `external`).
- [ ] The team understands builder decides build orchestration, not the engine.
- [ ] `generator.defaultEngine` matches an installed/registered engine.
- [ ] `generator.runIn` fits the actual runtime and dependencies.
- [ ] Docker image is version-pinned if reproducibility is needed.
- [ ] Local generator has all MkDocs/plugin dependencies.
- [ ] Publisher type is consistent between builder/pipeline and TechDocs backend.
- [ ] Storage has proper read/write permissions per principal.
- [ ] External builder has a CI pipeline to check out, generate, and publish.
- [ ] `--entity` uses exact `namespace/kind/name`.
- [ ] `techdocs-ref` points to source documentation, not the built site.
- [ ] Local publisher uses persistent/shared storage if running multiple replicas.
- [ ] Logs/metrics exist to identify failures at Prepare, Generate, Publish, or Read.
- [ ] Secrets, IAM, SCM permissions, and dependencies are controlled.
- [ ] A migration/rollback plan exists for repositories not yet migrated.

## 13. Key takeaways

**Builder** decides who orchestrates the build: the TechDocs backend (`local`) or CI/CD (`external`). **Generator** decides the engine and runtime that build the site: for example MkDocs running in Docker or a local environment. **Publisher** decides where the site is stored: filesystem, GCS, S3, or Azure Blob Storage. All three settings must align: the builder must invoke the right generator, the publisher must be accessible to both writer and reader, and the entity key must match. With these three responsibilities clearly separated, DEVOPS_BACKSTAGE can start simply with a local setup and transition to CI/CD and external storage without confusing build, generate, and publish.

## References

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — TechDocs Getting Started](https://backstage.io/docs/features/techdocs/getting-started/)
- [Backstage — Configuring CI/CD to Generate and Publish TechDocs Sites](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Documentation](https://backstage.io/docs/features/techdocs/)
