# Avoiding the Misconception That .env Automatically Injects All Variables into Containers

In the **Configuration Interpolation** chapter, a very common mistake with Docker Compose is thinking: "I put the variable in `.env`, so every container's process will be able to read it." In reality, **`.env` is primarily a source of values for Compose to interpolate the configuration file**. Variables inside `.env` **are not automatically injected into each container's environment**.

For a container to receive a variable, it must be explicitly specified through `services.<service>.environment`, `services.<service>.env_file`, an `ENV` value baked into the image, or an appropriate runtime mechanism. Confusing these two steps easily leads to situations where `docker compose config` shows the expected value, yet `docker compose exec` cannot find it; or editing `.env` leaves containers keeping old ports and old values.

This lesson uses a dev/test stack of **Nginx + PostgreSQL** to distinguish interpolation sources, runtime configuration, and in-container variables. The example also includes a network, named volume, secret file, healthcheck, and service dependency, placing environment variable handling in the real context of multi-container application operations.

## 1. Two Separate Steps: Compose Interpolates, Then Docker Creates Containers

Distinguish two questions:

1. **Which values does Compose use to read `compose.yaml`?** Variables from the shell environment, `.env`, or a source selected via `--env-file` can turn expressions like `${WEB_PORT:-8080}` into concrete values.
2. **Which variables does the container receive?** When creating a container, Compose passes the service's explicitly declared `environment`/`env_file` variables, combined with default environment variables from the image according to precedence rules.

High-level diagram:

~~~mermaid
flowchart TD
    A["Shell variables when running Compose"]
    B[".env or --env-file (interpolation source)"]
    Y["compose.yaml"]
    A --> I["Compose substitutes variable expressions in YAML values"]
    B --> I
    Y --> I
    I --> M["Interpolated Compose model"]
    M --> P["ports, image, networks, volumes, ..."]
    M --> E["Service environment field"]
    F["Service env_file field"] --> C["Container environment"]
    E --> C
    D["ENV from image"] --> C
    C --> R["Application reads variables at runtime"]
~~~

**Quick example:** `.env` contains:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
ONLY_IN_DOTENV=not-exported
~~~

And `compose.yaml` contains:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

After interpolation, Compose creates host port mapping `8080` and passes `APP_MODE=development` into the `web` container. However, `WEB_PORT` is only used to create the **port mapping**, and `ONLY_IN_DOTENV` is not referenced by the YAML at all. Neither variable **automatically becomes an environment variable inside `web`**.

This is why you must inspect **what Compose plans to apply** using `docker compose config` and **the actual container environment** using `docker compose exec`, rather than inferring from `.env` contents alone.

### Source Comparison Table

| Source / field | Function | Automatically injects all variables into containers? |
| --- | --- | --- |
| `.env` next to Compose project | Default interpolation source in typical invocations; can also set `COMPOSE_*` CLI control vars | **No** |
| Variables in the shell invoking `docker compose` | Participate in interpolation; typically override same-named `.env` values | **No**, unless declared via runtime config |
| `docker compose --env-file ./test.env ...` | Selects file for Compose to interpolate values | **No** |
| `services.web.env_file` | Loads variables from the file into service `web` | **Yes**, for that service |
| `services.web.environment` | Declares/overrides variables for service `web` | **Yes**, for declared variables |
| `ENV` in Dockerfile/image | Default environment values of the image | Yes, unless overridden by runtime config |
| `build.args` | Supplies build arguments to Dockerfile when building images | Does not automatically become runtime variables |
| `secrets` | Supplies sensitive content as file mounts | Does not automatically turn secret content into environment variables |

A file named `.env` can certainly be **explicitly declared** as `env_file`. In that case, the service receives variables from that file **because `env_file` was declared**, not because Compose automatically sends all `.env` variables to all containers.

## 2. Compose Interpolation Expressions You Need to Know

Compose supports `$VAR` and `${VAR}`, with the curly-brace form usually easier to read when concatenating strings and using operators. The difference between an **unset** variable and a **set-but-empty** variable directly affects the outcome.

| Syntax | How it works |
| --- | --- |
| `${VAR}` | Uses variable value; when missing with no default, Compose may warn and substitute empty string. |
| `${VAR:-default}` | Uses `default` if variable is unset **or empty**. |
| `${VAR-default}` | Uses `default` only if variable is **unset**; empty value is preserved. |
| `${VAR:?message}` | Errors if variable is unset **or empty**. |
| `${VAR?message}` | Errors if variable is **unset**; empty value is accepted. |
| `${VAR:+replacement}` | Uses `replacement` if variable is set and non-empty; otherwise empty string. |
| `${VAR+replacement}` | Uses `replacement` if variable is set, including empty; otherwise empty string. |
| `$$` | Converts to a literal `$`, preventing premature Compose interpolation. |

Example:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      REQUIRED_ENDPOINT: "${REQUIRED_ENDPOINT:?Must set REQUIRED_ENDPOINT}"
~~~

If `REQUIRED_ENDPOINT` is missing or empty, Compose fails right when reading configuration. That is very useful for mandatory parameters; however, verifying that a variable is declared **does not guarantee** the real endpoint is working.

### Missing vs. Empty Variables

When `.env` contains:

~~~dotenv
APP_ENV=
~~~

`${APP_ENV:-development}` becomes `development`, whereas `${APP_ENV-development}` becomes an **empty string**. Similarly, `:?` rejects empty strings, while `?` only rejects unset variables. This distinction matters especially in CI, where a variable may exist without an assigned value.

### Escaping `$$` in Commands Running Inside Containers

When writing a PostgreSQL healthcheck, distinguish **host** variables from variables expanded by the shell **inside the container**:

~~~yaml
healthcheck:
  test:
    - CMD-SHELL
    - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
~~~

`$$POSTGRES_USER` is turned by Compose into `$POSTGRES_USER` so the container shell reads it when the healthcheck runs. If you wrote `$POSTGRES_USER`, Compose might try substituting a value from the machine running the CLI; when that machine lacks the variable, the command text could become empty.

Compose interpolation focuses on supported **YAML values**, not arbitrary keys or structures. For dynamic keys such as labels, you can use `KEY=VALUE` list syntax to interpolate values:

~~~yaml
labels:
  - "training.example.mode=${APP_ENV:-development}"
~~~

## 3. `.env` and `env_file` Differ in Scope

Suppose a project directory has three files:

~~~text
project/
├── compose.yaml
├── .env
└── runtime.env
~~~

`.env`:

~~~dotenv
APP_MODE=local
WEB_PORT=8080
INTERPOLATION_ONLY=not_for_containers
~~~

`runtime.env`:

~~~dotenv
APP_MODE=from-runtime-file
LOG_LEVEL=debug
FEATURE_FLAG=true
~~~

In Compose:

~~~yaml
services:
  web:
    image: nginx:alpine
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "warn"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Expected results inside the `web` container:

| Variable | Value in container | Explanation |
| --- | --- | --- |
| `APP_MODE` | `local` | `.env` interpolated into `environment.APP_MODE`, overriding `APP_MODE=from-runtime-file`. |
| `LOG_LEVEL` | `warn` | `environment` overrides `LOG_LEVEL=debug` from `env_file`. |
| `FEATURE_FLAG` | `true` | Provided by `env_file`. |
| `WEB_PORT` | Not present automatically | Only used to interpolate `ports`. |
| `INTERPOLATION_ONLY` | Not present automatically | Only resides in `.env`, not declared for the container. |

If you add `env_file: ./.env` to a service, variables from `.env` will be passed into **that service** via `env_file`. Think twice before doing so: variables meant only to choose a project, port, or build option do not necessarily belong in the application's runtime environment.

### Using Mapping vs. List Syntax for `environment`

Both forms are valid:

~~~yaml
environment:
  APP_MODE: "development"
  FEATURE_FLAG: "false"
  RETRY_COUNT: "3"
~~~

~~~yaml
environment:
  - "APP_MODE=development"
  - "FEATURE_FLAG=false"
  - "RETRY_COUNT=3"
~~~

Process environment variables are **text values**. When using mapping syntax, quote values that look like booleans or numbers to prevent unintended YAML type inference, especially across different parsers.

If a service declares multiple `env_file` entries, later files can override same-named values from earlier files. Values declared in the service's `environment` continue to take higher priority than `env_file` for matching variable names.

## 4. Lab: Nginx + PostgreSQL for Direct Verification

The lab uses two services:

- `web` runs Nginx, receiving variables from `runtime.env` and `environment`. Its host port is interpolated from `.env`. This is static Nginx; `DB_HOST` only demonstrates passing configuration and **does not make Nginx automatically connect to the database**.
- `db` runs PostgreSQL; user and database names are interpolated and passed via `environment`. A secret file holds the password, a named volume persists data, and a healthcheck tests whether PostgreSQL accepts connections.

Both services share the `backend` network. `web` uses `depends_on` to wait for `db` to become healthy on startup, illustrating one type of Compose dependency. Changing environment variables does not automatically repair runtime connection errors or existing database data.

**Prerequisites:** Docker Engine/Docker Desktop and Docker Compose CLI v2. Check with `docker compose version`. Create the directory:

~~~text
dotenv-lab/
├── compose.yaml
├── .env
├── runtime.env
└── secrets/
    └── db_password.txt
~~~

### 4.1. `.env` File

~~~dotenv
WEB_PORT=8080
APP_MODE=from-project-dotenv
DB_USER=lesson
DB_NAME=lesson_db
LESSON_ONLY_DOTENV=should_not_appear
~~~

`LESSON_ONLY_DOTENV` is intentionally added to observe that **variables present only in `.env` do not automatically appear inside containers**.

### 4.2. `runtime.env` File

~~~dotenv
LESSON_FROM_ENV_FILE=runtime-file-value
APP_MODE=from-runtime-file
LOG_LEVEL=debug
~~~

### 4.3. PostgreSQL Secret File

Create `secrets/db_password.txt` containing a single-line strong password dedicated to the lab. Do not commit this file to Git; add `secrets/` to `.gitignore` and manage file read permissions properly. File-based secrets are mounted by Compose into authorized services; this mechanism does not automatically encrypt the source file on disk.

### 4.4. `compose.yaml` File

~~~yaml
name: dotenv-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "${DB_USER:-lesson}"
      POSTGRES_DB: "${DB_NAME:-lesson_db}"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  web:
    image: nginx:alpine
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "warn"
      DB_HOST: "db"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Points to examine carefully:

1. `POSTGRES_USER` takes the value of Compose's **`DB_USER`**, while the variable name **inside the container** is `POSTGRES_USER`. Hence `DB_USER` is not automatically present in `db`.
2. `web`'s `APP_MODE` is declared in `environment` using the value interpolated from `.env`, overriding `APP_MODE` in `runtime.env`.
3. `LOG_LEVEL: "warn"` directly overrides `LOG_LEVEL=debug` from `runtime.env`.
4. `LESSON_FROM_ENV_FILE` sits only in `runtime.env` yet is received by `web` because of `env_file`.
5. `LESSON_ONLY_DOTENV` sits only in `.env`, neither referenced by YAML nor passed via `env_file`, so it **does not appear** in `web`.
6. `WEB_PORT` selects the published port on the host. That variable does not automatically become an Nginx environment variable.
7. `POSTGRES_PASSWORD_FILE` is a **path to the secret file** inside the container; the password content resides in the mounted file.
8. `db_data` is a named volume preserving PostgreSQL data across container recreations. PostgreSQL initialization variables do not automatically modify existing data.

## 5. Inspecting Compose Configuration Before Running

In `dotenv-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

`config -q` checks basic syntax/schema without printing the entire config. `config` displays the interpolated and normalized model. For instance, the processed `environment` section of `web` is semantically equivalent to:

~~~yaml
environment:
  APP_MODE: from-project-dotenv
  DB_HOST: db
  LESSON_FROM_ENV_FILE: runtime-file-value
  LOG_LEVEL: warn
~~~

This is an **illustrative excerpt**, as key order, paths, and full output structure vary by Compose version. `LESSON_FROM_ENV_FILE` is present because the service declared `env_file`, not because `.env` automatically puts all variables into containers.

On supporting Compose versions, you can run:

~~~bash
docker compose config --environment
~~~

This shows the variables Compose uses for configuration interpolation. **It may display variables that are not passed into any container.** Do not share `config` or `config --environment` output if it might contain sensitive values.

**Key takeaway:** `docker compose config` shows what Compose **intends to apply**. It has not started containers and does not prove the application inside sees those values.

## 6. Running the Stack and Verifying the Real Environment

Start the stack:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

`up -d --wait` creates/starts the project and waits for running or healthy status depending on healthchecks. If your Compose CLI does not support `--wait`, use `docker compose up -d` and check `ps`/`logs`. PostgreSQL needs time to initialize the database on first run; `depends_on` makes `web` wait for DB healthy during startup.

Check variables inside the `web` container:

~~~bash
docker compose exec web printenv APP_MODE
docker compose exec web printenv LOG_LEVEL
docker compose exec web printenv LESSON_FROM_ENV_FILE
docker compose exec web sh -c 'if printenv LESSON_ONLY_DOTENV >/dev/null; then echo present; else echo absent; fi'
docker compose exec web sh -c 'if printenv WEB_PORT >/dev/null; then echo present; else echo absent; fi'
~~~

Expected output in order:

~~~text
from-project-dotenv
warn
runtime-file-value
absent
absent
~~~

The last two `absent` results are **hands-on proof** that `LESSON_ONLY_DOTENV` and `WEB_PORT` in `.env` do not automatically enter the container. Even so, a browser on the Docker host can still open **http://localhost:8080**, because Compose interpolated `WEB_PORT` to configure the port mapping.

Check the `db` service:

~~~bash
docker compose exec db printenv POSTGRES_USER
docker compose exec db printenv POSTGRES_DB
docker compose exec db sh -c 'test -f /run/secrets/db_password && echo secret-file-present'
docker compose exec db pg_isready -U lesson -d lesson_db
~~~

Expected: `POSTGRES_USER=lesson` and `POSTGRES_DB=lesson_db`, the secret file exists, and PostgreSQL accepts connections when healthy. **Never use `cat` to print secret passwords** in shared terminals. If `pg_isready` fails, inspect `docker compose logs db`, healthcheck, and volume before blaming interpolation.

`DB_HOST=db` inside `web` is merely configuration data; a real application must actively read and use it. The static Nginx image in the lab will not connect to PostgreSQL on its own.

## 7. Does Editing `.env` Followed by `restart` Update Containers?

Try changing `.env`:

~~~dotenv
WEB_PORT=8081
APP_MODE=changed-in-dotenv
DB_USER=lesson
DB_NAME=lesson_db
LESSON_ONLY_DOTENV=should_not_appear
~~~

Run `docker compose config`: the model will show host port `8081` and `environment.APP_MODE=changed-in-dotenv`. Yet if you only run:

~~~bash
docker compose restart web
docker compose exec web printenv APP_MODE
docker compose ps
~~~

The old `web` container will still use port `8080` and `APP_MODE=from-project-dotenv`. **`restart` restarts the existing container and does not apply new values that require recreating the container.**

Apply the changes:

~~~bash
docker compose up -d
docker compose exec web printenv APP_MODE
docker compose ps
~~~

Compose compares the newly interpolated service config against the existing container and recreates `web` as needed to update environment variables and port mappings. Afterward, `APP_MODE` is `changed-in-dotenv` and the host port is `8081`. The container ID may change upon recreation. You can open **http://localhost:8081** to observe.

For PostgreSQL, **do not** change `DB_USER` or `DB_NAME` expecting `up` to alter a previously initialized database or user. The official PostgreSQL image typically only uses initialization variables when the data directory is empty; the named volume `db_data` retains old data. Modifying database state requires SQL/migrations or administrative procedures, not deleting a volume holding data you need.

## 8. Two Kinds of Precedence: Interpolation Sources and Container Environment

### 8.1. Precedence of Values Used for Compose Interpolation

In normal invocations, variables from the **shell** running Compose take precedence over same-named values in `.env`. Bash example:

~~~bash
APP_MODE=from-shell docker compose config
~~~

With Windows PowerShell:

~~~powershell
$env:APP_MODE = "from-shell"
docker compose config
Remove-Item Env:\APP_MODE
~~~

Now `web`'s `environment.APP_MODE` interpolates to `from-shell` in `config`. That does not yet alter a running container; `up` is still needed to apply it.

You can specify another interpolation source:

~~~bash
docker compose --env-file ./test.env config
docker compose --env-file ./test.env up -d
~~~

`--env-file` is a **Compose CLI option**, distinct from `env_file` inside a service. Which file is loaded can depend on working directory and how Compose files are specified; run `config` with the exact same options intended for `up`.

Compose also has `COMPOSE_*` variables for controlling CLI behavior, such as project name or profiles. Do not treat them as application runtime variables unless explicitly passed to a service.

### 8.2. Precedence of Environment Variables Inside a Container

When the same variable comes from multiple sources:

| Source | Role on name collision |
| --- | --- |
| `services.<service>.environment` | Overrides same-named values from `env_file` and image `ENV`. |
| `services.<service>.env_file` | Supplies variables to service; later files can override earlier ones in multi-file lists. |
| Dockerfile/image `ENV` | Default values if no runtime value overrides them. |
| `docker compose run -e KEY=value service` | Can override environment for the **one-off container** created by `run`. |

For instance, `LOG_LEVEL=debug` in `runtime.env`, yet `environment.LOG_LEVEL: "warn"`: the container gets `warn`. If you remove that field from `environment` and run `up -d` to apply, the value from `env_file` can take effect as `debug`. The true rule is **`environment` overrides `env_file`**, not "`.env` always beats `runtime.env`."

### Distinguishing Null from Empty String

~~~yaml
environment:
  EXPLICIT_EMPTY: ""
  TEXT_NULL: "null"
  FROM_HOST:
~~~

`EXPLICIT_EMPTY` is an empty string; `TEXT_NULL` is the four characters `null`; `FROM_HOST:` has no explicit value. In `environment`, Compose attempts to resolve `FROM_HOST` from an eligible source; if unresolved, the variable may be omitted from the container environment. These are distinct cases that should be checked with `config` and `exec` whenever they affect an application.

## 9. Security and Boundaries of `.env`

A file named `.env` is still **plaintext on disk**; it does not automatically become an encrypted secret. If you write passwords in `.env` and pass them through `environment`, values can appear in `docker compose config` output or metadata visible to anyone permitted to inspect Docker Engine.

For sensitive data, use a secret manager or an appropriate secret-file mechanism. In the lab, `POSTGRES_PASSWORD_FILE` holds only a **path**, while the password resides in the mounted `/run/secrets/db_password` file. This avoids printing the password directly in YAML or runtime environment, though source file permissions and Docker Engine access must still be protected.

Additionally:

- Never commit `.env` files containing secrets or secret files into Git.
- Separate interpolation files, per-service env files, and secrets by need so you avoid exposing unnecessary data.
- Never use `build.args` or Dockerfile `ENV` to hide tokens/passwords during builds; use BuildKit secret mounts when needed.
- Never paste full `config` or `docker inspect` output into public places if sensitive variables exist.
- A container successfully receiving a variable does not guarantee the application uses it properly or preserves connectivity when dependencies fail.

## 10. Diagnosing Mismatches from Source to Runtime

When a variable is wrong, check in order: **source → model → container → application**:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose exec web printenv APP_MODE
docker compose exec web printenv LESSON_FROM_ENV_FILE
docker compose logs --tail=100 web
docker compose logs --tail=100 db
~~~

| Symptom | Primary possibility | Check and resolution |
| --- | --- | --- |
| `.env` has `MY_VAR` yet container lacks it | Not declared in `environment`/`env_file` | Add variable to service explicitly, then `up -d`. |
| `config` has port `8081` yet `ps` shows `8080` | Edited `.env` without recreating container | Run `docker compose up -d` to apply instead of just `restart`. |
| Variable takes value other than `.env` | Shell or another interpolation file overrides it | Inspect actual sources, run `config` with matching CLI flags. |
| `LOG_LEVEL` is `warn` instead of `debug` | `environment` overrides `env_file` | Compare both config sections, remove override if unwanted. |
| `env_file` reported missing | Wrong path or file not created | Verify path relative to Compose file. |
| `${MISSING}` becomes empty | Variable undefined with no default | Use `:-` for default or `:?` to require. |
| Variable is right yet app reports wrong value | App ignores variable, reads only at startup, or logic bug | Check logs, code, and app startup timing. |
| PostgreSQL lacks new user/database | Named volume already has previously initialized data | Perform SQL/migration rather than expecting interpolation to change data. |
| DB running yet unhealthy | Healthcheck or DB not ready | Check `ps`/`logs db`, secret, mount, resources. |
| `config`/`inspect` exposes password | Passing secret through displayable variables | Switch to proper secret mechanism and protect output. |

Do not guess from a single command. `docker compose config` describes **interpolated input**, whereas `docker compose exec` reflects the **running container**. If the two differ, check whether the container has been recreated from the new model.

## 11. Practice Exercises

1. **Predict variables:** For the lab in section 4, build a table for `WEB_PORT`, `APP_MODE`, `LESSON_FROM_ENV_FILE`, `LESSON_ONLY_DOTENV`, `LOG_LEVEL`, and `POSTGRES_USER`: which file each comes from, whether it enters any container, and what value it carries.
2. **Prove `.env` does not auto-inject:** Add `NEW_ONLY_DOTENV=hello` to `.env` without editing YAML. Run `docker compose exec web sh -c 'printenv NEW_ONLY_DOTENV || true'`. Then declare `environment.NEW_ONLY_DOTENV: "${NEW_ONLY_DOTENV}"`, run `up -d`, and check again.
3. **Test overrides:** Change `LOG_LEVEL=trace` in `runtime.env` while keeping `LOG_LEVEL: "warn"` in `environment`. What value appears inside the container? What changes when you remove the override and run `up -d`?
4. **Compare shell and `.env`:** Keep `APP_MODE=from-project-dotenv` in `.env`, run `APP_MODE=from-shell docker compose config` in Bash (or equivalent in PowerShell). Why does `config` change before the container updates?
5. **Distinguish unset/empty:** With `VALUE` unset and `VALUE=`, compare `${VALUE:-fallback}`, `${VALUE-fallback}`, `${VALUE:?error}`, and `${VALUE?error}`.
6. **Check secret:** Verify `POSTGRES_PASSWORD_FILE` and the existence of `/run/secrets/db_password` without printing the password. Explain why a secret file differs from ordinary env values.
7. **Change port:** Set `WEB_PORT=8081`, try `restart web` and check the port, then run `up -d`. Explain how Compose re-interpolating configuration differs from modifying an existing container.
8. **Preserve data:** Create a PostgreSQL record, run `down` then `up`, and verify the `db_data` volume persists. Why does changing `DB_NAME` in `.env` not automatically migrate the old database?
9. **CI scenario:** A pipeline sets `APP_MODE=production` in `.env`, yet the app runs `staging`. Investigate in order: CI shell, `--env-file`, `config` model, `environment`/`env_file`, container ID, and application logic.

**Pass criteria:** You can distinguish Compose interpolation from runtime environments; understand `.env`, `--env-file`, `env_file`, and `environment`; properly apply precedence, `$$` escaping, and default/required operators; verify via `config` and `exec`; protect secrets; and avoid data loss when updating stacks.

## Key Takeaway

**`.env` does not automatically inject all variables into containers.** It primarily supplies values for Compose to substitute expressions in YAML. Variables received by applications must go through `environment`, `env_file`, image defaults, or declared runtime mechanisms. Shell/`.env`/`--env-file` sources determine interpolated values, while `environment`/`env_file` determine container variables under a separate precedence order. When troubleshooting, compare `docker compose config` with `docker compose exec`, run `up -d` to apply changed configuration, and manage secrets, networks, healthchecks, and named volumes according to each component's role.
