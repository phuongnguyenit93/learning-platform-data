# Supplying Production Configuration and Secrets at Startup

## 1. Lesson objective

A Backstage portal typically connects to PostgreSQL, login providers, GitHub/GitLab, CI/CD systems, Kubernetes, cloud providers, and documentation storage. These components require endpoints, client IDs, tokens, passwords, private keys, or webhook secrets. In production deployments, values must be supplied for the right environment, at the right time, and only to processes authorized to use them.

Backstage uses a static YAML-based configuration system. Configuration is assembled from multiple files, environment variables, and file-loaded data. Packages and plugins contribute schemas; the config loader reads configuration at application startup, and plugins retrieve values via the config service. Therefore, production configuration design must account for precedence, schema, visibility, secret sources, container startup, and credential rotation procedures.

This lesson belongs to the **Deployment** chapter of the **DEVOPS_BACKSTAGE** module. The module builds a Developer Portal combining Software Catalog, ownership metadata, Software Templates, and TechDocs into a self-service experience; CI/CD, SCM, authentication, and TechDocs plugins need to connect to real systems when the portal runs in production. After this lesson, you can:

- Distinguish shared configuration, environment-specific configuration, and runtime secrets.
- Organize `app-config.yaml`, `app-config.production.yaml`, and local override files.
- Explain file loading order with `BACKSTAGE_ENV` and `--config`.
- Understand how objects, arrays, `null`, and environment overrides are merged.
- Use `${VAR}`, `$env`, `$file`, and `$include` to load external values.
- Use `APP_CONFIG_` to override specific config keys when needed.
- Declare schemas and visibility so secrets never leak to the frontend.
- Supply database passwords, OAuth client secrets, SCM tokens, and private keys at startup.
- Deploy configuration using Kubernetes Secrets, mounted files, and external secret managers.
- Avoid placing secrets into Docker images, Git, build arguments, or frontend bundles.
- Validate required variables and dependency connectivity before accepting traffic.
- Rotate secrets and restart workloads safely.
- Diagnose missing environment variables, wrong config ordering, secret file issues, and permission errors.

## 2. Production configuration model

### 2.1. Three data groups

Production configuration should be divided into three groups:

| Group | Examples | Where managed |
| --- | --- | --- |
| Shared non-secret configuration | Portal title, public URL, CORS origin, organization name | `app-config.yaml` in source control |
| Environment-specific configuration | Database host, callback URL, publisher bucket, production endpoints | `app-config.production.yaml` or environment overlays |
| Runtime secrets | Database password, OAuth client secret, SCM token, private key | Secret manager, Kubernetes Secret, mounted secret file, or runtime environment |

YAML files in the repository should hold reviewable values that can be shared among developers. Secrets should be stored in a secret management system and injected into the process at deployment time.

Do not treat production config files as secret stores. `app-config.production.yaml` can be committed if it only contains URLs, environment names, and non-sensitive values. If the file contains tokens or private keys, it becomes a secret file and must be governed under the organization's secret policy.

### 2.2. Configuration and secret delivery flow

```mermaid
flowchart TD
    A[Source control: non-secret config] --> D[Container / Backstage process]
    B[Secret manager or platform secret store] --> C[Runtime inject env / mount file]
    C --> D
    D --> E[Backstage config loader]
    E --> F[Merge files and resolve env/file includes]
    F --> G[Validate schema and required values]
    G --> H[Initialize database, auth, and plugins]
    H --> I[Readiness succeeds]
    I --> J[Accept traffic]
```

The deployment process must ensure secrets are present before the process starts. The config loader resolves includes and environment substitutions at startup; changing values in the environment or files afterward does not automatically update the running config object. When rotating secrets, plan a workload restart or rollout so the application loads the new values.

### 2.3. Configuration is not an access control mechanism

Config visibility determines which fields are sent to the frontend. It does not replace IAM, Kubernetes RBAC, database grants, or GitHub App permissions. For example, `integrations.github.token` must stay on the backend; the GitHub token also needs to be scoped to the organizations/repositories required by the plugins.

## 3. Organizing configuration files

### 3.1. Base file

`app-config.yaml` usually holds values shared across environments without secrets:

```yaml
app:
  title: Developer Portal
  baseUrl: http://localhost:3000

organization:
  name: Example Engineering

backend:
  listen:
    host: 0.0.0.0
    port: 7007
```

This file is typically committed alongside the application. In production, `app.baseUrl`, `backend.baseUrl`, CORS origins, and database endpoints can be overridden by the production file or runtime environment.

### 3.2. Environment-specific file

Create `app-config.production.yaml` for values valid only in production:

```yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    methods:
      - GET
      - POST
      - PUT
      - PATCH
      - DELETE
      - OPTIONS
    credentials: true
```

These values illustrate a portal exposed through a single domain and reverse proxy. If the backend uses a separate subdomain or path, set `app.baseUrl`, `backend.baseUrl`, CORS origin, auth callback URL, and ingress routes according to the real architecture. Do not use `localhost` for production public URLs.

### 3.3. Local override file

`app-config.local.yaml` is typically listed in `.gitignore` in the app scaffold. This file is suited for local developer settings such as mock endpoints or credentials used on personal machines.

Do not copy local files into production Docker images. Verify `.dockerignore` excludes `*.local.yaml` and that pipelines do not upload this file as an artifact. Do not use local files to pass secrets between environments or share credentials via chat/repositories.

### 3.4. Selecting files with BACKSTAGE_ENV

You can set `BACKSTAGE_ENV` so the config loader automatically picks environment overlays. For example:

```bash
BACKSTAGE_ENV=production
```

With the `production` environment setting, the system loads the base file followed by the production environment file; corresponding local override files take higher precedence if present. `BACKSTAGE_ENV` also accepts a comma-separated list of environments. For instance, `BACKSTAGE_ENV=e2e-test,production` merges the base file, `app-config.e2e-test.yaml`, `app-config.production.yaml`, and then their respective local files.

Do not set an arbitrary `BACKSTAGE_ENV` without matching files and without verifying the merged result. Missing environment files are typically ignored; the base `app-config.yaml` file is mandatory by default.

### 3.5. Selecting files with --config

You can pass configuration files directly when starting the backend:

```bash
node packages/backend --config app-config.yaml --config app-config.production.yaml
```

Files are loaded in the order passed; later files have higher precedence than earlier ones. **When one or more `--config` flags are passed, default files are no longer loaded automatically.** Therefore, you must explicitly specify the base file if you want to use it alongside the production file.

`--config` paths are resolved relative to the process working directory. If the backend runs from `packages/backend`, paths to files at the repository root must be calculated accordingly. Check the actual command in the Dockerfile, Helm chart, or process manager to avoid using the wrong working directory.

### 3.6. Merge rules

Backstage merges multiple configuration sources using these rules:

- Objects are deep-merged key by key.
- Primitives such as strings, numbers, and booleans are completely replaced by higher-precedence values.
- Arrays are replaced entirely; elements are not concatenated across files.
- `null` represents an unset value and does not fall back to a lower-precedence value.
- `APP_CONFIG_` environment overrides have higher precedence than files.
- For files passed via `--config`, the last file has the highest precedence.

Example base file:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
  locations:
    - type: url
      target: https://github.com/example/platform/blob/main/catalog-info.yaml
```

Production file:

```yaml
catalog:
  rules:
    - allow:
        - Component
        - API
        - Template
```

After merging, production's `catalog.rules` replaces the entire array in the base file. `catalog.locations` is preserved because the two files deep-merge at the object level and production does not declare that key. If you want to retain old array items, list the full set in the higher-precedence file.

## 4. Loading environment variables and secret files

### 4.1. Environment variable substitution

YAML configuration supports `${VAR}` syntax:

```yaml
backend:
  database:
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
```

The environment variable must exist when the config is loaded. If missing, the config value can become `undefined`, and plugins will fail when reading required fields. Do not use substitution for potentially empty values unless the plugin supports that case.

You can declare fallbacks for non-sensitive values:

```yaml
app:
  baseUrl: https://${BACKSTAGE_HOST:-localhost:3000}
```

Do not put default passwords, tokens, or private keys in configuration. Defaults for secrets can cause production to accidentally run with weak or wrong-environment credentials.

### 4.2. Using $env to read environment variables

In addition to substitution, the config loader supports the `$env` include:

```yaml
integrations:
  github:
    - host: github.com
      token:
        $env: GITHUB_TOKEN
```

`$env` reads the full value of an environment variable as a string. This is useful when you want to explicitly show that a field comes from the environment. For simple configs, `${GITHUB_TOKEN}` can also be used.

### 4.3. Using $file for mounted secrets

If a secret manager or orchestrator mounts a private key as a file, you can use `$file` to read the file contents:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: example-client-id
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
          privateKey:
            $file: /var/run/backstage-secrets/github-app-private-key.pem
          webhookSecret: ${GITHUB_WEBHOOK_SECRET}
```

`$file` reads the contents of a text file as a string. Relative paths resolve against the source config file; use absolute paths when secrets are mounted at a stable location inside the container.

Do not copy private keys into the source tree or Docker build context. Grant file read permissions only to the user running Backstage, mount read-only, and never write file contents to logs.

### 4.4. Using $include for separate config files

`$include` loads and parses a JSON/YAML file and inserts the data at the declared position:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: /var/run/backstage-secrets/github-app.yaml
```

This works well when a secret manager provides a structured configuration file. The included file may contain multiple sensitive values; govern the entire file as a secret and control read permissions. The include path must exist inside the container at startup.

### 4.5. Choosing between env and file mount

| Delivery method | Suited for | Points to control |
| --- | --- | --- |
| Environment variable | Short tokens, passwords, client secrets | Process environment, metadata/process read access, and logs |
| Mounted secret file | Private keys, certificates, multi-line configs | File permissions, read-only mounts, paths, and restarts |
| Secret manager SDK/agent | Credentials needing rotation/leases or central auditing | Workload identity, secret permissions, agent availability |
| Runtime config service | Centrally managed configuration | Authentication, integrity, availability, and caching |

The Backstage config loader supports environment and file includes. It does not automatically turn every Vault/KMS/secret manager into a config provider; typically a platform agent, CSI driver, external secrets controller, or entrypoint supplies values into the environment/files before Backstage starts.

## 5. Environment overrides via APP_CONFIG_

### 5.1. Override syntax

You can override a config key using variables prefixed with `APP_CONFIG_`. The part after the prefix is converted into a config path, with underscores converted to dots.

Example:

```bash
APP_CONFIG_app_baseUrl=https://backstage.example.com
APP_CONFIG_backend_listen_port=7007
```

Environment values are parsed as JSON; if unparseable as JSON, they are treated as strings. Therefore, when passing strings that look like booleans/numbers or a JSON string, pay attention to quoting. For instance, the string `"false"` must be passed as a quoted JSON string.

### 5.2. Selective use of APP_CONFIG_

`APP_CONFIG_` has the highest precedence and can override frontend configuration as well. Use it selectively for a few runtime values needed to reuse the same image between staging and production, not as a replacement for YAML configuration.

Do not pass secrets via `APP_CONFIG_` variables if `$env`/`$file` and a secret manager are clearer. If forced to use it, ensure the schema marks the field as `backend` or `secret`, that it is not exposed on the frontend, and that it is not printed in diagnostic outputs.

## 6. Schema and secret visibility

### 6.1. Three visibility levels

Backstage config schemas support these visibility levels:

| Visibility | Where readable? | Examples |
| --- | --- | --- |
| `frontend` | Frontend and backend | Portal title, public base URL |
| `backend` | Backend only; default | Database host, provider endpoint |
| `secret` | Backend only, handled more carefully in certain contexts | Tokens, passwords, private keys |

`secret` is not a secret manager and does not encrypt values at rest. It marks sensitive data so it is not sent to the frontend and can be omitted from certain log contexts.

### 6.2. Declaring a Config interface

Example of an internal package with its own namespace for integration settings. This is only a visibility example; for Backstage's `integrations.github`, use the schema published by `@backstage/integration` and do not redeclare that namespace in another package:

```ts
export interface Config {
  platformIntegrations: {
    githubApp: {
      appId: number;
      clientId: string;

      /** @visibility secret */
      clientSecret: string;

      /** @visibility secret */
      privateKey: string;

      /** @visibility secret */
      webhookSecret?: string;
    };
  };
}
```

For third-party plugins, use the schema published by that package and extend it only if the plugin allows it. Do not create duplicate or conflicting schemas with the package owning the config key.

### 6.3. Setting visibility on the right fields

Mark only leaf fields containing secrets as `secret`. Do not mark an entire object containing data needed by the frontend with `@deepVisibility frontend`.

Example:

```ts
export interface Config {
  app: {
    /** @visibility frontend */
    baseUrl: string;
  };

  ciIntegration: {
    provider: {
      /** @visibility frontend */
      displayName: string;

      /** @visibility secret */
      token: string;
    };
  };
}
```

`displayName` can be displayed in the UI; `token` is used solely on the backend. Validate schemas with `config:check` and inspect frontend config with `config:print --frontend` in a safe environment. Never use `--with-secrets` in CI logs.

### 6.4. Public entry point and frontend configuration

Some apps have a public entry point for unauthenticated users. If you need to restrict config sent to the public entry point, you can configure `app.publicConfig.allowedConfig` and `allowedExtensions` per Backstage documentation. This filters the config payload injected for the public entry point; visibility rules still apply.

Do not treat the public config allow-list as a defense for mislabeled secret visibility. Fix the schema declarations first, then restrict the public entry point. If the frontend is built and served separately, review how frontend config is injected because App Backend is no longer supplying runtime config as in the bundled frontend model.

## 7. Production configuration for PostgreSQL and integrations

### 7.1. Example app-config.production.yaml

The production file can contain endpoints and database names, while passwords are read from the environment:

```yaml
app:
  baseUrl: https://backstage.example.com

backend:
  baseUrl: https://backstage.example.com
  listen:
    host: 0.0.0.0
    port: 7007
  cors:
    origin: https://backstage.example.com
    credentials: true

  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT:-5432}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: backstage

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_AUTH_CLIENT_ID}
        clientSecret: ${GITHUB_AUTH_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
```

This resolver requires a `User` entity in the Catalog with a `github.com/user-id` annotation matching the GitHub user ID. Configuring the client secret only completes the OAuth provider setup; it does not automatically create user identities in the Catalog.

This is a configuration example, not a complete config for every Backstage version. Auth providers, integrations, database SSL, and plugin-specific keys must match the actual packages' schemas. For production PostgreSQL, enable TLS per your database provider's policy and scope the database user to required databases/schemas.

### 7.2. Secrets needed before startup

Before the process starts, the platform must supply at minimum the configured variables:

- `POSTGRES_HOST`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `GITHUB_TOKEN`
- `GITHUB_AUTH_CLIENT_ID` if using GitHub sign-in
- `GITHUB_AUTH_CLIENT_SECRET` if using GitHub sign-in
- `GITHUB_APP_CLIENT_SECRET` and `GITHUB_WEBHOOK_SECRET` if using GitHub App integration
- Client secrets for any active auth providers

Not every variable needs to be a secret. Host and port are usually non-sensitive; passwords and tokens are secrets. Never put dummy credentials in production files just to make the app start.

### 7.3. Validating schemas and configuration before deployment

In CI, you can validate configuration using placeholder environment variables:

```bash
yarn backstage-cli config:check --lax --strict \
  --config app-config.yaml \
  --config app-config.production.yaml
```

`--lax` permits unresolved environment variables in CI, while `--strict` still validates structure against schemas. This step does not prove production secrets have been provisioned or have the right permissions. Deployments must separately verify required variables and connectivity to dependencies.

When running checks in an environment with full secrets available, you can run strict config check without `--lax`. Do not print resolved configs containing secrets into CI artifacts.

## 8. Supplying secrets when running Docker

### 8.1. Do not bake secrets into images

Docker images should contain code, production dependencies, and non-secret configuration. Never place secrets in:

- Dockerfile `ARG` or `ENV` instructions.
- `RUN echo ...` commands during Docker build.
- `.env` or `app-config.local.yaml` files copied into the image.
- Build logs, build caches, or layers.
- Static frontend bundles.

Secrets are supplied at container runtime through an orchestrator, Docker secrets, or secret file mounts. The same image can be used in staging and production when runtime config and secrets are injected per environment.

### 8.2. Building and running the image

Backstage's default Dockerfile lives at `packages/backend/Dockerfile`, though the build context is usually the repository root to access `yarn.lock`, root `package.json`, `.yarn`, and the backend bundle.

Build example:

```bash
yarn install --immutable
yarn tsc
yarn build:backend

docker image build . \
  -f packages/backend/Dockerfile \
  --tag backstage:release
```

The host build must match the base image's Node.js version to avoid native dependency errors at runtime. The sample Dockerfile runs the backend as the low-privilege `node` user; do not switch to root without a specific requirement. `.dockerignore` should exclude `.git`, `node_modules`, `*.local.yaml`, and local secret files.

### 8.3. Running containers with runtime environment

Illustrative run command with variables provided by runtime:

```bash
docker run --rm \
  -p 7007:7007 \
  -e BACKSTAGE_ENV=production \
  -e POSTGRES_HOST="$POSTGRES_HOST" \
  -e POSTGRES_USER="$POSTGRES_USER" \
  -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" \
  -e GITHUB_TOKEN="$GITHUB_TOKEN" \
  backstage:release
```

This snippet assumes the current shell received secrets from a secure secret manager. Do not use real values in command history, tickets, or documentation. With Docker Compose/Swarm, prefer secret mounts over literal credentials in committed compose files.

### 8.4. Config files inside the Docker image

Backstage's host-build Dockerfile typically copies `app-config*.yaml` into the image and starts the backend with `app-config.yaml` and `app-config.production.yaml`. This allows packaging non-secret config into the image.

If the startup command includes `--config`, explicitly pass both the base and production files. If using `BACKSTAGE_ENV=production`, verify `app-config.production.yaml` exists in the image and the runtime config loader uses the corresponding environment-based config mechanism.

## 9. Supplying secrets at startup on Kubernetes

### 9.1. Secrets must be created through trusted channels

Kubernetes Secrets can be created by secure pipelines, External Secrets Operator, Secrets Store CSI Driver, or cluster administration processes. Deployment manifests should only reference Secret names; never include real values.

`data` entries in Kubernetes Secrets are base64-encoded, and base64 is not encryption. Enable encryption at rest for the cluster, restrict RBAC access to read Secrets, limit `list`/`watch` permissions, use appropriate namespaces, and never commit manifests with plaintext or base64-encoded secret values into Git.

### 9.2. Injecting environment variables with secretKeyRef

Example Deployment referencing an existing Secret:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 2
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backstage
          image: registry.example.com/platform/backstage:release
          env:
            - name: BACKSTAGE_ENV
              value: production
            - name: GITHUB_AUTH_CLIENT_ID
              value: example-client-id
            - name: POSTGRES_HOST
              value: postgres.database.svc.cluster.local
            - name: POSTGRES_PORT
              value: "5432"
            - name: POSTGRES_USER
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: postgres-user
            - name: POSTGRES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: postgres-password
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-token
            - name: GITHUB_AUTH_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-auth-client-secret
            - name: GITHUB_APP_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-app-client-secret
            - name: GITHUB_WEBHOOK_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-runtime
                  key: github-webhook-secret
          ports:
            - name: http
              containerPort: 7007
```

Sensitive values are pulled from the `backstage-runtime` Secret object pre-created by the platform. Using `secretKeyRef` per variable makes it clear which keys are passed into the container. `envFrom.secretRef` can also be used when the Secret is designed with safe key names that will not collide with unintended environment variables.

### 9.3. Mounting private keys as files

For private keys or multi-line certificates, mount the Secret as a volume:

```yaml
spec:
  containers:
    - name: backstage
      volumeMounts:
        - name: github-app-key
          mountPath: /var/run/backstage-secrets
          readOnly: true
  volumes:
    - name: github-app-key
      secret:
        secretName: backstage-github-app
        defaultMode: 0440
```

Production config referencing the file:

```yaml
integrations:
  github:
    - host: github.com
      apps:
        - appId: 123456
          clientId: example-client-id
          privateKey:
            $file: /var/run/backstage-secrets/private-key.pem
          clientSecret: ${GITHUB_APP_CLIENT_SECRET}
```

Mount secrets only into containers that need them. Do not mount all namespace secrets into every pod. Verify the UID/GID of the `node` process can read the file and has no write access to the mount.

### 9.4. Readiness and startup probes

Do not let ingress send traffic before Backstage has loaded configuration, connected to the database, or initialized required services. Configure startup/readiness probes targeting real health endpoints enabled by your application, such as endpoints from an observability plugin or internal health check route.

Do not assume every Backstage app has `/healthcheck` by default. Verify the route is registered, response codes reflect the required state, and probes do not require authentication from public ingress.

Readiness should reflect whether the app can serve requests. Liveness should only check whether the process is alive; do not let transient errors from an external provider cause Kubernetes to restart continuously if the app can still serve other functions.

## 10. Mandatory checks before accepting traffic

### 10.1. Failing fast on missing variables

In this example, the Deployment sets `BACKSTAGE_ENV=production`, so the startup wrapper lets the config loader pick environment files automatically without passing `--config`. You can use a wrapper to verify required variables without printing their values:

```bash
#!/usr/bin/env sh
set -eu

: "${POSTGRES_HOST:?POSTGRES_HOST is required}"
: "${POSTGRES_USER:?POSTGRES_USER is required}"
: "${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
: "${GITHUB_TOKEN:?GITHUB_TOKEN is required}"
: "${GITHUB_AUTH_CLIENT_ID:?GITHUB_AUTH_CLIENT_ID is required}"
: "${GITHUB_AUTH_CLIENT_SECRET:?GITHUB_AUTH_CLIENT_SECRET is required}"
: "${GITHUB_APP_CLIENT_SECRET:?GITHUB_APP_CLIENT_SECRET is required}"
: "${GITHUB_WEBHOOK_SECRET:?GITHUB_WEBHOOK_SECRET is required}"
test -r /var/run/backstage-secrets/github-app-private-key.pem

exec node packages/backend
```

The wrapper only checks that variables exist and are non-empty. Do not use `set -x`, `env`, `printenv`, or debug commands that can print secrets. If a plugin does not require GitHub integration in a deployment, do not enforce `GITHUB_TOKEN`; categorize checks by enabled features.

### 10.2. Schema validation

Schemas define types and required fields. Backend plugins should read config using `getString`, `getNumber`, `getBoolean`, or `getConfig` appropriately so missing config errors surface immediately during initialization.

In CI, use `config:check --lax --strict` to verify schemas without production secrets. At deployment time, verify secret injection and perform startup preflight checks. If running `config:check` at runtime, ensure the CLI is present in the image and the command uses the exact set of config files; typically primary schema validation runs in CI.

### 10.3. Dependency checks

Before marking a pod Ready, verify truly mandatory dependencies:

- Database DNS, TCP/TLS, and credentials can connect.
- Database user has migration and required query permissions.
- Auth provider has valid client ID/secret and callback URL.
- SCM integration token is valid and has required scopes.
- Object storage/TechDocs publisher is reachable.
- Secret files exist and are readable by the process.
- Public URLs, CORS, and ingress routes align.

Startup does not necessarily need to fail if an optional integration is temporarily unreachable. Distinguish mandatory from optional dependencies; log errors per plugin/provider and expose appropriate health/metrics.

## 11. Rotating secrets and updating configuration

### 11.1. Rotation workflow

A safe rotation workflow typically consists of:

1. Create a new credential in the provider or secret manager.
2. Grant least-privilege permissions to the new credential.
3. Update the secret object or mounted file in the target environment.
4. Verify the workload can read the new secret version.
5. Rollout restart Backstage so the config loader picks up the new value.
6. Verify database/auth/SCM/TechDocs operation.
7. Revoke the old credential once replicas are running stably.
8. Record the rotation timestamp and accountable owner.

If the provider supports two simultaneous credentials, maintain an overlap window so the rollout does not disrupt old replicas.

### 11.2. Why is a restart needed?

Config includes `$env` and `$file` are resolved when Backstage starts up. Changing environment variables in a Secret does not modify the environment of running containers. Secret volumes may be updated on disk by Kubernetes projection, but Backstage's config object does not automatically reload file contents already read.

Therefore, after changing a secret, perform a rollout restart or use a reload mechanism explicitly supported by the plugin. Do not merely update the Secret object and assume the running process is already using the new credential.

### 11.3. Rolling updates and multiple replicas

When running multiple replicas:

- Use readiness probes to direct traffic only to replicas that have loaded the new config.
- Set `maxUnavailable`/`maxSurge` appropriately so healthy replicas remain available.
- Ensure database migrations are compatible between old and new versions during rollout.
- If old credentials are revoked before new replicas are ready, in-flight requests may fail.
- Monitor auth/provider errors throughout the rollout.

Do not rotate database passwords without checking connection pools and old replicas. With PostgreSQL, you can create a new role/password or use a transition mechanism before revoking old credentials.

## 12. Troubleshooting production configuration issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Backend reports missing config | Environment variable not injected or misspelled | Check key in Deployment/`secretRef`; do not print value |
| Config has stale value | Override file not loaded or wrong precedence | Check `BACKSTAGE_ENV` and all `--config` flags |
| Production still uses localhost | Production file missing from image or command doesn't load it | Check Docker `COPY` and startup command |
| Unrecognized config key | Missing plugin/schema or version mismatch | Run `config:check --strict`, check package schemas |
| Secret unreadable by frontend | Field visibility is `backend`/`secret` | Only put needed public values in `frontend` fields |
| Secret appears in browser | Schema mislabeled `frontend` or wrong frontend build/config | Fix visibility, check bundle and config injection |
| `$file` reports ENOENT | Secret volume not mounted or wrong path | Check `mountPath`, file key, and startup order |
| Permission denied reading key | UID/GID or file mode prevents `node` process from reading | Adjust owner/mode per least privilege |
| Database connection refused | Host, port, network policy, or service not ready | Check DNS, Service, NetworkPolicy, and database status |
| Authentication callback error | Public URL, proxy header, or callback URL mismatch | Align app/backend `baseUrl`, ingress, and provider settings |
| Token expired after rotation | Replicas still hold old config | Rollout restart and verify each pod |
| CI passes but production fails | `--lax` permitted unresolved variables | Check secret preflight and runtime startup logs |
| Secret appears in logs | Config debugging or sensitive object serialization | Remove logs, rotate exposed credentials, check log access |

## 13. Hands-on exercise: supplying production config for a Developer Portal

### Scenario

A Backstage portal runs in Kubernetes using a managed PostgreSQL service, a GitHub App for repository access, and an OIDC provider for login. A Docker image is built once and promoted through staging to production. The Platform team wants environment-specific public URLs, startup secret injection, and secret rotation without rebuilding images.

### Execution steps

1. Create `app-config.yaml` for shared non-secret configuration.
2. Create `app-config.production.yaml` with public URLs, backend URL, CORS origin, and production endpoints.
3. Ensure no passwords, tokens, private keys, or client secrets are placed in those two committed files.
4. Declare config schemas for internal packages and check visibility of each field.
5. Mark tokens/private keys/client secrets as `secret`; mark only truly public fields as `frontend`.
6. Choose `BACKSTAGE_ENV=production` or explicitly pass both files via `--config`.
7. Ensure the startup command does not accidentally omit `app-config.yaml` when `--config` is used.
8. Create secrets in the secret manager or cluster External Secrets/CSI integration.
9. Supply `POSTGRES_USER`, `POSTGRES_PASSWORD`, `GITHUB_TOKEN`, and OIDC client secret to the right workloads.
10. Mount the GitHub App private key read-only at `/var/run/backstage-secrets`.
11. Use `${VAR}` or `$env` for environment variables and `$file` for the private key.
12. Add pre-start validation for required variables without printing values.
13. Run `config:check --lax --strict` in CI with base and production configs.
14. Run frontend config checks and confirm no secrets are sent to the browser.
15. Build a Docker image containing no `.local.yaml`, `.env`, or secret files.
16. Deploy to staging with the same image and staging secrets.
17. Verify database, OIDC, GitHub App, Catalog, Scaffolder, and TechDocs.
18. Promote the same image digest to production and supply production secrets.
19. Wait for readiness to succeed before accepting traffic.
20. Practice GitHub token rotation: update secret, rollout restart, verify API calls, then revoke old token.
21. Verify logs, audits, and metrics contain no secrets.
22. Document config owners, secret owners, rotation schedules, and rollback procedures.

### Completion criteria

- Non-secret configuration is stored in reviewable files.
- Secrets are supplied from a secret manager or platform secret store at runtime.
- `BACKSTAGE_ENV` or `--config` selects the right set of files.
- Base file is not omitted when using explicit `--config`.
- Merge priority and array replacement are correctly understood.
- Environment variable/file includes resolve at startup.
- Secret fields do not appear in the frontend.
- Docker images contain no secrets or local files.
- Kubernetes Deployments reference Secret objects, not literal secret values.
- Startup fails fast when required variables are missing.
- Readiness succeeds only when the application is ready.
- Rotation includes rollout/restart and verification of new credentials.
- Procedures exist for revoking old credentials and investigating failures.

### Self-check questions

1. What is the difference between `app-config.yaml` and `app-config.production.yaml`?
2. How does `BACKSTAGE_ENV=production` affect configuration file selection?
3. When using `--config`, why must the base file be specified explicitly?
4. How do objects and arrays merge differently?
5. How does `${VAR}` differ from `$env` in declaration syntax?
6. When should `$file` be used instead of an environment variable?
7. Why do config includes not automatically reload when a secret file changes?
8. What precedence does `APP_CONFIG_` have, and why should it be used cautiously?
9. How does `visibility: secret` differ from storing secrets in Vault/Kubernetes Secrets?
10. Why must `@deepVisibility frontend` not be used on an object containing a token?
11. Why is base64 in Kubernetes Secrets not considered encryption?
12. Why should Docker builds not receive production credentials?
13. How does a readiness probe differ from a liveness probe?
14. Why is a rollout restart required after rotating environment-based secrets?
15. How can rotation be performed without disrupting serving replicas?

## 14. Principles for supplying production config and secrets

- Keep shared and environment configurations in YAML; store secrets in a secret manager or runtime secret store.
- Use `BACKSTAGE_ENV` or explicit `--config` intentionally and verify file ordering.
- Remember that explicit `--config` disables automatic loading of default files.
- Understand deep object merging, array replacement, and environment override precedence.
- Use `${VAR}`, `$env`, `$file`, and `$include` for their intended purposes.
- Use `APP_CONFIG_` only for necessary runtime overrides.
- Declare schema visibility accurately; never leak credentials to the frontend.
- Never commit secrets, bake secrets into Docker images, or print secrets to logs.
- Supply secrets before startup and check required variables without exposing values.
- Use Kubernetes Secrets with encryption at rest, proper RBAC, and appropriate namespaces.
- Mount private keys read-only and restrict which processes can read them.
- Classify mandatory vs. optional dependencies so startup behaves appropriately.
- Use readiness to control traffic and rollouts.
- Rotation must update secrets, restart workloads, verify, and only then revoke old credentials.
- Record owners, expiration dates, rotation schedules, and operational evidence.

## References

- [Backstage — Static Configuration](https://backstage.io/docs/conf/): configuration files, `BACKSTAGE_ENV`, schemas, and providing config.
- [Backstage — Writing Backstage Configuration Files](https://backstage.io/docs/conf/writing/): file merging, environment overrides, `$env`, `$file`, `$include`, and variable substitution.
- [Backstage — Defining Configuration for your Plugin](https://backstage.io/docs/conf/defining/): config schemas, `frontend`, `backend`, `secret` visibility.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Kubernetes Secrets, environment injection, PostgreSQL, and Deployments.
- [Backstage — Building a Docker Image](https://backstage.io/docs/deployment/docker/): host build, backend bundle, Dockerfile, and runtime config files.
- [Backstage — Deploying Backstage to Production](https://backstage.io/docs/golden-path/deployment/): Docker images, production databases, authentication, deployment, and observability.
