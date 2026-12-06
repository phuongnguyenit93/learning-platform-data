# Diagnosing YAML Syntax, Variable Interpolation, and File Path Errors

## 1. Why Does Compose Report Errors Even When Every YAML Line Looks Right?

A team declares a multi-container application with Docker Compose: API, PostgreSQL, Redis, networks, volumes, healthchecks, and secrets. On a developer's laptop, `docker compose up -d` works; in CI, Compose fails with `invalid interpolation format`, `required variable is missing`, `services must be a mapping`, or Docker Engine refuses to mount a nonexistent path.

Those messages can belong to **entirely different processing layers**. If an engineer edits things by guesswork—changing quotes, adding `./`, deleting `env_file`, running `down --volumes`—a simple error can escalate into data loss or exposed configuration.

Example:

```yaml
services:
  api:
    image: nginx:stable-alpine
    environment:
      API_MODE: "${API_MODE:-dev}"
    volumes:
      - ./config/app.conf:/etc/app/app.conf:ro
```

This snippet can be **syntactically valid YAML** yet still cause problems:

- Which shell, `.env`, or `--env-file` is supplying `API_MODE`? Is the default `dev` actually being used?
- Relative to which directory is `./config/app.conf` resolved, especially when an override Compose file sits in another directory?
- Does the host source exist and is it **a file**, or was it accidentally created as a directory?
- Is the running container actually using the new model, or is it an old container that has not been recreated?
- If another volume remains, is there existing data that must be protected?

That is why **"Diagnosing YAML Syntax, Variable Interpolation, and File Path Errors"**, in the **Observability and Diagnostics** chapter of the **DEVOPS_DOCKER_COMPOSE** module, covers more than indentation mistakes. Its focus is an **evidence-based root-cause workflow**, using the right Compose commands to separate **parse**, **interpolation**, **merge**, **path resolution**, and **runtime** errors.

Within this module's scope, Docker Compose is used to stand up reproducible development and integration-testing stacks while managing services, networks, volumes, environment variables, healthchecks, secrets, and persistent data. Diagnostics must therefore be both accurate and non-destructive to running resources.

**Learning outcomes:**

1. Classify error messages across YAML syntax, Compose schema, variable interpolation, multi-file merging, host paths, or Docker runtime.
2. Use `docker compose config --quiet`, `config`, and `config --format json` to inspect the **final model**, rather than reading source YAML alone.
3. Understand `${VAR}`, `${VAR:-fallback}`, `${VAR-fallback}`, `${VAR:?message}`, and `$$` escaping when the container shell should process `$`.
4. Distinguish variables for Compose interpolation from container `environment`/`env_file`; distinguish unset from empty.
5. Determine relative paths based on the **base Compose file**, working directory, `--env-file`, host bind mounts, and Docker context.
6. Run a BusyBox lab with a base + dev overlay, secret-free env files, read-only bind mount, and healthcheck, then safely reproduce common errors.
7. Know when to inspect runtime via `ps`, `logs`, `exec`, and `inspect`; know when **not to use** `down --volumes`.

> **Principle:** Find errors at the **earliest reproducible layer**. Never start a stack or delete data just to check an error that `docker compose config` can catch. A valid model configuration does not prove the application, ports, mounts, or database are working.

## 2. Map of the Five Configuration Processing Layers

```mermaid
flowchart TD
    A["Select compose files, -f order, -p, and --env-file"] --> B["Parse YAML<br/>indent, mapping, list, quotes"]
    B --> C["Compose model + interpolation<br/>shell, .env, --env-file, required/default"]
    C --> D["Merge files and resolve paths<br/>services, mounts, env_file, secrets"]
    D --> E["docker compose config<br/>final normalized model"]
    E --> F["Docker Engine: build/pull/create/up"]
    F --> G["Runtime: process, mount, network, health"]
    G --> H["Application: API, DB, migration, business logic"]
```

This is a mental model; Compose may execute certain internal steps in its own order or detail. What matters is the **evidence and scope** of each step.

| Layer | Common Error Signs | First Check | Do Not Do Yet |
| --- | --- | --- | --- |
| YAML parser | `did not find expected key`, tab errors, `mapping values are not allowed` | Read line/column number and indentation structure | Pull images, restart containers |
| Compose model | `services must be a mapping`, wrong field type, missing service/resource | `docker compose ... config --quiet` | Run a live DB |
| Variable interpolation | `required variable is missing`, unset var warning, `invalid interpolation format` | Shell env, `--env-file`, expressions in YAML | Delete volumes, swap images |
| Merge/path | Extra host port added, variable overwritten, wrong mount path | `config`/`--format json` with exact `-f` | Randomly edit both files |
| Docker/runtime | Bind source missing, `port is already allocated`, container exited/unhealthy | `ps -a`, `logs`, `inspect`, check host | Blame YAML parser |
| Application | Missing SQL table, wrong DB connection, HTTP error despite healthy | Test connectivity/schema/business logic | Just bump `sleep` and call it fixed |

### 2.1. `config` Does Not Modify Files or Run Containers

Example:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config
```

The first command validates the config and normally **prints nothing of the model** on success; the second displays the merged, interpolated, and normalized model.

They do not guarantee:

- That images exist in a registry or Dockerfiles can build.
- That host ports can bind.
- That bind sources actually exist, have the right file/directory type, and are readable on the Docker Engine host.
- That secret files have valid contents and permissions.
- That the database has initialized, migrated, and is ready for the API.

For model issues, start with `config`. Only once the model makes sense should you proceed to `up`, `inspect`, healthchecks, and smoke tests.

### 2.2. Always Record the "Command Context" Before Investigating

A configuration has meaning only in the context in which it was invoked:

- Which shell and working directory?
- Which Docker Compose CLI version and Docker context?
- Which project name `-p` or `COMPOSE_PROJECT_NAME`?
- Which files and what `-f` order? Is `COMPOSE_FILE` or an automatic override file present?
- Which `--env-file` is passed, and which shell variables are exported?
- Which profiles are enabled?
- On which Docker host filesystem do mount source paths reside?

Do not record real passwords or tokens in error reports. Record only **variable names**, management sources, non-sensitive values, and checked attributes.

## 3. Real YAML Errors: Indentation, Mappings, Lists, and Value Types

Unlike JSON with its braces, YAML relies heavily on **indentation and mapping/list structure**. A file can look "mostly right" yet be parsed into a completely different object type or rejected outright.

### 3.1. Wrong Indentation Puts a Field at the Wrong Level

**Wrong** — `image` is not nested under service `api` as intended:

```yaml
services:
  api:
  image: nginx:stable-alpine
```

Here `api` has an empty value, while `image` is parsed as a sibling key at the service level. This triggers a model error such as an invalid service definition.

**Right:**

```yaml
services:
  api:
    image: nginx:stable-alpine
```

Inspect **key indentation levels**, not just the words. In this example, `api` is indented by two spaces; `image` is a property of `api` and must be indented deeper.

### 3.2. Using Tabs for Indentation

YAML indentation uses **spaces**, not tab characters as valid indentation. An editor displaying tabs like 2 or 4 spaces makes the mistake hard to spot.

**Recommendation:** Configure your editor to save YAML with spaces, enable visible whitespace, and run `docker compose config --quiet` before committing. Do not blindly find-and-replace tabs inside literal strings where tabs may be valid data.

### 3.3. Mappings and Lists Have Different Forms

Two valid common forms for `environment`:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: development
      LOG_LEVEL: info
```

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - APP_MODE=development
      - LOG_LEVEL=info
```

An easy-to-make mistake:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - APP_MODE: development
```

Here `environment` is a **list containing a mapping** instead of a list of `KEY=value` strings; Compose may reject it or normalize it unexpectedly. Deliberately pick **mapping** or **string list**; never mix the two forms.

### 3.4. Colons, `#` Characters, and Quotes

When a value contains `: ` (a colon followed by whitespace), `#`, or YAML special characters, quote it properly.

**Error-prone or misparsed:**

```yaml
environment:
  MESSAGE: Error: database is not ready
  PASSWORD: abc # 123
```

**Correct if you want to preserve both example strings intact:**

```yaml
environment:
  MESSAGE: "Error: database is not ready"
  PASSWORD: "abc # 123"
```

**Never store real passwords in YAML**; the example above merely illustrates syntax. In YAML, `#` after whitespace starts a comment when unquoted, silently truncating the value.

### 3.5. Quote Values Prone to Type Inference

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      DEBUG: "false"
      RETRIES: "0"
    ports:
      - "127.0.0.1:8081:8080"
```

Container environment variables are strings; quoting prevents YAML parsers from inferring booleans or numbers in edge cases. Port mappings should also be quoted to preserve the intended string representation.

Specifically distinguish:

- The string `"false"` is an environment value, **not** a magic boolean `false` that turns off a feature by itself.
- An empty string `""` **sets an empty value**, different from an absent key.
- `null` in the model can carry field-specific semantics; do not use `null` to "delete an old value" during merges without knowing the rules.

### 3.6. Do Not Duplicate Keys in the Same Mapping

Suspicious example:

```yaml
services:
  api:
    image: nginx:stable-alpine
    image: nginx:alpine
```

Parsers/Compose may reject duplicate keys, and different YAML parsers handle duplicates inconsistently. **Never rely on "last key wins" within a single YAML mapping.** To override by environment, use a dedicated override file or edit the single source of truth.

### 3.7. YAML Anchors Do Not Replace Multi-File Merging

```yaml
x-common-env: &common-env
  LOG_LEVEL: info
  APP_REGION: local

services:
  api:
    image: alpine:3.20
    environment:
      <<: *common-env
      APP_MODE: dev
```

YAML anchors/aliases reuse structure within that YAML document. Do not assume an alias in `overlays/compose.dev.yaml` automatically resolves an anchor defined in `compose.yaml`. On `undefined alias`, check **YAML file scope**, not Docker networks or volumes.

## 4. Compose Schema: Valid YAML Can Still Be an Invalid Model

Example:

```yaml
services:
  - api:
      image: nginx:stable-alpine
```

This YAML parses cleanly, yet `services` is a **list**, whereas Compose requires a **mapping from service name to service definition**.

Valid pattern:

```yaml
services:
  api:
    image: nginx:stable-alpine
```

Model-layer errors include:

- `services` is not a mapping.
- `ports` has invalid formatting or invalid published/target ports.
- A service references an undeclared network, volume, or secret.
- `depends_on` has the wrong type, or `condition` is unsupported by the Compose version.
- `healthcheck.test` has invalid structure.
- A property is misspelled, missing a required field, or placed at the wrong nesting level.
- The Compose file uses a new feature on an older CLI version.

**Workflow:** Fix the structure directly according to `config --quiet`'s error message. Never run `up` to "see if Docker auto-fixes the schema."

A `version is obsolete` notice in Compose V2 usually refers to the legacy top-level `version:` field; it is **distinct from** a parse error or invalid model. Do not assume removing `version` will cure a bad mount path or unset interpolation variable.

## 5. Variable Interpolation: Who Substitutes `${VAR}`, and When?

Compose supports variable interpolation in YAML values. **This is performed by the Compose CLI before containers are created**, not by the container's shell interpreting every `${...}` expression.

Example:

```yaml
services:
  api:
    image: "nginx:${NGINX_TAG:-stable-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_URL: "${API_URL:-http://api:8000}"
```

If variables are unset in the interpolation source, Compose uses the corresponding fallback. If the shell, `.env`, or `--env-file` supplies values, those override the fallback.

### 5.1. Key Operators Table

| Expression | When Variable Is **unset** | When Variable Is **set but empty** | Meaning |
| --- | --- | --- | --- |
| `${X}` | Usually interpolates to empty string and may warn | Empty | Pay attention to warnings |
| `${X:-fallback}` | `fallback` | `fallback` | Use fallback when unset **or empty** |
| `${X-fallback}` | `fallback` | Empty | Use fallback only when **unset** |
| `${X:?message}` | Error with message | Error with message | Fail-fast if unset or empty |
| `${X?message}` | Error with message | Empty | Require variable only to exist |
| `$$X` | Preserves literal `$X` for the next stage | Preserves literal `$X` | Escape so Compose does not interpolate that variable |

**Note:** `:?` is usually best for required non-empty variables, such as a secret file path or deployment environment name. For variables allowed to be empty strings, choose the matching operator and write explicit tests.

### 5.2. Empty Differs from Unset

Suppose:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      A: "${FEATURE_FLAG:-disabled}"
      B: "${FEATURE_FLAG-disabled}"
```

If `FEATURE_FLAG` is **absent** from the interpolation source:

```text
A=disabled
B=disabled
```

If it is **present but empty**:

```text
A=disabled
B=
```

If it is `enabled`, both evaluate to `enabled`. A common CI trap: an environment/secret variable is created as an empty string while the YAML uses `-` instead of `:-`, passing an empty string to the service instead of the fallback.

### 5.3. Required Variables Should Fail at `config`

Example:

```yaml
secrets:
  api_token:
    file: "${API_TOKEN_FILE:?API_TOKEN_FILE is required}"
```

When missing or empty, `docker compose config --quiet` fails **before creating containers**, letting you fix the config source. That **does not** prove the secret file exists or has valid contents; once the variable is set, still verify the actual file and permissions.

Never put **real token values** into fallback expressions or diagnostic output. Keep sensitive values in a secret manager or properly secured mounted files.

### 5.4. Escaping `$$` for Shell Execution Inside the Container

One of the most confusing bugs occurs when Compose accidentally interpolates a variable **intended for the shell inside the container**:

```yaml
services:
  demo:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        value="from-container"
        echo "$$value"
```

`$$value` in Compose YAML becomes `$value` so `sh` **inside the container** expands it to `from-container`. Writing `$value` makes Compose look up `value` in the host shell (absent), replacing it with empty/warning and breaking the script before it runs.

Similarly:

```yaml
command:
  - sh
  - -c
  - |
    echo "PID=$$$$"
    echo "HOME=$$HOME"
```

Here `$$$$` in the Compose value becomes `$$` for the shell, printing the shell's PID. Do not apply this trick everywhere: if you **want Compose to interpolate** a host variable at config-render time, use `${VAR}` without escaping.

### 5.5. Keys and Values Do Not Follow Identical Interpolation Rules

Compose interpolation applies primarily to YAML **values**. When you need to interpolate an environment key name or label key, the `KEY=VALUE` list syntax can be used where supported, rather than assuming every mapping key is expanded.

Example to verify with `config`:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      - "APP_${SUFFIX:-MODE}=development"
```

Final output is proof of the actual key/value. Never treat key interpolation as mandatory before verifying your Compose version and semantics.

## 6. Variable Sources: Shell, `.env`, `--env-file`, and Service `env_file`

### 6.1. Host Variables Are Not Container Variables

Suppose the shell has:

```bash
export APP_MODE=staging
```

and Compose has:

```yaml
services:
  api:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
```

Compose reads `APP_MODE` from the interpolation source (taking the active shell value) and renders `staging` in the model. The container receives `APP_MODE=staging` because the service **explicitly declared** that field. If a service lacks `environment`, `env_file`, or another pass-through declaration, exporting a variable on the host **does not automatically place it inside the container**.

### 6.2. `--env-file` Is the Compose Command's Interpolation Source

Example `env/dev.env`:

```dotenv
APP_MODE=development
CHECKER_LABEL=team-local
FEATURE_FLAG=
```

When running:

```bash
docker compose --env-file env/dev.env \
  -f compose.yaml config
```

Compose reads values from that file to interpolate `${...}` expressions. The file does not automatically become an environment file for every service.

**Important:** With `--env-file env/dev.env`, the CLI option's path is typically resolved **relative to the working directory where the command is invoked**, not relative to any override file's directory. Running from a different folder can cause a file-not-found error. In CI, pin the working directory or pass explicit paths.

### 6.3. Default `.env` Can Shift with Execution Context

When `--env-file` is omitted, Compose may automatically read `.env` per Compose file-discovery and project-directory rules. Precedence details among `.env`, shell environment, and `--project-directory` can vary by context.

Do not guess:

- Which directory `.env` is being read from.
- Whether `COMPOSE_FILE` inside a `.env` shifted the project directory.
- Whether a shell variable is overriding a file value.

In labs and CI, we **pass `--env-file` explicitly**, run from a known directory, and inspect final values with `config`. To check variables used for interpolation, check `docker compose config --help`: some versions support `config --environment`/`--variables`. **Never print output containing credentials into public logs.**

### 6.4. `env_file:` Supplies Environment Variables to the Container

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime/app.env
```

This field is a **service configuration** instructing Compose to pass environment values from the file into the container. It is different from `--env-file` on the CLI.

If you have:

```dotenv
# runtime/app.env
APP_MODE=from-service-file
COLOR=blue
```

and the service also declares:

```yaml
environment:
  APP_MODE: "${APP_MODE:-from-compose}"
```

then `APP_MODE` in the service's `environment` overrides the same key in `env_file` per Compose rules, while `COLOR` from `env_file` is kept. Inspect `config` and runtime to confirm final values.

### 6.5. Never Treat `config` as Safe for Printing Secrets

`docker compose config` can interpolate variables, resolve service env files, and print injected environment values. Therefore:

- Do not post raw `config` output onto unrestricted issues or tickets.
- Do not enable CI debug flags that dump all env vars or full `docker inspect .Config.Env`.
- Prefer `config --quiet` for structural checks, extracting only **non-sensitive** attributes when needed.
- Use Compose secrets or a secret manager for sensitive data, with proper read permissions and rotation.

## 7. Relative Paths: Easy to Write Valid YAML That Points to the Wrong File

### 7.1. Base Compose File Directory vs. Working Directory

Suppose:

```text
workspace/
├── compose.yaml
├── config/
│   ├── base.txt
│   └── dev.txt
├── runtime/
│   └── app.env
├── env/
│   └── dev.env
└── overlays/
    └── compose.dev.yaml
```

When running:

```bash
docker compose -f compose.yaml -f overlays/compose.dev.yaml config
```

with multiple `-f` flags, relative paths inside Compose files are resolved relative to the **base file** (typically the first Compose file) and project directory per Compose rules. Do not assume `./config/dev.txt` inside the overlay resolves to `overlays/config/dev.txt`.

Reversing the `-f` order changes both **override precedence** and the **base path**. That is why the base file must always precede overlays in lab conventions.

### 7.2. Separate Three Path Types to Avoid Confusion

| Location | Example | How It Is Resolved |
| --- | --- | --- |
| Compose file path on CLI | `-f overlays/compose.dev.yaml` | Located relative to command invocation / working directory |
| Source path in Compose model | `volumes.source: ./config/dev.txt` | Resolved by Compose relative to base/project directory |
| CLI `--env-file` path | `--env-file env/dev.env` | Usually relative to working directory at CLI invocation |
| Service `env_file:` path | `./runtime/app.env` | Part of the Compose model and model path resolution |
| Container target path | `/etc/checker/settings.txt` | **Inside the container**, not on the host |
| Host path on a remote Engine | Resolved bind mount source | Must exist/be supported on the **Docker daemon host**, which may differ from the CLI machine |

### 7.3. Leading `./` vs. Bare Name Matters

For mounts, `./data:/data` denotes a relative host path under Compose, whereas `data:/data` is normally interpreted as a **named volume** called `data`. Simply missing `./` switches to an **entirely different mount type**.

```yaml
services:
  api:
    image: alpine:3.20
    volumes:
      - ./data:/app/data  # bind host directory
```

```yaml
services:
  api:
    image: alpine:3.20
    volumes:
      - data:/app/data    # named volume, requires top-level declaration

volumes:
  data:
```

When diagnosing "missing data," never assume Docker deleted files. The service may have switched from a bind mount to a named volume or changed project name, altering the actual volume name.

### 7.4. Path Existence and Type Must Be Verified Separately

For config mounts that must be **files**, prefer long syntax to avoid accidentally creating directories:

```yaml
volumes:
  - type: bind
    source: ./config/app.yaml
    target: /etc/app/app.yaml
    read_only: true
    bind:
      create_host_path: false
```

This fails clearly when the source is missing. It does not replace checking that the source is actually a file, read permissions, symlinks, paths on a remote Docker host, and the target path in the image.

**Do not blindly run `mkdir` or create empty files to make a mount pass** if the source is supposed to hold databases, secrets, or critical configs. Locate the real path first before changing anything.

### 7.5. Project Names Rename Managed Resources, Not Host Paths

`-p lab-a` and `-p lab-b` namespace Compose-managed containers, networks, and volumes. However, they **do not automatically split a shared host bind path into two separate paths**. Two projects can still mount the exact same `./config/dev.txt` or `./data` if their models point to the same host source.

For databases and CI, use named volumes or distinct sources and control project names. Never run `down --volumes` when merely investigating a path error.

## 8. Multi-File Merging Makes Diagnostics Harder

Compose supports multiple `-f` flags to split base and overlay configurations:

```bash
docker compose -p diag-lab \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Simplified rules:

| Field Type | What to Remember |
| --- | --- |
| Mappings like `environment` | Merged by key; matching keys take values according to merge order |
| Scalars like `image`, `restart` | Later file overrides earlier file |
| Sequences like `ports` | Follow uniqueness rules; mappings with different host ports can coexist |
| Mount list `volumes` | Keyed by target; mounting the same target can replace the source |
| `command` and `entrypoint` | Handled specially by replacing entirely, not appending |
| `healthcheck.test` | Later file's test replaces earlier file's test when declared |

More importantly, **variable interpolation runs on each file before files are merged**. A default in an overlay may not apply if the shell already exported the variable; an environment key in a later file can overwrite a value from an earlier file.

There is no rule saying "the last file erases anything the earlier file didn't repeat." When you need to clear or replace a list completely, Compose provides mechanisms such as `!reset` and `!override` on supported versions; never use them blindly—always verify with `docker compose config`.

### 8.1. Debugging Should Start with the Exact Set of Files Used to Run

**Wrong workflow:**

```bash
# Checking base only
docker compose -f compose.yaml config

# Yet running base+dev
docker compose -f compose.yaml -f overlays/compose.dev.yaml up -d
```

**Right workflow:**

```bash
docker compose -f compose.yaml -f overlays/compose.dev.yaml config --quiet
docker compose -f compose.yaml -f overlays/compose.dev.yaml config

# Only after model passes and host paths are verified
docker compose -f compose.yaml -f overlays/compose.dev.yaml up -d
```

Likewise, if CI uses `compose.ci.yaml`, validate **base+CI**, not base+dev output, to draw conclusions for CI.

## 9. Layered Diagnostics Lab with BusyBox, Env Files, and Bind Mount

We will create a stack requiring **no database, no real secrets, and no published host ports**. Service `checker` prints environment values, reads a read-only config file, and stays running for inspection with `exec`/`inspect`.

The lab demonstrates three problems within one structure:

1. **Merge:** Base file mounts `config/base.txt`; overlay in `overlays/` replaces the source with `config/dev.txt` at **the same container target**.
2. **Interpolation:** `RUN_MODE`, `CHECKER_LABEL`, and `FEATURE_FLAG` come from CLI env files or shell; `RUN_MODE` in `environment` overrides the same key from the service's `env_file`.
3. **Path:** `./config/dev.txt` resolves relative to the base `compose.yaml` directory, **not** `overlays/config/dev.txt`.

### 9.1. File Structure

Create a separate lab directory:

```text
compose-diagnostics-lab/
├── compose.yaml
├── overlays/
│   └── compose.dev.yaml
├── config/
│   ├── base.txt
│   └── dev.txt
├── runtime/
│   └── app.env
└── env/
    ├── dev.env
    └── without-mode.env
```

In bash/zsh, inside the chosen empty directory:

```bash
mkdir -p overlays config runtime env
```

In PowerShell, create the directories via File Explorer or `New-Item -ItemType Directory`. The Compose commands below use bash `\` line continuations; in PowerShell, use **a single line** or PowerShell backtick continuations.

**Prerequisites:** Docker Compose V2, a running Docker Engine for the runtime portion, ability to pull `busybox:1.36`. Only Docker Compose CLI is needed for the `config` portion. Choose project name `diag-yaml-lab` if you are certain it does not collide with a real stack on your Engine.

### 9.2. Two Real Data Files on Host

File `config/base.txt`:

```text
BASE-SETTINGS
```

File `config/dev.txt`:

```text
DEVELOPMENT-SETTINGS
```

Create **both real files**. This is essential to the path exercise: merely referencing sources in YAML without files on disk can prevent runtime behavior from illustrating the expected merge/path rules.

### 9.3. Container Environment File

Create `runtime/app.env`:

```dotenv
RUN_MODE=from-service-env-file
RUNTIME_COLOR=blue
FEATURE_FLAG=from-runtime-file
```

This is declared via the service's `env_file:`. It supplies **container environment variables**, not the sole source for Compose `${...}` interpolation.

### 9.4. Two Files Supplying Interpolation Values via CLI

Create `env/dev.env`:

```dotenv
RUN_MODE=from-cli-env
CHECKER_LABEL=dev-team
FEATURE_FLAG=
```

Create `env/without-mode.env`:

```dotenv
CHECKER_LABEL=without-mode
FEATURE_FLAG=
```

Explanation:

- `dev.env` sets `RUN_MODE=from-cli-env` and `CHECKER_LABEL=dev-team`.
- `without-mode.env` **omits `RUN_MODE`**, letting us observe fallback when the variable is truly unset.
- Both set `FEATURE_FLAG` to an **empty string**, proving `:-` selects the fallback.
- There are no passwords/tokens in the lab. If your shell already exported `RUN_MODE`/`FEATURE_FLAG`/`CHECKER_LABEL`, remember it can override the files. For fallback tests, use a clean terminal or temporarily unset lab variables per your OS and restore afterward.

### 9.5. Base File `compose.yaml`

```yaml
services:
  checker:
    image: busybox:1.36
    env_file:
      - ./runtime/app.env
    environment:
      RUN_MODE: "${RUN_MODE:-base-default}"
      CHECKER_LABEL: "${CHECKER_LABEL:?CHECKER_LABEL is required}"
      FEATURE_FLAG: "${FEATURE_FLAG:-disabled}"
      MODE_BASE_ONLY: "from-base"
    command:
      - sh
      - -c
      - |
        printf 'run_mode=%s\n' "$$RUN_MODE"
        printf 'checker_label=%s\n' "$$CHECKER_LABEL"
        printf 'feature_flag=%s\n' "$$FEATURE_FLAG"
        printf 'runtime_color=%s\n' "$$RUNTIME_COLOR"
        printf 'base_only=%s\n' "$$MODE_BASE_ONLY"
        cat /etc/checker/settings.txt
        exec sleep 3600
    volumes:
      - type: bind
        source: ./config/base.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "test -r /etc/checker/settings.txt"]
      interval: 5s
      timeout: 2s
      retries: 3
    restart: "no"
```

Design details:

- `busybox:1.36` is small and includes `sh`, `cat`, `sleep`, and `test` for inspection.
- `env_file: ./runtime/app.env` supplies `RUNTIME_COLOR=blue` and a `RUN_MODE` value from the service env file.
- `environment.RUN_MODE` is interpolated from the CLI env source; **`environment` overrides matching keys from service `env_file`**.
- `CHECKER_LABEL` uses `:?`; missing or empty causes `config` to fail before creating containers.
- `FEATURE_FLAG` uses `:-`; the empty value in `env/dev.env` becomes `disabled`.
- `MODE_BASE_ONLY` exists only in base, illustrating that mapping merge retains keys not altered by the overlay.
- `$$RUN_MODE` and similar variables in `command` use **Compose escaping** so the container shell reads the runtime environment.
- `./config/base.txt` is bind-mounted read-only to the fixed path `/etc/checker/settings.txt`.
- `create_host_path: false` prevents Compose from silently creating a wrong host path as a directory instead of surfacing a missing-file error.
- The healthcheck measures only whether the mounted file **is readable**; it **does not prove** the file content matches the intended environment. We verify that via `cat` and logs.

### 9.6. Overlay `overlays/compose.dev.yaml`

```yaml
services:
  checker:
    environment:
      RUN_MODE: "${RUN_MODE:-overlay-default}"
      DEBUG: "1"
    volumes:
      - type: bind
        source: ./config/dev.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
```

Intentional points:

- `RUN_MODE` in the overlay has a different fallback than base. When unset, **base+overlay** selects `overlay-default`, whereas **base-only** selects `base-default`.
- `DEBUG` is added, while `CHECKER_LABEL`, `FEATURE_FLAG`, and `MODE_BASE_ONLY` are kept from the base mapping.
- The overlay mount targets `/etc/checker/settings.txt`, so `config/dev.txt` replaces the base source per mount-target uniqueness rules.
- Even though the overlay file sits in `overlays/`, `source: ./config/dev.txt` still resolves against the **project's base directory** under `-f compose.yaml -f overlays/compose.dev.yaml`.

## 10. Lab A — Using `config` to Read the Final Model Without Running Containers

### 10.1. Standard Preflight Commands

From the `compose-diagnostics-lab/` directory:

```bash
docker compose version
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --quiet

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config
```

Equivalent in PowerShell on one line:

```powershell
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config --quiet
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config
```

If `config --quiet` fails, **do not** move on to `up`. Read the reported line/column or field, fix the right source, and re-run.

### 10.2. Expected Values in the Final Configuration

| Attribute | Expected Result | Why |
| --- | --- | --- |
| `services.checker.image` | `busybox:1.36` | Overlay does not change image |
| `RUN_MODE` | `from-cli-env` | CLI env file supplies it; both base and overlay interpolate it |
| `CHECKER_LABEL` | `dev-team` | Required variable is set |
| `FEATURE_FLAG` | `disabled` | Empty in env file; `:-` applies fallback |
| `MODE_BASE_ONLY` | `from-base` | Mapping merge retains base-only keys |
| `DEBUG` | `1` | Overlay adds a new key |
| `RUNTIME_COLOR` | `blue` | Service `env_file` supplies un-overridden variable |
| `volumes[].target` | `/etc/checker/settings.txt` | Mount target remains the same |
| `volumes[].source` | Host path pointing to `config/dev.txt` | Overlay replaces mount sharing the same target |
| `healthcheck` | Still has `test -r` from base | Overlay does not replace healthcheck |

`config` output may normalize `environment` into a mapping and bind sources into **absolute paths**. Key order may differ from source YAML; compare **field values**, not byte-for-byte indentation.

### 10.3. Exporting JSON to Query by Field

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json
```

If `jq` is installed:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json |
  jq -r '.services.checker.environment.RUN_MODE,
         .services.checker.environment.CHECKER_LABEL,
         .services.checker.environment.FEATURE_FLAG,
         .services.checker.environment.RUNTIME_COLOR'
```

Expect four lines:

```text
from-cli-env
dev-team
disabled
blue
```

To inspect the mount source independent of YAML formatting:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json |
  jq -r '.services.checker.volumes[]
         | select(.target == "/etc/checker/settings.txt")
         | .source'
```

The output is a resolved source path containing `config/dev.txt`, not `config/base.txt` or `overlays/config/dev.txt`. `jq` is **optional** and not required to complete the lesson.

### 10.4. When in Doubt About Interpolation or Normalization

Check your version's help:

```bash
docker compose config --help
```

Some Compose versions support flags like `--no-interpolate` or `--no-path-resolution` to view uninterpolated expressions or unresolved paths. They are helpful for **diagnostics**, yet their output **is not the final model that gets applied**. Before deciding on a deployment, return to default `config` with the full set of flags.

Never use diagnostic flags to hide a missing required variable or source path error in CI.

## 11. Lab B — Distinguishing CLI Env Files from Service Env Files

### 11.1. Interpolation When CLI Env Defines `RUN_MODE`

With `env/dev.env`, `RUN_MODE=from-cli-env`. In the model:

```yaml
environment:
  RUN_MODE: from-cli-env
```

Even though `runtime/app.env` sets `RUN_MODE=from-service-env-file`, service-level `environment` wins on matching keys. `RUNTIME_COLOR=blue` exists only in `runtime/app.env` and is retained.

**Right diagnosis:** If a container lacks `RUN_MODE=from-service-env-file`, do not conclude Compose ignored `env_file`. It was overridden by `environment` according to precedence rules.

### 11.2. Testing When `RUN_MODE` Is Truly Unset

Use `env/without-mode.env`. Make sure the shell does not already export `RUN_MODE`; open a clean terminal or temporarily clear and restore it after the lab.

Base + overlay:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/without-mode.env \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Expected `RUN_MODE`:

```text
overlay-default
```

Base only:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/without-mode.env \
  -f compose.yaml config
```

Expected `RUN_MODE`:

```text
base-default
```

This illustrates that **each file is interpolated with active variables before merging**, and the later file overrides matching field values. If the shell exported `RUN_MODE=production`, both would pick `production` despite differing YAML defaults.

### 11.3. Controlled Shell Override Test

In bash/zsh:

```bash
# Run in a lab-only terminal and restore afterward
export RUN_MODE=from-shell

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config

unset RUN_MODE
```

In PowerShell:

```powershell
$env:RUN_MODE = "from-shell"
docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml config
Remove-Item Env:RUN_MODE
```

Expect `RUN_MODE=from-shell` while the shell variable is set. **Do not delete or overwrite an important pre-existing shell variable**; on a real workstation, back up the old value or use an isolated lab session.

### 11.4. Testing a Missing Required Variable

Create `env/missing-label.env` solely for this test:

```dotenv
RUN_MODE=testing
FEATURE_FLAG=
```

When the shell **does not have `CHECKER_LABEL`**:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/missing-label.env \
  -f compose.yaml -f overlays/compose.dev.yaml config --quiet
```

The command is **expected to fail** before creating containers, reporting the message from:

```text
CHECKER_LABEL is required
```

Do not remove `:?` to "make config pass"; it is an intentional guard. Fix the calling environment with an appropriate value and inspect which source is active.

### 11.5. Empty Variables at Runtime

In `env/dev.env`, `FEATURE_FLAG=` is set empty. Because the YAML uses:

```yaml
FEATURE_FLAG: "${FEATURE_FLAG:-disabled}"
```

the container receives `FEATURE_FLAG=disabled` per the model. Even though the service env file has `FEATURE_FLAG=from-runtime-file`, `environment` still takes precedence.

If changed to `${FEATURE_FLAG-disabled}`, the explicit empty string would be preserved; this shows why **unset** and **empty** must be distinguished. Never swap operators just to silence a warning without verifying business semantics.

## 12. Lab C — Checking Paths When an Overlay Sits in a Subdirectory

### 12.1. Which Path Is Actually Mounted?

In `overlays/compose.dev.yaml`:

```yaml
volumes:
  - type: bind
    source: ./config/dev.txt
    target: /etc/checker/settings.txt
    read_only: true
    bind:
      create_host_path: false
```

On the CLI:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config
```

Expect the resolved source to point to:

```text
<absolute-path-to-lab>/config/dev.txt
```

not:

```text
<absolute-path-to-lab>/overlays/config/dev.txt
```

`<absolute-path-to-lab>` is an illustrative placeholder. Actual paths vary across Linux, macOS, Windows, Docker Desktop, and CI; read the output on your machine.

### 12.2. Testing a Missing Bind Source Without Touching Real Data

In **the lab overlay file itself**, temporarily change `source` from:

```diff
-        source: ./config/dev.txt
+        source: ./config/not-existing.txt
```

First run `config`. Some versions still output a valid model because they **do not necessarily stat bind sources at that stage**. When running `up`, Docker Engine rejects the bind mount because of `create_host_path: false`:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml config --quiet

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml up -d --wait checker
```

`up` is **expected to fail** here because the source file does not exist, even though `config` passed.

**Proper fix:** Restore the real `source: ./config/dev.txt`; **do not** create a `not-existing.txt` directory to force it through and do not remove `create_host_path: false`. Then re-run `config` before starting.

### 12.3. Why Not Use Short Bind Syntax to Test the Error?

Example:

```yaml
volumes:
  - ./config/not-existing.txt:/etc/checker/settings.txt
```

For historical compatibility with short syntax, a missing host source can be **mistakenly created as a directory**. If the container expects a mounted file, you get errors like "not a directory" or an unintended modification of the host path.

In diagnostic exercises, long syntax with `create_host_path: false` keeps the failure **explicit and avoids creating stray host directories**.

### 12.4. Same Target, Different Source

Base uses `config/base.txt`; overlay uses `config/dev.txt`; both mount at `/etc/checker/settings.txt`. In the final model, the overlay mount at the same target replaces the base source per mount-target uniqueness rules.

Compose **does not** mount both files at the same target in order and let the app read "whichever wins." Inspect the final model and, once running, inspect `.Mounts` to verify the actual source.

### 12.5. Changing Working Directory Breaks Env File Lookup

Suppose you are in the parent `workspace/` directory and invoke:

```bash
docker compose --env-file env/dev.env \
  -f compose-diagnostics-lab/compose.yaml \
  -f compose-diagnostics-lab/overlays/compose.dev.yaml \
  config
```

`--env-file env/dev.env` may be looked up **from `workspace/`** rather than `compose-diagnostics-lab/`. The result is a missing env file error, even though `compose.yaml` was found.

Fix:

- Run from **inside the lab directory** and pass `--env-file env/dev.env`.
- Or specify the env file path relative to the new working directory, e.g., `--env-file compose-diagnostics-lab/env/dev.env`.
- Re-run `config` and check the resolved bind source path.

Never edit `env_file: ./runtime/app.env` inside a service to fix a **CLI `--env-file`** error—they are two separate mechanisms.

## 13. Lab D — Observing Runtime After the Model Is Valid

### 13.1. Start `checker` with the Exact Set of Flags

Ensure the overlay file has **restored the valid source** `./config/dev.txt`, then run from the lab directory:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  up -d --wait checker

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  logs --tail=50 checker
```

`--wait` waits for the container to become running/healthy per the declared healthcheck. If your CLI lacks `--wait`, use `up -d checker` and inspect `ps`, `logs`, and `inspect` to verify health before drawing conclusions.

### 13.2. Expected Log Output

```text
run_mode=from-cli-env
checker_label=dev-team
feature_flag=disabled
runtime_color=blue
base_only=from-base
DEVELOPMENT-SETTINGS
```

Why is this output informative?

- `RUN_MODE` confirms interpolation from the CLI env file rather than `RUN_MODE` from the service env file.
- `FEATURE_FLAG=disabled` proves `:-` applied the fallback for an empty value in the env file.
- `RUNTIME_COLOR=blue` proves the service `env_file` supplied variables to the container.
- `base_only=from-base` proves mapping merge preserved base keys.
- `DEVELOPMENT-SETTINGS` proves the mount selected the overlay source, not `BASE-SETTINGS`.

If any line differs from expectations, do not blame "Docker cache" by default; compare the **final model, runtime environment, and mount source**.

### 13.3. Inspect File and Env Inside the Container Without Dumping Secrets

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  exec -T checker cat /etc/checker/settings.txt

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  exec -T checker sh -c \
  'printf "RUN_MODE=%s FEATURE_FLAG=%s RUNTIME_COLOR=%s\n" "$RUN_MODE" "$FEATURE_FLAG" "$RUNTIME_COLOR"'
```

`exec` reads a few **non-sensitive lab variables**; on real applications, never run `env`/`printenv` to dump all secrets into CI logs.

### 13.4. Inspect Actual Mount Paths and Healthcheck

Bash/zsh:

```bash
cid="$(docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps -q checker)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
```

PowerShell:

```powershell
$cid = docker compose -p diag-yaml-lab --env-file env/dev.env -f compose.yaml -f overlays/compose.dev.yaml ps -q checker
docker inspect --format '{{json .Mounts}}' $cid
docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' $cid
```

In `.Mounts`, check **Source**, **Destination**, **Type**, and **RW**. Expect a bind mount whose source ends with `config/dev.txt`, destination `/etc/checker/settings.txt`, and `RW=false` because it is configured read-only.

**Do not look only at `Destination`.** If the target is right while the source is wrong, the app may silently read a file meant for another environment.

### 13.5. Editing YAML Without Applying It to the Container

You edit a variable in the overlay and run only:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml restart checker
```

`restart` restarts the **existing container** without recreating it to pick up new environment variables, mounts, or ports from YAML. Thus runtime can retain old variables/mounts even though `config` prints the new model.

To apply changes:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml up -d checker
```

Compose compares the config and converges/recreates as needed. Then compare container ID, `exec`, and `inspect`. For image/build changes, also run `pull` or `build` as part of your pipeline rather than expecting `restart` to swap images.

## 14. Intentionally Creating a YAML Error and Distinguishing It from a Path Error

### 14.1. Create a **Separate File for Syntax Testing**

Without breaking the working lab files, create `overlays/compose.bad.yaml`:

```yaml
services:
  checker:
    environment:
      DEBUG: Error: invalid syntax
```

An unquoted mapping value containing `: ` is an intentional **YAML syntax error**. Run **`config` only**:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.bad.yaml \
  config --quiet
```

Expect a YAML parser error mentioning a line/token position, **not** a Docker mount failure. Fix:

```yaml
services:
  checker:
    environment:
      DEBUG: "Error: invalid syntax"
```

Afterward `config --quiet` can pass because the structure is valid. Here `DEBUG` only illustrates quoting and is **not** a debug flag consumed by the core lab.

### 14.2. Valid YAML with an Invalid Compose Model

File `overlays/compose.schema-bad.yaml`:

```yaml
services:
  - checker:
      image: busybox:1.36
```

A YAML parser reads it as a list, yet Compose requires `services` to be a mapping. Run:

```bash
docker compose -f overlays/compose.schema-bad.yaml config --quiet
```

Expect a schema/model-layer error. Do not rush to add `-p` or delete named volumes; this error is caught without touching the Engine.

### 14.3. Valid Parser/Model That Fails at Runtime

An overlay with:

```yaml
services:
  checker:
    volumes:
      - type: bind
        source: ./config/not-existing.txt
        target: /etc/checker/settings.txt
        read_only: true
        bind:
          create_host_path: false
```

passes `config --quiet` yet fails at `up` because the host file is missing. This is a **runtime source path error**, not an indentation mistake. Contrast the three failure types so you always pick the right diagnostic step.

## 15. Extensions: Build Context, Dockerfile, Secrets, and Networks

### 15.1. `build.context` Does Not Exist

Example:

```yaml
services:
  api:
    build:
      context: ./service-api
      dockerfile: Dockerfile
```

If `./service-api` is the wrong path, `config` may print a formally valid path while `build` fails because the directory or Dockerfile does not exist or lies outside the expected build context.

Check:

- `build.context` after path resolution.
- `dockerfile` resolved per build-context rules.
- Whether `.dockerignore` excludes files needed by `COPY`.
- Whether the Docker CLI targets the right Docker context and build platform.

**Never equate a passing `config` with a buildable Dockerfile.** Building requires real filesystems, the daemon, and image registries.

### 15.2. Service `env_file` Not Found

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime/missing.env
```

Compose may report an unreadable env file during `config` or service creation depending on version and flags. Check the path relative to the **base Compose file**, not whichever project folder the author assumed. If a file is genuinely optional, some versions support `required: false`; never mark an env file carrying required operational variables as optional merely to silence an error.

### 15.3. Secret File Path Interpolates, Yet Source Is Missing

```yaml
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

Two distinct steps:

1. `DB_PASSWORD_FILE` **is set** → Compose interpolates the path.
2. The file at the resolved path **exists, has the right type, and is readable** in the Docker Engine/Compose environment.

A failure at step (2) must never be "fixed" by hard-coding passwords into YAML. Use a secret manager or CI provisioning and safely verify file sources without printing secret contents.

### 15.4. Paths Are Right, Yet Container Still Cannot Reach DB

With app and DB in the same Compose project:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"

  db:
    image: postgres:16-alpine
```

This is an illustrative snippet, not a full runnable stack. Inside a container, `localhost` means that container itself; the app must connect to `db:5432` over the Compose network if both services share an appropriate network.

If YAML and env are right yet connectivity still fails:

- Check `docker compose ps -a` and `logs db`.
- Verify shared networks, service-name DNS, and credentials.
- Check `pg_isready`, healthchecks, and schema/migrations.
- Never default to host-published ports for container-to-container communication.

### 15.5. Runtime Temp-File Failures Are Not Source Path Errors

A container with `read_only: true` can crash writing to `/tmp` or `/run` if no `tmpfs` or writable mount is provided. That is a **container filesystem write-permission** issue, not a `--env-file` path problem. Inspect `.Mounts`, user UID/GID, and logs; never attach writable bind mounts over `/etc` or `/app` to paper over it.

## 16. Ordered Investigation Workflow: Do Not Fix by Guesswork

### Step 1. Record the Command and Environment in Use

Before changing anything, verify:

```bash
docker compose version
docker context show
```

Record:

- Working directory and exact `-f` file names in order.
- Actual project name and active profiles (if any).
- `--env-file`, relevant shell variables, presence of `.env`/`COMPOSE_FILE`.
- Whether the Docker Engine is local or remote, and host OS.
- Which service/command is failing: `config`, `build`, `up`, `exec`, migration, or business request.

Never export full environments or secrets into tickets. To prove a variable is empty or unset, record its **state** rather than sensitive values.

### Step 2. Capture the First Error Message, Not Just the Tail

YAML errors include line/column numbers; schema errors name keys/models; mount errors show source/target paths; health errors include container names and statuses. If reviewing logs after a failure, preserve timestamps and affected services.

In YAML files hundreds of lines long, locate the **first error reported by the parser** and inspect nearby lines, especially the line **immediately above**. A missing colon or quote on one line often triggers a parser error on the following line.

### Step 3. Validate the Model Before Touching the Engine

From the lab directory:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --quiet
```

On failure, classify:

- Parser: fix indentation, mappings/lists, quotes, special characters.
- Schema: fix fields, data types, or resource declarations.
- Interpolation: fix variable sources, required/default syntax, `$$` escaping.
- Config env files: fix `--env-file` or `env_file` type/path.

**Never run `down --volumes` to fix a `config` error.** When the model has not even created containers, deleting data is irrelevant and dangerous.

### Step 4. Read the Final Model, Not Individual Files in Isolation

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  config --format json
```

Inspect specifically:

| Group | Why It Matters |
| --- | --- |
| `services.*.image/build` | Unexpected image, build context, or version alters runtime |
| `environment` and `env_file` | Which vars reach the container? Empty or fallback? Which file supplied them? |
| `ports` | Which ports are published; were base/dev mappings unintentionally kept? |
| `volumes` | Mount type, resolved source, target, RW/RO, and whether path exists |
| `secrets/configs` | Resolved sources and which services receive mounts |
| `networks` | Whether services share networks and which names resolve |
| `healthcheck` | What the probe measures, and whether an overlay replaced test/interval |
| `depends_on` | Waiting on started, healthy, or completed successfully? |
| `profiles` | Service exists in model, but is it activated on `up`? |

### Step 5. Check Host Filesystem and Permissions

When encountering bind mounts, build contexts, or secret paths:

1. Read the **resolved source** path from `config`.
2. Identify the Docker Engine host. With Docker Desktop or remote daemons, do not assume local paths match daemon paths.
3. Verify source existence, file/directory type, ownership/permissions/symlinks.
4. Verify the image target is a matching file/directory and no other mount masks it.
5. Never create/chown/delete directories holding DBs or secrets just to clear a path error.

### Step 6. Only After Model and Paths Are Valid, Create Containers

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  up -d --wait checker
```

If it fails here, execution has reached Docker Engine/runtime. Check `ps -a`, `logs`, `inspect`, images, mounts, health, and host port availability as appropriate.

### Step 7. Verify Functionality, Not Just `running`

A container can be running before the service is ready. A healthcheck can pass even with wrong environment config. Therefore:

- In the lab, verify `DEVELOPMENT-SETTINGS` and the environment values.
- For APIs, hit real endpoints and inspect responses.
- For databases, run schema/fixture queries and check permissions.
- In CI test runners, capture test exit codes directly; never treat `up -d`'s exit code as business test success.

### Step 8. Clean Up Only After Gathering Evidence

Before `down`, capture relevant logs and check outputs. For data incidents, record volume names and mount sources prior to recreating or removing containers. Never use `down --volumes` as a default debugging step.

## 17. Common Errors Table and Root-Cause Distinction

| Symptom / Message | Error Layer | What to Check | Proper Fix |
| --- | --- | --- | --- |
| `mapping values are not allowed` | YAML parser | Colon-space, quotes, indent | Quote values containing `: `, fix the reported line |
| `did not find expected key` | YAML parser | Preceding key, tabs, mismatched quotes/lists | Check the prior line and indentation |
| `services must be a mapping` | Compose schema | `services` is a list/null | Convert to a mapping keyed by service name |
| Unrecognized field | Compose schema/version | Field name/type, Compose CLI version | Fix field or upgrade CLI when a new feature is needed |
| `required variable is missing` | Interpolation | `${X:?}`, shell, `--env-file` | Supply a valid variable source; do not delete the guard |
| Warning: unset var → blank | Interpolation | Typo or genuinely optional? | Use `:-` or supply explicitly; do not ignore warnings blindly |
| `invalid interpolation format` | Interpolation | `$` character, shell script inside command | Escape `$$` when container shell should evaluate |
| Model gets shell value instead of file | Env precedence | Exported shell var takes priority | Clean/control the shell or use an isolated session |
| Value is empty instead of fallback | Unset vs. empty | `${X-default}` vs `${X:-default}` | Choose the operator matching desired semantics |
| Variable in `env_file` missing | Runtime env/model | Key collision in `environment`, wrong path | Inspect final output and precedence |
| `--env-file` file not found | CLI path | Working directory, CLI path | Run from the right folder or pass an explicit path |
| Service `env_file` not found | Model path | Base Compose file / path resolution | Fix `env_file:` path and ensure file exists |
| Override file has no effect | File selection | Missing `-f`, wrong order, `COMPOSE_FILE` | Use the exact same file set for `config` and `up` |
| Extra port gets published | Merge | `ports` is a unique sequence, not auto-replaced | Check model; use version-supported override/reset or move port to overlay |
| Volume reads different data | Merge/path/project | Same target swapped source, different project name | Inspect `.Mounts`; preserve old volume while investigating |
| `bind source path does not exist` | Host filesystem/runtime | Does resolved source exist? | Fix path; avoid auto-creating host paths |
| `not a directory` on mount | Host/container path type | File created as directory or target mismatch | Verify source/target types; avoid reckless deletion |
| `port is already allocated` | Docker runtime/host | Another process/container holds host IP/port | Change mapping or stop the right owner |
| `exec` shows old env after YAML edit | Lifecycle | Only restarted old container | Use `up` to recreate with the new model |
| `health: unhealthy` while process runs | Runtime/app | Probe URL/file/path/permission wrong, or readiness | Inspect health log and app logs; fix probe or root cause |
| `localhost:5432` fails to reach DB | Docker network | Container `localhost` is not the DB service | Use `db:5432` on a shared network |
| `config` passes yet build fails | Build/filesystem | Context/Dockerfile/COPY/.dockerignore/registry | Verify build inputs; do not randomly tweak schema |
| Passes locally in CI fails on runner | Environment/path/state | Personal host paths, env sources, stale volumes, image cache | Build from clean checkout, isolated project/fixtures/secrets |
| Secret leaked in logs | Information security | `config`/`inspect env`, debug logs | Restrict access, scrub outputs, rotate exposed credentials |

**Read the table from "evidence → layer → action," never "whenever something fails, add `restart: always`."** Restart policies can trigger crash loops and hide root-cause logs.

### 17.1. Distinguishing Compose CLI Errors from Application Errors

Compare two messages:

```text
services must be a mapping
```

and:

```text
FATAL: database files are incompatible with server
```

The first belongs to the Compose model; it has nothing to do with database volumes. The second is a PostgreSQL startup error, likely because a new major image version is incompatible with an older data directory. Never "fix" it by swapping `PG_VERSION`, deleting volumes, or editing YAML blindly; follow a proper database migration/backup plan.

### 17.2. When Should You Inspect `docker inspect`?

When the `config` model is valid yet runtime behaves unexpectedly:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  ps -a
```

Grab the container ID and inspect:

```bash
cid="$(docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml ps -q checker)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format '{{.State.ExitCode}}' "$cid"
docker inspect --format '{{.State.Error}}' "$cid"
```

If the container was deleted or never created due to a mount error, `ps -q` may be empty and `inspect` will fail; look at `up` output, `ps -a`, and host files instead. An empty `State.Error` does not mean the app had no errors; check app logs and `ExitCode` separately.

## 18. Prevention in CI: Fail Early, Leak Minimal Data

### 18.1. Minimal Preflight Structure

In a pipeline with a base Compose file plus a CI overlay, the typical sequence is:

```text
Checkout specific commit
       |
       v
Provision env file / secret files from CI secret store
       |
       v
Pick unique project name and Docker context
       |
       v
docker compose config --quiet (exact base + CI)
       |
       v
Assert key fields in JSON model (without printing secrets)
       |
       v
Verify source / secret / build context paths
       |
       v
Build/pull, up --wait, and run test job
       |
       v
Collect exit code + logs, clean up project
```

Never use config output from a **dev overlay** to validate CI. A dev file can add host ports and bind mounts; if a pipeline loads base+dev+CI together, the final config may keep those dev entries.

### 18.2. Catching Model Errors in CI

Illustrative shell example in a repository containing `compose.yaml`, `compose.ci.yaml`, and `env/ci.env`:

```sh
#!/bin/sh
set -eu

: "${CI_PROJECT:?CI_PROJECT is required}"

docker compose -p "$CI_PROJECT" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  config --quiet

# Proceed only when the model is valid and source files are provisioned.
# Then build/up/test using the exact same files and variables as config.
```

In this script:

- `set -eu` stops the job before creating containers if `config` fails.
- `CI_PROJECT` must be valid, unique, and controlled; in real pipelines, validate/sanitize runner-provided values.
- Inside an **actual shell script file** like this, use `$CI_PROJECT` (single `$`) so the outer shell expands it. When embedding **shell commands inside `command:` in Compose YAML**, use `$$CI_PROJECT` to prevent the Compose CLI from interpolating it prematurely. The two contexts differ; never copy escaping verbatim between them.

This script performs only **model validation**; it does not build, run tests, or clean up. Real pipelines add sanitized project IDs, runner-provisioned secret files, test exit-code checks, and proper resource teardown.

### 18.3. Checking JSON Without Dumping the Whole Model

If CI has `jq` and an `api` service, you can assert non-sensitive invariants, e.g.:

```bash
docker compose -p ci-example \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  config --format json |
  jq -e '
    .services.api != null
    and ((.services.api.ports // []) | length == 0)
    and ((.services.api.volumes // []) | length == 0)
  '
```

This is an **optional** example, not a command for the BusyBox lab since that lab has no `api` service. If a model contains secrets in `environment`, the JSON output still passes through `jq` in the same job even if not printed; manage processes, logs, artifacts, and runner permissions accordingly.

### 18.4. Preserve the Test Exit Code; Never Let Cleanup Mask Failures

A pipeline should treat:

```bash
docker compose ... up -d
```

as merely **starting services**, not a passing integration test. For finite test jobs, use `docker compose run --rm test` or a suitable test flow, capture the job's exit code, collect logs, and then clean up.

**Never** run `down --volumes` if the project has real database data or shared resources. Cleanup must verify project name and ownership, especially when CI jobs run concurrently.

### 18.5. Sharing Errors Without Sharing Secrets

Helpful info when filing a ticket:

- Exact command run, with file names and order (tokens removed).
- Compose version, Docker context, and OS.
- YAML excerpt **with all sensitive values masked**, preserving indentation, keys, and types.
- First error message with timestamp/line/column.
- Misconfigured final field from `config` (extracting non-sensitive values only).
- Runtime status, redacted mount type/path, and relevant service health/logs.

Avoid attaching raw `.env`, secret files, `docker inspect .Config.Env`, or database dumps. If a token/password was accidentally exposed, rotate it and follow incident response policy.

## 19. Self-Check Practice Exercises

### Question 1. Indentation Error or Image Error?

Given:

```yaml
services:
  api:
  image: nginx:stable-alpine
```

Why does an error appear before pulling any image?

**Answer:** `image` is indented at the same level as `api`, breaking the Compose model structure. Fix indentation so `image` sits under the service. No need to change image tags or check the registry first.

### Question 2. Are the YAML Parser and Compose Schema Identical?

```yaml
services:
  - api:
      image: nginx:stable-alpine
```

**Answer:** No. This parses as a valid YAML list, whereas Compose requires `services` to be a mapping. `config --quiet` catches it at the model layer.

### Question 3. Empty Variable and `:-`

An env file sets `FEATURE_FLAG=` (empty). Compose uses `${FEATURE_FLAG:-disabled}`. What is the final value?

**Answer:** `disabled`, because `:-` applies the fallback when the variable is unset or set to an empty string.

### Question 4. Empty Variable and `-`

With the same env file `FEATURE_FLAG=`, Compose uses `${FEATURE_FLAG-disabled}`. Final value?

**Answer:** Empty string, because `-` applies the fallback only when the variable is **unset**.

### Question 5. Shell Overrides Env File

`env/dev.env` sets `RUN_MODE=development`; the shell exports `RUN_MODE=staging`. Compose has `RUN_MODE: "${RUN_MODE:-dev}"`. Expected value?

**Answer:** `staging`, because the shell variable takes precedence here. Check the environment invoking Compose and `config` output.

### Question 6. Why Did Service `env_file` Not Win?

`runtime/app.env` sets `RUN_MODE=from-service-file`, while service `environment` declares `RUN_MODE: "${RUN_MODE:-base}"`. Why does the container get a different value?

**Answer:** Service `environment` takes precedence over matching keys from `env_file`. Diagnose using the final model and selected runtime env rather than deleting the env file blindly.

### Question 7. `$` Inside `command`

In Compose YAML you have `echo "$USER"`. You want the shell **inside the container** to expand `USER` instead of Compose interpolating it from the host. What should you do?

**Answer:** Write `echo "$$USER"` inside **Compose YAML**. If writing a standalone `.sh` script outside YAML, use normal shell syntax `$USER`.

### Question 8. Overlay Placed in a Subdirectory

Base is `compose.yaml` in root; overlay is `overlays/compose.dev.yaml` with source `./config/dev.txt`. Running `-f compose.yaml -f overlays/compose.dev.yaml` from root, what is the source typically resolved against?

**Answer:** Against the base/project directory under multi-`-f` rules, not `overlays/` by default. Verify via resolved paths in `docker compose config`.

### Question 9. `--env-file` Invoked from Another Directory

A developer runs from the parent folder, passing `-f project/compose.yaml` while still passing `--env-file env/dev.env`. Compose cannot find the env file. What needs fixing?

**Answer:** `--env-file` paths belong to the CLI's working directory context. Pass `--env-file project/env/dev.env` or invoke the command from the project directory. Do not confuse it with service `env_file`.

### Question 10. Wrong Bind Source Type

The app expects `/etc/app/config.yaml` to be a file, yet the host source was missing and short syntax created it as a directory. What error can occur, and how do you fix it?

**Answer:** Errors such as `not a directory` or mount target mismatch. Create a real file of the right type and use long syntax with `bind.create_host_path: false`; inspect any contents before removing a mistakenly created host path.

### Question 11. Why Did `config` Pass Yet `up` Failed?

`config --quiet` succeeded, yet `up` fails with `port is already allocated`. Is the YAML parser broken?

**Answer:** No. `config` does not bind host ports; Docker Engine checks for conflicts when creating containers. Check host address/port and competing containers/processes, then adjust the mapping or stop the conflicting owner cleanly.

### Question 12. Which Volume Source Is Used?

Base mounts `data_a:/var/lib/app`; overlay mounts `data_b:/var/lib/app`. If old data seems missing, is `data_a` definitely deleted?

**Answer:** No. Merging mounts with the same target can replace the source; old data may still sit in the other named volume. Inspect `config`/`inspect .Mounts` and live volumes before touching data.

### Question 13. Edited YAML, Only Ran `restart`

`docker compose config` shows `APP_MODE=ci`, yet `exec printenv APP_MODE` inside the container still prints `dev`. Why?

**Answer:** The container has not been recreated to receive the new environment. `restart` does not apply a new YAML model. Run `up -d` with the exact arguments, then check container ID and runtime.

### Question 14. DB Healthy Yet Table Missing

`pg_isready` succeeds, yet API queries fail with `relation does not exist`. Should you keep tweaking `depends_on` indentation until it goes away?

**Answer:** Not if the model is already valid. A connection healthcheck does not prove init, migrations, or seeding finished. Check schema, init logs, migration job, and active volume/DB, then fix the real cause.

### Question 15. Which Command Should Run First?

A production PostgreSQL stack fails with `required variable is missing`. Should you run `docker compose down --volumes` to "reset the configuration"?

**Answer:** Absolutely not. That is a variable interpolation error before containers can even be properly created. Use `config --quiet`, check variable sources, and do not touch database volumes.

## 20. Diagnostic Checklist Before Modifying a Stack

- [ ] I know the exact `SERVICE_NAME`/module context and which service is actually failing, rather than guessing from folder names.
- [ ] I record working directory, Docker context, Compose version, and project name before running commands.
- [ ] I specify the exact `-f` list and **file order**; I do not check base alone when running base+overlay.
- [ ] I distinguish YAML parser errors from Compose schema errors and runtime errors.
- [ ] I check **spaces, indentation, mappings/lists, colons/quotes, and duplicate keys** in YAML.
- [ ] I do not treat valid YAML parsing as proof of a valid Compose model.
- [ ] I know whether interpolation variables come from shell, `.env`, or `--env-file`.
- [ ] I distinguish **unset** from **empty**, using `:-`/`-`/`:?` with accurate semantics.
- [ ] I escape `$$` properly when commands inside Compose YAML require the container shell to evaluate variables.
- [ ] I distinguish CLI `--env-file` from service `env_file` and runtime `environment`.
- [ ] I never paste secrets from `config`/`inspect`/logs into tickets or public CI artifacts.
- [ ] I run `docker compose config --quiet` before `up`.
- [ ] I inspect `config` or `--format json` to verify **final merged values**.
- [ ] I inspect full `ports` to spot appended ports that were not replaced.
- [ ] I inspect both source **and** target of `volumes`, including mount type and RW/RO.
- [ ] I know paths in an overlay do not default to the overlay's directory as base.
- [ ] I distinguish CLI `--env-file` paths from `env_file` paths in the model.
- [ ] I verify host bind sources exist, match file/directory type, are readable, and live on the right Docker Engine host.
- [ ] I prefer `create_host_path: false` for required file binds to avoid silently creating host directories.
- [ ] I do not confuse named volume `data` with bind mount `./data`, nor jump to conclusions that data was deleted.
- [ ] I use `ps`/`logs`/`inspect` only after verifying the model is valid and execution reached runtime.
- [ ] I do not expect `restart` to apply new environment variables, volumes, ports, or images.
- [ ] I verify readiness and business data, not just `running` or `pg_isready`.
- [ ] I never delete, format, or `chown` data-bearing volumes just to resolve YAML or path errors.
- [ ] I gather needed evidence before cleanup and preserve real CI test exit codes.

## 21. Scoped Lab Cleanup and Summary

### 21.1. Clean Up Service `checker` Without Deleting Other Data

When finished, from inside `compose-diagnostics-lab/` and after confirming `diag-yaml-lab` belongs to you:

```bash
docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  ps -a

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  logs --tail=30 checker

docker compose -p diag-yaml-lab \
  --env-file env/dev.env \
  -f compose.yaml -f overlays/compose.dev.yaml \
  down
```

This lab declares no named volumes or databases and does not need `down --volumes`. Host files `config/*.txt`, `env/*.env`, and `runtime/app.env` are preserved.

If during the exercises you altered the overlay's `source` to a nonexistent file, **restore `./config/dev.txt` before running cleanup** so every command targets the same expected model. Never use cleanup as a workaround for missing files or wrong projects.

### 21.2. What Should You Be Able to Prove?

| Evidence | Conclusion |
| --- | --- |
| Colon-space error reported by `config` | YAML parser error; unrelated to Docker runtime |
| List-form `services` rejected | Valid YAML syntax, invalid Compose model |
| Missing `CHECKER_LABEL` fails before `up` | `:?` catches missing required variables early |
| `RUN_MODE` changes per CLI env/shell | Interpolation follows source and precedence |
| Empty `FEATURE_FLAG` becomes `disabled` | `:-` operator applies to empty values |
| `RUNTIME_COLOR=blue` reaches container | Service `env_file` supplies runtime environment |
| Final mount source is `config/dev.txt` | Overlay replaces mount at same target; path resolves from base |
| `create_host_path: false` rejects missing bind source | Prevents silently creating host directories to mask bugs |
| `config` passes yet runtime mount fails | Valid model does not prove host source/mount validity |
| `inspect .Mounts` and `exec cat` match | Runtime applied the expected mount |

**Remember:** Diagnose Compose in order: **YAML syntax → Compose schema → variable interpolation → multi-file merge → resolved paths → Docker Engine/runtime → application testing**. Use `docker compose config --quiet` to fail fast and `docker compose config`/`--format json` to inspect the **final model**. Distinguish CLI `--env-file` from service `env_file`/`environment`, **unset** from **empty**, host file paths from container targets, and desired config from live containers. Once at runtime, use `ps`, `logs`, `inspect`, and business tests to gather evidence. Never turn a YAML or path error into an excuse to wipe existing data volumes.
