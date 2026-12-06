# Designing a Backstage Testing, Build, and Packaging Pipeline

## 1. Objectives and Context

Backstage is a TypeScript application built as a Yarn workspaces monorepo. A change in the portal can affect the frontend app, backend packages, plugins, modules, Catalog processors, Software Templates, TechDocs, or deployment configurations. Therefore, the CI/CD pipeline must validate all relevant parts before producing a deployable artifact.

A good pipeline must answer four questions:

1. Can the source code install dependencies reproducibly, lint cleanly, type-check, and pass tests?
2. Are the portal configuration and content valid against the installed plugins?
3. Do the frontend/backend build successfully and can the Docker image be packaged?
4. Which artifact was tested, which commit produced it, and can that exact version be redeployed?

In the DEVOPS_BACKSTAGE developer portal, the Software Catalog and ownership metadata combine with Software Templates, TechDocs, and DevOps integrations to deliver a self-service experience. CI/CD must protect both the code and the configuration content driving these flows, because a malformed YAML file, an incompatible dependency, or a backend plugin missing build output can all cause the portal to fail at startup.

This lesson belongs to the **CI/CD Integration** chapter of the DEVOPS_BACKSTAGE module. After this lesson, you will be able to:

1. Design pipelines for pull requests, protected branches, and releases.
2. Install dependencies using the lockfile and pinned Node/Yarn versions.
3. Run lint, TypeScript checks, deprecation scans, unit tests, and builds.
4. Validate Backstage configuration along with Catalog/Template/TechDocs content.
5. Build the backend bundle and Docker image with the correct build context.
6. Manage artifacts, image tags/digests, secrets, caches, and pipeline permissions.
7. Design post-build testing, promotion, and rollback.

## 2. Understanding Backstage Build Structure and Artifacts

### 2.1. Yarn Workspaces Monorepo

A Backstage app typically has a simplified structure:

```text
backstage/
  app-config.yaml
  app-config.production.yaml
  catalog-info.yaml
  package.json
  yarn.lock
  .yarnrc.yml
  .yarn/
  packages/
    app/
    backend/
  plugins/
    plugin-example/
    plugin-example-backend/
  .github/
    workflows/
```

`packages/app` contains the frontend app, and `packages/backend` contains the backend entry point and registered plugins/modules. `plugins/` can contain internal plugins. All packages are managed via Yarn workspaces and may depend on one another.

This directly impacts CI:

- Install dependencies from the root so Yarn resolves the workspace graph.
- Commit `yarn.lock` and use immutable installs so CI does not silently modify the lockfile.
- Run repo-wide commands from the root when validating the entire monorepo.
- When building the backend, ensure local workspace dependencies have been built/bundled.
- The Docker build context is typically the repository root, even though the Dockerfile resides in `packages/backend`.

Do not run `npm install` separately inside individual packages of a Backstage monorepo. Doing so can create multiple dependency trees and break workspace resolution.

### 2.2. Three Layers of Artifacts

```mermaid
flowchart TD
    S["Source: TypeScript, YAML, config, templates"]
    D["Dependency graph: Yarn workspaces + yarn.lock"]
    V["Validation: lint, typecheck, tests, config checks"]
    B["Build: frontend + backend packages"]
    K["Container packaging: Docker image"]
    R["Registry: immutable image digest"]
    P["Protected deployment environment"]
    S --> D --> V --> B --> K --> R --> P
```

We can distinguish:

| Artifact | Contents | Purpose |
| --- | --- | --- |
| Workspace build output | `dist`, type declarations, frontend assets, and backend bundle | Verify package builds |
| Backend bundle | Backend code along with required production dependency metadata | Runtime packaging |
| Container image | Frontend/backend and production dependencies | Deployment unit |

With the default configuration, `@backstage/plugin-app-backend` serves the frontend build from the backend. The Docker image usually contains both frontend and backend in a single image. Some architectures may separate frontend and backend into distinct images, but require corresponding deployment designs.

### 2.3. Distinguishing CI and CD

- **Continuous Integration (CI):** verifies that changes can be safely integrated into the main branch.
- **Continuous Delivery/Deployment (CD):** packages, releases, promotes, and deploys artifacts across environments.

CI does not need production permissions. Pull requests from forks or untrusted branches only run validation without publish/deploy secrets. CD runs after code has been merged into a protected branch or approved in a release workflow.

## 3. Designing Pipeline Stages

### 3.1. Pull Request Pipeline

A pull request should run the following steps:

1. Check out the exact commit and set up Node/Yarn according to the repository.
2. Install dependencies with `yarn install --immutable`.
3. Lint all packages or the affected package scope.
4. Type-check the entire project.
5. Check for deprecated APIs as needed.
6. Run unit/integration tests.
7. Validate Backstage configuration.
8. Build packages and the backend bundle.
9. Build the Docker image to verify packaging capability, if CI time permits.

Lint/type-check/test steps usually run before the full build for faster feedback. The Docker build runs after the build because the host-build Dockerfile requires the backend bundle to already be generated.

### 3.2. Post-Merge Pipeline

After merging into a protected branch:

1. Re-run required checks or use results protected by the commit SHA.
2. Build the Docker image with an immutable tag tied to the commit or release version.
3. Scan the image and dependencies.
4. Generate an SBOM and provenance if supported by the system.
5. Push the image to the container registry.
6. Record the image digest.
7. Deploy to staging and run smoke tests.
8. Promote the same image digest to production via approval/protected environment.

Do not rebuild a different image for production after staging has verified it. Promoting the same digest ensures the artifact running in production is the exact artifact that was tested.

### 3.3. Overall Diagram

```mermaid
flowchart TD
    PR["Pull request"]
    I["Immutable install"]
    Q["Lint + typecheck + tests"]
    C["Config / Catalog / Template checks"]
    B["Build all packages"]
    DB["Docker build validation"]
    M["Merge protected branch"]
    IMG["Build and scan release image"]
    REG["Push image + record digest"]
    ST["Deploy staging + smoke test"]
    AP["Approval / protected environment"]
    PROD["Promote same digest to production"]
    PR --> I --> Q --> C --> B --> DB
    DB --> M --> IMG --> REG --> ST --> AP --> PROD
```

If a required step fails, the pipeline must stop and not release an artifact. Do not allow deployment just because a check job was skipped or marked `continue-on-error`.

## 4. Standardizing the Build Environment

### 4.1. Pinning Node.js and Yarn

Backstage supports Node.js versions according to the compatibility matrix of the release in use. Current documentation guides using Node.js 24 or 26 for new apps; choose a version supported by the Backstage release and native dependencies, then use that same version across developer machines, CI, and Docker builds.

The Yarn version should be pinned in `package.json` via the `packageManager` field or the repository's Corepack mechanism. Do not use `yarn@latest` in CI because the same commit may install different dependencies across runs.

Example configuration:

```json
{
  "packageManager": "yarn@4.4.1"
}
```

The version above is just an example; use the actual value pinned by the repository.

### 4.2. Immutable Install

```bash
corepack enable
yarn install --immutable
```

`--immutable` causes the pipeline to fail if installing dependencies requires modifying the lockfile. This detects when package manifests and `yarn.lock` are out of sync.

Principles:

- Commit `yarn.lock`, `.yarnrc.yml`, and any Yarn release/cache files used by the repository.
- Cache the Yarn download cache keyed by lockfile and OS/Node version when needed.
- Do not cache build outputs or `node_modules` across commits without strict controls.
- Do not use caching as a replacement for installation; caching only speeds up dependency downloads.
- If using Yarn Zero-Installs, follow the repository's exact configuration and verify the cache in CI.

### 4.3. Reproducible Builds

To make builds reproducible:

- Build from a fixed commit SHA.
- Pin Node.js, Yarn, package versions, and the Docker base image.
- Use immutable installs.
- Do not download unpinned dependencies during the build step.
- Do not embed dynamic timestamps or secrets into artifacts unless necessary.
- Record the commit SHA, build run ID, and image digest.

Docker host builds require the Node version on the CI runner to be compatible with the Node version in the base image. Native modules such as SQLite or dependencies using `node-gyp` may fail if the two environments diverge.

## 5. Source Code Verification Steps

### 5.1. Lint

Backstage CLI provides repository linting:

```bash
yarn backstage-cli repo lint
```

This command runs ESLint across the packages in the monorepo. If the repository has a custom `lint` script, verify whether it covers new packages/plugins or only runs on changed scopes.

Do not skip linting for a new package just because it has not yet been imported into the frontend/backend. Plugins can be built and published independently.

### 5.2. TypeScript Check

You can use:

```bash
yarn tsc:full
```

`tsc:full` runs a full type check with stricter settings than incremental compilation. If the repository does not yet have this script, inspect the current `package.json` and use the configured TypeScript/Backstage CLI command.

Type checking does not replace package builds. Building also catches bundling, import, package role, and dependency errors that a type-check pass may not expose.

### 5.3. Deprecated API Scan

```bash
yarn backstage-cli repo list-deprecations
```

This command helps detect deprecated Backstage APIs. It can be used in every pull request or enforced more strictly when preparing for a Backstage upgrade. If the repository has existing deprecations, establish a baseline and prevent new deprecations instead of removing the check entirely.

### 5.4. Unit and Integration Tests

```bash
yarn backstage-cli repo test
```

Backstage CLI automatically selects the test runner based on each package's configuration and runs the test suite across the monorepo.

You should test:

- Frontend components and plugin pages.
- Backend plugins/modules, routers, and service factories.
- Catalog processors, entity providers, and permission policies.
- Scaffolder actions and template workflows.
- Database migrations, repositories, and transactions.
- Integration clients and error handling.
- Contracts between internal plugins and core services.

Tests with external dependencies such as PostgreSQL, Redis, Git providers, or Kubernetes should use appropriate service containers/mocks. Do not let tests call production integrations or use real credentials.

### 5.5. End-to-End Tests

When user flows need to be verified, add a Playwright/E2E suite:

```bash
yarn test:e2e
```

Example flows to test:

- User signs in and opens the Software Catalog.
- Entity detail displays owner, lifecycle, and links.
- Software Template loads the form and validates inputs.
- Backend API returns the expected response.
- TechDocs page opens when documentation has been built/published.

E2E tests are time-consuming and require a running app environment. You can run a smoke subset on pull requests and the full suite on merge/nightly.

## 6. Validating Portal Configuration and Content

### 6.1. Validating app-config

Backstage CLI provides the command:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` validates the config structure against the schema.
- `--lax` allows unresolved environment variables in CI, where production secrets are absent.
- Multiple `--config` flags allow checking both the default config and production config.

This command checks structure and schema; it does not prove external endpoints are operational or credentials have the right permissions. Runtime checks require separate integration/smoke tests.

Do not put real secrets into config files just to pass the config check. Use environment variable placeholders and configure secrets at runtime.

### 6.2. Validating Catalog Descriptors

Catalog descriptors are YAML files that control entities, ownership, relations, locations, and placeholder reads. The pipeline should:

- Parse YAML to catch syntax errors.
- Validate `apiVersion`, `kind`, `metadata.name`, `spec.owner`, and required fields per kind.
- Validate entity references and naming conventions.
- Check that URLs/locations use allowlisted hosts.
- Check whether changes to owner/lifecycle/system/domain comply with policy.
- Run tests for custom processors/providers if descriptors depend on custom logic.

Backstage Catalog performs validation during entity ingestion. CI can add validation scripts/schemas or dedicated package tests to fail early before merge. Do not assume a simple YAML parser can validate all Catalog semantic rules.

### 6.3. Validating Software Templates

For each template:

- Parse `template.yaml` and validate `apiVersion`, `kind: Template`, metadata, and spec.
- Check that `parameters` and `steps` have valid structure.
- Verify action IDs are registered in the backend.
- Check input/output mapping between steps.
- Test custom actions with valid inputs, missing fields, and untrusted data.
- Check target repositories and publish permissions.

Do not let CI automatically publish real repositories when testing templates. Use mock actions, test SCM providers, or sandbox organizations.

### 6.4. Validating TechDocs

If `mkdocs.yml`, docs sources, or TechDocs plugins change:

- Validate YAML and MkDocs structure.
- Build documentation in CI using the TechDocs generator matching the organization's configuration.
- Verify plugin dependencies and internal links.
- Check that the `backstage.io/techdocs-ref` entity annotation points to a valid source.
- Do not let docs builds depend on unnecessary production secrets.

TechDocs builds can run locally or in a container per `techdocs.generator.runIn`. Choose a build environment consistent with production and only run on packages/entities with changed documentation if the pipeline supports incremental checks.

## 7. Building Packages and the Backend Bundle

### 7.1. Building All Packages

```bash
yarn build:all
```

In apps created from the Backstage template, this script typically invokes `backstage-cli repo build --all`. It builds the packages in the monorepo and generates the backend bundle needed for Docker packaging.

Benefits:

- Detects build errors that do not appear in type-checking.
- Confirms local workspace dependencies can be bundled.
- Confirms frontend/backend package roles are compatible.
- Produces output consumed by the Docker image step.

For large monorepos, affected package scoping can be used for faster PR feedback, while still running a full repo build on protected branches or nightly.

### 7.2. Building the Backend Separately

In the Docker host-build flow, common steps are:

```bash
yarn install --immutable
yarn tsc
yarn build:backend
```

`yarn build:backend` usually calls the backend workspace's build script to generate `packages/backend/dist/`. Some repositories use different workspace names or scripts; use the exact script generated in the app.

Do not confuse `yarn build:all` and `yarn build:backend`:

- `build:all` builds packages across the monorepo.
- `build:backend` creates the backend bundle for the specific app.

Both can be run when the pipeline needs full package validation and the backend image.

### 7.3. Building the Frontend Independently When Needed

If the frontend is deployed separately, build the app package using the corresponding package build command, e.g., `backstage-cli package build` with the frontend role per package metadata. Do not assume standalone frontend output is always produced by the backend build.

In the default model with `plugin-app-backend`, the frontend build is packaged and served with the backend. Only separate frontend/backend when infrastructure and routing explicitly support it.

## 8. Packaging the Docker Image

### 8.1. Host Build vs. Docker Build

Backstage recommends a host build: install dependencies, type-check, and build the backend bundle on the CI runner; Docker only packages the output. This approach is usually faster and utilizes caches better than a full multi-stage build.

Example:

```bash
yarn install --immutable
yarn tsc
yarn build:backend
docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:local
```

The build context is the repository root because the Dockerfile needs `yarn.lock`, root `package.json`, Yarn configuration, and the backend bundle. Do not run `docker build` with `packages/backend` as the context if the Dockerfile requires root files.

### 8.2. Using the build-image Script

Some Backstage apps have the script:

```bash
yarn build-image
```

This script invokes Docker build with the context and Dockerfile matching the app template. This step requires the backend bundle to be built beforehand. Using the existing script avoids Dockerfile/context path mismatches; if the repository customizes the Dockerfile, re-verify the script.

### 8.3. Dockerfile and Runtime Image

The default Dockerfile is typically located at `packages/backend/Dockerfile`. The image may contain:

- The backend bundle.
- Frontend assets served by the App backend plugin.
- Production dependencies.
- Config files required at runtime.
- Additional runtime resources required by plugins.

Key practices:

- Use a Node base image with the same version as the host build.
- Run the process as a non-root user, typically `node`.
- Set `NODE_ENV=production`.
- Install only production dependencies in the final image.
- Keep `.dockerignore` excluding `.git`, caches, `node_modules`, and local configs.
- Do not copy secrets, `.env`, or `app-config.*.local.yaml` into the image.
- Pin the base image by version/digest according to security update procedures.

The default Backstage image does not turn development configuration into production-ready configuration. You must configure an appropriate authentication provider and persistent database; the default Guest auth provider is not intended for containerized production environments.

### 8.4. Verifying the Image

CI should verify:

- The image builds successfully.
- Runtime command and config paths are correct.
- The container starts in a test environment.
- Health/readiness endpoints operate according to app configuration.
- The app connects to a database and mocked integrations.
- The container runs as non-root and does not require mounting source code.
- No secrets exist in layers, environment, or image metadata.

You can run:

```bash
docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:ci \
  --progress=plain

docker run --rm -p 7007:7007 backstage:ci
```

In CI, use a smoke-test container with a dedicated test database/config, wait for readiness, and send test requests. Do not open ports or call a production database from a pull request job.

## 9. Example GitHub Actions Workflow

### 9.1. Pull Request Validation

The workflow example below illustrates common CI commands. Script names and Node/Yarn versions must match the repository; third-party actions should be pinned by full commit SHA in production environments.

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
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 45

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: 24
          cache: yarn

      - name: Enable Corepack
        run: corepack enable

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

      - name: Build packages
        run: yarn build:all

      - name: Validate configuration
        run: |
          yarn backstage-cli config:check --lax --strict \
            --config app-config.yaml \
            --config app-config.production.yaml

      - name: Build Docker image
        if: github.event_name == 'push' && github.ref == 'refs/heads/main'
        run: yarn build-image
```

This workflow grants no package registry write or deploy permissions. The Docker build only runs after merging to `main`, reducing PR duration and avoiding exposing secrets to untrusted code.

### 9.2. Separating Image Build/Publish Jobs

For production pipelines, permissions should be separated:

- Validation job: `contents: read`, no registry credentials.
- Publish job: runs only on protected branches/tags; has registry write permissions.
- Deploy job: uses protected environments, approvals, and dedicated deployment permissions.

If using GitHub Container Registry, the publish job needs `packages: write`. GitHub OIDC can be used for cloud registries if supported by the provider; avoid storing long-lived access keys in repository secrets.

Example packaging commands after the host build generates the bundle:

```bash
docker buildx build \
  --file packages/backend/Dockerfile \
  --tag ghcr.io/acme/devops-backstage:$GITHUB_SHA \
  --push \
  .
```

`GITHUB_SHA` is the commit SHA provided by GitHub Actions. For other CI systems, use the corresponding commit SHA variable; shell syntax should be adjusted for the runner. Do not use values from pull request titles or branch names in shell commands.

After pushing, save the image digest returned by the registry. Deploy by digest instead of relying solely on tags that can be overwritten.

### 9.3. Triggers and Safe Permissions

- Only build/push images from protected branches or release tags.
- Do not use `pull_request_target` to check out and execute PR code with secrets.
- Do not grant `contents: write`, `packages: write`, or cloud deploy roles to test jobs.
- Use environment protection/required reviewers for production.
- Do not run scripts from untrusted repositories in jobs that hold cloud credentials.
- Pin actions by full commit SHA and enable dependency update automation.

## 10. Artifacts, Versioning, and Supply Chain

### 10.1. Image Tags

A traceable tagging convention:

| Tag | Meaning | Overwritable? |
| --- | --- | --- |
| `sha-<commit>` | Artifact from a specific commit | Should not be |
| `vX.Y.Z` | Release version | No |
| `main` | Latest image from main branch | Yes |
| `latest` | Registry-defined alias | Yes |

Production should deploy an image digest or immutable tag. `main`/`latest` tags are useful for experimentation but are insufficient to reproduce a past deployment.

### 10.2. SBOM and Image Scanning

After building:

- Scan OS packages and application dependencies.
- Generate a Software Bill of Materials (SBOM).
- Triage CVEs by severity, exploitability, and runtime exposure.
- Have a policy blocking releases when unaccepted critical vulnerabilities exist.
- Store scan reports linked to the image digest.

Do not scan only source dependencies. Native libraries and OS packages in the Docker base image must also be kept up to date.

### 10.3. Provenance and Signing

If the registry/deployment platform supports it, generate build provenance and sign images. Provenance should bind:

- Repository and commit SHA.
- Workflow/run identity.
- Builder identity.
- Base image digest.
- Important build parameters.
- Artifact digest.

At deployment time, verify the signature/provenance against policy before allowing the image to run. Do not treat image tags or names as proof of origin.

### 10.4. Artifact Storage and Retention

- Store test reports, coverage, config validation logs, and SBOMs.
- Record the image digest and commit SHA in release records.
- Retain images long enough for rollback per policy.
- Do not store secrets, resolved production configs, or sensitive raw task data in artifacts.
- Old caches/build outputs can be cleaned up, but do not delete release images still within the rollback window.

## 11. CD: Promotion, Smoke Tests, and Rollback

### 11.1. Promoting Across Environments

A typical flow:

1. Publish image from merged commit.
2. Deploy image digest to staging.
3. Run smoke tests and integration checks.
4. Inspect logs, readiness, database migrations, and plugin initialization.
5. Require approval if production release requires human confirmation.
6. Deploy the same image digest to production.

Do not rebuild between staging and production. Environment differences are passed via runtime config/secrets, not baked into the image.

### 11.2. Runtime Configuration

The image should contain application code and production dependencies. Environment-specific values such as database connections, auth secrets, Git tokens, base URLs, and feature flags are provided via secret/config management at runtime.

Verify:

- Config schema is valid.
- Secrets exist and have the right scopes.
- Production auth provider is configured.
- Database is persistent and migration policy is clear.
- Required Catalog locations/integrations are reachable.
- TechDocs storage/generator is appropriate.

### 11.3. Post-Deploy Smoke Tests

Smoke tests do not need to run the entire test suite. They should quickly verify:

- Backend health/readiness endpoints.
- Frontend routes return HTTP success.
- Catalog API returns sample entity data.
- Auth flow works with the configured provider.
- Database queries/migrations are ready.
- A key integration returns a valid response.

Do not let smoke tests create repositories, trigger deployments, or mutate production data unless it is an approved test transaction with cleanup.

### 11.4. Rollback

If a deployment fails:

1. Stop further promotion.
2. Collect the image digest, commit SHA, config version, and logs.
3. Roll back to the previously known-good image digest.
4. Verify whether migrations are backward compatible.
5. Check whether database/schema changes require a forward-fix.
6. Document the root cause and add regression tests.

Rolling back an image does not automatically roll back database migrations. Design migrations using expand/contract and maintain backward compatibility so the previous application version can run during a rollback.

## 12. Troubleshooting and Hands-On Exercise

### 12.1. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `yarn install --immutable` fails | Manifest changed but lockfile not updated | Run install locally, review, and commit `yarn.lock` |
| CI uses different package versions than local | Node/Yarn not pinned | Synchronize Node, Corepack, and `packageManager` |
| Lint does not find new plugin | Workspace/package misconfigured | Check workspace globs and package manifest |
| Type-check passes but build fails | Import/bundle/package role error | Run `yarn build:all` and inspect package build output |
| `config:check` reports missing env | CI lacks production secrets | Use unresolved env placeholders with `--lax`; never commit secrets |
| Docker cannot find backend bundle | Build not run or wrong build context | Build first and run Docker from repository root |
| Native module fails when container runs | Host and image Node versions differ | Use the same Node version and matching build platform |
| Image runs locally but deploy fails | Missing config/secret/runtime dependency | Run smoke tests with similar environment config |
| Fork PR accesses secrets | Workflow grants overly broad permissions | Separate validation from publish/deploy jobs |
| Image deployment not reproducible | Using mutable tag | Record and deploy by digest |
| App rollback causes schema error | Migration broke backward compatibility | Use expand/contract and test rollback |

### 12.2. Checklist Before Enabling Required Pipeline Checks

- [ ] Node.js and Yarn versions are pinned.
- [ ] `yarn.lock` is committed and immutable install succeeds.
- [ ] Lint, type-check, deprecation scan, and tests run from root.
- [ ] Config check includes production config without needing real secrets.
- [ ] Catalog descriptors, Software Templates, and TechDocs are validated when changed.
- [ ] Full package/backend build succeeds.
- [ ] Docker build uses the correct root context and backend Dockerfile.
- [ ] Image runs non-root and contains no secrets.
- [ ] PR CI has no registry/deploy credentials.
- [ ] Release image is scanned, tagged with commit SHA, and digest is recorded.
- [ ] Staging smoke tests run before production promotion.
- [ ] Image rollback and migration compatibility plan exist.

### 12.3. Hands-On Exercise

A Platform Engineering team manages a Backstage portal with Catalog, TechDocs, Scaffolder, a CI status plugin, and an internal Release Insights plugin. Design a GitHub Actions pipeline that meets the following requirements:

1. Use pinned Node.js/Yarn versions and `yarn install --immutable`.
2. Run lint, `tsc:full`, deprecation scan, and unit tests.
3. Validate `app-config.yaml` together with `app-config.production.yaml`.
4. Validate Catalog descriptors and Software Templates changed in pull requests.
5. Build TechDocs when documentation changes.
6. Run `yarn build:all` and Docker build.
7. Only push images when merged into a protected branch.
8. Tag with commit SHA, scan the image, and store the SBOM.
9. Deploy to staging, run smoke tests, and record the image digest.
10. Require approval before promoting the same digest to production.
11. Design rollback when the application release needs to revert but database migrations have already run.

**Completion criteria:** the pipeline installs dependencies reproducibly; PRs fail when code/config/test/build errors occur; the Docker image is built from the exact commit; PRs have no publish/deploy permissions; release images have traceable digests; staging and production run the same artifact; rollback accounts for database compatibility.

## Official References

- [Backstage – Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage – Building a Docker image](https://backstage.io/docs/deployment/docker/)
- [Backstage – Build System](https://backstage.io/docs/tooling/cli/build-system/)
- [Backstage – Configuration](https://backstage.io/docs/conf/)
- [Backstage – Standalone Installation and project structure](https://backstage.io/docs/getting-started/)
- [Backstage – Deploying Backstage](https://backstage.io/docs/deployment/overview/)
- [Backstage – Scaling Backstage](https://backstage.io/docs/deployment/scaling/)
- [GitHub Actions – Workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [Docker – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/)
