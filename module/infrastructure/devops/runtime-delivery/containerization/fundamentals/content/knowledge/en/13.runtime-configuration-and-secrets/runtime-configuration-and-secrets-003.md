# Distinguishing Container Env Files from Env Files Used for Interpolation

Both Docker and Docker Compose can read files containing environment variable name-and-value pairs. However, these files can serve two different stages. One file is used to **pass environment variables into the process inside a container**; another file is used to **interpolate variables into the Compose configuration before the container is created**. These two purposes are frequently confused because both have similar names and both use KEY=value syntax.

With the Docker CLI, the `--env-file` option of `docker run` reads variables and injects them into the container's environment. With Docker Compose, a service's `env_file` attribute also passes variables into the container. Meanwhile, the default `.env` file or a file specified by `docker compose --env-file` primarily supplies values so Compose can substitute expressions such as `APP_PORT` or `IMAGE_TAG` in the Compose file. Only values interpolated into a service's `environment` or `env_file` attribute become container environment variables that way.

Distinguishing these two stages helps avoid configuration mistakes like assuming that putting `DATABASE_URL` in `.env` automatically makes the application see that variable, or thinking that a service's `env_file` automatically determines the image tag and port mapping. This content belongs to the **Runtime Configuration and Sensitive Information Management** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging, running, and securing containers, and managing configuration, storage, networking, resources, and the deployment lifecycle.

## 1. Two Stages of Environment Variable Processing

When deploying with Compose, the workflow can be pictured as two stages:

1. **Configuration interpolation:** Compose reads the YAML file, takes values from the shell environment and env sources for interpolation, and replaces expressions like `APP_PORT` in the configuration.
2. **Container environment creation:** After the Compose model is processed, Compose creates the container and injects the variables declared via `environment`, `env_file`, or other sources into the container's environment configuration.

Diagram:

~~~mermaid
flowchart TD
    A[Shell environment] --> I[Compose interpolation]
    B[.env or docker compose --env-file] --> I
    C[compose.yaml with variable expressions] --> I
    I --> M[Interpolated Compose model]
    D[service env_file] --> E[Service environment]
    F[service environment] --> E
    M --> E
    E --> G[Container process environment]
~~~

`.env` or `--env-file` in the first stage provides values for Compose to build the model. The service's `env_file` in the second stage supplies variables to the container. A value from the interpolation file enters the container only if Compose YAML passes it into the `environment` attribute, or if it is passed via the service's `env_file`.

### 1.1. Quick Distinction Example

Suppose the project directory has two files:

**.env**

~~~dotenv
IMAGE_TAG=1.8.2
APP_PORT=8088
LOG_LEVEL=info
~~~

**runtime.env**

~~~dotenv
DATABASE_HOST=db.internal
DATABASE_NAME=orders
FEATURE_REPORTS=true
~~~

Compose file:

~~~yaml
services:
  app:
    image: "example/orders:${IMAGE_TAG}"
    ports:
      - "${APP_PORT}:8080"
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: ${LOG_LEVEL}
~~~

Result:

- `IMAGE_TAG` is used to build the image name Compose requests.
- `APP_PORT` is used to build the port mapping.
- `DATABASE_HOST`, `DATABASE_NAME`, and `FEATURE_REPORTS` are injected into the container's environment via the service `env_file`.
- `LOG_LEVEL` is interpolated from `.env` and then injected into the container's environment via `environment`.

If you remove the `environment` entry for `LOG_LEVEL`, the `LOG_LEVEL` variable in `.env` does not automatically appear inside the container. If you remove the service `env_file`, the `DATABASE_*` variables in `runtime.env` are also not passed into the container. This is the most important distinction.

## 2. Env Files Used for Interpolation in Docker Compose

Compose supports a default `.env` file and the `--env-file` option to provide values for Compose file interpolation. This file usually resides in the project directory or is explicitly specified in the run command.

Example `.env` file:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=1.8.2
PUBLIC_PORT=8088
WORKER_COUNT=3
~~~

Compose file:

~~~yaml
services:
  app:
    image: "${APP_IMAGE}:${IMAGE_TAG}"
    ports:
      - "${PUBLIC_PORT}:8080"
    deploy:
      replicas: ${WORKER_COUNT}
~~~

Compose reads values in `.env` to interpolate expressions in the YAML. This `.env` file is not a list of variables automatically added to the container. If the application needs to read `PUBLIC_PORT` or `WORKER_COUNT` in its process, you must declare them explicitly in `environment` or the service `env_file`.

### 2.1. Default .env File

When running Compose, the default `.env` file is located according to project directory rules and how Compose is invoked. For simple projects, the file usually sits next to `compose.yaml`:

~~~text
orders/
├── compose.yaml
├── .env
├── runtime.env
└── src/
~~~

Run:

~~~bash
docker compose up -d
~~~

Compose reads `.env` to interpolate variables referenced in the model. When a project has multiple Compose files, changes working directory, or uses `-f` or `--project-directory`, the default file location can cause confusion. For reproducible automated deployments, explicitly specify the project directory and env file when needed, then verify the rendered model with the `config` command.

### 2.2. Selecting an Interpolation File with --env-file

The `--env-file` option on the `docker compose` command specifies the file containing variables used for interpolation:

~~~bash
docker compose --env-file ./config/staging.env up -d
~~~

Example `staging.env`:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=staging-2026.12
PUBLIC_PORT=18088
~~~

This command selects `staging.env` as the value source for Compose interpolation. It is not equivalent to declaring `env_file` inside a service. If you want variables from `staging.env` to enter the container, you must pass them into the service `environment` or service `env_file` by design.

Multiple `--env-file` flags can be specified in supported Compose versions; files are read in order and values in later files can override earlier files. Shell environment variables still take high precedence during interpolation according to Compose rules. Check the documentation for your deployed Compose version when using multiple files.

### 2.3. Checking Interpolated Values

The following command displays the environment variables Compose uses for interpolation:

~~~bash
docker compose --env-file ./config/staging.env config --environment
~~~

The `config` command renders the Compose model after interpolation:

~~~bash
docker compose --env-file ./config/staging.env config
~~~

Output may contain sensitive configuration values if the Compose file interpolates secrets into properties or exposes environment values. Do not send `config` logs to public places or store them as unprotected artifacts.

## 3. Env Files Passing Variables into Containers

There are two common ways to pass environment variables into a container using a file.

### 3.1. Docker CLI: docker run --env-file

The `docker run` command supports `--env-file`:

~~~bash
docker run --rm --env-file ./runtime.env example/orders:1.8.2
~~~

`KEY=value` pairs in `runtime.env` are placed into the container's environment. The program inside can read them via the language's environment API, such as `os.environ` in Python, `process.env` in Node.js, or `System.getenv` in Java.

Example:

~~~dotenv
DATABASE_HOST=db.internal
DATABASE_NAME=orders
LOG_LEVEL=info
~~~

This file affects the container's environment because it is passed directly to `docker run`. It is not used to interpolate image names, port mappings, or expressions in a Compose file.

You can pass an additional variable or override a value using the `-e` option:

~~~bash
docker run --rm --env-file ./runtime.env -e LOG_LEVEL=debug example/orders:1.8.2
~~~

The value passed directly with `-e` applies to the corresponding variable for that run. There is no need to modify the shared env file just to test a temporary configuration.

### 3.2. Docker Compose: Service env_file

In Compose, a service's `env_file` attribute passes variables from a file into the container's environment:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    env_file:
      - ./runtime.env
~~~

The `runtime.env` file is read when Compose creates the environment for the `app` service. Variables in the file are provided to the process inside the container. They do not automatically substitute expressions in other Compose YAML properties like `image`, `ports`, or `volumes`.

A list of multiple files can be used:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    env_file:
      - ./runtime-common.env
      - ./runtime-staging.env
~~~

When multiple files share the same variable name, values from files read later can override earlier values in declaration order. Confirm Compose rules and version when using advanced `env_file` options.

### 3.3. Explicitly Passing Variables with environment

The `environment` attribute directly declares environment variables for the container:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    environment:
      LOG_LEVEL: info
      FEATURE_REPORTS: "true"
      HTTP_TIMEOUT_SECONDS: "15"
~~~

Values declared in `environment` enter the container's environment. Mapping or list syntax can be used:

~~~yaml
services:
  app:
    environment:
      - LOG_LEVEL=info
      - HTTP_TIMEOUT_SECONDS=15
~~~

When interpolation is needed, `environment` can receive values from interpolation sources:

~~~yaml
services:
  app:
    environment:
      LOG_LEVEL: ${LOG_LEVEL:-info}
      HTTP_TIMEOUT_SECONDS: ${HTTP_TIMEOUT_SECONDS:-15}
~~~

In this case, Compose retrieves `LOG_LEVEL` and `HTTP_TIMEOUT_SECONDS` from the shell environment or interpolation source and passes the result into the container. The difference lies in the fact that the `environment` attribute is an explicit bridge from Compose configuration into the container.

## 4. Comparing Mechanisms and Usage Locations

| Mechanism | Tool/Location | Primary Purpose | Automatically Enters Container? |
|---|---|---|---|
| Default `.env` | Docker Compose project | Supplies Compose interpolation values | No |
| `docker compose --env-file` | Compose CLI option | Selects variable file for interpolation | No |
| Service `env_file` | `compose.yaml` under service | Injects variables in file into container | Yes |
| Service `environment` | `compose.yaml` under service | Declares or interpolates variables and passes into container | Yes |
| `docker run --env-file` | Docker CLI option | Injects variables from file into container | Yes |
| `docker run -e` | Docker CLI option | Injects or overrides a single variable for container | Yes |

A single file can be used for multiple purposes if declared in multiple places, but you should not infer its effect from its filename. Its effect comes from the specific option or attribute to which the file is attached.

## 5. Interpolation Rules in Compose

Compose supports variable expressions in YAML files. Common syntax:

| Syntax | Behavior |
|---|---|
| `${VAR}` | Uses `VAR` value; if unset, Compose may warn and substitute an empty string |
| `${VAR:-default}` | Uses `default` if `VAR` is unset or has an empty value |
| `${VAR-default}` | Uses `default` if `VAR` is unset; empty value is preserved |
| `${VAR:?message}` | Raises an error if `VAR` is unset or empty |
| `${VAR?message}` | Raises an error if `VAR` is unset |
| `${VAR:+replacement}` | Uses `replacement` if `VAR` is set and non-empty |
| `${VAR+replacement}` | Uses `replacement` if `VAR` is set, including empty value |

Example:

~~~yaml
services:
  app:
    image: "example/orders:${IMAGE_TAG:-dev}"
    ports:
      - "${PUBLIC_PORT:-8080}:8080"
    environment:
      DATABASE_HOST: ${DATABASE_HOST:?DATABASE_HOST is required}
~~~

`IMAGE_TAG` defaults to `dev`; `PUBLIC_PORT` defaults to `8080`; `DATABASE_HOST` is required. Using required-value syntax helps configuration fail early rather than creating a container with hard-to-diagnose empty values.

### 5.1. Difference Between Empty Value and Unset Variable

The two expressions `VAR:-default` and `VAR-default` are not identical:

- The colon before the hyphen checks both when the variable is unset and when it has an empty value.
- Without the colon, the default value is used only when the variable is unset.

For example, if `LOG_LEVEL` is set to an empty string:

~~~yaml
environment:
  LOG_LEVEL_A: ${LOG_LEVEL:-info}
  LOG_LEVEL_B: ${LOG_LEVEL-info}
~~~

`LOG_LEVEL_A` receives `info`, whereas `LOG_LEVEL_B` keeps the empty string. This difference is useful when an empty string is a meaningful configuration value.

### 5.2. Escaping the Dollar Sign

If you need to preserve a dollar expression for a shell or process inside the container to evaluate later, use two dollar signs:

~~~yaml
services:
  app:
    command: ["sh", "-c", "echo $${RUNTIME_VALUE}"]
~~~

Compose does not interpolate expressions escaped this way; a single dollar sign is kept in the output value for the shell to process at runtime. Pay attention to shell form versus exec form of commands, as they determine whether a shell executes.

## 6. Env File Format

Env files typically consist of `KEY=value` lines:

~~~dotenv
DATABASE_HOST=db
DATABASE_PORT=5432
DATABASE_NAME=orders
LOG_LEVEL=info
~~~

Use clear variable names, avoid unnecessary whitespace, and add comments for variables with special units or conventions.

### 6.1. Values with Spaces or Special Characters

In Compose `.env` files, quotes can be used to wrap values containing spaces or characters needing protection:

~~~dotenv
APP_DISPLAY_NAME="Orders API"
WELCOME_MESSAGE='Hello from the orders service'
~~~

Rules for handling quotes, comments, escaping, and interpolation depend on the env file type and parser mode. Compose `.env` files and files used by the Docker CLI should not be assumed to share identical rules in every respect. Use simple `KEY=value` formatting when broad compatibility is needed, and check the parser of the exact tool in use.

### 6.2. Env Files Are Not Shell Scripts

Env files should not contain shell commands such as:

~~~bash
export DATABASE_HOST=db
DATABASE_HOST=$(discover-db)
source ./other-file
~~~

This is shell syntax, not a portable env format. Docker and Compose read files using their own parsers; they do not execute the file as a shell script. Prepare values beforehand via the deployment system or a controlled script, then provide a `KEY=value` file.

### 6.3. Service Env Files and Interpolation Variables Have Different Parsers

Depending on version, Compose can support advanced attributes for `env_file`, such as a `raw` format to pass values nearly verbatim without interpolating file content by standard rules. Other attributes like `required` are also available only in newer Compose versions.

If using version-specific features, verify the Docker Compose versions in CI and production. For projects needing compatibility across environments, prefer basic syntax or explicitly pin the Compose version.

## 7. Value Precedence Order

Two groups of precedence need to be kept separate: precedence when Compose interpolates YAML, and precedence when constructing the container environment.

### 7.1. Precedence for Interpolation

Values from the shell environment of the process running Compose usually take higher precedence than `.env` or files selected with `--env-file`. Therefore, a variable present in the shell can override the value you expect from a file.

Example:

~~~bash
export IMAGE_TAG=local-test
docker compose --env-file ./config/staging.env config
~~~

If `staging.env` sets `IMAGE_TAG=staging-2026.12`, the `IMAGE_TAG` variable already exported in the shell can be used by Compose before reading the file value. As a result, the image tag may end up as `local-test`.

In CI, control variables pre-exported on runners. When interpolation results are unexpected, check the shell environment alongside the selected file rather than only opening `.env`.

### 7.2. Precedence for Container Environment

In Compose, directly declared `environment` values can override identically named values coming from the service's `env_file`. Values interpolated into `environment` are also evaluated based on the resolved Compose values. With the one-off `docker compose run` command, the `-e` option can override variables for that run.

Example:

~~~yaml
services:
  app:
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: debug
~~~

If `runtime.env` contains `LOG_LEVEL=info`, the container receives `LOG_LEVEL=debug` because explicitly declared `environment` takes higher precedence than the service's `env_file`.

With Docker CLI:

~~~bash
docker run --rm --env-file ./runtime.env -e LOG_LEVEL=debug example/orders:1.8.2
~~~

The value passed with `-e` is used for the container's `LOG_LEVEL` variable in this run.

### 7.3. Do Not Mix the Two Precedence Tables

A file may participate in interpolation or pass variables into a container depending on how it is declared. Interpolation precedence is not the same as precedence when Compose constructs the container environment. When debugging, first identify which stage has the wrong variable:

- If `image`, `ports`, or volume paths are wrong, check interpolation.
- If the process inside the container does not see the variable, check `environment` and service `env_file`.
- If the value inside the container differs from the env file, check `environment`, `env_file`, and runtime override variables.

## 8. Complete Example for a Staging Environment

Project structure:

~~~text
orders/
├── compose.yaml
├── .env
├── env/
│   ├── staging.compose.env
│   └── staging.runtime.env
└── app/
~~~

Env file for interpolation:

~~~dotenv
APP_IMAGE=registry.example.com/team/orders
IMAGE_TAG=staging-2026.12
PUBLIC_PORT=18088
LOG_LEVEL=info
~~~

Env file passed into container:

~~~dotenv
DATABASE_HOST=orders-db.internal
DATABASE_PORT=5432
DATABASE_NAME=orders_staging
FEATURE_REPORTS=true
~~~

Compose file:

~~~yaml
services:
  app:
    image: "${APP_IMAGE}:${IMAGE_TAG}"
    ports:
      - "${PUBLIC_PORT:-8080}:8080"
    env_file:
      - ./env/staging.runtime.env
    environment:
      LOG_LEVEL: ${LOG_LEVEL:-info}
      APP_ENV: staging
    restart: unless-stopped
~~~

Run:

~~~bash
docker compose --env-file ./env/staging.compose.env up -d
~~~

In this configuration:

- `APP_IMAGE` and `IMAGE_TAG` determine the image pulled or run.
- `PUBLIC_PORT` determines the host port mapped to container port 8080.
- `DATABASE_HOST`, `DATABASE_PORT`, `DATABASE_NAME`, and `FEATURE_REPORTS` are passed via the service `env_file`.
- `LOG_LEVEL` is interpolated and then passed into the container via `environment`.
- `APP_ENV` is declared directly in Compose and enters the container.

If you want the application to also read `PUBLIC_PORT`, you must add that variable to `environment` or the runtime env file. If you want to change the image tag without modifying the Compose file, update the interpolation file or shell variable according to your deployment workflow.

## 9. Complete Example with Docker CLI

Without Compose, the Docker CLI can pass variables from a file using `--env-file`:

~~~text
orders-cli/
├── runtime.env
└── app/
~~~

`runtime.env`:

~~~dotenv
APP_ENV=production
LOG_LEVEL=warn
DATABASE_HOST=orders-db.internal
DATABASE_PORT=5432
~~~

Run the container:

~~~bash
docker run -d --name orders --env-file ./runtime.env -p 8080:8080 example/orders:1.8.2
~~~

In this command, `runtime.env` passes variables to the container. The Docker CLI does not use that file to substitute the image tag or port mapping within the command itself. If you want to select an image tag dynamically, the shell or deployment script must prepare the value and construct the appropriate command; that is a separate step from `--env-file`.

## 10. Verifying Variables at the Right Stage

When debugging, do not look only at the contents of the env file. Verify both the interpolated Compose model and the actual container environment.

### 10.1. Viewing Variables Used for Interpolation

~~~bash
docker compose --env-file ./env/staging.compose.env config --environment
~~~

This command helps confirm which variables Compose sees in the interpolation environment. Output may contain sensitive values and must be protected.

### 10.2. Viewing Compose Configuration After Interpolation

~~~bash
docker compose --env-file ./env/staging.compose.env config
~~~

Check that `image`, `ports`, `volumes`, and `environment` properties were substituted properly. Note that the `config` command shows the configuration model, not proof that a running container was created with those exact values.

### 10.3. Viewing the Environment Inside the Container

You can view variables of a running container:

~~~bash
docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' orders
~~~

Or run a command inside the container:

~~~bash
docker exec orders printenv
~~~

Not every image includes `printenv` or a shell. If using a minimal image, use `docker inspect` or a safe diagnostic endpoint on the application. Avoid printing the entire environment into public logs as it may contain passwords, tokens, or connection strings.

### 10.4. Checking Values Actually Used by the Application

The container may receive the right variables while the application still uses defaults because:

- Variable names have typos or wrong casing.
- The framework expects a different prefix or naming structure.
- The application reads another config file and gives that file precedence.
- Values have the wrong type, e.g., the string `"false"` is treated by code as truthy.
- The process was not restarted after configuration changed.

Have a health check or diagnostic endpoint that displays only non-sensitive configuration such as `APP_ENV` and `LOG_LEVEL`. Do not create an endpoint that returns all environment variables.

## 11. Security Management for Env Files

Env files are convenient for configuration, but they are not secret vaults. Values passed into a container can usually be viewed via container metadata by anyone with access to the Docker API or daemon. Environment variables can also leak via logs, crash dumps, diagnostic endpoints, or child processes.

Principles to apply:

- Do not commit files containing real passwords, API tokens, private keys, or connection strings to Git.
- Place runtime env files outside the build context if the Dockerfile does not need them.
- Use `.dockerignore` to prevent accidentally sending env files into the context and image.
- Restrict file read permissions on the host to the deployment account.
- Use a secret manager or platform secrets mechanism for sensitive data.
- Do not print the entire environment into CI logs or application logs.
- Do not pass secrets via build `ARG` or write them into image `ENV`.
- Rotate credentials if an env file is exposed.

### 11.1. Distinguishing Configuration and Secrets

Values like `APP_ENV`, `LOG_LEVEL`, worker count, or port are typically non-sensitive configuration. Database passwords, API tokens, private keys, and proxy credentials are secrets.

Compose secrets can mount secret contents as files inside the container as supported by the runtime:

~~~yaml
services:
  app:
    image: example/orders:1.8.2
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Inside the container, the secret is usually provided at a path under `/run/secrets` named after the secret. The application must be configured to read that file. Secret protection in local Compose depends on the secret source and host permissions; do not assume it has the same encryption and governance model as a secret manager or Docker Swarm secrets.

### 11.2. Do Not Put Runtime Env Files in the Image

The Dockerfile should not `COPY` `runtime.env` or `.env` containing deployment configuration into the image. The image should be reusable across multiple environments; configuration is provided at runtime.

You can add ignore rules:

~~~text
.env
.env.*
runtime.env
env/*.runtime.env
secrets/
*.pem
*.key
~~~

Use only patterns matching your project structure. If the build genuinely needs a sample file without secrets, keep a separate template file like `.env.example` and never use it to store production values.

## 12. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container does not see variables in `.env` | `.env` is only serving interpolation | Add variables to `environment` or service `env_file` |
| Image tag does not change despite editing `runtime.env` | Service `env_file` is not used for image interpolation | Update interpolation file or shell environment |
| Port mapping is empty or wrong | Interpolation variable not provided or overridden by shell | Check `config --environment` and shell values |
| Service does not receive variables from `env_file` | Relative path wrong or file not declared for service | Check Compose file and project directory |
| Container value differs from env file | `environment` or runtime override has higher precedence | Check all container configuration sources |
| Env file has `export` but variables do not appear | Env parser does not run file as a shell script | Use `KEY=value` lines |
| Values with spaces are truncated or altered | Wrong parser quoting rules used | Check syntax and tool version |
| CI and local machine interpolate differently | Runner shell has identically named variables | Inspect environment of the Compose process |
| Secret appears in inspect or logs | Secret passed as environment variable or printed | Switch to secret mount/secret manager and restrict logs |

## 13. Workflow for Organizing Env Files

A project can use this organization:

~~~text
orders/
├── compose.yaml
├── .env.example
├── env/
│   ├── development.compose.env
│   ├── staging.compose.env
│   ├── development.runtime.env
│   └── staging.runtime.env
├── secrets/
└── .dockerignore
~~~

Conventions:

- Files suffixed with `compose.env` hold values for interpolation such as image tag, port, and replica count.
- Files suffixed with `runtime.env` hold variables the application needs when the container runs.
- `.env.example` contains only variable names and non-sensitive sample values.
- `secrets` files are managed outside Git and outside the build context.
- Filenames and paths are explicitly declared in commands or the Compose file.

The filename suffixes are project conventions, not special names Docker recognizes automatically. Their effect is still determined by where `--env-file`, `env_file`, or `environment` is declared.

### 13.1. Running per Environment

Development:

~~~bash
docker compose --env-file ./env/development.compose.env up -d
~~~

Staging:

~~~bash
docker compose --env-file ./env/staging.compose.env up -d
~~~

Each Compose env file selects the image tag, port, or interpolation parameters matching the environment. The corresponding runtime file is declared in the service `env_file` or provided through a separate secret/config mechanism.

Do not place values for every environment into a single file and rely on operators remembering to override the right variables. Separating sources by purpose reduces the mistake of mixing up staging and production.

## 14. Pre-Deployment Checklist

- Identified which file serves interpolation and which file passes variables into the container.
- Interpolation file is specified via default `.env` or `docker compose --env-file`.
- Runtime file is declared via service `env_file`, `environment`, or `docker run --env-file`.
- Not assuming `.env` automatically appears inside the container.
- Checked shell values that might override the interpolation file.
- Checked `environment` entries that might override the service `env_file`.
- Required expressions use error-reporting syntax when critical values are missing.
- Relative env file paths are resolved from the right working/project directory.
- Env files use `KEY=value` syntax rather than shell script syntax.
- Runtime files are not COPYed into the image.
- Secrets are managed via appropriate mechanisms and never printed in logs.
- Verified the model with `docker compose config` and inspected containers with `docker inspect`.
- Values used by the application have been verified through safe testing.

## 15. Concluding Principles

Remember to distinguish **variable sources for Compose config interpolation** from **variable sources passed into the container environment**. The default `.env` file and `docker compose --env-file` serve the stage where Compose builds the model; service `env_file`, service `environment`, and `docker run --env-file` serve the stage of creating the process environment inside the container. A value from an interpolation file enters the container only when explicitly mapped through service configuration.

Separate files by purpose, control precedence order, and verify both the interpolated model and the actual container environment. Use env files for non-sensitive configuration, manage secrets with appropriate mechanisms, and avoid putting runtime files into images. This organization keeps deployment configuration clear and reproducible, and minimizes confusion between build, compose model, and runtime.
