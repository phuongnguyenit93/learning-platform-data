# Reproducible Dependency Installation from Lockfiles and Controlled Caching

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of lockfiles in a Backstage monorepo using Yarn workspaces.
- Synchronize Node.js and Yarn across developer machines, CI, and image build environments.
- Distinguish between dependency installs that can update the lockfile and immutable installs in CI.
- Use Yarn --immutable to detect out-of-sync manifests and lockfiles.
- Configure package manager caching based on operating system, toolchain, and lockfile.
- Distinguish package caches, node_modules, Zero-Installs, and build artifacts.
- Protect caches against cache poisoning and secret leakage from untrusted pull requests.
- Design a CI pipeline for DEVOPS_BACKSTAGE with reproducible installs, lint, type-check, tests, and builds.
- Troubleshoot lockfile, checksum, registry, native dependency, and stale cache errors.

## 1. Why Must Dependency Installation Be Reproducible?

DEVOPS_BACKSTAGE is a Backstage portal consisting of a frontend app, backend app, and internal plugins/libraries. Packages can share dependencies via Yarn workspaces. When adding plugins, upgrading Backstage, or modifying packages, the dependency tree can change accordingly.

If every CI build resolves dependencies from version ranges without locking the outcome, the same commit can install different versions at different times. Consequences can include:

- Builds succeed on a developer's machine but fail on CI.
- A transitive dependency changes and introduces TypeScript or runtime errors.
- Plugins use two incompatible versions of the same library.
- The Docker image is built with dependencies different from the tested dependency set.
- Errors appear only after a package registry updates metadata or a new version is published.

A reproducible process must lock at least three factors:

1. **Dependency graph:** package manifests and the lockfile determine the selected package versions.
2. **Toolchain:** consistent Node.js, Yarn, OS, and runner architecture.
3. **Install behavior:** CI installs from the lockfile, verifies checksums, and does not silently modify the dependency graph.

Caching only reduces package download time. Cache is not the source of truth for the dependency graph; the lockfile and package manager configuration are the basis for reproducing the environment.

## 2. Dependency Structure in a Backstage Monorepo

### 2.1. Root Package and Workspace Packages

A Backstage app is organized using Yarn workspaces. A simplified structure:

```text
backstage/
├── package.json
├── yarn.lock
├── .yarnrc.yml
├── .nvmrc
├── backstage.json
├── packages/
│   ├── app/
│   │   └── package.json
│   └── backend/
│       └── package.json
└── plugins/
    ├── runbooks/
    │   └── package.json
    └── runbooks-backend/
        └── package.json
```

Each workspace has its own package.json to declare its direct dependencies. The root package.json manages workspaces and repository-level shared tooling. Backstage docs recommend installing dependencies in the exact workspace that uses them; do not place every library into the root package just because Yarn can hoist dependencies.

Example root package:

```json
{
  "private": true,
  "packageManager": "yarn@4.4.1",
  "workspaces": {
    "packages": [
      "packages/*",
      "plugins/*"
    ]
  }
}
```

Example frontend package:

```json
{
  "name": "@internal/plugin-runbooks",
  "version": "0.1.0",
  "backstage": {
    "role": "frontend-plugin"
  },
  "dependencies": {
    "@backstage/core-plugin-api": "backstage:^",
    "react": "^19.0.0"
  }
}
```

This is an illustrative structural example. Keep versions and ranges aligned with the Backstage release in use. If the repository does not have the Backstage Yarn plugin installed, packages can use standard version ranges instead of backstage:^.

### 2.2. Role of yarn.lock

The root yarn.lock records the resolution chosen by Yarn for the entire workspace dependency graph. The file can contain:

- Resolved package versions.
- Registries or sources used to download packages.
- Integrity/checksum metadata recorded by the package manager.
- Relationships between dependency descriptors and package locators.
- Resolution information for transitive dependencies.

In a Backstage monorepo, there is typically only one lockfile at the root. Do not create separate lockfiles for individual plugins/workspaces if the entire repository uses a single Yarn workspace.

Commit yarn.lock alongside package.json changes. When a manifest changes without updating the lockfile, CI must detect the discrepancy and halt the build.

### 2.3. A Lockfile Does Not Replace Package Manifests

Package manifests declare the direct dependencies that code needs. The lockfile records the concrete resolution result of the entire dependency tree.

For example, if the Runbooks plugin imports the zod package while only another package declares zod, the plugin might accidentally build due to hoisting. That creates an implicit dependency and can break when the dependency tree shifts.

Rules:

- Declare direct dependencies in the workspace that actually imports them.
- Use workspace: for internal dependencies when appropriate.
- Do not rely on transitive packages or hoisting as a public API.
- After modifying a manifest, run Yarn to update the lockfile and review both files.

### 2.4. A Repository Should Have Only One Primary Package Manager

Backstage currently uses Yarn workspaces. Avoid mixing yarn.lock, package-lock.json, and pnpm-lock.yaml lockfiles for the same project. Multiple lockfiles can cause developer machines and CI to select different package managers.

If an organization intentionally migrates package managers, perform a controlled migration, verify Backstage CLI and tooling plugin support, and then keep only the officially selected lockfile. Do not let individual pipelines choose package managers based on the runner.

## 3. Synchronizing Node.js and Yarn Across Environments

### 3.1. Pinning Node.js

Backstage requires a Node.js version within the supported range of the release in use. Current Backstage installation guides recommend Node 24 or 26 lines; check the release and plugin requirements before choosing.

Store the Node version in a file such as .nvmrc or .node-version so developer machines and CI read the same value:

```text
24.12.0
```

This example illustrates pinning a patch version. Replace it with the patch version tested by the project. You can also declare engines.node in the root package.json so tools warn about incompatible environments:

```json
{
  "engines": {
    "node": ">=24.0.0 <25.0.0"
  }
}
```

The range in engines should match the repository's support policy. The pinned version file determines the actual version used in CI; engines serves as a compatibility constraint for tools and users.

### 3.2. Pinning Yarn with packageManager and Corepack

The root package.json should contain the packageManager field with the exact Yarn version:

```json
{
  "private": true,
  "packageManager": "yarn@4.4.1"
}
```

Corepack reads the packageManager field to select the exact Yarn version. On developer machines and CI:

```bash
corepack enable
yarn --version
```

`yarn --version` must return the exact version pinned in package.json. If it differs, check Corepack shims, PATH, and the packageManager field before installing dependencies.

Do not use global Yarn install commands with unpinned versions on individual runners. A silent Yarn change can alter resolution behavior, lockfile format, or cache format.

### 3.3. Synchronizing the Toolchain in Docker Builds

The Dockerfile should use the same Node major/minor or patch version tested by CI. If CI builds with Node 24 while the Docker image uses Node 22, native dependencies or engine constraints can produce different outcomes.

Example:

```dockerfile
FROM node:24.12.0-bookworm-slim

WORKDIR /app

COPY package.json yarn.lock .yarnrc.yml backstage.json ./
COPY packages/app/package.json packages/app/package.json
COPY packages/backend/package.json packages/backend/package.json
COPY plugins/runbooks/package.json plugins/runbooks/package.json
COPY plugins/runbooks-backend/package.json plugins/runbooks-backend/package.json
COPY .yarn ./.yarn

RUN corepack enable \
    && yarn --version \
    && yarn install --immutable

COPY . .
RUN yarn build:all
```

An actual Backstage Dockerfile may require different build contexts and copy ordering of workspace manifests to optimize layer caching. The example above only illustrates pinning Node and installing from the lockfile; keep the scaffolded Dockerfile structure of your repository.
List all required workspace manifests before the install step; add additional packages as the monorepo grows. `.dockerignore` should exclude `node_modules`, `.git`, and build outputs from the context to avoid copying a developer machine's dependency tree into the image.

### 3.4. Do Not Randomly Upgrade the Toolchain in Pipelines

A reproducible pipeline should not use:

- node-version: latest.
- `yarn set version stable` on every CI run.
- Automatic `yarn upgrade` or `yarn up` commands during the install step.
- Scripts downloading a package manager from an unpinned URL without version/checksum pinning.

Upgrading Node, Yarn, or a Backstage release is an intentional change: update the pin, generate a new lockfile, run CI, and review the results.

## 4. Installing Dependencies from the Lockfile

### 4.1. Developer Installs and CI Installs Differ

During development, when modifying dependencies, run `yarn install` so Yarn resolves packages and updates the lockfile if needed. Review the diff of package.json and yarn.lock before committing.

In CI, do not allow install to modify the lockfile automatically. With Yarn Berry (Yarn 2+), use:

```bash
yarn install --immutable
```

`--immutable` causes Yarn to exit with an error if the install operation would modify the lockfile or files declared in `immutablePatterns`. This is the proper mode to confirm the commit already contains complete dependency resolution.

Yarn enables immutable mode by default when detecting CI in current versions, but it should still be written explicitly in the pipeline so reviewers understand the dependency installation contract.

### 4.2. Yarn Classic vs. Yarn Berry

| Version | CI Command | Meaning |
| --- | --- | --- |
| Yarn 1 (Classic) | yarn install --frozen-lockfile | Does not update yarn.lock; errors if the lockfile does not satisfy manifests. |
| Yarn 2+ (Berry) | yarn install --immutable | Disallows modifying the lockfile or immutable patterns. |

Backstage currently uses Yarn 4 in its installation guide. Use `--immutable` for Yarn Berry. `--frozen-lockfile` remains a backward-compatible alias in modern Yarn but is marked deprecated; do not use this alias for new projects on Yarn Berry.

### 4.3. Intentional Lockfile Updates

When adding a dependency:

```bash
yarn workspace @internal/plugin-runbooks add zod
```

When removing a dependency:

```bash
yarn workspace @internal/plugin-runbooks remove zod
```

Then:

```bash
git diff -- package.json plugins/runbooks/package.json yarn.lock
yarn install --immutable
```

The add/remove commands modify the manifest and lockfile in the appropriate workspace. The final immutable command verifies the repository can be reinstalled from the committed state.

### 4.4. Do Not Edit the Lockfile Manually

Do not manually edit versions or checksums directly in yarn.lock to "make CI green". Fix manifests or resolutions intentionally, run Yarn using the pinned version, and review the generated diff.

If you need to control transitive dependency versions, use Yarn's resolution mechanism or the appropriate Backstage upgrade process. With the Backstage Yarn plugin, `@backstage` dependencies can use `backstage:^` based on `backstage.json`; keep `backstage.json` in CI and the Docker build context.

### 4.5. Verifying Backstage Patches and Resolutions

If the repository uses the Yarn patch protocol or the Backstage Yarn plugin, check patch declarations, patch files, and the lockfile together. Backstage CLI provides the command:

```bash
yarn backstage-cli pm verify-patches
```

This command checks patch references, local patch files, and alignment of patched Backstage packages with the release selected in `backstage.json`. Run it alongside `yarn install --immutable` to validate both lockfile and patch metadata.
This command is only available when the repository has installed the corresponding Backstage Yarn package-manager module; if the module is not present, omit this step or add the module according to the repository's tooling workflow.

## 5. Controlled Dependency Caching

### 5.1. What Is Caching Used For?

Yarn downloads package archives and stores them in a cache folder. Subsequent installs can reuse downloaded archives instead of querying the registry again.

Caching helps:

- Reduce dependency download time.
- Reduce requests to public/private registries.
- Reduce network load and CI costs.
- Keep pipelines more stable when registries are slow, provided the cache is populated.

Caching does not guarantee reproducible builds. If the lockfile, Node, Yarn, or OS changes without the cache key reflecting that change, the pipeline may restore mismatched data. Installation must still execute via the lockfile and verify integrity.

### 5.2. Distinguishing Data Types

| Data | Example | Handling |
| --- | --- | --- |
| Package manager cache | Yarn global cache, directory containing package archives. | Can be cached across CI runs. |
| Installed dependency tree | node_modules or PnP state. | Usually recreated via immutable install; cache only if keys and strict compatibility checks are designed. |
| Zero-Installs cache | Committed .yarn/cache and PnP metadata. | Version controlled and checked with immutable-cache/check-cache. |
| Build output | Frontend/backend bundles, Docker images. | Use artifacts or an image registry; do not treat as package cache. |
| Runtime secrets/configs | npm tokens, private keys, .env. | Never cache; provide via secret manager/runtime. |

Do not use caches to pass build outputs between jobs when artifacts with clear provenance and retention are needed. Use artifacts for job outputs; use caches for regenerable data.

### 5.3. Caching the Yarn Global Cache with setup-node

GitHub Actions `setup-node` supports caching package manager data for Yarn. Example:

```yaml
- uses: actions/setup-node@v7
  with:
    node-version-file: .nvmrc
    cache: yarn
    cache-dependency-path: |
      yarn.lock
      package.json
      .yarnrc.yml
      backstage.json
```

For a Backstage workspace using a single root lockfile, `cache-dependency-path` should point to that lockfile. You can include the Yarn configuration file, root manifest, Backstage release metadata, and patch files if those files affect cache/install behavior.

`setup-node` caches global package manager data, not `node_modules`. On a cache miss, Yarn still installs dependencies normally from the registry; the run is simply slower.

The Backstage `create-app` CI workflow described in current documentation may add a separate cache step for `node_modules` alongside the global Yarn cache. This is a workflow template choice, not a behavior of `setup-node`'s built-in cache. If keeping a `node_modules` cache, key it explicitly by OS, architecture, Node ABI/version, Yarn version, and lockfile; still run immutable install and verify against cache misses/corruption. For DEVOPS_BACKSTAGE, only enable this cache after measuring actual benefit.

### 5.4. Cache Keys Must Reflect Toolchain and Dependency Graph

If configuring caching manually with `actions/cache`, the key should include at least:

- Runner operating system and architecture.
- Node.js version or ABI if caching Node-dependent data.
- Yarn version.
- Hash of `yarn.lock`.
- Configuration files affecting resolution/cache such as `.yarnrc.yml` and patch files.

Illustrative key example:

```yaml
key: yarn-${{ runner.os }}-${{ runner.arch }}-node-${{ matrix.node }}-yarn-${{ env.YARN_VERSION }}-${{ hashFiles('yarn.lock', '.yarnrc.yml', '.yarn/patches/**') }}
```

In GitHub Actions, placeholders correspond to runner context, Node/Yarn versions, and `hashFiles` of the lockfile/config. Exact keys create a new cache when the dependency graph or toolchain changes. If using prefix restore keys, use them only to restore package archives that can be re-verified; do not use broad prefixes to restore installed trees or native binaries across different environments.

### 5.5. Should node_modules Be Cached?

Caching `node_modules` can reduce linking/build time, but carries risks:

- Native addons may depend on OS, architecture, libc, and Node ABI.
- Symlinks/workspace paths may differ across runners.
- Postinstall/build scripts may generate environment-specific files.
- A stale cache may hold a dependency tree that does not match the manifest.
- Caches contain executable files and can become a vector for cache poisoning.

For Backstage pipelines, prefer caching Yarn package archives and running `yarn install --immutable` to construct the dependency tree. If choosing to cache `node_modules` after measuring benefits, the key must distinguish runner/toolchain and include an install verification step; do not treat that cache as the source of truth.

### 5.6. Cache Hits and Cache Misses

A cache hit means the cache key matched exactly and the data was restored. A cache miss means no matching cache existed; the job downloads packages from the registry and may save a new cache when the job succeeds and the trigger is allowed to write caches.

A proper pipeline must succeed even if the cache is cleared. Never make build steps depend on a long-lived cache entry or a cache created from another branch.

### 5.7. Verifying Checksums and Cache Integrity

Yarn Berry records checksums for the package cache. When a cache entry does not match the checksum in the lockfile, the default `checksumBehavior` setting is `throw` and Yarn reports an error. Keep this behavior in CI; do not set `checksumBehavior` to `update` or `ignore` to mask integrity errors.

Installation options:

| Option | Meaning | When to Use |
| --- | --- | --- |
| --immutable | Disallows changes to the lockfile or immutable patterns. | Standard CI. |
| --immutable-cache | Disallows adding or removing files in the cache folder. | Zero-Installs with a committed cache. |
| --check-cache | Re-downloads packages and compares checksums against the lockfile and existing cache. | Zero-Installs receiving pull requests from third parties or untrusted sources. |

Do not mechanically add `--immutable-cache` to a pipeline using an empty global cache on fresh runners, because the install must download packages and write the cache. With external caches, use `--immutable` and let Yarn manage package archives by checksum.

### 5.8. Zero-Installs

Zero-Installs is a pattern of committing the package cache along with required installation files to the repository so checkouts can use dependencies without immediate re-downloading. With Yarn Berry, configuration can place the cache in `.yarn/cache` and commit cache files per project policy.

If a repository chooses Zero-Installs:

- Commit `yarn.lock` and cache files.
- Keep Yarn configuration consistent in `.yarnrc.yml`.
- Run `yarn install --immutable --immutable-cache` to verify the lockfile and cache do not change.
- When receiving PRs from third parties, also run `--check-cache` to re-download packages and compare checksums.
- Review changes in `.yarn/cache` as part of dependency updates.

Zero-Installs is typically used with Yarn Plug'n'Play and loader metadata such as `.pnp.cjs`. If a Backstage repository uses `nodeLinker: node-modules`, do not mechanically copy PnP settings or switch linkers just to enable Zero-Installs; verify compatibility with Backstage CLI, native dependencies, and build scripts first. Zero-Installs does not mean integrity checks can be skipped. Package archives committed to Git must still be verified.

## 6. Protecting Caches and Registry Credentials

### 6.1. Never Store Secrets in Caches

CI caches can be read by multiple workflows or branches. Never put the following into cache paths:

- Access tokens, npm tokens, GitHub tokens, or registry passwords.
- `.env` files and `app-config` files containing real secrets.
- Private keys, certificates, or cloud credentials.
- Config files containing resolved authentication details.
- Logs or artifacts that could inadvertently print secrets.

GitHub warns that any workflow with cache read access can extract cache contents. Therefore, caches should only contain package archives or data safe to expose within repository scope.

### 6.2. Cache Poisoning and Pull Requests from Forks

Cache poisoning occurs when a low-trust workflow writes malicious data into a cache that a higher-privileged workflow restores and executes.

Example:

1. A pull request from a fork modifies a package, script, or file located inside a cache path.
2. The untrusted workflow is allowed to write to a shared cache.
3. A workflow on the main branch restores that cache.
4. A build script or installer executes the modified file from the cache.

Principles:

- Do not grant cache write access to workflows processing code from forks.
- Do not override `cache-mode` to `write` or `write-only` for untrusted triggers.
- Maintain the default branch cache using trusted push workflows.
- Pull request workflows should only restore caches if platform policy permits; otherwise omit caching.
- Do not use `pull_request_target` to check out and run untrusted code with secrets or write permissions.
- Use least-privilege permissions, such as `contents: read` for pull request check jobs.

GitHub has default cache access isolation: low-trust triggers can only read caches scoped to the default branch. Setting a writable cache-mode bypasses that protection and increases poisoning risk.

### 6.3. Private Package Registries

If Backstage uses internal packages from GitHub Packages or a private registry, credentials should only be supplied in jobs that actually need to read those packages. For example, Yarn config can reference a token via an environment variable:

```yaml
npmScopes:
  acme:
    npmRegistryServer: "https://npm.pkg.github.com"
    npmAlwaysAuth: true
    npmAuthToken: ${NODE_AUTH_TOKEN}
```

In a trusted workflow, provide `NODE_AUTH_TOKEN` from the secret store:

```yaml
env:
  NODE_AUTH_TOKEN: ${{ secrets.PACKAGES_READ_TOKEN }}
```

Do not commit token values into `.yarnrc.yml`. Do not cache files that have had credentials written after environment variable expansion. If a PR comes from a fork without secrets, the job must not attempt to obtain secrets via privileged triggers; design the pipeline to validate parts not requiring private packages or run registry-dependent parts in an approved trusted environment.

### 6.4. Controlling Dependency Lifecycle Scripts

`yarn install` can execute dependency lifecycle/build scripts. These scripts can run code on the runner and read environment variables granted to the job.

Therefore:

- Do not pass deployment tokens or production secrets into jobs that only install dependencies and run tests.
- Use read-only registry tokens scoped to the required packages.
- Do not run code from untrusted PRs in jobs holding write or deploy credentials.
- Review new dependencies, package sources, postinstall scripts, and lockfile diffs.
- For dependencies not needing build scripts, consider script approval policies suited to your Yarn version and Backstage tooling; check impacts on native packages beforehand.

### 6.5. Cache Is Not an Artifact

| Need | Use |
| --- | --- |
| Reuse package archives to reduce install time | Package manager cache. |
| Pass frontend/backend bundles between jobs | Workflow artifact. |
| Store built Docker images | Container registry. |
| Store test reports, coverage, or logs | Artifact with retention policy. |
| Store secrets and credentials | Secret manager or CI secrets. |

Caches can be evicted and must always be regenerable. Artifacts are intentional outputs that must be retained, downloaded, or passed to another job.

## 7. Building a GitHub Actions Pipeline for Backstage

### 7.1. Pipeline Sequence

A CI job for DEVOPS_BACKSTAGE can follow this sequence:

1. Check out the exact commit.
2. Install Node.js per the repository's pinned version file.
3. Enable Corepack and verify the Yarn version.
4. Restore the Yarn package cache keyed by lockfile.
5. Install dependencies with `--immutable`.
6. Run lint, type-check, tests, and deprecated API checks.
7. Build all packages.
8. Validate Backstage configuration.
9. Build the Docker image in the appropriate job or stage.

### 7.2. Workflow Example

The example below uses GitHub Actions. Adjust Node/Yarn versions, action pins, and scripts to match the actual repository structure:

```yaml
name: Backstage CI

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    env:
      CI: "true"
      NODE_OPTIONS: "--max-old-space-size=8192"

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Node and Yarn cache
        uses: actions/setup-node@v7
        with:
          node-version-file: .nvmrc
          cache: yarn
          cache-dependency-path: |
            yarn.lock
            package.json
            .yarnrc.yml
            backstage.json

      - name: Enable Corepack
        run: corepack enable

      - name: Verify Yarn version
        run: yarn --version

      - name: Install dependencies
        run: yarn install --immutable

      - name: Lint
        run: yarn backstage-cli repo lint

      - name: Type check
        run: yarn tsc:full

      - name: Check deprecated APIs
        run: yarn backstage-cli repo list-deprecations

      - name: Test
        run: yarn backstage-cli repo test

      - name: Build
        run: yarn build:all

      - name: Validate configuration
        run: >-
          yarn backstage-cli config:check --lax --strict
          --config app-config.yaml
          --config app-config.production.yaml
```

This is a verification pipeline and does not yet include deployment. Docker image building can be added after `yarn build:all` or split into a job that runs only on merges to the main branch. The Backstage CI guide also recommends lint, full type check, test, build, config check, and optional Docker build.

### 7.3. Why Does the Pipeline Use --immutable?

Suppose a developer adds a dependency to `plugins/runbooks/package.json` but forgets to commit `yarn.lock`. CI runs:

```bash
yarn install --immutable
```

Yarn detects that the lockfile would have to change and exits with an error. The PR cannot proceed to build/release with an unreviewed dependency graph.

If the pipeline used a regular `yarn install`, Yarn could update the lockfile on the runner. CI might succeed with a dependency graph not present in the commit; that outcome is hard to reproduce on other machines and has not been inspected by reviewers.

### 7.4. Leveraging Cache Without Depending on Cache

In the example above, `setup-node` restores the global Yarn cache based on the lockfile. On a cache miss:

- Yarn downloads package archives from the registry.
- Yarn checks packages against the lockfile/checksums.
- Installation proceeds normally.
- The workflow can save a new cache if the trigger has write permissions.

Do not add conditions like "only build on cache hit". Caching is purely a time optimization.

### 7.5. Separating Jobs

If a pipeline has multiple jobs:

- Each independent job needs to run immutable install on its own runner.
- Jobs share the same cache key tied to the same lockfile/toolchain.
- Use artifacts to pass build outputs if downstream jobs need generated bundles.
- Do not upload `node_modules` as an artifact just to bypass install, unless specifically designed and compatibility-tested.
- Docker builds must use the same lockfile and toolchain verified by CI.

For large monorepos, a matrix over Node versions supported by the Backstage release can be used, or additional tests can run selectively based on changes. Do not let a matrix vary the Yarn version or lockfile across jobs.

## 8. Applying to GitLab CI and Jenkins

### 8.1. GitLab CI

GitLab caching can use a key derived from the lockfile. If choosing a local Yarn cache, configure `.yarnrc.yml` with a cache folder the runner can persist:

```yaml
enableGlobalCache: false
cacheFolder: .yarn/cache
checksumBehavior: throw
```

Pipeline example:

```yaml
stages:
  - verify

default:
  image: node:24.12.0-bookworm
  cache:
    key:
      files:
        - yarn.lock
        - .yarnrc.yml
    paths:
      - .yarn/cache/

variables:
  CI: "true"
  NODE_OPTIONS: "--max-old-space-size=8192"

verify:
  stage: verify
  script:
    - corepack enable
    - yarn --version
    - yarn install --immutable
    - yarn backstage-cli repo lint
    - yarn tsc:full
    - yarn backstage-cli repo test
    - yarn build:all
```

Ensure the Node image matches the repository's pinned version file. If GitLab runners operate across different OS/architectures, add environment factors to the cache key or separate runner caches. Do not share native install trees between Linux and Windows/macOS.

### 8.2. Jenkins

With Jenkins, the Yarn global cache can be stored in the workspace or a separately managed persistent volume. Regardless of cache path differences, keep the install command immutable:

```groovy
pipeline {
  agent {
    docker {
      image 'node:24.12.0-bookworm'
    }
  }
  environment {
    CI = 'true'
    NODE_OPTIONS = '--max-old-space-size=8192'
  }
  stages {
    stage('Install') {
      steps {
        sh 'corepack enable'
        sh 'yarn --version'
        sh 'yarn install --immutable'
      }
    }
    stage('Verify') {
      steps {
        sh 'yarn backstage-cli repo lint'
        sh 'yarn tsc:full'
        sh 'yarn backstage-cli repo test'
        sh 'yarn build:all'
      }
    }
  }
}
```

If Jenkins uses persistent workspaces, prevent concurrent builds from writing to the same cache or `node_modules` path. A shared package cache can be used, but each build should have its own isolated workspace install state.

## 9. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| yarn install --immutable fails because lockfile would change | Manifest changed but yarn.lock was not updated. | Run yarn install in a dev environment with the right Yarn version, review, and commit the lockfile. |
| Local machine and CI have different Yarn versions | packageManager missing or Corepack/PATH uses a different shim. | Pin packageManager, run corepack enable, and compare yarn --version. |
| CI reports incompatible Node engine | Runner Node version differs from release requirement. | Synchronize .nvmrc, engines.node, setup-node, and Docker base image. |
| Cache miss on every run | Cache key changes continuously or cache path is wrong. | Check lockfile hash, setup-node cache mode, and Yarn cacheFolder. |
| Cache hit but install still downloads many packages | Cache lacks archives, registry/checksum differs, or cache migration occurred. | Check Yarn version, cacheFolder, and fetch logs; let Yarn download missing packages. |
| Checksum mismatch | Cache archive does not match lockfile checksum or registry returned different content. | Do not ignore the error; clear corrupted cache, check registry/proxy, and verify package source. |
| Registry returns 401 | Token missing, invalid, or lacks package read permission. | Check secret reference, scopes, and read-only token. |
| Registry returns 403 | Token authenticates but lacks package/repository access. | Grant least-privilege permissions and verify package visibility. |
| Dependency fails only on Linux runner | Native dependency or lifecycle script depends on OS/libc. | Check Node ABI, OS image, and build tools; do not restore native caches from other environments. |
| Plugin can import package locally but CI reports module not found | Dependency hoisted from another workspace, not declared directly. | Add dependency to package.json of the importing workspace. |
| Lockfile conflict after merge | Two branches modified the dependency graph simultaneously. | Resolve package manifests first, run pinned Yarn to regenerate lockfile, then review diff. |
| Backstage patch no longer valid | Patch reference or package version out of sync with Backstage release. | Run yarn backstage-cli pm verify-patches and update patches for the release. |
| CI installs fine but Docker build fails | Docker context lacks workspace manifests, patches, config, or lockfile. | Check COPY paths, build context, and use matching Node/Yarn. |
| Pull request from fork cannot read private packages | Secrets are not granted to fork PRs. | Do not expose secrets to untrusted code; separate checks not needing private packages or use an approved trusted pipeline. |
| Cache restored but build behaves strangely | Cache poisoning or untrusted stale files in cache. | Clear affected cache, enforce lockfile/checksums, restrict cache writes, and investigate cache-writing workflows. |

## 10. Hands-On Exercise: Verifying Dependency Installation for DEVOPS_BACKSTAGE

### Scenario

The DEVOPS_BACKSTAGE portal has a frontend app, backend app, and Runbooks plugin. Set up a reproducible dependency installation workflow for pull requests and the `main` branch, and configure safe Yarn caching.

### Step 1. Inventory the Toolchain

- Identify the Node version supported by the current Backstage release.
- Write the Node version into `.nvmrc`.
- Identify the repository's Yarn version.
- Record `packageManager` in the root `package.json`.
- Verify local machines and CI return identical outputs from `node --version` and `yarn --version`.

### Step 2. Inspect Workspace Manifests

- Verify the root `package.json` lists the correct workspaces.
- Verify the Runbooks plugin declares the direct dependencies imported by its code.
- Do not rely on dependencies hoisted from other packages.
- Verify the repository root has one official `yarn.lock`.

### Step 3. Verify Immutable Install

- Run `yarn install` in the development environment.
- Commit package manifests and `yarn.lock`.
- Run `yarn install --immutable`.
- Try modifying a dependency in a manifest without updating the lockfile.
- Confirm immutable install fails.
- Restore the state and generate the lockfile properly.

### Step 4. Configure Caching

- Enable `setup-node` Yarn caching.
- Point `cache-dependency-path` to `yarn.lock` and relevant config files.
- Verify a cache miss still installs dependencies cleanly.
- Re-run the workflow to verify a cache hit.
- Verify the cache contains no tokens, `.env` files, or secret-resolved configs.

### Step 5. Verify Pull Request Security

- Use a pull request from a fork or a workflow simulating an untrusted trigger.
- Verify the workflow does not receive deployment secrets.
- Do not grant cache write permissions to untrusted triggers.
- Verify private registry tokens are not printed in logs.
- If using Zero-Installs, test `--immutable-cache` and `--check-cache`.

### Step 6. Complete CI

- Run lint.
- Run full TypeScript check.
- Run workspace tests.
- Run `build:all`.
- Run `config:check`.
- Verify Docker builds use the same Node/Yarn and lockfile.

### Completion Criteria

- [ ] Node.js version is pinned and used consistently.
- [ ] Yarn version is pinned via `packageManager`/Corepack.
- [ ] Root workspace has an official committed lockfile.
- [ ] Each package declares its direct dependencies.
- [ ] CI installs via `yarn install --immutable`.
- [ ] CI fails when manifests and lockfile are out of sync.
- [ ] Cache keys reflect the lockfile and toolchain.
- [ ] Cache misses do not break the pipeline.
- [ ] Caches contain no secrets or credentials.
- [ ] Untrusted pull requests cannot write to shared caches.
- [ ] Lint, type-check, tests, build, and config validation all run after install.

### Self-Check Questions

**1. Why must yarn.lock be committed?**

The lockfile records dependency resolution results so every machine and CI installs the identical dependency graph for the same commit.

**2. Why does CI use --immutable?**

It fails installation if the lockfile would have to change, preventing PRs from silently installing an uncommitted/unreviewed dependency graph.

**3. How does packageManager differ from engines.node?**

`packageManager` pins the specific package manager and version; `engines.node` declares the compatible Node range. `.nvmrc` or `node-version-file` selects the actual Node version.

**4. Does caching guarantee reproducible dependencies?**

No. The lockfile and toolchain determine the dependency graph; caching only accelerates package downloads and must be safe to purge and regenerate.

**5. Why is caching package archives usually preferable to caching node_modules?**

Package archives are much less dependent on paths, OS, and Node ABI. `node_modules` contains symlinks, native addons, and lifecycle script outputs tied to a specific environment.

**6. When is --immutable-cache used?**

When a repository uses Zero-Installs and the cache folder is committed; this flag verifies the cache is neither added to nor removed from during install.

**7. When is --check-cache used?**

When packages must be re-downloaded and checksum-verified against the lockfile/cache, especially useful for Zero-Installs accepting third-party pull requests.

**8. Why should tokens never be stored in a cache?**

Workflows or forks may be able to read caches within allowed scopes. A cache is not a secret store and its contents are not protected like a secret manager.

**9. How can cache poisoning occur?**

An untrusted workflow writes malicious files into a cache, and a higher-privileged workflow restores and executes those files. Restrict cache write permissions and isolate triggers.

**10. Why not use a separate lockfile for each plugin in a Backstage workspace?**

Yarn workspaces share one unified dependency graph and root lockfile. Separate lockfiles fragment resolution and increase the risk of divergent package managers and versions.

## References

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): official CI pipeline, Node/Yarn setup, immutable installs, and lint/test/build/config check commands.
- [Backstage — Standalone Installation](https://backstage.io/docs/getting-started/): supported Node.js versions, Yarn, and Yarn workspaces structure.
- [Backstage — Keeping Backstage Updated](https://backstage.io/docs/getting-started/keeping-backstage-updated/): Backstage Yarn plugin, version alignment, and dependency mismatches.
- [Backstage — Yarn Package Manager Module](https://backstage.io/docs/tooling/cli/module-package-manager-yarn/): verifying Yarn patches, lockfiles, and Backstage releases.
- [Yarn — yarn install](https://yarnpkg.com/cli/install): --immutable, --immutable-cache, --check-cache, and install lifecycle.
- [Yarn — Settings (.yarnrc.yml)](https://yarnpkg.com/configuration/yarnrc): cacheFolder, checksumBehavior, and Yarn configuration.
- [GitHub Actions — Dependency caching](https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching): cache purpose, artifact distinction, and cache security.
- [GitHub Actions — Dependency caching reference](https://docs.github.com/en/actions/reference/workflows-and-actions/dependency-caching): cache keys, restore keys, access restrictions, and cache poisoning.
- [actions/setup-node](https://github.com/actions/setup-node): package manager data caching and cache-dependency-path for Yarn workspaces.

## Conclusion

Reproducible dependency installation for DEVOPS_BACKSTAGE starts with a Yarn workspace featuring clear manifests, a committed root lockfile, and pinned Node/Yarn versions. CI must use immutable installs to catch out-of-date dependency graphs. Caching package archives can reduce build times, yet cache misses must still install cleanly and caches must never hold secrets. For pull requests from untrusted sources, restrict cache write permissions to prevent cache poisoning. Combining lockfiles, checksums, toolchain pinning, and proper cache keys ensures the same commit installs and verifies consistently across developer machines, CI, and Docker builds.
