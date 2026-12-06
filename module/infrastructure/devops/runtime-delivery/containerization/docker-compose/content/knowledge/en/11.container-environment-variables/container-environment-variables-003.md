# Comparing Precedence Across CLI Options, `environment`, `env_file`, and Image `ENV` in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Container Environment Variables  
> **Lesson:** Comparing Precedence Across CLI Options, `environment`, `env_file`, and Image `ENV`

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **variables used to interpolate the Compose file** from **environment variables that the container process actually receives**.
2. Determine the precedence order across the `docker compose run -e` CLI option, `environment`, service `env_file`, and `ENV` in the Dockerfile/image.
3. Explain how values from the shell or `.env` participate in interpolation without automatically becoming variables inside the container.
4. Analyze conflicts when the same variable name appears across multiple layers, including empty values, unset variables, and multiple `env_file` entries.
5. Inspect configuration with `docker compose config`, container environments with `docker compose exec`/`run`, and image metadata with `docker image inspect`.
6. Build a development stack with a Dockerfile, an application service, PostgreSQL, an internal network, a named volume, a secret, and a healthcheck to reproduce this scenario on a laptop or in CI.
7. Avoid accidentally leaking secrets through environment variables, logs, or inspect output.

## 1. The Main Question: When Multiple Values Exist for the Same Variable, Which One Wins?

Suppose the application image is built with:

~~~dockerfile
ENV APP_MODE=image
~~~

Meanwhile, a `runtime.env` file contains:

~~~dotenv
APP_MODE=env-file
~~~

In `compose.yaml`, the service has:

~~~yaml
services:
  app:
    image: example-app:dev
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: compose-environment
~~~

When the `app` service container is created from this configuration, `APP_MODE` has the value **`compose-environment`**. Reason: `environment` declared directly on the service takes precedence over the variable of the same name in `env_file`; both override the `ENV` value built into the image.

If you create **a one-off container** with the command:

~~~bash
docker compose run --rm -e APP_MODE=cli app printenv APP_MODE
~~~

the displayed value will be **`cli`**. The `-e` option on `docker compose run` has the highest precedence for **the one-off container created by that command**.

However, this command **does not change** the `APP_MODE` value of a container already started with `docker compose up -d`. This is a very common point of confusion when diagnosing issues.

### Why Must You Know the Precedence Order?

In a multi-container stack, the same configuration setting can come from several places:

- The application team's Dockerfile sets defaults using `ENV`.
- An `env_file` holds settings for development or integration testing.
- `environment` overrides certain critical variables for a service.
- The CI shell provides variables to interpolate dynamic values.
- `docker compose run -e` tests a specific case without modifying the rest of the stack.

Without distinguishing these layers, a service connectivity failure might be blamed on networking or healthchecks, when the real cause is the container process receiving the wrong `DB_HOST`, `APP_MODE`, or application port.

## 2. Two Separate Stages: Compose Interpolation and Container Environment Creation

This is the most important mental model of the lesson.

### Stage A — Compose Reads and Interpolates Configuration

Compose processes `${VARIABLE}` expressions in YAML. Interpolation sources typically include shell variables, the default `.env` file, or a file selected via `--env-file` per Compose's own rules.

Example:

~~~dotenv
# .env — used by Compose for interpolation
APP_MODE=local
~~~

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Compose replaces `${APP_MODE:-development}` with `local` when reading the YAML, and then passes `APP_MODE=local` to the process when creating the container.

**Why is the variable present in the container?** Because `environment` **referenced** the variable and passed the interpolated result into the service configuration; **not** because merely having `APP_MODE=local` in `.env` causes the container to receive it automatically.

### Stage B — Docker Creates the Environment for the Container Process

At this stage, Docker/Compose combines:

- `ENV` baked into the image.
- Variables read from the service's `env_file`.
- Variables in the service's `environment` after interpolation.
- `-e` overrides when creating a container via `docker compose run`.

The result is provided to the process running inside the container as `KEY=VALUE` pairs.

~~~mermaid
flowchart TD
    SH["Shell + .env / --env-file"] --> INT["Compose interpolates values in YAML"]
    Y["compose.yaml"] --> INT
    INT --> SERV["Interpolated service configuration"]
    DF["Dockerfile ENV / image ENV"] --> ENV["Container environment"]
    FILE["service env_file"] --> ENV
    SERV -->|"service environment"| ENV
    CLI["docker compose run -e"] -->|"override for one-off container"| ENV
    ENV --> PROC["Application process inside container"]
~~~

**Remember:** `.env` and the CLI `--env-file` are sources for Compose interpolation; `env_file` **inside a service** is an input for the container environment. They may use files with similar contents, but they are not the same mechanism.

## 3. Precedence Table for Container Environment Variables

Docker Compose documentation describes the sources in order of precedence, from highest to lowest:

| Level | Source | How to Understand It |
| --- | --- | --- |
| **1 — Highest** | `docker compose run -e KEY=VALUE` or `--env KEY=VALUE` | Overrides for the **one-off container** created by the `run` command |
| **2** | Values pulled from the shell or an env file **via interpolation** and placed into `environment` or `env_file` | Shell/`.env` only take effect because the service configuration uses those values |
| **3** | Values declared directly in the service's `environment` | E.g., `APP_MODE: development` |
| **4** | Values declared in the service's `env_file` | E.g., `APP_MODE=dev` in `runtime.env` |
| **5 — Lowest** | `ENV` built into the image (from Dockerfile or base image) | Default value when none of the higher layers supply the same variable |

The table above helps identify where values originate. When resolving conflicts **in a real service configuration**, apply these clear rules:

1. **`run -e KEY=VALUE` wins** for the container created by `run`, even if that key exists in other layers.
2. **`environment` beats `env_file`** for the same key, even when the value in `environment` is an empty string.
3. **`env_file` beats image `ENV`** if the file provides that key.
4. **Image `ENV` is preserved** if no service/CLI source overrides or unsets the key.
5. **The shell or `.env` does not automatically override image `ENV`** if the service does not reference or pass those variables into the container.

The row "interpolated from shell/file" at level 2 does not mean there is an automatic environment layer added to every container: interpolation must flow through the configuration Compose uses. Inside `environment` and `env_file`, inspect **the service's effective value** before concluding which source wins.

### Single-Key Example Table

Suppose the image has `APP_MODE=image` and the runtime file has `APP_MODE=env-file`.

| Container Creation Config | Resulting `APP_MODE` | Reason |
| --- | --- | --- |
| Neither `environment` nor `env_file` | `image` | Only the image default remains |
| Has `env_file` | `env-file` | Runtime file beats the image |
| Has `env_file` and `environment: {APP_MODE: literal}` | `literal` | Service `environment` beats the file |
| Has `environment: {APP_MODE: "${APP_MODE:-dev}"}`, shell has `APP_MODE=ci` | `ci` | Compose interpolates `ci` into service `environment` |
| Uses `environment: APP_MODE: literal`, while shell has `APP_MODE=ci` | `literal` | No reference allowing the shell to override the literal |
| `run -e APP_MODE=cli` on a service with `environment` | `cli` | CLI override for the one-off container |

This table is a reasoning framework for every service, from APIs to workers or databases.

## 4. `ENV` in Dockerfile: The Image's Default Layer

### 4.1. Building an Image with Default Values

Example Dockerfile:

~~~dockerfile
FROM alpine:3.21

ENV APP_MODE=image
ENV LOG_LEVEL=error
ENV ONLY_IMAGE=from-image
ENV EMPTY_VALUE=from-image

CMD ["sleep", "3600"]
~~~

When running a container **without overrides of the same names**, the process receives the `ENV` values.

Key distinctions:

- `ENV` is stored in the image's metadata and used as defaults when creating containers.
- `ENV` can be inherited from a base image and overridden by the current Dockerfile.
- `ENV` **differs from `ARG`**: `ARG` is a build-time parameter; it does not automatically create a runtime variable in the container.
- `ENV` values are not secrets. Anyone permitted to inspect the image can read this metadata via `docker image inspect`.

### 4.2. Inspecting Image Metadata

Suppose the image is tagged `env-precedence-probe:dev`:

~~~bash
docker image inspect env-precedence-probe:dev --format '{{json .Config.Env}}'
~~~

This returns the list of variables attached to the image, which may include `PATH` and variables declared by the base image.

**Do not confuse them:** image metadata does not necessarily match the actual environment of a created container, because Compose can override many keys when starting the container. To confirm runtime values, you must inspect the container.

## 5. `env_file` in a Service: Loading Runtime Config from Files

### 5.1. Declaring One File

Example `config/runtime.env`:

~~~dotenv
APP_MODE=from-env-file
LOG_LEVEL=warning
ONLY_ENV_FILE=from-file
EMPTY_VALUE=from-file
~~~

Configuration:

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
~~~

Result for `app` when running:

| Key | Value | Source |
| --- | --- | --- |
| `APP_MODE` | `from-env-file` | `config/runtime.env` |
| `LOG_LEVEL` | `warning` | `config/runtime.env` |
| `ONLY_ENV_FILE` | `from-file` | `config/runtime.env` |
| `EMPTY_VALUE` | `from-file` | `config/runtime.env` |
| `ONLY_IMAGE` | `from-image` | Image, because the file does not override this key |

`env_file` is usually suited for multiple non-sensitive variables serving a service. Relative paths in `env_file` are resolved by Compose per Compose-file/project rules; do not confuse them with the path of the CLI `--env-file` option, which is resolved relative to the command's working directory.

### 5.2. Multiple Files: Later File Wins Within `env_file`

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/common.env
      - ./config/ci.env
~~~

`config/common.env`:

~~~dotenv
APP_MODE=common
LOG_LEVEL=info
CACHE_ENABLED=true
~~~

`config/ci.env`:

~~~dotenv
APP_MODE=ci
LOG_LEVEL=debug
~~~

When no `environment` override exists, the result is:

- `APP_MODE=ci` and `LOG_LEVEL=debug` because **`ci.env` comes later** and overrides them.
- `CACHE_ENABLED=true` is kept from `common.env` because the second file does not replace that key.

A later file **does not wipe out** all keys from an earlier file; it only affects the keys it declares.

### 5.3. A Service `env_file` Is Not the "Default `.env`"

The two forms below have different meanings:

~~~bash
docker compose --env-file config/ci.env config
~~~

The `--env-file` flag on the **CLI** selects the source Compose uses to interpolate YAML.

~~~yaml
services:
  app:
    env_file:
      - ./config/ci.env
~~~

The `env_file` field on the **service** instructs Compose to pass the `KEY=VALUE` pairs in that file **to the container**. You can intentionally use the same file for both purposes, but do not conflate them or rely on them having similar names.

### 5.4. Notes on Advanced Env File Options

Some Compose versions support the long-form syntax for `env_file` with `path`, `required`, or `format`. When using advanced options, check the actual Compose version on developer machines and CI. This lesson focuses on **variable source precedence**, so examples use the common `- ./config/runtime.env` syntax to avoid unnecessary version requirements.

## 6. `environment`: Intentional Overrides at the Service Level

Both syntaxes below can represent the same variables:

**Mapping form:**

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    environment:
      APP_MODE: development
      LOG_LEVEL: "info"
~~~

**List form:**

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    environment:
      - APP_MODE=development
      - LOG_LEVEL=info
~~~

Mappings are easier to read when there are many keys; `KEY=VALUE` lists fit teams accustomed to env formats. Runtime values are received by the process as strings. In mapping form, **put quotes** around `"false"`, `"5432"`, and values that YAML might interpret as booleans/numbers.

### 6.1. `environment` Beats `env_file` Even When Empty

Suppose `config/runtime.env` has:

~~~dotenv
APP_MODE=from-file
LOG_LEVEL=warning
EMPTY_VALUE=from-file
~~~

And the service has:

~~~yaml
services:
  app:
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
    environment:
      APP_MODE: from-environment
      LOG_LEVEL: "info"
      EMPTY_VALUE: ""
~~~

The container will have:

~~~text
APP_MODE=from-environment
LOG_LEVEL=info
EMPTY_VALUE=
~~~

The line `EMPTY_VALUE: ""` **does not mean skip the key** and fall back to `env_file`. It overrides it with an **intentional empty string**. If the application treats an empty value as invalid configuration, catch the error or use `${VARIABLE:?message}` where appropriate.

### 6.2. Missing Value Differs from Empty Value

Compare two situations:

~~~yaml
environment:
  EMPTY_VALUE: ""
~~~

Here the key has an **empty string** value.

~~~yaml
environment:
  OPTIONAL_VALUE:
~~~

Here no value is **explicitly specified**. Compose will attempt to resolve `OPTIONAL_VALUE` from the configuration environment when applying this syntax; if no value is found, the variable may be **unset** inside the container. Do not assume `OPTIONAL_VALUE:` means an empty string.

A practical check:

~~~bash
docker compose exec app sh -c 'printenv EMPTY_VALUE; echo "empty rc=$?"'
docker compose exec app sh -c 'printenv OPTIONAL_VALUE; echo "optional rc=$?"'
~~~

- `printenv EMPTY_VALUE` when the variable exists but is empty typically prints a blank line and returns exit code 0.
- `printenv OPTIONAL_VALUE` when the variable does not exist typically returns a nonzero exit code.

This distinction matters for applications where **unset** triggers an internal default, while **empty** is interpreted as an explicitly supplied value.

## 7. `docker compose run -e`: CLI Override for a One-Off Container

The `run` command creates a **one-off container** from the service configuration and allows overriding its environment:

~~~bash
docker compose run --rm -e APP_MODE=from-cli app printenv APP_MODE
~~~

`-e APP_MODE=from-cli` beats `environment`, `env_file`, and image `ENV` for **the new container created by this command**.

### 7.1. Do Not Confuse `run` with `up`

| Command | Main Behavior | Overrides Existing Container Environment? |
| --- | --- | --- |
| `docker compose up -d app` | Creates/runs the stack's service container | Applies service configuration when the container is created/recreated |
| `docker compose run --rm -e APP_MODE=cli app ...` | Creates a one-off container and runs the specified command | **Does not** alter the service container created by `up` |
| `docker compose exec app printenv APP_MODE` | Runs a command inside an already running service container | Observes runtime value for the new command |
| `docker compose exec -e APP_MODE=probe app printenv APP_MODE` | Supplies a variable to **the new exec command** | Does not modify PID 1's environment or other containers |

For example, after `up -d` creates `app` with `APP_MODE=local`:

~~~bash
docker compose run --rm -e APP_MODE=cli app printenv APP_MODE
docker compose exec app printenv APP_MODE
~~~

The outputs may be `cli` and `local` respectively. That is completely normal: the two commands inspect **two different containers**.

### 7.2. Use `-e KEY` When Pulling a Value from the Calling Environment

Besides `-e KEY=VALUE`, Compose supports a valueless declaration, for example:

~~~bash
docker compose run --rm -e APP_MODE app printenv APP_MODE
~~~

Where applicable, Compose resolves the value from the invoking environment/interpolation source. To test **a deterministic expected value**, especially in CI, prefer `-e APP_MODE=known-value` rather than relying on hard-to-see shell state. When a variable is unset, unset behavior may differ from explicitly passing an empty string.

### 7.3. Use `--no-deps` When Inspecting Only One Service's Environment

If a service depends on a database, a `run` command may start the dependency. When you only want to inspect the image/service variables, you can use:

~~~bash
docker compose run --rm --no-deps -e APP_MODE=cli app printenv APP_MODE
~~~

`--no-deps` avoids starting dependent services for that check. This reduces unnecessary work; it is **not** how to run integration tests, because the real database will not be prepared by this command alone.

## 8. Full Hands-On: Verifying Each Precedence Layer on a Compose Stack

The lab uses:

- A `probe` service built from a Dockerfile to provide image-layer `ENV` variables.
- A `config/runtime.env` file to supply variables via `env_file`.
- `environment` on `probe` to override selected keys.
- `docker compose run -e` to observe CLI overrides.
- PostgreSQL using a secret and a named volume, connected to `probe` over an internal network. The database has a healthcheck to illustrate a multi-service development stack.

The primary goal is controlled observation of **runtime variables**; this lesson does not require an API connecting to the database via SQL.

### 8.1. Directory Structure

~~~text
env-precedence-lab/
├── compose.yaml
├── .env.example
├── .env
├── .gitignore
├── probe/
│   ├── Dockerfile
│   └── .dockerignore
├── config/
│   └── runtime.env
└── secrets/
    └── db_password.txt
~~~

Create the directories before populating files. **Bash/Zsh:**

~~~bash
mkdir -p env-precedence-lab/probe env-precedence-lab/config env-precedence-lab/secrets
cd env-precedence-lab
printf '%s' 'demo-local-password' > secrets/db_password.txt
~~~

**PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force env-precedence-lab\probe | Out-Null
New-Item -ItemType Directory -Force env-precedence-lab\config | Out-Null
New-Item -ItemType Directory -Force env-precedence-lab\secrets | Out-Null
Set-Location env-precedence-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'demo-local-password',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

The example password is for local use only; in real projects, provision secrets through a proper management system and never commit them to Git.

### 8.2. `probe/Dockerfile`

~~~dockerfile
FROM alpine:3.21

ENV APP_MODE=image
ENV LOG_LEVEL=error
ENV ONLY_IMAGE=from-image
ENV ONLY_ENV_FILE=from-image-fallback
ENV EMPTY_VALUE=from-image

CMD ["sleep", "3600"]
~~~

These values are stored in the image and form the lowest precedence tier when Compose passes variables of the same name.

### 8.3. `probe/.dockerignore`

~~~dockerignore
.git
.env
*.log
secrets/
~~~

Because the build context for `probe` is `./probe`, `.dockerignore` applies to that directory. The PostgreSQL secret sits outside the context and is not copied into the image.

### 8.4. `config/runtime.env`

~~~dotenv
APP_MODE=from-env-file
LOG_LEVEL=warning
ONLY_ENV_FILE=from-env-file
EMPTY_VALUE=from-env-file
RUNTIME_SOURCE=env-file
~~~

This is the **runtime** file referenced by `env_file` in the `probe` service. It is not the `.env` file automatically used by Compose to interpolate YAML expressions.

### 8.5. `.env.example` and `.env`

Contents of `.env.example`:

~~~dotenv
APP_MODE=local
~~~

Copy it to `.env` before running.

Bash/Zsh:

~~~bash
cp .env.example .env
~~~

PowerShell:

~~~powershell
Copy-Item .env.example .env
~~~

`APP_MODE=local` in `.env` is used in the **interpolation** step of `environment.APP_MODE` in the configuration below. It does not automatically push all variables from `.env` into the container.

### 8.6. `.gitignore`

~~~gitignore
.env
secrets/
~~~

You can commit `.env.example` and `config/runtime.env` when those files **contain no secrets**. Never commit passwords or tokens. Even when `env_file` variables do not hold secrets, inspect file contents before adding them to the repo.

### 8.7. `compose.yaml`

~~~yaml
name: env_precedence_lab

services:
  probe:
    build:
      context: ./probe
      dockerfile: Dockerfile
    image: env-precedence-probe:dev
    env_file:
      - ./config/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-compose-default}"
      LOG_LEVEL: "info"
      EMPTY_VALUE: ""
      RUNTIME_SOURCE: service-environment
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Points to note:

- `probe` uses an image built from the Dockerfile, so it has default `ENV` variables.
- `env_file` loads `runtime.env` into `probe`'s environment.
- `environment.APP_MODE` is **interpolated from `.env` or the shell**; other keys in `environment` are declared directly.
- `LOG_LEVEL` and `RUNTIME_SOURCE` are overridden by `environment` compared to `env_file`.
- `EMPTY_VALUE: ""` overrides with an empty string even though both the file and image have non-empty values.
- `ONLY_ENV_FILE` is not declared in `environment`, so it takes its value from `env_file`.
- `ONLY_IMAGE` is not overridden by the service/CLI, so it continues to come from the image.
- `db` uses a secret file instead of putting the password in `environment`, and the named volume `dbdata` preserves data.
- `depends_on` waits for PostgreSQL's healthcheck when starting `probe`; however, `probe` only runs `sleep` and does not connect to the DB. This is a dependency condition for modeling the stack, **not a SQL test**.
- The database is not published to the host; `probe` can use the `db` hostname on the `backend` network if a program accesses the database.

### 8.8. Expected Result Table Before Running

Suppose the shell **does not** set `APP_MODE` and `.env` contains `APP_MODE=local`:

| Key Inside `probe` | In Image `ENV` | `runtime.env` | Service `environment` | Final Value |
| --- | --- | --- | --- | --- |
| `APP_MODE` | image | from-env-file | `${APP_MODE:-compose-default}` → local | **local** |
| `LOG_LEVEL` | error | warning | info | **info** |
| `ONLY_IMAGE` | from-image | — | — | **from-image** |
| `ONLY_ENV_FILE` | from-image-fallback | from-env-file | — | **from-env-file** |
| `EMPTY_VALUE` | from-image | from-env-file | `""` | **empty** |
| `RUNTIME_SOURCE` | — | env-file | service-environment | **service-environment** |
| `DB_HOST` | — | — | db | **db** |

The `APP_MODE` entry illustrates that **shell/`.env` values can affect runtime via interpolation**. It does not prove `.env` has the power to directly override image `ENV` without being referenced.

### 8.9. Build, Run, and Compare

Inside `env-precedence-lab`:

~~~bash
docker compose config --quiet
docker compose build probe
docker compose up -d
docker compose ps
~~~

After the database is healthy and `probe` is running:

~~~bash
docker compose exec probe printenv APP_MODE
docker compose exec probe printenv LOG_LEVEL
docker compose exec probe printenv ONLY_IMAGE
docker compose exec probe printenv ONLY_ENV_FILE
docker compose exec probe printenv EMPTY_VALUE
docker compose exec probe printenv RUNTIME_SOURCE
docker compose exec probe printenv DB_HOST
~~~

Expected results matching the table:

~~~text
APP_MODE         -> local
LOG_LEVEL        -> info
ONLY_IMAGE       -> from-image
ONLY_ENV_FILE    -> from-env-file
EMPTY_VALUE      -> (blank line)
RUNTIME_SOURCE   -> service-environment
DB_HOST          -> db
~~~

The arrows above are a **summary table of results**, not the literal output of `printenv`: each `printenv KEY` invocation prints only **the value of one key**.

To view all checked variables in one command:

~~~bash
docker compose exec probe sh -c 'env | sort'
~~~

The `env` command may also show other variables supplied by the image/runtime, so do not expect the list to contain only the keys in the table.

### 8.10. Test Overriding via CLI

~~~bash
docker compose run --rm --no-deps -e APP_MODE=from-cli probe printenv APP_MODE
docker compose exec probe printenv APP_MODE
~~~

The first command is expected to print `from-cli`; the second still prints `local`. Same service, **two different containers**.

Test overriding multiple keys in a one-off container:

~~~bash
docker compose run --rm --no-deps \
  -e APP_MODE=from-cli \
  -e LOG_LEVEL=trace \
  probe sh -c 'printenv APP_MODE; printenv LOG_LEVEL; printenv ONLY_IMAGE'
~~~

Expected output: `from-cli`, `trace`, `from-image`. CLI overrides do not erase variables that were not overridden.

In PowerShell, write the same command **on one line** to avoid confusing Bash line continuations:

~~~powershell
docker compose run --rm --no-deps -e APP_MODE=from-cli -e LOG_LEVEL=trace probe sh -c 'printenv APP_MODE; printenv LOG_LEVEL; printenv ONLY_IMAGE'
~~~

### 8.11. Test Shell Overriding Interpolation Without Overriding Literals

In Bash/Zsh:

~~~bash
APP_MODE=from-shell docker compose config
~~~

In PowerShell:

~~~powershell
$env:APP_MODE = 'from-shell'
docker compose config
Remove-Item Env:APP_MODE
~~~

`environment.APP_MODE` in the effective configuration becomes `from-shell`, because the YAML references `${APP_MODE:-compose-default}`.

If you change the YAML from:

~~~yaml
APP_MODE: "${APP_MODE:-compose-default}"
~~~

to:

~~~yaml
APP_MODE: fixed-literal
~~~

then `APP_MODE` inside the container will be **`fixed-literal`** when recreated, even if the shell has `APP_MODE=from-shell`, because there is no longer any interpolation on that key.

Do not use `docker compose config` to conclude that the **currently running** container has been updated. Allow Compose to recreate the container when configuration changes, then verify with `exec`.

### 8.12. Clean Up the Environment

~~~bash
docker compose down
~~~

This removes containers and networks created by the project while **keeping the named volume `dbdata` by default**. Do not run `docker compose down -v` if you still need PostgreSQL data. When resetting the lab with empty data, delete volumes only after confirming the impact.

## 9. What Do `docker compose config`, `inspect`, and `exec` Tell Us?

Different tools answer different questions.

| Tool | What It Answers | Limitations |
| --- | --- | --- |
| `docker compose config --quiet` | Does the Compose file parse and validate cleanly? | Does not run images, does not verify runtime |
| `docker compose config` | How did Compose merge `environment`/`env_file` values? | Does not display all `ENV` vars from the image and excludes `run -e` overrides not yet run |
| `docker compose config --environment` | Which values does Compose use to **interpolate** YAML? | Not the final list of all variables inside the container |
| `docker image inspect IMAGE --format '{{json .Config.Env}}'` | Which `ENV` variables are baked into the image by default? | Does not show container-creation overrides |
| `docker container inspect CONTAINER_ID` | How did Docker configure the container, including env metadata? | Can expose secrets if configuration contains sensitive values |
| `docker compose exec SERVICE printenv KEY` | Which value does an exec process inside the service container receive for `KEY`? | Does not by itself prove the application re-read variables after startup |
| `docker compose run --rm -e KEY=VALUE SERVICE ...` | How does a one-off container receive CLI overrides? | Does not modify the container created by `up` |

### `config` and Image `ENV` Can Differ

Someone might look at `docker compose config`:

~~~yaml
environment:
  APP_MODE: local
  LOG_LEVEL: info
~~~

and conclude the container only has those two variables. That is incorrect: the image may still have `PATH`, `ONLY_IMAGE`, and other variables from its Dockerfile or base image. `config` reflects the Compose model, while the image and Docker runtime supply the rest.

### When Configuration Changes, Must the Container Be Recreated?

Yes. The environment of an already-started process does not update automatically just because you edited `compose.yaml`, `.env`, or `runtime.env`. After editing, run Compose again to apply the configuration and check whether Compose recreates the container:

~~~bash
docker compose up -d
docker compose ps
docker compose exec probe printenv APP_MODE
~~~

If you need to force recreation in a demo environment:

~~~bash
docker compose up -d --force-recreate probe
~~~

Forcing recreation can interrupt service availability; do not apply it carelessly in shared environments. For stateful applications, data must reside in an appropriate volume with a preservation plan in place.

## 10. Empty Variables, Unset Variables, and Testing Principles

A key can exist in three states:

| State | Example | Typical Meaning |
| --- | --- | --- |
| **Unset** | Key absent from final environment | Application may use an internal default |
| **Set but empty** | `KEY=` | Application receives an empty string |
| **Set with a value** | `KEY=value` | Application receives the string `value` |

These three states do not always carry the same business meaning. For example, `DATABASE_URL=` might break an application, whereas if the variable is absent, the application chooses a local config.

### 10.1. An Empty `environment` Entry Can Shadow a Valid Value

If the runtime file has:

~~~dotenv
DATABASE_HOST=db
~~~

but the YAML contains:

~~~yaml
environment:
  DATABASE_HOST: ""
~~~

then the process receives an empty `DATABASE_HOST`, **not falling back** to `db` from `env_file`. This is how an empty override can break network connectivity even when `db` service DNS and the Compose network are completely healthy.

### 10.2. Operators `:-` and `-` Apply at the Interpolation Step

~~~yaml
environment:
  A: "${A:-default-if-unset-or-empty}"
  B: "${B-default-only-if-unset}"
~~~

- `:-` uses the default when the variable is **unset or empty**.
- `-` uses the default when the variable is **unset**; if the variable exists and is empty, it keeps the empty string.

This is an interpolation rule before container creation. It does not change the runtime rule that `environment` overrides `env_file`.

### 10.3. Using Required Variables to Fail Fast

~~~yaml
environment:
  API_BASE_URL: "${API_BASE_URL:?API_BASE_URL is required}"
~~~

Compose fails immediately during interpolation if `API_BASE_URL` is missing or empty. This works well for non-sensitive but required configuration variables. For secrets, do not put real values into interpolation output or CI logs; use an appropriate secret file mechanism.

## 11. CI, Security, and Container Environment Reproducibility

A stack can work on a laptop yet fail in CI because:

- The CI shell exported a different `APP_MODE` or `DB_HOST` than the developer machine.
- The `.env` file used for interpolation was not provided to the runner.
- The `env_file` used for runtime was not checked out or was placed at a different path.
- The image built in CI came from a Dockerfile with different `ENV` values.
- Compose updated the configuration, but the old container was not recreated.
- Someone tested a variable with `run -e` and assumed `up` would also use that override.

### 11.1. Recommended CI Workflow

1. Check out the exact commit and inspect `compose.yaml` and the Dockerfile.
2. Confirm interpolation sources: shell environment, `.env`, or `--env-file`.
3. Provide the runtime files used by `env_file` at their declared paths.
4. Provision secrets through a secrets management system; avoid baking passwords into image `ENV` or committed configuration files.
5. Run `docker compose config --quiet` with **the exact same flags** that will be used for `up`.
6. Build application images if services have `build`; pin base images/dependencies for reproducibility.
7. Start the stack; wait for appropriate healthchecks, and verify the actual environment using commands that do not print secrets.
8. Run internal connectivity tests between services using Compose hostnames.
9. Collect logs on failure and clean up the right project, protecting volumes containing data that must be kept.

### 11.2. Do Not Use Environment Variables as a Secret Store

Secret values placed directly in `environment`, `env_file`, or Dockerfile `ENV` can be read from container/image metadata, `inspect` output, or debug logs, depending on access permissions. In practice:

- Dockerfile `ENV` is suitable for **non-sensitive** default values.
- `environment` and `env_file` are suitable for **non-sensitive** runtime configuration.
- Passwords and tokens should use a **secrets** mechanism designed and controlled for the environment.
- Images such as PostgreSQL support variables like `POSTGRES_PASSWORD_FILE` to read secrets from files instead of using `POSTGRES_PASSWORD` directly.
- Do not print full `env`, `config`, or `inspect` outputs into CI logs if there is a risk of exposing sensitive data.

### 11.3. Keep Semantics Consistent Between Dev and Test

Use clear variable names, maintain `.env.example` for interpolation, use per-environment runtime files where needed, and avoid relying on accidental shell state. When a required variable must be passed via `environment`, interpolate it cleanly or fail fast; when using `env_file`, document the files and reading order in project documentation.

**Reproducibility is more than identical variable names:** images, Compose configs, secrets, networks, volumes, and database data must all be prepared compatibly. The same YAML file running against a PostgreSQL volume that already holds old data can yield different results.

## 12. Symptom-Based Troubleshooting Table

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Edited Dockerfile `ENV` but container still uses old value | Image was not rebuilt or container was not recreated | `docker compose build`, `up -d --build`, `image inspect`, and `exec` |
| `env_file` has `APP_MODE=ci` but container reports `dev` | `environment` overrides the same key | `docker compose config`, review service YAML |
| Shell has `APP_MODE=ci` but container reports `fixed` | `environment.APP_MODE` declares literal `fixed` | Look for `${...}` expressions; the shell does not override literals automatically |
| `run -e APP_MODE=ci` shows right value but `exec` on `up` container differs | `run` creates a one-off container, leaving the `up` container untouched | Compare `run` and `exec`, inspect service config |
| Container prints an empty string | `environment` sets `""` or interpolation resolves to empty | Check interpolation sources and distinguish empty/unset |
| `env_file` reports file not found | Relative path mismatch or file not provided to CI | Check path relative to Compose project and file existence |
| Second file's value does not win | File was listed earlier or `environment` overrides it | Check `env_file` ordering and service `environment` |
| `docker compose config` does not list image variable `ONLY_IMAGE` | `config` does not show every `ENV` baked into the image | Use `docker image inspect` and `exec` |
| `docker compose config --environment` differs from `printenv` | One inspects Compose interpolation sources, the other inspects runtime env | Clarify which stage you are inspecting |
| Container cannot connect to `db` | `DB_HOST` overridden to wrong/empty value, or DB/network not ready | Check `exec printenv DB_HOST`, service DNS, `ps`, and `logs` |
| CI leaks password during debugging | `env`/`inspect`/`config` printed secret values | Stop printing sensitive values, rotate leaked secrets if needed, move to a secret mechanism |
| `exec -e` makes a command succeed while the app still fails | `exec -e` only alters the exec'd command's environment | Update service config and recreate the container as needed |

### Safe Diagnostic Sequence

~~~text
Which variable has the wrong value?
              │
              ▼
Check interpolation expressions in Compose
              │
              ▼
Check service environment and env_file
              │
              ▼
Check ENV in the image
              │
              ▼
Determine whether run -e / exec -e is in use
              │
              ▼
docker compose config + image inspect + exec printenv KEY
              │
              ▼
If needed, rebuild/recreate and test application behavior
~~~

`docker compose config` is helpful, but it does not replace `inspect` and real testing. Nor should a successful `printenv` command be taken as proof that the application connected to the database properly: the application may use a different variable, cache config at startup, or hit authentication/network errors.

## 13. End-of-Lesson Exercises

**Exercise 1 — Calculate precedence outcomes.** The image has `COLOR=image`; `env_file` sets `COLOR=file`; `environment` sets `COLOR=compose`. What is the value of `COLOR` inside a container created by `up`? When running `docker compose run --rm -e COLOR=cli app printenv COLOR`, which value appears?

**Exercise 2 — Shell does not beat a literal automatically.** `.env` has `APP_MODE=local`, the shell has `APP_MODE=ci`, yet the service declares `APP_MODE: fixed`. What is the runtime value? What expression should replace `fixed` so the shell can influence the variable via interpolation?

**Exercise 3 — Later file wins.** `common.env` has `LEVEL=info`, `FEATURE=true`; `ci.env` has `LEVEL=debug`. With `env_file: [./common.env, ./ci.env]` and no `environment` entries for those two keys, what is the result?

**Exercise 4 — Empty string.** `runtime.env` has `EMPTY_VALUE=from-file`; the image has `EMPTY_VALUE=image`; the service declares `EMPTY_VALUE: ""`. Does `printenv EMPTY_VALUE` print the value from the file? Is the variable set to empty or unset?

**Exercise 5 — Where does each source live?** Compare `docker compose config --environment`, `docker compose config`, `docker image inspect`, and `docker compose exec app printenv APP_MODE`. Explain how the data returned by each command differs.

**Exercise 6 — Full hands-on lab.** Create the files from section 8, build and run the stack, and verify all seven keys from the result table using `printenv`. Record which keys came from the image, the runtime file, and `environment`.

**Exercise 7 — One-off CLI.** Run `docker compose run --rm --no-deps -e APP_MODE=cli ...` followed by `docker compose exec probe printenv APP_MODE`. Why do the outputs differ? Try `docker compose exec -e APP_MODE=temporary probe ...` and explain its scope of effect.

**Exercise 8 — Investigate CI.** On the runner, the shell has `APP_MODE=ci`, `runtime.env` contains `APP_MODE=runtime-file`, and `compose.yaml` specifies `APP_MODE: "${APP_MODE:-dev}"`. What does the container receive? Propose a verification method that does not print secrets.

**Exercise 9 — Security rule.** Someone suggests putting the PostgreSQL password into the Dockerfile via `ENV POSTGRES_PASSWORD=...`. Explain the risks and propose providing the password via a secret file in the Compose stack.

**Exercise 10 — Real-world scenario.** An API receives `DB_HOST=""` even though the runtime file has `DB_HOST=db` and the Docker network is working. Outline the diagnostic order from `environment`, interpolation, and runtime files to application state, and explain why this error is not necessarily a Docker DNS issue.

**Completion Criteria:** You accurately compute variable values in conflicts across CLI, `environment`, `env_file`, and image `ENV`, distinguish unset from empty, and use the Compose CLI to prove results both before and after starting containers.

## Conclusion

When determining environment variables **inside a container**, remember: **`docker compose run -e` has the highest precedence for a one-off container; service `environment` overrides `env_file`; `env_file` overrides default image `ENV`**. The shell and `.env` are not an automatic runtime layer: they affect the container only when values are interpolated or placed into service configuration. Mastering these layers explains why the same application can receive different configurations on a laptop versus CI, allowing you to operate multi-service stacks with networks, volumes, secrets, and healthchecks in a controlled, reproducible, and easy-to-debug manner.
