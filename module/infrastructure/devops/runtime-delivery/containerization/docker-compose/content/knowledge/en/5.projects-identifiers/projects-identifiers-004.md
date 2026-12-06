# Selecting files with `-f` and managing `COMPOSE_FILE` safely

## Lesson objectives

After this lesson, you will be able to:

- Determine **which configuration files** Docker Compose reads when using the `-f` flag, the `COMPOSE_FILE` variable, or default file discovery.
- Select one or more YAML files for development, integration testing, or staging environments; understand **merge order** and path rules.
- Configure `COMPOSE_FILE` in Bash, PowerShell, or `.env`, using the proper separator for each operating system.
- Distinguish **file selection** (`-f`/`COMPOSE_FILE`), **project naming** (`-p`/`COMPOSE_PROJECT_NAME`), **Docker context selection**, and **passing variables into containers** (`environment`/`env_file`).
- Validate configuration before startup, reducing the risk of affecting the wrong services, networks, volumes, secrets, or persistent data.

This topic belongs to the **Projects and Identifiers** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module teaches how to operate multi-container applications with services, networks, volumes, environment variables, healthchecks, and secrets, while building reproducible development or integration test stacks. Selecting the wrong Compose file can cause `up` to create the wrong configuration, `down` to affect the wrong project, or CI workflows to point to unintended data.

## 1. How does Compose determine input YAML files?

A repository might contain the following files:

```text
project/
├── compose.yaml
├── compose.override.yaml
├── compose.dev.yaml
├── compose.ci.yaml
└── compose.prod.yaml
```

`compose.yaml` is the base file by convention. The files `compose.dev.yaml`, `compose.ci.yaml`, and `compose.prod.yaml` are just **team-chosen filenames**; Compose does not infer environments from `dev`/`ci`/`prod` suffixes.

**Precedence order for selecting the file list**:

| Precedence | Source | Example | Result |
| --- | --- | --- | --- |
| **1 — highest** | CLI flag `-f` or `--file` | `docker compose -f compose.yaml -f compose.ci.yaml config` | Selects the exact set of files listed on the CLI. |
| **2** | `COMPOSE_FILE` variable | `COMPOSE_FILE=compose.yaml:compose.dev.yaml` on Linux/macOS | Uses the variable value when `-f` is not provided. |
| **3** | Default discovery | `docker compose config` | Searches for `compose.yaml`/compatible names from the current directory and may walk up parent directories. |

In default discovery mode, if `compose.override.yaml` exists in the same location as the base file, Compose can read and merge it automatically. With explicit `-f` or `COMPOSE_FILE`, **list every file you want merged**—do not assume overrides will be added automatically.

Likewise, if a shell already has `COMPOSE_FILE` set, running `docker compose config` can read a completely different set of files than another shell in the same working directory.

These three commands **can produce three different models**:

```bash
# Compose auto-discovers files:
docker compose config

# Base file only:
docker compose -f compose.yaml config

# Base followed by override:
docker compose -f compose.yaml -f compose.dev.yaml config
```

**Remember:** `-f` is a `docker compose` option, placed **before** subcommands such as `config`, `up`, `ps`, and `down`.

## 2. Using `-f` explicitly and verifiably

### 2.1. Selecting a single file at a specific path

```bash
docker compose -f ./deploy/compose.yaml config --quiet
```

- `./deploy/compose.yaml` is resolved relative to the **working directory where you invoke the command**.
- `config --quiet` checks whether Compose can read and normalize a valid model without creating containers.
- Any filename can be used, such as `-f ./infra/local.yml`, as long as the file exists and conforms to the Compose Specification.

Do not assume a script runs inside the directory containing the script. In CI, the working directory may be set by the runner or job; relative paths should be verified against the actual location where the command runs.

### 2.2. Merging multiple files in order

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

The first file is the **base**. Subsequent files can add, override, or merge fields with the preceding content according to Compose Specification rules.

**File `compose.yaml`:**

```yaml
name: inventory-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    networks:
      - backend

networks:
  backend:
```

**File `compose.dev.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: development
    ports:
      - "127.0.0.1:8081:80"
```

**After merging**: service `web` still uses `nginx:alpine` and network `backend`, `LOG_LEVEL=info` is preserved, `APP_MODE` changes to `development`, and host port `8081` is added.

Common merge principles:

| Configuration type | Result when a later file sets it again |
| --- | --- |
| Single values like `image`, `command` | Later file's value replaces the earlier one. |
| Mappings like `environment`, `labels` | Merged by key name; duplicate keys take the later file's value. |
| `ports`, `expose`, and lists | Typically merged by specific rules, **not replacing the entire old list**. |
| `volumes` and `devices` | Have specific merge rules based on target mount location inside the container. |
| Top-level `name:` | Value from a later file can affect the project name if `-p` or `COMPOSE_PROJECT_NAME` is absent. |

Dangerous example: base already has `ports: ["8080:80"]`, and override adds `ports: ["8081:80"]`. You **should not assume** `8080` will disappear. Inspect `docker compose config` to see whether both mappings remain. For multi-environment setups, the simple approach is to **omit host ports in the base file** and let each override add only the ports it needs.

### 2.3. The first file is also the anchor for relative paths

Consider this layout:

```text
repo/
├── compose.yaml
├── config/
│   └── web.conf
└── overrides/
    └── dev/
        └── compose.dev.yaml
```

You run:

```bash
docker compose -f compose.yaml -f overrides/dev/compose.dev.yaml config
```

If the override contains:

```yaml
services:
  web:
    volumes:
      - ./config/web.conf:/etc/example/web.conf:ro
```

then `./config/web.conf` in the merged model is resolved from the **directory of the first file** (`repo/`). It points to `repo/config/web.conf`, **not** `repo/overrides/dev/config/web.conf`.

This rule applies to relative paths for build contexts, bind mounts, `env_file`, and other resources in files merged via `-f`. It explains why placing an override in a nested subdirectory can cause Compose to look up the wrong path if the author misjudges the path resolution base.

You can change the base using `--project-directory` when appropriate, but always re-verify the model afterward. If you want each standalone file to keep relative paths anchored to its own location, look into the `include` mechanism rather than merging everything with `-f`.

**Warning against reversing order:** `-f compose.yaml -f compose.dev.yaml` and `-f compose.dev.yaml -f compose.yaml` are not equivalent. You change both the override precedence and potentially the base directory for paths.

### 2.4. Reading from stdin

```bash
# With a shell that supports pipes:
cat compose.yaml | docker compose -f - config
```

`-f -` reads configuration from standard input. When using stdin, relative paths are resolved against the current working directory. This approach suits controlled testing/generation of configurations, though team environments are easier to audit using saved, version-controlled files.

## 3. `COMPOSE_FILE`: selection via environment variable

`COMPOSE_FILE` is a **Compose CLI configuration variable** equivalent to the `-f` list when `-f` is not passed. The variable can come from the shell or a variable file used by Compose.

### 3.1. Linux, macOS, and Bash on WSL 2

```bash
# Single command: does not alter shell variables for subsequent commands
COMPOSE_FILE=compose.yaml docker compose config --quiet

# Join multiple files with a colon (:)
COMPOSE_FILE=compose.yaml:compose.dev.yaml docker compose config --quiet
```

If multiple commands need the same set of files:

```bash
export COMPOSE_FILE='compose.yaml:compose.dev.yaml'
docker compose config --quiet
docker compose config --services

# Return the shell to a state without COMPOSE_FILE set
unset COMPOSE_FILE
```

Prefer scoping the value to a **single command** or specific script rather than setting a global variable in a shell profile.

### 3.2. Windows PowerShell

On Windows when running the Docker CLI from PowerShell, the default separator for multiple files is a **semicolon (`;`)**:

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"
docker compose config --quiet
docker compose config --services

# Remove the variable from the PowerShell session
Remove-Item Env:COMPOSE_FILE
```

Comparison:

| Where Docker CLI executes | `COMPOSE_FILE` list separator | Example |
| --- | --- | --- |
| Linux/macOS/Bash in WSL | `:` | `compose.yaml:compose.dev.yaml` |
| Windows PowerShell/CMD | `;` | `compose.yaml;compose.dev.yaml` |

You can change the separator using the `COMPOSE_PATH_SEPARATOR` variable. When a script needs to run cross-platform, listing multiple `-f` flags is usually more transparent than configuring two control variables.

### 3.3. Setting `COMPOSE_FILE` in `.env`

Example `.env` file for **Linux/macOS**:

```dotenv
COMPOSE_FILE=compose.yaml:compose.dev.yaml
COMPOSE_PROJECT_NAME=inventory_dev
IMAGE_TAG=alpine
```

Without `-f` and without a higher-precedence shell variable of the same name, Compose can read `COMPOSE_FILE` from `.env` to select the file set. With the Docker CLI on Windows, the equivalent list normally uses `;` or sets `COMPOSE_PATH_SEPARATOR` appropriately.

**Two points to remember:**

1. Having `.env` does not mean every variable inside it is injected into containers. First and foremost, it serves Compose configuration and interpolation.
2. When file selection changes the project directory, Compose's rules for loading `.env` from the invoking directory and the project directory can introduce another variable source at lower priority. Therefore, whenever switching working directories or using `--env-file`, re-verify the actual values Compose uses.

### 3.4. Precedence when sources conflict

Example on Linux:

```text
# In .env:
COMPOSE_FILE=compose.yaml:compose.dev.yaml

# In shell:
COMPOSE_FILE=compose.yaml:compose.ci.yaml

# On CLI:
docker compose -f compose.yaml -f compose.prod.yaml config
```

**Result:** Compose reads `compose.yaml` + `compose.prod.yaml`, because `-f` on the CLI overrides `COMPOSE_FILE`. If `-f` is omitted, the shell `COMPOSE_FILE` variable takes precedence over the variable of the same name in `.env`. Only when the shell variable is also unset will Compose read it from `.env`.

Selection flow by source:

```text
-f/--file on CLI
       ↓ if absent
COMPOSE_FILE from environment (shell/.env with their own precedence)
       ↓ if absent
Default file discovery from working directory and parent directories
```

**Verification practice:** on each machine, record the full command and the source of `COMPOSE_FILE`. A PowerShell terminal holding a stale variable can deploy the wrong set of files even after the operator switches project directories.

## 4. Distinguishing `COMPOSE_FILE`, `.env`, `--env-file`, and `env_file:`

Similar names, different responsibilities:

| Mechanism | Where does it appear? | Purpose |
| --- | --- | --- |
| `COMPOSE_FILE` | Shell environment variable or Compose variable file | Selects **Compose YAML files** to read. |
| `.env` | `KEY=VALUE` file used by Compose | Contains control variables like `COMPOSE_FILE` and variables for interpolation. |
| `--env-file ./config/dev.env` | Global flag of `docker compose` | Selects a variable file for Compose, **does not directly select YAML**. |
| `services.web.env_file` | Key inside a Compose YAML file | Passes environment variables into the **`web` container**. |

Example:

```yaml
services:
  web:
    image: nginx:${IMAGE_TAG:-alpine}
    env_file:
      - ./config/web.env
```

`IMAGE_TAG` can be pulled from the shell or Compose variable file to interpolate the image name. `./config/web.env` is processed as an environment variable source for the `web` container; it is **not a list of Compose files**.

To view the variables Compose uses for interpolation, some versions provide `docker compose config --environment`. This command may display sensitive values; do not run it in public CI logs. When you only need validation, use `docker compose config --quiet`.

In this module, passwords and keys should be managed via `secrets` and secure storage mechanisms, without committing real values into `.env` or YAML files.

## 5. Selecting files is distinct from project name and Docker context

Selecting the right YAML is still not enough if subsequent commands target the wrong **project** or wrong **Docker daemon**.

### 5.1. How the project name is decided in order

1. CLI flag `-p` / `--project-name`.
2. `COMPOSE_PROJECT_NAME` variable.
3. Top-level `name:` in the Compose model; if multiple files set `name:`, the last value may be used.
4. Name of the project directory containing the Compose file; with multiple `-f` flags, based on the first file.
5. Current directory name if no file is specified.

Example:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
docker compose -f compose.yaml -f compose.ci.yaml -p inventory_ci config --quiet
```

The two combinations have **separate project names**, because `-p` is explicitly specified. The project name helps name and label Compose-managed containers, networks, and volumes. However, fixed host ports or `external` resources can still collide across projects.

### 5.2. Context determines the target daemon

`docker context show` shows the context currently used by the Docker CLI. Project `inventory_dev` on local Docker Desktop is different from a project of the same name on a remote Docker Engine.

```bash
docker context show
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev ps
```

`config` validates the model; `ps` queries the daemon to view the project's containers. When operating on important environments, verify **both** the context and project before running `up`, `down`, or data cleanup commands.

### 5.3. Same `-p` with different `-f` does not create a new project

If you ran `docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev up -d`, and then ran `docker compose -f compose.yaml -f compose.ci.yaml -p inventory_dev up -d`, Compose still treats this as the **same project `inventory_dev`** on the same daemon. The second command can update or recreate containers to match the new configuration.

Therefore, to run dev and CI in parallel, use distinct project names, non-conflicting host ports, and non-colliding resources. If Compose reports orphans, check why the old services still exist instead of immediately passing `--remove-orphans`.

## 6. Controlled file-selection workflow

For real projects, follow the same sequence across all environments.

### Step 1 — Define the file sets

| Purpose | Specified file set | Project name |
| --- | --- | --- |
| Local development | `-f compose.yaml -f compose.dev.yaml` | `-p inventory_dev` |
| Integration test | `-f compose.yaml -f compose.ci.yaml` | `-p inventory_ci` |
| Staging | `-f compose.yaml -f compose.staging.yaml` | `-p inventory_staging` |

These names are convention examples; a team may choose other names, as long as they are used consistently across scripts and project documentation.

### Step 2 — Check environment and configuration

```bash
docker compose version
docker context show
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --quiet
```

If `config` fails due to missing files, invalid YAML, unset interpolation variables, or invalid source paths, fix those before creating containers.

### Step 3 — Inspect the merged model

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --services
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev config --images
```

Check these items:

- Which services will actually run? Does the override add extra services?
- Which host ports are published? Were any ports from the base unintentionally kept?
- Do bind mounts, `env_file`, configs, and secrets resolve paths relative to the first file?
- Do networks, named volumes, and `external` declarations share resources with another project?
- Are healthchecks/`depends_on` appropriate for service integration and reproducible testing?

### Step 4 — Reuse the exact `-f` and `-p` set

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev up -d
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev ps
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev logs --tail=50
```

Stop the stack:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p inventory_dev down
```

A regular `down` does not delete named volumes. `down -v` can delete Compose-managed named volumes and the data inside them; use it only after confirming the project, daemon, and intent to delete. Avoid deleting external resources or volumes with shared data by guesswork.

### Step 5 — Standardize in CI

Instead of relying on leftover `COMPOSE_FILE` values on a runner machine, declare the file list explicitly in the CI script:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  -p inventory_ci \
  config --quiet
```

Then pass the **exact** same `-f` and `-p` flags to `up`, health/log checks, and `down`. For jobs running concurrently on the same daemon, project names must be unique per job and host ports must not collide.

## 7. Lab: comparing two environments on the same base

The main goal is to **observe the file set and merge results** using `config`; no Docker daemon is required for the static part.

### 7.1. Create the files

```text
compose-select-lab/
├── compose.yaml
├── compose.dev.yaml
└── compose.ci.yaml
```

**`compose.yaml`:**

```yaml
name: compose-select-lab

services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    volumes:
      - cache_data:/data
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

`web` (Nginx) and `cache` (Redis) are used to illustrate a multi-service stack. Default Nginx **does not read** `APP_MODE` or call Redis; those variables simply help learners spot the merged configuration sections. Redis enables AOF to illustrate persistent data on a named volume.

**`compose.dev.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: development
    ports:
      - "127.0.0.1:8081:80"
  cache:
    ports:
      - "127.0.0.1:6380:6379"
```

**`compose.ci.yaml`:**

```yaml
services:
  web:
    environment:
      APP_MODE: ci
  cache:
    environment:
      TEST_SUITE: integration
```

`TEST_SUITE` only illustrates environment configuration; the default Redis image does not use this variable as an operational parameter.

### 7.2. Compare three selections with `-f`

```bash
# Base only
docker compose -f compose.yaml -p select_base config --quiet

# Base + dev
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev config

# Base + CI
docker compose -f compose.yaml -f compose.ci.yaml -p select_ci config
```

Expected values:

| Property | Base | Base + Dev | Base + CI |
| --- | --- | --- | --- |
| `web.environment.APP_MODE` | `base` | `development` | `ci` |
| `web.environment.LOG_LEVEL` | `info` | `info` | `info` |
| Host port of `web` | Not published | `127.0.0.1:8081` → `80` | Not published |
| Host port of `cache` | Not published | `127.0.0.1:6380` → `6379` | Not published |
| `cache.environment.TEST_SUITE` | Absent | Absent | `integration` |
| Named volume `cache_data` | Present | Present | Present |

If your actual output differs from the table, compare your command and file contents; do not fix things by guessing merge results.

### 7.3. Verify equivalence using `COMPOSE_FILE`

**Linux/macOS/WSL Bash:**

```bash
COMPOSE_FILE=compose.yaml:compose.dev.yaml docker compose -p select_dev config --quiet
COMPOSE_FILE=compose.yaml:compose.ci.yaml docker compose -p select_ci config --quiet
```

**PowerShell:**

```powershell
$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"
docker compose -p select_dev config --quiet

$env:COMPOSE_FILE = "compose.yaml;compose.ci.yaml"
docker compose -p select_ci config --quiet

Remove-Item Env:COMPOSE_FILE
```

The results should match the corresponding `-f` commands.

### 7.4. Test precedence

In Bash:

```bash
COMPOSE_FILE=compose.yaml:compose.dev.yaml \
  docker compose -f compose.yaml -f compose.ci.yaml -p select_ci config
```

Even though `COMPOSE_FILE` points to the dev file, the output must still show `web.environment.APP_MODE: ci` because the command's `-f` list specifies the CI file. In PowerShell, set `$env:COMPOSE_FILE = "compose.yaml;compose.dev.yaml"` before running `-f compose.yaml -f compose.ci.yaml`, verify similarly, and then `Remove-Item Env:COMPOSE_FILE`.

### 7.5. Optional live run

When Docker Engine is running, the registry is reachable, and the ports are free:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev up -d
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev ps
docker compose -f compose.yaml -f compose.dev.yaml -p select_dev down
```

You can open `http://127.0.0.1:8081` to see the default Nginx page. After `down`, the named volume may still exist because `-v` was not used. To verify Redis persistence, write and read back data rather than inferring persistence solely from the volume having a name.

## 8. Common incidents

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| `no configuration file provided` | Default file not found or path from variable is invalid. | Specify explicitly with `-f`, verify working directory. |
| `open ... no such file` | Wrong filename or run from an unexpected directory. | Check relative/absolute paths and file order. |
| Edited dev file yet `config` still looks like CI | Shell still holds an old `COMPOSE_FILE` or command has a different `-f`. | Check variable source and precedence; pass `-f` explicitly. |
| Added new port yet old port remains | List merge rules do not replace the entire list. | Inspect `config`, redesign ports in the override. |
| Bind mount only works when run from one directory | Misunderstood path base across multiple `-f` flags. | Recalculate from the first file or verified `--project-directory`. |
| Multi-file `COMPOSE_FILE` parsed incorrectly | Used `:` on Windows CLI or `;` on Linux/WSL. | Use the platform-appropriate separator or `COMPOSE_PATH_SEPARATOR`. |
| `down` finds no containers | Different project name or different Docker context. | Compare `-p`, input files, and `docker context show`. |
| Two stacks modify each other's containers | They share the same project name on the same daemon. | Separate `-p` and inspect external resources/host ports. |
| Interpolated variable values differ from expected | Shell, `.env`, and `--env-file` have different precedence. | Inspect variable sources, avoid printing secrets into logs. |
| Integration data deleted after environment cleanup | Ran `down -v` on the wrong project or volume. | Verify project/daemon before cleanup; omit `-v` if data must be kept. |

Do not resolve incidents with `--remove-orphans` or `down -v` before understanding their impact on containers and data.

## 9. Self-assessment

### Exercise 1 — File selection and project name

In `.env` on Linux, `COMPOSE_FILE=compose.yaml:compose.dev.yaml`. The shell has `COMPOSE_FILE=compose.yaml:compose.staging.yaml`. The operator runs:

```bash
docker compose -f compose.yaml -f compose.ci.yaml -p inventory_ci config
```

**Question:** Which files does Compose use? What is the project name?

**Answer:** The file list is `compose.yaml` + `compose.ci.yaml` because `-f` overrides `COMPOSE_FILE`. The project name is `inventory_ci` because `-p` has the highest precedence for project names. The shell variable would beat `.env` only when the command has no `-f`.

### Exercise 2 — Paths inside an override

The base file is at `/workspace/app/compose.yaml`, and the override is at `/workspace/app/deploy/compose.ci.yaml`. The override contains `env_file: ./deploy/ci.env`. You run:

```bash
docker compose -f /workspace/app/compose.yaml \
  -f /workspace/app/deploy/compose.ci.yaml \
  config --quiet
```

**Question:** Where does Compose look for `ci.env`?

**Answer:** When merging multiple `-f` files, paths inside overrides are resolved relative to the directory of the first file. The source path will be `/workspace/app/deploy/ci.env`; it is not resolved from `/workspace/app/deploy` itself. This example uses Linux paths.

### Exercise 3 — Separating dev and CI

A team wants to run the same project in dev and CI on the same Docker Engine. Each environment uses its own override, and the PostgreSQL service uses a named volume.

**Task:** Write two `config --quiet` commands, two `up -d` commands, and two `down` commands consistently using `-f`/`-p`. Explain why fixed host ports and `external` volumes can still cause conflicts despite different project names.

**Completion criteria:** You can explicitly identify the file set, merge order, base-relative paths, project name, context, and affected data before running commands. You can explain the differences between `COMPOSE_FILE`, `.env`, `--env-file`, and `env_file:` without confusing container variable sources with Compose file sources.

## References

- [Docker CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/) — `-f`, `--project-directory`, `-p`, and precedence of variables vs. CLI flags.
- [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — merging, overrides, relative paths, and default files.
- [Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/) — `COMPOSE_FILE`, `COMPOSE_PATH_SEPARATOR`, and `COMPOSE_PROJECT_NAME`.
- [Interpolation and env files](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env`, `--env-file`, and interpolation precedence.
- [Specify a project name](https://docs.docker.com/compose/how-tos/project-name/) — naming projects to isolate stacks.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — inspecting the merged model.
- [docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — removed resources and the meaning of `-v`.
