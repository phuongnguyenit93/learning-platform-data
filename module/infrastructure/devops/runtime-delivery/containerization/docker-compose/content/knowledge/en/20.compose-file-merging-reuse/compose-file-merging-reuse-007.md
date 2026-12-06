# Reusing Services with `extends` and Verifying Related Resources

## Lesson Objectives

After this lesson, you will be able to:

- Explain that `extends` **inherits attributes from a Docker Compose service**, rather than importing an entire application or automatically creating resources that the referenced service uses.
- Declare `extends.service` when the template service is in the same file and `extends.file` when the template lives in another file.
- Predict merge outcomes for mappings, scalars, and sequences; distinguish exceptions such as `command`, `entrypoint`, `healthcheck.test`, and mounts sharing the same `target`.
- Inspect all resources referenced by an inherited service: `depends_on` services, named volumes, networks, configs, secrets, `links`, `volumes_from`, and namespace references.
- Detect errors caused by missing referenced resources, wrong template file paths, wrong service names, circular inheritance, and unintentionally inherited security settings.
- Use `docker compose config` with `--quiet`, `--services`, `--volumes`, and `--images` to validate the final model before `up`.
- Choose appropriately among `extends`, multi-file `-f` merging, `include`, and YAML anchors/`x-`.
- Practice with an Alpine + Redis stack using healthchecks, networks, named volumes, configs, and secrets to prove that **all related resources must be declared**.

This lesson belongs to the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches how to use Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration-test stacks; and manage dependencies, secrets, persistent data, and failures. Reusing configurations reduces duplication, yet it can also lead applications to mount wrong volumes, expose unintended ports, or miss dependencies if you fail to inspect Compose's resolved model.

## 1. `extends` Inherits a Service, Not an Entire Compose File

An application may use the same image for `api` and `worker` with different commands. Copy-pasting the whole configuration between them causes shared values like `LOG_LEVEL`, user, network, or restart policy to drift over time.

`extends` allows defining a service based on a **template service** and overriding fields that need to differ:

```yaml
# compose.yaml: same-file structure example
services:
  base:
    image: alpine:3.20
    environment:
      LOG_LEVEL: info
      APP_MODE: base

  worker:
    extends:
      service: base
    environment:
      APP_MODE: worker
    command: ["sh", "-c", "echo worker-started"]
```

After inheritance, `worker` has `image: alpine:3.20`, `LOG_LEVEL=info`, `APP_MODE=worker`, and its own command. However, **`base` is also a service declared directly under `services` in the main file**. When starting the whole project, Compose can attempt to run both `base` and `worker`. `extends` **does not automatically turn** a same-file service into a hidden template.

If you want to pull template settings without turning the template into a running project service, the simplest approach is placing the template in a **separate file**.

### 1.1. The Two Fields of `extends`

```yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: development
```

| Field | Function |
| --- | --- |
| `extends.service` | **Required**: name of the template service. |
| `extends.file` | **Optional**: Compose file containing the template service. If omitted, searches the current file. |
| Other fields on `api` | Child service's own settings, adding to or overriding template fields. |

Both the file and service name must exist. Multi-level inheritance like `A → B → C` works when valid, while **circular references `A → B → A` are forbidden**.

### 1.2. Template in a Separate File

Layout:

```text
example/
├── compose.yaml
└── common.yaml
```

`common.yaml`:

```yaml
services:
  app_base:
    image: alpine:3.20
    working_dir: /work
    environment:
      LOG_LEVEL: info
      APP_MODE: base
```

`compose.yaml`:

```yaml
name: extends-basic

services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: integration
    command: ["sh", "-c", "echo app-started"]
```

Run:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
```

Expected:

- `config --services` lists only `app` if the main file declares no other services.
- `app` inherits `image: alpine:3.20`, `working_dir: /work`, and `LOG_LEVEL=info`.
- `APP_MODE` becomes `integration` from the child service.
- `app_base` in `common.yaml` **does not automatically appear** as a service in the final project.

This differs from running `docker compose -f compose.yaml -f common.yaml config`: when you **explicitly merge** both files with `-f`, services and top-level definitions across the selected files enter the model. `extends.file` is not a full-file merge operation.

References: [Docker Docs — extends](https://docs.docker.com/reference/compose-file/services/#extends) and [Extend your Compose file](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/).

## 2. How Does Compose Merge Service Attributes?

Do not think of inheritance as YAML text concatenation. Compose applies rules based on **data type and attribute**.

### 2.1. Mappings: Child Service Wins on Matching Keys

Template:

```yaml
services:
  app_base:
    image: alpine:3.20
    environment:
      LOG_LEVEL: info
      APP_MODE: base
      FEATURE_FLAG: "false"
    labels:
      training.owner: platform
      training.stage: base
```

Inheriting service:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    environment:
      APP_MODE: integration
      FEATURE_FLAG: "true"
    labels:
      training.stage: ci
```

The resulting fields are equivalent to:

```yaml
environment:
  LOG_LEVEL: info
  APP_MODE: integration
  FEATURE_FLAG: "true"
labels:
  training.owner: platform
  training.stage: ci
```

`environment` and `labels` normally merge by key; un-overridden template keys remain. Inspect sensitive environment variables in templates so they are not inherited by services that should not have access.

### 2.2. Scalars: Child Value Wins When Declared

`image`, `working_dir`, `restart`, and other scalar properties take the child service's value when both define them. If the child service **omits them**, the template value is kept.

For example, if template has `restart: "no"` and child has `restart: unless-stopped`, child uses `unless-stopped`. Never assume inherited resource limits, container privileges, or restart policies are automatically safe for every environment.

### 2.3. `command`, `entrypoint`, and `healthcheck.test` Do Not Concatenate Arrays

Template:

```yaml
services:
  app_base:
    image: alpine:3.20
    command: ["sh", "-c", "echo base"]
```

Child:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["sh", "-c", "echo child"]
```

The final `app.command` is only `echo child`, **not** a six-element list combining both commands. `entrypoint` and `healthcheck.test` follow special override rules too. For `healthcheck.disable`, toggling a child service's healthcheck from enabled to disabled also has constraints under the Compose Specification; do not assume every override combination is permitted.

### 2.4. Sequences and Uniquely Keyed Resources

Some lists such as `dns` or `cap_add` combine sequentially. For mounts and ports, however, Compose uses unique keys:

| Service Attribute | Key Identifying Duplicate Items |
| --- | --- |
| `volumes` | Mount `target` path inside the container. |
| `configs` | `target` path. |
| `secrets` | `target` path. |
| `ports` | Tuple `ip, target, published, protocol`. |

Suppose the template has:

```yaml
volumes:
  - old_data:/data
```

And the child service has:

```yaml
volumes:
  - new_data:/data
```

Both mounts use the **same `target` `/data`**, so the new entry merges/overrides by target: the result uses `new_data` at `/data`. Top-level `volumes.new_data` must be declared in the final model.

For ports, if the template publishes `8080:80` and the child adds `18080:80`, because the two entries have different published keys, **both ports can coexist**. Never assume the child automatically replaces the whole port list; this risks leaving unneeded ports open.

**Operational principle:** always inspect `docker compose config` after merging, especially when templates contain `volumes`, `ports`, `configs`, `secrets`, `network_mode`, or bind mounts. See [Compose Merge Specification](https://docs.docker.com/reference/compose-file/merge/).

## 3. Most Important Rule: `extends` Does Not Import Related Resources

Consider this template service:

```yaml
# common.yaml — service fragment only
services:
  app_base:
    image: alpine:3.20
    networks:
      - backend
    volumes:
      - shared_data:/data
    configs:
      - source: app_settings
        target: /etc/settings.ini
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
```

When `app` extends `app_base`, those **reference fields** become part of `app`. However, `extends` **does not automatically declare or import**:

- Top-level `networks.backend`.
- Top-level `volumes.shared_data`.
- Top-level `configs.app_settings`.
- Top-level `secrets.demo_token`.
- The `cache` service referenced in `depends_on`.

Even if `common.yaml` also contained those top-level definitions outside `services.app_base`, using `extends` for `app_base` **does not import the rest of that model**.

### 3.1. Resource Checklist After Inheritance

| Inherited Field | Copied into Child Service Config? | Must Be Provided Separately |
| --- | --- | --- |
| `depends_on: cache` | Dependency relation on `cache`. | Service `cache` must exist in the final model; if waiting for `service_healthy`, `cache` needs a healthcheck. |
| `networks: [backend]` | Child service joins `backend`. | Top-level `networks.backend` or a valid network must be provided. |
| `volumes: [shared_data:/data]` | Logical volume mount `shared_data` at `/data`. | Top-level `volumes.shared_data` and proper data lifecycle management. |
| `secrets: [demo_token]` | Secret mount grant for child service. | Top-level `secrets.demo_token`, real secret source, and file permissions. |
| `configs: [app_settings]` | Config mount grant for child service. | Top-level `configs.app_settings` and config source. |
| `links` or `volumes_from` | References to other services/resources may remain in config. | Verify target services and tool/runtime semantics. |
| `network_mode: service:sidecar` | References another service's network namespace. | Service `sidecar` must exist and share mode must be compatible. |
| `pid: service:...` or `ipc: service:...` | References another service's namespace. | Referenced service must exist in the project; evaluate isolation risks. |

Having a resource **name** inside a service configuration does not mean Compose has the **definition** of that resource. If missing, `docker compose config --quiet` usually fails with an invalid-reference error.

### 3.2. Broken Example: Final Model Missing Resources

`compose.yaml`:

```yaml
services:
  app:
    extends:
      file: ./common.yaml
      service: app_base
```

Suppose `common.yaml` holds `app_base` referencing `backend`, `shared_data`, `demo_token`, `app_settings`, and `cache` as above. Running:

```bash
docker compose config --quiet
```

causes Compose to reject the model because `cache` is undeclared or top-level resources are missing. Never fix this error by stripping out required security, secret, or dependency fields just to pass YAML validation; declare the required resources properly in the main model.

### 3.3. Lesson on Responsibility Boundaries

| Layer | What Compose Handles | What You Still Must Verify |
| --- | --- | --- |
| **Service inheritance** | Merges properties from `app_base` onto `app`. | Does the service inherit unneeded ports, privileges, mounts, or variables? |
| **Resource definitions** | Reads top-level `volumes`, `networks`, `configs`, `secrets`, and services in main model. | Do references point to the right resources and right environment? |
| **Runtime creation** | Creates containers/networks/volumes and mounts configs/secrets as configured. | Are files, permissions, images, and Docker context available? |
| **Application** | Can wait for healthy dependencies when `depends_on` specifies it. | Does the app read secrets, connect to Redis, retry outages, and persist data properly? |

`docker compose config` validates the model; **it does not prove** runtime operations will succeed.

### 3.4. `external` Resources: Declaring Them Does Not Make Docker Create Them

If the main model declares a volume or network as `external: true`, Compose expects that resource to be provisioned and managed **outside the project**. Standalone example independent of the lab below:

```yaml
volumes:
  shared_data:
    external: true
    name: organization-shared-data
```

Here, `extends` still only inherits the `shared_data:/data` mount; `volumes.shared_data` must be declared in the main model, and the **physical volume `organization-shared-data` must already exist on the target Docker daemon**. Compose does not auto-create missing external volumes. Likewise, `networks.backend.external: true` requires the network to exist beforehand. `docker compose config --quiet` checks syntax and references, not whether external resources exist, are accessible, or contain valid data at runtime.

**Do not change lab volumes to `external: true`** unless you provision the matching resource manually. External volumes are not deleted by `docker compose down -v`, yet they still require backups and separate administration.

## 4. Lab: Template with Dependencies, Network, Volume, Config, and Secret

This lab intentionally uses `extends` on a service fragment **with multiple references** to demonstrate the main project's responsibility for declaring resources. It uses Alpine + Redis, with no real passwords and no Redis port published to the host.

### 4.1. Preparation

Prerequisites: running Docker Engine or Docker Desktop using Linux containers, Compose plugin installed, and ability to pull `alpine:3.20` and `redis:7-alpine`.

Create the layout:

```text
compose-extends-lab/
├── compose.yaml
├── common.yaml
├── config/
│   └── settings.ini
└── secrets/
    └── demo-token.txt
```

Lab files use dummy data only—never production repositories or real credentials. `common.yaml` sits in the same main directory to avoid relative-path ambiguity.

### 4.2. Template File `common.yaml`

```yaml
services:
  app_base:
    image: alpine:3.20
    working_dir: /work
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      CACHE_HOST: cache
    networks:
      - backend
    volumes:
      - shared_data:/data
    configs:
      - source: app_settings
        target: /etc/settings.ini
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
```

The template contains **only the `app_base` service**, not a standalone runnable stack. It references network `backend`, named volume `shared_data`, config `app_settings`, secret `demo_token`, and dependency `cache`, without defining any of those resources.

### 4.3. Main File `compose.yaml`

```yaml
name: compose-extends-lab

services:
  app:
    extends:
      file: ./common.yaml
      service: app_base

    environment:
      APP_MODE: integration

    command:
      - /bin/sh
      - -c
      - |
        test -r /run/secrets/demo_token || exit 10
        test -r /etc/settings.ini || exit 11
        test -d /data || exit 12
        echo "app-ready:$${APP_MODE}:$${LOG_LEVEL}"
        sleep 600

  cache:
    image: redis:7-alpine
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

networks:
  backend:

volumes:
  shared_data:

configs:
  app_settings:
    file: ./config/settings.ini

secrets:
  demo_token:
    file: ./secrets/demo-token.txt
```

**Every resource is explicitly declared:**

1. Service `cache` exists with a Redis healthcheck; `depends_on.cache.condition: service_healthy` is inherited.
2. Top-level `networks.backend` lets `app` and `cache` share the network.
3. Top-level `volumes.shared_data` provides the volume mounted at `/data` on `app`.
4. Top-level `configs.app_settings` loads from `config/settings.ini`.
5. Top-level `secrets.demo_token` loads from `secrets/demo-token.txt`.
6. Service `app` overrides `APP_MODE=integration`; `LOG_LEVEL=info` stays inherited from the template.

**Using `$$` in `command`:** inside YAML, `$${APP_MODE}` stops Compose from interpolating on the CLI host and passes `${APP_MODE}` through to the shell running **inside the container**. This lets us observe container runtime variables rather than host shell values.

### 4.4. Test Config and Secret Files

`config/settings.ini`:

```ini
[application]
title = Extends Lab
feature_enabled = false
```

`secrets/demo-token.txt`:

```text
demo-only-not-a-real-token
```

This is a **public demo string**, not a real token. In real projects, secrets must come from controlled sources, never be committed, never enter Docker build contexts, and never be printed to logs or CI artifacts.

### 4.5. Step 1 — Static Validation Before `up`

From inside `compose-extends-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --volumes
```

Expected results:

| Check | Expected Result |
| --- | --- |
| `config --quiet` | Succeeds if source files, YAML, and references are valid. |
| `config --services` | Contains `app`, `cache`, **and NOT `app_base`**. |
| `config --volumes` | Contains `shared_data`. |
| `app.environment.APP_MODE` | `integration`. |
| `app.environment.LOG_LEVEL` | `info`. |
| `app.environment.CACHE_HOST` | `cache`. |
| `app.depends_on.cache.condition` | `service_healthy`. |
| `app.networks` | Contains `backend`. |
| `app.volumes` | Contains named volume `shared_data` at `/data`. |
| `app.configs` | Contains target `/etc/settings.ini`. |
| `app.secrets` | Contains secret `demo_token`. |

Because this lab has **no sensitive values**, you can also view:

```bash
docker compose config
```

Do not save raw full config output in CI when real models contain interpolated variables, configs, or secrets. Use `config --quiet` for routine validation.

### 4.6. Step 2 — Prove Missing Resources Cause Errors

On **a separate copy of the lab**, temporarily remove top-level `networks.backend` in `compose.yaml` without editing `common.yaml`, then run `docker compose config --quiet`. Expect a missing-network error even though `app_base` still has `networks: [backend]`.

Repeat with `volumes.shared_data`, `configs.app_settings`, or `secrets.demo_token`. Removing the `cache` service will make `app`'s `depends_on.cache` fail validation too.

These are **intentional** errors to demonstrate `extends`'s boundaries. Never delete resources in projects holding real data. Restore the full model before running `up`.

### 4.7. Step 3 — Start and Verify Runtime

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 app
docker compose logs --tail=30 cache
```

Once Redis is healthy, Compose starts `app`. `app` checks that the secret, config, and `/data` directory are readable, then prints:

```text
app-ready:integration:info
```

`sleep 600` keeps the container alive so you can inspect it with `exec`. When the sleep ends, the container exits normally; this is **not** a production daemon pattern.

If `app` exits with code `10`, `11`, or `12`, check the secret, config, or volume paths respectively rather than jumping to conclusions about inheritance.

### 4.8. Step 4 — Verify Mounts Without Printing Secrets

```bash
docker compose exec app sh -c 'test -f /run/secrets/demo_token && echo secret-mounted'
docker compose exec app sh -c 'test -f /etc/settings.ini && echo config-mounted'
docker compose exec app sh -c 'test -d /data && echo volume-mounted'
docker compose exec app sh -c 'printf "mode=%s level=%s\n" "$APP_MODE" "$LOG_LEVEL"'
docker compose exec cache redis-cli ping
```

Expected lines:

```text
secret-mounted
config-mounted
volume-mounted
mode=integration level=info
PONG
```

These checks test paths and **non-sensitive** variables without printing secret values. Having a secret file present does not prove the app knows how to use it, just as `PING` does not prove all Redis business queries succeed.

### 4.9. Step 5 — Clean Up the Lab

```bash
docker compose down
```

`down` keeps the named volume `shared_data` by default. Only run `down -v` once you have verified all data in the volume **can truly be deleted** and that you have targeted the right project and context. Never bring that habit to test databases holding data you need to keep.

## 5. Paths and File Reference Scope

### 5.1. Location of `extends.file`

Example:

```text
repository/
├── compose.yaml
└── templates/
    ├── services.yaml
    └── runtime.env
```

`compose.yaml`:

```yaml
services:
  api:
    extends:
      file: ./templates/services.yaml
      service: api_base
```

Under the Compose Specification, a relative `extends.file` is resolved relative to the **main Compose file**. Moving the template file elsewhere can break file or service lookup.

### 5.2. Paths Inside the Template File Require Separate Checking

Suppose `templates/services.yaml` contains:

```yaml
services:
  api_base:
    image: alpine:3.20
    env_file:
      - ./runtime.env
```

Docker docs describe that relative paths for inherited attributes can be adjusted so they continue pointing to the corresponding source when templates live in another directory. Meanwhile, when **merging via multiple `-f` flags**, relative path resolution ties to the first base file.

To avoid guessing wrong between the two mechanisms, run:

```bash
docker compose -f compose.yaml config
```

and inspect the resolved paths in the model, confirming files exist and are accessible on the target daemon host. Avoid absolute paths tied to one developer's home directory.

### 5.3. Remote Docker Daemon Differs from the Laptop Running CLI

Under Docker Desktop, source files can be shared into Desktop's VM. With a remote Docker context, the daemon may run on another machine, so **bind mount host paths** must make sense on the daemon machine rather than being copied automatically from your laptop.

A passing `docker compose config --quiet` **does not prove** a remote daemon can mount source files or read secrets with valid permissions. For CI, verify runner/daemon topology, file provisioning, and Docker context before `up`.

## 6. How `extends` Differs from `-f`, `include`, and YAML Anchors

| Mechanism | What Unit Does It Reuse? | Impact on Top-Level Resources/Services |
| --- | --- | --- |
| **`extends`** | Properties of **one template service**. | **Does not import** referenced dependencies/resources. |
| **`docker compose -f base.yaml -f ci.yaml`** | Entire files merged in order. | Can add/merge services and top-level definitions across selected files. |
| **`include`** | Another Compose model with its own project directory. | Copies definitions from included model; name collisions emit warnings/errors per include rules. |
| **YAML anchors and `x-`** | YAML fragments within the same document. | Reuses YAML structure only; creates no runtime dependencies or cross-file imports. |

### 6.1. When Is `extends` Appropriate?

When API and worker share the same image or many runtime options yet run different commands:

```yaml
# common.yaml
services:
  app_base:
    image: example/app:1.0
    environment:
      LOG_LEVEL: info
      CACHE_HOST: cache
```

```yaml
# compose.yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["/app/api"]

  worker:
    extends:
      file: ./common.yaml
      service: app_base
    command: ["/app/worker"]
```

This is a **conceptual** configuration—not runnable without the image and executables. If both services need `cache`, you must also declare `cache` in the main project.

### 6.2. When Is `-f` More Suitable?

When you need base + overrides for dev/CI:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

Files merge **in order**, allowing later files to override or add. Remember that sequences can append rather than replace whole lists, especially `ports` and mounts.

`-f` fits when you want to add CI services or alter ports and environment at the model level rather than inheriting a single service's properties.

### 6.3. When to Use `include`

If you want to import **an entire database sub-project**—including PostgreSQL service, network, volume, config, and secret—`extends` is not enough. `include` is designed for loading a Compose model and copying its definitions into a larger model.

```yaml
include:
  - ./modules/database/compose.yaml

services:
  api:
    image: example/api:1.0
```

Module file and image are illustrative. Docker Docs note that `include` requires a supporting Compose CLI (**2.20.3** and later); do not use it if your target deployment tool lacks support.

### 6.4. YAML Anchors: Reusing Fragments Within One Document

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_MODE: development

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      ROLE: api

  worker:
    image: alpine:3.20
    environment:
      <<: *common-env
      ROLE: worker
```

Anchor `&common-env` and alias `*common-env` are YAML mechanisms inside a single document, not cross-file Compose references. `x-` is an extension namespace commonly used to hold fragments.

### 6.5. Do Not Use `extends` with `docker stack deploy`

According to Docker Docs, `extends` **is not supported with `docker stack deploy`**. This lesson covers the Docker Compose CLI `docker compose`. If production uses Swarm stacks, choose an appropriate deployment configuration model and tool rather than expecting Compose files to behave identically.

## 7. Inherited Resources Are Also a Security Concern

When you edit `common.yaml`, changes propagate to every service extending it.

### 7.1. Never Put Elevated Privileges into a "Shared" Template

Dangerous example:

```yaml
# Illustrates a design NOT to use for shared templates
services:
  app_base:
    image: alpine:3.20
    privileged: true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    secrets:
      - production_token
```

If both `api` and `worker` extend this template, both inherit wide privileges or sensitive files they do not need. Never rely solely on `config --quiet` to call a config safe: it checks model validity, not security posture.

Instead, separate:

- **Non-sensitive** runtime templates: image, log level, resource defaults.
- Mounts, secrets, and ports tailored to **each specific service**.
- Shared networks/volumes only with clear ownership, permissions, and data lifecycles.
- Diff reviews of the final model for every affected service whenever templates change.

### 7.2. Watch Out for `volumes` and `ports`

A named volume holding database data must never be accidentally inherited by two independent database instances: multiple processes writing to the same data directory can cause **data corruption**.

`ports` merges by unique key. When a template publishes `0.0.0.0:8080:80`, a child service can retain that port even if the author only intended to publish the child's own port. For local dev, bind `127.0.0.1` when only host access is needed, and review both the final model and host firewall.

### 7.3. Protect Secrets and Configs

A template from another source might reference `env_file`, `secrets.file`, `configs.file`, or host bind mounts. Those paths make Compose read files from the host and pass data into containers. Before running `up`, evaluate:

- Which files are read?
- Which services receive those files/variables?
- Could paths point to personal documents or secrets provided by someone else?
- Could `docker compose config` output expose sensitive data if shared?
- Does any service gain access to the Docker socket, host network, or elevated privileges?

Never store real tokens in YAML; use public dummy values in labs and secret managers/CI secret stores in real environments.

## 8. Pre-Run and CI Verification Workflow

A practical DevOps workflow should follow these steps:

1. **Lock inputs:** pick the main Compose file, template file, `-f` overrides, `--env-file`, project name, and Docker context.
2. **Static check:** run `docker compose ... config --quiet` to catch syntax errors, circular inheritance, invalid references, and missing source files detectable by Compose.
3. **Inspect services:** `config --services` to ensure template services were not accidentally included as running containers.
4. **Inspect networks/volumes:** check top-level definitions and actual mounts after inheritance; never mistake a name in a template for an already-created resource.
5. **Inspect configs/secrets:** verify source files, permissions, and per-service grants; keep secret contents out of logs.
6. **Security review:** review `ports`, `privileged`, `cap_add`, `network_mode`, bind mounts, `secrets`, and final images.
7. **Runtime testing:** start in a test environment, check `ps`/healthchecks/logs, and test service connectivity, config/secret files, and data persistence.
8. **Clean up the right project:** use matching `-f`, `-p`, and Docker context; never run `down -v` on volumes holding data to preserve.

Example CI commands **when those files already exist**:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --services
```

If the pipeline runs `up`, use **the exact same file set and variable source that were validated**. Never validate one configuration and deploy a different file set.

**Interpolation:** expressions like `image: "example/app:${IMAGE_TAG:-dev}"` are interpolated by Compose from shell/`.env`/`--env-file`; with multiple Compose files, interpolation occurs per file before merging. Always inspect the resolved model using the exact CI environment.

## 9. Common Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `extends.file` not found | Wrong path or moved file. | Check main file and template path; run `config --quiet`. |
| `extends.service` not found | `app_base` does not exist in template file. | Verify exact name under `services` in the template. |
| `Circular reference` | `A extends B` and `B extends A` directly or indirectly. | Refactor into a unidirectional inheritance chain. |
| `app_base` appears in `config --services` | Template defined in main file or template file was passed via `-f`. | Move template to a separate file referenced only via `extends.file` if it should not run. |
| `undefined network backend` | Child inherited network, but project lacks top-level declaration. | Add `networks.backend` to the main model. |
| `undefined volume shared_data` | Service mounts named volume without top-level `volumes` entry. | Declare volume properly and check target data usage. |
| Undeclared secret/config | Child inherited `secrets`/`configs`, yet main model lacks definitions. | Add top-level resources and provision secure source files. |
| `depends_on` points to missing service | Template references `cache` not declared in main project. | Add `cache` service and healthcheck if using `service_healthy`. |
| Unexpected port published | `ports` from template and child merged rather than replacing completely. | Inspect final model; keep ports out of shared templates. |
| Command behaves unexpectedly | `command` was overridden rather than appended as expected. | Check `command` in `config` and runtime logs. |
| `/data` volume points to wrong source | Template and child mounts share target; child overrode source. | Inspect `services.<name>.volumes` and `docker inspect` at runtime. |
| Config/secret file fails to mount in CI | Source not created, wrong path, or runner/daemon differs from dev laptop. | Provision files in the job; check context, permissions, and paths. |
| Model valid yet app fails to reach Redis | Validation does not replace smoke tests, DNS/network, or retry logic. | Check `ps`, healthcheck, logs, and test over service DNS. |
| Service inherits overly broad privileges | Template includes Docker socket mount, `privileged`, or unneeded tokens. | Review security diffs and separate sensitive settings from shared templates. |
| `docker stack deploy` rejects property | `extends` is unsupported in Swarm stack deploy. | Choose a compatible deployment structure/tool. |

## 10. Self-Assessment Exercises

### Question 1 — Does the Template Service Run Automatically?

`compose.yaml` uses:

```yaml
services:
  api:
    extends:
      file: ./common.yaml
      service: app_base
```

`common.yaml` has only `services.app_base.image: alpine:3.20`.

**Answer:** `app_base` is not automatically imported as a project service just because `api` extends it. `docker compose config --services` lists only actual services in the main model, such as `api`.

### Question 2 — Mapping Merge

Template sets `LOG_LEVEL=info`, `APP_MODE=base`; child sets only `APP_MODE=ci`.

**Answer:** Child gets `LOG_LEVEL=info` and `APP_MODE=ci`. Un-overridden mapping keys are preserved.

### Question 3 — Does `command` Concatenate?

Template: `command: ["echo", "base"]`. Child: `command: ["echo", "child"]`.

**Answer:** Child gets `["echo", "child"]`, not a four-element array.

### Question 4 — Named Volumes with the Same Mount Target

Template mounts `old_data:/data`; child mounts `new_data:/data`.

**Answer:** The `/data` mount merges by target and uses `new_data`. Top-level `volumes.new_data` must exist in the final model if it is a named volume.

### Question 5 — Does `depends_on` Create the Dependency Service?

Template has `depends_on.cache.condition: service_healthy`. Main file extends the template without defining `cache`.

**Answer:** No. `extends` only carries the reference; `cache` must be declared in the main project. When waiting for healthy status, `cache` also needs an appropriate healthcheck.

### Question 6 — Is Having `secrets` in the Template Enough?

Template has `secrets: [api_token]` and main file only uses `extends`.

**Answer:** Not enough. The main file must provide top-level `secrets.api_token`, a controlled credential source, and appropriate service grants in the model. Never use real secrets in labs or commit YAML/`.env` files containing tokens.

### Question 7 — `extends` vs. `include`?

A team wants to reuse an app template for web/worker and **import an entire database module** including service, network, and volume.

**Answer:** Use `extends` for the app service template; consider `include` or `-f` merging to import the entire database module. `extends` does not automatically bring related resources into the project.

### Question 8 — Security Bug Propagating from Template

A shared template is edited to add `privileged: true` and mount `/var/run/docker.sock`, while child services make no changes.

**Answer:** Sensitive configurations propagate to every child service. Review the final model per service and remove elevated privileges from shared templates rather than treating a passing `config --quiet` as proof of security.

### Completion Checklist

- I understand `extends` inherits **a single service**, not an entire Compose file.
- I know `extends.service` is required, `extends.file` is optional, and how same-file vs. external templates behave.
- I can predict merges for mappings, scalars, `command`, and unique-key mounts/ports.
- I explicitly declare dependencies, networks, volumes, configs, secrets, and namespace references after inheritance.
- I know why a template file does not automatically create `cache` or top-level resources.
- I verify `docker compose config --quiet` and the full model before `up`.
- I audit inherited security-sensitive fields such as ports, bind mounts, privileges, and secrets.
- I know how to choose among `extends`, `-f`, `include`, and YAML anchors.
- I can complete the Alpine + Redis lab and verify both configuration and runtime.

## References

- [Docker Docs — Define services: extends](https://docs.docker.com/reference/compose-file/services/#extends) — syntax, merging, resource reference limits, and circular references.
- [Docker Docs — Extend your Compose file](https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/) — internal/external template services and relative paths.
- [Docker Docs — Compose Merge Specification](https://docs.docker.com/reference/compose-file/merge/) — mappings, sequences, commands, and unique resources.
- [Docker Docs — Merge multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — `-f` order and base-file path resolution.
- [Docker Docs — Include Compose applications](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — importing submodels and related resources.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/) and [networks](https://docs.docker.com/reference/compose-file/networks/) — top-level resource declarations.
- [Docker Docs — Compose secrets](https://docs.docker.com/reference/compose-file/secrets/) and [configs](https://docs.docker.com/reference/compose-file/configs/) — file grants and security.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — verifying Compose's resolved configuration before runtime.
- [Docker Docs — Trust model for Compose files](https://docs.docker.com/compose/trust-model/) — evaluating risks of host paths, privileges, secrets, and templates.
