# Checking TypeScript, Lint, and Configuration Contracts

## Learning Objectives

After completing this lesson in the **Testing** chapter, you will be able to:

1. Distinguish the roles of TypeScript type checking, linting, formatting, building, and testing.
2. Choose the right verification command for a single package or the entire Backstage monorepo.
3. Explain the difference between `yarn tsc` and `yarn tsc:full`.
4. Use Backstage CLI to lint packages, lint the workspace, and inspect deprecated APIs.
5. Define a configuration schema for a plugin using TypeScript or JSON Schema.
6. Use `config:check`, `config:print`, `config:schema`, and `config:docs` to validate configuration contracts.
7. Validate per-environment configurations without exposing secrets in CI logs.
8. Build a CI pipeline that catches type errors, lint violations, misconfigurations, and broken package builds before deployment.

In the **DEVOPS_BACKSTAGE** module, the portal combines Software Catalog, Software Templates, TechDocs, frontend/backend plugins, and DevOps integrations. When adding a plugin or updating `app-config.yaml`, errors can appear in multiple places: TypeScript no longer matches the contract, wrong package imports, lint catching inappropriate dependencies, or runtime configs containing keys unsupported by the schema. This lesson demonstrates how to validate those contracts with Backstage tools before changes enter shared environments.

## 1. Different Verification Layers Have Different Responsibilities

The Backstage build system separates formatting, linting, type checking, testing, building, and bundling into independent steps. One passing step does not prove the remaining steps are correct. The [Backstage Build System](https://backstage.io/docs/tooling/cli/build-system/) documentation describes these steps and how the CLI supports each part.

| Verification Layer | Issues Detected | Common Tools | Does Not Prove |
| --- | --- | --- | --- |
| Formatting | Inconsistent whitespace, line breaks, and styling | Prettier or repository formatter | Code logic or types are correct |
| Lint | Code rules, wrong imports, unused variables, risky patterns | ESLint, `backstage-cli package lint`, `repo lint` | TypeScript contracts and runtime config are valid |
| Type checking | TypeScript type mismatches, missing properties, wrong signatures, import/type incompatibilities | `tsc`, `yarn tsc:full` | External APIs work or production config has all secrets |
| Config schema validation | Wrong keys, wrong data types, missing required fields, config outside schema | `backstage-cli config:check` | External databases/APIs are reachable or users have permissions |
| Unit/integration tests | Business behavior, components, services, and APIs per test cases | `backstage-cli repo test`, Jest | Every config combination or every deployment environment works |
| Build/bundle | Package compilation, dependency resolution, assets, and production output | `yarn build:all`, `package build` | Runtime can start up and external integrations succeed |

Because these checks are independent, a reliable pipeline needs to run multiple appropriate steps. Do not use lint instead of type checking, do not use build instead of config validation, and do not use config validation instead of integration tests.

## 2. TypeScript Checking in a Backstage Monorepo

Backstage uses TypeScript across multiple packages in the same workspace. By default, the build system organizes the project into one large compilation unit to optimize dependency management and type checking. TypeScript can run incrementally during development to reuse caches. See [Build System: Type Checking](https://backstage.io/docs/tooling/cli/build-system/).

### Running Type Check During Development

From the root of the Backstage workspace:

```bash
yarn tsc
```

`yarn tsc` uses the repository's TypeScript configuration. Incremental compilation makes subsequent runs faster when only part of the source changes. This is the right command for frequent checks during development.

### Running Full Type Check in CI

```bash
yarn tsc:full
```

In a standard Backstage app, `tsc:full` runs workspace-wide type checking with `--skipLibCheck false` and `--incremental false`. This checks declaration types from dependencies as well and does not rely on stale incremental caches. Backstage recommends using this command in CI. See [Setting up CI](https://backstage.io/docs/getting-started/ci/).

| Command | Purpose | When to Use |
| --- | --- | --- |
| `yarn tsc` | Type check using development config, may use incremental cache | Fast iteration during local development |
| `yarn tsc:full` | Full check, no incremental cache and no skipping library type checks | CI, prior to merge or release |

Do not add arbitrary flags to `tsc:full` if the repository already defines a standard script. If a workspace customizes the script, read that workspace's `package.json` script and align CI accordingly.

### Reading and Classifying TypeScript Errors

Common errors:

| Diagnostic | Common Cause | Resolution |
| --- | --- | --- |
| `TS2339 Property ... does not exist` | Accessing a field not in the interface or wrong API version | Check actual types, schemas, and package versions |
| `TS2322 Type ... is not assignable` | Passed value is incompatible with target type | Fix contract or convert data safely |
| `TS2345 Argument ... is not assignable` | Wrong parameter type in function/API call | Check signature and generic types |
| `TS2307 Cannot find module` | Missing dependency, wrong export path, or uninstalled package | Check dependencies, workspace links, and `exports` |
| `TS2741 Property ... is missing` | Object missing a required field | Supply field or adjust interface if field is truly optional |
| `TS18048 possibly undefined` | Value may be undefined/null | Add guards, optional chaining, or fallbacks |

When encountering an error from another package, trace back to its type declaration before reaching for type assertions. Casting via `as unknown as ...` may silence the compiler but hides broken contracts between plugins.

### Checking Newly Added Packages

If a change adds a frontend plugin, backend plugin, or node library, type checking must run at the workspace root so the compiler sees cross-package relationships. For example:

```bash
yarn tsc:full
yarn backstage-cli repo build --since origin/main
```

`repo build --since` builds packages changed relative to a Git ref. Adding a build step helps uncover import, dependency, or output issues that type checking alone might miss. Choose a ref appropriate for CI, such as the pull request base branch; if a shallow clone lacks that ref, fetch it first.

## 3. Linting

The Backstage CLI provides lint commands backed by ESLint and default lint configs for frontend/backend packages. Linting can run on a single package or across the entire workspace. See [Backstage Lint Module](https://backstage.io/docs/tooling/cli/module-lint/).

### Lint a Single Package

Run from the package directory or via a workspace lint script:

```bash
yarn backstage-cli package lint
```

`package lint` lints the entire package directory if no specific file list is passed. This includes TypeScript files. If you only want to check one package in the monorepo, this is the right option.

### Lint the Whole Workspace

```bash
yarn backstage-cli repo lint
```

This command lints packages across the repository. In CI, you can limit linting to changed packages:

```bash
yarn backstage-cli repo lint --since origin/main
```

`--since` takes a Git ref to scope which packages are linted. Prior to release or when changing shared lint configuration, run across the entire workspace so dependent packages are not missed.

### Do Not Auto-Fix During CI Checks

`--fix` allows ESLint to automatically fix certain issues. Use it when intentionally cleaning up locally:

```bash
yarn backstage-cli package lint --fix
```

In CI, typically run lint in check-only mode so the pipeline fails without mutating files in the working directory. To fail on warnings as well, pass `--max-warnings 0` according to repository policy:

```bash
yarn backstage-cli package lint --max-warnings 0
```

### Formatting Is a Separate Step

The Backstage CLI does not own a universal formatter for all apps; apps scaffolded with `@backstage/create-app` commonly use Prettier and may configure different formatters. Therefore, use the formatter script declared at root/package level, for example:

```bash
yarn prettier --check packages/plugins/release-backend/src
```

This is an example if the workspace defines a `prettier` script. Check the repository's actual scripts before using it; do not assume every Backstage app shares the same alias. Passing lint does not mean formatting passes, and vice versa.

## 4. Defining a Configuration Schema for a Plugin

Backstage composes its configuration schema from packages and dependencies in the workspace. The schema is a superset of JSON Schema Draft-07, adding `visibility` and `deepVisibility` keywords to determine whether config values may appear in the frontend or only in the backend. Each package publishes its schema via the `configSchema` field in `package.json`. See [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/).

### Using TypeScript Declarations as a Schema

Suppose the Release plugin requires a base URL, timeout, and token:

File `plugins/release-backend/config.d.ts`:

```ts
export interface Config {
  release: {
    baseUrl: string;
    timeoutSeconds?: number;
    /**
     * Token is read only on the backend.
     * @visibility secret
     */
    token: string;
  };
}
```

`baseUrl` and `token` are required; `timeoutSeconds` is optional. `@visibility secret` keeps the token on the backend and instructs the framework to handle this value carefully in certain contexts.

Declare the schema in `package.json`:

```json
{
  "name": "@internal/plugin-release-backend",
  "backstage": {
    "role": "backend-plugin"
  },
  "configSchema": "config.d.ts",
  "files": [
    "dist",
    "config.d.ts"
  ]
}
```

When the package is published, the schema file must be included in `files` so apps installing the plugin can still collect the schema. If a package works only inside the monorepo and forgets to publish `config.d.ts`, consuming apps may fail to see the config contract.

### Using JSON Schema

If you prefer writing the schema in JSON, the file can declare Backstage's meta-schema:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "release": {
      "type": "object",
      "properties": {
        "baseUrl": {
          "type": "string",
          "description": "Release service URL"
        },
        "timeoutSeconds": {
          "type": "number",
          "minimum": 1
        },
        "token": {
          "type": "string",
          "visibility": "secret"
        }
      },
      "required": ["baseUrl", "token"],
      "additionalProperties": false
    }
  },
  "required": ["release"]
}
```

In `package.json`, point `configSchema` to this JSON file and ensure it is packaged. JSON Schema allows `required`, `type`, `enum`, `minimum`, `pattern`, `additionalProperties`, and other constraints to enforce valid structure.

### Schema Design Guidelines

- Use camelCase for config keys, such as `baseUrl`, `timeoutSeconds`.
- Prefer objects over arrays if operators need to override individual entries.
- Create new top-level keys only when needed; otherwise place config under an existing product/plugin namespace.
- Clearly mark `frontend`, `backend`, or `secret`.
- Never mark tokens, passwords, or private keys as `frontend`.
- Mark fields as required only when the plugin truly cannot operate without them.
- Write descriptions and constraints for fields affecting security, cost, or performance.
- Keep the schema aligned with how the plugin reads config; schemas do not replace runtime validation for dynamic data.

## 5. Checking Configuration Contracts with Backstage CLI

The Backstage CLI includes `config:check`, `config:print`, `config:schema`, and `config:docs` to validate and inspect schemas/configs collected across packages. See [Backstage Config Module](https://backstage.io/docs/tooling/cli/module-config/).

### config:check

This command reads configurations and validates their structure against schemas from packages in the repository:

```bash
yarn backstage-cli config:check
```

In CI, enable strict mode and pass all config files to validate:

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
```

Options:

| Option | Effect |
| --- | --- |
| `--config <path>` | Select a config file; pass multiple times to validate merged files together |
| `--strict` | Ensure configuration has no errors and contains no keys outside the schema |
| `--lax` | Do not require environment variables to resolve at check time |
| `--frontend` | Check only config sections permitted on the frontend |
| `--deprecated` | Print deprecated configuration keys |
| `--package <name>` | Use only schemas applicable to the specified package |

`--lax` is useful in CI environments without production secrets. However, it lets unresolved environment variables pass validation. Therefore, there must still be a deployment-time validation/runtime check with real secrets and environment variables; do not treat `--lax` as proof every variable is populated.

`--strict` is especially effective at catching typos like `backstage.baseUrll` or stale plugin keys. When a schema permits `additionalProperties`, unknown keys may be accepted by design; consider locking down schemas strictly for objects needing explicit contracts.

### config:print

This command prints the loaded and schema-merged configuration:

```bash
yarn backstage-cli config:print --config app-config.yaml --config app-config.production.yaml
```

To inspect what the frontend is allowed to see:

```bash
yarn backstage-cli config:print --frontend --package app
```

Replace `app` with the actual package name of the frontend app in the workspace.

Do not enable `--with-secrets` in CI logs or when sharing output. Resolved configurations can contain internal URLs, tokens, or sensitive details. Restrict output, redact before storing artifacts, and print only the sections needed for investigation.

### config:schema and config:docs

Print the schema collected by the workspace:

```bash
yarn backstage-cli config:schema --package @internal/plugin-release-backend
```

Display generated configuration reference docs from the schema:

```bash
yarn backstage-cli config:docs --package @internal/plugin-release-backend
```

These two commands verify whether a package's schema is recognized by the CLI. If the schema is missing, check `configSchema` in `package.json`, file paths, `files` for publishing, and the app's dependency graph.

## 6. Checking Multi-Environment Configurations

A Backstage deployment typically has a base config and per-environment override files. For example:

```yaml
# app-config.yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

release:
  baseUrl: http://localhost:9000
  timeoutSeconds: 10
  token: ${RELEASE_TOKEN}
```

```yaml
# app-config.production.yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

release:
  baseUrl: https://release-api.example.com
```

Check both files in one pass:

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
```

Passing all relevant files is required so the CLI validates the merged configuration matching actual deployment. If you pass only the production override file, keys inherited from the base config will not be evaluated in the same context.

### Checking Frontend Visibility

Backstage keeps config on the backend by default. Fields needed in the frontend must be marked `@visibility frontend` or `visibility: frontend`. Secrets must stay `secret` and never enter the frontend bundle.

Example:

```ts
export interface Config {
  app: {
    /**
     * Public base URL, readable by the frontend.
     * @visibility frontend
     */
    baseUrl: string;
  };
  release: {
    /**
     * Token only the backend is allowed to read.
     * @visibility secret
     */
    token: string;
  };
}
```

Use `config:check --frontend` and `config:print --frontend` to confirm the frontend receives only schema-allowed fields. Never use visibility as a substitute for authorization; visibility only controls which config values are exposed.

## 7. Example Verification Workflow for the Release Plugin

Suppose the Platform team adds `@internal/plugin-release-backend` with config schema:

- `release.baseUrl`: required, string.
- `release.token`: required, secret.
- `release.timeoutSeconds`: optional, number greater than 0.

### Valid Case

```yaml
release:
  baseUrl: https://release-api.example.com
  token: ${RELEASE_TOKEN}
  timeoutSeconds: 15
```

Expected result: config schema accepts the structure, `token` does not appear in frontend config, and the plugin can read the config once the environment variable is supplied.

### Wrong Type Case

```yaml
release:
  baseUrl: 123
  token: ${RELEASE_TOKEN}
  timeoutSeconds: "fifteen"
```

Expected result: `config:check` reports that `baseUrl` is not a string and `timeoutSeconds` is not a number.

### Missing Required Field Case

```yaml
release:
  baseUrl: https://release-api.example.com
```

Expected result: schema reports missing `token` if the field is declared required.

### Typo Key Case

```yaml
release:
  baseUrl: https://release-api.example.com
  token: ${RELEASE_TOKEN}
  timeOutSeconds: 15
```

Expected result: `config:check --strict` reports that key `timeOutSeconds` is not in the schema if the object disallows additional properties.

### Unset Environment Variable in CI Case

```bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml
```

The command validates structure even when `RELEASE_TOKEN` is unset. At deployment time, re-validate with real secrets and confirm the backend starts up. Never print the token to logs to prove it exists; check resolution status and startup outcome safely.

## 8. Running Checks in CI

The Backstage CI guide recommends checking lint, full TypeScript, tests, deprecated APIs, config schemas, and builds. Standard commands from the docs include: `repo lint`, `tsc:full`, `repo test`, `repo list-deprecations`, `build:all`, and `config:check --lax --strict`. See [Setting up CI](https://backstage.io/docs/getting-started/ci/).

A general pipeline:

```mermaid
flowchart TD
  A["Pull request"]
  B["Install dependencies"]
  C["Lint changed/all packages"]
  D["Full TypeScript check"]
  E["Config schema check"]
  F["Unit/integration tests"]
  G["Build packages and backend"]
  H["Review results"]
  A --> B --> C --> D --> E --> F --> G --> H
```

Example commands for a CI job:

```bash
yarn install --immutable
yarn backstage-cli repo lint
yarn tsc:full
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
yarn backstage-cli repo test
yarn build:all
```

Lint and type checks can run in parallel if CI runners have enough capacity. In large monorepos, use `--since` and success caching to shorten PR turnaround; before releases or when modifying shared configs/schemas, run full checks.

### Additional Pre-Release Checks

```bash
yarn backstage-cli repo list-deprecations
yarn backstage-cli config:check --strict --config app-config.yaml --config app-config.production.yaml
```

`repo list-deprecations` detects usage of deprecated Backstage APIs. Omit `--lax` in config checks inside environments with full environment variables/secrets when the goal is verifying resolution too.

## 9. Reading CI Results and Handling Failures

When a job fails, classify the error before fixing it:

| Failed Job | Evidence to Inspect | Remediation |
| --- | --- | --- |
| Install | Lockfile, registry, patches, and workspace dependencies | Inspect `yarn.lock`, package registry, and patch health |
| Lint | File, line, rule, and package | Fix code or intentionally adjust rules; do not disable rules globally to hide errors |
| TypeScript | Diagnostic code, import path, and type declarations | Fix type contracts, version mismatches, or package exports |
| Config check | Config path, key, expected type, required field | Fix YAML or schema; check override files and environment variables |
| Tests | Assertions, fixtures, mocks, and test setup | Fix behavior or test expectations based on the contract |
| Build | Missing dependencies, output paths, assets, and bundler diagnostics | Fix dependency/build configuration; do not treat passing type checks as sufficient |
| Deprecated API | API symbol and package version | Migrate to replacement APIs or record a migration plan |

Preserve helpful logs while redacting secrets, internal tokens, and credentials. If a pipeline uploads reports as artifacts, restrict artifact read permissions and retention.

## 10. Errors Static Checks Cannot Catch

TypeScript, lint, and config schemas are static checks. They do not replace runtime verification:

- A schema may accept a string URL whose host does not exist.
- `token` may be a string yet be expired or missing scopes.
- A plugin may compile yet external APIs return 401/403.
- Configuration may be valid yet the database is unreachable.
- Frontend visibility may be right yet backend authorization is misconfigured.
- A build may succeed yet the Docker image is missing runtime dependencies or config files.
- `config:check --lax` may pass even when secrets are not supplied in CI.

Therefore, static checks must be followed by startup smoke tests, integration tests against mocked dependencies or staging, health checks, and user-level permission checks. Never put production secrets into pull request pipelines just to prove config resolution works.

## 11. Acceptance Checklist

- [ ] `yarn tsc` passes in local development.
- [ ] `yarn tsc:full` passes in CI.
- [ ] Changed packages pass lint.
- [ ] `repo lint` passes per pipeline scope.
- [ ] Formatting check passes using the repository formatter.
- [ ] Plugin config schema is declared in `package.json`.
- [ ] Schema file is included in package publish `files`.
- [ ] Required/optional fields, types, and constraints are clearly defined.
- [ ] Secrets have `secret` visibility; no secrets exist in frontend config.
- [ ] `config:check --strict` passes for all relevant config files.
- [ ] CI handles environment variables without leaking secrets.
- [ ] `config:print --frontend` contains no backend-only/secret values.
- [ ] Positive and negative config fixtures have been tested.
- [ ] Unit/integration tests pass.
- [ ] Package/backend build passes.
- [ ] Deprecated API scan reviewed prior to release.
- [ ] Smoke tests cover startup, database, and external APIs in staging.

## 12. Hands-On Exercise

**Context:** The Platform team adds the Release backend plugin to Backstage. The plugin accepts `release.baseUrl`, `release.token`, and `release.timeoutSeconds`. Production configuration is split into `app-config.production.yaml`; CI must not have access to production secrets.

**Requirements:**

1. Create `config.d.ts` defining the `release` schema with `baseUrl`, `token`, and `timeoutSeconds`.
2. Declare `configSchema` in `package.json` and include the schema file in `files`.
3. Mark `token` with `@visibility secret`.
4. Create one valid config and three invalid configs: wrong type, missing required field, typo key.
5. Run `config:check --strict` on the base config and production override.
6. Run `config:check --lax --strict` in CI without production secrets.
7. Use `config:print --frontend` to confirm `token` is not exposed.
8. Run `yarn tsc:full`, `repo lint`, `repo test`, and `build:all`.
9. Intentionally introduce a type error and a lint error on a practice branch, record the diagnostics, and fix them.
10. Document results in a CI report, distinguishing static checks from startup/integration tests required in staging.

**Completion criteria:** type check and lint pass; config schema is collected by the CLI; valid config is accepted; invalid configs are rejected; secrets do not appear in frontend config/logs; CI passes without production secrets; build and tests pass.

## 13. Self-Check Questions

1. Why does passing lint not prove TypeScript contracts are valid?
2. How does `yarn tsc` differ from `yarn tsc:full`?
3. When should you use `package lint` vs. `repo lint`?
4. Why is formatting a separate step from linting?
5. Where does Backstage collect plugin config schemas from?
6. What is the role of `configSchema` in `package.json`?
7. Why must schema files be listed in `package.json.files` when publishing?
8. What distinct problems do `config:check --strict` and `--lax` solve?
9. When do you need to pass multiple `--config` flags?
10. Why are startup/integration tests still needed after `config:check` passes?

**Hints:** lint checks code patterns, TypeScript checks type contracts; `tsc:full` disables incremental mode and does not skip library types; `package lint` scopes to one package while `repo lint` checks multiple packages; formatter handles presentation; schemas are collected from packages/dependencies; `configSchema` publishes the schema; schema files must be packaged; strict rejects keys outside the schema while lax permits unresolved environment variables; pass all overlay files; schemas do not check external service connectivity or permissions.

## References

- [Backstage – Setting up CI](https://backstage.io/docs/getting-started/ci/) — lint commands, full type check, tests, config validation, and builds.
- [Backstage – Build System](https://backstage.io/docs/tooling/cli/build-system/) — distinguishing formatting, linting, type checking, testing, and building.
- [Backstage – Lint Module](https://backstage.io/docs/tooling/cli/module-lint/) — `package lint`, `repo lint`, `--since`, and `--fix`.
- [Backstage – Config Module](https://backstage.io/docs/tooling/cli/module-config/) — `config:check`, `config:print`, `config:schema`, and `config:docs`.
- [Backstage – Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/) — TypeScript/JSON schemas, `configSchema`, visibility, and validation.
- [Backstage – Static Configuration](https://backstage.io/docs/conf/) — how Backstage organizes and reads configuration.
- [Backstage – Test Module](https://backstage.io/docs/tooling/cli/module-test/) — running tests per package and across the monorepo.

CLI commands and flags may change across Backstage versions. Run `yarn backstage-cli --help` and each command's help in the target workspace to verify available options before updating CI.
