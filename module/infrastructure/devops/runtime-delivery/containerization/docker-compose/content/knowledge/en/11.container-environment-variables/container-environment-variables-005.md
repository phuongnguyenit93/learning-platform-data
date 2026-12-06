# Handling Empty Values, Omitted Variables, and Values Requiring Literal Characters

## 1. The Problem: An Absent Variable Differs from an Empty Variable

In Docker Compose, two nearly identical-looking configurations can produce **completely different container environments**:

- **Unset (absent) variable**: the container process has no environment entry with that name.
- **Set but empty variable**: the process has an entry `KEY=`, with an empty-string value.
- **Literal-value variable**: a string containing `$`, `#`, spaces, or special characters must be preserved verbatim, without being expanded by Compose or the shell.

This topic belongs to the **Container Environment Variables** chapter in the **DEVOPS_DOCKER_COMPOSE** module. When building development or integration-testing stacks with services, networks, persistent volumes, healthchecks, dependencies, and secrets, confusing these three states can break database connectivity, flip feature flags unexpectedly, drop configuration, or leak sensitive values.

Python example showing the difference between unset and empty:

```python
import os

value = os.getenv("APP_MODE")
if value is None:
    print("APP_MODE is absent")
elif value == "":
    print("APP_MODE is explicitly empty")
else:
    print(f"APP_MODE={value}")
```

If an application writes only `if not value:`, both `None` and `""` take the same branch; that is appropriate only when business logic genuinely wants both cases merged.

### Two Processing Layers in Compose

```mermaid
flowchart TD
    Shell["Shell, .env, --env-file<br/>interpolation sources"]
    Model["Compose reads compose.yaml<br/>handles $VAR, operators, $$"]
    Service["Interpolated service model<br/>environment and env_file"]
    Engine["Docker Engine creates container"]
    App["Application reads environment<br/>unset / empty / non-empty"]
    Shell --> Model --> Service --> Engine --> App
```

**Core point:** a `.env` file can provide values **for Compose interpolation**, but it does not automatically transfer every variable from that file into the container. Passing runtime variables depends on `environment`, `env_file`, and image `ENV` defaults.

## 2. Declaring Empty Values in `services.environment`

### 2.1. Mapping Form

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      EXPLICIT_EMPTY: ""
      GREETING: "hello"
      FROM_OUTSIDE:
    command: ["sleep", "3600"]
```

- `EXPLICIT_EMPTY: ""`: passes a variable with an empty-string value.
- `GREETING: "hello"`: passes a non-empty string.
- `FROM_OUTSIDE:`: **does not assign an explicit value**. Compose attempts to resolve the value from an external environment; if not found, the variable is **unset** inside the container.

Do not interpret `FROM_OUTSIDE:` as `FROM_OUTSIDE: ""`. The first configuration may **not create the variable**, whereas the second **creates an empty variable**.

### 2.2. List Form

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      - EXPLICIT_EMPTY=
      - GREETING=hello
      - FROM_OUTSIDE
    command: ["sleep", "3600"]
```

| Syntax | Meaning |
|---|---|
| `KEY=value` | Sets the string `value`. |
| `KEY=` | Sets an **empty string**. |
| `KEY` | Declares only the name so Compose looks up the value externally; if unresolvable, the variable is **unset**. |

To test `FROM_OUTSIDE` as unset, make sure no matching variable exists in the shell or interpolation sources. If the shell already has `FROM_OUTSIDE=abc`, the result may be `abc`.

### 2.3. Booleans and Numbers Are Still Strings

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      DEBUG: "false"
      RETRY_COUNT: "0"
      ENABLE_CACHE: "true"
      EMPTY_PREFIX: ""
    command: ["sleep", "3600"]
```

Environment values passed to processes are **strings**, not Boolean or Integer types. Quote values such as `true`, `false`, and `0` to prevent YAML from inferring types automatically. The application must parse them itself; checking only for a "non-empty string" may even treat `"false"` as truthy.

## 3. Interpolation Operators Distinguish Unset from Empty

Compose understands `${VAR}` expressions inside Compose values. Specifically, **the colon in operators like `:-` or `:?`** determines whether an empty string is treated as "not provided."

Suppose Bash is used to simulate:

```bash
export LAB_EMPTY=""
unset LAB_MISSING
```

| Syntax | When Variable Is Unset | When Variable Is Set but Empty | When Variable Has a Value |
|---|---|---|---|
| `${VAR}` | Typically becomes an empty string, may warn | Empty string | Variable value |
| `${VAR-default}` | `default` | **Empty string** | Variable value |
| `${VAR:-default}` | `default` | **`default`** | Variable value |
| `${VAR?message}` | **Errors out** | Allows empty string | Variable value |
| `${VAR:?message}` | **Errors out** | **Errors out** | Variable value |
| `${VAR+alt}` | Empty string | `alt` | `alt` |
| `${VAR:+alt}` | Empty string | Empty string | `alt` |

### 3.1. When Empty Means Intentionally Disabling a Setting

```yaml
services:
  api:
    image: alpine:3.21
    environment:
      LOG_PREFIX: "${LOG_PREFIX-}"
      OPTIONAL_PATH: "${OPTIONAL_PATH-default-path}"
    command: ["sleep", "3600"]
```

If an operator sets `OPTIONAL_PATH=""`, the `-` operator **preserves the empty value** instead of replacing it with `default-path`. This can be a clean way to disable an optional path.

### 3.2. When Empty Is Not Acceptable

```yaml
services:
  api:
    image: alpine:3.21
    environment:
      APP_ENV: "${APP_ENV:-development}"
      DB_HOST: "${DB_HOST:?DB_HOST must not be empty}"
    command: ["sleep", "3600"]
```

- `APP_ENV` uses `development` when the variable is unset or empty.
- `DB_HOST` causes Compose to stop immediately when the variable is unset or empty.

`${VAR?message}` differs from `${VAR:?message}`: the form **without a colon** accepts a variable set to empty; the form **with a colon** does not.

A whitespace-only string `"   "` is not treated as empty by these operators. If you must reject whitespace, validate it separately.

## 4. Distinguishing `.env`/`--env-file` from Service `env_file`

### 4.1. `params.env` for the Interpolation Step

Example `params.env`:

```dotenv
APP_PORT=8080
FEATURE_MODE=
```

`compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${APP_PORT:?Set APP_PORT}:80"
    environment:
      FEATURE_MODE: "${FEATURE_MODE-default}"
```

Run:

```bash
docker compose --env-file params.env config --quiet
```

In this example, `APP_PORT` is used to determine the **host port**, but it **does not automatically appear** inside the nginx container environment. `FEATURE_MODE` is passed into the container because it is **declared in `environment`**.

Variables already present in the **shell** can override values of the same name from the interpolation file. Even when the shell sets a variable to an empty string, it can shadow a non-empty value in `params.env`. When local differs from CI, inspect shell variables, `.env`, and the `--env-file` option.

### 4.2. `services.env_file` for the Runtime Environment

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - ./service.env
    command: ["sleep", "3600"]
```

Example `service.env`:

```dotenv
FROM_FILE=hello
EMPTY_FROM_FILE=
NAME_ONLY_FROM_FILE
```

| Line in File | State in Container |
|---|---|
| `FROM_FILE=hello` | Variable exists with value `hello`. |
| `EMPTY_FROM_FILE=` | Variable exists with value `""`. |
| `NAME_ONLY_FROM_FILE` | Variable is **unset**, no value passed. |

A service's `env_file` is a **runtime** environment variable source. Files can use relative paths; check the Compose file location when deploying from another directory or using multiple files.

### 4.3. `environment` Overrides `env_file` Even When Empty

Suppose `service.env` contains:

```dotenv
MODE=development
REMOVE_ME=from-file
```

Service:

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - ./service.env
    environment:
      MODE: ""
      REMOVE_ME:
    command: ["sleep", "3600"]
```

Result:

- `MODE` becomes an **empty string**; it does not keep `development`.
- `REMOVE_ME` becomes **unset** if unresolvable from the external environment; it does not fall back to `from-file`.

This is a classic trap when writing `environment: NAME:` hoping Compose will pull the same-named value from `env_file`. To keep the value from `env_file` as is, it is best **not to declare an overriding key** in `environment`.

### 4.4. Precedence Order to Remember

From the container's perspective:

1. `docker compose run -e NAME=value` can override for **a one-off run**.
2. Service `environment` takes precedence over `env_file`, even when the value is empty or unresolved.
3. `env_file` supplies runtime variables when not overridden.
4. Dockerfile/image `ENV` supplies defaults when no stronger runtime configuration exists.

Shell/`.env` interpolation sources also follow detailed precedence rules; therefore **valid YAML configuration alone is not enough to conclude runtime variables are right**.

## 5. Preserving Dollar Signs and Special Characters

### 5.1. In `compose.yaml`: Use `$$`

Suppose you want the container to receive the exact string `abc$HOME${TOKEN}`. The following configuration **can be interpolated unintentionally**:

```yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RAW_TEXT: "abc$HOME${TOKEN}"
    command: ["sleep", "3600"]
```

Compose may replace `$HOME` and `${TOKEN}` with values from the environment invoking the command.

**Literal** syntax:

```yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RAW_TEXT: "abc$$HOME$${TOKEN}"
      PRICE_TEXT: "cost=$$5"
    command: ["sleep", "3600"]
```

Compose turns `$$` into a single literal `$`. The container is expected to receive:

```text
RAW_TEXT=abc$HOME${TOKEN}
PRICE_TEXT=cost=$5
```

Do not confuse **YAML single quotes** with Compose's interpolation-escaping mechanism. Quoting in `compose.yaml` is not a substitute for `$$` to protect dollar signs.

### 5.2. In `.env` or Default `env_file`: Single Quotes Are Literal

```dotenv
LITERAL='abc$HOME${TOKEN}'
EMPTY=
INTERPOLATED="path=${HOME}/data"
```

In env files using the default parser, **single-quoted values** are kept literal without interpolating `$HOME` or `${TOKEN}`. The outer quotes are normally stripped from the value after parsing.

Conversely, double-quoted values can be interpolated. This is an **env file rule**, distinct from how Compose processes scalars already parsed by YAML.

### 5.3. `env_file.format: raw`

Docker Compose V2 versions support `format: raw` for `env_file` (added in v2.30.0):

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - path: ./raw.env
        format: raw
    command: ["sleep", "3600"]
```

Contents of `raw.env`:

```dotenv
EXACT_TEXT=abc$HOME${TOKEN}
```

In raw mode, Compose passes the value without interpolating `$`; characters like quotes may also be handled differently than in the default parser. Check `docker compose version` and `docker compose config --quiet` because older Compose versions may not support `format: raw`.

**For real passwords**, do not hard-code them even when properly escaped. Use secret files or an appropriate secret manager; never commit passwords to Git.

### 5.4. `#`, Equal Signs, and Newlines

Env files have comment and name/value splitting syntax. `#` can begin a comment depending on position/whitespace; `=` separates the variable name from the value portion. If you need literal strings containing many special characters, use proper quoting per parser rules, `format: raw` where supported, or a mounted config/secret file.

Do not assume every pair of quotes in a raw file is stripped. Verify **the actual value inside the container** whenever exact string content matters.

## 6. Dollar Signs in `command`: Two Expansions by Compose and the Shell

Example:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      GREETING: "hello-from-container"
    command:
      - sh
      - -c
      - |
        echo "$$GREETING"
```

Flow:

1. **Compose** turns `$$GREETING` into `$GREETING` without looking up a host `GREETING` variable.
2. **The shell inside the container** sees `$GREETING` and expands it from the runtime environment to `hello-from-container`.

If you want to print the **literal** text `$GREETING`, protect it at the shell layer as well:

```yaml
services:
  demo:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        printf '%s\n' '$$GREETING'
```

Compose turns `$$` into `$`, and `sh` receives `'$GREETING'` inside single quotes so it does not expand it.

Without calling `sh -c`, a program invoked in exec form such as `command: ["printf", "%s", "$$HOME"]` receives the literal string `$HOME`; no shell expansion step happens automatically.

## 7. Alpine Lab: Testing Empty, Omitted, and Literal Values

This lab uses an Alpine image so you can verify with `printenv` and `sh`. Create the files **in a dedicated practice directory**:

```text
compose-env-lab/
├── compose.yaml
├── params.env
└── service.env
```

### 7.1. `params.env`: Interpolation Source

```dotenv
LAB_EMPTY=
LAB_GREETING=hello
```

Make sure `LAB_MISSING` and `REMOVE_ME` do not exist in your shell or this file. In Bash/Zsh:

```bash
unset LAB_MISSING REMOVE_ME
```

In PowerShell:

```powershell
Remove-Item Env:LAB_MISSING -ErrorAction SilentlyContinue
Remove-Item Env:REMOVE_ME -ErrorAction SilentlyContinue
```

If your shell already has a non-empty `LAB_EMPTY`, unset it or reset it to an empty string so lab results are not overridden.

### 7.2. `service.env`: Runtime Environment Source

```dotenv
FROM_FILE=from-service-env
EMPTY_FROM_FILE=
NAME_ONLY_FROM_FILE
REMOVE_ME=from-file-but-should-be-removed
LITERAL_FROM_FILE='abc$HOME${TOKEN}'
```

### 7.3. `compose.yaml`: Verifying with One Service

```yaml
name: env-state-lab

services:
  inspector:
    image: alpine:3.21
    env_file:
      - ./service.env
    environment:
      EXPLICIT_EMPTY: ""
      KEEP_EMPTY: "${LAB_EMPTY-DEFAULT_A}"
      REPLACE_EMPTY: "${LAB_EMPTY:-DEFAULT_B}"
      FALLBACK_FOR_MISSING: "${LAB_MISSING-DEFAULT_C}"
      GREETING: "${LAB_GREETING:-hello}"

      # With no external source, this variable becomes unset:
      REMOVE_ME:

      # Values that must preserve $:
      LITERAL_BRACES: "$${NAME}"
      LITERAL_PRICE: "price=$$5"
    command: ["sleep", "3600"]
```

| Variable in Container | Expected Result | Reason |
|---|---|---|
| `EXPLICIT_EMPTY` | `""` | Explicitly empty. |
| `KEEP_EMPTY` | `""` | `LAB_EMPTY` is set to empty; `-` preserves it. |
| `REPLACE_EMPTY` | `DEFAULT_B` | `:-` uses the default when empty. |
| `FALLBACK_FOR_MISSING` | `DEFAULT_C` | `LAB_MISSING` is unset. |
| `GREETING` | `hello` | Present in `params.env`. |
| `FROM_FILE` | `from-service-env` | Present in `service.env`. |
| `EMPTY_FROM_FILE` | `""` | `KEY=` line. |
| `NAME_ONLY_FROM_FILE` | **Unset** | Name-only line. |
| `REMOVE_ME` | **Unset** | Unresolved value in `environment` overrides `env_file`. |
| `LITERAL_FROM_FILE` | `abc$HOME${TOKEN}` | Single quotes in standard env file. |
| `LITERAL_BRACES` | `${NAME}` | Compose converts `$$` to `$`. |
| `LITERAL_PRICE` | `price=$5` | Compose converts `$$` to `$`. |

### 7.4. Start Up and Verify

From the `compose-env-lab` directory:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose --env-file params.env config --quiet
docker compose --env-file params.env up -d
docker compose --env-file params.env ps
```

`config --quiet` validates configuration without printing the environment. Full `docker compose config` can display interpolated variables, including secrets if a project uses them; never paste production output into public logs or issues.

Verify a variable that **exists but is empty**:

```bash
docker compose --env-file params.env exec inspector sh -c 'printf "EXPLICIT_EMPTY=<%s>\n" "$EXPLICIT_EMPTY"'
docker compose --env-file params.env exec inspector sh -c 'printenv EXPLICIT_EMPTY >/dev/null && echo present'
```

Expected output:

```text
EXPLICIT_EMPTY=<>
present
```

Verify an **unset** variable:

```bash
docker compose --env-file params.env exec inspector sh -c 'if printenv REMOVE_ME >/dev/null; then echo present; else echo absent; fi'
```

Expected output: `absent`.

Verify fallback and literal variables:

```bash
docker compose --env-file params.env exec inspector printenv REPLACE_EMPTY
docker compose --env-file params.env exec inspector printenv FALLBACK_FOR_MISSING
docker compose --env-file params.env exec inspector printenv GREETING
docker compose --env-file params.env exec inspector printenv LITERAL_BRACES
docker compose --env-file params.env exec inspector printenv LITERAL_PRICE
docker compose --env-file params.env exec inspector printenv LITERAL_FROM_FILE
```

Output in order:

```text
DEFAULT_B
DEFAULT_C
hello
${NAME}
price=$5
abc$HOME${TOKEN}
```

For `KEEP_EMPTY`, check:

```bash
docker compose --env-file params.env exec inspector sh -c 'printf "KEEP_EMPTY=<%s>\n" "$KEEP_EMPTY"'
```

Expected output: `KEEP_EMPTY=<>`.

If results differ, check shell variables overriding `LAB_EMPTY`, the selected `env_file`, the Docker context, or whether the container was not recreated after changes.

### 7.5. Clean Up the Environment

```bash
docker compose --env-file params.env down
```

The lab does not need a named volume. In real stacks, `down` normally keeps named volumes by default; `down -v` can delete data. **Do not use `-v` just to fix environment variable issues.**

## 8. Relating to PostgreSQL, Healthchecks, and Secrets

Example **design pattern** for an API connecting to a database:

```yaml
services:
  api:
    image: example-api:dev
    environment:
      APP_ENV: "${APP_ENV:-development}"
      LOG_PREFIX: "${LOG_PREFIX-}"
      DB_HOST: db
      DB_NAME: "${DB_NAME:?Set DB_NAME}"
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: "${DB_NAME:?Set DB_NAME}"
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
```

This is **not a ready-to-run lab**: it requires an `example-api:dev` image, a program that knows how to read secret files, valid secret sources, and suitable deployment configuration. Key points:

- `LOG_PREFIX` can intentionally be empty thanks to the `-` operator.
- `DB_NAME` must be non-empty thanks to `:?`; Compose catches errors while reading configuration.
- `API_TOKEN_FILE` and `POSTGRES_PASSWORD_FILE` are secret file **paths**, not secret values in the environment.
- `$$POSTGRES_DB` ensures the healthcheck shell uses the **runtime** variable inside the container, rather than reading from the machine running Compose.
- `depends_on` with `service_healthy` waits for the DB at startup, though the API still needs retries if DB/network connectivity drops later.
- The named volume `db_data` persists data across container lifecycles; changing the PostgreSQL initialization password file does not automatically change the password of an account created during a prior initialization.

**Security:** values in `environment` and `docker compose config` output can be observed. Use `secrets`/secret managers for real passwords, and never commit plaintext files or print tokens into logs. For secrets, verify permissions/existence instead of printing raw values.

## 9. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Resolution |
|---|---|---|
| `VAR` is declared but the app says missing | `VAR:`/`- VAR` was not resolved | If empty is wanted, write `VAR: ""`; if required, use `:?`. |
| Empty variable does not use default | Using `${VAR-default}` | Switch to `${VAR:-default}` to fall back on empty as well. |
| Variable in `.env` does not appear in container | File only supplies interpolation values | Put the variable into service `environment` or `env_file`. |
| Variable from `env_file` disappears | `environment` overrides it with empty or unresolved | Remove the overriding key or set an explicit value. |
| String containing `$` is altered | Compose performs interpolation | Escape with `$$` in YAML; use literal/raw appropriately in env files. |
| Value from raw `env_file` still has quotes | Raw mode preserves characters differently from standard parser | Write the raw file with the exact string desired. |
| `"false"` is treated as true by the app | App only checks for non-empty string | Parse booleans properly. |
| CI differs from laptop despite same `params.env` | Shell/runner overrides value (possibly with empty) | Check sources and precedence order. |
| Changed `env_file` but runtime stays old | Container has not been recreated | Run `docker compose up -d` and verify. |
| Changed password in env but DB password unchanged | Data already initialized in named volume | Change password through the DB; do not blindly delete volumes. |

### Controlled Inspection Workflow

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps
```

When you are certain the variable to check is **non-sensitive**, you can use `docker compose exec <service> printenv VARIABLE`. For secrets, do not print directly; check secret-loading status per operational policy instead.

## 10. Compose Checklist for Dev and CI

1. Classify variables: **optional/absent**, **nullable/empty**, or **must be non-empty**.
2. Choose `-`/`:-` or `?`/`:?` operators matching your requirements.
3. Distinguish interpolation sources (`.env`/`--env-file`) from runtime sources (`services.*.env_file`).
4. Check whether an `environment` key of the same name is overriding `env_file`.
5. For literal dollar signs in YAML use `$$`; in env files understand single quotes/raw mode.
6. Quote numbers and booleans; parse them properly in the application.
7. Never put real secrets in Compose YAML, Dockerfiles, or Git.
8. Confirm the right Engine/context and project when multiple environments exist.
9. After runtime environment changes, recreate containers as needed and verify the result.
10. Never delete named volumes merely because a variable value was wrong.

## 11. Self-Check Exercises

**Question 1.** If `B` does not exist in the external environment, how do these two declarations differ?

```yaml
environment:
  A: ""
  B:
```

**Answer:** `A` exists with an empty string; `B` is unset.

**Question 2.** `APP_PREFIX=""`. Compare:

```yaml
environment:
  X: "${APP_PREFIX-default}"
  Y: "${APP_PREFIX:-default}"
```

**Answer:** `X=""`, `Y="default"`.

**Question 3.** To pass the exact string `abc$HOME${TOKEN}`, what do you write in YAML?

```yaml
environment:
  TEST_LITERAL: "abc$$HOME$${TOKEN}"
```

**Answer:** `$$` prevents Compose from interpolating dollar signs. This is an illustrative string; real secrets should use secret files or a secret manager.

**Question 4.** `params.env` has `API_PORT=9000` and is used only in `ports`. Does the process automatically receive `API_PORT`?

**Answer:** No. Port interpolation does not automatically pass the variable to runtime.

**Question 5.** `service.env` has `MODE=production`, yet `environment.MODE: ""`. What does runtime receive?

**Answer:** `MODE=""` because `environment` overrides `env_file`.

**Question 6.** In `service.env`, how do `MISSING_KEY` and `EMPTY_KEY=` differ?

**Answer:** `MISSING_KEY` is unset, while `EMPTY_KEY` is set to empty.

**Question 7.** Why is `echo "$$HOME"` needed in a Compose `sh -c` command to print `HOME` from inside the container?

**Answer:** Compose converts `$$HOME` to `$HOME`; then the shell inside the container interpolates the runtime `HOME` value.

---

## References

- [Docker Docs — Environment variables in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — environment and env_file](https://docs.docker.com/reference/compose-file/services/#environment)
- [Docker Docs — env_file and format raw](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)

**Remember:** **unset differs from empty, and empty differs from literal**. `KEY: ""`/`KEY=` creates an empty variable; a valueless variable name can become unset; `-` differs from `:-` and `?` differs from `:?`; `$$` preserves literal dollar signs in Compose YAML. Always compare interpolation sources against the container's actual environment and protect sensitive data.
