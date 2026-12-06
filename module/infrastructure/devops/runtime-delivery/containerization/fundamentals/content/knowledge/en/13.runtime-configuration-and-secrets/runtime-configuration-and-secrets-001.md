# Separating Environment Configuration from Reusable Images

In the **Runtime Configuration and Sensitive Information Management** chapter, this lesson guides you on designing images that can be reused across multiple environments by separating deployment configuration from the build process. An image contains the application and the components needed to run it; each environment supplies configuration values when creating the container or through the orchestration system.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, as well as distinguish containers from virtual machines. Learners practice building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Separating configuration from the image enables the same artifact to be tested, released, and deployed across development, staging, and production without building a separate image for each environment.

## 1. Problems with Baking Environment Configuration into Images

An application typically requires values that vary by environment, such as:

- Addresses of databases, caches, message brokers, or external services.
- Listening ports, public hostnames, and callback URLs.
- Run modes, log levels, timeouts, and processing limits.
- Feature flags or integration options.
- Authentication credentials and access keys.

If these values are written directly into the Dockerfile, configuration files COPYed into the image, or source code, the development team easily ends up creating a different image for each environment. That approach causes several problems:

- The production image may differ from the image that was tested in staging.
- Even a minor configuration change forces rebuilding and redistributing the image.
- Secrets may be stored in image layers, image config, or build history.
- Rollback workflows struggle to determine whether a difference came from code or configuration.
- The image is difficult to reuse in another environment because it depends on fixed addresses and resources.

A better design is to build one image from a single source version, then pass the required configuration when creating the container. Each environment uses the same image digest but has its own configuration set.

```mermaid
flowchart TB
    SRC[Source code] --> BUILD[Build one image]
    BUILD --> IMG[Immutable image<br/>app + runtime + defaults]
    IMG --> DEV[Development container<br/>dev config]
    IMG --> STG[Staging container<br/>staging config]
    IMG --> PROD[Production container<br/>production config]
    DEV -->|same image digest| IMG
    STG -->|same image digest| IMG
    PROD -->|same image digest| IMG
```

The image provides the shared part. Runtime configuration supplies the environment-dependent values. Secrets are managed through a separate channel with access control.

## 2. Principles of Immutable Images and External Configuration

An image should be treated as a packaged artifact identifiable by tag or digest. Once built and tested, that same image is promoted across environments. Upon deployment, the platform provides the appropriate configuration values.

For example, an image `orders-api:1.4.2` can run across three environments:

| Property | Development | Staging | Production |
|---|---|---|---|
| Image | `orders-api:1.4.2` | `orders-api:1.4.2` | `orders-api:1.4.2` |
| `APP_ENV` | `development` | `staging` | `production` |
| `DB_HOST` | `db-dev` | `db-staging.internal` | `db-prod.internal` |
| `LOG_LEVEL` | `DEBUG` | `INFO` | `INFO` |
| Database secret | Dev secret | Staging secret | Production secret |

The image does not need to know the production database address in advance. The application reads configuration on startup and connects to the endpoint provided to the container.

Key principles:

1. Build a single artifact from an identified source revision.
2. Do not place environment-specific infrastructure addresses inside the image.
3. Supply configuration at container creation time or via the orchestration platform.
4. Manage secrets separately from regular configuration.
5. Record the image digest and configuration version so deployments are traceable.
6. Configuration changes must have a review, approval, and rollback process.

Separating configuration does not mean every value must be an environment variable. Read-only mounted configuration files, orchestrator config objects, or configuration management services are also appropriate options.

## 3. Distinguishing ENV, ARG, and Runtime Configuration

### 3.1. ENV in Dockerfile

`ENV` declares default environment variables stored in the image config:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

ENV APP_PORT=8080
ENV LOG_LEVEL=INFO

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

When a container is created, the process receives these `APP_PORT` and `LOG_LEVEL` values if the runtime does not override them. `ENV` is suitable for general application defaults, such as a default port or default log level.

Do not place passwords, access tokens, private keys, or credentials in a Dockerfile's `ENV`. ENV values are stored in the image config and can be viewed with `docker image inspect`. They become part of the distributed artifact.

### 3.2. ARG in Dockerfile

`ARG` declares variables used during the build process:

```dockerfile
ARG APP_VERSION=1.0.0
LABEL org.opencontainers.image.version=${APP_VERSION}
```

Values can be passed at build time:

```bash
docker build --build-arg APP_VERSION=1.4.2 -t orders-api:1.4.2 .
```

`ARG` is primarily used for build options or parameters. It does not automatically become a runtime environment variable like `ENV`. However, do not use ARG as a channel for secrets: build argument values can appear in metadata, build history, cache, or provenance depending on the builder and usage.

### 3.3. Runtime Environment Variables

When running a container, you can pass environment variables using `-e` or `--env`:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e DB_HOST=db-prod.internal \
  -e APP_PORT=8080 \
  -p 8080:8080 \
  orders-api:1.4.2
```

The values are provided to this container. The image keeps its declared defaults, while the container receives the corresponding runtime configuration. Another container created from the same image can receive different values.

### 3.4. Comparison Table

| Mechanism | When Used | Scope | Suitable for Storing Secrets? |
|---|---|---|---|
| `ARG` | Build time | Single build/stage per declaration scope | No |
| `ENV` in Dockerfile | Build and default runtime | Stored in image config | No |
| `docker run -e` | At container creation | Single container | Can pass them, but not the preferred choice for secrets |
| `--env-file` | At container creation | Single run/container | Avoid committing the file; still must protect the file and environment |
| Compose `environment` / `env_file` | When Compose creates container | Service/container | Should not be used as a long-term secret store |
| Secret manager / orchestrator secret | Runtime or when the app needs the secret | Per secret permissions and lifecycle | Yes, if the platform is configured properly |

## 4. Reading Configuration in the Application

The application needs a consistent way to retrieve configuration values from the runtime environment. With Spring Boot, externalized configuration can be used to read environment variables, command-line arguments, configuration files, and supported configuration sources.

Example in `application.yml`:

```yaml
server:
  port: ${APP_PORT:8080}

spring:
  application:
    name: orders-api
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}

logging:
  level:
    root: ${LOG_LEVEL:INFO}
```

Placeholders in the form `${VARIABLE:default}` allow using a default value if the variable is not provided. For `DB_URL` and `DB_USERNAME`, the example omits a default so the application fails with an error if required configuration is missing.

Environment variables can be read directly in Java:

```java
String appEnv = System.getenv("APP_ENV");
String dbHost = System.getenv("DB_HOST");
```

However, in Spring Boot applications, prefer the configuration properties mechanism for type conversion, constraint validation, and grouping related configuration.

Example:

```java
@ConfigurationProperties(prefix = "orders")
@Validated
public record OrdersProperties(
        @NotBlank String region,
        @Min(1) @Max(1000) int maxBatchSize) {
}
```

And the corresponding configuration:

```yaml
orders:
  region: ${ORDERS_REGION}
  max-batch-size: ${ORDERS_MAX_BATCH_SIZE:100}
```

The application must enable the appropriate configuration properties registration mechanism, such as `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Validation annotations require the corresponding validation dependency in the project.

## 5. Providing Configuration with Docker CLI

### 5.1. Using -e or --env

Pass individual variables:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=staging \
  -e DB_HOST=db-staging.internal \
  -e DB_PORT=5432 \
  -e LOG_LEVEL=INFO \
  orders-api:1.4.2
```

You can pass values from the current shell's environment:

```bash
docker run -d \
  --name orders-api \
  -e DB_HOST \
  -e LOG_LEVEL \
  orders-api:1.4.2
```

In this case, Docker takes the value from the environment of the process invoking the Docker CLI. If the variable does not exist in the shell, verify how Docker handles unset variables and do not assume the application received the expected value.

### 5.2. Using --env-file

When there are many variables, you can place them in a separate file:

```text
APP_ENV=staging
DB_HOST=db-staging.internal
DB_PORT=5432
LOG_LEVEL=INFO
```

Save the above content in a non-secret environment configuration file, such as `config/staging.env`, then run:

```bash
docker run -d \
  --name orders-api \
  --env-file config/staging.env \
  orders-api:1.4.2
```

`--env-file` helps manage a group of variables together. The file should be protected from unintended modification and should not contain secrets if a proper secret management option is available. Do not commit files containing credentials to the repository.

Multiple env files can be passed according to the syntax supported by the Docker CLI; check the ordering and override rules of the Docker version in use. When the same variable is passed directly with `-e` and via an env file, the value explicitly passed with `-e` takes higher precedence.

### 5.3. Inspecting Container Configuration

You can inspect the environment variables attached to the container configuration:

```bash
docker inspect orders-api --format '{{json .Config.Env}}'
```

This command can display sensitive values as well if they were passed as environment variables. Only run it in an environment with appropriate access permissions and do not paste output containing secrets into tickets, logs, or public channels.

Environment variables are typically set when the process is created. Changing variables in the host shell after the container is already running does not automatically update the environment of the process inside the container. To apply new configuration, you normally need to recreate the container or use a reload mechanism supported by the application.

## 6. Separating Configuration in Docker Compose

Compose provides several ways to pass configuration into containers. Distinguish the `.env` file used for Compose interpolation from `env_file` used to pass variables into a service's environment.

### 6.1. environment

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    environment:
      APP_ENV: staging
      DB_HOST: database
      DB_PORT: "5432"
      LOG_LEVEL: INFO
```

Values under `environment` are placed into the container's environment. You can use mapping or list syntax according to Compose syntax.

### 6.2. env_file

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    env_file:
      - ./config/staging.env
```

`env_file` reads the file and injects the variables in the file into the container's environment. If the same variable appears in both `env_file` and `environment`, the value declared in `environment` takes precedence.

### 6.3. The .env File Used for Compose Interpolation

A `.env` file next to the Compose file is typically used by Compose to substitute variables in the YAML configuration:

```dotenv
IMAGE_TAG=1.4.2
DEPLOY_ENV=staging
```

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:${IMAGE_TAG}
    environment:
      APP_ENV: ${DEPLOY_ENV}
```

Key point: `.env` is used by Compose to interpolate values in the Compose model; it does not automatically put all variables in the file into the container. To pass variables into the container, declare `environment` or `env_file`.

### 6.4. One Compose File Used Across Multiple Environments

You can keep the image and service structure stable while changing values via env files:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:${IMAGE_TAG}
    env_file:
      - ${APP_ENV_FILE:-./config/default.env}
    environment:
      APP_ENV: ${DEPLOY_ENV:-development}
      DB_HOST: ${DB_HOST:?DB_HOST must be set}
    ports:
      - "${HOST_PORT:-8080}:8080"
```

Run with a specified interpolation file:

```bash
docker compose --env-file config/staging.compose.env up -d
```

Here, `staging.compose.env` provides values for placeholders such as `IMAGE_TAG`, `APP_ENV_FILE`, `DEPLOY_ENV`, `DB_HOST`, and `HOST_PORT`. The file specified in the service's `env_file` is the one that passes configuration variables into the container. These two roles can use two separate files to avoid confusion.

Do not create a completely separate Compose file for each environment if only configuration values differ. Keep the shared structure and substitute values via variables, env files, or controlled override files.

## 7. Distinguishing Configuration and Secrets

Regular configuration describes how the application operates, for example:

- `APP_ENV=production`.
- `LOG_LEVEL=INFO`.
- `DB_HOST=database.internal`.
- `HTTP_TIMEOUT_SECONDS=5`.
- `FEATURE_X_ENABLED=false`.

Secrets are data that allow authentication or grant access permissions, for example:

- Database passwords.
- API tokens or OAuth client secrets.
- Private keys and certificate keys.
- Signing keys, encryption keys.
- Credentials for registries or external services.

Not every sensitive value looks like a password. A connection URL may contain a username/password; certificates or tokens are also secrets. Classify values based on their ability to grant access or expose data, not solely on variable names.

### 7.1. Why Not Put Secrets in the Dockerfile?

Do not put secrets into:

```dockerfile
ENV DB_PASSWORD=super-secret
ARG API_TOKEN=super-secret
```

These values can be exposed via image config, metadata, build history, cache, provenance, or inspection tools. Deleting a secret in a subsequent layer does not guarantee removing the data from earlier layers.

Do not COPY a `.env` file containing secrets into the image. Add files to `.dockerignore` to avoid accidentally sending them in the build context:

```text
.env
.env.*
secrets/
*.pem
*.key
```

Adjust `.dockerignore` for your project so it does not exclude sample configuration files actually needed for the build. Secrets should not be supplied as ordinary build inputs.

### 7.2. Environment Variables Are Not a Secret Store

You can pass a password with `docker run -e DB_PASSWORD=...`, but environment variables can appear in container configuration, inspect output, process environments, or diagnostic dumps depending on access permissions and the platform. They can also be accidentally written to logs by the application.

If the platform supports secret mounts or a secret manager, prefer providing secrets via files or protected APIs. The application reads the secret from a path or retrieves it from a secret provider when needed.

## 8. Using Docker Secrets and Secret Files

### 8.1. Docker Swarm Secrets

Docker Swarm provides a secret object to distribute sensitive data to authorized services. Secrets are stored and transmitted using Swarm's protection mechanism, then mounted into the task container at `/run/secrets/`.

Example creating a secret from standard input:

```bash
printf '%s' "$DB_PASSWORD" | docker secret create db_password -
```

Granting the secret to a service:

```bash
docker service create \
  --name orders-api \
  --secret db_password \
  --env DB_PASSWORD_FILE=/run/secrets/db_password \
  registry.example.com/platform/orders-api:1.4.2
```

The application must support reading the password from the file specified by `DB_PASSWORD_FILE`, or require an appropriate wrapper/configuration. Docker does not automatically convert every secret file into an environment variable.

Secrets in Swarm are scoped to the declared service/task. When a secret needs updating, follow a versioning and service-update workflow; an existing secret object cannot have its content edited in place arbitrarily.

### 8.2. Docker Compose Secrets

Compose supports declaring secrets and mounting them into a service:

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api:1.4.2
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Compose mounts the granted secret at `/run/secrets/db_password`. The application needs to read the file content. With local Compose, file-backed secrets typically rely on the host environment's file mount mechanism; do not assume it has the same encryption and distribution model as Docker Swarm secrets or a cloud platform's secret manager. Protecting source files, host permissions, and pipelines remains the operator's responsibility.

### 8.3. BuildKit Secrets for Build Time

If the build process needs access to a private package registry, use a BuildKit secret mount instead of putting tokens in `ARG` or `ENV`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=repo_token \
    TOKEN="$(cat /run/secrets/repo_token)" \
    && ./download-private-dependencies.sh
```

Pass the secret at build time:

```bash
docker build \
  --secret id=repo_token,src=./repo-token.txt \
  -t orders-api:1.4.2 .
```

BuildKit mounts the secret within the scope of the RUN instruction that needs it. The secret is not placed into the image layer simply by being mounted this way, provided the build command itself does not copy or print the secret content to output. Do not write the token to output files, artifacts, cache, or logs.

BuildKit secret mounts serve secrets needed during build time. They do not replace runtime secrets that the application needs after the container starts.

## 9. Configuration via Mounted Files and Orchestration Systems

Environment variables are suitable for simple, small values. For multi-line configurations, nested structures, or configurations requiring reload, you can mount a read-only configuration file:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,src="$(pwd)/config/production.yml",dst=/app/config/application.yml,readonly \
  -e CONFIG_FILE=/app/config/application.yml \
  -p 8080:8080 \
  orders-api:1.4.2
```

The application must be configured to read the file at that path. Bind mounting a host file is convenient for some environments, but depends on host paths and permissions. In orchestration platforms, use ConfigMaps/config objects or the corresponding config provider.

For example, on Kubernetes:

- ConfigMap is suitable for non-secret configuration.
- Secret is for sensitive data, combined with RBAC, encryption at rest, and secret providers according to cluster policy.
- Pods receive configuration via environment variables or volume mounts.

Do not assume a Kubernetes Secret is protected merely because its name includes the word Secret. You must configure access permissions, encryption at rest, and control who can read or create secrets.

## 10. Precedence Order and Managing Configuration Values

An application can receive configuration from multiple sources: defaults in the application, configuration files, environment variables, command-line arguments, or secret/config providers. Precedence order depends on the framework and deployment tools.

With Docker:

- `ENV` in the image provides default values.
- `docker run -e` or `--env-file` supplies values to the container and can override defaults.
- Values passed explicitly via `-e` take precedence over corresponding values in `--env-file`.

With Compose:

- `.env` or `--env-file` at the CLI level primarily supplies values to interpolate the Compose model.
- Service `env_file` injects variables into the container environment.
- Service `environment` takes precedence over `env_file` when both declare the same variable.
- `docker compose run -e` can override variables for a one-off run.

In Spring Boot, property sources also have their own precedence order; command-line arguments and environment variables can override values in configuration files depending on the source. Consult the specific framework version documentation and actual configuration rather than applying a universal precedence table across all tools.

Explicitly document the source of each important value and avoid declaring the same variable in multiple places without rules. When conflicts occur, the application may run with a different value than expected without raising an error.

## 11. Validating and Verifying Configuration at Startup

The application should validate required configuration immediately at startup rather than waiting until a request arrives to discover missing values.

Examples of conditions to check:

- `DB_URL` is present and has a valid URL format.
- `DB_USERNAME` is non-empty.
- Ports are within the valid range.
- Timeouts and connection pool sizes are positive numbers.
- `APP_ENV` belongs to the supported set of environments.
- Secret files exist and the process has read permissions.
- Dependent endpoints have valid hostnames and ports.

With Spring Boot, you can use `@ConfigurationProperties`, `@Validated`, and constraints like `@NotBlank`, `@Min`, `@Max` to validate configuration data. When required configuration is invalid, the application should stop starting with a message indicating the faulty property name without printing secret values.

Do not log the entire environment at startup. If configuration observability is needed, log only non-sensitive, allowlisted values such as environment name, application version, or log level.

## 12. Configuration Changes and the Container Lifecycle

Environment variables are usually set when the container is created. Editing an env file on the host or changing variables in the shell does not automatically update a running process.

The typical workflow for applying new configuration is:

1. Update the managed configuration source.
2. Validate format and values.
3. Create or update the container/service according to the platform mechanism.
4. Wait for the application to start and health checks to succeed.
5. Inspect logs, metrics, and business behavior.
6. Roll back to the previous configuration version if deployment fails.

Some applications support reloading configuration files or receiving signals to reload configuration. Do not assume every framework automatically reloads environment variables. For environment variable changes, you usually must recreate the container so a new process receives the new values.

Secret rotation must be designed around the credential lifecycle: issue a new secret, update the service, verify connectivity, shift traffic, and revoke the old secret once it is no longer in use. Avoid changing database passwords without a coordination plan among the application, database, and other consumers.

## 13. Hands-On: Using One Image Across Two Environments

Suppose the image `orders-api:1.4.2` has been built and pushed. The Dockerfile keeps only general defaults:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENV APP_PORT=8080
ENV LOG_LEVEL=INFO
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Create `config/dev.env`:

```dotenv
APP_ENV=development
DB_HOST=dev-db
DB_PORT=5432
LOG_LEVEL=DEBUG
```

Create `config/staging.env`:

```dotenv
APP_ENV=staging
DB_HOST=staging-db.internal
DB_PORT=5432
LOG_LEVEL=INFO
```

Run development:

```bash
docker run -d \
  --name orders-api-dev \
  --env-file config/dev.env \
  -p 8081:8080 \
  orders-api:1.4.2
```

Run staging:

```bash
docker run -d \
  --name orders-api-staging \
  --env-file config/staging.env \
  -p 8082:8080 \
  orders-api:1.4.2
```

Both containers use the same image but receive different configurations. The example env files contain only non-sensitive values; passwords and tokens must be provided through separate secret management.

Check the image ID of both containers:

```bash
docker inspect orders-api-dev --format '{{.Image}}'
docker inspect orders-api-staging --format '{{.Image}}'
```

Both image ID values must be identical if both containers were created from the same local image. You can inspect the image name and non-sensitive configuration separately; avoid printing secrets via `docker inspect` or logs.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Every environment must build a different image | Endpoints or environment config are hardcoded in Dockerfile/source | Move values to runtime configuration or a config provider |
| Container still uses default ENV values | Runtime variable not passed or variable name is wrong | Check run/Compose command and mapping to application properties |
| Edited env file but app does not change | Container/process is still running with old environment | Recreate container or use an application-supported reload mechanism |
| Compose reads `.env` but container lacks variables | Confusing Compose interpolation file with service `env_file` | Declare `environment` or `env_file` to pass variables into the container |
| Secret appears in image inspect | Secret was declared via Dockerfile ENV or written to a layer | Remove secret from image, rotate credentials, and use a proper secret provider |
| Secret exposed in build history | Used ARG or RUN command containing token | Use BuildKit secret mount; avoid echoing/copying secrets into layers or logs |
| App starts but cannot connect to database | Wrong DB_HOST/URL, incorrect DNS or network, missing credential | Check non-sensitive config, network, secret mount, and redacted error logs |
| App runs in the wrong environment | APP_ENV overridden by a higher-precedence source | Inspect sources and precedence order of Docker, Compose, and framework |
| Rolled back image but config still fails | Config changed independently of image and is unversioned | Version configuration and coordinate rollbacks |

## 15. Safe Operating Principles

- Use the same image digest across environments when the artifact has not changed.
- Only set general defaults; do not put production-specific endpoints in the image.
- Use `ARG` for non-sensitive build parameters; do not use `ARG` or `ENV` as a secret store.
- Use runtime environment variables for simple, non-sensitive values.
- Use read-only config files or config providers for structured configuration.
- Use a secret manager or access-controlled secret mount for passwords, tokens, and keys.
- Do not commit env files containing secrets or COPY them into images.
- Validate required configuration at startup and do not print secret values to logs.
- Version critical configuration and coordinate rollbacks with the image.
- Have a rotation process for secrets and audit service account access permissions.

## 16. Conclusion

Separating environment configuration from the image allows a built and tested artifact to be reused across multiple environments. The Dockerfile should contain only general defaults and non-sensitive configuration; Docker CLI, Compose, or the orchestration platform supplies specific values when creating containers. `ARG` is for build time, `ENV` creates defaults in the image, and runtime overrides change the configuration of the created container.

Regular configuration and secrets must be managed differently. Environment variables are convenient for many configuration values, but they are not a secret store. Passwords, tokens, and private keys should be supplied via a secret manager or appropriate secret mount, avoiding appearances in images, build history, and logs. Combining validation, versioning, health checks, and rollbacks enables deploying the same image consistently while still meeting each environment's specific requirements.
