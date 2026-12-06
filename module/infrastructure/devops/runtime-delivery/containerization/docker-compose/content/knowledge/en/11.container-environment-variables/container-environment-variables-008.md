# Managing `.env.example` Template Files and Per-Environment Data

## Lesson Objectives

After this lesson, you will be able to:

- Explain the role of `.env.example` in a Docker Compose repository and why it is **not a variable file automatically loaded by Compose**.
- Organize shared configuration variables alongside variables specific to **development**, **integration testing/CI**, and **staging/production** without storing sensitive data in Git.
- Distinguish `.env` / `--env-file` used for **Compose interpolation** from `services.<name>.env_file` and `environment` used to **pass variables into containers**.
- Design template files with variable names, **non-secret** default values, and guidance for required variables, while avoiding syncing real credentials.
- Use `docker compose config` to verify each environment's value set; diagnose discrepancies caused by shell variables, paths, missing files, and precedence order.
- Integrate this workflow into onboarding, team development, and CI while keeping multi-container stacks reproducible.

This lesson belongs to the **Container Environment Variables** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module covers declaring and operating multi-container applications across services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration-testing stacks; and managing dependencies, secrets, and persistent data. Within that scope, **managing configuration value sets** is separate from **declaring application structure**: the same Compose file can serve multiple environments without editing images, services, or application logic every time.

## 1. `.env.example` Is a Configuration Contract, Not a Password Store

A repository might contain:

```text
project/
├── compose.yaml
├── .env.example       # Committed template, no real credentials
├── .env               # Each person's local copy, not committed
├── .gitignore
└── app/
    └── ...
```

Meaning of these files:

| File | Role | Should It Be Committed? | Who Supplies the Values? |
| --- | --- | --- | --- |
| `.env.example` | **Contract/catalog**: lists variable names, non-sensitive sample values, and notes on required variables. | **Yes**, provided contents are only safe sample values. | The development team maintains it alongside source code. |
| `.env` | Concrete values for a local session, which may differ per machine. | **No**, if it holds personal/environment data or secrets. | Each team member creates it from the template; may be provisioned by dev tooling. |
| `env/dev.env`, `env/ci.env` | Per-environment value sets selected via `--env-file`. | Policy-dependent; **do not commit** if holding private data or secrets. | Developers, CI jobs, or configuration management systems. |
| `env/dev.env.example` | Template specifically for the dev environment. | Yes, with safe values. | Development team. |
| Secret store / vault | Passwords, tokens, private keys—values that should not live in templates or Git. | Never store values in the repository. | Organization's secrets/identity management system. |

**Critical rule:** Docker Compose can automatically look up a default `.env` file (depending on working directory, project directory, and file selection), but it **never automatically loads `.env.example`**. The name `.env.example` is a **team workflow convention**, not a special variable-loading mechanism.

Therefore, after cloning a repository, learners must **copy/initialize a file used by Compose**, or pass a file explicitly via `--env-file`. Merely having `.env.example` in the repo does not mean Compose receives any values inside it.

### 1.1. What Should a Good Template File Contain?

Example `.env.example`:

```dotenv
# Non-secret sample values for local development.
# Copy to .env and adjust for your machine.

APP_MODE=development
LOG_LEVEL=info
WEB_PORT=8080
IMAGE_TAG=alpine

# Required variables must be explicitly enforced in compose.yaml.
# For example, CI may set APP_MODE=integration and WEB_PORT=18080.

# Real passwords, tokens, and private keys MUST NOT be written here.
# Use a secret store/Compose secrets per project policy.
```

Good characteristics:

1. **Complete list of public configuration variable names**: newcomers know what to prepare.
2. **Safe defaults usable for hands-on work**, without sensitive internal hostnames, tokens, or user data.
3. **Clear units and meanings**: `WEB_PORT` is the **host** port, `LOG_LEVEL` accepts `debug/info/warn`, `APP_MODE` takes values defined by the application.
4. **Required variables are documented**: where values come from, how to validate them, and who owns them—without using password-like strings as "placeholders."
5. **Kept in sync with code/Compose**: when adding or removing variables in the app, update templates and verification notes in the same change.

**Never** put real access tokens, real database passwords, private keys, login cookies, connection strings with credentials, or URLs containing sensitive info into template files. Demo hostnames/URLs like `localhost` are generally safer than production infrastructure paths.

## 2. From Template to Developer's Own File

### 2.1. Creating a Local File from the Template

On Linux/macOS/WSL Bash:

```bash
cp .env.example .env
```

In PowerShell:

```powershell
Copy-Item .env.example .env
```

Open the newly created `.env` and adjust only values suited for the local machine, such as `WEB_PORT=8088` if port 8080 is already taken by another app.

**You do not need to modify `compose.yaml` just to adjust this value.** The goal is to keep service structure consistent while putting environment differences into the configuration value layer.

If a project uses multiple files named specifically for each environment, creating `.env` is not mandatory. For example:

```bash
cp env/dev.env.example env/dev.env
docker compose --env-file ./env/dev.env config --quiet
```

In that case, `env/dev.env` is chosen **explicitly** with `--env-file`, reducing reliance on the default `.env`.

### 2.2. Commands to Run After Creating the File

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

If using a dedicated file:

```bash
docker compose --env-file ./env/dev.env config --quiet
docker compose --env-file ./env/dev.env config --services
```

`config --quiet` checks the Compose model **without creating containers**. `config --services` shows recognized services; it **does not** confirm Docker Engine is running or that real containers are healthy.

When secrets exist in variable sources, **do not post raw output from `docker compose config` or `config --environment`** to public logs because those commands can display interpolated values. Use `--quiet` only for routine automated validation.

### 2.3. When Should You Create Separate Files per Environment?

You can follow either of two models:

- **Simple model for individuals**: `.env.example` is committed, `.env` is ignored in Git; run `docker compose up` from the project directory.
- **Explicit model for multiple environments**: `env/dev.env.example` and `env/ci.env.example` are committed; each environment has its own value file like `env/dev.env`, `env/ci.env`, or sources provisioned by a CI secret store. Commands always pass `--env-file` explicitly.

You do not have to combine both models at once. If `.env`, `env/dev.env`, and shell variables all coexist, operators must understand precedence rules to avoid getting the wrong values.

## 3. Distinguishing Compose Interpolation from Variables Inside Containers

These four items are easily confused:

| Component | Where Processed? | Used For What? |
| --- | --- | --- |
| `.env` | Docker Compose CLI while reading configuration. | Provides interpolation values such as image tags, host ports, and values referenced via `${VAR}` syntax. |
| `--env-file ./env/dev.env` | **Global** option on the `docker compose` command. | Selects the variable file for Compose interpolation; overrides the default `.env` path. |
| `services.api.env_file` | Property **inside YAML**, belonging to a service. | Reads name/value pairs and **injects them into the container environment** of that service. |
| `services.api.environment` | Property **inside YAML**, belonging to a service. | Sets/overrides container environment variables; can consume interpolated values. |

Example:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
```

Suppose `.env` contains `APP_MODE=integration`, `LOG_LEVEL=debug`, and `defaults/runtime.env` contains `FEATURE_FLAG=false`:

- Compose uses `.env` to **interpolate** `APP_MODE` and `LOG_LEVEL`.
- `environment` passes **APP_MODE=integration** and **LOG_LEVEL=debug** into the container.
- `env_file` passes **FEATURE_FLAG=false** into the container.
- Any other variable present only in `.env` that is **not referenced** in `environment` and **absent** from `env_file` is **not automatically** passed into the container.

**Key takeaway:** `.env.example` does not replace a service's `env_file`. Copying `.env.example` to `.env` gives Compose an interpolation source; for the application inside the container to receive values, the Compose file must explicitly specify how they are passed.

### 3.1. Precedence Inside the Container

When the same variable appears across multiple sources, Docker Compose defines a precedence order for **the container environment**. According to Docker documentation, for typical sources:

1. `docker compose run -e VAR=...` with the `run` command.
2. Values in `environment` or `env_file` interpolated from the shell or Compose variable files per their precedence rules.
3. Values declared directly in `environment`.
4. Values from the service's `env_file`.
5. Default `ENV` inside the image if Compose supplies no replacement value.

For a specific service, a value in `environment` overrides the same-named value from `env_file`, **even if declared as an empty string**. Never assume `env_file` wins simply because it feels "closer" to the container.

Example:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      LOG_LEVEL: "debug"
```

If `defaults/runtime.env` has `LOG_LEVEL=info`, the container receives `debug`. To avoid hard-to-trace dependencies, every team should specify clearly which variables come from shared runtime files and which are overridden in `environment`.

References: [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) and [Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/).

## 4. Organizing Files for Development, CI, and Production

A controlled layout:

```text
project/
├── compose.yaml
├── .env.example                # Simple onboarding template
├── .env                        # Local if using default mechanism; not committed
├── .gitignore
├── defaults/
│   └── runtime.env             # Non-sensitive runtime defaults only, committed
└── env/
    ├── dev.env.example         # Dev value template, committed
    ├── ci.env.example          # CI value template, committed
    ├── dev.env                 # Concrete values, not committed
    └── ci.env                  # Generated in CI, not committed
```

Not every project needs this exact layout. The essence is **clearly separating which files are templates, which hold private data, and which are actively passed into containers**.

| Environment | How Values Are Obtained | Management Rules |
| --- | --- | --- |
| **Development** | Copy `env/dev.env.example` to `env/dev.env` and pass via `--env-file`. | Machine-local file; holds safe local values, never commit credentials. |
| **Integration test/CI** | CI supplies variables or generates `env/ci.env` from a template and controlled variables. | Do not reuse developer-machine tokens; CI files are temporary artifacts, never shared publicly. |
| **Staging/production** | Configuration managed per release and the organization's secret store/identity system. | Never copy a developer's `.env`; enforce permissions, change reviews, and backups for related data. |
| **Non-sensitive runtime defaults** | `defaults/runtime.env` with shared values. | Safe to commit only when containing non-sensitive settings that do not vary by environment secret. |

### 4.1. What Belongs in `.env.example` and Dedicated Templates?

Example `env/dev.env.example`:

```dotenv
APP_MODE=development
LOG_LEVEL=debug
WEB_PORT=8088
```

Example `env/ci.env.example`:

```dotenv
APP_MODE=integration
LOG_LEVEL=info
WEB_PORT=18088
```

Example `defaults/runtime.env` (no secrets, committed):

```dotenv
FEATURE_FLAG=false
REQUEST_TIMEOUT_SECONDS=10
```

In CI, use `env/ci.env.example` as a **catalog** of reviewed names and default values; the CI system can generate `env/ci.env` or supply matching shell variables. Never treat an `.example` file as the "real CI environment" when CI requires dynamic values like job IDs, service addresses, or secrets. Sensitive parameters must be supplied through a dedicated mechanism.

### 4.2. Update Templates Alongside Application Changes

When adding `REQUEST_TIMEOUT_SECONDS` to the application, the same pull request should:

1. Add its name and description to `.env.example` or the relevant environment template.
2. Provide a safe default or explicitly document that the variable is **required**.
3. Add/update how the variable is passed in Compose (`environment`, `env_file`, or secret file).
4. Add matching configuration checks in CI.
5. Review the impact if changing defaults across dev, test, and production.

Forgetting to update template files often leaves newcomers cloning the project with "my environment is missing a variable" errors, while CI may fall back to an unintended value.

## 5. Configuring Git to Avoid Committing Private Data

In `.gitignore` at the repository root, a common pattern is:

```gitignore
# Ignore local variable files
.env
.env.*

# Keep template files
!.env.example
!.env.*.example

# Specific variable files in env/
env/*.env

# Files ending in .env.example are templates, not ignored
!env/*.env.example
```

Meaning:

- `.env` and `.env.dev`/`.env.ci` at the root are ignored.
- `.env.example` and `.env.dev.example` can still be tracked in Git.
- `env/dev.env` and `env/ci.env` are ignored; `env/dev.env.example` and `env/ci.env.example` remain trackable.
- `defaults/runtime.env` in another directory is unaffected by `env/*.env`, as it is a shared file **verified to contain no secrets**.

**Limitation of `.gitignore`:** it prevents Git from **automatically adding untracked files**, not from retaining data already committed in Git history. If a secret was ever committed, adding `.gitignore` alone is **insufficient**: revoke/rotate the secret per security procedures and clean history/artifacts if needed.

The following checks run locally on your repository without exposing private file contents online:

```bash
git status --short
git check-ignore -v .env env/dev.env
git ls-files .env env/dev.env
```

`git check-ignore` shows which rule ignores a file; `git ls-files` detects local files that were **already tracked previously**. Do not run index-removal or Git history-rewriting commands without confirming ownership and the team's secret-incident workflow.

**Note:** `.dockerignore` and `.gitignore` serve different purposes. Uncommitted files can still end up in the Docker build context unless `.dockerignore` excludes them. If your build runs `COPY . .`, add rules excluding `.env`, per-environment files, and secrets from the context.

## 6. Variable File Syntax and Subtle Bugs

`.env` / Compose variable files typically contain `KEY=VALUE` pairs, comments starting with `#`, blank lines, and optionally quoted values.

```dotenv
APP_MODE=development
LOG_LEVEL="debug"
FEATURE_FLAG=false
PUBLIC_URL=http://localhost:8088
```

Notes:

- `#` inside an unquoted value may be parsed differently depending on whether whitespace precedes it; values containing spaces or special characters should be properly quoted.
- In Compose variable files, **unquoted** and **double-quoted** values can be interpolated; **single-quoted** values are generally treated literally. Do not copy Bash or shell script parser assumptions and expect identical behavior.
- Boolean-looking variables in YAML `environment` should be quoted to preserve string values like `"true"` or `"false"`, preventing the YAML parser from turning them into booleans unintentionally.
- `.env` files are **data files**, not shell scripts meant to be executed. Do not blindly run `source .env` or `. .env`: syntax accepted by Compose is not necessarily valid shell syntax, and executing untrusted files carries risk.
- A variable set to **empty** differs from an **unset** variable. Fallback rules during interpolation depend on the exact operator used.

### 6.1. Required, Default, and Empty

Consider:

```yaml
services:
  api:
    image: "myorg/api:${IMAGE_TAG:-dev}"
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE must be provided}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      OPTIONAL_NOTE: "${OPTIONAL_NOTE-default}"
```

| Expression | When Variable Is Unset | When Variable Has an Empty Value |
| --- | --- | --- |
| `${VAR:-default}` | Uses `default` | Uses `default` |
| `${VAR-default}` | Uses `default` | Keeps empty |
| `${VAR:?message}` | Errors out | Errors out |
| `${VAR?message}` | Errors out | Allows empty |

Using `${APP_MODE:?...}` helps **fail fast** during `docker compose config --quiet` if a required value is missing from the environment, instead of launching the app only to fail later. However, defining defaults should never mask a value that is genuinely mandatory for production.

**Never** use fallbacks like `${DATABASE_PASSWORD:-changeme}` in production configurations. Doing so easily lets someone spin up a database with a weak password if the real secret is missing. For database passwords, prefer **Compose secrets** or a secret store.

## 7. Hands-On: One Compose File, Two Separate Variable Sets

This hands-on lab uses an Alpine service to print **non-sensitive** values alongside an Nginx service whose port is interpolated. You will validate with `config` and optionally run test containers on Docker Engine.

### 7.1. Prepare the Structure

```text
compose-env-lab/
├── compose.yaml
├── .env.example
├── .gitignore
├── defaults/
│   └── runtime.env
└── env/
    ├── dev.env.example
    ├── ci.env.example
    ├── dev.env
    └── ci.env
```

Create the template files as follows.

**`.env.example`:**

```dotenv
# Public lab parameters
APP_MODE=development
LOG_LEVEL=info
WEB_PORT=8080
```

**`env/dev.env.example`:**

```dotenv
APP_MODE=development
LOG_LEVEL=debug
WEB_PORT=8088
```

**`env/ci.env.example`:**

```dotenv
APP_MODE=integration
LOG_LEVEL=info
WEB_PORT=18088
```

**`defaults/runtime.env`:**

```dotenv
FEATURE_FLAG=false
REQUEST_TIMEOUT_SECONDS=10
```

**`compose.yaml`:**

```yaml
name: "${COMPOSE_LAB_NAME:-compose-env-lab}"

services:
  inspector:
    image: alpine:3.20
    env_file:
      - ./defaults/runtime.env
    environment:
      APP_MODE: "${APP_MODE:?APP_MODE must be set}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
    command:
      - sh
      - -c
      - |
        printf 'mode=%s level=%s flag=%s\n' "$$APP_MODE" "$$LOG_LEVEL" "$$FEATURE_FLAG"

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
```

Brief explanation:

- `APP_MODE` and `LOG_LEVEL` are read from the variable file **used for interpolation** and then passed via `environment` to `inspector`.
- `FEATURE_FLAG` enters the container via `env_file: ./defaults/runtime.env`; it does not need to be in the `--env-file` file.
- `WEB_PORT` is interpolated into Nginx's host port; it does not automatically become a variable inside the Nginx container.
- `$$APP_MODE` and similar variables in `command` have `$$` to **prevent premature Compose interpolation**; the shell inside the container expands them to runtime values.
- `COMPOSE_LAB_NAME` defaults to `compose-env-lab` to identify the project. When running dev and CI in parallel on **the same daemon**, use distinct `-p` values in commands.

### 7.2. Create Private Files from Templates

Bash:

```bash
cp env/dev.env.example env/dev.env
cp env/ci.env.example env/ci.env
```

PowerShell:

```powershell
Copy-Item env/dev.env.example env/dev.env
Copy-Item env/ci.env.example env/ci.env
```

These files contain only lab data and no secrets. In real projects, `env/ci.env` may be generated by the runner or variables supplied directly by CI.

### 7.3. Verify Dev Configuration Without Starting Containers

Run inside `compose-env-lab`:

```bash
docker compose version
docker compose --env-file ./env/dev.env -p env_dev config --quiet
docker compose --env-file ./env/dev.env -p env_dev config --services
```

Expect `config --quiet` to succeed and `config --services` to list `inspector` and `web`.

You can view the full model **only because the lab contains no secrets**:

```bash
docker compose --env-file ./env/dev.env -p env_dev config
```

Check for these values:

| Field in Model | Expected Dev Value |
| --- | --- |
| Project name | `env_dev` (`-p` overrides `name:`) |
| `inspector.environment.APP_MODE` | `development` |
| `inspector.environment.LOG_LEVEL` | `debug` |
| `inspector.environment.FEATURE_FLAG` | `false` from service `env_file` |
| `web` host port | `8088` |
| `web` image | `nginx:alpine` |

In normalized output, Compose may display resolved `env_file` variables inside `environment` and ports in mapping form; do not expect a line-for-line match with the original YAML.

### 7.4. Compare CI Output

```bash
docker compose --env-file ./env/ci.env -p env_ci config --quiet
docker compose --env-file ./env/ci.env -p env_ci config
```

Expect `APP_MODE=integration`, `LOG_LEVEL=info`, host port `18088`. `FEATURE_FLAG=false` still comes from `defaults/runtime.env`, as it is a shared default passed via service `env_file`.

If output differs from the table, check whether the shell already set `APP_MODE`, `WEB_PORT`, or `LOG_LEVEL`. Shell variables can **override** values of the same name in `--env-file`. In CI, tightly control the job environment so stale variables do not interfere accidentally.

### 7.5. Observe Variables Inside the Container (Optional)

When Docker Engine can run Linux containers and pull Alpine:

```bash
docker compose --env-file ./env/dev.env -p env_dev run --rm inspector
```

Expected output equivalent to:

```text
mode=development level=debug flag=false
```

`run --rm` creates a one-off container to execute the command and removes it afterward. `FEATURE_FLAG` appears because `defaults/runtime.env` is passed **into the container**.

Run the CI variant:

```bash
docker compose --env-file ./env/ci.env -p env_ci run --rm inspector
```

Expected:

```text
mode=integration level=info flag=false
```

These commands print only the lab's non-sensitive configuration. **Never use `env`/`printenv` to dump the whole environment** if a real application contains passwords or tokens.

### 7.6. Verify Nginx Port If Needed

When the host port is free and Docker Engine is running:

```bash
docker compose --env-file ./env/dev.env -p env_dev up -d web
docker compose --env-file ./env/dev.env -p env_dev ps
```

Open `http://127.0.0.1:8088`, and you should see the default Nginx page if the image and network work normally. Clean up the stack with **the exact same parameters used to start it**:

```bash
docker compose --env-file ./env/dev.env -p env_dev down
```

Do not run both dev and CI simultaneously on the same host port if they share `WEB_PORT`. In real environments, distinct project names do not automatically make host ports independent.

### 7.7. Test Required-Variable Failure

Create `env/empty.env` containing only:

```dotenv
WEB_PORT=19090
```

Ensure the shell **does not** have `APP_MODE`. Run:

```bash
docker compose --env-file ./env/empty.env config --quiet
```

Expect failure due to `${APP_MODE:?APP_MODE must be set}`. This is an **intentional** error verifying early missing-config detection before container creation. Delete `env/empty.env` after the lab if not needed; never use it for deployment.

If the command still succeeds, `APP_MODE` may be coming from your shell environment. Check the variable source safely; in this project there are no credentials so you could inspect `docker compose --env-file ./env/empty.env config --environment`, but in real systems that command can expose sensitive data.

## 8. Variable Control Rules for CI and Teams

A sufficiently safe and reproducible workflow should include these steps:

1. **Define the variable catalog from templates**: names, data types, defaults, environment scope, required variables, and where secrets live.
2. **Choose explicit files**: `-f compose.yaml` and matching overrides; exact `--env-file` for the environment; dedicated `-p` for the job.
3. **Supply non-sensitive data** from reviewed configurations. Supply secrets via CI secret stores/identities or restricted-permission secret files, never via the repository.
4. **Validate early** using `docker compose ... config --quiet` with the exact files/variables used for `up`.
5. **Perform minimal model checks**: `config --services`, `config --images`, expected port/healthcheck lists; print the full model only when data is vetted.
6. **Run at runtime** and verify healthchecks, logs, service connectivity, volume data, and secret mounts without exposing secret values.
7. **Clean up with the exact project and Docker context**, avoiding `down -v` when named volumes must be preserved.

Example CI scaffold where the file and values are generated by the pipeline:

```bash
docker context show
docker compose \
  -f compose.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  config --quiet

docker compose \
  -f compose.yaml \
  --env-file ./env/ci.env \
  -p integration_job \
  up -d
```

`env/ci.env` must exist in the job here. If the pipeline needs to combine a base file and an override file, pass `-f compose.ci.yaml` to **both commands** and use the exact same list for validation, inspection, and cleanup. Switching `--env-file` between validation and runtime undermines pre-deployment checks.

### 8.1. Where Should Secrets Live?

| Value Type | Recommendation |
| --- | --- |
| Ports, log levels, dev modes, non-sensitive internal service names | Can live in `.env.example` or reviewed runtime defaults files. |
| Registry tokens for Docker pull/push | Use Docker CLI credential helpers/login and CI secret stores, **never** in Compose YAML. |
| DB passwords, runtime API tokens for apps | Compose `secrets` or a runtime secret manager; never commit real values. |
| Credentials used only when Docker build downloads dependencies | BuildKit build secrets/secret mounts; never `COPY` into images. |
| Production-specific sensitive addresses/accounts | Manage in config/secret stores with RBAC and auditing; never put real values in templates. |

**Note:** Naming a variable `PASSWORD` does not make Compose treat it as a secret automatically. `environment` and `env_file` are process variable mechanisms, not encrypted secret vaults. If an app cannot switch to reading secret files immediately, assess the risk and protect input sources per organizational policy.

### 8.2. Secrets and Already-Initialized Databases

PostgreSQL example using:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

`./secrets/db_password.txt` must be created/provisioned securely outside Git. Changing the secret file or `.env` **does not automatically change** the password stored inside PostgreSQL if the database was already initialized in the named volume; changing the password requires a separate database operation. This is why environment variable management must go hand in hand with understanding persistent data.

## 9. Common Errors

| Observation | Common Cause | Resolution |
| --- | --- | --- |
| Cloned repo has `.env.example`, yet Compose reports missing variables | Template files are not automatically loaded. | Copy to `.env` or pass an explicit file via `--env-file`. |
| `docker compose config` uses a different port than dev file | Shell already set `WEB_PORT`, or command reads a different `.env`. | Check shell, `--env-file`, working directory, and project directory. |
| Container lacks variable despite `.env` having a value | `.env` is only an interpolation source, not passed via `environment`/`env_file`. | Add matching reference in the service or use `env_file`. |
| Value in `env_file` is wrong | Multiple `env_file` entries; later file overrides earlier, or `environment` overrides it. | Check file ordering and the service's `environment` field. |
| Compose reports `env_file` not found | File does not exist or path resolves relative to a different Compose file/base than expected. | Check path, first `-f` file, and working directory. |
| Compose accepts YAML, yet runtime fails | `config` does not fully validate networks/ports/images/secrets/permissions. | Check Docker Engine, `ps`, `logs`, images, mounts, and healthchecks. |
| CI accidentally uses dev values | Pipeline uses default `.env` or reuses old `COMPOSE_FILE`/`--env-file`. | Explicitly specify file set and variable sources per job; validate before `up`. |
| `.env` still appears in commits despite adding `.gitignore` | File was already tracked by Git beforehand. | Check `git ls-files`, follow index/history cleanup procedures, and revoke exposed secrets. |
| Built image contains local `.env` | `.gitignore` does not affect the Docker build context. | Exclude files via `.dockerignore`, avoid indiscriminate `COPY . .`. |
| Port 8088 on dev machine is already in use | Host port conflicts with another service. | Pick a different `WEB_PORT` in local file; `config` only renders config and does not check port availability. |
| Changed password in `.env` yet DB rejects it | Database was already initialized in named volume, or password var was not passed properly. | Check secret delivery and DB password-change procedures. |
| CI logs leak token after `config` | Printing environment and model containing sensitive values. | Use `--quiet` and restrict logging; rotate token if exposed. |

## 10. Self-Assessment Exercises

### Question 1 — Is `.env.example` Enough?

A repo has `compose.yaml` with `APP_MODE: "${APP_MODE:?required}"` and `.env.example` containing `APP_MODE=development`. Someone clones the repo and runs `docker compose config --quiet`, with no `APP_MODE` in the shell or `.env`.

**Answer:** Compose will report `APP_MODE` missing, because `.env.example` **is not automatically loaded**. The learner must create `.env` from the template or pass `--env-file .env.example` **strictly for non-sensitive static validation**, or use an environment-specific value file. In practice, create a private file ignored by Git.

### Question 2 — Does the Variable Enter the Container?

`.env` has `FEATURE_FLAG=true`, yet the Compose service has only `image: alpine:3.20` with no `environment`/`env_file`.

**Answer:** You cannot conclude the container receives `FEATURE_FLAG=true` just because `.env` exists. Compose does not automatically pass all of `.env` into containers; variable delivery must be configured explicitly.

### Question 3 — Who Wins on Collision?

`env/dev.env` has `LOG_LEVEL=debug`. The shell has `LOG_LEVEL=warn`. Compose declares `environment.LOG_LEVEL: "${LOG_LEVEL:-info}"` and runs `docker compose --env-file env/dev.env config`.

**Answer:** The shell variable is used for interpolation, so the effective value is `warn`. In another scenario, if the service also had an `env_file` setting `LOG_LEVEL=trace`, the interpolated `environment` field would still override `env_file`.

### Question 4 — Two Environments Sharing One Compose File

A team shares one `compose.yaml` between dev laptops and CI. Dev needs `WEB_PORT=8088`, while CI needs `WEB_PORT=18088`. What should be done?

**Answer:** Maintain a single `compose.yaml` using `${WEB_PORT}` or an appropriate fallback; create separate dev/CI templates and supply the matching value set via `--env-file`. In CI, use separate project names/host ports, validate `config --quiet` with the exact file before `up`.

### Question 5 — Secret Already Committed

You discover `.env` containing a real token is already in Git history, and then you add it to `.gitignore`.

**Answer:** `.gitignore` does not remove the token from past commits. Immediately revoke or rotate the token per security policy, inspect related logs/artifacts, and coordinate proper Git history remediation. Going forward, keep `.env.example` strictly with safe examples and no real tokens.

### Completion Checklist

- I understand `.env.example` is a **template document** to maintain, not automatically loaded by Compose.
- I know how to create `.env` or dev/CI-specific files from templates and exclude private data from Git.
- I distinguish variable sources for **Compose interpolation** from variable sources **inside containers**.
- I understand precedence order across shell, `--env-file`, `environment`, and `env_file` in their respective contexts.
- I can run `docker compose config --quiet` with each environment's variable set and explain the resulting model.
- I know how to avoid committing secrets, avoid leaking data in logs, and avoid confusing `.gitignore` with `.dockerignore`.
- I uphold the rule of using **the same set of input files and variables** across validation, runtime, and cleanup in CI.

## References

- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/) — separating variables by environment, security considerations, and precedence.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/) — `.env`, `--env-file`, `${VAR}` syntax, and interpolation sources.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/) — variable precedence in the container environment.
- [Docker Docs — Set environment variables within containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/) — `environment` and `env_file`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/) — `env_file`, `environment`, and service attributes.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — validating the interpolated/normalized model without running containers.
- [Docker Docs — Manage secrets securely](https://docs.docker.com/compose/how-tos/use-secrets/) — supplying runtime secrets without placing real values in template files.
- [Docker Docs — Build context and .dockerignore](https://docs.docker.com/build/concepts/context/#dockerignore-files) — excluding private files from the build context before packaging an image.
