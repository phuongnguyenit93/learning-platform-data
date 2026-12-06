# Distinguishing YAML Merge from Compose Model Merge

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Configuration Merging and Reuse  
> **Lesson:** Distinguishing YAML Merge from Compose Model Merge

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **YAML anchors/aliases/merge key `<<`** from **Compose model merge rules when using multiple `-f` files**.
2. Predict the outcome when a mapping, scalar, or sequence is declared multiple times across configuration layers.
3. Know that the YAML merge key only merges **mappings at the direct key level** and does not intuitively deep-merge nested mappings; know how to use nested anchors intentionally.
4. Explain that Compose merges `environment` by variable name, `command`/`entrypoint`/`healthcheck.test` via special replacement rules, and structures like `ports`/`volumes` via resource uniqueness rules.
5. Use `docker compose -f ... -f ... config` to inspect the final configuration instead of guessing by reading files individually.
6. Recognize the impact of **file order**, **per-file variable interpolation**, **relative paths**, and Compose-supported special YAML tags `!reset`/`!override`.
7. Build two Compose files running a Python HTTP API, PostgreSQL, and probe with a network, named volume, secret, and healthcheck, then verify both configuration and runtime behavior.
8. Review dev/test/CI configurations without accidentally opening extra host ports, altering data mounts, or leaking secrets.

## 1. Two Mechanisms Called "Merge" Operating at Two Different Layers

Suppose a team uses Docker Compose to declare a multi-container stack. The base file contains the API, database, and network; a dev file adds host ports for developer access. Inside each file, the team also uses YAML anchors to avoid repeating `restart`, `networks`, and `environment`.

There are **two distinct mechanisms**:

- **YAML merge:** the parser resolves `&anchor`, `*alias`, and the merge key `<<` **within the same YAML document**. It constructs mappings inside a single file and has no knowledge of Docker services.
- **Compose model merge:** when reading **multiple Compose files** via `-f` flags, Compose combines objects such as `services`, `networks`, `volumes`, `environment`, and `ports` using **Compose Specification rules**, not simply YAML `<<`.

One-line comparison:

~~~yaml
# Single file: YAML merge
x-common: &common
  restart: unless-stopped

services:
  api:
    <<: *common
    image: nginx:1.27-alpine
~~~

Different from:

~~~bash
# Two different files: Compose model merge
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

**Layer identification question:** is `<<` merging a mapping inside one file, or is Compose merging **models after reading each file**? Failing to distinguish them makes it easy to mispredict final values or unintentionally widen access.

## 2. Processing Flow: YAML → Interpolation → Compose Merge → Effective Model

Conceptually, for the selected Compose files:

~~~mermaid
flowchart TD
    A["compose.yaml"] --> YA["Parse YAML: alias / anchor / <<"]
    B["compose.dev.yaml"] --> YB["Parse YAML: alias / anchor / <<"]
    YA --> IA["Interpolate variables in file A"]
    YB --> IB["Interpolate variables in file B"]
    IA --> M["Compose merge in -f order"]
    IB --> M
    M --> C["Final Compose model"]
    C --> V["docker compose config"]
    C --> U["docker compose up"]
~~~

Some implementation details may be optimized at parser level, but this is the critical mental order:

1. Anchors, aliases, and YAML merges resolve within the scope of the document where they appear.
2. **Variable interpolation runs per file before merging** according to Compose rules.
3. Compose applies **model-specific** merge rules from earlier files to later files.
4. `docker compose config` outputs the normalized final configuration; `up` uses that configuration to create/run containers.

**Consequence 1:** an anchor declared in `compose.yaml` cannot be invoked with `*anchor` directly from `compose.dev.yaml` as if both files were one YAML document.

**Consequence 2:** a value in an override file is interpolated **before** Compose compares it with the base file's value. Do not assume Compose concatenates raw text and substitutes variables once at the end.

**Consequence 3:** `docker compose config` output is the standard check for configuration intent, yet **it does not prove runtime DB connectivity, valid secrets, or passing healthchecks**.

## 3. YAML Anchors, Aliases, and the `<<` Merge Key

### 3.1. Three Essential Symbols

| Symbol | Role | Example |
| --- | --- | --- |
| `&name` | Defines an anchor for a YAML node | `&common` |
| `*name` | References a node previously defined in the same document | `*common` |
| `<<` | Merges one or more **mappings** into the current mapping | `<<: *common` |

Example:

~~~yaml
x-service-defaults: &service-defaults
  restart: unless-stopped
  networks:
    - backend
  init: true

services:
  api:
    <<: *service-defaults
    image: nginx:1.27-alpine

  worker:
    <<: *service-defaults
    image: alpine:3.21
    command: ["sleep", "3600"]

networks:
  backend: {}
~~~

After the YAML parser resolves the merge key, both `api` and `worker` receive `restart`, `networks`, and `init` from the inherited mapping. Compose does not need to know about the anchor definition: it sees services already populated with those attributes.

`x-service-defaults` is a Compose **extension field**. Keys prefixed with `x-` are useful for holding reusable YAML templates without turning them into actual services.

### 3.2. YAML Merge Is a **Shallow Merge**, Not a Deep Merge

Consider this example:

~~~yaml
x-defaults: &defaults
  restart: unless-stopped
  environment:
    APP_MODE: development
    LOG_LEVEL: info
    FEATURE_X: "true"

services:
  api:
    <<: *defaults
    image: nginx:1.27-alpine
    environment:
      LOG_LEVEL: debug
~~~

When encountering `environment` declared directly under `api`, the YAML merge key **does not descend into the nested mapping** to preserve `APP_MODE` and `FEATURE_X`. It only sees that `api.environment` already has its own value, so that key's new mapping wins over the inherited mapping.

Without an additional Compose file-merge stage, the final `api.environment` in the document above contains only:

~~~yaml
environment:
  LOG_LEVEL: debug
~~~

**This is a frequent mistake:** authors assume `<<: *defaults` deep-merges and think `APP_MODE`/`FEATURE_X` are still present.

### 3.3. To Reuse Nested Mappings, Anchor Those Mappings Separately

~~~yaml
x-default-env: &default-env
  APP_MODE: development
  LOG_LEVEL: info
  FEATURE_X: "true"

x-defaults: &defaults
  restart: unless-stopped
  networks:
    - backend

services:
  api:
    <<: *defaults
    image: nginx:1.27-alpine
    environment:
      <<: *default-env
      LOG_LEVEL: debug

networks:
  backend: {}
~~~

Now `api.environment` has:

~~~yaml
environment:
  APP_MODE: development
  LOG_LEVEL: debug
  FEATURE_X: "true"
~~~

Because `<<: *default-env` sits **directly inside the `environment` mapping**, it inherits `APP_MODE` and `FEATURE_X` at that level; `LOG_LEVEL: debug` directly overrides the inherited value.

### 3.4. YAML `<<` Does Not Concatenate Sequences

Example:

~~~yaml
x-defaults: &defaults
  ports:
    - "127.0.0.1:8080:80"

services:
  web:
    <<: *defaults
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8081:80"
~~~

The result of the YAML merge in this file is **only port 8081** in `web.ports`—not both 8080 and 8081.

Why? `ports` is a **sequence value** belonging to a mapping key; YAML mapping merge simply picks the new value for the `ports` key rather than **concatenating two lists**.

Keep this example in mind when moving to Compose model merge: **two Compose files can produce a different result**.

### 3.5. Limitations of Anchors/Aliases

- Anchors are scoped to **one YAML document**, not across multiple `-f` files.
- Alias references generally require the anchor to be declared earlier where the parser can resolve it.
- Anchors are purely a YAML node reuse technique; they do not create service dependencies, grant secrets, or publish ports.
- Complex structures with many anchors make reviews harder; do not "DRY" every line to the point where the effective config is unreadable.
- The `<<` merge key comes from YAML merge conventions supported by common Compose parsers; do not assume **every pure YAML 1.2 parser** handles merge keys identically.

## 4. Compose Model Merge: Same Service Across Multiple `-f` Files

Suppose `compose.yaml` is:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: info
    command: ["python", "-m", "http.server", "8000"]
~~~

And `compose.dev.yaml` is:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    command: ["python", "-u", "-m", "http.server", "8000"]
~~~

Command:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Compose identifies the two `services.api` objects with the same name and **merges their attributes**. The final API configuration has:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: base
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
~~~

This is an **abbreviated snippet for illustration**; `docker compose config` may output additional defaults, normalized fields, or formatting depending on version.

Key points:

- `APP_MODE` from the base file **is kept**, because the override did not modify this key.
- `LOG_LEVEL` becomes `debug`, because the later file redeclared the same key.
- `TRACE_REQUESTS` is added.
- `command` is **completely replaced**, rather than forming a list combining old and new commands.

At the YAML layer inside each file, there is no `<<` at all. This is entirely **Compose model merge**.

## 5. Compose Merge Rules to Remember

In the Compose model, merging multiple files cannot be simplified to "the later file always replaces the earlier object." Separate rules by attribute type.

| Type in Compose Model | Common Rule | Examples |
| --- | --- | --- |
| **Scalar** | Value in later file replaces value at the same path in earlier file | `image`, `restart`, `user` |
| **Mapping** | Merge by key; matching keys take the later value | `environment`, `labels` |
| **Normal sequence** | Combine items, usually appending from the later file | `dns`, `dns_search`, and certain lists |
| **`command`, `entrypoint`, `healthcheck.test`** | **Exception:** replace the entire old value with the new one, whether list or string | API Python command |
| **Sequences with unique resource keys** | Merge based on unique identity keys; matching entries combine/replace properties instead of simple append | Service `ports`, `volumes`, `secrets`, `configs` |
| **Intentional reset/override** | Use Compose YAML tags `!reset` or `!override` when overriding default merge rules | Clear all ports or replace a list |

**Be careful with "sequences always append":** it works as a baseline rule, but uniquely keyed resources and the `command`/`entrypoint`/`healthcheck.test` exceptions must be analyzed separately.

### 5.1. `environment` Mapping Merges by Variable Name

Base file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: base
      LOG_LEVEL: info
      FEATURE_FLAG: "false"
~~~

Override file:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: debug
      NEW_FLAG: "true"
~~~

Result:

~~~yaml
environment:
  APP_MODE: base
  LOG_LEVEL: debug
  FEATURE_FLAG: "false"
  NEW_FLAG: "true"
~~~

Unlike **YAML `<<` shallow merge**, Compose model merge applies mapping rules across **files** at `services.api.environment`.

If you use YAML anchors to construct the `environment` mapping inside each file, having resolved those anchors **does not stop** Compose from subsequently merging the mappings across the two files.

### 5.2. `command` and `entrypoint` Are Replacement Exceptions

Base:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo base; sleep 3600"]
~~~

Override:

~~~yaml
services:
  worker:
    command: ["sh", "-c", "echo dev; sleep 3600"]
~~~

Result uses **the second command**, not running both commands from both files. Likewise, `entrypoint` follows replacement override semantics.

Operational note: if you change an image's `entrypoint` in a dev file, the **image's default `CMD`** and command semantics can be affected. Always inspect the final model, then inspect the runtime process/PID 1 if graceful shutdown matters.

### 5.3. `healthcheck.test` Replaces the Whole Probe Command

Base:

~~~yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "print('base probe')"]
      interval: 10s
      timeout: 3s
      retries: 3
~~~

Override:

~~~yaml
services:
  api:
    healthcheck:
      test: ["CMD", "python", "-c", "print('dev probe')"]
      interval: 5s
~~~

Compose keeps un-overridden healthcheck properties like `timeout`/`retries`, while `test` becomes the **new** probe command rather than an appended token list.

Do not bump `retries` to mask a mis-overridden `test`; check `docker compose config` output and the actual container's `State.Health.Log`.

### 5.4. `ports`: Unique Key Is Not Just the Target Port

For port resources, Compose uses a unique key corresponding to **host IP, target, published port, and protocol**. This leads to a noteworthy situation.

Base:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8081:8000"
~~~

The two mappings have **different published host ports**, so they are not the same entry under the port unique key. Compose can retain **both host ports 8080 and 8081** in the final model.

This **differs** from the YAML `<<` example in Section 3.4, where the sequence inside the mapping was replaced whole.

Never add an override file containing only a new port and assume the old port closed. That can unintentionally widen the access surface.

### 5.5. Service `volumes`: Target Path Is Critical

Base:

~~~yaml
services:
  api:
    volumes:
      - source_a:/data

volumes:
  source_a: {}
~~~

Override:

~~~yaml
services:
  api:
    volumes:
      - source_b:/data

volumes:
  source_b: {}
~~~

Both mounts share **`target` `/data`**. Under service volume uniqueness rules, this configuration does not create two mounts fighting over the same target. The final source to verify is `source_b` per the corresponding merge result.

Similarly, for secrets/configs attached to a service, **`target`** is the key component of uniqueness. Always inspect the final model and `docker container inspect .Mounts` before concluding data is intact.

**Data warning:** changing the source from `source_a` to `source_b` can make the application see an empty directory and initialize a fresh database, even though the old `source_a` still exists in Docker Engine. Never run `down -v` to "clean up" before confirming which mount holds the data you need to keep.

## 6. File Order: Later Files Can Alter Earlier Models

The following commands are **not equivalent**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

~~~bash
docker compose -f compose.dev.yaml -f compose.yaml config
~~~

For overlapping scalars or mapping keys, files **appearing later** take precedence. For appended lists, changing order also changes item ordering.

### 6.1. Pick One Base File and Add Purpose-Specific Overrides

Typical pattern:

~~~text
compose.yaml        → base services, networks, volumes, healthchecks
compose.dev.yaml    → host ports, bind sources, or dev log levels
compose.ci.yaml     → test commands, CI-specific config, resource isolation
~~~

Run dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
~~~

Run CI:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml up -d
~~~

**Do not combine both dev and CI unintentionally**:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.ci.yaml config
~~~

This creates **three layers**; if both dev and CI add ports, mounts, or environment variables, the final model can look very different from inspecting the CI file alone.

### 6.2. Auto-Loaded Default Override vs. Explicit `-f` Flags

When `-f` is omitted and default filenames supported by Compose are used, `compose.override.yaml` can be auto-loaded alongside `compose.yaml`. However, when you pass an explicit `-f` list, treat **that explicit list** as the active configuration source.

Never assume an override was loaded just because the file sits on disk. Verify by running:

~~~bash
docker compose config
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

and comparing both models.

### 6.3. Relative Paths Across Multiple Files

When passing multiple Compose files with `-f`, relative resource paths inside the files generally resolve relative to the directory of the **base/first Compose file**, not independently per override file's directory. Other mechanisms like `include` follow their own path rules; never apply `-f` rules mechanically to every mechanism.

Example:

~~~text
project/
├── compose.yaml
├── overrides/
│   └── compose.dev.yaml
└── src/
~~~

If `overrides/compose.dev.yaml` contains `./src:/app` when called with `-f compose.yaml -f overrides/compose.dev.yaml`, inspect the final model and verify the intent is `project/src`, **not assuming `project/overrides/src`**.

Wrong bind-mount paths can cause files to "disappear," empty directories to be created, or wrong build contexts to be used. Run `docker compose config` to see normalized paths.

## 7. Variable Interpolation: Runs Before Merging Multiple Files

Suppose the shell has `APP_MODE=ci` and the configs are:

Base file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-base}"
      BASE_ONLY: "yes"
~~~

Override file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "${APP_MODE:-dev}"
~~~

When Compose interpolates each file, both `${APP_MODE:-...}` expressions evaluate to `ci`. Compose then merges the `environment` mapping by key; the final value of `APP_MODE` is `ci`.

If the shell leaves `APP_MODE` unset and no other interpolation source exists, the base file resolves to `base`, the override resolves to `dev`, and since the later file overrides the same key, the final model has `dev`.

### 7.1. Results Across Three Scenarios

| Shell/Interpolation Source | Base After Interpolation | Dev After Interpolation | Final `APP_MODE` |
| --- | --- | --- | --- |
| `APP_MODE` unset | `base` | `dev` | **dev** |
| `APP_MODE=ci` | `ci` | `ci` | **ci** |
| `APP_MODE=""`, using `:-` | `base` | `dev` | **dev** |

This table assumes no other source such as `.env` or `--env-file` supplies `APP_MODE`; if present, check Compose's interpolation precedence rules.

### 7.2. `.env` File Is Not Service `env_file`

- The default `.env` file and CLI `--env-file` flag primarily supply variables for **Compose model interpolation**.
- `env_file` inside a service injects variables into the **container environment**.
- Simply having `APP_MODE=ci` in `.env` does not inject that variable into every container automatically.
- If the final model includes `environment.APP_MODE` with an interpolation expression, the value enters the container because the configuration **explicitly references the variable**.

Inspect interpolation sources:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --environment
~~~

Inspect final model:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Do not print full output into CI logs if sensitive variables are present.

### 7.3. Per-File Interpolation Makes "Empty Values" Worth Watching

An override file might declare:

~~~yaml
services:
  api:
    environment:
      API_URL: "${API_URL}"
~~~

If `API_URL` is not provided, Compose can emit a warning and interpolate an empty string as applicable. After merging, that empty string can **overwrite** a valid value from the base file.

If a variable is truly required, use fail-fast syntax:

~~~yaml
environment:
  API_URL: "${API_URL:?API_URL must be provided}"
~~~

Do not simply increase application retries to cope with a mis-interpolated variable.

## 8. `!reset` and `!override`: When You Do Not Want Default Merging

Some cases require **removing or completely replacing** old settings rather than merging normally.

### 8.1. `!reset` to Remove an Attribute

Suppose the base file has:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:8080:8000"
~~~

Override:

~~~yaml
services:
  api:
    ports: !reset []
~~~

Intent: delete the inherited ports list. To remove a mapping/scalar in context, Compose also supports corresponding reset forms such as `!reset null`.

`!reset` is a **Compose-merge-specific YAML tag**, not standard YAML `<<` merge-key syntax.

### 8.2. `!override` to Replace Instead of Appending/Merging

Example:

~~~yaml
services:
  api:
    ports: !override
      - "127.0.0.1:8090:8000"
~~~

Intent: when merged with a base file containing old ports, **the new ports list replaces the old list**.

**Version requirement:** `!override` is supported in Docker Compose **2.24.4 and later**. If CI or teammates run an older plugin, `docker compose config` will fail to recognize the tag. Do not use this tag until you pin the minimum Compose version and verify on real runners.

### 8.3. How to Choose

| Need | Recommendation |
| --- | --- |
| Add a new host port in dev | Declare `ports` in override, then check the final model |
| Drop all host ports from base | `ports: !reset []` when Compose supports it |
| Replace entire `ports` with a different list | `ports: !override [...]` on sufficiently new Compose |
| Override an environment variable | `environment.KEY: new-value`, since mappings merge by key |
| Replace `command` | Declare new `command`, as it is a replacement exception |
| Change only `healthcheck.interval` | Set new `healthcheck.interval`; other fields stay via mapping merge |
| Replace an entire data directory mount | Be extra careful; check target uniqueness and data source before running |

**Do not use `!reset`/`!override` just to avoid learning merge rules.** These tags clarify intent, yet version compatibility and data safety remain crucial.

## 9. Runnable Lab: Both YAML Merge and Compose Merge in One Stack

This lab uses two Compose files, a minimal Python HTTP API, PostgreSQL, and a probe container. The primary goal is **observing the final model**, then starting the application to verify runtime variables and endpoints.

### 9.1. Directory Structure

~~~text
compose-merge-lab/
├── compose.yaml
├── compose.dev.yaml
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Create the directory before populating the files.

Bash/Zsh:

~~~bash
mkdir -p compose-merge-lab/secrets
cd compose-merge-lab
printf '%s' 'local-demo-password-only' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-merge-lab\secrets | Out-Null
Set-Location compose-merge-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-password-only',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore`:

~~~gitignore
secrets/
.env
~~~

The password above is **for lab use only**. Never commit secrets or place them in public environments/logs. The Compose file uses `POSTGRES_PASSWORD_FILE` so the PostgreSQL image reads the mounted secret file.

### 9.2. Base File `compose.yaml`

~~~yaml
name: compose_merge_lab

x-common-service: &common-service
  restart: unless-stopped
  networks:
    - backend

x-common-env: &common-env
  APP_TIER: demo
  LOG_LEVEL: info
  SHARED_FLAG: "true"

services:
  api:
    <<: *common-service
    image: python:3.12-alpine
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    environment:
      <<: *common-env
      ROLE: api
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

  probe:
    <<: *common-service
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      <<: *common-env
      ROLE: probe

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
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
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Analyzing the YAML merge before adding the dev file:

- `x-common-service` defines a shared mapping with `restart` and `networks`.
- `api` and `probe` both inherit that mapping via `<<: *common-service`.
- `x-common-env` is a separate mapping for environment variables.
- `api.environment` and `probe.environment` use `<<: *common-env` to inherit `APP_TIER`, `LOG_LEVEL`, and `SHARED_FLAG`, and each adds its own `ROLE`.
- `db` does not reference the anchors so unrelated variables are not injected into PostgreSQL.
- `api` publishes no host port in the base file; `probe` can still call `api:8000` since both share `backend`.
- `db` has a secret, named volume, and healthcheck; API startup waits until DB is healthy. The demo HTTP server **does not query DB directly**; DB illustrates integrated resources.
- `APP_TIER`/`LOG_LEVEL` are container environment variables only; Python's `http.server` does not alter behavior based on them. We verify them with `printenv`.

### 9.3. Override File `compose.dev.yaml`

~~~yaml
services:
  api:
    command:
      - python
      - -u
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
    environment:
      LOG_LEVEL: debug
      TRACE_REQUESTS: "true"
    ports:
      - "127.0.0.1:8088:8000"
    healthcheck:
      interval: 5s

  probe:
    environment:
      APP_TIER: development
~~~

Here **there is no YAML `<<`**. The dev file only declares what it wants to change/add via **Compose model merge**:

- API `command` is **completely replaced** (adding `-u`).
- `LOG_LEVEL` changes from `info` to `debug`; `TRACE_REQUESTS` is added.
- `APP_TIER=demo`, `SHARED_FLAG=true`, and `ROLE=api` from base remain.
- API gains published port `127.0.0.1:8088:8000`.
- API healthcheck gets `interval=5s` while keeping `test`, `timeout`, and `retries` from base.
- Probe updates only `APP_TIER` to `development`; `LOG_LEVEL=info` and other keys stay.
- `db`, network, named volume, and secret remain in the merged model.

### 9.4. Inspect the Base Model Alone

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config
~~~

With the base file alone, `api` has no host published port in this example. On the Docker network, `probe` can still reach API via `api:8000` once containers run.

### 9.5. Inspect the Model After Merging Both Files

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
~~~

Compare the `services.api` section of your actual output against the expected table:

| API Attribute | After Merge |
| --- | --- |
| `image` | `python:3.12-alpine` |
| `restart` | `unless-stopped` |
| `networks` | Includes `backend` |
| `environment.APP_TIER` | `demo` |
| `environment.LOG_LEVEL` | **debug** |
| `environment.SHARED_FLAG` | `"true"` |
| `environment.ROLE` | `api` |
| `environment.TRACE_REQUESTS` | `"true"` |
| `command` | Contains `python -u -m http.server ...`; old command not appended |
| `ports` | Publishes `127.0.0.1:8088` to container port `8000` |
| `healthcheck.interval` | **5s** |
| `healthcheck.timeout` | **3s** |
| `healthcheck.retries` | **3** |
| `healthcheck.test` | Still the HTTP probe from the base file |

These attributes reflect the **expected model result**; exact formatting of numbers, strings, and lists in `config` may be normalized.

### 9.6. Why Not Reference an Anchor from Base Inside `compose.dev.yaml`?

The following syntax is **invalid** if `*common-env` is only defined in `compose.yaml`:

~~~yaml
# compose.dev.yaml — DO NOT USE
services:
  api:
    environment:
      <<: *common-env
      LOG_LEVEL: debug
~~~

The alias cannot locate the anchor within dev's **own document**. The right pattern in this lab is **not repeating the anchor**: declare only `environment.LOG_LEVEL` in dev, and let **Compose merge** keep the remaining variables from base.

This is the practical payoff of understanding both merge layers: no need to try referencing aliases across files.

### 9.7. Start the Dev Stack

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
docker compose -f compose.yaml -f compose.dev.yaml ps
~~~

Wait for DB and API to pass healthchecks. If your Compose plugin supports it:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml up -d --wait
~~~

Otherwise, monitor `ps`/`logs` until the API is healthy.

Test HTTP from a Linux/macOS host:

~~~bash
curl -fsS http://127.0.0.1:8088/
~~~

In PowerShell:

~~~powershell
Invoke-WebRequest http://127.0.0.1:8088/
~~~

Expect the directory listing page from `python -m http.server` and a successful HTTP status. This is not a production API; the simple app verifies that the port and command took effect.

### 9.8. Observe Runtime Variables

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv APP_TIER
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv LOG_LEVEL
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv SHARED_FLAG
docker compose -f compose.yaml -f compose.dev.yaml exec api printenv TRACE_REQUESTS
docker compose -f compose.yaml -f compose.dev.yaml exec probe printenv APP_TIER
docker compose -f compose.yaml -f compose.dev.yaml exec probe printenv LOG_LEVEL
~~~

Expected output in order:

~~~text
demo
debug
true
true
development
info
~~~

This demonstrates **environment variables passed into containers**, not that Python's HTTP server turns on debug tracing on its own.

### 9.9. Test Internal Network Connectivity Without Host Ports

Inside the `probe` container (Alpine includes BusyBox tools), run:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml exec probe wget -qO- http://api:8000/
~~~

`probe` and `api` share `backend`, so they connect using service name and **container port 8000**. Do not use `api:8088`—8088 is the **host published port**.

Removing the port mapping in the dev override cuts off `127.0.0.1:8088` from the host, while containers on the same network can still reach `api:8000` if the listener and network remain unchanged.

### 9.10. Inspect Healthchecks and Mounts

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml ps
docker compose -f compose.yaml -f compose.dev.yaml logs --tail=30 db
docker compose -f compose.yaml -f compose.dev.yaml ps -q db
~~~

Use the actual container ID to inspect `.Mounts`:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

`pgdata` is the project's named volume, untouched by the dev file. If you intend to alter mounts in another file, **compare the final model and runtime mounts** before starting the DB, because changing target or source can make the database point to the wrong data.

### 9.11. Clean Up Without Deleting Data

Always use the **exact same `-f` list and project name** when cleaning up:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml down
~~~

This stops/removes project containers and networks per Compose semantics while **preserving the named volume** `pgdata` by default. Never run `down -v` if you still need PostgreSQL data.

## 10. Control Experiment: YAML Merge vs. Compose Merge on `ports`

This is the single most important reasoning test and can be verified with `docker compose config` **without starting anything**.

### 10.1. Case A — YAML Anchor in One File

~~~yaml
x-defaults: &defaults
  ports:
    - "127.0.0.1:8080:80"

services:
  web:
    <<: *defaults
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8081:80"
~~~

YAML picks `web`'s direct `ports`. The result has **only 8081** from this document.

### 10.2. Case B — Compose Merge Across Two Files

`compose.yaml`:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8080:80"
~~~

`compose.dev.yaml`:

~~~yaml
services:
  web:
    ports:
      - "127.0.0.1:8081:80"
~~~

Compose can retain **both 8080 and 8081**, because they are two distinct published ports. If your goal is **only 8081**, use `!override` on a sufficiently new Compose version, or omit host ports in base and publish only in environment overrides.

### 10.3. Control Experiment Summary

| Property | YAML `<<` in One Document | Compose Multi-File Merge |
| --- | --- | --- |
| Scope | Mappings inside the same YAML document | Compose models across `-f` files |
| `ports` when key is overridden | Picks the **new list**, does not append | Merges by Compose rules; different published ports can **coexist** |
| `environment` when a new mapping appears at same level | **Does not deep-merge** nested mappings | **Merges per environment key** |
| Aliases across files | No | Cross-file aliases unnecessary; Compose merges models |
| Verification | Inspect resolved YAML or run `config` | Run `config` with all `-f` flags in order |

**Do not call both "YAML merge"**: the latter is a semantic model merge aware of Docker Compose concepts.

## 11. When to Use Anchors, Override Files, `extends`, or `include`?

| Mechanism | When to Use | Risks or Limitations |
| --- | --- | --- |
| YAML anchor/alias/`<<` | Reuse mapping fragments **within the same file** | Shallow merge; aliases cannot cross documents |
| `x-*` extension fields | Store config templates for anchors or external tools | `x-*` does not create running services on its own |
| Multiple `-f` files | Dev/test/CI need to layer **overrides onto a shared model** | File order, sequence merging, and path resolution |
| `extends` | Reuse/adjust a single service definition via Compose | Must understand service merging and file references; does not import all top-level resources |
| `include` | Assemble modular Compose applications/submodels | Has distinct path/project semantics and resource collisions unlike `-f` |

This lesson focuses on **comparing YAML merge and Compose model merge**. `extends` and `include` are advanced reuse/composition tools and should not be confused with YAML aliases.

### 11.1. Design Guidelines for Easy Review

- Within **one file**, use anchors for genuinely identical settings like logging/restart/networks, avoiding stacked `<<` layers that obscure which key wins.
- Across **environments**, keep one base file with topology, named volumes, secrets, and healthchecks; put host ports, bind sources, or log levels into separate overrides.
- Use a **fixed `-f` list and order** per environment, documented in README/scripts/pipelines.
- Run `config --quiet` and review `config` before `up` whenever changing networks, ports, volumes, or secrets.
- Avoid copy-pasting an entire service into an override if only a few keys change.
- When an override must replace an entire list, document the Compose plugin requirement for `!override`/`!reset`; never rely intuitively on "later list replaces earlier list."

## 12. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| YAML parser reports `unknown anchor` | Alias references an anchor from another file or undefined in this document | Move anchor into the same file or override only needed keys |
| Using `<<` drops inherited environment variables | YAML shallow merge: new `environment` mapping replaced old one | Anchor `environment` separately and use `<<` at the nested level |
| Adding dev file gives API two host ports | Compose port merge; distinct published ports coexist | `docker compose -f ... config`, consider `!override`/`!reset` |
| Overriding `command` skips the base command | `command` is a replacement exception | Read `services.api.command` in final model |
| Healthcheck uses an unexpected probe | `healthcheck.test` was replaced by override | `config` and `docker inspect State.Health.Log` |
| `env_file` has unexpected file list | `env_file` sequence can be appended in order | `config`, check runtime files and environment overrides |
| Variable in override turns empty | Per-file variable interpolation **before merge** | `config --environment`, use `:?` for required variables |
| Dev config alters DB data | Volume mount at same target overridden to a different source | `config` and container `.Mounts`; do not delete old volume |
| Override file in subdirectory finds wrong bind path | Multi-`-f` relative paths resolve against the base file | Check normalized paths in `config` |
| `compose.override.yaml` exists yet has no effect | Explicit `-f` list used or filename not auto-selected by CLI | Check exact Compose invocation and run `config` |
| `!override` gives tag error | Compose plugin lacks support or syntax is wrong | Check `docker compose version`, minimum 2.24.4 |
| `config` passes yet DB won't start | Syntax/model check does not replace runtime checks | `ps`, `logs`, volumes/secrets/healthcheck |
| API keeps old config after YAML edit | Container not reconciled/recreated with new model | `up -d`, `ps`, inspect environment |
| Works locally, CI opens wrong port | `-f` order, shell vars, port collision, or different project | Record exact CI command and final model |
| Multiple CI jobs collide on named volume | Fixed volume name or shared project name | Isolate project per job, inspect volumes, avoid careless `down -v` |
| Short config yet hard to understand | Too many layers of anchors and overrides | Use `config` as a review artifact and simplify hierarchy |

### Recommended Diagnostic Workflow

~~~text
Verify exact Compose command and -f order
                  │
                  ▼
Read YAML anchors within each file (no cross-file aliases)
                  │
                  ▼
Check interpolated vars with config --environment
                  │
                  ▼
docker compose -f ... -f ... config --quiet
                  │
                  ▼
docker compose -f ... -f ... config
                  │
                  ▼
Verify mapping / sequence / special replacement rules
                  │
                  ▼
If already up: inspect .Mounts/.Config/health and run runtime tests
~~~

Never edit a file and only look at `docker compose ps`: running containers may have been created from an older configuration or different file set. Review the final model before drawing conclusions.

## 13. Security, Data, and Operational Impact of Merging

### 13.1. Host Ports Change the Attack Surface

If the base file publishes `0.0.0.0:8080:8000` and the dev file adds `127.0.0.1:8081:8000`, merging can retain **both the wide port and the loopback port**. Reading only the new port 8081 in the dev file might trick you into thinking the API is no longer public.

Review `ports` in the effective model and enforce least-privilege access; never rely on `expose` as a firewall.

### 13.2. Volume Target Determines Real Data

If the base file mounts `pgdata:/var/lib/postgresql/data` and an override replaces it with a bind mount or different volume at the same target, PostgreSQL sees a different data directory. Old data may still remain in the prior source, yet the app **no longer mounts it**.

Check container `.Mounts` after `up`; never run destructive cleanup before locating the old source. Named volumes persist across recreations while correctly attached, **not as a substitute for backups**.

### 13.3. Secrets and `environment`

An override can accidentally place a password into `environment` or point `secrets.file` to the wrong file. Therefore:

- Use a secret mechanism appropriate for the image/runtime; PostgreSQL supports `POSTGRES_PASSWORD_FILE`.
- Do not print full `docker compose config`/`inspect` output to CI logs when models hold sensitive values.
- Restrict host/runner permissions on secret file directories.
- Do not embed secrets inside `x-*` anchors as a "reuse trick": `x-*` can be printed or read by external tools.
- Never treat `env_file` or `.env` as a secret manager.

### 13.4. Healthchecks and Dependency Ordering

Merging files can change `healthcheck.test`, interval, timeout, or `depends_on`. A broken probe can mark a live container `unhealthy`; conversely, an overly shallow probe can miss DB auth errors.

Review the effective model and runtime `docker compose ps`/`logs`; do not bump `retries` just to mask a merge discrepancy.

### 13.5. Reproducibility in CI

Using files with the same names is not enough. CI also requires:

- Identical **`-f` order**.
- Matching Compose version supporting required tags/features.
- Identical interpolation variable sources and runtime/secret files.
- Pinned image digests/platforms when strict reproducibility is needed.
- Non-conflicting project names, volumes, and ports across jobs.
- Real integration checks for DB, network, health, and data.

A helpful practice is saving the **sanitized `docker compose config` output** as a review artifact in code review/CI. Keep sensitive environment values out of logs.

## 14. Checklist Before Adding Another Override File

| Question | Expected Evidence |
| --- | --- |
| Is this YAML merge or Compose merge? | Is `<<` inside one file or are multiple `-f` flags used? |
| Where is the anchor defined? | In the same document as the alias |
| Are nested mappings replaced whole in YAML? | Check `environment`, `logging.options`, etc. |
| Is file order locked? | Scripts/pipelines specify `-f base -f override` |
| Which values are interpolated? | `config --environment` matches intended sources |
| Do any variables interpolate to empty? | Check `config`; use `:?` when required |
| Which fields are scalars? | Later file replaces value |
| Which fields are mappings? | Keys merge; matching keys take later value |
| Are `command`/`entrypoint`/`healthcheck.test` replaced? | Verify exact final command/probe |
| Are new `ports` added while old ports remain? | Review all host bindings |
| Do `volumes` share a target with different sources? | Review mounts; protect data |
| Are `!reset`/`!override` used? | Check minimum Compose version |
| Are paths in overrides accurate? | Normalized paths in `config` |
| Are secrets/env masked when debugging? | No sensitive output printed |
| Did `config --quiet` pass? | PASS |
| Was `config` reviewed? | Keys, lists, healthcheck, networks, volumes match intent |
| If stack is running, does runtime match model? | `ps`, `exec`, `inspect`, integration tests |
| Does cleanup target the right project and file set? | No accidental deletion of volumes or other projects |

## 15. Self-Check Questions and Exercises

**Exercise 1 — Identify the layer.** Explain the difference between `<<: *common` in one YAML file and `docker compose -f compose.yaml -f compose.dev.yaml config`. At what stage does Compose understand services, ports, and volumes?

**Exercise 2 — YAML shallow merge.** An anchor has `environment: {A: one, B: two}`. A service uses `<<: *anchor` and also declares `environment: {A: override}`. After YAML merge, does `B` remain? Write the nested-anchor pattern to keep `B`.

**Exercise 3 — Compose mapping merge.** Base file has `environment: {A: one, B: two}`, dev file has `environment: {A: override}`. How does the Compose model result differ from Exercise 2, and why?

**Exercise 4 — Command replacement.** Base uses `command: ["python","-m","http.server","8000"]`, dev uses `command: ["python","-u","-m","http.server","8000"]`. Does Compose run both commands in sequence?

**Exercise 5 — Healthcheck test.** Base has `healthcheck.test` and `interval: 10s`; override changes `test` and `interval: 5s`. Is an omitted `timeout` preserved, and why?

**Exercise 6 — `ports` sequence.** Base has `127.0.0.1:8080:8000`, override has `127.0.0.1:8081:8000`. Explain why both host ports can coexist. Propose how to replace the list completely on newer Compose versions.

**Exercise 7 — Volume uniqueness.** Base mounts `dbdata:/var/lib/postgresql/data`; override mounts `another:/var/lib/postgresql/data`. What can happen to PostgreSQL data? Which inspection commands should you run before concluding the data was deleted?

**Exercise 8 — Cross-file anchors.** Why can't `*common-env` in `compose.dev.yaml` find an anchor defined only in `compose.yaml`? If you only need to change `LOG_LEVEL`, how should you write the override?

**Exercise 9 — Pre-merge interpolation.** With `APP_MODE` unset and no `.env`, base uses `${APP_MODE:-base}` and override uses `${APP_MODE:-dev}`. What is the final result? What if the shell sets `APP_MODE=ci`?

**Exercise 10 — Lab practice.** Create both files from Section 9. Run `config` with base alone and with both files. Tabulate `LOG_LEVEL`, `APP_TIER`, `ports`, `command`, and `healthcheck.interval`.

**Exercise 11 — Runtime.** Start the dev lab, check `printenv` inside API and probe, make HTTP calls from the host and from probe via `api:8000`. Why isn't port 8088 used between two containers on the same network?

**Exercise 12 — File order.** Swap to `-f compose.dev.yaml -f compose.yaml` (inspect via `config` only; no need to `up`). Which keys swap precedence? Why can changing the first file alter relative paths?

**Exercise 13 — `!reset`/`!override`.** When should you use `!reset []` vs. `!override`? What version constraint applies to `!override`?

**Exercise 14 — CI.** Propose a merge-validation workflow before running integration tests: file order, interpolation sources, plugin version, `config --quiet`, reviewing ports/volumes/secrets, then testing API/DB.

**Exercise 15 — Security.** Why might a dev file adding `127.0.0.1:8081:8000` **fail to close** host port `0.0.0.0:8080:8000` from the base file? State steps to prevent unintended port exposure.

**Exercise 16 — Choosing the reuse tool.** You want to share `restart`/`logging` across three services **in the same file**, and elsewhere override a host port **only for CI**. Where do YAML anchors fit, and where do override files fit?

**Exercise 17 — Troubleshooting.** After adding an override file, API turns `unhealthy` and PostgreSQL comes up like a blank database. Outline two separate diagnostic branches: mis-merged `healthcheck.test` and changed `volumes` source/target, without running `down -v` before locating the data source.

**Completion criteria:** You can look at a configuration and identify which merge mechanism is active, compute the exact outcome for `environment`/`ports`/`command`/`volumes`, use `docker compose config` as evidence, and explain the practical impact of merging on ports, data, secrets, healthchecks, and CI.

## Conclusion

**YAML `<<` and Compose multi-file merge operate at two different layers.** YAML anchors, aliases, and merge keys reuse mappings **within a single document** and neither deep-merge nested mappings nor append sequences. Docker Compose parses each file, interpolates variables per file, and then merges service models according to semantic rules: scalars replace, mappings merge by key, lists generally append, certain resources use uniqueness keys, and `command`/`entrypoint`/`healthcheck.test` follow special replacement rules. In multi-container stacks with networks, volumes, secrets, and healthchecks, this difference can alter host ports, data sources, or health probes. Reliable practice is to **keep `-f` order explicit, check plugin versions, run `docker compose config`, and verify runtime state** before treating an override as safe and accurate.
