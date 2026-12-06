# Checking Effective Configuration and Detecting Invalid Keys

## Learning Objectives

After this lesson, you will be able to:

- Explain how Backstage's effective configuration is constructed from multiple files, environment variables, and included data.
- Compute the precedence order when `app-config.yaml`, `app-config.local.yaml`, environment-specific configs, and `APP_CONFIG_` variables are present.
- Distinguish YAML syntax errors, keys undeclared in schemas, wrong data types, missing required values, and errors when plugins read configuration.
- Use `backstage-cli config:check`, `config:docs`, `config:print`, and `config:schema` to validate configuration.
- Define schemas for plugins, set appropriate visibility levels, and protect integration tokens for Git, CI/CD, or internal services.

## 1. "Configuration in a File" Is Not Necessarily What Is Running

A Backstage portal typically requires many parameters: frontend and backend URLs, databases, identity, Git providers, Software Catalog data sources, Software Templates behavior, TechDocs storage locations, and DevOps plugin endpoints. These parameters may be declared across multiple files and altered per deployment environment.

Therefore, seeing a value in `app-config.yaml` does not guarantee that is the value the Backstage process is using. A local or production file may override it; an environment variable may take higher precedence; or a missing variable may prevent substitution from producing the expected value.

**Effective configuration** is the result after Backstage selects configuration sources, merges them in precedence order, processes environment variables/includes, and applies schemas and visibility for each usage context.

For example, the base config may point to a development environment API, while the production deployment supplies `APP_CONFIG_deploymentStatus_apiBaseUrl` pointing to the production API. When the process reads configuration, the environment value takes higher precedence than the file value.

This creates two distinct questions:

1. **Which value is currently in effect?** Inspect sources, precedence order, and merging.
2. **Is that value valid?** Check against schemas, data types, required fields, and allowed usage scope.

Checking only one of these two questions easily misses errors.

## 2. Configuration Sources in Backstage

Backstage uses YAML configuration and allows combining multiple sources to serve local development, CI, and different deployment environments.

| Source | Typical Role | Notes |
| --- | --- | --- |
| `app-config.yaml` | Application base configuration | Usually stored in the repository |
| `app-config.local.yaml` | Overrides for a developer machine | Backstage scaffolds typically add this file to `.gitignore` |
| `app-config.<environment>.yaml` | Per-environment config such as staging or production | Selected via `BACKSTAGE_ENV` or passed explicitly |
| `app-config.<environment>.local.yaml` | Local overrides for a specific environment | Higher precedence than corresponding environment files |
| `--config <path>` | Specifies one or more configuration files | When `--config` is passed, every file to load must be declared explicitly |
| `APP_CONFIG_...` variables | Overrides a single configuration key | Highest precedence among the sources listed above |
| Includes and substitution | Loads values from environment variables, files, or other configs | Processed when loading configuration |

`app-config.yaml` typically holds shared values and can be committed. `app-config.local.yaml` is convenient for local settings on a developer's machine, yet being ignored by Git **does not turn it into a safe secret store for production**. Production secrets must be provisioned via a secret manager, deployment environment, or appropriate secret management mechanism.

### 2.1. Per-Environment Configuration with `BACKSTAGE_ENV`

The `BACKSTAGE_ENV` variable accepts a single environment name or a comma-separated list of names. Example:

~~~bash
BACKSTAGE_ENV=e2e-test,production
~~~

With the example above, the default file loading order is:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

Non-existent files (other than the default required base file) can be skipped. Standard environment files are loaded before local files, so local overrides take higher precedence. Within each group, the environment order follows the declared order.

Avoid creating too many overlapping files without conventions. Whenever the same key appears in multiple places, operators must be able to explain clearly which source wins.

### 2.2. Specifying Files with `--config`

Multiple `--config` flags can be passed:

~~~bash
yarn start --config app-config.yaml --config app-config.staging.yaml
~~~

Relative paths are resolved from the **working directory of the process**. This is a common reason commands work in the repository root yet fail to find files when run from the backend package or inside a container.

An easily confused point: when one or more `--config` flags are passed, Backstage does not automatically load the default file set. If you need both the base configuration and environment configuration, pass both as in the example. A file passed later takes higher precedence than a file passed earlier.

## 3. Precedence Order and Merge Rules

Configuration sources are not simply concatenated YAML files. Backstage merges them by precedence:

~~~mermaid
flowchart TD
    A[Default file set] --> M[Merge configuration]
    B[BACKSTAGE_ENV / local overrides] --> M
    C[Explicit file set via --config replaces default set] --> M
    D[APP_CONFIG_ environment overrides] --> M
    M --> E[Effective configuration]
    E --> F[Schema and visibility]
    F --> G[Frontend / Backend Config API]
~~~

With the default file set, `app-config.local.yaml` has higher precedence than `app-config.yaml`. With a `--config` list, the last file has the highest precedence. Environment variables prefixed with `APP_CONFIG_` have the highest precedence over all files.

Merge rules:

| Value Type | Behavior |
| --- | --- |
| Object | Merged recursively across child keys |
| Primitives such as string, number, boolean | Value from the higher-precedence source completely replaces the old value |
| Array | Replaces the entire array; elements from different files are not automatically concatenated |
| `null` | Treated as intentionally having no configuration at that path; does not fall back to lower-precedence sources |

Base configuration example:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.dev.example.com
  timeoutMs: 3000
  headers:
    accept: application/json
    x-portal: backstage
  allowedProjects:
    - catalog
    - scaffolder
~~~

Production override file:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  headers:
    x-portal: developer-portal
  allowedProjects:
    - catalog
~~~

Merged result:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  timeoutMs: 3000
  headers:
    accept: application/json
    x-portal: developer-portal
  allowedProjects:
    - catalog
~~~

The `headers` object preserves `accept` from the base config and replaces `x-portal`. The `allowedProjects` array is replaced in full, so `scaffolder` is no longer in the result. Pay special attention to this behavior when an array represents a list of integrations or providers.

If a higher-precedence file declares:

~~~yaml
deploymentStatus:
  timeoutMs: null
~~~

then `timeoutMs` is treated as having no configuration; Backstage does not fall back to `3000` from the base file. Therefore, `null` is not the same as omitting a key in an override file.

## 4. Environment Variables: Overriding Keys and Substituting Values

Backstage supports two common ways to inject environment variables into configuration. They have different syntaxes and purposes.

### 4.1. Overriding with the `APP_CONFIG_` Prefix

The portion after `APP_CONFIG_` is used as the configuration path; underscores `_` are converted to dots `.`. Example:

~~~bash
APP_CONFIG_app_baseUrl=https://portal.staging.example.com
~~~

represents the key `app.baseUrl`.

The variable's value is parsed as JSON to preserve data types. If it cannot be parsed as JSON, it is treated as a string. Thus `false` can be read as boolean `false`; if the application genuinely needs the string `"false"`, the environment value must contain a double-quoted JSON string. Key names are case-sensitive; they must match the exact casing in the schema and code.

Avoid using hundreds of `APP_CONFIG_` variables as the primary configuration source. Configuration files are easier to review and express structure better; override variables are suited to a small number of environment-dependent values or minor deployment tweaks.

### 4.2. Substituting `${VARIABLE}` Inside YAML

When you want to keep YAML structure yet read a value from the environment, you can write:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST}
~~~

If `PORTAL_HOST` does not exist, the entire value containing the substitution may become `undefined`. You can provide a default value:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST:-localhost:3000}
~~~

If the variable is unset or empty, the example uses `localhost:3000`. The `$${...}` syntax is used when you want to keep the literal string `${...}` without performing substitution.

### 4.3. Loading Data via `$env`, `$file`, and `$include`

A value can be read directly from an environment variable:

~~~yaml
deploymentStatus:
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

Or read from the contents of a file:

~~~yaml
backend:
  signingKey:
    $file: ./secrets/signing-key.pem
~~~

The `$file` path is resolved relative to the source configuration file. This is useful when the deployment environment mounts secrets as files.

`$include` allows loading contents from a JSON, YAML, or YML file:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app.yaml
~~~

You can append a fragment to select a branch inside the included file, such as `$include: ./secrets.json#deployment.key`. These includes and substitutions are processed when loading configuration at startup; modifying environment variables or files afterward does not automatically update the already-loaded configuration object. When configuration sources change, run an appropriate restart/redeploy workflow.

### 4.4. Comparing the Three Syntaxes

| Syntax | Purpose | Example |
| --- | --- | --- |
| `APP_CONFIG_app_baseUrl` | Directly overrides the `app.baseUrl` key | Highest-precedence value from the environment |
| `${PORTAL_HOST}` | Substitutes part of a value inside YAML | Embedding a host into a URL |
| `$env: DEPLOYMENT_API_TOKEN` | Loads an entire value from an environment variable | Passing credentials into backend config |

Choose the syntax based on how the application operates. Never use substitution to accidentally expose credentials into frontend configuration.

## 5. Configuration Schema: Contract Between Plugin and Integrator

Backstage uses schemas based on JSON Schema Draft-07, extended with custom properties such as `visibility` and `deepVisibility`. Each plugin or package can contribute a schema fragment; during validation, fragments are collected and merged into the application's schema.

A schema specifies:

- Which keys are permitted.
- What type a value has: string, number, boolean, array, or object.
- Which keys are required and which are optional.
- Whether a value may be provided to the frontend or must stay on the backend.
- Structural constraints that validation tools can verify.

If a plugin does not publish a schema or the schema is not packaged properly, tooling may not recognize that plugin's configuration keys. With strict mode enabled, intentionally valid keys may still be flagged as undeclared keys. Therefore, plugin authors must ship schemas as part of their packages.

### 5.1. Declaring a Schema for a Plugin

Example of a deployment-status integration plugin with endpoint, timeout, and token configuration:

`config.d.ts`:

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;

    /**
     * Token used by the backend when calling the deployment API.
     * @visibility secret
     */
    token: string;
  };
}
~~~

Schema declaration in `package.json`:

~~~json
{
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
~~~

TypeScript schemas must export a `Config` type. If the schema is in a `.d.ts` file, include that file in the `files` array so it is present in the published package. Backstage also supports JSON schemas; for JSON schemas, declare the meta-schema `https://backstage.io/schema/config-v1`.

### 5.2. Visibility and Protecting Sensitive Configuration

Visibility values:

| Value | Meaning |
| --- | --- |
| `frontend` | May be provided to both frontend and backend |
| `backend` | Visible only to backend; this is the default |
| `secret` | Visible only to backend and handled more cautiously in contexts such as logging |

In a TypeScript schema, you can place the `@visibility` annotation on a property:

~~~ts
export interface Config {
  deploymentStatus: {
    apiBaseUrl: string;

    /**
     * Do not send token to the browser.
     * @visibility secret
     */
    token: string;
  };
}
~~~

`@visibility` applies to the annotated property itself. For a nested object containing multiple sensitive fields, `@deepVisibility secret` applies recursively to child properties, which is safer than placing `@visibility` on the parent object alone.

Example:

~~~ts
export interface Config {
  deploymentStatus: {
    /**
     * Credentials for the deployment service.
     * @deepVisibility secret
     */
    credentials: {
      clientId: string;
      clientSecret: string;
    };
  };
}
~~~

Do not mark an object as frontend-visible and assume child fields are automatically exposed. Follow the schema's exact visibility rules: `visibility` applies only to the annotated property; `deepVisibility` applies recursively.

**Never put Git tokens, client secrets, private keys, or passwords into frontend configuration.** Marking a schema field as `secret` helps Backstage handle it more safely, but does not replace a secret manager, access controls, credential rotation, or environment governance.

## 6. Detecting Invalid Keys and Wrong Data Types

Suppose the plugin schema declares:

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;
    token: string;
  };
}
~~~

Yet the YAML file reads:

~~~yaml
deploymentStatus:
  apiBaseURL: https://ci.example.com
  timeoutMs: "5000"
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

There are two issues:

1. `apiBaseURL` has wrong casing compared to `apiBaseUrl`. This is an undeclared key in the schema.
2. `timeoutMs` is written as the string `"5000"` while the schema requires a number.

Validate the configuration:

~~~bash
yarn backstage-cli config:check --strict
~~~

`config:check` validates the loaded configuration against the schema. The `--strict` option requires a clean structure with no keys outside the schema. Thus, it catches typos in both top-level and nested keys. Schema validation also catches type mismatches and missing required fields.

After fixing:

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com
  timeoutMs: 5000
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

Re-run `config:check` with the exact files the real environment uses. Checking only `app-config.yaml` when production also loads `app-config.production.yaml` does not fully reflect production configuration.

### 6.1. Role of `--lax`

In CI, production secrets might not be supplied to the validation job. `--lax` allows unresolved environment variables to remain during validation:

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

`--lax` handles missing environment variables; `--strict` still requires the structure to match the schema with no unknown keys. These two flags solve different problems. Do not treat `--lax` as a reason to skip key or type validation.

### 6.2. Why Might a Valid Key Still Be Reported as Unknown?

Check in order:

1. Is the plugin package actually installed in the application being checked?
2. Does the package's `package.json` declare `configSchema`?
3. Is the path to `config.d.ts` or JSON schema accurate?
4. If `.d.ts`, does the file export a `Config` type and appear in the `files` field?
5. Do the YAML key names have the exact casing and nesting level?
6. Is the check command running in the right repository/package and loading all configuration files?

A schema packaging mistake can cause a plugin key to be treated as invalid even when the YAML author made no typo. Check the packaged and collected schema before blindly editing configuration.

## 7. CLI Tools for Inspecting Configuration

Backstage CLI provides additional commands for different goals:

| Command | Purpose |
| --- | --- |
| `yarn backstage-cli config:docs` | Opens the application's configuration schema reference docs |
| `yarn backstage-cli config:check --strict` | Validates configuration, including keys absent from schemas |
| `yarn backstage-cli config:print` | Prints the loaded static configuration |
| `yarn backstage-cli config:print --frontend` | Prints only the portion of configuration permitted for the frontend |
| `yarn backstage-cli config:schema --format=json` | Exports the combined schema as JSON |

Example validating production configuration:

~~~bash
yarn backstage-cli config:check --strict --config app-config.yaml --config app-config.production.yaml
~~~

Inspecting frontend configuration:

~~~bash
yarn backstage-cli config:print --frontend --config app-config.yaml --config app-config.production.yaml
~~~

`config:print --frontend` helps confirm which values are actually sent to the browser. Never enable `--with-secrets` in CI logs or shared terminal sessions; printing full configuration can expose sensitive data.

`config:docs` helps look up keys published by currently installed packages. `config:schema` is useful when inspecting the combined schema or integrating with external tools. These provide complementary views: docs help humans look up keys, schemas express machine-validatable contracts, and `config:print` shows the loaded configuration output.

## 8. Reading Configuration in Code and Distinguishing Runtime Errors

Once schemas and configuration files are valid, plugins must still read the right paths and data types. Backstage's Config API provides type-checked getter methods:

~~~ts
const apiBaseUrl = config.getString('deploymentStatus.apiBaseUrl');
const timeoutMs =
  config.getOptionalNumber('deploymentStatus.timeoutMs') ?? 5000;
const token = config.getString('deploymentStatus.token');
~~~

`getString` requires the value to actually be a string; `getNumber` requires a number. The Config API does not coerce the string `"5000"` into the number `5000`. If types mismatch, the API throws an error with the configuration path so developers can locate the cause.

Error groups to distinguish:

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| YAML fails to load | Wrong indentation, quotes, or YAML syntax | Inspect the file and error line |
| Key not found | Wrong name or nesting, source not loaded | Compare path in code with schema and effective configuration |
| New value does not take effect | Higher-precedence file or environment variable overrides it | Check load order and process environment |
| Wrong data type | YAML contains string instead of number/boolean or vice versa | Cross-check schema and getter |
| Missing required value | Undeclared, broken include, or missing environment variable | Check schema required fields, includes, and runtime environment |
| Key flagged as unknown | Typo or plugin schema not collected | Check strict mode and package `configSchema` |
| Frontend cannot see key | Default backend visibility or missing frontend annotation | Run `config:print --frontend`, inspect schema |
| Plugin cannot call external API | URL, credentials, DNS, TLS, or permissions on target system | Check backend config and connection errors, not only schema |

Never print token or private key values into logs to debug errors. Log configuration paths, provisioning sources, and properly redacted information instead.

## 9. Workflow for Verifying Effective Configuration

When a value does not behave as expected, investigate in order:

### Step 1 — Identify the Process Actually Running

Record the startup command, package/working directory, container or deployment, `--config` flags, and `BACKSTAGE_ENV` value. Do not infer runtime configuration solely from a developer's local terminal.

### Step 2 — List All Configuration Sources

Identify `app-config.yaml`, environment files, `.local.yaml` files, `--config` flags, `APP_CONFIG_` variables, and referenced includes. Relative paths must be evaluated from the exact working directory.

### Step 3 — Compute Precedence Order

Apply the rules: environment overrides have highest precedence; among files, load order determines precedence; objects deep-merge, arrays replace completely, and `null` denotes no value at that path.

### Step 4 — Check Schema and Keys

Run `config:docs` for reference, then `config:check --strict` with all files. If CI lacks secrets, consider `--lax` to allow unresolved variables while retaining strict validation.

### Step 5 — Check Frontend-Visible Output

Run `config:print --frontend` with the same file list. If a value needed on the frontend is missing, inspect property visibility and schema packaging. Never change visibility to frontend for credentials.

### Step 6 — Cross-Check Getters in the Plugin

Locate the exact path the plugin reads, which getter type is called, and behavior when an optional value is absent. Check whether the plugin reads `deploymentStatus.apiBaseUrl` or mistakenly reads `deploymentStatus.baseUrl`.

### Step 7 — Verify in the Runtime Environment

Compare local, CI, and production environments; verify whether variables exist inside the process/container or only on the deployer's machine. Changes to startup-loaded configuration must be applied via an appropriate restart or deployment.

## 10. Applying This to Developer Portal Components

In `DEVOPS_BACKSTAGE`, configuration bridges plugins and the systems integrated into the portal. However, distinguish **plugin configuration** from **business data or software metadata**.

| Component | Example Configuration Content | Data Not to Confuse with Config |
| --- | --- | --- |
| Software Catalog | Sources/providers, ingestion rules, and catalog processing options per plugin schema | `spec.owner`, Component names, System relationships in entity metadata |
| Software Templates / Scaffolder | Backend settings, actions, and SCM integrations supported by the plugin | Template contents, user-submitted parameters, and repository creation results |
| TechDocs | Generator, publisher, storage, or integration settings per installed package | Markdown/TechDocs content and documentation metadata |
| CI/CD or deployment plugins | API base URL, timeout, credential references, connection options | Build/deployment statuses queried from the CI/CD system |
| Sign-in and identity | Provider config, callback URLs, client IDs, and backend secrets | User/group lists and actual business permissions |

For example, `spec.owner` of a Catalog entity typically comes from metadata in a repository or provider source. Do not try to use a global config variable to replace ownership across all services. Likewise, template YAML defines software creation workflows, whereas Scaffolder configuration governs how the backend plugin integrates and operates.

## 11. End-to-End Example: Deployment Status Plugin

Suppose the platform team develops a `deploymentStatus` plugin to read pipeline statuses. The backend needs a URL and token; the frontend only needs to know which page can be displayed or which public URL to link to.

### 11.1. Configuration File

~~~yaml
deploymentStatus:
  apiBaseUrl: https://ci.example.com/api
  timeoutMs: 5000
  token:
    $env: DEPLOYMENT_API_TOKEN
~~~

### 11.2. Schema Contract

~~~ts
export interface Config {
  deploymentStatus?: {
    apiBaseUrl: string;
    timeoutMs?: number;
    /**
     * Backend credential.
     * @visibility secret
     */
    token: string;
  };
}
~~~

### 11.3. Validation in CI

~~~bash
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

### 11.4. Verifying Frontend Configuration

~~~bash
yarn backstage-cli config:print --frontend --config app-config.yaml --config app-config.production.yaml
~~~

The expected result is that `apiBaseUrl` and `timeoutMs` stay in backend configuration if the schema does not mark them frontend-visible; `token` is marked secret and is never sent to the browser. If the frontend needs a public value, declare a separate field with a clear purpose and `@visibility frontend` rather than changing visibility on the entire object containing credentials.

This example also shows three independent control layers:

1. YAML supplies values.
2. Schemas define keys, types, and visibility.
3. Backend code reads configuration and uses credentials to call target systems.

If any layer is inconsistent, the plugin may fail to start, read wrong values, or inadvertently expose data.

## 12. Common Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Reading only `app-config.yaml` to infer runtime values | Overlooks local, environment, or env overrides | Check all sources and load order |
| Assuming arrays across files are concatenated | Loses providers or projects from base configuration | Remember arrays are replaced in full |
| Passing `--config` yet forgetting the base file | Loses keys previously provided by defaults | Explicitly pass every file to load |
| Omitting `--strict` | Some misspelled keys may go unreported as unknown | Use strict mode in CI checks |
| Editing YAML when plugin schema is not packaged | Valid keys still flagged as unknown | Declare `configSchema`, package schema, and re-check |
| Using strings for number/boolean fields | Runtime getters fail due to type mismatch | Cross-check schema and YAML/JSON values |
| Putting tokens into frontend configuration | Credentials may be sent to browsers | Keep secrets on backend, set visibility, and use a secret manager |
| Printing full configuration in CI logs | Potential credential exposure | Print only necessary sections; never enable `--with-secrets` |
| Expecting modified env vars to take effect immediately | Process keeps config loaded at startup | Restart/redeploy per procedure |
| Using config to store owner metadata or dynamic state | Poor data model and hard per-entity governance | Store in catalog metadata or appropriate business sources |

## 13. Hands-On Exercises

### Exercise A — Computing Effective Values

Given these sources:

`app-config.yaml`

~~~yaml
portal:
  title: Developer Portal
  baseUrl: http://localhost:3000
  features:
    - catalog
    - techdocs
  integration:
    timeoutMs: 3000
    region: dev
~~~

`app-config.production.yaml`

~~~yaml
portal:
  baseUrl: https://portal.example.com
  features:
    - catalog
  integration:
    region: production
~~~

`app-config.production.local.yaml`

~~~yaml
portal:
  integration:
    timeoutMs: 8000
~~~

And environment variable:

~~~bash
APP_CONFIG_portal_title="Production Portal"
~~~

Tasks:

1. Compute the final values of `portal.title`, `portal.baseUrl`, `portal.features`, `portal.integration.timeoutMs`, and `portal.integration.region`.
2. Explain why `techdocs` is no longer in the `features` array.
3. If the local file sets `portal.integration.region: null`, what value is read?

**Self-check hints:** `title` comes from the environment variable; `baseUrl` and `features` come from the production file; `timeoutMs` comes from the production local file; `region` remains `production`. Arrays are replaced, objects deep-merge. If region is `null`, it does not fall back to `dev` or `production`.

### Exercise B — Finding and Fixing Invalid Keys

Plugin schema:

~~~ts
export interface Config {
  buildMonitor?: {
    apiBaseUrl: string;
    requestTimeoutMs?: number;
    /**
     * @visibility secret
     */
    accessToken: string;
  };
}
~~~

YAML file:

~~~yaml
buildMonitor:
  apiBaseURL: https://ci.example.com
  requestTimeoutMs: "10000"
  accessToken:
    $env: BUILD_MONITOR_TOKEN
~~~

Tasks:

1. Identify each error in the configuration.
2. Rewrite the valid YAML.
3. Choose the CLI command to check the schema and unknown keys.
4. Explain why `accessToken` must not appear in frontend configuration.
5. State what to check if strict mode reports `buildMonitor` as unknown even after fixing the YAML.

**Self-check hints:** Change `apiBaseURL` to `apiBaseUrl`, remove quotes around `10000` so it becomes a number. Use `config:check --strict`; if the section is unrecognized, inspect `configSchema` and packaging of `config.d.ts`.

### Exercise C — Designing Portal Validation

Choose an integration currently used or planned for the developer portal, such as a Git provider, CI/CD, Catalog provider, or TechDocs publisher. Identify:

- Names and paths of configuration keys.
- Data types and required fields.
- Which keys only the backend reads and which keys the frontend genuinely needs.
- Provisioning source for each value in local, CI, and production.
- How to check using `config:docs`, `config:check --strict`, and `config:print --frontend`.
- How to prevent tokens or private keys from appearing in logs and browser bundles.

A strong design lets operators trace the source of every value, catch typos before deploy, and keep secrets inside the right boundary.

## 14. Key Takeaways

To know which value Backstage is using, identify **the exact running process, all configuration sources, and precedence order**. To know whether configuration is valid, inspect **schemas, data types, unknown keys, and visibility**. `config:check --strict` is an essential step to catch invalid keys; `config:docs`, `config:schema`, and `config:print --frontend` clarify the contract and resulting configuration.

In a developer portal with Catalog, Templates, TechDocs, and DevOps plugins, configuration must be managed as a contract between the application, plugins, and deployment environments. Keep software metadata in the Catalog, template/documentation content in their proper sources, and credentials on the backend and secret management systems. This makes the portal easier to operate, easier to upgrade, and more secure.

## Official References

- [Static Configuration in Backstage](https://backstage.io/docs/conf/)
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/)
- [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Reading Backstage Configuration](https://backstage.io/docs/conf/reading/)
- [Backstage CLI Config Module](https://backstage.io/docs/tooling/cli/module-config/)
- [Setting up CI](https://backstage.io/docs/getting-started/ci/)
