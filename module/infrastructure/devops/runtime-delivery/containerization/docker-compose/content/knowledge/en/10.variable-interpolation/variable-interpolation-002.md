# Using Variables from the Shell, .env, and --env-file for Interpolation

> **Chapter:** Configuration Interpolation  
> **Module:** DEVOPS_DOCKER_COMPOSE — using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, and persistent data.

The same `compose.yaml` file can be used on a developer's laptop, in a shared development environment, and in CI by substituting values such as **host ports**, **image tags**, **endpoint URLs**, or **run modes**. Docker Compose calls the process of substituting `$VAR` or `${VAR}` expressions in configuration **variable interpolation**.

Value sources can be environment variables existing in the **shell invoking Docker Compose**, a `.env` file automatically discovered by Compose, or one or more files explicitly specified with `--env-file`. Without knowing which source takes precedence, an operator can easily run a stack with unintended ports, images, or endpoints. This lesson explains how to choose sources, inspect values before startup, and distinguish interpolation from environment variables actually passed into containers.

## 1. Learning Outcomes and Prerequisites

After this lesson, you will be able to:

1. Explain **when Compose interpolates** and distinguish YAML interpolation from container environment variables.
2. State the precedence order among the **shell**, default `.env`, and `--env-file`; determine how multiple `--env-file` files override one another.
3. Use `${VAR:-default}`, `${VAR-default}`, `${VAR:?message}`, and `$$` expressions for their intended purposes.
4. Recognize the impact of the working directory (PWD), Compose file location, `COMPOSE_FILE`, and relative paths.
5. Use `docker compose config` and `docker compose config --environment` to verify a configuration without creating containers.
6. Run a lab with multiple env files, demonstrating that port and environment values change in the exact precedence order.

**Prerequisites:** Docker Compose V2 installed; the `config` inspection section can run before starting containers, while the `up` section requires Docker Engine or Docker Desktop to be running.

```bash
docker compose version
docker version
```

`docker version` must show both Client and Server to practice starting services. If images are not cached yet, the machine needs registry connectivity to pull images.

## 2. Interpolation Happens Before Container Creation

Consider the example:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose resolves `${NGINX_TAG:-alpine}`, `${HTTP_PORT:-18080}`, and `${APP_MODE:-development}` **when reading the file**. The result is a configuration that already contains the resolved image, port, and `APP_MODE` value. Docker Engine then uses that configuration to create containers.

```text
Shell process invoking docker compose
  |
  +-- Shell environment
  +-- .env file / --env-file files
          |
          v
  Compose reads compose.yaml and substitutes variable expressions
          |
          +-- docker compose config: post-interpolation model
          |
          v
  Docker Engine creates containers
          |
          +-- Only variables provided via environment, env_file, etc.
              become the container's environment
```

| Where used | Example | Meaning |
|---|---|---|
| Compose value | `ports: ["${PORT}:80"]` | The variable determines the container's **host port** |
| `environment` in Compose | `APP_MODE: "${MODE}"` | Interpolates first, then passes `APP_MODE` to the container |
| Shell **inside container** | `sh -c 'echo "$APP_MODE"'` | Runtime shell reads the variable from the container process environment |

**Key distinction:** Just because `.env` or `--env-file` contains `DB_HOST=database` does not mean every container automatically receives `DB_HOST`. To pass it into a container, declare it through `environment`, `env_file` on the service, or an appropriate runtime mechanism.

## 3. Precedence Order of Interpolation Sources

When multiple sources declare the same variable name, Docker Compose applies the following precedence order for **configuration interpolation**:

1. **Environment variables in the shell/process invoking `docker compose`** have the highest priority.
2. **`.env` in the current working directory (PWD)** if `--env-file` is not specified.
3. **Files selected via `--env-file`**, or `.env` in the **project directory** when Compose's file-lookup rules apply.

In typical projects, PWD matches the directory containing `compose.yaml`, so users only see one default `.env`. When the Compose file is in another directory, Compose may consider two `.env` locations and prioritize the value in PWD over the value in the project directory.

**This is the precedence order for interpolation**, not the full precedence order for the environment inside a container (which also involves `docker compose run -e`, `environment`, `env_file`, and the image's `ENV`).

### 3.1. Without `--env-file`: Default `.env` File

Suppose you are in the directory containing `compose.yaml` and have:

```dotenv
# .env — sample data, contains no passwords
DEMO_HTTP_PORT=18070
DEMO_APP_MODE=from-default-env
```

The expression `${DEMO_HTTP_PORT}` in `compose.yaml` interpolates to `18070` if the shell **does not** have that variable. If Bash has `export DEMO_HTTP_PORT=18083`, the value `18083` from the shell beats `18070` in `.env`.

### 3.2. `--env-file` Selects an Explicit Source

```bash
docker compose --env-file ./env/dev.env config
```

When using this option, treat `./env/dev.env` as the explicit file source instead of expecting `.env` to load automatically under default rules. Same-named variables already present in the shell **still override** values taken from the file.

Relative paths for `--env-file` are resolved relative to the **current working directory where the CLI is invoked**, so the same command may fail if you move to another directory. Use absolute paths or pin PWD in scripts.

### 3.3. Multiple `--env-file` Options: Later Files Override Earlier Ones

```bash
docker compose \
  --env-file ./env/base.env \
  --env-file ./env/dev.env \
  config
```

Compose reads them in the order declared. If `base.env` sets `DEMO_APP_MODE=base` and `dev.env` sets `DEMO_APP_MODE=dev`, the effective value from the two files is `dev`. However, if the shell already sets `DEMO_APP_MODE=from-shell`, the shell value still wins.

This technique is convenient for pipelines that have one file of shared non-sensitive values and one environment-specific override file. For reproducible results, you must manage both **file order** and **variables available in the CI shell**.

### 3.4. A Quick Reference Comparison Table

Suppose the configuration has fallbacks `DEMO_HTTP_PORT=18080` and `DEMO_APP_MODE=development`, while three files contain:

| Source | `DEMO_HTTP_PORT` | `DEMO_APP_MODE` |
|---|---:|---|
| Default `.env` | `18070` | `from-default-env` |
| `env/dev.env` | `18081` | `from-dev-file` |
| `env/ci.env` | `18082` | `from-ci-file` |

Expected results when the shell **has not set** these two variables:

| Compose invocation | Port | Mode |
|---|---:|---|
| `docker compose config` | `18070` | `from-default-env` |
| `docker compose --env-file env/dev.env config` | `18081` | `from-dev-file` |
| `docker compose --env-file env/dev.env --env-file env/ci.env config` | `18082` | `from-ci-file` |
| Shell sets `DEMO_HTTP_PORT=18083`, using `--env-file env/dev.env` | `18083` | `from-dev-file` |

Only when all sources providing `DEMO_HTTP_PORT`/`DEMO_APP_MODE` are omitted does the `:-` fallback operator in YAML yield `18080`/`development`.

## 4. Interpolation Syntax: Unset, Empty, and Fallback

Commonly used expressions:

| Expression | Behavior |
|---|---|
| `$VAR`, `${VAR}` | Reads the variable; if absent, Compose usually warns and substitutes an empty string |
| `${VAR:-default}` | Uses `default` when variable is **unset or empty** |
| `${VAR-default}` | Uses `default` when variable is **unset**; if set to empty, keeps empty |
| `${VAR:?message}` | Fails with an error when variable is **unset or empty** |
| `${VAR?message}` | Fails with an error when variable is **unset**; empty does not cause an error by itself |
| `${VAR:+other}` | Uses `other` when variable is set **and non-empty**, otherwise returns empty |
| `${VAR+other}` | Uses `other` when variable is set, including empty |
| `$$` | Keeps a single literal `$` so Compose does not interpolate at this stage |

Example:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      FEATURE_FLAG: "${FEATURE_FLAG-false}"
```

If the shell has `HTTP_PORT` existing but **empty**, `${HTTP_PORT:-18080}` yields `18080`; whereas `${HTTP_PORT-18080}` yields an empty string. For a host port, an empty string can produce an invalid model or unexpected behavior.

For a variable that must be provided:

```yaml
services:
  app:
    image: "example/app:${RELEASE_TAG:?RELEASE_TAG must be declared}"
```

If `RELEASE_TAG` is missing, Compose fails with an error **before creating containers**. The image name here is only an example to illustrate configuration validation, not the lab image.

### 4.1. `$` in Compose vs. `$` in the Runtime Shell

If you want the shell **inside the container** to evaluate `$APP_MODE`, write `$$APP_MODE`:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      APP_MODE: "runtime"
    command:
      - /bin/sh
      - -c
      - 'echo "Mode: $$APP_MODE"'
```

```text
Text in YAML:    echo "Mode: $$APP_MODE"
Compose output:  echo "Mode: $APP_MODE"
Container shell: Mode: runtime
```

Single quotes **in YAML** do not automatically shield `$VAR` expressions from Compose. The `$$` pair is what tells Compose to preserve a `$` character for the next stage.

## 5. Dotenv Syntax: Strings, Quotes, and Comments

A file used with `.env` or `--env-file` looks like:

```dotenv
# Sample values, strictly not real credentials
DEMO_HTTP_PORT=18081
DEMO_APP_MODE=from-dev-file
BASE_URL=https://example.invalid
API_URL="${BASE_URL}/v1"
LABEL="release #1"
LITERAL='Keep ${BASE_URL} as is'
MULTILINE="line 1\nline 2"
```

| Syntax | Notes |
|---|---|
| `KEY=value` | Plain value, which Compose can parse/interpolate depending on syntax |
| `KEY="some value"` | Double quotes, supporting escapes like `\n` and variable interpolation |
| `KEY='literal text'` | Single quotes in an **env file** keep literal content without interpolation |
| `KEY=some value # note` | Comments are recognized when `#` is at an appropriate separator position |
| `KEY=some#value` | A `#` immediately adjacent to the value can be part of the value itself |

**Distinguish quoting across the two formats:** `.env` follows dotenv rules; `compose.yaml` follows YAML rules. A YAML single-quoted scalar can still contain expressions that Compose will interpolate. Do not assume single quotes behave identically across every layer.

Do not put Bash/PowerShell logic, command substitution, or arbitrary scripts inside env files. Dotenv files are for providing values, not executing commands.

## 6. `.env` Location, PWD, and Project Directory

Illustrative layout:

```text
repo/
  .env
  compose/
    compose.yaml
    .env
    env/
      dev.env
```

If run from `repo/`:

```bash
docker compose -f ./compose/compose.yaml config
```

then PWD is `repo/`, while the Compose file resides in `repo/compose/`. When `--env-file` is omitted, Compose's dotenv lookup rules can inspect `.env` in PWD and in the project directory with different priorities. Therefore, changing **the directory from which you run the command** can change input variables even when `compose.yaml` is unchanged.

An advanced scenario: `COMPOSE_FILE` is set in `.env` at PWD to point to a Compose file in another directory. When the project directory shifts to the selected file's location, Compose can also load `.env` from the project directory at **lower precedence** than the file in PWD.

To operate consistently:

1. Check the current directory with `pwd` (Bash) or `Get-Location` (PowerShell).
2. Explicitly specify the Compose file with `-f` when running from a non-default location.
3. Use `--env-file` with paths resolved accurately relative to PWD or using absolute paths.
4. Check `docker compose config` before starting the stack.

**Note:** `--env-file` paths, paths inside a service's `env_file:`, `build.context` paths, and bind mounts do not necessarily share the same base-directory resolution rules. Do not infer one path rule from another; verify against the CLI documentation and the processed configuration model.

## 7. `.env` and `--env-file` vs. Service `env_file`

| Mechanism | Where declared | Purpose |
|---|---|---|
| Automatic `.env` | File in the directory found by Compose's default rules | Supplies **interpolation** variables before building the model |
| CLI `--env-file FILE` | Flag passed to `docker compose` | Selects one or more **interpolation** sources |
| `services.web.env_file` | A **service** property | Supplies environment variables **inside the container** |
| `services.web.environment` | A **service** property | Supplies or overrides environment variables **inside the container** |
| `ENV` in image | Dockerfile/image config | Default container environment variables when not overridden |

Example:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command: ["sh", "-c", "sleep 3600"]
```

Suppose `runtime.env` contains `CACHE_SIZE=128`. The container can receive `CACHE_SIZE` when the service is created. However, setting `env_file: ./runtime.env` **does not automatically make `CACHE_SIZE` an interpolation source** for all other fields in `compose.yaml`. If you want to use `${CACHE_SIZE}` in `ports`/`image`/`volumes`, you must provide the value via the shell, `.env`, or CLI `--env-file`.

If a variable is declared in both `environment` and a service's `env_file`, `environment` takes precedence in the container environment. For one-off containers, `docker compose run -e` can override it for that run. This is **a separate precedence layer** and must not be confused with the shell/`.env`/`--env-file` order for interpolation.

For passwords and tokens, never treat dotenv as a security mechanism. Ordinary `.env` or `env_file` files are plaintext; use a secret store and Compose secrets when the service supports reading secret files. `docker compose config --environment` can print sensitive data if you supplied it via an interpolation source.

## 8. Hands-On Lab: One Compose File, Three Env Sources

This lab uses Nginx so you can see both **the interpolated host port** and **runtime variables**. All `DEMO_*` values are dummy data and contain no secrets.

### 8.1. Directory Structure

Create a dedicated directory and run commands from inside it:

```text
compose-interpolation-lab/
  compose.yaml
  .env
  env/
    dev.env
    ci.env
```

### 8.2. Create `compose.yaml`

```yaml
name: compose-interpolation-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${DEMO_HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${DEMO_APP_MODE:-development}"
      PUBLIC_LABEL: "${DEMO_PUBLIC_LABEL:-sample-web}"
    healthcheck:
      test: ["CMD-SHELL", "nginx -t >/dev/null 2>&1"]
      interval: 10s
      timeout: 3s
      retries: 3
```

`DEMO_HTTP_PORT` determines the **host** port; the port inside the container remains `80`. `DEMO_APP_MODE` is interpolated into the runtime variable `APP_MODE` so we can observe it with `printenv`. The `nginx -t` healthcheck only confirms that Nginx configuration syntax is valid—**it does not guarantee that every HTTP endpoint is ready**.

### 8.3. Create the Default `.env` File

```dotenv
DEMO_HTTP_PORT=18070
DEMO_APP_MODE=from-default-env
DEMO_PUBLIC_LABEL=local-web
```

File `env/dev.env`:

```dotenv
DEMO_HTTP_PORT=18081
DEMO_APP_MODE=from-dev-file
DEMO_PUBLIC_LABEL=development-web
```

File `env/ci.env`:

```dotenv
DEMO_HTTP_PORT=18082
DEMO_APP_MODE=from-ci-file
DEMO_PUBLIC_LABEL=ci-web
```

These files are solely for the lab. When applying this technique to a real project, never commit passwords/API keys into env files.

### 8.4. Test the Sources Without Running Containers

Make sure the shell does not have leftover `DEMO_HTTP_PORT`/`DEMO_APP_MODE` variables from previous experiments. Run:

```bash
docker compose config --quiet
docker compose config
docker compose config --environment
```

Expected after interpolation: host port is `18070` and `APP_MODE` is `from-default-env`, because default `.env` is being used.

Check the dev file:

```bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/dev.env config --environment
```

Effective values: port `18081`, `APP_MODE=from-dev-file`.

Check two files in order:

```bash
docker compose \
  --env-file ./env/dev.env \
  --env-file ./env/ci.env \
  config
```

Expected values are port `18082`, `APP_MODE=from-ci-file`. Compose may normalize `ports` entries into long mapping syntax in `config` output; compare **values**, not necessarily line-by-line YAML strings.

### 8.5. Test Precedence from the Shell

**Linux/macOS/WSL Bash:**

```bash
DEMO_HTTP_PORT=18083 \
  docker compose --env-file ./env/dev.env config
```

Expected port `18083`; `APP_MODE` remains `from-dev-file` because only `DEMO_HTTP_PORT` was explicitly set in the shell for this command.

**Windows PowerShell:**

```powershell
$env:DEMO_HTTP_PORT = "18083"
docker compose --env-file ./env/dev.env config
Remove-Item Env:DEMO_HTTP_PORT
```

The last command removes the lab variable from the PowerShell session. If that variable already had a value before this lesson, save and restore the old value instead of deleting it.

### 8.6. Start Nginx with the Dev File

```bash
docker compose --env-file ./env/dev.env up -d web
docker compose --env-file ./env/dev.env ps
docker compose --env-file ./env/dev.env port web 80
docker compose --env-file ./env/dev.env exec -T web printenv APP_MODE
```

Expected results:

- `docker compose port web 80` returns host port `18081`.
- `printenv APP_MODE` prints `from-dev-file`, because this variable is explicitly declared under `environment` on the service.
- On Linux/macOS/WSL, test `curl -I http://127.0.0.1:18081`.
- On PowerShell, test `curl.exe -I http://127.0.0.1:18081`.

If `APP_MODE` in `config` changed but `exec` into the old container still shows the old value, the container has not been recreated from the new configuration. Run `docker compose --env-file ./env/dev.env up -d web` after editing the file, then check again. `docker compose restart` does not guarantee applying all changes in `compose.yaml` or runtime variables.

### 8.7. Clean Up Resources

```bash
docker compose --env-file ./env/dev.env down
```

This command stops/removes the containers and network of the lab project. Images may remain cached. For stacks with named volumes/databases, do not casually add `--volumes` during cleanup if data needs to be kept.

## 9. Commands to Inspect and Diagnose Interpolated Values

```bash
docker compose config --quiet
docker compose config
docker compose config --environment
docker compose config --no-interpolate
```

| Command | Purpose |
|---|---|
| `config --quiet` | Validates Compose syntax and model after configuration processing |
| `config` | Displays the interpolated/normalized model to verify image, ports, environment |
| `config --environment` | Displays the environment used during interpolation |
| `config --no-interpolate` | Displays the model skipping interpolation to compare against original expressions |

**Security note:** `config` and `config --environment` can print sensitive variables if you put passwords/tokens into the interpolation environment. Only share output after stripping secrets; in this lab, all values are harmless.

### 9.1. Symptoms and Troubleshooting

| Symptom | Common cause | How to check |
|---|---|---|
| Warning `The "VAR" variable is not set` | Variable missing and no fallback | Check shell, `.env`, `--env-file`; use `${VAR:?message}` if required |
| Port differs from `.env` file | Shell already set the same variable name or a different env file is used | Check shell environment and `config --environment` |
| `env file ... not found` | `--env-file` path is incorrect relative to PWD | Check `pwd`/`Get-Location`, use an explicit path |
| Empty variable causes invalid port/image | Used `${VAR}` or `${VAR-default}` with an empty variable | Choose `${VAR:-default}` or require a value with `:?` |
| Edited `.env` but `config` keeps old value | Shell has a higher-priority variable with the same name | Inspect/unset the variable in the current shell session |
| Later file overrides earlier file | Multiple `--env-file` flags used | Check the order in which the flags appear |
| Container lacks variable even though env file has it | `--env-file` only provides an **interpolation** source | Declare `environment` or service `env_file` |
| `exec` shows old value even though `config` is updated | Container was not recreated from the new model | Run `up -d` with the right env source where appropriate |
| Variable in `labels` key name not substituted | Compose interpolates **values**, not mapping keys automatically | Choose `"key=value"` list syntax if the field supports it |
| Runtime shell sees wrong expression | Compose interpolated `$VAR` before the shell ran | Use `$$VAR` to preserve `$` for runtime |
| CI differs from local machine | Different runner shell env, PWD, or env files | Pin files and paths, verify non-sensitive values before `up` |

### 9.2. Interpolating `labels` Keys

Compose primarily interpolates **values**, not mapping keys automatically. When you need to substitute a label name, use list syntax:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-org.example.role}=frontend"
```

Here, the list item is a **YAML value**, so the label name inside the string can be interpolated. The same applies to `environment` in `KEY=value` form when key interpolation is needed; verify against each field's schema.

## 10. Using Interpolation in CI and Multi-Container Stacks

In CI, explicitly specify the Compose file, env sources, and project name. Example invocation:

```bash
docker compose \
  --env-file ./env/base.env \
  --env-file ./env/ci.env \
  config --quiet

docker compose \
  --env-file ./env/base.env \
  --env-file ./env/ci.env \
  up -d
```

Both files in the example must be present on the runner. The CI shell environment **still takes precedence** over values in those two files. Therefore, when the same stack works locally but fails on a runner, compare variable sources, PWD, file paths, and variables pre-set in the job.

For stacks with an API, database, cache, networks, and volumes, interpolation can change image tags, host ports, volume names, or connection endpoints. It does **not** automatically verify that dependencies are ready; after `up`, you must still use healthchecks/logs and application tests to verify behavior.

Never use `.env` or `--env-file` as credential storage. Dotenv files are typically plaintext; for sensitive data, use a secret store and appropriate build/runtime secrets mechanisms. If an interpolation variable contains sensitive data, do not print `docker compose config` to public logs.

## 11. Pre-Run Checklist

- [ ] Know PWD and the actual paths of `compose.yaml` and `--env-file`.
- [ ] Know which variable source is active: shell, automatic `.env`, or `--env-file` files.
- [ ] Remember the precedence: **shell has highest priority**; with multiple `--env-file` flags, **later files override earlier ones**.
- [ ] Choose `:-` or `-` appropriately for unset vs. empty variables.
- [ ] Use `${VAR:?message}` for critical variables that must be provided.
- [ ] Distinguish interpolation from container `environment`/`env_file`.
- [ ] Run `docker compose config --quiet` and inspect interpolated values before `up`.
- [ ] Do not commit/print secrets in dotenv files or `config --environment` output.
- [ ] Recreate containers when changing runtime variables instead of merely running `restart`.
- [ ] Check for port conflicts, healthcheck status, and connectivity when running multiple containers.

**Self-Check**

1. The shell has `HTTP_PORT=18083`, while `.env` has `HTTP_PORT=18070`. Which value does Compose use?
2. When running `--env-file env/dev.env --env-file env/ci.env`, which file takes precedence for same-named variables?
3. Why does `${PORT:-18080}` differ from `${PORT-18080}` if `PORT` has an empty value?
4. Why can a variable in `.env` affect `ports` without showing up in `docker compose exec web printenv`?
5. Which two different problems do `services.web.env_file` and the CLI `--env-file` flag solve?
6. Why can changing the directory where you invoke the CLI break `--env-file ./env/dev.env`?
7. Why might `docker compose restart` fail to apply new environment values to a container?
8. When you want the container shell to read `$APP_MODE`, why write `$$APP_MODE` in YAML?

## Official References

- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Compose specification — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Compose specification — services: env_file](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)

**Key takeaway:** Shell, `.env`, and `--env-file` are **data sources for Compose to interpolate configuration**; `environment` and `env_file` on a service determine **which variables are provided to the container**. Always verify your value sources and `docker compose config` output before starting, then confirm containers were created or updated as expected.
