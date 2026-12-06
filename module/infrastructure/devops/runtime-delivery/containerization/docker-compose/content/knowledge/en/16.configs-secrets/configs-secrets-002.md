# Declaring Configs and Granting Them to Each Service That Needs to Read Them

A multi-container application typically has configuration files such as request handling rules, enabled features, retry thresholds, or worker schedules. Not every service needs the same file: `api` needs HTTP settings, `worker` needs queue settings, and some shared settings are used by both. Docker Compose provides the **`configs`** mechanism to declare configuration sources and attach the right files to each service that needs to read them.

The most important point of this lesson: **declaring `configs:` at the top level does not automatically grant configuration to every container**. A service must list the config under `services.<service>.configs`. A granted config appears as a file inside the container, usually mounted read-only. This is a way to distribute **non-sensitive** configuration separated from the image, though it does not replace a secrets store, Docker daemon access controls, or data backups.

This lesson belongs to the **Configs and secrets** chapter of the **DEVOPS_DOCKER_COMPOSE** module. After studying it, you will be able to read and write Compose configurations with `configs`, grant only the required files to each service, verify actual mounts, distinguish configs from environment variables, volumes, and secrets, and handle configuration changes when building reproducible development/integration testing stacks with networks, healthchecks, dependencies, and persistent data.

## 1. Why Use `configs` Instead of Baking Files into the Image?

Suppose the same application image is used for dev and integration tests. If the Dockerfile uses `COPY` to bake every config into the image, changing a retry threshold can force an image rebuild, and the image easily becomes coupled to environment-specific values. When `configs` are declared, the image stays unchanged, and Compose supplies the appropriate configuration files at container creation time.

```text
     Config files on host / deployment platform
                │                   │
                ▼                   ▼
       configs: common_cfg    configs: api_cfg
                │                   │
                ├────┐              │
                ▼    ▼              ▼
           service api        service worker
         common + api_cfg     common + worker_cfg
                │                   │
                └── internal network ┘
```

In the diagram, `api` and `worker` share `common_cfg` while each receives only its own specific file. Being on the same network does not allow one container to read the other's filesystem.

| Delivery Method | Data Form Inside Container | Best Suited For |
| --- | --- | --- |
| Dockerfile `COPY config ...` | File inside an image layer | Fixed configuration that is part of the application artifact. |
| `environment` / `env_file` | Process environment variables | Short values such as ports, feature flags, or URLs; avoid secrets in env. |
| Compose `configs` | Config file granted to a service | Non-sensitive text/JSON/YAML/INI files separated from the image and scoped per service. |
| Bind mount `volumes:` | Host file or directory mounted into container | Development/hot reload or host-managed data; can be read-write depending on settings. |
| Compose `secrets` | Secret file granted to a service | Passwords, tokens, certificate keys; still requires protecting host sources and permissions. |
| Named volume | Docker-managed data storage | Databases, uploads, stateful data that must survive container recreation. |

`configs` and `secrets` have very similar file-granting syntax, but **you must classify the content before choosing**: configs are non-secret configuration data; secrets are sensitive information requiring dedicated protection measures. A file containing `DB_PASSWORD=...` does not become safe merely by calling it a config.

## 2. Two Places for `configs` in Compose

Compose uses the same `configs` keyword at **two different levels**, with distinct meanings:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - api_settings             # GRANTS config to service api

configs:
  api_settings:                 # DECLARES config source
    file: ./config/api.conf
```

Reading bottom-up:

1. `configs.api_settings.file` at the top level selects the source file `./config/api.conf` from the machine holding the Compose project. That file must exist when Compose needs to deploy the configuration source.
2. `services.api.configs` injects the `api_settings` config into **the container of service `api`**.
3. If there is a `worker` service that does not list `api_settings`, worker **does not receive this config mount** just because the config exists at the top level.

If a service references a config that is undeclared or missing on the platform, stack creation will be invalid or fail. If a top-level config is declared without any service using it, do not assume containers will still receive that file.

### Short Syntax: Config Name Also Determines Default Destination

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - api_settings

configs:
  api_settings:
    file: ./config/api.conf
```

For Linux containers under the Compose Specification, short syntax typically mounts the config at `/api_settings`. On Windows containers, the default location follows different rules. Because real applications usually expect a specific path like `/etc/app/config.yaml`, the following long syntax is easier to control.

### Long Syntax: Explicitly Specifying `source` and `target`

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: api_settings
        target: /tmp/api.conf

configs:
  api_settings:
    file: ./config/api.conf
```

- `source` is the **logical config name** declared at the top level, not a host path.
- `target` is the **file path inside the container** where the application can read it via filesystem APIs.
- `file` is the **source path** on the deployment machine/platform; do not confuse it with `target`.
- Files granted via the config mechanism are **read-only by design**. Do not let the application try to modify this config from inside the container; change the source and follow a proper rollout process instead.

You can set different `target` paths for the same config across different services if each application expects its own path. Choose clear target names and avoid shadowing important files already present in the image without verifying the impact of the mount.

## 3. Lab: Two Services Receiving Three Configuration Files Under Least Privilege

This lab uses Alpine and requires no Dockerfile, private registry, or secret data. Each service stays running in the background so we can `exec` in and inspect. The `.conf` files contain only public sample data, not passwords.

Create a new directory with this structure:

```text
configs-grants-lab/
├── compose.yaml
└── config/
    ├── common.conf
    ├── api.conf
    └── worker.conf
```

Do not use a directory containing real data, since commands in other Docker labs might alter or remove resources unexpectedly. This exercise uses an isolated project and publishes no host ports.

### Step 1 — Create Three Source Files

Contents of `config/common.conf`:

```ini
APP_ENV=integration
RETRY_LIMIT=3
```

Contents of `config/api.conf`:

```ini
HTTP_PORT=8080
API_FEATURE=enabled
```

Contents of `config/worker.conf`:

```ini
WORKER_CONCURRENCY=2
QUEUE_NAME=jobs
```

All three are **regular files** on the machine hosting the project; these are not environment variables automatically read by Compose into the container. Applications must **read the mounted file themselves** or be pointed to its path via an env variable. In this lab, we use `cat` to inspect contents; do not blindly `source` `.conf` files as shell scripts, since real configs may not be valid shell syntax and files from untrusted sources can execute arbitrary code.

### Step 2 — Write `compose.yaml`

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    configs:
      - source: common_cfg
        target: /tmp/common.conf
      - source: api_cfg
        target: /tmp/api.conf
    healthcheck:
      test: ["CMD-SHELL", "test -r /tmp/common.conf && test -r /tmp/api.conf"]
      interval: 5s
      timeout: 3s
      retries: 5

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    configs:
      - source: common_cfg
        target: /tmp/common.conf
      - source: worker_cfg
        target: /tmp/worker.conf
    healthcheck:
      test: ["CMD-SHELL", "test -r /tmp/common.conf && test -r /tmp/worker.conf"]
      interval: 5s
      timeout: 3s
      retries: 5

configs:
  common_cfg:
    file: ./config/common.conf
  api_cfg:
    file: ./config/api.conf
  worker_cfg:
    file: ./config/worker.conf
```

Notes:

- `api` is granted `common_cfg` and `api_cfg`; it is **not** granted `worker_cfg`.
- `worker` is granted `common_cfg` and `worker_cfg`; it is **not** granted `api_cfg`.
- Both have target `/tmp/common.conf`, yet these are **two separate container filesystems**, not a single shared file writable from inside a container.
- `/tmp/*.conf` paths are chosen for easy inspection on Alpine; in a real application, use a path the app supports, such as `/etc/myapp/config.yaml`.
- The healthcheck only verifies that the files are readable under the check command's privileges; it **does not validate configuration syntax or semantics**. A real application should add a parse/validation step.

### Step 3 — Validate the Effective Model

From the `configs-grants-lab` directory, run:

```bash
docker context show
docker compose version
docker compose -p configs-grants-lab -f compose.yaml config --quiet
docker compose -p configs-grants-lab -f compose.yaml config
```

In the output, locate `services.api.configs` and `services.worker.configs`. The expected result is that each service receives **two** configs with `source` and `target` as defined. The top-level `configs:` section has **three** file sources; not all three are granted to every service.

`docker compose config --quiet` helps catch syntax errors or invalid config references, but it **does not prove the Docker daemon can mount the file or that the application can read it**. Runtime verification requires starting the services and reading from inside the containers.

### Step 4 — Start the Services and Check Status

```bash
docker compose -p configs-grants-lab -f compose.yaml up -d
docker compose -p configs-grants-lab -f compose.yaml ps
```

With Docker Compose V2 and a compatible Docker Engine, both services should start and become healthy after a few healthcheck intervals. If errors occur, inspect `docker compose ... ps -a` and `docker compose ... logs`. Docker may need to pull the Alpine image if not already cached.

### Step 5 — Read Only the Granted Configs

In the `api` service:

```bash
docker compose -p configs-grants-lab -f compose.yaml exec -T api \
  sh -c 'cat /tmp/common.conf /tmp/api.conf; if test -e /tmp/worker.conf; then echo "UNEXPECTED: worker config mounted"; else echo "worker config not mounted"; fi'
```

Expected output:

```text
APP_ENV=integration
RETRY_LIMIT=3
HTTP_PORT=8080
API_FEATURE=enabled
worker config not mounted
```

In the `worker` service:

```bash
docker compose -p configs-grants-lab -f compose.yaml exec -T worker \
  sh -c 'cat /tmp/common.conf /tmp/worker.conf; if test -e /tmp/api.conf; then echo "UNEXPECTED: api config mounted"; else echo "api config not mounted"; fi'
```

Expected output:

```text
APP_ENV=integration
RETRY_LIMIT=3
WORKER_CONCURRENCY=2
QUEUE_NAME=jobs
api config not mounted
```

These results demonstrate **per-service config mount scoping**: a service without a config declared does not see the file at that target. This is a file distribution and privilege-reduction mechanism at the Compose design level; it is **not an absolute security boundary** against someone with Docker daemon privileges or host file read access.

### Step 6 — Inspect Metadata to Verify Mount Paths

```bash
docker compose -p configs-grants-lab -f compose.yaml ps -q api
docker compose -p configs-grants-lab -f compose.yaml ps -q worker
```

Take the returned container IDs and substitute them into:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

In each container's output, find the mounts with `Destination` matching `/tmp/common.conf` and the service-specific file. In **local Docker Compose with file-backed configs**, config files may be implemented via bind mounts; the type reported in `docker inspect` may appear as `bind`. This **does not turn a `configs` declaration into `volumes` in terms of intent and grant scope**, though it shows the underlying implementation mechanism on this platform.

`CONTAINER_ID` is a placeholder that must be replaced with an actual ID. Do not paste it literally into your shell. Do not use this inspect output to assume data volumes are backed up or configs are encrypted: `inspect` only shows how Docker created the mounts.

### Step 7 — Clean Up the Lab

```bash
docker compose -p configs-grants-lab -f compose.yaml down
```

Compose stops and removes the project's containers and networks; `config/common.conf`, `config/api.conf`, and `config/worker.conf` remain **files on the host** and are not removed by `down`. This lab has no named volumes; in real stacks, avoid `down --volumes` if databases or applications need to retain data.

## 4. Scope Control: Top-Level Config Does Not Mean Service Read Access

Consider this short configuration:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - public_settings

  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]

configs:
  public_settings:
    file: ./config/public.conf
```

In this model, `api` is granted `public_settings`; `worker` has no `configs:` section so it receives no mount. When you only need to add the config to `worker`, edit **worker's grant configuration**:

```yaml
services:
  worker:
    configs:
      - public_settings
```

The snippet above only illustrates the **additional declaration** in Compose, not a standalone runnable file missing service/image and config source declarations. Verify `docker compose config` output after merging Compose files.

File grant scope should follow the **least privilege** principle: a service receives only the configs it needs. However, a granted service can read the contents according to filesystem permissions inside the container; a process with suitable privileges inside that container can read the entire file. Do not rely on config mounts to isolate access between two processes **within the same container**.

### Do Not Confuse Network Access with Config Read Access

Two services on the same network can connect via service names and internal ports, yet do not automatically share mounts or file read permissions. Conversely, a service granted a config file does not need to publish `ports` to read that file. Network resources and filesystem mounts are two independent layers:

| Attribute | Controls | Does Not Control |
| --- | --- | --- |
| `services.api.networks` | Networks that API joins | Whether config files are granted |
| `services.api.ports` | Ports published to the host | Internal config read permissions |
| `services.api.configs` | Which configs are mounted into API | Network routing to the database |
| `services.api.secrets` | Which secrets are granted to API | Read access to other ungranted configs |
| `volumes` | Mounts data sources with their respective lifecycles | Automatically classifying data as a secure secret |

If a configuration file is only needed by `worker`, do not grant it to `api` simply because "both services belong to the same project." Reducing unnecessary mounts limits the blast radius if an application has bugs or is compromised, though strict host/daemon permissions and operational policies remain necessary.

## 5. Changing Paths, Access Permissions, and Config Source Types

### `file` Source Paths Are Resolved on the Compose Side

Given:

```yaml
configs:
  api_cfg:
    file: ./config/api.conf
```

`./config/api.conf` is the **source file** path in the Compose context; in projects using multiple `-f` flags, relative paths are normally resolved from the base directory of the first Compose file or `--project-directory` if specified. If CI runs from a different workspace or uses a remote Docker context, verify that the source file actually exists and is accessible to the platform.

A common mistake is having `/tmp/api.conf` in the Compose file when `./config/api.conf` does not exist on the machine: YAML syntax may be valid, yet container creation will fail. Create the actual source file or fix `file:`, **do not** change the container's `target` to work around a host path mistake.

### `uid`, `gid`, and `mode` in Long Syntax

The Compose Specification allows access fields in long syntax, for example:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: api_cfg
        target: /tmp/api.conf
        uid: "1000"
        gid: "1000"
        mode: 0444

configs:
  api_cfg:
    file: ./config/api.conf
```

However, **do not assume these attributes are enforced identically across all platforms**. With local Docker Compose using `file:` configs, Docker documentation notes that `uid`, `gid`, and `mode` are not fully enforced as declared because bind mounts do not support ownership remapping the way a dedicated config store does. Check actual UID/GID/mode **inside the container** using appropriate tools before depending on them. Specifying `mode` should not be treated as a substitute for protecting source file permissions on the host.

Config files may be readable by processes in the container under standard read permissions by default; they are not an appropriate place to put passwords just because you wrote `mode: 0400`. If the app runs non-root, verify file read permissions, parent directory traversal permissions, and filesystem backend behavior.

### `external` Source Form

Besides file sources, a configuration can reference an **existing config on the deployment platform**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    configs:
      - source: org_policy
        target: /tmp/policy.conf

configs:
  org_policy:
    external: true
    name: organization-policy-v3
```

`external: true` means Compose **does not create the config from a file**; the platform must already have the `organization-policy-v3` config object before deployment. If absent, deployment fails. **Support for external configs depends on the deployment backend/target**: for example, Docker Swarm manages config objects, whereas local Docker Compose with file-based configs behaves differently. Do not treat this example as a command guaranteed to work on a standalone daemon without an external config store.

An external config has an owner and lifecycle outside the current Compose project; define who is allowed to create, update, and delete it. In systems with immutable config objects, updating content typically requires **creating a new config version**, updating references, and redeploying rather than overwriting the active object in place.

## 6. Changing Granted Configs: Reload, Restart, or Recreate?

Two kinds of changes must be distinguished:

1. **Changing source file content:** for file-backed configs in local Docker Compose, the file may be bind-mounted, so content edits *in place* may become visible. However, behavior when editors replace files via a new inode, synchronization across Docker Desktop/remote daemons, and application reload support all vary. Do not rely on host file edits automatically updating running processes.
2. **Changing the granted config list or `target`:** this changes the **container definition**. `docker compose restart` only restarts the existing container; it does not add new mounts or change targets. You must run `docker compose up -d` so Compose applies the new definition and recreates the service as needed; use `--force-recreate` if you need to guarantee recreation.

Example after editing `config/api.conf` in the lab:

```bash
docker compose -p configs-grants-lab -f compose.yaml config --quiet
docker compose -p configs-grants-lab -f compose.yaml up -d --force-recreate --no-deps api
docker compose -p configs-grants-lab -f compose.yaml exec -T api cat /tmp/api.conf
```

Run this snippet only while the lab is active or after bringing it back up. `--no-deps` limits the operation to the `api` service; in the lab it has no dependencies. In production stacks, do not bypass dependencies when related services also need updates.

If the application needs to reload its configuration, use the application's proper mechanism: send a reload signal, call a reload endpoint, or recreate the container. **Recreation alone does not prove the application parsed the new file properly**; check logs, healthchecks, or actual behavior after applying.

### Things to Check Before Changing Configs

- **Sensitive values:** if a file already contains tokens or passwords, move them to secrets/a secret store instead of continuing to distribute them as open configs.
- **Consistency:** changing multiple files independently can create a window where services read incompatible versions. Version configurations, test them, and roll out changes in a planned order.
- **Rolling updates:** local Docker Compose does not automatically provide rolling/zero-downtime updates for every app. Recreation can drop connections; prepare retries and rollback capability.
- **Data:** changing a config file is not a reason to delete a named volume. If a config changes database schemas or data directories, plan migrations and backups separately.
- **Source access permissions:** anyone able to edit a host config file can alter the behavior of containers mounting it; enforce Git reviews and filesystem permissions.

## 7. Distinguishing `configs` from `secrets`, `environment`, and `volumes`

In a Compose stack, these mechanisms can coexist:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    environment:
      APP_ENV: integration
      CONFIG_PATH: /tmp/api.conf
    configs:
      - source: api_cfg
        target: /tmp/api.conf
    secrets:
      - db_password
    volumes:
      - api_data:/var/lib/app

configs:
  api_cfg:
    file: ./config/api.conf

secrets:
  db_password:
    file: ./local-secrets/db_password

volumes:
  api_data:
```

This configuration **illustrates the differences**, not a follow-up lab: running it would require creating the config source and secret file, and ensuring the app reads those paths. Each layer has a distinct role:

| Mechanism | Intended Use | Notes |
| --- | --- | --- |
| `environment.CONFIG_PATH` | String pointing to the config location | Does not mount or create the config file itself. |
| `configs.api_cfg` | Non-sensitive configuration file | Granted only to listed services; app must read the file. |
| `secrets.db_password` | File containing a password for granted services | Avoid printing contents via `cat`/logs; protect source file, permissions, and secret store. |
| `volumes.api_data` | Persistent application write data | Survives recreation and normal `down`; requires backups. |

A granted secret in Compose typically defaults to `/run/secrets/<secret_name>` on Linux or a configured target, yet security guarantees **differ between local Docker Compose and orchestration platforms**. Do not assume a host secret file is encrypted by Docker simply because `secrets` is used. For production environments, apply proper secrets management policies and per-service grants.

If an application's configuration is a long YAML file, converting every line into environment variables makes reviews harder. If an application only needs `LOG_LEVEL`, `DATABASE_HOST`, and a few simple values, environment variables can be more convenient than a separate config file. Choose according to program requirements, without mixing sensitive secrets into unprotected configs.

## 8. Integrating into a Multi-Service Stack with Networks and Healthchecks

Configs are solely the **file content delivery** layer; they do not orchestrate connections to other services. For example, `api` receives `/tmp/api.conf` with `DB_HOST=db` inside, yet being able to read the file does not guarantee `db` resolves, PostgreSQL is running, or the password is correct.

When building a complete stack, check in order:

1. **Does the config source exist?** Correct `file`, correct base directory, no duplicate or missing logical names.
2. **Is the right config granted to the service?** Inspect `services.<service>.configs` in `docker compose config` output.
3. **Where does the container see the file?** Use `exec`/`inspect` to confirm `target` and read permissions in the right container.
4. **Does the application parse and use the file?** Check startup logs, validation, and healthchecks; do not equate "file exists" with "config applied."
5. **Are networks and dependencies right?** Use service names/internal ports, verify `depends_on` and healthchecks, and do not mistake an unready app for a mount error.
6. **Are data and secrets separated?** Config files should not overwrite named volumes, and passwords should not be stored in public configs.

In CI, `docker compose config --quiet` catches configuration errors early; however, actual mounting, read permissions, and application startup can only be confirmed after `up` and smoke tests. Each job running on its own daemon or project name must provide the required source config files: they are **not built into the image simply because top-level configs exist**.

### Per-Environment Configuration and Reproducibility

A project can have `config/dev.conf` and `config/integration.conf`, then select the file via multiple Compose files or an interpolated variable. For example:

```yaml
configs:
  api_cfg:
    file: "./config/${APP_ENV:-dev}.conf"
```

This snippet illustrates **only the top-level section**. Ensure `APP_ENV` is controlled, the target file exists, and the service grants `api_cfg`. Do not allow an uncontrolled variable value to point a config file at an arbitrary path containing sensitive data. During CI review, inspect `docker compose config` to see the resolved file path.

For file-based config sources, versioning content in Git, using checksums, or managing via release pipelines makes environments far more reproducible than manually editing files on a server. Avoid committing secret information alongside these public configuration files.

## 9. Common Errors and Diagnostics

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Container cannot see `/tmp/api.conf` | Service missing `configs:`, wrong source/target, or wrong project | Check `docker compose config`, `ps`, and `services.api.configs`; inspect mounts. |
| File declared at top level but service cannot read it | Top level only defines source, not granted to service | Add the config under `services.<name>.configs` for the right service. |
| `config not found` / undefined config | Typo in `source` name or missing top-level declaration | Match logical names against `docker compose config --quiet` output. |
| Mount error because source does not exist | `file: ./config/...` points to wrong path or missing in CI | Verify base path and host/runner file in the right context. |
| `Permission denied` when app reads config | Effective UID/GID/mode on mounted file disallows reading | Check source and in-container permissions; do not rely solely on declared `uid/gid/mode`. |
| App reports invalid config even though file exists | Invalid YAML/JSON/INI, app reads a different path, unsupported key | Validate format and check application logs. |
| Edited config file on host but app keeps old values | App caches config or mount did not update as expected | Inspect actual file in container; reload app or recreate as planned. |
| After `restart`, newly added config in YAML is still missing | Restart does not add mounts to existing containers | Run `docker compose up -d`, using `--force-recreate` if needed. |
| `external config does not exist` | `external: true` used but config object absent or unsupported by backend | Check deployment target and config owner; do not mix local Compose/Swarm carelessly. |
| Config granted to a service that does not need it | Copy-pasted `configs` from another service | Review least privilege and remove unnecessary grants. |
| Password appears in config or logs | Confused configs with secrets or printed file for debugging | Reclassify data, revoke exposed secret, move to a proper secret store. |
| Works locally but CI reports config not found | Host file missing from checkout, different path, bind mount/remote daemon | Ensure source file is provisioned in CI and check effective path. |

Never fix config errors by opening public ports, granting `privileged`, or deleting volumes. Those actions do not fix per-service file grants and can increase security risks or cause data loss.

## 10. Implementation Checklist and Self-Test Questions

- [ ] Classified files: **non-sensitive config** vs. **secret** requiring protection.
- [ ] Each config declared in top-level `configs` with an appropriate source.
- [ ] Each service lists only the configs it actually needs in `services.<name>.configs`.
- [ ] Understand the difference between `source` (logical config name), `file` (source path), and `target` (path inside container).
- [ ] Understand short and long syntax, and choose explicit targets when the application needs a stable path.
- [ ] Verified source file existence and read permissions in the actual Docker environment.
- [ ] Do not assume `uid/gid/mode` are enforced on local Docker Compose file-backed configs.
- [ ] Use `docker compose config` to verify grants and `exec`/`inspect` to inspect actual file mounts.
- [ ] Know that changing the config list or target requires recreation; updating file content may require a separate application reload.
- [ ] Do not confuse configs with runtime environment, named volumes, or secrets.
- [ ] Protect persistent data and never run `down --volumes` just to update a config.

**Question 1:** A Compose file declares `configs.api_cfg.file`, yet no service has `configs: [api_cfg]`. Does the `api` container receive the file automatically? **No.** Top-level only declares the source; the service must be explicitly granted it.

**Question 2:** In the lab, why can't `worker` see `/tmp/api.conf` even though `api` and `worker` belong to the same project? **Because `worker` was not granted `api_cfg`.** A shared network or project does not imply shared mounts.

**Question 3:** Does `source: api_cfg` in `services.api.configs` point directly to `./config/api.conf` on the host? **Indirectly yes, via the top-level `configs.api_cfg.file` definition.** `source` is the logical name; `file` is the actual host path.

**Question 4:** You add `worker_cfg` to the `api` service in the Compose file and only run `docker compose restart api`. Will the new mount appear? **Do not expect it to.** Restart preserves the old container configuration; you need `docker compose up -d` to apply changes and recreate as needed.

**Question 5:** Should you put a private API token inside `configs` and protect it with `mode: 0400`? **No.** Config files are not a secrets management mechanism; permissions on local file-backed configs are limited and do not replace source protection. Use `secrets` or an appropriate secret store.

**Conclusion:** In Docker Compose, the fundamental rule is to **declare sources at top-level `configs`, then selectively grant files under `services.<name>.configs`**. Long syntax clearly defines the path the application reads; `config` and `inspect` verify both design and actual mounts. Separating config files from images enables reproducible development and testing, provided you manage sources, read permissions, versions, and update lifecycles as part of multi-container operations.
