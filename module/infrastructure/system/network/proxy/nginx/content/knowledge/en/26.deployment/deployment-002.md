# Generating Configuration from Templates and Handling Container Environment Variables

An Nginx container often has to run across multiple environments: developer machines, staging, and production. Hostnames, backend ports, upload limits, and some operational parameters can differ across environments. Maintaining a separate configuration file for each environment makes updates prone to drift and hard to control. Templates let you keep a uniform Nginx structure and render configuration values when the container starts.

With the Nginx Docker Official Image, the entrypoint can use `envsubst` to substitute environment variables in template files. For example, `${NGINX_LISTEN_PORT}` is replaced by the port provided to the container. Nginx runtime variables such as `$host`, `$uri`, and `$remote_addr` must remain intact so Nginx evaluates them when handling requests. Therefore, you need to control exactly which variables are substituted, validate input values, and verify the rendered configuration file.

This lesson belongs to the **Deployment** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. The focus here is **generating configuration from templates and handling container environment variables**.

After studying this lesson, you will be able to:

- Explain why templated configuration suits container images used across multiple environments.
- Distinguish between container environment variables, template variables, and Nginx runtime variables.
- Use `envsubst` and the template mechanism of the Docker Official Image.
- Restrict the list of substituted variables using `NGINX_ENVSUBST_FILTER`.
- Set default values, validate hostnames/ports, and prevent unintended directive injection.
- Pass configuration via Docker Compose and Kubernetes ConfigMaps.
- Manage TLS certificates and secrets using file mounts or secret stores.
- Validate rendered configurations with `nginx -t` before serving requests.
- Update configurations properly when the environment or input variables change.

## 1. Why Are Templates Needed When Deploying Nginx?

Nginx configuration describes how the server listens, selects virtual hosts, processes locations, forwards requests to upstreams, and enforces limits. Most of this structure is identical across environments; a subset of values changes depending on where it runs.

### 1.1. Values That Commonly Change by Environment

| Value | Development | Staging | Production |
| --- | --- | --- | --- |
| Server name | localhost | staging.example.test | api.example.com |
| Backend host | app | app-staging | api.internal |
| Backend port | 3000 | 3000 | 8080 |
| Listen port in container | 8080 | 8080 | 8080 |
| Upload limit | 5m | 10m | 25m |
| Log level | debug or info | warn | error or warn |
| TLS certificate path | lab certificate | staging certificate | production certificate |

These are illustrative examples. Actual values must match your topology, policies, and backend capacity.

### 1.2. Static Configuration vs. Environment-Based Configuration

Static configuration embeds every value directly:

```nginx
server {
    listen 8080;
    server_name api.example.com;

    location / {
        proxy_pass http://api.internal:8080;
    }
}
```

Templated configuration leaves placeholders at the varying positions:

```nginx
server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    location / {
        proxy_pass http://${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
    }
}
```

When the container starts, a rendering tool replaces placeholders with the values supplied for the environment. The resulting file is standard Nginx configuration; Nginx does not need to understand template syntax.

### 1.3. Benefits of a Shared Template

- **Reduced drift:** environments use the same server/location/upstream structure.
- **Easier reviews:** structural Nginx changes stay in version control; environment values are supplied separately.
- **Image reuse:** the same image can run against different backends or hostnames.
- **Easier validation:** you can render and run `nginx -t` before sending traffic.
- **Consistent deployment:** Compose, Kubernetes, or orchestrators can supply the corresponding configuration values.

Templates do not automatically guarantee safe configuration. Invalid input values can still produce broken configurations or alter directive meanings. Validate values before rendering.

### 1.4. When Are Templates Unnecessary?

If configuration is completely identical across every environment, a static Nginx file baked into the image may be simpler and easier to control. Templates fit when a deliberate set of values changes; do not turn an entire configuration file into a string of placeholders just to make it "dynamic."

## 2. Three Types of Variables to Distinguish

The most common mistake when using Nginx templates is confusing container environment variables with Nginx request-runtime variables.

### 2.1. Container Environment Variables

Containers receive environment variables from Docker, Compose, Kubernetes, or another runtime. For example:

- `NGINX_LISTEN_PORT=8080`
- `NGINX_SERVER_NAME=api.example.com`
- `API_UPSTREAM_HOST=api.internal`
- `API_UPSTREAM_PORT=8080`

These variables exist in the entrypoint process environment at container startup. The templating tool reads them and substitutes matching placeholders in the configuration file.

### 2.2. Template Variables

Template variables are placeholders that the renderer searches for and replaces, for example:

```text
listen ${NGINX_LISTEN_PORT};
server_name ${NGINX_SERVER_NAME};
proxy_pass http://${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
```

The `${NAME}` syntax is commonly used with `envsubst`. This is not Nginx variable syntax. After rendering, placeholders must disappear from the output configuration file.

### 2.3. Nginx Runtime Variables

Nginx has its own variables, evaluated while processing requests:

| Nginx Variable | Meaning |
| --- | --- |
| `$host` | Request host according to Nginx precedence order |
| `$uri` | Current normalized URI |
| `$request_uri` | Original URI, including query string |
| `$remote_addr` | Client address as seen by Nginx |
| `$scheme` | Request scheme, typically http or https |
| `$request_method` | HTTP method |
| `$proxy_add_x_forwarded_for` | `X-Forwarded-For` value with the client address appended |
| `$server_name` | Name of the server handling the request |

These variables must remain in the configuration after rendering. For example:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

If the template engine replaces `$host` with an empty string, Nginx may start with wrong headers or report a configuration error.

### 2.4. The Nginx env Directive Is Not a Template Substitution Mechanism

Nginx has an `env` directive in the `main` context:

```nginx
env TZ;
env APP_MODE;
```

This directive preserves or sets environment variables so Nginx and certain modules can use them. By default, Nginx strips most environment variables inherited from its parent process, except `TZ`. Writing `env APP_MODE;` does not mean other directives can write `listen $APP_PORT;` to read environment variables automatically.

To inject environment values into directive configurations, render the file before Nginx reads it, or use a configuration mechanism/module designed for that purpose. See the Nginx `env` documentation referenced at the end of this lesson.

### 2.5. Quick Comparison Table

| Type | Example | Processed By | Timing |
| --- | --- | --- | --- |
| Container environment | `API_UPSTREAM_HOST=api` | Docker/Compose/Kubernetes/runtime | At container/pod creation |
| Template placeholder | `${API_UPSTREAM_HOST}` | `envsubst` or template renderer | Before Nginx starts |
| Nginx runtime variable | `$host`, `$uri` | Nginx and relevant modules | During request processing |
| Nginx env directive | `env TZ;` | Nginx main process/modules | During Nginx initialization |

Keeping a clear boundary between these types prevents accidental variable substitution and clarifies which layer must be restarted when a value changes.

## 3. The envsubst Mechanism in the Docker Official Image

The Nginx Docker Official Image provides a startup template processing workflow. This mechanism is useful when using the same image with different hostnames, backends, or ports across environments.

### 3.1. Default Template and Output Directories

Per the Docker Official Image documentation:

- Default template directory: `/etc/nginx/templates`.
- Default template suffix: `.template`.
- Default output directory: `/etc/nginx/conf.d`.
- Output files keep the relative name without the `.template` suffix.

Example:

```text
/etc/nginx/templates/default.conf.template
                 |
                 | envsubst
                 v
/etc/nginx/conf.d/default.conf
```

The `/etc/nginx/conf.d` directory is normally included by `nginx.conf` inside the `http` context. Therefore, output files must contain directives valid for the included context, typically `server` blocks.

### 3.2. First Template Example

Create `templates/default.conf.template`:

```nginx
upstream app_backend {
    server ${API_UPSTREAM_HOST}:${API_UPSTREAM_PORT};
    keepalive 32;
}

server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    client_max_body_size ${NGINX_CLIENT_MAX_BODY_SIZE};

    location / {
        proxy_pass http://app_backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location = /healthz {
        access_log off;
        return 200 "ok\n";
    }
}
```

The first four placeholders are environment values. `$host`, `$remote_addr`, `$proxy_add_x_forwarded_for`, and `$scheme` are Nginx runtime variables and must remain intact in the output file.

### 3.3. Image Template Control Variables

The Docker Official Image supports variables to configure the `envsubst` workflow:

| Variable | Default | Purpose |
| --- | --- | --- |
| `NGINX_ENVSUBST_TEMPLATE_DIR` | `/etc/nginx/templates` | Directory containing templates |
| `NGINX_ENVSUBST_TEMPLATE_SUFFIX` | `.template` | File suffix to process |
| `NGINX_ENVSUBST_OUTPUT_DIR` | `/etc/nginx/conf.d` | Directory to write rendered files |
| `NGINX_ENVSUBST_FILTER` | Empty string | Regex filtering allowed environment variable names |

If the template directory does not exist, the template script does nothing. The output directory must be writable by the container user. If running with a read-only root filesystem, provide a writable volume or tmpfs for the output directory and any runtime paths Nginx needs to write.

### 3.4. Restrict Substituted Variables with NGINX_ENVSUBST_FILTER

This is a critical setting for preserving Nginx runtime variables. When the filter is empty, the image script may include all currently set environment variable names in the substitution list. If the environment happens to define variables named `host`, `uri`, or `scheme`, the corresponding references in the template could be overwritten.

Set the filter using a variable name allowlist:

```yaml
environment:
  NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME|NGINX_CLIENT_MAX_BODY_SIZE|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
```

The regex uses `^` and `$` to match the full variable name. List only intended configuration variables; avoid overly broad filters like `.*` unless necessary.

### 3.5. Why Should You Avoid Unrestricted envsubst?

Suppose the container has `HOST`, `URI`, or `SCHEME` environment variables injected by another tool. If the template uses `$host`, `$uri`, or `$scheme` and the renderer substitutes every matching environment variable, Nginx variables can be replaced by environment values.

An explicit allowlist makes the template's intent easier to review:

- Only configuration placeholders with specific prefixes such as `NGINX_...` or `API_...` are substituted.
- Nginx runtime variables are not in the allowlist and are preserved.
- Newly added environment variables do not automatically become permitted placeholders.

### 3.6. envsubst Does Not Support Shell Default Expressions

`envsubst` substitutes variables by name; it does not evaluate full shell parameter expansion syntax. Do not rely on the following form to set defaults inside templates:

```nginx
listen ${NGINX_LISTEN_PORT:-8080};
```

Supply default values from Compose, manifests, or an environment-validation script before rendering. That keeps templates simple, using plain placeholders such as `${NGINX_LISTEN_PORT}`.

### 3.7. Stream Template Files

The Docker Official Image also supports a separate suffix and directory for stream templates. This workflow is for TCP/UDP configuration in the `stream` context, with dedicated environment variables for selecting the template/output directories. Use it only when your deployed image/version includes the supporting script and `nginx.conf` has or can add an appropriate `stream` block.

Do not place `stream` directives in a file included inside the `http` context; the directive context must match the include location.

## 4. Building Docker Images and Compose

A controllable workflow is to bake templates into the image or mount them read-only, then supply environment variables at container creation time.

### 4.1. Example Directory Structure

```text
nginx-deploy/
├── compose.yaml
├── .env
└── templates/
    └── default.conf.template
```

Keep templates in version control. The `.env` file holds environment values for Compose and should not contain production credentials or private keys.

### 4.2. Example compose.yaml

```yaml
services:
  app:
    image: example/api:1.4.0
    expose:
      - "3000"

  proxy:
    image: nginx:stable
    ports:
      - "8080:8080"
    depends_on:
      - app
    environment:
      NGINX_LISTEN_PORT: "8080"
      NGINX_SERVER_NAME: ${NGINX_SERVER_NAME:-localhost}
      NGINX_CLIENT_MAX_BODY_SIZE: ${NGINX_CLIENT_MAX_BODY_SIZE:-10m}
      API_UPSTREAM_HOST: app
      API_UPSTREAM_PORT: "3000"
      NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME|NGINX_CLIENT_MAX_BODY_SIZE|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
    volumes:
      - ./templates:/etc/nginx/templates:ro
```

Both `app` and `proxy` services sit on the same default Compose network; Nginx can resolve the `app` service name. `depends_on` controls container startup order but does not guarantee the application is ready to accept requests. If the backend needs readiness gating, use healthchecks and appropriate wait/retry policies.

The `nginx:stable` tag illustrates image declaration. Production should pin a specific version or verified digest so a fresh pull does not alter behavior.

### 4.3. Distinguishing .env, env_file, and environment

Docker Compose has three easily confused concepts:

- The `.env` file in the project directory typically supplies values for Compose to interpolate `${VAR}` expressions in `compose.yaml`.
- `environment`: declares variables injected directly into the container environment.
- `env_file`: reads a file and injects its variables into the container environment.

Example `.env`:

```dotenv
NGINX_SERVER_NAME=staging.example.test
NGINX_CLIENT_MAX_BODY_SIZE=20m
```

Compose uses these two values in the `environment` section. Simply creating `.env` does not automatically expose every variable in the file inside the container; reference them under `environment` or use `env_file`.

### 4.4. Starting Up and Inspecting Rendered Configuration

Run:

```bash
docker compose config
docker compose up -d
docker compose logs proxy
docker compose exec proxy nginx -t
docker compose exec proxy nginx -T
```

`docker compose config` prints the Compose configuration after interpolation, so avoid putting secrets into Compose variables if you do not want them in output. `nginx -t` validates syntax and opens referenced files. `nginx -T` prints the full included configuration; run it only in terminals with appropriate access controls because output can reveal sensitive values if anyone embedded secrets in config.

You can send test requests:

```bash
curl -i http://127.0.0.1:8080/healthz
curl -i -H 'Host: staging.example.test' http://127.0.0.1:8080/
```

### 4.5. Mount Templates Read-Only; Output Must Be Writable

Mounting templates with `:ro` prevents the container from modifying source files. However, the `envsubst` script must write the rendered file into the output directory. If you mount all of `/etc/nginx` read-only or run the container with a read-only root filesystem without providing a writable area, rendering will fail.

If a read-only filesystem is required, mount a writable output directory or appropriate tmpfs, and provide any runtime directories Nginx needs such as PID, cache, and temporary paths. Verify permissions for the image's actual user, especially with unprivileged images.

### 4.6. Templates in Image vs. Bind Mount?

| Approach | Suitable When | Notes |
| --- | --- | --- |
| COPY templates into image | Templates are part of the release | Changing templates requires building and releasing a new image |
| Read-only bind mount | Development or externally managed configs | Must manage versions and host file permissions |
| ConfigMap mount | Kubernetes or orchestration environments | Updating a ConfigMap does not ensure Nginx re-renders/reloads automatically |
| Volume/template artifact | Pipeline supplies versioned configs | Must ensure compatibility with image and release |

In production, you should know exactly which template version produced the running Nginx file. You can log the image tag, release ID, or config checksum at startup without logging secrets.

## 5. Setting Defaults and Validating Values Before Rendering

`envsubst` performs string substitution; it does not validate hostnames, ports, or Nginx syntax. If an input value contains configuration control characters, the substituted content can alter directives or produce invalid configuration.

### 5.1. Why Validate?

Suppose a template contains:

```nginx
server_name ${NGINX_SERVER_NAME};
```

A normal value is `api.example.com`. If an untrusted configuration source provides a value containing semicolons, braces, or newlines, the rendered result can inject extra directives into the config file.

Never pass end-user-controlled data directly into template variables. These values must come from reviewed deployment configuration and be validated against expected formats.

### 5.2. Using .envsh to Set Defaults Before envsubst

The Docker Official Image executes scripts in `/docker-entrypoint.d/` in lexical order. Files ending in `.envsh` are sourced into the entrypoint process; exported variables are available to subsequent scripts. Place a validation script before `20-envsubst-on-templates.sh`, such as `10-validate-env.envsh`.

Example:

```sh
#!/bin/sh
set -eu

NGINX_LISTEN_PORT="${NGINX_LISTEN_PORT:-8080}"
NGINX_SERVER_NAME="${NGINX_SERVER_NAME:-localhost}"
API_UPSTREAM_HOST="${API_UPSTREAM_HOST:-app}"
API_UPSTREAM_PORT="${API_UPSTREAM_PORT:-3000}"
NGINX_CLIENT_MAX_BODY_SIZE="${NGINX_CLIENT_MAX_BODY_SIZE:-10m}"

export NGINX_LISTEN_PORT
export NGINX_SERVER_NAME
export API_UPSTREAM_HOST
export API_UPSTREAM_PORT
export NGINX_CLIENT_MAX_BODY_SIZE

case "$NGINX_LISTEN_PORT" in
    ''|*[!0-9]*)
        echo "NGINX_LISTEN_PORT must be numeric" >&2
        exit 1
        ;;
esac

if [ "$NGINX_LISTEN_PORT" -lt 1 ] || [ "$NGINX_LISTEN_PORT" -gt 65535 ]; then
    echo "NGINX_LISTEN_PORT must be between 1 and 65535" >&2
    exit 1
fi

case "$API_UPSTREAM_PORT" in
    ''|*[!0-9]*)
        echo "API_UPSTREAM_PORT must be numeric" >&2
        exit 1
        ;;
esac

if [ "$API_UPSTREAM_PORT" -lt 1 ] || [ "$API_UPSTREAM_PORT" -gt 65535 ]; then
    echo "API_UPSTREAM_PORT must be between 1 and 65535" >&2
    exit 1
fi

if ! printf '%s\n' "$NGINX_CLIENT_MAX_BODY_SIZE" | grep -Eq '^[0-9]+([kKmMgG])?$'; then
    echo "NGINX_CLIENT_MAX_BODY_SIZE must be a number with an optional k, m, or g suffix" >&2
    exit 1
fi

case "$NGINX_SERVER_NAME" in
    ''|*[!A-Za-z0-9.-]*)
        echo "NGINX_SERVER_NAME contains unsupported characters" >&2
        exit 1
        ;;
esac

case "$API_UPSTREAM_HOST" in
    ''|*[!A-Za-z0-9.-]*)
        echo "API_UPSTREAM_HOST contains unsupported characters" >&2
        exit 1
        ;;
esac
```

This script sets defaults and restricts hostnames to alphanumeric characters, dots, and hyphens, and ports to 1–65535. If adding variables like upload size, log level, or TLS paths, define dedicated allowlists and validation rules. Always still run `nginx -t` because string validation does not replace the Nginx parser.

### 5.3. Why Use .envsh Instead of .sh?

The official entrypoint handles the two extensions differently:

- `.envsh` files are sourced into the current shell.
- `.sh` files are executed in a separate subshell process.

If a `.sh` script exports a variable, that variable does not automatically persist in the entrypoint process once the script exits. Therefore, use `.envsh` for setting defaults/variables that `20-envsubst-on-templates.sh` must inherit. `.envsh` scripts must have executable permissions per image conventions.

### 5.4. Additional Configuration Validation Rules

| Variable | Recommended Rule |
| --- | --- |
| `NGINX_LISTEN_PORT` | Integers 1–65535 only |
| `API_UPSTREAM_PORT` | Integers 1–65535 only |
| `NGINX_SERVER_NAME` | Allowlisted hostname; reject spaces, `;`, `{`, `}`, or newlines |
| `API_UPSTREAM_HOST` | Environment-convention DNS/service name; reject directive syntax |
| `NGINX_CLIENT_MAX_BODY_SIZE` | Accept only Nginx-supported sizes like `10m`; verify with `nginx -t` |
| `NGINX_LOG_LEVEL` | Pick from allowlist such as `error`, `warn`, `notice`, `info` |
| TLS file path | Fixed path or within a controlled mount directory |

Whenever possible, hardcode values in templates for directives that do not need to vary. Each additional placeholder increases the number of inputs to validate and possible states.

### 5.5. Do Not Treat envsubst as an Nginx Escaper

`envsubst` does not know whether a value is being inserted into a hostname, quoted string, path, or directive. It does not quote or escape spaces, semicolons, braces, or newlines according to Nginx syntax.

Therefore:

- Only use variables for simple, validated formats.
- Never pass free-form user input into templates.
- Do not inject multiple directives from a single variable.
- For complex strings, generate config files using a syntax/escaping-aware program or keep values fixed in reviewed files.
- Always validate output files with `nginx -t` before starting or reloading.

### 5.6. Handling Missing Values

If a required variable has no default, fail the entrypoint with a short, clear message. Do not let unsubstituted placeholders reach Nginx. You can add an output check scanning for `${` or remaining expected placeholders, while avoiding printing full variable values to logs.

## 6. Managing Secrets and Generated Config Files

Not every environment value is a secret. Hostnames, listen ports, and service names are regular configuration. Passwords, API keys, private keys, session secrets, and tokens must be managed via secret mechanisms.

### 6.1. Do Not Embed Secrets into Templates or Generated Configs

Avoid patterns like:

```nginx
# Not recommended:
proxy_set_header Authorization "Bearer ${UPSTREAM_API_TOKEN}";
proxy_set_header X-API-Key "${UPSTREAM_API_KEY}";
```

When rendered, the secret appears on the filesystem in the config file. That file can be read by anyone with container access, copied into images/volumes, displayed via `nginx -T`, collected in support bundles, or linger after environment variables change.

Templates should reference paths to mounted credential files if Nginx genuinely needs to read them. Secret contents should come from Docker/Kubernetes secret mechanisms or a secret manager.

### 6.2. Environment Variables Are Not a Secret Store

Environment variables are convenient for configuration, but should not be treated as a secret vault. They can show up in `docker inspect`, Compose config outputs, workload metadata, process environments, or debug logs.

Do not use `environment:` for private keys, passwords, or long-lived tokens when the platform offers suitable secret/file mounts. If an application must accept a secret via environment variables, restrict runtime admin access, do not dump `env`, do not log variables, and plan regular rotation.

### 6.3. Docker Compose Secrets

Example:

```yaml
services:
  proxy:
    image: nginx:stable
    secrets:
      - upstream_token
    volumes:
      - ./templates:/etc/nginx/templates:ro

secrets:
  upstream_token:
    file: ./secrets/upstream_token.txt
```

Compose mounts the secret under `/run/secrets/upstream_token` inside the container. Nginx configuration can reference the file if the directive/module supports reading it. Do not read the secret and interpolate its contents into a template or print it to logs.

In single-host Docker Compose setups, understand the platform's secret protection and file access permissions. Never commit secret files to the repository; commit only the secret names structure and instructions for provisioning secrets through managed channels.

### 6.4. TLS Certificates and Private Keys

Nginx typically needs certificate/key paths in configuration:

```nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
```

Templates can keep fixed paths if every environment mounts them at the same location. Mount certificates and private keys read-only into the container; do not put PEM contents into environment variables or template files. Restrict read permissions on private keys to the required user/process.

### 6.5. Kubernetes ConfigMap and Secret

Use ConfigMaps for templates and non-sensitive settings; use Secrets for credentials and private keys. Abbreviated Deployment example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-proxy
spec:
  replicas: 2
  selector:
    matchLabels:
      app: nginx-proxy
  template:
    metadata:
      labels:
        app: nginx-proxy
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          env:
            - name: NGINX_SERVER_NAME
              valueFrom:
                configMapKeyRef:
                  name: nginx-settings
                  key: server-name
            - name: NGINX_LISTEN_PORT
              value: "8080"
            - name: API_UPSTREAM_HOST
              value: "api-service"
            - name: API_UPSTREAM_PORT
              value: "3000"
            - name: NGINX_ENVSUBST_FILTER
              value: "^(NGINX_SERVER_NAME|NGINX_LISTEN_PORT|API_UPSTREAM_HOST|API_UPSTREAM_PORT)$"
          volumeMounts:
            - name: templates
              mountPath: /etc/nginx/templates
              readOnly: true
            - name: tls
              mountPath: /etc/nginx/tls
              readOnly: true
      volumes:
        - name: templates
          configMap:
            name: nginx-template
        - name: tls
          secret:
            secretName: nginx-tls
            defaultMode: 0440
```

ConfigMap/Secret names and the image are examples. The DNS name `api-service` must exist in the appropriate namespace and ports must match the Service/Pod. For non-root workloads, verify `runAsUser`, `runAsGroup`, `fsGroup`, and secret file permissions so Nginx can read the private key without granting excessive access.

Kubernetes Secrets store data base64-encoded in manifests/APIs; base64 is not encryption. Production requires encryption at rest for Secrets in the cluster datastore, strict RBAC, protected backups, and consideration of an external secret manager where appropriate.

### 6.6. Updating a ConfigMap/Secret Does Not Automatically Re-render Config

Environment variables are loaded when the container is created. Modifying a ConfigMap/Secret used for environment variables does not update the running process's environment; new pods/containers must be created.

ConfigMap volume mounts can update via Kubernetes mechanisms, but the `envsubst` script only runs at entrypoint startup. Changing the mounted template file does not automatically re-render the output file or reload Nginx. Use `rollout restart` or a controller/checksum mechanism to recreate pods when configuration changes.

Secret volumes can be updated by the platform, yet Nginx may still need a reload to load the new certificate/key. Rollout designs must account for file contents, permissions, and reload timing.

## 7. Validating Rendered Files and Starting Nginx Safely

Successful rendering does not mean the configuration is correct. Verify outputs, certificate paths, upstreams, and directive contexts before Nginx serves traffic.

### 7.1. Validate Configuration After envsubst

After the image renders templates, run:

```bash
nginx -t
```

Nginx checks syntax and attempts to open referenced files. If invalid, startup must fail so the orchestrator marks the container/pod unready.

### 7.2. Add a Post-envsubst Check Step

With the Docker Official Image, you can add `90-nginx-config-test.sh` to `/docker-entrypoint.d/` to run after `20-envsubst-on-templates.sh`:

```sh
#!/bin/sh
set -eu

nginx -t
```

Ensure the script is executable. The official entrypoint runs scripts in lexical order; numbering it `90` ensures validation runs after template generation. Recheck behavior when changing base images or using custom entrypoints, as script ordering is an image implementation detail.

### 7.3. Do Not Dump Configs That Might Contain Secrets

`nginx -T` is useful for inspecting the entire configuration after includes. However, output goes to the terminal and may be captured in CI logs, shell history, or support bundles. Never embed secrets in config files; when using `nginx -T`, restrict output access and do not store it in public artifacts.

You can check for leftover placeholders by searching the output file for expected template variable names without printing environment values to logs. When debugging, print only the missing variable name and corresponding template file.

### 7.4. Verify Upstream Connectivity

`nginx -t` does not prove backends are serving. After container startup, verify:

- DNS/service names resolve from the container network.
- Upstream ports are listening and network policies permit connections.
- Backend health/readiness is passing.
- Virtual hosts and `Host` headers sent to the backend are correct.
- Health endpoints return expected statuses.
- TLS verification and certificate chains are valid when proxying over HTTPS.

Use `curl` from the container or a debug container on the same network to verify the path. Never print `Authorization` headers or cookies during debug commands.

### 7.5. Updating Configuration: Render, Test, Then Reload

For self-managed templating workflows, the safe sequence is:

1. Receive validated configuration inputs.
2. Render the template to a temporary file on the same filesystem.
3. Verify required placeholders have been substituted.
4. Run `nginx -t` against the new file/config.
5. If PASS, atomically replace the target file.
6. Send `nginx -s reload` or reload signal to the right instance.
7. Check logs and health endpoints after reload.
8. If failed, keep the old config and roll back.

By default, the Docker Official Image renders on container startup; running `nginx -s reload` only rereads current config files and does not re-run `envsubst`. If environment variables change, recreate the container/pod or implement an explicit render step before reloading.

### 7.6. Use Temporary Files and Atomic Replacement

With custom renderers, write to a temporary file and rename within the same filesystem after validation. Never overwrite active config files piecemeal, as Nginx or another process might read incomplete contents.

Avoid arbitrary `sed`/shell string replacements on production config files without escaping rules and tests. Use a template renderer with an allowlist, validate inputs, and keep rendered artifacts for comparison/rollback.

### 7.7. Reload or Recreate Container?

| Change | How to Apply |
| --- | --- |
| Rendered `.conf` file changed | `nginx -t` then reload Nginx |
| Container environment variable changed | Recreate container/pod to load new environment and re-render |
| Live-mounted template changed | Re-run renderer, test, then reload; or recreate container |
| Packaged image/template changed | Build/pull new image and roll out |
| Mounted certificate file changed | Check permissions/chain, then reload Nginx once new files are ready |
| Secret/ConfigMap used as environment changed | Roll out new container/pod |

Do not repeatedly restart Nginx to "test" configs. Validate files, run tests, and only then reload or recreate at the appropriate layer.

## 8. DNS and Upstreams in Container Environments

Templates commonly receive service names as upstream hosts, such as `app` in Compose or `api-service` in Kubernetes. Understand when Nginx resolves DNS and how platform service discovery works.

### 8.1. Use Service Names Instead of Fixed IPs

Example:

```nginx
upstream app_backend {
    server app:3000;
}
```

The name `app` is resolved by Docker Compose on the internal network. Do not hardcode static container IPs because IPs can change when containers are recreated.

In Kubernetes, Service DNS is generally more stable than Pod IPs. Point Nginx configuration to the Service name and published Service port.

### 8.2. DNS Resolution Does Not Automatically Update in Every Config

A hostname inside an upstream `server` directive may be resolved by Nginx at config load time. If backend addresses change, not every Nginx configuration immediately re-resolves them. Behavior depends on directives, version, and resolver configuration.

Approaches include:

- Using stable orchestrator DNS/service names.
- Recreating/reloading Nginx when backend endpoints change if config resolves at load time.
- Using `resolver` and dynamic upstream resolution supported by your running Nginx version.
- Monitoring DNS/upstream errors and readiness after rollouts.

Do not replace service names with static IPs just to work around transient resolution errors.

### 8.3. Example Resolver for Dynamic Hostnames

In Nginx Open Source starting from version 1.27.3, you can use `resolver` and the `resolve` parameter in an upstream `server` to track DNS changes without restarting Nginx. Example:

```nginx
http {
    resolver 127.0.0.11 valid=10s;
    resolver_timeout 5s;

    upstream app_backend {
        zone app_backend 64k;
        server app:3000 resolve;
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

`127.0.0.11` is the standard DNS address in Docker Engine networks; it does not apply by default to Kubernetes or every runtime. Kubernetes typically uses the cluster's DNS service IP. Before Nginx 1.27.3, the `resolve` parameter was only available in the commercial subscription; check your running version and edition.

If dynamic endpoint updates are not needed, a controlled rollout/reload is often simpler.

## 9. Lab: Render Templates in Docker and Verify Runtime Variables

This lab runs an Nginx container on loopback, creates a template using environment variables and Nginx runtime variables, and verifies the output file. Use only test values; do not pass real secrets into the environment.

The lab requires Docker Engine and the Docker Compose plugin.

### 9.1. Create Directories

```bash
mkdir -p nginx-template-lab/templates
cd nginx-template-lab
```

Create `templates/default.conf.template`:

```nginx
server {
    listen ${NGINX_LISTEN_PORT};
    server_name ${NGINX_SERVER_NAME};

    location / {
        default_type text/plain;
        return 200 "server=$server_name host=$host uri=$uri\n";
    }
}
```

The template has two environment placeholders and three Nginx runtime variables in the response body.

### 9.2. Create compose.yaml

```yaml
services:
  proxy:
    image: nginx:stable
    ports:
      - "18088:8080"
    environment:
      NGINX_LISTEN_PORT: "8080"
      NGINX_SERVER_NAME: lab.example.test
      NGINX_ENVSUBST_FILTER: "^(NGINX_LISTEN_PORT|NGINX_SERVER_NAME)$"
    volumes:
      - ./templates:/etc/nginx/templates:ro
```

The host port is 18088; the Nginx port inside the container is 8080. The filter allows replacing only the two template variables.

### 9.3. Start and Verify

```bash
docker compose config
docker compose up -d
docker compose logs proxy
docker compose exec proxy nginx -t
```

Inspect the rendered file:

```bash
docker compose exec proxy cat /etc/nginx/conf.d/default.conf
```

The result must contain `listen 8080;` and `server_name lab.example.test;`. The variables `$server_name`, `$host`, and `$uri` must remain intact.

### 9.4. Send a Request

```bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1:18088/
```

The response body should show that Nginx evaluated the runtime variables, e.g., `server=lab.example.test host=lab.example.test uri=/`.

### 9.5. Verify the Filter Protects Runtime Variables

To demonstrate accidental substitution, add an environment variable named `host` in Compose and remove or overly widen the filter. Re-render in a fresh test container. If `host` is included in the substitution list, the `$host` reference can be overwritten by the environment value.

Restore the allowlist filter, recreate the container, and verify `$host` remains intact. Do not perform this experiment on production containers.

### 9.6. Test Invalid Values

Try setting `NGINX_LISTEN_PORT` to a non-numeric string. With the validation script from section 5, the entrypoint must halt before `envsubst` runs. Without validation, `nginx -t` typically catches the invalid `listen` directive and the container fails to start normally.

Try adding a hostname containing a semicolon or space; the allowlist script must reject it. Do not test with credentials or sensitive data.

### 9.7. Stop the Lab

```bash
docker compose down
```

Only remove the lab directory after confirming the right path and that no needed files remain.

## 10. Common Errors and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Template not rendered | Wrong directory, suffix, or not using Docker Official Image entrypoint | Check `/etc/nginx/templates`, suffix, and image |
| Output file missing | Output directory not writable or no matching templates | Check `NGINX_ENVSUBST_OUTPUT_DIR` and user permissions; entrypoint may log error and skip render |
| Placeholder `${VAR}` remains | Variable missing from environment or filter mismatch | Check variable name, Compose environment, and filter regex |
| `$host` or `$uri` disappeared | Filter too broad or colliding environment variable name | Restrict `NGINX_ENVSUBST_FILTER` with an allowlist |
| Default value does not work | Using `${VAR:-default}` directly with `envsubst` | Set defaults in Compose, manifests, or `.envsh` |
| Nginx reports unknown variable | Unrendered placeholder or runtime variable invalid in context | Read error line and inspect output file |
| Nginx reports invalid number of arguments | Value contains spaces or directive delimiters | Validate inputs and do not inject free-form data |
| Nginx reports unexpected `}` or directive | Input value injects structural characters | Allow only allowlisted hostnames/ports |
| Container restarts continuously | `nginx -t` failed or referenced upstream/file invalid | Check entrypoint stderr/logs and inspect output |
| Compose has variable but container misses it | `.env` only used for interpolation, not passed via `environment`/`env_file` | Inspect created container configuration |
| Backend fails to resolve | Wrong service name, different network/namespace, or DNS not ready | Check DNS from container network and service discovery |
| Env variable changed but Nginx unchanged | Environment loaded only at container creation; `envsubst` runs only at start | Recreate container/pod to re-render |
| Mounted template changed but output stale | Template change does not auto-trigger renderer | Re-render, test, reload, or recreate |
| Read-only filesystem breaks entrypoint | Output directory or runtime path not writable | Provide writable volume/tmpfs at right locations |
| TLS key permission denied | Nginx user cannot read secret volume | Check owner, mode, `fsGroup`, and mount |
| `nginx -T` exposes values | Secrets embedded in config or output collected | Do not render secrets into config; restrict view access |
| Custom template does not run | `CMD`/`ENTRYPOINT` bypasses Docker entrypoint | Check image entrypoint and script order |
| Two default virtual hosts appear | Default file in `conf.d` still included alongside differently named rendered file | Check all `*.conf` files in `/etc/nginx/conf.d` and actively replace or remove unused default config |
| ConfigMap update does not apply | Environment does not update in running pod or renderer runs only at start | Perform rollout restart and verify new config |

### 10.1. Diagnostic Sequence

1. Verify whether the image uses the `envsubst` entrypoint.
2. Check that templates reside in the right directory with the right suffix.
3. Verify variables are passed into the container, not just present in a host `.env` file.
4. Verify `NGINX_ENVSUBST_FILTER` matches exact template variable names.
5. Check the output directory and write permissions.
6. Read the output file without printing or collecting secret values.
7. Run `nginx -t` and inspect syntax errors.
8. Check DNS/upstreams, certificate paths, and file mounts.
9. Determine whether the change requires re-rendering, reloading Nginx, or recreating the container/pod.

## 11. Production Deployment Checklist

1. **Template scope:** templatize only values that genuinely vary across environments.
2. **Image:** pin a tested Nginx version or digest.
3. **Variable naming:** use distinct names with prefixes like `NGINX_` and `API_`.
4. **Filter:** configure `NGINX_ENVSUBST_FILTER` using an anchored allowlist regex.
5. **Runtime variables:** confirm `$host`, `$uri`, `$scheme`, `$remote_addr`, and other Nginx variables remain intact.
6. **Defaults:** set defaults in Compose, manifests, or `.envsh`; do not use shell expansion inside `envsubst` templates.
7. **Validation:** validate hostnames, ports, sizes, and log levels against allowlists.
8. **Injection:** never insert free-form or client-controlled data into directives.
9. **Output:** ensure the output directory is writable only to the extent needed.
10. **Read-only:** mount templates read-only and provide necessary writable paths for rendering/Nginx.
11. **Secrets:** keep tokens/passwords/private keys out of templates, environments, and generated config files.
12. **Secret files:** mount secrets/certificates read-only and restrict read permissions.
13. **Compose:** understand differences between `.env`, `env_file`, and `environment`.
14. **Kubernetes:** use ConfigMaps for config, Secrets for credentials; check namespace, volumes, and file modes.
15. **Startup:** validate environment before `envsubst` and run `nginx -t` after rendering.
16. **Diagnostics:** restrict `nginx -T` and config outputs that may contain sensitive data.
17. **DNS:** use stable service names; choose resolvers/dynamic upstreams according to version.
18. **Change handling:** environment changes require recreating; config file changes require testing then reloading.
19. **Rollout:** readiness/healthchecks must confirm both Nginx and backends are ready.
20. **Rollback:** retain previous image/template versions and configurations; roll back using reproducible releases.

## 12. Practice Exercises with Answers

**Question 1.** Why use templates for Nginx configuration in containers?

**Answer:** To share a common configuration structure while supplying different per-environment values at container startup.

**Question 2.** Where does the Docker Official Image read templates from by default?

**Answer:** `/etc/nginx/templates`, with the `.template` suffix.

**Question 3.** Where is `default.conf.template` rendered to by default?

**Answer:** `/etc/nginx/conf.d/default.conf`.

**Question 4.** What does `envsubst` do?

**Answer:** Replaces selected environment variable placeholders with values from the rendering process's environment.

**Question 5.** Why is `NGINX_ENVSUBST_FILTER` needed?

**Answer:** To restrict which variable names are substituted, preventing accidental substitution of runtime variables like `$host`, `$uri`, or `$scheme`.

**Question 6.** Is `$host` an environment variable or an Nginx variable?

**Answer:** An Nginx runtime variable, evaluated while processing requests.

**Question 7.** Does `env APP_MODE;` substitute `${APP_MODE}` in configuration?

**Answer:** No. The `env` directive preserves environment variables for Nginx/modules; it does not render templates into other directives.

**Question 8.** Does `envsubst` understand `${PORT:-8080}`?

**Answer:** No. Set defaults prior to rendering via Compose, manifests, or shell scripts.

**Question 9.** Why should arbitrary strings not be passed into `server_name` or `listen`?

**Answer:** `envsubst` does not escape Nginx syntax; characters like semicolons, braces, or newlines can break or alter the configuration.

**Question 10.** Do Compose `.env` variables automatically enter the container environment?

**Answer:** No. `.env` typically serves Compose interpolation; use `environment` or `env_file` to pass variables into containers.

**Question 11.** Why should private keys or API tokens not be embedded in templates?

**Answer:** Secrets end up in the rendered config file, where they can be read, dumped via `nginx -T`, backed up, or collected in logs.

**Question 12.** Should TLS private keys in Kubernetes use a ConfigMap or a Secret?

**Answer:** Use a Secret and mount the file read-only with restricted access permissions.

**Question 13.** Does changing an environment variable in a running container automatically update Nginx?

**Answer:** No. Environments are loaded at container creation; you must recreate the container/pod and re-render.

**Question 14.** Does `nginx -s reload` re-run `envsubst`?

**Answer:** No. Reload reads existing config files; you must re-render first if templates or input values changed.

**Question 15.** What does `nginx -t` verify?

**Answer:** Validates configuration syntax and attempts to open referenced files; it does not guarantee backends are ready.

**Question 16.** Why must output directory permissions be checked when running read-only containers?

**Answer:** Because the entrypoint must write rendered config files; if the output directory is not writable, startup may fail to generate config.

## 13. Operational Takeaways

```text
Compose / Kubernetes / container runtime
                 |
                 | Environment + mounted templates
                 v
          Container entrypoint
                 |
                 +--> Set defaults
                 |
                 +--> Validate allowed values
                 |
                 +--> envsubst with variable allowlist
                 |
                 v
       Rendered Nginx configuration
                 |
                 +--> Check placeholders and file permissions
                 |
                 +--> nginx -t
                 |
                 v
             Nginx master
                 |
                 +--> Parse configuration
                 +--> Start workers
                 |
                 v
            Serve requests
                 |
                 +--> Runtime variables: $host, $uri, $scheme
                 +--> Proxy to service DNS/upstream
```

Three things to keep clear:

- **Templates substitute values before Nginx runs:** container environments are read by the entrypoint/renderer; Nginx reads the rendered file.
- **Allowlists protect runtime variables:** substitute only selected configuration names, keeping `$host`, `$uri`, `$remote_addr`, and other Nginx variables intact.
- **Secrets belong in files/secret stores:** never render tokens or private keys into config files, logs, or diagnostic outputs.

**Conclusion:** Templates enable a single Nginx image to run across multiple environments while preserving consistent configuration structure. Set defaults and validate inputs before rendering, restrict `envsubst` with an allowlist, verify output files with `nginx -t`, and manage secrets through file/secret store mechanisms. When environments change, recreate containers/pods so the entrypoint re-renders; when only rendered config files change, test and reload Nginx using a rollback-capable process.

## References

- [Docker Official Image — Nginx documentation: environment variables in configuration](https://github.com/docker-library/docs/blob/master/nginx/content.md)
- [Docker Official Nginx image — 20-envsubst-on-templates.sh](https://github.com/nginx/docker-nginx/blob/master/entrypoint/20-envsubst-on-templates.sh)
- [Docker Official Nginx image — docker-entrypoint.sh](https://github.com/nginx/docker-nginx/blob/master/entrypoint/docker-entrypoint.sh)
- [Nginx — Core functionality: env directive](https://nginx.org/en/docs/ngx_core_module.html#env)
- [Nginx — Beginner's Guide: configuration and reload](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx — Command-line parameters: -t, -T and -s reload](https://nginx.org/en/docs/switches.html)
- [Nginx — Upstream module: dynamic DNS resolution](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
