# Distinguishing .env Files Used for Interpolation From env_file Supplying Container Variables

When deploying an application with Docker Compose, you might write `IMAGE_TAG=3.21` in a `.env` file and see Compose select the correct `alpine:3.21` image. Yet when you enter the container and run `printenv IMAGE_TAG`, that variable **does not exist**. In another case, you declare `LOG_LEVEL=debug` in an `app.env` file referenced by `env_file:`, the application inside the container can read that variable, yet an expression like `image: "myapp:${LOG_LEVEL}"` in Compose does not automatically pull the value from `app.env`.

There is no contradiction here: **Compose has two distinct processing layers**.

1. **Interpolation** to build the Compose configuration: substituting `${VAR}` in YAML files with values from the environment where the Compose command runs, from the default `.env` file, or from the CLI's `--env-file`.
2. **Supplying the container environment**: Compose uses `environment:`, `env_file:` on **each service**, the `docker compose run -e` option, and image `ENV` variables to build the variable set that the process inside the container receives.

The name `.env` is simply an **input file convention for the Compose CLI**, whereas `env_file` is a **configuration key on a service**. A service can specify `env_file: .env`; in that case, the **same file** is used by both mechanisms, yet they remain **two separate operations**. Distinguishing the mechanism rather than the file extension is the key.

This lesson belongs to the **Compose Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. The content connects to Docker Engine, images/containers, networking, volumes, Dockerfiles, BuildKit, and Compose deployments, while emphasizing configuration and secret control across the supply chain and release process.

## Learning Objectives

After this lesson, you can:

- Explain why a variable in `.env` can affect images, ports, and volume paths **without automatically appearing inside the container**.
- Pinpoint the exact roles of `env_file:`, `environment:`, `--env-file`, and `docker compose run -e`.
- Distinguish **interpolation source precedence** from **container environment value precedence**.
- Use `docker compose config` and `docker compose config --environment` to diagnose where a value comes from.
- Understand `${VAR}`, `${VAR:-default}`, `${VAR:?message}`, `$$`, and the necessary quoting rules.
- Design dev/test/prod configurations without letting the command runner's shell unintentionally alter results.
- Avoid using environment variables as unprotected storage for passwords/secrets; understand differences between Dockerfile `ARG`/`ENV` and the Compose runtime environment.
- Reproduce a complete lab using Alpine without opening host ports or creating data volumes.

## 1. Two Transformation Steps That Must Be Understood Separately

Suppose a Compose file contains:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-1.0}"
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Both expressions in `image:` and `environment: LOG_LEVEL` are processed at the **interpolation layer**. Compose then uses the `environment:` values and `env_file:` contents to construct the **container environment**.

~~~mermaid
flowchart TB
    S["Variables from shell running docker compose"] --> I["Phase A: Interpolate Compose model"]
    D["Default .env file or CLI --env-file"] --> I
    Y["compose.yaml with image, ports, environment ..."] --> I
    I --> M["Interpolated Compose model"]
    M --> R["Phase B: Create container"]
    E["service.env via env_file: key"] --> R
    C["environment: inside service"] --> R
    V["Dockerfile ENV in image"] --> R
    O["docker compose run -e (if used)"] --> R
    R --> P["Variables received by process in container"]
~~~

The diagram shows **information flow**, not a single unified priority list. Which source wins when variable names collide is analyzed separately in section 5.

| Component | Direct scope of impact | Automatically passes variables into container? |
| --- | --- | --- |
| Auto-loaded `.env` by Compose | Interpolates Compose model values, configures certain `COMPOSE_*` variables | **No** |
| `docker compose --env-file ./ci.env` | Selects the file providing **interpolation** values for Compose CLI | **No** |
| `env_file: ./api.env` inside a service | Loads variables **into the service container's environment** | **Yes** |
| `environment: KEY: value` | Sets/overrides the service container's environment | **Yes** |
| `docker compose run -e KEY=value` | Overrides environment variables for **that `run` command's container** | **Yes** |
| Dockerfile `ENV KEY=value` | Default values baked into the image/runtime | **Yes**, unless overridden |
| Dockerfile `ARG KEY` | **Build-time** parameter, scoped to stage/build | **Does not** automatically exist at runtime |
| `docker run --env-file file` | Supplies variables to a container run directly with Docker CLI | **Yes**, though different from the Compose CLI option |

**Rule of thumb to check:** ask "is this variable used to build YAML, or read by the application after the container starts?" You may need to declare the **same variable name** in both layers using two different mechanisms.

### 1.1. `.env` Used for Images, Ports, and Volume Paths

A project's `.env` file can contain values that are not application environment variables:

~~~dotenv
IMAGE_TAG=1.4.2
WEB_HOST_PORT=8080
DATA_DIR=./local-data
~~~

Compose references:

~~~yaml
services:
  web:
    image: "example/web:${IMAGE_TAG}"
    ports:
      - "127.0.0.1:${WEB_HOST_PORT}:80"
    volumes:
      - "${DATA_DIR}:/var/lib/app"
~~~

When the variables are interpolated, the image tag, host port, and bind source change. However, the container **does not automatically receive** `IMAGE_TAG`, `WEB_HOST_PORT`, or `DATA_DIR` simply because they appear in `.env`.

This is an **illustrative snippet**, not a service whose `example/web` image is guaranteed to exist. If bind-mounting a real data path, verify directories, permissions, backups, and avoid accidentally pointing to another host path when changing `.env`.

### 1.2. `env_file` Used for Config Read by the App

An `api.env` file might contain:

~~~dotenv
APP_MODE=development
LOG_LEVEL=debug
FEATURE_REPORTS=true
~~~

Compose:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./api.env
    command: ["sh", "-c", "sleep 3600"]
~~~

At runtime, the container process can read `APP_MODE`, `LOG_LEVEL`, and `FEATURE_REPORTS`. Yet merely declaring `api.env` under `env_file:` **does not mean** its values become automatic interpolation sources for `image:`, `ports:`, or `volumes:` fields in YAML.

**Exception depending on how you organize files:** if you use `--env-file ./api.env` **simultaneously** with `env_file: ./api.env`, Compose uses the file for both purposes because you **specified it twice in two places**.

## 2. Variable Interpolation Syntax in Compose

Compose supports a subset of shell-like variable substitution syntax, applied to eligible YAML values before creating containers:

| Expression | Result |
| --- | --- |
| `${VAR}` or `$VAR` | Gets variable value; if missing with no default, typically warns and substitutes empty string |
| `${VAR:-default}` | Uses default if variable is **unset or empty** |
| `${VAR-default}` | Uses default only if variable is **unset** |
| `${VAR:?message}` | Errors out if variable is **unset or empty** |
| `${VAR?message}` | Errors out if variable is **unset** |
| `${VAR:+alternative}` | Uses alternative if variable is **set and non-empty**, otherwise empty |
| `${VAR+alternative}` | Uses alternative if variable is **set**, even if empty |
| `$$` | Produces a literal `$` sign, preventing Compose from interpolating at that spot |

Example:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      API_ENDPOINT: "${API_ENDPOINT:?API_ENDPOINT must be set}"
~~~

If `API_ENDPOINT` is missing or empty, Compose reports an error when building the configuration. Using the required operator for critical configuration values is better than leaving an empty URL and letting the application fail at runtime.

### 2.1. Distinguishing Unset Variables From Empty Variables

Suppose the person running Compose has `MODE=` (set, but empty).

~~~text
${MODE:-development} -> development
${MODE-development}  -> empty string
${MODE:?required}    -> error
${MODE?required}     -> empty string
~~~

This is especially important for host ports, image tags, volume paths, or endpoint configurations. A convenient default can **mask a production configuration error**, so consider `:?` for values that must never be missing.

### 2.2. Interpolation Works on YAML Values, Not Implicitly on Keys

Example where you **should not** expect Compose to interpolate arbitrary YAML map keys:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      ${MY_LABEL_KEY}: "value"
~~~

In sections that allow `KEY=value` list syntax (such as `labels` and `environment`), the `=` syntax can be used to interpolate the name side as well:

~~~yaml
services:
  app:
    image: alpine:3.21
    labels:
      - "${MY_LABEL_KEY}=value"
~~~

Only use variables in keys when truly necessary and verify with `docker compose config`. With undefined variables, creating unintended labels or environment keys can make configuration unpredictable.

### 2.3. Using `$$` When Variables Should Be Expanded Inside the Container

Suppose you want the **container's shell** to read the value of `HOME` at runtime rather than having Compose substitute `HOME` from the developer's machine:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "printf 'home=%s\\n' \"$$HOME\""]
~~~

Compose turns `$$` into a literal `$` sign in the command passed to the container, so `sh` inside the container expands `$HOME`. Writing `$HOME` directly causes Compose to try interpolating from the **Compose runner's environment**, leading to a wrong or empty path.

**Be careful with multiple quoting layers:** there are quoting layers for YAML, the host shell, Compose, and the container shell. Use `docker compose config` to inspect the command after interpolation, and avoid debugging by printing sensitive information.

## 3. Where Does Compose Get Interpolation Variables?

Typically, the Compose CLI obtains interpolation variables from:

1. The **shell environment** of the process running `docker compose`.
2. **Files specified with `--env-file`** on the Docker Compose CLI, if present.
3. The **default `.env` file** when `--env-file` is not used, according to the project directory/working directory determined by Compose flags and configuration.

When the same variable name appears in multiple sources, **the shell value has higher priority**. Do not assume having a `.env` file means the command runner cannot change variables: an existing `LOG_LEVEL` in the terminal or CI runner can override the file's value.

### 3.1. `.env` Is Located Based on Project Context

With a simple structure, suppose you execute the command directly inside the directory containing `compose.yaml`:

~~~text
my-project/
├── compose.yaml
└── .env
~~~

In normal usage, `docker compose config` automatically uses the project's `.env` for interpolation. However, when combining `-f`, `--project-directory`, `COMPOSE_FILE`, or running from a different directory, **the interpolation source path must be verified**; do not assume every Compose command reads a `.env` file sitting next to any YAML file you point to.

Compose has rules for handling the project directory, and when `.env` sets `COMPOSE_FILE` pointing to another project directory, some cases may load a second `.env` with lower precedence. This is why you should use commands that **display the actual interpolation environment** rather than guessing from file locations.

~~~bash
docker compose config --environment
docker compose config
~~~

`config --environment` shows the input values used for interpolation; `config` prints the merged and interpolated Compose model. **Both can expose sensitive data** if you put tokens/passwords in environment files. Only run them in authorized contexts and avoid posting raw output to chat, public CI logs, or support tickets.

### 3.2. `docker compose --env-file` Is a Project-Wide Flag

Suppose there are two sets of interpolation values:

~~~text
my-project/
├── compose.yaml
├── .env
└── env/
    ├── dev.env
    └── ci.env
~~~

Select the desired file with the flag **before the subcommand**:

~~~bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/ci.env config
~~~

The path of `--env-file` is resolved from the **current working directory where the command is run** in typical CLI usage, unlike service `env_file:` paths which are resolved relative to the Compose file.

If the file does not exist, Compose reports an error rather than silently creating one. You can pass **multiple** `--env-file` flags; files are processed in order and later files override duplicate names from earlier files (the shell can still take higher precedence):

~~~bash
docker compose --env-file ./env/dev.env --env-file ./env/ci.env config
~~~

**This changes the value source for building the Compose model**, and does not mean all variables from those two files are automatically passed into containers. To pass them into runtime, you still need `environment:`, service `env_file:`, or another suitable mechanism.

### 3.3. Shell Variables: Control Them to Avoid Environment Drift

With Bash/zsh, for example:

~~~bash
LOG_LEVEL=trace docker compose config --environment
~~~

With PowerShell:

~~~powershell
$env:LOG_LEVEL = 'trace'
docker compose config --environment
~~~

If you modified an environment variable in PowerShell, **restore the old value** after experimenting, rather than indiscriminately deleting variables belonging to your working profile. When using CI, the environment provided by the runner/project/step can also replace `.env` values, so record the actual source deployed.

### 3.4. `.env` Can Contain Variables Controlling Compose Itself

Some variables like `COMPOSE_PROJECT_NAME`, `COMPOSE_FILE`, or `COMPOSE_PROFILES` have meaning to the **Compose CLI**. They are not automatically application environment variables inside containers.

Example:

~~~dotenv
COMPOSE_PROJECT_NAME=shop-dev
IMAGE_TAG=1.2.3
~~~

Compose can use `COMPOSE_PROJECT_NAME` to name projects/networks/containers. If the terminal command includes `-p another-project`, project naming precedence rules determine the actual name. **Do not infer container configuration solely from `COMPOSE_*` values in `.env`.**

## 4. Service `env_file`: Passing Variables Into Containers

The `env_file:` key sits **under a service**, referencing one or more files containing `KEY=value` pairs that Compose reads to set up the container environment.

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./env/common.env
      - ./env/api.env
    command: ["sleep", "300"]
~~~

Here `api` receives variables from `common.env` and then `api.env`. Another service **does not automatically receive these variables** unless it references the files or declares a corresponding `environment`.

### 4.1. Order of `env_file` Entries

Suppose:

~~~dotenv
# env/common.env
LOG_LEVEL=info
FEATURE_SEARCH=false
REGION=ap-southeast
~~~

~~~dotenv
# env/api.env
LOG_LEVEL=debug
FEATURE_ORDERS=true
~~~

In `api`'s environment, `LOG_LEVEL=debug` because the **later-declared file** overrides same-named variables. `FEATURE_SEARCH` and `REGION` are still inherited from `common.env` if no other source overrides them.

This is the order **among service `env_file` entries**, not the order between the interpolation `.env` file and `env_file`.

### 4.2. `env_file` Paths Are Relative to the Compose File Location

Files:

~~~text
project/
├── deploy/
│   ├── compose.yaml
│   └── app.env
└── .env
~~~

If `deploy/compose.yaml` contains:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./app.env
~~~

then `./app.env` here refers to `deploy/app.env`. Do not assume it is relative to the current terminal directory. When mixing multiple Compose files, merge/override/include, or changing project directories, check each configuration's path rules and the output of `docker compose config`.

Compose may warn when using an **absolute path** in `env_file` because it makes the configuration less portable. In CI environments, choose clear relative paths and verify that the file is supplied to the job executing Compose.

### 4.3. `environment` Overrides `env_file`

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./api.env
    environment:
      LOG_LEVEL: warning
      REGION: "eu-west"
~~~

If `api.env` contains `LOG_LEVEL=debug` and `REGION=ap-southeast`, the container receives `LOG_LEVEL=warning` and `REGION=eu-west` because **`environment:` has higher priority than `env_file:`**.

This remains true when the value in `environment:` is an empty string or an expression configured as unset. A key in `environment` can discard a fallback value from `env_file`, so never assume that "if `environment` is empty, Compose will fall back to the value in `env_file`."

### 4.4. Map Syntax and List Syntax of `environment`

The two forms below are typically equivalent:

~~~yaml
environment:
  LOG_LEVEL: "debug"
  FEATURE_SEARCH: "true"
~~~

~~~yaml
environment:
  - LOG_LEVEL=debug
  - FEATURE_SEARCH=true
~~~

Quote boolean-like or numeric values when using a YAML mapping to avoid unexpected type conversion by the YAML parser. Environment values should be understood as **strings**, not boolean objects that the application receives directly. If the application needs boolean types, parse/validate at the application boundary.

### 4.5. Omitting a Value Is Also an Option With Specific Meaning

Example:

~~~yaml
environment:
  - LOG_LEVEL
~~~

Compose can take `LOG_LEVEL` from the command execution environment (and applicable resolution mechanisms) to pass into the container. If no value is found, the variable may remain **unset**, and this syntax does not necessarily emit a warning.

Compare with:

~~~yaml
environment:
  - LOG_LEVEL=${LOG_LEVEL}
~~~

In the second form, Compose performs **expression interpolation**. If the variable does not exist, it typically emits a warning and substitutes an empty string. Both still differ from `env_file:`: here `environment` has requested **passing the variable into the container**.

If a variable is required, use an explicit rule:

~~~yaml
environment:
  - "LOG_LEVEL=${LOG_LEVEL:?LOG_LEVEL is required}"
~~~

That way the configuration does not silently run with an empty value.

### 4.6. `env_file` Does Not Mean the File Is Mounted Into the Container

The `env_file:` key tells Compose to **read the file** and provide the variables to the process environment when creating the container. It **does not automatically bind-mount** `api.env` into the container's filesystem. If the application truly needs to read a configuration file, use `configs`, a volume mount, or an appropriately controlled file-provisioning method.

Similarly, an environment created at container startup does not automatically update when you edit the `env_file` on the host. You usually must **recreate the container** (via the appropriate Compose workflow) for the application to receive new variables; `docker restart` on the existing container does not reload new environment values from host files.

## 5. There Are Two Different Precedence Tables—Do Not Merge Them Into One

This is the most frequently confused part. Even for the same variable `LOG_LEVEL`, you must look at **which phase** it is used in.

### 5.1. Precedence When Interpolating the Compose Model

For a `LOG_LEVEL` variable appearing in `${LOG_LEVEL}` of Compose YAML, the typical source order is:

1. **Shell environment** of the `docker compose` process.
2. **Files specified via `--env-file`** if this flag is used; later files can override earlier ones.
3. **Default `.env` file** when `--env-file` is not used, per Compose/project file lookup logic.

If no variable exists and no default is set, Compose usually warns and interpolates an empty string. Running `docker compose config --environment` helps verify which sources are in effect.

Note: this is the **order for choosing interpolation values**; `env_file: ./service.env` does not naturally become an additional source sitting between the shell and `.env` for all YAML fields.

### 5.2. Precedence When Building the Container Environment

When the **same variable name** is specified via multiple mechanisms for a container, Docker Compose documentation specifies the order from highest to lowest:

| Level | Container variable value source | Example |
| --- | --- | --- |
| 1 | `docker compose run -e` for a container run with `run` | `run -e LOG_LEVEL=trace` |
| 2 | `environment` or `env_file` when **values are interpolated** from shell/`--env-file`/`.env` | `LOG_LEVEL: "${LOG_LEVEL}"` |
| 3 | Values declared directly in `environment` | `LOG_LEVEL: "warning"` |
| 4 | Values declared via `env_file` | `LOG_LEVEL=debug` in `service.env` |
| 5 | Dockerfile `ENV` of the image | `ENV LOG_LEVEL=info` |

This describes the **case of duplicate names across multiple sources**, not that a shell environment variable automatically enters the container just because it ranks high in the interpolation table. When both `environment` and `env_file` set the same key, `environment` still takes precedence, including empty/unset values. The table indicates that when an interpolated value is passed into a container **via Compose fields**, it can beat direct values from lower sources.

**Do not read this as "the shell always overrides `env_file`."** If the Compose file **has no corresponding reference or pass-through declaration**, and your shell has `LOG_LEVEL=trace` while the service only has `env_file: ./service.env` with `LOG_LEVEL=debug`, the container still receives the value from `service.env`.

### 5.3. Four Questions to Prevent Confusion

| Question | Answer |
| --- | --- |
| `.env` has `APP_PORT=9000`, Compose uses `ports: ["9000:8080"]` after interpolation. Does the container have `APP_PORT`? | **Not automatically**, unless you pass the variable into the container |
| `service.env` has `LOG_LEVEL=debug`, service uses `env_file: ./service.env`. Does the container have `LOG_LEVEL`? | **Yes**, unless overridden/unset |
| `service.env` has `IMAGE_TAG=3.21`, YAML uses `image: alpine:${IMAGE_TAG}`, with no other interpolation source. Does Compose take the tag from `service.env`? | **Not automatically** via the `env_file` key |
| `.env` has `LOG_LEVEL=debug`, YAML uses `environment: LOG_LEVEL: "${LOG_LEVEL}"`. Does the container have `LOG_LEVEL`? | **Yes**, because `environment` passed the interpolated value |

## 6. Self-Contained Lab: Seeing Exactly Which Layer a Variable Lives In

This lab uses the `alpine:3.21` image; no ports are published, no database is needed, and no secret information is used. Work in a separate directory you manage; **do not** use a real production `.env` file.

Create the structure:

~~~text
compose-env-lab/
├── compose.yaml
├── .env
├── service.env
└── ci.env
~~~

### 6.1. `.env` File Providing Only Interpolation Sources

Contents of `.env`:

~~~dotenv
IMAGE_TAG=3.21
LOG_LEVEL=from-dotenv
RUN_MODE=local
DOT_ONLY=not-forwarded
~~~

**Meaning:** Compose can use these four values when interpolating the model. However, the presence of `DOT_ONLY` in the file is not an instruction to pass `DOT_ONLY` into the container.

### 6.2. `service.env` File Specified by `env_file`

Contents of `service.env`:

~~~dotenv
LOG_LEVEL=from-service-env
FILE_ONLY=from-service-env
SHARED=from-service-env
~~~

This file is used during the **phase of building the service's environment**. `FILE_ONLY` does not appear in `.env`, yet it is still set inside the container because the service declares `env_file:`.

### 6.3. Compose File Both Interpolating and Supplying Variables

Contents of `compose.yaml`:

~~~yaml
services:
  inspector:
    image: "alpine:${IMAGE_TAG:-3.21}"
    env_file:
      - ./service.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      RUN_MODE: "${RUN_MODE:-development}"
      SHARED: "from-compose"
    command: ["sleep", "300"]
~~~

Here:

- `IMAGE_TAG` only determines the image tag; no field forwards it into the container environment.
- `LOG_LEVEL` is taken from the `.env` interpolation source and **explicitly passed** via `environment`, so that value overrides `LOG_LEVEL` from `service.env`.
- `RUN_MODE` is also explicitly passed via `environment`.
- `SHARED` is in `service.env` but overridden by `environment` with a direct value.
- `FILE_ONLY` enters the container from `env_file`.
- `DOT_ONLY` is not passed into the container; it is only defined in the interpolation file.

### 6.4. View Values Before Creating Containers

From the `compose-env-lab` directory:

~~~bash
docker compose -p compose-env-lab config --environment
docker compose -p compose-env-lab config
~~~

Assuming the shell **does not define conflicting values** and you are using the exact lab files, the configuration usually contains:

~~~yaml
services:
  inspector:
    image: alpine:3.21
    environment:
      FILE_ONLY: from-service-env
      LOG_LEVEL: from-dotenv
      RUN_MODE: local
      SHARED: from-compose
~~~

This is an **illustrative excerpt** of the output, not the complete configuration file generated by Compose. Depending on the version, Compose may display additional fields, defaults, paths, and other metadata. The `config` command usually resolves service env file contents as well to show the effective configuration; therefore, **do not print raw output into CI logs** if secrets are present.

`config --environment` may show `DOT_ONLY=not-forwarded` as a variable Compose knows about during interpolation. However, `DOT_ONLY` will **not exist in the container** because the Compose file does not reference it in `environment` or `env_file`.

### 6.5. Inspect Directly Inside the Container

Run one command at a time:

~~~bash
docker compose -p compose-env-lab run --rm inspector printenv LOG_LEVEL
docker compose -p compose-env-lab run --rm inspector printenv FILE_ONLY
docker compose -p compose-env-lab run --rm inspector printenv SHARED
docker compose -p compose-env-lab run --rm inspector printenv RUN_MODE
~~~

Expected output in order:

~~~text
from-dotenv
from-service-env
from-compose
local
~~~

Try a variable that only lives in `.env`:

~~~bash
docker compose -p compose-env-lab run --rm inspector printenv DOT_ONLY
~~~

This last command **is expected to return a non-zero exit code** and print nothing because `DOT_ONLY` is not provided to the container. This is a **successful knowledge verification result**, not a Compose bug to fix. If you see a value due to another environment, check the effective files, shell/CLI, and how the container was created.

### 6.6. Overriding From the Shell When Using Interpolated `environment`

In Bash/zsh:

~~~bash
LOG_LEVEL=from-shell docker compose -p compose-env-lab run --rm inspector printenv LOG_LEVEL
~~~

If no other source intervenes, the output is `from-shell`. It beats `.env` at the **interpolation layer**, and is then passed via `environment: LOG_LEVEL: ...` into the container. This is **not** because the container automatically "reads" the entire shell environment.

In PowerShell, you can do the equivalent by temporarily setting `$env:LOG_LEVEL` in the session, running `docker compose ...`, and **restoring the old value**. Do not blindly delete your workstation's environment variables just because they share a name with the lab.

### 6.7. Overriding With `docker compose run -e`

~~~bash
docker compose -p compose-env-lab run --rm -e LOG_LEVEL=from-run-cli inspector printenv LOG_LEVEL
~~~

Expected: `from-run-cli`. In this command, `-e` applies directly to the **container created by the `run` command**, overriding `environment`, `env_file`, or image `ENV` values of the same variable name.

Do not confuse `-e` on `docker compose run` with `--env-file` placed **before** `run`, and do not confuse it with environment variables in the shell running the Compose command. All of them can affect the result, but through different layers.

### 6.8. Replacing CLI `.env` With `ci.env`

Create `ci.env`:

~~~dotenv
IMAGE_TAG=3.21
LOG_LEVEL=from-ci-file
RUN_MODE=ci
DOT_ONLY=ci-not-forwarded
~~~

Try:

~~~bash
docker compose --env-file ./ci.env -p compose-env-lab config --environment
docker compose --env-file ./ci.env -p compose-env-lab run --rm inspector printenv LOG_LEVEL
docker compose --env-file ./ci.env -p compose-env-lab run --rm inspector printenv RUN_MODE
~~~

Expected if the shell does not override: `LOG_LEVEL=from-ci-file`, `RUN_MODE=ci`. The `service.env` file is still read because the Compose file **still has** `env_file: ./service.env`. Choosing `--env-file ./ci.env` does not replace the service `env_file`.

One very useful distinction: even after switching `--env-file`, `DOT_ONLY` still does not appear in the container, even though `ci.env` has `DOT_ONLY=ci-not-forwarded`.

### 6.9. Clean Up the Lab Without Affecting Other Data

The `docker compose run --rm` invocations in the examples create temporary containers and clean them up when each command finishes. If you ran `up` separately and containers belonging to the project remain, you can clean up:

~~~bash
docker compose -p compose-env-lab down
~~~

The lab requires no named volumes, databases, or published ports. Do not run `docker compose down -v` or `docker system prune` just to clean up an environment-variable experiment; they can affect other resources/data on the same Engine.

## 7. Environment Files Also Have Their Own Parsing and Interpolation Rules

A subtle trap: `env_file:` **is used to supply the container environment**, yet that does **not** mean file contents are sent **byte-for-byte** without parsing or interpolation. By default, the Docker Compose CLI parses `KEY=value` lines, handles quotes and comments, and **can interpolate** unquoted/double-quoted values inside a service env file.

Therefore, distinguish between:

- **Role of the file:** `service.env` is a container environment source because it is declared under `env_file:`.
- **How file values are parsed:** Compose can still process `${VAR}` expressions inside `service.env` when using the default format.
- **Raw format (if supported):** can preserve `$` signs and quotes as literal values, preventing Compose from reinterpreting them.

### 7.1. `KEY=VALUE` and Comment Rules

Example `format.env`:

~~~dotenv
# Comment line
LOG_LEVEL=debug
NAME="Example service"
MESSAGE='Hello, world'
COLOR=blue # inline comment
HASH_IN_VALUE=blue#still-part-of-value
EMPTY_VALUE=
~~~

Key points:

- Lines starting with `#` are comments.
- Blank lines are ignored.
- `KEY=value` can be used, and in some Compose syntaxes `KEY: value` is supported.
- For **unquoted** values, `#` starts an inline comment if preceded by whitespace; `blue#still-part-of-value` keeps `#` as part of the value.
- For **single-quoted** values, contents are treated literally with respect to interpolation.
- For **double-quoted** values, Compose supports certain escape sequences and interpolation.
- `EMPTY_VALUE=` sets an **empty string**; a line with only `KEY` and no `=` sign may indicate **unset**, which is not the same as an empty string.

Do not mechanically copy a `.env` file from another language's library (Node dotenv, Python dotenv, shell `source`) and assume Compose interprets every syntax/escape identically. Verify with `docker compose config` and a small test container.

### 7.2. `$` Signs in Service `env_file` Values

Suppose `service.env` contains:

~~~dotenv
APP_LABEL=${APP_NAME:-demo}
RAW_TEXT='${DO_NOT_EXPAND}'
~~~

With the default format, Compose can interpolate `APP_LABEL` using interpolation sources Compose knows about. Here `RAW_TEXT` uses single quotes, so it is read literally according to Compose quoting rules. The final result ends up in the container environment **supplied by the service `env_file`**, yet **the value** may have been preprocessed by Compose.

This frequently happens when passwords, connection strings, regexes, or JSON contain `$` signs and quotes. **Do not conclude that an `env_file` always contains literal text.**

### 7.3. `format: raw` for Values That Must Remain Unchanged

With Docker Compose **2.30.0 and later**, the `format: raw` attribute can be used to pass variable contents more literally, preventing Compose from attempting to interpolate values in the env file:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - path: ./raw-values.env
        format: raw
~~~

Example `raw-values.env` file:

~~~dotenv
PATTERN=^user${1,3}$
TEXT_WITH_DOLLAR=${NOT_A_COMPOSE_VARIABLE}
~~~

In supported environments, `format: raw` preserves `$`/quote characters in values instead of letting Compose interpolate them. This is a **formatting mechanism**, not a measure for encrypting/hiding secrets. If the CLI reports that `format` is unsupported, check `docker compose version` and version requirements; do not add new options to an older environment and ignore errors.

### 7.4. `required: false` for Optional Files

With Docker Compose **2.24.0 and later**, an `env_file` entry can be configured as optional:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - path: ./defaults.env
        required: true
      - path: ./local-overrides.env
        required: false
~~~

If `local-overrides.env` does not exist, Compose can skip this entry instead of reporting an error. `defaults.env` remains required. In older versions, this capability may not be supported; check your CLI version and corresponding documentation.

**Do not mark `required: false` for files containing critical production configuration values**, because doing so can allow the application to be created with missing values without early detection. If a variable is required, choose a clear contract and validate from Compose/the app.

### 7.5. Multiple `env_file` Entries and Empty Values

Suppose:

~~~dotenv
# base.env
LOG_LEVEL=info
OPTIONAL_FEATURE=true
~~~

~~~dotenv
# override.env
LOG_LEVEL=
~~~

Compose:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file:
      - ./base.env
      - ./override.env
~~~

According to declaration order, `override.env` overrides `LOG_LEVEL` with an **empty string**, rather than reverting to `info`. If the application needs a default, design a policy to distinguish missing/empty, or validate at startup. Avoid using override files without realizing they can erase the meaning of base values.

## 8. `docker compose --env-file` Is Not `docker run --env-file`

These two commands have **similar flag names but different targets**:

~~~bash
docker compose --env-file ./ci.env config
docker run --rm --env-file ./service.env alpine:3.21 env
~~~

- In the Compose command, `--env-file` is a **global option** supplying YAML model interpolation variables; no container is created by it.
- In the `docker run` command, `--env-file` passes variables from the file into the **container created by `docker run`**.
- In Compose, the equivalent for directly supplying the environment to a service container is the **service `env_file:` key** or `environment:`.

Another difference: `docker run --env-file` does not support the full Compose CLI-style interpolation mechanism for file contents. If a file contains `${VAR}`, **do not** assume `docker run` parses it like Compose. Test with dummy data before sharing a single file across both mechanisms.

### 8.1. Put Options in the Right Position

~~~text
docker compose [GLOBAL OPTIONS] COMMAND [COMMAND OPTIONS]
            --env-file file    run -e KEY=value ...

docker run [OPTIONS] IMAGE [COMMAND]
           --env-file file
~~~

Example:

~~~bash
docker compose --env-file ./ci.env run --rm -e LOG_LEVEL=temporary inspector printenv LOG_LEVEL
~~~

In this single command:

1. `./ci.env` loads variables for **Compose interpolation**.
2. Compose configures the `inspector` service, including `environment:` and `env_file: ./service.env`.
3. `-e LOG_LEVEL=temporary` on `run` overrides `LOG_LEVEL` **only for this run's container**.
4. `printenv` runs inside the container and reads the final value.

Note that `run --rm` does not automatically alter existing containers started by `docker compose up`. It creates a separate **task-runner** container; the `-e` flag in this command does not update the runtime configuration of previously running services.

### 8.2. Do Not Infer Function From Filename

Both examples below can be valid:

~~~yaml
services:
  app1:
    image: alpine:3.21
    env_file: .env
  app2:
    image: alpine:3.21
    env_file: ./app2.runtime.conf
~~~

With `app1`, the same `.env` file can **both** be automatically loaded by Compose for interpolation **and** be passed by `env_file: .env` as the container environment. With `app2`, a file does not need the `.env` extension to be used in `env_file`; its contents must follow the format Compose supports.

**There is no rule saying "name it `.env` for interpolation, name it `app.env` for passing variables."** Where the file is referenced determines its role.

## 9. Distinguishing Runtime Environment From Dockerfile `ARG`/`ENV`

In practice, Compose can also participate in **image building**, introducing a third layer: **build-time variables**.

### 9.1. `ARG` Does Not Automatically Enter the Runtime Environment

Illustrative Dockerfile:

~~~dockerfile
FROM alpine:3.21
ARG BUILD_FLAVOR=standard
RUN echo "Build flavor: ${BUILD_FLAVOR}" > /build-flavor.txt
ENV APP_MODE=production
CMD ["sh", "-c", "sleep 300"]
~~~

`BUILD_FLAVOR` is a build argument: it can be used during the build; it **does not automatically appear** in the container environment just because the Dockerfile declares `ARG`. Conversely, `APP_MODE` from `ENV` is preserved in the image configuration and can appear in the runtime container.

In a Compose file:

~~~yaml
services:
  app:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-standard}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
~~~

Both variables pass through the Compose interpolation layer, yet their destinations differ:

- `BUILD_FLAVOR` → `build.args` → Dockerfile `ARG` during build.
- `APP_MODE` → `environment` → container environment at runtime.

If the Dockerfile has `ENV APP_MODE=production`, then `environment: APP_MODE` from Compose can override it at runtime. Changing Compose's `APP_MODE` variable **does not automatically rebuild the image**, and changing a build arg does not automatically update an existing container's environment.

### 9.2. Do Not Use `ARG` or `ENV` to Pass Build Secrets

Build args and Dockerfile `ENV` are not designed as secure channels for tokens/passwords: values can appear in image metadata, layers, build history, provenance, logs, or cache depending on usage.

When needing access to a private package registry during the build stage, use **BuildKit secret mounts or SSH mounts** per documentation, with least privilege and short-lived credentials. For runtime secrets, consider Compose `secrets:` or a secret manager rather than putting them in a `.env` committed to Git.

## 10. Security: `.env`, `env_file`, and `environment` Are Not Secret Managers

A dangerous misconception is "just put passwords in `.env` and add it to `.gitignore` and it's safe." That only mitigates **one** leak vector into Git; it does not encrypt the file, restrict who can access Docker, prevent config logging, or help revoke tokens.

### 10.1. Where Environment Variables Can Be Exposed

In a Compose system, sensitive data can leak through:

- `.env`/`service.env` files on the host, backups, or CI artifacts.
- Output of `docker compose config` or `config --environment` when secret values are present.
- Container metadata accessible via `docker inspect` or the Docker Engine API to authorized users.
- Output of `printenv`, debug logs, or application exceptions/stack traces.
- Process environments, monitoring tools, and users with host/container administrative privileges.
- Dockerfile `ARG`/`ENV`, image metadata, or build cache/provenance if secrets are mishandled during builds.

**Do not put real secrets into this lesson's labs.** Values like `from-dotenv`, `from-service-env`, and `example` are dummy data, safe to print. When investigating real systems, identify variable names and config locations instead of printing values.

### 10.2. Compose `secrets` for Sensitive Content

A Compose pattern can provide secrets as files inside the container:

~~~yaml
services:
  api:
    image: example/api:1
    secrets:
      - api_token

secrets:
  api_token:
    file: ./private/api-token.txt
~~~

This is a **structural example**, not a standalone runnable configuration: the image and secret file must be supplied via separate processes. In many Compose Linux container environments, the secret is presented to the service at a path such as `/run/secrets/api_token`. The application must know how to **read the secret file**, rather than assuming an environment variable named `api_token` exists.

Compose's `secrets:` mechanism does not turn a standalone Docker Engine into a vault service with automatic encryption/rotation for every backend. You must still evaluate source file storage, access permissions, mount behavior, backups, rotation, auditing, and an infrastructure-appropriate secret provisioning system.

### 10.3. Avoid Secrets in Commands or Labels

Example to avoid:

~~~yaml
services:
  api:
    image: example/api:1
    command: ["sh", "-c", "start-api --token=${API_TOKEN}"]
~~~

A token placed in commands/configs can leak via logs, process arguments, or metadata. Similarly, putting tokens into `labels`, `image`, `build.args`, `ports`, or calling `docker compose config` to view values are all unsafe practices.

For non-sensitive variables, interpolating in `environment` is normal. For credentials, prefer secret files/secret managers or a credential-delivery mechanism with its own lifecycle according to the application's design.

### 10.4. `.gitignore` and `.env.example`

A reasonable project strategy:

~~~text
repo/
├── compose.yaml
├── .env.example         # Template, containing only keys and illustrative values
├── .gitignore
└── README.md             # Guide for creating environment-specific config files
~~~

Example `.env.example`:

~~~dotenv
IMAGE_TAG=1.0
APP_MODE=development
HOST_PORT=8080
# CREDENTIAL: provisioned via secret manager, do not fill into the template file
~~~

Real `.env` or `service.env` files with sensitive data should be managed by policy; `.gitignore` helps prevent accidental commits, yet **does not protect files already committed previously**, or files appearing in archives, backups, history, or CI logs. If a secret has been exposed, **revoke/rotate** the credential rather than simply deleting the line and committing.

## 11. Inspection Workflow: Where Is a Variable Getting Its Value?

Suppose a service reports:

~~~text
ConfigurationError: LOG_LEVEL is missing
~~~

Do not immediately add `LOG_LEVEL` to `.env` and assume the problem is solved. Identify the layer:

~~~mermaid
flowchart TD
    A["Container app missing/wrong variable"] --> B{"Does Compose YAML use an interpolation expression?"}
    B -->|Yes| C["config --environment: shell/.env/--env-file"]
    B -->|No| D["Check service environment/env_file"]
    C --> E{"Is variable passed via environment?"}
    E -->|No| D
    E -->|Yes| F["compose config: value after interpolation"]
    D --> G["env_file path/format/required/order"]
    G --> F
    F --> H{"Was container recreated with new config?"}
    H -->|No| I["Recreate the right service per workflow"]
    H -->|Yes| J["Does app read exact name, type, default, and timing?"]
    J --> K["Check app errors/logs without leaking secrets"]
~~~

### 11.1. Step One: Read Input Configuration Safely

~~~bash
docker compose version
docker compose -p compose-env-lab config --environment
docker compose -p compose-env-lab config
~~~

These commands use the lab project and hypothetical files from section 6. In a real project, output may contain secrets, so run only in a secure location; do not enable `set -x` or echo full output into public CI logs. When reporting errors, present only **key names** and config sources, without recording sensitive values.

Cross-check:

1. Is the variable present in the **interpolation source**?
2. Does Compose YAML **reference the variable where needed**?
3. Does the service have `environment`/`env_file` that actually supplies the variable to the container?
4. Is there a same-named key overriding it to an empty string or unset?
5. Is an incorrect `--env-file` or `env_file:` path being used?

### 11.2. Step Two: Determine Which Config the Current Container Uses

If the container is still running, `docker compose ps` and `docker inspect` can show the existing object, image, creation time, and configured environment. However, **reading the environment directly risks leaking secrets**.

In a **secret-free lab**, you can use:

~~~bash
docker compose -p compose-env-lab up -d
docker compose -p compose-env-lab exec inspector printenv LOG_LEVEL
docker compose -p compose-env-lab ps
~~~

Unlike `docker compose run --rm`: `up -d` creates a service container running the `sleep 300` command in the example, so it will exit automatically after 300 seconds. If you test later and `exec` reports the container is not running, check `docker compose ps -a` and reinitialize the lab properly; do not explain that away as an env error.

Editing `.env` or `service.env` **after a container has been created** does not automatically update the process environment of the running container. Use a recreate workflow:

~~~bash
docker compose -p compose-env-lab up -d --force-recreate inspector
~~~

Only perform this on the **lab project** after confirming it has no data volumes that must be preserved. In production, recreating can interrupt requests or stateful processes, so plan graceful shutdown, instance replacement, and appropriate health checks.

### 11.3. Step Three: The Application May Have Its Own Defaults or Config

Even when `LOG_LEVEL=debug` appears inside the container, the application may:

- Read a **different key name**, such as `APP_LOG_LEVEL`.
- Only read the environment **once at startup**, without updating when host files change.
- Have **defaults in code**, interpreting an empty variable differently from an unset variable.
- Read a `config.yaml` file or command flags that have **higher priority than the environment** under its own rules.
- Parse `true`, `false`, numbers, durations, or URLs with the wrong type.
- Transform values through a shell/entrypoint script before starting the application.

Compose only determines the supplied environment. **Configuration precedence inside the application** must be read from the application's own framework/software documentation, not inferred from Docker Compose precedence tables.

## 12. Common Errors and Real Causes

| Symptom | Common cause | How to verify |
| --- | --- | --- |
| Variable in `.env`, yet `printenv` does not see it | `.env` is only for interpolation, not passed to container | Check `environment`/`env_file`, try the lab |
| Using `env_file: ./app.env`, yet `image: app:${TAG}` gets empty tag | `app.env` is not automatically a YAML-wide interpolation source | Put `TAG` in `.env`/`--env-file` or shell |
| Edited `.env`, yet image tag does not change | Shell sets `TAG` and overrides it | `docker compose config --environment` |
| Compose says `The ... variable is not set` | Interpolation expression lacks a source | Choose default/required or supply appropriate source |
| Variable from `service.env` replaced with empty string | `environment` declares same key as empty/unset | `docker compose config` (hide values if sensitive) |
| `env_file` reports file not found | Path relative to Compose YAML location or file not copied | Check project structure and Compose config |
| `docker compose --env-file ./ci.env` does not affect container vars | YAML did not pass that interpolated variable via `environment` | Check service environment, lab 6 |
| Container still reads old value after editing file | Only restarted old process/container without recreating config | `docker compose ps`, recreate the right service |
| `${HOME}` substituted with host path | Compose interpolated before container shell executed | Use `$$HOME` if expansion inside container is needed |
| Password containing `$` gets altered | Compose parsed/interpolated env file value | Avoid env secrets; if literal needed see `format: raw` |
| `docker run --env-file` gives different result from Compose | Parsing rules are not identical | Test each CLI separately, do not share assumptions |
| One service has variable, another does not | `env_file`/`environment` are **per-service** attributes | Check the target service's configuration block |
| Image `ENV` differs from container value | Overridden by `environment`, `env_file`, or `run -e` | Check sources in precedence order |
| CI differs from laptop despite same Compose file | Shell vars, `--env-file`, CWD/project directory differ | Record command, version, config source |
| `environment: FLAG: true` has unexpected type | Unquoted YAML boolean | Use `"true"` to preserve string meaning |
| Build ARG is right, yet runtime app lacks it | `ARG` is build-time, does not automatically enter environment | Supply runtime via `environment` or intentional `ENV` |
| App reports missing variable though `printenv` shows it | App reads different name, has own config priority, or parse error | Logs, app docs, startup command |

## 13. Designing Configurations for Dev, Test, and Production

For a multi-environment project, you can use **one base Compose file** and controlled environment-specific interpolation sources. Illustrative structure:

~~~text
project/
├── compose.yaml
├── .env.example
├── config/
│   ├── dev.compose.env
│   ├── test.compose.env
│   ├── prod.compose.env
│   ├── app.defaults.env
│   └── app.dev.env
└── private/
    └── (secrets provisioned separately, not committed)
~~~

Guidelines:

| Value type | Appropriate source | Example |
| --- | --- | --- |
| Selecting image digest/tag | CI shell or Compose `--env-file` | `IMAGE_REF` |
| Selecting host port/lab data path | Compose `--env-file` or `.env` | `WEB_PORT`, `LOCAL_DATA_DIR` |
| Non-sensitive app configuration | Service `environment` or `env_file` | `LOG_LEVEL`, `FEATURE_X` |
| Non-sensitive build defaults | Dockerfile `ARG`/`ENV` per purpose | `BUILD_TARGET`, `APP_MODE` |
| API tokens, DB passwords, private keys | Secret store/Compose `secrets` with proper permissions | `/run/secrets/...` |
| Network/ports/resources policies | Compose YAML, reviews, and policies | `networks`, `ports`, CPU/memory |

### 13.1. Dev and CI Environment Example

A Compose file might declare:

~~~yaml
services:
  app:
    image: "example/app:${IMAGE_TAG:?IMAGE_TAG must be set}"
    env_file:
      - ./config/app.defaults.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Running dev:

~~~bash
docker compose --env-file ./config/dev.compose.env config
~~~

Running CI:

~~~bash
docker compose --env-file ./config/test.compose.env config
~~~

This is a **configuration example**, with no guarantee that `example/app` has a real image or that the files exist. In real CI, use digest-verified images where appropriate; focus on controlling variable/secret sources, Compose version, and `config` output when checking for drift.

### 13.2. Checking Configuration Before Deploying

A workflow might include:

1. Identify the **Docker Compose version** expected to support the fields in use.
2. Select the appropriate `--env-file` for the job and ensure **paths** are correct.
3. Verify the shell/CI has no unintended variables **overriding** the target environment.
4. Run `docker compose config -q` or `docker compose config --quiet` to validate structure without printing all values (if supported by the CLI version).
5. Validate required variables with `:?` and application startup logic.
6. Supply only needed variables to the right services, rather than copying every system's env file.
7. Provision secrets through a separate channel; never print tokens into logs or Compose config.
8. Deploy following review policies, healthchecks, smoke tests, and rollback if needed.

**Important:** `docker compose config -q` verifies the ability to construct the Compose configuration, not the application, network, data, or access permissions. Being able to execute YAML **does not mean** the production configuration is secure.

## 14. Practice Exercises and Review Questions

### Exercise A — Prove `.env` Does Not Automatically Pass Into Containers

Using the lab in section 6:

1. Create the exact `.env`, `service.env`, and `compose.yaml` using **dummy** values.
2. Run `docker compose config --environment` and note `DOT_ONLY` in the interpolation source.
3. Run `docker compose run --rm inspector printenv DOT_ONLY`.
4. Explain why the last command does not print `not-forwarded` even though that value is in `.env`.
5. Add `environment: DOT_ONLY: "${DOT_ONLY}"` to the service; predict the change inside the container and verify.
6. Remove the added declaration to return to the original lab state.

**Must answer:** How does adding a variable to `.env` differ from declaring a variable in `environment:`?

### Exercise B — Analyze Precedence Order for `LOG_LEVEL`

Keep these values:

~~~text
.env:          LOG_LEVEL=from-dotenv
service.env:   LOG_LEVEL=from-service-env
compose.yaml:  LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Predict:

1. Running `docker compose run --rm inspector printenv LOG_LEVEL` with no shell override.
2. With Bash, setting `LOG_LEVEL=from-shell` for just the Compose command and running again.
3. Running `docker compose run --rm -e LOG_LEVEL=from-run-cli inspector printenv LOG_LEVEL`.
4. Removing `LOG_LEVEL` from `environment` while keeping it in `service.env`: does a shell value still automatically override the service `env_file` now?
5. Keeping `environment: LOG_LEVEL: ""`: what does the container receive when `service.env` still has `LOG_LEVEL=from-service-env`?

Explain each result using the **two separate precedence tables**, rather than one combined ordering list.

### Exercise C — Distinguish Compose `--env-file` From Service `env_file`

1. Use `docker compose --env-file ./ci.env config --environment`; observe `RUN_MODE`.
2. Keep `env_file: ./service.env`, then run `docker compose --env-file ./ci.env run --rm inspector printenv FILE_ONLY`.
3. Why is `FILE_ONLY` still `from-service-env` when Compose is using `ci.env`?
4. Create another file `service.override.env` containing only `FILE_ONLY=from-override`; append it to the **end of the `env_file` list** and verify the result.
5. Swap the order of the two `env_file` entries; predict the new result.
6. Compare with `docker run --rm --env-file ./service.env alpine:3.21 printenv FILE_ONLY`.

**Note:** With `docker run`, syntax and parsing/interpolating complex values differ from Compose. This exercise uses only simple key/value lines to clearly compare purposes.

### Exercise D — Empty Variable Syntax and Required Values

Suppose:

~~~text
API_URL is unset
MODE is set but empty
~~~

Predict the results:

| Expression | Needs explanation |
| --- | --- |
| `${MODE:-development}` | Why is the default used? |
| `${MODE-development}` | Why is the default not used? |
| `${API_URL:?API_URL is required}` | Does Compose succeed in building the model? |
| `${API_URL:-http://api:8080}` | When can a default mask a configuration error? |
| `$$HOME` in Compose `command` | When does the container shell expand HOME? |

Write one `environment` example and one `image` example with appropriate required/default rules. Do not use real passwords in any demo file.

### Exercise E — Debugging When Configuration Does Not Update

Suppose a developer edits `service.env`:

~~~dotenv
LOG_LEVEL=debug
~~~

yet the application still logs at `info`. Build a workflow:

1. Check if `environment` overrides `LOG_LEVEL`.
2. Verify the exact `env_file` referenced and its relative path.
3. Verify the Compose model with `docker compose config` in a **secret-free** environment.
4. Determine whether the container was recreated, or only `docker restart` was run on the old container.
5. If the container received `debug` yet the app still logs `info`, what should you check in the entrypoint/application?

**Must answer:** Does editing an environment file on the host change variables already assigned to a running process?

### Exercise F — Choosing a Security Approach

A development team proposes three ways to provide a database password:

~~~yaml
# Option A: direct value in Compose YAML (not recommended)
environment:
  DB_PASSWORD: "real-password-goes-here"
~~~

~~~yaml
# Option B: read from .env via environment (still an environment secret)
environment:
  DB_PASSWORD: "${DB_PASSWORD}"
~~~

~~~yaml
# Option C: provided via Compose secret file (requires application support)
secrets:
  - db_password
~~~

The three snippets are **alternative options**, not a complete Compose file. Analyze:

- What risks remain with Option B even if `.env` is in `.gitignore`?
- Why does Option C not automatically create a `DB_PASSWORD` environment variable?
- How must the secret source file and Docker Engine permissions be controlled?
- If a real password was placed in logs/Git, why is revocation and rotation necessary?
- Why is `ARG DB_PASSWORD` in a Dockerfile not a safe way to fix runtime secret delivery?

### Exercise G — Reviewing Dev/Test/Prod Configurations

A pipeline deploys three environments using the same `compose.yaml` file. Propose conventions:

1. From which source should image versions/digests come?
2. From which source should app feature flags come?
3. Who has permission to override variables in the shell/CI runner?
4. How can missing critical variables be caught with `:?`?
5. How can configuration be verified without printing passwords/tokens?
6. When changing the `--env-file` file, what must be done so services receive the new runtime values?
7. How can the risk of a production `.env` being accidentally used for dev be reduced?

Propose a review workflow, create a `.env.example` template, and document which values are allowed into Git.

## 15. Decision Checklist: Which Mechanism to Use

| Need | Mechanism to consider | Keep in mind |
| --- | --- | --- |
| Change image tag between dev/CI | `.env` or `docker compose --env-file` + `image: ${TAG}` | Does not automatically pass TAG into container |
| Change host port per environment | Compose interpolation layer | Do not accidentally publish sensitive services to LAN |
| Pass `LOG_LEVEL` to application | `environment:` or service `env_file:` | Place on the right service, check precedence |
| Have dozens of non-sensitive runtime variables | Service `env_file:` | Manage paths, order, ownership |
| Override one variable for a task run | `docker compose run -e` | Only applies to that `run` command's container |
| Declare build target | `build.args` + Dockerfile `ARG` | Not automatically a runtime env |
| Default value inside image | Dockerfile `ENV` | Can be overridden by Compose |
| Config file read directly by application | Configs/volume or appropriate file mount | `env_file` does not mount the file into the container |
| Runtime tokens/passwords/private keys | Compose `secrets` or secret manager | Do not treat `.env` as a secret manager |
| Values with `$`/quotes needing literal preservation | Proper quoting or `env_file format: raw` if supported | Check Compose version |
| Optional local configuration file | `env_file required: false` if supported | Do not use for vital production configs |
| Variable required before creating container | `${VAR:?message}` and app validation | Fail fast instead of empty default |

### Decision Flowchart

~~~mermaid
flowchart TD
    A["What do you need the variable for?"] --> B{"Change image/port/path in Compose?"}
    B -->|Yes| C["Use interpolation source: shell, .env, --env-file"]
    B -->|No| D{"Does app need to read variable at runtime?"}
    D -->|Yes| E{"Contains secret?"}
    E -->|Yes| F["Prefer secret manager / Compose secrets"]
    E -->|No| G["environment or service env_file"]
    D -->|No| H{"Used during build?"}
    H -->|Yes| I["build.args / Dockerfile ARG; BuildKit secrets if sensitive"]
    H -->|No| J["Re-examine variable scope; is it needed?"]
    C --> K["docker compose config --environment"]
    G --> L["compose config + runtime test"]
    F --> M["Control secret files, permissions, and rotation"]
~~~

## 16. Summary: Two Layers, Two Goals, Two Ways to Inspect

| Comparison | `.env` used for interpolation | `env_file:` supplying variables to container |
| --- | --- | --- |
| Where is it declared? | Default file or Compose CLI `--env-file` flag | **Service** field in Compose YAML |
| Who consumes it directly? | Compose CLI when building the model | Compose when configuring container environment |
| Affects `image`/`ports`/`paths`? | Yes, when YAML references variables | Not automatically, unless file is also a separate interpolation source |
| Do variables automatically appear in container? | **No** | **Yes**, per parsing and override rules |
| Overridden by shell? | Yes, in interpolation precedence | Not automatically without reference/pass-through |
| Can there be multiple files? | Yes, multiple `--env-file` flags | Yes, `env_file` list on service |
| How to inspect results | `docker compose config --environment`/`config` | `config` and authorized runtime tests |
| Should it contain secrets? | Not recommended | Not recommended if a better secret mechanism is available |

**Key takeaway:** `.env` **provides values for Compose to build configuration**, whereas `env_file:` **provides variables for the process inside the container**. If Compose YAML uses `environment: LOG_LEVEL: "${LOG_LEVEL}"`, the two mechanisms can be **deliberately connected**. Otherwise, they are independent. When troubleshooting, look for the variable in the right layer, right path, right precedence order, and right container lifecycle.

### References

- [Docker: Variable interpolation in Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker: Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker: Environment variables precedence in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker: Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/)
- [Compose Specification: Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Compose Specification: env_file and environment](https://docs.docker.com/reference/compose-file/container-spec/#env_file)
- [Docker CLI: docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker CLI: docker run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker: Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Dockerfile reference: ARG and ENV](https://docs.docker.com/reference/dockerfile/)
