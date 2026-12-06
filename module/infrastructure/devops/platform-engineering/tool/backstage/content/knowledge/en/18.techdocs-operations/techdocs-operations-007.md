# Isolating Documentation Builds with Third-Party MkDocs Plugins

## 1. Lesson Objectives

TechDocs enables development teams to write documentation in Markdown alongside a service's repository, then generate a static website to render inside Backstage. MkDocs offers plugins to extend the build process: auto-organizing navigation, creating redirects, rendering diagrams, adding macros, or transforming content according to organization-specific rules. When using third-party plugins, the platform team must manage Python dependencies, MkDocs configuration, and the execution environment.

An MkDocs plugin executes during documentation generation. Plugins can read the source tree, process repository-supplied configuration, make network calls, or execute arbitrary code. Consequently, installing plugins onto a shared Backstage machine or letting every repository declare arbitrary plugins significantly widens the trust boundary. Builds must be isolated, allowed plugins controlled, dependency versions pinned, and storage write credentials separated from the environment running build code.

This lesson belongs to the **TechDocs Operations** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a developer portal combining the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience. After this lesson, you will be able to:

- Describe TechDocs's Prepare, Generate, and Publish flow.
- Distinguish `techdocs.builder` from `techdocs.generator.runIn`.
- Explain how third-party MkDocs plugins are installed and loaded in the build runtime.
- Configure a custom Docker image for the TechDocs generator.
- Use `dangerouslyAllowAdditionalPlugins`, `defaultPlugins`, and related allowlists within proper scope.
- Choose between building inside the TechDocs backend and building in CI/CD.
- Design an isolated build environment restricting network, filesystem, credentials, and resources.
- Distinguish build-time MkDocs plugins from read-time TechDocs Addons.
- Diagnose stripped plugins, missing dependencies, Docker errors, and local-vs-CI discrepancies.
- Build a secure pipeline for testing and publishing documentation.

## 2. TechDocs Build Flow and Execution Boundaries

### 2.1. The Three Stages of TechDocs

Documentation generation has three stages:

1. **Prepare**: fetches Markdown sources and docs config from the repository specified by the Catalog entity.
2. **Generate**: runs MkDocs to produce static HTML, CSS, JavaScript, and related assets.
3. **Publish**: uploads build outputs to storage readable by Backstage.

During Generate, MkDocs loads plugins installed in the Python environment and declared in `mkdocs.yml`. Plugins can read files, construct navigation, transform Markdown, generate pages, or emit extra assets. Therefore, this is a code execution boundary that must be protected.

```mermaid
flowchart LR
    A["Software Catalog entity"] --> B["Prepare"]
    B --> C["Repository source<br/>docs/ + mkdocs.yml"]
    C --> D["Isolated build runtime"]
    D --> E["MkDocs + TechDocs Core"]
    E --> F["Third-party plugins"]
    F --> G["Static HTML + assets"]
    G --> H["Publish"]
    H --> I["Object storage"]
    I --> J["TechDocs Reader"]
```

The `backstage.io/techdocs-ref` annotation in `catalog-info.yaml` specifies the documentation source. Typically, `dir:.` points to the directory containing `catalog-info.yaml`, `mkdocs.yml`, and documentation files in the same repository. The Catalog entity provides `namespace`, `kind`, and `name` so TechDocs stores the site at the proper location.

### 2.2. Distinguishing Builder and Generator Runtime

Two settings are frequently confused:

| Setting | Values | Determines |
| --- | --- | --- |
| `techdocs.builder` | `local` or `external` | Which component is responsible for building and publishing |
| `techdocs.generator.runIn` | `docker` or `local` | When the backend builds, whether MkDocs runs inside Docker or the backend's environment |

With `builder: local`, the TechDocs backend executes Generate and Publish when users open documentation pages under the default build strategy. `generator.runIn: docker` runs MkDocs inside the TechDocs container; `runIn: local` runs MkDocs within the backend process's environment.

With `builder: external`, the backend does not automatically run Generate and Publish under the default build strategy. The repository's CI/CD runs TechDocs CLI and pushes the site to storage. The backend primarily reads static sites to serve the TechDocs Reader.

**Isolating builds does not mean merely setting `builder: local`.** You must explicitly decide whether plugin code executes in a dedicated Docker container, an ephemeral CI runner, or directly inside the backend process.

### 2.3. MkDocs Plugins vs. TechDocs Addons

| Component | Execution time | Impact scope | Examples |
| --- | --- | --- | --- |
| MkDocs plugin | Build time | Source tree, MkDocs config, HTML output | Generating navigation, redirects, content rendering |
| Markdown extension | Build time | Converting Markdown to HTML | Mermaid, admonitions, extended syntax |
| TechDocs Addon | Read time | TechDocs Reader UI in browser | Adding React components, dynamic info |

If you need to generate static pages or transform content during the build, an MkDocs plugin is appropriate. If you need to display dynamic data from Backstage APIs or add interactivity to the Reader, evaluate a TechDocs Addon first. Addons run on the frontend and have a different permission model than Python plugins running in the generator; both still require separate review and dependency management.

## 3. Installing Plugins in the Right Build Environment

### 3.1. Identifying the Python Distribution and Plugin ID

An MkDocs plugin typically has two names:

- The package/distribution name installed via `pip`.
- The plugin ID declared in `mkdocs.yml`.

These two names are not necessarily identical. Read the plugin's documentation to verify both, along with system dependencies, Python versions, and configuration options.

Example with `mkdocs-awesome-pages-plugin`:

```bash
pip install mkdocs-awesome-pages-plugin
```

In `mkdocs.yml`, the plugin is declared using its corresponding ID:

```yaml
site_name: payments-api
docs_dir: docs

plugins:
  - techdocs-core
  - awesome-pages

nav:
  - Home: index.md
```

Installing the package only makes the plugin available in the Python environment. The plugin still must be declared in MkDocs config or injected via TechDocs default plugins config. Conversely, listing a plugin ID in `mkdocs.yml` without installing its package results in a missing-plugin error.

### 3.2. Installing Plugins When Building in CI/CD

If CI runs `@techdocs/cli` directly on the runner, install plugins in the exact runtime executing the CLI. Dependencies can be installed using a version-pinned requirements file:

```text
mkdocs-awesome-pages-plugin==<approved-version>
```

Then create an isolated environment for the job and run the CLI with `--no-docker` to use packages installed in that environment:

```bash
python -m pip install --requirement requirements-techdocs.txt
npm install --global @techdocs/cli
techdocs-cli generate --source-dir . --output-dir ./site --no-docker --defaultPlugin awesome-pages
```

`--no-docker` means the engine and plugins run in the runner's current environment. This is useful when CI already provides an isolated container/job environment and manages dependencies there. Do not use it to run plugins directly on a shared Backstage server or a build machine holding broad credentials.

Depending on repository organization, `--defaultPlugin` can add a default plugin for that build and include it in the allowed set. Inspect the generated config output and confirm the corresponding package is installed. If a plugin is permitted only for certain projects, restrict this flag to the job/build profiles for those projects.

### 3.3. Installing Plugins in a Custom Docker Image

If TechDocs backend or TechDocs CLI runs the generator inside Docker, plugins must reside inside the image used for builds. You can build a custom image extending the TechDocs container:

```dockerfile
FROM spotify/techdocs:<pinned-techdocs-version>

COPY requirements-techdocs.txt /tmp/requirements-techdocs.txt

RUN pip install --no-cache-dir \
    --requirement /tmp/requirements-techdocs.txt
```

Example `requirements-techdocs.txt`:

```text
mkdocs-awesome-pages-plugin==<approved-version>
```

Build and publish the internal image:

```bash
docker build -t registry.example.com/platform/techdocs-mkdocs:<image-version> .
docker push registry.example.com/platform/techdocs-mkdocs:<image-version>
```

The image must be compatible with the TechDocs container version, MkDocs, Python, and dependencies required by the plugin. Pin both the base image and package versions; in strict pipelines, use image digests and hash-pinned lockfiles for reproducible builds.

Never install packages dynamically from PyPI every time a user opens a TechDocs page. Pre-building the image allows inspecting dependencies, scanning vulnerabilities, and reviewing changes before rollout.

### 3.4. Choosing the Installation Environment by Build Mode

| Build mode | Where plugin is installed | Runtime selection config |
| --- | --- | --- |
| Backend local + Docker | Custom TechDocs image | `techdocs.generator.dockerImage` |
| Backend local + local runtime | Backstage backend's Python environment | `techdocs.generator.runIn: local` |
| CI + Docker | Custom image used by CLI | `techdocs-cli generate --docker-image ...` |
| CI + `--no-docker` | CI runner/job's Python environment | `techdocs-cli generate --no-docker` |

A common mistake is installing the plugin in the Backstage container while the generator actually runs in a separate `spotify/techdocs` container. The reverse also happens: the plugin is installed in a custom image while the backend still runs the generator locally. Always verify the exact environment executing MkDocs.

## 4. Allowing Plugins in TechDocs

### 4.1. Default Allowlist

TechDocs checks plugins declared in `mkdocs.yml`. The current default allowlist includes:

- `techdocs-core`
- `search`
- `material/search`
- `redirects`
- `group`
- `material/group`

Plugins outside the default list are stripped from configuration prior to build, and TechDocs logs a warning. This behavior was introduced as a breaking change in `@backstage/plugin-techdocs-node` 2.0.0, shipped in the Backstage v1.55.0 release.

Consequently, when upgrading Backstage, a plugin that previously worked may suddenly vanish from builds. Monitor warnings in logs and update the allowlist deliberately.

### 4.2. Allowing Additional Plugins for Backend Local Builds

In `app-config.yaml`, audited plugins can be declared:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
```

`dangerouslyAllowAdditionalPlugins` extends TechDocs's allowlist. Add only plugins reviewed for your organization's environment. Official documentation notes that MkDocs plugins execute during Generate and can make outbound calls or execute code; audit both the plugin and any options authors might pass in `mkdocs.yml`.

This is a TechDocs backend-wide setting, not a per-entity permission list. If multiple teams submit docs config to a shared Backstage instance, evaluate the trust boundary of the entire group of repositories built there.

### 4.3. Using `defaultPlugins` When a Plugin Is Organization-Wide

`defaultPlugins` automatically appends plugins to every site's config and allows them:

```yaml
techdocs:
  generator:
    mkdocs:
      defaultPlugins:
        - techdocs-core
        - awesome-pages
```

This suits cases where the organization genuinely wants a plugin enabled across all sites and installed in the image/runtime. If a plugin serves only specific repositories, avoid putting it in global `defaultPlugins`, as every build will load it and inherit the same trust boundary.

When using TechDocs CLI, `--defaultPlugin` adds and allows the plugin for that Generate run. Specific options must align with the CLI version installed in the pipeline.

### 4.4. Distinguishing Plugin Allowlist from Top-Level Keys

Some plugins require top-level MkDocs config keys, such as `hooks`. TechDocs also validates top-level keys in `mkdocs.yml`. Additional keys can be allowed with:

```yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalKeys:
        - hooks
```

These keys pass through without TechDocs validation. Allow only strictly necessary keys after reading the plugin's documentation and reviewing how it processes config. In the CLI, the corresponding flag is `--dangerouslyAllowAdditionalKeys`.

Do not broaden key lists to permit arbitrary configs. Every added key expands the inputs a repository can feed into the build process.

### 4.5. Markdown Extensions Have a Separate Allowlist

Markdown extensions are not MkDocs plugins. TechDocs maintains a separate allowlist for `markdown_extensions`; outside the default set, other extensions may be stripped with warnings.

For additional extensions, backend configuration can use:

```yaml
techdocs:
  generator:
    mkdocs:
      dangerouslyAllowAdditionalExtensions:
        - markdown_inline_mermaid
```

TechDocs CLI provides `--dangerouslyAllowAdditionalExtensions`. For instance, `markdown-inline-mermaid` requires the corresponding package and dependencies in the generator image/runtime, declaration under `markdown_extensions`, and allowance via the extension allowlist. Do not add extension names to `dangerouslyAllowAdditionalPlugins`, as they are separate extension points.

### 4.6. Verifying Plugin Configuration Against Exact Versions

Before enabling a plugin, verify:

1. The plugin supports the installed MkDocs/Python versions.
2. The package is installed in the actual image or runner.
3. The plugin ID in `mkdocs.yml` is exact.
4. The plugin is on the allowlist or added via appropriate configuration.
5. Any top-level keys and Markdown extensions required by the plugin are separately allowed.
6. Plugin options contain no commands, URLs, or paths escaping the granted build scope.
7. The plugin does not depend on system packages missing from the container.

## 5. Choosing a Build Strategy to Isolate Plugins

### 5.1. Backend Local with Docker Generator

A Basic setup can use the local backend with the Docker generator:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
  publisher:
    type: local
```

When a user opens a TechDocs page, the backend prepares source, runs the generator container, and publishes output. The custom image supplies pre-installed plugins.

The advantage is simple setup suitable for experimentation or small teams. However, builds are triggered from the TechDocs serving path, so consider resource consumption, build frequency, source trustworthiness, and backend access to the Docker daemon.

`generator.runIn: docker` creates an isolated dependency environment for the generator, but does not automatically guarantee a secure sandbox. Docker daemon permissions, volume mounts, networking, container user, and capabilities still require infrastructure-level hardening.

### 5.2. CI/CD External Builder

For production systems, Backstage recommends building docs in CI/CD and switching the TechDocs backend to external mode. Repository pipelines run Generate/Publish; Backstage reads static sites from storage.

Backend configuration:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
```

When `builder` is `external`, the backend does not run the generator under the default build strategy. Backend `generator.runIn` and `generator.dockerImage` do not govern which image CI uses; pipelines must specify their own runtime for TechDocs CLI.

This strategy decouples build load and plugin dependencies from the Backstage runtime. Dedicated runners, images, and permissions can be assigned per repository group, while storage write credentials are granted only during the publish stage.

### 5.3. CI Using a Custom Docker Image

Abbreviated pipeline example:

```bash
npm install --global @techdocs/cli

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --docker-image registry.example.com/platform/techdocs-mkdocs:<image-version> \
  --defaultPlugin awesome-pages

techdocs-cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api
```

The image is passed via `--docker-image` and must include the plugin. `--defaultPlugin` adds and permits the plugin for the build according to CLI config. `--entity` must use the exact Catalog entity triplet; `namespace`, `kind`, and `name` must match the documented entity.

In real pipelines, separate Generate and Publish into two jobs/stages whenever possible. Generate runs with source and build dependencies; Publish receives only the generated artifact and is the only stage granted storage write credentials.

### 5.4. CI Using `--no-docker`

If the CI runner is already an ephemeral container/job environment with all dependencies installed, run:

```bash
python -m pip install --requirement requirements-techdocs.txt
npm install --global @techdocs/cli

techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --no-docker \
  --defaultPlugin awesome-pages
```

`--no-docker` runs the engine and plugins in the current environment. This is not a TechDocs sandbox mode; the runner/job itself must provide isolation. Avoid running this on shared hosts or long-lived runners holding multiple credentials.

### 5.5. Strategy Comparison

| Criterion | Backend local + Docker | CI/CD external + Docker | CI/CD external + no-docker |
| --- | --- | --- | --- |
| Where plugin executes | TechDocs container invoked by backend | Container image in CI | CI runner's environment |
| Dependencies | Custom `dockerImage` | Image specified to CLI | Job's requirements/lockfile |
| Isolation from Backstage backend | Better than local in-process, depends on container config | Clearly separated from backend | Separated if runner/job is isolated |
| Build timing | On TechDocs demand | On pipeline run | On pipeline run |
| Publish credentials | Backend holds publisher permissions | Can be isolated to Publish stage | Can be isolated to Publish stage |
| Best suited for | Experiments, small teams, simple needs | Production, many repositories and plugins | CI strictly managing Python environments |

## 6. Designing Security Boundaries for Third-Party Plugins

### 6.1. Treating Plugins and Configuration as Executable Code

MkDocs plugins install from Python packages but execute inside the build process. Plugins can:

- Read files and configurations within the source tree.
- Read environment variables exposed to the process.
- Make outbound HTTP requests to external services.
- Write files into the workspace or output directory.
- Execute Python logic and transitive package dependencies.
- Process options supplied by documentation authors in `mkdocs.yml`.

Checking package names alone is insufficient. Review versions, source code, transitive dependencies, configuration options, and build runtime permissions.

### 6.2. Restricting Build Container or Runner Privileges

Measures to consider:

- Run each build in an ephemeral container or runner destroyed upon completion.
- Run as a non-privileged user; avoid privileged containers.
- Mount only required source and output directories; never mount the host filesystem.
- Never pass the Docker socket or cluster admin credentials into build containers.
- Enforce CPU, memory, process, disk, and execution-time limits.
- Use a read-only root filesystem where the image supports it; allow writes only to workspace and output paths.
- Restrict network egress to package registries, SCM, or genuinely required services.
- Block plugins from reaching metadata endpoints or unapproved private networks.
- Separate source-read credentials from storage-write credentials; grant write access only in the Publish stage.
- Never run builds from untrusted pull requests with production secrets.

These controls depend on the CI runner and container runtime. A custom Docker image only packages dependencies; it does not enforce all isolation policies automatically.

### 6.3. Separating Build and Publish

Plugins only need read access to source and write access to static output. They rarely need bucket write credentials or Backstage admin permissions. Split the two steps:

```mermaid
flowchart TD
    A["Approved pull request / commit"]
    B["Build job<br/>No storage write credentials"]
    C["Pinned plugin container"]
    D["Inspect site output"]
    E["Static site artifact"]
    F["Publish job<br/>Bucket-scoped credentials"]
    G["TechDocs storage"]

    A --> B --> C --> D --> E --> F --> G
```

After Generate, inspect the artifact before Publish:

- Contains `index.html` and expected pages.
- Does not contain `.env`, tokens, private keys, or internal config files.
- Has no asset paths pointing outside the site.
- Does not leak build logs or sensitive source files.
- Site's entity triplet and metadata match the repository/commit.

Splitting jobs reduces the chance of a plugin stealing publish credentials at runtime. Artifacts passed between jobs should also have clear provenance tied to commit SHA and build timestamp.

### 6.4. Managing Dependencies and the Supply Chain

For approved plugins:

1. Select packages from trusted sources and review maintainers/release history.
2. Pin package versions and transitive dependencies.
3. Use lockfiles or hash-pinned requirements where supported.
4. Scan for vulnerabilities and licenses per organizational policy.
5. Build images with immutable tags or digests.
6. Generate an SBOM and record TechDocs/MkDocs/Python/plugin versions.
7. Rebuild images periodically to pick up security patches.
8. Run regression tests against a representative doc corpus before promoting images.

Do not use the `latest` tag for production generator images, as the same pipeline can produce differing outputs over time.

### 6.5. Controlling Documentation Sources

`mkdocs.yml` and Markdown files can be edited by repository contributors. If every branch or fork is allowed to run builds with broad access, a PR author could alter plugin config to read environment variables or call network endpoints.

Apply these policies:

- Run extended-plugin builds only for trusted branches/repositories.
- Run fork pull requests in jobs with no secrets and no write access.
- Review changes to `mkdocs.yml`, requirements, and Dockerfiles like code changes.
- Maintain a plugin allowlist curated by the platform team.
- Reject unapproved plugins or options capable of crossing filesystem/network boundaries.
- Monitor allowlist warnings and failures instead of ignoring logs.

### 6.6. Keeping Allowlists Minimal

The TechDocs backend allowlist applies to builds executed by the backend under that configuration. If multiple teams with differing trust levels share one instance, a broad global allowlist exposes approved plugins to more repositories than intended.

Consider one of these approaches:

- Standardize on a small, organization-wide core plugin set.
- Use dedicated CI profiles/images for repository groups requiring extra plugins.
- Use a custom build strategy to select build modes per entity if architecture demands it.
- Separate Backstage instances or build services by trust boundary when risk warrants it.

Never treat `dangerouslyAllowAdditionalPlugins` as a per-user or per-entity authorization mechanism. It is a generator configuration allowlist.

## 7. End-to-End Sample Configuration

### 7.1. Documentation Repository

Minimal layout:

```text
payments-api/
├── catalog-info.yaml
├── mkdocs.yml
├── requirements-techdocs.txt
└── docs/
    ├── index.md
    └── architecture.md
```

`catalog-info.yaml` binds the entity to documentation:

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
  owner: group:default/payments
```

`mkdocs.yml` declares the plugin:

```yaml
site_name: payments-api
docs_dir: docs

plugins:
  - techdocs-core
  - awesome-pages
```

If `techdocs-core` is omitted, TechDocs injects it automatically unless `omitTechdocsCorePlugin` is enabled. Keeping the core plugin explicit helps readers see the foundational components of the site.

### 7.2. Custom Image for Backend Local

Dockerfile:

```dockerfile
FROM spotify/techdocs:<pinned-techdocs-version>

COPY requirements-techdocs.txt /tmp/requirements-techdocs.txt

RUN pip install --no-cache-dir \
    --requirement /tmp/requirements-techdocs.txt
```

`app-config.yaml`:

```yaml
techdocs:
  builder: local
  generator:
    runIn: docker
    dockerImage: registry.example.com/platform/techdocs-mkdocs:<image-version>
    mkdocs:
      dangerouslyAllowAdditionalPlugins:
        - awesome-pages
  publisher:
    type: local
```

Ensure the image is pushed to the registry and the Backstage runtime has permissions to pull it. `dockerImage` applies only when the generator runs in Docker with the MkDocs engine.

### 7.3. CI/CD External Build

Backstage `app-config.yaml`:

```yaml
techdocs:
  builder: external
  publisher:
    type: googleGcs
```

Pipeline execution:

1. Check out the exact repository commit.
2. Provision the pinned build environment or container.
3. Install TechDocs CLI and plugin dependencies.
4. Run `techdocs-cli generate`.
5. Validate static output.
6. Pass output via artifact storage.
7. Run Publish with separately scoped bucket write credentials.
8. Record commit SHA, image digest, and plugin versions.

Example Generate and Publish commands:

```bash
techdocs-cli generate \
  --source-dir . \
  --output-dir ./site \
  --docker-image registry.example.com/platform/techdocs-mkdocs:<image-version> \
  --defaultPlugin awesome-pages

techdocs-cli publish \
  --publisher-type googleGcs \
  --storage-name "$TECHDOCS_BUCKET" \
  --entity default/Component/payments-api
```

These sample commands illustrate a single job. In production pipelines, move Publish to a separate job so build plugins never have access to storage write credentials. Never publish artifacts produced from untrusted branches.

## 8. Plugin Evaluation Process Before Adoption

### 8.1. Plugin Assessment Checklist

| Item | Question to answer |
| --- | --- |
| Functionality | What gap does the plugin solve that TechDocs Core or Addons do not cover? |
| Compatibility | Does it support the deployed MkDocs/Python/TechDocs versions? |
| Provenance | Where is the package published, who maintains it, and what is its changelog? |
| Dependencies | Does it require extra native, browser, or binary dependencies? |
| Network | Does the plugin call external endpoints during build? |
| Filesystem | Which paths does the plugin read/write? |
| Configuration | Which options can contributors pass via `mkdocs.yml`? |
| Allowlist | Which plugin IDs, top-level keys, and Markdown extensions must be permitted? |
| Output | What HTML/JS/CSS or assets does the plugin emit? |
| Operations | Can the image be pinned, scanned, updated, and rolled back? |

### 8.2. Sandbox Testing

Before adding a plugin to a shared allowlist:

1. Create a test repository containing no secrets.
2. Build with a dedicated image containing only the plugin under evaluation.
3. Restrict runner network and filesystem access.
4. Test with a corpus containing normal and edge-case plugin configurations.
5. Observe logs, processes, created files, and network egress.
6. Inspect site output and internal links.
7. Test missing dependencies or invalid config to verify clear error diagnostics.
8. Scan output and image.
9. Promote the image only after reviewing results.

### 8.3. Reproducibility Testing

Build the same commit twice using the same image digest and dependency lock. Compare:

- Output file set.
- `techdocs_metadata.json`.
- HTML and asset contents.
- Links and navigation.
- Warnings/errors in logs.
- Artifact checksums if the pipeline requires reproducibility.

A plugin injecting timestamps, random values, or dynamic fetches during build can change outputs even when source commits remain identical. If reproducible builds are required, disable dynamic behavior or cache/pin input data sources.

## 9. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Logs report plugin stripped | Plugin ID not on allowlist | Add exact ID to allowlist or pass `--defaultPlugin` in CLI |
| `No module named ...` | Package not installed in generator runtime | Install into the right Docker image or CI environment |
| `Plugin ... is not installed` | Wrong plugin ID or distribution did not register expected entry point | Cross-check package docs and `mkdocs.yml` |
| Works locally, fails in CI | Environments have differing dependencies or versions | Share custom image/lockfile and pin CLI |
| Custom image not used | `runIn` is not docker, builder is external, or CLI missing `--docker-image` | Check builder mode and Generate command |
| `hooks` stripped or config validation fails | Top-level key not on allowlist | Add `hooks` to `dangerouslyAllowAdditionalKeys` only after review |
| Markdown extension stripped | Uses extension allowlist instead of plugin allowlist | Install extension and add to `dangerouslyAllowAdditionalExtensions` |
| Build cannot reach endpoint | Network egress blocked or plugin depends on external service | Identify required endpoint and permit exact destination |
| Docker-in-Docker error | Backstage container lacks runtime/socket | Use CI external builder or configure `runIn: local` intentionally |
| Build hangs or consumes excessive resources | Plugin performs heavy tasks, large downloads, or infinite loops | Set timeouts/resource limits and inspect plugin |
| Site outputs sensitive files | Plugin reads broad source/config or copies wrong files | Narrow source, scan artifacts, and exclude secrets from build |
| Site builds yet fails to render | Published under wrong entity triplet, bucket, or storage config | Check `--entity`, publisher, and backend read permissions |

When diagnosing, check in order: whether the plugin ID is allowed, whether the package exists in the active runtime, whether TechDocs accepts the config, whether the generator uses the right image, and whether output published to the right entity.

## 10. Lab Exercise: Safely Deploying a Third-Party MkDocs Plugin

### Scenario

The Platform Engineering team wants to use `awesome-pages` to generate folder-based navigation in docs for selected services. The plugin is permitted only for approved repositories. Production Backstage must serve static documentation without running plugins directly when users open pages.

### Implementation Steps

1. Create a test repository with `catalog-info.yaml`, `mkdocs.yml`, and `docs/`.
2. Verify the plugin distribution, plugin ID, Python/MkDocs versions, and dependencies.
3. Create `requirements-techdocs.txt` with a pinned plugin version.
4. Create a Docker image extending a pinned TechDocs container and install the plugin.
5. Scan the image, review package dependencies, and record the image digest.
6. Add the plugin ID to `mkdocs.yml`.
7. Test building with TechDocs CLI using the custom image.
8. Verify plugin allowlisting; use `--defaultPlugin` for the CLI build if needed to add and permit the plugin.
9. Verify navigation, links, assets, and static site output.
10. Configure a CI build job running in an ephemeral container/runner without storage write credentials.
11. Scan the artifact, then pass it to a Publish job holding scoped credentials.
12. Configure Backstage with `techdocs.builder: external` and the matching publisher.
13. Open the entity's TechDocs to confirm the site is served from storage.
14. Trigger a build from an untrusted pull request and confirm the job has no secrets.
15. Document plugin upgrade, image rebuild, and rollback procedures.

### Completion Criteria

- Plugin distribution and plugin ID are accurately identified.
- Plugin is installed in the exact runtime executing MkDocs.
- Custom image and dependencies are version-pinned.
- Plugin is permitted via a properly scoped allowlist.
- Builds run in an isolated environment with restricted permissions and resources.
- Build job has no storage write credentials.
- Publish job receives only inspected static artifacts.
- Backstage external builder reads the published site.
- Builds from the same commit and image version yield consistent results as required.
- Untrusted pull requests cannot access secrets or production resources.

### Self-Check Questions

1. What are the responsibilities of Prepare, Generate, and Publish?
2. How does `techdocs.builder` differ from `techdocs.generator.runIn`?
3. Why does installing a plugin inside the Backstage backend not guarantee the Docker generator can load it?
4. Must the plugin ID in `mkdocs.yml` match the pip package name?
5. How did TechDocs v1.55 change plugin allowlist behavior?
6. How does `dangerouslyAllowAdditionalPlugins` differ from `defaultPlugins`?
7. Why must `dangerouslyAllowAdditionalKeys` be used cautiously?
8. Do Markdown extensions share an allowlist with MkDocs plugins?
9. How does `--no-docker` alter the execution boundary?
10. Why should Generate and Publish be split into two jobs?
11. When is a TechDocs Addon preferable to an MkDocs plugin?
12. Why does a custom Docker image not automatically guarantee a secure build sandbox?

## 11. Operating Principles for Third-Party MkDocs Plugins

- Treat MkDocs plugins and their configuration as executable build code.
- Install packages in the exact generator runtime rather than guessing in the Backstage backend.
- Distinguish builder mode from generator runtime.
- Pin TechDocs images, Python packages, and dependencies.
- Allow only audited plugins; avoid widening global allowlists unnecessarily.
- Distinguish plugins, top-level MkDocs keys, and Markdown extensions.
- Use Docker or ephemeral CI runners with least privilege.
- Never grant storage write credentials to processes running plugins.
- Scan output before Publish and keep secrets out of the build context.
- Use external builder in production to decouple builds from the Backstage runtime.
- Use TechDocs Addons for read-time interactivity needs.
- Track warnings, versions, build artifacts, and rollback procedures.

## References

- [Backstage — TechDocs Configuration Options](https://backstage.io/docs/features/techdocs/configuration/): `generator.runIn`, `dockerImage`, `defaultPlugins`, plugin allowlist, additional keys/extensions, and builder.
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/): installing plugins for CI/local generation and declaring plugins in `mkdocs.yml`.
- [Backstage — TechDocs CLI](https://backstage.io/docs/features/techdocs/cli/): `generate`, `--no-docker`, `--docker-image`, `--defaultPlugin`, and `publish`.
- [Backstage — TechDocs Concepts](https://backstage.io/docs/features/techdocs/concepts/): Prepare, Generate, Publish, TechDocs container, and Addons vs. MkDocs plugins.
- [Backstage — Getting Started](https://backstage.io/docs/features/techdocs/getting-started/): builder, generator, and publisher in basic configuration.
- [Backstage — Release v1.55.0](https://backstage.io/docs/releases/v1.55.0/): MkDocs plugin allowlist change and stripping plugins outside the default list.
