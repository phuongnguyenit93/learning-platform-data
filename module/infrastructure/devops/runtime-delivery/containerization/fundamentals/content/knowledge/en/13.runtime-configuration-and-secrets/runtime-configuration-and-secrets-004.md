# Configuration Precedence and Determining Effective Application Values

In the **Runtime Configuration and Sensitive Information Management** chapter, configuration often passes through multiple layers before becoming the value the application uses: default values in source code, configuration files, environment variables in the image, variables passed when running the container, configuration from Docker Compose or an orchestration platform, and command-line arguments. Without understanding precedence order, a value that appears updated in a file may still be overridden by another source.

In **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, applications are packaged into images and run in different environments. The image should contain the program along with safe defaults; environment-specific configuration is injected at deployment time. Operators need to trace the final value, know which source provided it, and verify that the application actually receives that value. This is especially important for endpoints, ports, feature flags, resource limits, connection settings, and secrets.

## 1. Configuration Passes Through Multiple Layers

A containerized application can receive configuration from many sources:

- Default values written in source code.
- Configuration files packaged inside the image.
- Environment variables declared with `ENV` in the Dockerfile.
- Container creation arguments such as `docker run -e` or `--env-file`.
- Service configuration in Docker Compose.
- Files mounted from the host or a secret/config store.
- Command-line arguments passed to the process.
- Configuration fetched dynamically from an external service at application startup or during runtime.

There is no universal precedence order across all applications. Docker and Compose determine how the container's environment is constructed; the framework and the application itself determine how environment variables, configuration files, command-line arguments, and defaults are combined.

Therefore, separate two questions:

1. **What inputs does the container receive?** This belongs to Docker, Compose, or the orchestration platform.
2. **Which value does the application choose from those inputs?** This belongs to the application's configuration mechanism.

An environment variable may exist inside the container, yet the application might not read it. Conversely, the application might read a mounted file and give that file higher precedence than an environment variable. Checking only `docker inspect` or `printenv` is not enough to conclude the final business value.

## 2. Distinguishing Build-Time and Runtime Configuration

A common mistake is confusing data used during image builds with configuration used when the container runs.

### 2.1. ARG Is a Build Input

A Dockerfile can declare `ARG`:

~~~dockerfile
FROM alpine:3.20

ARG BUILD_VERSION=dev
RUN echo "Building version: $BUILD_VERSION"

CMD ["sh", "-c", "echo container started"]
~~~

`ARG` is used during the build process. Values can be passed with:

~~~bash
docker build --build-arg BUILD_VERSION=1.2.0 -t example/app:1.2.0 .
~~~

`ARG` does not automatically become an environment variable for processes inside the container. If the application needs a value at runtime, declare `ENV` or pass the variable when creating the container.

Do not use `ARG` to pass passwords, tokens, or private keys. Build arguments can appear in metadata, build history, or cache information depending on usage and tools. Use build-time secret mounts when a build step requires credentials.

### 2.2. ENV Provides Defaults in the Image

A Dockerfile can declare `ENV`:

~~~dockerfile
FROM eclipse-temurin:21-jre

ENV APP_PORT=8080
ENV APP_PROFILE=default

WORKDIR /app
COPY app.jar /app/app.jar

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

`ENV` values are stored in the image configuration and inherited when containers are created. They serve as runtime defaults that can be overridden by environment variables when creating the container.

Example:

~~~bash
docker run --rm example/app:1.0
docker run --rm -e APP_PORT=9090 example/app:1.0
~~~

The first container receives `APP_PORT=8080` from the image. The second container receives `APP_PORT=9090` from runtime arguments.

### 2.3. Comparison Table

| Source | When Applied | Automatically Becomes Runtime Environment? |
|---|---|---|
| `ARG` | Image build | No, unless used to set `ENV` or other data |
| `ENV` | Image definition and runtime | Yes |
| `docker run -e` | Container creation | Yes |
| `docker run --env-file` | Container creation | Yes |
| Compose `environment` | Service container creation | Yes |
| Mounted file | When container runs | Not automatically; application must read the file |
| Command/entrypoint arguments | When process starts | Not environment; application must parse arguments |
| Secret mount | When container runs | Does not automatically become environment; application reads file or provider |

Clearly separating build-time and runtime allows the same image to run in development, staging, and production with different configurations without rebuilding the image for each environment.

## 3. Precedence at the Docker Layer

When an image has `ENV` and the container creator passes a variable with the same name, the runtime value takes precedence.

Example Dockerfile:

~~~dockerfile
FROM alpine:3.20
ENV APP_MODE=image-default
CMD ["sh", "-c", "printf 'APP_MODE=%s\\n' \"$APP_MODE\""]
~~~

Build the image:

~~~bash
docker build -t config-demo:1.0 .
~~~

Run with defaults:

~~~bash
docker run --rm config-demo:1.0
~~~

Output:

~~~text
APP_MODE=image-default
~~~

Override when creating container:

~~~bash
docker run --rm -e APP_MODE=staging config-demo:1.0
~~~

Output:

~~~text
APP_MODE=staging
~~~

An env file can be used:

~~~text
APP_MODE=testing
LOG_LEVEL=debug
~~~

~~~bash
docker run --rm --env-file ./app.env config-demo:1.0
~~~

In this example, `APP_MODE` from `app.env` replaces the default value in the image.

### 3.1. Passing a Variable Without Specifying a Value

The Docker CLI lets you pass a variable name without specifying a value:

~~~bash
docker run --rm -e APP_MODE config-demo:1.0
~~~

Docker takes the `APP_MODE` value from the Docker client process's environment if that variable is set. If the variable does not exist in the client environment, the variable may remain unset in the container.

This differs from:

~~~bash
docker run --rm -e APP_MODE= config-demo:1.0
~~~

The second form sets `APP_MODE` to an empty string. Applications can distinguish three states: variable absent, variable with an empty value, and variable with a specific value. Define the fallback policy for each state.

### 3.2. Multiple Env Files

The Docker CLI supports passing multiple files:

~~~bash
docker run --rm \
  --env-file ./base.env \
  --env-file ./production.env \
  example/app:1.0
~~~

When the same variable appears multiple times, a value declared later can override an earlier value according to CLI processing order. Variables passed directly via `-e` can also override values from env files.

To avoid relying on operator memory, clearly define base files, environment-specific files, and intentional override variables. Avoid having multiple files define the same critical variable without a documented precedence rule.

## 4. Precedence in Docker Compose

Compose adds another processing layer: it interpolates variables in the Compose file before creating containers. Distinguish variables used for **Compose configuration interpolation** from variables actually injected into the container environment.

### 4.1. The .env File Primarily Serves Interpolation

Example `.env` file in the project directory:

~~~dotenv
IMAGE_TAG=1.4.0
APP_PORT=8080
~~~

Compose file:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    ports:
      - "$APP_PORT:8080"
~~~

Compose uses `IMAGE_TAG` and `APP_PORT` to construct the image reference and port mapping. That does not mean every variable in `.env` automatically appears inside the container.

To pass variables into the container, declare `environment` or `env_file`:

~~~yaml
services:
  api:
    image: example/api:$IMAGE_TAG
    env_file:
      - ./app.env
    environment:
      APP_MODE: production
      LOG_LEVEL: info
~~~

Here, `app.env` and `environment` are the container's environment configuration sources. `.env` is used to interpolate expressions in Compose unless explicitly referenced via `env_file` or `environment`.

### 4.2. Common Precedence Order

When the same variable is supplied from multiple Compose sources, precedence is commonly understood from highest to lowest as follows:

1. Values passed directly via `docker compose run -e` for a one-off run command.
2. `environment` or `env_file` values interpolated from the shell or Compose interpolation sources.
3. Values declared in the service's `environment`.
4. Values in the service's `env_file`.
5. Default `ENV` values in the image.

Details can vary depending on how variables are declared, the Compose version, and the command used. Inspect the resolved Compose configuration and check the actual container environment.

Example:

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./app.env
    environment:
      APP_MODE: compose
      LOG_LEVEL: info
~~~

If `app.env` has:

~~~dotenv
APP_MODE=file
LOG_LEVEL=debug
CACHE_ENABLED=true
~~~

the container receives:

- `APP_MODE=compose` because the service's `environment` overrides `env_file`.
- `LOG_LEVEL=info` because `environment` overrides `env_file`.
- `CACHE_ENABLED=true` because it is only in `env_file` and not overridden by a higher source.

If the image declares `ENV APP_MODE=image`, the Compose value still takes precedence.

### 4.3. Overriding for a Single Run

The command:

~~~bash
docker compose run -e APP_MODE=diagnostic api
~~~

provides an override for the container created by `compose run`. It is useful when running a diagnostic check or temporary command.

This does not permanently modify the Compose file. The next `docker compose up` continues using the service configuration declared in the project.

### 4.4. Viewing Interpolated Compose Configuration

Use:

~~~bash
docker compose config
~~~

This command displays the Compose model after interpolation and merging configuration files. It helps detect unsubstituted variables, incorrect paths, or unexpected service configuration.

However, output may contain sensitive values if they are declared directly in configuration. Do not post full output in public tickets, CI logs, or uncontrolled chats. When sharing results, redact passwords, tokens, private endpoints, and sensitive data.

## 5. Precedence Inside the Application

Once the container is created, the application can still receive multiple configuration sources. For example, an application has:

- Defaults in source code.
- `application.yaml` packaged inside the image.
- A configuration file mounted at runtime.
- Environment variables.
- Command-line arguments.
- Configuration from a remote config service.

Precedence among these sources depends on the framework and how the application is written. A typical model is:

~~~text
Default values in source code
             |
             v
Default configuration file in image
             |
             v
Mounted environment-specific configuration file
             |
             v
Environment variables
             |
             v
Command-line arguments
             |
             v
Final value used by the application
~~~

This is an illustrative model only, not a universal rule across all frameworks. Some frameworks rank external configuration files higher than environment variables; some give command-line arguments the highest priority; some applications read a file manually after binding environment variables and overwrite values.

Do not infer precedence from filenames or from how another framework behaves. Read the configuration documentation for your framework and verify in the deployed application.

### 5.1. Java Application Configuration Example

A Java application can accept arguments:

~~~bash
java -jar app.jar --server.port=9090
~~~

Or read environment:

~~~text
SERVER_PORT=8080
~~~

If the framework supports mapping `SERVER_PORT` to `server.port` and command-line arguments take precedence over environment variables, the application listens on port 9090. Still, the final outcome depends on the framework, property source ordering, and application startup code.

In Spring Boot, command-line properties typically have higher priority than environment variables and application config data. However, profiles, imports, custom property sources, or manual overrides in code can make results more complex. When using a specific framework, verify against the exact version and configuration in use.

### 5.2. Example Where the Application Reads a File Manually

Suppose the container has:

~~~text
APP_MODE=production
~~~

and a mounted file:

~~~yaml
mode: maintenance
~~~

If application code reads the file after retrieving `APP_MODE` and assigns `mode` from the file onto the same configuration object, the final value could be `maintenance`. Docker does not decide this order; it is application logic.

Therefore, you need to know not only which sources are present, but also when and in what order the application loads them.

## 6. Mounted Configuration Files and Runtime Paths

A common way to supply configuration is mounting files from the host or a volume into the container.

Example:

~~~bash
docker run -d \
  --name api \
  --mount type=bind,source=/srv/catalog/config,target=/app/config,readonly \
  example/api:1.0
~~~

The application can read `/app/config/application.yaml`. A `readonly` mount prevents the container process from writing changes back to the mount source via that path.

Verify:

- The source path on the host exists and has the right contents.
- The target in the container matches the path the application reads.
- File read permissions match the user running the container.
- The mount does not obscure configuration files packaged in the image.
- Whether the application reads the file at startup or watches for changes while running.

### 6.1. Mounts Can Obscure Content in the Image

If the image contains `/app/config/default.yaml` and you bind-mount an empty directory onto `/app/config`, the default file in the image is hidden while the container runs.

The application may report a missing file even though the file exists in the image layer. Check mount targets when diagnosing unread configuration.

### 6.2. Changing a File on the Host Does Not Guarantee Automatic Application Updates

Bind mounts let the container see data at the mount path via filesystem behavior. However, the application might read the file only once at startup. If the file changes afterward, the application does not necessarily reload it automatically.

Some frameworks support reload, watchers, or refresh endpoints; others require restarting or recreating the container. Check the application's reload mechanism before relying on hot file updates.

## 7. Empty Values, Unset Variables, and Default Values

Three configuration states are frequently confused:

| State | Example | Possible Meaning |
|---|---|---|
| Unset | `APP_MODE` not present in environment | Application uses fallback or reports an error |
| Empty string | `APP_MODE=` | Variable exists but has no content |
| Specific value | `APP_MODE=production` | Application receives the string `production` |

The application must define clearly how each state is handled. For example:

- If the variable is absent, use the default.
- If the variable is empty, refuse to start because configuration is missing.
- If the variable has a value, validate and use it.

Alternatively, an application may treat an empty string identically to an unset variable. This is an application-layer decision and should not be left for team members to guess.

### 7.1. Booleans and Data Types

Environment variables are always strings. The application must parse and validate data types.

Example:

~~~dotenv
FEATURE_ENABLED=false
HTTP_TIMEOUT_SECONDS=5
MAX_CONNECTIONS=40
~~~

Common mistakes:

- Reading the string `false` as truthy because code only checks if the variable exists.
- Failing to parse a number and silently defaulting to `0`.
- Confusing milliseconds with seconds.
- Not bounding negative values or out-of-range values.
- Accepting an invalid value and failing at a later point.

Parse configuration once during startup, checking types, ranges, and relationships between values. If required configuration is invalid, the application should report a clear error and exit with an appropriate exit code instead of continuing in an undefined state.

## 8. Determining Effective Values Received by the Application

To know which value the application is using, observe layer by layer. Do not inspect only the source files and jump to conclusions.

### 8.1. Inspecting Image Configuration

View default `ENV` in the image:

~~~bash
docker image inspect example/api:1.0
~~~

You can filter configuration fields:

~~~bash
docker image inspect --format '{{json .Config.Env}}' example/api:1.0
~~~

The result shows variables stored in the image configuration. It does not reflect overrides when the container is created or the final application value after processing files and command-line arguments.

### 8.2. Inspecting Container Configuration

View environment variables attached to the container:

~~~bash
docker inspect --format '{{json .Config.Env}}' api
~~~

The `Config.Env` field reflects the environment configured for the container. This is a useful place to inspect merged values from the image and runtime.

Note: output may contain passwords or tokens. Do not display or save intact output if the container has secrets in its environment. Query only non-sensitive variables or use filtering and redaction.

### 8.3. Inspecting Process Environment

You can check the environment of the main process inside the container:

~~~bash
docker exec api printenv APP_MODE
docker exec api printenv LOG_LEVEL
~~~

`docker exec` starts a new process inside the container and lets it inherit the container's environment, unless overridden for the `exec` command itself. This result is useful for checking what variables a new process sees.

However, it does not prove the current application process re-read or is using that exact value. If the application reads configuration at startup, the running process's environment is a snapshot from when the process was created.

Do not run `printenv` without arguments in production if the environment contains secrets. Query only the variable name you need to check and mask sensitive values.

### 8.4. Inspecting Process Arguments

View the container's command and entrypoint:

~~~bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
~~~

Command-line arguments can override environment variables or configuration files inside the application. Inspect the actual command, wrapper scripts, and how the entrypoint constructs the execution command.

If a shell entrypoint dynamically constructs arguments from environment variables, the final values may differ from what appears in `Config.Env`.

### 8.5. Inspecting Through the Application

The most reliable method is providing observability for parsed configuration at the application layer, such as:

- An internal endpoint that displays only non-sensitive configuration.
- Startup logs recording configuration source names and normalized values.
- A diagnostic command printing effective configuration with secrets redacted.
- Metrics or status indicators showing the active profile, mode, and configuration version.

Do not create a public endpoint that returns the entire configuration object. Do not write passwords, tokens, private keys, full connection strings, or personal data to logs.

A good configuration report might show:

~~~text
APP_MODE=production        source=environment
HTTP_PORT=8080             source=default
FEATURE_X_ENABLED=false    source=mounted-file
DATABASE_PASSWORD=[REDACTED] source=secret-file
~~~

Sources and values must be taken from the configuration object after the application resolves precedence, not merely aggregated from input files.

## 9. Does Changing Configuration Require Recreating the Container?

When a container is created, Docker sets the environment for its process. Editing `.env` on the host or changing variables in the shell afterward does not automatically alter the environment of a running process.

Common scenarios:

| Change | Automatically Updates Running Process? |
|---|---|
| Editing `.env` used for Compose interpolation | No |
| Editing `environment` values in Compose | No; container must be recreated |
| Running `docker exec -e` | Affects only the exec process created by that command |
| Editing `ENV` in Dockerfile | Requires building a new image and creating a new container |
| Editing a bind-mounted file | Container may see the new file, but application must support reload |
| Replacing a secret/config mount | Depends on mount type and platform update mechanism; application still must re-read |
| Sending a reload signal | Only works if the application supports that signal |

### 9.1. Recreating Containers After Changing Environment

With Compose:

~~~bash
docker compose up -d --force-recreate api
~~~

This command recreates the container according to current configuration. Ensure persistent data resides in volumes or independent storage, because the old container's writable layer is not carried over to the new container.

You can use:

~~~bash
docker compose config
docker compose up -d api
~~~

Compose normally detects configuration changes and recreates service containers when needed. `--force-recreate` forces recreation even when Compose does not detect a difference. Choose the command based on your goal and check impacts on dependent services.

### 9.2. Do Not Use docker exec -e to Patch a Running Application

Example:

~~~bash
docker exec -e LOG_LEVEL=debug api printenv LOG_LEVEL
~~~

This command spawns a new `printenv` process with `LOG_LEVEL=debug`. It does not change the environment of the running API process and does not modify container configuration.

To change application configuration, update the authoritative configuration source and then reload via an application-supported mechanism or recreate the container.

## 10. Configuration and Secrets in Docker Compose

Compose can supply non-sensitive configuration via environment or file mounts, and can provide secrets as files in supported environments.

Example using a configuration file:

~~~yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./config/runtime.env
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /app/config/application.yaml
        read_only: true
~~~

Example declaring a secret:

~~~yaml
services:
  api:
    image: example/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The application reads the secret from the mounted file at the location provided by Compose. With local Compose, understand how host source files are deployed and protected; do not assume every local secret feature shares the same protection model as Docker Swarm or an orchestrator's secret manager.

Do not place secrets directly inside a Compose file committed to a repository. Source secret files must have restricted access permissions, lifecycle management, and must be excluded from the build context.

## 11. Configuration in Orchestration Platforms

When running on Kubernetes or another orchestration platform, another configuration layer appears. For example, Kubernetes has ConfigMap and Secret.

### 11.1. Environment from ConfigMap and Secret

A Pod can inject data from a ConfigMap or Secret into environment variables:

~~~yaml
env:
  - name: APP_MODE
    value: production
  - name: LOG_LEVEL
    valueFrom:
      configMapKeyRef:
        name: api-config
        key: log-level
  - name: DATABASE_PASSWORD
    valueFrom:
      secretKeyRef:
        name: api-secret
        key: database-password
~~~

Variables are set for the container when the Pod is created. If the ConfigMap or Secret changes, the running container's environment does not update automatically. A Pod rollout/restart is usually required for a new process to receive the new values.

### 11.2. Mounting ConfigMap or Secret as Files

Kubernetes can also mount a ConfigMap or Secret as a volume. File contents may be updated via kubelet's mechanism, but the application must support re-reading files. Some mount types such as `subPath` behave differently on updates and generally do not receive content updates like regular directory volume mounts.

If the application reads files only once at startup, use an explicit rollout or reload mechanism after configuration changes.

### 11.3. Which Source Takes Precedence?

Kubernetes determines what values are placed into the container's environment or filesystem. The application continues to decide precedence among environment variables, configuration files, and command-line arguments.

Do not assume ConfigMap always outranks Secret or files always outrank environment variables. If two sources map to the same property, the rule lies in the Pod specification and the application framework.

## 12. Validating and Normalizing Configuration at Startup

Applications should handle configuration centrally rather than reading environment variables ad hoc throughout the codebase.

A sound startup sequence:

1. Load supported configuration sources.
2. Apply the defined precedence order.
3. Parse data types.
4. Check required values.
5. Validate value ranges and relationships between properties.
6. Normalize values such as URLs, paths, durations, or enums.
7. Build an immutable configuration object or one with explicit update rules.
8. Log configuration source names and non-sensitive values.
9. Begin accepting traffic only when configuration is valid.

Validation examples:

~~~text
HTTP_PORT must be an integer in 1..65535
HTTP_TIMEOUT must be greater than 0
APP_MODE must be dev, staging, or production
DATABASE_URL must have a valid scheme and hostname
DATABASE_PASSWORD must be supplied from a secret source
~~~

If configuration is invalid, the application should fail early and emit a specific message identifying the property name, source, or parse error. Do not include secret values in error messages.

### 12.1. Do Not Silently Fall Back for Required Configuration

Suppose `DATABASE_HOST` is missing. If the application automatically falls back to `localhost`, the container might start but fail to connect to the database later. This makes errors harder to diagnose.

For required configuration, fail fast. For optional configuration, use safe defaults and clearly record the fallback.

### 12.2. Distinguishing Configuration and Secrets

Regular configuration can include ports, profiles, log levels, feature flags, and timeouts. Secrets include passwords, tokens, private keys, and credentials.

Do not manage both the same way. Secrets require tight access control, encryption at rest/in transit, auditing, and rotation workflows. Environment variables may be convenient, but often appear in inspect output, dumps, or diagnostic output. When appropriate, use secret files or a secret manager.

## 13. Workflow for Tracing an Incorrect Value

Suppose an API listens on port 8080 even though the Compose file sets `APP_PORT=9090`. Trace in order:

1. **Identify the property the application reads:** does the app use `APP_PORT`, `SERVER_PORT`, or another name?
2. **Check code defaults:** is there a fallback value of `8080`?
3. **Check configuration files:** does `application.yaml` set port `8080`?
4. **Check image ENV:** does the image have `ENV APP_PORT` or `SERVER_PORT`?
5. **Check resolved Compose config:** are `environment`, `env_file`, and interpolation correct?
6. **Check container Config.Env:** did the container actually receive `9090`?
7. **Check command/entrypoint:** is there a `--server.port=8080` argument or overriding script?
8. **Check property sources in the app:** which source does the framework prioritize?
9. **Check the actual listener:** which port is the application bound to?
10. **Verify after recreate/reload:** has the new process picked up the new configuration?

Helpful commands:

~~~bash
docker compose config
docker inspect --format '{{json .Config.Env}}' api
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' api
docker exec api printenv APP_PORT
docker logs --tail 100 api
~~~

Inspect commands can expose secrets. Run only the specific queries needed, do not share raw output, and strip/redact sensitive values before putting them into incident tracking systems.

### 13.1. Checking the Port Actually Listening

The environment might report `APP_PORT=9090`, yet the application still binds `8080` because it reads a different property or a command-line argument overrides it.

If the image includes suitable tools:

~~~bash
docker exec api ss -lnt
~~~

Or test the endpoint from the proper network namespace. Actual listener output and live requests confirm which port is in use.

### 13.2. Recording the Configuration Source

An application can provide a diagnostic report:

~~~text
Property: http.port
Effective value: 9090
Source: command-line argument
Validation: passed
Sensitive: no
~~~

For secrets:

~~~text
Property: database.password
Effective value: [REDACTED]
Source: mounted secret file
Validation: passed
Sensitive: yes
~~~

Reports should show the source, validation status, and value redaction. This is an effective way to distinguish passed configuration from configuration the application actually selected.

## 14. Common Mistakes

**Editing `.env` while the container still uses old values.** `.env` is used for Compose interpolation; a running container does not automatically pick up a new environment. Check declarations and recreate the container.

**Confusing `.env` with `env_file`.** `.env` typically supplies interpolation variables for Compose; `env_file` injects variables into the service's environment.

**Assuming `ENV` in Dockerfile always beats runtime.** Variables passed at container creation can override default `ENV` in the image.

**Using `ARG` as a runtime variable.** `ARG` belongs only to build scope unless passed into `ENV` or other artifacts.

**Variable exists, yet the application does not use it.** The app might read a different property name, prioritize files or command-line arguments, or read the environment only at startup.

**Using `docker exec -e` to change variables on the main process.** The override applies only to the new exec process, not the running process's environment.

**Mounted file changed, yet the app still uses the old value.** The app might read the file only at startup and not support reload.

**Failing to distinguish empty variables from unset variables.** Fallbacks may behave unexpectedly or required configuration checks may be bypassed.

**Printing the entire environment for debugging.** Output may contain credentials. Check only necessary variables and redact secrets.

**Writing secrets into Dockerfile `ENV` or image layers.** Secrets can be stored in image metadata/layers and exposed via inspect or registries. Use proper secret management.

**Recreating a container and losing data.** The writable layer is replaced. Data that must persist needs to live in volumes or independent storage.

**`compose config` showing secrets in CI logs.** Interpolated configuration may contain sensitive values. Redact output and restrict log access.

## 15. Hands-On Lab: Tracing Configuration from Image to Application

This lab uses an Alpine container to observe how Docker merges image `ENV` with runtime values. Docker Engine or Docker Desktop is required.

### 15.1. Create Dockerfile

~~~dockerfile
FROM alpine:3.20

ENV APP_MODE=image
ENV LOG_LEVEL=warn

CMD ["sh", "-c", "printf 'APP_MODE=%s\\nLOG_LEVEL=%s\\n' \"$APP_MODE\" \"$LOG_LEVEL\""]
~~~

Build:

~~~bash
docker build -t config-precedence-lab:1.0 .
~~~

### 15.2. Run with Image Defaults

~~~bash
docker run --rm config-precedence-lab:1.0
~~~

Output:

~~~text
APP_MODE=image
LOG_LEVEL=warn
~~~

### 15.3. Override with -e

~~~bash
docker run --rm \
  -e APP_MODE=staging \
  -e LOG_LEVEL=info \
  config-precedence-lab:1.0
~~~

Output:

~~~text
APP_MODE=staging
LOG_LEVEL=info
~~~

### 15.4. Override with an Env File

Create `app.env`:

~~~dotenv
APP_MODE=testing
LOG_LEVEL=debug
~~~

Run:

~~~bash
docker run --rm --env-file ./app.env config-precedence-lab:1.0
~~~

The output reflects the values in the env file.

### 15.5. Inspect Container Configuration

Run a background container:

~~~bash
docker run -d \
  --name config-check \
  -e APP_MODE=production \
  config-precedence-lab:1.0
~~~

The container may exit immediately after printing configuration. For labs where the container needs to stay running for inspection, use another lab image with a sleep process or add an appropriate command.

View image defaults and container config:

~~~bash
docker image inspect --format '{{json .Config.Env}}' config-precedence-lab:1.0
docker inspect --format '{{json .Config.Env}}' config-check
~~~

Compare both outputs to see values in the image versus values after container creation. Do not use this technique to print secrets in real environments.

Clean up resources:

~~~bash
docker rm -f config-check
~~~

## 16. Workflow for Designing Configuration Precedence

When building containerized applications, teams can follow this workflow:

1. List properties requiring configuration and classify them as required or optional.
2. Identify the authoritative source for each property.
3. Define precedence among defaults, files, environment, command line, and remote config.
4. Separate build-time `ARG` from runtime `ENV`.
5. Keep safe defaults in the image without environment-specific secrets.
6. Supply environment-specific configuration via controlled environment variables or file mounts.
7. Manage secrets via an appropriate secret manager or secret mount.
8. Parse, validate, and normalize configuration at startup.
9. Log source names and non-sensitive values.
10. Provide safe diagnostics to view effective values.
11. Identify which configuration changes require restart/recreate and which support reload.
12. Test missing, empty, overridden, and mistyped variable cases.
13. Verify after deployment via listeners, health checks, and application behavior.

Keep variable names consistent across Dockerfile, Compose, pipelines, and the application. If a property has multiple aliases, define which alias takes precedence and set a deprecation timeline for old aliases.

## 17. Checklist for Determining Effective Application Values

- [ ] Distinguished build-time `ARG` from runtime `ENV`.
- [ ] Identified defaults stored in the image.
- [ ] Checked variables passed via `docker run` or Compose.
- [ ] Distinguished interpolation `.env` from service `env_file`.
- [ ] Reviewed Compose configuration after interpolation.
- [ ] Identified mounted configuration files and the order the application reads them.
- [ ] Checked command, entrypoint, and command-line arguments.
- [ ] Read the precedence rules of the actual framework.
- [ ] Distinguished unset variables, empty strings, and explicit values.
- [ ] Parsed and validated data types and value ranges.
- [ ] Identified which changes require reload or container recreate.
- [ ] Verified effective values from the application layer.
- [ ] Redacted secrets in diagnostics and logs.
- [ ] Kept secrets out of Dockerfiles, image layers, and CI output.
- [ ] Verified post-deployment behavior through real functional checks.

## 18. Conclusion

Configuration precedence has at least two layers: Docker/Compose determines the environment and files supplied to the container; the application or framework determines which source wins when combining those inputs. `ENV` in the image provides runtime defaults, variables passed at container creation can override them, while `ARG` primarily serves the build. Compose's `.env` file typically serves interpolation; `env_file` and `environment` actually inject variables into the service.

To determine the value the application actually receives, trace from the image, Compose configuration, container environment, command/entrypoint, and mounted files all the way to property sources inside the application. Verify parsed values, check the actual listener or behavior, and record configuration sources without exposing secrets. Documented precedence rules, startup validation, and safe diagnostics allow the same image to run consistently across environments while keeping runtime configuration under control.
