# Keeping Credentials Out of Source Code and Frontend Bundles

> **Module:** DEVOPS_BACKSTAGE  
> **Chapter:** Configuration  
> **Objective:** Build and operate a Backstage portal with the Software Catalog, ownership metadata, Software Templates, and TechDocs; protect credentials when developing plugins, integrating DevOps tools, managing identity, and deploying the portal.

## 1. Why Must Credentials Be Protected?

Backstage typically connects to systems with significant access privileges: GitHub/GitLab, CI/CD systems, Kubernetes, cloud providers, PostgreSQL, authentication services, and observability platforms. These connections may require tokens, passwords, client secrets, private keys, or request-signing material. If credentials are placed into source code or frontend bundles, unauthorized actors can extract and use them to read data, create repositories, trigger pipelines, alter infrastructure, or access internal data.

Always remember one rule:

**Any data sent to the browser must be considered public to anyone who can access the portal.** Minified JavaScript, frontend-prefixed environment variables, Base64-encoded strings, or renamed values do not create a secret boundary. Users can inspect DevTools, source maps, network responses, browser storage, or download static files to find data.

Credentials must remain inside server environments or secret managers, granted only to components that genuinely need them, with least privilege and appropriate lifetimes.

### 1.1. Distinguishing Public Configuration and Secrets

Not every configuration value is a secret. Accurate classification puts information in the right place:

| Data Type | Examples | Can Be Sent to Frontend? |
| --- | --- | --- |
| Display settings | Portal name, page titles, logos, public docs URLs | Yes, if intentionally made public by the organization |
| Service addresses | Backend API base URL or public documentation system URL | Possibly, depending on policy and public exposure level |
| Business metadata | Component names, owners, lifecycles, Catalog links | Can be displayed per data access permissions |
| Credentials | GitHub tokens, OAuth client secrets, database passwords, signing keys | No |
| Server auth material | Cookie signing keys, session secrets, private keys, CI/CD integration tokens | No |
| Sensitive data accessed with credentials | Internal logs, deployment details, user records | Return only authenticated and authorized subsets |

An internal URL may not be a credential, yet it can still reveal network topology or operational details. Apply your organization's data classification policy to non-secret configurations as well.

### 1.2. Common Leak Scenarios

- Hardcoding tokens directly into source code, YAML files, or sample config files and committing them.
- Putting secrets into environment variables that a frontend bundler inlines into JavaScript.
- Returning raw backend configuration from an endpoint readable by browsers.
- Placing secrets in query strings, URLs, error messages, logs, or telemetry.
- Storing credentials in localStorage/sessionStorage or sending them from the UI to the backend unnecessarily.
- Attaching `.env` files, local config files, or debug output to pull requests, issues, or build artifacts.
- Reusing a single high-privilege token across local, staging, and production.
- Failing to revoke tokens after team departures or suspected credential exposure.

## 2. Trust Boundary Between Frontend, Backend, and Secret Manager

In a Backstage portal, the frontend runs inside the user's browser. The backend runs in an organization-operated environment and can access secret managers, databases, or internal systems. This is the most critical security boundary when designing integrations.

~~~mermaid
flowchart LR
  User["User"] --> Browser["Browser<br/>React / Frontend"]
  Browser -->|"Authenticated request<br/>without system secrets"| Backend["Backstage Backend<br/>Plugin / Module"]
  Backend -->|"Reads secret per permissions"| Vault["Secret Manager<br/>or runtime secret"]
  Backend -->|"Server-side token only"| Git["Git Provider"]
  Backend --> CI["CI/CD API"]
  Backend --> DB[("PostgreSQL")]
  Bundle["Frontend bundle<br/>JS / CSS / public config"] -. "Contains no credentials" .-> Browser
  Vault -. "Never issued directly to browser" .-> Browser
~~~

The proper flow is typically:

1. The user signs in to the portal via the configured authentication mechanism.
2. The frontend calls a Backstage API with the user's identity/session.
3. The backend authenticates the request, checks permissions, and determines allowed actions.
4. The backend retrieves required credentials from server config or a secret manager.
5. The backend calls the Git provider, CI/CD, or internal system.
6. The backend returns only the data required for the UI; never return credentials or raw sensitive responses.

The frontend may know the URL of the API it calls, yet has no need to know the server token used to call GitHub or the PostgreSQL password. Keeping tokens on the backend also does not replace authorization: the backend must still verify whether the caller is allowed to perform the action.

### 2.1. Example: Displaying Pipeline Status

Suppose an entity page displays the pipeline status for the `payments-api` component.

**Insecure design:**

- React receives a Git provider token from a frontend environment variable.
- The component calls the Git provider API directly with the portal's shared token.
- Users can extract the token from the bundle or network requests and reuse it outside the portal.

**Safer design:**

- React calls a portal backend API, such as an endpoint belonging to a CI integration plugin.
- The backend identifies the linked entity and repository.
- The backend checks user identity and access policy.
- The backend retrieves the integration credential from the secret store.
- The backend calls the external API, normalizes the result, and returns the pipeline status to display.

If a user lacks permission to view repository details, the backend must deny the request even if the server credential can read that repository. Portal tokens must never become a bypass around organizational access controls.

## 3. Managing Backstage Configuration by Environment

Backstage uses configuration files such as `app-config.yaml` and can layer additional environment-specific or local files. Configuration may contain public values, endpoints, plugin options, and environment variable references. Committed files should contain only information safe to share with anyone who has repository read access.

A common organization pattern:

| Config Source | Purpose | Rule |
| --- | --- | --- |
| `app-config.yaml` | Application defaults and shared configuration | Contains only non-secret values or env variable placeholders |
| `app-config.local.yaml` | Overrides for a developer's machine | Do not commit; protect local file permissions |
| `app-config.production.yaml` | Production-specific configuration | Can live in repository if secret-free; secrets injected at runtime |
| Environment variables | Process/environment-level values | Supplied via shell, CI/CD, or orchestrator; never logged |
| Secret manager | Stores, distributes, rotates, and revokes credentials | Access-controlled by workload/identity, audited, and rotated |

File loading order and override behavior must follow your repository's launch commands and Backstage version. Never assume a file suffixed with production is loaded automatically unless the deployment explicitly configures it.

### 3.1. Secure Configuration Example

The example below illustrates backend config using PostgreSQL and GitHub integration. Credential values are placeholders substituted in the runtime environment:

~~~yaml
backend:
  baseUrl: https://backstage.example.internal
  listen:
    port: 7007
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

In this example:

- `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, and `POSTGRES_DB` are environment-specific connection parameters.
- `POSTGRES_PASSWORD` is a credential; it must come from a secret store or secret injection.
- `GITHUB_TOKEN` is a server-side integration token; never put it into React components or frontend config.
- `backend.baseUrl` is the backend address, not a password. However, the address must still match the environment's DNS, TLS, and network model.

Environment variable substitution syntax lets the repository hold placeholders while processes receive real values from the environment. Verify missing-variable behavior for your version/config; required credentials should not have dummy defaults or weak fallbacks that let the app boot with unintended privileges.

Never write real values into documentation examples, READMEs, screenshots, or test config files. A configuration file whose placeholders have been replaced with real secrets must be treated as sensitive data.

### 3.2. Supplying Environment Variables in Local Development

In PowerShell, you can set variables for the current terminal session:

~~~powershell
$env:GITHUB_TOKEN = "<local-token-from-secret-store>"
$env:POSTGRES_PASSWORD = "<local-password>"
yarn start
~~~

In a Bash-like shell:

~~~bash
export GITHUB_TOKEN="<local-token-from-secret-store>"
export POSTGRES_PASSWORD="<local-password>"
yarn start
~~~

This only illustrates how to supply variables to a process. Never paste real tokens into commands saved in shared shell history or terminal screenshots. When finished, close the terminal or unset variables from the session if required by policy.

If a team uses `.env` files locally, confirm the startup tool loads that file. Do not assume Node.js and Backstage automatically load every `.env` file simply because it exists. Loader behavior must be explicit, and `.env` files with real values must be in `.gitignore`.

Example `.gitignore`:

~~~gitignore
.env
.env.*
!.env.example
app-config.local.yaml
~~~

`.env.example` contains only variable names and dummy values:

~~~dotenv
GITHUB_TOKEN=replace-with-local-token
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=backstage
POSTGRES_PASSWORD=replace-with-local-password
POSTGRES_DB=backstage
~~~

Never put real tokens in `.env.example`. Verify ignore rules with `git status --short` before committing.

### 3.3. Per-Environment Configuration

Development, test, staging, and production should have separate credentials. For example, a development token should access only test repositories; a production token should be issued only to production workloads that require it. Never copy production credentials to developer machines.

Non-sensitive configuration can be separated by file:

~~~yaml
# app-config.production.yaml (non-secret config example)
backend:
  baseUrl: https://backstage.example.internal
  listen:
    port: 7007
app:
  baseUrl: https://backstage.example.internal
~~~

Secrets are still injected separately at runtime. Splitting files clarifies endpoint configuration, but does not make secrets inside a file safe. Verify the exact `--config` files used in start/build/deploy commands and avoid accidentally loading local files into production.

## 4. Keep Secrets Out of Frontend Config and Bundles

The Backstage frontend needs certain configuration to render the UI and call APIs, such as portal name, backend URL, or public integration details. Plugins must specify clearly which fields may be exposed to the browser.

### 4.1. Understanding Configuration Visibility

Backstage uses config schemas to describe configuration structure and usage scope. Within application/plugin config schemas, classify clearly which values may appear on the frontend, which are backend-only, and which are secrets. Schema declaration syntax and validation depend on the plugin system/version in use; follow package schemas and inspect the actual frontend config served by the app.

Key rules:

- Mark configuration as frontend-visible only when the browser genuinely needs it.
- Credentials, private keys, database passwords, and integration tokens must belong to secret/backend scope per the proper schema.
- Do not rely on names like `privateToken`, `hiddenPassword`, or nesting under `backend` as a substitute for setting proper visibility.
- Inspect the resolved config received by the frontend after building and at runtime; do not inspect only source YAML files.
- If a plugin exposes its own config or debug endpoint, verify that endpoint never returns secret data.

Example frontend config may hold public URLs:

~~~yaml
app:
  title: Developer Portal
  baseUrl: https://backstage.example.internal

backend:
  baseUrl: https://backstage.example.internal
~~~

Never add tokens under `app` or an object read by a frontend plugin. The configuration below is an **insecure** example:

~~~yaml
app:
  integrations:
    github:
      token: "ghp_DO_NOT_PUT_A_REAL_TOKEN_HERE"
~~~

Never replace the example with a real token. If the frontend needs to display data from GitHub, call an authenticated, authorized backend endpoint; let the backend use the integration credential.

### 4.2. Frontend Environment Variables Are Not a Secret Store

Many bundlers inline environment variables at build time and embed their values into static JavaScript. Convention-based names like `REACT_APP_*`, `VITE_*`, or equivalent exposure mechanisms are designed to deliver public client configuration. Putting a token into such variables can embed the token in the bundle.

Do not use these techniques to "hide" secrets:

- Renaming variables to `VITE_PRIVATE_TOKEN` or `REACT_APP_SECRET`.
- Base64 encoding, string reversal, splitting strings across chunks, or encrypting with a key embedded in the same bundle.
- Reading tokens from a JSON file served alongside the frontend.
- Storing tokens in `localStorage`, `sessionStorage`, or JS-readable cookies when those tokens do not belong on the client.
- Relying on private source maps as the sole protection for secrets.

If a setting must be sent to the browser for React to use, assume users can read and modify it. Never let access to internal systems depend on the frontend "hiding" a value.

## 5. Backend Credential Usage Under Least Privilege

Backend plugins or modules are the right place to make calls requiring server credentials. However, moving a token from frontend to backend alone is insufficient. You must verify caller identity, action permissions, resource scope, and rate limits.

### 5.1. Example Handling a Token Server-Side

The minimal Node.js example below only illustrates where to read credentials and send requests from the backend. In a real Backstage project, prefer the official integration/service APIs provided by your project version to reuse host configuration, tokens, logging, and error handling:

~~~typescript
async function readRepositoryStatus(): Promise<unknown> {
  const token = process.env.GITHUB_TOKEN;

  if (!token) {
    throw new Error('Missing server-side GitHub credential');
  }

  const response = await fetch(
    'https://api.github.com/repos/example-org/payments-api',
    {
      headers: {
        Authorization: 'Bearer ' + token,
        Accept: 'application/vnd.github+json',
      },
      signal: AbortSignal.timeout(5000),
    },
  );

  if (!response.ok) {
    throw new Error('Git provider request failed: HTTP ' + response.status);
  }

  return response.json();
}
~~~

This example is not a complete production implementation: endpoints, repositories, and access permissions must come from validated/controlled data; handle rate limits, appropriate retries, schema validation, timeouts, cancellation, and safe logging. Never return an object containing tokens to the frontend.

A solid backend API should:

1. Authenticate requests and extract user identity via Backstage's identity mechanism.
2. Verify read/execute permissions against the specific resource.
3. Validate input parameters; prevent callers from passing arbitrary URLs that cause SSRF or internal host access.
4. Select the appropriate credential from the server-side integration/secret store.
5. Call external services with timeouts and bounded retries.
6. Return only necessary data fields.
7. Log request IDs and summary outcomes; redact authorization headers, tokens, passwords, and secret payloads.

### 5.2. Shared Credentials vs. User Identity

Some integrations use a portal service account/token; other flows can use user-delegated credentials or per-user tokens. Choose the right model:

- **Service credential:** convenient for background tasks and server integrations, yet permissions are often broader than a single user. The backend must enforce separate authorization.
- **User delegated credential:** actions run within the permissions granted by the user. Requires managing consent, token lifetimes, refresh tokens, and revocation.
- **Workload identity:** backend workloads receive authority from the hosting platform rather than storing long-lived static keys. Prefer this when supported by infrastructure.

Never use one admin-level credential for every plugin and operation. A plugin that only reads pipeline statuses should not hold permissions to delete repositories or edit organization settings.

## 6. Provisioning Secrets in CI/CD and Infrastructure

Secrets must reach the right workloads at runtime. Build and deploy processes must avoid writing credentials into artifacts or logs.

### 6.1. CI/CD Protected Variables

In pipelines:

- Store secrets in the CI/CD platform's secret/protected variable store.
- Restrict jobs, branches, environments, and people authorized to read secrets.
- Never print the full environment, enable debug logging of request headers, or pass secrets via command-line arguments when safer options exist.
- Never pass secrets via build args or Docker image layers when they are not public build data.
- Separate credentials for build, deploy, and runtime; each stage gets only required permissions.
- Treat CI log masking as risk reduction, not an absolute guarantee.
- Inspect logs and artifacts after every pipeline change.

If the frontend build is a static artifact, pass only public settings into the build step. Secrets required for backend runtime must be supplied in the backend runtime environment after the image is deployed.

### 6.2. Kubernetes Secrets

Kubernetes Secrets can be mounted as files or injected as container environment variables. Illustrative structure:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: backstage-runtime
  namespace: backstage
type: Opaque
stringData:
  GITHUB_TOKEN: replace-outside-git
  POSTGRES_PASSWORD: replace-outside-git
~~~

The manifest above only illustrates structure; never commit real values to the repository. In real environments, secrets should be created/updated by a secret manager, External Secrets Operator, CSI driver, or a protected deployment process. If using encrypted manifests, manage decryption keys separately and restrict access.

**Note:** A Kubernetes Secret does not automatically guarantee data is securely encrypted everywhere. Base64 representation is not encryption. Enable encryption at rest for etcd, restrict RBAC, protect backups, control secret read permissions, and audit access operations.

Do not mount every secret into every container. Only backend/plugin containers requiring credentials should receive them. Static frontend servers do not need GitHub tokens or database passwords.

### 6.3. Secret Managers and Workload Identity

At organizational scale, consider solutions such as HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or equivalent systems. Product names do not determine security; policy and identity configuration do.

A strong flow:

1. The pod or workload authenticates using platform identity.
2. The secret manager determines which secrets the workload is permitted to read.
3. The workload receives secrets for the needed duration.
4. Credentials are used server-side and never logged.
5. Audits record the workload/identity and access action.
6. Credentials are rotated or revoked on schedule/policy.

Where supported, workload identity avoids storing a long-lived bootstrap credential in configuration. If static secrets are still needed, limit scope, set expirations, monitor usage, and plan rotation.

## 7. Rotation, Revocation, and Incident Response for Exposed Credentials

Credentials can leak via accidental commits, logs, compromised developer machines, or permission changes. Removing a token line in a newer commit does not invalidate the old token; any token that appeared in Git history or artifacts must be treated as compromised.

### 7.1. Rotation Procedure

A controlled rotation workflow typically includes:

1. Create a new credential with minimum scope and appropriate expiration.
2. Supply the new credential to the secret manager or deployment system.
3. Deploy/reload workloads in a controlled manner; confirm the backend uses the new credential.
4. Verify key integration flows and authentication error logs.
5. Revoke the old credential after confirming no workloads still depend on it.
6. Record the timestamp, owner, scope, and rotation result.

If the provider supports two concurrent active credentials, use an overlap window to avoid downtime. If an exposed credential holds high privileges, prioritize immediate revocation/disabling per incident response procedures; do not delay just to wait for a clean rollout.

### 7.2. When a Secret Is Discovered in Git or a Frontend Bundle

- Revoke or rotate the secret immediately according to impact severity.
- Determine which resources the credential could access and during what timeframe.
- Inspect audit logs of Git providers, CI/CD, cloud, and accessed systems.
- Purge the secret from source code and history per organizational policy; still treat the old credential as compromised.
- Delete/invalidate frontend artifacts containing the secret and deploy the fixed build.
- Inspect caches/CDNs, source maps, build logs, image registries, and backups that may retain old copies.
- Run secret scanning to locate any other copies.
- Document the incident, root cause, and preventive measures.

Never delete a secret from the current file and conclude the incident is resolved. The credential must be revoked; distributed copies must be assessed.

## 8. Configuration Verification and Leak Detection

Protecting secrets requires checks at multiple stages: pre-commit, in CI, at build time, at deploy time, and while the portal is running.

### 8.1. Before Committing

Inspect changes:

~~~bash
git status --short
git diff --check
git diff -- .
~~~

Check for accidentally staged local config files or `.env` files:

~~~bash
git status --short
git diff --cached --name-only
~~~

You can use a secret scanner such as Gitleaks or an equivalent tool to scan the working tree and commit history. Scanners can produce false positives or miss new formats, so review findings and pair scanning with provider-side credential protection policies.

### 8.2. Inspecting Frontend Artifacts

After building, inspect static frontend files, source maps, runtime config endpoints, and responses downloaded by browsers. Search for credential patterns, sensitive variable names, and known test values. You can search with `rg` inside the build directory if available, though keyword searches do not replace manual review and secret scanning.

A frontend inspection checklist:

- Bundles contain no tokens, passwords, private keys, or client secrets.
- No `.env`, `app-config.local.yaml`, or server config files are copied into public directories.
- Configuration endpoints return only values the frontend is allowed to see.
- Source maps and debug artifacts are published strictly per policy.
- Browser network requests never transmit backend service tokens.
- Error messages never echo secrets or sensitive responses.

### 8.3. Runtime and Log Verification

- Start the backend with valid credentials; confirm integrations work.
- Start in an environment missing required credentials; the app must fail clearly rather than silently using weak defaults.
- Test with invalid or expired credentials; verify logs do not print tokens.
- Call endpoints as an unauthorized user; confirm the backend returns an appropriate denial.
- Test timeouts, rate limits, and provider errors.
- Check secret manager audit logs and workload secret read permissions.

With Backstage, run config/schema checks and repository-provided test scripts. Command names, plugin schemas, and config loading follow your pinned Backstage version; do not ignore configuration warnings merely because the portal starts.

## 9. Hands-On Exercise: Integrating a Git Provider Without Exposing Tokens

### Objective

Add a capability to display repository information for `payments-api` on the portal. The backend uses a Git provider credential; the frontend receives only the status and metadata needed for display.

### Step 1 — Prepare Configuration

- Create a dedicated lab token with read-only permissions on a test repository.
- Store the token in a secret manager or local environment variable.
- Put the `${GITHUB_TOKEN}` placeholder in backend configuration.
- Ensure any local secret file is not tracked by Git.

### Step 2 — Build the Backend Flow

- Create or configure an integration endpoint matching the repository's Backstage architecture.
- Authenticate requests and identify the user.
- Check read permissions for the entity/repository.
- Retrieve the token server-side.
- Call the Git provider with a timeout.
- Normalize the response to necessary fields such as repository name, default branch, and check status.

Never return tokens, authorization headers, or unnecessary raw responses to the frontend.

### Step 3 — Build the Frontend

- React calls the Backstage backend API.
- Render loading, success, empty, and error states.
- Do not read tokens from frontend config or bundler environment variables.
- Use error messages that disclose neither credentials nor internal details.

### Step 4 — Verify

- Open DevTools and inspect Network, Sources, and config responses.
- Search for the known test token inside the bundle directory.
- Confirm browser requests call only the backend endpoint and carry no Git provider token.
- Test with an unauthorized user; the backend must reject the request.
- Test with an expired token; UI displays a suitable error and logs contain no token.
- Remove the local credential, issue a new one, and re-run the lab to practice the rotation workflow.

### Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Secret is not committed | `git status`, diff, and secret scan detect no credentials |
| Secret exists only on server | Frontend bundle/config/network contain no token |
| Backend uses credential properly | Repository-reading integration works with least-privilege token |
| Authorization is enforced | Unauthorized user is denied |
| Errors are handled safely | Timeouts/401/403 do not leak tokens in responses or logs |
| Rotation works | Swapping token via secret source and confirming workload uses the new value |

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Committing tokens into `app-config.yaml` | Credential enters Git history and spreads to clones/forks | Replace with env placeholder; rotate exposed token |
| Putting tokens in `VITE_*` or `REACT_APP_*` | Token can appear in frontend bundle | Move calls to the backend |
| Assuming Base64 is encryption | Anyone with the data can decode it | Use a secret manager with proper encryption/access control |
| Deleting token only in latest commit | Earlier history and artifacts still retain active token | Revoke/rotate and remediate affected copies |
| Using one admin token for every plugin | One bug causes broad blast radius | Split tokens by workload, scope, and environment |
| Returning server config via debug API | Users can read secrets | Return only a public config allowlist |
| Logging request headers | Tokens get copied to logging systems | Redact authorization/cookie headers and secret fields |
| Assuming Kubernetes Secrets are secure by default | RBAC, etcd, backups, or logs can still expose data | Encryption at rest, least-privilege RBAC, auditing, and secret manager |
| Thinking hiding a UI button enforces authorization | Users can call backend endpoints directly | Enforce authorization on the backend |
| Sharing credentials across dev and production | Test environment leak compromises production | Separate identities and credentials per environment |

## 11. Operational Checklist

Before deploying a Backstage integration to a shared environment, confirm:

- [ ] Repository contains no real credentials in source, YAML, JSON, docs, or example files.
- [ ] `.env` and local config files are ignored; `.env.example` contains only placeholders.
- [ ] Server config uses environment variables or a secret manager per environment.
- [ ] Config schemas accurately classify frontend, backend, and secret data.
- [ ] Frontend bundles, source maps, runtime config, and network responses contain no secrets.
- [ ] Backend enforces authentication and authorization on every operation.
- [ ] Tokens are least-privilege, separated by environment and workload.
- [ ] CI/CD does not print secrets to logs or bake runtime secrets into images.
- [ ] Kubernetes RBAC and secret read permissions are restricted; storage/backups are protected.
- [ ] Timeouts, error handling, and log redaction exist for external integrations.
- [ ] Owners, rotation schedules, revocation procedures, and credential-leak runbooks exist.
- [ ] Secret scanning and artifact inspection are part of the review/release process.

## References

- [Backstage documentation](https://backstage.io/docs/): guides for app configuration, backend, frontend system, and plugins; always select docs matching your version.
- [Backstage configuration](https://backstage.io/docs/conf/): configuration system, config schemas, and managing config values.
- [Backstage integrations](https://backstage.io/docs/integrations/): configuring Git provider integrations.
- [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): supplying Secrets to workloads and security considerations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle, storage, access control, and rotation.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): securing pipelines and credentials in CI/CD.

> **Note:** YAML and code examples are meant to explain principles. Config schema structure, integration APIs, frontend visibility, and validation commands may differ across Backstage versions. Before applying them, verify against the dependencies and documentation of the version pinned by your repository. Never include real secrets in examples, commits, issues, or test data.
