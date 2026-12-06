# Variable Interpolation and Value Sources When Reading Compose Files

A team has a `compose.yaml` file containing:

```yaml
services:
  api:
    image: "registry.example.com/team/api:${APP_TAG}"
    ports:
      - "${HOST_PORT}:8080"
```

On a laptop, the application runs the `dev` version on port 18080; in CI, the same file deploys the `release` version on port 8080. One person finds `APP_TAG=release` in `.env`, yet Compose still picks up `dev` from the shell environment variables. Another person puts `APP_TAG` into the service's `env_file` and is surprised when the image name does not change. Someone writes `$$HOME` in `command` and thinks Compose is broken because it does not substitute the name immediately during parsing.

The scenarios above are not primarily about networking or Dockerfiles. They stem from Docker Compose's **variable interpolation** mechanism when reading configuration, the **value sources** Compose is allowed to look up, and the difference between **variables used to build the Compose model** and **environment variables passed into the container at runtime**.

This lesson belongs to the **Compose Configuration** chapter of the Docker module. This knowledge helps you configure services, images, build arguments, ports, volumes, and deployment environments reproducibly and inspectably, avoiding discrepancies between development machines, CI, and production, as well as preventing sensitive information exposure.

## Learning Objectives

After this lesson, you can:

1. Explain **when** Docker Compose substitutes `${VARIABLE}` and why that is not performed by the shell inside the container.
2. Correctly use `$VAR`, `${VAR}`, `:-`, `-`, `:?`, `?`, `:+`, `+`, and the `$$` escape sequence.
3. Distinguish between **shell environment**, default `.env`, `--env-file`, and `.env` in the project directory as value sources; understand scenarios that change precedence.
4. Read `.env` files with empty values, quoted strings, `#` characters, and nested interpolation.
5. Distinguish `--env-file` on the `docker compose` command from the service's `env_file:` attribute, `environment:`, Dockerfile `ENV`, and `build.args`.
6. Inspect the resulting configuration with `docker compose config` and the interpolation sources with `docker compose config --environment` before running containers.
7. Practice verifying precedence with a self-contained example that requires no database, private registry, or administrator privileges.
8. Diagnose issues involving empty variables, incorrect paths, unintended overrides, `$$` escaping, multi-file merging, and differences across Bash, PowerShell, and CI.

## 1. Two Distinct Phases: Reading Compose and Running Containers

Docker Compose is a tool that **creates a deployment model** from Compose files along with the command execution context. It may need variables to determine **which image**, **which port**, **which path**, or **which environment value** will be placed into the service configuration.

When seeing:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Compose looks up the values of `APP_TAG` and `LOG_LEVEL` according to the **Compose CLI**'s interpolation sources, constructs a concrete model, and only then executes actions such as `up`, `run`, `build`, or `config`.

```mermaid
flowchart TD
    S["Shell environment"] --> P["Compose CLI: read and interpolate"]
    E[".env / --env-file per source lookup rules"] --> P
    F["compose.yaml and -f files"] --> P
    P --> M["Interpolated / merged Compose model"]
    M --> B["Build image, select port, mount, network..."]
    M --> R["Create container with corresponding environment"]
    V["service env_file / environment / Dockerfile ENV"] --> R
    R --> A["Application process inside container"]
```

Key points:

- **Compose interpolation:** substitutes `${APP_TAG}` to select the image name as soon as configuration is read.
- **Runtime environment:** places `APP_MODE=production` into the container process's environment when creating/running it.
- **Shell interpolation inside the container:** if a `sh -c` command receives the string `$HOME`, the shell inside the container is what substitutes `$HOME`.
- **Dockerfile `ARG`/`ENV`:** have their own scope and timing; they do not automatically become value sources for `${APP_TAG}` in a Compose file.

### Why Must the Two Phases Be Separated?

Suppose a service has:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    env_file:
      - ./runtime.env
```

And `runtime.env` contains:

```dotenv
APP_TAG=release
```

**Do not expect** the image to automatically switch to `example/api:release`. A service's `env_file:` attribute primarily supplies variables **to the container**, and does not automatically become a general source for Compose to interpolate fields such as `image:` or `ports:`. To affect the image name, `APP_TAG` must come from a **Compose interpolation source** such as the shell, `.env`, or `--env-file`.

This is one of the most common points of confusion when migrating from `docker run --env-file` to Docker Compose.

## 2. Variable Interpolation Syntax Supported by Compose

Compose supports interpolation in many **YAML values** using the `$` symbol. Two basic forms:

```yaml
services:
  api:
    image: "example/api:$APP_TAG"
    labels:
      description: "release=${APP_TAG}"
```

Both `$APP_TAG` and `${APP_TAG}` can be interpolated if the variable name is valid. The braced form makes expressions clear and supports default/required operators.

### Important Operator Table

Suppose a variable named `VALUE` can be in one of three states: **unset**, **set but empty**, or **holding a non-empty string**.

| Syntax | When `VALUE` is unset | When `VALUE=""` | When `VALUE="ok"` |
| --- | --- | --- | --- |
| `${VALUE}` | Usually substituted with empty string, with warning | Empty string | `ok` |
| `${VALUE:-fallback}` | `fallback` | `fallback` | `ok` |
| `${VALUE-fallback}` | `fallback` | Empty string | `ok` |
| `${VALUE:?required}` | **Errors out, stops interpolation** | **Errors out, stops interpolation** | `ok` |
| `${VALUE?required}` | **Errors out, stops interpolation** | Empty string | `ok` |
| `${VALUE:+alternative}` | Empty string | Empty string | `alternative` |
| `${VALUE+alternative}` | Empty string | `alternative` | `alternative` |

Two details to memorize:

- With a **`:`** such as `:-` or `:?`: checks both **unset** and **set but empty**.
- Without a **`:`** such as `-` or `?`: checks only **unset**; an empty value is still considered set.

Example:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
    environment:
      # Empty means use "info".
      LOG_LEVEL: "${LOG_LEVEL:-info}"

      # Empty is preserved; only unset uses "off".
      FEATURE_FLAG: "${FEATURE_FLAG-off}"

      # Must exist and be non-empty.
      APP_MODE: "${APP_MODE:?APP_MODE must not be empty}"

      # Only use "verbose" when DEBUG is set and non-empty.
      DIAGNOSTIC_MODE: "${DEBUG:+verbose}"
```

Use `:?` for **required** inputs, such as the deployment environment name or an artifact selection variable, rather than silently substituting an empty string. Do not force operators to pass passwords directly into Compose commands just because the syntax supports `:?` checks; secrets require a dedicated protected channel.

### Nested Interpolation

Compose supports certain nested expressions, for example:

```yaml
services:
  api:
    image: "example/api:${TAG:-${DEFAULT_TAG:-dev}}"
```

If `TAG` is unset or empty, Compose takes `DEFAULT_TAG`; if neither has a suitable value, it uses `dev`.

**Do not treat Compose like full Bash.** Complex shell string substitutions such as `${NAME/foo/bar}` or command substitution `$(command)` are not Compose interpolation syntax supported in the same way. Complex value computation should be performed in CI tools/scripts beforehand, and the result passed via a controlled environment or configuration file.

## 3. When a Variable Is Missing: Warnings, Errors, and Default Values

Example:

```yaml
services:
  api:
    image: "example/api:${APP_TAG}"
```

If `APP_TAG` does not exist in any Compose interpolation source, Compose typically warns that the variable is not set and substitutes an empty string. The model may become `example/api:`, causing Compose/Docker to report an invalid reference error.

Avoid this type of error by using:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:?Set APP_TAG before deploying}"
```

or, when a sensible default exists in a learning environment:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-dev}"
```

### Which Operator Should You Choose?

| Need | Recommended syntax | Risk if chosen incorrectly |
| --- | --- | --- |
| Have a fallback when unset **or empty** | `${VAR:-default}` | Using `-` preserves an unintended empty value |
| Need to distinguish intentionally empty from unset | `${VAR-default}` | Using `:-` erases the meaning of an empty value |
| Require passing a non-empty value | `${VAR:?message}` | Using `?` allows an empty string |
| Enable a secondary value if an option is set | `${VAR:+replacement}` or `${VAR+replacement}` | Wrong choice when the variable can be empty |
| Want a literal `$` character in the output | `$$` | Without escaping, Compose may interpolate at the wrong time |

**Security note:** default values should be used for low-risk choices (dev ports, log levels, demo versions), not for production credentials or allowing critical environments to fall back to dev mode undetected.

## 4. Precedence of Value Sources During Compose Interpolation

In modern Docker Compose CLI usage, key interpolation sources include:

1. **Environment variables of the shell/process running the Compose command** — highest priority among ordinary sources.
2. **The `.env` file in the current working directory (`PWD`)**, when `--env-file` is **not** specified.
3. **Values from a file specified via `--env-file`**, or from `.env` in the **project directory** according to Compose's project resolution mechanism.

When multiple sources provide the same variable name, precedence is applied in the order above; how the project directory and multiple `--env-file` flags are handled must also be considered in the following sections. Without special configuration, `PWD` and the project directory usually match, so you only see one default `.env`.

```mermaid
flowchart TD
    Q["Compose needs the value of APP_TAG"] --> S{"Does the shell have APP_TAG?"}
    S -->|"Yes"| A["Use shell APP_TAG"]
    S -->|"No"| P{"No --env-file and .env exists in PWD?"}
    P -->|"Yes"| B["Use .env in PWD"]
    P -->|"No"| F{"Matching --env-file or project .env source?"}
    F -->|"Yes"| C["Use that source"]
    F -->|"No"| D["Apply default / required / warning per expression"]
```

The diagram illustrates the conceptual order for a single variable name; in practice, Compose builds the input value set from the sources and then interpolates the model, rather than querying once per variable.

### Example: Shell Overrides `.env`

`.env` file:

```dotenv
APP_TAG=dev
```

In Bash:

```bash
APP_TAG=release docker compose config
```

When Compose receives `APP_TAG=release` from the command environment, this value takes precedence over `APP_TAG=dev` in `.env`.

In PowerShell:

```powershell
$env:APP_TAG = "release"
docker compose config
Remove-Item Env:APP_TAG
```

**Special case:** a shell variable set to an **empty string** is still a set variable. With `${APP_TAG-default}`, it can override `.env` and produce an empty result; with `${APP_TAG:-default}`, the fallback is applied because the value is empty. These are two different questions: *which source wins* and *how the operator handles the winning value*.

### On Windows and in CI

The shell environment can also be populated by job variables, profiles, prior scripts, or operating system variables. Therefore, two people checking out the same repository but running commands in two different terminals may see different Compose models.

Before editing `.env` thinking "Compose is not reading the file," check **whether a variable of the same name already exists in the shell**. At the same time, do not print the entire environment into public issues/logs, as this may expose secrets.

## 5. Where Is the Default `.env` File Located?

In the simple case:

```text
sample-project/
  compose.yaml
  .env
```

You stand in `sample-project` and run:

```bash
docker compose config
```

Compose typically uses `.env` in the current directory to supply interpolation values not overridden by the shell.

**However, do not define `.env` as "always located next to `compose.yaml`" in all situations.** The current working directory, the project directory, and how you select files using `-f`/`COMPOSE_FILE` may differ.

### If the Command Runs From Another Directory

Example:

```text
workspace/
  .env                 # file in PWD
  app/
    .env               # file in project directory
    compose.yaml
```

You stand in `workspace` and configure Compose to point to `app/compose.yaml`, or the `.env` file in PWD declares `COMPOSE_FILE=app/compose.yaml`. In that case, Compose can load `.env` in PWD with higher precedence, and then load the project directory's `.env` with lower precedence according to the Compose CLI mechanism.

If both contain `APP_TAG`, the `.env` in PWD usually beats the project `.env`, though **the shell still beats both**. Changing how the command is invoked can change which source is chosen even if the Compose file has not changed.

### `COMPOSE_FILE` and `COMPOSE_PROJECT_NAME` Can Also Come From `.env`

`.env` is not only for substitution values inside YAML; Compose also uses several **CLI configuration variables**:

```dotenv
COMPOSE_FILE=./app/compose.yaml
COMPOSE_PROJECT_NAME=dev-sandbox
APP_TAG=dev
```

`COMPOSE_FILE` can change which files/project Compose reads, while `COMPOSE_PROJECT_NAME` can change the project name. These two variables **do not automatically become environment variables of service containers** just by being in `.env`.

Because changing the project can cause Compose to create networks, volumes, and containers with different names, always inspect the actual model before running `down`, `up`, or operating on production volumes.

## 6. `--env-file`: Explicitly Selecting Interpolation Sources

When you do not want to rely on the default `.env`, you can pass a file containing values:

```bash
docker compose --env-file ./config/dev.env config
```

**`--env-file` is a Compose CLI option**, placed before the subcommand (`config`, `up`, `run`...). It provides **an interpolation source when Compose reads the model**, distinct from the `env_file:` attribute inside `compose.yaml`.

### Relative Paths for `--env-file`

Relative paths passed via `--env-file` are typically resolved relative to the **current working directory when running the command**, and should not be assumed to always be relative to the Compose file's location. When CI runs from a different directory, control `PWD` or pass the appropriate path.

Example:

```bash
# In the project root:
docker compose --env-file ./config/dev.env config

# When standing in another directory, pick the path relative to that directory:
docker compose --env-file ./project/config/dev.env -f ./project/compose.yaml config
```

If the specified file does not exist, Compose typically reports an error. This is helpful behavior because it prevents an expected environment configuration file from being silently ignored.

### Multiple `--env-file` Flags: Later Files Override Earlier Ones

Modern Docker Compose CLI versions support passing multiple `--env-file` flags. Example:

```bash
docker compose \
  --env-file ./.env \
  --env-file ./dev.env \
  config
```

If both contain `APP_TAG`, the value in `dev.env` (the file specified **later**) takes precedence over `.env` (the **earlier** file), **unless a variable of the same name is provided by the shell with higher priority**.

Once `--env-file` is specified, do not assume Compose will still automatically load `.env` in PWD in the usual way. If you want to use `.env` as a base layer of values, list it explicitly as shown above.

### Should You Use One Shared File for All Environments?

A convenient pattern for development:

```text
.env              non-sensitive default values
.env.dev          only overrides values specific to dev
.env.staging      only overrides values specific to staging
```

In CI, required variables can be set via a secret store/CI environment, a non-secret file selected per environment, and `docker compose config` used to verify before deployment.

**Do not turn a `.env.production` file containing passwords into a "secret manager."** Dotenv files are plain-text configuration; read permissions, accidental commits, logs, and backups can expose the data.

## 7. `.env` Syntax: Quotes, Empty Values, and Interpolation

A Compose dotenv file can take the following forms:

```dotenv
# Lines starting with # are comments.
APP_TAG=3.21
GREETING=hello world
EMPTY_VALUE=

# For unquoted values, # after whitespace can start a comment.
LOG_LEVEL=debug # comment

# A # adjacent to a value is not necessarily a comment.
COLOR_HEX=abc#123

# Double quotes and unquoted values can participate in interpolation.
WELCOME="hello ${GREETING}"

# Single quotes preserve content literally.
LITERAL='price is $9.99'

# Escape example inside double quotes in .env:
MULTILINE="first\nsecond"
```

Things to understand:

- `KEY=value` sets a value; `KEY=` sets an **empty string**.
- `KEY` without an `=` sign may indicate an unset variable in the dotenv parser; do not rely on this form when you want an explicit value.
- **Unquoted** and **double-quoted** values can support variable interpolation; **single-quoted** values are treated literally without expanding `${...}`.
- `#` can be a comment or part of the value depending on position and quoting; use quotes to avoid ambiguity.
- `\n` inside dotenv double quotes may be decoded into a newline. Backslashes and escapes in a dotenv file **do not necessarily share the exact same semantics as strings in Compose YAML**.
- Environment variables can contain spaces and special characters, but values such as URLs or tokens should be passed through an appropriately protected configuration channel.

### Do Not Confuse `.env` Interpolation With Interpolation Inside YAML

A `.env` file has its own parsing rules. A single-quoted value in `.env` preserves `$` literally; single quotes **in Compose YAML**, however, are not a guarantee to disable **Compose's interpolation mechanism**.

For example, both YAML values below can be interpolated by Compose:

```yaml
services:
  api:
    labels:
      single_quoted: 'version=${APP_TAG}'
      double_quoted: "version=${APP_TAG}"
```

If you want to pass a literal `$` character from the Compose model to the shell/app, use the `$$` mechanism rather than simply changing quote styles in YAML.

## 8. Lab: Clearly Observing Interpolation Sources and Runtime Environment

This lab uses `alpine:3.21` and `sh` to print results. No Dockerfile, database, port publishing, or administrator privileges are required. You need Docker Compose V2, Docker Engine/Docker Desktop running Linux containers, and permission to pull the Alpine image if not already cached.

**Safe scope:** create a new lab directory with no important resources. Variable names are non-sensitive examples; do not put real tokens into them. If your environment has shell variables `APP_MODE`, `GREETING`, or `LOG_LEVEL` from other work, take note of them because **the shell has higher precedence than files**.

### 8.1. Prepare Three Files

In a new directory `compose-interpolation-lab`, create `compose.yaml`:

```yaml
name: compose-interpolation-lab

services:
  probe:
    image: "alpine:${ALPINE_TAG:-3.21}"
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE must be set}"
      GREETING: "${GREETING:-hello-default}"
      LOG_LEVEL: "${LOG_LEVEL-info}"
      LITERAL_DOLLAR: "$$HOME"
    labels:
      - "${LABEL_KEY:-org.example.source}=compose-lab"
    command:
      - sh
      - -c
      - |
        printf 'APP_MODE=%s\n' "$$APP_MODE"
        printf 'GREETING=%s\n' "$$GREETING"
        printf 'LOG_LEVEL=<%s>\n' "$$LOG_LEVEL"
        printf 'LITERAL_DOLLAR=%s\n' "$$LITERAL_DOLLAR"
        printf 'RUNTIME_ONLY=%s\n' "$$RUNTIME_ONLY"
```

Create `.env`:

```dotenv
ALPINE_TAG=3.21
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=
LABEL_KEY=org.example.source
```

Create `runtime.env`:

```dotenv
RUNTIME_ONLY=from-service-env-file
LOG_LEVEL=from-runtime-env-file
```

**Why have both `.env` and `runtime.env`?**

- `.env` is used by Compose as the **interpolation source when reading YAML**.
- `runtime.env` is loaded by the `env_file:` attribute to supply the **environment inside the container**.
- `environment.LOG_LEVEL` is present in the Compose model and therefore **takes precedence over** the `LOG_LEVEL` of the same name from the service `env_file`, even though it interpolates to an empty string from `.env`.
- `RUNTIME_ONLY` is not in `.env` or the interpolation shell, yet still appears inside the container because the service `env_file` passes it when creating the container.

### 8.2. Inspect Before Running

```bash
docker compose version
docker compose config --services
docker compose config --environment
docker compose config
```

With no shell override, you should see the model used:

```text
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=
```

The actual display format of `config --environment` and `config` may be a YAML mapping or another format depending on version. **Observe the values**, rather than matching fixed output formatting from a specific version.

Note:

- The selected image is `alpine:3.21`.
- `APP_MODE` is `from-dotenv`.
- `GREETING` is `hello-from-dotenv`.
- `LOG_LEVEL` is an empty string: using `${LOG_LEVEL-info}` **does not apply** the `info` fallback when the variable is already set to empty.
- `LITERAL_DOLLAR` contains the literal string `$HOME` instead of the home directory of the machine running Compose.
- `RUNTIME_ONLY` is present in the service's runtime configuration even though it is **not an input variable for `image:` interpolation**.

**Sensitive data notice:** `docker compose config` can display resolved environment values and `config --environment` displays interpolated values. Do not post raw output containing secrets to issues, public CI logs, or chat.

### 8.3. Run the Container and Inspect the Real Environment

```bash
docker compose run --rm probe
```

Expected content output:

```text
APP_MODE=from-dotenv
GREETING=hello-from-dotenv
LOG_LEVEL=<>
LITERAL_DOLLAR=$HOME
RUNTIME_ONLY=from-service-env-file
```

The `run --rm` command creates a one-off container and removes it after the command finishes. Because no volume is used and no port needs to be published, the lab creates no persistent data store.

This is direct proof of the **two configuration layers**:

1. Compose reads `APP_MODE`/`GREETING` from `.env` to build the model.
2. The container receives variables in `environment` and `env_file`, and then the shell inside the container reads `$APP_MODE`, `$GREETING`, and `$RUNTIME_ONLY`.

### 8.4. Shell Override Beats `.env`

On Bash/Linux/macOS/WSL:

```bash
APP_MODE=from-shell docker compose config --environment
APP_MODE=from-shell docker compose run --rm probe
```

On Windows PowerShell:

```powershell
$env:APP_MODE = "from-shell"
docker compose config --environment
docker compose run --rm probe
Remove-Item Env:APP_MODE
```

Expect `APP_MODE` in the model and container output to change to `from-shell` even though `.env` still says `from-dotenv`. If the shell already provides `GREETING`/`LOG_LEVEL` differently from the example, those values may also override.

**Do not keep editing `.env` when the shell is overriding it.** First check the state of existing shell variables, then choose the appropriate setup for your session.

### 8.5. Try `--env-file` and the `:-` Fallback

Create `dev.env`:

```dotenv
APP_MODE=from-dev-file
GREETING=
LOG_LEVEL=debug
ALPINE_TAG=3.21
```

Assuming no shell variables of the same name are overriding, run:

```bash
docker compose --env-file ./dev.env config --environment
docker compose --env-file ./dev.env run --rm probe
```

You should see:

```text
APP_MODE=from-dev-file
GREETING=hello-default
LOG_LEVEL=<debug>
LITERAL_DOLLAR=$HOME
RUNTIME_ONLY=from-service-env-file
```

Why?

- `APP_MODE` comes from the selected `dev.env` file.
- `GREETING=` is an **empty value**; the `:-` operator uses the fallback `hello-default`.
- `LOG_LEVEL=debug` is a non-empty string; `${LOG_LEVEL-info}` keeps `debug`.
- `runtime.env` remains the source of `RUNTIME_ONLY` because it belongs to the **service environment**, not Compose's interpolation environment.

If you want to **combine** the base `.env` with the `dev.env` override, use:

```bash
docker compose --env-file ./.env --env-file ./dev.env config
```

Note that `dev.env` appears **later**, so for duplicate variable names it beats `.env` in the list, unless the shell beats both.

### 8.6. Observe the Required Check

If `APP_MODE` is not set in the shell or in the selected dotenv source, the expression:

```yaml
APP_MODE: "${APP_MODE:?APP_MODE must be set}"
```

causes Compose to error out before creating the container. If `APP_MODE` is set to an empty string, the `:?` operator also errors out.

To verify in a separate lab environment, you can create a `missing-mode.env` file containing only:

```dotenv
GREETING=hello
```

After making sure `APP_MODE` is not set in the shell, try:

```bash
docker compose --env-file ./missing-mode.env config
```

Expected result: an error explaining that `APP_MODE` must be set. **This is an expected error**; do not run `up` when required configuration conditions are missing.

### 8.7. Clean Up the Lab

The lab only uses `docker compose run --rm` and creates no named volumes. If any containers remain running from trying other commands:

```bash
docker compose down
```

Once you are sure it is no longer in use, you can delete **only the newly created lab directory** using host file tools. Do not use `docker system prune` just to delete practice data or delete volumes belonging to other projects.

## 9. `$$`: Deferring Interpolation for the Shell/Container to Handle

Compose sees a `$VARIABLE` string in a **YAML value** and can substitute it immediately when reading the file. However, many commands inside a container need to process environment variables **at runtime**:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      MESSAGE: "hello-inside-container"
    command:
      - sh
      - -c
      - 'printf "%s\n" "$$MESSAGE"'
```

Using `$$MESSAGE` causes Compose to emit a literal `$` sign to the command the container receives. Afterward, `sh -c` expands `$MESSAGE` from the environment **inside the container**.

If you write:

```yaml
command: ["sh", "-c", "echo $MESSAGE"]
```

Compose may try to look up `MESSAGE` in the **shell/.env where Compose is run**. If the variable is absent, it substitutes an empty string and the command inside the container loses the ability to reference the runtime variable even though the service set `environment.MESSAGE`.

### Three Expressions That Look Similar but Happen at Different Times

| Expression in Compose | Who processes it? | Expected result |
| --- | --- | --- |
| `"${MESSAGE:-hello}"` | **Compose CLI** during interpolation | Value from shell/.env or fallback |
| `"$$MESSAGE"` | Compose escapes `$` to keep it literal; **shell in container** may substitute at runtime | Container environment value if passed to `sh -c` |
| `'${MESSAGE}'` | Still a **YAML value interpolated by Compose** | YAML quotes do not disable interpolation by default |

**Do not apply `$$` indiscriminately to every variable.** In `image: "alpine:$$TAG"`, the result may be an invalid tag containing the literal characters `$TAG`; here you **want Compose to interpolate**, not defer.

### When There Is No Shell in the Container

With an exec-form command:

```yaml
command:
  - my-program
  - "$$MESSAGE"
```

Compose can preserve the literal argument `$MESSAGE`, but **there is no shell to automatically expand the variable** if `my-program` does not do so itself. If you want to pass an environment value as an argument, use a mechanism supported by the application, or let Compose interpolate directly when appropriate.

## 10. `.env`, `--env-file`, `env_file:`, and `environment:` Do Not Play the Same Role

This is the most important table when designing Compose configurations:

| Location/source | Used to interpolate Compose fields? | Puts variables into the container? | Example |
| --- | --- | --- | --- |
| **Compose CLI shell environment** | **Yes** | **Not automatically**; only if the service references/passes that variable | `APP_TAG=dev docker compose config` |
| **Default `.env`** | **Yes**, per file selection rules | **Not automatically** | `APP_TAG=dev` |
| **CLI `--env-file ./dev.env`** | **Yes** | **Not automatically** | `docker compose --env-file dev.env up` |
| **Service `env_file: [./runtime.env]`** | **Not a general source for fields like `image:`** | **Yes** | `RUNTIME_ONLY=1` |
| **Service `environment:`** | Its **values** can contain interpolated expressions | **Yes** | `APP_MODE: "${APP_MODE:-dev}"` |
| **Dockerfile `ENV`** | **Does not automatically feed interpolation input to Compose** | Can be runtime default in the image if not overridden | `ENV APP_MODE=dev` |
| **Service `build.args`** | Values can be interpolated by Compose | Passes values to Docker build per Dockerfile `ARG` contract | `VERSION: "${VERSION:-dev}"` |
| **`docker compose run -e NAME=value`** | Does not alter how Compose interpolated `image:`/`ports:` | Overrides environment of the **one-off container** | `docker compose run -e APP_MODE=test api` |

### Why Don't Shell Variables "Automatically Enter" the Container?

Suppose the shell has:

```bash
export SECRET_SOURCE=some-value
```

Just because a variable exists in the shell **does not mean** Docker automatically passes it into every container. Variables must be configured via `environment`, `env_file`, `docker compose run -e`, or another supported mechanism.

This is good for access scoping, though **it does not guarantee secrets will not leak**: if a Compose field references `${SECRET_SOURCE}`, the value can appear in the model or container creation APIs.

### `env_file:` and `environment:` Setting the Same Name

Example:

```yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

If `runtime.env` has `LOG_LEVEL=debug` but the Compose interpolation source for `LOG_LEVEL` is `warn`, the container receives `LOG_LEVEL=warn` from `environment:`.

Even if `environment.LOG_LEVEL` is an **empty string**, it can still override the same-named value in `env_file`.

When there are multiple files in `env_file`, a file listed later can override same-named values from earlier files; afterward, the service's `environment` is the direct configuration layer with higher priority. Some Compose versions also support options such as `required`/`format: raw` on the `env_file` attribute; this is specific runtime env-file behavior and version support should be checked if used.

### Distinguishing From Runtime Environment Precedence

Precedence of the **environment inside the container** is a **different** question from precedence of **sources used for Compose interpolation**. Runtime also involves `docker compose run -e`, `environment`, `env_file`, and image `ENV` defaults. Values interpolated from the shell/`.env` into `environment` are applied when Compose creates the container according to the resolved configuration.

Do not treat the interpolation source table in section 4 as an absolute precedence table for all runtime env sources, or vice versa.

## 11. YAML Syntax: Strings, Mapping Keys, Labels, and Ports

Compose interpolation applies to **YAML values**, not generally to **key names in a mapping**.

### Labels: To Interpolate Keys, Use the `KEY=VALUE` List Form

Mapping form example:

```yaml
services:
  api:
    labels:
      "${LABEL_PREFIX}.version": "${APP_VERSION}"
```

The value `${APP_VERSION}` can be interpolated, but the **key name** `${LABEL_PREFIX}.version` is not substituted the way you might expect. For attributes that support both mapping and `KEY=VALUE` list forms, use a list:

```yaml
services:
  api:
    labels:
      - "${LABEL_PREFIX:-org.example}.version=${APP_VERSION:-dev}"
```

Similarly, when dynamic environment variable names are needed, the list form `"${ENV_KEY}=value"` can be used, though **configuring dynamic environment variable names often reduces readability and control**; prefer fixed key names in production.

### Ports: Use Quotes So YAML Does Not Guess Types

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${HOST_PORT:-18080}:80"
```

Here `${HOST_PORT:-18080}` is interpolated by Compose before port mapping configuration is processed. Quotes keep the field as a proper port mapping string and prevent YAML parsers from misinterpreting expressions containing colons.

**Do not confuse an interpolation error with a port bind error.** If `HOST_PORT` is successfully substituted as 18080 but the port is already used by another process, Docker still reports an error when creating the container; that is a runtime/host port issue, not a `.env` parsing error.

### Paths: Interpolation Substitutes Strings, Does Not Guarantee Valid Paths

```yaml
services:
  api:
    build:
      context: "${SOURCE_DIR:-.}"
    volumes:
      - "${DATA_DIR:-./data}:/data"
```

Compose substitutes values first, then applies the path resolution rules of the corresponding field type. If `DATA_DIR` points to a non-existent directory or the wrong host/context, the command can still fail even if interpolation succeeds without error.

Distinguish between:

- `--env-file ./config/dev.env`: CLI paths are typically based on **PWD**.
- `env_file: ./runtime.env`: service environment file paths are resolved relative to the **location of the corresponding Compose file**.
- Paths such as `build.context` or relative bind sources: follow Compose/project rules and have specific merge/path-base rules when using multiple files.

**Do not assume all paths in Compose are relative to `PWD` or all relative to `--env-file`.**

## 12. Multiple Compose Files: Interpolation Happens Before Merging

A common deployment pattern:

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Later files can override/supplement parts of earlier files according to Compose merge rules. However, **interpolation happens per file before the model is merged**.

That means if `compose.yaml` has:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-base}"
```

and `compose.dev.yaml` has:

```yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose interpolates expressions from Compose CLI sources first, then merges the results. An environment value declared in `compose.dev.yaml` **does not automatically become a source for interpolating the image tag in `compose.yaml`**.

### Observe the Final Result Instead of Only Reading Individual Files

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
```

If you run Compose from a different location, or use `COMPOSE_FILE`, `--env-file`, and `--project-directory`, record the exact command invocation. That determines **which files** are read, **which interpolation sources** are used, and certain path rules.

For critical deployments, it is recommended to have a standardized build/config command in scripts/CI so operators do not accidentally change the file combination or override order.

## 13. Variables for Building: `build.args` Differs From `environment`

Compose can use interpolation sources to pass build arguments:

```yaml
services:
  api:
    build:
      context: .
      args:
        APP_VERSION: "${APP_VERSION:?APP_VERSION is required}"
    image: "example/api:${APP_VERSION}"
    environment:
      APP_MODE: "${APP_MODE:-production}"
```

Corresponding Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
ARG APP_VERSION
LABEL org.opencontainers.image.version="${APP_VERSION}"
CMD ["sh", "-c", "echo runtime app"]
```

Note there are **two interpolations at two different layers**:

1. Compose interpolates `${APP_VERSION}` in `build.args` and `image` using Compose CLI sources.
2. The Dockerfile declares `ARG APP_VERSION` so BuildKit/Docker builder receives the build-time parameter and substitutes its value inside the Dockerfile.
3. Dockerfile `ENV`, if present, sets runtime defaults inside the image; `ARG` does not automatically become a runtime env var.
4. `environment.APP_MODE` is runtime configuration and does not automatically change `ARG APP_VERSION`.

The same variable name can appear at both layers, but **they must be connected through explicit configuration**. Do not assume setting `ENV APP_VERSION=...` in a Dockerfile will make Compose aware of `APP_VERSION` when selecting the image name in the preceding step.

### Do Not Put Secrets Into `build.args` or Tags

Build arguments, labels, and image tags can appear in build metadata/logs/history and are not appropriate channels for passwords or tokens. If a build needs secrets, use BuildKit's secret mount mechanism with controlled CI permissions; if runtime needs secrets, use a secret manager/Compose secrets or the appropriate infrastructure.

## 14. Using `docker compose config` to Inspect What Compose Actually Reads

When authoring configuration, the most important command is usually:

```bash
docker compose config
```

This command reads Compose files, performs interpolation, and outputs the resolved model rather than starting the workload. It helps inspect images, ports, volumes, environments, networks, labels, and merged config before taking real action.

Useful variants on appropriate Docker Compose V2 versions:

```bash
# View the resolved model.
docker compose config

# View the value sources currently used for interpolation.
docker compose config --environment

# List only service names.
docker compose config --services

# Validate configuration without printing the entire model.
docker compose config --quiet

# View the model without interpolation to diagnose expressions.
docker compose config --no-interpolate
```

**Check the CLI version** if an option is unavailable in an older environment:

```bash
docker compose version
docker compose config --help
```

### `config --environment` Is Not Container `printenv`

`docker compose config --environment` reports the values Compose uses to **interpolate** files. The actual container receives an environment after applying `env_file`, `environment`, runtime overrides, and image defaults. The two sets of values can differ.

To verify the runtime process in a safe lab:

```bash
docker compose run --rm SERVICE env
```

**Warning:** `env` and `config` can print secrets. Do not run or publish them in production if they contain sensitive data. Use targeted inspection commands for non-sensitive values, or compare programmatically without printing secrets.

### Finding Which Variables Are Being Interpolated

Some Compose V2 versions have options like `config --variables` to list variables referenced by the model. If used, check `docker compose config --help` for your current version. Even with this option, still verify the resolved output and `:?` requirements.

## 15. Designing Dev, CI, and Production Environments Without "Silent Source Switching"

When a Compose model runs across multiple machines, deliberately choose a **configuration contract**:

| Environment | Typically appropriate interpolation sources | How to verify |
| --- | --- | --- |
| Laptop development | Local `.env` for non-sensitive values; deliberate shell overrides | `docker compose config --environment` |
| CI build/test | Explicit CI variables, pipeline-selected env files, or controlled generated config | Validate config and store non-secret build/release records |
| Staging | Managed environment files/secret stores; same reviewed Compose structure | Inspect tags/digests, ports, networks, and required variables |
| Production | Approved sources, immutable image references, and secret manager | Compare config against release manifest, restrict sensitive output/logs |

### Do Not Mix Development Defaults With Production

Example:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:-latest}"
```

If CI forgets `APP_TAG`, Compose may fall back to the `latest` tag, which can be overwritten. In release environments, it is better to use:

```yaml
services:
  api:
    image: "example/api:${APP_TAG:?APP_TAG is mandatory for releases}"
```

For tightly controlled deployments, reference images by a **verified digest**, not just by tag, and record the exact variable/version set to reproduce the deployment.

### Separate Non-Sensitive Configuration From Secrets

- Variables such as `APP_MODE`, `HOST_PORT`, and `IMAGE_TAG` can usually live in non-sensitive dotenv files.
- Database passwords, private keys, and tokens require appropriate secret stores/mounts, and must not be committed to repositories or printed in `docker compose config`.
- If CI supplies variables from a secret store into the shell, those values can still be interpolated by Compose and appear in the rendered config if YAML references them. **A secure source does not guarantee secure output.**
- Separate paths for build args and runtime credentials; do not use `ARG` as a channel for secrets.

### Pin Tool Versions When Reproducibility Is Required

Compose syntax, multi-flag `--env-file` support, `env_file` options, and normalization behavior can change across versions. If a pipeline requires stable configuration output, record the Docker Compose version, command invocation, execution directory, `-f`/`--env-file` lists, and non-sensitive input values.

## 16. Troubleshooting: Same Compose File, Different Results

```mermaid
flowchart TD
    A["Compose uses wrong APP_TAG / PORT / ENV"] --> B["docker compose config --environment"]
    B --> C{"Does variable have a shell value?"}
    C -->|"Yes"| D["Check overrides from terminal/CI"]
    C -->|"No"| E["Check PWD, project directory, --env-file"]
    D --> F["docker compose config"]
    E --> F
    F --> G{"Is the model correct?"}
    G -->|"No"| H["Check :- vs -, :? vs ?, $$, -f merge"]
    G -->|"Yes"| I{"Is container runtime still wrong?"}
    I -->|"Yes"| J["env_file, environment, Dockerfile ENV, run -e"]
    I -->|"No"| K["Check image/port/path and application"]
```

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Compose warns variable is not set | Variable missing from shell, `.env`/`--env-file`, or typo in name | Check `config --environment`, use `:?` for required values |
| `.env` edited but model unchanged | Same-named shell variable wins, or a different file is being read | Check shell environment, `PWD`, `COMPOSE_FILE`, `--env-file` |
| `APP_TAG=` remains empty | Using `${APP_TAG-default}` instead of `:-` | Choose operator matching unset/empty semantics |
| `${APP_MODE:?}` errors despite `runtime.env` | Service `env_file:` is not a general interpolation source | Put variable in a Compose interpolation source or redesign |
| `docker compose config` is right, but container process lacks variable | `.env` only interpolates; no `environment`/`env_file` passes it to runtime | Add appropriate runtime configuration |
| Container sees value from `env_file`, but `image` model unchanged | Two different phases | Use shell/`--env-file` for `image`; `env_file` for runtime |
| Value in `runtime.env` is overridden | Service `environment` sets the same name | Check resolved model and runtime precedence |
| `command` prints empty despite `environment` having the variable | Compose interpolated `$VAR` too early | Use `$$VAR` to pass literal `$VAR` to container shell |
| Changing YAML quotes still results in Compose interpolation | YAML quotes do not disable interpolation | Use `$$`; note difference from `.env` single quotes |
| Label key still has literal `${PREFIX}` | Interpolation does not apply to mapping keys like values | Use list syntax `"${PREFIX}.key=value"` |
| Port config wrong though `.env` is right | Shell override, quote syntax, file order, or port already in use | `config`, check host processes/ports |
| `--env-file` file not found | Relative path resolved from PWD or wrong filename | Use correct path, check command working directory |
| Values change when running from another directory | PWD `.env` and project dir differ | Standardize working directory and invocation |
| Running `-f compose.yaml -f override.yaml` gives unexpected result | Per-file interpolation **before merge**, unexpected override order | Check both files and post-merge model |
| Dockerfile has `ENV` yet Compose warns variable is missing | Image ENV is not a Compose interpolation source | Configure variable separately for Compose CLI |
| CI uses wrong image tag though laptop works | CI shell variables/`--env-file` differ from dev | Log non-sensitive metadata and compare final config |
| Secret appears in `docker compose config` | Secret passed via `environment`/interpolation | Switch to proper secret mechanism; restrict logs and access |

### Short Investigation Workflow

```bash
# Check version and model.
docker compose version
docker compose config --environment
docker compose config

# If using multiple files or explicit env files:
docker compose -f compose.yaml -f compose.dev.yaml \
  --env-file ./dev.env config
```

If a variable **interpolates correctly in the model** yet the application does not receive it, stop endlessly editing `.env`. Instead check `environment`, `env_file`, one-off overrides, Dockerfile `ENV`, and the running process itself.

## 17. Common Misconceptions

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "`.env` automatically puts every variable into the container." | **False** | `.env` is primarily a Compose interpolation source |
| "`env_file:` automatically determines variables used in `image:${TAG}`." | **False** | Service env files are for runtime, not a general parse-time source |
| "The shell environment can override `.env` during interpolation." | **True** | Shell has higher precedence in typical CLI usage |
| "When using `--env-file`, Compose always merges the default `.env` as well." | **False** | To layer explicitly, specify all desired files |
| "`${VAR:-x}` and `${VAR-x}` behave identically when VAR is empty." | **False** | `:-` applies fallback for empty; `-` preserves empty |
| "`${VAR:?msg}` only errors when VAR is unset, not when empty." | **False** | `:?` errors on unset or empty |
| "`$$VAR` defers variable substitution to the shell inside the container." | **True when handled by a shell** | Compose keeps literal `$VAR`; no shell exists automatically in exec-form commands |
| "Single quotes in YAML always disable interpolation." | **False** | YAML quotes are not Compose's escaping mechanism |
| "Single quotes in `.env` keep `${VAR}` literal." | **True** | Dotenv parsing rules handle quotes separately |
| "Compose interpolates all keys and values in a mapping." | **False** | Usually interpolates values; keys require appropriate list syntax |
| "Multiple Compose files are merged first and interpolated afterward." | **False** | Interpolation is applied per file before merging |
| "Dockerfile `ARG` automatically creates shell variables for Compose CLI." | **False** | Build and Compose layers have separate scopes |
| "`docker compose config --environment` is the container's `env`." | **False** | It shows Compose's interpolation sources |
| "Printing `docker compose config` to CI logs is always safe." | **False** | It can expose sensitive values |
| "Project name depends solely on the folder containing the Compose file." | **False** | `COMPOSE_PROJECT_NAME`, top-level `name`, and flags can affect it |
| "A syntactically valid Compose file guarantees runtime works properly." | **False** | Images, ports, host paths, dependencies, credentials, and app behavior also matter |

## 18. Self-Check Questions and Exercises

**Exercise 1 – Precedence.** `.env` has `APP_TAG=dev`. The CI shell has `APP_TAG=release`. With `image: "example/api:${APP_TAG}"`, which tag does Compose pick? Which commands verify the result without running a container?

**Exercise 2 – Empty values.** `LOG_LEVEL=` in `.env`. Compare `${LOG_LEVEL-info}` and `${LOG_LEVEL:-info}`. Which yields an empty string, and which yields `info`?

**Exercise 3 – Required variables.** You want to fail fast if `APP_MODE` is unset **or empty**. Should you use `${APP_MODE?error}` or `${APP_MODE:?error}`? Why?

**Exercise 4 – Two dotenv files.** `.env` has `TAG=base`, `staging.env` has `TAG=rc1`. You run `docker compose --env-file ./.env --env-file ./staging.env config` and the shell does not set TAG. Which result is chosen? What if the shell sets `TAG=hotfix`?

**Exercise 5 – Runtime vs. interpolation.** `runtime.env` has `TAG=prod` and the service declares `env_file: ./runtime.env`. Yet `image: "example/api:${TAG:-dev}"` chooses `dev`. Why?

**Exercise 6 – Escaping dollar signs.** `environment.MESSAGE=hello`, yet `command: ["sh","-c","echo $MESSAGE"]` prints empty if the shell running Compose lacks MESSAGE. Fix the command so the shell **inside the container** reads the runtime variable.

**Exercise 7 – Quotes.** Why can `APP='${OTHER}'` in `.env` stay literal, while `'${OTHER}'` in Compose YAML is still interpolated?

**Exercise 8 – Mapping keys.** You need a label with a key name based on `LABEL_PREFIX`. Why does writing the mapping key `"${LABEL_PREFIX}.version"` not work as intended? Rewrite it in list form.

**Exercise 9 – Multiple Compose files.** The base file has `image: "example/api:${TAG:-stable}"`, and the override file has `environment.TAG: "nightly"`. If TAG is not in any interpolation source, does the image become `nightly`? Explain the order of interpolation and merging.

**Exercise 10 – Paths.** You run Compose from `workspace`, `compose.yaml` is in `workspace/app`, and you pass `--env-file ./config/test.env`. Where is that env file path resolved relative to? What about `env_file: ./runtime.env` inside the service?

**Exercise 11 – Security.** In CI, `DB_PASSWORD` comes from a secret store, and Compose interpolates it into `environment`. Why should you not print full `docker compose config` output to public logs? What is a better approach to handling secrets?

**Exercise 12 – Reproducibility.** Two engineers use the same git commit, yet `docker compose config` gives two different image tags. Name at least five factors to compare before concluding the Compose file is broken.

### Reference Answers

1. `release` because shell priority is higher than `.env`. Use `docker compose config` and `config --environment` to inspect.
2. `${LOG_LEVEL-info}` keeps an empty string; `${LOG_LEVEL:-info}` yields `info`.
3. `${APP_MODE:?error}` because it checks both unset and empty; `?` only checks unset.
4. `rc1` because the later file overrides the earlier one; shell `hotfix` still wins if set.
5. `env_file:` is the service's runtime environment, not a general source for image interpolation. Shell/`.env`/CLI `--env-file` is needed for `TAG`.
6. `command: ["sh","-c","echo $$MESSAGE"]` so Compose keeps literal `$MESSAGE` for the shell inside the container.
7. Because dotenv single quotes have their own literal rule; YAML single quotes do not disable Compose interpolation.
8. Use `labels: ["${LABEL_PREFIX}.version=value"]` so the entire entry is a **value** interpolated by Compose.
9. No. The base file interpolates to `stable` before merging; the override file's `environment` is runtime configuration and does not supply parse-time TAG.
10. CLI `--env-file` is relative to the PWD where it is run; service `env_file` is resolved relative to the associated Compose file per Compose rules.
11. The config model can display the password; use secrets/runtime secret mounts or a managed secret store, and restrict logs and access.
12. Shell env, `PWD`, project directory, `COMPOSE_FILE`, `--env-file`, `-f` order, Compose version, CI variables, quoting/empty fallback, and exact command invocation.

## References

- [Docker Docs – Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): interpolation syntax, value sources, and using `.env`/`--env-file`.
- [Docker Docs – Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): **runtime** container environment variable precedence.
- [Docker Docs – Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): service `environment` and `env_file`.
- [Docker Compose Specification – Interpolation](https://docs.docker.com/reference/compose-file/interpolation/): `:-`/`-`/`:?`/`?`/`:+`/`+` expressions, keys/values, and ordering relative to merge.
- [Docker Docs – Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): combining files and path rules.
- [Docker CLI – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): viewing the resolved model and configuration diagnostics.

## Conclusion

**Docker Compose variable interpolation occurs when the Compose CLI reads configuration, not when processes start inside containers.** The shell environment, default `.env`, and `--env-file` supply values for `${VAR}` according to precedence and file-selection rules. The operators `:-`, `-`, `:?`, `?`, `:+`, and `+` control behavior when variables are unset or empty; `$$` preserves a literal dollar sign for the next processing stage.

Do not confuse interpolation sources with `env_file:`, `environment:`, Dockerfile `ARG`/`ENV`, or shell commands inside containers. Each mechanism has its own timing and scope. When working with multiple Compose files, multiple environments, or build/runtime-related values, use `docker compose config` and `docker compose config --environment` to inspect the **final model before running**, while avoiding printing secrets.

When configuration contracts are clearly defined and inputs are explicitly selected, the same Compose file can be reused across dev, CI, and production without relying on hidden values that are hard to trace. That is the foundation of packaging and delivering Docker applications consistently, safely, and operably.
