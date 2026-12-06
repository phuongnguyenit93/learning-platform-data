# Verifying the Same Image with Multiple Environment Configurations

An application is typically deployed across multiple environments such as development, staging, and production. Each environment may use different API endpoints, databases, log levels, feature flags, and credentials. To verify that differences stem from deployment configuration, development teams should build one well-defined image and run that exact image with each environment's configuration set.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how images package applications and how runtimes create containers from images. This lesson focuses on keeping artifacts consistent across environments, supplying configuration at run time, and designing verification to catch configuration-induced errors without building a separate image per environment.

## 1. Principle: One Artifact, Multiple Runtime Configurations

An image contains the packaged application, runtime, and dependencies. When a container starts, Docker creates a process from the image and supplies runtime settings such as environment variables, mounts, networks, users, and resource limits.

Thus, the same image can be used across multiple environments:

```mermaid
flowchart TD
    A[Source code and build pipeline] --> B[Build one image]
    B --> C[Image identified by digest]
    C --> D[Development]
    C --> E[Staging]
    C --> F[Production]
    D --> G[dev.env / dev config]
    E --> H[staging.env / staging config]
    F --> I[production config and secrets]
```

What must stay constant is the content of the released image. Each environment can provide different configuration values without rebuilding the image simply to swap a database URL or log level.

Example:

| Component | Development | Staging | Production |
|---|---|---|---|
| Image | `team/api@sha256:...` | Same digest | Same digest |
| `APP_ENV` | `development` | `staging` | `production` |
| API endpoint | Dev API | Test API | Live API |
| Database | Dev DB | Staging DB | Production DB |
| Log level | `debug` | `info` | `warn` or `info` |
| Secret | Dev credentials | Staging credentials | Production secrets |

If each environment uses an image built from a different code branch or Dockerfile, staging test results no longer directly prove that the image deployed to production has the same contents. Keeping images immutable separates the question "is the artifact right?" from "is the environment configuration right?".

## 2. Distinguishing Build-Time vs. Runtime Configuration

Dockerfiles offer mechanisms for build time and mechanisms for setting runtime defaults. Distinguish them to avoid baking one environment's configuration into the artifact.

| Mechanism | Timing | Example | Should It Be Used for Per-Environment Config? |
|---|---|---|---|
| `ARG` | During build | `ARG BUILD_VERSION` | Do not use for runtime config; values can affect build contents |
| `ENV` in Dockerfile | Default stored in image | `ENV LOG_LEVEL=info` | Use only for safe, overridable defaults |
| `docker run -e` | At container creation | `-e APP_ENV=staging` | Yes |
| `docker run --env-file` | At container creation | `--env-file config/staging.env` | Yes |
| Bind mount or volume | At container creation | Mount config file at `/etc/app` | Yes |
| Secret mount | When running workload on supporting platforms | Credentials mounted as files | Yes, for sensitive data |

Example Dockerfile setting non-sensitive defaults:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar
ENV LOG_LEVEL=info
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

This image defaults to `LOG_LEVEL=info`. When running in development, it can be overridden to `debug` via `-e LOG_LEVEL=debug`. The value supplied at run time takes effect inside that container without altering the image.

Never use `ARG` or `ENV` to embed passwords, access tokens, private keys, or credentials into an image. Build values can appear in metadata, history, or image layers; runtime env values can also be exposed through Docker API access or inspect output. Secrets must be managed via appropriate mechanisms and granted only to workloads that need them.

## 3. Defining the Application Configuration Contract

Before creating configuration files for each environment, agree on the parameters the application supports. For example, an API service might use:

| Key | Required? | Meaning | Example |
|---|---|---|---|
| `APP_ENV` | Yes | Name of the running environment | `staging` |
| `HTTP_PORT` | Yes or defaulted | Port the application listens on inside container | `8080` |
| `LOG_LEVEL` | Defaulted | Logging level | `info` |
| `API_BASE_URL` | App-dependent | Dependent service endpoint | `https://api.staging.example.test` |
| `DB_HOST` | If using DB | Database hostname within environment network | `db-staging` |
| `DB_NAME` | If using DB | Database name | `payments_staging` |
| `DB_PASSWORD_FILE` | If DB uses auth | Path to file containing password | `/run/secrets/db_password` |
| `FEATURE_NEW_CHECKOUT` | Feature-dependent | Toggle feature flag | `false` |

The application should validate configuration at startup and fail with a clear error when required values are missing, malformed, or incompatible. For example, `HTTP_PORT` must be a valid port number; `APP_ENV` must belong to the supported environment set; URLs must have valid scheme and hostname.

Never silently fall back to production endpoints as defaults when `API_BASE_URL` is missing. For required parameters, failing fast catches misconfigurations right at container startup instead of sending requests to the wrong service.

### 3.1. Establishing Configuration Precedence

Applications can read configuration from multiple sources: hardcoded defaults, config files, environment variables, command-line arguments, or secret files. Define precedence clearly and consistently.

An example convention might be:

1. Safe application defaults.
2. Config file mounted into the container.
3. Environment variables override values in the file.
4. Command-line arguments override last if specified by the application.

This is an application-level convention, not an automatic rule across all frameworks. Document it explicitly in operations docs and test cases where multiple sources declare the same key.

On the Docker CLI side, values passed via `-e` can override matching names from `--env-file`; runtime values also override image `ENV` defaults. With Docker Compose, precedence also depends on `environment`, `env_file`, the `.env` file used for interpolation, and CLI flags. Do not infer Compose precedence from `docker run` rules.

## 4. Creating Separate Configuration Sets per Environment

Non-secret configuration files can be managed in a repository or controlled configuration system:

```text
deploy/
└── config/
    ├── development.env
    ├── staging.env
    └── production.env
```

Example `development.env`:

```dotenv
APP_ENV=development
HTTP_PORT=8080
LOG_LEVEL=debug
API_BASE_URL=https://api-dev.example.test
DB_HOST=db-dev
DB_NAME=payments_dev
FEATURE_NEW_CHECKOUT=true
```

Example `staging.env`:

```dotenv
APP_ENV=staging
HTTP_PORT=8080
LOG_LEVEL=info
API_BASE_URL=https://api-staging.example.test
DB_HOST=db-staging
DB_NAME=payments_staging
FEATURE_NEW_CHECKOUT=true
```

Example `production.env`:

```dotenv
APP_ENV=production
HTTP_PORT=8080
LOG_LEVEL=warn
API_BASE_URL=https://api.example.com
DB_HOST=db-production
DB_NAME=payments
FEATURE_NEW_CHECKOUT=false
```

Hostnames and domains above are illustrative only. Replace them with each environment's actual endpoints. Never put passwords, tokens, or private keys into these files if they are committed to source control.

### 4.1. Passing Environment Files via Docker CLI

Suppose the image has been built and pulled locally. Run the same image with the development config file:

```bash
IMAGE_REF='registry.example.com/team/payments-api@sha256:<digest>'

docker run -d \
  --name payments-dev \
  --env-file deploy/config/development.env \
  -p 18080:8080 \
  "$IMAGE_REF"
```

Run the same image with the staging configuration:

```bash
docker run -d \
  --name payments-staging \
  --env-file deploy/config/staging.env \
  -p 28080:8080 \
  "$IMAGE_REF"
```

The two containers have different names and host ports, yet use the exact same image reference. The application port inside the container stays `8080`; Docker publishes it to different host ports.

If you only need to override one value from the file:

```bash
docker run --rm \
  --env-file deploy/config/staging.env \
  -e LOG_LEVEL=debug \
  registry.example.com/team/payments-api@sha256:<digest>
```

Here, `LOG_LEVEL=debug` is passed via CLI and overrides `LOG_LEVEL` in the environment file. This is handy for testing; production should manage configuration through controlled workflows rather than unrecorded manual overrides.

### 4.2. Passing Config Files via Read-Only Mounts

Some applications read YAML, JSON, TOML, or properties configs. Mount the appropriate file into the container:

```bash
docker run -d \
  --name payments-staging-config \
  --mount type=bind,src="$(pwd)/deploy/config/staging.yaml",dst=/etc/payments/config.yaml,readonly \
  registry.example.com/team/payments-api@sha256:<digest> \
  --config /etc/payments/config.yaml
```

A `readonly` bind mount lets the container process read the file without modifying the source file on the host. The source path must exist on the host and be accessible to the Docker daemon. On Docker Desktop, paths are shared with the Linux backend per Desktop settings.

If the file holds sensitive info, protect the source file, access permissions, and distribution mechanism. A read-only mount stops the container from writing to the file through that mount; it does not encrypt contents or replace a secret management system.

## 5. Managing Secrets Separately from Regular Config

Secrets such as database passwords, signing keys, API tokens, and certificate private keys must be provisioned through controlled mechanisms. Never store secrets in:

- Dockerfile `ARG` or `ENV`.
- Image layers or files copied into the image.
- `.env` files committed to repositories.
- Labels, command-line arguments, or application logs.
- Build scripts or public build outputs.

Applications can read secrets from mounted files. For example, a `DB_PASSWORD_FILE=/run/secrets/db_password` convention lets the application read file contents at that path. How the mount is created depends on the deployment platform: Docker Compose supports `secrets` declarations; Docker Swarm has its own secret mechanism; other orchestration platforms have corresponding mechanisms.

Abbreviated Docker Compose example:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:<digest>
    environment:
      APP_ENV: production
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

This is a local configuration example. Storing and supplying secrets in production must fit the platform, access controls, backups, and credential rotation workflows. Never commit real secret files to a repository.

## 6. Verifying Environments Use the Same Image

Using the same tag is not enough to prove images are identical because tags can be updated to point to different content. Upon release, identify images using immutable digests.

### 6.1. Retrieving the Digest from a Registry

After pushing an image:

```bash
docker buildx imagetools inspect registry.example.com/team/payments-api:1.8.2
```

Record the digest of the released object. Deploy using a reference like:

```text
registry.example.com/team/payments-api@sha256:<digest>
```

Replace `<digest>` with the actual digest returned by the registry. When pulling by digest, the client requests the exact identified content, even if tag `1.8.2` is later moved to another build.

For multi-platform images, the digest may identify an image index containing multiple platform manifests. Each host picks the manifest matching its OS/architecture. If exact variant comparison is needed, record both the platform and the corresponding manifest digest.

### 6.2. Inspecting the Pulled Image

Pull the image by digest:

```bash
docker pull registry.example.com/team/payments-api@sha256:<digest>
```

Inspect the local image's ID and RepoDigests:

```bash
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}} {{.Os}}/{{.Architecture}}' \
  registry.example.com/team/payments-api@sha256:<digest>
```

`RepoDigests` shows registry reference digests when available. `.Id` is the image ID derived from the config digest; it is not necessarily the same as the manifest digest or index digest. Compare matching identifier types.

### 6.3. Checking Image ID of Running Containers

After creating containers in each environment, fetch the image ID used by each container:

```bash
docker inspect --format '{{.Image}}' payments-dev
docker inspect --format '{{.Image}}' payments-staging
```

On the same platform with the same image config, both containers must reference the same image ID. Also inspect OS and architecture when environments may differ in hardware:

```bash
DEV_IMAGE_ID=$(docker inspect --format '{{.Image}}' payments-dev)
STAGING_IMAGE_ID=$(docker inspect --format '{{.Image}}' payments-staging)
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' $DEV_IMAGE_ID
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.Id}}' $STAGING_IMAGE_ID
```

If running across multiple architectures, image IDs or child manifests may differ because the index selects matching variants. In that case, confirm the same released index digest and record each environment's platform-specific manifest digest.

## 7. Designing Tests for One Image Across Multiple Configs

Verification must confirm two things: the image has not changed, and the application behaves properly with each configuration set.

### 7.1. Checking Artifact Consistency

Before running tests:

- Pull the image by the released digest in each environment.
- Confirm the digest and platform are recorded in the release record.
- Confirm container image IDs match if environments share the same architecture.
- Do not rebuild the image during deployment steps merely to inject endpoints or environment names.

### 7.2. Validating Configuration Before Startup

Verify config files and mandatory values:

- Environment name matches the target environment.
- API and database endpoints point to the right hosts.
- Ports inside the container match application config and port publishing.
- Feature flags hold approved values.
- Mounted config files exist and have read permissions.
- Secrets are provisioned at the right paths and never printed in logs.
- No stale environment variables or unexpected overrides exist.

If the application supports a configuration-check command, run it before accepting traffic. Example:

```bash
docker run --rm \
  --env-file deploy/config/staging.env \
  registry.example.com/team/payments-api@sha256:<digest> \
  --check-config
```

`--check-config` is an illustrative command; replace it with the actual flag provided by the application. If no separate check mode exists, validate on startup and refuse to run when config is invalid.

### 7.3. Checking Health and Behavior

After startup, verify:

1. The main process runs cleanly and does not exit immediately.
2. Health checks or readiness endpoints report ready.
3. The application connects to the right database, queue, and dependent APIs.
4. Key business flows work with the environment's configuration.
5. Logs, metrics, and traces carry accurate environment labels and contain no secrets.
6. The application stops cleanly upon receiving stop signals.

A container in the `running` state does not mean the application is ready to serve. Health checks and smoke tests must verify the actual functionality the workload provides.

### 7.4. Test Matrix

| Check | Development | Staging | Production |
|---|---|---|---|
| Image digest | Exact release digest | Same digest | Same digest |
| OS/architecture | Expected platform | Expected platform | Production platform |
| Config validation | PASS | PASS | PASS |
| Database endpoint | Dev DB | Staging DB | Production DB |
| Secret source | Dev credentials | Staging credentials | Secret manager/secret mount |
| Health/readiness | PASS | PASS | PASS post-rollout |
| Smoke test | Dev flows | Production-like suite | Post-deployment checks |
| Logs/telemetry | Right environment | Right environment | Right environment, no leaked secrets |

Not every test must run directly on production. You can test deeply in staging and run bounded smoke tests after a production rollout. The goal is verifying configuration accuracy without causing unintended side effects on live data.

## 8. Example: Deploying the Same Digest with Two Configurations

Suppose the pipeline has built and pushed the image, saving the digest into `IMAGE_REF`:

```bash
IMAGE_REF='registry.example.com/team/payments-api@sha256:<digest>'
```

Run development:

```bash
docker run -d \
  --name payments-dev \
  --env-file deploy/config/development.env \
  -p 18080:8080 \
  "$IMAGE_REF"
```

Run staging:

```bash
docker run -d \
  --name payments-staging \
  --env-file deploy/config/staging.env \
  -p 28080:8080 \
  "$IMAGE_REF"
```

Confirm image IDs:

```bash
docker inspect --format '{{.Image}}' payments-dev
docker inspect --format '{{.Image}}' payments-staging
```

Inspect environment variables passed into the containers (use only with non-sensitive values):

```bash
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' payments-dev
docker inspect --format '{{range .Config.Env}}{{println .}}{{end}}' payments-staging
```

`docker inspect` can display environment values, so never run or share this output publicly if the container holds credentials. For secrets, prefer file mounts and check existence/permissions rather than printing contents.

Call the application's check endpoint:

```bash
curl http://localhost:18080/health
curl http://localhost:28080/health
```

The `/health` path is illustrative only. Use your application's real endpoint and add business tests needed per environment.

## 9. Using Docker Compose for Different Configuration Sets

Docker Compose can describe a single service image and supply different environment files when running separate projects or commands. Basic service example:

```yaml
services:
  api:
    image: registry.example.com/team/payments-api@sha256:<digest>
    ports:
      - "${HOST_PORT}:8080"
    environment:
      APP_ENV: ${APP_ENV}
      LOG_LEVEL: ${LOG_LEVEL}
      API_BASE_URL: ${API_BASE_URL}
      DB_HOST: ${DB_HOST}
```

`development.env` or `staging.env` can supply interpolation values for Compose. Run with the corresponding file:

```bash
docker compose --env-file deploy/config/development.env -p payments-dev up -d
docker compose --env-file deploy/config/staging.env -p payments-staging up -d
```

In this example, `HOST_PORT` must be set to `18080` in `development.env` and `28080` in `staging.env`. Compose's `--env-file` supplies variables for interpolation inside the Compose file. To pass environment variables directly to a service from a file, use `env_file:` under the service or map variables explicitly via `environment:` as shown. Distinguish the interpolation file from the service's `env_file`, as they have different scopes and precedence rules.

Two distinct project names prevent conflicts across container names, networks, and volumes managed by Compose. In practice, configure distinct ports, domains, and resources if both projects run on the same host.

## 10. Controlling Differences Between Environments

Not every configuration difference is equally safe. Classify them:

| Difference Category | Examples | Control Method |
|---|---|---|
| Endpoints and connectivity | API URLs, DB hosts, brokers | Validate hostnames, TLS, and network access |
| Secrets | Passwords, tokens, certificates | Secret manager, mounts, least privilege, and rotation |
| Operational levels | Log levels, sampling, timeouts | Environment-approved values |
| Feature flags | Enabling new features in staging | Record flag state and test relevant branches |
| Resource limits | CPU, memory, replica counts | Load testing and sizing to environment capacity |
| Data | DB schema, seed data | Controlled migrations and separate test data |

If staging uses a different feature flag than production, staging tests do not prove the production branch was tested. Record behavior-affecting differences and add tests accordingly.

Database schemas are also an environment dependency. The same image may require a minimum schema version; deployments must verify migrations and backward compatibility. Avoid running destructive migrations automatically merely because a container started.

## 11. Troubleshooting When the Same Image Behaves Differently

If the same image works in staging yet fails in production, check in order:

1. **Artifact:** confirm digest, image ID, and platform match the release.
2. **Configuration:** compare non-sensitive keys and values; confirm no unexpected overrides.
3. **Secrets:** confirm secrets exist, match expected versions, are readable, and have not expired; never print secret contents.
4. **External dependencies:** verify DNS, networking, TLS, databases, queues, and service access permissions.
5. **Data/schema:** confirm schemas, migrations, data, and feature flags are compatible.
6. **Runtime environment:** check CPU/memory limits, filesystem permissions, timezone, and host architecture.
7. **Application behavior:** read sanitized logs, health checks, metrics, and traces.

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Container exits right on start | Missing required variable, config parse error, or unreadable secret file | `docker logs`, exit code, config validation |
| App connects to wrong database | Incorrect `DB_HOST` or config override | Verify hostname and configuration source precedence in app |
| TLS handshake fails in one environment | Different CA, hostname, certificate, or proxy | Check trust store, expiration, and DNS; do not disable TLS verification |
| Health check fails while process runs | Dependency not ready or flawed readiness logic | Check endpoint, dependency, and health check command |
| Same tag yet different image | Tag updated or host uses stale cache | Compare digests and image IDs; deploy by digest |
| Fails only on one architecture | Image index selects different manifest or incompatible binary | Inspect OS/architecture and manifest digest |
| Production fails post-rollout while staging is fine | Different secrets, schema, feature flags, or network | Compare normalized configs and test production dependencies |

Never post full `docker inspect`, environment, or log outputs to public systems if they might contain secrets. Filter to only the needed fields and redact sensitive values.

## 12. Rollback When New Configuration Fails

When a deployment fails, identify which component to roll back. If the image digest remains valid while the new configuration caused the failure, restore the previous config version without building another image. If the new artifact itself is defective, redeploy the previous image digest alongside its compatible configuration set.

Release records should store:

- Image repository and digest.
- OS/architecture or platform-specific manifest digest.
- Version or checksum of the non-secret configuration set.
- Secret reference version, without recording secret contents.
- Database schema/migration version.
- Smoke test results and rollout timestamp.

Rollbacks must account for compatibility between the older image and the current data schema. An older image might fail against a schema that underwent a breaking migration. Design phased migrations when safe rollback is required.

## 13. Misconceptions to Avoid

**Assuming the same tag always means the same image.** Tags are mutable; use digests to pin released artifacts.

**Assuming changing `APP_ENV` requires building a new image.** If the difference is purely runtime config, pass values at container creation or via config mounts.

**Putting secrets into Dockerfiles or images.** Secrets can persist in layers, metadata, or logs. Use appropriate secret mechanisms.

**Assuming a `running` container means the application works properly.** Health/readiness checks and smoke tests are required.

**Assuming staging tests automatically cover production.** Two environments may differ in secrets, networks, data, schemas, and feature flags; document and verify critical differences.

**Comparing image IDs with manifest digests as if they were the same identifier.** Image IDs derive from config digests; registry digests may be manifest or image index digests.

**Printing the entire environment to debug production.** Output may expose credentials; inspect only non-sensitive fields and mask secrets.

## 14. Repeatable Verification Process

1. Build the image once from a specific commit.
2. Push the image to a registry and record the release digest.
3. Pull the exact digest in each environment.
4. Supply separate runtime configuration sets, managing secrets through proper channels.
5. Verify image digest, image ID, and platform.
6. Validate configuration before receiving traffic.
7. Run health checks, smoke tests, and appropriate integration tests.
8. Record behavior-impacting configuration differences.
9. Save a release record containing full details for traceability and rollback.

## 15. Takeaways

- One immutable image can run across multiple environments by supplying different runtime configurations.
- Distinguish build-time `ARG`, image-default `ENV`, and runtime environment variables passed at container creation.
- Use `--env-file`, `-e`, or config mounts to supply configuration; standardize source precedence.
- Never put secrets into Dockerfiles, image layers, committed config files, or logs.
- Use digests rather than relying solely on tags to confirm identical artifacts.
- Image ID, manifest digest, and index digest are distinct identifiers; verify platforms as well in multi-architecture deployments.
- Verify configuration, secrets, external dependencies, schemas, health, and application behavior in every environment.
- `running` does not mean `ready`; health checks and smoke tests are required.
- Store image digests alongside config and schema versions to support traceability and rollback.

By keeping the image consistent and systematically testing each runtime configuration set, deployment teams can pinpoint whether errors stem from the artifact or the environment, promote the exact same build across stages, and roll back with confidence.
