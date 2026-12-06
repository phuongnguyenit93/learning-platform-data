# Distinguishing Build-Time and Startup Configuration by Backstage Packaging Mode

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **build-time configuration** (configuration baked into artifacts during build) from **startup/runtime configuration** (configuration loaded when the application starts).
2. Explain why the same `app-config.yaml` file can contain configuration for both frontend and backend, yet not every value is sent down to the browser.
3. Describe the difference between Backstage's default packaging mode, where the backend serves the frontend, and separating the frontend into a static bundle.
4. Choose the right place to supply URLs, endpoints, integration details, and secrets per environment.
5. Design Docker/CI/CD workflows to safely reuse artifacts, validate configuration, and avoid baking secrets into frontend bundles.
6. Diagnose common issues when moving configuration across local, staging, and production.

> **DEVOPS_BACKSTAGE Context:** The portal integrates the Software Catalog, ownership metadata, Software Templates, TechDocs, DevOps plugins, identity, and operational systems. These capabilities depend on URLs, data sources, credentials, policies, and API addresses. Without identifying when configuration is loaded, the portal may work locally yet fail after packaging or deploying to another environment.

## 1. Three Stages to Distinguish

In a Backstage application, the term "runtime config" is sometimes used loosely for configuration while running the app, but three stages must be clearly separated:

| Stage | What Happens | Examples |
| --- | --- | --- |
| **Build time** | CI compiles source code, bundles the frontend, packages the backend, or builds a Docker image | Generating static JavaScript/CSS, bundling the backend, writing frontend config values into the bundle if required by build mode |
| **Startup time** | The backend process or web container starts, reads config files and environment variables | Loading `app-config.yaml`, `app-config.production.yaml`, connecting to the database, reading tokens from secrets |
| **Request/runtime** | The application is serving live requests | Backend calls Git/CI APIs, frontend receives backend-injected config, plugins query the Catalog |

**Build-time config** becomes part of the artifact or static frontend bundle. Changing values already baked into a bundle typically requires rebuilding that bundle.

**Startup config** is provided to the process when the container or process starts. If the same Docker image is deployed to staging and production, each environment can supply its own config files or environment variables without rebuilding the image, provided all varying values are read at startup.

In Backstage, choosing when to provide frontend configuration also depends on how the frontend is packaged and served. This is the core takeaway of this lesson.

## 2. How Two Frontend Packaging Modes Change Config Loading Time

### 2.1. Default Mode: Backend Serves Frontend

A typical Backstage application registers `@backstage/plugin-app-backend` in its backend. The backend both provides APIs/plugins and serves the frontend's static assets. Under the default mechanism, **the app backend injects frontend-visible configuration into the frontend at runtime**.

General flow:

```mermaid
flowchart TD
    CI[CI builds source code] --> ART[Backend bundle / Docker image]
    ART --> START[Backend container starts]
    CFG[app-config.yaml + app-config.production.yaml] --> LOAD[Backstage config loader]
    ENV[Environment variables / secrets] --> LOAD
    LOAD --> START
    START --> APPBE[plugin-app-backend]
    APPBE -->|Serves static assets| BROWSER[Browser]
    APPBE -->|Injects frontend-visible config| BROWSER
    START --> PLUGINS[Backend plugins]
    PLUGINS --> DB[(Database)]
    PLUGINS --> SCM[Git / CI / DevOps APIs]
```

In this mode:

- The frontend bundle is built during the build stage.
- The backend loads the environment's configuration on startup.
- Settings permitted by schemas to appear on the frontend can be supplied to the browser by the app backend.
- Backend-only values remain server-side.
- The same image can be deployed across multiple environments, changing per-environment settings via files or environment variables.

For example, the image `devops-backstage:2026.11.30` can be deployed to staging with staging URLs and a staging database, and that same image can then be deployed to production with production URLs and a production database. This holds true only when differing values are loaded at startup and the frontend uses runtime injection.

### 2.2. Separated Frontend Mode: Static Hosting or CDN

Some organizations run the frontend in a separate container or on static hosting/CDN for static asset distribution. In that case, the frontend is no longer served by the app backend and **no longer receives runtime config injection from `plugin-app-backend`**.

General flow:

```mermaid
flowchart TD
    FC[Frontend build] --> STATIC[Static bundle]
    STATIC --> CDN[NGINX / CDN / Static host]
    BC[Backend build] --> BE[Backend image]
    CFG[Frontend config supplied at build time] --> FC
    ENV[Backend config and secrets at deploy] --> BE
    USER[Browser] --> CDN
    USER -->|API requests| BE
    BE --> DB[(Database)]
    BE --> SCM[Git / CI / DevOps APIs]
```

When serving the frontend separately, supply the right frontend configuration at build time for the static bundle, or use an alternative mechanism supported by that specific deployment. Backstage docs show an NGINX container example with an entrypoint that injects environment variables for the frontend at container startup. That is a capability of that specific packaging setup; arbitrary static hosts do not automatically have it.

If a bundle already contains staging `app.baseUrl` or `backend.baseUrl`, pushing that bundle to production can cause browsers to keep calling staging by mistake. To reuse one bundle across environments, you need a runtime injection mechanism supported by your frontend hosting and must test how it works.

### 2.3. Disabling Runtime Config Injection

Setting `app.disableConfigInjection: true` instructs the frontend to use configuration embedded at build time instead of receiving configuration injected by the app backend at runtime.

This choice directly affects artifact reusability. Once injection is disabled:

- Frontend values must be supplied accurately at build time.
- Changing frontend values in the backend's startup config will not automatically change values baked into the frontend bundle.
- Do not simultaneously use `app.publicConfig` to filter public entry point configuration, since that filtering relies on runtime injection.

Current documentation also notes that `app.publicConfig` is supported with the default Rspack build; legacy webpack builds may embed frontend configuration directly into the JavaScript bundle and not apply the allowlist in the same way. If a project uses an older build or is upgrading, verify the actual build setup before relying on filtering.

### 2.4. Comparison Table by Packaging Mode

| Criterion | Backend Serves Frontend (Default) | Separated Frontend |
| --- | --- | --- |
| Where HTML/JS/CSS are served | `plugin-app-backend` inside backend | NGINX, CDN, or static host |
| Where backend config is loaded | Backend at startup | Backend at startup |
| How frontend receives config | Normally injected by app backend at runtime | Usually supplied at build time; may use static host runtime mechanism if configured |
| Sharing image/bundle across staging and production | Same image can be shared, swapping config at deploy | Bundles with embedded config usually must be built per environment |
| Backend secrets | Read at backend runtime | Read at backend runtime |
| Key risk | Accidentally marking sensitive config as frontend-visible | Baking wrong environment URLs/config into static bundle |
| When suitable | Standard portal, simpler operations | Need CDN, separate static distribution, or decoupling frontend/backend load |

## 3. Shared `app-config.yaml`, Scoped Visibility

Backstage documentation defines configuration in YAML and permits sharing across frontend/backend. However, **the scope readable by the frontend is determined by each setting's schema**. Configuration defaults to backend scope; packages/plugins can mark specific fields allowed to be visible on the frontend.

This means:

- A configuration file can hold `app.title`, `backend.baseUrl`, `catalog`, `integrations.github`, and plugin settings together.
- The frontend receives only values declared as frontend-visible.
- Git tokens, private keys, database passwords, and DevOps system credentials must remain backend-only.
- Placing a key in the same YAML file as `app.title` does not automatically make it public data.

### 3.1. Common Configuration Classification

| Group | Examples | Where Used | Needs to Reach Browser? |
| --- | --- | --- | --- |
| Portal info | `app.title`, `app.baseUrl` | Frontend and some backend components | Usually yes |
| Backend API address | `backend.baseUrl` | Frontend to call APIs | Can be frontend-visible per schema |
| Listen address | `backend.listen.port`, host | Backend | No |
| Database | `backend.database.*` | Backend | No |
| SCM credentials | `integrations.github.token` | Backend plugins/integrations | No |
| OAuth client secret | `auth.providers.*.clientSecret` | Backend auth flow | No |
| OAuth client ID or provider metadata | Some `auth.providers.*` fields | May be used by frontend and backend | Only per schema and published config |
| Plugin config | `catalog.*`, `scaffolder.*`, `techdocs.*` | Depends on plugin | Inspect schema for each field |

Do not classify solely from key names. Run the following command at the Backstage app root to generate config documentation for your exact set of installed packages/plugins:

```bash
yarn backstage-cli config:docs
```

The generated docs show which keys exist, their data types, whether they are required or optional, and whether they are needed on the frontend.

### 3.2. Example Shared and Server Configuration

Illustrative `app-config.yaml`:

```yaml
app:
  title: DEVOPS Backstage
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}

backend:
  baseUrl: ${BACKEND_BASE_URL:-http://localhost:7007}
  listen:
    port: 7007
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      user: ${POSTGRES_USER}
      password:
        $env: POSTGRES_PASSWORD

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

This is an example illustrating configuration separation, not a complete production config set. Database settings, Git integration, and required keys depend on your project version's plugins and schemas.

- `app.title` and `app.baseUrl` are portal details that may be needed on the frontend.
- `backend.baseUrl` is commonly used by the frontend to locate APIs; verify visibility in your installed version's schema.
- `backend.listen` and database connections serve the backend process.
- `POSTGRES_PASSWORD` and `GITHUB_TOKEN` are sensitive data, processed only by the backend.
- Environment variable substitution uses `$` with the variable name in braces; `$env` reads an environment variable's contents via Backstage's include mechanism.

**Never put real credentials into committed files.** The example above lists only variable names; actual secrets must be supplied from a secret manager, Kubernetes Secret, or appropriate secret management system.

## 4. Configuration Sources and Precedence Order

Backstage can merge multiple configuration files. Knowing the exact precedence order prevents situations where local works yet staging or production reads the wrong values.

### 4.1. Common Configuration Files

| File | Purpose |
| --- | --- |
| `app-config.yaml` | Default/shared configuration |
| `app-config.local.yaml` | Local overrides, usually in `.gitignore` in scaffolds |
| `app-config.development.yaml` | Development environment config if used by the project |
| `app-config.staging.yaml` | Staging environment config |
| `app-config.production.yaml` | Production environment config |
| `app-config.production.local.yaml` | Local overrides for a production context if process permits |

Creating all of these files is not mandatory. Add only environments your deployment workflow actually uses and keep naming conventions consistent.

### 4.2. Selecting Files with BACKSTAGE_ENV

Static Configuration docs describe the `BACKSTAGE_ENV` variable for layering environment files. Example:

```bash
BACKSTAGE_ENV=e2e-test,production
```

In the documented order, the system looks for:

1. `app-config.yaml`
2. `app-config.e2e-test.yaml`
3. `app-config.production.yaml`
4. `app-config.local.yaml`
5. `app-config.e2e-test.local.yaml`
6. `app-config.production.local.yaml`

Environment files are loaded before local files; local files have higher precedence. For production environments, ensure uncontrolled local overrides are never accidentally loaded.

### 4.3. Selecting Files with --config

Multiple files can be specified via `--config` flags:

```bash
yarn start \
  --config app-config.yaml \
  --config app-config.staging.yaml
```

Important note: **when any `--config` flag is passed, default files are not loaded automatically**. Therefore, if shared configuration is needed, explicitly include `app-config.yaml` in the list.

Files are merged in precedence order: a file passed later takes higher precedence than one passed earlier. Objects deep-merge; primitives and arrays are replaced in full; `null` signifies no configured value rather than falling back to an older value.

### 4.4. Overriding with APP_CONFIG_

A key can be overridden using an environment variable prefixed with `APP_CONFIG_`. Example:

```bash
APP_CONFIG_app_baseUrl=https://backstage.staging.example.com
```

The key path after the prefix uses `_` in place of hierarchy dots. Values are parsed as JSON; if unparseable as JSON, they are treated as strings. If you need to pass the string `"false"` instead of boolean `false`, add appropriate quotes so the value parses accurately.

General precedence order:

1. `APP_CONFIG_` environment variables have the highest precedence.
2. Files specified via `--config`, where later files override earlier files.
3. If `--config` is omitted, `app-config.local.yaml` takes precedence over `app-config.yaml`.

Use configuration files for large groups of settings, and use environment variables to inject per-environment settings or sensitive values into deployments. Do not create hundreds of `APP_CONFIG_` variables when a structured config file would be easier to manage.

## 5. Reading Secrets and Dynamic Data at Startup

Backstage supports several ways to load data from environment variables or files via include keys starting with `$`.

### 5.1. Environment Variable Substitution

```yaml
backend:
  baseUrl: ${BACKEND_BASE_URL}
```

Default values can be provided:

```yaml
app:
  baseUrl: ${APP_BASE_URL:-http://localhost:3000}
```

If no default is supplied and a required environment variable does not exist, the config value may become `undefined`, preventing the app from starting or causing errors when plugins read the key.

### 5.2. Env Include

```yaml
integrations:
  github:
    - host: github.com
      token:
        $env: GITHUB_TOKEN
```

This reads an environment variable's value into config. For actual GitHub configuration, verify data types against the installed integration's schema; the example above only illustrates include syntax.

### 5.3. File Includes and Including Configuration Files

You can read the contents of a file:

```yaml
backend:
  examplePlugin:
    privateKey:
      $file: ./secrets/plugin-private-key.pem
```

Or load another YAML/JSON file:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app.yaml
```

File paths are resolved relative to the source configuration file. Secret files must be mounted or supplied by a secret manager into the container at deploy time, with least-privilege read permissions and excluded from public artifacts.

### 5.4. When Is Configuration Resolved?

Includes such as `$env` and `$file` are resolved **when configuration is loaded at startup**. Modifying environment variables or secret files while the process is running does not make Backstage automatically re-read those include values.

Therefore:

- Updating a secret in a secret manager generally requires a rollout/restart so the application loads the new value.
- Do not assume a plugin picks up new values merely because a Kubernetes Secret changed.
- Changing config without restarting requires a dedicated, purpose-built runtime/config service mechanism; do not confuse that with the default config loader.

## 6. Configuration by Packaging Approach

### 6.1. A Single Backend Image Serving Both Frontend and Backend

This is the common deployment pattern. Pipelines build the backend bundle and package it together with the required `app-config*.yaml` files inside the container. At container startup, the command can explicitly specify config files:

```dockerfile
CMD ["node", "packages/backend", "--config", "app-config.yaml", "--config", "app-config.production.yaml"]
```

Paths above are relative to the container's working directory. Actual filenames and structure must match the Dockerfile and image working directory.

Example supplying overrides at deploy time:

```yaml
env:
  - name: APP_CONFIG_app_baseUrl
    value: https://backstage.example.com
  - name: POSTGRES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: backstage-database
        key: password
  - name: GITHUB_TOKEN
    valueFrom:
      secretKeyRef:
        name: backstage-github
        key: token
```

In this Kubernetes example:

- `APP_CONFIG_app_baseUrl` overrides the portal URL.
- `POSTGRES_PASSWORD` and `GITHUB_TOKEN` come from Secrets.
- Secrets are read by the backend when loading configuration.
- The frontend is served by the app backend and receives frontend-visible config via runtime injection.

When the same image is used across environments, keep the image digest identical and vary configuration/secrets per deployment. This allows a build to be tested before promotion to production.

### 6.2. Separated Frontend Bundle

For a frontend served via static hosting:

1. Select the proper frontend config for the environment being built.
2. Build `packages/app` into static assets.
3. Package the output directory into NGINX or a static host.
4. Deploy the backend separately, loading backend config and secrets at startup.
5. Verify the API URL used by the frontend bundle points to the environment's backend.

If using an NGINX image/entrypoint that supports injecting config via environment variables, test that exact entrypoint and image config format. If uploading a static bundle to a pure CDN with no entrypoint, build with the right config or implement a controlled runtime config mechanism.

**Never pass backend secrets into frontend build variables.** Values embedded in JavaScript or HTML can be downloaded and read by users. The frontend receives only public UI info and API addresses; the backend retains integration tokens, private keys, passwords, and access credentials.

### 6.3. Decision Table for Where to Supply Values

| Value | Backend-Served Frontend | Separated Static Frontend |
| --- | --- | --- |
| `app.title` | Backend startup config, injected for frontend by app backend | Supplied to frontend at build time or via hosting injection |
| `app.baseUrl` | Backend startup config used by frontend | Must match portal URL in bundle/runtime host |
| `backend.baseUrl` | Config injected so frontend knows API address | Must match backend URL in bundle/runtime host |
| Database host/password | Backend startup | Backend startup |
| GitHub/SCM token | Backend startup from secret | Backend startup from secret |
| OAuth client secret | Backend/auth startup | Backend/auth startup |
| UI-only feature flags | Frontend-visible config per schema | Build-time or static host runtime config |
| Plugin backend endpoint/credentials | Backend startup | Backend startup |

## 7. Build Pipelines and Deployment Pipelines

Distinguish the **artifact-building pipeline** from the **artifact-deploying pipeline**. When runtime configuration is managed cleanly, the build pipeline does not need production secrets.

### 7.1. Build Pipeline

Typical steps:

```mermaid
flowchart LR
    SRC[Source code + lockfile] --> DEP[Install dependencies]
    DEP --> CHECK[Lint / type check / tests]
    CHECK --> CFG[Validate config schema]
    CFG --> BUILD[Build packages / backend bundle]
    BUILD --> IMAGE[Create immutable Docker image]
    IMAGE --> REG[Publish image by tag and digest]
```

Commands commonly used in CI, depending on repository scripts and version:

```bash
yarn install --immutable
yarn tsc:full
yarn backstage-cli repo lint
yarn backstage-cli repo test
yarn build:all
```

Not every project has these exact scripts; inspect `package.json` and existing CI before using them.

### 7.2. Configuration Validation

Validate config schemas with:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

- `--strict` requires structure to match schemas of packages/plugins.
- `--lax` permits unresolved environment variables in CI, useful when CI lacks production secrets.
- Pass every file you want validated; the command does not automatically include other config files by default.

Validate configs for each environment while keeping secrets out of logs. Schema validation does not prove external endpoints are reachable or credentials are valid; those require proper integration tests.

### 7.3. Deploy Pipeline

With the backend serving the frontend, the deployment flow can be:

```mermaid
flowchart TD
    IMAGE[Tested image] --> STAGE[Deploy staging]
    STAGE --> STCFG[Staging Config + Secrets]
    STCFG --> SMOKE[Smoke test: URL, DB, auth, Catalog]
    SMOKE --> APPROVE[Promotion]
    APPROVE --> PROD[Deploy same image digest to production]
    PROD --> PCFG[Production Config + Secrets]
    PCFG --> VERIFY[Verify health and plugin integrations]
```

Key practices:

- Use the exact same image digest between staging and production unless there is a reason to rebuild.
- Configuration and secrets are supplied by the deployment environment.
- Configuration changes must have reviews, history, and rollback capability.
- Health checks should verify both the backend and critical dependencies.
- When secrets change, rollout/restart processes so the config loader reloads them.

With static frontend bundles containing build-time config, promotions must ship the environment's matching bundle or a tested runtime injection mechanism. Never promote a staging bundle to production merely because the backend image promoted cleanly.

## 8. Impact on DEVOPS_BACKSTAGE Capabilities

Portal configuration directly affects core use cases:

| Capability | Typically Related Config | When Required |
| --- | --- | --- |
| Software Catalog | `catalog.locations`, processors/providers, database, backend URL | Backend startup; some API addresses must be frontend-visible |
| Ownership metadata | Entity sources, identity providers, group mappings, catalog rules | Backend startup and data sync |
| Software Templates | `scaffolder`, actions, Git integrations, credentials, permissions | Backend startup; template metadata loaded per plugin mechanism |
| TechDocs | `techdocs`, builder/publisher, storage, docs sources | Backend startup; frontend receives needed addresses/routes |
| CI/CD plugins | API base URL, credentials, timeouts, Component→pipeline mappings | Backend startup; UI receives public API routes |
| SSO/Identity | Provider IDs, callback URLs, client ID/secret, session config | Backend startup and frontend-visible provider metadata per schema |
| Portal deployment | `app.baseUrl`, `backend.baseUrl`, CORS, listen, database | Backend startup; frontend per packaging mode |

### 8.1. Example: GitHub Integration for Catalog and Scaffolder

Suppose the portal needs to read metadata from GitHub and let users create repositories via Software Templates.

- Portal URL and backend URL must match actual ingress/DNS.
- GitHub integration tokens or GitHub App private keys must stay in backend config.
- If using a GitHub App, App ID, client ID, client secret, private key, and webhook secret must be supplied per each plugin's requirements.
- OAuth callback URLs must point to the environment's hostname and be declared in provider config.
- Scaffolder actions must only be allowed to create repositories within approved organizations/projects.
- Never expose tokens in frontend config, HTML, source maps, or logs.

If staging works yet production fails to import entities, check secrets, host integrations, GitHub App permissions, Catalog location settings, and backend network egress. Rebuilding the frontend usually will not fix a backend credential issue.

### 8.2. Example: TechDocs

For TechDocs, builder/publisher and storage settings are backend concerns. The frontend needs to display paths and call documentation-serving APIs per config. When changing storage environments, distinguish what belongs to backend runtime versus frontend-visible config; never bake storage credentials into bundles.

## 9. Security When Managing Build Config and Runtime Config

### 9.1. Do Not Turn Frontend Config into a Secret Store

Any value sent to the browser can be inspected via the network panel, JavaScript bundle, HTML, or runtime payload. Therefore:

- Never put GitHub tokens, database passwords, private keys, or OAuth client secrets into frontend-visible fields.
- Never use `REACT_APP_*`, `VITE_*`, or similar build variables to embed secrets into frontend bundles.
- Never treat JavaScript minification/obfuscation as a security measure.
- Inspect source maps, build logs, and artifacts to confirm no credentials are present.

### 9.2. Restricting Frontend-Visible Configuration

Backstage uses config schemas to decide which keys may be used on the frontend. If the app has a public entry point for unauthenticated users, `app.publicConfig.allowedConfig` and `allowedExtensions` can restrict what gets injected into the public entry point where supported.

Illustrative configuration example:

```yaml
app:
  publicConfig:
    allowedConfig:
      - app.title
      - backend.baseUrl
      - auth.environment
      - auth.providers
    allowedExtensions:
      - sign-in-page:app
```

This allowlist governs config/extensions sent on the public entry point; it does not replace backend authorization and does not make sensitive configuration safe. Review extensions/templates that render configuration values into HTML.

Do not combine `app.publicConfig` with `app.disableConfigInjection: true`; the two mechanisms serve different purposes.

### 9.3. Secret Managers and Least Privilege

For production:

- Store secrets in Kubernetes Secrets, Vault, or an organization-approved secret manager.
- Grant secret read access per required service account and namespace.
- Separate credentials by environment; never share staging and production tokens unless intentionally approved.
- Establish rotation, revocation, and credential audit procedures.
- Restrict logs so request headers, tokens, private keys, or connection strings with passwords are never written.
- Do not mount an entire secret directory to every plugin if only one plugin needs a subset.

## 10. Diagnosing Issues Related to Configuration Timing

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Backend fails to start after deploy | Missing env var, config file not copied, schema mismatch | Check `--config` command, mounted files, env names, and `config:check` |
| Backend reads old value after Secret update | Config includes are resolved at startup | Confirm Secret updated and rollout/restart the right process |
| Frontend calls staging API in production | Static bundle embedded staging `backend.baseUrl` | Check config used at build time or hosting injection mechanism |
| Works locally, fails in Docker | Different working directory, file not copied, env not passed to container | Check Dockerfile, `CMD`, config paths, and container env |
| Adding `--config` loses shared config | Default files do not auto-load when flag is present | Explicitly list `app-config.yaml` and all override files |
| Values do not override as expected | Wrong file/env variable order | Check `APP_CONFIG_` and loaded file order |
| Frontend misses config key | Schema marks it backend-only or key not declared frontend-visible | Run `config:docs`, check plugin schema and app config |
| Secret appears in bundle or browser | Secret mistakenly put in frontend-visible/build-time config | Remove from frontend, move to backend secret config, rotate exposed secret |
| `app.publicConfig` does not filter as expected | Legacy webpack build or runtime injection disabled | Verify build system, `app.disableConfigInjection`, and app backend setup |
| Changes to `app-config.production.yaml` have no effect | Container command does not load that file or file wasn't copied | Check `CMD`, relative paths, and files inside image |

When investigating, trace in order: **which artifact is running → how the frontend is served → which config files are loaded → which environment variables are supplied → whether keys are frontend-visible → whether the process restarted**.

## 11. Hands-On Exercise: One Artifact, Two Environments

**Scenario:** The platform team has built a Backstage portal with Software Catalog, TechDocs, Software Templates, and a CI status plugin. The team wants to deploy to staging and production. The backend connects to PostgreSQL, a GitHub App, and an internal CI system.

**Tasks:**

1. Draw the current packaging diagram: does the backend serve the frontend, or is the frontend hosted separately? Indicate whether `plugin-app-backend` is registered.
2. Classify the following values as frontend-visible, backend-only, or requiring schema verification: `app.title`, `app.baseUrl`, `backend.baseUrl`, PostgreSQL password, GitHub token, OAuth client ID, OAuth client secret, CI API token.
3. Design `app-config.yaml` with shared values and `app-config.production.yaml` with production overrides; use environment variable placeholders for secrets.
4. Indicate which variables should come from the deployment environment and which can live in Git-managed config files.
5. Write the backend startup command specifying config files; explain precedence when passing multiple `--config` flags.
6. Describe a CI pipeline that validates config schemas without production secrets; propose post-deploy smoke tests verifying Catalog, TechDocs, Templates, and the CI plugin.
7. Suppose the frontend is split onto a CDN: identify values needed at build time and how to prevent baking staging URLs into production.
8. Explain what happens when a GitHub secret is rotated while the backend is running and how to ensure the process loads the new secret.

Documentation template:

```markdown
# Configuration and packaging decision

- Packaging mode: ...
- Frontend served by: ...
- Runtime config injection: enabled / disabled / not applicable
- Backend startup command: ...

| Config key | Scope | Source | Loaded at | Secret? |
| --- | --- | --- | --- | --- |
| app.baseUrl | ... | ... | ... | ... |
| backend.baseUrl | ... | ... | ... | ... |
| backend.database.connection.password | ... | ... | ... | ... |
| integrations.github.token | ... | ... | ... | ... |

Staging:
- Artifact/image digest: ...
- Config files: ...
- Environment variables / secret references: ...

Production:
- Artifact/image digest: ...
- Config files: ...
- Environment variables / secret references: ...

Validation:
- Schema check: ...
- Smoke test: ...
- Rollback plan: ...
- Frontend bundle inspected for secrets: ...
```

### Self-Assessment Criteria

- Can explain why a backend-served frontend can use runtime injection, whereas a separated static frontend needs build-time config or an alternative hosting mechanism.
- Can distinguish backend-only config from frontend-visible config using schemas.
- Understands file load order and environment variable precedence.
- Can explain how restarts/rollouts pick up new secret values.
- Can promote the same image across staging and production without baking secrets into artifacts.
- Has a post-deploy config check and smoke test plan.

## 12. Connecting to Next Topics

Once you understand configuration timing, you can safely design **DEVOPS_BACKSTAGE** integrations. Software Catalog needs proper entity sources and databases; ownership metadata depends on identity/group mapping; Software Templates require permissions and credentials to provision resources; TechDocs needs builders/publishers/storage; DevOps plugins need endpoints and secrets for target systems.

Every configuration key should have an owner, schema, visibility scope, provisioning source, target environments, and validation method. When these properties are clear, platform teams can change deployment environments without leaking secrets or accidentally connecting to the wrong system.

## References

The official links below describe Backstage configuration and packaging. Verify against your repository's actual CLI version, frontend build system, and deployment templates:

- [Static Configuration in Backstage](https://backstage.io/docs/conf/): default config files, `BACKSTAGE_ENV`, config schemas, and reading config.
- [Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): `APP_CONFIG_`, merge order, `--config`, `$env`, `$file`, `$include`, frontend-visible config, and public config.
- [Building a Docker Image](https://backstage.io/docs/deployment/docker/): building backend bundles, Docker images, runtime commands, and separated frontend options.
- [Scaling your deployment](https://backstage.io/docs/next/golden-path/deployment/scaling/): default backend-served frontend and config requirements when separating the frontend.
- [Setting up CI](https://backstage.io/docs/getting-started/ci/): build checks, tests, and `backstage-cli config:check`.
- [Build System](https://backstage.io/docs/tooling/cli/build-system/): package roles and frontend/backend build workflows.
