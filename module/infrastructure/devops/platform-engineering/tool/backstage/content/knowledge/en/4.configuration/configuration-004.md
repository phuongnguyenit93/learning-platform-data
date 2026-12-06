# Distinguishing Frontend, Backend, and Sensitive Configuration Fields

## Learning Objectives

After this lesson in the **Configuration** chapter, you will be able to:

1. Distinguish configuration intended for the Backstage UI, configuration used only on the backend, and secret data.
2. Organize configuration per environment using `app-config.yaml`, additional configuration files, and environment variables.
3. Identify which values are permitted to be sent down to the browser and which values must remain on the backend or in a secret manager.
4. Configure examples for application URL, backend, database, and Git integration without exposing credentials.
5. Validate configuration, manage secret lifecycles, and troubleshoot errors when deploying the portal.

The **DEVOPS_BACKSTAGE** module builds a developer portal with Backstage, combining the Software Catalog, ownership metadata, Software Templates, TechDocs, and DevOps plugins. Configuration is a critical boundary between user experience and the underlying execution systems. A value placed in the wrong scope can break the UI, cause backend connections to fail, or leak credentials for Git, databases, and infrastructure platforms.

## 1. Three Configuration Groups to Distinguish

In Backstage, configuration should be classified by **where it is used** and **sensitivity level**. These two questions are related but not identical: a value can be used only by the backend and also be a secret; another value can be backend-only without being a secret.

| Group | Where Used | Examples | Rule |
| --- | --- | --- | --- |
| **Frontend configuration** | UI running in the browser | Portal name, application URL, public display settings, non-sensitive feature flags | Users can view via the browser; must not contain secrets |
| **Backend configuration** | Backend process and server-side plugins | Port, database pool, catalog providers, internal system addresses, timeouts | Only backend needs access; do not expose if frontend does not need it |
| **Secret configuration** | Backend or authorized execution processes | Git tokens, OAuth client secrets, database passwords, signing keys | Supplied via secret store/environment variables; restrict readers, never log, and never send to the browser |

You can visualize the boundary as follows:

```mermaid
flowchart TB
  CFG["app-config.yaml + deployment config sources"]
  CFG --> VIS["Schema and visibility check"]
  VIS --> FE["Frontend config"]
  VIS --> BE["Backend config"]
  VIS --> SEC["Secret values"]
  FE --> BROWSER["User browser"]
  BE --> SERVER["Backstage backend"]
  SEC --> SERVER
  SERVER --> EXT["Git / IdP / Database / CI/CD / Cloud"]
  BROWSER -. "API via backend" .-> SERVER
```

The frontend runs on the user's machine. Therefore, every value sent to the frontend must be considered **public to anyone who can access the portal**, even if that value was written in an internal configuration file. Naming a key `private`, `internal`, or `token` does not automatically make it secret.

The backend is the right place to hold credentials and call external systems. The frontend should call protected Backstage or plugin backend APIs; the backend performs authentication, authorization checks, and calls target services using managed credentials.

## 2. Backstage Configuration Structure

A Backstage application typically has an `app-config.yaml` file in the application root directory. This file contains structured configuration groups such as `app`, `backend`, `integrations`, `auth`, `catalog`, `scaffolder`, `techdocs`, and other plugins.

Abbreviated example:

```yaml
app:
  title: Developer Portal
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  listen:
    port: 7007
  cors:
    origin: ${APP_BASE_URL}
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true

catalog:
  rules:
    - allow: [Component, API, System, Domain, Resource, Location]

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

This is a skeletal example to explain configuration groups. A real application needs complete configuration tailored to its Backstage version, installed plugins, and deployment environment. `APP_BASE_URL`, `BACKEND_BASE_URL`, and `GITHUB_TOKEN` must be supplied from the runtime environment; never put real tokens into committed files.

### Roles of Common Groups

| Group | Common Responsibilities | Scope to Control |
| --- | --- | --- |
| `app` | Title, URL, and UI settings | Frontend-visible if sent to the browser |
| `backend` | URL, listen, CORS, database, auth backend, and server runtime | Backend |
| `integrations` | Connections to GitHub/GitLab and source providers | Tokens are secrets; hosts and routing info may be non-sensitive |
| `auth` | Sign-in providers, client ID, callbacks, and secrets | Client secrets/keys must stay on the backend |
| `catalog` | Providers, locations, rules, and entity processing | Backend; some resulting data is displayed via Catalog API |
| `scaffolder` | Template locations, actions, and resource creation integrations | Backend; credentials and impactful actions must be protected |
| `techdocs` | Builder, generator, publisher, and storage | Backend; storage credentials are secrets |
| `proxy` | API routing from frontend through backend | Backend; authentication and headers must be controlled |

The group name does not automatically determine the sensitivity of every child field. Check the configuration/plugin schema and how Backstage distributes config to the frontend to know whether a value is exposed.

## 3. Frontend Configuration: Only Ship What the Browser Needs

Frontend configuration serves UI decisions that the browser needs to know. For example:

- Portal name and branding details.
- Public frontend URL and necessary navigation URLs.
- Non-sensitive UI settings or feature flags.
- Display information about an integration, if users need it and the value grants no access privileges.

Example:

```yaml
app:
  title: My Developer Portal
  baseUrl: https://portal.example.com
```

`app.title` helps the UI display the portal name; `app.baseUrl` serves as the application's base URL. Neither value is authentication credential material.

**Do not put the following values into frontend configuration:**

- Git personal access tokens or deploy keys.
- OAuth `clientSecret`, signing keys, or private keys.
- Database passwords, cloud credentials, and Kubernetes tokens.
- Tokens that can call internal APIs with service account privileges.
- Connection strings containing usernames/passwords or secret query strings.

There is no way to hide secrets inside JavaScript bundles, requests, responses, or browser storage from users authorized to open the portal. Minification, Base64 encoding, or variable renaming are not security controls.

### How Does the Frontend Call APIs?

When a page needs pipeline status, the flow should be:

1. The frontend sends a request to a Backstage backend API.
2. The backend identifies the user's identity and checks appropriate permissions.
3. The backend retrieves credentials from secret configuration or a secret manager.
4. The backend calls the CI/CD API with least privilege.
5. The backend returns filtered data to the user.

```mermaid
sequenceDiagram
  actor User as User
  participant FE as Backstage Frontend
  participant BE as Plugin Backend
  participant CI as CI/CD API
  User->>FE: Open service page
  FE->>BE: GET /api/pipeline/status
  BE->>BE: Authenticate identity and check permissions
  BE->>CI: Request with server-side token
  CI-->>BE: Pipeline status
  BE-->>FE: Filtered data
  FE-->>User: Display status
```

The frontend never receives the CI/CD token. If the request lacks sufficient permissions, the backend returns an appropriate error rather than relying on hiding UI components.

## 4. Backend Configuration: Settings for the Server Process

Backend configuration controls how Backstage starts, stores data, authenticates requests, and integrates with external systems.

Database configuration example:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage
```

The `POSTGRES_*` variables are supplied when the backend starts. The password is a secret; the host, port, username, and database name should also be scoped per environment and internal policy, even though they are not always secrets in the credential sense.

The backend also needs accurate URLs to construct callbacks, handle CORS, and serve requests. Example:

```yaml
backend:
  baseUrl: https://api.portal.example.com
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

`backend.baseUrl` must reflect the address clients actually use to call the backend. `cors.origin` should be restricted to the exact frontend origin; avoid wildcards when credentials are enabled. When deployed behind a reverse proxy or ingress, align external URLs, TLS termination, and trusted proxy headers.

Backend configuration can contain both non-secret values and secrets. Never assume the entire `backend` branch is either sensitive or safe to expose; rely on the schema and visibility of each individual field.

## 5. Secret Configuration: Managing Secrets Across Their Lifecycle

A secret is a value that unauthorized parties must not read, yet the process needs to authenticate or sign data. Examples:

| Secret | Where Used | Risk if Exposed |
| --- | --- | --- |
| `GITHUB_TOKEN` | Git integration, Scaffolder actions | Read/write repositories per token scope |
| OAuth `clientSecret` | Backend auth provider | Impersonate client or compromise auth flow |
| `POSTGRES_PASSWORD` | Database connection | Read/modify portal data |
| `BACKEND_SECRET` or signing key | Signing/verifying tokens or sessions per config | Forge or compromise session trust |
| Cloud/service credentials | Plugins or resource-provisioning workflows | Access resources beyond intended scope |
| Storage credentials | TechDocs publisher or object storage | Read or overwrite documentation contents |

### Where Should Secrets Be Stored?

In local development, you can use environment variables loaded from a `.env` file outside Git or your developer machine's secret management mechanism. In staging/production, prefer a secret manager or the deployment platform's secret mechanism, such as properly protected Kubernetes Secrets, a cloud secret manager, or your organization's vault system.

Configuration files reference only variable names:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Real values are injected when running the backend, such as via container environment variables or secret volumes depending on deployment. Never commit real tokens into `app-config.yaml`, `.env`, Docker images, public manifests, or example files.

### Using Configuration Visibility

Backstage provides **configuration visibility** to restrict which configuration is distributed to the frontend, backend, or treated as a secret. When declaring configuration, mark the scope explicitly using the syntax supported by your `@backstage/config`/config loader version and corresponding schema:

- `frontend`: field may be used by the frontend and is therefore treated as public to portal users.
- `backend`: field is needed only on the backend.
- `secret`: sensitive value that must not be sent down to the frontend.

Do not rely on key location or plugin name to infer visibility. Inspect the config schema and the actual frontend configuration output. A backend-only field does not automatically become a secret; a secret value must still be kept secure in provisioning systems and logs.

## 6. Environment Variables and Multiple Configuration Layers

Backstage can load multiple configuration files and merge them in precedence order. Common approach:

```text
app-config.yaml             Default configuration, committable
app-config.local.yaml       Overrides for local development
app-config.production.yaml  Overrides for production
Environment variables       Environment-dependent values / secrets
```

At startup, multiple files can be passed with `--config` options of the Backstage CLI command. Files loaded later can override earlier values according to configuration merge rules. Verify the actual load order and merge behavior of your launch command, especially for arrays of providers, rules, or integrations.

Example:

```bash
yarn backstage-cli config:check --config app-config.yaml
yarn backstage-cli config:check --config app-config.yaml --config app-config.local.yaml
```

These are configuration check commands; in a monorepo or another workspace, run them from the Backstage application directory using the project's exact CLI/scripts.

### Environment-Specific Configuration Example

`app-config.yaml`:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

backend:
  baseUrl: http://localhost:7007
  listen:
    port: 7007
```

`app-config.production.yaml`:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://api.portal.example.com
  cors:
    origin: https://portal.example.com
```

When deploying to production, supply secrets via the environment:

```text
APP_BASE_URL=https://portal.example.com
BACKEND_BASE_URL=https://api.portal.example.com
GITHUB_TOKEN=<provisioned from secret manager>
POSTGRES_PASSWORD=<provisioned from secret manager>
```

Lines with `<...>` only describe the provisioning source, not literal usable values. Avoid recording secrets in shell history, pipeline logs, or diagnostic output.

### Variable Substitution Rules

Configuration values can reference environment variables using the syntax supported by the config loader, such as `${GITHUB_TOKEN}`. When a required variable does not exist, config loading/validation should fail clearly to avoid running with empty or invalid credentials. For production secrets, do not set weak default values just so the application starts.

Do not use one configuration file containing production tokens across local, CI, and production. Each environment should have its own identity, permissions, endpoints, and secrets; test tokens should also have least-privilege scopes.

## 7. Examples: Sign-In and Git Integration Configuration

### OAuth Sign-In

An OAuth provider typically needs a client ID, client secret, and callback URL. The client ID is usually a public identifier of the OAuth app; **the client secret must stay on the backend**.

Conceptual example:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
```

Provider names, structure, and required fields depend on the installed auth plugin. Configure the callback URL to match the URL registered with the OAuth provider, use HTTPS in production, and configure the organization's proper sign-in resolver/identity mapping mechanism.

Do not confuse `clientId` with `clientSecret`: the client ID may appear in browser-side OAuth flows depending on app type, whereas the client secret must never be sent to the frontend. Never put signing keys, session keys, or private keys into committed files.

### GitHub Integration

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

The Git token allows the backend to access GitHub on behalf of the integration. Make sure to:

- Grant only the scopes or repository permissions actually needed.
- Prefer app/organization-level credentials that support revocation and rotation.
- Separate tokens for Catalog discovery, Scaffolder publishing, and operational tasks if permissions differ.
- Monitor expiration dates, rate limits, and authentication failures.
- Never print tokens into logs, task output, or error messages.

A backend token with repository write permissions should not be used directly by the frontend. Scaffolder must verify the task runner, allowed templates/actions, and repository scope before using credentials.

## 8. Plugin Configuration and Data Exposure Risks

Each plugin has its own schema. For example, Catalog needs entity sources and providers; TechDocs needs a builder/publisher; Scaffolder needs actions and SCM integrations; CI/CD plugins need endpoints and credentials. Do not copy another plugin's configuration simply because field names look similar.

| Component | Common Configuration Values | Security Notes |
| --- | --- | --- |
| Software Catalog | Git locations, entity providers, refresh interval | Restrict allowed ingestion sources; avoid trusting arbitrary user-supplied locations |
| Scaffolder | Template locations, actions, SCM integration | Actions can create resources; validate permissions, inputs, and logs |
| TechDocs | Builder, publisher, storage | Protect object storage write credentials and internal documentation content |
| Auth | Providers, client ID/secret, callbacks | Keep secrets on backend; verify redirects/callbacks and identity resolvers |
| Proxy | Target APIs, headers, tokens | Avoid creating an open proxy to arbitrary hosts; filter headers and restrict targets |
| CI/CD plugin | Base URL, project mapping, token | Least-privilege credentials; backend enforces caller permissions |

In particular, proxy configuration must restrict target hosts and paths to avoid turning the backend into an arbitrary entry point into the internal network. Catalog locations and Scaffolder templates also require trust rules: ingested sources and executed actions can impact the entire organization.

## 9. Validating Configuration Before Deployment

A solid validation workflow should include:

1. **Syntax and schema validation:** run `config:check` with the exact set of configuration files used at deployment.
2. **Environment variable check:** confirm every required variable is present and non-empty; never print secret values during checks.
3. **Visibility check:** verify frontend config contains only public fields; secrets and backend-only fields do not appear in frontend config responses or bundles.
4. **Connectivity check:** confirm the backend connects to the database, Git, IdP, and storage using the target environment's credentials.
5. **Permission check:** regular users cannot run admin actions; integration tokens have only required permissions.
6. **URL and TLS check:** frontend base URL, backend base URL, callbacks, CORS, and proxies match the deployment domain.
7. **Log check:** error logs do not contain passwords, tokens, authorization headers, or sensitive payloads.

Example validation commands:

```bash
# Run in the Backstage application directory
yarn backstage-cli config:check --config app-config.yaml

# Validate with the production layer added
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.production.yaml
```

`config:check` validates configuration against available schemas; it does not replace connectivity checks, permission testing, secret leak audits, or plugin business-logic verification. Custom plugins must declare appropriate schemas to receive full validation.

### Checking Whether the Frontend Leaks Secrets

In a test environment, inspect the frontend configuration response and browser network requests. Search for known test-form sensitive values or patterns of tokens, passwords, and private keys. Never use real production tokens as search probes.

If a secret is detected in the frontend:

1. Revoke/rotate the exposed secret per the provider's procedure.
2. Remove the value from frontend config and bundles.
3. Move operations requiring the credential to a backend API.
4. Audit logs, caches, build artifacts, and commit history that may have captured the secret.
5. Add automated checks to prevent recurrence.

Simply deleting a secret from the current file does not eliminate copies already committed, built, or distributed.

## 10. Managing the Secret Lifecycle

Every secret needs an owner, purpose, scope, expiration, and revocation procedure. A practical lifecycle includes:

**Provisioning:** create credentials in the source system, bind them to an appropriate service identity, and grant least-privilege permissions.

**Distribution:** deliver secrets to runtime via a secret manager, workload identity, or platform security mechanism. Restrict users and processes with read access.

**Usage:** backend reads secrets only when needed; avoid copying them into logs, task outputs, metric labels, or error messages.

**Rotation:** replace credentials before expiration, update the provisioning source, verify connectivity, and then revoke old credentials.

**Revocation:** when exposure is suspected, personnel leave the team, or an integration is retired, revoke immediately and audit for anomalous activity.

Avoid using a single full-admin token across all plugins. Separating identities per task limits blast radius if an integration malfunctions or a credential leaks.

## 11. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Browser cannot call backend | Wrong `backend.baseUrl`, CORS, or reverse proxy | Inspect network requests, origins, and external URLs |
| OAuth callback fails | Mismatched callback URL, wrong provider config, or invalid secret | Cross-check provider console and secret-redacted auth backend logs |
| Git integration returns 401/403 | Under-scoped, expired token, or wrong host | Verify scopes, repository access, and token rotation |
| Catalog sees no entities | Wrong location/provider or invalid descriptor file | Check backend config, provider status, and entity processing errors |
| Database fails to connect | Missing environment variable, wrong endpoint, or TLS issue | Check variable presence, connectivity, and database settings |
| Frontend cannot read setting | Field marked backend/secret or key misses schema | Check config visibility and config schema |
| Plugin works locally but fails in production | Different config files, secrets, URLs, or network policies | Compare variable names, merged config, and runtime permissions |

When debugging, first determine whether the failure occurs in the browser, Backstage backend, or external system. Read only necessary log sections and always mask credential values. Never enable full-config log dumps in production.

## 12. Hands-On Exercise

**Scenario:** you are deploying Backstage for the Platform Engineering team. The portal uses GitHub to read the Catalog and create repositories via Scaffolder, PostgreSQL for data storage, GitHub OAuth for sign-in, and a TechDocs publisher for documentation storage.

**Requirements:**

1. Classify the following fields into frontend, backend, and secret: `app.title`, `app.baseUrl`, `backend.baseUrl`, `POSTGRES_PASSWORD`, `GITHUB_TOKEN`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, storage credentials.
2. Write a skeletal `app-config.yaml` using environment variables for all credentials; include no real values in the file.
3. Separate production configuration from local using an override config file and environment variables.
4. Describe the request flow for the frontend to display pipeline status without receiving the GitHub token.
5. Propose how to verify config schema, visibility, token permissions, CORS, OAuth callbacks, and logs prior to release.

**Completion criteria:** a reviewer can identify where each field is read, who supplies its value, how secrets are distributed, what the browser sees, and how to revoke credentials in an incident. Sample configurations contain no real secrets and pass schema validation in an application with the corresponding plugins installed.

## 13. Self-Check Questions

1. Why can a value located inside `app-config.yaml` still be exposed to browser users?
2. How does `backend-only` differ from `secret`?
3. Why should a GitHub token be used by the backend rather than the frontend?
4. Do an OAuth client ID and client secret share the same sensitivity level?
5. What does `config:check` verify and what does it not verify?
6. When rotating a secret in a secret manager, how should the new credential be verified and the old credential revoked?

**Hints:** browser-visible means users can read it; backend-only specifies where it is used while secret specifies sensitivity; tokens must stay server-side; client IDs are typically public while client secrets must stay private; schema checks do not verify full connectivity or permissions; rotation must verify the new credential works before revoking the old one.

## References

- [Backstage – Configuration](https://backstage.io/docs/conf/) — overview of application and backend configuration.
- [Backstage – Writing Configuration](https://backstage.io/docs/conf/writing/) — configuration files, environment variables, and configuration organization.
- [Backstage – Configuration Visibility](https://backstage.io/docs/conf/writing/#configuration-visibility) — frontend, backend, and secret scopes.
- [Backstage – Configuration Schema](https://backstage.io/docs/conf/defining/) — declaring and validating configuration schemas.
- [Backstage – Reading Configuration](https://backstage.io/docs/conf/reading/) — reading and using configuration in code.
- [Backstage – Authentication](https://backstage.io/docs/auth/) — configuring authentication and identity.

Examples in this lesson are illustrative configuration templates. Field names, schemas, visibility annotations, and plugin behavior must be verified against the exact Backstage version and packages of your application before deployment.
