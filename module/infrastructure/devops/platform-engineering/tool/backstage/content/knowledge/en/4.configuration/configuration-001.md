# Organizing app-config.yaml and Environment-Specific Configuration in Backstage

## 1. Objectives and Context

A Backstage portal typically runs across multiple environments: developer machines, testing environments, staging, and production. Each environment may use different URLs, databases, identities, Git integration credentials, and service endpoints. Putting everything into a single file or hardcoding credentials directly into source code makes deploying and securing the portal difficult to control.

Backstage provides a YAML-based static configuration system. This lesson belongs to the **Configuration** chapter of the `DEVOPS_BACKSTAGE` module, guiding you on how to organize `app-config.yaml`, layer environment-specific configurations, load environment variables and secrets, and validate configuration before running the portal.

After this lesson, you will be able to:

1. Separate shared configuration, local configuration, and environment-specific configuration.
2. Explain the loading order and override rules between files and environment variables.
3. Use `BACKSTAGE_ENV`, `APP_CONFIG_`, `${VAR}`, `$env`, `$file`, and `$include` for their intended purposes.
4. Manage Git provider, database, and auth provider credentials without putting secrets into Git or the frontend.
5. Generate the app's configuration documentation, validate the schema, and verify which values are visible to the frontend.

**Design principle:** configuration files describe the desired structure; the deployment environment supplies values that vary by runtime location along with secrets. Configuration must be validated against the versions of plugins/packages installed in the application.

## 2. Configuration Layers in a Backstage App

### 2.1. Role of Each File

By default, Backstage looks for configuration files in the application root directory:

| File | Purpose | Should it be committed? |
| --- | --- | --- |
| `app-config.yaml` | Shared base configuration that can be shared across environments | Yes, if it contains no secrets |
| `app-config.local.yaml` | Overrides specific to a developer's machine | No; project scaffolds typically include this file in `.gitignore` |
| `app-config.<environment>.yaml` | Values that vary by environment, e.g., `app-config.production.yaml` | Usually committable if it contains no secrets |
| `app-config.<environment>.local.yaml` | Local overrides for a specific environment | Do not commit |
| Externally loaded secret files | Credentials, private keys, or sensitive configuration provided via a secret manager | Do not commit secret contents |

Example directory layout:

```text
backstage-portal/
├── app-config.yaml
├── app-config.development.yaml
├── app-config.staging.yaml
├── app-config.production.yaml
├── app-config.local.yaml                 # local-only, ignored
├── app-config.production.local.yaml      # local-only; add to .gitignore
├── .gitignore
├── package.json
├── packages/
│   ├── app/
│   └── backend/
└── yarn.lock
```

`app-config.yaml` should contain stable values, integration structures, and shareable URLs. Environment files only specify what differs. For example, both staging and production can share the same GitHub App configuration structure, while the client ID, secret, or endpoint can be supplied differently.

### 2.2. A Minimal Base Configuration

The abbreviated example below illustrates common sections of a portal:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen: 0.0.0.0:7007

organization:
  name: Example Engineering
```

Meaning:

- `app.title` is the display name of the portal.
- `app.baseUrl` is the URL browsers use to access the frontend.
- `backend.baseUrl` is the public URL that the frontend and integrations use to call the backend.
- `backend.listen` controls the address/port the backend process binds to for listening. In deployments with a reverse proxy or container, the internal bind address may differ from the public URL.
- `organization.name` is the organization name used in the UI and portal context.

`app.baseUrl` and `backend.baseUrl` must reflect the addresses that users or services can actually reach. If public URLs are misconfigured, login callbacks, links, proxies, or frontend requests may fail even though the backend process is running.

This is a structural example, not a complete file for every version. Valid keys also depend on installed packages and plugins. Use your application's schema to verify before deploying configuration.

## 3. Loading Environment-Specific Configuration with BACKSTAGE_ENV

### 3.1. Naming Environments

Backstage supports the `BACKSTAGE_ENV` variable to select one or more environment-specific configuration files. For example:

```bash
BACKSTAGE_ENV=staging yarn start
```

With a single value `staging`, the system looks for `app-config.yaml`, `app-config.staging.yaml`, and the corresponding local files if they exist.

Multiple environments can be stacked in order, separated by commas:

```bash
BACKSTAGE_ENV=e2e-test,production yarn start
```

When `BACKSTAGE_ENV=e2e-test,production`, the default order is:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

The group of files without the `.local` suffix is loaded before the local group. Within each group, environments are processed from left to right. Therefore, `production` overrides overlapping parts with `e2e-test`; local files take higher precedence than their non-local counterparts.

### 3.2. Setting per Shell

Linux or macOS:

```bash
export BACKSTAGE_ENV=staging
yarn start
```

PowerShell:

```powershell
$env:BACKSTAGE_ENV = "staging"
yarn start
```

Windows via WSL: set the variable inside the distro's Linux shell, just like the Bash example. An environment variable set in Windows PowerShell does not automatically become available in a separately opened WSL terminal.

After changing the environment, restart the Backstage process so the system reloads the configuration. Values loaded from files, environment variables, and includes are read at startup; modifying them while the process is running does not automatically update the loaded config.

### 3.3. BACKSTAGE_ENV Is Not NODE_ENV

`BACKSTAGE_ENV` selects the Backstage configuration file names. `NODE_ENV` is a Node.js ecosystem environment variable with its own meaning to libraries and tools. Setting `NODE_ENV=production` does not automatically mean Backstage will load `app-config.production.yaml`.

If you want to select the production configuration layer, explicitly set `BACKSTAGE_ENV=production` or pass the exact file list via `--config`. You can set `NODE_ENV` at the same time as required by the runtime, but do not use the two variables interchangeably.

## 4. Merge Rules and Precedence Order

### 4.1. How Is Configuration Merged?

Backstage combines configuration sources according to precedence:

1. Environment variables prefixed with `APP_CONFIG_` have the highest precedence.
2. Files are loaded in order; higher-precedence files override matching values.
3. When using the default files, `app-config.local.yaml` has higher precedence than `app-config.yaml`.
4. When using `BACKSTAGE_ENV`, environment files are ordered as described in the previous section, followed by local files.

Important merge rules:

- **Objects** are deep-merged. If a later file adds a child property, child properties not declared in the earlier file or remaining untouched are preserved.
- **Primitives** such as strings, numbers, and booleans are completely replaced at that key.
- **Arrays** are completely replaced; Backstage does not automatically concatenate elements from two arrays.
- A `null` value is treated as an explicit declaration of absence at that path; do not treat it as a delete command that falls back to a lower-precedence file's value.

Suppose a package/plugin in the application defines the `examplePlugin` namespace with the following structure. The two files below only illustrate merge rules, not a ready-to-use Catalog provider configuration:

```yaml
# app-config.yaml
examplePlugin:
  rules:
    - allow: [Component, API, Location]
  providers:
    github:
      organization: example-org
      schedule:
        frequency:
          minutes: 30
```

```yaml
# app-config.production.yaml
examplePlugin:
  rules:
    - allow: [Component, API]
  providers:
    github:
      schedule:
        frequency:
          minutes: 10
```

Merge result:

- `examplePlugin.rules` retains only the array declared in the production file: `Component` and `API`. The `Location` element is replaced.
- `examplePlugin.providers.github.organization` remains `example-org` because objects are deep-merged and production does not redeclare this field.
- `examplePlugin.providers.github.schedule.frequency.minutes` becomes `10`.

This is a common reason why a configuration that appears to merely add one value accidentally wipes out an entire list from the base file. When overriding an array, declare the complete list desired for the target environment.

### 4.2. Using --config

You can pass files explicitly to the startup command:

```bash
yarn start \
  --config ../../app-config.yaml \
  --config ../../app-config.staging.yaml
```

Paths are resolved relative to the **working directory of the running process**, not necessarily the repository root. The example above suits a process running from a subdirectory two levels deep; adjust paths according to the actual execution location.

**Note:** when any `--config` flag is passed, the default files `app-config.yaml` and `app-config.local.yaml` are not loaded automatically. If you need the base configuration, you must pass it explicitly. A file appearing later in the `--config` sequence has higher precedence than one appearing earlier.

`--config` is useful when deploying with a file set specified by a script or container. For standard environment configurations, `BACKSTAGE_ENV` is usually easier to read and less repetitive.

## 5. Supplying Dynamic Values and Secrets

### 5.1. Environment Variable Substitution

Inside YAML files, the `${VARIABLE_NAME}` syntax substitutes the value from an environment variable:

```yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
```

If a required variable does not exist, a config value containing the placeholder may become `undefined` and prevent the application from starting or passing schema validation. Therefore, the pipeline must supply all required variables before starting.

You can declare a fallback when a variable is unset or empty:

```yaml
app:
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}
```

Default values should only be used for information suitable for the default environment, such as local URLs. Do not set predictable fallbacks for passwords, tokens, private keys, or session secrets. You can escape the syntax with `$${VARIABLE_NAME}` if you want to preserve the literal string `${VARIABLE_NAME}`.

### 5.2. Including a Value from an Environment Variable

`$env` reads a string from an environment variable at startup time:

```yaml
backend:
  mySecretKey:
    $env: BACKEND_SECRET_KEY
```

This method is useful when you want a configuration key to receive its value directly from the environment. In many cases, `${VARIABLE_NAME}` syntax is more convenient because it can be embedded inside URL strings or paths.

### 5.3. Reading Content from a File

`$file` reads the entire contents of a text file:

```yaml
backend:
  signing:
    privateKey:
      $file: ./secrets/backend-private-key.pem
```

Relative paths are resolved from the **configuration file containing the include**. In production deployments, mount files from a secret manager or secret management system into a location readable only by the required process. Ensure the file is never baked into the image or accidentally committed to Git.

### 5.4. Including Another YAML/JSON File

`$include` lets you split a portion of configuration into another file:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: secrets.${BACKSTAGE_ENV}.yaml
```

For example, a `secrets.production.yaml` file mounted from a secret store can contain `appId`, `clientId`, `clientSecret`, `webhookSecret`, and `privateKey`. Do not commit the real contents of this file.

`$include` also supports JSON and YAML files and selecting a branch using a fragment such as `./secrets.json#github.app`. Splitting files helps organize configuration by function or source, but files containing secrets must still be protected as secrets.

### 5.5. Choosing the Right Mechanism

| Mechanism | Use For | Notes |
| --- | --- | --- |
| `${VAR}` | Interpolating variables into YAML strings, e.g., URLs | Variable must be present; fallback `:-` can be used |
| `$env` | Loading a string from an environment variable into a key | Read at startup |
| `$file` | Loading text file contents, e.g., a private key | Path is relative to the source configuration file |
| `$include` | Loading a YAML/JSON structure or a configuration branch | Source file must be provisioned and protected properly |
| `APP_CONFIG_` | Overriding a config key directly from the environment | Use sparingly; values are parsed as JSON first |
| Secret manager / platform secret | Providing credentials to workloads at deployment | Preferred for production secrets and lifecycle/rotation management |

Includes are loaded when the application starts. When secrets are rotated or mounted files change, perform an appropriate restart/redeploy procedure so Backstage reads the updated values.

## 6. Direct Overrides with APP_CONFIG_

### 6.1. Variable Naming Structure

Variables prefixed with `APP_CONFIG_` map directly to configuration paths. The part after the prefix is split into key levels by underscores; letter casing is preserved.

Example:

```bash
export APP_CONFIG_app_baseUrl='"https://staging.example.com"'
export APP_CONFIG_app_title='"Developer Portal Staging"'
```

These two variables correspond to `app.baseUrl` and `app.title`. Backstage parses the value as JSON to preserve data types; if the string is not valid JSON, it is used as a string. Therefore:

- `APP_CONFIG_backend_listen_port=7007` becomes a number.
- `APP_CONFIG_feature_enabled=true` becomes a boolean.
- To pass a string with the content `false`, quote it as JSON: `APP_CONFIG_example='"false"'`.

In PowerShell, how to assign a JSON string:

```powershell
$env:APP_CONFIG_app_baseUrl = '"https://staging.example.com"'
$env:APP_CONFIG_app_title = '"Developer Portal Staging"'
```

`APP_CONFIG_` has the highest precedence during merging. This is very useful for a few minor overrides or reusing the same artifact between staging and production. Avoid using dozens of such variables to completely replace the YAML file structure, as that is hard to review and hard to reproduce across environments.

`APP_CONFIG_` variables can also override configuration values used by the frontend. Only keys whose schema allows frontend visibility are sent to the browser; do not rely on setting a variable in the backend environment to turn a credential into a secret if the schema marks it as frontend.

## 7. Protecting Frontend and Backend Configuration

### 7.1. Configuration Can Be Shared with the Frontend

Backstage uses a single configuration system shared between frontend and backend. By default, configuration is only allowed for backend use unless the schema explicitly marks frontend visibility. Therefore, **do not assume every key in YAML is a backend secret**; check plugin schemas and the resulting frontend configuration.

Schemas can declare visibility:

| Visibility | Scope | Meaning |
| --- | --- | --- |
| `frontend` | Frontend and backend | Value is allowed to be sent to the browser |
| `backend` | Backend only | Value is for backend use only; this is the default |
| `secret` | Backend only | Handled more cautiously in certain contexts, e.g., excluded from logs |

In a TypeScript schema, for example:

```typescript
export interface Config {
  app: {
    /** @visibility frontend */
    baseUrl: string;
  };
  backend: {
    /**
     * @deepVisibility secret
     */
    githubCredentials: {
      clientSecret: string;
      privateKey: string;
    };
  };
}
```

`visibility` applies to the marked field; `deepVisibility` applies to the field and its nested child levels. For objects containing multiple credentials, use `@deepVisibility secret` to prevent a child field from being exposed due to an incomplete schema declaration. Plugins/packages can contribute their own schemas, which are merged during validation.

### 7.2. Rules for Protecting Secrets

- Never write GitHub tokens, client secrets, database passwords, webhook secrets, private keys, or session secrets into a committed `app-config.yaml`.
- Use environment variables injected by the deployment system, a secret manager, or secret files mounted with restricted read permissions.
- Never mark credentials as `frontend`. Frontend values sent to the browser are no longer secrets.
- Grant the Backstage process only the credentials it needs and restrict permissions on Git providers, databases, clouds, and clusters.
- Rotate credentials according to procedure; after changing a secret, restart/redeploy if configuration is loaded at startup.
- Do not print the entire resolved configuration into shared logs or CI artifacts. Use `config:print --frontend` to inspect frontend configuration, and do not dump backend secrets.

`app-config.local.yaml` is convenient for testing because project scaffolds ignore it in Git by default, but it is not a production secret store. Developer machines still need disk encryption, access protection, and controls to avoid syncing local files to unauthorized locations.

## 8. Organizing Integration Configuration for DEVOPS_BACKSTAGE

The portal in the `DEVOPS_BACKSTAGE` module can connect Git providers, auth providers, Catalog, TechDocs, Scaffolder, and DevOps tools. Group configuration under plugin-defined namespaces while keeping sensitive environment variables outside committed files.

Example illustrating a GitHub App structure:

```yaml
# app-config.yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: ${GITHUB_CLIENT_ID}
          clientSecret: ${GITHUB_CLIENT_SECRET}
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
          privateKey: ${GITHUB_PRIVATE_KEY}
```

In this example, `appId` is an illustrative number and must be replaced with the organization's real GitHub App ID. The deployment platform provides `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, `GITHUB_WEBHOOK_SECRET`, and `GITHUB_PRIVATE_KEY` from an appropriate configuration source. Values must match the schema of the installed GitHub integration plugin version. Never copy real credentials into examples, committed files, or learning materials.

An `app-config.staging.yaml` file can contain only environment-specific values:

```yaml
app:
  baseUrl: https://backstage.staging.example.com

backend:
  baseUrl: https://backstage-api.staging.example.com
```

`app-config.production.yaml` substitutes the production URLs and corresponding environment settings. Shared parts such as integration structure, organization name, or Catalog rules can remain in the base file if they do not depend on the environment.

For databases, auth, TechDocs storage, and Kubernetes/CI/CD plugins, inspect the corresponding schema from the deployed application. Key names and structures may vary by plugin version; do not copy configuration from an outdated guide while skipping `config:docs` and `config:check`.

## 9. Generating Documentation and Validating Configuration

### 9.1. Discovering Supported Keys

In the root directory of the Backstage app:

```bash
yarn backstage-cli config:docs
```

This command generates configuration reference documentation for the specific application, including keys supported by installed packages/plugins and whether they need to be visible to the frontend. It is an important lookup source when adding plugins or changing versions.

### 9.2. Validating Schema and Structure

Validate production configuration together with the base configuration:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` requires key structures to match the schema merged from packages/plugins.
- `--lax` allows unresolved environment variables, useful in CI when production secrets are not supplied to the validation job.
- Pass all configuration files to check via `--config`. Once this flag is present, do not assume Backstage will load additional default files automatically.

`config:check` validates schema and configuration validity based on the passed options; it does not prove that Git credentials have access, the database is running, URLs are reachable from browsers, or plugins successfully connect to clusters.

### 9.3. Inspecting Data Sent to the Frontend

To view the frontend configuration after merging:

```bash
yarn backstage-cli config:print --frontend \
  --config app-config.yaml \
  --config app-config.production.yaml
```

This command helps detect which fields are being exposed to the browser. Before sharing output, still review the data and ensure schemas declare visibility properly. Do not use commands that print the entire resolved configuration into public logs.

### 9.4. Integrating Checks into CI

A basic pipeline should validate configuration alongside linting, testing, and building. Example validation step:

```yaml
steps:
  - name: Validate Backstage configuration
    run: |
      yarn backstage-cli config:check --lax --strict \
        --config app-config.yaml \
        --config app-config.production.yaml
```

The CI job only needs non-sensitive configuration and schemas. Production secret values do not need to be supplied when running `--lax`. Verifying connectivity to Git, databases, or clouds should be a separate integration test step in a controlled environment.

## 10. Repeatable Configuration Deployment Workflow

When preparing a new environment, the platform team can follow these steps:

1. **List requirements:** identify frontend/backend URLs, database, auth provider, Git integration, TechDocs storage, and plugins needing configuration.
2. **Define the base file:** put shared structure, safe defaults, and non-sensitive configuration sections into `app-config.yaml`.
3. **Separate differences:** create `app-config.development.yaml`, `app-config.staging.yaml`, or `app-config.production.yaml` when values vary by environment.
4. **Provision secrets:** store credentials in a secret manager or runtime environment; map them using `${VAR}`, `$env`, `$file`, or `$include`.
5. **Select the environment layer:** set `BACKSTAGE_ENV` or pass an explicit `--config` list.
6. **Validate schema:** run `config:docs` when looking up keys and `config:check --strict` before startup.
7. **Verify frontend visibility:** run `config:print --frontend` and confirm no credentials are present.
8. **Start and run integration tests:** confirm URLs, auth, Catalog, TechDocs, Scaffolder, and plugins can reach target systems.
9. **Record changes:** review diffs of committed configuration files, document required variables/secrets by name (without recording values), and update operational documentation.

Flow diagram:

```mermaid
flowchart TD
    A["app-config.yaml<br/>base configuration"] --> M["Config loader"]
    B["app-config.<env>.yaml<br/>per environment"] --> M
    C["app-config.local.yaml<br/>local override"] --> M
    D["Environment / Secret Manager"] --> M
    E["APP_CONFIG_* overrides"] --> M
    M --> F["Merge by precedence"]
    F --> G["Validate schema: config:check"]
    G --> H["Resolved configuration"]
    H --> I["Backend plugins"]
    H --> J["Frontend-visible config per schema"]
```

In the diagram, sources are loaded according to Backstage's file selection mechanism and precedence rules. A secret manager typically supplies values via environment variables or mounted files; Backstage itself does not automatically connect to every secret manager unless the infrastructure configures the corresponding secret injection mechanism.

## 11. Common Mistakes When Organizing app-config

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Changes to `app-config.staging.yaml` have no effect | `BACKSTAGE_ENV=staging` is not set or the file is not loaded | Check environment variables and file order |
| `NODE_ENV=production` yet Backstage still uses base config | Confusing `NODE_ENV` with `BACKSTAGE_ENV` | Set `BACKSTAGE_ENV` properly or use `--config` |
| `app-config.yaml` disappears from config when adding `--config` | `--config` flags replace the default file set | Pass both the base file and override files |
| An element in `catalog.rules` or another list disappears | Higher-precedence array replaces the entire previous array | Declare the complete desired array |
| Backend reports missing environment variable | `${VAR}` placeholder has no value at startup | Supply required variable; only use fallbacks for non-sensitive values |
| Boolean config is interpreted as a string | `APP_CONFIG_` value is not quoted/serialized as valid JSON | Pass `true`/`false` for booleans; use JSON strings when a string is needed |
| `config:check` reports unknown key | Plugin is not installed, key has a typo, or schema differs by version | Run `config:docs`, verify plugins and schema |
| Secret appears in frontend output | Schema visibility is misdeclared or `frontend` is set on a sensitive object | Use `secret`/`backend` for the proper scope and check `config:print --frontend` |
| Secret was rotated but app still uses the old value | Config is loaded at startup | Perform a restart/redeploy per procedure |
| Local configuration gets committed | Local file is not ignored or was force-added | Check `.gitignore` and remove sensitive files from shared history per secret incident procedures |

When diagnosing, confirm which files are actually loaded first, then inspect source values and merge rules. If the structure is valid but integrations still fail, move on to checking credentials, network, API permissions, and target service status.

## 12. Hands-On Exercise

A platform team deploys the same Backstage app locally and in staging. The portal has GitHub integration, Catalog, and TechDocs. Requirements:

1. Create the structure for `app-config.yaml`, `app-config.staging.yaml`, and `app-config.local.yaml`.
2. Put shared frontend/backend URLs in the base file; override staging URLs in the environment file.
3. Configure a GitHub App using environment variables for `clientSecret` and `privateKey`; do not write secret values into committed files.
4. Set `BACKSTAGE_ENV=staging` and explain the list of loaded files.
5. Create a two-file example with an object and an array, then predict the merge result.
6. Run `yarn backstage-cli config:docs`, `config:check --lax --strict`, and `config:print --frontend`.
7. Verify the frontend output contains no GitHub secrets, private keys, or database passwords.

**Completion criteria:** learners accurately explain the precedence order, correctly predict how objects and arrays merge, choose the proper secret provisioning mechanism, identify which keys can reach the frontend, and validate the application's configuration schema.

## Official References

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Defining Configuration for Plugins](https://backstage.io/docs/conf/defining/)
- [Backstage – Setting up CI and Configuration Validation](https://backstage.io/docs/getting-started/ci/)
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/)
