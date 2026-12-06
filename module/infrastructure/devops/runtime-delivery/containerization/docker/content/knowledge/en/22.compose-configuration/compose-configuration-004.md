# Separating Base Configuration From Environment-Specific Overrides

A Docker Compose project typically has the same set of services on a developer's laptop, in testing environments, and in production, yet **it should not share every configuration value**. Development needs source-code bind mounts, verbose logs, and ports published on loopback for debugging. Production typically uses digest-pinned released images, explicit resource limits, minimal exposed ports, and secrets provisioned through controlled channels. If you copy the entire Compose file for each environment, configurations can **drift**: a service gets updated in development while production still uses an old command, healthcheck, or network.

Docker Compose allows building a shared **base configuration** and adding **environment-specific override files**. The hard part is not creating `compose.dev.yaml`, but understanding **file loading order, merge rules, whether values are replaced or appended, path handling, variable interpolation, and how to prove the final configuration is actually correct**.

This lesson belongs to the **Compose Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. The content connects to Docker Engine, images, container lifecycle, Dockerfile/BuildKit, Compose, networks, volumes, resource limits, healthchecks, and supply-chain security. The focus is on **a verifiable configuration model**, rather than merely naming files `dev`, `test`, and `prod`.

## 1. Why Are Base and Override Needed?

Suppose a system has three services:

- `gateway` receives HTTP requests.
- `api` handles business logic.
- `db` stores data.

Environments share a **common structure** while having different goals:

| Component | Development | Staging | Production |
| --- | --- | --- | --- |
| Service names and internal ports | Kept consistent | Kept consistent | Kept consistent |
| API image source | Can build from Dockerfile | CI-released image | Digest-approved image |
| Source code | Can bind-mount for hot reload | Do not mount developer source | Do not mount developer source |
| Logs | Controlled debug | Info | Info/warn, centralized logging |
| Host published ports | Loopback for testing | Restricted to test network | Intentional ingress only |
| Secrets | Test values | Staging secrets | Production secrets, least privilege |
| Volumes | Development data | Test data | Data with backup/restore |
| Memory/CPU | Lightweight, suitable for dev machine | Close to production | Based on sizing results |
| Healthcheck | Present, cadence adjustable | Release gate | Used for observability and orchestration |

**Base** should describe what holds true in every environment: service identities, internal container ports, internal connectivity, health checks, and safe defaults. **Override** should describe only what truly differs: image/tag, runtime environment, published ports, mounts, limits, restart policy, or testing settings.

```mermaid
flowchart TD
    BASE["compose.yaml: shared configuration"] --> DEV["+ compose.dev.yaml"]
    BASE --> TEST["+ compose.test.yaml"]
    BASE --> PROD["+ compose.prod.yaml"]
    DEV --> CD["Compose model for development"]
    TEST --> CT["Compose model for test"]
    PROD --> CP["Compose model for production"]
    CD --> ENGINE["Docker Engine"]
    CT --> ENGINE
    CP --> ENGINE
```

Key point: each invocation selects **a definite set of files**. Do not accidentally combine all three dev, test, and prod overrides into a single configuration.

## 2. The Compose Configuration Model: Not Three Independent Files

A Compose file is a declarative fragment of a **Compose application model**. When multiple files are supplied via `-f`, Compose parses and combines them into **one final configuration** before creating containers.

Example:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

The command above **only reads/resolves the configuration** and prints the result (with caveats about variable interpolation/secrets covered in later sections). It does not start containers on its own. Replacing `config` with `up -d` makes Compose use the merged model to create/update services.

### Recommended Structure

```text
my-project/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.prod.yaml
├── .env.example
├── dev-site/
│   └── index.html
└── app/
    ├── Dockerfile
    └── src/
```

Not every file is mandatory. Avoid duplicating shared configuration just to make environments feel separated. If a field appears only in development, put it in the development file. If a field is a **shared** safety constraint, put it in base or apply policy checks against the final configuration.

### Parts Suitable for Base

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      LOG_FORMAT: json
    networks:
      - backend
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 15s
      timeout: 3s
      retries: 3

networks:
  backend: {}
```

This is an illustrative template: `example/api:1.0` and `/app/healthcheck` must be replaced with real artifacts. **Do not assume a hypothetical healthcheck path exists in every image.** For a service with a Dockerfile, healthchecks can be defined in the image or Compose per policy, then verified in the final configuration via `docker compose config` and `docker inspect`.

## 3. Selecting Files: Defaults, `-f`, Ordering, and `COMPOSE_FILE`

Modern Docker Compose recognizes default configuration filenames such as `compose.yaml`/`compose.yml` (and in some environments legacy names `docker-compose.yml`). When run without `-f`, Compose may automatically load a default override file like `compose.override.yaml` if present.

```bash
docker compose up -d
```

Therefore, **an unintended `compose.override.yaml` file** on a developer's machine can produce results different from CI or production. Do not read only `compose.yaml` and assert that it is the running configuration.

### Explicitly Specify the File Set

Development:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d
```

Staging:

```bash
docker compose \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d
```

Production (once release criteria are met):

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
```

**Order matters:** the first file forms the foundation; later files add or replace values according to merge rules. Reversing the order can change environment variables, commands, images, host ports, or service options.

### `-f` and `COMPOSE_FILE`

The file list can be declared via the `COMPOSE_FILE` environment variable using the platform's list separator syntax. However, when writing CI or runbooks, many teams prefer explicit `-f` flags so it is immediately obvious **which files are being applied**.

```bash
docker compose -f compose.yaml -f compose.prod.yaml config
```

Avoid simultaneously stacking overlapping environment variables, aliases, and CLI flags without documenting precedence. When encountering unexpected results, inspect `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, `-f`, `-p`, `--project-directory`, the Docker context, and the shell environment.

## 4. Core Merge Rules: Mappings, Scalars, and Sequences

A common mistake is treating an override file as **replacing the entire service**. Compose generally merges **structurally**: attributes not overridden are preserved.

### 4.1. Scalars: Later Value Replaces Earlier Value

Base:

```yaml
services:
  api:
    image: example/api:1.0
    restart: "no"
```

Override:

```yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
```

Logical result:

```yaml
services:
  api:
    image: example/api:2.0
    restart: unless-stopped
```

The override's `image` and `restart` values replace the earlier ones. If the override does not mention `restart`, the base value is kept.

### 4.2. Mappings: Merge by Key

Base:

```yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      LOG_FORMAT: json
```

Override:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
```

Logical result:

```yaml
services:
  api:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
      LOG_FORMAT: json
```

`LOG_FORMAT` remains because `environment` is a key/value set merged by variable name. Fields such as `labels` follow corresponding key-based merge behavior. A new value for one key replaces only that key, without deleting other keys.

### 4.3. Sequences: Many Fields Append Rather Than Replace

Base:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18091:8080"
```

Override:

```yaml
services:
  api:
    ports:
      - "127.0.0.1:18092:8080"
```

**Do not assume** the override removes port `18091`. Under Compose merge rules, two distinct port mappings can coexist in the final configuration, potentially opening unintended ingress paths.

Some sequences merge using their own **unique key**, rather than simply concatenating every element. For example, in Compose, `ports`, `volumes`, `secrets`, and `configs` have item identification rules; entries with matching identifiers can be merged instead of appearing twice.

| Field type | Rule to remember | Consequence |
| --- | --- | --- |
| `image`, single-value `command`, `restart` | Later file value can replace earlier value | File order matters |
| `environment`, `labels` | Merged by key | Non-overridden keys remain |
| `ports` | Has unique-key semantics; distinct entries can coexist | Easy to publish multiple ports |
| `volumes` (service) | Unique key usually relates to mount target | Check post-merge entry when targets match |
| `secrets`, `configs` | Unique key by target | Do not treat as unconditional append |
| `command`, `entrypoint`, `healthcheck.test` | Special exceptions, not arbitrary array concatenation | Probes/commands can be replaced wholesale |
| `cap_add`, `dns`, other lists | Many fields have distinct sequence rules | Verify with `config` rather than guessing |

**Do not use pure YAML merging as the sole yardstick.** Docker Compose applies **Compose model merge rules**, in which several fields are normalized into forms with specific semantics.

## 5. Special Fields: `command`, `entrypoint`, `healthcheck.test`

For many list-shaped fields, readers easily assume Compose will concatenate lists. Yet certain fields have **direct override semantics**.

Base example:

```yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

Override:

```yaml
services:
  worker:
    command: ["sh", "-c", "echo development; sleep 3600"]
```

As a result, the service runs only the new command rather than executing both commands sequentially. Similarly, `entrypoint` has a dedicated replacement mechanism. Do not write "add one command element" expecting it to run after the original command.

Example with healthcheck:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 20s
      timeout: 3s
```

Additional file:

```yaml
services:
  api:
    healthcheck:
      test: ["CMD", "/app/healthcheck", "--mode", "ready"]
```

`healthcheck.test` is replaced according to the special-field rule. Other options like `interval` and `timeout` can still be inherited because they sit in the `healthcheck` mapping. If you want to replace the entire healthcheck, inspect the post-merge result or use the override mechanism supported by your Compose version.

**Safety:** if the final image lacks `/app/healthcheck`, the healthcheck will always fail. These examples illustrate semantics, not a runnable configuration for any arbitrary image.

## 6. Removing or Completely Replacing Values: `!reset` and `!override`

When only adding new keys, default merging is convenient. But when you must **remove a dangerous inherited setting**, an explicit operation is required.

### `!reset`: Resetting a Field to Default/Empty

Suppose base has a published port:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "0.0.0.0:8080:8080"
```

In an override file supporting custom YAML tags:

```yaml
services:
  api:
    ports: !reset []
```

The intent is to empty `ports` rather than continuing to inherit the public port. For a mapping or scalar field, an appropriate form like `!reset null` can be used, depending on the field and Compose version.

### `!override`: Completely Replacing Without Merging

Another approach:

```yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18090:8080"
```

In supported configurations, the `ports` field after merging contains only the override list. This expresses "replace entirely" instead of "add a port."

**Version compatibility:** `!override` requires a recent Docker Compose version (documented from Compose 2.24.4 onward); `!reset` also depends on the parser/Compose version. Do not introduce custom tags into projects running older Compose versions without checking `docker compose version` and `docker compose config`.

### Do Not Attempt Removal by Merely Setting `ports: []`

In many merge cases, an empty list **does not delete elements already present in base**. For instance:

```yaml
services:
  api:
    ports: []
```

is not a reliable way to assert "no published ports remain." Use a supported reset/override mechanism, or keep base **without published ports**, adding them only in environments that need exposure.

**Architectural recommendation:** for sensitive ports, bind mounts, and secrets, design base on the principle of **least privilege** so "removing excess permissions" in production is rarely needed.

## 7. Relative Paths: Resolved Against the Base Compose File

Using multiple Compose files does not mean each file uses its own directory as the root for all relative paths.

Suppose:

```text
repo/
├── compose.yaml
├── env/
│   └── compose.dev.yaml
├── site/
│   └── index.html
└── api/
    └── Dockerfile
```

Base:

```yaml
services:
  api:
    build:
      context: ./api
```

Override in `env/compose.dev.yaml`:

```yaml
services:
  api:
    volumes:
      - ./site:/app/site:ro
```

When invoking:

```bash
docker compose \
  -f compose.yaml \
  -f env/compose.dev.yaml \
  config
```

Relative paths in a **typical multi-file merge** are resolved against the directory of the **first Compose file specified** (`compose.yaml`), not against the directory containing each override. Thus `./site` in this override resolves to `repo/site`, not `repo/env/site`.

### Why Is This Rule Useful?

All override files share one consistent path root, preventing code/mount paths from breaking simply because additional files are stored inside `env/`.

### Situations Requiring Careful Verification

- Using `--project-directory` can affect how the base directory is determined.
- Passing a Compose file from stdin (`-f -`) or using `include` has different path/scope rules; do not extrapolate blindly.
- Selecting files by absolute path while the caller stands in a different working directory.
- `build.context` is **build-time**, whereas `volumes` bind mounts are **runtime**.
- With a remote Docker Engine, bind mount source paths must be accessible to the daemon; Compose resolving an absolute path on the CLI machine **does not automatically transfer a laptop folder to the remote host**.

Verify with:

```bash
docker compose -f compose.yaml -f env/compose.dev.yaml config
```

Check `build.context`, `volumes.source`, `env_file`, and the active Docker context. Never loosen permissions or create host paths in production just to make a misconfigured mount "work."

## 8. Variable Interpolation and Merging: Two Steps That Can Surprise You

Compose supports interpolation syntax such as:

```yaml
services:
  api:
    image: "registry.example.com/team/api:${APP_TAG:-dev}"
```

`APP_TAG` is pulled from interpolation sources supported by Compose (shell environment, `.env`, `--env-file`, and corresponding precedence rules).

**Easy-to-miss detail:** Compose performs **interpolation on each file before merging** in multi-file models. Hence, an expression missing a variable in one file may already evaluate to a default or empty string before the later file's contents are merged. Do not assume an override's `environment:` will supply variables to interpolate `${APP_TAG}` inside base's `image:`.

### Common Pitfall Example

Base:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
```

Dev override:

```yaml
services:
  api:
    environment:
      APP_TAG: stable
```

`APP_TAG: stable` inside `environment` is a **container runtime variable**. It does not automatically become a **Compose CLI interpolation variable** when parsing `image:`. If the shell/`.env` does not provide `APP_TAG`, `image` may still resolve to `example/api:dev`.

### Three Variable Layers to Distinguish

| Source | Timing | Purpose |
| --- | --- | --- |
| Shell environment or `.env`/`--env-file` for Compose CLI | When parsing Compose | Interpolate `${VAR}` in configuration |
| `environment:` under service | When creating container | Supply variables to runtime process |
| `env_file:` under service | When creating container | Load runtime environment variables from files |
| `build.args:` | When building image | Pass Dockerfile `ARG`; does not automatically become runtime env |
| Deployment environment secrets | Runtime/build depending on mechanism | Sensitive data protected by scope |

A `.env` file **does not automatically** put all its variables into containers. To pass a value to a process, declare the appropriate `environment` or `env_file`.

### How to Inspect

```bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config
```

The command above illustrates selecting an environment file for the Compose CLI. The `--env-file` location is generally resolved from the command's working directory; service `env_file` follows Compose model path rules. **Do not equate the two mechanisms.**

**Security:** `docker compose config` output can contain interpolated values or runtime environments, including sensitive information. Do not post raw output to public issues or unredacted CI logs.

## 9. When to Use `profiles` vs. When to Use Overrides?

Compose `profiles` allow **enabling or disabling optional groups of services**, rather than changing all attributes of the same service across environments.

Example:

```yaml
services:
  api:
    image: example/api:1.0

  debug-ui:
    image: example/debug-ui:1.0
    profiles:
      - debug
```

Without enabling the profile, `debug-ui` is generally not started automatically; with:

```bash
docker compose --profile debug up -d
```

Compose allows services in the `debug` profile to join the running model per supported rules.

| Need | Typically appropriate mechanism |
| --- | --- |
| Enable optional debug/monitoring tools | `profiles` |
| Change log level of `api` between dev and prod | Override file or environment variable |
| Change host ports, mounts, resources of the same service | Override file |
| Create deployment config using only registry digests | Separate deploy file or verified override |
| Coordinate multiple services for an optional feature | `profiles`, optionally combined with overrides |
| Strictly forbid a service in production | Do not rely solely on profiles; enforce via CI/policy on the final model |

**Caution:** `profiles` have specific rules regarding dependency graphs, directly targeted services, and starting dependent services. Do not treat profiles as a security boundary. A service with a profile is not secret or access-restricted; it is merely opted out of default startup.

## 10. Hands-On Lab: Base + Development + Production

This lab uses **prebuilt Nginx**, requiring no source compilation, so you can focus on observing merged configurations. Create:

- `compose.yaml`: shared `web`, `probe` services, network, and healthcheck.
- `compose.dev.yaml`: adds an HTML page bind mount, loopback port, and dev log level.
- `compose.prod.yaml`: adds production-like settings such as memory limit, restart policy, and a different loopback port.

**Lab limitations:** Nginx does not read `APP_MODE` or `LOG_LEVEL` as used here; those two variables serve only to observe **merge results** via inspect/`printenv`. The production file only illustrates separating configuration and **is not a complete production configuration** with TLS, registry digests, secrets, or real ingress.

### Prerequisites

- Docker Engine or Docker Desktop in Linux containers mode.
- Docker Compose CLI plugin (`docker compose version`).
- Permission to pull `nginx:alpine` and `alpine:3.21`.
- Dedicated new directory for the lab; do not use project `compose-overlay-lab` if another workload of that name is running.
- Ports `18095` and `18096` on the Docker host are unused.
- File creation commands below use Bash/sh; on Windows PowerShell use equivalent syntax.
- Do not run `docker compose down -v` in environments holding important volumes/data.

### 10.1. File Structure

```text
compose-overlay-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.prod.yaml
└── dev-site/
    └── index.html
```

Create the directory and test page:

```bash
mkdir -p dev-site
printf 'Hello from development override\n' > dev-site/index.html
```

Do not create a `.env` file containing secrets for this lab. Variables in the examples are non-sensitive parameters only.

### 10.2. `compose.yaml` — Base Configuration

```yaml
name: compose-overlay-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    labels:
      com.example.training: "compose-merge"
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/ || exit 1"
      interval: 10s
      timeout: 3s
      retries: 3
    networks:
      - frontend

  probe:
    image: alpine:3.21
    command: ["sleep", "3600"]
    networks:
      - frontend

networks:
  frontend: {}
```

Characteristics of base:

- **No `ports`**: Nginx ports are not yet published to the Docker host.
- **No bind mount**: does not yet depend on a development folder.
- Both services attach to the same `frontend` network, so `probe` can call `web:80` without port mapping.
- `healthcheck` uses `wget` present in typical Nginx Alpine images. If the image/tag changes and the tool is absent, adjust the probe.
- `APP_MODE=base` and `LOG_LEVEL=info` are solely values for observing merges; they **do not alter Nginx configuration in the lab**.
- Network `frontend` belongs to the project; the project name is pinned via top-level `name` and can be overridden with `-p` when needed.

### 10.3. `compose.dev.yaml` — Development Additions

```yaml
services:
  web:
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
    ports:
      - "127.0.0.1:18095:80"
    volumes:
      - type: bind
        source: ./dev-site
        target: /usr/share/nginx/html
        read_only: true
    labels:
      com.example.stage: "dev"
```

Notable points:

- No need to repeat `image: nginx:alpine`, `healthcheck`, `networks`, or `probe` config.
- `APP_MODE` and `LOG_LEVEL` replace the base values.
- `com.example.training` from base remains, while label `com.example.stage` is added.
- The bind mount overrides the view at `/usr/share/nginx/html`, so Nginx serves pages from `dev-site/` on hosts supporting mounts.
- Published port binds only to host `127.0.0.1` to narrow public exposure for the lab.

### 10.4. `compose.prod.yaml` — Simulating Production Constraints

```yaml
services:
  web:
    environment:
      APP_MODE: production
      LOG_LEVEL: warning
    labels:
      com.example.stage: "production"
    ports:
      - "127.0.0.1:18096:80"
    restart: unless-stopped
    mem_limit: 256m
```

This file **has no development bind mount**. It changes certain runtime policies without copying the entire base configuration.

**Note:** here the production port remains loopback to avoid accidentally exposing a test service to the network; real production systems must go through ingress/reverse proxy/load balancer with proper TLS and firewall rules. `mem_limit` must be verified against the real Engine and sized per workload, rather than picking 256 MiB as a universal recommendation.

If you select **both** the dev and prod files in one command, the dev bind mount and port **are not automatically removed** simply because the prod file does not mention them. That is why the exact file combination must be used.

## 11. Reading the Final Configuration Before Running — The Most Important Step

### 11.1. Base Only

```bash
docker compose -f compose.yaml config
```

Points to verify:

- Service `web` has `image: nginx:alpine`.
- No host port mapping in `web.ports`.
- No bind mount from `dev-site`.
- `APP_MODE=base`, `LOG_LEVEL=info`.
- `frontend` network and `probe` service are present.

### 11.2. Base Plus Development

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Expected key parts of `web` correspond to:

```yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: development
      LOG_LEVEL: debug
    ports:
      - target: 80
        published: "18095"
        host_ip: 127.0.0.1
        protocol: tcp
    volumes:
      - type: bind
        source: /ABSOLUTE/PATH/TO/compose-overlay-lab/dev-site
        target: /usr/share/nginx/html
        read_only: true
```

This is a **semantic illustrative excerpt**, not a fixed canonical dump. `docker compose config` may include many additional normalized fields and version-specific formatting. The real `source` is the path resolved in the caller's environment, not literal `/ABSOLUTE/PATH/...`.

### 11.3. Base Plus Production

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
```

Points to confirm:

- `APP_MODE=production`, `LOG_LEVEL=warning`.
- Host port is only `127.0.0.1:18096:80`.
- **No** `./dev-site` mount.
- `restart: unless-stopped` and `mem_limit` are present.
- Base `healthcheck`, `labels.com.example.training`, and network remain.

### 11.4. Avoid Accidentally Merging Both Dev and Prod

The command below **is unsuitable for separating environments**:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  -f compose.prod.yaml \
  config
```

It can produce output containing simultaneously:

- Both host port mappings `18095` and `18096` since they are distinct entries.
- The `dev-site` bind mount because the prod file **did not remove it**.
- The prod file's environment values since scalar/mapping keys were overridden last.

A service with `APP_MODE=production` yet still mounting a development folder is a **dangerous example of configuration drift**. Use CI deny-rule checks rather than merely searching for the string `"production"` in the output.

## 12. Running the Development Lab and Verifying in Practice

In the directory containing the created files, verify the Engine:

```bash
docker context show
docker compose version
```

Then:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d
```

Check:

```bash
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 web
```

From the **Docker host** (or appropriate Docker Desktop host forwarding):

```bash
curl --fail --show-error http://127.0.0.1:18095/
```

Expected result:

```text
Hello from development override
```

Nginx is serving `dev-site/index.html` thanks to the bind mount. This is a **runtime mount**, not an image build operation.

### Verify Environment and Internal DNS

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  exec web sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"'
```

Expected:

```text
APP_MODE=development LOG_LEVEL=debug
```

From the `probe` service:

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  exec probe wget -qO- http://web:80/
```

Because `probe` and `web` share a network, `probe` calls the service name `web` and **internal container port 80**; it does not need host port 18095.

If the Docker context is a **remote daemon**, the bind mount source must exist per the daemon host's filesystem. Seeing an absolute path on your laptop in `docker compose config` does not sync that folder to the remote host. Never attempt to work around this by granting overly broad host permissions.

### Verify the Mount From the Engine

Get the actual container name/ID:

```bash
docker compose -f compose.yaml -f compose.dev.yaml ps -q web
```

Then:

```bash
docker container inspect --format '{{json .Mounts}}' CONTAINER_ID
```

`CONTAINER_ID` is a placeholder to be replaced with the previous output. The mount entry should show `Type=bind`, `Destination=/usr/share/nginx/html`, `RW=false`, and the right source path.

### Clean Up the Dev Project Before Testing Prod

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  down
```

The lab declares no data volumes. Even so, avoid making `down -v` a habit in other projects, as that flag can delete important volumes.

## 13. Running the Simulated Production Lab and Verifying

After bringing `down` the development configuration, run:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  up -d
```

Check:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps
docker compose -f compose.yaml -f compose.prod.yaml \
  exec web sh -c 'printf "APP_MODE=%s LOG_LEVEL=%s\n" "$APP_MODE" "$LOG_LEVEL"'
```

Expected:

```text
APP_MODE=production LOG_LEVEL=warning
```

From the host:

```bash
curl --fail --show-error http://127.0.0.1:18096/
```

Expect to see Nginx's default HTML page from the image, **not** `Hello from development override`, because the prod file does not attach `dev-site`.

If the environment supports it, inspect the actual resource limit:

```bash
docker compose -f compose.yaml -f compose.prod.yaml ps -q web
```

```bash
docker container inspect --format \
  'memory={{.HostConfig.Memory}} restart={{.HostConfig.RestartPolicy.Name}}' \
  CONTAINER_ID
```

Memory values in Docker are expressed in **bytes**; `256m` in standard semantics corresponds to 268435456 bytes. If no actual limit appears enforced, check the Engine, cgroups, and Compose version rather than assuming YAML alone suffices.

### Clean Up After Testing

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  down
```

Clean up only the lab project. If you changed `name` or `-p`, verify the project name before running `down` to avoid affecting other projects.

## 14. Why Shouldn't Overrides Be Used to "Remove" Unsafe Permissions From Base?

Consider an unsuitable base:

```yaml
services:
  db:
    image: postgres:17-alpine
    ports:
      - "0.0.0.0:15432:5432"
    volumes:
      - ./local-db-data:/var/lib/postgresql/data
```

This is an **anti-pattern for analysis**, not a guide for running a production database. It publishes the DB port on all matching IPv4 interfaces and mounts a host path that may contain development data. Furthermore, real database images require proper authentication and data version configuration.

If the prod file merely adds:

```yaml
services:
  db:
    ports:
      - "127.0.0.1:15433:5432"
```

do not assume the old public port was removed: port entries with distinct identifiers can **coexist**. The old bind mount also remains unless reset/overridden.

### Safer Design

Base:

```yaml
services:
  db:
    image: postgres:17-alpine
    networks:
      - data

networks:
  data:
    internal: true
```

The dev override adds test ports or volumes only when truly needed. The prod override declares production-appropriate storage and secrets, without inheriting public ports from base by default.

**Even this is not yet a complete runnable DB configuration:** a database needs credentials/secrets, volumes, migrations, resource limits, backups, and environment-specific policies. The point of the example is the **"secure-by-default base"** principle, avoiding the need to strip away privileges granted in base.

## 15. Separating `build` in Development From `image` in Production

A system might use a Dockerfile in dev:

```yaml
# compose.dev.yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: team/api:local-dev
```

And use a CI-released image in production:

```yaml
# compose.prod.yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST_DA_KIEM_TRA>
```

`<DIGEST_DA_KIEM_TRA>` (verified digest) is a placeholder; do not copy literally to run. Replace it with a real digest from your registry after testing.

### Pitfall: Adding `image` Does Not Automatically Remove `build`

If base already has:

```yaml
services:
  api:
    build:
      context: ./api
```

and the production file only adds `image`, the `build` field **can remain in the merged model**. That introduces risks:

- `up --build` in production could unexpectedly build from local source.
- CI or an operator could run a different image than the approved digest.
- The build context might not exist on the deployment host.
- It becomes hard to prove the tested artifact is the exact artifact running.

**Good strategy:** keep `build` out of base if deployment environments do not need it; put `build` only in the dev override or use two independent deployment configurations when the build/deploy boundary must be strict.

If the organization uses supported custom tags:

```yaml
services:
  api:
    build: !reset null
    image: registry.example.com/team/api@sha256:<DIGEST_DA_KIEM_TRA>
```

By intent, the later file clears the inherited build configuration. However, check the Compose version and **model output via `config`**, rather than assuming every parser supports `!reset`. For strict production, a separate deployment configuration file without `build` simplifies control.

## 16. Separating Secrets, Configs, and Environment Variables Per Environment

Do not place database passwords, signing keys, or API tokens into publicly committed base or override Compose files.

### Difference Between Non-Sensitive Configuration and Secrets

| Data type | Examples | Management approach |
| --- | --- | --- |
| Ordinary configuration | Log level, test feature flags, internal ports | `environment`, Compose file, or config file |
| Interpolation values | Registry name, tag, project suffix | Shell/`.env`/`--env-file` per policy |
| Config files | Non-sensitive proxy/app configs | Read-only bind, Compose `configs` when appropriate |
| Secrets | Passwords, tokens, private keys | Secret manager/Compose secrets/appropriate CI secret mechanism |
| Application data | Database files, uploads | Named volume/managed storage with backups |

A pattern for describing runtime secrets with Compose:

```yaml
services:
  app:
    image: example/app:1.0
    secrets:
      - app_token

secrets:
  app_token:
    file: ./secrets/app_token.txt
```

This is a **structural example**, not a pre-existing image or file. On local Compose, file-based secrets can be provided to containers as restricted-read mounts per Engine/Compose mechanics; do not assume identical security properties to Swarm secret stores or cloud KMS. Review host filesystem permissions, container permissions, secret rotation, and backups/logs.

### Do Not Expose Secrets in `config` Output

Because Compose can display resolved runtime values, pipelines should not print full `docker compose config` output to public logs if credentials are present. Validation results can be stored in access-restricted artifacts, or targeted checks can be run with redacted data.

Good practices:

1. Use **non-sensitive** values in sample files or CI validation.
2. Provision secrets at deployment time via an approved channel.
3. Verify secret paths, permissions, and existence on the exact Docker host.
4. Never commit real secret files or use `build.args` to pass tokens.
5. Rotate credentials at any sign of exposure; avoid putting secret values into error messages.

## 17. Project Names and Environments: Avoiding Resource Overwrites

Docker Compose uses the **project name** to group containers, networks, and associated resources. The same folder/config files with different project names can create separate resource sets.

The lab used:

```yaml
name: compose-overlay-lab
```

You can override the project name when needed:

```bash
docker compose -p overlay-dev \
  -f compose.yaml -f compose.dev.yaml \
  up -d
```

```bash
docker compose -p overlay-stage \
  -f compose.yaml -f compose.prod.yaml \
  up -d
```

Different project names avoid certain resource name collisions. However, they **do not prevent host port collisions**, because two projects both publishing `127.0.0.1:18095` still compete for the same host port. External networks, explicit volume names, and bind mounts to the same host path can also share resources across projects.

### Remember Project Name Precedence

Compose determines the project name from sources such as `-p`, `COMPOSE_PROJECT_NAME`, top-level `name`, and the project directory name. When multiple sources exist, CLI flags usually take highest priority. Do not look only at `name:` and assume all containers were created under the same project.

Inspect:

```bash
docker compose -p overlay-dev \
  -f compose.yaml -f compose.dev.yaml \
  config
```

On systems sharing a host across multiple environments, name projects, networks, volumes, and host ports deliberately to avoid running `down` on the wrong environment. More importantly, **production should not share a Docker daemon/host with untrusted dev code** merely because different project names are used.

## 18. `x-*`, Anchors, `extends`, and `include`: When to Consider Them?

When many services look similar, Compose files can grow long. There are ways to reduce duplication besides `-f`.

### Extension Fields `x-*` and YAML Anchors

Example within **the same YAML file**:

```yaml
x-common-env: &common-env
  LOG_FORMAT: json
  TZ: UTC

services:
  api:
    image: example/api:1.0
    environment:
      <<: *common-env
      APP_ROLE: api

  worker:
    image: example/worker:1.0
    environment:
      <<: *common-env
      APP_ROLE: worker
```

Anchors and YAML merge keys are useful for reusing mappings inside **a single YAML document**. **Do not assume an anchor defined in `compose.yaml` can be directly referenced by an alias in `compose.prod.yaml`**: each file is parsed independently by the YAML parser. And YAML's `<<` merge key is not identical to Compose multi-file merging.

### `extends`

`extends` allows reusing service configurations according to Compose rules. Review relationships between the extended service, dependent resources, and mergeability; an extended file does not automatically create all needed networks/volumes the way users sometimes expect.

### `include`

`include` in modern Compose allows bringing in other Compose models as application components, with its own path/project rules. **Do not equate `include` with an ordinary `-f` override.** Support depends on the Compose version; when used, check documentation and `config` output on the real version.

**Selection principle:** with a few environments and a shared service graph, `-f base -f env` is a clear starting point. Only add abstraction via `x-*`, `extends`, or `include` when it genuinely reduces duplication without obscuring permissions, mounts, ports, or image sources.

## 19. Verifying Final Configuration in CI/CD

A reliable pipeline should validate the **merged Compose model**, rather than merely linting individual YAML files.

### Suggested Workflow

```mermaid
flowchart TD
    SRC["Commit Compose + Dockerfile"] --> VAL["Validate each file combination"]
    VAL --> MERGE["Inspect merged model"]
    MERGE --> POLICY{"Policy passes?"}
    POLICY -->|No| FAIL["Fail CI / fix configuration"]
    POLICY -->|Yes| TEST["Build/pull + integration tests"]
    TEST --> ART["Record image digest, logs, results"]
    ART --> RELEASE["Approve and deploy"]
```

Example checks to run in CI on a test project with no real secrets:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.test.yaml config
docker compose -f compose.yaml -f compose.prod.yaml config
```

Run only file combinations that **actually exist in the repository**; `compose.test.yaml` in this example is optional, not part of the required lab. For CI use, replace `config` with a machine-readable output check where supported and write assertions in your organization's CI language/tooling.

### Conditions That Should Block Release

- Production **must not** have bind mounts into developer source directories.
- Database/admin/debug services **must not** have unintended broad published ports.
- Production `api` uses only registry-released or approved built images; digests are recorded.
- No `privileged: true`, Docker socket mounts, host networking, or broad capabilities without approved exceptions.
- No literal passwords, tokens, or private keys in Compose/environment output.
- Networks, volumes, healthchecks, and resource limits comply with policy.
- No `profiles` accidentally enabling debug endpoints.
- Compose version, image platforms, and deployment Engine are compatible.
- Required variables are fully interpolated and cannot fall back to dangerous defaults.
- Smoke/integration tests verify the runtime image/config match the model.

### `config` Is Necessary, Not Sufficient Proof

`docker compose config` can produce a valid model even when:

- The image is missing from the registry or pull credentials are insufficient.
- The Dockerfile fails to build or the build context is missing files.
- Host ports are already in use or bind source paths do not exist on the daemon host.
- The image lacks the binary invoked by the healthcheck.
- The container starts, yet the application fails to handle requests.
- Memory limits are not enforced as expected by the kernel/cgroups.

After static configuration passes, still **test against the real Docker Engine and platform** and read `docker inspect` to confirm settings were applied.

## 20. Common Errors and How to Investigate

| Symptom | Possible cause | Check and remediation |
| --- | --- | --- |
| `up` on laptop differs from CI | Auto-loading `compose.override.yaml`, differing env vars or Compose versions | Use explicit `-f`, record `docker compose version` |
| Dev uses debug logs, yet prod also logs debug | Wrong override selected or interpolation variable overridden | `docker compose -f ... config`, check `environment` |
| Prod has both dev and prod ports | `ports` merged rather than replacing list | Keep base un-published; use reset/override if needed |
| Prod still mounts source from laptop | Dev file included in prod command or mount not reset | Inspect `.volumes` in final model |
| `ports: []` did not remove base port | Empty list does not reset by default | Use `!reset` or redesign base |
| `!override` causes parse error | Compose too old or custom tag unsupported | Check Compose version, use standalone file |
| Prod overrides `image`, yet `build` remains | Multi-file merge keeps non-reset mappings | Move `build` to dev, or use verified reset |
| `APP_TAG` in service `environment` does not change image tag | Runtime env differs from Compose CLI interpolation | Provide variable via shell/`.env`/`--env-file` |
| `.env` has variable, yet container process misses it | `.env` does not automatically supply all runtime vars | Use explicit `environment` or `env_file` |
| Bind mount in override under `env/` uses wrong source | Relative paths resolve against base file | `config` then verify source on daemon host |
| Compose config succeeds, yet remote bind mount fails | Daemon lacks laptop's local path | Provision source on daemon host or change storage |
| Nginx returns default page instead of dev file | Dev override not selected or wrong mount | `config`, inspect `.Mounts`, verify source file |
| Base `labels` remain when override adds labels | Mapping merges by key | Explicitly override/clear keys |
| `command` override loses original command | `command` field is replaced directly | Define complete command in override |
| Healthcheck still uses base timeout | Override replaced `test` only, not all fields | Inspect merged `healthcheck` |
| Loopback port unreachable from laptop | Docker Engine is on a remote server | Check context, host firewall, and routing |
| Two Compose projects still collide | Same host port, external volume, or bind source | Check resources shared outside project name |
| Old image tag deployed | Pull policy/cache or mutable tag | Check digest and `docker compose pull` per policy |
| `docker compose restart` ignores new override | Restart does not recreate container with new model | Controlled `up -d`/recreate, check image ID |
| DB loses data after recreate | Files in writable layer or different volume name | Inspect mounts, backups, and volume names |
| `config` leaks credentials into CI logs | Interpolated or resolved sensitive environment | Never print secrets; mask logs and use secret manager |
| `profiles` runs debug service unexpectedly | Profile enabled or service targeted directly | Check active profiles and run model |
| Production job targets wrong project | Different `-p`/`COMPOSE_PROJECT_NAME`/top-level `name` | Print project ID and select exact target before deploy |
| `mem_limit` in YAML has no effect | Unsupported by runtime/cgroup or version | `docker inspect` and cgroup metrics |
| `docker compose config` valid, yet app unhealthy | Probe, app startup, dependencies, CPU/RAM, network | Read logs, health status, execute tests |

### Ordered Investigation Workflow

1. **Record the exact Compose command:** `-f` order, `-p`, env files, profiles, and CLI flags.
2. **Check the context:** local or remote Engine, Docker Desktop/VM or native Linux.
3. **Print the final model safely:** `docker compose ... config`; do not expose secrets.
4. **Compare key fields:** image/build, ports, volumes, networks, labels, environment, health, resources.
5. **Check paths:** relative paths depend on base file; bind paths must exist on the daemon host.
6. **Read runtime state:** `docker compose ... ps`, `logs`, `docker inspect` on the actual container.
7. **Classify the fault:** merge configuration, image source, container recreation, network, storage, or application.
8. **Fix one root cause at a time:** rerun `config`, test on the target environment, and keep evidence.

Never run `docker system prune -a`, `docker compose down -v`, switch to `--privileged`, or disable firewalls as a generic "fix" for Compose merge issues. Those actions can destroy data or widen attack surfaces.

## 21. Multi-Environment Configuration Design Checklist

| Question | What to verify |
| --- | --- |
| What is truly shared? | Placed in base without containing environment differences |
| Does each environment have a clear override file? | `compose.dev.yaml`, `compose.prod.yaml`, or equivalent convention |
| Do CI/deploy commands use explicit `-f`? | Not relying on implicit overrides or obscure environment variables |
| Is the file order right? | Base first, environment override later |
| Are scalars and mappings understood properly? | Images/env/labels/commands are not silently altered |
| Do sequences expose excess privileges? | Ports, volumes, networks, secrets, and configs after merging |
| Are custom reset/override tags used? | Supported by Compose version and confirmed by `config` |
| Do relative paths share the right root? | Build context, bind mounts, `env_file`, and `--project-directory` |
| Are CLI interpolation and runtime env distinguished? | `${VAR}`, `.env`, `--env-file`, `environment`, `env_file` |
| Are secrets present in models/logs? | Secret manager, access permissions, redaction |
| Does production have unintended local builds? | No `build` or approved build policy |
| Are images properly identified? | Registry, digest, manifest/platform, and provenance |
| Do project names avoid collisions? | `-p`, top-level `name`, networks, and volume names |
| Are published ports scoped properly? | Host IP, IPv4/IPv6, firewalls, and ingress |
| Are volumes protected? | Mount paths, backup/restore, not wiped by `down -v` |
| Are health/resources enforced? | Engine inspect, cgroup/health status |
| Are negative cases tested? | Dev mounts/public debug endpoints absent from prod |
| Is there end-to-end testing? | Compose up, smoke tests, integration, and readiness |
| Are rollback and release records ready? | Image digest, Compose model/version, artifacts |
| Is there a configuration-drift runbook? | Exact command, env inputs, config output, runtime inspect |

## 22. Self-Check Questions

1. Why should a project use a base configuration and override files rather than copying the full Compose file for each environment?
2. In what order does Docker Compose process `-f` files?
3. Why is `docker compose config` an important step before running `up`?
4. When base sets `LOG_FORMAT: json` and dev only overrides `LOG_LEVEL`, does `LOG_FORMAT` remain?
5. Why might adding `ports: ["127.0.0.1:18092:8080"]` **not** remove port `18091` from base?
6. How does Compose merge mappings differently from sequences?
7. Do `command` and `healthcheck.test` always concatenate lists when overridden?
8. When wanting to remove all inherited `ports`, why might `ports: []` be insufficient?
9. How do `!reset` and `!override` solve two different needs?
10. Why must you check the Compose version before using custom YAML tags?
11. With `-f compose.yaml -f env/compose.dev.yaml`, which directory is `./site` in the override usually resolved relative to?
12. Why does Compose resolving a bind path to an absolute path not guarantee a remote daemon can read a laptop folder?
13. Does `${APP_TAG}` interpolation happen before or after Compose files are merged?
14. Does a service's `environment: {APP_TAG: stable}` automatically supply `APP_TAG` to `image: example/api:${APP_TAG}`?
15. What are the differences between `.env`, `--env-file`, `env_file`, and `environment`?
16. Are `profiles` suited for toggling optional services or replacing an entire environment configuration?
17. In the lab, why did the dev file only need to declare `environment`, `ports`, and `volumes` for `web`?
18. Why did the prod lab not display `dev-site/index.html` after stopping the dev project?
19. If you pass both the dev override and the prod override, what might persist unexpectedly?
20. Why does adding `image` in a prod override not automatically remove `build` from base?
21. Why does moving `build` into the dev override help verify production artifacts?
22. Can a successful `docker compose config` be considered a passing runtime health test?
23. Why does a different project name not prevent host published port collisions?
24. When are `x-*` and YAML anchors used? Can aliases be shared across files?
25. Is `include` completely identical to `-f` merging?
26. If CI logs the full `docker compose config`, what risks arise?
27. What types of bind mounts, network modes, or published ports should production block?
28. If a service still uses an old image after changing an override, how should you inspect `restart`, `up`, pull, and recreate?
29. What evidence should be kept to roll back a Compose deployment with multiple config files?
30. Why is a "secure-by-default" base easier to maintain than a permissive base that you try to reset in production?

**Key takeaway:** Splitting Compose configuration into **base + environment-specific overrides** only pays off when you understand **merge rules**. Later files **replace certain values**, **merge mappings**, and **can append sequences**; hence a port or bind mount does not disappear simply because an override omits it. Choose the **right `-f` order**, verify **paths relative to the base file**, distinguish **Compose interpolation from runtime environment**, and use `!reset`/`!override` only on supported versions. Keep **base least-privileged**, separate **build/dev mounts** from production, inspect the final model with **`docker compose config`**, and verify in practice using **runtime inspect + smoke tests** before releasing.
