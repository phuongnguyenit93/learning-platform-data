# Validating Config Schemas Alongside the Plugin Set Before Packaging

## 1. Lesson Objectives

A Backstage app is not just a collection of source code. The application also depends on the installed plugin packages, which plugins are actually enabled in the frontend/backend, the configurations published by each package, and the configuration files per deployment environment. A small change—such as adding a CI/CD plugin, upgrading the Catalog plugin, or removing an integration—can render old configuration invalid, expose secrets to the frontend, leave the backend missing endpoints, or cause the Docker image to omit required packages.

Before packaging, CI must validate **the merged configuration schema from the exact package set** and **the actual set of plugins installed, registered, and built**. These two checks are related but do not replace each other: `config:check` validates static configuration against the schema, whereas whether plugins are actually installed and loaded into the app must be verified through the package graph, registration/discovery, type checking, tests, and builds.

This lesson belongs to the **CI/CD Integration** chapter of the **DEVOPS_BACKSTAGE** module. The module builds an internal developer portal combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; CI/CD, SCM, deployment, and monitoring plugins must be configured consistently so the portal accurately reflects software delivery workflows. After this lesson, you will be able to:

- Explain how Backstage collects and merges config schemas from plugins/packages.
- Declare schemas using TypeScript `.d.ts` or JSON Schema in `package.json`.
- Verify schema files are packaged inside published packages.
- Inventory frontend plugins, backend plugins, and backend modules.
- Distinguish installed packages, registered plugins, and actually discovered plugins.
- Validate default configuration alongside production/staging configuration files.
- Use `config:check` with `--strict`, `--lax`, `--frontend`, `--package`, and multiple `--config` flags.
- Use `config:schema`, `config:print`, and `config:docs` to investigate errors.
- Verify the lockfile and dependency set before building artifacts.
- Build CI gates for lint, type checking, tests, config validation, and builds.
- Detect stray configurations, missing plugins, schema version mismatches, and exposed secrets.
- Establish release-blocking criteria when the plugin set and configuration are inconsistent.

## 2. Why Validate Schemas Alongside the Plugin Set?

### 2.1. Plugins Contribute Configurations to the Combined Schema

Each Backstage plugin or package can publish a portion of the config schema. During validation, Backstage CLI collects schemas from packages in the repository and dependencies within the Backstage ecosystem, then merges them into a unified schema to validate configuration.

For example:

- Catalog contributes keys under the `catalog` namespace.
- Scaffolder contributes keys under the `scaffolder` namespace.
- TechDocs contributes builder, publisher, or generator configurations.
- SCM integrations contribute host, URL, and credential configurations.
- CI/CD plugins may contribute endpoint, project, organization, or webhook configurations.
- Internal packages may contribute custom namespaces like `platformHealth` or `deploymentInsights`.

When plugins are added or removed, the schema set can change. Configuration that was valid for a previous plugin set is not guaranteed to remain valid after the dependency graph changes.

### 2.2. Three Sets That Must Stay Synchronized

| Set | Contents | How to Verify |
| --- | --- | --- |
| Package set | Frontend/backend packages, plugins, modules, and dependencies | package.json, workspace manifests, and lockfile |
| Runtime plugin set | Plugins discovered/imported by the app or registered by the backend | app.packages, frontend imports, backend.add(...) |
| Configuration set | Config keys and values per environment | app-config*.yaml and merged config schema |

A package can exist in `package.json` without being registered in the backend. A frontend plugin can be installed without being placed into a page or entity layout. A config key can linger after its package has been removed. Therefore, all three sets must be verified.

### 2.3. Pre-Packaging Validation Flow

```mermaid
flowchart TD
    A[Pull request modifies plugin or config] --> B[Read workspace manifests and lockfile]
    B --> C[Inventory frontend/backend plugins]
    C --> D[Collect schemas from package graph]
    D --> E[Strict config:check across all env configs]
    E --> F[Check frontend config visibility]
    F --> G[Lint, type check, and tests]
    G --> H[Build all packages]
    H --> I[Package backend bundle / container image]
    I --> J[Smoke test artifact]
```

If schema validation fails, CI stops before packaging. If configuration is valid but plugin registration or the build fails, CI also withholds the artifact.

## 3. How Backstage Collects Config Schemas

### 3.1. Which Packages Contribute Schemas?

Backstage CLI collects schemas from packages and dependencies in the repository belonging to the Backstage ecosystem, including the root package and transitive dependencies. According to current documentation, a package is typically recognized if it has at least one dependency in the `@backstage` namespace or declares a top-level `configSchema` field in `package.json`; this discovery rule may evolve across versions.

A package's schema is declared at a single entry point, `configSchema`, in `package.json`. Its value can be an inline JSON schema or a relative path to a `.json` or `.d.ts` file.

This has two consequences:

1. Adding a plugin package can introduce new schemas in the next validation run.
2. If a package needs a schema but does not declare it, or the file is missing from the package artifact, plugin configuration may go unchecked.

### 3.2. TypeScript Schemas in config.d.ts

Example of a CI/CD package with custom configuration for a GitHub Actions provider:

```ts
export interface Config {
  ciIntegration: {
    githubActions: {
      baseUrl: string;
      organization: string;

      /**
       * Token used on the backend.
       * @visibility secret
       */
      token: string;

      pollIntervalSeconds?: number;
    };
  };
}
```

A TypeScript schema must export a `Config` interface. Required and optional fields must reflect the exact contract consumed by the plugin. Do not mark a field optional in the schema if the plugin unconditionally calls `getString()` and requires it at runtime.

Visibility annotations govern config distribution to the frontend:

- `frontend`: values may be sent to the frontend.
- `backend`: backend only; this is the default.
- `secret`: backend only and handled more strictly in certain contexts.
- `@deepVisibility secret`: applies visibility recursively down the entire nested object.

Never mark credentials as `frontend`. Visibility is not a secret manager; production secrets must still be injected from a secret store or runtime environment.

### 3.3. Registering the Schema in package.json

Example package metadata:

```json
{
  "name": "@internal/plugin-ci-integration-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

If the package is published, `config.d.ts` must be listed in `files` so it is included in the package artifact. If the file is not published, consumers can install the plugin without receiving its contributed schema.

`configSchema` can also point to a JSON Schema file. Example:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "ciIntegration": {
      "type": "object",
      "properties": {
        "githubActions": {
          "type": "object",
          "properties": {
            "baseUrl": {
              "type": "string"
            },
            "organization": {
              "type": "string"
            },
            "token": {
              "type": "string",
              "visibility": "secret"
            }
          },
          "required": [
            "baseUrl",
            "organization",
            "token"
          ]
        }
      }
    }
  },
  "required": ["ciIntegration"]
}
```

JSON Schema uses Backstage's extended dialect based on JSON Schema Draft-07 and declares the meta-schema `https://backstage.io/schema/config-v1` to enable validation and autocomplete. Do not author a standalone schema outside this dialect if you intend to use Backstage visibility annotations.

### 3.4. How Are Schemas Merged?

Each package contributes a schema fragment; Backstage CLI merges these fragments into a unified schema. When multiple packages declare the same key, their definitions must be compatible. For instance, one package marking a field `frontend` while another marks the same field `secret` can cause merge failures.

Partition namespaces by responsibility and avoid having multiple plugins co-own a single key. If a configuration is shared across packages, designate one package as the schema owner and let other packages consume that contract.

### 3.5. Schema Validation Does Not Prove Plugins Are Loaded

`config:check` can succeed even when a plugin is installed but not yet registered in runtime. Conversely, a registered plugin lacking a schema can leave its configuration insufficiently checked.

Therefore:

- Schema validation confirms structure and data types.
- The package graph confirms dependencies exist in the workspace.
- Plugin registration/discovery confirms runtime loads the feature.
- Type checking, tests, and builds confirm code compiles, works, and packages cleanly.

Never treat a single `config:check` command as sole proof that the plugin set is complete.

## 4. Inventorying the Plugin Set Before Building

### 4.1. Distinguishing Frontend and Backend Packages

Backstage apps are typically structured as Yarn workspaces:

| Common Location | Contents |
| --- | --- |
| packages/app | Frontend app and frontend plugin dependencies |
| packages/backend | Backend app and backend plugin dependencies |
| plugins/* | Internal plugins or modules developed in the repository |
| Root package.json | Workspace scripts, tooling, and shared dependencies |

Frontend UI plugins are added to `packages/app`; backend plugins are added to `packages/backend`. Do not add a frontend plugin to the backend package just because its name contains "plugin", and vice versa.

### 4.2. Frontend Plugins with Feature Discovery

The New Frontend System can automatically discover plugins from the app package's dependencies. Common configuration:

```yaml
app:
  packages: all
```

When feature discovery is enabled, adding the package to `packages/app` dependencies is the primary step for the app to recognize the plugin. However, the plugin may still need configuration or placement on appropriate pages, routes, entity tabs, or extensions if it does not surface standalone.

For apps using the legacy frontend system or without feature discovery enabled, plugins may be manually imported in `packages/app/src/App.tsx` and wired to routes/pages. CI must verify the exact mechanism used by the repository.

### 4.3. Backend Plugins with the New Backend System

Backend plugins must be installed in the backend workspace and registered with the backend instance. Example:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-scaffolder-backend'));
backend.add(import('@backstage/plugin-techdocs-backend'));

backend.start();
```

Backend modules extending a plugin must also be installed and added to the backend instance. If a package is in dependencies without being added, the target plugin's extension point will not receive the module.

With the legacy backend system, plugins may be integrated via legacy routers or backend factories. Do not mix New Backend System examples into a legacy repository without checking the migration path.

### 4.4. Inventory Table for a CI/CD Portal

A simple inventory helps reviewers cross-check packages, runtime registration, and config namespaces:

| Capability | Frontend Package | Backend Package | Config Namespace / Source |
| --- | --- | --- | --- |
| Software Catalog | @backstage/plugin-catalog | @backstage/plugin-catalog-backend | catalog |
| Software Templates | @backstage/plugin-scaffolder | @backstage/plugin-scaffolder-backend | scaffolder |
| TechDocs | @backstage/plugin-techdocs | @backstage/plugin-techdocs-backend | techdocs |
| CI/CD integration | Active CI/CD plugin | Corresponding backend provider | Plugin-published namespace |
| SCM integration | UI components using SCM | SCM integration/provider | integrations and plugin-specific config |
| Kubernetes | Kubernetes UI plugin | Kubernetes backend provider | kubernetes |

This inventory is illustrative, not a mandatory list for every Backstage app. Package names and config namespaces should be pulled from the actual installed plugin versions.

### 4.5. Verifying Dependencies and the Lockfile

The plugin set is determined by the dependency graph, workspace manifests, and registration code. Before building:

- Confirm packages are added to the right workspace.
- Confirm plugin versions are compatible with the Backstage version in use.
- Check `peerDependencies` and duplicate dependency versions.
- Confirm internal packages have accurate `backstage.pluginId`/`role` if the project uses this metadata.
- Confirm the lockfile is updated to match package manifests.
- Use immutable package manager mode so CI does not silently alter the lockfile.

Example with Yarn:

```bash
yarn install --immutable
```

This command fails CI if the lockfile does not reflect current manifests. For repositories using Yarn Classic, use the corresponding frozen lockfile flag per repo configuration. Do not switch package managers or versions inside a single pipeline job.

## 5. Validating Configuration Against Schemas

### 5.1. Basic config:check Command

Suppose the CI/CD plugin declares a schema under the `ciIntegration` namespace, with corresponding configuration:

```yaml
ciIntegration:
  githubActions:
    baseUrl: https://api.github.com
    organization: platform-engineering
    token: ${GITHUB_TOKEN}
    pollIntervalSeconds: 30
```

The token value is sourced from the runtime environment. Never commit real tokens into YAML files.

From the Backstage repository root:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml
```

`config:check` confirms static configuration can be loaded and matches schemas collected from packages in the repository. With `--strict`, the CLI checks for config errors and rejects keys absent from the schema.

This helps catch:

- Misspelled key names.
- Keys belonging to removed plugins.
- Configuration values with wrong data types.
- Missing required fields.
- Packages no longer contributing schemas for configured keys.
- Schema conflicts across packages.

### 5.2. Combining --lax and --strict in CI

CI normally lacks production secrets. Use:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Meaning:

- `--lax`: does not require environment variables to resolve during validation.
- `--strict`: requires config structure to match the schema and contain no extra keys outside the schema.
- Multiple `--config`: validates configuration after merging files in the order passed to the CLI.

`--lax` does not disable schema validation. However, it also means CI does not prove real secrets exist or hold valid values. Verifying secret presence and external service access requires a separate step in deploy/smoke-test environments.

### 5.3. Checking All Environment Overlays

If production runtime loads `app-config.yaml`, `app-config.production.yaml`, and a cluster-specific file, CI must pass that exact file set:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml \
  --config app-config.cluster.yaml
```

Do not check only the base file. An overlay can override a valid value with the wrong data type or retain a key removed by a plugin.

File order must match the order used by the app/backend startup command. `--config` paths resolve relative to the CLI process's working directory; therefore run the command from the repository root or specify corresponding paths.

### 5.4. Checking Frontend Visibility

Run dedicated validation for the frontend portion of configuration:

```bash
yarn backstage-cli config:check --lax --strict --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

This command validates only frontend configuration. Full validation for backend configuration must still be run.

You can print the frontend configuration to inspect what values are exposed to the client:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Do not use `--with-secrets` in CI logs or public artifacts. `config:print` output may contain URLs, hostnames, or environment details; control access to artifacts if saved.

### 5.5. Checking a Specific Package

When a package contributes a large schema, you can validate its schema individually using `--package`:

```bash
yarn backstage-cli config:check --lax --strict \
  --package @internal/plugin-ci-integration-backend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

The package name must match `package.json`. Per-package validation is useful for diagnostics, but does not replace full-app validation since final production configuration is merged across many packages.

## 6. Using CLI Commands to Investigate Schemas

### 6.1. Printing the Combined Schema

Use `config:schema` to view the schema collected by the CLI:

```bash
yarn backstage-cli config:schema --format yaml
```

You can scope to one package:

```bash
yarn backstage-cli config:schema \
  --package @internal/plugin-ci-integration-backend \
  --format json
```

When using output in pipelines, add `--silent` to Yarn if Yarn's output pollutes JSON/YAML. The combined schema confirms whether a plugin package has contributed its config keys.

### 6.2. Printing Resolved Configuration

`config:print` displays static configuration after merging files and applying schemas from local packages:

```bash
yarn backstage-cli config:print \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Use this command to see which value wins after merging, especially when the same key appears in multiple files. By default it avoids printing secrets; never add `--with-secrets` into logs.

### 6.3. Generating Config Documentation

`config:docs` opens a reference documentation page for the local config schema:

```bash
yarn backstage-cli config:docs
```

You can scope by package:

```bash
yarn backstage-cli config:docs \
  --package @internal/plugin-ci-integration-backend
```

This is a helpful tool for developers/reviewers wanting to see which keys a plugin exposes, field descriptions, and visibility. It is not a primary CI validation step because it opens documentation for human inspection.

### 6.4. Finding Deprecated Configuration

You can use the `--deprecated` option when checking configuration:

```bash
yarn backstage-cli config:check --deprecated \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Review deprecated keys before upgrading plugins or Backstage versions. If a key has been removed, update configuration and plugin versions together; do not disable strict validation to suppress warnings.

## 7. Verifying Package Config Schemas Before Publishing

### 7.1. Schema File Included in the Package Artifact

A common failure occurs when a package works inside the monorepo because the schema file is present in the source tree, but when published it is omitted from the tarball. Check `files` in `package.json`:

```json
{
  "files": [
    "dist",
    "config.d.ts",
    "README.md"
  ],
  "configSchema": "config.d.ts"
}
```

After package build/prepack, confirm the tarball contains the schema file. You can use package manager pack/dry-run or inspect the artifact file list per repository scripts. Never assume a file sitting in the source tree is automatically included in the published package.

### 7.2. Schema Must Match Runtime Access

Suppose the schema requires `baseUrl` and `token`:

```ts
export interface Config {
  ciIntegration: {
    provider: {
      baseUrl: string;
      token: string;
    };
  };
}
```

Runtime code must read the matching paths:

```ts
const providerConfig = config.getConfig('ciIntegration.provider');
const baseUrl = providerConfig.getString('baseUrl');
const token = providerConfig.getString('token');
```

If the schema declares `ciIntegration.githubActions.token` while runtime reads `ciIntegration.provider.token`, validation may pass on a configuration the plugin cannot read. Inspect schema and code paths in the same pull request.

### 7.3. Optional, Default, and Required

Only declare a field required if the plugin genuinely needs it to start or perform its function. If an optional field has a default in code, document that default in the schema and config docs so operators understand the behavior.

Do not invent fake defaults just to make CI pass when an endpoint/credential is actually required. For credentials, the schema only confirms the field is declared; it does not verify that the token is valid or has proper scopes.

### 7.4. Visibility Must Be Consistent

If a plugin needs to expose `baseUrl` to the frontend while keeping `token` backend-only:

```ts
export interface Config {
  ciIntegration: {
    provider: {
      /** @visibility frontend */
      baseUrl: string;

      /** @visibility secret */
      token: string;
    };
  };
}
```

Do not put `@deepVisibility frontend` on a parent object containing `token`. Check with `config:check --frontend` and `config:print --frontend` to catch schema conflicts or unintended visibility exposure.

## 8. Building a Pre-Packaging CI Pipeline

### 8.1. Recommended Gates

Backstage CI documentation recommends running lint, type checking, tests, deprecated API checks, build, and config validation. Docker image building can be an additional step depending on CI runtime budget.

| Gate | Command | Purpose |
| --- | --- | --- |
| Dependency integrity | yarn install --immutable | Lockfile matches manifests |
| Lint | yarn backstage-cli repo lint | Code quality across monorepo |
| Type check | yarn tsc:full | Full TypeScript verification |
| Tests | yarn backstage-cli repo test | Package testing |
| Deprecations | yarn backstage-cli repo list-deprecations | Detect deprecated Backstage APIs |
| Config | yarn backstage-cli config:check --lax --strict ... | Validate config against combined schema |
| Build | yarn build:all | Build packages and backend bundle |
| Image | yarn build-image | Verify Docker image if repo provides script |

Script names may vary across Backstage releases or customized repositories. Use the scripts declared in the root `package.json` and the documentation for your installed version.

### 8.2. Example CI Steps

Example shell steps for a CI pipeline job:

```yaml
steps:
  - name: Install dependencies
    run: yarn install --immutable

  - name: Validate configuration
    run: |
      yarn backstage-cli config:check --lax --strict \
        --config app-config.yaml \
        --config app-config.production.yaml

  - name: Validate frontend configuration
    run: |
      yarn backstage-cli config:check --lax --strict --frontend \
        --config app-config.yaml \
        --config app-config.production.yaml

  - name: Lint
    run: yarn backstage-cli repo lint

  - name: Type check
    run: yarn tsc:full

  - name: Tests
    run: yarn backstage-cli repo test

  - name: Check deprecated APIs
    run: yarn backstage-cli repo list-deprecations

  - name: Build packages
    run: yarn build:all

  - name: Build image
    run: yarn build-image
```

These are illustrative steps; an actual pipeline needs checkout, Node/Yarn setup, caching, and artifact configuration per your CI platform. If Docker builds are slow, run them on merges to the main branch or release pipelines.

### 8.3. Do Not Expose Secrets in Validation Logs

`--lax` allows CI to validate schemas when secret environment variables are not injected. To verify secret existence at deployment time, run preflight checks in an environment with secret manager access:

- Check environment variables exist without printing their values.
- Check secret versions and rotation status.
- Verify the workload identity has permission to read secrets.
- Smoke test external provider connectivity using injected credentials.
- Do not upload resolved configs containing secrets as artifacts.

Build artifacts can be reused between staging and production if secrets are injected at runtime. Never bake tokens into Docker images or static frontend bundles.

### 8.4. Post-Build Runtime Plugin Verification

After `build:all` succeeds, smoke test the artifact:

- Backend boots with test environment configuration.
- Expected backend plugins expose their routes/health endpoints.
- Frontend renders plugin pages or extensions.
- Catalog API operates and returns data.
- Scaffolder loads required templates/actions.
- TechDocs backend/frontend connects to the configured publisher.
- CI/CD plugin can call its provider in a sandbox.
- Startup logs contain no plugin registration or config parsing errors.

Do not validate solely with an HTTP 200 on the root page. A plugin can fail to register while the frontend app still renders.

## 9. Handling Validation Errors and Plugin Mismatches

### 9.1. Unrecognized Keys

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Unknown config key | Misspelled key or package schema not collected | Check namespace, configSchema, and package dependencies |
| Key belongs to removed plugin | Leftover config after removing package | Remove key or intentionally reinstall plugin |
| Plugin installed but schema missing | Package lacks configSchema or schema file not packaged | Inspect package.json, files, and package tarball |
| Config key absent at runtime | Package in dependencies but plugin not registered/discovered | Check backend.add, app.packages, or frontend imports |
| Missing required value | Required field absent from merged config | Check base config and environment overlays |
| Wrong data type | YAML string/number/boolean does not match schema | Fix type in YAML |
| Schema merge conflict | Two packages declare same field with incompatible visibility/types | Identify owning package and unify schema |
| Frontend config missing field | Field defaults to backend-only or marked secret | Check visibility and --frontend |
| CI passes but runtime credential error | --lax skips env var resolution | Check secrets during deploy preflight |
| Plugin build fails after install | Peer dependency or Backstage version incompatibility | Inspect package graph and lockfile |

### 9.2. Plugin Is in App but UI Does Not Appear

Check:

1. Package is listed in `packages/app` dependencies.
2. New Frontend System has `app.packages: all` if using feature discovery.
3. For manual installation, the plugin is imported and attached to a route/page.
4. Plugin extensions are configured in `app.extensions` if required.
5. Browser console and backend logs have no module loading errors.
6. Required config exists in the current environment.

Do not add duplicate package dependencies to fix route or extension registration issues.

### 9.3. Backend Plugin Fails to Start

Check:

- Package is in `packages/backend`.
- Backend feature is added via `backend.add(import(...))` in the New Backend System.
- Backend module has the right `pluginId` and is added alongside the target plugin.
- Plugin config schema is collected.
- Required config fields are present.
- Service dependencies are provided.
- Integration credentials have the correct format and permissions.
- There are no duplicate plugin/module IDs or mismatched package versions.

### 9.4. Configuration Is Valid but CI/CD Functionality Does Not Run

Schema validation does not check whether endpoints are reachable or tokens have permissions. Next, verify:

- DNS, TLS, and network egress.
- Token expiry, scopes, and organization restrictions.
- Webhook secrets and callback URLs.
- Correct project/repository IDs.
- Provider API rate limits.
- Permissions in GitHub/GitLab/Jenkins/cloud.
- Backend plugin routes and scheduled tasks are initialized.
- Provider audit logs record incoming requests.

## 10. Hands-On Exercise: Adding a CI/CD Plugin and Validating Before Packaging

### Context

The Platform Engineering team adds a CI/CD plugin to the Developer Portal to display pipelines and build status. The new plugin requires a GitHub Actions endpoint, organization, and backend token. Simultaneously, the team upgrades the Catalog version and removes a legacy integration. The goal is to block pull requests from packaging the app if schemas, the plugin set, and environment configurations no longer match.

### Execution Steps

1. Identify the active Backstage version and package manager/version.
2. Add the CI/CD frontend plugin to the right app workspace.
3. Add the backend plugin/provider to the right backend workspace.
4. If using the New Frontend System, verify feature discovery or register the plugin manually per current architecture.
5. If using the New Backend System, add the backend plugin and modules to the backend instance.
6. Confirm the lockfile is updated and `yarn install --immutable` succeeds.
7. Identify which packages contribute config schemas for the CI/CD plugin.
8. Add `configSchema` to package metadata and include the schema file in `files` if published.
9. Declare endpoint, organization, and token in the schema; mark token as `secret`.
10. Add plugin configuration to `app-config.yaml` and the production overlay file.
11. Run `config:schema` to confirm the plugin schema is collected.
12. Run `config:check --lax --strict` across all config files.
13. Run `config:check --frontend` to verify configuration sent to the browser.
14. Run `config:print --frontend` and confirm the token does not appear.
15. Run `config:docs` for reviewers to inspect schema documentation.
16. Test adding a misspelled key and confirm strict validation fails.
17. Test removing a plugin package while leaving its config key and confirm CI flags the unrecognized key.
18. Test installing a plugin while skipping runtime registration; confirm smoke tests catch the inactive plugin.
19. Run lint, type check, and tests.
20. Run `build:all` and build the Docker image.
21. Boot the artifact in a test environment and verify Catalog, Scaffolder, TechDocs, and the CI/CD page.
22. Inspect logs, secrets, and audit events; ensure no credentials exist in frontend bundles or images.
23. Document the plugin inventory, schema owners, config files, and release evidence.

### Completion Criteria

- Plugin packages are added to the correct frontend/backend workspaces.
- Plugins are discovered or registered properly with the repository's frontend/backend system.
- The lockfile is consistent with package manifests.
- Config schemas are collected from the package graph.
- Schema files are included in package artifacts if published.
- `config:check --strict` passes with all config overlays.
- `--lax` is used only for validation when CI lacks runtime secrets.
- Frontend config contains no backend credentials.
- Unrecognized keys and schema conflicts are caught.
- Lint, type check, tests, and build all succeed.
- Smoke tests confirm plugins are active in the artifact.
- Inventory and release evidence exist.

### Self-Check Questions

1. Why does Backstage merge schemas from multiple packages?
2. What role does `configSchema` in `package.json` play?
3. Why must `config.d.ts` be included in `files` when publishing a package?
4. What kinds of errors does `config:check --strict` detect?
5. How does `--lax` change validation behavior?
6. Why must all production config files be passed to the CLI?
7. Does `config:check --frontend` replace full-app validation?
8. How does `config:schema` help confirm a plugin contributed its schema?
9. Why does an installed package not guarantee the plugin is registered at runtime?
10. How does the New Frontend System use feature discovery?
11. How must backend plugins be added to the backend instance?
12. Why must the lockfile be verified in CI?
13. Why does config validation not prove external tokens are still valid?
14. Which capabilities should post-build smoke tests verify?

## 11. Principles for Validating Schemas and Plugin Sets Before Packaging

- Keep the package set, runtime plugin set, and configuration set synchronized.
- Add frontend plugins to the right app workspace and backend plugins to the right backend workspace.
- Verify plugins are discovered/imported or registered in the backend instance.
- Define config schemas in the package owning the configuration.
- Package schema files with the package when publishing.
- Use `config:schema`, `config:docs`, and `config:print` for investigation.
- Run `config:check --strict` across all deployed config files.
- Use `--lax` in CI when environment secrets are not injected; verify secrets separately at deployment.
- Run frontend-only config validation to audit visibility.
- Never write secrets into frontend bundles, logs, or Docker images.
- Use immutable installs to verify the lockfile.
- Run lint, type check, tests, deprecation scan, and build before packaging.
- Smoke test artifacts to confirm plugins actually function.
- Block releases whenever schemas, package graph, plugin registration, or environment configs disagree.

## References

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): lint, type check, tests, config validation, and build gates.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): schema collection from packages, configSchema, .d.ts, JSON Schema, and visibility.
- [Backstage — Config Module](https://backstage.io/docs/tooling/cli/module-config/): config:check, config:schema, config:print, config:docs, and CLI options.
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/): adding frontend plugins to workspaces and feature discovery.
- [Backstage — Package Metadata](https://backstage.io/docs/tooling/package-metadata/): package metadata in the Backstage ecosystem.
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/next/conf/writing/): multiple config files and selecting configs with --config.
- [Backstage — Static Configuration](https://backstage.io/docs/conf/): schema validation, config reading, and visibility.
- [Backstage — Commands](https://backstage.io/docs/tooling/cli/commands/): Backstage CLI command reference.
