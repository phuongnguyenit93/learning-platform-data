# Environment Variable Precedence and the Risk of Unintended Overrides

A Docker Compose service is configured with `APP_MODE=production` in an `app.env` file. When deployed, the container runs in `development` mode instead. In another case, the `.env` file contains the exact image tag `1.8.0`, yet `docker compose up` unexpectedly uses `latest`. The problem may not lie in the Dockerfile or Docker Engine, but in **environment variable sources overriding one another according to different rules**.

In Compose, at least two tasks must be distinguished:

1. **Interpolation**: Compose reads variables to substitute expressions such as `${IMAGE_TAG}` and `${HOST_PORT:-8080}` when **building the deployment configuration**.
2. **Creating the container process environment**: Docker takes `KEY=value` pairs from `environment`, `env_file`, CLI options, or `ENV` in the image to supply to the application at runtime.

A variable can participate in step 1 without **being passed into the container in step 2**. Conversely, a variable defined in a service's `env_file` may exist inside the container without being the highest-precedence source for interpolating every Compose value.

This lesson belongs to the **Compose Configuration** chapter of the Docker module covering Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, Compose, and supply-chain operations/security. The goal is to read **precedence by phase**, predict the final value when multiple sources share the same name, practice verifying with `docker compose config` and `docker compose run`, and prevent development settings, empty variables, or secrets from accidentally overriding production configurations.

## 1. Two-Phase Map: Which Variable Affects What?

~~~mermaid
flowchart TB
    SHELL["Shell environment variables<br/>APP_MODE, IMAGE_TAG"]
    DOTENV[".env / Compose CLI --env-file<br/>Interpolation sources"]
    SHELL --> INTERP["Phase A: Interpolate<br/>Compose model"]
    DOTENV --> INTERP
    YAML["compose.yaml<br/>image, ports, environment, env_file"] --> INTERP
    INTERP --> MODEL["Resolved Compose model<br/>docker compose config"]
    FILES["service env_file:<br/>base.env, stage.env"] --> RESOLVE["Phase B: Container environment"]
    MODEL --> RESOLVE
    IMAGE["Dockerfile ENV<br/>in image"] --> RESOLVE
    RUN["docker compose run -e<br/>one-off override"] --> RESOLVE
    RESOLVE --> CONTAINER["Container process receives<br/>final KEY=value"]
~~~

**Phase A** determines the values placed into the Compose model, for example:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
~~~

**Phase B** determines the actual environment of the process inside the container, such as `APP_MODE`, `LOG_LEVEL`, and `JAVA_TOOL_OPTIONS`.

Points to remember:

- Compose's default `.env` file **is not synonymous** with `env_file: .env` inside a service.
- `--env-file` placed **before the subcommand** (e.g., `docker compose --env-file ./staging.env config`) provides variables for **Compose CLI interpolation**. It **does not automatically inject every variable from the file into every container**.
- `env_file: ./app.env` inside a **service configuration** supplies variables to **that service's container**.
- `docker compose run -e KEY=value` overrides variables for a **one-off container run with `run`**, and there is no equivalent `-e` syntax supported in the same way for `docker compose up`.
- `ENV` in a Dockerfile creates default values **in the image**, which can be replaced when the container is created.
- Docker Engine runs containers according to the configuration it receives; it does not automatically "know to prioritize production files" based on filenames.

For example, a `.env` file with `IMAGE_TAG=1.8.0` can make Compose choose `image: example/api:1.8.0`, yet the application **does not automatically get an `IMAGE_TAG` environment variable** unless you pass it via `environment`, `env_file`, or an equivalent mechanism.

## 2. Precedence When Interpolating the Compose Model (Phase A)

In modern Docker Compose CLI, when the same variable name appears in multiple **interpolation sources**, the common order from highest to lowest is:

1. **Variables in the shell/environment running Docker Compose**.
2. **Sources specified via `docker compose --env-file ...`**, if present.
3. **The project's default `.env`** when `--env-file` is not specified.

With multiple `--env-file` flags, Compose reads them in declaration order; later files can override same-named variables from earlier files. The shell still has higher priority than those files.

**Project directory detail:** the lookup scope for the default `.env` depends on `--project-directory`, the Compose files selected via `-f`, and the working directory. If `COMPOSE_FILE` in a `.env` points to another project directory, Compose may load an additional `.env` there with lower precedence. Do not assume "Docker always reads `.env` in the directory containing the Dockerfile" — the Dockerfile does not determine where Compose looks for `.env` at all.

### 2.1. Example: Shell Overrides `.env`

`.env` file in the lab project:

~~~dotenv
IMAGE_TAG=1.8.0
API_PORT=18080
COLOR=green
~~~

`compose.yaml` file:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
    environment:
      COLOR: "${COLOR:-blue}"
~~~

Without conflicting variables in the shell, `docker compose config` interpolates from `.env`:

~~~text
image: example/api:1.8.0
published port: 18080
COLOR: green
~~~

The output lines above are **illustrative values** only; `docker compose config` actually prints full YAML with normalized `ports` structures.

If an operator has exported variables:

~~~bash
export IMAGE_TAG=latest
export COLOR=red

docker compose config
~~~

then Compose uses `IMAGE_TAG=latest` and `COLOR=red` from the shell, even though `.env` still contains `1.8.0` and `green`.

**Real-world risk:** a shell carrying leftover variables from a development session can alter a deployment configuration that an operator thought was pinned in `.env`. Production should therefore never rely on "accidental" shell variables; explicitly manage the CI/job environment and verify the model before deploying.

### 2.2. `--env-file` Explicitly Selects the Interpolation Source

Suppose you have:

~~~dotenv
# config/interp-staging.env
IMAGE_TAG=1.8.1-rc
API_PORT=18081
COLOR=orange
~~~

Run:

~~~bash
docker compose --env-file ./config/interp-staging.env config
~~~

Compose uses variables from the staging file, **unless the shell already has variables with the same names**. The `--env-file` path is interpreted relative to the **current working directory when invoking the CLI**, not necessarily relative to the Compose file.

To inspect the values used for interpolation:

~~~bash
docker compose --env-file ./config/interp-staging.env config --environment
~~~

`config --environment` is useful for seeing interpolation variable sources, while `config` shows the resolved model. Both can display **sensitive values** if files/variables contain secrets; run and store output only in controlled environments.

### 2.3. Multiple `--env-file` Flags Can Override Each Other

~~~bash
docker compose \
  --env-file ./config/interp-base.env \
  --env-file ./config/interp-staging.env \
  config
~~~

If both contain `IMAGE_TAG`, the value in the **later file** applies within the combined env-file source. However, if the shell already has `IMAGE_TAG=latest`, the shell overrides both.

Do not confuse the order of **multiple CLI `--env-file` flags** with the **`env_file` list inside a service**. The two lists belong to different mechanisms and can share names while having different effects.

### 2.4. Why Is the Value Not Found Inside the Container?

Consider:

~~~dotenv
# .env
IMAGE_TAG=1.8.0
~~~

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG}"
~~~

Without `environment: IMAGE_TAG: ...` or `env_file: ...`, Compose uses `IMAGE_TAG` to **select the image**, but **does not automatically put `IMAGE_TAG=1.8.0` into the container environment**.

To let the app read this variable, pass it explicitly:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG}"
    environment:
      IMAGE_TAG: "${IMAGE_TAG}"
~~~

This allows the app to receive the interpolated value, though it can also become a source of unintended overrides if shell variables change. Use this variable as release metadata rather than an absolute artifact guarantee; to pin an image precisely, manage tags/digests at release time.

## 3. Variable Precedence **Inside the Container** (Phase B)

Docker Compose defines the precedence order for the final value of the **same environment key inside a container**, from highest to lowest:

| Level | Source | Example / meaning |
|---|---|---|
| **1 — highest** | `docker compose run -e KEY=value` or `--env KEY=value` | Override for a container run via `run` |
| **2** | Value set via `environment` **or** `env_file` that is **interpolated from shell/Compose env sources** | E.g., `environment: KEY: "${KEY}"` taking value from shell/`.env` |
| **3** | Value declared directly in the service's `environment` | E.g., `KEY: from-compose` |
| **4** | Value declared via the service's `env_file` | E.g., `KEY=from-service-envfile` |
| **5 — lowest** | `ENV KEY=value` in the image/Dockerfile | Default value if no runtime source overrides it |

This is how Docker documentation presents the **complete precedence table**. When applying real configurations, key points are:

- A service's `environment` **overrides** `env_file` **even when the value in `environment` is empty or unresolved**.
- Using `${KEY}` makes `environment`'s value depend on Phase A interpolation sources; the shell can alter this value, **not because the shell automatically overrides a literal `environment: KEY: from-compose`**.
- If there are multiple `env_file` entries, a **later** file overrides matching keys in earlier files.
- Image `ENV` is only a fallback; it never beats runtime values from Compose.
- `docker compose run -e` is scoped to that `run` invocation. `docker compose up` has no equivalent per-service `-e KEY=value` mechanism in that manner.

### 3.1. Simplest Example: `environment` Beats `env_file`

~~~dotenv
# app.env
APP_MODE=testing
LOG_LEVEL=debug
~~~

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./app.env
    environment:
      APP_MODE: production
    command: ["sh", "-c", "env | grep -E '^(APP_MODE|LOG_LEVEL)='"]
~~~

When running `docker compose run --rm api`, expect:

~~~text
APP_MODE=production
LOG_LEVEL=debug
~~~

`APP_MODE` is a literal in Compose so it is not replaced by `app.env`. `LOG_LEVEL` is absent from `environment`, so it is taken from `env_file`.

### 3.2. Why Does Level 2 Mention Interpolation?

Example:

~~~dotenv
# .env (used for interpolation)
APP_MODE=staging
~~~

~~~dotenv
# app.env (passed into container)
APP_MODE=testing
~~~

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file: ./app.env
    environment:
      APP_MODE: "${APP_MODE}"
    command: ["sh", "-c", "echo APP_MODE=$$APP_MODE"]
~~~

Compose resolves `${APP_MODE}` to `staging` from `.env` (if the shell lacks the same key), then applies that value in `environment`. Thus the container sees `APP_MODE=staging`, not `testing`.

If the shell has `APP_MODE=production`, the container receives `production`. That happens **indirectly via interpolation and `environment`**, not because all shell variables are automatically injected into the container.

In `command`, `$$APP_MODE` is turned by Compose into a **literal `$APP_MODE`** so the shell **inside the container** performs expansion. Without escaping with `$$`, Compose may interpolate prematurely from the host when reading the Compose file.

### 3.3. Do Not Infer From the Table That `.env` Variables Always Beat Every Literal

If Compose has:

~~~yaml
environment:
  APP_MODE: production
~~~

then this value is not `${APP_MODE}` and is not taken from shell/`.env` variables. A `.env` file containing `APP_MODE=dev` **does not alter the literal `production`** just because `.env` is used for interpolation.

The first question is always: **Which sources did the Compose service reference?** Only then do you evaluate precedence among the participating sources.

## 4. Distinguishing Three Easily Confused Names: `.env`, `--env-file`, and `env_file`

| Item | Where does it live? | Primary role | Automatically puts all keys into the container? |
|---|---|---|---|
| Default project `.env` | File on the machine running Compose | **Interpolation** source and certain Compose control variables | **No** |
| `docker compose --env-file ./stage.env` | **Global Compose CLI option** | Selects **interpolation** source file instead of default | **No** |
| `services.api.env_file: ./app.env` | Attribute inside `compose.yaml` | Loads keys/values into the **service container's environment** | **Yes, for that service** |
| `services.api.environment` | Attribute inside `compose.yaml` | Sets/overrides container environment | Yes |
| `docker compose run -e KEY=value api` | `run` command option | Overrides for a single container created via `run` | Yes, for the `run` container |
| Dockerfile `ENV` | Metadata inside image | Default value when not overridden at runtime | Yes by default |

**Paths also differ:** `--env-file ./stage.env` is resolved relative to the **CLI command's working directory**. In contrast, a service's `env_file: ./app.env` path is resolved relative to the **directory of the corresponding Compose file**, with extended rules when using multiple files/`include`; check the output of `docker compose config`.

### 4.1. Using `env_file` to Organize Many Runtime Variables

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./base.env
      - ./runtime.staging.env
~~~

If `base.env` has `LOG_LEVEL=info` and `runtime.staging.env` has `LOG_LEVEL=debug`, the container receives `debug` from the later file.

This is a way to organize runtime configuration. Do not leave files containing real secrets in repositories, and do not assume files in another directory will automatically load because they are named `.env`.

### 4.2. Missing Files: Required or Optional?

In supported Compose versions (from Docker Compose 2.24.0), each `env_file` entry can have a `required` attribute:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - path: ./base.env
        required: true
      - path: ./local-override.env
        required: false
~~~

If `local-override.env` does not exist, Compose **skips it** when `required: false`; if a required file is missing, it reports an error. This feature is convenient for local development, but can hide the fact that **an important production override file was not loaded** if `required: false` is overused.

Choose `required: true` for mandatory configuration. Only use optional files for truly optional overrides, and check the deployed Compose version.

### 4.3. `env_file.format: raw` When Special Characters Are Needed

Some values contain `$` signs, quotes, or strings resembling interpolation. In Docker Compose 2.30.0 and later, `env_file` supports the `raw` format:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - path: ./literal-values.env
        format: raw
~~~

This mode passes values in raw form rather than applying Compose's standard interpolation/parsing rules to that file's contents. Check the version and file contents; **`raw` does not turn a file containing secrets into secure secret storage**.

## 5. Empty, Unset, and Undefined Values: Subtle Override Risks

This is an important category of bugs because "having no value" can carry **multiple meanings**.

### 5.1. Three Different Cases

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      EXPLICIT_EMPTY: ""
      INHERITED:
      HAS_DEFAULT: "${HAS_DEFAULT:-safe}"
~~~

- **`EXPLICIT_EMPTY: ""`:** the variable **exists** in the container with an empty string.
- **`INHERITED:`** (no value written): asks Compose to resolve from the available environment per applicable rules; if unresolvable, the variable may be **unset/excluded from the container environment**.
- **`HAS_DEFAULT: "${HAS_DEFAULT:-safe}"`:** if the variable is unset or an empty string in the interpolation source, Compose uses `safe`.

**Do not confuse an empty variable with a non-existent variable.** Applications can distinguish the two states through environment APIs; many libraries also have different default policies between empty and unset.

### 5.2. `environment` Can Erase a Value From `env_file`

Suppose `app.env` contains:

~~~dotenv
IMPORTANT_MODE=production
~~~

and Compose has:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file: ./app.env
    environment:
      IMPORTANT_MODE:
~~~

If `IMPORTANT_MODE` cannot be resolved from available sources, the `environment` entry can leave the variable **unset**, **without falling back** to `production` from `env_file`. Compose documentation states that `environment` takes precedence even when empty or undefined.

This is a very hard bug to spot: looking at `app.env` shows `production`, yet Compose applied a same-key definition at a higher priority level.

**How to prevent:** if a key is required, do not leave it without a value; use interpolation with a required check or configure transparent variable sources, then verify both model and runtime.

### 5.3. `${VAR}` When Unset Can Become an Empty String

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      REQUIRED_URL: "${REQUIRED_URL}"
~~~

If `REQUIRED_URL` is not supplied from interpolation sources, Compose typically warns and replaces the missing part with an empty string. The app receives `REQUIRED_URL=`, instead of the desired URL.

For genuinely required variables, use:

~~~yaml
environment:
  REQUIRED_URL: "${REQUIRED_URL:?REQUIRED_URL must be set and non-empty}"
~~~

This causes **Compose to refuse to build the model/deploy** when the variable is missing or empty. It does not check whether the URL is valid or the service is reachable; the application still needs runtime validation.

## 6. Interpolation Syntax: `:-`, `-`, `:?`, and `?`

Compose supports shell-style syntax inside values to be interpolated:

| Expression | Meaning | If `VAR` is unset | If `VAR=""` |
|---|---|---|---|
| `${VAR}` | Current value | Usually interpolates empty/warns | Empty string |
| `${VAR:-default}` | Default when **unset or empty** | `default` | `default` |
| `${VAR-default}` | Default only when **unset** | `default` | **Empty** |
| `${VAR:?error}` | Require **set and non-empty** | Error | Error |
| `${VAR?error}` | Require **set**, empty allowed | Error | Empty |
| `${VAR:+alt}` | Use `alt` when set and non-empty | Empty | Empty |
| `${VAR+alt}` | Use `alt` when set, even if empty | Empty | `alt` |

### 6.1. Choosing the Colon Is a Business/Operational Decision

Suppose the pipeline supplies `WORKER_COUNT=` (set, but empty):

~~~yaml
environment:
  WORKER_A: "${WORKER_COUNT:-4}"
  WORKER_B: "${WORKER_COUNT-4}"
~~~

Expected results:

~~~text
WORKER_A=4
WORKER_B=
~~~

If the application parses `WORKER_B` as an integer, it may fail at runtime. For numeric configuration that must be valid, use required/non-empty checks and validate numeric ranges instead of relying on generic defaults.

### 6.2. Inspect Before Deploying

~~~bash
docker compose config --quiet
docker compose config --environment
docker compose config
~~~

- `config --quiet` validates/resolves configuration and reports errors, suppressing output on success.
- `config --environment` shows the environment used for **interpolation**, not a guaranteed list of container env vars.
- `config` displays the Compose model after interpolation/merging and can resolve `env_file` in modern Compose versions.

**Do not print config output containing secrets into public CI logs.** For production, run checks in controlled jobs and avoid saving values that must remain secret.

### 6.3. `$$` to Preserve Dollar Signs for the Container Shell

Example where you want the **shell inside the container** to expand `$HOSTNAME`:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo container-hostname=$$HOSTNAME"]
~~~

In Compose syntax, `$$` represents a literal `$` sign in the command passed to the container. Writing a single `$` causes Compose to try interpolating `HOSTNAME` from the **host** before the container starts, yielding a wrong or empty result.

### 6.4. Quotes and YAML Booleans

In Compose YAML:

~~~yaml
environment:
  DEBUG: "false"
  FEATURE_ENABLED: "true"
  RETRY_COUNT: "0"
~~~

Quote booleans and special values to avoid unintended type conversion by the YAML parser. Final process environment variables are always **strings**.

For `.env` files, single-quoted values are literal per Compose dotenv rules—for example, `REGEX='${RAW_TEXT}'` keeps the literal characters rather than expanding like unquoted/double-quoted values. **Do not assume quoting rules in dotenv files and YAML are completely identical**; when keeping a literal dollar sign in Compose YAML, use `$$` and verify with `config`.

## 7. Lab A — Proving the Full Precedence Order on One Service

This lab uses a small Alpine image and requires no database, private registry account, or real secrets. Create the files **in a new practice directory**, run Compose, compare results, and clean up the exact objects.

**Prerequisites:** Working Docker Engine, modern Docker Compose plugin, ability to pull `alpine:3.21` if not cached. Shell command examples use Bash/WSL/macOS; PowerShell sets variables differently, see section 9. Do not put production names/data into the lab.

### 7.1. Create the Directory Structure

~~~text
compose-env-lab/
├── Dockerfile
├── compose.yaml
├── .env
├── base.env
├── override.env
└── interp-stage.env
~~~

In practice, create this folder separate from repositories containing other applications. These `.env`/`*.env` files contain **non-sensitive illustrative values**.

### 7.2. `Dockerfile`: Setting Fallback Values in the Image

~~~dockerfile
FROM alpine:3.21

ENV ORIGIN=from-image
ENV IMAGE_ONLY=from-image

CMD ["sh", "-c", "env | sort | grep -E '^(ORIGIN|IMAGE_ONLY|FILE_ONLY|STAGE_ONLY|COLOR|EMPTY)='"]
~~~

`ENV ORIGIN=from-image` is a fallback. When Compose provides `ORIGIN` at runtime, the value from the image is overridden.

### 7.3. `.env`: Default Interpolation Source

~~~dotenv
# .env
TAG=1.0
COLOR=green
ORIGIN=from-dotenv-only
~~~

`ORIGIN` in this file tests a common misconception: because Compose does not reference `${ORIGIN}`, the value `from-dotenv-only` **does not automatically enter the container** and does not replace the service's literal value.

### 7.4. `base.env` and `override.env`: Runtime Environment Files

~~~dotenv
# base.env
ORIGIN=from-base
FILE_ONLY=from-base
STAGE_ONLY=from-base
~~~

~~~dotenv
# override.env
ORIGIN=from-last-file
FILE_ONLY=from-last-file
STAGE_ONLY=from-last-file
~~~

Both files define `FILE_ONLY` and `STAGE_ONLY`. Because `override.env` appears **later** in the service's `env_file` list, values from this file win.

### 7.5. `compose.yaml`: Service `environment` Overrides

~~~yaml
services:
  demo:
    build: .
    image: "compose-env-lab:${TAG:-local}"
    env_file:
      - ./base.env
      - ./override.env
    environment:
      ORIGIN: from-compose
      COLOR: "${COLOR:-blue}"
      EMPTY: ""
~~~

Here:

- `ORIGIN`: image `ENV` and both `env_file` entries define it, yet `environment: ORIGIN: from-compose` wins.
- `FILE_ONLY` and `STAGE_ONLY`: absent from `environment`, taken from `override.env`.
- `IMAGE_ONLY`: only in the image, stays `from-image`.
- `COLOR`: interpolated from `.env` or shell, then passed into the container via `environment`.
- `EMPTY`: exists in the container with an **empty string** value.

### 7.6. Build and Run in the Lab Directory

Ensure the shell **no longer has** `TAG`, `COLOR`, or `ORIGIN` from other sessions if you want to observe exact `.env` results:

~~~bash
unset TAG COLOR ORIGIN

docker compose config --quiet
docker compose config --environment
docker compose build demo
docker compose run --rm demo
~~~

Expected output (sorted by `sort`):

~~~text
COLOR=green
EMPTY=
FILE_ONLY=from-last-file
IMAGE_ONLY=from-image
ORIGIN=from-compose
STAGE_ONLY=from-last-file
~~~

This directly demonstrates that:

1. `.env` supplies `COLOR=green` into **interpolation**.
2. `environment` takes priority over `env_file` for `ORIGIN`.
3. The second file in `env_file` beats the first file.
4. `ENV` in the image serves only as the default for `IMAGE_ONLY`.
5. `EMPTY` is an existing variable that is empty.

### 7.7. Highest Override With `docker compose run -e`

~~~bash
docker compose run --rm -e ORIGIN=from-cli demo
~~~

Expected result changes only `ORIGIN` among the keys printed by the lab:

~~~text
ORIGIN=from-cli
~~~

All other keys retain their corresponding configurations. This `-e` is an override for **one `run` invocation**; running `docker compose run --rm demo` again without `-e` yields `ORIGIN=from-compose`.

### 7.8. Shell Overrides Values Used for Interpolation

~~~bash
export COLOR=red
docker compose config --environment
docker compose run --rm demo
~~~

Now `COLOR` in the container is expected to be `red`, even though `.env` still says `green`, because `environment: COLOR: "${COLOR:-blue}"` references the interpolation source variable from the shell.

However, `ORIGIN` remains `from-compose` because Compose uses a literal for this key rather than `${ORIGIN}`.

Clean up the shell variable after the lab:

~~~bash
unset COLOR
~~~

Do not modify production files just to observe precedence; this lab works independently.

## 8. Lab B — `--env-file` for Interpolation Does Not Replace Service `env_file`

### 8.1. Create a Separate Interpolation File

~~~dotenv
# interp-stage.env
TAG=2.0
COLOR=orange
ORIGIN=from-interpolation-file
~~~

From the lab directory in section 7, run:

~~~bash
docker compose --env-file ./interp-stage.env config --environment
docker compose --env-file ./interp-stage.env config
docker compose --env-file ./interp-stage.env build demo
docker compose --env-file ./interp-stage.env run --rm demo
~~~

Expected:

- Image tag after interpolation is `compose-env-lab:2.0`, not the tag from default `.env`.
- `COLOR=orange` inside the container due to `environment: COLOR: "${COLOR:-blue}"`.
- `ORIGIN=from-compose` **does not change**: `ORIGIN` in `interp-stage.env` is not referenced by the Compose service.
- `FILE_ONLY=from-last-file` **does not change** because the service's `env_file` still consists of `base.env` and `override.env`.

This is the strongest illustration of the difference between **CLI `--env-file`** and **service `env_file`**.

If the shell still has `COLOR=red`, it continues to beat the interpolation file. To get the lab results above, `unset COLOR TAG ORIGIN` before running in Bash.

### 8.2. Order of Multiple Interpolation Files

You can create an additional file `interp-hotfix.env`:

~~~dotenv
COLOR=purple
~~~

Then run:

~~~bash
docker compose \
  --env-file ./interp-stage.env \
  --env-file ./interp-hotfix.env \
  config --environment
~~~

If `COLOR` is absent from the shell, the final interpolated color is `purple` because the later file overrides. The tag remains `2.0` from `interp-stage.env` since `interp-hotfix.env` does not define `TAG`.

### 8.3. A Change Requiring Caution: Env-File Values Are Not Automatically Seen by the App

If a key only appears in `interp-stage.env` and **is not passed down to the container by the Compose service**, do not expect the app to see it. To make it present at runtime, declare it explicitly:

~~~yaml
environment:
  RELEASE_CHANNEL: "${RELEASE_CHANNEL:?set a release channel}"
~~~

Or place it in the service's `env_file` if that file is managed separately and verified. The two approaches have different purposes: one ties environment creation to interpolation; the other loads runtime env directly.

## 9. Lab C — Differences Between Bash and PowerShell When Setting Shell Variables

Another practical pitfall is using **incompatible shell syntax**, leading users to think they overrode a variable while Compose still reads the old value.

### 9.1. Bash, zsh, WSL

~~~bash
export COLOR=red
docker compose config --environment
docker compose run --rm demo

unset COLOR
~~~

`export` places the variable into the **environment of child processes**, so Docker Compose sees `COLOR=red`.

In Bash, the command:

~~~bash
COLOR=red docker compose config --environment
~~~

sets the variable for **a single command invocation** only. This is a clean way to test precedence without polluting the entire shell session's environment.

### 9.2. PowerShell on Windows

In PowerShell:

~~~powershell
$env:COLOR = "red"
docker compose config --environment
docker compose run --rm demo

Remove-Item Env:COLOR
~~~

`$env:COLOR` is the environment variable that the Docker Compose CLI receives. A regular PowerShell variable `$COLOR = "red"` does not automatically have the same effect.

If you need to preserve the original value instead of deleting it:

~~~powershell
$oldColor = $env:COLOR
$env:COLOR = "red"
docker compose config --environment
$env:COLOR = $oldColor
~~~

This snippet illustrates saving/restoring; distinguish a variable that **originally did not exist** from one that existed but was empty. In real automation, restore the environment to its exact original state rather than assuming every variable always had a value.

### 9.3. CI Runners and Shell Profiles

Variables can originate from:

- Pipeline/job environments and secret managers.
- Shell profiles, IDE terminals, or tools like `direnv`.
- Env files loaded by automation before invoking Compose.
- Matrix builds, environment-specific variables, and pipeline parameters.
- A parent process environment that differs from the terminal you are observing.

When CI logs show the `.env` file is right yet the final value is wrong, first identify **which shell/job variable is overriding it**; do not try editing the Dockerfile or registry before checking `docker compose config --environment` in the exact job/context.

## 10. Merging Multiple Compose Files: Another Source of Overrides

Besides shell, `.env`, `environment`, and `env_file`, Compose can combine **multiple YAML files**:

~~~bash
docker compose -f compose.yaml -f compose.staging.yaml config
~~~

Files added later can **override** many attributes of the earlier model according to Compose merge rules. For matching keys in an `environment` mapping, configuration is merged/overridden per Compose semantics; a variable in the staging file can override the base configuration, even if the base file looks "very explicit."

### 10.1. Base and Override Example

`compose.yaml`:

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      APP_MODE: production
      LOG_LEVEL: info
    command: ["sh", "-c", "env | grep -E '^(APP_MODE|LOG_LEVEL)='"]
~~~

`compose.staging.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: staging
~~~

Run:

~~~bash
docker compose -f compose.yaml -f compose.staging.yaml config
~~~

The final values are expected to be `APP_MODE=staging`, while `LOG_LEVEL=info` is retained if no other override exists.

### 10.2. Interpolation Happens Before Merging in Each File

An important detail: Compose applies **interpolation per file before merging**. Therefore, a `${VAR}` expression in the base file may already be resolved from the shell/`.env` before the override file is merged in.

This means **you cannot simply look at the last file** and assume all variables were resolved after combining the files. File order, interpolation sources, and merge rules all participate in producing the result.

When using multiple `-f` flags or `include`, relative paths and `.env`/`env_file` locations must also be verified according to how Compose resolves the project directory. The safest way is to inspect the **model resolved by the exact deploy command**, rather than just reading individual files visually.

### 10.3. Profiles and Project Names

Compose control variables such as `COMPOSE_PROFILES`, `COMPOSE_PROJECT_NAME`, or `COMPOSE_FILE` can change **which services are activated, network/volume/container names, and which files are loaded**. Not all of these are environment variables inside containers.

Example:

~~~bash
docker compose --profile debug config
docker compose -p example-staging config
~~~

Check these options when a container "runs with the wrong configuration" or a differently named volume appears after deployment. **Do not record `COMPOSE_PROJECT_NAME` as a secret; it is project identification configuration**, while secrets must use a separate mechanism.

## 11. Build-Time `ARG`/`ENV` Are Not the Same as Runtime Env

A variable used in a **Dockerfile during build** can differ from the value passed into a container when running Compose.

### 11.1. Dockerfile `ARG` and `ENV`

~~~dockerfile
FROM alpine:3.21
ARG BUILD_FLAVOR=standard
ENV APP_MODE=from-image
RUN printf 'build flavor=%s\n' "$BUILD_FLAVOR"
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
~~~

- `ARG BUILD_FLAVOR` is for **building** within Dockerfile scope.
- `ENV APP_MODE` is metadata/default environment in the image, which can persist when running a container.
- `RUN` executes **during the build**, not on every container start.
- A runtime override `environment: APP_MODE: production` does not re-run `RUN` or recompile the image.

In Compose:

~~~yaml
services:
  api:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-standard}"
    environment:
      APP_MODE: production
~~~

Compose interpolates `BUILD_FLAVOR` to send to BuildKit/build, whereas `APP_MODE` is provided at runtime. Changing `BUILD_FLAVOR` may require rebuilding the image; changing `APP_MODE` requires recreating the container to receive the new environment.

### 11.2. Do Not Pass Passwords/Tokens via `ARG` or `ENV`

`ARG` and `ENV` are not secret stores. Values can appear in build history, image metadata, provenance/attestation, logs, or `docker inspect` depending on how they are used. **Do not put secrets into Dockerfile `ARG`/`ENV` simply for interpolation convenience.**

When building with BuildKit and needing temporary secrets to download dependencies, use appropriate **secret mounts**. When running applications with Docker Compose, prefer **Compose secrets** or an appropriate secret manager rather than a `.env` file containing passwords passed into `environment`.

## 12. Security Risks of Environment Variables and Mitigations

### 12.1. Why Using `.env` for Secrets Is Not Automatically Safe

Even when `.env` is listed in `.gitignore`, secrets can leak via:

- Terminal history or CI logs if commands/values are printed.
- `docker compose config` or `config --environment` during debugging.
- Container metadata such as `docker inspect .Config.Env`, when values are actually passed into the runtime environment.
- Crash dumps, error output, support bundle tools, or scripts accidentally printing `env`.
- Host backup/log files or CI configurations storing secrets.
- Docker API access on the host: privileged users can inspect configurations and mounted files.

**Do not post `docker compose config` or `docker inspect` output containing tokens/passwords into public tickets.** If a secret is suspected of leaking, revoke/rotate the token per security procedures.

### 12.2. Using Compose Secrets When Appropriate

Illustrative configuration for an application that supports reading passwords from a file:

~~~yaml
services:
  api:
    image: your-application-image:version
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

In this example:

- `DB_PASSWORD_FILE` contains only the **path to the secret file**, not the password itself.
- Docker Compose provisions the secret to the service at the appropriate path, typically under `/run/secrets`.
- The app must **be able to read the file** and use its value; Docker does not automatically make every application understand `DB_PASSWORD_FILE`.
- The source file `./secrets/db_password.txt` on the host still needs its own access permissions, provisioning workflow, and protection; local Compose secrets do not automatically turn a host file into a complete secret key management system.

In production infrastructure, consider integrating a secret store/vault with least-privilege permissions, rotation, and auditing. Do not mix simulated filenames into real configurations unless real secrets are properly provisioned.

### 12.3. Safety Rules for Configuration

- Use `.env.example` containing **non-sensitive** placeholders to document required variables.
- Separate configuration files for dev/staging/prod and control who may modify them.
- For required variables, use `${VAR:?error}` to fail early when missing/empty.
- Never allow `APP_MODE=development` to be a fallback in production when variables are missing.
- Do not pass the entire shell environment into every service just for convenience.
- Use deliberate versions/tags/digests and verify deployed artifacts.
- Avoid logging all container environment variables in real systems.
- Always verify the Compose model right before deployment using the **exact same `-f`, `--env-file`, profiles, and context**.

## 13. Risk of Unintended Overrides: Typical Scenarios

| Scenario | Why does it happen? | Symptoms and remediation |
|---|---|---|
| Shell `TAG=latest` beats `.env` `TAG=1.8.0` | Shell has higher priority than file interpolation sources | `docker compose config --environment` and `config`; clean shell or set job env deliberately |
| `environment: APP_MODE: dev` beats `env_file` `APP_MODE=prod` | `environment` outranks `env_file` | View resolved model, remove/change unintended override |
| Second `env_file` overrides key from first file | List is processed in order; later file wins | Check file order and duplicate keys |
| `environment: TOKEN: ""` replaces value from `env_file` | Empty string is still an effective override | Distinguish empty/unset, do not pass tokens via env |
| `${VAR}` lacks source and becomes empty | No required/default operator, only warning | Use `${VAR:?error}`, validate config before deploy |
| Staging Compose file overrides production | Merging multiple `-f` files alters the model | Check exact `-f` command, run `docker compose ... config` |
| Image `ENV` no longer effective as expected | Runtime `environment`/`env_file` outrank it | Inspect model + container env safely |
| `--env-file` mistaken for `env_file` | Confusing interpolation with runtime env | Review Lab B; pass variables explicitly via service |
| Docker Compose `run -e` differs from `up` | `run -e` affects only a one-off container | Do not treat `run -e` results as proof `up` runs with the same env |
| Edited `.env` then only restarted | Existing container retains environment from creation time | Recreate service, check version and actual values |
| Different directory/project loads a different `.env` | `--project-directory`/`-f`/`COMPOSE_FILE` changes source | Verify project directory and exact CLI args |
| Real values saved into CI logs during debugging | `config --environment`/`inspect` prints secrets | Masking/secret store, limit output, and rotate if leaked |

### 13.1. A Useful Mental Model

When seeing variable `X` with the wrong value, ask in order:

1. **Where is `X` used?** `image: ...${X}`, `ports`, `build.args`, or `environment/env_file` inside the container?
2. **If interpolation:** does the shell have `X`? Which `--env-file` was passed? Which `.env` did Compose load?
3. **If container env:** is there `run -e X`? Does `environment` have key `X`? Is its value literal, interpolated, empty, or unset?
4. **If from `env_file`:** how many files, in what order, and does a later file override?
5. **If from the image:** is `Dockerfile ENV` really the final source, or was it overridden by Compose?
6. **After changing sources, was the container recreated?** Restarting does not reload the environment of an already-created container.

This mental model avoids randomly editing every file until a value "magically looks right."

## 14. Pre- and Post-Deployment Verification

### 14.1. Inspect the Model Without Creating Containers

In the project directory with the exact env sources:

~~~bash
docker compose config --quiet
docker compose config
docker compose config --environment
~~~

When real deployments use multiple files:

~~~bash
docker compose \
  --env-file ./config/interp-prod.env \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
~~~

Use the **same** set of options in both the check command and the deployment command. If CI deployment uses a different `--env-file` than local tests, test results do not represent reality.

### 14.2. Inspect Already-Created Containers

In a **secret-free** lab environment, variables can be observed:

~~~bash
docker compose run --rm demo
~~~

In real environments, never run `env` to print everything as it can expose credentials. To inspect a **non-sensitive** key when you know the app/image supports debugging:

~~~bash
docker compose exec api sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
~~~

`docker compose exec` requires the `api` service to be running and the image to have `sh`; distroless images may lack a shell. When values contain sensitive information, do not print them; verify status indicators or logs designed not to disclose contents.

You can use `docker inspect` to view `Config.Env`, though this **can also contain secrets** and should not be copied wholesale into public logs/tickets.

### 14.3. Restarting Does Not Reload All Changed Variables

A container is created from the environment at container creation time. Editing `.env` or `env_file` on the host **does not automatically change the environment of a running container**.

- `docker compose restart`: restarts existing containers, **does not guarantee reloading new Compose configuration/environment**.
- `docker compose up -d`: can recreate containers when Compose detects relevant service config/image changes.
- When you must be sure the new configuration is applied, inspect the rendered config, plan a recreate, and verify containers after rollout; avoid using `--force-recreate` casually on systems requiring zero downtime.

Containers have their own writable layers, named volumes, and network state. Recreating can affect data stored in writable layers; confirm applications use persistent volumes/databases and plan graceful shutdown/healthchecks before replacing.

### 14.4. Do Not Equate `config --environment` With Runtime Inspection

| Tool | Helps verify | Does not automatically prove |
|---|---|---|
| `docker compose config --environment` | Values Compose uses for interpolation | Every key actually enters every container |
| `docker compose config` | Service model after interpolation/merging, usually with resolved env | Process was recreated, app read the variable |
| `docker compose run --rm demo` | Runtime of a Compose one-off container, possibly with its own `-e` | Service containers created earlier by `up` receive the same override |
| `docker compose exec api ...` | Values seen by process/shell inside a running container | The app parsed and applied that variable properly |
| `docker inspect CONTAINER` | Docker configuration stored at container creation | Secrets are safe to print; app is definitely healthy |
| Healthchecks/logs/metrics | Operational behavior of the app | Which specific Compose source overrode a value |

## 15. CI/CD Workflows to Avoid Deploying to the Wrong Environment

### 15.1. Separate Build Config, Deploy Config, and Runtime Secrets

A sound workflow:

~~~mermaid
flowchart LR
    SRC["Source + Dockerfile"] --> BUILD["Build/test image"]
    BUILD --> REG["Registry: tag/digest"]
    CONFIG["Explicit Compose files + env"] --> VALIDATE["Validate exact rendered model"]
    REG --> DEPLOY["Deploy image"]
    VALIDATE --> DEPLOY
    SECRET["Secret manager<br/>least privilege"] --> DEPLOY
    DEPLOY --> VERIFY["Check image ID, health, logs<br/>and non-sensitive values"]
    VERIFY --> ROLLBACK{"Meets criteria?"}
    ROLLBACK -->|"Yes"| KEEP["Keep release"]
    ROLLBACK -->|"No"| RESTORE["Controlled rollback"]
~~~

### 15.2. Things to Block Before Production Deployment

- **Required** variables must be non-empty, using `${VAR:?message}` instead of silently empty.
- The CI/job environment has no development variables accidentally overriding production files.
- `--env-file` and `-f` lists are pinned in the pipeline, not dependent on an accidental cwd.
- Project/network/volume names are not unexpectedly altered by `COMPOSE_PROJECT_NAME` or the project directory.
- Services receive only the variables they truly need, without passing every secret to every container.
- Tags/digests are verified: interpolated variables do not accidentally point to `latest` or test images.
- `docker compose config` is evaluated **in a secured zone**, without printing secrets.
- Rollouts have healthchecks, graceful shutdown, and the ability to revert to a tested configuration/image.
- Deployers know **who/which mechanism is authorized to change production variables**.

### 15.3. Verify Instead of Trusting Assumptions

Do not name a file `prod.env` and assume every key in it automatically holds absolute priority. A shell export `APP_MODE=debug` can still change every spot where Compose references `${APP_MODE}`.

Similarly, a `.env` file in a repo does not prove production containers will have those keys. Deployment documentation should explicitly state **interpolation sources**, **container environment sources**, **override order**, and **how to verify results**.

## 16. Comprehensive Exercise and Self-Assessment Questions

**Scenario:** A DevOps team uses Compose to deploy a Java API application and PostgreSQL. The Dockerfile declares `ENV LOG_LEVEL=info`. Service `api` has `env_file: [base.env, prod.env]`; `base.env` contains `LOG_LEVEL=debug`, `prod.env` contains `LOG_LEVEL=warn`. However, `compose.yaml` also has `environment: LOG_LEVEL: "${LOG_LEVEL:-trace}"`. `.env` sets `LOG_LEVEL=error`, while the CI job accidentally exported `LOG_LEVEL=debug` from a previous test step. CI runs `docker compose --env-file ./prod-interpolation.env up -d` and sees the app logging at debug level. The operator wants to switch back to warn without printing the DB password into logs.

### 16.1. Guided Exercise

| Step | Evidence to collect | Question to explain |
|---|---|---|
| 1 | Draw both interpolation and container env flows | How does `.env` differ from `env_file`? |
| 2 | Identify `LOG_LEVEL` in shell, `.env`, and `--env-file` | Which interpolation source wins? |
| 3 | Identify `LOG_LEVEL` in Dockerfile, `base.env`, `prod.env` | Without `environment`, which value would the container receive? |
| 4 | Inspect `environment: LOG_LEVEL: "${LOG_LEVEL:-trace}"` | Why can the CI export make runtime `debug` even though `prod.env` is `warn`? |
| 5 | Test `${LOG_LEVEL-trace}` and `${LOG_LEVEL:-trace}` with empty value | How do the two syntaxes differ? |
| 6 | Unset/reset shell variable in lab | Does the post-interpolation value change? |
| 7 | Use `docker compose config --environment` | Should raw output be sent to CI logs containing secrets? |
| 8 | Try `docker compose run -e LOG_LEVEL=critical` | Does the override affect containers already started with `docker compose up`? |
| 9 | Add a Compose override file and re-render | How can `-f` order override the `environment` mapping? |
| 10 | Design safe deploy and rollback | How should container recreation, healthchecks, and runtime value verification be handled? |

### 16.2. Quick Self-Check

- **Does a `.env` file automatically put all variables into containers?** No; it is primarily a Compose CLI interpolation source.
- **Are `--env-file` and `env_file` the same?** No; one supplies CLI interpolation variables, the other declares runtime environment variables for a service.
- **When shell and `.env` have the same variable name in `${VAR}`, which wins?** Shell.
- **When `environment` and `env_file` declare the same key, which wins?** `environment`, even if empty or unresolved.
- **When two files in an `env_file` list share a key, which wins?** The later file.
- **Does Dockerfile `ENV` beat `environment`?** No; it is a lower-priority default than runtime overrides.
- **Does `docker compose run -e X=1` modify the environment of a container created by `docker compose up`?** No; it is a one-off override for `run`.
- **How does `${X:-foo}` differ from `${X-foo}`?** `:-` uses the default when unset **or empty**; `-` only when unset.
- **What does `${X:?message}` do?** Blocks the Compose model/deployment when a required variable is missing or empty.
- **Does `environment: X: ""` keep the value from `env_file`?** No, an empty value is an override.
- **If `environment: X:` cannot be resolved, does it fall back to `env_file`?** Do not assume so; Compose may unset/remove the key because `environment` takes precedence.
- **Is `docker compose config --environment` the full runtime env?** No; it shows variables used for interpolation.
- **After editing `.env`, does `docker compose restart` reload all new variables?** No; apply changes via recreation when appropriate.
- **Should production passwords be stored in Compose `ENV` and checked via `docker inspect`?** No; use secrets and verify without disclosing values.
- **If a later Compose override file is present, can it change `environment` values?** Yes, per merge rules; always render the exact model.
- **If an app receives the wrong variable, should you edit the Dockerfile right away?** Not yet; trace interpolation sources, `environment`, `env_file`, CLI, and image in order.

**Conclusion:** **Compose environment variable sources have two distinct precedence layers: sources that interpolate the Compose model and sources that define the container process environment.** The shell can override `.env` during interpolation; `environment` can override `env_file` and `ENV` at runtime; `run -e` has high priority for one-off containers; empty or unset values can cause silent errors. To deploy safely, manage the path of every variable, inspect rendered configs in the exact context, protect secrets, and recreate containers in a controlled way when configuration changes.

## Official References

- [Docker Docs — Environment variables precedence in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): precedence order for determining variable values inside a container.
- [Docker Docs — Set, use, and manage variables with interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `${VAR}` syntax, shell/`--env-file`/`.env` sources, and checking interpolation.
- [Docker Docs — Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, service `env_file`, `docker compose run -e`.
- [Docker Docs — Compose file reference: env_file and environment](https://docs.docker.com/reference/compose-file/services/): empty/unset values, paths, and multiple files.
- [Docker Docs — Interpolation in Compose Specification](https://docs.docker.com/reference/compose-file/interpolation/): interpolation semantics, `$$`, and merging.
- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/): managing environment sources and protecting sensitive information.

Details regarding `env_file.required`, `env_file.format`, `config --environment`, and merge behavior vary by Docker Compose version. On real systems, cross-check documentation with the installed version and verify the model using the exact deployment command that will be executed.
