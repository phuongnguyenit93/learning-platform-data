# Comparing Precedence Order of Variable Sources Used for Interpolation in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Configuration Interpolation  
> **Lesson:** Comparing Precedence Order of Variable Sources Used for Interpolation

## Learning Objectives

After this lesson, you will be able to:

1. Explain **variable interpolation** applied by Docker Compose when reading YAML files, before creating containers.
2. State the exact precedence order among **shell environment variables**, the `.env` file in the working directory, files selected via `--env-file`, and `.env` in the project directory.
3. Distinguish **value source selection** rules from the `:-`, `-`, `:?`, `?`, `:+`, and `+` operators.
4. Use `docker compose config` and `docker compose config --environment` to prove which value is chosen, rather than guessing from filenames.
5. Distinguish **Compose configuration interpolation** from **passing environment variables into containers** via `environment`/`env_file`.
6. Reproduce identical configurations on a laptop and in CI, avoiding surprises when changing the command working directory, Docker context, config files, or shell variables.

## 1. What Problem Does Variable Interpolation Solve?

A Docker Compose stack often runs across multiple machines and environments. The same `compose.yaml` file may need different host ports, image names, profiles, or project names:

~~~yaml
services:
  web:
    image: nginx:${NGINX_TAG:-1.27-alpine}
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Here:

- `${NGINX_TAG:-1.27-alpine}` selects the image tag.
- `${WEB_PORT:-8080}` selects the **left-hand** port in the port mapping, i.e., the host port.
- `${APP_MODE:-development}` supplies a configuration string to the container **after Compose finishes interpolating**.

Compose reads the variable sources, replaces expressions in YAML with concrete values, and builds the final configuration model. This process is called **interpolation**. It happens inside the Compose tool when parsing configuration; there is no default mechanism for `${WEB_PORT}` to wait to be resolved by a shell inside the container.

For example, with `WEB_PORT=8085`, the effective configuration has a port mapping roughly equivalent to:

~~~yaml
ports:
  - "127.0.0.1:8085:80"
~~~

**Scope of this lesson:** sources and precedence order **for substituting `${...}` in Compose YAML**. Docker also has separate precedence rules for environment variables **inside a container**; the two rule sets must not be mixed up.

## 2. Precedence Table for Compose Interpolation

When multiple sources provide the same variable name, Docker Compose uses the following precedence order in standard Compose CLI scenarios:

| Priority | Source | Condition / Interpretation |
| --- | --- | --- |
| **1 — Highest** | Variables set in the **shell environment** invoking `docker compose` | E.g., `WEB_PORT=8100` exported in Bash, or `$env:WEB_PORT` in PowerShell |
| **2** | `.env` file in the **current working directory (PWD)** | Applies when `--env-file` is **not** passed; especially important when PWD differs from the project directory |
| **3** | File specified with `--env-file`, **or** `.env` belonging to the project directory | Lower priority than the sources above; with multiple `--env-file` flags, a **later** file can override variables from an earlier file |

### How to Read This Table Without Confusion

- Shell variables take **higher** priority than `.env`, even if you just edited `.env`.
- If `--env-file` is **not** specified, Compose searches for the default `.env` file; when PWD and the project directory match, there is practically only one `.env` file to consider.
- If PWD differs from the project directory and Compose loads both `.env` files, the file in **PWD** has **higher** priority than the file in the project directory.
- When you pass `--env-file path`, you have **explicitly chosen the file source** for interpolation; do not assume values from `.env` are automatically merged in if the specified file lacks a variable.
- The `--env-file` flag can be repeated. Among files declared via this flag, **later files override earlier files for duplicate variable names**, though shell variables still retain higher priority.

> **Quick mnemonic:** Shell beats files. Without `--env-file`, watch both `.env` in the command directory and `.env` in the project. With multiple `--env-file` flags, read left to right—the later file's value beats the earlier file's value.

This is the order of **interpolation variable sources**. It is **not** the precedence order of `docker compose run -e`, `environment`, `env_file`, or `ENV` in a Dockerfile for container environment variables.

## 3. Testing Precedence with a Single Variable

Suppose the directory containing `compose.yaml` has:

**`compose.yaml`**

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

**`.env`**

~~~dotenv
WEB_PORT=8081
~~~

### Scenario A — No Same-Named Shell Variable

When `WEB_PORT` is not set in the shell:

~~~bash
docker compose config
~~~

Compose takes `WEB_PORT=8081` from `.env` and displays the configuration with the substituted port. For example, the normalized configuration snippet might look like:

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - target: 80
        published: "8081"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

How Compose reformats YAML can vary by version. What matters is **published port = 8081**.

### Scenario B — Shell Overrides `.env`

In Bash/Zsh, set the variable for a single command:

~~~bash
WEB_PORT=8100 docker compose config
~~~

In PowerShell:

~~~powershell
$env:WEB_PORT = '8100'
docker compose config
Remove-Item Env:WEB_PORT
~~~

Although `.env` contains `WEB_PORT=8081`, the effective configuration uses **8100**, because the shell has higher priority. The `Remove-Item Env:WEB_PORT` command in the PowerShell example only deletes the variable from the **current shell session**, preventing subsequent exercises from accidentally picking up the old value. If the variable already existed before the lesson, save and restore its original value instead of deleting it.

### Scenario C — Shell Sets an Empty Value

In Bash/Zsh:

~~~bash
WEB_PORT='' docker compose config
~~~

When using `${WEB_PORT:-8080}`, the result is **8080**, because the `:-` operator treats an empty value the same as unset and picks the default. This **does not mean** Compose falls back to reading `WEB_PORT=8081` in `.env`.

Distinguish two steps:

1. **Choose the winning source:** the shell provided `WEB_PORT` with an empty value.
2. **Apply the interpolation operator:** `:-` sees an empty value and returns the default `8080`.

If you used `${WEB_PORT-8080}` (without the `:`), the empty value **is preserved** and can produce an invalid port mapping. Understanding operators is crucial when analyzing results.

## 4. `--env-file` and Multiple Files Overriding Each Other

### 4.1. Choosing a File Instead of the Default `.env`

Suppose there are three files:

**`.env`**

~~~dotenv
WEB_PORT=8081
APP_MODE=local
~~~

**`ci.env`**

~~~dotenv
WEB_PORT=8090
APP_MODE=ci
~~~

**`ci.override.env`**

~~~dotenv
WEB_PORT=8091
~~~

When the shell **does not** contain `WEB_PORT` and `APP_MODE`:

~~~bash
docker compose --env-file ci.env config
~~~

Result:

- `WEB_PORT=8090` — comes from `ci.env`.
- `APP_MODE=ci` — comes from `ci.env`.

Not 8081 from `.env`, because you specified the file source with `--env-file`.

### 4.2. Multiple `--env-file` Flags: Later File Wins

~~~bash
docker compose --env-file ci.env --env-file ci.override.env config
~~~

Result:

| Variable | `ci.env` | `ci.override.env` | Effective value |
| --- | --- | --- | --- |
| `WEB_PORT` | 8090 | 8091 | **8091** |
| `APP_MODE` | ci | Not declared | **ci** |

The second file only overrides the variables it defines; it does not erase all variables from the first file.

If the shell has `WEB_PORT=8100`, then **8100 still wins**, even when `ci.override.env` specifies 8091. That often causes CI pipelines to differ from local results because the runner injects an environment variable with the same name.

### 4.3. Where Is `--env-file` Resolved From?

Relative paths passed to `--env-file` are resolved relative to the **current working directory where the command is invoked**, not automatically relative to the directory containing `compose.yaml`.

Example:

~~~text
repo/
├── env/
│   └── ci.env
└── app/
    └── compose.yaml
~~~

If the terminal is in `repo/`:

~~~bash
docker compose -f app/compose.yaml --env-file env/ci.env config
~~~

The path `env/ci.env` resolves to `repo/env/ci.env`. If you `cd` into `repo/app/` and run the exact same arguments, the path will be wrong; you must adjust it accordingly, for instance:

~~~bash
docker compose -f compose.yaml --env-file ../env/ci.env config
~~~

Providing explicit paths in CI scripts reduces reliance on a job runner's default directory.

### 4.4. When Should You Use Multiple Files?

A common layout:

~~~text
repo/
├── compose.yaml
├── env/
│   ├── common.env
│   ├── development.env
│   └── ci.env
└── .env.example
~~~

CI example:

~~~bash
docker compose --env-file env/common.env --env-file env/ci.env config --quiet
docker compose --env-file env/common.env --env-file env/ci.env up -d
~~~

Keep the **same flags and order** when validating configuration and starting the stack. If `config` uses `ci.env` but `up` omits that flag, the two commands can read **two different sets of values**.

Do not commit `env/ci.env` files containing real passwords into a repository. For secrets, provide them through your CI's secret management mechanism and appropriate Compose `secrets`.

## 5. An Easily Missed Case: PWD Differs from the Project Directory

Someone might open a terminal in directory A while running a Compose file located in directory B. In that case, distinguish the **command invocation directory** from the **project directory**.

Example structure:

~~~text
workspace/
├── launcher/
│   └── .env
└── app/
    ├── compose.yaml
    └── .env
~~~

**`workspace/launcher/.env`**

~~~dotenv
COMPOSE_FILE=../app/compose.yaml
WEB_PORT=8181
APP_MODE=launcher
~~~

**`workspace/app/.env`**

~~~dotenv
WEB_PORT=8282
APP_MODE=project
~~~

**`workspace/app/compose.yaml`**

~~~yaml
services:
  web:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Suppose the shell does not set `WEB_PORT` or `APP_MODE`, and you are in `workspace/launcher`:

~~~bash
docker compose config
~~~

What happens:

1. Compose reads `.env` at PWD (`workspace/launcher`); `COMPOSE_FILE` points to `../app/compose.yaml`.
2. Compose determines the project from the new Compose file location and can also load `.env` from the project directory `workspace/app` at **lower priority** than the `.env` file in PWD.
3. `WEB_PORT` from launcher = **8181** beats the project's 8282.
4. `APP_MODE` from launcher = **launcher** beats the project's value.

This is a special case supported by Docker Compose when `COMPOSE_FILE` in `.env` changes the project directory. In ordinary projects where you run commands right next to `compose.yaml`, you usually will not encounter two distinct `.env` files.

**Experiment to verify:** remove only the `WEB_PORT=8181` line from the launcher file (do not delete the whole file), keep `COMPOSE_FILE`, and run `config` again: now `WEB_PORT=8282` from the project file can be used. If the shell has `WEB_PORT`, the shell still ranks highest.

### Why Shouldn't You Try to Guess?

Path resolution is also affected by `-f`, `--project-directory`, and how CI runners set the working directory. Instead of guessing from file locations in an editor, explicitly record the **current directory**, Compose arguments, and actual values displayed by `docker compose config`.

## 6. Interpolation Operators Decide Defaults and Errors

**Source precedence** selects the variable value provided. **Operators** decide how that value is used. A variable can be in one of three states:

- **Unset:** not defined.
- **Set but empty:** defined as the empty string `""`.
- **Set and non-empty:** holds a string, e.g., `"ci"`.

Common operators table:

| Expression | Variable unset | Variable set to empty | Variable has value `"ci"` |
| --- | --- | --- | --- |
| `${MODE}` | Empty string; Compose usually warns | Empty string | `ci` |
| `${MODE:-dev}` | `dev` | `dev` | `ci` |
| `${MODE-dev}` | `dev` | Empty string | `ci` |
| `${MODE:?MODE required}` | Error | Error | `ci` |
| `${MODE?MODE required}` | Error | Empty string | `ci` |
| `${MODE:+enabled}` | Empty string | Empty string | `enabled` |
| `${MODE+enabled}` | Empty string | `enabled` | `enabled` |

### Rules to Remember

- With a colon `:` in `:-`, `:?`, `:+`, the operator also treats **empty** as missing.
- Without a colon in `-`, `?`, `+`, the operator checks only **whether the variable is set**.
- `${VAR}` with no value and no default is typically replaced by Compose with an empty string plus a warning; for required fields, use `:?` to fail early.
- You can write `$VAR` for simple variables, but `${VAR}` is clearer when concatenating with text or using default operators.
- Compose supports some nested expressions such as `${OUTER:-${INNER:-dev}}`. Use sparingly so the file remains readable.

### Helpful Fail-Fast Example in CI

~~~yaml
services:
  app:
    image: "registry.example.com/team/app:${IMAGE_TAG:?IMAGE_TAG must be set}"
~~~

`docker compose config --quiet` fails immediately if `IMAGE_TAG` is unset or empty. That prevents CI from accidentally using an unintended default tag. The image address is an example; replace it with your real registry when deploying.

### Do Not Confuse Defaults with Source Precedence

Suppose:

~~~dotenv
# .env
IMAGE_TAG=stable
~~~

And the shell has `IMAGE_TAG=""`. The expression `${IMAGE_TAG:-dev}` selects **dev** according to the operator, not **stable** from `.env`. A value from a lower-priority source is not automatically used as a fallback if a higher-priority source supplied an empty string.

## 7. Compose Interpolation vs. Environment Variables Inside the Container

This is the biggest point of confusion when learning precedence order.

### 7.1. `.env` Does Not Automatically Pass Variables into Containers

Suppose:

~~~dotenv
# .env used for Compose interpolation
APP_MODE=ci
UNUSED_FLAG=yes
~~~

And:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

After starting the service:

~~~bash
docker compose up -d
docker compose exec app printenv APP_MODE
docker compose exec app printenv UNUSED_FLAG
~~~

Expected result: `APP_MODE=ci` appears because the service declared `environment.APP_MODE`, whereas `UNUSED_FLAG` **does not automatically appear** just because it is in `.env`. `printenv UNUSED_FLAG` returning a non-zero exit code is the normal expected outcome of this check.

### 7.2. `env_file` in a Service Is a Separate Mechanism

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./container.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

With `container.env`:

~~~dotenv
APP_MODE=from-container-env-file
DB_HOST=db
~~~

`env_file` supplies variables **for the container**. Meanwhile, `environment.APP_MODE` is an explicit service-level value after interpolation. For the same `APP_MODE` name, `environment` beats the value in the service's `env_file`—even when that value was interpolated from `.env` or the shell.

Several scenarios to distinguish:

| Scenario | Value used to interpolate YAML | Variable inside container |
| --- | --- | --- |
| `WEB_PORT` only in `.env`, used by `ports` | Compose uses that value to publish the port | Does not automatically appear in the container |
| `APP_MODE` referenced in `environment` | Compose substitutes the variable, then passes the value to the container | Present in the container |
| `DB_HOST` only in service `env_file` | Not a primary interpolation source for YAML | Present in the container |
| `APP_MODE` in both `env_file` and `environment` | Interpolates `environment` from Compose sources | `environment` takes precedence when creating the container |
| `docker compose run -e KEY=value app` | Not used to retroactively determine YAML interpolation | Acts as a runtime variable override for that container run |

Do not use the **container environment precedence** table to deduce the **shell/`.env`/`--env-file` interpolation** order. Those are two questions at two different stages.

### 7.3. `$$` Preserves a Dollar Sign for the Shell Inside the Container

Sometimes you want a variable resolved **when the container runs**, not when Compose reads YAML. In Compose, write `$$` to escape a `$`:

~~~yaml
services:
  app:
    image: alpine:3.21
    command:
      - sh
      - -c
      - 'echo "APP_MODE=$$APP_MODE"'
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Compose interpolates `APP_MODE` to pass to the container, while keeping `$APP_MODE` in the shell command via `$$`. When the container runs, `sh` expands the variable in the command.

**Common mistake:** if you write `command: ["sh", "-c", "echo $APP_MODE"]` without `$$`, Compose may interpolate `$APP_MODE` right on the invoking host, defeating the runtime environment check.

### 7.4. What About Mapping Keys?

Compose applies interpolation to **YAML values**, not automatically to all **mapping keys**. If you need to interpolate a key name in `labels` or `environment`, you can use `KEY=VALUE` list syntax instead of a mapping:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      - "org.example.${LABEL_SUFFIX:-role}=worker"
~~~

This snippet substitutes `${LABEL_SUFFIX:-role}` inside **a string value of a list**. Do not write dynamic key names in a mapping expecting Compose to interpolate them like values.

## 8. Hands-On: Comparing Variable Sources on a Two-Service Stack

This hands-on exercise uses `web` (Nginx) and `db` (PostgreSQL). Both services sit on one Compose network, the database uses a named volume, password via secret, and a healthcheck. The main goal is to **observe values interpolated by Compose** in port mappings, image tags, and container environments.

### 8.1. Directory Structure

~~~text
interpolation-lab/
├── compose.yaml
├── .env
├── ci.env
├── ci.override.env
├── .gitignore
└── secrets/
    └── db_password.txt
~~~

Create the `interpolation-lab` directory and place your terminal there. `.gitignore` file:

~~~gitignore
.env
secrets/
~~~

For real repositories, `ci.env` or `ci.override.env` files should only contain **non-sensitive** values if committed; all CI secrets must be supplied via a secret management workflow.

### 8.2. Create a Demo Secret

Bash/Zsh:

~~~bash
mkdir -p secrets
printf '%s' 'local-demo-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force secrets | Out-Null
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-demo-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Note: a secret read from a file on the host **is not automatically encrypted**. Do not put real passwords in `.env` or committed examples; the file above is strictly for this local lesson.

### 8.3. Write `compose.yaml`

~~~yaml
name: interpolation_lab

services:
  web:
    image: "nginx:${NGINX_TAG:-1.27-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      ORIGIN: "${ORIGIN:-from-default}"
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: "${DB_USER:-app}"
      POSTGRES_DB: "${DB_NAME:-appdb}"
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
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

Explanation:

- `web` publishes the host port determined by `WEB_PORT`; the container port remains 80.
- `APP_MODE` and `ORIGIN` are interpolated and passed to the Nginx container for observation with `printenv`. They are **demo variables only** and do not alter how Nginx serves HTTP.
- `DB_HOST: db` shows the service name on the network; the example does not configure Nginx as a proxy or PostgreSQL client, as the goal is to verify interpolated values.
- `db` uses a secret via `POSTGRES_PASSWORD_FILE` and a named volume `dbdata` to store data.
- `depends_on` with `service_healthy` waits for the database to become healthy before starting `web`; it does not mean Nginx functionally depends on the database.
- `$$POSTGRES_USER` and `$$POSTGRES_DB` in the healthcheck are resolved by the shell **inside the container**, avoiding interpolation from the host shell.

### 8.4. Create the Value Sources

**`.env` (local):**

~~~dotenv
WEB_PORT=8081
APP_MODE=local
ORIGIN=local-dotenv
NGINX_TAG=1.27-alpine
~~~

**`ci.env`:**

~~~dotenv
WEB_PORT=8090
APP_MODE=ci
ORIGIN=ci-file
NGINX_TAG=1.27-alpine
~~~

**`ci.override.env`:**

~~~dotenv
WEB_PORT=8091
ORIGIN=ci-override
~~~

Use these files only in the demo environment. When CI needs real integration testing, pin tested image tags/digests and supply proper credentials via CI secrets.

### 8.5. Compare Commands and Expected Results

Before each test, ensure the shell **does not hold** `WEB_PORT`, `APP_MODE`, or `ORIGIN` from a prior test. In Bash you can check with `printenv WEB_PORT`; in PowerShell use `Get-ChildItem Env:WEB_PORT -ErrorAction SilentlyContinue`.

| Command or scenario | `WEB_PORT` | `APP_MODE` | `ORIGIN` |
| --- | ---: | --- | --- |
| No shell override, no `--env-file` | 8081 | local | local-dotenv |
| `--env-file ci.env` | 8090 | ci | ci-file |
| `--env-file ci.env --env-file ci.override.env` | 8091 | ci | ci-override |
| Shell sets `WEB_PORT=8100`, using both CI files | **8100** | ci | ci-override |
| Shell sets `WEB_PORT=""`, using `${WEB_PORT:-8080}` | **8080** | Per selected files | Per selected files |

Verification commands:

~~~bash
docker compose config --quiet
docker compose config
docker compose --env-file ci.env config
docker compose --env-file ci.env --env-file ci.override.env config
~~~

With Compose plugin versions that support it, the command:

~~~bash
docker compose --env-file ci.env config --environment
~~~

shows the variable sources Compose uses for **interpolation**, making it easier to cross-check when multiple same-named variables exist. Do not rely on line ordering in the output or capture full output if secrets are present; inspect only the values you need to verify.

### 8.6. Run the Stack and Observe Runtime Values

Example selecting the **local configuration** from `.env`, with no shell override:

~~~bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose exec web printenv APP_MODE
docker compose exec web printenv ORIGIN
docker compose exec web printenv DB_HOST
~~~

Expected output:

~~~text
local
local-dotenv
db
~~~

Interpolation placed the `APP_MODE`/`ORIGIN` values into the container because they were declared in `environment`. `WEB_PORT` does not necessarily appear in the container, as it was only used to build the `ports` configuration.

Open `http://127.0.0.1:8081` to check Nginx from the host (if port 8081 is free). `docker compose ps` shows the active port mapping.

### 8.7. Switch to the CI File in the Same Environment

When switching to the CI source, use the **same set of flags** for both `config` and `up`:

~~~bash
docker compose --env-file ci.env config --quiet
docker compose --env-file ci.env up -d
docker compose --env-file ci.env ps
docker compose --env-file ci.env exec web printenv APP_MODE
~~~

You will see `APP_MODE=ci` once Compose updates/recreates the container to match the configuration. The host port for Nginx under `ci.env` is **8090**, no longer 8081 once the stack updates successfully.

**Do not run two stacks using the same project name and host port without a clear goal.** When you need two parallel runs, use distinct `-p` project names and distinct host ports, and ensure each run has its own volumes.

Clean up the demo:

~~~bash
docker compose --env-file ci.env down
~~~

Because the project name in YAML is fixed as `interpolation_lab`, the command targets the same project. If you previously added `-p`, repeat the **exact `-p`** when cleaning up. By default, `down` preserves the named volume `dbdata`; do not use `down -v` if you want to keep PostgreSQL data.

## 9. In CI: Control Precedence Rather Than Relying on Luck

A pipeline might pre-set shell variables using names Compose also uses. For instance, CI has `WEB_PORT=9000` from job config while `ci.env` specifies `WEB_PORT=8090`; Compose chooses **9000**. If a team only inspects file contents, it becomes very hard to explain why CI publishes a different port than expected.

### 9.1. Recommended Workflow

1. **Specify the job's working directory** and the active Compose file; avoid implicit path assumptions.
2. **Select variable sources deliberately**: e.g., `--env-file env/common.env --env-file env/ci.env`.
3. **Audit shell variable names that might override**, especially generic names like `PORT`, `TAG`, `ENV`; namespace variables by project when possible.
4. **Use fail-fast expressions** like `${IMAGE_TAG:?IMAGE_TAG required}` for mandatory variables.
5. **Run `docker compose config --quiet` with the exact flags** intended for `up` or `build`.
6. **Verify the effective configuration** via `config` / `config --environment`, without printing sensitive values to CI logs.
7. **Start and verify real behavior**: healthchecks, service connectivity, port mappings, and persistent data.
8. **Clean up the right project** and manage volumes/secrets separately from container lifecycles.

### 9.2. Consistent CI Command Pattern

Assuming the runner has checked out the project, supplied secrets, and set the working directory properly:

~~~bash
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 config --quiet
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 up -d
docker compose --env-file env/common.env --env-file env/ci.env -p myapp_ci_42 ps
~~~

This is a **workflow pattern**; paths and project names must be replaced with your actual pipeline values. Using a job-scoped project name isolates internal containers/networks/volumes per project, but **host ports** still need separate management because two projects cannot bind the same host port simultaneously.

### 9.3. When Is Runtime `env_file` Needed in CI?

Example where a backend needs many non-sensitive environment variables passed to its process:

~~~yaml
services:
  api:
    image: example-api:tested
    env_file:
      - ./runtime/ci.env
    environment:
      DB_HOST: db
      APP_MODE: "${APP_MODE:-ci}"
~~~

Here `./runtime/ci.env` supplies **runtime** variables to the API container. It is not synonymous with `--env-file env/ci.env` used to supply **Compose interpolation** variables. Similar names easily cause confusion; name and document their purposes clearly.

### 9.4. Caution with Secrets and Logs

- `.env` and `--env-file` are configuration mechanisms, **not secret managers**.
- Variables can appear in `docker compose config`, `docker inspect`, shell logs, or CI systems if commands print values; avoid exposing credentials.
- For databases, use Compose `secrets` and `POSTGRES_PASSWORD_FILE`-style variables when supported by the image.
- Do not bake access tokens into images with `build.args` or `COPY`; build-time secrets require dedicated build-secret mechanisms.

## 10. Troubleshooting Interpolation Issues by Cause

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| Edited `.env` but port does not change | Shell has a higher-priority variable with the same name | Check `printenv WEB_PORT` / `Env:WEB_PORT`, inspect `config` |
| CI picks value from unexpected file | Order of `--env-file` flags is reversed | Compare flag order and contents of each file |
| `--env-file ... not found` | Relative path resolved from a different PWD than expected | Print working directory, use the correct path |
| `.env` exists in project but is ignored | `--env-file` was passed, or PWD has a higher-priority `.env` | Check flags, PWD, and effective configuration |
| Warning `The ... variable is not set` | Variable absent from active sources and has no default | Use `config --environment`, define the source or `:-`/`:?` |
| `ports` empty/invalid syntax when shell has empty variable | Used `${VAR-default}` instead of `${VAR:-default}` | Distinguish unset from empty |
| `ENV` inside container differs from `.env` | `environment`/`env_file` and runtime overrides differ from interpolation | Inspect service YAML, `docker compose exec ... printenv` |
| `.env` has variable but container does not see it | Variable is only used for interpolation or unreferenced | Declare `environment` or `env_file` |
| `sh` command inside container loses `$` | Compose interpolated `$VAR` early | Use `$$VAR` for the container shell to expand |
| Running from another directory gives different results | PWD `.env`, `COMPOSE_FILE`, or `--env-file` path changed | Check PWD, `-f`, `--project-directory`, and `config` |
| Value in YAML has unexpected type | Missing quotes around numbers/booleans | Use strings like `"5432"`, `"false"` when passing env vars |
| Secret appears in `config` output | Secret was placed directly into configuration variables | Remove from logs, switch to secret file/manager |

### Suggested Diagnostic Sequence

~~~text
Identify the variable name and interpolation expression in YAML
                    │
                    ▼
Check variables in the shell invoking Compose
                    │
                    ▼
Check whether --env-file is used and the order of files
                    │
                    ▼
Identify PWD, project directory, .env / COMPOSE_FILE
                    │
                    ▼
docker compose config --environment
                    │
                    ▼
docker compose config (inspect interpolated fields)
                    │
                    ▼
If needed, up + exec/ps/logs to verify runtime
~~~

At every step, distinguish **Compose-side configuration** from **variables inside the container**. `config` checks post-interpolation values; `exec ... printenv` or application tests confirm the actual runtime environment.

## 11. Self-Check Exercises

**Exercise 1 — Shell beats file.** `.env` has `WEB_PORT=8081`, shell has `WEB_PORT=9000`. With `"${WEB_PORT:-8080}"`, which value does Compose choose? Why?

**Exercise 2 — Empty variable.** Shell sets `APP_MODE=""` while `.env` sets `APP_MODE=local`. Compare the results of `${APP_MODE:-dev}` and `${APP_MODE-dev}`. Explain why neither falls back to `local`.

**Exercise 3 — Multiple files.** `common.env` has `PORT=3000, MODE=common`; `ci.env` has `PORT=4000`. Which `PORT` and `MODE` does `docker compose --env-file common.env --env-file ci.env config` select if the shell has neither variable set?

**Exercise 4 — PWD differs from project.** With `launcher/.env` containing `COMPOSE_FILE=../app/compose.yaml` and `PORT=7000`, and `app/.env` containing `PORT=8000`, determine which value is used when running from `launcher` with no shell override. Then predict what happens if you remove only the `PORT` line from launcher.

**Exercise 5 — Interpolation vs. runtime.** `.env` has `A=one` and `B=two`; the service only declares `environment: {A: "${A}"}`. After `up`, does the container automatically receive `B`? How do you add `B` to the container environment if needed?

**Exercise 6 — Required variable check.** Write an expression for `IMAGE_TAG` so CI fails if the variable is unset or empty. State which command verifies this **before running containers**.

**Exercise 7 — Escaping.** Write a `command` invoking `sh -c` to print `APP_MODE` **at runtime**, preventing Compose from substituting `$APP_MODE` too early. Explain the meaning of `$$`.

**Exercise 8 — Hands-on.** Build the stack in section 8, running sequentially with `.env`, `--env-file ci.env`, and both `--env-file` flags. Record `WEB_PORT`, `APP_MODE`, and `ORIGIN` from `config` and `exec`; explain the difference between the two sets of observed values.

**Exercise 9 — CI design.** A pipeline uses two env files, sets a job-specific project name, and checks healthchecks. Write a set of `config`, `up`, `ps`, `down` commands sharing **the same interpolation source**, and point out one case where a shell variable could alter the result even when file contents are unchanged.

**Completion criteria:** You accurately identify the winning variable source across shell, `.env`, `--env-file`, multiple files, and PWD-vs-project differences; explain unset/empty behavior by operator; prove results using the Compose CLI; and distinguish configuration interpolation from container environment variables.

## Conclusion

Interpolation variable precedence in Docker Compose does not depend on which file was edited most recently. **Shell variables have the highest priority; when `--env-file` is omitted, consider `.env` in PWD and the project; when files are explicitly selected, `--env-file` flags apply in order and later files can override earlier ones.** After source selection, interpolation operators decide defaults, empty-variable handling, or required errors. Understanding these two steps—alongside verifying with `docker compose config` and distinguishing container environments—helps multi-service stacks with networks, volumes, secrets, and healthchecks behave more consistently between developer machines and CI.
