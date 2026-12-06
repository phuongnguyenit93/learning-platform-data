# Distinguishing Unset Variables from Set-but-Empty Variables

## 1. Two Easily Confused States in Docker Compose

In **DEVOPS_DOCKER_COMPOSE**, operators often use variables to reuse a single Compose file across developer machines, integration-test jobs, and deployment hosts. These variables can select ports, image names, run modes, volume paths, or service connection parameters. However, an **unset** variable is different from a variable that is **set to an empty string**.

Consider three cases for the variable `APP_MODE`:

| State | Example input source | Meaning |
| --- | --- | --- |
| **Unset** | No `APP_MODE` line in the env file and no corresponding variable in the shell | No value has been provided |
| **Set, empty** | `APP_MODE=` or `APP_MODE=""` in the environment file | Variable exists with a string of length **0** |
| **Set, non-empty** | `APP_MODE=production` | Variable exists and contains the string `production` |

One more important case: `APP_MODE=" "` (a space inside quotes) is a **non-empty** value of length one; it is not an empty string. Whether the application trims whitespace on its own is a separate matter.

Compose uses the interpolation operators `${VAR}`, `${VAR:-default}`, `${VAR-default}`, `${VAR:?error}`, and `${VAR?error}`. **The colon in the operator determines whether an empty value is treated as missing.**

This is the core focus of this lesson in the **Configuration Interpolation** chapter. After studying it, you will be able to accurately predict Compose's result when a variable is unset or empty, verify with `docker compose config`, distinguish Compose interpolation from actual variables inside containers, and avoid misconfigurations that cause port, image, secret, or healthcheck failures.

## 2. Rule Table to Remember

Suppose the variable name is `VAR` and the sample replacement value is `fallback`.

| Expression in Compose | `VAR` unset | `VAR=` (empty) | `VAR=hello` |
| --- | --- | --- | --- |
| `${VAR}` | Empty string; Compose usually warns that the variable is unset | Empty string, not a missing variable | `hello` |
| `${VAR:-fallback}` | `fallback` | **`fallback`** | `hello` |
| `${VAR-fallback}` | `fallback` | **Empty string** | `hello` |
| `${VAR:?message}` | **Error** | **Error** | `hello` |
| `${VAR?message}` | **Error** | **Empty string** | `hello` |
| `${VAR:+present}` | Empty string | Empty string | `present` |
| `${VAR+present}` | Empty string | `present` | `present` |

The two most important pairs:

- **`:-` vs. `-`:** `:-` uses the fallback when the variable is **unset or empty**; `-` uses the fallback only when the variable is **unset**.
- **`:?` vs. `?`:** `:?` requires the variable to be **set and non-empty**; `?` only requires the variable to be **set**, allowing an empty string.

The `:+` and `+` pair are conditional replacement operators: `:+` replaces only when the variable is **set and non-empty**, while `+` replaces whenever the variable is **set**, even if empty. These operators are useful for advanced configurations, though many tasks only need `:-` or `:?`.

### Why Is `${VAR}` Not Enough to Require a Value?

Example:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      API_ENDPOINT: "${API_ENDPOINT}"
```

If `API_ENDPOINT` has not been provided, Compose typically emits a warning and replaces it with an empty string during interpolation. The config file may still pass syntax validation, yet the application receives an empty endpoint and fails on connection.

If the endpoint is a **mandatory, non-empty** parameter, use:

```yaml
environment:
  API_ENDPOINT: "${API_ENDPOINT:?API_ENDPOINT_must_be_provided}"
```

When the variable is missing or empty, `docker compose config` fails early, before you create containers.

## 3. `.env` Files and Shell Variables: Sources for Interpolation Values

Compose interpolates `${VAR}` expressions from environment variable sources visible to the **Compose CLI**. Typically these include shell variables, automatically loaded `.env` files, or files specified with `--env-file`. Which source has higher priority also affects whether a variable is considered unset.

### 3.1. Shell Variables Can Override Env File Values

Suppose `.env.lab` contains:

```dotenv
APP_MODE=production
```

In a bash/zsh terminal, if you run:

```bash
APP_MODE= docker compose --env-file .env.lab config
```

then `APP_MODE` for **that Compose invocation** has been set by the shell to an empty string. The empty value from the shell can take precedence over `production` in `.env.lab`. Consequently, with `${APP_MODE-development}`, Compose produces **empty** rather than `development`; with `${APP_MODE:-development}`, the result remains `development`.

This explains why a configuration works on a laptop but behaves differently in CI: a pipeline may declare an environment variable with an empty value, causing Compose not to treat that variable as *unset*. When troubleshooting, do not just open `.env`; check the **actual variable sources** of the process invoking Compose.

### 3.2. `--env-file` Is Input for Interpolation, Not Automatic Injection into Every Container

Example:

```bash
docker compose --env-file env.empty -f compose.yaml config
```

`env.empty` supplies variables for Compose to resolve `${...}` expressions. If a variable only sits in the input env file and is **not referenced** by `environment`, a service's `env_file`, or an equivalent mechanism, it does not automatically become an environment variable in all containers.

Clearly distinguish three roles:

| Where it appears | Effect |
| --- | --- |
| Shell variables, default `.env`, or CLI `--env-file` | Variable source for **Compose configuration interpolation** |
| `environment:` on a service | Explicitly declares environment variables sent into the **container** |
| `env_file:` on a service | Reads a file of variables to pass into **that service's container** |

Similar names often cause beginners to confuse `--env-file` with `env_file:`. They do not perform the same function.

> In this lesson, to clearly observe the boundary between unset and empty, you will use `env.unset`, `env.empty`, and `env.value` with `--env-file`. If your shell already has `DEMO_VALUE` set, remove it from the shell environment during the lab so the files determine the result. Commands for each shell are listed in the hands-on section.

## 4. Lab: Directly Observing the Three States with `docker compose config`

### 4.1. Preparation

Requires Docker Compose V2 and a fresh practice directory, e.g., `interpolation-lab/`. The `config` verification step **does not need to create containers** and can usually run even before pulling images.

Create **four files** in the same directory:

**`compose.yaml`:**

```yaml
name: interpolation-lab

services:
  probe:
    image: busybox:1.36
    command:
      - /bin/sh
      - -c
      - |
        printf 'PLAIN=<%s>\n' "$$PLAIN"
        printf 'COLON_DEFAULT=<%s>\n' "$$COLON_DEFAULT"
        printf 'DASH_DEFAULT=<%s>\n' "$$DASH_DEFAULT"
        printf 'COLON_PLUS=<%s>\n' "$$COLON_PLUS"
        printf 'PLUS=<%s>\n' "$$PLUS"
    environment:
      PLAIN: "${DEMO_VALUE}"
      COLON_DEFAULT: "${DEMO_VALUE:-fallback}"
      DASH_DEFAULT: "${DEMO_VALUE-fallback}"
      COLON_PLUS: "${DEMO_VALUE:+present}"
      PLUS: "${DEMO_VALUE+present}"
```

**`env.unset`:**

```dotenv
# DEMO_VALUE is not defined
```

**`env.empty`:**

```dotenv
DEMO_VALUE=
```

**`env.value`:**

```dotenv
DEMO_VALUE=hello
```

`env.unset` contains only a comment and **does not define `DEMO_VALUE`**. `env.empty` has a declaration line with an empty value. `env.value` declares the variable with content.

Why does `command` contain `"$$PLAIN"` instead of `"$PLAIN"`? In a Compose file, `$$` is how you **escape the `$` character** so Compose leaves `$` for the shell **inside the container**. Writing only `$PLAIN` lets Compose attempt to interpolate `PLAIN` from the **host** shell/env file too early, producing unintended results.

### 4.2. Ensure the Shell Does Not Override Lab Data

If using **bash/zsh**, run:

```bash
unset DEMO_VALUE
```

If using **Windows PowerShell** in a dedicated lab terminal and you do not need to preserve any current value:

```powershell
Remove-Item Env:DEMO_VALUE -ErrorAction SilentlyContinue
```

These operations only affect variables in the **current shell session**. If an important value is in use for other work, save it first and restore it after practicing.

Do not set any extra `DEMO_VALUE` variable in the environment where Compose is called. In particular, if the terminal already holds an empty variable, it **is still a set variable** and can override the environment file.

### 4.3. Compare Interpolated Configurations

Run sequentially:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml config
docker compose --env-file env.empty -p interp-empty -f compose.yaml config
docker compose --env-file env.value -p interp-value -f compose.yaml config
```

In the output, locate `services.probe.environment`. Different project names are only for distinguishing containers if you run them afterward; **`-p` does not determine the value of `DEMO_VALUE`**. With `DEMO_VALUE` unset in the shell, the expected results are:

| Variable passed to `probe` | `env.unset` | `env.empty` | `env.value` |
| --- | --- | --- | --- |
| `PLAIN` = `${DEMO_VALUE}` | `""` (with unset warning) | `""` | `"hello"` |
| `COLON_DEFAULT` = `${DEMO_VALUE:-fallback}` | `"fallback"` | `"fallback"` | `"hello"` |
| `DASH_DEFAULT` = `${DEMO_VALUE-fallback}` | `"fallback"` | **`""`** | `"hello"` |
| `COLON_PLUS` = `${DEMO_VALUE:+present}` | `""` | `""` | `"present"` |
| `PLUS` = `${DEMO_VALUE+present}` | `""` | **`"present"`** | `"present"` |

**Pay attention to the two bolded cells.** When a variable **exists but is empty**, `-` preserves the empty value, while `+` treats the variable as *set*. This is a direct test proving empty differs from unset.

In the unset case, Compose may emit a warning like *The "DEMO_VALUE" variable is not set. Defaulting to a blank string* because `${DEMO_VALUE}` has no default. A warning does not mean `compose.yaml` has a syntax error; however, for important variables, choose an operator that expresses the intended policy instead of ignoring warnings.

### 4.4. Run Containers to Observe Runtime Values

If Docker Engine is running and can pull `busybox:1.36`, you can run each case:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml run --rm --no-deps probe
docker compose --env-file env.empty -p interp-empty -f compose.yaml run --rm --no-deps probe
docker compose --env-file env.value -p interp-value -f compose.yaml run --rm --no-deps probe
```

`run --rm` creates a **one-off container** for service `probe`, prints 5 lines, and deletes the container when finished. You will see output inside `<...>`, for example with `env.empty`:

```text
PLAIN=<>
COLON_DEFAULT=<fallback>
DASH_DEFAULT=<>
COLON_PLUS=<>
PLUS=<present>
```

For `env.unset`, `PLUS` is empty; for `env.value`, `PLAIN`, `COLON_DEFAULT`, and `DASH_DEFAULT` are all `hello`, and the remaining two variables are `present`.

Running `run` may leave behind project networks/resources depending on Compose state. After the lab, if you actually ran containers, clean up each project properly:

```bash
docker compose --env-file env.unset -p interp-unset -f compose.yaml down
docker compose --env-file env.empty -p interp-empty -f compose.yaml down
docker compose --env-file env.value -p interp-value -f compose.yaml down
```

The lab declares no named volumes and holds no data to keep; `down --volumes` is unnecessary. In real systems, deleting a database volume can cause data loss.

## 5. Checking Required Variables with `:?` and `?`

Error operators cause `docker compose config` to stop before containers are created if inputs fail the condition.

### 5.1. Requiring a **Non-Empty** Value

Example of an endpoint that must actually contain text:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      API_BASE_URL: "${API_BASE_URL:?API_BASE_URL_must_not_be_empty}"
```

With `API_BASE_URL` unset **or** `API_BASE_URL=`, Compose errors. Only when a non-empty value such as `https://api.example.test` is set does interpolation succeed. This is a sound choice for mandatory service addresses, deployment image names, critical ports, or variables where an empty value is definitely invalid.

### 5.2. Requiring **Declaration**, While Allowing Empty

Example of a field that may be intentionally left blank to disable a feature:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      OPTIONAL_LABEL: "${OPTIONAL_LABEL?Must_declare_OPTIONAL_LABEL}"
```

- **Without** `OPTIONAL_LABEL`: `config` fails.
- With `OPTIONAL_LABEL=`: `config` succeeds and passes an empty string into the container environment.
- With `OPTIONAL_LABEL=internal`: `config` succeeds with the value `internal`.

`?` is appropriate when **the operator confirming a choice** matters more than whether that choice contains text. By contrast, for credentials, an empty string is rarely usable, so `:?` makes more sense as an input check; however, even requiring a secret does **not automatically ensure the secret is stored/transmitted securely**.

### 5.3. Do Not Add Error Operators to the Shared Lab

If you add `${DEMO_VALUE:?required}` into `compose.yaml` from section 4, both the unset and empty cases will be **blocked** at `config`; you would no longer be able to observe the table columns. Practice `:?` and `?` using a **separate example**, or edit and revert the lab file to intentionally test each case.

## 6. Compose Variables vs. Variables Inside Containers

A common mistake is concluding: "I put the variable in `.env`, so the container is guaranteed to receive it." That conclusion misses a vital step: the variable must be passed into the container via appropriate configuration.

Suppose `.env` has:

```dotenv
DATABASE_HOST=db
OPTIONAL_HEADER=
```

And the Compose file has:

```yaml
services:
  app:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    environment:
      DATABASE_HOST: "${DATABASE_HOST:?Must_set_DATABASE_HOST}"
      OPTIONAL_HEADER: "${OPTIONAL_HEADER-__NOT_SET__}"
```

Inside container `app`, `DATABASE_HOST` is passed with value `db`, and `OPTIONAL_HEADER` is passed as an empty string. If you **completely delete `OPTIONAL_HEADER` from `.env`**, it receives the sentinel string `__NOT_SET__` from the `-` expression. Thus, runtime code can distinguish "not declared" from "declared empty" through input configuration.

Compare forms of declaring container environment variables:

```yaml
services:
  app:
    image: busybox:1.36
    environment:
      EXPLICIT_EMPTY: ""
      FROM_INTERPOLATION: "${OPTIONAL_HEADER-__NOT_SET__}"
      RESOLVE_FROM_ENV:           # null value, requires an eligible source
```

- `EXPLICIT_EMPTY: ""`: passes an **empty string** into the container.
- `FROM_INTERPOLATION`: passes the value interpolated by Compose into the container.
- `RESOLVE_FROM_ENV:` gives no explicit value; Compose attempts to resolve it from an eligible environment source. If it cannot be resolved, this variable may **not be set** in the container at all, rather than forcibly receiving an empty string.

With list syntax:

```yaml
environment:
  - EXPLICIT_EMPTY=
  - RESOLVE_FROM_ENV
```

`EXPLICIT_EMPTY=` is also **set empty**. The name-only form `RESOLVE_FROM_ENV` depends on resolution from variable sources; if not found, the variable is not passed into the container. This differs from writing `RESOLVE_FROM_ENV: "${RESOLVE_FROM_ENV}"`, since direct interpolation of an unset variable usually yields an empty string and a warning.

### Service `env_file:` Has Its Own Precedence Rules

Suppose:

```yaml
services:
  app:
    image: busybox:1.36
    env_file:
      - app.env
    environment:
      FEATURE_FLAG: ""
```

If `app.env` contains `FEATURE_FLAG=true`, then `environment.FEATURE_FLAG: ""` **overrides** that value with an empty string in the container. The `environment:` field takes higher priority than service `env_file:`, even when declared as empty. When diagnosing, verify the **final value actually passed into the container**, not just one environment file.

## 7. `$$` and When Variables Are Substituted

Compose interpolates `${VAR}` or `$VAR` notation in YAML content at **configuration processing** time. A shell running inside a container can expand `$VAR` at **runtime**. Writing scripts/healthchecks without distinguishing these two moments easily leads to checking a host variable by mistake.

Example:

```yaml
services:
  echo:
    image: busybox:1.36
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command:
      - sh
      - -c
      - |
        printf 'container APP_MODE=<%s>\n' "$$APP_MODE"
```

In `environment`, `${APP_MODE:-development}` is resolved by **Compose** before creating the container. In `command`, `$$APP_MODE` is converted by Compose into a form containing `$` so the shell **inside the container** reads the runtime variable.

Healthcheck example:

```yaml
healthcheck:
  test: ["CMD-SHELL", "test -n \"$$APP_MODE\""]
  interval: 10s
  timeout: 3s
  retries: 3
```

If you intentionally want to check a runtime variable inside the container, `$$APP_MODE` is the right way to express it. However, that healthcheck only checks whether the variable is non-empty; for real applications, check actual serving capability or required readiness conditions. `depends_on: condition: service_healthy` helps coordinate dependent service startup, but **does not replace timeouts/retries if connections break later**.

## 8. Proper Patterns for Dev, Test, and Single-Host Deployment

### 8.1. Dev: Allow Defaults When Missing or Empty

In development, you often want a default port when unconfigured or left blank:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

- `WEB_PORT` unset → uses `8080`.
- `WEB_PORT=` → **still uses `8080`**.
- `WEB_PORT=8085` → uses `8085`.

This is where `:-` fits because an empty host port usually makes no sense as a valid option. Port values must also be in valid range and not conflict with processes already bound to the same host address/port.

### 8.2. CI: Distinguish "Not Passed" from "Intentionally Disabled"

Suppose integration tests have an optional tenant name:

```yaml
services:
  test:
    image: busybox:1.36
    environment:
      TENANT_LABEL: "${TENANT_LABEL-default-tenant}"
```

With `TENANT_LABEL` unset, tests use `default-tenant`. With `TENANT_LABEL=`, the container receives an **empty string**, which can represent a special "no-tenant" test case. Using `-` preserves that distinction; using `:-` merges both cases into the same default and can drop a test case.

In parallel CI, besides interpolation, you need a separate project name per job (e.g., `-p ci-4821`), unintendedly shared networks/volumes avoided, and exit codes from the test service to determine pass/fail. Distinguishing unset/empty is one part of **reproducible inputs**, not a guarantee of full isolation.

### 8.3. Single-Host Deployment: Fail Early When Essential Values Are Missing

Example:

```yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE_cannot_be_missing_or_empty}"
    environment:
      DATABASE_HOST: "${DATABASE_HOST:?Must_set_DATABASE_HOST}"
      FEATURE_BANNER: "${FEATURE_BANNER-}"
    restart: unless-stopped
```

Here:

- `APP_IMAGE` and `DATABASE_HOST` must be set **non-empty**; do not silently deploy an undefined image or connect to a blank endpoint.
- `FEATURE_BANNER` can validly be empty. Using `${FEATURE_BANNER-}` makes both unset and empty yield an empty string in this example; if you need to distinguish them, use a sentinel or an appropriate error operator.
- Having a non-empty variable **does not guarantee valid content**. For example, `APP_IMAGE=foo` can still reference the wrong image, and `DATABASE_HOST=wrong-host` will still fail DNS. Verify images, networks, healthchecks, and smoke tests after `up`.

### 8.4. Secrets: Empty May Not Be Allowed, and Do Not Accidentally Log Them

For passwords or tokens, `${SECRET:?required}` catches unset/empty during Compose interpolation, yet container environment variables and `docker compose config` output can expose values. In real environments, consider proper secret management, restricted read permissions, and loading secrets from files/secret stores; avoid committing or printing passwords to CI logs.

In Compose, a service can receive a secret from a file via `secrets:` if the image/application is written to read that path. However, **a plaintext secret source file on the host does not become encrypted** merely because `secrets:` is declared. When a secret rotates while the application runs, design an appropriate reload/restart workflow; editing the source file does not implicitly update values held by all running processes.

## 9. Pitfalls with Multiple Compose Files and Complex Configs

### 9.1. Interpolation Applies Before Merging Files

When using multiple files:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

Compose processes interpolation **inside each file before merging**. Thus, if the base file has an unset `${FOO}` and a later override file replaces that entire field with another value, the unset interpolation warning from the base file may still appear. Do not assume "the override file set the value, so the earlier file will never be interpolated."

When debugging, use the **exact order of `-f` files** and the exact variable environment as `up`. `docker compose config` is how you inspect the **effective model after interpolation and merging**.

### 9.2. Interpolation Applies to Values, Not Implicitly to YAML Keys

Suppose you want to generate labels with dynamic keys; YAML map keys are not implicitly interpolated like values. Per Compose guidance, for fields like `labels` or `environment`, you can use `KEY=VALUE` list syntax to interpolate into the key portion:

```yaml
services:
  app:
    image: busybox:1.36
    labels:
      - "com.example.mode.${LABEL_SUFFIX:-dev}=enabled"
```

Interpolation on the **list string value** here resolves `LABEL_SUFFIX` to produce the label. Do this only when dynamic keys are truly needed; static keys are easier to read and audit.

### 9.3. Empty String vs. Whitespace String vs. YAML Null

| Notation | Common meaning |
| --- | --- |
| `DEMO_VALUE=` in env file | Variable is set to an empty string |
| `DEMO_VALUE=""` in env file | Variable is set to an empty string |
| `DEMO_VALUE=' '` in env file | Variable contains a single space |
| No `DEMO_VALUE` line and unset in shell | Variable is unset |
| `environment: {DEMO_VALUE: ""}` | Passes an empty string into the container |
| `environment: {DEMO_VALUE: null}` | Requests resolution from environment; may omit variable from container if not found |

YAML `null` is not the string `"null"`, and an empty string is not a space string. Quote interpolated values in Compose YAML when you need to preserve string types clearly:

```yaml
environment:
  ENABLE_FEATURE: "${ENABLE_FEATURE:-false}"
  RETRY_COUNT: "${RETRY_COUNT:-3}"
```

For container environments, these values are passed as strings; the program must interpret `"false"` or `"3"` according to its own logic. Do not assume `ENABLE_FEATURE=false` automatically becomes a boolean in every application.

### 9.4. Changing Variables After Containers Are Already Running

You change `DEMO_VALUE=hello` to `DEMO_VALUE=` and only run:

```bash
docker compose restart app
```

`restart` restarts the **existing container**; it is not a mechanism for applying all newly interpolated configuration. If the actual values passed via a service's `environment` changed, you usually must run:

```bash
docker compose config
docker compose up -d
```

Compose compares the new configuration and recreates affected containers when changes require it. Project name, `-f` file set, and variable sources must stay consistent across runs. For PostgreSQL data stored in a named volume, changing `POSTGRES_PASSWORD` after the database has initialized **does not automatically** change the database user's password; you need a database-level credential update procedure. Volumes preserve data across container recreations, though they also require verified backup/restore procedures.

## 10. Quick Symptom-Based Diagnostics

| Symptom | Possible cause | How to verify and fix |
| --- | --- | --- |
| `${VAR:-default}` always gives `default` despite `VAR=` in env file | `:-` treats **empty** as missing | Use `-` if intentionally keeping empty, or supply a non-empty value |
| `${VAR-default}` yields empty string instead of `default` | `VAR` is actually set to empty | Check shell and env file; use `:-` if empty should fall back |
| `${VAR:?required}` fails `config` despite `VAR=` line | `:?` requires non-empty | Provide a value or use `?` if empty is valid |
| `${VAR?required}` still passes with `VAR=` | `?` only checks existence | Switch to `:?` if you want to reject empty |
| `${VAR}` gives no error yet app gets blank endpoint | Unset variable interpolated to empty, possibly with a warning | Use `:?` for mandatory endpoints |
| Edited `.env` yet `config` shows old value | Shell has a higher-priority variable with the same name | Check shell variables, `--env-file`, and correct project directory |
| `config` looks right yet container lacks variable | Variable placed only in **interpolation** source, not passed to service | Check `environment`/`env_file`; verify with `exec` or selective inspect |
| Container variable is empty despite value in `app.env` | `environment: VAR: ""` overrides `env_file:` | Inspect effective service config and overrides |
| In `command`, variable value came from host instead of container | Wrote `$VAR` instead of `$$VAR` in YAML | Escape with `$$` so container shell expands it |
| Updated env file and ran `restart`, app still uses previous value | Container was not recreated with new environment | Check `config` and run `up -d` on the right project |
| Invalid host port when `PORT=` | Used `${PORT-default}`, preserving empty value | Use `${PORT:-8080}` or `${PORT:?required}` |
| Config leaks token in CI logs | Printed full `config` or environment containing real secret | Reduce output, use secure secret mechanisms, and restrict access |

### Commands to Inspect Configuration Without Creating Containers

```bash
# Print final Compose model after interpolation
docker compose --env-file env.empty -f compose.yaml config

# Validate only, without printing full output
docker compose --env-file env.empty -f compose.yaml config --quiet

# Check installed Compose version and help
docker compose version
docker compose config --help
```

Some Compose versions support `docker compose config --environment` to display the set of values used for interpolation. Depending on your version, check `--help` and **never print sensitive variables** in real working environments. For the lab containing only dummy values, `config` shows enough of the final configuration to verify unset vs. empty differences.

## 11. Self-Check Exercises

### Exercise 1. Read the Operators Correctly

Given `RETRY_LIMIT=` in an env file, predict the results:

1. `${RETRY_LIMIT:-5}`
2. `${RETRY_LIMIT-5}`
3. `${RETRY_LIMIT:?must_set}`
4. `${RETRY_LIMIT?must_set}`

**Answer:** (1) `5`; (2) empty string; (3) error; (4) empty string. This is a **set-but-empty** value.

### Exercise 2. Non-Existent Variable

Neither the shell nor env file defines `IMAGE_TAG`. Predict `${IMAGE_TAG}`, `${IMAGE_TAG-latest}`, and `${IMAGE_TAG?missing}`.

**Answer:** `${IMAGE_TAG}` becomes an empty string (usually with a warning), `${IMAGE_TAG-latest}` becomes `latest`, and `${IMAGE_TAG?missing}` errors because the variable is unset.

### Exercise 3. Shell and Env File

`.env.test` has `APP_MODE=production`, but the Compose command in bash is:

```bash
APP_MODE= docker compose --env-file .env.test config
```

At interpolation time, is `APP_MODE` unset, empty, or `production`?

**Answer:** **Empty**. The shell set `APP_MODE` to an empty string for this command, and shell values take precedence over files. With `${APP_MODE:-dev}` you get `dev`; with `${APP_MODE-dev}` you get an empty string.

### Exercise 4. Distinguish Compose Inputs from Container Environment

An `--env-file` contains `DB_HOST=db`. The Compose file has service `api` with no `environment` or `env_file`. Is `DB_HOST` guaranteed to be inside the container?

**Answer:** **No**. `--env-file` gives the Compose CLI values for interpolation; it does not automatically inject all variables into containers. You need `environment: DB_HOST: "${DB_HOST}"` or an appropriate service `env_file:`.

### Exercise 5. Runtime Shell and Escaping

In Compose, will `command: ["sh", "-c", "echo $APP_MODE"]` always let the container shell expand `APP_MODE`?

**Answer:** **Not necessarily**. Compose may interpolate `$APP_MODE` from the host environment beforehand. Write `"echo $$APP_MODE"` to preserve the `$` until the shell **inside the container** executes; and ensure `APP_MODE` is passed into the container.

### Exercise 6. CI Distinguishing Two Test Cases

You want `REGION` **unset** to use `global`, while `REGION=` means a "regionless" test case that must stay empty. Which operator should you use?

**Answer:** `${REGION-global}`. Using `:-` would turn both unset and empty into `global`, losing the test-case distinction.

### Exercise 7. Single-Host Deployment

An application has mandatory `APP_IMAGE` and `DATABASE_HOST`. Should you use `${APP_IMAGE-default}` and `${DATABASE_HOST}`?

**Answer:** If neither value may be empty, use `${APP_IMAGE:?required}` and `${DATABASE_HOST:?required}` to fail early. Afterward, you still need to verify that the image exists, network connectivity works, healthchecks pass, secrets are handled properly, and volume data is intact; interpolation operators do not replace deployment testing.

## 12. Checklist Before Applying Variables in Compose

- [ ] I have determined whether the variable is **unset**, **set empty**, or **set non-empty**.
- [ ] I use `:-` when both unset and empty need a fallback; I use `-` when only unset should fall back.
- [ ] I use `:?` when non-empty is mandatory; I use `?` when only declaration is mandatory.
- [ ] I understand how `:+` and `+` differ when a variable is set but empty.
- [ ] I have checked whether shell variables override the lab's `.env`/`--env-file`.
- [ ] I distinguish variables for **Compose interpolation** from actual variables **passed into containers** via `environment`/`env_file`.
- [ ] I use `$$` when I want the shell inside the container to expand a variable at runtime.
- [ ] I used `docker compose config` with the exact project, files, and env source to inspect the final configuration.
- [ ] I do not assume `restart` applies a new environment; I know when `up -d` is needed to recreate containers.
- [ ] I protect secrets in env files and configuration output; I never put real credentials into Git or logs.
- [ ] I do not confuse updating env/images with altering persistent data in named volumes.

**Key takeaway:** *Unset* means the variable was never supplied; *empty* means it was supplied as `""`. In Compose, **`:-` and `:?` treat empty as missing**, whereas **`-` and `?` distinguish empty from unset**. Always use `docker compose config` with controlled inputs to verify before running a stack, especially when configuring ports, images, dependencies, secrets, or integration-test conditions.
