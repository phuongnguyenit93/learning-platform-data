# Defining Config Schemas for Custom Plugins or Modules

## Lesson Objectives

After this lesson, you will be able to:

- Explain why a Backstage plugin or module needs to publish a **configuration schema** for the values it uses.
- Declare schemas using TypeScript declarations (`config.d.ts`) or JSON Schema following Backstage's extension conventions.
- Register schemas in `package.json` so Backstage CLI and applications can collect, merge, and validate configuration.
- Distinguish backend-only configuration, frontend-visible configuration, and sensitive data using `visibility`/`deepVisibility`.
- Validate configuration with `backstage-cli`, read values with typed getters, and establish a configuration contract across plugins, modules, platform teams, and administrators.

## 1. Why Do Plugins Need to Declare a Config Schema?

In **DEVOPS_BACKSTAGE**, the portal connects the Software Catalog, Software Templates, TechDocs, source control systems, CI/CD, monitoring, and internal services. Each integration typically has parameters that vary by environment or organization, such as API URLs, timeouts, default project names, endpoint lists, or credentials for calling external systems.

Backstage stores static configuration values in YAML files like `app-config.yaml`. However, simply writing a key in YAML does not tell operators which fields a plugin accepts, what their data types are, which fields are required, or which values are permitted to appear in the frontend. The **configuration schema** defines that contract.

For example, suppose the platform team builds an internal `inventory` plugin to look up engineering asset systems. The plugin needs a service URL, a timeout, and an access token. Without a schema, an operator might write `requestTimeoutSeconds: "15"` instead of the number `15`, misspell a key name, or accidentally declare the token in an area sent to the browser. Schemas catch these structural errors early.

| Component | Role |
| --- | --- |
| `app-config.yaml` and related config files | Hold concrete values for each deployment. |
| Configuration schema | Describes structure, data types, required status, descriptions, and visibility scope of values. |
| Plugin/module code | Reads and uses configuration at runtime, applies defaults for optional fields, and handles business logic. |
| Backstage config loader and CLI | Collect schemas from packages, merge them, load configuration, and validate data. |

A schema does not replace configuration files, nor does it replace plugin logic. It is the contract so the application, installers, and validation tools understand the exact same structure.

```mermaid
flowchart TD
    P[Plugin or module package] --> M[package.json: configSchema]
    M --> S[config.d.ts or JSON schema]
    S --> L[Backstage config loader]
    A[app-config.yaml and environment configs] --> L
    L --> V[Merge schemas and validate config]
    V --> R[Plugin / module reads config at runtime]
    V --> F[Visibility-filtered frontend config]
```

## 2. Where Are Schemas Placed and How Does Backstage Find Them?

Every package in the Backstage ecosystem can contribute a schema fragment. A package publishes its schema entry point through the top-level **`configSchema`** field in `package.json`. This field can contain an inline JSON schema or a relative path to a schema file. Supported file formats include `.json` and `.d.ts`.

For backend plugins, frontend plugins, or backend modules packaged separately, the standard convention is to place `config.d.ts` at the package root and declare:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

`configSchema` points to the file to read; the `files` field ensures `config.d.ts` is included when the package is packed/published. If you forget `files`, the schema may work inside the workspace yet be missing from the published package, leaving consuming applications without the configuration contract.

Backstage collects schemas from ecosystem packages in the repository and relevant dependencies, including root packages and transitive dependencies. Schema fragments are then merged into a combined schema to validate the application's configuration. A package may be discovered via dependencies under the `@backstage` namespace or by declaring `configSchema`; discovery details may vary by version.

### 2.1. Schemas Belong to the Package Consuming the Config

An important principle is that whichever package requires a configuration value should describe that value's contract. For example:

- The `inventory` backend plugin declares the API URL, timeout, and token needed by the backend.
- The frontend plugin declares UI options that need to be provided to the browser, with `visibility: frontend` for only the fields permitted to be public.
- A backend module extending a plugin can contribute schema entries for the configuration branch the module reads. Developers should align namespaces and contracts with the host plugin so operators have a clear, unified structure.

A module should not invent multiple top-level keys just because it lives in its own package. If a module extends the `inventory` plugin, clearly define which branch of the plugin's namespace the module's fields belong to, ensuring the schema, configuration examples, and reading code match.

For example, a `sync` backend module package extending `inventory` can declare Backstage metadata alongside its schema:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend-module-sync",
  "backstage": {
    "role": "backend-plugin-module",
    "pluginId": "inventory",
    "pluginPackage": "@acme/backstage-plugin-inventory-backend"
  },
  "files": ["dist", "config.d.ts"],
  "configSchema": "config.d.ts"
}
```

`pluginId` identifies the plugin the module extends; `pluginPackage` specifies the target plugin package per metadata conventions. These metadata fields describe the package/module relationship, while `configSchema` remains the module package's schema entry point. A module only extends the plugin it is designed to attach to; when sharing a configuration namespace, align paths with the host plugin.

### 2.2. Following Key Naming Conventions

Backstage recommends `camelCase` key names, such as `baseUrl`, `requestTimeoutSeconds`, and `defaultOwner`. Avoid adding new top-level keys if settings can fit inside an existing branch or use a concise namespace named after the product/integration, such as `acmeInventory`.

Prefer objects over arrays for configuration sets that need partial overrides. Objects can be merged by branch, whereas arrays are typically replaced as a whole value during configuration merging. For instance, staging can override just `endpoints.catalog` while preserving other endpoints if the structure is designed as an object.

## 3. Declaring Schemas with TypeScript `config.d.ts`

TypeScript format is a convenient way to describe configuration using interfaces while writing descriptions and visibility right alongside each property. The `.d.ts` file must export a type/interface named **`Config`** so Backstage tooling can extract the schema.

Suppose the internal `inventory` plugin needs the following configuration:

```text
acmeInventory
├── baseUrl                    string, required if plugin config is enabled
├── requestTimeoutSeconds      number, optional
├── defaultOwner               string, optional
├── uiTitle                    string, frontend-visible
└── apiToken                   string, backend-only secret
```

Create `config.d.ts` at the package root:

```ts
export interface Config {
  acmeInventory?: {
    /**
     * Base URL of the Inventory service.
     * Example: https://inventory.example.internal/api
     */
    baseUrl: string;

    /**
     * Request timeout in seconds; must be a positive number.
     */
    requestTimeoutSeconds?: number;

    /** Default owner group for entities created by this integration. */
    defaultOwner?: string;

    /**
     * Title displayed on the Inventory page.
     * @visibility frontend
     */
    uiTitle?: string;

    /**
     * Backend token used to call the Inventory service.
     * @visibility secret
     */
    apiToken: string;
  };
}
```

In this example:

- `acmeInventory?` indicates the entire integration is optional. An app without the plugin installed or without the integration enabled can omit this branch.
- When `acmeInventory` is present, `baseUrl` and `apiToken` are required properties because they have no `?`.
- `requestTimeoutSeconds` and `defaultOwner` are optional; config-reading code should provide suitable defaults if omitted in YAML.
- `@visibility frontend` allows `uiTitle` to appear in frontend configuration.
- `@visibility secret` marks `apiToken` as sensitive data, restricted to the backend and handled more carefully in contexts such as logging/config printing.

JSDoc tags such as `@visibility` and `@deepVisibility` are annotations for tooling that converts the interface into a schema. Advanced numeric constraints can be described directly with JSON Schema. Annotations do not replace TypeScript types and do not automatically enforce business logic inside the plugin.

### 3.1. Registering the Schema in Package Metadata

After creating `config.d.ts`, update `package.json` of that exact package:

```json
{
  "name": "@acme/backstage-plugin-inventory-backend",
  "files": [
    "dist",
    "config.d.ts"
  ],
  "configSchema": "config.d.ts"
}
```

If the package already has `name`, `files`, scripts, dependencies, or other metadata, simply add `config.d.ts` to the `files` array and add the `configSchema` field. Do not replace the entire `package.json` with the illustrative snippet.

After packaging, verify the package actually contains the schema file. When developing in a monorepo, check both package build/pack settings and the published package contents, because a schema that exists in the working directory yet is excluded from the packaged archive will not help consuming apps.

### 3.2. Constraints and Default Values

Schemas can describe types and data constraints supported by JSON Schema, such as `minimum`, `maximum`, `minLength`, `pattern`, or `enum` depending on the declaration format. Use them for structural conditions that can be statically checked.

Do not treat the schema as the place to enforce every business rule. For instance, a schema can require `requestTimeoutSeconds` to be positive, but whether an endpoint is reachable or a user has API permissions must be verified at runtime and by the target system.

Similarly, schemas do not automatically populate default values into the application. For optional fields, code should explicitly define defaults:

```ts
const timeoutSeconds =
  config.getOptionalNumber('acmeInventory.requestTimeoutSeconds') ?? 15;
```

The value `15` in the example is a plugin decision. If an organization wants it configurable per environment, it can declare it in `app-config.yaml` instead of forcing users to modify source code.

## 4. Declaring Schemas with JSON Schema

If a team prefers working directly with JSON Schema or auto-generating schemas from another source, you can place a `config.schema.json` file at the package root and point `configSchema` to it. The JSON file should declare Backstage's meta-schema:

```json
{
  "$schema": "https://backstage.io/schema/config-v1",
  "type": "object",
  "properties": {
    "acmeInventory": {
      "type": "object",
      "description": "Configuration for Acme Inventory integration",
      "properties": {
        "baseUrl": {
          "type": "string",
          "description": "Base URL of the Inventory service"
        },
        "requestTimeoutSeconds": {
          "type": "integer",
          "minimum": 1,
          "description": "Request timeout in seconds"
        },
        "uiTitle": {
          "type": "string",
          "description": "Title displayed in the UI",
          "visibility": "frontend"
        },
        "apiToken": {
          "type": "string",
          "description": "Token for calling the API from the backend",
          "visibility": "secret"
        }
      },
      "required": ["baseUrl", "apiToken"]
    }
  }
}
```

In `package.json`, update the schema path accordingly:

```json
{
  "files": ["dist", "config.schema.json"],
  "configSchema": "config.schema.json"
}
```

JSON schemas use JSON Schema Draft-07 along with Backstage extension keywords like `visibility` and `deepVisibility`. The `required` field lists required properties on the object; `minimum` restricts numeric values; `description` provides documentation for tooling and configuration references.

**Choose only one schema source per package.** If you already declared `configSchema: "config.d.ts"`, do not also create another JSON schema for the same package with overlapping declarations. TypeScript suits teams maintaining interfaces/JSDoc; JSON Schema suits pure-JSON schema workflows or code generation.

## 5. Visibility: Which Config Is Permitted to Reach the Frontend?

Backstage schemas have three primary `visibility` levels:

| Value | Scope | Use Case |
| --- | --- | --- |
| `backend` | Backend only; this is the default if undeclared. | Internal URLs, timeouts, connection parameters, and server-only options. |
| `frontend` | May be provided to both frontend and backend. | Titles, labels, public URLs, or non-sensitive UI options. |
| `secret` | Backend only and may be excluded from certain logging/config-printing contexts. | Tokens, passwords, client secrets, or credentials requiring protection. |

### 5.1. `@visibility` Applies to the Annotated Property

In TypeScript, annotations are placed in the property's JSDoc:

```ts
export interface Config {
  inventoryUi: {
    /** @visibility frontend */
    title: string;
  };

  inventoryBackend: {
    /** Defaults to backend-only */
    apiBaseUrl: string;
  };
}
```

`title` is included in frontend config; `apiBaseUrl` is backend-only. If you place `@visibility frontend` on an object-typed property, the annotation normally applies only to that property itself. Unmarked child properties might not be exposed to the frontend as expected; understand the exact scope before annotating a complex object.

### 5.2. `@deepVisibility` Applies Recursively

When an object has multiple child fields needing the same scope, use `@deepVisibility`:

```ts
export interface Config {
  backend: {
    /**
     * All child fields of credentials are secrets.
     * @deepVisibility secret
     */
    credentials: {
      clientId: string;
      clientSecret: string;
      accessToken: string;
    };
  };
}
```

`@deepVisibility secret` applies from `credentials` down through its child fields. This prevents a newly added field in the credentials object from accidentally receiving the default visibility. For objects intended for the frontend, only use `deepVisibility frontend` when **every child field** is genuinely safe to expose publicly.

### 5.3. Visibility Is Not Secret Encryption

Marking `secret` tells Backstage the scope and sensitivity handling for a configuration field. It **does not encrypt the value in YAML**, does not create a secret store, and does not replace authorization in external systems. Secrets must still be supplied from the environment or a secret management system, access-restricted, kept out of logs, and rotated per policy.

For example, never write real tokens directly into `app-config.yaml`:

```yaml
acmeInventory:
  baseUrl: https://inventory.example.internal/api
  requestTimeoutSeconds: 15
  defaultOwner: group:default/platform
  uiTitle: Organization Inventory
  apiToken:
    $env: ACME_INVENTORY_TOKEN
```

Here `$env` instructs the config loader to read contents from the `ACME_INVENTORY_TOKEN` environment variable. The schema still describes `apiToken` as a string; the include mechanism simply supplies the value at config-load time. The backend runtime and deployment pipeline must supply this environment variable via a proper secret mechanism.

A common organization pattern is keeping non-sensitive values in `app-config.yaml`, while keeping local/secret values in `app-config.local.yaml` or secure environment sources. Local files must be excluded from version control per repository policy. At deployment time, never assume an environment variable is present just because a developer configured it locally.

### 5.4. Visibility Conflicts When Multiple Packages Contribute Schemas

Schemas are merged across multiple packages. If two packages describe the same configuration path with conflicting visibilities—such as one treating a field as `frontend` while another treats the same field as `secret`—the merge process may throw an error. This is a contract conflict that must be resolved in package design, not bypassed by altering YAML configuration.

## 6. How Do Plugins and Modules Read Configuration?

Schemas define contracts and help validate configuration. Runtime code still needs to read values via the Config API, which performs type checking and produces error messages when required fields are missing or mistyped.

### 6.1. Backend Plugins Using `rootConfig`

In the modern backend system, plugins declare a dependency on `coreServices.rootConfig` inside `registerInit`:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const inventoryPlugin = createBackendPlugin({
  pluginId: 'inventory',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
      },
      async init({ config }) {
        const baseUrl = config.getString('acmeInventory.baseUrl');
        const apiToken = config.getString('acmeInventory.apiToken');
        const timeoutSeconds =
          config.getOptionalNumber('acmeInventory.requestTimeoutSeconds') ?? 15;

        // Initialize the Inventory client using the read values.
        // Do not log apiToken.
        void baseUrl;
        void apiToken;
        void timeoutSeconds;
      },
    });
  },
});
```

This example assumes the `acmeInventory` branch is provided when the plugin initializes. `getString()` requires the value to exist and be a string; `getOptionalNumber()` returns `undefined` if absent while still validating the type when present. The `?? 15` operator applies the default in code.

In a backend module, the module can likewise receive `coreServices.rootConfig` as a dependency when registering initialization. If the module extends an existing plugin, read the configuration branch agreed upon by the plugin and module. Do not build a separate custom Config API just to read YAML.

### 6.2. Frontend Plugins Read Only Appropriately Scoped Fields

Frontend plugins use `configApiRef` from `@backstage/core-plugin-api`:

```tsx
import { configApiRef, useApi } from '@backstage/core-plugin-api';

export const InventoryHeader = () => {
  const config = useApi(configApiRef);
  const title =
    config.getOptionalString('acmeInventory.uiTitle') ?? 'Inventory';

  return <h1>{title}</h1>;
};
```

`uiTitle` must be annotated with `@visibility frontend` in the schema of the package contributing that field. If the annotation is forgotten, it defaults to backend-only and the frontend will not receive the value. **Never read `apiToken` on the frontend**; credentials must stay on the backend, which makes requests to external systems.

### 6.3. Required and Optional Must Match Between Schema and Code

| Schema | Common Read Pattern | Behavior |
| --- | --- | --- |
| Required property, e.g., `baseUrl: string` | `getString('...')` | Errors if missing or wrong type. |
| Optional property, e.g., `requestTimeoutSeconds?: number` | `getOptionalNumber('...') ?? 15` | Uses default if missing; errors if present with wrong type. |
| Required secret property | `getString('...')` on backend | Requires secret to be loaded; never log value. |
| Optional frontend property | `getOptionalString('...')` via frontend Config API | Readable only when schema permits frontend visibility. |

If the schema allows omitting a field yet code always calls a required getter, the app can still crash on startup. Conversely, if the schema requires a field yet example configs omit it, `config:check` will catch it before deployment. Design the schema, sample configs, and reading code around one shared contract.

## 7. Validating Schemas and Configuration with Backstage CLI

After adding a schema, run checks from the Backstage app root directory, where `package.json` and app configuration live.

### 7.1. Checking All Configuration

```bash
yarn backstage-cli config:check
```

This command loads the default configuration and checks values against schemas collected from packages in the repository. To enforce strict checks, including keys unrecognized by schemas:

```bash
yarn backstage-cli config:check --strict
```

When checking a specific package, use `--package` with the package name:

```bash
yarn backstage-cli config:check --strict --package @acme/backstage-plugin-inventory-backend
```

To check configuration files beyond the defaults, pass each file explicitly with `--config`:

```bash
yarn backstage-cli config:check --strict \
  --config app-config.yaml \
  --config app-config.staging.yaml
```

Once `--config` is passed, list the base file you intend to load as well. Do not assume `app-config.yaml` is automatically included when a custom file list is specified.

### 7.2. Inspecting Permitted Frontend Configuration

```bash
yarn backstage-cli config:print --frontend
```

This command inspects the configuration filtered for the frontend. If `uiTitle` does not appear, check whether the schema has `@visibility frontend`, whether the package's schema is being collected, and whether config files supply a value.

When printing configuration in CI or shared logs, do not enable secret-printing flags unless under strictly controlled processes. Command output may contain internal details; treat configuration logs as protected data.

### 7.3. Exporting the Merged Schema

```bash
yarn --silent backstage-cli config:schema --format=json
```

This exports the combined schema from discovered packages. `--silent` suppresses extra Yarn messages when piping JSON output to another tool. You can scope to a package with `--package` when investigating a single package's schema.

### 7.4. Opening Local Configuration Documentation

```bash
yarn backstage-cli config:docs
```

This opens schema reference documentation for the local application, letting integrators see supported keys, descriptions, and usage scope. It is a helpful way to review configuration before handing the portal off to app teams or administrators.

### 7.5. Integrating Checks into Review Workflows

In CI, run `config:check --strict` alongside appropriate build/lint steps. Reviews should confirm:

- New schemas reside in the right package and are included in the published package.
- Sample configurations and environment-specific configurations comply with schemas.
- Secret fields are properly marked and never leak to frontend/logs.
- Required/optional reads in code match schemas.
- No conflicts arise when merging schemas across plugins and modules.

Schema validation commands do not prove external APIs are healthy, tokens are valid, or users have access. Those require integration tests and runtime checks.

## 8. Common Errors When Declaring Config Schemas

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `config:check` reports unrecognized key with `--strict` | Package not discovered, missing `configSchema`, wrong path, or mismatched key name. | Check `package.json`, `config.d.ts`/JSON location, and YAML branch names. |
| Schema works in workspace but is missing in published package | Schema file not listed in `package.json.files` or published package omits file. | Inspect packed/published archive and add schema file to `files`. |
| Schema generator does not recognize `Config` | `.d.ts` does not export an interface/type named `Config`, or syntax/annotation is unsupported. | Check export name, TypeScript declaration syntax, and JSDoc per Backstage docs. |
| `Expected number` while YAML has `"15"` | Numeric value wrapped in quotes, turning it into a string. | Change to `15` if schema requires number/integer; do not rely on implicit coercion. |
| Missing required field at startup | Schema/code requires field but environment config omitted value. | Supply value via config source or change design to optional with clear default. |
| Frontend cannot read a field | Property defaults to `backend`, lacks `@visibility frontend`, or package schema not collected. | Check annotation, merged schema, and `config:print --frontend` output. |
| Frontend misses child fields of an object | `@visibility frontend` placed on parent object without specifying visibility for child properties. | Annotate leaf fields properly or use `@deepVisibility frontend` when the whole object is safe. |
| Visibility warnings/conflicts between packages | Multiple schemas declare the same path with conflicting scopes, especially `frontend` vs `secret`. | Agree on contract owner and fix schema in responsible package. |
| Code calls `getString()` yet config omits key | Code treats an optional field as required. | Switch to `getOptionalString()` with sensible default, or mark required and supply across all environments. |
| Secret appears in configuration or logs | Missing `visibility: secret`, printing entire config, or putting credentials in committed YAML. | Mark secret, load from secret store/environment, restrict logs, and review access permissions. |

### 8.1. Isolating Errors by Layer

When `config:check` fails, distinguish four layers to locate the cause:

1. **Package discovery:** does Backstage see the package containing the schema? Check dependencies, package metadata, and working location.
2. **Schema reading:** does `configSchema` point to the right file, is syntax valid, and does it export `Config` properly?
3. **Schema merging:** do multiple packages declare the same path with incompatible types or visibilities?
4. **Value validation:** does YAML match key names, data types, required fields, and environment variable sources?

If `config:check` succeeds yet the plugin fails at runtime, inspect the config-reading layer and external system connectivity next. Schemas validate data shape only; they do not verify endpoints, DNS, TLS, tokens, or API permissions.

## 9. Principles for Sustainable Schema Design

### 9.1. Put Only Environment-Varying Values into Config

Do not turn every plugin constant into configuration. If an option is a fixed implementation detail that operators should not customize and does not vary across environments, keeping it in APIs or code may be better. Static config should be reserved for values organizations need to vary across local, staging, and production without code edits.

### 9.2. Maintain Clear Namespaces and Ownership

Use a concise, meaningful namespace for an integration. Avoid generic top-level keys like `token`, `url`, or `settings`, which collide easily as more plugins are installed. For instance, `acmeInventory.baseUrl` clearly identifies which branch belongs to the Inventory integration.

For backend modules extending other plugins, align with the plugin-owning team on configuration branches and documentation. Schemas may originate from multiple packages, yet operators need one cohesive contract rather than guessing which module reads which key.

### 9.3. Prefer Objects for Overridable Configuration

Example:

```yaml
acmeInventory:
  endpoints:
    catalog:
      baseUrl: https://catalog.example.internal
      timeoutSeconds: 10
    build:
      baseUrl: https://build.example.internal
      timeoutSeconds: 30
```

Object structure lets a staging file override only `endpoints.build.timeoutSeconds` if merge rules allow, preserving remaining values. With arrays, merging replaces the entire array; choose structures based on override needs rather than solely on how data is displayed.

### 9.4. Document Fields for Operators

A good schema explains a field's meaning, units, and constraints. For example, `requestTimeoutSeconds` is clearer than `timeout`; descriptions should state it is in seconds, any minimum values, and which requests it affects. Use `enum` when only a fixed set of choices is valid; use `minimum`/`maximum` when numeric bounds matter. Avoid descriptions that merely repeat the property name.

### 9.5. Design Secrets Under Least Privilege

- Keep credentials on the backend, marked `secret` or `deepVisibility secret` appropriately.
- Retrieve values from a secret manager, environment, or organization-approved source.
- Never put tokens into Catalog entities, TechDocs, public template outputs, or error logs.
- Issue tokens with the minimum scopes the plugin requires; maintain rotation and revocation processes.
- Audit pages/plugins displaying configuration to ensure secrets are never exposed to unauthorized users.

### 9.6. Maintain Compatibility When Evolving Schemas

A schema is a contract between the plugin and deployers. When renaming keys or changing data types, treat it as a potentially breaking change:

- Prefer adding optional fields first, implementing code supporting both old and new configs during transition.
- When removing old keys, announce clearly, update config examples, and provide migration notes.
- Never silently change `string` to `number` or shift visibility from `backend` to `frontend` without impact analysis.
- Add `config:check --strict` in CI to detect obsolete configuration that is no longer valid.

## 10. Hands-On Exercise: Defining a Schema for the Inventory Plugin

### Prompt

You are on the **DEVOPS_BACKSTAGE** platform team. The team is building the `inventory` backend plugin to fetch technical asset info from an internal API. Declare a schema for `baseUrl`, `requestTimeoutSeconds`, `defaultOwner`, `uiTitle`, and `apiToken`, register the schema in `package.json`, and validate configuration using Backstage CLI.

Do not use real tokens in this exercise. Use illustrative environment variables and fictional URL values.

### Step 1. Create `config.d.ts`

```ts
export interface Config {
  acmeInventory?: {
    baseUrl: string;
    requestTimeoutSeconds?: number;
    defaultOwner?: string;

    /** @visibility frontend */
    uiTitle?: string;

    /** @visibility secret */
    apiToken: string;
  };
}
```

Ensure the file sits at the root of the backend plugin package.

### Step 2. Register the Schema

Add to the existing `package.json`:

```json
{
  "files": ["dist", "config.d.ts"],
  "configSchema": "config.d.ts"
}
```

If `files` already has other entries, keep them intact and simply add `config.d.ts`.

### Step 3. Provide Sample Configuration

In `app-config.local.yaml` or an appropriate local file:

```yaml
acmeInventory:
  baseUrl: https://inventory.example.internal/api
  requestTimeoutSeconds: 15
  defaultOwner: group:default/platform
  uiTitle: Inventory
  apiToken:
    $env: ACME_INVENTORY_TOKEN
```

Ensure the local environment defines `ACME_INVENTORY_TOKEN` with a safe dummy value. Never commit tokens or files containing secrets.

### Step 4. Validate Schema and Configuration

From the Backstage app root directory, run:

```bash
yarn backstage-cli config:check --strict
yarn backstage-cli config:print --frontend
yarn --silent backstage-cli config:schema --format=json
```

Verify `acmeInventory.uiTitle` appears in the frontend output, while `apiToken` does not appear there. If the plugin package is not yet installed in the app or not discovered in the workspace, check dependencies/package discovery before concluding the schema is wrong.

### Step 5. Read Values on the Backend

In the backend plugin or module, read `baseUrl` and `apiToken` with required getters and timeout with an optional getter plus a default. Never log the token. Cross-check paths in code against YAML and the schema.

### Completion Criteria

- [ ] Package has `config.d.ts` exporting interface `Config`.
- [ ] `package.json` declares `configSchema` and packages the schema file.
- [ ] Schema accurately expresses required/optional status and data types.
- [ ] `uiTitle` has frontend visibility; `apiToken` has secret visibility.
- [ ] Sample config uses `$env` to load the token and contains no real tokens.
- [ ] `config:check --strict` completes successfully.
- [ ] `config:print --frontend` displays only fields permitted to be public.
- [ ] Backend code reads configuration with matching types and does not log secrets.

### Self-Check Questions

**1. Why must `configSchema` be declared in `package.json`?**

It is the entry point Backstage uses to locate a package's schema. Without this declaration, schemas inside files may not be collected for merging and config validation.

**2. Why must `config.d.ts` be included in `files`?**

Because published packages must ship the schema file so apps consuming the plugin can collect it. Having the file only in the workspace does not guarantee it gets packaged.

**3. Does `visibility: secret` encrypt the token inside YAML?**

No. Visibility defines usage scope and handling within Backstage. Tokens still must be loaded from a secret store/environment and protected with proper access controls.

**4. Why can't the frontend read `apiToken`?**

That is the intended behavior: the token is marked secret so only the backend may use it. The frontend receives only fields with frontend visibility.

**5. Does a passing `config:check` prove the Inventory API works?**

No. The command only checks configuration against the schema. Connectivity, TLS, tokens, and permissions must be verified in integration/runtime testing.

## References

- [Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): TypeScript/JSON schema declarations, `configSchema`, visibility, and validation.
- [Static Configuration in Backstage](https://backstage.io/docs/conf/): how configuration is collected and shared between frontend/backend.
- [Reading Backstage Configuration](https://backstage.io/docs/conf/reading/): Config API, required/optional getters, and accessing config in frontend/backend plugins.
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): file organization, config merging, and loading values via `$env`/`$file`.
- [Config Module](https://backstage.io/docs/tooling/cli/module-config/): `config:check`, `config:print`, `config:schema`, and `config:docs` commands.
- [Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/index/): using `coreServices.rootConfig` in backend plugins/modules.
- [Package Metadata](https://backstage.io/docs/tooling/package-metadata/): package roles, `pluginId`, `pluginPackage`, and `configSchema`.

## Conclusion

Declaring a config schema turns YAML keys into a clear contract between a plugin/module and Backstage operators. Packages publish schemas via `configSchema`; schemas describe types, required fields, descriptions, and visibility; the config loader merges schemas across packages; the CLI validates values before runtime; and plugins/modules read config through the Config API. For the DEVOPS_BACKSTAGE portal, this workflow keeps integrations for Catalog, Templates, TechDocs, and DevOps tools configurable per environment, easy to review, and resistant to credential leaks.
