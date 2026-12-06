# Combining Multiple `env_file` Entries and Checking Override Order

## Goals and Use Cases

In the **Container Environment Variables** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a multi-service stack often needs different configuration groups: shared defaults, dev/test environment adjustments, and per-machine local tweaks. Repeating every variable in each service or creating a single giant file makes it easy to miss edits, lose track of final values, and struggle to reproduce test results.

Docker Compose lets a service read **multiple environment files** with `env_file:`. Files are processed **in order from top to bottom**; if a key appears multiple times, **the value from the last file wins**. Afterward, the service's `environment:` field can still override values read from `env_file`.

After this lesson, you will be able to:

- Distinguish a **service's** `env_file:` from `--env-file` on the CLI and the `.env` file used for **Compose interpolation**.
- Build layered configuration: `common.env` → `dev.env` → `local.env`.
- Predict a variable's final value when **keys collide**, when a later file sets an empty variable, or when `environment:` overrides it.
- Use `required: false` for optional files, and know when `format: raw` is needed.
- Inspect configuration with `docker compose config` and verify the actual environment using `docker compose exec` or `run -e`.
- Avoid leaking secrets through files, logs, `config` output, and inspection commands.

**Core rule:** Among the `env_file` entries of **the same service**, a **later** file takes higher precedence than an earlier one. However, `environment:` declared directly on the service **outranks the entire `env_file` list**, even if the value in `environment:` is empty or unresolved.

## 1. Three Easily Confused Mechanisms

Consider three different configuration snippets:

~~~yaml
# In compose.yaml
services:
  worker:
    image: python:3.12-alpine
    env_file:
      - ./env/common.env
      - ./env/dev.env
    environment:
      APP_ROLE: worker
~~~

~~~bash
# CLI option: supplies values for Compose interpolation
docker compose --env-file .env.compose config
~~~

~~~dotenv
# .env.compose file on the host
WEB_PORT=18093
~~~

Meaning:

| Mechanism | Where Declared | Primary Effect |
| --- | --- | --- |
| `services.worker.env_file:` | In `compose.yaml` | Reads one or more files and injects variables into **the `worker` container's environment** |
| `services.worker.environment:` | In `compose.yaml` | Assigns/overrides environment variables **inside the `worker` container** |
| `docker compose --env-file .env.compose` | Compose command option | Supplies variables for Compose to **interpolate** expressions such as `${WEB_PORT}` in the config model |
| Default `.env` file | Loaded by Compose per directory/context rules when no alternative source is specified | Primarily serves as a source for **interpolation** and CLI configuration |
| `docker compose run -e KEY=VALUE` | Option when running a one-off container | Overrides environment variables of **the container launched by the `run` command** |

A variable that exists only in the `.env` file used for interpolation **does not automatically appear inside the container**. To pass it into the container, you must use `env_file:`, `environment:`, or another explicit variable-passing method.

Conversely, a service's `env_file:` is **not** a general mechanism for populating fields like `ports:`, `image:`, and `name:` in Compose. When those fields contain `${VAR}`, supply the variables through the shell, `.env`, or `--env-file` on the CLI.

### Two-Flow Diagram

~~~mermaid
flowchart TD
    A["Shell / .env / CLI --env-file"] --> B["Compose interpolates YAML"]
    C["compose.yaml: image, ports, environment"] --> B
    B --> D["Processed Compose model"]
    E["Service env_file:<br/>common.env → dev.env → local.env"] --> F["Merge container variables"]
    D --> F
    F --> G["Docker Engine creates container<br/>with final environment"]
    G --> H["Application reads needed variables"]
~~~

In practice, Compose can also interpolate **values inside an `env_file`** per its syntax rules, so these variable sources interact. Nevertheless, always keep separate two distinct questions: **what variable sources feed configuration parsing**, and **what final list of variables is passed into the container**.

## 2. Multi-`env_file` Syntax: Top-to-Bottom Order

Minimal configuration:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "env; sleep 3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
      - ./env/local.env
~~~

Compose reads the three files in order. If all three contain `LOG_LEVEL`:

~~~dotenv
# env/common.env
LOG_LEVEL=info
RETRY_COUNT=2
APP_MODE=base
~~~

~~~dotenv
# env/dev.env
LOG_LEVEL=debug
RETRY_COUNT=5
~~~

~~~dotenv
# env/local.env
LOG_LEVEL=trace
~~~

The final container values are:

| Variable | `common.env` | `dev.env` | `local.env` | Final Value |
| --- | --- | --- | --- | --- |
| `LOG_LEVEL` | `info` | `debug` | `trace` | **`trace`** |
| `RETRY_COUNT` | `2` | `5` | Not declared | **`5`** |
| `APP_MODE` | `base` | Not declared | Not declared | **`base`** |

**The "later file wins" rule applies key by key**—it does not mean a later file wipes out the entire contents of earlier files. Variables present only in `common.env` persist if subsequent files do not redeclare them.

Also avoid repeating the exact same key **multiple times within a single file**, as that causes confusion and is not transparent configuration. Keep each key declared once per file, and use **multiple explicitly ordered files** when intentional overrides are needed.

## 3. `environment:` Outranks `env_file:`

Suppose the merged environment files produce `LOG_LEVEL=trace`, yet the service declares:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
      - ./env/local.env
    environment:
      LOG_LEVEL: "warning"
      APP_ROLE: "worker"
~~~

Final result:

- `LOG_LEVEL=warning` because `environment:` **overrides** `LOG_LEVEL=trace` from the last file.
- `APP_ROLE=worker` is added by `environment:`.
- `RETRY_COUNT=5` and `APP_MODE=base` are still supplied by the `env_file` entries since nothing overrides them.

### Empty Values Also Override

~~~yaml
environment:
  LOG_LEVEL: ""
~~~

The final value is an **empty string**—it does not fall back to `LOG_LEVEL=trace` from `local.env`. This is useful when intentionally disabling an option, but it can cause failures if the application actually requires a non-empty value.

### Omitting a Value Can Unset the Variable

~~~yaml
environment:
  LOG_LEVEL:
~~~

In this form, Compose attempts to look up `LOG_LEVEL` from an appropriate source to resolve it. If it cannot be resolved, the variable may be **omitted from the container environment**, even if `env_file` previously defined a value. Do not treat `LOG_LEVEL:` as meaning "do not override." To preserve the value from the files, **omit the `LOG_LEVEL` key completely** from `environment:`.

Because this case also depends on the shell/`.env` environment, check `docker compose config` and `docker compose exec worker ...` rather than guessing.

## 4. Full Precedence Order in the Container Environment

For common sources in Docker Compose, Docker documentation lists precedence from highest to lowest:

1. `docker compose run -e KEY=VALUE`: temporary override on the **one-off container** created by `run`.
2. Values supplied to `environment:` or `env_file:` **via interpolation** from the shell/`.env` or `--env-file`.
3. Values set directly in `environment:` in the Compose file.
4. Values from service-level `env_file:` (merged **top to bottom**).
5. `ENV` predefined in the image (Dockerfile) when not overridden by the sources above.

To interpret this list accurately:

- **Within a single service**, start with the practical rule: later `env_file` beats earlier file; `environment` beats `env_file`.
- Position 2 describes **the case where a value is pulled via interpolation** from another source; it does not mean a variable that merely exists in the shell automatically enters the container.
- `run -e` affects only **the container created by the `run` command**, and does not alter the environment of a container already running from `docker compose up -d`.
- Image `ENV` acts as a default baseline; overriding it in Compose does not modify the image itself.

Example:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL_OVERRIDE:-warning}"
~~~

If the interpolation source lacks `LOG_LEVEL_OVERRIDE`, Compose uses `warning`; if the shell or `--env-file` supplies `LOG_LEVEL_OVERRIDE=error`, the container receives `LOG_LEVEL=error`. Note: `LOG_LEVEL_OVERRIDE` is only an **interpolation source variable**; the container receives `LOG_LEVEL` as determined by `environment:`.

## 5. Required vs. Optional Files: `required`

By default, every file specified in `env_file` **must exist**. If a file is missing, Compose reports an error rather than treating it as empty.

Starting with Docker Compose **2.24.0**, you can use the long-form syntax:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/common.env
        required: true
      - path: ./env/dev.env
        required: true
      - path: ./env/local.env
        required: false
~~~

Here:

- `common.env` and `dev.env` are **required** files, matching the default `required: true` behavior.
- `local.env` is an **optional** file; if it does not exist, Compose **skips this entry** and continues.
- If `local.env` exists, its variables are processed as a file at **the end of the list**, so it can override keys from the first two files.

This works well when a development team commits shared config in Git while allowing each developer to customize an uncommitted local file. On Compose versions older than **2.24.0**, upgrade Compose or temporarily omit optional entries from the model; do not expect `required: false` to work on every version.

**Relative paths** in `env_file:` are resolved from **the directory containing the Compose file**, not necessarily the working directory from which you invoke the command. Avoid machine-specific absolute paths, as Compose may warn and the file becomes unportable to CI or other machines.

## 6. `env_file` Format and Easy-to-Misunderstand Cases

A service environment file typically has `KEY=VALUE` lines:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
RETRY_COUNT=3
FEATURE_ENABLED=true
OPTIONAL_MESSAGE=
# Lines starting with # are comments
~~~

The table below shows key forms:

| Line in `env_file` | Meaning |
| --- | --- |
| `KEY=value` | Sets `KEY` to string `value` |
| `KEY=` | Sets `KEY` to an **empty string** |
| `KEY` | Variable is treated as **unset**, not equivalent to `KEY=` |
| `KEY="a b"` | Value with spaces; quotes are parsed per Compose rules |
| `KEY='literal $NAME'` | Single quotes keep the value literal |
| `KEY=${SOURCE:-fallback}` | In default Compose parsing mode, can **interpolate** from an appropriate variable source |
| `KEY=value # note` | Everything after the space and `#` is a comment |
| `KEY=value#not-comment` | A `#` directly attached to the value is part of the value |

**Distinguishing empty and unset when a later file overrides:**

~~~dotenv
# env/common.env
EMPTY_CASE=from-common
UNSET_CASE=from-common
~~~

~~~dotenv
# env/dev.env
EMPTY_CASE=
UNSET_CASE
~~~

After processing the second file, `EMPTY_CASE` becomes an **empty string**, whereas `UNSET_CASE` is treated as **unset**. Do not use a line without `=` when you want an empty string observable via `printenv`; write `KEY=`.

### Interpolation Inside Files Can Affect Results

Suppose `dev.env` has:

~~~dotenv
LOG_LEVEL=${LOG_LEVEL_SOURCE:-debug}
~~~

The value is not necessarily the literal string `${LOG_LEVEL_SOURCE:-debug}`: Compose may perform interpolation before passing the variable to the container. If `LOG_LEVEL_SOURCE=warning` exists in a higher-precedence source, `LOG_LEVEL` can become `warning`.

When you want to preserve characters like `$`, `${...}`, or quotes verbatim, distinguish **single quotes** inside files from the `format: raw` option (next section). Do not assume `env_file` is always transferred byte-for-byte as plain text.

## 7. `format: raw`: Avoiding Standard Value Processing

Since Docker Compose **2.30.0**, the long-form `env_file` syntax supports `format: raw`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/literal.env
        format: raw
~~~

In `raw` mode, Compose still reads `KEY=VALUE` entries, but does not attempt to interpret **values** through standard interpolation. It passes values containing `$` and quotes more literally, which is useful when those values are interpreted later by another program.

Example of intentionally chosen content:

~~~dotenv
TEMPLATE_TEXT=${UNRESOLVED_VAR}
QUOTED_PAYLOAD="hello"
~~~

With `format: raw`, characters in the value portion are preserved in raw mode (including `$` symbols and quotes), rather than being interpolated or stripped of quotes as in the default mode.

**Keep in mind:**

- `format: raw` **is not encryption**, and it is not a way to manage secrets.
- It applies only to **the declared file**, and does not switch the entire Compose file into raw mode.
- Machines running Compose older than **2.30.0** must upgrade or use a compatible representation.
- Verify with `docker compose config` and the container environment to ensure the application receives the exact literal values expected.

## 8. Lab: Tracing Layered Overrides with a Python Worker and Redis

This lab uses a Compose stack with:

- **`worker`** running Python, printing **only non-sensitive sample variables** and keeping the process alive for inspection via `exec`.
- **`cache`** running Redis with a healthcheck; `worker` is orchestrated to start after Redis is healthy.
- Three files **`common.env` → `dev.env` → `local.env`** for the `worker` service, with `local.env` being optional.
- A Redis named volume to persist data across container recreations.

**Prerequisites:** Docker Engine/Desktop running, `docker compose version` reporting **Compose 2.24.0 or newer** to support `required: false`, and ability to pull images on the first run. Create a dedicated lab directory so other stacks are unaffected. The guide files below are created by you in the lab directory and contain no real passwords.

### Step 1: Prepare File Structure

~~~text
env-layer-lab/
├── compose.yaml
└── env/
    ├── common.env
    └── dev.env
    # local.env does not exist in the initial stage
~~~

Create `env/common.env`:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
RETRY_COUNT=2
SHARED_FLAG=common
EMPTY_CASE=from-common
UNCHANGED_FROM_COMMON=yes
~~~

Create `env/dev.env`:

~~~dotenv
LOG_LEVEL=debug
RETRY_COUNT=5
EMPTY_CASE=
NEW_KEY=from-dev
~~~

**Do not create** `env/local.env` yet. The goal is to test how Compose handles `required: false` and the order of the first two files.

### Step 2: Create `compose.yaml`

~~~yaml
name: env-layer-lab

services:
  worker:
    image: python:3.12-alpine
    env_file:
      - path: ./env/common.env
        required: true
      - path: ./env/dev.env
        required: true
      - path: ./env/local.env
        required: false
    environment:
      APP_ROLE: "worker"
      CACHE_HOST: "cache"
    depends_on:
      cache:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        keys = (
            "APP_MODE", "LOG_LEVEL", "RETRY_COUNT",
            "SHARED_FLAG", "EMPTY_CASE",
            "UNCHANGED_FROM_COMMON", "NEW_KEY", "ONLY_LOCAL",
            "APP_ROLE", "CACHE_HOST"
        )
        for key in keys:
            if key in os.environ:
                print(f"{key}={os.environ[key]!r}", flush=True)
            else:
                print(f"{key}=<UNSET>", flush=True)
        time.sleep(3600)

  cache:
    image: redis:7-alpine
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

`worker` only **prints and stays alive**; it does not connect to Redis despite having `CACHE_HOST=cache`. `depends_on` and the healthcheck only illustrate startup orchestration. This is the difference between **Compose supplying configuration** and **an application actively using that configuration**.

### Step 3: Verify with Only `common.env` and `dev.env`

In the directory containing `compose.yaml`, run:

~~~bash
docker compose config --quiet
docker compose config
docker compose config --services
~~~

`config --quiet` checks validity. `docker compose config` by default can **resolve service `env_file` variables** into the final service environment. If you want to inspect the model without resolving service `env_file` entries:

~~~bash
docker compose config --no-env-resolution
~~~

Expected results for `worker`:

| Variable | Result | Winning Source |
| --- | --- | --- |
| `APP_MODE` | `development` | `common.env` |
| `LOG_LEVEL` | `debug` | `dev.env` overrides `info` |
| `RETRY_COUNT` | `5` | `dev.env` overrides `2` |
| `SHARED_FLAG` | `common` | `common.env` |
| `EMPTY_CASE` | Empty string | `dev.env` overrides `from-common` via `KEY=` |
| `UNCHANGED_FROM_COMMON` | `yes` | Only in `common.env` |
| `NEW_KEY` | `from-dev` | Only in `dev.env` |
| `ONLY_LOCAL` | Unset | `local.env` does not exist yet |
| `APP_ROLE` | `worker` | `environment:` |
| `CACHE_HOST` | `cache` | `environment:` |

The **absence of `local.env`** does not make `config` fail because that entry is declared `required: false`.

### Step 4: Start Up and Verify Inside the Container

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
docker compose exec worker python -c "import os; print(repr(os.getenv('EMPTY_CASE')))"
docker compose exec cache redis-cli PING
~~~

Expected results:

- `worker` logs show `LOG_LEVEL='debug'`, `RETRY_COUNT='5'`, and `EMPTY_CASE=''`.
- `os.getenv('LOG_LEVEL')` returns `'debug'`.
- `os.getenv('EMPTY_CASE')` returns `''` (empty string), **not `None`**.
- Redis returns `PONG`.

Printing `repr` in the lab makes **empty strings** easier to spot than `printenv`, which only prints a blank line. Only print values like this when testing **non-sensitive** variables.

### Step 5: Add `local.env` to Change the Precedence Order

Create `env/local.env`:

~~~dotenv
LOG_LEVEL=trace
SHARED_FLAG=local
ONLY_LOCAL=enabled
~~~

Do not edit `compose.yaml`. Run:

~~~bash
docker compose config
docker compose up -d --force-recreate worker
docker compose logs --tail=30 worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
~~~

Because `local.env` sits at **the end** of the list:

- `LOG_LEVEL` changes from `debug` to `trace`.
- `SHARED_FLAG` changes from `common` to `local`.
- `ONLY_LOCAL` newly appears with `enabled`.
- `RETRY_COUNT` remains `5`; the local file does not contain that key.

`--force-recreate worker` ensures the new `worker` container picks up the updated variable set. Editing an env file and only running `docker compose restart` or `start` **is not a reliable way to update the environment of an already-created container**: the environment is set when the container is created.

### Step 6: Override with Service-Level `environment:`

Keep all three env files unchanged, and edit **only** `worker`'s `environment:` section to:

~~~yaml
environment:
  APP_ROLE: "worker"
  CACHE_HOST: "cache"
  LOG_LEVEL: "warning"
~~~

Validate and recreate:

~~~bash
docker compose config
docker compose up -d --force-recreate worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
~~~

Expected value is `'warning'`, **not `'trace'`**. Service `environment:` outranks `env_file` even though the local file is placed last.

Next, test replacing `LOG_LEVEL: "warning"` with `LOG_LEVEL: ""`, then run `config` and `up -d --force-recreate worker`. The result is an **empty string**, not reverting to `trace`. Once done testing, you can restore `LOG_LEVEL: "warning"`.

### Step 7: `docker compose run -e` Overrides for One Execution

With `environment:` currently setting `LOG_LEVEL: "warning"`, run a one-off container:

~~~bash
docker compose run --rm --no-deps -e LOG_LEVEL=cli worker python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

Expected output is `cli`. `--rm` removes the one-off container after the command finishes; `--no-deps` avoids starting extra dependencies for this check.

Inspect **the `worker` container running from `up -d`**:

~~~bash
docker compose exec worker python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

The value is still `warning` (or `''` if you did not revert the empty-string test). `run -e` **does not alter the environment of an existing container**.

### Step 8: Check Volume Data and Clean Up the Lab

You can write a test key to Redis:

~~~bash
docker compose exec cache redis-cli SET lesson_env_file "layered"
docker compose exec cache redis-cli GET lesson_env_file
~~~

Finally:

~~~bash
docker compose down
~~~

`down` removes the project's containers and networks but **preserves the named volume** `cache_data` by default. If this truly is a lab environment, confirm the data is no longer needed before running:

~~~bash
docker compose down -v
~~~

`-v` can delete named volumes and the data inside them. **The order of `env_file` entries does not change volume-retention rules**; those are two independent parts of Compose.

## 9. Inspecting at the Right Layer: Avoiding Misread Output

When explaining why a variable received an unexpected value, identify which layer you are inspecting:

| Command | What Does It Check? | What Does It Not Prove? |
| --- | --- | --- |
| `docker compose config` | Processed Compose configuration, including resolved env file values by default | Does not prove the current container was recreated |
| `docker compose config --no-env-resolution` | Model before resolving service `env_file` entries | Does not show the complete final environment |
| `docker compose config --environment` | Variables Compose uses for **config interpolation** | Not the full list of variables inside the container |
| `docker compose ps` | Status, containers, and services of the project | Does not show full environment variable values |
| `docker compose logs worker` | Program logs, if the program prints the details being checked | Does not prove every variable was used by the app |
| `docker compose exec worker printenv LOG_LEVEL` | Value inside the **running container** | Does not prove the application itself read or applied that variable |
| `docker compose run --rm -e ...` | Environment of a **one-off container** with its own overrides | Does not alter previously running containers |
| `docker inspect` | Container runtime config; may include env | Not a safe place to export/share secrets |

**Warning:** `config`, `inspect`, `printenv`, and logs can expose variable contents. When handling real data, check only **key names**, presence/absence status, or masked values; avoid sharing raw output.

## 10. Practices for Dev, CI, and Integration Testing

A manageable convention:

~~~text
env/
  common.env      # Shared non-sensitive config
  development.env # Per-environment overrides
  test.env        # Overrides for integration testing
  local.env       # Personal, optional, and uncommitted if containing internal details
~~~

Service pattern:

~~~yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/common.env
      - path: ./env/development.env
      - path: ./env/local.env
        required: false
    environment:
      APP_ROLE: worker
~~~

Apply these principles:

1. **Establish a fixed, logical order:** `common` → specific environment → local adjustments. Do not put a low-priority file at the end.
2. **Assign clear ownership per key:** e.g., `LOG_LEVEL` can be overridden per environment, whereas `DATABASE_HOST` may need tighter control.
3. **Avoid duplicate keys within a file:** keep one declaration per key in each file.
4. **Fail fast when required files are missing:** rely on the default `required: true`; mark `required: false` only for truly optional files.
5. **Validate in CI:** run `docker compose config --quiet` and verify a set of **non-sensitive** variables received expected values before testing.
6. **Recreate containers when env changes:** `docker compose up -d` applies new configuration; use `--force-recreate` when you must be certain of fresh creation. `restart` does not update an already-created container's env.
7. **Do not use `env_file` as a secret store:** environment variables can appear in inspect output, logs, and crash reports. Use Compose `secrets` and proper credential management for real passwords or tokens.
8. **Document startup invocation:** specify `-p`, `-f`, profiles, env files used for interpolation, and each service's `env_file` entries; do not rely on accidental shell state.

**Important for persistent data:** changing environment variables can cause an application to **switch which database it connects to or where it writes data**. Even though Compose does not delete volumes, the application might initialize fresh data or hit the wrong backend if a variable like `DB_HOST` or `DATA_DIR` gets overridden. Therefore, test application behavior, healthchecks, and data integrity after changing env files.

## 11. Common Pitfalls

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Container variable differs from `common.env` | A later `env_file` overrides it | Read top to bottom; search for the same key across all files |
| `local.env` has `LOG_LEVEL=trace` but container gets `warning` | `environment:` overrides file values | Check both `environment:` and `env_file:` |
| Missing local file causes `config` error | `required: false` not declared or Compose too old | Upgrade to Compose 2.24+ or remove the optional entry |
| `env_file` points to `./env/dev.env` but reports not found | Confused relative path with CLI working directory | Resolve paths from **the directory containing the Compose file** |
| Variable in CLI `.env` is missing inside the container | `.env` is used for interpolation, not yet passed to container | Add service `env_file` or `environment` |
| `docker compose config --environment` does not list variables from service env files | Viewing Compose interpolation sources, not all container env vars | Use `config` and `exec` to cross-check |
| Later file has `KEY=` and app receives empty string | Later file overrides with empty | Check intent; remove the key from the later file to keep earlier value |
| Later file writes `KEY` without `=` and variable disappears | Valueless line is treated as unset | Use `KEY=` if you need to keep the variable as an empty string |
| Edited env file but `exec` still sees old value | Existing container was not recreated | Use `up -d --force-recreate worker` when you want to verify cleanly |
| `$` character in value gets substituted | Compose interpolates file values in standard mode | Use appropriate single quotes or `format: raw` (Compose 2.30+) |
| Quotes in payload look different to the app | File parser strips/interprets quotes | Check quoting syntax; consider `format: raw` |
| `run -e` prints new value while `exec` still prints old value | `run` launches an independent one-off container | Keep scopes straight; update service config and recreate to change the main container |
| Dev works with right vars while CI gets different values | Different files/shell vars or `-f` combinations | Record inputs per job; inspect `config` in CI |
| Token value appears in logs or `inspect` | Environment variables used for secrets and printed raw | Revoke the token if exposed; switch to a secrets mechanism and restrict read access |

## 12. Knowledge Self-Check

**Question 1.** `base.env` has `TIMEOUT=10`, and `test.env` below it has `TIMEOUT=30`. With no other overrides, what does the container receive?  
**Answer:** `30`, because the file appearing later wins on duplicate keys.

**Question 2.** `local.env` at the end contains only `LOG_LEVEL=trace`. Does it erase `TIMEOUT=30` from earlier files?  
**Answer:** No. Keys not redeclared are preserved.

**Question 3.** The last `env_file` sets `LOG_LEVEL=trace`, but `environment: {LOG_LEVEL: "warning"}`. What is the final value?  
**Answer:** `warning`, because `environment:` outranks all `env_file` entries.

**Question 4.** If `environment:` sets `LOG_LEVEL: ""`, does the value revert to `trace`?  
**Answer:** No, it becomes an empty string.

**Question 5.** How do `OPTIONAL_FLAG=` and `OPTIONAL_FLAG` differ inside an env file?  
**Answer:** The form with `=` sets an empty string; the form without `=` leaves the variable unset.

**Question 6.** `.env.compose` provides `WEB_PORT=18093` via `docker compose --env-file .env.compose`. Does that variable automatically appear in `worker`?  
**Answer:** No. It is a source for Compose interpolation; service `environment` or `env_file` is required to pass it into the container.

**Question 7.** What problem does `required: false` solve and which Compose version does it need?  
**Answer:** Skips optional `env_file` entries that do not exist; requires Docker Compose 2.24.0 or newer.

**Question 8.** Why might editing `dev.env` and running only `docker compose restart worker` fail to update variables?  
**Answer:** A container's environment is set at container creation time. You need `up` to recreate it, or `up --force-recreate` to be certain.

**Question 9.** What does `format: raw` do? Does it encrypt values?  
**Answer:** It keeps file values raw, preventing Compose from interpolating/parsing characters like `$` and quotes; **it does not encrypt** and does not replace secrets.

**Question 10.** Which command proves a value reached **a running container**, rather than only being resolved on paper by Compose?  
**Answer:** `docker compose exec worker printenv VAR_NAME` or a similar safe environment check. To distinguish an empty string from unset, you can use Python `os.environ` with `repr` for non-sensitive variables.

**Conclusion:** When using multiple `env_file` entries, trace them in the order **top file → bottom file → `environment` → temporary `run -e` override**. Use `docker compose config` to inspect the model and `exec` to verify the actual container environment; do not conflate the two layers.

## References

- Docker Docs — [Compose container specification: `env_file` and `environment`](https://docs.docker.com/reference/compose-file/container-spec/): override order, relative paths, empty/unset values, `required`, and `format: raw`.
- Docker Docs — [Set environment variables within your container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): multiple `env_file` entries, `environment:` precedence, `run -e`, and security limits.
- Docker Docs — [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): order of variable sources in the container environment.
- Docker Docs — [Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file`, interpolation syntax, and value sources.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--environment`, `--no-env-resolution`, inspecting the processed model.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): managing secrets rather than placing credentials directly in env files.
