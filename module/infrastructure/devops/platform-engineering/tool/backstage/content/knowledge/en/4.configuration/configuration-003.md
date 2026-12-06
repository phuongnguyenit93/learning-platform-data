# Passing Values from Environment Variables or Secret Files in Backstage

## 1. Why Separate Configuration and Secrets?

A Backstage developer portal requires many values that vary by environment: the portal address, backend URL, database details, Git provider access tokens, authentication settings, and endpoints of DevOps tools. If all values are placed directly into source code or committed configuration files, switching environments becomes hard to manage and credentials may leak into Git, logs, or build artifacts.

In the **DEVOPS_BACKSTAGE** module, the portal brings together the **Software Catalog**, ownership metadata, **Software Templates**, **TechDocs**, DevOps integration plugins, and identity management. These components need consistent configuration across local, CI, and production. In particular, tokens for Git providers or database credentials must be supplied to the backend under least privilege; they must never be bundled into JavaScript running in the browser.

There are three concepts to distinguish:

- **Application configuration** describes how the application behaves, such as `app.baseUrl`, `backend.baseUrl`, database client, or integration lists.
- **Environment variables** pass values into the process at startup. Backstage can replace `${VAR_NAME}` placeholders in configuration files with the corresponding variable values.
- **Secrets** are sensitive data such as passwords, tokens, private keys, or client secrets. Secrets must be stored and distributed via an appropriate secret management mechanism; environment variables are only one way to deliver those values to the process.

Separating configuration from source code lets the same artifact run in multiple environments. Separating secrets from public configuration limits which people and processes can read credentials.

## 2. Backstage Configuration Sources

Backstage typically uses `app-config.yaml` as its base configuration. Multiple configuration files can be combined using `--config` parameters; files loaded later can override corresponding values from earlier files. This allows keeping shared values in the base configuration and adding environment-specific values.

Example:

```bash
yarn backstage-cli config:check --config app-config.yaml
```

The command above illustrates one way to invoke configuration validation when the repository's Backstage CLI version supports that command and flag. Check the repository's actual scripts and CLI before using it in a project.

A startup command can pass multiple configuration files as follows:

```bash
backstage-cli backend:dev \
  --config app-config.yaml \
  --config app-config.production.yaml
```

This is an example of the layered configuration loading concept; the actual startup command may be another script declared in `package.json` or the repository pipeline. File order matters: later layers override earlier layers according to Backstage's merge rules.

| Source | Purpose | Example |
| --- | --- | --- |
| `app-config.yaml` | Base configuration and non-sensitive defaults | Catalog settings, routes, database type |
| Environment-specific configuration files | Values specific to local, staging, or production | Production URLs, integration endpoints |
| Environment variables | Values provided by the shell, container, or pipeline at runtime | `APP_BASE_URL`, `POSTGRES_HOST` |
| Secret manager / secret store | Storing and distributing credentials | DB passwords, Git tokens, OAuth client secrets |
| Mounted secret files | Supplying secrets as files readable only by the process | `/run/secrets/postgres-password` |

Configuration files containing placeholders can still be committed because placeholders are not real credentials. Configuration files containing real secret values should never be committed to the repository, even if the file is named `app-config.local.yaml`.

## 3. Environment Variable Substitution in app-config.yaml

Backstage supports `${VAR_NAME}` syntax to read values from the process environment when loading configuration. Example:

```yaml
app:
  baseUrl: ${APP_BASE_URL}

backend:
  baseUrl: ${BACKEND_BASE_URL}
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

This is an illustrative configuration for a backend using PostgreSQL and GitHub integration. A repository may use a different database or provider. `APP_BASE_URL`, `BACKEND_BASE_URL`, the `POSTGRES_*` variables, and `GITHUB_TOKEN` must be supplied in the environment before the Backstage process reads the configuration.

Guidelines when using placeholders:

1. Use meaningful, consistent variable names across `app-config.yaml`, container manifests, and pipelines.
2. For required variables like `POSTGRES_PASSWORD` or `GITHUB_TOKEN`, let the process fail with a clear error if missing; do not create dummy values or weak defaults just to keep the app running.
3. Never put real credentials into YAML. Placeholders only specify the variable names to be provided at runtime.
4. Ensure values have types matching the configuration schema. For example, a database port is a number; do not turn a numeric field into an arbitrary string when the schema expects a number.
5. Never print variable values to logs to check them. Only verify whether a variable is set and test connectivity without exposing credentials.

`${VAR_NAME}` substitution is a configuration-loading operation. It does not generate secrets, connect to a secret manager on its own, or guarantee that environment variables were supplied correctly. Providing values is the responsibility of the shell, container platform, CI/CD system, or secret management tool.

## 4. Supplying Environment Variables in Local Development

Environment variables are passed into child processes from the shell or launch tool. Declaration syntax depends on the operating system and shell in use.

**PowerShell on Windows:**

```powershell
$env:APP_BASE_URL = "http://localhost:3000"
$env:BACKEND_BASE_URL = "http://localhost:7007"
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_USER = "backstage"
$env:POSTGRES_DB = "backstage"

# POSTGRES_PASSWORD and GITHUB_TOKEN are provided via a secret store
# or the development environment's secure secret entry workflow.

yarn start
```

**Bash or compatible shell:**

```bash
export APP_BASE_URL="http://localhost:3000"
export BACKEND_BASE_URL="http://localhost:7007"
export POSTGRES_HOST="127.0.0.1"
export POSTGRES_USER="backstage"
export POSTGRES_DB="backstage"

# POSTGRES_PASSWORD and GITHUB_TOKEN are provided via a secret store.
yarn start
```

The `yarn start` commands here are examples; use your repository's actual script to start the app/backend. Variables declared in a shell window typically apply only to that shell and child processes spawned from it. Opening a new terminal may require supplying the variables again.

Do not enter real passwords or tokens directly into commands saved in shell history, do not commit scripts containing credentials, and do not enable trace mode such as `set -x` when running steps with secrets. Use your organization's secret manager tool or a controlled secret-injection workflow to supply values to the process.

### Should You Use `.env` Files?

`.env` files are a common convention in many Node.js applications, but **do not assume Backstage automatically reads every `.env` file**. Variables in that file are only available when the startup tool or a library is configured to load them into the environment. If the repository has a script using `dotenv` or an equivalent tool, inspect that exact script.

If using a file containing local values:

- Add the file to `.gitignore` and confirm Git is not tracking it.
- Restrict read permissions on the developer machine.
- Use only low-scope, low-privilege test secrets.
- Never share the file in chat, issues, or CI logs.
- Delete or rotate credentials if the file is exposed.

Even better, use a secret manager or dedicated credential-provisioning mechanism for the development environment if your organization provides one.

## 5. Passing Secrets from Mounted Files into the Process

Some deployment platforms provide secrets as **files** rather than environment variables. For example, Kubernetes can mount a Secret into a read-only directory inside a container:

```yaml
spec:
  containers:
    - name: backstage-backend
      image: example/backstage-backend:stable
      volumeMounts:
        - name: database-secret
          mountPath: /run/secrets/database
          readOnly: true
  volumes:
    - name: database-secret
      secret:
        secretName: backstage-database
```

This is an illustrative manifest snippet. Kubernetes creates key files inside the mount directory corresponding to the Secret's contents. Configure access permissions, service accounts, and secret storage policies appropriate for your actual cluster.

**Key point:** Backstage's `${POSTGRES_PASSWORD}` syntax reads an environment variable's value. It does not automatically know to open `/run/secrets/database/password` to read file contents. If a secret is mounted as a file, an intentional startup step is needed to pass the value into the process, or the backend code owning the secret must read the file using a designed mechanism.

Example shell entrypoint for a single-line secret:

```sh
#!/bin/sh
set -eu

secret_file="/run/secrets/database/password"

if [ ! -r "$secret_file" ]; then
  echo "Database secret file is missing or unreadable" >&2
  exit 1
fi

POSTGRES_PASSWORD="$(cat "$secret_file")"
export POSTGRES_PASSWORD

exec yarn start
```

The entrypoint only checks file readability, retrieves the value, and passes it to the Backstage process. The error message contains no secret contents. Replace `yarn start` with the actual production command of the backend image; ensure the image has a shell and `cat` or use an equivalent entrypoint suited to the image.

When using this approach:

- Do not enable `set -x`, do not echo variables, and do not write file contents to logs.
- Files must be mounted read-only, readable only by the user running the backend if supported by the platform.
- Never copy secrets into source directories or image layers.
- Define how secrets are updated and workloads restarted so the app receives new values.
- If a secret is multiline or contains special characters, verify reading behavior, newlines, and encoding; the example above is for single-line credentials.

Another option is to have the platform inject the Secret directly as an environment variable. In Kubernetes, configuring `env[].valueFrom.secretKeyRef` can supply a Secret key to a variable such as `POSTGRES_PASSWORD`. Backstage then reads `${POSTGRES_PASSWORD}` without needing a file-reading script. Choose the mechanism that aligns with your environment's security and operational policies.

## 6. Using Secret Managers and CI/CD Pipelines

In production, secrets should be stored in a dedicated system such as a cloud platform's secret store, Vault, or an organization-operated credential management system. Pipelines fetch secrets according to granted permissions and pass them into containers/runtimes during deployment.

General flow:

```mermaid
flowchart TD
    A[Secret manager] -->|Provisions credentials per permissions| B[CI/CD or orchestrator]
    B -->|Environment variable or secret file| C[Backstage backend runtime]
    D[app-config.yaml with placeholders] --> C
    C -->|Reads configuration and initializes| E[Database / Git provider / DevOps APIs]
    F[Frontend browser] -->|Authenticated request| C
```

For example, a pipeline can declare a protected secret variable in the CI platform's settings and then pass it into the container environment. Never put secret values directly inside pipeline YAML or command lines captured in logs.

Operational principles:

1. **Least privilege:** tokens only have scopes needed for the plugin's functionality; do not use a single admin token across Catalog, Scaffolder, and all integrations.
2. **Environment separation:** local, test, staging, and production use separate credentials; production secrets must not be used in routine testing.
3. **Rotation:** maintain a rotation schedule and secret update procedure. If the app reads configuration at startup, perform an appropriate rollout/restart so the process picks up new values.
4. **Audit:** track who or which workload accessed a secret, when it was accessed, and permission-granting actions, without writing secret values into audit logs.
5. **Failure handling:** if a secret is missing, expired, or revoked, the backend must fail in a controlled manner and never return credential details in HTTP responses.

## 7. Distinguishing Frontend, Backend, and Secret Configuration

Backstage has both code running in the browser and code running in the Node.js backend. Configuration values must be classified by where they are used and their sensitivity level.

| Value Type | Examples | Where Allowed |
| --- | --- | --- |
| Public configuration | `app.baseUrl`, portal display name, public API URL | Frontend and backend when needed |
| Backend configuration | Internal host, database name, connection mode | Backend |
| Secret | DB password, Git token, OAuth client secret, private key | Backend or authorized dedicated process |

Never put secrets into frontend build-time variables, static JavaScript files, source maps, URL queries, HTML, or API responses readable by the browser. Placing a value in `app-config.yaml` does not automatically make it safe; how schemas and frontend config are published determines which values get sent to the browser.

With Backstage plugin config schemas, declare the right **visibility** for each field according to the schema mechanism supported by that version: `frontend` for values allowed to be exposed to the frontend, `backend` for backend-only, and `secret` to mark sensitive values usable only by the backend. Check plugin schemas and config validation mechanisms when adding new fields; do not rely on a field name like `password` to assume it is automatically masked or kept private.

Backend plugins should read configuration through the config/services provided by Backstage and limit where secrets are used. Never pass tokens into React props or return tokens from endpoints just so the frontend can call a Git provider directly. The frontend should call a backend plugin; the backend makes privileged requests and returns filtered data.

## 8. Example Environment-Specific Portal Configuration

Suppose a portal has two environments: local and production. The base configuration holds shared values and placeholders for runtime-supplied values:

```yaml
# app-config.yaml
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
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: 5432
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Local URL values can point to `localhost`; production uses the portal and backend domains configured with DNS/TLS. Database settings and tokens are provisioned separately per environment. Do not reuse the same Git token or database password across every environment.

The production file can override only non-sensitive or environment-specific values, such as public URLs or deployment modes. Credentials are still injected via a secret manager/environment instead of being written directly in the override file.

When combining multiple configurations, verify that related values align: `app.baseUrl` must be the actual frontend address; `backend.baseUrl` must be the backend address used by the app; `backend.cors.origin` must allow the exact frontend origin. CORS does not replace authentication or authorization.

## 9. Validating Configuration Without Exposing Secrets

Before starting production, validate configuration and the presence of required variables. You can use the Backstage CLI config check command if supported by the repository:

```bash
yarn backstage-cli config:check
```

Commands and validation scope depend on the installed CLI version, packages, and schemas. Beyond validation, verify that the process can connect to databases/providers via health checks or smoke tests that do not expose credentials.

**Safe verification practices:**

- Check whether a required variable is set using a shell conditional, without printing its value.
- Confirm secret files exist and the process has read permission, logging only the filename or error state.
- Check provider authentication errors using status/error codes and correlation IDs, without logging request headers or bodies containing tokens.
- Keep configuration logs filtered; never dump all of `process.env`, `ConfigReader`, or connection objects.
- Check `git status` and `.gitignore` to avoid accidentally committing `.env`, secret files, or sensitive override files.

Example checking variable presence in Bash:

```bash
if [ -z "${POSTGRES_PASSWORD:-}" ]; then
  echo "POSTGRES_PASSWORD is not configured" >&2
  exit 1
fi
```

This check only reports the missing-variable state. Never use `echo "$POSTGRES_PASSWORD"`, `printenv`, or environment-dump commands in CI logs.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Backstage reports missing config variable | Shell/container did not supply variable or placeholder name is wrong | Compare variable names in YAML with runtime settings; check presence without printing values |
| Secret file exists but config still reports missing variable | Backstage does not automatically read files into environment variables | Use `secretKeyRef`, a file-reading entrypoint, or controlled file-reading code |
| Works locally but container fails | Variables exist only in the local shell, not passed into the container | Check container environment and deployment manifest |
| Production config gets overridden unexpectedly | Incorrect order of `--config` files or overridden values | Check list and order of config sources |
| Database refuses connection | Wrong host/user/password/database, network policy, or DB not ready | Check connectivity, secret version, firewall, and DB status; never print passwords |
| Git provider returns `401` or `403` | Invalid, expired, or under-scoped token | Rotate/issue properly scoped token and verify backend receives new secret |
| Secret just updated but app still uses old value | Process keeps config loaded at startup or secret mount has not updated | Perform rollout/restart per deployment mechanism and verify secret version |
| Secret appears in logs | Debug logging or script printed variables/request headers | Remove logs, restrict log access, rotate exposed credential, and check retention history |
| Secret value corrupted when read from file | Newlines, encoding, or multiline content mishandled | Verify file format and reading method; test with a dummy secret |
| Frontend can read token | Secret declared/marked with wrong visibility or returned via API | Move handling to backend, fix config schema, and revoke exposed token |

### Case Analysis

The backend connects to PostgreSQL successfully when run locally, but after deploying to Kubernetes it reports `POSTGRES_PASSWORD` is missing. `app-config.yaml` already contains `${POSTGRES_PASSWORD}`, and the Secret has been created in the cluster.

Verify each boundary:

1. Is the Secret in the same namespace as the workload?
2. Does the Pod spec declare `env.valueFrom.secretKeyRef` or mount the Secret volume?
3. If mounting a file, does the entrypoint read the exact path and export the variable before running Backstage?
4. Which user does the container run as, and does that user have permission to read the file?
5. Do the Secret key name and environment variable name match the mapping?

You do not need to read or print the password value to answer these questions. Once the variable is supplied, verify database connectivity using health checks and sanitized error logs.

## 11. Hands-On Exercise

Practice in an authorized local or staging environment using least-privilege test credentials:

1. Open `app-config.yaml` and identify environment-dependent values such as base URL, database host, and Git provider token.
2. Replace any hardcoded sensitive values (if present in the test environment) with `${VAR_NAME}` placeholders; never modify production credentials.
3. Supply non-sensitive variables from the shell and supply credentials via a secret manager or the environment's secret mechanism.
4. Start Backstage using the repository's actual script; confirm the backend reads configuration and connects to required services.
5. Create a test secret file, mount it read-only into a container or simulated environment, and verify how the entrypoint provides the variable to the process. Do not log file contents.
6. Verify that secrets do not appear in the frontend bundle, HTTP responses, Git diffs, or logs.
7. Change a non-sensitive environment variable to test environment-specific configuration and verify the process receives the expected value.
8. Rotate the test credential, perform the necessary restart/rollout, and verify the integration works via health checks.

Record results in the table:

| Item | Provisioning Source | Verification Method | Result |
| --- | --- | --- | --- |
| Frontend base URL | Environment variable | Verify configured URL and proper access | ... |
| Database password | Secret manager or secret file | Check connectivity without displaying password | ... |
| Git provider token | Secret manager / environment | Backend integration smoke test | ... |
| Secret visibility | Backend config schema | Inspect frontend bundle and responses | ... |
| Secret rotation | Secret store + rollout | Verify backend uses new credential | ... |

## 12. Checklist and Completion Criteria

Before promoting Backstage configuration to production, confirm:

- [ ] `app-config.yaml` contains only base configuration and placeholders, never real secrets.
- [ ] Placeholder names match variables provided locally, in containers, and in pipelines.
- [ ] Config files load in the right order; environment-specific values are verified.
- [ ] Secrets are retrieved from a secret manager or appropriate storage with least-privilege access.
- [ ] If using secret files, the entrypoint or secret-owning code reads the right file; do not assume Backstage reads file contents automatically via `${VAR}`.
- [ ] Secrets are not exposed to the frontend, bundles, source maps, or public endpoints.
- [ ] Config schemas declare appropriate visibility, and backend plugins use secrets only where needed.
- [ ] Logs, CI output, and HTTP errors do not disclose credentials.
- [ ] A rotation and restart/rollout procedure exists so processes pick up new secrets.
- [ ] `.env`, secret files, and sensitive local configuration are not tracked by Git.

Learners complete the topic **Configuration — Passing Values from Environment Variables or Secret Files** when they can explain how Backstage substitutes `${VAR_NAME}`, configure environment-specific variables themselves, distinguish environment variables from secret files, and demonstrate that credentials reach only the backend runtime. This is the foundation for safely integrating the Software Catalog, Software Templates, TechDocs, Git providers, and DevOps tools in **DEVOPS_BACKSTAGE**.
