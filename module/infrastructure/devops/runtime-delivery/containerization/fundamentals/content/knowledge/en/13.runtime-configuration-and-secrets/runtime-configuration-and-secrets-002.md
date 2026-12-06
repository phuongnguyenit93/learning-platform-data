# Passing Configuration Using Environment Variables, Env Files, and Configuration Files

> **Chapter:** Runtime Configuration and Sensitive Information Management

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. One image can be run across multiple environments such as development, staging, and production. To use the same image for those environments, configuration must be passed when creating or starting the container.

Docker provides several ways to pass configuration: environment variables when running a container, files containing key/value pairs, and configuration files mounted into the container's filesystem. Each approach has distinct characteristics regarding data structure, controllability, updates, and security. Choosing the right mechanism keeps images reusable, configuration easy to inspect, and sensitive information properly protected.

## 1. Why Separate Configuration from the Image?

An image should contain the application and the components needed to run it. Values that vary by environment—such as database hostnames, ports, log levels, feature flags, service endpoints, or data paths—should be supplied at deployment time.

For example, the same image `orders-api:2.4` can run across three environments:

| Configuration | Development | Staging | Production |
|---|---|---|---|
| `APP_ENV` | development | staging | production |
| `LOG_LEVEL` | debug | info | warn |
| `DB_HOST` | db-dev | db-stage | db-prod.internal |
| `DB_PORT` | 5432 | 5432 | 5432 |
| `HTTP_PORT` | 8080 | 8080 | 8080 |

If every environment needed a different image merely because of different hostnames or log levels, the build and release process would become complex. Separating configuration from the image allows building one tested artifact and deploying that same artifact with the appropriate configurations.

It is important to distinguish:

- **Image:** the application, runtime, libraries, and immutable filesystem contents of the release version.
- **Runtime configuration:** values supplied when creating or running the container.
- **Persistent data:** data that must survive the container lifecycle, typically stored in volumes or external storage systems.
- **Secret:** sensitive information such as passwords, tokens, private keys, or credentials.

Do not use image layers to store production-specific configuration or secrets. Configuration changes should not require rebuilding the application if the artifact has not changed.

## 2. Three Common Ways to Pass Configuration

| Mechanism | Suitable Data | How to Inject into Container | Key Considerations |
|---|---|---|---|
| Environment variables | Simple values like port, mode, log level, endpoint | `-e`, `--env`, Compose `environment` | Hard to represent nested structures; may be exposed via metadata/process |
| Env file | Multiple environment variables managed as a group | `--env-file`, Compose `env_file` | Must manage file permissions, format, and precedence |
| Configuration file | YAML, JSON, TOML, properties, public certificates, or multi-line config | Bind mount, volume, or Compose config | Must manage paths, read permissions, consistency, and updates |

An application can combine all three. For example, `APP_ENV` and `LOG_LEVEL` are passed via environment variables; an env file holds a group of non-sensitive endpoints; `application.yaml` holds structured configuration. Passwords and tokens require a dedicated secret mechanism; ordinary env files should not be treated as a secure secret store.

## 3. Passing Environment Variables When Running Containers

### 3.1. Using -e or --env

Docker lets you pass individual variables with `-e` or `--env`:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV=production \
  -e HTTP_PORT=8080 \
  -e LOG_LEVEL=info \
  -p 8080:8080 \
  orders-api:2.4
```

The application reads these variables from the process environment. Variables passed at runtime can override `ENV` values declared in the image.

You can use the form without specifying a value:

```bash
docker run -d \
  --name orders-api \
  -e APP_ENV \
  orders-api:2.4
```

In this usage, Docker takes the value of `APP_ENV` from the environment of the Docker CLI process on the invoking machine if that variable is set. If the variable does not exist in the invoking environment, it may remain unset inside the container. Check the shell environment before relying on this form of passing variables.

### 3.2. Declaring Default Values with ENV in Dockerfile

A Dockerfile can set defaults:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src/ ./src/

ENV APP_ENV=production
ENV HTTP_PORT=8080
ENV LOG_LEVEL=info

EXPOSE 8080
CMD ["node", "src/server.js"]
```

`ENV` values are stored in image metadata and are present in the container's environment when it runs. Deployers can override them:

```bash
docker run -d \
  --name orders-api \
  -e LOG_LEVEL=debug \
  orders-api:2.4
```

In the example, `APP_ENV` and `HTTP_PORT` use the image's default values, while `LOG_LEVEL` receives `debug` from runtime.

Only place non-sensitive defaults in the Dockerfile. Do not write passwords, tokens, private keys, or credentials into `ENV`, as they can appear in image metadata and be retrieved with inspect tools.

### 3.3. Distinguishing ARG and ENV

`ARG` and `ENV` serve different purposes:

| Instruction | When Used | Available by Default When Container Runs? |
|---|---|---|
| `ARG` | During image build | No |
| `ENV` | In image and container environment | Yes, unless overridden |

Example:

```dockerfile
ARG BUILD_VERSION=local
ENV APP_ENV=production
LABEL org.example.build-version=$BUILD_VERSION
```

`BUILD_VERSION` is a build parameter, whereas `APP_ENV` is a runtime variable. Do not use `ARG` to pass secrets during builds because values may be stored in metadata, history, or cache depending on how the build runs. For secrets needed during build, use BuildKit's secret mount mechanism.

## 4. Using Env Files with docker run

When there are many variables, passing individual `-e` flags can make commands long and hard to manage. `--env-file` allows reading key/value pairs from a file.

Example creating `config/production.env`:

```dotenv
APP_ENV=production
HTTP_PORT=8080
LOG_LEVEL=warn
DB_HOST=db-prod.internal
DB_PORT=5432
FEATURE_CHECKOUT_V2=true
```

Run the container:

```bash
docker run -d \
  --name orders-api \
  --env-file ./config/production.env \
  -p 8080:8080 \
  orders-api:2.4
```

Docker reads the lines in the file and injects the variables into the container's environment. Env files should be stored outside the image and supplied from the deployment directory or pipeline configuration system.

Multiple files can be specified:

```bash
docker run -d \
  --name orders-api \
  --env-file ./config/common.env \
  --env-file ./config/production.env \
  orders-api:2.4
```

When a variable appears in multiple env files, a file specified later can override earlier values. Values passed directly with `-e` take higher precedence than values in `--env-file`. Document file ordering clearly and avoid unnecessary duplicate variables to prevent operational confusion.

### 4.1. Env File Writing Rules

Use a simple format:

```dotenv
# HTTP configuration
APP_ENV=production
HTTP_PORT=8080

# Application options
LOG_LEVEL=info
FEATURE_REPORTS=false
```

Notes:

- Each line represents one variable in `KEY=VALUE` format.
- Blank lines and comments help group configuration.
- Variable names should be consistent, typically uppercase with underscores.
- Do not place arbitrary whitespace around variable names.
- Values containing special characters, spaces, or quotes must follow the parser rules of the tool being used.
- Do not assume every env file parser shares identical escaping, quoting, or interpolation rules.

With `docker run --env-file`, keep the format simple and verify against the deployed Docker CLI version. Docker Compose's env file syntax adds rules for quoting and interpolation; do not copy a complex file across tools without checking how each parses it.

### 4.2. Empty Values vs. Unset Variables

These two cases have different meanings:

```dotenv
OPTIONAL_LABEL=
```

The variable `OPTIONAL_LABEL` is set with an empty string value. This differs from the variable not existing in the environment at all. The application must clearly define whether an empty value means disabling a feature, using a default, or treating it as invalid configuration.

Do not use an empty variable to represent multiple different states if the application lacks a clear convention. You can use an explicit value like `FEATURE_ENABLED=false` or omit the variable so the application applies its default, depending on the design.

## 5. Passing Configuration with Docker Compose

Compose helps declare configuration alongside services in a single YAML file. Example:

```yaml
services:
  api:
    image: orders-api:2.4
    ports:
      - "8080:8080"
    environment:
      APP_ENV: production
      HTTP_PORT: "8080"
      LOG_LEVEL: info
    env_file:
      - ./config/common.env
      - ./config/production.env
```

The `environment` field declares variables directly for the container. The `env_file` field loads multiple variables from files. If the same variable appears in both `environment` and `env_file`, the value in `environment` takes precedence.

List format can also be used:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      - APP_ENV=production
      - HTTP_PORT=8080
```

Mapping syntax is usually easier to read when there are many variables and has less risk of confusion between `=` signs and values. Whichever form you use, verify the final rendered configuration before deploying.

### 5.1. Distinguishing .env and env_file in Compose

These two concepts are easily confused:

- A `.env` file next to the Compose file typically provides variables for Compose to interpolate values in `compose.yaml`.
- The `env_file` field on a service injects variables from a file into the container's environment.
- The `environment` field directly declares variables the container receives.

Example `.env` file used for interpolation:

```dotenv
IMAGE_TAG=2.4
DEPLOY_ENV=staging
```

Compose file:

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      APP_ENV: "${DEPLOY_ENV}"
      LOG_LEVEL: info
```

In this example, `DEPLOY_ENV` is used by Compose to construct the `APP_ENV` value in the service configuration. Having a `.env` file does not automatically put every line in that file into the container's environment. To inject variables from a file into the container, declare `env_file` or `environment`.

You can view the rendered configuration with:

```bash
docker compose config
```

This command is useful for catching unset interpolation variables or final values that differ from expectations. However, its output can display sensitive configuration values that were interpolated. Do not share these logs or outputs publicly if the configuration file contains secrets.

### 5.2. Configuration Precedence in Compose

When a variable is declared in multiple places, Compose applies a precedence order. For typical usage, remember:

1. Values passed with `docker compose run -e` for a one-off run command.
2. Values interpolated from the shell or `.env` into `environment` or `env_file`.
3. Values declared directly in `environment`.
4. Values from `env_file`.
5. Default `ENV` values in the image.

Details also depend on how the variable is declared, whether it is interpolated, and which Compose command is used. When conflicts occur, inspect the effective configuration with `docker compose config` and the actual environment inside the container instead of guessing from a single file.

Place each variable in a single primary source whenever possible. If overrides are unavoidable, document the sources and precedence order in deployment documentation.

## 6. Using Configuration Files for Structured Data

Environment variables work well for simple values. When configuration has multiple groups, lists, nested structures, or needs to preserve formatting, a configuration file is usually easier to manage.

Example `config/application.yaml`:

```yaml
server:
  port: 8080
  shutdown: graceful

logging:
  level: info
  format: json

database:
  host: db-prod.internal
  port: 5432
  name: orders

features:
  checkoutV2: true
  reportExport: false
```

Mount the file into the container in read-only mode:

```bash
docker run -d \
  --name orders-api \
  --mount type=bind,source="$(pwd)/config/application.yaml",target=/etc/orders/application.yaml,readonly \
  -e CONFIG_FILE=/etc/orders/application.yaml \
  -p 8080:8080 \
  orders-api:2.4
```

The application reads the file from `/etc/orders/application.yaml`. Bind mounting allows changing configuration without rebuilding the image. Use read-only mode if the application only needs to read the file to reduce the risk of overwriting configuration on the host.

The bind mount source path must exist on the host machine or the daemon environment performing the mount. With a remote Docker daemon, the path is resolved on the machine running the daemon, not necessarily the machine running the Docker CLI. On Windows or macOS, path syntax and folder sharing permissions depend on Docker Desktop.

### 6.1. Using Compose to Mount Configuration Files

```yaml
services:
  api:
    image: orders-api:2.4
    environment:
      CONFIG_FILE: /etc/orders/application.yaml
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /etc/orders/application.yaml
        read_only: true
    ports:
      - "8080:8080"
```

Relative paths are resolved relative to the Compose file location according to Compose rules. Verify the project directory and that the file is mounted properly before running the service.

If the application needs multiple files, you can mount the entire configuration directory:

```yaml
services:
  api:
    image: orders-api:2.4
    volumes:
      - ./config:/etc/orders:ro
```

Mount only the necessary files. Mounting a broad directory might accidentally expose `.env` files, private keys, or unrelated development data to the container.

### 6.2. Separating Default Configuration and Environment Configuration

You can place non-sensitive default configuration inside the image, then mount an environment-specific override file. For example:

```text
/etc/orders/
├── application-default.yaml
└── application.yaml
```

The application can load the default file first and then load the override file. This order is determined by the framework or application code; Docker only mounts files and does not merge configurations automatically.

Document precedence rules at the application level, for example:

- Defaults in the application.
- Default file inside the image.
- Mounted environment file.
- Environment variables.
- Command-line arguments.

There is no universal order applied automatically across all frameworks. Define the order in the application and test when the same key appears in multiple sources.

## 7. Reading and Validating Configuration in the Application

The application should have a centralized configuration-loading step at startup. Individual modules should not read the environment independently and set defaults inconsistently.

Node.js example:

```javascript
function readConfig(env) {
  const port = Number(env.HTTP_PORT ?? "8080");
  const logLevel = env.LOG_LEVEL ?? "info";
  const appEnv = env.APP_ENV ?? "development";

  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("HTTP_PORT must be an integer from 1 to 65535");
  }

  const allowedLevels = new Set(["debug", "info", "warn", "error"]);
  if (!allowedLevels.has(logLevel)) {
    throw new Error("LOG_LEVEL is invalid");
  }

  return Object.freeze({
    port,
    logLevel,
    appEnv
  });
}

const config = readConfig(process.env);
```

This example illustrates type conversion and validation. Environment variables are always strings; `"false"` does not automatically become boolean `false`, and `"5432"` does not automatically become a number. The application must parse them explicitly.

For configuration files, validate the schema before opening listeners or accepting work. If required fields are missing or values have invalid formats, stop startup with a clear message identifying the key name and reason, without logging secret values.

### 7.1. Default Values vs. Required Values

Categorizing variables:

| Type | Examples | Handling |
|---|---|---|
| Required | `DB_HOST`, `DB_NAME` | Refuse to start if missing |
| Safe defaults | `HTTP_PORT`, `LOG_LEVEL` | Use documented default value |
| Boolean | `FEATURE_EXPORT` | Parse using explicit conventions; do not treat any non-empty string as true |
| Bounded numbers | `DB_POOL_SIZE` | Parse integer and check min/max bounds |
| Lists | `ALLOWED_ORIGINS` | Specify delimiter and whitespace handling |
| File paths | `CONFIG_FILE` | Verify file existence and read permissions |

Do not use fake defaults for required configuration. For example, defaulting to `DB_HOST=localhost` when the variable is missing can cause the application to connect to the wrong database and make errors harder to detect.

### 7.2. Do Not Log the Entire Environment

Log sanitized configuration:

```javascript
console.log({
  appEnv: config.appEnv,
  port: config.port,
  logLevel: config.logLevel
});
```

Do not log the entire `process.env`, env file contents, or configuration objects containing passwords and tokens. If diagnostics are needed, log only key names, presence/absence status, or values masked according to explicit rules.

## 8. Should Env Files and Config Files Be Inside the Image?

Normally, environment-specific configuration should be supplied at deployment time. Do not put `production.env` or `application-production.yaml` containing internal endpoints and sensitive information into a shared image.

Some non-sensitive default configuration can be packaged in the image so the application has initial values. For example, schema files or `application-default.yaml` containing only general defaults. Actual environment configuration files are mounted or passed at runtime.

Do not copy a `.env` file into the image and rely on deleting it later. If a file is written in an earlier layer, deleting it in a later layer does not remove the data from earlier layers. Furthermore, image history, metadata, and caches can expose improperly packaged data.

You can add `.dockerignore` rules:

```text
.env
.env.*
config/production.env
secrets/
*.key
*.pem
```

Adjust according to your build process if there are public certificates that need to be included in the image. `.dockerignore` keeps files out of the build context, but does not replace secret management, repository access controls, or artifact scanning.

## 9. Protecting Secrets: Do Not Treat Env Files as Secret Stores

Database passwords, API tokens, private keys, and credentials must be managed as secrets. Regular env files are merely a convenient way to load variables; the files can still be read by anyone with host access, accidentally committed, or copied into logs/backups.

Environment variables also carry risks:

- They can appear in `docker inspect` under container configuration.
- They can be inherited by child processes.
- They can be written to logs or crash dumps if the application dumps the environment.
- They can be exposed through monitoring tools or overly broad host permissions.

With Docker Compose, you can declare secrets as mounted files:

```yaml
services:
  api:
    image: orders-api:2.4
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Inside the container, the secret is provided as a file via Compose's mechanism, typically at `/run/secrets/db_password`. The application can read that file instead of receiving the password through an environment variable.

With Docker Swarm, secrets have their own management mechanism and are provided to services as files inside the container. Distinguish Swarm secrets from local Compose file-backed secrets: protection levels, storage, and management depend on the platform. Do not assume a local file is automatically encrypted or protected like a secret manager.

Applications may support `_FILE` variable conventions such as `DB_PASSWORD_FILE=/run/secrets/db_password`, though this is a convention implemented by the image or application, not automatic behavior in every image. Check the image documentation and configuration-loading code before using it.

## 10. Updating Configuration While a Container Is Running

Modifying an env file on the host does not automatically change the environment of a running process. The environment is established when the container is created and started. To apply new environment values, you usually need to recreate the container.

With Compose:

```bash
docker compose up -d --force-recreate api
```

This command recreates the service container using the current configuration. Ensure data that needs to persist resides in volumes or durable storage; the container's ephemeral writable layer may be lost when the container is replaced.

For bind-mounted configuration files, file contents on the host may be visible inside the container depending on filesystem behavior, but the application will not necessarily reload them automatically. Three common approaches are:

1. **Restart the service/container:** the application re-reads the file on startup.
2. **Controlled reload:** the application receives a signal or management endpoint call to reload configuration.
3. **File watching:** the application watches for changes, validates the new file, and switches to the new configuration.

Do not overwrite a configuration file while it is being read in a way that could cause the application to see partial contents. Write a new file and perform an atomic replacement if the OS and mount mechanism support it, or deploy versioned configs with a controlled restart.

When configuration changes affect connection pools, database endpoints, or security policies, have a transition and rollback procedure. Not all configuration is safe to hot-reload.

## 11. Complete Deployment Example with Docker Compose

Project structure:

```text
orders-service/
├── compose.yaml
├── config/
│   └── application.yaml
├── env/
│   ├── common.env
│   └── production.env
└── secrets/
    └── db_password.txt
```

`env/common.env`:

```dotenv
HTTP_PORT=8080
LOG_LEVEL=info
DB_HOST=db.internal
DB_PORT=5432
```

`env/production.env`:

```dotenv
APP_ENV=production
LOG_LEVEL=warn
DB_NAME=orders
```

`config/application.yaml`:

```yaml
server:
  port: 8080
logging:
  format: json
database:
  connectTimeoutSeconds: 5
```

`compose.yaml`:

```yaml
services:
  api:
    image: orders-api:2.4
    restart: unless-stopped
    env_file:
      - ./env/common.env
      - ./env/production.env
    environment:
      CONFIG_FILE: /etc/orders/application.yaml
      APP_ENV: production
    volumes:
      - type: bind
        source: ./config/application.yaml
        target: /etc/orders/application.yaml
        read_only: true
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

In this configuration:

- `env_file` provides groups of environment variables in order.
- `environment` sets explicit variables and overrides identically named variables in env files.
- `CONFIG_FILE` points to the mounted YAML file.
- The configuration file is mounted read-only.
- The database password is mounted via a secret file rather than written directly in an env file.
- The host port binds only to loopback so a reverse proxy or host process can access it.

Adjust the example for your actual image, framework, and Compose platform. If the application does not support reading secrets from a file, add a secret-loading adapter or use an appropriate secret manager. Do not assume the `secrets` field protects local files to the same degree as a centralized secret management system.

Verify configuration before running:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose logs api
```

Avoid putting rendered configuration output into shared logs if it contains sensitive information.

## 12. Troubleshooting Runtime Configuration

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Application uses defaults even though env file is set | File was not passed to container or path is wrong | Check `docker run`/Compose and actual environment |
| Variable has an empty value | Variable is set with empty value or interpolation has no value | Check variable source and defaults |
| Value from env file is not used | `environment` or `-e` overrides it | Check precedence |
| Compose does not substitute variables in YAML | Confused `.env` with `env_file`, or variable is unset | Run `docker compose config` in a secure environment |
| Cannot read config file | Wrong mount path, missing file, or insufficient permissions | Check mount and read permissions inside container |
| File changed but app configuration did not change | App does not auto-reload or environment was fixed at start | Restart or implement a reload mechanism |
| Container runs locally with wrong production config | Wrong env file or Compose override for the environment | Check selected file and rendered configuration |
| Secret appears in inspect/logs | Secret passed via environment or logged | Switch to secret file/secret manager and remove sensitive logs |
| Boolean value behaves unexpectedly | App parses strings improperly | Parse `true`/`false` explicitly and reject unknown values |
| Config has errors yet app still starts | Missing validation or unsafe defaults | Validate schema and fail fast when required config is invalid |

### 12.1. Useful Verification Commands

View container environment variables:

```bash
docker exec orders-api printenv
```

This command may display secrets if the application passes secrets through the environment. Use only in controlled environments and avoid saving output into logs or public tickets.

View container configuration metadata:

```bash
docker inspect --format '{{json .Config.Env}}' orders-api
```

Check mounts:

```bash
docker inspect --format '{{json .Mounts}}' orders-api
```

Inspect files inside the container if the image includes a shell:

```bash
docker exec orders-api sh -c 'ls -l /etc/orders && test -r /etc/orders/application.yaml'
```

Distroless or scratch images may lack a shell and the `printenv` utility. In such cases, use a safe diagnostic endpoint on the application, sanitized logs, or inspect tools from the host.

## 13. Principles for Naming and Organizing Configuration

To keep configuration maintainable across environments:

- Use consistent variable names, e.g., `DB_HOST`, `DB_PORT`, `HTTP_PORT`, `LOG_LEVEL`.
- Group variables by function and document their meaning, data type, default, and valid values.
- Split files by environment, but avoid duplicating the entire shared configuration into every file.
- Set only safe defaults; required variables must be validated.
- Store only non-sensitive configuration in the repository.
- Set appropriate read permissions on env/config files for the deployment account.
- Do not include production environment files in the build context or image.
- Document configuration sources and override order clearly.
- Validate configuration in the pipeline before deploying.
- Record config version or checksum to trace deployments.

If there are multiple services, avoid using one giant env file containing every variable for the entire system. Each service should receive only the variables it needs. This reduces coupling and limits exposure if one container is compromised or accessed without authorization.

## 14. Pre-Deployment Checklist

Before running containers in a real environment, confirm:

- [ ] The image contains no environment-specific configuration or secrets.
- [ ] Environment variables are properly set at runtime or in Compose.
- [ ] `.env` used for interpolation is distinguished from `env_file` providing variables to the container.
- [ ] Env files have the correct format, correct paths, and protected read permissions.
- [ ] Override order among image `ENV`, env files, and `environment` is clear.
- [ ] Configuration files are mounted at the right location and read-only if only read access is needed.
- [ ] The application parses data types and validates values at startup.
- [ ] Required variables are not replaced by unsafe fake defaults.
- [ ] Secrets are supplied via a secret manager or appropriate secret files.
- [ ] Logs and diagnostic tools do not leak sensitive values.
- [ ] A restart/recreate or reload procedure for configuration changes is established.
- [ ] A rollback path to a known-working configuration exists.

## 15. Conclusion

Environment variables suit simple runtime values; env files help manage groups of variables; configuration files suit structured data that needs to be mounted into the filesystem. Docker Compose provides `environment`, `env_file`, `.env` for interpolation, and volume mounts to coordinate configuration sources.

Separate environment configuration from the image, establish a clear precedence order, validate types and values in the application, and manage secrets with dedicated mechanisms. When configuration changes, choose controlled recreate or reload and verify the effective configuration before accepting traffic. This approach allows the same image to be deployed consistently across multiple environments and makes incident tracing much easier.
