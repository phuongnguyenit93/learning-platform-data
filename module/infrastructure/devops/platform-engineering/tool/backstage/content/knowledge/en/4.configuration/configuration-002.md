# Understanding Load Order, Merging, and Overrides of Configuration Sources

## 1. Why Does Configuration Order Matter?

In the **DEVOPS_BACKSTAGE** module, Backstage connects the Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service portal. The same portal may run on developer machines, testing environments, and production; each environment may use different URLs, different CI/CD endpoints, different lists of Catalog sources, and separate credentials.

If all values are hardcoded into a single YAML file, the operations team cannot easily reuse the same build across multiple environments and risks committing secrets into Git. If multiple configuration files exist without understanding precedence rules, an old value may silently override a new value, or a configuration list may be unexpectedly replaced in full.

Backstage provides a *static configuration* system to:

- Centralize application and plugin configuration in YAML files.
- Layer multiple configuration sources in precedence order.
- Override configuration per environment without editing the base file.
- Inject dynamic data and secrets into configuration from environment variables or mounted files.
- Validate configuration against schemas provided by packages/plugins.
- Control which values are permitted to appear in the frontend.

**Lesson objective:** understand which sources are loaded, which sources take higher precedence, how objects and arrays are merged, and how to verify the final values actually read by Backstage plugins.

## 2. Backstage Configuration Structure

Backstage stores configuration in YAML. The base file is usually `app-config.yaml`; `app-config.local.yaml` is used for local overrides and is typically already added to `.gitignore` in the project scaffold.

Basic configuration example:

~~~yaml
app:
  title: Internal Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    credentials: true

organization:
  name: Example Engineering

catalog:
  rules:
    - allow: [Component, API, System, Domain]
~~~

Common configuration groups:

| Group | Example Content | Purpose |
| --- | --- | --- |
| `app` | Portal title, base URL, frontend settings | Defines the application users access |
| `backend` | URL, CORS, HTTP and backend service settings | Defines how the backend is accessed and operated |
| `organization` | Organization name | Displays organizational context |
| `auth` | Sign-in providers, auth environments | Connects identity and sign-in |
| `integrations` | GitHub/GitLab and external integrations | Configures connections to external systems |
| `catalog` | Catalog rules, sources, and processing | Loads the Software Catalog |
| `techdocs` | Builder, publisher, and documentation storage | Generates and distributes TechDocs |
| `scaffolder` | Workflow/action configuration | Supports Software Templates |

Not every Backstage app has the same keys. Available configuration depends on the plugins and packages installed in the application. You can generate reference documentation matching your exact project with:

~~~bash
yarn backstage-cli config:docs
~~~

This command helps identify which keys exist, expected data types, and which configurations can be exposed to the frontend. Do not guess keys solely from a plugin name or copy configuration verbatim from another version.

## 3. Configuration Sources and File Selection

### 3.1. Default Loading

When the `--config` flag is not passed, Backstage loads by default:

1. `app-config.yaml`
2. `app-config.local.yaml`, if the file exists

`app-config.local.yaml` is suitable for values specific to a developer's machine, such as local service URLs or test credentials. This file is usually ignored by Git in projects created with `create-app`, though teams should still verify the `.gitignore` in their actual repository.

### 3.2. Separating Configuration by Environment with `BACKSTAGE_ENV`

The `BACKSTAGE_ENV` variable allows selecting files by environment name. For example:

~~~bash
BACKSTAGE_ENV=staging
~~~

Backstage layers the base configuration and staging configuration before the corresponding local files. Versions that support multi-environment configuration allow passing a comma-separated list. For example:

~~~bash
BACKSTAGE_ENV=e2e-test,production
~~~

Loading order according to current documentation:

| Order | File | Meaning |
| ---: | --- | --- |
| 1 | `app-config.yaml` | Default required base configuration |
| 2 | `app-config.e2e-test.yaml` | e2e-test environment layer |
| 3 | `app-config.production.yaml` | Production layer; higher precedence than e2e-test |
| 4 | `app-config.local.yaml` | Local override on top of non-local layers |
| 5 | `app-config.e2e-test.local.yaml` | Local override specific to e2e-test |
| 6 | `app-config.production.local.yaml` | Local override specific to production |

Environment files without the `.local` suffix are loaded before local files. Within each group, environments are ordered left to right; an environment appearing later has higher precedence than an earlier one. Environment files other than `app-config.yaml` are optional and only loaded if they exist.

Support for stacking multiple `BACKSTAGE_ENV` values was added in `@backstage/config-loader` 1.11.0, released alongside Backstage 1.53.0. If your application uses an older version, check the actual documentation and packages before relying on comma-separated list syntax.

### 3.3. Specifying Files with `--config`

You can specify one or more configuration files when running the application:

~~~bash
yarn start --config app-config.yaml --config app-config.staging.yaml
~~~

Files are loaded in the order the flags appear; **the last flag has the highest precedence**. Relative paths are resolved from the working directory of the running process. If the backend runs from `packages/backend`, the path to a file at the repository root may need to look like `../../app-config.yaml`.

An easily overlooked detail: once any `--config` flag is passed, Backstage **does not automatically load the default file set** (`app-config.yaml` and `app-config.local.yaml`). Therefore, if you want to use both the base configuration and the staging configuration, you must list both as shown in the example above.

You can pass a URL instead of a local path, but when using URLs, the call configuring `loadBackendConfig` must also enable the corresponding `remote` option. Do not assume a URL in `--config` will automatically be fetched remotely if the loader is not configured to allow it.

## 4. Overall Precedence Order

After files are selected, Backstage merges them in precedence order. With default loading, keep this flow in mind:

~~~text
app-config.yaml
    ↓
app-config.<environment>.yaml
    ↓
app-config.local.yaml
    ↓
app-config.<environment>.local.yaml
    ↓
APP_CONFIG_* environment overrides
~~~

With multiple environments, each environment group is ordered left to right as shown in the previous section. Environment variables starting with `APP_CONFIG_` have the highest precedence among the configuration sources described here.

| Source | Precedence Order | Role |
| --- | --- | --- |
| `app-config.yaml` | Lowest in the default set | Shared base values |
| `app-config.<env>.yaml` | Higher than base file; by environment order | Per-environment overrides |
| `app-config.local.yaml` | Higher than all non-local files | Local customization |
| `app-config.<env>.local.yaml` | By environment order, after base local file | Per-environment local overrides |
| Files from `--config` | By flag order; last flag is highest | Explicit selection of configuration chain |
| `APP_CONFIG_*` | Highest | Overrides a specific configuration path |

The `--config` row is an alternative way to select the file chain instead of the default set; it should not be understood as a layer automatically appended on top of all default files. When using `--config`, the order in the flag sequence determines precedence among the selected files.

## 5. Merge Rules: Objects, Arrays, Primitives, and Null

Backstage does not merge every data type in the same way:

- **Objects are deep-merged:** child keys from lower-precedence sources are preserved if higher-precedence sources do not provide corresponding values.
- **Primitives are completely replaced:** strings, numbers, and booleans in a higher-precedence source replace previous values.
- **Arrays are completely replaced:** the new array replaces the entire old array; elements are not appended or merged by index.
- **`null` represents an explicit absence of configuration:** it prevents reads from falling back to a lower-precedence source's value; when queried, the path is treated as having no configured value.

### 5.1. Object Deep Merge Example

`app-config.yaml`:

~~~yaml
backend:
  baseUrl: http://localhost:7007
  cors:
    origin: http://localhost:3000
    credentials: true
    methods: [GET, POST]
~~~

`app-config.production.yaml`:

~~~yaml
backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
~~~

After merging, the `backend` and `backend.cors` objects preserve non-overridden keys:

~~~yaml
backend:
  baseUrl: https://backstage.example.com
  cors:
    origin: https://backstage.example.com
    credentials: true
    methods: [GET, POST]
~~~

`backend.baseUrl` and `backend.cors.origin` receive the production values. `credentials` and `methods` still come from the base file because the production file does not define those two keys.

### 5.2. Arrays Are Replaced, Not Appended

`app-config.yaml`:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/payment-api/blob/main/catalog-info.yaml
    - type: url
      target: https://github.com/acme/order-api/blob/main/catalog-info.yaml
~~~

`app-config.production.yaml`:

~~~yaml
catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/entities.yaml
~~~

As a result, `catalog.locations` has only **one element** from the production file. The two locations from the base file are not automatically appended. If production needs all three sources, all three must be declared completely in the production array.

This also applies to arrays for `rules`, `providers`, `integrations`, or connection lists if they are defined as arrays. For configurations that often need independent per-item overrides, Backstage documentation recommends considering objects keyed by name instead of arrays when schemas and plugins allow it.

### 5.3. Null Values and Non-Fallback Behavior

Suppose the base file defines:

~~~yaml
myPlugin:
  endpoint: https://api.example.com
~~~

A higher-precedence file sets:

~~~yaml
myPlugin:
  endpoint: null
~~~

In that case, reading `myPlugin.endpoint` does not fall back to the URL from the base file. If the plugin uses `getOptionalString('myPlugin.endpoint')`, it receives `undefined` and can use a code-defined fallback; if it uses `getString(...)`, the required configuration is missing and throws an error. This is a way to deliberately make a value unavailable in a higher-precedence layer, not syntax for deleting an array item.

## 6. Overriding Individual Keys with `APP_CONFIG_` Environment Variables

To override a specific configuration path without creating an extra YAML file, you can use environment variables prefixed with `APP_CONFIG_`.

Rules:

1. Strip the `APP_CONFIG_` prefix.
2. The remaining name is mapped to a configuration path; underscores `_` are replaced with dots `.`.
3. Variable names are case-sensitive.
4. Values are parsed as JSON; if not valid JSON, they are treated as strings.

Example overriding `app.baseUrl`:

~~~bash
export APP_CONFIG_app_baseUrl='"https://backstage.example.com"'
~~~

Example overriding a boolean value:

~~~bash
export APP_CONFIG_backend_cors_credentials='false'
~~~

The value `false` is parsed as a boolean. If you want the string value `"false"`, you must pass a JSON string with inner double quotes:

~~~bash
export APP_CONFIG_example='"false"'
~~~

If you pass `false` without double quotes, it is interpreted as boolean `false`, not a string. Data types matter because the Config API validates types on read; Backstage does not automatically coerce a string into a number or boolean as desired by the caller.

Use `APP_CONFIG_` for a few minor differences between environments or when deployments need to reuse the same artifact. Avoid turning dozens of environment variables into a hard-to-maintain second YAML configuration. For large configurations, keep the structure in files and use environment variables to inject only values that actually change.

## 7. Distinguishing Three Mechanisms for Injecting Environment Data into YAML

Backstage supports three common syntaxes: **environment variable substitution**, **includes**, and **APP_CONFIG overrides**. They serve different purposes.

### 7.1. In-String Variable Substitution: `${VAR}`

Inside a YAML file:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST}
~~~

Backstage replaces `${PORTAL_HOST}` with the environment value when loading configuration. If the variable does not exist, that entire configuration value becomes `undefined`. You can provide a default value:

~~~yaml
app:
  baseUrl: https://${PORTAL_HOST:-localhost:3000}
~~~

If the variable is unset or empty, the part after `:-` is used. When you need to preserve a literal `${...}` string without substitution, use escape syntax:

~~~yaml
somePlugin:
  template: '$${NOT_A_BACKSTAGE_VARIABLE}'
~~~

### 7.2. Reading Values from Variables or Files: `$env` and `$file`

`$env` reads a string from an environment variable:

~~~yaml
integrations:
  internalApi:
    token:
      $env: INTERNAL_API_TOKEN
~~~

`$file` reads the entire contents of a text file; relative paths are resolved from the **configuration file containing the include**:

~~~yaml
integrations:
  github:
    privateKey:
      $file: ./secrets/github-app.pem
~~~

This approach fits when a secret manager or deployment system mounts a private key as a file readable by the backend process.

### 7.3. Loading Another Configuration File: `$include`

`$include` can load and parse JSON, YAML, or YML files. You can select part of a file using a `#` fragment with a dot-separated key path:

~~~yaml
auth:
  providers:
    github:
      development:
        $include: ./secrets/auth-providers.yaml#github.development
~~~

Included file:

~~~yaml
github:
  development:
    clientId: example-client-id
    clientSecret:
      $env: GITHUB_CLIENT_SECRET
~~~

Includes are useful when separating sensitive or lengthy configuration sections from the base file. However, splitting files does not automatically make data secret: included files must still be stored, permissioned, and mounted properly.

### 7.4. Comparing the Mechanisms

| Mechanism | When to Use | Unit Injected |
| --- | --- | --- |
| `${VAR}` | Replacing part of a string, e.g., host in a URL | String content |
| `$env: VAR` | Reading an entire value from an environment variable | String from variable |
| `$file: path` | Reading secrets or text content mounted as a file | Entire file contents |
| `$include: path` | Separating an object or configuration section into its own file | Parsed JSON/YAML configuration |
| `APP_CONFIG_key_path` | Directly overriding a key after files are loaded | A configuration value by path |

Includes are loaded at startup. Modifying files or environment variables after the process is running does not automatically update values used by plugins.

## 8. Secrets and Frontend Visibility Scope

### 8.1. Do Not Commit Secrets into Configuration

Never write client secrets, private keys, CI/CD tokens, database passwords, or Kubernetes credentials directly into a committed `app-config.yaml`. Instead, use:

- A secret manager such as Vault or your deployment platform's secrets service.
- Environment variables injected when running the backend.
- Secret files mounted with least-privilege permissions and referenced via `$file`.
- Local-only files for development, Git-ignored and excluded from images/artifacts.

Do not log the full configuration object for debugging, as configuration may contain tokens or private keys. When investigating, log only path names and loaded status, never secret values.

### 8.2. Frontend and Backend Configuration

Backstage configuration can be shared between frontend and backend, but **this does not mean every value is sent down to the browser**. By default, configuration has `backend` visibility only. Schemas can mark:

- `frontend`: values that may be provided to both frontend and backend.
- `backend`: readable only by the backend; this is the default.
- `secret`: backend-only and handled more cautiously in certain contexts, such as exclusion from logs.

Example TypeScript schema for an internal plugin:

~~~ts
export interface Config {
  integrations: {
    internalApi: {
      baseUrl: string;
      /**
       * Credential used only on the backend.
       * @visibility secret
       */
      token: string;
    };
  };
}
~~~

Only mark `frontend` for values the browser genuinely needs, such as the application base URL or public display settings. Never send integration tokens, private keys, or DevOps system credentials down to the frontend.

For apps with a public entry point, `app.publicConfig` can restrict which frontend-visible keys are injected for users without a logged-in session. This allowlist mechanism has conditional applicability depending on how the app is built/served (current documentation notes support for the default Rspack build); it does not replace schema visibility, authentication, or backend authorization.

## 9. Defining Schemas and Reading Configuration in Plugins

### 9.1. Schemas Come from Packages

Each plugin/package can contribute a JSON Schema fragment to the application's combined schema. The schema defines types, required keys, valid structures, and visibility. A package can declare its schema in the `configSchema` field of `package.json`, pointing to a JSON file or a TypeScript `config.d.ts` file.

Example:

~~~json
{
  "configSchema": "config.d.ts",
  "files": [
    "dist",
    "config.d.ts"
  ]
}
~~~

A good schema helps plugin adopters know what to configure, prevents misspelled keys, and protects credentials from the frontend. Use `camelCase` conventions for keys, keep nesting clear, and prefer objects over arrays when operators need per-item overrides.

### 9.2. Reading Configuration in a Backend Plugin

In the new backend system, plugins receive config via the `coreServices.rootConfig` service:

~~~ts
import {
  createBackendPlugin,
  coreServices,
} from '@backstage/backend-plugin-api';

export const internalApiPlugin = createBackendPlugin({
  pluginId: 'internal-api',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const baseUrl = config.getString(
          'integrations.internalApi.baseUrl',
        );
        const timeoutMs =
          config.getOptionalNumber(
            'integrations.internalApi.timeoutMs',
          ) ?? 5000;

        logger.info('Internal API configuration loaded');
        // Initialize client using baseUrl and timeoutMs.
        // Do not log tokens or the entire config.
      },
    });
  },
});
~~~

The Config API uses dot-separated paths. `getString`, `getNumber`, and `getBoolean` are required getters: if the key does not exist or the data type is wrong, the call throws an error. `getOptionalString`, `getOptionalNumber`, and similar getters return `undefined` when the key is missing, while still validating the type if a value is present. Use `??` to apply defaults for optional configuration.

Example:

~~~ts
const timeoutMs =
  config.getOptionalNumber('integrations.internalApi.timeoutMs') ?? 5000;
~~~

Avoid using optional getters for a value without which the plugin cannot operate, such as a required endpoint URL. For required configuration, failing fast at startup catches discrepancies early rather than waiting for the first request to fail.

## 10. Validating Configuration Before Running and Deploying

### 10.1. Generating Configuration Documentation

~~~bash
yarn backstage-cli config:docs
~~~

Use the output to verify whether keys exist, their data types, required status, and visibility of each configuration section.

### 10.2. Validating Schema and Structure

~~~bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

`config:check` validates configuration against the application's combined schema. `--strict` requires the structure to conform to the schema. In CI without production secrets, you can combine `--lax` to allow unresolved environment variables:

~~~bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

Once `--config` is passed, list all files to check, including the base file and environment files. Checking a single file in isolation does not prove the actual deployment configuration chain is valid.

### 10.3. Checking Frontend Configuration

~~~bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
~~~

This command lets you inspect the portion of configuration permitted to appear in the frontend. Verify that tokens, private keys, passwords, or internal connection details are not marked `frontend`. Do not output data that could contain sensitive information into public CI logs.

### 10.4. Validation Workflow in CI/CD

A pipeline can execute in the following order:

1. Install dependencies using the lockfile.
2. Validate configuration schema with `config:check`.
3. Run TypeScript type-checking and linting for plugins/modules.
4. Run tests.
5. Build the backend and image.
6. Deploy with the exact configuration file set and secrets for the target environment.
7. Check health/readiness and confirm essential integrations work.

Schema validation catches malformed configuration before deployment, but does not replace connectivity testing against Git providers, databases, identity providers, or CI/CD. A schema-valid configuration can still point to an unreachable host or an expired credential.

## 11. Real-World Scenario: DEVOPS_BACKSTAGE on Local, Staging, and Production

Suppose the portal needs:

- Different frontend URLs across local, staging, and production.
- Backend URLs matching each environment's domain.
- Catalog using different lists of entity sources.
- GitHub and CI/CD connections using separate credentials.
- TechDocs published to storage appropriate for each environment.

One way to organize the repository:

~~~text
backstage/
├── app-config.yaml
├── app-config.staging.yaml
├── app-config.production.yaml
├── app-config.local.yaml
├── app-config.staging.local.yaml
├── app-config.production.local.yaml
├── packages/
│   └── backend/
└── plugins/
~~~

The base file holds shared values:

~~~yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007

catalog:
  rules:
    - allow: [Component, API, System, Domain]
~~~

The production file declares only the differences:

~~~yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com

catalog:
  locations:
    - type: url
      target: https://github.com/acme/platform-catalog/blob/main/entities.yaml
~~~

Credentials are injected from a secret manager as environment variables or mounted files, never committed into the two files above. During deployment, the pipeline sets `BACKSTAGE_ENV=production` and provides secrets under the exact variable names declared in config. If using `--config` flags, the pipeline must explicitly specify both the base file and the production file.

Before releasing, check:

- `app.baseUrl` and `backend.baseUrl` match the production domain.
- The `catalog.locations` list is complete because the production array replaces the entire base array.
- `integrations` has valid credentials fetched from the secret manager.
- TechDocs configuration points to the prepared publisher/storage.
- Sensitive values maintain backend/secret visibility.
- `config:check` is run with the full set of environment files.

## 12. Common Errors and How to Investigate

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Local configuration is not loaded | Running with `--config` so default set is skipped | List required base and local files in the flags |
| Production values are still local | Local files are loaded after environment files | Inspect `app-config.local.yaml` and `app-config.production.local.yaml` |
| Some Catalog locations disappear | Array in a higher-precedence layer replaced the entire base array | Declare the full list in the override layer |
| Key does not receive environment value | Wrong variable name, wrong casing, or wrong key mapping | Check `APP_CONFIG_` prefix, underscores, and JSON typing |
| String `false` is read as boolean | Environment value is a JSON boolean instead of a JSON string | Wrap the value in JSON double quotes |
| Config API reports missing key | Key is absent in final merge or set to `null` by a higher layer | Check all config layers and required/optional getters |
| Config API reports wrong type | YAML or environment variable supplies a type not matching schema | Fix data type; do not rely on automatic coercion |
| Secret change has no effect | Process started before the secret was updated | Update secret source and restart backend per deploy procedure |
| Config check reports unrecognized key | Plugin schema not installed, wrong key name, or different schema version | Run `config:docs`, verify package and `configSchema` |
| Secret appears in frontend | Schema misdeclared visibility or config printed to logs/bundle | Set backend/secret, inspect `config:print --frontend` and logs |

When investigating, inspect the **entire loaded source chain**, not just a single file before jumping to conclusions. Specifically verify whether the process uses `--config`, what value `BACKSTAGE_ENV` holds, and whether any `APP_CONFIG_*` variables are overriding keys.

## 13. Principles for Maintainable Configuration Design

1. **Keep the base configuration small and stable:** only put values into static config that genuinely need to vary across deployments.
2. **Use environment files for structured differences:** avoid creating a long list of environment variables that is hard to inspect.
3. **Understand array replacement:** if old items must be kept, redeclare the complete list or design the schema as an object where appropriate.
4. **Do not overuse top-level keys:** place plugin configuration inside a meaningful namespace following existing conventions.
5. **Define schemas:** describe types, required/optional status, and visibility so plugin users can configure correctly.
6. **Keep secrets out of Git:** inject via secret manager, environment variables, or controlled mounted files.
7. **Fail fast for required configuration:** use required getters and validate schemas in CI.
8. **Document the load chain on deploy:** pipelines should clearly show which files are used and in what order.
9. **Restart when changing static config:** values and includes are loaded at startup; do not assume the process reloads automatically.
10. **Keep configuration aligned with versions:** check Backstage and plugin changes during upgrades, especially regarding schemas and the config loader.

## 14. Guided Lab Exercise

Configure a DEVOPS_BACKSTAGE portal with two environments, `staging` and `production`:

1. Create `app-config.yaml` containing local URLs, CORS configuration, a set of Catalog rules, and two Catalog locations.
2. Create `app-config.staging.yaml` changing the frontend/backend URLs while adding a staging location.
3. Create `app-config.production.yaml` changing the production URLs and defining a complete list of Catalog locations.
4. Set `BACKSTAGE_ENV=staging,production` on a config loader version that supports multi-environment stacking; predict which file has the highest precedence.
5. Add an `APP_CONFIG_app_baseUrl` variable and explain why it overrides values in the files.
6. Experiment with changing a child property of an object and an array to observe the two different merge rules.
7. Try setting a key in a higher-precedence file to `null`, then read it with a required getter and an optional getter to analyze the results.
8. Store a Git integration token in a secret manager, inject it into the runtime environment, and ensure the schema prevents frontend visibility.
9. Run `config:docs`, `config:check --strict`, and `config:print --frontend`; record findings without exposing secret values.

**Expected outcome:** learners can predict the final value of a key across multiple sources, explain why objects are deep-merged while arrays are replaced, choose the appropriate mechanism for injecting variables/secrets into configuration, and verify Backstage configuration before deployment.

## References

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/)
- [Backstage – Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/)
- [Backstage – Setting up CI and configuration validation](https://backstage.io/docs/getting-started/ci/)
- [Backstage v1.53.0 – comma-separated BACKSTAGE_ENV support](https://backstage.io/docs/releases/v1.53.0-changelog/)
