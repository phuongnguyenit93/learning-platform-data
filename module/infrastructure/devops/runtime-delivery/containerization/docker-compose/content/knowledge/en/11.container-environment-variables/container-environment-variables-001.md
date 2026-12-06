# Declaring `environment` Using a Mapping or a List in Docker Compose

## Learning Objectives

In a multi-container application, each service needs its own configuration details: database connection address, run mode, log level, retry count, or feature flags. Docker Compose uses the `services.<service-name>.environment` attribute to declare **environment variables provided to the process inside the container**.

Two common ways of writing this share the same goal:

- **Mapping:** each variable name is a YAML key, with its value placed after a colon.
- **List (sequence):** each element is a `KEY=VALUE` string or just `KEY`.

This lesson belongs to the **Container Environment Variables** chapter in the Docker Compose module. After completing it, you will be able to:

1. Write both forms of `environment` and convert between them without changing their meaning.
2. Distinguish between a variable **with a value**, a variable **with an empty value**, and a variable **not passed into the container**.
3. Understand the relationship between `environment`, `env_file`, `.env`, host environment variables, and `docker compose run -e`.
4. Avoid YAML pitfalls when using `true`, `false`, numbers, colons, equal signs, and `${VAR}` interpolation.
5. Verify whether variables actually enter the container using `docker compose config` and `docker compose exec`.
6. Use appropriate secret mechanisms for passwords/tokens, combining configuration variables with networks, volumes, and healthchecks in a development/integration-testing stack.

> Examples use Docker Compose v2 (`docker compose`), with Docker Engine running and the machine able to pull images. The content focuses on **container runtime variables**, not merely substitution values in the YAML file.

## 1. The Nature of `environment`

Suppose the `web` service needs three variables: `APP_MODE=development`, `LOG_LEVEL=info`, and `RETRY_COUNT=3`. When the container is created, Compose places these name–value pairs into the environment of the main process. The application can read them through an appropriate API, such as `os.getenv` in Python or `process.env` in Node.js.

Key point: **Environment variables are strings**, not programming-language boolean or integer objects. If Python reads `RETRY_COUNT`, the initial result is the string `"3"`; the application must handle type conversion and value validation itself.

~~~mermaid
flowchart LR
    A["compose.yaml<br/>services.web.environment"] --> C["Compose reads/normalizes<br/>configuration"]
    B[".env, --env-file, or<br/>host variables for interpolation"] --> C
    C --> D["Docker Engine<br/>creates container"]
    D --> E["web process receives<br/>APP_MODE, LOG_LEVEL, RETRY_COUNT"]
    F["Service env_file"] --> C
~~~

| Declaration Location | Effect |
|---|---|
| `services.web.environment` | Explicitly lists variables to be passed to the `web` container. |
| `services.web.env_file` | Loads multiple variable pairs from a file to pass to the `web` container; `environment` takes higher precedence when names match. |
| `.env` file used by Compose for interpolation | Supplies values for `${NAME}` expressions in the Compose model; does not automatically inject all variables into every container. |
| Variables already set in the shell invoking Compose | Can be used as an interpolation source and to resolve `environment` entries that specify only a name. |
| `services.web.secrets` | Provides secret files to authorized containers; more suitable for passwords/tokens when supported by the application. |

`environment` is a **per-service** attribute. If `web` has `LOG_LEVEL=debug`, `worker` does not automatically receive that variable. To share the same settings across two services, you must declare them for both or organize shared files/configurations according to Compose rules.

## 2. Method 1 — Mapping: `KEY: VALUE`

The mapping form is a YAML object:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    environment:
      APP_MODE: "development"
      LOG_LEVEL: "info"
      RETRY_COUNT: "3"
      FEATURE_ENABLED: "false"
~~~

Here, the four variable names are keys under `environment`. Each value is passed into the container environment as text. This syntax works well when you want to scan many variables quickly, compare configurations in code reviews, and use long interpolated values.

### 2.1. Values Can Contain Special Characters

~~~yaml
environment:
  API_URL: "http://api:8000/v1"
  DISPLAY_NAME: "Compose development stack"
  REQUEST_HEADER: "X-Lab: enabled"
  RETRY_POLICY: "initial=2;max=5"
~~~

Put quotes around values containing `:`, spaces, or characters that might confuse YAML to prevent parsing errors. The quotes belong to YAML syntax; they do not become part of the value inside the container.

### 2.2. Booleans and Numbers Should Be Quoted

Error-prone example:

~~~yaml
environment:
  FEATURE_ENABLED: false
  RETRY_COUNT: 3
~~~

`false` may be interpreted by YAML as a boolean instead of a string; depending on the case, the configuration may be rejected by Compose. Write it as:

~~~yaml
environment:
  FEATURE_ENABLED: "false"
  RETRY_COUNT: "3"
~~~

Also be careful with words commonly given special YAML interpretations, such as `true`/`false` and numeric representations. Making a habit of **quoting values** keeps your intent to pass strings to the container clear and consistent across environments.

### 2.3. Mapping for Empty and Unassigned Variables

The following three declarations have different meanings:

~~~yaml
environment:
  HAS_VALUE: "enabled"
  INTENTIONALLY_EMPTY: ""
  OPTIONAL_FROM_HOST:
~~~

- `HAS_VALUE` definitely receives the string `enabled`.
- `INTENTIONALLY_EMPTY` is set to an **empty string**, meaning the variable exists but its value length is 0.
- `OPTIONAL_FROM_HOST:` specifies no value. Compose attempts to resolve the variable from an available environment source of the invocation; if not found, the variable may **not be passed** to the container.

`OPTIONAL_FROM_HOST:` is not a reliable way to express `OPTIONAL_FROM_HOST=""`. When you want a variable to exist with an empty value, use double quotes `""`. When you want to require a specific value, use interpolation with validation such as `${REQUIRED_VAR:?Required variable missing}` instead of leaving it blank and hoping the application figures it out.

## 3. Method 2 — List: `- KEY=VALUE` or `- KEY`

The same four variables in section 2 can be written as a sequence:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    environment:
      - "APP_MODE=development"
      - "LOG_LEVEL=info"
      - "RETRY_COUNT=3"
      - "FEATURE_ENABLED=false"
~~~

Each element of the list is **a string** of the form `KEY=VALUE`. Compose splits at the first equal sign to determine the variable name and the value content.

### 3.1. Values Containing Equal Signs Remain Valid

~~~yaml
environment:
  - "DATABASE_URL=postgresql://db:5432/app?sslmode=disable"
  - "QUERY=kind=web&region=dev"
  - "MESSAGE=hello Compose"
~~~

For example, `QUERY` receives the string `kind=web&region=dev`; any `=` signs after the first **remain part of the value** and do not create new variables.

### 3.2. `KEY=` Differs from `KEY`

~~~yaml
environment:
  - "EXPLICITLY_EMPTY="
  - "OPTIONAL_FROM_HOST"
~~~

- `EXPLICITLY_EMPTY=` sets the variable to an empty string, equivalent to the mapping `EXPLICITLY_EMPTY: ""`.
- `OPTIONAL_FROM_HOST` provides only the **variable name**. Compose tries to look up its value from the applicable environment sources; if absent, the variable is not passed into the container.

The most common mistake is assuming `- OPTIONAL_FROM_HOST` is equivalent to `- OPTIONAL_FROM_HOST=`. In reality, one **looks up a value**, while the other **assigns an empty value**.

### 3.3. Converting Between the Two Declaration Forms

| Mapping | List | Meaning |
|---|---|---|
| `APP_MODE: "development"` | `- "APP_MODE=development"` | Passes the string `development`. |
| `FEATURE_ENABLED: "false"` | `- "FEATURE_ENABLED=false"` | Passes the string `false`, not a boolean. |
| `EMPTY: ""` | `- "EMPTY="` | Variable exists with an empty value. |
| `HOST_HINT:` | `- "HOST_HINT"` | Asks Compose to resolve the value; if unavailable, the variable is not passed. |
| `API_URL: "http://api:8000"` | `- "API_URL=http://api:8000"` | Passes the same internal URL. |

**Do not declare both a mapping and a list for the same `environment` key on the same service in one file.** Choose only one of the two formats; duplicating a YAML key may cause errors or drop configuration depending on the parser.

### When to Choose Which Form?

Mappings are usually easier to read, well suited for configurations with many name–value pairs, per-variable comments, and reviewing diffs. Lists are concise when you already have `KEY=VALUE` strings or need **key-name interpolation** in the form `"${KEY}=value"`. Choose based on project maintainability; both forms are supported by Compose.

## 4. Hands-On: Using Both Mapping and List in the Same Stack

We will build a development stack with `web` running an HTTP server and `probe` testing internal networking. `web` uses a **mapping**, `probe` uses a **list**, and both use `env_file` as their base configuration. The example includes a named volume and healthcheck to relate to multi-container applications.

Create the structure:

~~~text
environment-lab/
├── compose.yaml
├── .env
└── runtime.env
~~~

### 4.1. The `.env` File Only Supplies Interpolation Values

~~~dotenv
HOST_HTTP_PORT=8080
APP_MODE=development
~~~

Compose uses `HOST_HTTP_PORT` to populate `ports` and `APP_MODE` to populate `environment`. Variables in `.env` **do not automatically enter the container** unless declared in `environment` or `env_file`.

### 4.2. The `runtime.env` File Passed to Containers

~~~dotenv
SHARED=from-env-file
LOG_LEVEL=debug
EMPTY_VAR=from-env-file
TEAM=platform
~~~

This file serves the `env_file` entry in each service. Do not put real credentials in lab files. In real projects, do not commit files containing tokens/passwords just because they are named `*.env`.

### 4.3. The `compose.yaml` File

~~~yaml
name: environment-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${HOST_HTTP_PORT:-8080}:8000"
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      SOURCE: "mapping"
      LOG_LEVEL: "info"
      SHARED: "mapping-overrides-file"
      FEATURE_ENABLED: "false"
      RETRY_COUNT: "3"
      EMPTY_VAR: ""
      LAB_OPTIONAL:
    networks:
      - backend
    volumes:
      - web_data:/srv
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
    env_file:
      - ./runtime.env
    environment:
      - "APP_MODE=${APP_MODE:-development}"
      - "SOURCE=list"
      - "LOG_LEVEL=notice"
      - "SHARED=list-overrides-file"
      - "FEATURE_ENABLED=false"
      - "RETRY_COUNT=3"
      - "EMPTY_VAR="
      - "LAB_OPTIONAL"
    networks:
      - backend
    depends_on:
      web:
        condition: service_healthy

networks:
  backend:

volumes:
  web_data:
~~~

The model uses both `environment` styles in full:

- `web` supplies variables via a `KEY: VALUE` mapping.
- `probe` supplies variables via a `KEY=VALUE` list.
- Both read `runtime.env` before Compose applies overrides from `environment`.
- `web` publishes the HTTP port to the development machine's loopback; `probe` connects via the `web` DNS name on the `backend` network without publishing a port.
- `web_data` preserves data at `/srv` when `web` is recreated; the healthcheck uses Python to verify HTTP inside the container. `depends_on` lets `probe` wait for `web` to become healthy at startup.

`LAB_OPTIONAL` is intentionally left **unassigned** to test the case where a variable is present or absent on the host. In the typical case where the shell and interpolation source file **do not** define `LAB_OPTIONAL`, that variable will not appear in the container. If you have already exported it, the result may differ; this is expected behavior to observe, not a Compose bug.

### 4.4. Validate Configuration Before Running

~~~bash
docker compose config -q
docker compose config
~~~

`config -q` checks whether Compose accepts the model. `config` displays the effective configuration, including interpolated values, resolved environment pairs, port mappings, and service definitions.

When inspecting the output, check that `web.environment.LOG_LEVEL` is `info` and `probe.environment.LOG_LEVEL` is `notice`, even though `runtime.env` contains `LOG_LEVEL=debug`. Similarly, `EMPTY_VAR` has been overridden to an empty string in both services.

If using:

~~~bash
docker compose config --format json
~~~

you can use a JSON tool like `jq` to read a specific field:

~~~bash
docker compose config --format json | jq '.services.web.environment'
docker compose config --format json | jq '.services.probe.environment'
~~~

Note that `docker compose config` may display values of variables loaded from `env_file` or interpolation; do not share the full output if it contains sensitive data.

### 4.5. Start Both Services and Verify Over HTTP

~~~bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:8080/
docker compose logs --tail=30 web probe
~~~

Because `probe` waits for `web` to be healthy at startup, the first run may take a few healthcheck cycles. The Python HTTP server serves `/srv`; even if the volume has no HTML files yet, the root endpoint normally returns HTTP `200` with a directory listing.

If `HOST_HTTP_PORT` is set to something other than 8080 from the shell environment or `.env`, you must use the actual port. Run `docker compose port web 8000` to see the published host/port.

### 4.6. Inspect Each Container's Environment Directly

Both images include Python, so you can run the same inspection command on each:

~~~bash
docker compose exec -T web python -c "import os; names=['APP_MODE','SOURCE','LOG_LEVEL','SHARED','FEATURE_ENABLED','RETRY_COUNT','EMPTY_VAR','LAB_OPTIONAL','TEAM','HOST_HTTP_PORT']; print({k: os.getenv(k) for k in names})"

docker compose exec -T probe python -c "import os; names=['APP_MODE','SOURCE','LOG_LEVEL','SHARED','FEATURE_ENABLED','RETRY_COUNT','EMPTY_VAR','LAB_OPTIONAL','TEAM','HOST_HTTP_PORT']; print({k: os.getenv(k) for k in names})"
~~~

Notable results when the host variable `LAB_OPTIONAL` is not set:

| Variable | `web` (mapping) | `probe` (list) | Why |
|---|---|---|---|
| `APP_MODE` | `development` | `development` | Compose interpolates from `.env` and passes it into each service. |
| `SOURCE` | `mapping` | `list` | Value specified by each service. |
| `LOG_LEVEL` | `info` | `notice` | `environment` overrides `LOG_LEVEL=debug` in `runtime.env`. |
| `SHARED` | `mapping-overrides-file` | `list-overrides-file` | Same key in `env_file` is overridden by `environment`. |
| `FEATURE_ENABLED` | string `false` | string `false` | Both mapping and list pass the same string. |
| `RETRY_COUNT` | string `3` | string `3` | Application can cast to a number if needed. |
| `EMPTY_VAR` | `""` | `""` | Variable exists with an empty value, overriding `from-env-file`. |
| `LAB_OPTIONAL` | `None` | `None` | No value resolved, so the variable is not passed. |
| `TEAM` | `platform` | `platform` | Retained from `env_file` because `environment` does not override it. |
| `HOST_HTTP_PORT` | `None` | `None` | Used to interpolate the host port, not passed as a runtime variable. |

In the table, `None` is the result of `os.getenv` when a variable does not exist, **not** the string `"None"` passed from Compose.

### 4.7. Test Networking from the `probe` Container

~~~bash
docker compose exec -T probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:8000/', timeout=3).status)"
~~~

Expected result is `200`. `web` is resolved via service DNS on the `backend` network. Having `APP_MODE` or `LOG_LEVEL` in `probe` does not automatically grant network connectivity; the service name, network, and actual process still must be correct.

Clean up after the lab:

~~~bash
docker compose down
~~~

The named volume `web_data` is preserved by default. Only use `docker compose down -v` if you genuinely want to delete data in the test project's named volume.

## 5. Value Sources and Precedence Rules to Distinguish

There are **two separate problems**: how Compose looks up values to substitute `${VAR}` in YAML, and how Compose decides the **final variables passed into the container**.

### 5.1. Variables for Compose Model Interpolation

Example:

~~~yaml
environment:
  APP_MODE: "${APP_MODE:-development}"
ports:
  - "127.0.0.1:${HOST_HTTP_PORT:-8080}:8000"
~~~

In the simple case inside the project directory:

- Compose can read `APP_MODE` and `HOST_HTTP_PORT` from variables exported in the shell.
- If no shell variable is set, Compose can use the `.env` file loaded per CLI context or a file specified via `--env-file`.
- The `:-` syntax provides a fallback if the variable is unset **or empty**.
- Values are substituted into the model before the container starts.

Bash command example that overrides only for the current invocation:

~~~bash
APP_MODE=staging HOST_HTTP_PORT=8090 docker compose config
~~~

This command is expected to produce `APP_MODE=staging` and host port `8090`, even if `.env` specifies different values.

In PowerShell:

~~~powershell
$env:APP_MODE = "staging"
$env:HOST_HTTP_PORT = "8090"
docker compose config
~~~

To revert to values from `.env`, remove the variables set in the PowerShell session or use a clean terminal. Rules for locating `.env` when using `--project-directory` and multiple `-f` files have their own details; in CI, explicitly specify the directory, configuration files, and variable sources.

### 5.2. Final Variables Inside the Container

For the same variable name, runtime precedence can be summarized for common cases as:

| Precedence | Value Source | Example |
|---|---|---|
| Highest for a one-off run | `docker compose run -e NAME=VALUE` | Overrides the variable for the container created by `run`. |
| Next, with host-source interpolation | `environment` / `env_file` with values pulled from shell, `.env`, or `--env-file` per Compose rules | `APP_MODE: "${APP_MODE}"`. |
| Next | Value written directly in `environment` | `LOG_LEVEL: "info"`. |
| Next | Value in the service's `env_file` | `LOG_LEVEL=debug`. |
| Lower | Default `ENV` defined in the Docker image | E.g., `ENV APP_MODE=production` in Dockerfile. |

This is the general rule for how Compose resolves values and runtime sources; do not confuse it with precedence rules **for interpolation alone**. If a variable is set in `environment`, that value overrides `env_file` for the same name, **even if it is an empty string**. An entry without a value may cause the variable to be omitted from the environment if it cannot be resolved; do not interpret it as a request to fall back to a lower-precedence value.

### 5.3. Example of `docker compose run -e`

With the lab stack running, try creating a one-off `probe` container with `APP_MODE=ci`:

~~~bash
docker compose run --rm -T -e APP_MODE=ci probe \
  python -c "import os; print(os.getenv('APP_MODE'))"
~~~

Expected output is `ci` for that one-off container. The long-running `probe` container started with `up -d` **does not automatically change**; `run` creates a separate container with overrides for that invocation only.

If you want to pull a host variable in `run`, you can use `-e NAME` according to Docker Compose's environment resolution behavior. In automation, `-e NAME=VALUE` is more transparent because it does not depend on whether the caller has exported the variable.

## 6. Using `env_file` Alongside Mapping or List

`env_file` is suitable when multiple services need a shared set of variables. In the example, both `web` and `probe` have:

~~~yaml
env_file:
  - ./runtime.env
~~~

Each service's `environment` only contains **service-specific or override** values. If multiple environment files are declared:

~~~yaml
env_file:
  - ./common.env
  - ./local.env
~~~

Compose processes the files in order; for duplicate variable names, values from later files can override earlier ones. Then the service's `environment` still takes precedence according to the precedence rules.

**Distinguish two easily confused forms:**

~~~bash
docker compose --env-file .env.test up -d
~~~

This is a CLI option selecting the value file used for Compose interpolation, whereas:

~~~yaml
services:
  web:
    env_file:
      - ./runtime.env
~~~

is a declaration passing variables into the environment **of the `web` service**. They serve different roles even though both use `KEY=VALUE` files.

### Variables with Empty Values in a File

In `runtime.env`, the line:

~~~dotenv
OPTIONAL_FLAG=
~~~

sets `OPTIONAL_FLAG` to an empty string. If you omit that line entirely, the result depends on the service's `environment` and the image's `ENV`. For required configuration, validate in the application or use an interpolation expression such as `${OPTIONAL_FLAG:?required}` where appropriate; do not assume an empty variable is valid business-wise.

### List Form Is Convenient When Interpolating Variable Names

Compose interpolation normally applies to **YAML values**, rather than arbitrarily substituting mapping keys. If you truly need a dynamic variable name in `environment`, the list form can express it via a `KEY=VALUE` string:

~~~yaml
environment:
  - "${FEATURE_FLAG_NAME:-FEATURE_X}=enabled"
~~~

For example, `FEATURE_FLAG_NAME=FEATURE_X` creates the runtime variable `FEATURE_X=enabled`. However, unless clearly required, fixed variable names remain easier to read and control.

## 7. Dollar Signs: Compose Interpolates First, Application Reads Later

Suppose you want the shell inside the container to read `APP_MODE`. When you write:

~~~yaml
services:
  task:
    image: alpine:3.20
    environment:
      APP_MODE: "development"
    command: ["/bin/sh", "-c", "printf '%s\n' \"$$APP_MODE\""]
~~~

Compose sees `$$APP_MODE` in YAML and keeps a single `$` for the runtime script string. When the container runs, `/bin/sh` expands `$APP_MODE` from the container's environment and prints `development`.

If you use a single dollar sign:

~~~yaml
command: ["/bin/sh", "-c", "printf '%s\n' \"$APP_MODE\""]
~~~

Compose may look up `APP_MODE` **in the Compose process's own environment** while parsing the file; the `environment.APP_MODE` value defined on the service does not automatically become an interpolation source for the `command` field. If the host has not declared `APP_MODE`, that expression may be replaced with an empty string even though the container is given `APP_MODE=development`.

Similarly, no shell is needed when the application itself reads variables through an API, for example:

~~~bash
docker compose exec -T web python -c "import os; print(os.environ['APP_MODE'])"
~~~

Python reads the runtime environment directly. The `environment` mechanism does not run a shell script and does not automatically perform a second `$VAR` expansion inside arbitrary strings.

## 8. Why Shouldn't `environment` Hold Secrets?

`environment` fits variables such as `APP_MODE`, `LOG_LEVEL`, `DB_HOST`, and `FEATURE_ENABLED`. For passwords, tokens, or private keys, consider exposure risks via config files, logs, process dumps, or Docker inspection tools.

Example to avoid when safer alternatives exist:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_ROOT_PASSWORD: "plain-text-password"
~~~

This value is visible directly in the file and can appear in `docker compose config` output or container metadata. Do not put real passwords in Git or CI definitions as a default variable.

The MariaDB image supports reading passwords from files via `*_FILE` variables. A better pattern:

~~~yaml
services:
  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: "app"
      MARIADB_USER: "app"
      MARIADB_PASSWORD_FILE: "/run/secrets/db_password"
      MARIADB_ROOT_PASSWORD_FILE: "/run/secrets/db_root_password"
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an illustrative snippet; before running, you must create valid secret files, restrict read permissions, exclude them from Git, and verify database initialization. The variable in `environment` now holds **the path to the secret**, not the password value itself. In local Compose, secret files still reside on the host and must be managed securely; Compose does not automatically create a vault or encrypt every credential.

If the app needs to connect to the DB, set `DB_HOST=db` via mapping or `- "DB_HOST=db"` on the app service; use a shared network and an appropriate healthcheck. Do not take a password from the DB service and put it back into `environment` elsewhere just to "sync" things: grant the appropriate secret files only to the services that actually need them.

Additional distinction: `build.secrets` is used when **building an image** with `RUN --mount=type=secret`; `services.<name>.secrets` is used for **running containers**. Secrets are not automatically shared from build to runtime or vice versa.

## 9. Practical Verification and Troubleshooting

### 9.1. Commands to Run in Order

~~~bash
docker compose config -q
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail=100 web probe
~~~

Then check variables directly inside the container:

~~~bash
docker compose exec -T web python -c "import os; print(repr(os.getenv('EMPTY_VAR'))); print(repr(os.getenv('LAB_OPTIONAL')))"
~~~

When `LAB_OPTIONAL` is not set on the host, the typical output is:

~~~text
''
None
~~~

An empty string and a nonexistent variable are two different states. This can affect the application: `os.getenv("X", "fallback")` only uses the fallback when `X` is absent, rather than replacing an empty string.

### 9.2. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Compose reports a data-type error for `FEATURE_ENABLED: false` | YAML parses a boolean instead of a string. | Write `FEATURE_ENABLED: "false"` or list `- "FEATURE_ENABLED=false"`. |
| Port or mode differs from `.env` | Shell variables/`--env-file` have different precedence or an unexpected variable source is used. | Check `docker compose config`, the command working directory, and current shell variables. |
| `env_file` has `LOG_LEVEL=debug` but the service receives `info` | `environment.LOG_LEVEL` overrides `env_file`. | Check the `environment` section of that specific service. |
| Used `- MY_FLAG` but the container lacks the variable | Variable has only a name, and no value source was found. | If you need empty, write `- "MY_FLAG="`; if you need a value, assign it explicitly. |
| Used `MY_FLAG:` expecting an empty string | Without quotes, Compose may try resolving from the environment and then omit the variable. | Write `MY_FLAG: ""` if you intentionally want an empty variable. |
| Variable in `.env` does not appear in the container | `.env` serves interpolation; it was not passed to runtime. | Add `environment` or `env_file` entries for the service that needs it. |
| Container prints `$APP_MODE` or empty | Confusion between Compose interpolation and runtime shell expansion. | Use `$$APP_MODE` when the shell inside the container must read the variable itself. |
| Changed `runtime.env` or `environment` and only ran `restart` | Existing container retains the environment set at creation time. | Run `docker compose up -d` so Compose recreates the container when needed. |
| `docker compose config -q` PASSES but `web` cannot connect to DB | Valid configuration does not guarantee the DB is healthy or credentials are right. | Check `ps`, `logs`, healthchecks, networks, and run a real request/query. |
| Credentials appear in `config` output | Directly interpolating secrets into `environment`. | Avoid sharing output; switch to runtime secrets when supported by the app. |

### 9.3. Changing Variables After Containers Are Already Running

You edit `APP_MODE` in `.env` or `LOG_LEVEL` in `compose.yaml`. Compose can interpolate the **new** model when running `docker compose config`, but the running container process still uses the environment provided when the container was created.

To apply the new configuration:

~~~bash
docker compose config
docker compose up -d
docker compose exec -T web python -c "import os; print(os.getenv('APP_MODE')); print(os.getenv('LOG_LEVEL'))"
~~~

`up -d` compares the new configuration and recreates services if necessary. `docker compose restart` only restarts existing containers and does not guarantee new environment values are applied. For stateful services, ensure data volumes remain properly attached when containers are recreated.

### 9.4. Inspecting the Environment Without Exposing Data

You can use `docker compose exec SERVICE printenv` to view all variables, but doing so may leak credentials if the container holds sensitive variables. During learning and production diagnostics, prefer querying **a known set of non-sensitive variables**, such as `APP_MODE` or `LOG_LEVEL`, via a short controlled script.

Do not paste raw output from `docker compose config --environment`, `docker inspect`, or `printenv` into issues or documentation if it might contain tokens, passwords, or sensitive paths.

## 10. Hands-On Exercises

### Exercise A — Convert a Mapping to a List

Rewrite the snippet below in list form while preserving all four values:

~~~yaml
environment:
  APP_MODE: "test"
  FEATURE_ENABLED: "true"
  MAX_RETRIES: "5"
  EMPTY_VALUE: ""
~~~

**Reference Answer:**

~~~yaml
environment:
  - "APP_MODE=test"
  - "FEATURE_ENABLED=true"
  - "MAX_RETRIES=5"
  - "EMPTY_VALUE="
~~~

### Exercise B — Distinguish Empty from Unset

Use the declaration pairs:

~~~yaml
# Mapping
environment:
  EMPTY_A: ""
  OPTIONAL_A:

# List
environment:
  - "EMPTY_B="
  - "OPTIONAL_B"
~~~

The two blocks above are **two separate illustrative options** and must not be placed under the same `environment` key of one service. Run each option in a different service or swap configurations one after another, keeping `OPTIONAL_A`/`OPTIONAL_B` undefined in your shell during testing.

**Pass Criteria:** Explain why `EMPTY_A`/`EMPTY_B` have empty values while `OPTIONAL_A`/`OPTIONAL_B` are not passed into the container. Verify using `os.getenv` or `printenv` and the inspection tool's exit code.

### Exercise C — Verify Precedence Order

In the lab, `runtime.env` has `LOG_LEVEL=debug`, `web` uses `LOG_LEVEL: "info"`, and `probe` uses `- "LOG_LEVEL=notice"`. Run:

~~~bash
docker compose up -d
docker compose exec -T web python -c "import os; print(os.getenv('LOG_LEVEL'))"
docker compose exec -T probe python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

**Pass Criteria:** Outputs are `info` and `notice` respectively. Explain why `env_file` cannot override an explicit value in `environment`.

### Exercise D — Values from Compose or Runtime?

The `.env` file contains `HOST_HTTP_PORT=8090` and `APP_MODE=staging`. Explain:

1. Why does the published port of `web` become 8090 while the internal port remains 8000?
2. Why does `APP_MODE` appear in both containers while `HOST_HTTP_PORT` does not appear automatically?
3. If the shell has exported `APP_MODE=ci`, which value will the effective model show?
4. If you edit `.env` after `up -d`, why must you run `up -d` again to apply the environment?

### Exercise E — Connect Configuration to a Multi-Container Stack

Extend the lab with a MariaDB `db` service using a named volume and secret files like the pattern in section 8. Choose mapping or list to supply **non-sensitive** variables: database name, user, DB hostname, secret path, log mode. Keep the `healthcheck` on `db` and add `depends_on: condition: service_healthy` to the application where appropriate.

**Pass Criteria:** `docker compose config -q` accepts the configuration; `ps` shows services running; a real database connection test succeeds; data persists across `down`/`up` when the named volume is kept. Do not use `down -v` when you want to preserve test data.

## Self-Check Questions

1. What are the two `environment` forms supported by Compose? Which form is easier to review when variables have many long values?
2. How does `FEATURE_ENABLED: false` differ from `FEATURE_ENABLED: "false"` in terms of YAML data types?
3. Distinguish `EMPTY: ""`, `EMPTY:`, `- "EMPTY="`, and `- "EMPTY"`.
4. If `env_file` contains `LOG_LEVEL=debug` but the mapping contains `LOG_LEVEL: "info"`, what value does the runtime variable receive?
5. Why does having `HOST_HTTP_PORT` in `.env` not automatically pass that variable into the container?
6. When is `docker compose run -e APP_MODE=test` used, and does that result modify already-running containers?
7. Why can an environment variable containing a password cause a leak when sharing `docker compose config` output?
8. How can you inspect actual variables while avoiding printing all container secrets?

**Remember:** Both mapping and list `environment` declarations pass **runtime variables** per service. `KEY: ""` and `KEY=` produce empty values; `KEY:` and name-only `KEY` entries ask Compose to resolve values from the environment and may result in the variable not being passed. Clearly distinguish `environment` from `env_file`, `.env` used for interpolation, and `secrets` used for sensitive data; verify results with `config`, `exec`, logs, and real application tests.
