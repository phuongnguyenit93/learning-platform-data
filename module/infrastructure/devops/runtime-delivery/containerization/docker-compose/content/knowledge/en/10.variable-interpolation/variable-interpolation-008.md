# Inspecting the Interpolated Model with `docker compose config`

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain how Docker Compose interpolates variables into YAML configuration, where variables come from, and how defaults work.
- Use `docker compose config` to view the **final configuration model** after file selection, variable interpolation, file merging, and syntax normalization.
- Use `--quiet` to validate, `--environment` to inspect active value sources, `--variables` to inspect referenced variables, plus options to inspect services, images, networks, and volumes.
- Distinguish variables used **for Compose interpolation** from variables actually **passed into containers** via `environment` or `env_file`.
- Identify errors caused by unset variables, empty values, wrong `.env` sources, file paths, shell conflicts, and overrides; prevent exposing secrets when printing configuration.
- Apply a reproducible configuration-inspection workflow for development, integration testing, and CI.

This lesson belongs to the **Configuration Interpolation** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on using Docker Compose to declare and operate multi-container applications through services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks; and handling dependencies, secrets, persistent data, and runtime issues. Checking with `config` catches configuration mismatches **before** altering running containers.

## 1. What Is the Interpolated Model?

A `compose.yaml` file can contain variable expressions instead of fixed values:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

This is a **configuration template**. When executing a Compose command, the tool pulls values from eligible environments, replaces `${...}` expressions, merges override files if any, and constructs the actual model.

Suppose the final values used for interpolation are:

```dotenv
NGINX_TAG=alpine
WEB_PORT=8088
APP_MODE=testing
```

Key fields of the post-interpolation model correspond to:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - mode: ingress
        host_ip: 127.0.0.1
        published: "8088"
        target: 80
        protocol: tcp
    environment:
      APP_MODE: testing
```

The final representation (field order, port format, and other default attributes) can vary across Compose versions. What you need to verify is that the **semantic values** are correct. `docker compose config` does this by reading and outputting the model as Compose understands it, typically in normalized YAML.

### Distinguishing Three Result Layers

| Layer | Question | Tool |
| --- | --- | --- |
| **Inputs** | Which files, shell variables, and `.env` files are active? | Identify `-f`, `--env-file`, working directory, and shell environment. |
| **Processed model** | How will Compose interpret image, port, environment, healthcheck, network, and volume? | `docker compose config`. |
| **Runtime** | Do actual containers start, receive secrets, become healthy, and connect to the DB? | `docker compose up`, `ps`, `logs`, healthchecks, and application tests. |

`config` inspects the second layer. The command usually **does not require Docker Engine to be running** when processing local configuration, though it may need to read referenced files. It does not prove that the registry has the image, bind mounts have proper permissions on the target daemon, or the database works.

## 2. Interpolation Syntax Processed by `config`

Compose supports direct variables `${VAR}` or `$VAR`, along with shell-style operators inside curly braces.

| Expression | If variable is set to `abc` | If variable is **unset** | If variable is set but **empty** |
| --- | --- | --- | --- |
| `${VAR}` | `abc` | Warns and substitutes empty string if no default | Empty string |
| `${VAR:-default}` | `abc` | `default` | `default` |
| `${VAR-default}` | `abc` | `default` | Empty string |
| `${VAR:?Message}` | `abc` | Errors and stops | Errors and stops |
| `${VAR?Message}` | `abc` | Errors and stops | Empty value allowed |
| `${VAR:+replacement}` | `replacement` | Empty string | Empty string |
| `${VAR+replacement}` | `replacement` | Empty string | `replacement` |

`default` or `replacement` in the table are illustrative text, not Docker keywords. The difference between `:-` and `-`, and between `:?` and `?`, lies precisely in how **declared-but-empty** variables are handled.

Example for a test environment:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      REQUIRED_REGION: "${DEPLOY_REGION:?Must set DEPLOY_REGION}"
```

If `DEPLOY_REGION` is missing or empty, `docker compose config --quiet` fails with the corresponding message before running any container. The `:?` required form suits parameters that must never be absent in CI, such as deployment region, release tag, or test database identifier.

### 2.1. Choosing the Right Syntax

- Use `${VAR:-fallback}` for parameters with safe defaults such as dev ports, log levels, or lab image tags.
- Use `${VAR:?message}` for **mandatory** values; avoids hard-to-diagnose failures during `up`.
- Use `${VAR-default}` if an empty value carries distinct meaning and must be preserved.
- Nested interpolation is supported, e.g., `${TAG:-${DEFAULT_TAG:-alpine}}`, though avoid making YAML hard to read.
- Do not assume Compose supports all Bash string manipulations; forms like `${VAR/foo/bar}` are not part of standard Compose interpolation syntax.

### 2.2. `$` Signs and Values That Must Remain Literal

Use `$$` when you want Compose to preserve `$` for a shell/program inside the container instead of interpolating immediately on the host.

Example:

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["/bin/sh", "-c", "echo $$HOSTNAME"]
```

Compose turns `$$HOSTNAME` into content with a single `$` for the container shell, so that shell expands `HOSTNAME` at runtime. Accidentally writing `$HOSTNAME` lets Compose try pulling the variable from the **shell environment of the machine invoking Compose**, giving unintended results.

Per the Compose Specification, interpolation applies to **YAML values**, not automatically to mapping **keys**. For fields allowing arbitrary key names such as `labels` or `environment`, you can use `KEY=VALUE` list syntax when key interpolation is truly needed:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_NAME:-training.mode}=demo"
```

By contrast, a mapping key written `"${LABEL_NAME}": "demo"` is not interpolated like a value. Using curly braces around variable names reduces ambiguity inside strings containing extra characters.

## 3. Where Does Compose Get Interpolation Values?

Before interpolating, Compose can read variables from the **shell environment**, variable files specified with `--env-file`, or the project's default `.env` file.

General precedence order for **interpolation values**:

1. **Shell environment** of the process invoking Docker Compose.
2. **Files passed via `--env-file`**, if any; multiple files are allowed and later files override same-named variables from earlier files.
3. Without `--env-file`, Compose uses the default `.env` file based on project/current directory resolution.

Note: project name settings, `COMPOSE_FILE`, and working directory can affect where Compose looks for `.env`. In some cases Compose reads `.env` from both the command directory and the resolved project directory with different priorities. Therefore, when results differ from expectations, verify the **exact `-f`, `--project-directory`, `COMPOSE_FILE`, and current directory**, rather than assuming every invocation reads `.env` right next to the YAML file you are viewing.

### 3.1. Example: Shell Beats `.env`

`.env` sets:

```dotenv
WEB_PORT=8088
APP_MODE=development
```

On Linux/macOS/WSL Bash:

```bash
WEB_PORT=9090 docker compose config
```

The interpolated port will be **9090**, while `APP_MODE` comes from the file. In PowerShell:

```powershell
$env:WEB_PORT = "9090"
docker compose config
Remove-Item Env:WEB_PORT
```

The final unset command avoids affecting subsequent projects or tests. When running Compose in both Windows PowerShell and WSL Bash, remember these are two separate shell environments that may hold different variables.

### 3.2. Using `--env-file` per Environment

Reference layout:

```text
example/
├── compose.yaml
└── env/
    ├── dev.env
    └── ci.env
```

`env/dev.env`:

```dotenv
WEB_PORT=8088
APP_MODE=development
NGINX_TAG=alpine
```

`env/ci.env`:

```dotenv
WEB_PORT=18088
APP_MODE=integration
NGINX_TAG=alpine
```

Run from `example`:

```bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/ci.env config
```

The `--env-file` flag goes **before** the `config` subcommand. The path `./env/dev.env` is resolved relative to the **current directory at the time of invocation**, not relative to a Dockerfile or service source directory. If the file does not exist, Compose errors rather than creating one.

Multiple variable files can be passed:

```bash
docker compose \
  --env-file ./env/common.env \
  --env-file ./env/ci.env \
  config --quiet
```

Same-named variables in `ci.env` take priority over `common.env`, while **shell variables** with the same name still retain higher priority. This is useful for shared defaults plus CI overrides; the files must exist in your actual lab before invoking the command.

### 3.3. Do Not Confuse `.env` with Service `env_file`

| Component | Purpose | Example |
| --- | --- | --- |
| Default `.env` or `--env-file` | Supplies variables for Compose to **interpolate YAML** and certain CLI settings. | `NGINX_TAG=alpine` → `image: nginx:alpine`. |
| `environment` in a service | Supplies variables **into the container**. | `APP_MODE: "${APP_MODE:-dev}"`. |
| `env_file` in a service | Reads variable files to **pass into the container**. | `env_file: ./env/runtime.env`. |

Having `APP_MODE=dev` in `.env` **does not automatically make** every container receive `APP_MODE`. Services must reference variables via `environment` or supply them via `env_file`.

Example:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["sh", "-c", "printenv APP_MODE || true"]
    env_file:
      - ./env/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-local}"
```

If `./env/runtime.env` sets `APP_MODE=runtime` while the interpolated variable `APP_MODE` is `local`, the service's `environment` field **overrides** the value from `env_file`, so the container receives `local`. This is the **container variable precedence rule**, separate from variable lookup for interpolation.

Never use environment variables or full config output commands to share real passwords. For sensitive runtime data, consider Compose `secrets` or an environment secret store.

## 4. `docker compose config` Commands to Know

Run from the directory containing the Compose file, or specify the file explicitly via `-f`.

| Command | Purpose | Limitations / warnings |
| --- | --- | --- |
| `docker compose config` | Prints the Compose model after resolution and normalization. | May display interpolated environment values, including secrets if configured. |
| `docker compose config -q` / `--quiet` | Validates only, without printing the model. | Does not verify image existence, engine health, or application health. |
| `docker compose config --environment` | Prints environment variables Compose uses for interpolation. | **May print sensitive data**; use only in controlled inspection environments. |
| `docker compose config --variables` | Prints variables referenced in the model and default values. | Useful for auditing variable requirements; does not replace verifying effective values. |
| `docker compose config --format json` | Outputs the model as JSON. | Suitable for automation, also risks exposing interpolated values. |
| `docker compose config --services` | Lists services after Compose reads the model. | Does not reflect which services are currently running on the daemon. |
| `docker compose config --images` | Lists image references. | Does not check whether the registry has the image/tag or pull permissions. |
| `docker compose config --networks` | Lists network definitions in the model. | Does not prove networks have been created yet. |
| `docker compose config --volumes` | Lists volume names in the model. | Does not prove volumes already contain data. |
| `docker compose config --profiles` | Lists declared profile names. | Active profiles must still be applied when checking optional services. |
| `docker compose config --hash` | Prints configuration hash per service. | Useful for diffing changes, does not guarantee current image/runtime compatibility. |

Available options can vary by Compose CLI version. Verify with `docker compose config --help` on your target machine.

### 4.1. Static Validation Before Any Stack-Mutating Operation

```bash
docker compose config --quiet
```

If the command exits with code `0`, the model passed all validation checks performed by this Compose CLI version. If it exits non-zero, read the error: missing required variable, nonexistent `env_file`, bad YAML indentation, invalid service/network reference, or invalid port value.

`config --quiet` is safer in terms of printed output volume than full `config`, yet **it is not an absolute secret-masking mechanism** across every error or surrounding tool. Avoid passing real tokens/passwords into unnecessary parameters.

### 4.2. Using `--environment` to Answer "Why Did This Value Come Out?"

Suppose one machine yields port 8088 while another yields 9090. After checking `.env`, inspect the variable sources Compose used:

```bash
docker compose config --environment
```

This command can reveal that `WEB_PORT` is actually `9090` set by the shell. **Never post raw output** in public chats when secrets exist in the environment. When sharing diagnostic findings, state only the variable name and source-precedence conclusion.

### 4.3. Using `--variables` to Find Required Variables

```bash
docker compose config --variables
```

Depending on version, the output lists variable names referenced by the model and any defaults. Use this list to write internal READMEs or configure CI variables, especially when multiple overrides use different `${...}` expressions. It does **not** replace running `config -q` with real environment values.

### 4.4. Advanced Diagnostic Options

```bash
docker compose config --no-interpolate
docker compose config --no-env-resolution
docker compose config --no-path-resolution
docker compose config --no-normalize
```

These help isolate root causes:

- `--no-interpolate`: skips interpolation, letting you inspect the original variable placeholders.
- `--no-env-resolution`: skips resolving service `env_file` entries when rendering the model.
- `--no-path-resolution`: keeps configuration paths unresolved instead of normalizing them.
- `--no-normalize`: skips standard model normalization.

Use these **strictly for diagnostics**. Output from `--no-interpolate` does not represent the final configuration used by `up`. Once the cause is found, return to `docker compose config --quiet` **without skip flags** and validate against the real file/variable set.

## 5. Hands-On: Generating the Model and Verifying Final Values

### 5.1. Prepare Files

Create a dedicated directory, e.g., `compose-interpolation-lab`:

```text
compose-interpolation-lab/
├── compose.yaml
├── .env
└── env/
    └── ci.env
```

**`compose.yaml`:**

```yaml
name: "${PROJECT_NAME:-interpolation-lab}"

services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

networks:
  app_net:

volumes:
  cache_data:
```

Fields using interpolation are `name`, `web.image`, `web.ports`, and `web.environment.APP_MODE`. The remaining fields make the model resemble a real multi-container app: `web` connects to `cache` over a network, and `cache` has a healthcheck and named volume for persistence.

**`.env`:**

```dotenv
PROJECT_NAME=interpolation-lab
NGINX_TAG=alpine
WEB_PORT=8088
APP_MODE=development
```

**`env/ci.env`:**

```dotenv
PROJECT_NAME=interpolation-ci
NGINX_TAG=alpine
WEB_PORT=18088
APP_MODE=integration
```

You do not need to create databases or secrets to complete the interpolation checks. The default Nginx image **does not automatically use** `APP_MODE` or connect to Redis; they are solely for inspecting the model. None of the lab files contain sensitive data.

### 5.2. Step 1 — Validate Syntax with `--quiet`

From `compose-interpolation-lab`:

```bash
docker compose version
docker compose config --quiet
```

Validation should succeed. If it errors, check YAML indentation, `.env` placement, and ensure no shell variable is overriding values with something invalid.

### 5.3. Step 2 — Inspect the Interpolated Model

```bash
docker compose config
```

Locate these values in the output:

| Location | Expected value from `.env` |
| --- | --- |
| Project name | `interpolation-lab` |
| `web` image | `nginx:alpine` |
| `web` host port | `8088` (target 80) |
| `web.environment.APP_MODE` | `development` |
| `web.environment.CACHE_HOST` | `cache` |
| `cache` image | `redis:7-alpine` |
| Service healthcheck | Present in `cache` |
| Named volume | `cache_data` present |

`config` output typically expands shorthand `ports` into a mapping with `target`, `published`, and `host_ip`; do not test by asserting the literal string `"127.0.0.1:8088:80"`.

### 5.4. Step 3 — Compare with the CI Variable File

```bash
docker compose --env-file ./env/ci.env config --quiet
docker compose --env-file ./env/ci.env config
```

Expected:

- Project name becomes `interpolation-ci`.
- Host port becomes `18088`.
- `APP_MODE` becomes `integration`.
- Both `web` and `cache` services, network, and volume remain declared.

**Cross-check variable sources:** if values do not change as expected, check whether `PROJECT_NAME`, `WEB_PORT`, or `APP_MODE` is set in the shell; the shell takes higher priority than `--env-file`. In CI, pin variable sources and avoid lingering unintended values.

### 5.5. Step 4 — Test Shell Overrides (Bash and PowerShell)

On Linux/macOS/WSL Bash:

```bash
WEB_PORT=19090 docker compose config
```

On Windows PowerShell:

```powershell
$env:WEB_PORT = "19090"
docker compose config
Remove-Item Env:WEB_PORT
```

Both methods confirm that the effective host port becomes `19090`. Other variables continue using their respective highest-priority sources.

### 5.6. Step 5 — Test Error on Missing Required Variable

Temporarily add an environment field to `web`:

```yaml
environment:
  APP_MODE: "${APP_MODE:-development}"
  CACHE_HOST: cache
  REQUIRED_REGION: "${DEPLOY_REGION:?Must set DEPLOY_REGION before running}"
```

After verifying that neither your shell nor `.env` **contains `DEPLOY_REGION`**, run:

```bash
docker compose config --quiet
```

Expected: Compose **rejects the model** and prints the error requiring `DEPLOY_REGION`. This is intentional. Then supply the test variable via a supported source or remove this field to return to the original lab.

Bash example supplying the variable for one command:

```bash
DEPLOY_REGION=lab docker compose config --quiet
```

PowerShell example:

```powershell
$env:DEPLOY_REGION = "lab"
docker compose config --quiet
Remove-Item Env:DEPLOY_REGION
```

If you need test values in CI, put `DEPLOY_REGION` in managed CI variables rather than relying on operators remembering to export it manually.

### 5.7. Step 6 — Demonstrate Interpolation from an Override File

Create `compose.override.lab.yaml`:

```yaml
services:
  web:
    environment:
      APP_MODE: "${OVERRIDE_MODE:-overlay}"
    ports:
      - "127.0.0.1:${ALT_PORT:-18081}:80"
```

Run:

```bash
docker compose -f compose.yaml -f compose.override.lab.yaml config
```

Observe that `APP_MODE` from the override becomes `overlay` if `OVERRIDE_MODE` is unset. As for `ports`, Compose list-merging rules apply: do not assume the base port mapping disappears just because the override adds another port. **Read the actual output** to check the final list.

Compose performs interpolation **in each file before merging**. Hence the expressions in base and override are resolved against their variable sources before Compose merges the service; do not think Compose concatenates raw YAML strings first and interpolates once afterward.

### 5.8. Step 7 — Inspect JSON Output for Automation

```bash
docker compose --env-file ./env/ci.env config --format json
```

JSON format lets scripts/CI parse the structured model. However, scripts must target the exact fields they want to check and tolerate default fields that may change across Compose versions. **Do not store full JSON in public artifacts** if a real system contains tokens, passwords, or sensitive interpolated variables.

### 5.9. Runtime Is a Separate Check (Optional)

When Docker Engine is running and can pull images:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=50
```

This stack runs Nginx and Redis. You can open `http://127.0.0.1:8088` in a browser if the port is free and the shell did not override it. This is **not required** for `docker compose config` to verify interpolation.

Clean up the lab:

```bash
docker compose down
```

By default, `down` keeps the named volume `cache_data`. Avoid `down -v` if you want to preserve persistent data for later practice.

## 6. Interpolation Across Multiple Compose Files: Processing Order

When a project has base and override files, the command:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

logically performs these steps:

1. Determines the file list in `-f` order and active interpolation sources.
2. Applies interpolation to **values inside each file**.
3. Merges the files according to merge rules: mappings, scalars, and lists follow different combination rules.
4. Resolves paths, expands shorthand syntax, and validates consistency.
5. Outputs the model in the chosen format.

**Example illustrating interpolation vs. merge:**

Base:

```yaml
services:
  web:
    image: "nginx:${IMAGE_TAG:-alpine}"
    environment:
      APP_MODE: base
```

Override:

```yaml
services:
  web:
    environment:
      APP_MODE: "${APP_MODE:-ci}"
```

If `IMAGE_TAG` and `APP_MODE` are unset, the result has `image: nginx:alpine`, `APP_MODE: ci`. If the shell sets `APP_MODE=staging`, the override is interpolated to `staging` **before merging**, and that field becomes the final value.

### 6.1. File Paths Must Also Be Checked

Suppose `compose.yaml` sits at the repo root while `deploy/compose.ci.yaml` sits in a subdirectory:

```bash
docker compose -f compose.yaml -f deploy/compose.ci.yaml config
```

Relative paths inside the override file are resolved relative to the **first Compose file** under `-f` merge rules, unless a matching project directory is set. `docker compose config` shows resolved paths; if an `env_file`/secret/config file does not exist, Compose may error before running the stack.

`config` does not guarantee that a remote Docker daemon's host filesystem has the same paths; that is a runtime concern for bind mounts and contexts.

## 7. What Is Verified vs. What Is Not Guaranteed?

| Observation | Valid conclusion | Cannot be inferred |
| --- | --- | --- |
| `config --quiet` exits with code 0 | Model is valid under the Compose checks applied. | Containers are guaranteed to run. |
| `config` prints image `nginx:alpine` | Interpolation of `image` produced that value. | Registry is guaranteed reachable. |
| `config --services` prints `web`, `cache` | Both services exist in the model. | They are running/healthy on the Docker daemon. |
| `config --environment` shows `WEB_PORT=19090` | That is an input value Compose can use for interpolation. | Port 19090 is free on the host. |
| `config` includes a named volume | Configuration declares the volume. | The volume already holds data or is backed up. |
| `config` shows `depends_on.condition: service_healthy` | Compose understands the healthcheck wait rule. | The database healthcheck will actually pass. |
| `config` includes `secrets` | Service is declared with permission to receive the secret. | Credential is encrypted/stored securely and used properly by the app. |

Do not run `docker compose up` just to "see how interpolation turns out" when `config` can tell you: `up` can create, replace, or restart containers and affect data. Especially in staging/production, verify the **exact project, Docker context, file set, and variable sources** before running stack-modifying commands.

## 8. Troubleshooting Common Interpolation Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Warning about unset variable, then blank image/port | Used `${VAR}` with no value and no default defined. | Use `:-` for a safe default or `:?` if mandatory; supply variable via the right source. |
| `config --quiet` fails with required-variable error | `${VAR:?message}` has no valid value. | Supply a non-empty value from shell/`--env-file` or intentionally revise the requirement. |
| Used `${VAR-default}` yet empty value is preserved | `VAR` was set to an empty string. | If empty should also fall back, use `${VAR:-default}`. |
| `.env` changed yet output keeps old values | Shell has same-named variable; different `--env-file`; wrong directory or project. | Check variable sources with `--environment` in a controlled manner; check `-f`, project directory, and shell env. |
| `config` reports `env_file` not found | Runtime env file is missing or path resolved differently than expected. | Distinguish `--env-file` from `env_file`; check working directory, first `-f` file, and path. |
| `config` shows more ports than expected | Override added a port and Compose merged the lists. | Inspect the post-merge model; organize base/override or use version-appropriate override syntax. |
| Compose turns `$VAR` into empty string when container shell should expand it | Missing `$$` escape. | Use `$$VAR` in YAML to preserve `$VAR` for the container. |
| Dynamic label name not interpolated | Placed `${VAR}` in a mapping key; Compose only interpolates values. | For labels/environment, use `KEY=VALUE` list syntax where appropriate. |
| `config` succeeds yet app reads different variable | `.env` does not inject into containers; `environment`/`env_file` have their own precedence; app has defaults. | Inspect service config and, when needed, inspect inside the container after `up`. |
| `config` succeeds yet `up` fails | Engine, registry, mount, network, port, image architecture, healthcheck, or runtime secret failure. | Check `docker info`, `ps`, `logs`, and target daemon environment. |
| CI logs accidentally print password after `config` | Printed model or `--environment` containing sensitive variables. | Use `--quiet` for validation; avoid echoing entire environment, manage secrets separately. |

## 9. Workflow Pattern for CI and DevOps Teams

With a pipeline using base `compose.yaml`, override `compose.ci.yaml`, and variable file `env/ci.env`, pass **the same sources** to both validation and execution steps:

```bash
# Reference: files must exist and the job must use the right working directory.
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

# After verifying Docker context, images, secrets, and test environment:
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  up -d
```

In real operations, verify flag order against your CLI version and enforce a consistent command template. `-f`, `--env-file`, and `-p` are global options placed before the subcommand. Pass those exact same flags to `ps`, `logs`, and `down` when cleaning up the stack.

Recommended step sequence:

1. **Identify the exact environment**: working directory, Docker context, project name, base/override Compose files, and interpolation variable files.
2. **Validate mandatory variables**: use `${VAR:?message}` in YAML and `config --quiet` to fail early when values are missing.
3. **Verify the model**: inspect `config --services`, `--images`, `--profiles`; full `config` can be checked internally with secret controls.
4. **Prepare runtime resources**: registry credentials, secret files, volumes, networks, and required dependencies.
5. **Start and test**: use `up -d`, `ps`, logs, healthchecks, and integration tests; clean up the right project.
6. **Record appropriate evidence**: log filenames, Compose version, project, context, and exit code; avoid archiving dumps containing sensitive data.

**Do not treat `config --quiet` as a complete integration test.** It is a useful static gate before running an application stack, not a substitute for smoke tests.

## 10. Self-Assessment Exercises

### Question 1 — Defaults and Empty Values

`.env` contains:

```dotenv
APP_MODE=
WEB_PORT=8080
```

Compose contains:

```yaml
services:
  web:
    image: nginx:alpine
    environment:
      MODE_A: "${APP_MODE:-development}"
      MODE_B: "${APP_MODE-development}"
```

**Question:** How do `MODE_A` and `MODE_B` differ?

**Answer:** `MODE_A` is `development` because `:-` falls back when the variable is empty; `MODE_B` is an empty string because `-` falls back only when the variable is unset.

### Question 2 — Variable Precedence

`.env` sets `WEB_PORT=8088`, `env/ci.env` sets `WEB_PORT=18088`, and the shell has `WEB_PORT=19090`. You run:

```bash
docker compose --env-file ./env/ci.env config
```

**Question:** Which port is interpolated? How should you verify?

**Answer:** `19090`, because shell variables take higher priority than `--env-file` files. Inspect the `ports` field in `docker compose config`; use `--environment` in a controlled way to diagnose if needed.

### Question 3 — Does `.env` Mean the Container Gets the Variable?

`.env` contains `TRACE=1`. In Compose, service `api` has no relevant `environment` or `env_file`.

**Question:** Can you conclude that the container will have `TRACE=1`?

**Answer:** No. `.env` serves Compose interpolation. Only when the service configuration passes `TRACE` via `environment`/`env_file` (or the image defines its own `ENV`) will the container receive that variable.

### Question 4 — `config` Succeeds

`docker compose config --quiet` returns exit code 0, yet `docker compose up -d` fails to pull a private image.

**Question:** Is this an interpolation error?

**Answer:** Not necessarily. `config` validates the model, whereas image pull failures involve registry authentication, repository permissions, networking, or a nonexistent image reference. Check the post-interpolation `image` and `docker compose pull` status in the target environment.

### Question 5 — Interpolation Before or After Merge?

The base file has `environment.APP_MODE: base`. The override has `environment.APP_MODE: "${APP_MODE:-ci}"`. `APP_MODE` is unset.

**Question:** What value will the final `config` have?

**Answer:** `ci`. Compose interpolates values in each file first, and then the override file overwrites the matching field in the model during merge.

### Completion Checklist

- I can explain the meaning of `${VAR}`, `:-`, `-`, `:?`, `?`, and `$$`.
- I know how to determine shell, `--env-file`, and `.env` variable sources along with precedence rules.
- I distinguish interpolation data from container `environment`/`env_file`.
- I use `config --quiet` for validation, `config` to inspect final values, and `--environment` / `--variables` for diagnostics.
- I know interpolation is processed **per file before merging** and overrides can alter the outcome.
- I prevent `config`, `--environment`, or env files from exposing real credentials in logs or shared docs.
- I understand the limits of static checks and which runtime checks must follow.

## References

- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — parse, resolve, render configuration, and flags `--quiet`, `--environment`, `--variables`, `--format`.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — variable sources, precedence, expression syntax, and `.env`/`--env-file`.
- [Compose Specification — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/) — `${VAR}`, value interpolation, `$$` escaping, and pre-merge interpolation rules.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — precedence of `environment`, `env_file`, and image `ENV` inside containers.
- [Docker Docs — Set environment variables in containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — differences between configuration variables and runtime variables.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/) — how files are merged and paths resolved.
- [Docker Docs — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/) — avoiding sensitive data in variables and config output.
