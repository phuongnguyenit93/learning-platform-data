# Variable Interpolation and Validating Merged Configuration with `compose config`

## Context and Objectives

An application often runs across multiple environments such as developer machines, testing, staging, and production. Environments can differ in image tags, published ports, database hostnames, project names, or configuration paths. Copying multiple nearly identical Compose files easily causes configuration drift and makes it hard to know the exact model being deployed.

Docker Compose supports **variable interpolation** to substitute values in a Compose file from environment variables or env files. Compose also provides **docker compose config** to read input files, interpolate variables, merge override files, and display the final configuration model in normalized form.

Distinguish three operations:

- **Variable interpolation** determines which values are placed into the Compose model before deployment.
- **Configuration merging** combines a base Compose file with override files in order.
- **`compose config`** lets you view and validate the resolved model without creating or starting containers.

This lesson belongs to the **Running Multi-Container Applications with Docker Compose** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle.

After this lesson, learners will be able to:

- Distinguish a `.env` file used for interpolation from `env_file` used to inject environment variables into containers.
- Understand precedence across shell environment, env files, and default values.
- Use required, default, and alternate-value expressions in Compose.
- Distinguish an unset variable from a variable set to an empty string.
- Escape dollar signs to defer variable expansion to the shell inside the container.
- Merge multiple Compose files using the `-f` option.
- Explain why Compose interpolates each file before merging.
- Use `docker compose config` to inspect the merged model and catch configuration errors.
- Inspect interpolation environments safely without leaking secrets.
- Distinguish configuration validation from verifying that the application runs correctly at runtime.

## What Is Variable Interpolation in Compose?

Compose can substitute variable expressions in values inside a Compose file before creating containers. Example:

    services:
      api:
        image: example/api:${IMAGE_TAG}

If the environment has `IMAGE_TAG=1.4.2`, Compose builds a model with image `example/api:1.4.2`. If the variable is unset and has no default value, Compose typically displays a warning and substitutes an empty string.

Interpolation lets you maintain one shared Compose structure while varying values per environment. Instead of editing YAML directly, operators provide the appropriate variables when running commands.

### Where Do Variables Come From?

Primary interpolation sources include:

1. Environment variables in the shell invoking the Compose command.
2. Env files specified with `--env-file`.
3. The default `.env` file Compose looks for in the project directory when `--env-file` is not specified.

Variables already set in the shell take precedence over corresponding values in env files. When multiple `--env-file` flags are provided, later files can override values from earlier ones; shell variables still take precedence over those files.

Example `.env` file:

    IMAGE_TAG=1.0
    APP_ENV=development

In the shell:

    export IMAGE_TAG=1.1

Run:

    docker compose config

`IMAGE_TAG` comes from the shell as `1.1`, while `APP_ENV` can come from `.env` as `development` if no matching shell variable exists.

You can select a different env file:

    docker compose --env-file .env.staging config

Or stack multiple files:

    docker compose \
      --env-file .env \
      --env-file .env.staging \
      config

Values in a later file override values in an earlier file. This is useful when a base file holds shared defaults and an environment-specific file overrides only what differs.

### `.env` Does Not Automatically Become the Container's Environment

This is a common misconception. The default `.env` file primarily supplies values for Compose to interpolate the model. Having a variable in `.env` does not mean it automatically appears inside every container's environment.

To pass values into a container, declare them explicitly in the service:

    services:
      api:
        image: example/api:${IMAGE_TAG}
        environment:
          APP_ENV: ${APP_ENV:-development}

Or declare `env_file` at the service level:

    services:
      api:
        image: example/api
        env_file:
          - ./config/api.env

The two features serve different purposes:

| Setting | Purpose |
|---|---|
| Project-level `.env` file | Supplies variables for Compose interpolation |
| `--env-file` on Compose CLI | Selects files supplying variables for interpolation |
| Service `environment` | Sets environment variables inside the container |
| Service `env_file` | Loads variables from files into the container's environment |

The same file can be used for both purposes if declared accordingly, but never assume one mechanism automatically replaces the other.

### Precedence Order When Building a Container's Environment

Compose interpolation precedence and container-environment precedence are two distinct rulesets. When multiple sources set the same variable inside a container, you can remember this general precedence order from highest to lowest:

1. Values passed directly with `-e` on `docker compose run`.
2. Values set via `environment` or `env_file` after interpolation from the shell or Compose env sources.
3. Values declared in service `environment`.
4. Values read from service `env_file`.
5. `ENV` values baked into the image.

Within a single service, `environment` takes precedence over `env_file`, even when the value in `environment` is an empty string. When multiple files are listed in `env_file`, later files override matching names from earlier files. You can use either short syntax or long syntax for `env_file`; on supporting Compose versions, long syntax also controls attributes such as `required` and `format`.

Example:

    services:
      api:
        image: example/api
        env_file:
          - ./config/common.env
          - ./config/staging.env
        environment:
          APP_ENV: staging

In this example, `staging.env` can override variables from `common.env`; `APP_ENV` declared in `environment` further takes precedence over matching values from those files. Final environment values can also be overridden by `docker compose run -e` when running a one-off command for the service.

Do not use this ordering to infer the interpolation source of `image` or `ports`. Expressions in the Compose model are resolved before Compose constructs the container environment.

## Variable Expression Syntax

Compose supports expressions resembling shell parameter expansion across a defined set of syntaxes. Common forms include:

| Syntax | Behavior |
|---|---|
| `${VAR}` | Substitute value of `VAR`; if unset, Compose warns and uses an empty string |
| `${VAR:-default}` | Use `default` if `VAR` is unset or empty |
| `${VAR-default}` | Use `default` if `VAR` is unset; if set to empty, keep empty string |
| `${VAR:?message}` | Fail with error if `VAR` is unset or empty |
| `${VAR?message}` | Fail with error if `VAR` is unset; an empty string is accepted |
| `${VAR:+replacement}` | Use `replacement` if `VAR` is set and non-empty; otherwise empty string |
| `${VAR+replacement}` | Use `replacement` if `VAR` is set, even if empty |

The colon makes a key difference: forms with a colon check both unset and empty state, whereas forms without a colon check only whether the variable is set.

### Default Values with `:-` and `-`

Use the colon form when both unset and empty variables should fall back to a default:

    services:
      api:
        environment:
          APP_ENV: ${APP_ENV:-development}

If `APP_ENV` does not exist or is set to an empty string, the resulting value is `development`.

Use the non-colon form when only an unset variable should receive the default:

    services:
      api:
        environment:
          APP_ENV: ${APP_ENV-development}

If `APP_ENV` exists but is empty, Compose preserves the empty string. This is useful when an empty string carries specific meaning in configuration.

### Requiring Variables

For essential details such as an image tag or registry name, use required expressions:

    services:
      api:
        image: ${REGISTRY:?REGISTRY must be set}/team/api:${IMAGE_TAG:?IMAGE_TAG is required}

If `REGISTRY` or `IMAGE_TAG` is unset or empty, Compose halts resolution and prints the error message. This is a fail-fast guard against accidentally generating incomplete configuration.

The non-colon form:

    ${DB_HOST?DB_HOST must be set}

only requires the variable to be set. If `DB_HOST` is set to an empty string, the expression still accepts that value.

### Conditional Substitution with `+` and `:+`

You can use a plus sign to select a value when a variable is set:

    services:
      api:
        environment:
          DEBUG_LABEL: ${DEBUG:+debug-enabled}

If `DEBUG` is set and non-empty, the result is `debug-enabled`. If `DEBUG` is unset or empty, the result is an empty string.

`${DEBUG+debug-enabled}` requires only that `DEBUG` exists, even with an empty value.

These expressions are useful for labels or optional flags. For critical configuration, use required expressions with clear error messages.

## Env File Rules and Quoted Values

Env files follow their own syntax, which differs somewhat from YAML. Example:

    IMAGE_TAG=1.4.2
    APP_ENV=staging
    API_LABEL="public api"
    LITERAL_VALUE='${NOT_EXPANDED}'
    EMPTY_VALUE=

Notable rules:

- Unquoted or double-quoted values can undergo variable interpolation.
- Single-quoted values are treated literally without interpolation.
- Surrounding quotes are stripped during parsing.
- Comments can follow whitespace per env file rules; a `#` embedded directly inside a value can be treated as part of the value.
- Variables can reference earlier variables per Compose's parsing order and rules.
- An empty entry such as `EMPTY_VALUE=` defines a variable that is set with no content.

Example:

    BASE_DOMAIN=example.internal
    API_HOST=api.${BASE_DOMAIN}
    RAW_TEMPLATE='${RUNTIME_VALUE}'

`API_HOST` can interpolate to `api.example.internal`. `RAW_TEMPLATE` preserves the literal expression because it is enclosed in single quotes.

When an env file contains spaces, special characters, or quotes, inspect the result using `compose config`. Never guess parsed output simply by looking at a line of text.

### Multiple Env Files

Example:

    # .env
    APP_ENV=development
    IMAGE_TAG=dev
    LOG_LEVEL=debug

    # .env.production
    APP_ENV=production
    IMAGE_TAG=2.8.0

Command:

    docker compose --env-file .env --env-file .env.production config

uses values from `.env.production` for duplicate names, while `LOG_LEVEL` can still come from the earlier file. If the shell has exported `APP_ENV`, the shell value still wins.

Multiple env files help reuse shared configuration, but the exact order should be codified in CI/CD scripts so results do not depend on an operator's memory.

## Escaping Dollar Signs and Distinguishing Interpolation Timing

Compose interpolates variable expressions when reading the model. Sometimes an application or shell inside the container needs the literal expression so it can expand it later.

Use two dollar signs to escape Compose interpolation:

    services:
      worker:
        image: alpine:3.20
        command: sh -c 'echo "$$HOSTNAME"'

Compose turns `$$` into a single literal dollar sign in the command. The shell inside the container receives `$HOSTNAME` and expands the variable when the container runs.

If you write a single dollar sign:

    command: sh -c 'echo "$HOSTNAME"'

Compose may attempt to interpolate `HOSTNAME` before the container shell ever runs. If the variable is absent from Compose's environment, it may be replaced with an empty string along with a warning.

### Preserving Templates for Applications

Suppose an application renders a config file from a template and needs runtime variables preserved:

    services:
      api:
        image: example/api
        command: sh -c 'envsubst < /templates/app.conf > /run/app.conf && exec /app/server'

If a template is embedded into Compose as a YAML value containing variables, escape dollar signs wherever Compose reads the model. That way, variables reach the process inside the container instead of being substituted prematurely by Compose.

Identify clearly which stage each variable belongs to:

- Variables in the shell invoking `docker compose`.
- Variables used to interpolate the Compose model.
- Environment variables of the container.
- Variables expanded at runtime by a shell or application inside the container.

Many configuration bugs stem from confusing these stages.

## Interpolation Applies to Values, Not Automatically to All Keys

Compose interpolates values in the YAML model. Do not assume key names are also substituted.

For example, with `labels`, if you want to interpolate a label name, use list syntax:

    services:
      api:
        labels:
          - "${LABEL_PREFIX:-com.example}.role=api"

Mapping key syntax with a variable may not interpolate as expected:

    services:
      api:
        labels:
          ${LABEL_PREFIX}.role: api

When key interpolation is needed, use list syntax per Compose documentation, then verify the final model with `compose config`.

## Merging Multiple Compose Files

### Base File and Override File

A project can use a base file:

    # compose.yaml
    services:
      api:
        image: example/api:${IMAGE_TAG:-latest}
        environment:
          APP_ENV: ${APP_ENV:-development}
        ports:
          - "8080:8080"

And a production file:

    # compose.prod.yaml
    services:
      api:
        environment:
          APP_ENV: production
          LOG_LEVEL: info
        ports:
          - "127.0.0.1:8080:8080"

Run with both files:

    docker compose \
      -f compose.yaml \
      -f compose.prod.yaml \
      config

Compose merges the models in file order. Later files can supplement or override settings from earlier files per Compose's merge rules.

For scalars such as `image` or an `environment` key's value, the override replaces the base value. For mappings, keys are combined and matching keys follow merge rules. For sequences such as `ports` or `volumes`, combination rules depend on the property type; never assume every list is completely replaced. Check `config` output to confirm.

### Interpolation Happens Before Merging

Compose interpolates each file independently before merging them. Consequently, a variable used in the base file cannot be defined by a key in an override file and expected to resolve after merging.

For instance, if `compose.yaml` contains:

    services:
      api:
        image: example/api:${IMAGE_TAG}

and `compose.prod.yaml` declares a service environment variable or extension of the same name, that does not supply `IMAGE_TAG` for interpolation. `IMAGE_TAG` must come from the shell or env source Compose uses during interpolation.

This is why environment variables should be managed in dedicated env sources rather than relying on an override file to populate expressions inside another file.

### File Order Matters

The following commands can yield different models:

    docker compose -f compose.yaml -f compose.prod.yaml config

    docker compose -f compose.prod.yaml -f compose.yaml config

Changing merge order can alter final values. Encode the exact file order in deployment scripts and use the identical command in testing workflows.

### Paths in Override Files

When merging multiple files, relative paths are resolved according to the command's project/base Compose file rules—typically based on the first base Compose file; do not assume each override changes the path base directory. For complex project layouts, inspect absolute paths in `config` output and use `--project-directory` when the project root must be specified explicitly.

## Using `docker compose config`

### Basic Command

Run:

    docker compose config

This reads the Compose files, applies variable interpolation, merges files in order, normalizes the structure, and outputs the resulting model. The output typically displays all defaults and resolved settings in full.

This command does not create containers, start services, or prove the application can reach the database or serve requests. It validates the Compose model prior to deployment.

### Validating Without Printing Full Output

You can validate syntax and receive only an exit code:

    docker compose config --quiet

Or:

    docker compose config -q

If valid, the command exits cleanly. If syntax is invalid, a required variable is missing, or the model is malformed, it exits with an error.

This is ideal in CI when you want the pipeline to fail on invalid config without dumping the full resolved model into logs.

### Inspecting Variables Used for Interpolation

Run:

    docker compose config --environment

This prints the environment variables Compose uses during interpolation. It helps diagnose why `IMAGE_TAG` or `APP_ENV` resolved unexpectedly.

However, if the environment holds sensitive variables, the output can expose their values. Never send raw output to public CI logs, tickets, or chats. Inspect only non-sensitive names and values, or redact before saving.

### Skipping Interpolation to View Raw Expressions

You can use:

    docker compose config --no-interpolate

This flag leaves variable expressions intact in the output model, useful for examining Compose structure prior to substitution. It does not reflect the effective configuration after interpolation.

Other flags such as `--no-env-resolution` or `--no-path-resolution` can also help when inspecting a model without resolving certain env sources or paths. Exact availability depends on your Docker Compose version; check `docker compose config --help` in your environment.

### JSON Output

You can output JSON:

    docker compose config --format json

JSON suits automated checks, policy scripts, or processing with `jq`. Example:

    docker compose config --format json | jq '.services | keys'

This extracts the list of service names after merging. Do not send JSON output containing secrets to unprotected log stores.

### Viewing Services, Images, and Volumes

Targeted output flags aid model inspection:

    docker compose config --services
    docker compose config --images
    docker compose config --volumes

These flags list the services, images, and volumes recognized by Compose. They are useful when pipelines verify that an expected service or image is present in the final model.

### Validating Environment-Specific Overrides

Example staging workflow:

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config -q

Then inspect the resolved model when troubleshooting:

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config

Use the exact same file set, ordering, and env source for validation and `up`. Validating one model while deploying with another command invalidates the check.

## Comparing `config`, `config --environment`, and Runtime Commands

| Command | Purpose | Starts Containers? |
|---|---|---|
| `docker compose config` | Display model after interpolation and merge | No |
| `docker compose config -q` | Validate configuration without printing full model | No |
| `docker compose config --environment` | Show variable sources used for interpolation | No |
| `docker compose config --no-interpolate` | Display model without substituting variable expressions | No |
| `docker compose up -d` | Create or update containers and start services | Yes |
| `docker compose ps` | View status of project containers | Creates no new services |
| `docker compose logs` | View service logs | No |
| `docker compose exec` | Run a command in a running container | Interacts with existing runtime |

A valid configuration does not prove that images exist, registries are reachable, secrets are readable, ports are free, or applications are healthy. Runtime verification must follow `config`.

## Checking Values After Interpolation

### Complete Project Example

`.env` file:

    REGISTRY=registry.example.com
    IMAGE_TAG=2.4.1
    APP_ENV=staging
    API_PORT=8080
    DB_HOST=database

`compose.yaml` file:

    services:
      api:
        image: ${REGISTRY:?registry is required}/team/api:${IMAGE_TAG:?image tag is required}
        environment:
          APP_ENV: ${APP_ENV:-development}
          DB_HOST: ${DB_HOST:?database host is required}
        ports:
          - "127.0.0.1:${API_PORT:-8080}:8080"
        depends_on:
          - database

      database:
        image: postgres:16
        environment:
          POSTGRES_DB: appdb

Validate:

    docker compose config -q
    docker compose config

The resulting model should use image `registry.example.com/team/api:2.4.1`, `APP_ENV` as `staging`, `DB_HOST` as `database`, and host port `8080` bound to loopback.

`.env` only supplies variables for interpolation. `DB_HOST` and `APP_ENV` appear inside the container because they are declared in the service's `environment`. Without those declarations, putting variables in `.env` alone would not pass them into the container.

### Testing a Missing Required Variable

Remove `IMAGE_TAG` from the env source and run:

    docker compose config -q

Compose must fail due to the required `IMAGE_TAG` expression. Pipelines can use this non-zero exit code to stop prior to deployment.

### Testing Empty Values

Set:

    IMAGE_TAG=

If Compose uses:

    image: example/api:${IMAGE_TAG:-latest}

the result is `example/api:latest`.

If it uses:

    image: example/api:${IMAGE_TAG-latest}

the empty string is preserved because the variable is set. This can produce an invalid reference. Choose the operator matching the intended variable semantics.

## Protecting Sensitive Data When Inspecting Config

`docker compose config` output can contain interpolated environment values. If the Compose model includes:

    services:
      api:
        environment:
          DB_PASSWORD: ${DB_PASSWORD}

then `config` output can expose the actual password. Therefore:

- Do not save full `config` output in public CI logs.
- Do not attach output containing secrets to unauthorized tickets or chats.
- Use `config -q` when you only need to validate structure.
- Prefer supplying secrets via files or secret mechanisms instead of environment variables where supported by the application and platform.
- Redact sensitive values before storing inspection artifacts.
- Restrict read permissions on `.env`, `env_file`, and configuration outputs.
- Never commit env files containing real credentials to source control.

`config --environment` can also expose sensitive variables in the Compose environment. Use it only when diagnosing issues and control where output is displayed.

Variable interpolation is a configuration feature, not an encryption or secret management mechanism. Use storage and delivery processes suited to your platform for secrets.

## Integrating into CI/CD

A pipeline can validate configuration before building or deploying:

    docker compose \
      --env-file .env.ci \
      -f compose.yaml \
      -f compose.ci.yaml \
      config -q

If it succeeds, the pipeline proceeds to build/test steps. Before deployment, run with the target file set and env source:

    docker compose \
      --env-file .env.production \
      -f compose.yaml \
      -f compose.production.yaml \
      config -q

    docker compose \
      --env-file .env.production \
      -f compose.yaml \
      -f compose.production.yaml \
      up -d

Ensure that:

1. Compose files and file order are under version control.
2. Per-environment env values come from a secret/config store.
3. Required variables use fail-fast expressions.
4. CI validates config with the exact command used to deploy.
5. Output containing secrets is never written to unprotected logs or artifacts.
6. The Docker Compose version is pinned or compatibility-checked.
7. Post-deploy, the pipeline verifies service status and health endpoints.

Store deployment commands in scripts so individuals do not run inconsistent `-f` or `--env-file` orderings.

## Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Warning about unset variable | Typo in variable name or env source not loaded | Check shell, `.env`, and `--env-file` |
| Image reference has an empty tag | Variable unset with no default | Use default or required operator |
| Shell value differs from `.env` | Shell takes precedence over env files | Check exports and `config --environment` |
| Variable in `.env` missing inside container | Not declared in service `environment` or `env_file` | Add `environment` or `env_file` on the target service |
| Service env file not found | Wrong relative path or missing file | Check project path and `env_file` |
| Override does not change expected value | `-f` order or merge rules differ from expectation | Inspect `docker compose config` |
| Variable in override does not affect base file | Compose interpolates each file before merging | Put variable in shell or shared env source |
| Container shell receives empty string | Compose interpolated variable too early | Escape with `$$` |
| Label key not interpolated | Interpolation applies to values | Use list syntax for `labels` |
| Config valid yet service fails to run | Runtime error in image, secret, port, or dependency | Continue checking `pull`, `up`, `logs`, `ps`, and health |
| Config output leaks password | Environment contains secret and output was saved | Use `-q` or redaction; restrict logs |

### Step-by-Step Diagnostic Order

1. Confirm the right project directory and Compose files are selected.
2. Check whether the variable exists in the shell or intended env source.
3. Use `config --environment` to inspect variable sources while avoiding printing secrets.
4. Use `config --no-interpolate` to inspect raw expressions.
5. Use `config -q` to verify the model is valid.
6. Use `config` to inspect interpolated and merged values in a protected environment.
7. If multiple files exist, verify `-f` order and paths.
8. Once config passes, verify images, secrets, networks, and runtime status.

## Comprehensive Hands-On Lab

The goal is to reuse one Compose file for development and staging, verify interpolated variables, and inspect the merged configuration without launching containers.

### Step 1: Create the Base Compose File

Create `compose.yaml`:

    services:
      api:
        image: ${REGISTRY:-docker.io}/example/api:${IMAGE_TAG:?IMAGE_TAG is required}
        environment:
          APP_ENV: ${APP_ENV:-development}
          LOG_LEVEL: ${LOG_LEVEL:-debug}
        ports:
          - "127.0.0.1:${API_PORT:-8080}:8080"

      worker:
        image: ${REGISTRY:-docker.io}/example/worker:${IMAGE_TAG:?IMAGE_TAG is required}
        environment:
          APP_ENV: ${APP_ENV:-development}

### Step 2: Create the Staging Override File

Create `compose.staging.yaml`:

    services:
      api:
        environment:
          APP_ENV: staging
          LOG_LEVEL: info

      worker:
        environment:
          APP_ENV: staging

### Step 3: Create the Staging Env File

Create `.env.staging`:

    REGISTRY=registry.example.com
    IMAGE_TAG=2.4.1
    APP_ENV=staging
    API_PORT=8180
    LOG_LEVEL=warning

Do not put real credentials into lab files. If a secret is needed, use dummy values and a separate secret mechanism.

### Step 4: Inspect Variables Used for Interpolation

    docker compose --env-file .env.staging config --environment

Observe `REGISTRY`, `IMAGE_TAG`, `APP_ENV`, `API_PORT`, and `LOG_LEVEL`. If the shell exports any of the same names, shell values take precedence over the file.

### Step 5: Inspect the Merged Model

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config

Confirm:

- `api` and `worker` images use `registry.example.com`.
- Image tag is `2.4.1`.
- Service `APP_ENV` is `staging`.
- Final `LOG_LEVEL` is `info` per the staging override.
- `api` host port is `8180` and bound to loopback.

### Step 6: Validate Without Printing the Model

    docker compose \
      --env-file .env.staging \
      -f compose.yaml \
      -f compose.staging.yaml \
      config -q

Success indicates the Compose model is valid. It does not prove the images exist or that services can start.

### Step 7: Test a Missing Required Variable

Create another env file omitting `IMAGE_TAG` and run `config -q`. Compose must report an error due to the required expression. Note the error message and restore the env file afterward.

### Step 8: Test Dollar Escaping

Add a lab service:

    services:
      shell-lab:
        image: alpine:3.20
        command: sh -c 'echo "$$HOSTNAME"'

Use `config` to inspect the command after interpolation. Compose should preserve a single dollar sign so the shell inside the container expands `HOSTNAME` at runtime.

### Step 9: Clean Up the Lab

This lab uses only `config`, so no containers were created. Remove lab files when no longer needed, keeping the base Compose file if continuing to subsequent lessons.

## Key Takeaways

Compose interpolates variables when reading each Compose file. Variable sources include the shell environment, files specified with `--env-file`, or the default `.env`. Shell variables take precedence over env files; later env files can override earlier ones. `.env` handles interpolation, whereas `environment` and `env_file` inside a service determine which variables enter the container.

Use `:-` for defaults covering both unset and empty variables; use `-` when defaulting only unset variables. Use `:?` or `?` to enforce required variables. Escape with `$$` when the shell inside the container must receive a literal dollar sign for runtime expansion. Interpolation applies primarily to values and does not automatically substitute YAML keys.

When multiple `-f` files are passed, Compose interpolates each file independently before merging them in order. `docker compose config` prints the resolved, normalized model; `config -q` validates without printing everything. `config --environment` helps diagnose variable sources but can expose sensitive values. A valid configuration does not guarantee services will run cleanly, so always follow up by checking images, secrets, networks, logs, and workload health.
