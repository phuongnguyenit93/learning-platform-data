# Using $$ to Defer Interpolation for Processes Inside the Container

In the **Configuration Interpolation** chapter of the **DEVOPS_DOCKER_COMPOSE** module, there is a common mistake: learners write `${VAR}` in `command` or `healthcheck` intending for the shell **inside the container** to read the variable, but Docker Compose already interpolated the expression from the environment of the **host running the Compose CLI** before the container was created. If the variable only exists inside the container, the result can be empty, differ from the intended value, or trigger a "variable is not set" warning.

The fix is to use **`$$` to preserve a literal `$` sign** in Compose values. For example, `$${RUNTIME_NAME}` is converted by Compose into `${RUNTIME_NAME}`, and then a shell or process inside the container that supports variable expansion interprets it. This is an essential skill when building stacks with multiple services, networks, volumes, environment variables, secrets, and healthchecks for reproducible dev/integration-testing environments.

Learning objectives: distinguish interpolation layers, apply `$$` to commands and healthchecks, recognize when a shell actually runs, distinguish `.env` from `env_file`, and troubleshoot missing variable values.

## 1. Two Processing Layers: Compose CLI and Container Process

Two stages must be kept separate:

1. **Compose CLI reads configuration:** uses variables from the shell, `.env`, or `--env-file` to interpolate YAML values written as `$VAR` or `${VAR}`. The result is sent to Docker Engine.
2. **Container process runs:** Docker passes the configured environment variables into the container. If a shell such as `/bin/sh -c` or a `CMD-SHELL` healthcheck runs, that shell can expand `$VAR` from the **container's environment**.

```mermaid
flowchart TD
    A["compose.yaml: ${VAR} or $${VAR}"] --> B["Compose CLI"]
    E["Host shell, .env, --env-file"] --> B
    B -->|"${VAR}: interpolated by Compose"| C["Config sent to Docker Engine"]
    B -->|"$${VAR}: keeps $ for runtime"| C
    C --> D["Container receives command and environment"]
    D --> F{"Is a shell running?"}
    F -->|"Yes: sh -c / CMD-SHELL"| G["Shell expands ${VAR}"]
    F -->|"No"| H["App receives literal expression"]
```

**Key point:** `$$` only stops Compose from interpolating `$`. It **does not substitute variables itself**, nor does it tell Docker to run a shell. Whichever command or application receives the string containing `$` must have an appropriate mechanism to evaluate it.

### Minimal Example

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      RUNTIME_NAME: "worker-inside"
    command: ["/bin/sh", "-c", 'echo "$${RUNTIME_NAME}"']
```

The command string passes through two steps:

| Stage | Value |
|---|---|
| In `compose.yaml` | `echo "$${RUNTIME_NAME}"` |
| After Compose unescaping | `echo "${RUNTIME_NAME}"` |
| Environment variable in container | `RUNTIME_NAME=worker-inside` |
| Shell output inside container | `worker-inside` |

If you replaced it with `echo "${RUNTIME_NAME}"`, Compose tries to find `RUNTIME_NAME` **before** the container runs. When the host lacks that variable, Compose may warn and substitute an empty value, even though the service's `environment` defines a variable of the same name.

## 2. Syntax to Remember

| Value written in Compose | Result or processing layer | Meaning |
|---|---|---|
| `${MODE}` | Compose interpolates immediately | Reads `MODE` from Compose CLI variable sources. |
| `${MODE:-dev}` | Compose interpolates immediately | `dev` if `MODE` is unset or empty. |
| `${MODE-dev}` | Compose interpolates immediately | `dev` only if `MODE` is unset. |
| `$${MODE}` | Compose passes `${MODE}` | Preserved for runtime shell/app to evaluate. |
| `$$MODE` | Compose passes `$MODE` | Preserved in short variable form for runtime. |
| `$${MODE:-dev}` | Compose passes `${MODE:-dev}` | Fallback evaluated by runtime shell if supported. |
| `$${MODE:?missing}` | Compose passes `${MODE:?missing}` | Lets runtime shell fail if `MODE` is missing or empty. |
| `$$$$` | Compose passes `$$` | If passed to a shell, `$$` typically expands to the shell's PID. |

In POSIX-style shell syntax, the colon in `:-` and `:?` also checks the **set-but-empty** case. The `-` and `?` forms without a colon follow different rules. When learning, always identify **which layer** handles the fallback, because the same expression can yield different results on the host vs. inside the container.

## 3. Hands-On Stack: PostgreSQL + Worker

This example consists of PostgreSQL (`db`) and an Alpine `worker`. `db` uses a **named volume**, network, file-based secret, and healthcheck; `worker` has `environment` and a command running `/bin/sh -c`. The worker only demonstrates interpolation and waiting for the database to become healthy—it **does not query the database**.

### 3.1. Configuring `compose.yaml`

Create directory `dollar-escape-lab` with `compose.yaml`:

```yaml
name: dollar-escape-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
      interval: 5s
      timeout: 3s
      retries: 12

  worker:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
      RUNTIME_ONLY: from-container
      RAW_TEXT: "$${RUNTIME_ONLY}"
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    command:
      - /bin/sh
      - -c
      - |
        echo "APP_MODE=$${APP_MODE}"
        echo "RUNTIME_ONLY=$${RUNTIME_ONLY}"
        echo "RAW_TEXT=$${RAW_TEXT}"
        echo "DB_HOST=$${DB_HOST}"
        while true; do sleep 30; done
    healthcheck:
      test: ["CMD-SHELL", 'test "$${RUNTIME_ONLY}" = "from-container"']
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  backend:
```

Create `secrets/db_password.txt` with **a strong single-line password** and keep this file out of Git. Compose mounts the secret from the file; this mechanism **does not automatically encrypt the secret contents stored on the host**. PostgreSQL reads the value via `POSTGRES_PASSWORD_FILE`, avoiding putting the password in YAML and logs.

Create `.env` next to `compose.yaml`:

```dotenv
APP_MODE=training
```

`APP_MODE: "${APP_MODE:-dev}"` is interpolated by Compose from CLI sources, yielding `training` when no higher-priority variable exists. Conversely, `RUNTIME_ONLY` is supplied in the container environment, and `$${RUNTIME_ONLY}` preserves the expression until the shell runs.

### 3.2. Comparing Each Value

| Configuration | When processed | Result |
|---|---|---|
| `APP_MODE: "${APP_MODE:-dev}"` | Compose reads file | Container receives `APP_MODE=training`. |
| `RUNTIME_ONLY: from-container` | Docker creates container | Container receives `RUNTIME_ONLY=from-container`. |
| `echo "APP_MODE=$${APP_MODE}"` | Runtime shell | Logs `APP_MODE=training`. |
| `echo "RUNTIME_ONLY=$${RUNTIME_ONLY}"` | Runtime shell | Logs `RUNTIME_ONLY=from-container`. |
| `RAW_TEXT: "$${RUNTIME_ONLY}"` | Compose only unescapes | Environment `RAW_TEXT` holds literal **string** `${RUNTIME_ONLY}`. |
| `echo "RAW_TEXT=$${RAW_TEXT}"` | Shell expands `RAW_TEXT` once | Logs `RAW_TEXT=${RUNTIME_ONLY}`. |
| `pg_isready -U "$${POSTGRES_USER}"` | Healthcheck shell | Uses `POSTGRES_USER` inside `db` container. |

Notably, when the shell expands `RAW_TEXT`, the result is the string `${RUNTIME_ONLY}`. The shell **does not run a second pass** to turn that string into `from-container`. Never use `eval` to try expanding untrusted configuration data.

### 3.3. Run and Verify Output

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
docker compose logs --tail=30 worker
```

With `APP_MODE=training` and containers started successfully, worker logs should display:

```text
APP_MODE=training
RUNTIME_ONLY=from-container
RAW_TEXT=${RUNTIME_ONLY}
DB_HOST=db
```

Inspect **non-sensitive** values using `printenv`:

```bash
docker compose exec worker printenv APP_MODE
docker compose exec worker printenv RUNTIME_ONLY
docker compose exec worker printenv RAW_TEXT
```

`RAW_TEXT` will be literally `${RUNTIME_ONLY}`. You can use `docker compose config` to inspect the processed configuration, but avoid sharing output if the configuration has passwords/tokens in `environment`. How `$` is formatted when Compose re-exports YAML can differ from the source; logs and `printenv` show runtime behavior more clearly.

After testing, run:

```bash
docker compose down
```

This command stops/removes containers and networks managed by Compose while **preserving the named volume `db_data` by default**. Do not use `down --volumes` when you need to keep PostgreSQL data.


## 4. Two Places That Commonly Need `$$`: `command` and `healthcheck`

### 4.1. `command` Only Expands Variables When a Shell or Supporting App Runs

With a service given `TASK_LABEL=job-123`, compare:

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      TASK_LABEL: job-123
    command: ["/bin/sh", "-c", 'echo "Job: $${TASK_LABEL}"']
```

Here `/bin/sh -c` receives `echo "Job: ${TASK_LABEL}"` after Compose processes `$$`. The shell expands the variable and prints `Job: job-123`.

If written as:

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      TASK_LABEL: job-123
    command: ["echo", "Job: $${TASK_LABEL}"]
```

`echo` runs directly and receives an argument containing `${TASK_LABEL}`. **There is no shell**, so no shell variable expansion happens; output will contain the literal text `${TASK_LABEL}`. Another application might have its own interpolation rules, but that is application behavior—**not** `$$` behavior.

Even if you write `command: echo "Job: $${TASK_LABEL}"` as a single string in Compose, **Compose does not automatically wrap that string in a shell** the way Dockerfile's shell-form `CMD` does. Whenever you genuinely need shell syntax such as `$`, pipes, redirects, or loops, specify `/bin/sh -c` (or whichever shell actually exists in the image) explicitly.

### 4.2. Healthcheck `CMD-SHELL` Expands Variables at Runtime

In the PostgreSQL example:

```yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
  interval: 5s
  timeout: 3s
  retries: 12
```

Compose unescapes before Docker creates the container. When Docker Engine runs the healthcheck, `CMD-SHELL` uses the PostgreSQL image's shell, receives variables declared in `environment`, and expands them. This avoids depending on `POSTGRES_USER` and `POSTGRES_DB` from the **host**.

Alternative form:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "demo", "-d", "demo"]
```

`CMD` invokes the executable directly with static arguments, without a shell. If you put `$${POSTGRES_USER}` in `CMD` arguments, there is no shell to expand the variable unless the executable itself does so.

**Operational note:** `pg_isready` reports whether PostgreSQL is accepting connections; it does not prove all queries/migrations have completed. A healthcheck paired with `depends_on: condition: service_healthy` helps during startup, though the application should still implement retries/backoff if the database drops connections later.

### 4.3. Default Variables in Compose vs. at Runtime

Compare two expressions:

```yaml
services:
  job:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
    command:
      - /bin/sh
      - -c
      - 'echo "mode=$${APP_MODE:-runtime-default}"'
```

`${APP_MODE:-dev}` takes a value from **Compose interpolation sources**. Then `$${APP_MODE:-runtime-default}` is kept for the **container shell** to apply a fallback if `APP_MODE` is missing or empty at runtime. In this configuration, Compose already provided `APP_MODE`, so runtime normally prints that provided value. Only if the container shell lacked the variable would the runtime fallback apply.

## 5. `.env`, `env_file`, `environment`, and `secrets` Each Have Distinct Roles

| Mechanism | When is it used? | Relationship to `$$` |
|---|---|---|
| Variables from shell invoking `docker compose` | Compose CLI interpolation input | `${VAR}` can pull host values; `$${VAR}` defers interpolation. |
| `.env` and `--env-file` (at CLI level) | Supplies variables for Compose interpolation | Does not implicitly pass every file variable into containers. |
| `environment:` in a service | Docker passes variables to the container on creation | `$${VAR}` inside `sh -c` reads those passed variables. |
| `env_file:` on a service | Loads variables from a file for the **container environment** | Does not automatically become an interpolation source for other Compose file fields. |
| `secrets:` | Mounts sensitive data into the container as files per config | Does not automatically turn secret content into shell variables; the app must read the file or support `*_FILE`. |

Example:

```yaml
services:
  app:
    image: alpine:3.20
    env_file:
      - ./app.env
    command: ["/bin/sh", "-c", 'echo "Label=$${DISPLAY_NAME}"']
```

File `app.env`:

```dotenv
DISPLAY_NAME=from-service-env-file
```

Inside the container, the shell prints `Label=from-service-env-file`. But if in Compose you wrote `Label=${DISPLAY_NAME}` (missing the `$` escape), Compose would look up the variable in the **CLI interpolation environment**, not automatically pull `env_file: ./app.env` to interpolate the rest of the YAML.

If you intentionally want to pass `app.env` into Compose CLI's variable sources, you can invoke the command with `--env-file`:

```bash
docker compose --env-file app.env config --quiet
```

That CLI flag and the `env_file:` field inside a service solve **two different tasks**.

Do not use `echo "$${DB_PASSWORD}"` to debug real environments: it can write passwords into logs. With `POSTGRES_PASSWORD_FILE`, inspect secret paths, file permissions, and database initialization logs instead of printing secret contents. `.env` files are also not a secure secrets manager by default.

## 6. Common Pitfalls with `$$`

### Pitfall A — YAML Single Quotes Do Not Block Compose Interpolation

```yaml
command: ["/bin/sh", "-c", 'echo "${RUNTIME_ONLY}"']
```

Single quotes here enclose a **YAML value**. Compose can still interpolate `${RUNTIME_ONLY}` inside that value. If runtime should process it instead, use `$${RUNTIME_ONLY}`.

Unlike the example above, single quotes inside a **`.env` file** follow separate parsing rules; single-quoted values in `.env` are normally treated as literal. Do not generalize `.env` rules to `compose.yaml`.

### Pitfall B — **Shell** Single Quotes Prevent Variable Expansion

```yaml
command: ["/bin/sh", "-c", "echo '$${RUNTIME_ONLY}'"]
```

After Compose, the shell receives `echo '${RUNTIME_ONLY}'`. Shell single quotes keep content literal, so the output is **`${RUNTIME_ONLY}`** rather than the variable's value.

For the shell to expand it, use double quotes **inside the shell command**:

```yaml
command: ["/bin/sh", "-c", 'echo "$${RUNTIME_ONLY}"']
```

### Pitfall C — Confusing Compose `$$` with Shell `$$`

In a POSIX shell, `$$` typically denotes the current shell's PID. In Compose values, `$$` simply means **escape one dollar sign**. For the shell to receive **two dollar signs** and expand them to its PID, you must write **four dollar signs in Compose**:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["/bin/sh", "-c", 'echo "shell pid=$$$$"']
```

Compose passes `echo "shell pid=$$"` to the shell; the shell then expands `$$` into the PID. This is an example of two-layer processing, not Compose allocating a PID.

### Pitfall D — Environment Variables Are Not Recursively Expanded

```yaml
environment:
  USER_LABEL: alice
  PATTERN: "$${USER_LABEL}"
```

`PATTERN` holds the literal string **`${USER_LABEL}`**, not `alice`. In `echo "$${PATTERN}"`, the shell expands `PATTERN` to the text `${USER_LABEL}` and does not evaluate that text a second time.

If you want to print `alice`, reference `$${USER_LABEL}` directly in the shell command. Avoid using `eval` to "re-expand" untrusted data, as it can alter command semantics and introduce security vulnerabilities.

### Pitfall E — Using `$$` Where Values Must Exist Before Container Creation

Image tags and host ports must be known by Compose/Docker **before** any shell inside the container runs:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-stable-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
```

Do not write `$${WEB_PORT}` expecting a runtime shell to fill in the host port; Compose needs valid port values at container creation time. `$$` is only useful when a runtime process will evaluate the resulting value.

## 7. Diagnostic Workflow for Interpolation Issues

When a variable unexpectedly becomes an empty string or prints literal `${VAR}`, check in order:

1. **Which layer needs this value?** Images and port mappings normally need Compose; `sh -c`/`CMD-SHELL` commands may need container environment variables.
2. **Does Compose see the variable on the host?** Check shell, `.env`, `--env-file`, and fallback values. Do not confuse service `env_file:` with Compose interpolation sources.
3. **Was the variable passed to the container?** Run `docker compose exec SERVICE printenv VARIABLE` for non-sensitive variables or check runtime config.
4. **Is a shell actually running?** `/bin/sh -c` expands variables; running an executable directly has no shell expansion by default.
5. **Are shell quotes blocking expansion?** Shell single quotes make `$VAR` literal; single quotes around a YAML scalar do not replace `$$`.
6. **Was the container recreated after editing Compose?** `docker compose restart` usually keeps the old container configuration; use `docker compose up -d` to apply changes when needed.

Inspection commands that avoid exposing passwords:

```bash
docker compose config --quiet
docker compose ps --all
docker compose exec worker printenv RUNTIME_ONLY
docker compose exec worker printenv RAW_TEXT
docker compose logs --tail=50 worker
docker compose logs --tail=50 db
```

If `worker` has not started, `db` may not be healthy yet; check the secret file, volume permissions, and PostgreSQL logs. If `config` warns about an unset variable right where you meant the runtime shell to read it, you likely forgot the extra `$` in `$${VAR}`.

## 8. Self-Check Practice Exercises

**Exercise 1 — Identify the two layers.** Explain why `APP_MODE: "${APP_MODE:-dev}"` is interpolated by Compose while `echo "$${APP_MODE}"` is expanded by the container shell. If the host has `APP_MODE=ci` and `.env` has `APP_MODE=training`, which value will appear in logs?

**Exercise 2 — Missing escape.** In `worker`, replace `echo "$${RUNTIME_ONLY}"` with `echo "${RUNTIME_ONLY}"`. If the host has no `RUNTIME_ONLY` set, predict Compose's warning and output. Restore the proper syntax, run `docker compose up -d`, and verify again.

**Exercise 3 — Runtime fallback.** Add `echo "MODE=$${MISSING_MODE:-runtime-default}"` to the `sh -c` command. Why can the shell print `runtime-default` even though `.env` lacks `MISSING_MODE`? If you remove one `$`, at which layer will the fallback apply?

**Exercise 4 — `CMD-SHELL` vs. `CMD`.** Compare healthcheck `["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}"']` with `CMD` using direct arguments. Why does `CMD` not automatically perform shell variable expansion?

**Exercise 5 — Preserved string.** With `RAW_TEXT: "$${RUNTIME_ONLY}"`, why does `printenv RAW_TEXT` yield `${RUNTIME_ONLY}`, and why does `echo "$${RAW_TEXT}"` in Compose not yield `from-container`?

**Exercise 6 — Data lifecycle.** After checking logs, run `docker compose down` followed by `docker compose up -d`. Why does the PostgreSQL named volume still exist? When can `down --volumes` cause loss of test data?

## 9. Key Takeaways

- **`${VAR}`** in Compose values is interpolated from **Compose CLI** variable sources before container creation.
- **`$${VAR}`/`$$VAR`** preserves an expression containing `$` for runtime; `$$` itself **does not expand** variables.
- **`sh -c` and `CMD-SHELL`** can expand variables inside the container. Commands invoked directly do not automatically do this.
- **`.env`/`--env-file`** primarily supply interpolation variables to Compose; **`environment`/`env_file`** supply variables to containers.
- When debugging, identify the **variable source, processing layer, quoting, and receiving process**; never print secrets to logs, and use `up -d` to apply updated configurations when needed.
