# Handling Misconfiguration, Missing Environment Variables, and Base URL Mismatches

When Backstage fails to start, certain plugins fail to connect, OAuth login loops, or the browser reports CORS errors, the root cause typically lies in the loaded configuration, unprovided environment variables, or inconsistent public URLs across the frontend, backend, and reverse proxy. These issues often surface after changing environments, deploying a new container, changing domains/TLS, switching ingress, or updating secrets.

Backstage has multiple configuration layers. `app.baseUrl` describes the public address of the frontend UI; `backend.baseUrl` describes the public address of the backend; `backend.listen.port` is the port the backend process listens on inside the runtime environment; `backend.cors.origin` defines the frontend origin allowed to call the backend from a browser. These values are related but not interchangeable. Configuring an internal URL as a public URL—or vice versa—can let the application start while generating broken callbacks, links, requests, or redirects.

This lesson guides a structured investigation: determine which configuration is actually loaded, validate schema and precedence, verify environment variables/secrets, and then reconcile public URLs with ingress/proxy, CORS, and OAuth callbacks. The examples use a Backstage portal with frontend and backend running in Kubernetes or containers; adjust hostnames, namespaces, and providers to match your organization's environment.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish frontend configuration, backend configuration, internal listener, and public URLs.
2. Identify the actual configuration files and override precedence of a Backstage process.
3. Diagnose invalid YAML, wrong keys, wrong data types, or unintended config overlay overrides.
4. Detect missing, misnamed, uninjected environment variables, or stale values not reloaded after secret updates.
5. Distinguish config substitution from `APP_CONFIG_` overrides and configuration baked into a frontend build.
6. Fix `app.baseUrl`, `backend.baseUrl`, `backend.cors.origin`, and listener settings according to the actual topology.
7. Diagnose CORS, redirect, OAuth callback, and reverse proxy path mismatches.
8. Inspect safely without printing secrets to logs, terminals, or task outputs.
9. Build a runbook, test matrix, and quality gate before promoting configuration to production.

## 1. Recognizing Symptoms

### 1.1. Startup-Time Symptoms

- Backend exits immediately after starting with a config validation error.
- Logs report a missing config key or an unresolved environment variable.
- A plugin fails to initialize due to a missing token, client ID, client secret, or URL.
- Backend listens on a different port than the one the Service/Container forwards to.
- Frontend loads, but API calls return 404, 502, or fail to connect.
- Local configuration works, but the production container fails.
- Environment variables/Secrets were updated, yet the process still uses old values.

### 1.2. Browser Symptoms

- The portal page loads, but Catalog, Scaffolder, or TechDocs do not work.
- The browser console reports CORS errors or rejected `OPTIONS` preflight requests.
- The OAuth provider returns `redirect_uri_mismatch`, callback URL mismatch, or login loops back to the initial page.
- After login, the browser redirects to `localhost`, HTTP instead of HTTPS, or an old domain.
- API calls go to an internal host like `backstage:7007` that external browsers cannot reach.
- Repository, catalog entity, or TechDocs links point to the wrong hostname/path.
- Cookies/sessions are lost due to inconsistent domain, scheme, or proxy headers.

### 1.3. Symptoms by Runtime Environment

| Runtime Environment | Common Indicators | First Area to Check |
|---|---|---|
| Local development | Works on developer machine, fails in container | Local config, `.env`, shell environment, and start script |
| Docker/Compose | Variable exists on host, missing inside container | `environment`, `env_file`, secret mounts, and variable names inside container |
| Kubernetes | ConfigMap/Secret looks right, Pod still uses old values | Deployment env mapping, Pod template revision, and restart/rollout |
| Reverse proxy/Ingress | Portal opens, but API/OAuth uses wrong host or path | `app.baseUrl`, `backend.baseUrl`, `/api` rewrite, forwarded headers, and TLS |
| Split frontend/backend | Browser hits CORS or sends requests to wrong origin | Frontend origin, backend public URL, and `backend.cors.origin` |

A single symptom can involve multiple layers at once. Do not change multiple URLs randomly before identifying which request is wrong, which layer generated it, and which sources the process loaded its config from.

## 2. Understanding the Backstage Configuration Model

### 2.1. Base Configuration and Environment-Specific Configuration

A Backstage repository typically includes files such as:

```text
app-config.yaml
app-config.local.yaml
app-config.production.yaml
```

- `app-config.yaml` holds base values and shared non-secret configuration.
- `app-config.local.yaml` typically holds overrides for local development; do not put secrets or local hostnames into production configuration.
- `app-config.production.yaml` holds production overrides, such as public domains, CORS origins, and deployment settings.

Do not assume `app-config.production.yaml` is loaded automatically just because it exists. Check the exact command/entrypoint starting the backend and frontend, the `--config` flags passed, and their order. With Backstage CLI commands, configs passed via multiple `--config` flags are merged in order; values in later layers can override earlier ones.

Example command running the backend with two config layers:

```bash
yarn backstage-cli backend --config app-config.yaml --config app-config.production.yaml
```

The actual command depends on the repository's scripts and Backstage version. Check `package.json`, Docker entrypoint, or deployment manifests to see what the process actually runs; the example above illustrates the layered config-loading principle, not a mandatory command for every project.

### 2.2. Override Order Can Produce Unexpected Configuration

Suppose `app-config.yaml` sets `app.baseUrl` to `http://localhost:3000`, while the production overlay sets it to `https://portal.example.com`. If the production process fails to load the overlay, it keeps using localhost. Conversely, if local config is loaded last in production, it can overwrite the production domain.

When troubleshooting, record:

1. Config filenames passed by the command.
2. The order of `--config` flags.
3. Environment variables used to substitute placeholders.
4. Any `APP_CONFIG_` overrides if present.
5. Which process reads the config: frontend build, backend startup, or sidecar/proxy.

Do not paste full resolved config outputs into tickets/chats if they contain secrets. Record only paths, variable names, non-sensitive hostnames, and set/missing status.

### 2.3. Frontend and Backend Config Are Loaded at Different Times

The backend typically reads configuration at process startup. Changing env vars or Secrets after a Pod is already running does not automatically update values inside the process; a new Pod/process is needed to pick up the new environment.

In the traditional static frontend model, many config values are read when building the bundle. If you change `app.baseUrl` or frontend config after static assets are built, changing runtime env vars alone may not change the existing bundle. Identify your portal's build/deploy pipeline or any runtime config injection mechanism implemented by your organization.

Never place credentials, tokens, or private keys in frontend configuration. Any value bundled and sent to the browser can be inspected by users.

### 2.4. Validate Schema and Data Types

Backstage config is schema-validated. Errors can stem from:

- Misspelled keys or placing a key at the wrong YAML nesting level.
- Providing a string where a number, boolean, or list is expected.
- Indentation making a key a child of another section.
- Keeping plugin config for an uninstalled plugin, or missing a required plugin key.
- An overlay introducing structure incompatible with the current version's schema.
- Empty required values or unresolved placeholders.

For example, listener config requires `port` to be a number:

```yaml
backend:
  listen:
    port: 7007
```

Do not set `port: "seven-thousand-seven"` or nest `listen` under `cors`. Valid YAML syntax does not guarantee a valid config schema.

### 2.5. Run Config Validation

In the Backstage repository, use the installed version's CLI to validate the exact files that will be loaded:

```bash
yarn backstage-cli config:check --config app-config.yaml --config app-config.production.yaml
```

If the repository uses a wrapper script, pass the same config layers into that script. Inspect reported schema errors and paths, fix the source config, and re-run. Do not share `config:print` output publicly without verifying secret redaction.

## 3. Diagnosing Missing Environment Variables

### 3.1. How Config Substitution Works

Backstage supports referencing environment variables inside configuration files using `${VARIABLE}` syntax. For example:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
```

If the process lacks the referenced variable, the config loader may fail immediately upon load. Variable names are case-sensitive on Linux; `GITHUB_TOKEN` is different from `Github_Token`.

Some setups support default values via placeholder syntax such as `${VARIABLE:-default}`. Only use defaults for non-secret values with safe defaults, such as an appropriate timeout. Never set defaults for tokens, client secrets, signing keys, or backend auth secrets.

### 3.2. Inventory Required Variables

Before inspecting runtime, create an inventory:

| Variable | Purpose | Source | Required in Which Environments? |
|---|---|---|---|
| `GITHUB_TOKEN` | GitHub integration | Secret manager/Kubernetes Secret | Environments reading GitHub API |
| `GITHUB_CLIENT_ID` | GitHub OAuth | OAuth application config | Environments enabling GitHub sign-in |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth | Secret manager | Environments enabling GitHub sign-in |
| `BACKEND_SECRET` | Backend secret per deployment config | Secret manager | If referenced by config |
| `POSTGRES_HOST` | Plugin database | Runtime config/secret | If backend uses PostgreSQL |
| `TECHDOCS_STORAGE_URL` | Publisher/storage per architecture | Runtime config | If publisher needs a dedicated endpoint |

These are example variable names; use the exact names referenced by your actual config. Do not add variables to the required list if your plugins or environment do not use them.

### 3.3. Check Variable Existence Without Printing Values

PowerShell:

```powershell
$required = @("GITHUB_TOKEN", "GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET")
foreach ($name in $required) {
  $value = [Environment]::GetEnvironmentVariable($name)
  if ([string]::IsNullOrWhiteSpace($value)) {
    Write-Output "$name=MISSING"
  } else {
    Write-Output "$name=SET"
  }
}
```

Linux shell:

```bash
for name in GITHUB_TOKEN GITHUB_CLIENT_ID GITHUB_CLIENT_SECRET; do
  if printenv "$name" >/dev/null 2>&1 && [ -n "$(printenv "$name")" ]; then
    printf '%s=SET\n' "$name"
  else
    printf '%s=MISSING\n' "$name"
  fi
done
```

These commands only print presence status. Do not run bare `env`, `printenv` without arguments, or `echo $GITHUB_TOKEN` in shared logs; they can expose every secret.

### 3.4. Variable Exists on Host but Is Missing in Container

Host/terminal environment variables do not automatically appear inside containers. With Docker Compose, inspect `environment`, `env_file`, or secret integrations. Example mapping externally provided secrets:

```yaml
services:
  backstage:
    image: backstage-portal:latest
    environment:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      GITHUB_CLIENT_ID: ${GITHUB_CLIENT_ID}
      GITHUB_CLIENT_SECRET: ${GITHUB_CLIENT_SECRET}
```

Compose reads variables from the deploy environment to populate the container environment. Do not commit `.env` files containing secrets into the repository. For production, prefer a secret manager or platform secret mechanism over long-lived `.env` files.

### 3.5. Injecting Secrets into Kubernetes

Declare a separately managed Secret, then map keys into Pod env vars:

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
        - name: backend
          image: registry.example.com/platform/backstage@sha256:<verified-digest>
          ports:
            - name: http
              containerPort: 7007
          env:
            - name: GITHUB_TOKEN
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-token
            - name: GITHUB_CLIENT_ID
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-client-id
            - name: GITHUB_CLIENT_SECRET
              valueFrom:
                secretKeyRef:
                  name: backstage-secrets
                  key: github-client-secret
```

This manifest illustrates the mapping only and contains no Secret values. The `backstage-secrets` Secret must be created and managed via your cluster's security process, such as an external secret controller or secret manager integration. Never put secret values into Git.

Verify key names and env mapping:

```bash
kubectl -n backstage describe deployment backstage
kubectl -n backstage get pods -l app=backstage
kubectl -n backstage describe pod <backstage-pod>
```

To verify an env var inside the container without printing its value:

```bash
kubectl -n backstage exec deploy/backstage -- sh -c \
  'test -n "$GITHUB_TOKEN" && echo GITHUB_TOKEN=SET || echo GITHUB_TOKEN=MISSING'
```

If the image lacks a shell, use a safe startup diagnostic in the application or a reviewed init check. Never log env values.

### 3.6. Secret Changed, but the Process Still Uses the Old Value

Env vars are bound to the process when the container starts. Updating a Kubernetes Secret does not automatically update env vars of running containers. If the Secret is mapped to env vars, you must trigger new Pods via rollout/restart according to your deploy procedure. If the Secret is mounted as a file, the application must support file reloading and you must verify volume projection behavior.

Check the Deployment revision and Pod creation timestamps after updating the Secret. Do not restart all replicas simultaneously if doing so drops capacity or causes downtime; use a rolling restart and monitor readiness.

### 3.7. Distinguishing Missing Variables from Invalid Values

| Situation | Indicator | Resolution |
|---|---|---|
| Variable does not exist | Config loader reports unresolved placeholder | Provide the right env var to the process and restart |
| Variable exists but is empty | Startup or plugin reports empty credential | Check secret source/key mapping and rotation |
| Wrong variable name | Host has variable, process lacks referenced name | Cross-check exact spelling, case, and deployment manifest |
| Invalid credential | Plugin initializes, but API returns 401/403 | Verify token/client secret, scopes, expiry, and provider |
| Valid credential, wrong host | TLS/DNS/connection error | Check integration host, proxy, and network |
| New secret not yet loaded | Some Pods use old secret, new Pods use new secret | Compare Pod revisions and rollout state; replace Pods in a controlled way |

## 4. Distinguishing URLs in Backstage

### 4.1. Role of Each URL

| Config | Meaning | Production Example |
|---|---|---|
| `app.baseUrl` | Public URL of the frontend portal | `https://portal.example.com` |
| `backend.baseUrl` | Public URL used by browsers/providers to call backend | `https://portal.example.com` or `https://backstage-api.example.com` |
| `backend.listen.port` | Port the backend process listens on inside container/VM | `7007` |
| `backend.cors.origin` | Frontend origin allowed to call backend from a browser | `https://portal.example.com` |
| Ingress/Proxy upstream | Internal address where the proxy forwards requests | `http://backstage:7007` |

Example values assume frontend and backend share a host or backend has a dedicated host. `backend.baseUrl` must be reachable by external clients according to the actual topology; `backend.listen.port` can be an internal port not exposed directly to the public.

### 4.2. Single Host, Backend Behind `/api`

A common topology:

```text
Browser
  |
  v
https://portal.example.com
  |
  +-- /             -> Frontend static app
  |
  +-- /api/*        -> Reverse proxy -> http://backstage:7007/api/*
```

Illustrative config:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
```

In this same-origin model, the browser calls APIs via the portal host; the proxy routes `/api/*` to the backend. The proxy must preserve or rewrite paths according to actual configuration. Do not append `/api` to `backend.baseUrl` if the application's routing and callback construction already add `/api` on endpoints; inspect the final URL in browser network traffic and the OAuth provider.

### 4.3. Separate Hosts for Frontend and Backend

Another topology:

```text
Frontend: https://portal.example.com
Backend:  https://backstage-api.example.com
```

Illustrative config:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://backstage-api.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
```

Here `backend.cors.origin` is the frontend origin, not the backend URL. If multiple frontend origins are allowed, declare them according to the schema and policy of your Backstage version; allow only required origins.

### 4.4. Internal Listener Is Not the Public Base URL

`backend.listen.port: 7007` only controls the port the process binds inside the runtime. A Kubernetes Service may expose port 80 with targetPort 7007; Ingress may expose HTTPS 443. Do not set `backend.baseUrl` to `http://backstage:7007` if browsers outside the cluster cannot resolve the `backstage` hostname.

Conversely, do not bind the backend to a port different from `containerPort`, Service `targetPort`, or the port passed by the process start script. If the container listens on 7007 while the Service routes to 7000, the portal may load the frontend while API calls return 502.

### 4.5. URLs Must Agree on Scheme, Host, and Port

Check all three parts:

- Scheme: production public URLs are typically `https`; avoid generating `http` callbacks or links behind TLS termination.
- Host: use canonical domains; do not mix `localhost`, internal service DNS, and public domains.
- Port: public URLs typically use implicit 443/80; the internal listener can be 7007.

Avoid unnecessary trailing slashes in base URLs to prevent double slashes or URL joining bugs. With path prefixes, confirm explicitly whether the proxy preserves or rewrites the prefix and compare against actual URLs.

## 5. Configuring CORS and Reverse Proxy

### 5.1. CORS Origin Must Match the Frontend Origin

An origin consists of scheme, host, and port; paths are not part of an origin. `https://portal.example.com` differs from `http://portal.example.com` and from `https://portal.example.com:8443`.

Example configuration:

```yaml
backend:
  cors:
    origin: https://portal.example.com
    methods: [GET, HEAD, PATCH, POST, PUT, DELETE]
    credentials: true
```

If frontend and backend share a host behind a reverse proxy, browser requests may be same-origin and not require CORS for those routes. If the browser calls a different backend host, the backend must return CORS headers for the exact frontend origin. Never use wildcard `*` with credentialed requests; browsers reject that configuration.

### 5.2. Inspecting Preflight `OPTIONS`

Use browser DevTools to see which `OPTIONS` request fails. You can also test manually:

```bash
curl -i -X OPTIONS \
  'https://backstage-api.example.com/api/catalog/entities' \
  -H 'Origin: https://portal.example.com' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Verify the response has `Access-Control-Allow-Origin` matching the allowed origin, appropriate methods/headers, and `Access-Control-Allow-Credentials` set properly when using cookies/credentials. If traffic passes through an ingress, the proxy might block `OPTIONS` before reaching the backend; check proxy access logs too.

### 5.3. HTTPS Termination and Forwarded Headers

When TLS terminates at the ingress/load balancer, the backend may receive internal requests over HTTP. The reverse proxy must forward public request metadata accurately, especially host and scheme, usually via `X-Forwarded-Host` and `X-Forwarded-Proto` depending on topology. If the proxy sends scheme `http`, the backend or auth provider may emit HTTP redirects even though the user accessed HTTPS.

Do not trust forwarded headers from arbitrary direct clients. Only accept these headers from trusted proxies/load balancers; block direct proxy-bypass traffic if policy requires.

### 5.4. Path Rewrite Mistakes

Common errors:

- Browser requests `/api/catalog/...`, but ingress routes it to the frontend service instead of the backend.
- Proxy strips `/api` while the backend route still expects `/api`.
- Proxy prepends `/api` a second time, causing the backend to receive `/api/api/...`.
- `backend.baseUrl` points to a different path prefix than ingress.
- Health checks use the wrong path or are blocked by auth middleware.

Compare request paths across the browser, ingress access logs, and backend access logs. Identify which hop alters the path; do not modify plugin endpoints before verifying proxy rewrites.

## 6. Diagnosing OAuth and Redirect URL Mismatches

### 6.1. Callback URL Must Point to the Public Backend Route

An OAuth provider requires an exact registered callback URL. For the GitHub provider, the callback typically looks like:

```text
https://portal.example.com/api/auth/github/handler/frame
```

The callback path depends on the provider/flow and Backstage configuration. Use the URL actually generated by Backstage or the corresponding provider documentation; do not manually change `frame` to `redirect` if the active flow does not support it.

Example config:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
        callbackUrl: https://portal.example.com/api/auth/github/handler/frame
```

If frontend and backend sit on separate hosts, the callback normally lives on the backend public URL, e.g., `https://backstage-api.example.com/api/auth/github/handler/frame`. Verify that the auth provider config, `backend.baseUrl`, proxy route, and callback URL registered at the provider all match.

### 6.2. OAuth URL Mismatch Indicators

- Provider reports `redirect_uri_mismatch`.
- Provider redirects back to an old host or `localhost`.
- Callback returns 404/502 because ingress does not route `/api/auth/*` to backend.
- Callback uses HTTP while the provider requires HTTPS.
- Login starts, but state/cookie validation fails after redirect.
- Login succeeds, but the frontend does not receive the session due to differing origin/cookies.

### 6.3. Ordered Verification

1. Record the actual public frontend URL in the browser address bar.
2. Open the Network tab, find the request initiating OAuth, and inspect the `redirect_uri` sent to the provider.
3. Compare it with the callback URL in the provider console.
4. Verify `backend.baseUrl` and `callbackUrl` in the loaded config.
5. Inspect ingress routing for `/api/auth/*`, TLS, and forwarded headers.
6. After callback, inspect the response, cookie domain/secure/same-site attributes, and frontend origin against auth config.

Do not copy authorization codes, states, cookies, or access tokens into tickets. Record only sanitized hostnames/paths, status codes, timestamps, and request IDs.

## 7. Combined Sample Production Configuration

The example below uses the same public host for frontend/backend, runs the backend internally on port 7007, and configures GitHub integration/auth. Secrets are referenced strictly via env vars:

```yaml
app:
  baseUrl: https://portal.example.com

backend:
  baseUrl: https://portal.example.com
  listen:
    port: 7007
  cors:
    origin: https://portal.example.com
    credentials: true
  auth:
    keys:
      - secret: ${BACKEND_SECRET}

integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}

auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${GITHUB_CLIENT_ID}
        clientSecret: ${GITHUB_CLIENT_SECRET}
        callbackUrl: https://portal.example.com/api/auth/github/handler/frame
```

This is a skeleton configuration. Plugins and Backstage versions may require additional auth, catalog, database, TechDocs, or proxy configuration. Do not copy this template verbatim into production without verifying the actual schema and topology. `BACKEND_SECRET` must be a strong, stable secret managed and rotated per procedure; never use an example string.

## 8. Step-by-Step Diagnostic Workflow

```mermaid
flowchart TD
    A[Portal or plugin failure] --> B{Does backend start?}
    B -->|No| C[Check config layers, schema, and env vars]
    B -->|Yes| D{Does browser call the right URL?}
    D -->|No| E[Verify app.baseUrl, backend.baseUrl, and frontend build]
    D -->|Yes| F{Request blocked by CORS or redirect?}
    F -->|CORS| G[Check cors.origin, OPTIONS, and proxy]
    F -->|OAuth| H[Check callbackUrl, provider, and forwarded scheme]
    F -->|No| I[Check listener, Service targetPort, and API route]
    C --> J[Validate config and check secrets safely]
    E --> J
    G --> K[Controlled deploy]
    H --> K
    I --> K
    J --> K
    K --> L[Smoke test portal, API, auth, and plugins]
```

### Step 1 — Determine Impact and Scope

- Is the entire portal unreachable, or is only one plugin failing?
- Did the error appear after a deploy, secret change, domain change, ingress change, or provider config change?
- Are all replicas failing, or just one Pod?
- What differs between local, staging, and production?
- Are users currently logging in or running tasks affected?

Record the timestamp, release/build ID, namespace, Pod revision, and a request ID. If the incident affects the entire portal, communicate via your organization's status page/incident channel per procedure.

### Step 2 — Check Process and Listener

```bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage -o yaml
kubectl -n backstage logs deployment/backstage --since=20m
kubectl -n backstage get service backstage -o yaml
```

Inspect Pod Ready status, restart count, image digest, env mappings, `containerPort`, Service `port`/`targetPort`, and startup logs. If the backend listens on 7007 while the Service `targetPort` is 7000, fix the mapping after verifying the process config.

### Step 3 — Identify Actual Config Overlays

- Check which `--config` flags are passed by the command/entrypoint.
- Identify the overlay order.
- Verify config files are mounted at the right container paths.
- Compare the base config and production overlay for each failing key.
- Check whether `app-config.local.yaml` is being loaded in production.
- Check which config layers built the frontend bundle.

Do not read/print the full resolved config unless redacted. Compare relevant paths in a targeted way, such as `app.baseUrl`, `backend.baseUrl`, `backend.listen.port`, and `backend.cors.origin`.

### Step 4 — Check Environment Variables

- List `${...}` placeholders from the exact loaded config files.
- Cross-check names against Secret keys, env mappings, and the running process.
- Log only `SET/MISSING`, never values.
- Check whether secrets are empty, expired, or missing scopes.
- Verify whether Pods have been recreated after secret/env changes.

### Step 5 — Check Public URLs and Proxy

- Compare the browser URL with `app.baseUrl`.
- Verify the backend public URL and `backend.baseUrl`.
- Verify `backend.cors.origin` matches the frontend origin.
- Verify ingress `/` and `/api/*` route to the right service/path.
- Verify TLS, forwarded host/proto, and redirects.
- Verify the internal port, Service `targetPort`, and readiness path.

### Step 6 — Check Auth/Provider

- Compare the actual OAuth callback URL with the provider console.
- Verify client ID/secret are injected properly.
- Verify the provider environment key matches `auth.environment`.
- Verify the backend auth route and callback path through the proxy.
- Verify CORS/cookies/sessions after callback.

### Step 7 — Validate, Deploy, and Verify

1. Fix the appropriate config source or secret mapping.
2. Run `config:check` with the exact config layers.
3. Review the diff, especially URLs and secret references.
4. Deploy via canary/rolling rollout per your organization's procedure.
5. Verify new Pods load the config, listener, and health checks.
6. Open the portal via the public domain and test API, auth, and affected plugins.
7. Monitor error rates and roll back if regressions exceed thresholds.

## 9. Symptom and Isolation Reference Table

| Symptom | Possible Cause | Distinguishing Evidence | Resolution |
|---|---|---|---|
| Backend fails to start, reports missing config | Missing env var placeholder | Startup log names config path/variable | Supply env/secret to process, revalidate |
| Config parse/schema error | YAML indentation, wrong key, or wrong type | `config:check` points to error path | Fix source file and overlay |
| Works locally, fails in production | Production overlay not loaded or env differs | Command args and Pod env mapping | Fix entrypoint/deployment config |
| Secret updated, no effect | Stale Pod env or un-restarted process | Pod creation time/revision | Controlled rollout restart |
| Portal calls `localhost` | Frontend built with local base URL | Browser Network URL and build config | Rebuild frontend with right config or fix runtime injection |
| Browser reports CORS | Mismatched origin/scheme/port | OPTIONS response and browser console | Fix `backend.cors.origin`/proxy route |
| OAuth `redirect_uri_mismatch` | Callback URL differs from provider registration | `redirect_uri` in network request | Align backend base URL/callback/provider |
| OAuth redirects to HTTP | Proxy drops proto or base URL config wrong | `Location` header, forwarded proto | Fix TLS termination/forwarded headers |
| API 502 | Backend listener/Service targetPort/ingress upstream mismatch | Proxy log, Pod port, and Service targetPort | Align listener and routing |
| API 404 `/api/api/...` | Proxy rewrite or base path doubled | Request path at each hop | Fix rewrite/base path per topology |
| GitHub plugin 401 | Wrong/expired/under-scoped token | Provider response and secret version | Rotate token with right scope, restart Pod |
| Catalog link has wrong host | Wrong base URL or annotation/source URL | Rendered link and catalog entity | Fix source URL/canonical base URL |

## 10. Post-Fix Testing

### 10.1. Config Validation

- [ ] Environment-appropriate config files load in the intended order.
- [ ] `config:check` passes with the exact same config layers as production.
- [ ] No required placeholders remain unresolved.
- [ ] No secrets are printed in startup logs or config diagnostics.
- [ ] Schema/keys/types match the installed Backstage version and plugins.

### 10.2. Runtime and Network

- [ ] Backend listens on the right internal port.
- [ ] Service `targetPort` points to the right listener.
- [ ] Pods are Ready and health endpoints work.
- [ ] Frontend domain serves static app properly.
- [ ] API requests reach the right public backend route.
- [ ] Ingress/proxy preserves or rewrites paths as designed.
- [ ] TLS and forwarded scheme/host are accurate.

### 10.3. Browser, CORS, and Auth

- [ ] `app.baseUrl` matches the URL used by browsers.
- [ ] `backend.baseUrl` is reachable from clients/providers per topology.
- [ ] `backend.cors.origin` matches frontend origin when cross-origin.
- [ ] Preflight OPTIONS passes with required methods/headers.
- [ ] OAuth `redirect_uri` matches provider callback registration.
- [ ] Cookies/sessions are stored and sent with right domain/scheme.
- [ ] No redirects to localhost or internal hosts remain.

### 10.4. Plugins and Portal Workflows

- [ ] Catalog loads entities.
- [ ] GitHub integration reads repositories per granted permissions.
- [ ] Scaffolder loads templates and executes sandbox tasks.
- [ ] TechDocs loads/builds documentation.
- [ ] Plugin proxy calls the right upstream.
- [ ] Entity/repository/docs links use valid domains/paths.

### 10.5. Post-Deploy Observation

Monitor through an appropriate observation window:

- Backend startup/restarts and health.
- 4xx/5xx, timeouts, and latency by route.
- CORS preflight failures.
- OAuth callback failures and login completions.
- Plugin initialization/API errors.
- Catalog refreshes and Scaffolder task failures.
- Secret/authentication provider 401/403 responses.

If the portal loads but a critical workflow has not been tested yet, mark that workflow as Hold rather than marking the entire configuration Pass.

## 11. Kubernetes and Container Checklist

### 11.1. Deployment/Service/Ingress

Reconcile the following values:

| Component | Must Match |
|---|---|
| Container process port | `backend.listen.port` |
| Container port declaration | Actual listener |
| Service `targetPort` | Container port/listener |
| Ingress backend service port | Service `port` |
| Public TLS host | `app.baseUrl` and backend public host if same domain |
| Ingress `/api` route | Backend API path and rewrite policy |
| Frontend route `/` | Frontend static service |

Declaring `containerPort` does not automatically make the process listen on that port; listener config and command must still be right.

### 11.2. Secret Rotation

When rotating a token/client secret:

1. Create a new secret version in the secret manager.
2. Update the Kubernetes Secret/external secret reference.
3. Trigger a new rollout so processes pick up the new env vars if using env injection.
4. Wait for new Pods to become Ready.
5. Verify provider calls with a safe health/synthetic test.
6. Monitor 401/403 errors and revoke the old credential only once the rollout is stable.

Do not delete the old credential before confirming all replicas have switched to the new version, unless the credential was compromised and requires immediate revocation per incident procedure.

### 11.3. Config Rollback

If a new configuration prevents the backend from starting:

- Revert the config revision/Secret reference to a known-good state.
- Redeploy via rolling policy.
- Verify Pods reload the configuration and report healthy.
- Check the frontend bundle if the bug lies in static config; rolling back the backend will not fix a misbuilt frontend bundle.
- Save the diff and root cause to prevent recurrence.

Do not roll back to a compromised secret value; rotate/revoke it per security procedure.

## 12. Backstage Configuration Incident Runbook

| Step | Action | Evidence to Preserve |
|---|---|---|
| 1. Detect | Classify startup, API, CORS, OAuth, or plugin issue | Alert, request ID, timestamp |
| 2. Scope | Identify affected environment, release, replicas, and workflows | Pod revision, build ID, impact |
| 3. Config source | Identify actual config files and merge order loaded | Command args/entrypoint, config revision |
| 4. Env check | Check placeholders and secret mappings, log only SET/MISSING | Variable inventory, secret version |
| 5. URL map | Cross-check app/backend/listener/CORS/ingress | URL matrix, proxy route, TLS state |
| 6. Provider | Check callback URL, OAuth provider, and integration | Callback path, status code, provider config revision |
| 7. Validate | Run schema/config validation and review diff | Redacted `config:check` output |
| 8. Recover | Deploy correct config/secret or roll back revision | Deployment revision, Pod health |
| 9. Verify | Test portal, API, auth, and plugin workflows | Synthetic result, browser/network evidence |
| 10. Close | Document root cause, impact, and action owners | Incident report, follow-up |

### 12.1. Incident Closure Criteria

- Backend and frontend are running the right config revision.
- No required placeholders remain missing.
- Correct secret version is loaded across all replicas.
- Base URLs, CORS, ingress paths, and TLS are consistent.
- OAuth callback and sign-in workflows succeed.
- Affected Catalog/Scaffolder/TechDocs or plugins have been verified.
- Error rates and latency have returned within thresholds across the observation window.
- No secrets were exposed in logs/tickets; if any were, rotation/revocation has been completed.

### 12.2. Root Cause Classification

- **Confirmed:** logs/config diffs/requests prove the cause.
- **Contributing factor:** worsened the outage but was not the initial trigger.
- **Hypothesis:** indicators exist, but further testing or telemetry is needed.
- **Unknown:** missing logs, config revisions, or request traces to conclude.

Example: "The production frontend was built from `app-config.yaml` with `app.baseUrl` set to localhost because the build pipeline failed to load the production overlay. The backend used the right public URL, so backend APIs worked while browsers called localhost. Rebuilt the frontend with the production overlay, verified Network requests, and login succeeded." Only use this conclusion if build manifests and browser traces prove it.

## 13. Practice Exercises

### Exercise 1 — Missing Environment Variable in Kubernetes

Backend fails to start with an error unable to resolve `${GITHUB_TOKEN}`. The token exists in the secret manager, but the Pod does not receive the variable. List the checkpoints in order.

**Hint:** check Secret sync/controller, Secret name/key, Deployment `secretKeyRef`, env var name, Pod revision, and container process. Verify only `SET/MISSING`, never print the token. Once the mapping is fixed, create new Pods so the env var is loaded.

### Exercise 2 — Incorrect CORS Origin

Frontend runs at `https://portal.example.com`, public backend is `https://backstage-api.example.com`, but `backend.cors.origin` is `http://localhost:3000`. The browser reports CORS errors. Identify the value to change and how to verify it.

**Hint:** the origin must be `https://portal.example.com`; inspect OPTIONS preflight, `Access-Control-Allow-Origin`, and credentials. Do not use a wildcard when sending credentials.

### Exercise 3 — OAuth Callback Using HTTP

Users open the portal via HTTPS, but the OAuth provider receives callback `http://portal.example.com/api/auth/github/handler/frame`. Identify which layers could generate the wrong URL.

**Hint:** `backend.baseUrl`, `callbackUrl`, ingress TLS termination, and `X-Forwarded-Proto`. Compare the actual `redirect_uri` against provider registration and verify proxy trust.

### Exercise 4 — Service Port Mismatch with Listener

Backstage backend listens on port 7007, but Kubernetes Service `targetPort` is 7000. The portal loads, yet API calls return 502. Explain how to verify and fix it.

**Hint:** check the process listener, `containerPort`, Service `port`/`targetPort`, ingress upstream, and access logs. Align `targetPort` with the port the process actually listens on; `containerPort` is metadata only and does not change the listener.

### Exercise 5 — New Secret Not Yet Applied

The GitHub token was rotated in the Kubernetes Secret, yet some replicas still return 401. Identify possible causes and a safe completion workflow.

**Hint:** env injection does not update running processes; some Pods have not restarted or the rollout was uneven. Trigger a controlled rollout, verify all replicas use the new Secret version via a synthetic GitHub API call, then revoke the old token per policy.

## 14. Prevention Checklist

### Configuration Management

- [ ] Clear base config file and environment-specific overlays.
- [ ] Production entrypoint loads the right files in the right order.
- [ ] Config is schema-validated prior to deploy.
- [ ] Local config is prevented from overriding production.
- [ ] Frontend build and backend runtime use the proper config sources.

### Environment and Secrets

- [ ] All required placeholders are inventoried with defined sources.
- [ ] Variable names, Secret keys, and env mappings match exactly.
- [ ] Secrets do not appear in Git, frontend bundles, logs, or task outputs.
- [ ] Secret rotation includes rollout/reload and verification across all replicas.
- [ ] No weak defaults exist for credentials or signing secrets.

### URLs, Proxy, and Auth

- [ ] `app.baseUrl` matches the frontend public URL.
- [ ] `backend.baseUrl` is a reachable public backend URL.
- [ ] `backend.listen.port` matches the process and Service `targetPort`.
- [ ] `backend.cors.origin` matches the frontend origin when cross-origin.
- [ ] Ingress `/api` routing/rewriting is accurate.
- [ ] TLS and forwarded host/proto are configured properly.
- [ ] OAuth callback URL matches provider registration.
- [ ] No redirects to localhost or internal hosts occur.

### Verification and Operations

- [ ] Smoke tests exist for portal, backend API, catalog, and auth.
- [ ] Alerts exist for startup failures, 5xx, CORS/OAuth, and plugin errors.
- [ ] Release/config revisions appear in logs and deployment metadata.
- [ ] Separate rollback paths exist for config and frontend bundles when needed.
- [ ] Designated owners maintain config schemas, secret rotation, and canonical domains.

## Key Takeaways

- Identify actual loaded config files and override precedence before changing values.
- The backend usually loads config at process start; env/Secret updates require new processes if injected as env vars.
- Traditional static frontend bundles may bake in build-time config; runtime env changes do not necessarily update existing bundles.
- Do not print secrets to inspect them; log only `SET/MISSING` status and source versions.
- `app.baseUrl`, `backend.baseUrl`, `backend.listen.port`, and `backend.cors.origin` serve distinct roles.
- Public URLs must align on scheme, host, and port; internal listeners are not browser-accessible addresses.
- CORS origin must match the frontend origin; never use wildcards with credentialed requests.
- OAuth callbacks, ingress paths, TLS termination, and forwarded headers must resolve to the same public URL.
- Trace requests across browser, proxy logs, and backend logs using the same timestamp/request ID to pinpoint the faulty hop.
- Close incidents only after portal, API, auth, and relevant plugin workflows are verified post-deploy.
