# Declaring Default Values and Requiring Mandatory Variables

## Lesson Objectives

In the **Configuration Interpolation** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a single `compose.yaml` file is often reused across multiple development and integration-testing environments. Values such as image tags, host ports, instance names, or logging modes should not have to be edited directly in YAML on every run. Docker Compose supports **variable interpolation** to fill in those values before creating containers.

However, not every variable should have a fallback value. A test port can safely use a default, whereas a required identifier or critical path, if missing, can cause the stack to run with the wrong configuration. Compose supports two special operator groups:

- **Default values:** `${VAR:-default}` or `${VAR-default}`.
- **Required variables:** `${VAR:?message}` or `${VAR?message}`.

The most important distinction is between an **unset variable** and a **set-but-empty variable**.

After this lesson, you will be able to choose the right operator, predict outcomes in each scenario, understand interpolation value sources from the shell and `.env` files, use `docker compose config` to verify configuration, and avoid confusing variable interpolation with passing environment variables to applications inside containers.

## 1. Where Does Interpolation Happen in the Compose Lifecycle?

A Compose file may contain:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
~~~

If neither `NGINX_TAG` nor `WEB_PORT` is set, Compose interprets the corresponding section as:

~~~yaml
services:
  web:
    image: "nginx:alpine"
    ports:
      - "127.0.0.1:18089:80"
~~~

Interpolation runs when Compose **reads and builds the configuration model**, before creating containers. It is not Nginx reading `NGINX_TAG` or `WEB_PORT` from the environment inside the container.

~~~mermaid
flowchart TD
    A["compose.yaml<br/>image: nginx:${NGINX_TAG:-alpine}"] --> C["Docker Compose interpolates"]
    B["Shell / --env-file / .env<br/>input values"] --> C
    C --> D["Post-interpolation model<br/>image: nginx:alpine"]
    D --> E["Docker Engine creates containers"]
    E --> F["Application runs with provided config"]
~~~

The most important inspection command:

~~~bash
docker compose config
~~~

This command prints the resolved Compose model (including interpolation and normalization). When multiple files are present, `docker compose config` also merges configurations according to the active `-f` options. **You do not need to run `up`** to know what values default expressions resolved to.

## 2. Basic Interpolation Syntax

Compose accepts `$VAR` and `${VAR}` in YAML values that support interpolation. When defaults or required checks are needed, use **curly braces** to clearly delimit the variable name and operator.

| Syntax | Meaning |
| --- | --- |
| `${VAR}` | Uses `VAR` value; if undefined, Compose typically warns and substitutes an empty string |
| `${VAR:-default}` | Uses `default` if the variable is **unset or empty** |
| `${VAR-default}` | Uses `default` only if the variable is **unset**; if set to empty, preserves empty |
| `${VAR:?message}` | **Fails with an error and stops processing** if the variable is **unset or empty** |
| `${VAR?message}` | **Fails with an error and stops processing** only if the variable is **unset** |
| `${VAR:+replacement}` | Uses `replacement` if the variable is **set and non-empty**, otherwise returns an empty string |
| `${VAR+replacement}` | Uses `replacement` if the variable is **set**, including empty; returns empty string if unset |

The `:+` and `+` operators are listed for completeness, though the focus of this lesson is **defaults (`:-`, `-`)** and **required checks (`:?`, `?`)**.

### Result Table for Unset, Empty, and Populated States

Suppose the default value is `guest` and the error message is `required`.

| State of `USER_NAME` | `${USER_NAME:-guest}` | `${USER_NAME-guest}` | `${USER_NAME:?required}` | `${USER_NAME?required}` |
| --- | --- | --- | --- | --- |
| **Unset**: does not exist | `guest` | `guest` | **Error** | **Error** |
| **Set but empty**: `USER_NAME=` | `guest` | Empty string | **Error** | Empty string |
| **Set and non-empty**: `USER_NAME=alice` | `alice` | `alice` | `alice` | `alice` |

**Memory tip:** the colon `:` makes the operator treat an **empty string** the same as an **unset variable**. Without a colon, it only checks whether the variable exists.

## 3. Default Values: Choose `:-` or `-`?

### 3.1. `${VAR:-default}` — Common for Optional Settings

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

If no values are provided:

- `NGINX_TAG` gets `alpine`;
- `WEB_PORT` gets `18089`;
- `LOG_LEVEL` gets `info`.

If `WEB_PORT=` (empty) is set, `${WEB_PORT:-18089}` **still uses 18089**. This behavior usually makes sense for dev ports or options with safe defaults.

Set defaults of the **right type and with sensible meaning** for each field. For instance, if an empty host port causes Compose to generate an invalid port expression, the resulting error will be harder to diagnose than having a clear fallback. If an identifier or path has no valid fallback, use a required operator.

### 3.2. `${VAR-default}` — When Empty Must Be Distinguished from Unset

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      DISPLAY_BANNER: "${DISPLAY_BANNER-Welcome}"
~~~

Outcomes:

- `DISPLAY_BANNER` unset → `Welcome`.
- `DISPLAY_BANNER=` → empty string (intentionally disables the banner).
- `DISPLAY_BANNER=Hello` → `Hello`.

Choose the **colon-free** form when an empty string carries **distinct domain meaning**, such as allowing a message to be disabled or leaving an optional prefix blank. Of course, placing a variable in `environment:` only passes it to the container; the application must actually read that variable for any behavior to change.

### 3.3. Nesting Defaults Is Supported

Compose supports certain nested expressions:

~~~yaml
services:
  app:
    image: "example/app:${IMAGE_TAG:-${DEFAULT_TAG:-dev}}"
~~~

Interpretation:

1. If `IMAGE_TAG` has a non-empty value, use it.
2. If `IMAGE_TAG` is missing or empty, check `DEFAULT_TAG`.
3. If `DEFAULT_TAG` is also missing or empty, use `dev`.

Use nesting sparingly; too many levels make files hard to read and sources hard to trace. Compose **does not** support all Bash parameter expansions, such as string substitutions like `${VAR/foo/bar}`. Do not copy complex shell syntax directly into `compose.yaml`.

## 4. Required Variables: Choose `:?` or `?`?

Default values fit when a missing variable is harmless. For environment identifiers, release names, or explicitly required settings, **fail fast** before creating containers.

### 4.1. `${VAR:?message}` — Requires a Non-Empty Value

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID must be set and non-empty}"
~~~

If `INSTANCE_ID` is missing **or** empty, even:

~~~bash
docker compose config --quiet
~~~

will fail with a message along the lines of `INSTANCE_ID must be set and non-empty`. Compose does not need to create containers to catch this error.

This is a good default choice for **truly mandatory** values, such as:

- `INSTANCE_ID` to distinguish replicas in integration testing.
- `RELEASE_ID` when a pipeline needs exact release traceability.
- `PUBLIC_HOST` when running with a hostname that must never be blank.

Do not put secrets inside **error messages**. A message like `Set API_TOKEN securely` is clear enough without printing the token value.

### 4.2. `${VAR?message}` — Requires Declaration, Allows Empty

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      OPTIONAL_PREFIX: "${OPTIONAL_PREFIX?Declare OPTIONAL_PREFIX, empty is allowed}"
~~~

If `OPTIONAL_PREFIX` is unset, Compose reports an error. Once `OPTIONAL_PREFIX=` is declared, however, the expression **succeeds** and yields an empty string.

This style fits when the user **must actively confirm an option**, yet empty remains a valid value. Do not use `?` instead of `:?` when the application strictly requires a non-empty value, such as a mandatory server address or an ID used to partition resources.

### 4.3. Comparing Four Cases in a Real Environment

Suppose the shell has no `DEMO_VAR`, and the specified file contains the corresponding line:

~~~dotenv
# Case A: omit DEMO_VAR completely -> unset

# Case B: include this line -> set but empty
DEMO_VAR=

# Case C: include this line -> set and non-empty
DEMO_VAR=release-42
~~~

Do not put **all three cases** into the same file; use separate files or edit one at a time. Then run `docker compose --env-file ... config` to observe results matching the table in section 2.

**Note on other sources:** if the variable already exists in your **shell**, it can override the value from `--env-file`. When verifying unset or empty states, confirm `DEMO_VAR` is not exported in your terminal.

## 5. Interpolation Variable Sources and Precedence Order

Compose can read variables from multiple sources. Per current Docker Compose documentation, sources generally take precedence as follows:

1. **Shell environment variables** invoking `docker compose`.
2. Files passed with `--env-file`, if any. When **multiple** `--env-file` files are passed, a **later** file can override values from an earlier file.
3. Without `--env-file`, Compose uses the default `.env` file based on the project/working directory context determined by the CLI.

Beyond these common cases, Compose has rules handling `COMPOSE_FILE` and project directories when `.env` changes the Compose file location. For complex projects, specify `-f` and `--env-file` explicitly and verify the final result rather than relying on assumptions about the current directory.

Example:

~~~dotenv
# .env.dev
WEB_PORT=18089
LOG_LEVEL=debug
INSTANCE_ID=dev-one
~~~

~~~bash
docker compose --env-file .env.dev config
~~~

If the shell already has `WEB_PORT=19000`, the interpolated value can be `19000` even though `.env.dev` states `18089`, because **the shell takes precedence over files**.

### Inspecting Variable Sources with the CLI

~~~bash
# Print variables Compose uses for interpolation.
docker compose --env-file .env.dev config --environment

# List variables in the model and declared defaults.
docker compose --env-file .env.dev config --variables

# Validate configuration; print nothing on success.
docker compose --env-file .env.dev config --quiet

# Inspect interpolated values in the model.
docker compose --env-file .env.dev config
~~~

`config --environment` and `config` can print substituted sensitive values. **Do not paste raw output into public issues, public CI logs, or access-uncontrolled chats** if the project holds credentials in variable sources.

### `--env-file` vs. `env_file:`

| Setting | What is it for? | Example |
| --- | --- | --- |
| `docker compose --env-file .env.dev ...` | Supplies values **for Compose interpolation** | `${WEB_PORT:-18089}` |
| Default `.env` file | Variable source for Compose, usually placed near the project | `IMAGE_TAG=alpine` |
| `services.web.env_file: ./web.env` | Loads variables from the file into the `web` service's **container environment** | `APP_MODE=dev` |
| `services.web.environment:` | Assigns specific environment variables to the container | `APP_MODE: "${APP_MODE:-dev}"` |

A variable present only in `.env` **does not automatically appear in the container environment**. It enters the container only when referenced in `environment:`, configured via service-level `env_file:` (or an equivalent injection mechanism).

Conversely, service-level `env_file:` is not the general way to define variables for interpolating other fields such as `image:` and `ports:`. Do not habitually substitute `env_file:` for `--env-file`.

## 6. YAML Syntax, Quotes, and the `$` Character

Compose interpolates **unquoted or double-quoted YAML values**. Single quotes in YAML are used when you need a literal string that Compose will not interpolate like a normal value.

~~~yaml
services:
  demo:
    image: alpine:3.21
    environment:
      VALUE_A: "${NAME:-alice}"
      VALUE_B: ${NAME:-alice}
      VALUE_C: '${NAME:-alice}'
~~~

When `NAME` is missing, `VALUE_A` and `VALUE_B` usually become `alice`; `VALUE_C` keeps the `$`-containing string as written literally. In `.env` files, **single-quoted values** are also kept literal under Compose's `.env` parsing rules.

Expressions with `$` also appear in shell commands running **inside containers**. If you want the **container shell** to evaluate a variable at runtime, use `$$` in Compose YAML to prevent Compose from interpolating prematurely:

~~~yaml
services:
  demo:
    image: alpine:3.21
    environment:
      RUNTIME_VALUE: "hello-inside-container"
    command: ["sh", "-c", "echo $$RUNTIME_VALUE"]
~~~

Here Compose converts `$$` into a `$` character for the executed command. The shell inside the container reads `RUNTIME_VALUE` and prints `hello-inside-container`.

**Another limitation:** Compose interpolation applies to **values**, not automatically to **YAML keys**. For fields with arbitrary keys such as `labels` or `environment`, when key-name interpolation is needed, `KEY=VALUE` list syntax can be more suitable than a mapping:

~~~yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-app.role}=web"
~~~

Avoid using variables to replace structural field names such as `services`, `image`, or `volumes`; those fields are fixed parts of the Compose Specification.

### Interpolation and Multiple Compose Files

When using `-f compose.yaml -f compose.override.yaml`, Compose performs interpolation **on each file individually before merging** the model. Therefore, setting a default value in one expression of the base file does not necessarily affect expressions in the override file. Use `docker compose -f ... -f ... config` to view the final result and inspect all variables thoroughly.

## 7. Hands-On: Defaults and Required Variables for an Nginx–Redis Stack

This hands-on lab builds a stack with `web` (Nginx) and `cache` (Redis). The goal is to observe three configuration patterns:

- `WEB_PORT`, `NGINX_TAG`, `REDIS_TAG`, and `APP_ENV` have **default values**.
- `INSTANCE_ID` is a **required non-empty variable**.
- `DISPLAY_BANNER` is an **allow-empty** variable, using `-` to distinguish empty from unset.

The `cache` service includes a healthcheck and a named volume to illustrate how interpolated values work in a multi-container stack. Nginx only receives environment variables for observation; the default Nginx image **does not automatically change its UI** based on `DISPLAY_BANNER`.

**Prerequisites:** Docker Engine/Desktop and Docker Compose installed; able to pull images, host port `18089` available. Use a dedicated practice directory. Testing operators with `docker compose config` **does not require Docker Engine to be running**, though the `up` and `exec` steps do.

### Step 1: Create `compose.yaml`

~~~yaml
name: "${PROJECT_NAME:-variable-interpolation-lab}"

services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID is required and cannot be empty}"
      APP_ENV: "${APP_ENV:-development}"
      DISPLAY_BANNER: "${DISPLAY_BANNER-Welcome}"
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: "redis:${REDIS_TAG:-7-alpine}"
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Meaning of the expressions:

| Field | Declaration | If variable unset | If variable empty |
| --- | --- | --- | --- |
| `name` | `${PROJECT_NAME:-variable-interpolation-lab}` | Uses default name | Uses default name |
| Web image | `nginx:${NGINX_TAG:-alpine}` | `nginx:alpine` | `nginx:alpine` |
| Host port | `${WEB_PORT:-18089}` | `18089` | `18089` |
| Redis image | `redis:${REDIS_TAG:-7-alpine}` | `redis:7-alpine` | `redis:7-alpine` |
| `APP_ENV` | `${APP_ENV:-development}` | `development` | `development` |
| `DISPLAY_BANNER` | `${DISPLAY_BANNER-Welcome}` | `Welcome` | Empty string |
| `INSTANCE_ID` | `${INSTANCE_ID:?error}` | **Error** | **Error** |

Variables like `NGINX_TAG` and `WEB_PORT` only affect **Compose configuration**. Variables under `environment:` are passed into the container, though how they are used depends on the application.

### Step 2: Test the Missing Required Variable Case

Create `.env.missing`:

~~~dotenv
WEB_PORT=18089
APP_ENV=development
# INSTANCE_ID is not set
~~~

Run:

~~~bash
docker compose --env-file .env.missing config --quiet
~~~

Expected result: **error due to missing `INSTANCE_ID`**. Compose creates no containers just from checking `config`.

To test the missing-variable state, make sure your shell **does not already have `INSTANCE_ID` set**. If the shell has `INSTANCE_ID` exported, Compose may prioritize it even though `.env.missing` omits that variable.

Test the **set-but-empty** case with `.env.empty`:

~~~dotenv
INSTANCE_ID=
DISPLAY_BANNER=
~~~

~~~bash
docker compose --env-file .env.empty config --quiet
~~~

This still errors because `${INSTANCE_ID:?...}` rejects empty values. If you change it in YAML to `${INSTANCE_ID?INSTANCE_ID must be declared}`, this `.env.empty` case **will pass the required-variable check**, because `?` permits an empty string. After experimenting, **restore `:?`** for `INSTANCE_ID` to avoid an unintended blank ID.

### Step 3: Provide the Required Variable and Inspect Defaults

Create `.env.dev`:

~~~dotenv
INSTANCE_ID=dev-a
DISPLAY_BANNER=
APP_ENV=development
# WEB_PORT, NGINX_TAG, REDIS_TAG omitted to use defaults
~~~

~~~bash
docker compose --env-file .env.dev config --quiet
docker compose --env-file .env.dev config
docker compose --env-file .env.dev config --services
~~~

Now `config` should succeed. Inspect the interpolated configuration and verify:

- Project name is `variable-interpolation-lab`, unless the shell sets `PROJECT_NAME`.
- Service `web` uses `nginx:alpine` and publishes host port `18089`.
- Service `cache` uses `redis:7-alpine` with a healthcheck.
- `INSTANCE_ID` is `dev-a`, `APP_ENV` is `development`.
- `DISPLAY_BANNER` is an **empty string**; `DISPLAY_BANNER-Welcome` keeps empty because the variable was declared.

If your machine has same-named variables in the shell, results may differ from expected due to precedence. Check `docker compose --env-file .env.dev config --environment` to find the source, while avoiding sharing output if the project contains secrets.

### Step 4: Switch to Another Environment Without Editing Compose YAML

Create `.env.test`:

~~~dotenv
INSTANCE_ID=test-b
WEB_PORT=18090
NGINX_TAG=alpine
REDIS_TAG=7-alpine
APP_ENV=test
DISPLAY_BANNER=Integration-Test
~~~

Compare:

~~~bash
docker compose --env-file .env.dev config
docker compose --env-file .env.test config
~~~

The same YAML produces different host ports and `INSTANCE_ID`/`APP_ENV` values for `web`. Both files share the **default project name** if `PROJECT_NAME` is not changed; therefore, **do not use them to run two stacks simultaneously** without changing the project name. To run multiple instances concurrently, you must separate both the project identifier and host port, e.g., via `docker compose -p lab_dev ...` and `-p lab_test ...`.

### Step 5: Start One Stack and Inspect Container Values

Using `.env.dev`:

~~~bash
docker compose --env-file .env.dev up -d
docker compose --env-file .env.dev ps
docker compose --env-file .env.dev exec web printenv INSTANCE_ID
docker compose --env-file .env.dev exec web printenv APP_ENV
docker compose --env-file .env.dev exec cache redis-cli PING
~~~

Expected results:

- The `web` container receives `INSTANCE_ID=dev-a`, `APP_ENV=development`.
- Redis returns `PONG`; Compose starts `web` once `cache` reaches the healthy state.
- Visiting `http://localhost:18089` displays the default Nginx page (on the published host port).

Because Nginx has no custom code reading `DISPLAY_BANNER`, the web page **does not display that message** even though the variable appears in the container environment. This illustrates the difference between **configuration interpolation**, **passing variables into a container**, and **application usage of variables**.

### Step 6: Clean Up the Stack and Note Volume Behavior

~~~bash
docker compose --env-file .env.dev down
~~~

`down` removes the project's containers and networks, while **preserving** the Redis named volume by default. If you are only practicing and are certain you no longer need the data:

~~~bash
docker compose --env-file .env.dev down -v
~~~

`-v` can delete named volumes and the data inside them. Do not use this option in environments with databases that must be preserved.

## 8. Choosing Operators by Requirement

| Need | Recommended syntax | Example | Why |
| --- | --- | --- | --- |
| Dev port with default | `:-` | `${WEB_PORT:-18089}` | Missing or empty both resolve to a valid value |
| Dev image tag with default | `:-` | `${NGINX_TAG:-alpine}` | Avoids invalid image references like `nginx:` |
| Optional application mode | `:-` | `${APP_ENV:-development}` | Prevents unintended blank values |
| Optional string allowed to be intentionally blank | `-` | `${DISPLAY_BANNER-Welcome}` | Distinguishes "unconfigured" from "explicitly empty" |
| Mandatory instance identifier | `:?` | `${INSTANCE_ID:?Set INSTANCE_ID}` | Fails fast when unset or empty |
| Mandatory release name | `:?` | `${RELEASE_ID:?RELEASE_ID required}` | Prevents accidentally running a build without an identifier |
| Key required to be declared, empty allowed | `?` | `${OPTIONAL_PREFIX?Declare OPTIONAL_PREFIX}` | Empty is an intentional choice |
| Replacement value only when variable is present | `:+` or `+` | `${FEATURE:+enabled}` | Expresses conditional behavior from variable presence |

Do not add defaults "for convenience" on variables **that must be supplied by the deployer**. Conversely, making every dev port, tag, and log level mandatory makes configurations cumbersome without meaningfully improving safety. The goal is: **missing required variables fail clearly**, while valid optional settings have predictable defaults.

## 9. Common Errors and How to Fix Them

| Symptom | Common cause | How to check / fix |
| --- | --- | --- |
| `required variable ... is missing a value` right on `config` | Variable using `:?` is unset or empty | Supply value via shell or `--env-file`; double-check variable name |
| `?` does not error even though setting is empty | `?` only checks unset | Use `:?` if empty values must not be allowed |
| `${VAR-default}` yields empty string instead of default | `VAR` was explicitly set to empty | Use `:-` if empty should also fall back |
| Warning about unset variable and image becomes `nginx:` | Used `${TAG}` with no default, Compose substituted empty | Use `${TAG:-alpine}` or `${TAG:?Provide tag}` |
| Values from `.env.dev` are ignored | Shell has a higher-priority variable with the same name | Run `config --environment`; inspect shell variables |
| `--env-file .env.dev` reports file not found | Wrong path or running from wrong directory | Check file path relative to execution directory |
| Value exists in `.env` but container doesn't see it | `.env` serves interpolation, does not inject all variables into containers | Add `environment:` or `env_file:` on the service |
| Container has variable but app still uses old value | App doesn't read the variable or container wasn't recreated | Inspect app code/config; run `up -d` after editing Compose |
| `$` in `command` is substituted before entering container | Compose interpolated instead of the container shell | Use `$$` to preserve the dollar sign until runtime |
| `config` succeeds but `up` fails with port occupied | Valid interpolation does not prove the host port is free | Change `WEB_PORT`, check what process uses the port on host |
| Same variable appears in multiple env files | File order and shell precedence differ from expectations | Pass `--env-file` explicitly and inspect `config --environment` |
| CI log exposes secret value in `config` | Secret was placed into model/variables and printed | Suppress output, never print sensitive data, use appropriate Compose secrets |

## 10. Self-Check Exercises

**Question 1.** `WEB_PORT` does not exist. What are the results of `${WEB_PORT:-18089}` and `${WEB_PORT-18089}`?  
**Answer:** Both return `18089` because the variable is unset.

**Question 2.** `WEB_PORT` is set to an empty string. Do the two expressions above still match?  
**Answer:** No. `:-` uses `18089`, while `-` returns an empty string.

**Question 3.** `RELEASE_ID=` (empty). How do `${RELEASE_ID:?Set RELEASE_ID}` and `${RELEASE_ID?Set RELEASE_ID}` differ?  
**Answer:** `:?` fails with an error, while `?` allows an empty string.

**Question 4.** If the shell has `WEB_PORT=19000` and `.env.dev` has `WEB_PORT=18089`, which port does Compose use?  
**Answer:** Usually `19000` because shell variables take precedence over files; confirm with `docker compose --env-file .env.dev config`.

**Question 5.** `CACHE_HOST=cache` is in `.env`. Does it automatically appear inside the `web` container?  
**Answer:** No. Being in an interpolation source is not enough; `environment:` or `env_file:` on the service is needed to pass it into the container.

**Question 6.** Why run `docker compose config --quiet` before `up` when using `:?`?  
**Answer:** It detects invalid or missing required variables right at configuration parsing, before creating containers/networks/volumes.

**Question 7.** In `command: ["sh", "-c", "echo $$RUNTIME_VALUE"]`, what expands `RUNTIME_VALUE`?  
**Answer:** The shell inside the container after Compose turns `$$` into `$`.

**Question 8.** If `DISPLAY_BANNER=` is empty and `${DISPLAY_BANNER-Welcome}` evaluates to an empty string, is that a Compose bug?  
**Answer:** No. That is the intended behavior of the `-` operator; use `:-` if empty should also fall back to the default.

**Key takeaway:** `:-` and `:?` check for **unset or empty**; `-` and `?` check only for **unset**. Always verify the interpolated configuration before running a stack and clearly separate Compose variable sources from the environment actually passed to containers.

## References

- Docker Docs — [Interpolation in the Compose Specification](https://docs.docker.com/reference/compose-file/interpolation/): syntax for `${VAR:-default}`, `${VAR-default}`, `${VAR:?error}`, `${VAR?error}`, `$$`, and interpolation scope.
- Docker Docs — [Set, use and manage variables with interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): interpolation sources, `--env-file`, `.env`, and verification.
- Docker Docs — [Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): differences between `environment:`, `env_file:`, and interpolation.
- Docker Docs — [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): precedence order of environment variables passed into containers, distinct from Compose interpolation sources.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--environment`, `--variables`, `--quiet`, printing the post-interpolation model.
- Docker Docs — [Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/): environment separation, secret control, and predictable configuration.
