# Compose files and the role of project names

## Objectives and context

In the **Docker Compose** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, we have seen that Docker Engine runs containers, Dockerfiles describe how to build images, BuildKit/Buildx builds artifacts, and Docker networking/volumes govern how services connect and store data. However, an application typically consists of **multiple services**: an API, a database, a reverse proxy, a worker, and data initialization tools. Using only a series of `docker run` commands makes maintaining consistent configuration, creating networks, attaching volumes, updating, or cleaning up the application hard to control.

**Docker Compose** addresses this with a **Compose file** declaring the application model. Compose reads YAML, combines variables and required configuration files, resolves the **project name**, and creates/manages the corresponding resources on Docker Engine. The project name is not merely cosmetic: it is a **management scope** affecting how containers, networks, and volumes of a deployment are named, labeled, and looked up.

After this lesson, you will be able to:

1. Explain the role of `compose.yaml`, supported filenames, and the declarative model of `services`, `networks`, `volumes`, `configs`, and `secrets`.
2. Distinguish **project**, **service**, **container**, **image**, **network**, and **volume**; avoid confusing a service name like `api` with a project name like `store_dev`.
3. Determine the exact **project name precedence order**: `-p` → `COMPOSE_PROJECT_NAME` → `name:` → project directory name → current directory name in the appropriate scenario.
4. Know valid project naming rules, how to use `--project-directory`, `-f`, `COMPOSE_FILE`, and `compose.override.yaml`.
5. Understand how Compose scopes resources by project, `com.docker.compose.project` labels, default network/volume/container names, and exceptions such as `external`, custom `name:` on networks/volumes, `container_name`, and host ports.
6. Use `docker compose config`, `ls`, `ps`, `up`, `exec`, `logs`, and `down` to inspect the right project before making changes.
7. Run two independent projects from the **same Compose file** and verify containers/networks/volumes are isolated by project name.
8. Recognize the risks of changing project names, running in the wrong directory, using `down -v`, or declaring overlapping bind mounts or host ports.
9. Design reproducible naming conventions for dev, CI, and staging/production with clean scoped teardown.

> **Principle:** `docker compose up` does not manage "all containers on the machine"; it manages **the Compose application belonging to the selected project**. Using the same `compose.yaml` with two different project names normally creates two independent sets of resources. Conversely, accidentally using the **same project name** can cause deployments to interfere with one another.

## 1. A Compose file is an application description, not a Dockerfile

A **Dockerfile** contains instructions for building an image: `FROM`, `COPY`, `RUN`, `CMD`, `ENTRYPOINT`… A **Compose file** describes which components run together and the relationships between them: which image or build context each service uses, environment, ports, networks, volumes, dependencies, healthchecks, and restart policies.

Minimal `compose.yaml` example:

```yaml
name: demoapp

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  checker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - web
```

This defines a project **`demoapp`** with **two services**, `web` and `checker`. When executed on a suitable Docker Engine, Compose creates the containers, attaches them to the default network, and binds host port `127.0.0.1:18080` for `web`. `checker` can reach `web` by service name via DNS on the shared network. Short-form `depends_on` only handles **startup order**, without guaranteeing `web` is ready to serve every HTTP request.

The file above declares the **desired model**; it **does not** run automatically when saved to disk. You must invoke `docker compose up` with the right Compose file, project, context, and environment.

### 1.1. Key components

| Concept | Example | Role |
| --- | --- | --- |
| Compose project | `demoapp` | Logical grouping of a deployment, used to manage resources |
| Compose file | `compose.yaml` | Declarative source for the application model |
| Service | `web` | Configuration template for one or more containers with the same role |
| Container | A running instance of `web` | Concrete process/container managed by Docker Engine |
| Image | `nginx:alpine` | Artifact packaging filesystem, metadata, and executables |
| Network | Project default network | Provides service-name DNS and connectivity between endpoints |
| Volume | `appdata` | Storage managed by a Docker volume driver |
| Bind mount | `./src:/app/src` | Host path mounted into the container |
| Published port | `127.0.0.1:18080:80` | Rule exposing a container port to a host address/port |

A service can be scaled into multiple containers (`docker compose up --scale worker=3`, if configured suitably). **A service name does not mean a single container**, nor is it synonymous with an image name or project name.

### 1.2. Declarative model and execution commands

```mermaid
flowchart TD
    F["compose.yaml and override files"] --> M["Compose CLI reads, merges,<br/>interpolates, validates"]
    ENV["Shell env / .env / --env-file"] --> M
    P["Project name: -p / ENV / name / folder"] --> M
    M --> CFG["Normalized application model"]
    CFG --> E["Docker Engine / selected context"]
    E --> C["Project containers"]
    E --> N["Project networks"]
    E --> V["Project volumes"]
```

Compose is a **client/orchestration layer for Docker applications**; Docker Engine executes containers and manages underlying networks/volumes. Do not confuse `docker compose up` with a BuildKit build: if `services.*.build` is configured, Compose may invoke a build; a service declaring only `image` typically pulls/uses the image per current policy.

## 2. Which filenames does Docker Compose recognize?

The currently recommended name is **`compose.yaml`**. Docker Compose also supports `compose.yml`; **`docker-compose.yaml`** and **`docker-compose.yml`** are retained for legacy compatibility.

| Filename | Role | Recommendation |
| --- | --- | --- |
| `compose.yaml` | Preferred standard filename for Compose files | Use in new projects |
| `compose.yml` | Alternative supported standard filename | Valid |
| `docker-compose.yaml` | Legacy supported filename | Suitable for older repos before renaming |
| `docker-compose.yml` | Legacy supported filename | No immediate need to rename |
| `compose.override.yaml` | Default override file loaded alongside a matching base file | For environment-specific dev adjustments |
| `compose.prod.yaml` | Custom project-named optional file | Must be specified via `-f` or `COMPOSE_FILE` |

When `-f` or `COMPOSE_FILE` is omitted, Compose searches for a Compose file in the current directory and parent directories per CLI rules. If multiple supported filenames coexist, **`compose.yaml` takes precedence** over legacy names; avoid intentionally keeping multiple conflicting base files in one directory and expecting the CLI to guess your intent.

Explicit file selection examples:

```bash
# Run in the directory containing compose.yaml.
docker compose config

# Specify an arbitrary filename and explicit path:
docker compose -f ./compose.yaml config

# Combine base and production configuration files:
docker compose -f ./compose.yaml -f ./compose.prod.yaml config
```

`docker compose config` inspects the **combined and interpolated model** without creating containers. It is the command you should run before `up`, `down`, or `--remove-orphans`.

### 2.1. `version: "3.8"` is no longer needed to select a schema

The Compose Specification now uses top-level fields based on the features supported by the Compose implementation. The top-level `version:` field is retained for compatibility but is **obsolete** and informational only; modern Docker Compose may emit a warning if you include it.

```yaml
# No version: "3.8" needed in a modern Compose file.
name: sample
services:
  web:
    image: nginx:alpine
```

Removing `version:` does not mean every Compose CLI version understands every new field. To use features like `healthcheck.start_interval`, `depends_on` long syntax, `develop.watch`, or newer options, still verify the **Compose CLI/Engine version** in your pipeline.

### 2.2. Compose V2 vs legacy command

Preferred commands in Docker Compose V2:

```bash
docker compose version
docker compose config
docker compose up -d
```

Some older environments still use the hyphenated `docker-compose` executable from Compose V1; this guide uses **`docker compose`**. Do not assume V1 and V2 are 100% identical in naming, labels, syntax, or CLI features.

## 3. What is a project name and how is it determined?

A Compose project is a set of related services and resources grouped under **one logical identifier**. When you run `docker compose -p store_dev up -d`, `store_dev` identifies the project that command manages. It is neither a kernel-enforced security namespace nor a Docker image name.

### 3.1. Official precedence order

Docker Compose determines the project name from **highest to lowest precedence**:

| Priority | Source | Example | When applied |
| --- | --- | --- | --- |
| **1 — highest** | CLI option `-p` / `--project-name` | `docker compose -p shop_ci42 up -d` | Flag is passed |
| **2** | Environment variable `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop_dev` | No `-p` flag |
| **3** | Top-level `name:` in Compose file | `name: shop` | Neither of the above |
| **4** | Basename of the **project directory** | Directory `/work/shop` → `shop` | None of the above; project directory derived from file/CLI |
| **5 — lowest** | Basename of the **current directory** | `/work/demo` → `demo` | When no Compose file is specified and fallback rules apply |

With **multiple `-f` files**, the **last `name:`** across combined files takes effect unless overridden by `-p` or an environment variable; meanwhile, the default project directory is based on the **directory of the first file**. `--project-directory` can change the base/project directory.

Example:

```yaml
# compose.yaml
name: inventory
services:
  web:
    image: nginx:alpine
```

```bash
# Without COMPOSE_PROJECT_NAME: project name from file is inventory.
docker compose -f compose.yaml config

# -p flag overrides name: inventory.
docker compose -f compose.yaml -p inventory_test config

# A shell environment variable takes precedence over name: inventory
# if -p is absent (Bash):
COMPOSE_PROJECT_NAME=inventory_ci docker compose -f compose.yaml config
```

**Avoid hidden shell env dependencies:** when debugging, check whether `COMPOSE_PROJECT_NAME` is already set in CI, your terminal, or `.env`. `docker compose -p ... config` explicitly verifies the intended name. `COMPOSE_PROJECT_NAME` is also exposed by Compose for `${COMPOSE_PROJECT_NAME}` interpolation in the model once resolved.

### 3.2. Valid naming rules

Per Docker Compose documentation, a project name may contain only:

- **Lowercase** ASCII letters `a-z`.
- Digits `0-9`.
- Hyphens `-` and underscores `_`.
- The **first character must be a lowercase letter or a digit**.

Examples:

| Name | Valid? | Reason |
| --- | --- | --- |
| `shop` | Yes | Lowercase letters only |
| `shop_dev` | Yes | Lowercase letters and underscore |
| `ci-204` | Yes | Lowercase letters, hyphen, and digits |
| `1st_release` | Yes | Starts with a digit |
| `ShopDEV` | No | Contains uppercase letters |
| `my app` | No | Contains whitespace |
| `_temp` | No | Starts with `_` |
| `api.prod` | No | Contains a dot |
| `dịch_vụ` | No | Contains characters outside the allowed set |

If your project folder is named `My Project` or starts with `_`, explicitly set a valid `name:` or `-p` rather than relying on Compose normalization. In CI, **sanitize branch/job IDs** before using them as project names; a branch like `feature/api-v2` contains `/` and cannot be used verbatim. Also bound name length per environment and avoid collisions across jobs sharing a daemon.

### 3.3. Top-level `name:` vs service names

```yaml
name: payments_dev
services:
  api:
    image: example/payments-api:1.0
  worker:
    image: example/payments-worker:1.0
```

In this example:

- `payments_dev`: **project** name, used to scope resources.
- `api` and `worker`: **service keys** used by Compose references and DNS between containers on the same network.
- `example/payments-api:1.0`: **image reference**, which does not change just because the project name changes.
- Default container, network, and volume names are derived by Compose from project and resource type, but do not treat them as a stable API in your application.

Top-level `name:` **does not change the service DNS hostname** from `api` to `payments_dev_api`. In Compose networking, containers on the same network should call each other by **service name** (`http://api:8080`) or declared network aliases—never hardcode container IDs, IPs, or generated naming conventions.

### 3.4. Top-level `name:` and variable interpolation

```yaml
name: analytics_dev

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo PROJECT=$$PROJECT_NAME; sleep 3600"]
    environment:
      PROJECT_NAME: "${COMPOSE_PROJECT_NAME}"
```

Compose interpolates `${COMPOSE_PROJECT_NAME}` with the resolved project name. In `command`, `$$` tells Compose to **preserve a literal `$`** for the shell running inside the container instead of interpolating on the host. These happen at two different times: Compose evaluates configuration **before** Docker creates the container; the container shell sees environment variables when the process runs.

If you run `docker compose -p analytics_ci config`, `PROJECT_NAME` receives `analytics_ci` instead of `analytics_dev` because `-p` outranks top-level `name:`.

## 4. How does the project name affect Docker resources?

Compose uses the project name to organize resources. In modern Compose V2, you may see:

```text
Project: shop_dev

service web:       container shop_dev-web-1
service worker:    container shop_dev-worker-1
default network:   shop_dev_default
named volume data: shop_dev_data
```

**This is a common illustrative naming format**, not a strict contract across every runtime, driver, or version—especially when users assign explicit names or use `external` resources. Use **Compose labels and `docker compose -p ... ps`** to verify ownership rather than writing scripts that assume hyphen/underscore container naming patterns.

### 4.1. Project scope and labels

Compose attaches labels for management. Typical labels include:

| Object | Common labels | Purpose |
| --- | --- | --- |
| Container | `com.docker.compose.project` | Project owning the container |
| Container | `com.docker.compose.service` | Service within the project |
| Network | `com.docker.compose.project`, `com.docker.compose.network` | Project and network key |
| Named volume | `com.docker.compose.project`, `com.docker.compose.volume` | Project and volume key |

To inspect:

```bash
docker ps -a --filter label=com.docker.compose.project=shop_dev
docker network ls --filter label=com.docker.compose.project=shop_dev
docker volume ls --filter label=com.docker.compose.project=shop_dev
```

These commands only **list** and do not modify resources. Labels are administrative metadata, **not access control**; anyone with Docker daemon access can manage multiple projects. Never delete resources based solely on name substrings.

### 4.2. Two projects can share an image while keeping separate containers/networks

```mermaid
flowchart TB
    F["Same compose.yaml<br/>image nginx:alpine"] --> A["-p shop_dev"]
    F --> B["-p shop_test"]
    A --> CA["web, worker containers<br/>project=shop_dev"]
    B --> CB["web, worker containers<br/>project=shop_test"]
    A --> NA["shop_dev_default network"]
    B --> NB["shop_test_default network"]
    A --> VA["shop_dev_data volume"]
    B --> VB["shop_test_data volume"]
```

Changing the project name normally **does not rebuild the image**; both projects can use `nginx:alpine` from the same image store. However, Docker creates **separate instances** and usually isolates default networks and project-scoped named volumes. You must still check for external resources, host paths, and published ports.

### 4.3. Important exceptions to project isolation

| Resource/config | Does project name automatically isolate it? | Consequence |
| --- | --- | --- |
| Default Compose network | **Usually yes**, named per project | Two separate projects typically get separate DNS/network scopes |
| Named volume without custom `name:` | **Usually yes** | `shop_dev_data` and `shop_test_data` are distinct |
| Default container name | **Project-scoped naming** | Prevents confusing instances when using Compose commands with the right project |
| **Host published port** `8080:80` | **No** | Two projects on the same host can collide on port 8080 |
| **Bind mount** `./data:/data` | **Not auto-isolated** | Both projects can read/write the same host file/path |
| Volume `name: shared_data` | **Not project-scoped** | Can collide on the same Docker volume |
| Network `name: shared_net` | **Not project-scoped** | Can share the network object / collide |
| `external: true` volume/network | **Not created/scoped by Compose** | Uses an existing externally managed resource |
| `container_name: global-api` | **Bypasses default naming** | Name collision across projects; prevents scaling |
| Docker image/tag | **No** | Images are shared artifacts in the Docker daemon/registry |

Therefore, **a project name is not an independent security sandbox**. Two projects are separated administratively, yet they share the Docker daemon, host kernel/network interfaces, port range, and potentially bind mounts/storage. When running untrusted code, enforce isolation and least privilege at the daemon, host, credential, network, and filesystem levels.

### 4.4. Do not overuse `container_name`

```yaml
services:
  api:
    image: nginx:alpine
    container_name: global-api
```

`container_name` forces a specific container name, losing project-based default naming and risking collisions with other containers on the same Docker daemon. Per the Compose Specification, a service with `container_name` **cannot be scaled beyond one container** using Compose. Avoid this option for regular application services; instead use:

```bash
docker compose -p shop_dev ps
docker compose -p shop_dev exec api sh
docker compose -p shop_dev logs api
```

Applications on the same network should reach the service via `api` rather than depending on `global-api`. This is a key reason to choose sensible project names and use Compose abstractions.

## 5. `-f`, override files, and the project root directory

In practice, an application often has a base file plus environment-specific configurations for development, CI, or production. Docker Compose supports **merging multiple Compose files** into a single application model before creating resources.

### 5.1. Base file and default override file

Example directory structure:

```text
shop/
├── compose.yaml
├── compose.override.yaml
├── compose.prod.yaml
└── src/
    └── ...
```

One way to organize them:

```yaml
# compose.yaml
name: shop
services:
  api:
    image: example/shop-api:1.0
    environment:
      LOG_LEVEL: info
```

```yaml
# compose.override.yaml (for development)
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Docker Compose automatically picks up a matching default override file alongside the base file when run with defaults and the file is present; to explicitly select a variant:

```bash
# Explicitly load base and production files; skips dev override in this command.
docker compose -f compose.yaml -f compose.prod.yaml config
```

**File order matters:** later files can supplement or override earlier files. Merge rules depend on field type; maps, scalars, and lists do not always "replace everything." In particular, `ports`, `volumes`, `networks`, `command`, and `entrypoint` follow specific Compose Specification merge rules. Before `up`, inspect the **final result** with `docker compose config`.

### 5.2. Last `name:` wins across combined files

```yaml
# compose.yaml
name: shop_base
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

```yaml
# compose.ci.yaml
name: shop_ci
services:
  worker:
    environment:
      TEST_MODE: "1"
```

With:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

If no higher-precedence name source exists, the project name becomes `shop_ci` because **`name:` from the last file** wins. However:

```bash
docker compose -p shop_job42 -f compose.yaml -f compose.ci.yaml config
```

Here the project name is `shop_job42` because `-p` has highest priority. Both files are still merged in the exact same order regardless of `-p`.

### 5.3. Relative paths resolve relative to the first Compose file

Suppose you run:

```bash
docker compose -f ./compose.yaml -f ./deploy/compose.prod.yaml config
```

Under standard Compose file merging rules, **relative paths inside the files are resolved relative to the directory of the first Compose file**, not automatically relative to each individual override file's directory. You can use `--project-directory` to alter the base path as needed.

Example:

```yaml
# deploy/compose.prod.yaml
services:
  api:
    build:
      context: ./backend
    volumes:
      - ./config:/etc/api:ro
```

If the base Compose file is `./compose.yaml` at the root, `./backend` and `./config` resolve relative to the **base directory**, not `./deploy/backend` and `./deploy/config`. Run `docker compose config` to verify resolved paths and avoid mounting the wrong data.

**Note:** Relative bind mount paths are not supported by every non-local runtime. When the Docker CLI/Compose controls a remote backend, the actual source resides on the daemon host or may be rejected by the platform; Compose does not automatically copy a laptop directory to a remote daemon.

### 5.4. `--project-directory` is not the project name

```bash
docker compose \
  --project-directory /path/to/shop \
  -f /path/to/shop/compose.yaml \
  config
```

`--project-directory` sets the project base directory for default name derivation and relative path resolution. It **does not set a specific project name** if `-p`, `COMPOSE_PROJECT_NAME`, or top-level `name:` is already provided. For stable identity in CI, pass `-p` explicitly.

`/path/to/shop` is a Linux/Bash placeholder; on Windows or Docker Desktop, use paths compatible with your shell and file sharing settings.

### 5.5. `COMPOSE_FILE` instead of passing `-f`

You can use the `COMPOSE_FILE` environment variable to specify Compose files without repeating `-f`. In Bash, the default multi-file separator is usually `:`; on Windows, it is usually `;`. You can customize it with `COMPOSE_PATH_SEPARATOR`.

```bash
# Bash illustration:
COMPOSE_FILE=compose.yaml:compose.ci.yaml docker compose config

# Explicit flag equivalent, easier to review in CI:
docker compose -f compose.yaml -f compose.ci.yaml config
```

**Avoid implicit config sources in CI:** a leftover `COMPOSE_FILE` or `COMPOSE_PROJECT_NAME` variable on a runner can silently redirect commands to a different file or project. Prefer explicit flags and inspect `config` before modifying resources.

## 6. Environment variables: `.env`, `environment`, `env_file`, and project name

Compose separates two sets of behavior:

1. **Interpolation**: Compose reads variables from the shell/`.env`/`--env-file` per precedence rules and substitutes `${VAR}` in the Compose model.
2. **Container environment**: `services.*.environment` and `services.*.env_file` determine which variables **are passed into the container**.

A variable available for interpolation in the Compose file **does not automatically appear inside the container process** unless supplied via `environment`/`env_file` or another runtime mechanism.

### 6.1. Example interpolating project name and tag

```yaml
name: "${APP_PROJECT:-catalog_dev}"

services:
  api:
    image: "example/catalog:${IMAGE_TAG:-1.0}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      PROJECT_LABEL: "${COMPOSE_PROJECT_NAME}"
```

This is a **configuration example**; `example/catalog:1.0` is not guaranteed to exist. Compose interpolates `APP_PROJECT`, `IMAGE_TAG`, and `APP_ENV` from supported sources, falling back via `:-` if missing or empty. The final project name still obeys Section 3 precedence rules; `-p` overrides top-level `name:`.

### 6.2. `.env` affects the Compose CLI, not a secret store

Example `.env` file next to the Compose file:

```dotenv
APP_PROJECT=catalog_local
IMAGE_TAG=1.2.3
APP_ENV=development
```

In a compatible environment:

```bash
docker compose config
docker compose config --environment
```

`config --environment` (if supported by your CLI version) displays variables used for interpolation; it can **expose sensitive values** if secrets are stored in the environment. Run it only in trusted workspaces and never post raw output to public issue trackers or CI logs.

`.env` is generally meant for **non-sensitive configuration and interpolation variables**. It is **not** an encrypted secret store. Avoid committing credentials, tokens, or passwords to `.env` even if you added it to `.gitignore`.

### 6.3. Service `env_file:` vs CLI `--env-file`

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./api.env
    environment:
      APP_MODE: test
```

`services.api.env_file` loads variables into the **`api` container**. Meanwhile:

```bash
docker compose --env-file ./ci.env config
```

`--env-file` is a **CLI option** providing variables for Compose interpolation. For env/file precedence and duplicate keys, consult the Docker Docs and verify the actual model; do not assume `--env-file` automatically passes every variable into every container.

### 6.4. Preserving literal `$` and requiring mandatory values

```yaml
services:
  worker:
    image: busybox:1.36
    environment:
      SERVICE_URL: "${SERVICE_URL:?SERVICE_URL is required}"
    command:
      - sh
      - -c
      - 'echo "service URL configured"; sleep 3600'
```

`${SERVICE_URL:?message}` makes Compose **fail fast** if the variable is missing or empty, rather than launching with an unintended URL. In this example, however, `SERVICE_URL` still enters the container environment; avoid this pattern for secrets if you do not want them visible via runtime inspection. `docker compose config` also prints interpolated variables by default; be careful when capturing or logging output.

To preserve `$VAR` for the shell **inside the container**, use `$$VAR` in Compose strings when needed. Also note that variables in **unquoted/double-quoted YAML values** undergo Compose interpolation, whereas behavior with single-quoted values depends on supported formatting/interpolation rules; always inspect the final output rather than relying on Bash habits.

## 7. Compose commands: always verify the right project before acting

Every Compose command executes against the Docker daemon defined by the active Docker context. Running `docker compose up` locally does not guarantee the daemon itself is local; check `docker context show`, `docker version`, and `DOCKER_HOST`/`DOCKER_CONTEXT` if the environment overrides them.

### 7.1. Safe inspection command sequence

```bash
# Docker/Compose versions and context.
docker version
docker compose version
docker context show

# Inspect model; creates NO containers.
docker compose -p myproject -f compose.yaml config

# List projects recognized by Compose.
docker compose ls --all

# List containers belonging to the selected project.
docker compose -p myproject -f compose.yaml ps -a
```

`myproject` is a valid sample name; replace it with your real project name. `docker compose ls` views by **project** (depending on command/version, `--all` may include stopped projects); `docker compose ps` views **containers/services in one project**. `docker ps -a` does not filter by project automatically, so pass appropriate label filters if using it.

### 7.2. `config` helps prevent modifying the wrong resources

```bash
docker compose -p myproject -f compose.yaml config

# Useful flags on Compose CLIs that support them:
docker compose -p myproject -f compose.yaml config --services
docker compose -p myproject -f compose.yaml config --networks
docker compose -p myproject -f compose.yaml config --volumes
```

`config` normalizes Compose config sources, checks syntax, merges files, and performs interpolation. Modern output typically includes top-level `name:` showing the final project name and resolved bind source paths. However, **`config` does not verify** that images exist, host ports are free, secrets are provisioned, external volumes exist, or services can start cleanly.

If the CLI supports `--quiet`/`-q`, you can validate config without printing the model; this still does not verify runtime health. Some config values can be sensitive, so never share full output containing interpolated secrets/environments.

### 7.3. `up`, `ps`, `logs`, `exec`, `stop`, `down`

| Command | Primary effect | Risk if wrong project selected |
| --- | --- | --- |
| `docker compose -p X up -d` | Creates/reconciles and runs services of project X | Launches unintended stack, modifies/recreates resources in project X |
| `docker compose -p X ps` | Inspects containers in project X | Misleads diagnosis if inspecting the wrong project |
| `docker compose -p X logs --tail 50` | Views project/service logs | May expose sensitive info if logs are shared |
| `docker compose -p X exec service cmd` | Runs command inside a running container | Can alter data if running write commands |
| `docker compose -p X stop` | Stops containers of project X | Causes outage if wrong project stopped |
| `docker compose -p X start` | Starts previously created containers | Does not perform full reconciliation like `up` |
| `docker compose -p X down` | Stops/removes Compose-managed containers and networks in scope | Can disrupt/remove another project if names collide |
| `docker compose -p X down -v` | In addition to `down`, requests deletion of scoped volumes | **Can cause data loss**; never use as a default operation |

To look up a container regardless of generated name:

```bash
docker compose -p myproject -f compose.yaml ps -q worker
```

This returns the container IDs of `worker` in that project (if any). Raw Docker operations should rely on verified IDs/labels rather than guessing `<project>-<service>-1` names blindly.

### 7.4. Same file, different project = separate deployment

```bash
docker compose -p appdev -f compose.yaml config
docker compose -p apptest -f compose.yaml config
```

Neither command creates containers, allowing you to compare project names in the output. Running `up` with both names normally creates two separate sets of containers, networks, and volumes—provided there are **no collisions on host ports, `container_name`, fixed resource names, or bind mount sources**.

### 7.5. Project name scopes `down` as well

Suppose you ran:

```bash
docker compose -p appdev up -d
docker compose -p apptest up -d
```

Then:

```bash
docker compose -p appdev down
```

This is designed to stop and clean up Compose-managed resources of **project `appdev`**, without automatically deleting `apptest`. However, **resources shared outside the project** or operator errors (like duplicate `container_name`, `external` resources, bind mounts, or app logic accessing shared storage) can cause cross-project impact. And `down` remains dangerous if you accidentally target a production project name.

**Safety convention:** always pass the exact same `-p` and `-f` flags across `config`, `up`, `ps`, `logs`, and `down`. When using multiple files, preserve the exact same **`-f` order** throughout the deployment.

## 8. Hands-on lab: one Compose file, two independent projects

This lab directly verifies that with identical service names and images, default containers, networks, and volumes are **scoped by project**. We also intentionally **omit host published ports** to avoid collisions between the two instances.

### 8.1. Prerequisites and safety rules

- Local/lab Docker Engine running Linux containers, Docker Compose V2, permission to pull `nginx:alpine` and `busybox:1.36`.
- Test environment **is not a production daemon**, with permissions to create containers, networks, and named volumes.
- Use a **new directory** `compose04-lab/` you own; do not overwrite existing Compose files.
- Project names `compose04a` and `compose04b` must not already be in use by any other project on the selected Docker daemon.
- Clean up only resources confirmed to have been created by this lab. Do not run `docker system prune`/`volume prune` as a quick cleanup.

Check before creating:

```bash
docker context show
docker compose version
docker compose ls --all

docker ps -a --filter label=com.docker.compose.project=compose04a
docker ps -a --filter label=com.docker.compose.project=compose04b
docker network ls --filter label=com.docker.compose.project=compose04a
docker network ls --filter label=com.docker.compose.project=compose04b
docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b
```

If any matching project or resource already exists, **stop and choose different project names**. Never take over or delete existing resources just because they share the sample names.

### 8.2. Create `compose.yaml`

Inside `compose04-lab/`:

```yaml
name: compose04base

services:
  web:
    image: nginx:alpine

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - appdata:/data

volumes:
  appdata: {}
```

**Points to observe:**

- `name: compose04base` is the default name from the file, **but we will override it with `-p`**.
- Both projects will share the same `web` and `worker` service names.
- No `networks` section is declared, so Compose normally creates a default bridge network for each project.
- `appdata` is a **named volume key**, not a `./appdata` host folder; without a custom `name:`, Docker Compose typically creates `<project>_appdata`.
- There are no `ports`, so host port 80 is not published. `worker` can still call `http://web:80/` via Compose DNS.

### 8.3. Inspect models for both projects before running

From the directory containing `compose.yaml`:

```bash
docker compose -p compose04a -f compose.yaml config
docker compose -p compose04b -f compose.yaml config
```

Both outputs have identical service definitions, yet different **effective project names**: `compose04a` and `compose04b`. This confirms `-p` takes precedence over `name: compose04base`.

If your CLI supports JSON output:

```bash
docker compose -p compose04a -f compose.yaml config --format json
```

In the JSON model, the `name` field holds the resolved project name. You do not need to read every field; the aim is verifying project identity and service/volume/network definitions before modifying resources.

### 8.4. Create two sets of containers from the same file

```bash
docker compose -p compose04a -f compose.yaml up -d
docker compose -p compose04b -f compose.yaml up -d

docker compose -p compose04a -f compose.yaml ps
docker compose -p compose04b -f compose.yaml ps
docker compose ls --all
```

Both projects should show `web` and `worker` running, each with its own default network and named volume. If images are not cached locally, Compose pulls from the registry; if pulling fails, check Docker context/network/registry credentials—never disable TLS or add privileged flags to bypass errors.

### 8.5. Verify service DNS inside each project

```bash
# Project A's worker container calls web inside Project A:
docker compose -p compose04a -f compose.yaml \
  exec worker nslookup web
docker compose -p compose04a -f compose.yaml \
  exec worker wget -T 5 -qO- http://web:80/

# Project B's worker container calls web inside Project B:
docker compose -p compose04b -f compose.yaml \
  exec worker nslookup web
docker compose -p compose04b -f compose.yaml \
  exec worker wget -T 5 -qO- http://web:80/
```

Both `wget` commands should return Nginx's default HTML page. A newly started `web` container may take a moment to open its listener; retry after checking `docker compose ps/logs`. Successful DNS/HTTP proves service-name routing inside **each project network**, not that the two projects can reach each other.

### 8.6. Verify isolated networks and volumes via labels

```bash
docker network ls --filter label=com.docker.compose.project=compose04a
docker network ls --filter label=com.docker.compose.project=compose04b

docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b

docker ps -a --filter label=com.docker.compose.project=compose04a
docker ps -a --filter label=com.docker.compose.project=compose04b
```

Normally you will see `compose04a_default`/`compose04b_default` and `compose04a_appdata`/`compose04b_appdata`. This is the **expected result on Compose V2**, though final verification should rely on labels and `docker network inspect`/`docker volume inspect` rather than name suffixes alone.

To inspect containers attached to each network:

```bash
docker network inspect compose04a_default \
  --format '{{json .Containers}}'
docker network inspect compose04b_default \
  --format '{{json .Containers}}'
```

Run these two `network inspect` commands only after confirming the real network names via `docker network ls`. Project names do not enforce fixed IPs; container endpoint IPs may change after recreate.

### 8.7. Write distinct data into the two named volumes

`worker` has `/data` mounted from the named volume. Write a distinct marker file in each project:

```bash
# Project A:
docker compose -p compose04a -f compose.yaml \
  exec -T worker sh -c 'printf "from-project-A\n" > /data/state.txt'

# Project B:
docker compose -p compose04b -f compose.yaml \
  exec -T worker sh -c 'printf "from-project-B\n" > /data/state.txt'
```

`-T` disables pseudo-TTY allocation for `exec`, which is appropriate in scripts or CI. Never write files into real application volumes: `/data/state.txt` is used only inside the lab volumes created here.

Read back each volume via its project's container:

```bash
docker compose -p compose04a -f compose.yaml \
  exec -T worker cat /data/state.txt

docker compose -p compose04b -f compose.yaml \
  exec -T worker cat /data/state.txt
```

**Expected output:**

```text
Project compose04a → from-project-A
Project compose04b → from-project-B
```

The two volumes are distinct even though both are declared with the `appdata` key in YAML. They belong to two separate projects. If both unexpectedly return the same content, check `docker volume inspect` and `.Mounts` on each container: a fixed volume `name:`, `external`, or the wrong project may have been used.

### 8.8. Prove that `down` on one project does not stop the other

Before running, confirm the containers are the exact demo resources created:

```bash
docker compose -p compose04a -f compose.yaml ps -a
docker compose -p compose04b -f compose.yaml ps -a
```

Then:

```bash
# Stop/remove only Compose-managed containers and networks for Project A.
# Do not add -v.
docker compose -p compose04a -f compose.yaml down

# Project B remains running:
docker compose -p compose04b -f compose.yaml ps
docker compose -p compose04b -f compose.yaml \
  exec -T worker cat /data/state.txt
```

Project B should still be running and print `from-project-B`. Project A's named volume **normally remains** after default `down`, unless another storage operation was explicitly performed; this is why removing containers must not be equated with deleting data.

Check Project A's volume:

```bash
docker volume ls --filter label=com.docker.compose.project=compose04a
```

Seeing `compose04a_appdata` is expected: normal Compose `down` does not remove **named volumes** declared in the file unless volume removal options are passed. This supports retaining data across recreates; however, retention alone does not replace backups.

### 8.9. Recreate Project A and read the previous data

```bash
docker compose -p compose04a -f compose.yaml up -d

docker compose -p compose04a -f compose.yaml \
  exec -T worker cat /data/state.txt
```

As long as Project A's named volume still exists unmodified, `state.txt` should still contain `from-project-A`. The containers may get new IDs/IPs, while storage is reused because project name and volume key still match.

If you accidentally changed the project name from `compose04a` to `compose04c`, Compose would use a **different `compose04c_appdata` volume**. The app would then appear to have "lost data" even though the old volume remains intact on the Docker daemon. Always **inspect the volume list first** rather than assuming Docker deleted the data.

### 8.10. Clean up the right projects and intentionally keep or delete data

Run after completing all checks:

```bash
# Verify before cleanup.
docker compose -p compose04a -f compose.yaml ps -a
docker compose -p compose04b -f compose.yaml ps -a

# Stop/remove both lab projects while preserving named volumes.
docker compose -p compose04a -f compose.yaml down
docker compose -p compose04b -f compose.yaml down

# Verify the lab volumes remain on Docker Engine.
docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b
```

**Do not add `-v` out of habit.** If you genuinely want to delete **only these two lab-created volumes**, verify their IDs, labels, names, and contents first, confirm no containers still use them, and then delete them by exact name:

```bash
# RUN ONLY AFTER CONFIRMING these are the two disposable lab volumes.
docker volume inspect compose04a_appdata
docker volume inspect compose04b_appdata

# Deletion command is commented out to prevent accidental data loss.
# docker volume rm compose04a_appdata compose04b_appdata
```

`docker volume rm` can permanently destroy data without backups. Never use `docker volume prune` or `docker system prune -a --volumes` to clean up a lesson on a shared daemon.

### 8.11. Takeaways from the lab

| Test | What was proven | What was **not** proven |
| --- | --- | --- |
| Same Compose file, different `-p` | Project name identifies a deployment instance | Both projects are security-isolated at all layers |
| Duplicate `web`/`worker` service names | Service keys are scoped per project/network | `web` is a globally unique hostname across the Docker daemon |
| Two separate default networks | Network resources are usually project-scoped | No other communication path exists between projects |
| Two separate named volumes | Default volumes are named per project | Data is automatically backed up or encrypted |
| `down compose04a` | Stops/cleans Compose-managed resources of A | You can safely run `down -v` without losing data |
| Recreate A with the same name | Remaining named volume is reused | Changing project name automatically migrates data |

## 9. Cases where project name does not prevent conflicts

### 9.1. Host ports are a shared Docker host resource

Suppose two projects both declare:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Once Project A binds `127.0.0.1:18080`, when Project B attempts to publish the same host address/port/protocol it will typically fail with **`port is already allocated`**. Different project names **do not turn port 18080 into two separate ports**. Before running multiple instances on one host:

- Use distinct host ports and verify exposure.
- Or **do not publish** internal services; route traffic through a single reverse proxy routing by hostname.
- Or use dynamic port mapping and discover published ports via `docker compose port`/`docker port` where supported.

Do not kill existing containers or immediately bind `0.0.0.0` just to dodge port errors. The existing listener might be a production service, or wide binding might expose ports unexpectedly.

### 9.2. Bind mounts do not carry a project prefix

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./runtime-data:/data
```

If two projects share the **same Compose file directory / base path**, `./runtime-data` resolves to the **same host directory** even with different project names. Both can read/write the same files and corrupt data without synchronization.

To isolate data, choose project-scoped named volumes or mount each project to its own managed host path. Do not treat a bind source as a "Docker volume renamed by project."

### 9.3. `volumes.<key>.name` drops the project prefix

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - appdata:/data

volumes:
  appdata:
    name: organization-shared-data
```

`organization-shared-data` is the literal Docker volume name, **used verbatim** instead of `<project>_appdata`. Running two projects with this config can make both reference the same volume, or trigger ownership/lifecycle warnings and conflicts depending on resource state and Compose version.

Use a fixed name only when **intentionally sharing** or integrating externally supplied resources. For storage genuinely managed outside the project, declare `external: true` and require the resource to exist beforehand:

```yaml
volumes:
  appdata:
    external: true
    name: organization-shared-data
```

Compose **does not create** an external volume if missing and does not remove it during `down`; permissions and backups must be managed separately. Never use production-like resource names in a lab.

### 9.4. `networks.<key>.name` and `external: true`

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [shared]

networks:
  shared:
    external: true
    name: organization-shared-network
```

`organization-shared-network` must exist on the **selected Docker daemon**. Two projects attached to an external network can resolve/communicate according to that network's topology and aliases. **Project boundaries do not isolate this resource.** Check network membership, access controls, and service aliases; colliding DNS aliases can cause unpredictable resolution.

If you omit `external: true` while setting a fixed `networks.shared.name`, the Docker network name is still not prefixed by project; collisions or ownership warnings can occur. Never accidentally share network names.

### 9.5. `container_name` creates collisions and blocks scaling

With `container_name: my-app`, two projects using the same file collide over the container name `my-app`, because Docker container names are scoped to the Docker daemon rather than automatically namespaced by project. Use Compose's default managed names and rely on `docker compose -p X exec <service>` or service DNS.

### 9.6. External secrets/configs and security boundaries

A Compose file can declare `secrets` and `configs`, but actual management, lifecycle, and permission enforcement depend on the deployment platform. **Different project names are not enough to guarantee secret isolation** if services read the same host file or external resource.

Never put passwords inside `name:`, `COMPOSE_PROJECT_NAME`, Docker labels, or host volume names. They can appear in `docker compose config`, resource names, audit logs, or cloud management consoles. Keep names free of sensitive data and use proper secret management.

## 10. Project naming strategies for development, CI/CD, and production

The goal is **clear names that remain stable within their management scope and distinct across deployments that must stay independent**. Never let CI accidentally reuse a dev or production project name on a shared Docker daemon.

### 10.1. Example naming conventions

| Environment | Suggested project name | Goal |
| --- | --- | --- |
| Personal dev | `payments_dev_alice` | Avoid overwriting a teammate's stack on a shared host |
| Feature branch A | `payments_feature42` | Run an independent instance for review |
| Integration test job | `payments_ci_10428` | Isolate parallel CI jobs |
| Persistent staging | `payments_staging` | Stable project ID across deployments |
| Production on dedicated daemon | `payments_prod` | Consistent management on an authorized host |

These are **naming suggestions only**, not proof of security isolation. Guessable names are not credentials, ACLs, or authentication. If each environment runs on a separate Docker daemon, project names could match without sharing Docker resources; even then, distinct names make auditing clearer.

### 10.2. CI job workflow

A CI job authorized to run Docker on a **dedicated test runner/daemon** might do:

```bash
# Bash illustration only. CI_JOB_ID must come from CI and contain valid characters.
: "${CI_JOB_ID:?missing CI_JOB_ID}"
case "$CI_JOB_ID" in
  *[!0-9]*) echo "CI_JOB_ID must be numeric" >&2; exit 1 ;;
esac

PROJECT="payments_ci_${CI_JOB_ID}"

docker context show
docker compose -p "$PROJECT" -f compose.yaml config
docker compose -p "$PROJECT" -f compose.yaml up -d
docker compose -p "$PROJECT" -f compose.yaml ps
```

This is a **workflow sketch**, not a full pipeline. Before `up`, CI should confirm the project does not belong to another job and that host ports/shared resources do not collide; after `up`, run health/readiness checks and integration tests with deadlines.

After testing, include explicit cleanup in the same job using the same `-p`/`-f` and controlled storage deletion. On ephemeral runners whose storage is completely dedicated to the job with no data to retain, volume cleanup may be applied **after confirming resources belong solely to that job**; never apply a blanket `down -v` rule across all CI and production environments.

### 10.3. Branch names need sanitization

CI/CD pipelines often want to use branch names:

```text
feature/payment-ui
release/2.0
Fix-API
```

These are **invalid verbatim** as Compose project names because of `/`, `.`, or uppercase letters. Pipelines should generate a valid slug, such as combining a sanitized branch slug with a job ID:

```text
payments_feature_payment_ui_10428
payments_release_2_0_10429
```

Handle length limits, special characters, collisions after sanitization, and concurrent jobs. Incorporating a unique CI job ID reduces collisions; configure a retention policy so thousands of leftover volumes/networks do not accumulate on shared daemons.

### 10.4. Why production project names must stay stable

On a Docker daemon, a production deployment created `payments_prod` with named volume `payments_prod_dbdata`. If a later deployment accidentally passes `payments_production`, Compose may create a **new project** and a new volume, making the service look like it lost data or causing host port conflicts with the previous instance.

To prevent this:

1. Record the project name in a version-controlled deployment manifest/config.
2. Pass `-p payments_prod` in the pipeline and inspect `docker compose config`.
3. Pin the exact `-f` list, `--project-directory`, and Docker context.
4. Inspect labels, volumes, and network resources before `up/down`.
5. Back up and plan an intentional migration if you genuinely must rename a project's identity.
6. Do not change top-level `name:` in a merge without checking the impact of `-p`/`COMPOSE_PROJECT_NAME`.

Compose does not automatically migrate data from `payments_prod_dbdata` to `payments_production_dbdata`. If you genuinely rename a production project, create a dedicated **resource migration plan** (volume mapping, backup/restore, DNS/port routing), rather than just editing YAML and running `up -d`.

### 10.5. Orphan containers are a warning sign to investigate

When a project already has a container from a `worker` service, yet the updated Compose model no longer defines `worker`, Compose may warn about **orphan containers**. This can indicate a renamed service, a forgotten `-f` file, or a project name accidentally reused.

Some CLI versions support `--remove-orphans` to clean up containers no longer defined in the active model. **Do not enable this option by default on shared hosts** without comparing old and new service lists: a wrong `-p` or missing override file could delete containers that are still needed.

Instead of deleting immediately, check:

```bash
docker compose -p payments_prod -f compose.yaml config --services
docker compose -p payments_prod -f compose.yaml ps -a
docker ps -a --filter label=com.docker.compose.project=payments_prod
```

These commands do not delete resources and reveal discrepancies between the model and actual state. Only after confirming an orphan container is genuinely unneeded should you remove it within an approved change window.

### 10.6. Project name does not replace artifact/version management

`payments_prod` only identifies **which deployment**; it does not specify the exact image version. In CI/CD, use governed image tags and/or digests, tracking build info, provenance/SBOM, and trusted registries where required. Never treat the project name as a substitute for supply-chain artifact verification.

## 11. Troubleshooting issues related to Compose files and project names

| Symptom | Hypothesis to check | Remediation |
| --- | --- | --- |
| `docker compose up` creates an unintended new stack | Different `-p`, `name:`, or working directory | Check `config`, `ls`, labels; preserve old data before fixing |
| `docker compose ps` hides running containers | Wrong project/Compose file selected | `docker compose ls --all`, `docker ps --filter label=...` |
| `down` fails to clean up the stack just launched | `down` used a different project name or file set | Use exact same `-p`/`-f` as `up`; inspect labels first |
| Two CI jobs overwrite each other | Shared project name on the same daemon | Generate unique project names; check for collisions before `up` |
| `invalid project name` | Uppercase, `/`, spaces, invalid leading character | Normalize to `[a-z0-9][a-z0-9_-]*` |
| Service created with unexpected name | Compose V1→V2 change, project name change, or `container_name` | Use Compose `ps`/labels instead of hardcoding names |
| Network `shop_default` does not exist | Different project, custom network name, or external | `docker network ls`, `inspect`, `config` |
| Right Compose file used yet bind mount is wrong | Relative path resolved from first file / project directory | `docker compose config`, inspect source on daemon host |
| Project "lost" data after renaming | Old named volume still has old project prefix | `docker volume ls`/`inspect`, backup, map/migrate |
| Two projects accidentally share data | Fixed volume `name:`, `external`, or shared host bind path | Check `.Mounts`, volume source/name, separate storage |
| `port is already allocated` | Two projects publish same host address/port | Use different host ports or a reverse proxy |
| `Conflict. The container name ... is already in use` | Fixed `container_name` across projects | Remove `container_name`; use service DNS/Compose ps |
| `external network ... could not be found` | External resource missing on current daemon | Check context/resource; create via owner workflow |
| `orphan containers` | Renamed service, missing override file, or shared project name | Compare `config --services`, `ps`, labels before removing |
| `services.api.environment` is wrong | Confused `.env` interpolation with runtime `env_file:` | Inspect config and active env vars; avoid printing secrets |
| Compose file warns `version is obsolete` | Legacy top-level `version:` present | Remove `version:` when using modern Compose Specification |
| `depends_on` present yet API fails at startup | Dependency container started but not healthy | Design healthcheck/condition or runtime retries |
| `docker compose config` passes yet `up` fails | Image unavailable, port conflict, bind source, storage quota, or Docker permissions | Check runtime/daemon/logs; `config` only validates the model |

### 11.1. Low-risk diagnostic sequence before making changes

```bash
# 1. Confirm Docker endpoint and Compose CLI.
docker context show
docker version
docker compose version

# 2. Confirm right project name and Compose model.
docker compose -p desired_project -f compose.yaml config
docker compose -p desired_project -f compose.yaml config --services

# 3. Inspect current project state and labeled resources.
docker compose ls --all
docker compose -p desired_project -f compose.yaml ps -a
docker ps -a --filter label=com.docker.compose.project=desired_project
docker network ls --filter label=com.docker.compose.project=desired_project
docker volume ls --filter label=com.docker.compose.project=desired_project
```

`desired_project` is a syntactically valid placeholder; replace it with the real project name. Never jump straight to `docker compose down -v` or `--remove-orphans` during diagnosis. Separate **application health** from **project ownership** before deleting anything.

### 11.2. Decision flowchart

```mermaid
flowchart TD
    A["Compose managing wrong resources?"] --> B["Check Docker context/daemon"]
    B --> C["config: effective project name, services, paths"]
    C --> D{"Are -p, ENV, and name:<br/>right per precedence?"}
    D -- "No" --> E["Fix identity/config<br/>and evaluate old resources"]
    D -- "Yes" --> F{"Any explicit name,<br/>external, container_name,<br/>or shared host resources?"}
    F -- "Yes" --> G["Inspect resource mapping<br/>and ownership/lifecycle"]
    F -- "No" --> H["Inspect labels, networks,<br/>volumes, containers"]
    E --> I["Backup and plan reconcile/migration"]
    G --> I
    H --> I
    I --> J["Test on a test project,<br/>then deploy cleanly"]
```

**Safe practice:** before changing any project holding real data, capture `docker compose ls/ps`, `docker network ls`, and `docker volume ls`, save sanitized state records without secrets, and prepare a rollback plan. Never view `docker compose up` as read-only: it can create or recreate containers per the model.

## 12. Applied exercises

### Exercise A — Determine project name by precedence

Suppose the working directory is `/work/MyStore`, where `compose.yaml` contains:

```yaml
name: storefront
services:
  web:
    image: nginx:alpine
```

Predict the **effective project name** in each case:

1. Running `docker compose config` with no env overrides.
2. `COMPOSE_PROJECT_NAME=store_dev` set in the shell, running `docker compose config`.
3. With that same env var set, running `docker compose -p store_ci42 config`.
4. Removing top-level `name:` and env overrides, with project folder named `MyStore` (containing uppercase). Can the folder name be used verbatim as a project name?
5. Using two files `-f compose.yaml -f compose.test.yaml`, where the latter sets `name: store_test`. Without `-p` or env overrides, which name takes effect?

**Check:** 1 → `storefront`; 2 → `store_dev`; 3 → `store_ci42`; 4 → the directory name is invalid verbatim and requires a valid project name; 5 → `store_test`.

### Exercise B — Distinguish project, service, and container

Compose:

```yaml
name: billing_dev
services:
  api:
    image: example/billing-api:1.0
  worker:
    image: example/billing-worker:1.0
```

Answer:

- Is `billing_dev` a project or a service?
- What does `api` refer to in `docker compose exec api ...`?
- Adding `--scale worker=3` creates how many instances for service `worker`, if configuration permits?
- Why shouldn't you hardcode container names or IPs in API calls between services?
- Does switching to `-p billing_test` force Docker to rebuild the image?

Images are illustrative only and not required to run verbatim.

### Exercise C — Networks and volumes between two projects

A `compose.yaml` defines service `app` using volume `data` and the default network, with no `container_name`, `external`, or custom `name:` on volume/network. Run:

```bash
docker compose -p appa up -d
docker compose -p appb up -d
```

State the **typical resource names** for the default networks and named volumes across both projects, and explain why Docker labels are more trustworthy than guessing naming conventions. Next, change:

```yaml
volumes:
  data:
    name: shared_db_data
```

What changes? Why might both projects no longer have isolated data?

### Exercise D — Do not confuse `ports` with project scope

Two projects share the same service definition:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Why do two differently named projects still hit a port collision on the same Docker daemon? Propose two designs to avoid collisions without exposing `0.0.0.0`. Explain how to verify published ports after deployment.

### Exercise E — Relative paths across multiple Compose files

Repository:

```text
repo/
├── compose.yaml
├── backend/
└── deploy/
    ├── compose.prod.yaml
    └── config/
```

`deploy/compose.prod.yaml` contains:

```yaml
services:
  api:
    build:
      context: ./backend
    volumes:
      - ./config:/etc/api:ro
```

Run from `repo`:

```bash
docker compose -f compose.yaml -f deploy/compose.prod.yaml config
```

Under standard merge rules, which file do `./backend` and `./config` resolve relative to? Why does `./config` **not automatically point** to `deploy/config`? Suggest how to fix the paths or adjust the base file / `--project-directory`, then verify using `config`.

### Exercise F — Compare `.env`, `env_file`, and `name:`

```dotenv
# .env
APP_PROJECT=analytics_dev
IMAGE_TAG=2.4
```

```yaml
name: "${APP_PROJECT:-analytics_default}"
services:
  worker:
    image: "example/analytics:${IMAGE_TAG:-latest}"
    env_file:
      - ./worker.env
    environment:
      PROJECT_ID: "${COMPOSE_PROJECT_NAME}"
```

Explain the expected project name and image tag without shell overrides. If you add `-p analytics_ci`, how might `PROJECT_ID` change? Does `.env` automatically pass every variable into the container? Why shouldn't you put real tokens in `.env` even if it is listed in `.gitignore`?

### Exercise G — Running `down` on the wrong project

An operator runs:

```bash
docker compose -p payments_dev up -d
docker compose -p payments_ci up -d
```

Later they forget `-p` and run `docker compose down` in a folder whose file contains top-level `name: payments_dev`. Explain which project **may** be impacted, why named volume data may still exist after `down`, and why `down -v` is much more dangerous. Propose a preflight sequence using `config`, `ls`, `ps`, and labels before cleanup.

### Exercise H — Concurrent CI runs

A shared Docker Engine runner handles multiple Pull Requests. Design:

- How to derive a valid, **collision-free** project name from the job/PR ID.
- Host ports or reverse proxy routing to avoid collisions.
- Rules for isolating volumes/bind paths per job.
- How to verify `docker compose config` and project labels after `up`.
- How to clean up resources after passing/failing tests without deleting other jobs' data.
- Why using a unique project name **does not replace** runner sandboxing and Docker daemon security.

### Self-assessment criteria

| Competency | Evidence |
| --- | --- |
| Understand Compose files | Distinguishes application model files from Dockerfiles |
| Know filenames | Uses `compose.yaml`, recognizes legacy and override filenames |
| Understand precedence | Explains `-p` > env > `name:` > project dir |
| Know project naming rules | Creates names using only valid characters |
| Understand scope | Distinguishes project, service, container, network, volume |
| Recognize exceptions | Host ports, bind mounts, `external`, `name:`, `container_name` |
| Understand merging | Checks `-f` order and relative path base |
| Understand env vars | Separates `.env` interpolation from container `env_file` |
| Operate safely | Uses `config`/`ps`/`ls` and cleans up with exact `-p`/`-f` |
| Protect data | Avoids deleting volumes on rename or `down` |
| Self-verify | Runs two projects from one file and confirms isolated resources |

## 13. Pre-flight checklist before running Compose in real environments

| Item | Question | How to verify |
| --- | --- | --- |
| Docker daemon | Controlling the intended host/context? | `docker context show`, `docker version` |
| Compose CLI | Does version support all fields used? | `docker compose version` |
| Compose files | Using the intended base/override files and order? | `-f ... config` |
| Effective project | Does project name come from `-p`, env, `name:`, or directory? | `docker compose -p ... config` |
| Resource ownership | Another project with the same name on the daemon? | `compose ls --all`, labels |
| Service definitions | Service names, images/builds, commands, healthchecks accurate? | `config --services`, full `config` |
| Relative paths | Bind paths and build contexts resolved properly? | `config` + verify host source |
| Ports | Any host port collision or unintended exposure? | Compose `ports`, `docker ps`/`port` |
| Networks | Internal/external/custom names intentional? | `network ls`/`inspect` |
| Volumes | Project-scoped named volumes or shared/external? | `volume ls`/`inspect` |
| Secrets | Do `.env`, command, config, or labels leak tokens? | Controlled review; never share output containing secrets |
| Startup | Does `depends_on` reflect required readiness? | Healthchecks, logs, and real requests |
| CI isolation | Unique project names and isolated storage per job? | Job ID/label + runner policy |
| Cleanup | Are `down`/`--remove-orphans`/`-v` properly scoped? | `ps -a`, labels, backups, and approval |
| Rollback | Identified prior project/resources/images to revert to? | Change record, digest, backups |

**On a shared Docker daemon**, establish a project-identity verification step before every `up/down` operation. Project names organize resources by group, but do not restrict users who already hold Docker socket access; enforce proper daemon/runner permissions.

## 14. Conclusion

A **Compose file** declaratively describes a Docker application's services and resources, while the **project name** is the grouping identifier Compose uses to create, locate, and manage that deployment. A project name comes from `-p` (highest priority), followed by `COMPOSE_PROJECT_NAME`, top-level `name:`, and finally directory names per CLI rules.

Changing a project name does more than alter display labels. It can create **new containers, networks, and named volumes**, or cause `docker compose ps/down` to target a different resource group. When running concurrently, distinct project names usually isolate service instances and default resources, **yet they do not automatically isolate host ports, bind mount paths, or external/fixed-name resources**.

A reliable workflow is verifying **Docker context → Compose files/overrides → effective project name → interpolated config → existing labels/resources → `up`/testing → controlled cleanup**. Run `docker compose config` and `docker compose ls/ps` before impactful actions, keep production project names stable, assign unique names to CI jobs, and protect volume data with explicit backups and migration plans.

## References

- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/): Compose application model, filenames, and roles of services/networks/volumes.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): precedence order of `-p`, `COMPOSE_PROJECT_NAME`, `name:`, and directories.
- [Docker Docs — Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, and environment variables.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): merge/override order and relative paths from the first file.
- [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): obsolete `version:`, top-level `name:`, and interpolation.
- [Docker Docs — Compose pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES`, and control variables.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, shell variables, and `${VAR:-default}` operators.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): service `env_file` and `environment`.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): validating/normalizing the model and inspection options.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/), [ps](https://docs.docker.com/reference/cli/docker/compose/ps/), [ls](https://docs.docker.com/reference/cli/docker/compose/ls/), [down](https://docs.docker.com/reference/cli/docker/compose/down/): lifecycle and project scoping.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): default project network and service-name DNS.
- [Docker Docs — Compose networks reference](https://docs.docker.com/reference/compose-file/networks/): labels, `name`, `external`, internal.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): volume naming, lifecycle, labels, and `external`.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `ports`, `volumes`, `container_name`, `depends_on`, `healthcheck`.
- [Docker Docs — Docker object labels](https://docs.docker.com/engine/manage-resources/labels/): inspecting labels to manage resources.
