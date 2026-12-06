# Externalizing Configuration from Images and Logging to stdout/stderr

A team packages a Java API into the image `company/api:1.4.0`. When deploying to staging, they edit the Dockerfile to set the staging database address and build a new image. When promoting to production, they edit the Dockerfile again to insert the production database address and password, then rebuild. Each environment ends up with **a different image**, making it hard to trace which artifact was tested; passwords risk leaking into layers and metadata. Meanwhile, the application writes errors to `/app/logs/error.log` inside the container: when the container is recreated, operators cannot inspect error history via `docker logs` and can lose files without proper storage.

Two architectural changes solve most of these problems:

1. **Images should contain only the application and non-sensitive defaults.** Environment-specific configuration is injected **at container creation time** through environment variables, mounted files, Compose configs, or proper secrets.
2. **Applications emit logs to standard process streams:** normal operational events typically to **stdout**; errors and critical diagnostics to **stderr**. Docker Engine collects these streams via a logging driver so operators can inspect them with `docker logs`/`docker compose logs` or forward them to centralized logging infrastructure.

This lesson belongs to the **Application Containerization** chapter of the Docker module covering Docker Engine, images, containers, volumes, networking, Dockerfiles, BuildKit, Compose, operations, and supply-chain security. The focus is on **separating configuration from images** and **container-native logging**, without confusing configuration with persistent state or treating logs as a storage backend themselves.

**After this lesson**, you should be able to design configuration flows, choose appropriately among env vars, files, and secrets, distinguish `.env` from `env_file`, write Dockerfiles without hardcoded environments or embedded secrets, configure applications to log to stdout/stderr, inspect logging drivers and rotation, apply configuration changes during deployment, and troubleshoot missing logs or logs lost during recreation.

## 1. Architectural Principle: One Image, Many Environments

### 1.1. The Image Is a Built Artifact; Configuration Is a Runtime Input

A Docker image should be testable in CI, stored in a registry by version/digest, and then **deployed as the exact same artifact** into development, staging, and production, provided CPU/OS architecture and dependencies match.

~~~mermaid
flowchart TD
    SRC["Source + Dockerfile + lockfiles"] --> BUILDKIT["BuildKit: build/test/scan"]
    BUILDKIT --> REG["Registry: fixed image tag/digest"]
    REG --> DEV["Development container"]
    REG --> STAGE["Staging container"]
    REG --> PROD["Production container"]
    DEV_CFG["Dev config & dedicated secrets"] --> DEV
    STG_CFG["Staging config & dedicated secrets"] --> STAGE
    PRD_CFG["Production config & dedicated secrets"] --> PROD
    DEV --> LOG["stdout/stderr → Docker logging driver"]
    STAGE --> LOG
    PROD --> LOG
~~~

What varies across environments is **runtime input**, not the compiled binaries inside the image:

| Component | Where Should It Live? | Why? |
|---|---|---|
| Compiled source, libraries, runtime | Image | Enables consistent artifact testing and release |
| Internal listening port, when environment-independent | Can have a non-sensitive default in the image | Reduces repetitive config; runtime can still override if supported |
| Database URL, API endpoints, environment feature flags | External environment vars or config files | Varies by deployment target without rebuilding |
| Passwords, API keys, private keys | Secret store/Compose secrets or protected secret delivery | Limits credential exposure in images and metadata |
| Uploads, databases, persistent state | Appropriate volume/storage service | Container recreation does not wipe data that must survive |
| Operational and error logs | stdout/stderr collected by logging driver and shipped to backend | Observable via Docker and centralized logging |
| Build/package manager caches | BuildKit cache or controlled cache mechanism | Speeds up builds; not a place for runtime secrets |

### 1.2. What Happens If Environment Config Is Baked into the Image?

Example to **avoid**:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/api.jar /app/api.jar
ENV DB_HOST=database.production.internal
ENV DB_PASSWORD=example-password-do-not-use
CMD ["java", "-jar", "/app/api.jar"]
~~~

Consequences:

- The image is tied to production, making it hard to test that exact artifact in staging.
- `DB_PASSWORD` can appear in image metadata, container environments, and inspection tools.
- Rotating a password or changing a URL forces build/image edits, complicating pipelines.
- Copying the image to another registry or host spreads unnecessary sensitive data.
- Deleting a secret line from the Dockerfile later **does not erase traces** from old images, build history, caches, registries, or logs; exposed credentials must be audited and rotated.

Use an image whose operational parameters are supplied at runtime:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 build/libs/api.jar /app/api.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/api.jar"]
~~~

The JAR paths are illustrative; Maven/Gradle projects may output elsewhere, and many apps need multi-stage builds. At runtime, supply `DB_HOST` and secrets via the deployment system instead of baking production values into the image.

### 1.3. Immutability Does Not Mean Unconfigurable

An "immutable image" means you should not manually mutate image or container contents to prepare each environment. **Containers still receive runtime configuration**, such as:

- Environment variables.
- Read-only mounted files.
- Startup commands and arguments.
- Secret files.
- Service discovery/DNS and networking.
- Cgroup resources, healthchecks, and logging policies provided by Engine/Compose.

One image can run with many different configurations. To achieve reproducibility, track both the **image digest and deployment configuration**—not only the image tag.

## 2. Choosing a Configuration Mechanism: Env, File, Config, or Secret?

### 2.1. Decision Table

| Need | Suitable Mechanism | Key Considerations |
|---|---|---|
| `APP_ENV=staging`, `LOG_LEVEL=INFO`, feature toggles | Environment variables | Easy to configure, but visible via inspect/process/debug logs |
| Multi-field/multi-line settings, JSON/YAML structure | Read-only bind mount or Compose `configs` | App must read the exact target path; verify permissions/format |
| Non-sensitive config shared across services | Compose `configs` if supported by backend | File mount; does not automatically hot-reload the app |
| Sensitive passwords/keys/certificates | Compose `secrets`, secret manager, secure provisioning | App must read from file; protect source and rotation |
| Uploads, databases, queue state | Named volumes or persistent storage | These are **data**, not config or logs |
| Parameters needed only at compile/build time | Non-sensitive `ARG`, BuildKit secret mounts for credentials | Never put build secrets into layers or `ENV` |

A real setup often combines **multiple mechanisms**: environment variables select modes or paths, a mounted file holds structured configuration, and a secret file delivers credentials.

### 2.2. Distinguishing Configuration, Secrets, and State

- **Configuration:** alters application behavior across environments (e.g., `APP_MODE=production`, endpoint lists, log levels).
- **Secret:** information that grants unauthorized access if exposed (e.g., tokens, passwords, private keys). A secret is **a special class of configuration input requiring extra protection**, not just "another env var."
- **State/data:** information created or mutated by the app over time (e.g., PostgreSQL records, uploaded files, queue offsets). Never treat durable state as a config file copied into the image.
- **Logs:** streams of events for observability and investigation; poorly designed logs can leak sensitive data, so access and retention policies also apply.

Do not dump everything into a bind mount at `/app`. That can shadow image binaries, complicate permissions, and blur the boundary between an immutable artifact and runtime state.

## 3. Passing Runtime Configuration with `docker run -e`

### 3.1. Supplying Non-Sensitive Environment Variables

~~~bash
docker run --rm \
  -e APP_ENV=staging \
  -e LOG_LEVEL=INFO \
  alpine:3.21 \
  sh -c 'printf "app=%s level=%s\n" "$APP_ENV" "$LOG_LEVEL"'
~~~

Expected output:

~~~text
app=staging level=INFO
~~~

Docker injects these key/value pairs into the container process environment at **container creation time**. The application must read them via language/framework APIs such as `System.getenv("APP_ENV")` (Java), `process.env.APP_ENV` (Node.js), or `os.getenv("APP_ENV")` (Python).

**Subsequent changes to host variables do not automatically propagate into a running container.** Restarting the same container still uses the configuration captured when it was created.

### 3.2. Supplying Multiple Variables via `docker run --env-file`

File `runtime.env` using demo values only:

~~~dotenv
APP_ENV=staging
LOG_LEVEL=DEBUG
WELCOME_MESSAGE=hello-from-env-file
~~~

Run:

~~~bash
docker run --rm --env-file ./runtime.env \
  alpine:3.21 \
  sh -c 'printf "app=%s\n" "$APP_ENV"'
~~~

Note that dotenv parsing syntax can differ between `docker run --env-file` and **Docker Compose CLI interpolation**. Do not assume the plain Docker CLI interprets `${VAR}` expressions, multi-file merges, or quoting identically to Compose.

### 3.3. Why Avoid Environment Variables for High-Sensitivity Secrets?

Environment variables are convenient, not an absolute security boundary:

- Users with sufficient privileges on the Docker host can view container configuration (e.g., `docker inspect ... .Config.Env`).
- Applications can accidentally dump the entire environment into logs or crash reports.
- Variables can be inherited by child processes.
- Some monitoring or troubleshooting tools may capture environment variables if configured carelessly.
- Credentials can end up in CI logs, shell history, or backed-up `.env` files.

Never pass production passwords via `docker run -e PASSWORD=...` on shared terminals, as commands enter shell history and process listings. When an application supports secret files, prefer a managed secrets mechanism.

## 4. Docker Compose: Two Variable Stages Commonly Confused

Docker Compose uses both **Compose model interpolation sources** and **actual container environment sources**. These two groups are not the same.

### 4.1. `.env` and `docker compose --env-file`: Compose Model Interpolation

Example `.env` file:

~~~dotenv
IMAGE_TAG=1.3.0
HOST_PORT=18082
~~~

In `compose.yaml`:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${HOST_PORT:-18082}:8080"
~~~

Compose interpolates `IMAGE_TAG` and `HOST_PORT` to **select the image and host port**. However, those two variables **are not automatically passed to the container process** unless declared under the service's `environment` or `env_file`.

Understand precedence: shell environment variables typically **take precedence over** `.env` and interpolation files. A stray `IMAGE_TAG=latest` in your shell or CI runner can cause Compose to deploy a different artifact. Verify with:

~~~bash
docker compose config
docker compose config --environment
~~~

**Warning:** Both commands can display interpolated config or secret values. Never print them verbatim to public logs.

### 4.2. Service `env_file`: The Container's Environment

Example:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    env_file:
      - ./runtime.env
    environment:
      LOG_LEVEL: WARN
~~~

If `runtime.env` sets `LOG_LEVEL=DEBUG`, the literal `environment.LOG_LEVEL=WARN` **overrides** the value from `env_file`. In Compose, a key defined under `environment` takes precedence over `env_file`, even when empty or unresolved per applicable rules.

With multiple `env_file` entries, later files can override keys from earlier ones. Dockerfile `ENV` acts only as a lower-priority default relative to runtime sources.

### 4.3. Is a Service `env_file` a Secret Store?

**No.** `env_file` organizes runtime variables, yet every key/value still becomes part of the container's environment. Use it for non-sensitive settings or where organizational controls accept the risk; for critical credentials, use secrets or a secret manager.

### 4.4. Requiring Mandatory Variables

Example:

~~~yaml
environment:
  APP_ENV: "${APP_ENV:?APP_ENV must be set and non-empty}"
~~~

The `:?` syntax requires the variable to **be set and non-empty** before Compose builds the model. This fails fast if CI misses a deployment variable. It does not validate business semantics; the application must still validate inputs (URLs, ports, log levels, enums, network ranges, etc.).

Never use defaults like `${APP_ENV:-development}` in production if a missing variable could silently switch the app into an unsafe mode.

## 5. External Config Files via Read-Only Bind Mounts

Java/Spring apps, Nginx, and services reading JSON/YAML or certificates often require files rather than env strings.

### 5.1. Mounting a Config File into a Container

Assume `/srv/api/config/application.yml` exists on the Docker Engine host. Use:

~~~bash
docker run --rm \
  --mount type=bind,source=/srv/api/config/application.yml,target=/run/config/application.yml,readonly \
  -e APP_CONFIG_FILE=/run/config/application.yml \
  alpine:3.21 \
  sh -c 'test -f "$APP_CONFIG_FILE" && echo "config-file-present"'
~~~

This is a **syntax example**, not a command guaranteed to run on every host: `/srv/api/config/application.yml` must exist on the **Docker Engine host**, be a regular file, and have appropriate read permissions. There is no need to copy this config file into the image.

`--mount type=bind` normally **errors if the source path does not exist**, whereas `-v /host/missing:/container/path` can create a new **host directory** at a missing source and cause a file-vs-directory error. For required files, prefer fail-fast behavior and pre-deployment checks on existence and file type.

### 5.2. `readonly` Controls Writes—It Is Not Encryption or Access Secrecy

Mounting `readonly` prevents the app from writing to the file through the mount, but:

- The source file still exists and is managed on the host; host permissions, backups, and access controls must still be sound.
- Processes with read permission can still **read the contents**, so `readonly` does not replace secret protection.
- Special container privileges, namespaces, or misconfigured host setups introduce separate risks; never add `--privileged` or mount the Docker socket for a config-reading app.
- On Docker Desktop, host paths are shared into a Linux VM/WSL via a backend, and file-sharing permissions can behave differently.
- With a remote Docker Engine, the source path resides on the **remote host** and is not automatically uploaded from the CLI machine.

### 5.3. Config Files and Runtime Updates

Changing a file on the host **does not mean the app automatically reloads configuration**:

1. **App reads the file only at startup:** requires restarting the process/container or triggering an app-level reload.
2. **App re-reads the file per request:** can see updated contents (if the filesystem/mount exposes them), though partial/half-written reads must be avoided.
3. **App watches the file:** must support change notifications/reloading properly and be tested on Docker Desktop/Linux; never assume filesystem events cross host ↔ VM identically to native Linux.
4. **Single-file bind mount:** if the host replaces the file via an **atomic rename/replacement**, the container may still see the old inode rather than the new contents. For hot reload, consider mounting the **parent directory** and reopening the path, or recreating the container cleanly.

A reliable option for significant changes is **provisioning a new versioned config, performing a controlled recreate, and verifying health**. Never assume editing a host file updates every running instance.

### 5.4. Separate Directories and Permissions

Mount into a dedicated path such as `/run/config` or `/etc/myapp` rather than mounting over `/app`, which would shadow binaries and libraries inside the image.

For non-root container users, host config files need read permissions matching the effective UID/GID. Never resolve `Permission denied` with `chmod -R 777` or by running the application as root by default.

## 6. Compose `configs` and `secrets`: Two Different Purposes

### 6.1. `configs` for Configuration Data

Example of a service needing a **non-sensitive** config file:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    configs:
      - source: api_settings
        target: /run/config/settings.yaml

configs:
  api_settings:
    file: ./config/settings.yaml
~~~

Compose delivers the config contents as a file to the service per backend and version support. The application must read the specified target path. Using `configs` makes it explicit that **this is runtime configuration**, not a file copied into the image.

In local Docker Compose, file-backed configs may be implemented via a bind-mount-like mechanism; attributes like `uid`/`gid`/`mode` have backend-dependent support limits. Do not assume Compose `configs` act as a secret manager or automatic hot-reload mechanism.

### 6.2. `secrets` for Sensitive Credentials

Example:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

The application must **support reading from `/run/secrets/db_password`**; Docker does not automatically interpret `DB_PASSWORD_FILE` for every framework. In local Docker Compose, file-backed secret sources remain stored on the host as files, so file permissions and backups must be protected. Do not assume it provides encrypted storage equivalent to a dedicated secret manager.

**Never assume a secret cannot leak**: an app can still log secret file contents, diagnostic endpoints, or exception details. Apply least privilege, restrict Docker API access, use proper encryption/storage, and rotate credentials.

### 6.3. Should You Embed a Config File in the Image for "Convenience"?

You may include **non-sensitive default config** in the image, provided production configuration can override it cleanly and the image is not coupled to one environment. If defaults affect security (debug mode, guest access, trusting all TLS certificates), ensure production **cannot fall back to unsafe defaults** when runtime config is missing.

A solid safeguard is making the app **fail fast** on missing required production variables or files, logging a clear error without printing secret values.

## 7. Why Are stdout/stderr the Natural Log Sinks for Containers?

### 7.1. Log Files Inside Containers Create Risks

If an application writes only to `/app/logs/app.log` inside the writable layer:

- `docker logs` does not automatically read arbitrary files in the container filesystem.
- When Compose recreates the container, the old writable layer may be removed along with the instance, losing unshipped log files.
- Aggregating logs across multiple replicas or nodes becomes difficult.
- Files can grow unbounded, filling Docker storage or the image filesystem.
- Operators must track container-specific log paths, read permissions, and separate rotation policies.

**File logging is not always wrong:** legacy systems, audit requirements, third-party libraries forcing file output, or file-tailing agents exist. For new containerized apps, **prefer streams**; when files are mandatory, use persistent mounts, rotation, permissions, shippers, and dedicated retention policies.

### 7.2. How Does Docker Collect stdout/stderr?

~~~mermaid
flowchart LR
    APP["Application process<br/>PID 1 + child processes"] --> STDOUT["File descriptor 1<br/>stdout"]
    APP --> STDERR["File descriptor 2<br/>stderr"]
    STDOUT --> DOCKER["Docker Engine<br/>logging driver"]
    STDERR --> DOCKER
    DOCKER --> CLI["docker logs / compose logs<br/>when driver supports readback"]
    DOCKER --> STORE["Local log storage<br/>or logging backend"]
    STORE --> AGG["Collector / alerts / retention<br/>per architecture"]
~~~

Docker's standard model connects the container process output streams to the daemon's logging driver. When the image does not daemonize internally, the main process keeps stdout/stderr attached so logs remain observable through Docker.

**Running detached (`-d`) does not disable logging.** Background containers still have stdout/stderr collected by Docker, and `docker logs`/`docker compose logs` let operators read them when supported by the backend.

### 7.3. Dividing Roles Between stdout and stderr

| Stream | Recommended Use | Notes |
|---|---|---|
| **stdout** (fd 1) | Normal events: startup, handled requests, non-sensitive state transitions | May carry INFO/DEBUG records; include a clear `level` field |
| **stderr** (fd 2) | Errors, critical warnings, stack traces when needed | Do not assume every stderr line is critical; many runtimes/frameworks write diagnostics to stderr |
| **Log backend** | Retention, filtering, analysis, cross-container/host alerting | Needs retention, access control, sampling, and PII/secret protection |

Docker **does not infer INFO/ERROR levels** solely from the stream across all logging backends. Always emit an explicit `level` field (especially in structured logs) while using stderr appropriately.

### 7.4. Never Blindly Daemonize or Fork the Application

Container apps should run in the foreground. Avoid `service start`, `nohup ... &` followed by PID 1 exiting, or wrapping a Java server under a supervisor that drops signals or logs unnecessarily.

Well-structured Dockerfile:

~~~dockerfile
CMD ["java", "-jar", "/app/api.jar"]
~~~

Pattern to avoid without understanding signals and output redirection:

~~~dockerfile
CMD java -jar /app/api.jar > /app/logs/api.log 2>&1 &
~~~

The latter detaches the background process from PID 1 and redirects logs away from stdout/stderr. Docker manages container lifecycle via the main process; once PID 1 exits, the container can stop even if child processes were started.

## 8. Common Application Logging Patterns

### 8.1. Python

~~~python
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stdout,
    format="%(asctime)s %(levelname)s %(message)s",
)

logging.info("app_started port=%d", 8080)
logging.error("request_failed status=%d", 500)
~~~

This snippet routes all logs to stdout via a single handler. To send **errors to stderr**, configure separate handlers or use `print(..., file=sys.stderr, flush=True)`. Do not rely on default `logging.basicConfig` assuming INFO goes to stdout: the default `StreamHandler` uses stderr when no stream is specified.

For Python in containers, use `python -u` or `PYTHONUNBUFFERED=1` to avoid stdout buffering when no terminal is attached.

### 8.2. Node.js

~~~javascript
console.log("app_started port=8080");
console.error("request_failed status=500");
~~~

Typically `console.log` writes to stdout and `console.error` writes to stderr. In production services, use a structured logger with request IDs, redaction, and one JSON object per line for reliable parsing.

### 8.3. Java / Spring Boot

For Java services, configure a console appender (Logback/Log4j2/JUL) rather than a `RollingFileAppender` pointing only into the writable layer.

Conceptual Logback example:

~~~xml
<configuration>
    <appender name="STDOUT" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.out</target>
        <encoder>
            <pattern>%d{ISO8601} %-5level [%thread] %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDOUT"/>
    </root>
</configuration>
~~~

This prints logs to the console. To route ERROR separately to stderr, configure a `System.err` ConsoleAppender with appropriate level filters so events are **not duplicated** to both streams.

Java apps need logging configuration matching their classpath and version. Never hardcode passwords, API tokens, or sensitive payloads into log patterns or statements.

### 8.4. Nginx and Legacy Applications

Some traditional servers write `access.log` and `error.log` files by default. Official Nginx images are typically designed to route logs to stdout/stderr, for example via special paths `/dev/stdout` and `/dev/stderr` when appropriate.

Illustrative Nginx configuration:

~~~nginx
access_log /dev/stdout;
error_log  /dev/stderr warn;
~~~

Do not assume every image, runtime user, and filesystem allows the same special paths. For other services, prefer official console-logging flags; if file redirection is unavoidable, verify symlinks/FDs, permissions, and rotation.

## 9. Docker Logging Drivers: Where Streams Are Stored and Read

### 9.1. How Does the Docker CLI Read Logs?

~~~bash
docker logs CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
docker logs --follow --tail 20 CONTAINER_NAME
docker logs --since 10m --timestamps CONTAINER_NAME
~~~

`docker logs` reads logs **collected by Docker** for that container according to the logging driver's capabilities. `--follow` streams new records until interrupted with Ctrl+C. `--timestamps` prepends Docker display timestamps and does not replace timestamps emitted inside structured app logs.

With a Compose project:

~~~bash
docker compose logs api
docker compose logs --tail 50 --follow api
docker compose logs --since 10m --timestamps api
~~~

Compose filters by service and typically prefixes lines with the service/container name. Across multiple replicas, this helps view grouped logs; in larger systems, centralized backends are needed to search by request/trace ID across nodes.

### 9.2. A Logging Driver Is Not an Arbitrary Folder Inside the Container

Docker Engine supports drivers such as `json-file`, `local`, `journald`, or drivers forwarding logs to remote backends depending on platform. Do not assume **every configuration** retains history identically for `docker logs`; readback depends on the driver and whether caching/dual logging is enabled.

View the Engine's default driver:

~~~bash
docker info --format 'default-logging-driver={{.LoggingDriver}}'
~~~

View a specific container's logging configuration:

~~~bash
docker inspect CONTAINER_NAME \
  --format 'driver={{.HostConfig.LogConfig.Type}} opts={{json .HostConfig.LogConfig.Config}}'
~~~

Replace the placeholder with a real container. A container can use a driver/config different from the daemon default via Compose or `docker run --log-driver`, and changing the daemon default **does not alter existing containers**.

### 9.3. `json-file` and `local`

- **`json-file`** typically writes each log record to a Docker-managed JSON file. Without rotation, files can grow very large. Never manually edit internal log files inside Docker's data root.
- **`local`** is a storage-efficient logging driver with built-in rotation support. Docker recommends it for many local logging scenarios; verify version-specific options.
- **`journald`** fits hosts running systemd journal with matching collection pipelines.
- **Remote logging drivers** require attention to networking, auth/TLS, backpressure, delivery modes, and CLI readback policies. Do not assume logs persist indefinitely if the network drops.

On Docker Desktop, log storage typically resides inside the Linux VM/WSL rather than a directly browsable Windows/macOS folder. Use Docker CLI/UI and supported tooling instead of modifying Docker's internal storage directly.

## 10. Log Size Limits and Retention

### 10.1. Container-Level Rotation Example

Compose lets you specify a logging driver and options:

~~~yaml
services:
  api:
    image: example/api:1.3.0
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Meaning per driver capabilities:

- `max-size`: maximum size of each log file/segment before rotation.
- `max-file`: number of files/segments retained under the rotation policy.
- `10m` and `3` are **illustrative values**, not universal presets for every service.
- Scope is **local logs managed by the container's driver**, not a guarantee that centralized logging keeps 30 MB or retains logs for a fixed number of days.

Option semantics and limits vary by driver; do not copy `max-size`/`max-file` to every driver assuming identical behavior.

### 10.2. Size Limits vs. Time Retention

Size-based rotation caps disk usage within a bound, but **does not guarantee 7-day retention**. A noisy service can rotate through a full day's logs in minutes. For time-based retention, cross-node search, and auditing, use a log backend with proper retention policies.

### 10.3. Why Do Logs Disappear After Recreation?

When Compose recreates a container, the container ID changes, and the old container along with its metadata and local logs may be deleted. `docker logs <old-container>` cannot read logs once the container object is gone. That is why **log aggregation outside the container lifecycle** is necessary for historical incident investigation.

Likewise, do not write logs solely into a named volume just to "avoid losing them" while skipping rotation and collectors: volumes can fill up and make searching across replicas, timestamps, and request IDs difficult.

### 10.4. Operational Takeaways

- Configure rotation on the appropriate driver.
- Monitor Docker data root and host/VM disk usage.
- Ship important logs to centralized storage with access and retention policies.
- Alert on abnormal log-volume spikes; avoid excessive DEBUG logging in production.
- Never run `docker system prune -a --volumes` to "fix full logs" without verifying which volumes/images hold required data.
- Preserve incident logs and traces before deleting failing containers.

## 11. Structured Logging: Better Than Free-Form Text

One JSON line per event enables reliable parsing and filtering compared to arbitrary strings.

~~~json
{"time":"2026-11-30T10:00:00Z","level":"INFO","service":"api","version":"1.3.0","event":"http_request","request_id":"a1b2c3","path":"/healthz","status":200,"duration_ms":3}
~~~

This record is a **formal example**, not live metrics from a running service.

### 11.1. Useful Fields

| Field | Meaning | What to Avoid |
|---|---|---|
| `time`/`timestamp` | Event timestamp, ideally UTC/ISO 8601 | Mixing timezones without offsets |
| `level` | DEBUG, INFO, WARN, ERROR | Assuming every stderr line is ERROR |
| `service`, `version` | Identifies the application/artifact | Relying solely on dynamic container names |
| `event` | Short, stable event identifier | Unfilterable free-form prose |
| `request_id`/`trace_id` | Correlates events for a request across services | Embedding unnecessary personal data in IDs |
| `status`/`duration_ms` | Outcome status and latency | Logging request bodies or raw tokens |
| `dependency`/`error_code` | Error classification | Printing credentials, DB URLs with passwords, or sensitive stack traces |

### 11.2. One Event Should Be One Record

With JSON Lines, each event should be printed on **a single line** followed by a newline so Docker's logging driver splits records cleanly. Multi-line stack traces can be encoded as an escaped string field or handled via multiline parsing in centralized log collectors.

Avoid emitting 50,000 DEBUG events per second without reason: excessive logging increases CPU/I/O, network egress, and storage costs while rotating away critical signals.

### 11.3. PII, Tokens, and Business Data

Do not log:

- `Authorization` headers, cookies, or session tokens.
- Passwords, private keys, or database connection strings containing credentials.
- National IDs, financial details, or unnecessary user payloads.
- Full environment variable dumps or merged configuration files.
- Query strings containing secret tokens.

When diagnostic context is needed, use redaction and field allowlists. Logging path `/login` is useful; logging `?token=...` verbatim is unsafe. For errors, check whether stack traces or exception messages contain sensitive values; protect log pipelines and enforce retention limits.

## 12. Full Lab — One Image, Runtime Config, and stdout/stderr Logs

This lab uses the **Python standard library** with no external dependencies and no database. We build **one image** containing an HTTP server, inject `APP_ENV` and `LOG_LEVEL` from `runtime.env`, mount a default message from a **read-only** JSON file, and observe stdout (INFO) and stderr (ERROR) via Docker CLI/Compose.

**Requirements:** Docker Engine running Linux containers, Docker Compose plugin, ability to pull `python:3.12-slim` initially; Bash/WSL/macOS or PowerShell to run Docker commands; a fresh lab directory. Do not run against remote/production Docker contexts without authorization. Demo values contain no secrets.

### 12.1. Structure

~~~text
config-logs-lab/
├── app.py
├── Dockerfile
├── compose.yaml
├── runtime.env
├── .dockerignore
└── config/
    └── app.json
~~~

Directory names simply organize the lab. Run the commands below from the **directory containing `compose.yaml`**; avoid image or service names that collide with other projects on the same Engine.

### 12.2. File `app.py` — Configurable HTTP Server with Structured Logging

~~~python
import json
import os
import signal
import sys
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

APP_ENV = os.getenv("APP_ENV", "development")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
PORT = int(os.getenv("PORT", "8080"))
SETTINGS_FILE = os.getenv("APP_SETTINGS_FILE")

settings = {}
if SETTINGS_FILE:
    with open(SETTINGS_FILE, "r", encoding="utf-8") as file:
        settings = json.load(file)
    if not isinstance(settings, dict):
        raise ValueError("configuration must be a JSON object")

WELCOME_MESSAGE = os.getenv(
    "WELCOME_MESSAGE",
    settings.get("welcome_message", "hello-default"),
)
levels = {"DEBUG": 10, "INFO": 20, "WARN": 30, "ERROR": 40}
min_level = levels.get(LOG_LEVEL, 20)


def log(level, event, **details):
    if levels[level] < min_level:
        return
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "event": event,
        "app_env": APP_ENV,
        **details,
    }
    stream = sys.stderr if level in ("WARN", "ERROR") else sys.stdout
    print(json.dumps(record, ensure_ascii=False), file=stream, flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = uuid.uuid4().hex[:12]

        if path == "/healthz":
            status = 200
            payload = {"status": "ok"}
        elif path == "/":
            status = 200
            payload = {"message": WELCOME_MESSAGE, "environment": APP_ENV}
        elif path == "/fail":
            status = 500
            payload = {"error": "simulated_failure"}
            log("ERROR", "simulated_failure", request_id=request_id)
        else:
            status = 404
            payload = {"error": "not_found"}

        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        # Log only the path; never log query strings or request bodies.
        log("INFO", "http_request", path=path, status=status,
            request_id=request_id)

    def log_message(self, format, *args):
        # Suppress HTTPServer's default stderr logging to avoid duplicates.
        pass


server = HTTPServer(("0.0.0.0", PORT), Handler)
stop_event = threading.Event()


def on_stop(signal_number, _frame):
    log("INFO", "shutdown_requested", signal=signal_number)
    stop_event.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)

worker = threading.Thread(target=server.serve_forever, daemon=True)
worker.start()
log("INFO", "startup", port=PORT, settings_file=SETTINGS_FILE)

stop_event.wait()
server.shutdown()
server.server_close()
worker.join()
log("INFO", "shutdown_complete")
~~~

**Design notes:**

- `APP_ENV`, `LOG_LEVEL`, `PORT`, and `WELCOME_MESSAGE` are runtime env vars with non-sensitive defaults.
- `APP_SETTINGS_FILE` points to an **external** config file outside the image. The JSON file is read **once at process startup**.
- If `WELCOME_MESSAGE` is provided via env, it **takes precedence** over `welcome_message` in JSON—by **application-defined precedence**, not an automatic Docker rule.
- `log(...)` prints one JSON object per line with `flush=True`, choosing stdout for INFO/DEBUG and stderr for WARN/ERROR.
- `/fail` intentionally returns HTTP 500 and emits an ERROR event to test the stderr stream without corrupting data.
- `urlsplit(self.path).path` strips query strings from logs, reducing token exposure via URLs.
- The signal handler sets an event; `server.shutdown()` runs on a **different thread from `serve_forever()`** to avoid deadlocking. This uses a simple single-request-at-a-time `HTTPServer`, not a production web framework.
- This is a **lab app** without authentication, TLS, production concurrency/scaling, tracing, or a secret backend.

If a required config file is missing or contains invalid JSON, the app fails fast before starting the HTTP server, and Python prints a traceback to stderr. In real systems, log configuration errors with clear codes **without printing secret contents**.

### 12.3. Dockerfile — No Production Config Embedded

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001
EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["python", "/app/app.py"]
~~~

Characteristics:

- `PYTHONUNBUFFERED=1` is a non-sensitive runtime default ensuring logs flush promptly.
- `COPY` places only **application code** into the image—not `runtime.env` or `config/app.json`.
- `USER 10001:10001` runs non-root; port 8080 needs no privileged binding rights.
- `CMD` uses exec form so Python receives stop signals directly as the main process.
- No tokens, passwords, or production environments are stored in layers or metadata.

### 12.4. `.dockerignore` — Keep Config Out of the Build Context

~~~text
.git/
.env
*.env
config/
__pycache__/
*.pyc
*.log
secrets/
~~~

`.dockerignore` reduces unnecessary files sent to the build context and prevents accidentally copying sensitive files if the Dockerfile expands. It is **not a standalone security boundary**: builders must still audit Dockerfiles, build args, secret mounts, and registry permissions.

### 12.5. `runtime.env` and JSON Config Files

`runtime.env`:

~~~dotenv
APP_ENV=staging
LOG_LEVEL=INFO
PORT=8080
~~~

`config/app.json`:

~~~json
{
  "welcome_message": "hello-from-external-config"
}
~~~

Neither file holds real passwords or tokens. The lab deliberately puts the message in an external JSON file to demonstrate that the same image can accept **different config files** without rebuilding.

### 12.6. `compose.yaml` — Providing Env, Read-Only Config, and Logging Driver

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: config-logs-lab:1.0
    init: true
    ports:
      - "127.0.0.1:18082:8080"
    env_file:
      - ./runtime.env
    environment:
      APP_SETTINGS_FILE: /run/config/app.json
    volumes:
      - type: bind
        source: ./config/app.json
        target: /run/config/app.json
        read_only: true
        bind:
          create_host_path: false
    stop_grace_period: 15s
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
~~~

Key points:

- `env_file` injects `APP_ENV`, `LOG_LEVEL`, and `PORT` into the **container**.
- `environment.APP_SETTINGS_FILE` tells the app where to read the mounted JSON config.
- `volumes` with `type: bind` and `read_only: true` mounts a real host file; `bind.create_host_path: false` prevents creating a directory if the file is missing on supported Compose versions.
- `ports` binds the demo web service strictly to **host IPv4 loopback**, not the public Internet.
- `logging.driver: local` with rotation demonstrates capping local log storage.
- `init: true` adds minimal init for signal forwarding/reaping per Compose/Docker mechanics; Python still defines its own `SIGTERM` handler.
- No named volume is needed because this exercise stores no application state.

### 12.7. Build and Run

Inside `config-logs-lab`:

~~~bash
docker compose config --quiet
docker compose build api
docker compose up -d api
docker compose ps
docker compose logs --tail 30 api
~~~

Then test on Bash/macOS/WSL:

~~~bash
curl -i http://127.0.0.1:18082/healthz
curl -i http://127.0.0.1:18082/
curl -i http://127.0.0.1:18082/fail
~~~

On Windows PowerShell, use `curl.exe` to avoid PowerShell's `curl` alias differences. Requesting `/fail` is **designed to return HTTP 500** as an error-log test, not a lab malfunction.

Expected results:

~~~text
GET /healthz  → HTTP 200, {"status":"ok"}
GET /         → HTTP 200, {"message":"hello-from-external-config","environment":"staging"}
GET /fail     → HTTP 500, {"error":"simulated_failure"}
~~~

These summarize expected responses, not exact raw `curl -i` output.

### 12.8. Inspect stdout/stderr Through Docker

~~~bash
docker compose logs --tail 50 api
docker compose logs --follow --tail 20 api
~~~

In another terminal, call `/` and `/fail` again. You will see JSON events:

~~~json
{"time":"2026-11-30T10:00:00+00:00","level":"INFO","event":"http_request","app_env":"staging","path":"/","status":200,"request_id":"example123"}
{"time":"2026-11-30T10:00:01+00:00","level":"ERROR","event":"simulated_failure","app_env":"staging","request_id":"example456"}
~~~

These are **abbreviated samples**; real timestamps and request IDs will differ, Compose may prepend service prefixes, and `/fail` also emits an INFO `http_request` record for HTTP 500 if log level permits.

To verify the container's exact logging driver:

~~~bash
docker compose ps -q api
docker inspect CONTAINER_ID \
  --format 'driver={{.HostConfig.LogConfig.Type}} config={{json .HostConfig.LogConfig.Config}}'
~~~

Replace `CONTAINER_ID` with the ID printed by `docker compose ps -q api`. The lab driver should be `local` with the configured rotation options. Docker stdout/stderr collection removes the need for the app to create `/app/logs/*.log`.

## 13. Lab Variant A — Same Image, Change Runtime Env Without Rebuilding

This demonstrates **changing configuration without modifying the image**, while showing that containers usually must be **recreated** to pick up new environment variables.

### 13.1. Edit `runtime.env`

Update to:

~~~dotenv
APP_ENV=production-like
LOG_LEVEL=DEBUG
PORT=8080
WELCOME_MESSAGE=hello-from-env-override
~~~

This label merely simulates production; there are no real credentials or production conditions.

Run:

~~~bash
docker compose config
docker compose restart api
curl -fsS http://127.0.0.1:18082/
~~~

**What to observe:** `docker compose restart` reuses the existing container with the environment frozen at creation time. After restart, the app can still report `APP_ENV=staging` and the JSON message even though the env file changed.

Editing `runtime.env` and calling `restart` does not automatically apply new environment variables. This illustrates the difference between **Compose source files** and **environment variables inside the container object**.

### 13.2. Apply via Recreate Without Rebuilding

~~~bash
docker compose up -d --no-build api
docker compose ps
curl -fsS http://127.0.0.1:18082/
docker compose logs --tail 30 api
~~~

In modern Compose, when resolved service environment values change, `up` recreates the container to apply them. Expected response:

~~~json
{"message":"hello-from-env-override","environment":"production-like"}
~~~

Image `config-logs-lab:1.0` **does not change** because neither `app.py` nor `Dockerfile` changed and `--no-build` was passed; the container ID changes because the service config/env changed.

If no change appears, verify:

- Was `runtime.env` saved in the right directory?
- Is Compose targeting the right project and context?
- Does `environment` or a shell variable override the key?
- What does `docker compose config` show (avoid printing secrets)?
- Was `--no-recreate` passed?
- Was the container actually recreated?

### 13.3. Reverting to JSON File Precedence

Remove the `WELCOME_MESSAGE` line from `runtime.env` and run `docker compose up -d --no-build api`; the app falls back to `welcome_message` from the JSON file. **That precedence is implemented by the application code**, not enforced automatically by Docker across all apps.

## 14. Lab Variant B — Editing the Mounted Config File and App Reloading

### 14.1. Edit JSON Outside the Image

In `config/app.json`, change to:

~~~json
{
  "welcome_message": "hello-from-config-v2"
}
~~~

Ensure `WELCOME_MESSAGE` was removed from `runtime.env` in Section 13.3, otherwise the env override still wins.

Because the lab app **reads JSON once at startup**, requests to the running container still return the old message. Compose also does not recreate containers merely because **bind-mounted file contents** changed.

### 14.2. Restart to Make the App Re-Read the File

~~~bash
docker compose restart api
curl -fsS http://127.0.0.1:18082/
~~~

On restart, the fresh Python process reads the mounted JSON file. Assuming the updated file is visible inside the container, the response is:

~~~json
{"message":"hello-from-config-v2","environment":"production-like"}
~~~

**Why is this different from `env_file`?** Environment variables are recorded in the container object at creation time; editing the host env source file **does not mutate an existing container's environment**. By contrast, a bind-mounted file **lives outside the image and writable layer**, so the process can read its updated contents upon restart.

### 14.3. Note on Single-File Bind Mounts and Atomic Replacement

If an editor or automation tool updates `config/app.json` by writing a new file and performing an **atomic rename**, a single-file bind mount can keep pointing to the old inode. Even restarting the same container may still read the old content.

To reduce hot-reload surprises, consider:

- Mounting the **parent directory** (`./config:/run/config:ro`) and having the app reopen the path inside that directory.
- Updating the file appropriately while verifying atomicity and reader behavior.
- Recreating the container with the updated mount when changes must apply reliably.

Never claim every file mount live-updates identically across native Linux, Docker Desktop VM/WSL, remote Engines, and different filesystems.

### 14.4. Invalid Configuration Must Fail Fast

In your **isolated lab** (never production), break the JSON syntax in `config/app.json` and restart. The app will fail during `json.load`, print a traceback to stderr, and stop. Inspect:

~~~bash
docker compose ps -a
docker compose logs --tail 50 api
~~~

After reviewing the error, restore valid JSON and run `docker compose up -d api`. This shows how **stderr logs** surface config mistakes early—just ensure exceptions never print secret contents.

## 15. Lab Variant C — Errors and Debug Logs Without Leaking Secrets

### 15.1. Distinguishing Log Levels

The lab code logs events at or above `LOG_LEVEL`; startup/requests are INFO and simulated errors are ERROR.

- `LOG_LEVEL=INFO`: prints INFO, WARN, ERROR.
- `LOG_LEVEL=WARN`: omits app INFO logs, still prints ERROR.
- `LOG_LEVEL=DEBUG`: allows DEBUG if emitted by code.
- On an unsupported level, the lab app falls back to INFO; production systems should **validate and fail fast** on unknown values to avoid silent misconfiguration.

Never adopt "turn on DEBUG and dump all headers/bodies/configs" as a default troubleshooting step. When debugging is needed, use field allowlists and redaction.

### 15.2. Error Events on stderr Still Appear in `docker logs`

Because Docker logging drivers usually collect **both stdout and stderr**, `docker compose logs api` displays startup INFO and simulated ERROR events together without necessarily distinguishing streams by color or level fields across all drivers.

If you need routing or alerting by stream, verify whether your logging backend preserves stream metadata. Emitting an explicit `level` field in JSON makes filtering reliable.

### 15.3. Request IDs for Traceability

The demo generates a new `request_id` per request. In real microservices, request/trace IDs should **propagate** from ingress/tracing context per your chosen standard rather than being generated independently at every hop when end-to-end correlation is needed.

Logs aid diagnostics without needing sensitive query strings or bodies. If a token leaks into logs, deleting local logs is insufficient: rotate the credential and handle copies in centralized backends, backups, alerts, and exports per policy.

## 16. Changing Logging Driver/Config Requires Recreating the Container

Editing `logging.driver` or `logging.options` in Compose alters **container creation configuration**, not a live instruction asking the app to switch log sinks.

For example, changing from:

~~~yaml
logging:
  driver: local
  options:
    max-size: "10m"
    max-file: "3"
~~~

to another logging configuration must be applied via Compose `up` so the container is recreated with the new config. Do not assume `docker compose restart` updates the driver attached to an existing container.

### 16.1. Daemon/Host Policies Can Govern Log Drivers

- The Docker daemon sets a default logging driver and default options.
- Compose services can override them where permitted by Engine policy.
- Docker Desktop runs the Engine in a Linux VM/WSL whose settings/permissions may be centrally managed.
- Some remote logging drivers do not guarantee full `docker logs` readback, or depend on dual-logging caches.
- When a remote backend is unreachable, understand the driver's blocking/non-blocking behavior, dropping, buffering, and application impact.

**Avoid editing `daemon.json` on production hosts during this lab.** Changing daemon-wide logging defaults can require a daemon restart affecting many containers and should be planned by authorized operators.

### 16.2. Measuring Logging Footprint on the Host

On Docker Engine you can check:

~~~bash
docker info --format 'default={{.LoggingDriver}}'
docker compose ps
docker compose logs --tail 20 api
docker system df
~~~

Do not rely on `docker system df` alone to account for all log drivers: remote backends store data outside the Engine, and storage reports vary in scope. Combine host filesystem metrics, Docker data root usage, and centralized backend metrics.

## 17. Java Applications: Runtime Config and Console Logs Pattern

A common Java project workflow:

- CI builds `api.jar` once using Maven/Gradle.
- A Dockerfile packages the JAR into a JRE image using exec form.
- Compose injects `SPRING_PROFILES_ACTIVE`, non-sensitive database URLs, and secrets via an approved mechanism.
- Spring/Logback uses `ConsoleAppender` or default console logging.
- When deploying the image to staging and production, the **image digest stays identical** while runtime inputs vary.
- Docker's logging driver captures stdout/stderr and a shipper forwards logs to centralized storage.

### 17.1. Sample Java Runtime Dockerfile

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --chown=10001:10001 build/libs/api.jar /app/api.jar

USER 10001:10001
ENV JAVA_TOOL_OPTIONS="-XX:MaxRAMPercentage=70.0"

EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["java", "-jar", "/app/api.jar"]
~~~

Explanation:

- `JAVA_TOOL_OPTIONS` is a **non-secret** default tuned against the service's cgroup memory limit, heap, and native memory.
- No database URL or password is set in the Dockerfile.
- `SIGTERM` allows JVM/framework shutdown hooks to run; the application must actually implement graceful shutdown.
- Use updated runtime images and pin versions/digests per supply-chain policy.

### 17.2. Compose Supplying Configuration to the Java API

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.3.0
    environment:
      SPRING_PROFILES_ACTIVE: "${APP_PROFILE:?APP_PROFILE is required}"
      SERVER_PORT: "8080"
      DB_HOST: database
    secrets:
      - db_password
    networks:
      - backend
    logging:
      driver: local
      options:
        max-size: "10m"
        max-file: "3"
    stop_grace_period: 30s

secrets:
  db_password:
    file: ./secrets/db_password.txt

networks:
  backend:
~~~

This is an **illustrative Compose diagram**, incomplete for a specific Java app: the app still needs real datasource configuration, secret file loading, and an actual `database` service if using that DNS name. Do not assume every Spring Boot setup automatically recognizes `DB_HOST` or `/run/secrets/db_password` without configuring matching properties/sources.

**Core takeaway:** the same image can be reconfigured via Compose whenever containers are created, and logs flow cleanly through stdout/stderr without writing arbitrary files inside the image.

## 18. Diagnosing Why an App "Ignores Config" or "Has No Logs"

| Symptom | Common Cause | How to Check |
|---|---|---|
| `.env` changed, container keeps old config | `.env` drives interpolation; `restart` does not recreate env | `docker compose config`, apply changes with `up` |
| Variable in `.env` missing inside container | Not listed in `environment`/`env_file` | Separate interpolation from runtime env |
| `environment` resolves to empty string | Key overrides `env_file` or interpolation var unset | Validate required vars and resolved values (without printing secrets) |
| Config file error `No such file` | Bind source missing, remote Docker context, or wrong target | Check source on Engine host, mount type, and paths |
| `app.json` created as a directory | `-v` auto-created a directory for a missing host path | Preflight regular file and use `--mount type=bind` |
| Container cannot read `readonly` config | UID/GID/mode/SELinux issue or wrong mount target | Verify host/container permissions; do not use `--privileged` |
| Host file edited, app still sees old value | App reads only at startup or file bind mount tracks old inode | Controlled restart/recreate, mount parent directory, reload |
| Bind mount hides files inside image | Mount overlays image contents at the same target | `docker inspect .Mounts`, adjust mount target |
| Container running, `docker logs` empty | App writes to an internal file, redirects streams, or buffers output | Check stdout/stderr, `CMD`/`ENTRYPOINT`, buffering |
| `docker logs` shows only recent lines | Rotation pruned older files or container was recreated | Check logging driver, log backend, container ID |
| Error logs missing from output | Framework logs only to file or lacks `ConsoleAppender` | Configure console appender, log level, and driver |
| Python logs appear only on exit | stdout is buffered | Use `python -u`, `PYTHONUNBUFFERED=1`, or explicit flush |
| `docker logs` reports unsupported read | Remote driver/config readback varies | Check `LogConfig.Type` and the appropriate log collector |
| Logs grow rapidly, disk nearly full | Debug spam, missing rotation, or backend stall | Lower level, configure rotation/retention, monitor storage |
| Logs contain passwords/tokens | Overbroad debug logging of env/URL/query/headers | Redact and rotate secrets; clean up log copies |
| Built new image, config unchanged | Container runtime env/mounts unchanged or not recreated | Inspect runtime sources and `docker compose config` |
| Container OOM under heavy logging | Huge records/buffers/sidecars or insufficient workload RAM | `docker stats`, cgroup memory, logging throughput |
| Healthcheck passes while app fails | Probe is too shallow and ignores vital dependencies | Add readiness checks, smoke tests, and metrics |
| Image works in dev, fails in prod | Missing config/secrets or differing paths/permissions | Fail fast, validate deployments, log safely |

### 18.1. Checklist When Configuration Looks Wrong

1. Are you using the intended `docker context show`, Compose project, and `-f` files?
2. Which image and container IDs are actually running?
3. Did `docker compose config` resolve env vars and volumes properly (strip secrets before sharing)?
4. Is a variable overridden by shell env, `environment`, or `env_file`?
5. Does the host config file exist with the right type and permissions on the Engine host?
6. Is the container mounting the exact target path as read-only? Check `docker inspect ... .Mounts`.
7. Does the app read env/files only at startup or dynamically?
8. Were changes applied via recreate/restart as required?
9. Are there config parse or permission errors in stderr?
10. After fixing, do healthchecks and business requests actually succeed?

### 18.2. Checklist When Logs Are Missing

1. Is the app genuinely writing to stdout/stderr rather than a file?
2. Is the process running in foreground/exec form with streams attached?
3. Is output buffered (Python, runtime, framework) or awaiting async logger flush?
4. What Docker logging driver is attached to the **actual container**?
5. Do `docker logs` and `docker compose logs` support readback for that driver/config?
6. Was the container recreated or removed, leaving you inspecting an old ID?
7. Did rotation or retention already discard older segments?
8. Is the collector or remote backend accepting and storing logs normally?
9. Are errors filtered out by `LOG_LEVEL` or routed to a different sink?
10. Do log access and audit artifacts conform to security policy?

## 19. Release Workflow with Externalized Config and Safe Logging

### 19.1. Recommended Steps

1. **Build and test** source and Dockerfile in CI; verify lockfiles and scan the image.
2. **Identify the artifact** by version tag and digest; store SBOM/provenance where required.
3. **Never rebuild per environment** solely to change URLs, feature flags, log levels, or credentials.
4. **Supply env/config/secrets** from managed per-environment sources; validate required variables.
5. **Validate the Compose model** for the right project, context, and profile before deploying without exposing secrets in logs.
6. **Deploy/recreate in a controlled manner** so new env takes effect; for mounted files, verify how the app reloads.
7. **Verify health/readiness** and business requests rather than `container running` alone.
8. **Verify log streams**: INFO startup, ERROR events, request IDs, timestamps, and redaction.
9. **Configure rotation and retention**, shipping critical logs to centralized storage.
10. **Maintain rollback capability** for images, configs, schemas, and volume backups.

### 19.2. Two Checks Before Rolling Back

- **Image and configuration must remain compatible.** Rolling back to an older image against incompatible new env vars or schemas can still fail.
- **Logs must outlive deleted containers** if you need to investigate why a rollback occurred. Do not rely solely on `docker logs` for containers replaced by Compose.

### 19.3. Security and Operational Boundaries

| Boundary | Minimum Controls |
|---|---|
| Image/registry | No embedded secrets, scan/pin version/digest, least-privilege push/pull |
| Runtime env/config | Validate schema/required keys, manage per environment, guard against accidental overrides |
| File config | Read-only where possible, proper UID/GID/mode, narrow mount scope |
| Secrets | Secret manager or protected file, rotation, limit exposure |
| Logs | Redaction, access controls, retention, throughput and disk monitoring |
| Container lifecycle | Foreground PID 1, `SIGTERM`, startup/health checks, timely recreation |
| Data/volumes | Backups/restore drills, keep durable data out of writable layer |
| Docker host/Engine | Restrict Docker API access, verify remote contexts, firewalls, Docker Desktop VM |

## 20. Capstone Exercise and Self-Assessment

**Scenario:** A team runs a Java API and Redis, rebuilding the same Dockerfile separately for staging and production solely because `DB_HOST` and log levels differ. Developers pass passwords in `ARG` during builds, and the app writes only to `/var/log/api.log` inside the container. CI runs `docker compose up -d --build` on every deploy; after recreation, previous logs vanish, making past API errors hard to diagnose. Operations wants **one tested image**, per-environment configs and secrets, logs searchable by request ID, and zero token leaks.

### 20.1. Practical Tasks

| Step | Evidence to Produce | Question to Explain |
|---|---|---|
| 1 | Diagram source → image → runtime config + secrets → process/logging driver | Why should environment config not dictate the image artifact? |
| 2 | Classify `DB_HOST`, `DB_PASSWORD`, `LOG_LEVEL`, and database records | Which are env, secret, or state? |
| 3 | Write a Dockerfile copying only the app and running foreground | Why avoid hardcoding passwords or URLs? |
| 4 | Use Compose `env_file` | How does it differ from `.env` interpolation? |
| 5 | Use read-only bind config or Compose `configs` | When is an external file better than env vars? |
| 6 | Deploy the Python `app.py` lab and hit `/`, `/healthz`, `/fail` | Distinguish stdout INFO from stderr ERROR |
| 7 | Read `docker compose logs --tail 50 api` | Why is SSH/exec unnecessary to inspect logs? |
| 8 | Edit `runtime.env` and only `restart` | Why does the container environment usually keep old values? |
| 9 | Apply `up -d --no-build` | Why can container/env change while the image stays identical? |
| 10 | Edit `config/app.json` and restart | Compare file mounts with container-creation runtime env |
| 11 | Inspect logging driver and rotation | Why does stdout not mean logs are kept forever? |
| 12 | Design secrets, log redaction, centralized backend, and rollback | How to curb token leaks and log loss across recreations? |

### 20.2. Quick Self-Check Questions

- **Do we need separate images just to change `DB_HOST`?** No; environment-specific settings belong at runtime.
- **Is `ENV DB_PASSWORD=...` in a Dockerfile secure?** No; image metadata, caches, and registries can retain secrets.
- **Does `ARG PASSWORD` guarantee secrets stay out of build history or provenance?** No. Use BuildKit secret mounts when builds require credentials.
- **Does Compose `.env` automatically inject every key into containers?** No; it primarily feeds Compose interpolation.
- **What is a service's `env_file` used for?** Providing environment variables to that service's containers.
- **Can JSON/YAML config files be bind-mounted?** Yes; the app must know the path, and the file must exist with proper permissions.
- **Does `readonly` encrypt secret contents?** No. It only prevents writes through the mount.
- **Does editing `runtime.env` then running `docker compose restart` update process env?** Not generally; container recreation is required.
- **Does editing a bind-mounted file always auto-reload the app?** No; it depends on how the app reads files and mount/filesystem semantics.
- **Does `docker logs` read arbitrary files like `/app/logs/error.log`?** No; it captures stdout/stderr via the logging driver.
- **How do you make Python emit logs promptly?** Use `PYTHONUNBUFFERED=1`, `python -u`, or explicit flushing.
- **Does `docker compose up -d` disable app stdout/stderr?** No; detached mode still collects streams.
- **Does `stderr` always mean ERROR in every logger?** No; frameworks may emit multiple log levels to stderr.
- **Does a 10 MB × 3 rotation config guarantee 7 days of retention?** No; that caps size and segment count, not time.
- **After container recreation, can `docker logs` access the old container forever?** No; centralized aggregation and retention outside container lifecycles are required.
- **Should DEBUG log all request headers, queries, and bodies?** No; use redaction and allowlists to prevent PII/token exposure.
- **Must application logs go into a named volume?** Not by default; prefer streaming to a collector, using volumes only with clear justification.
- **Does an HTTP 200 healthcheck prove logging and secret management are sound?** No; health, logging, and security are distinct controls.

**Conclusion:** **Effective application containerization pairs immutable image artifacts with runtime-injected configuration and stdout/stderr logging collected by Docker.** This enables reusing a single image across environments, keeps secrets out of images, yields consistent Compose deployments, simplifies log inspection, and speeds incident triage. However, env vars are not secret stores, bind mounts do not auto-reload apps, and stdout/stderr do not guarantee infinite retention; pair them with appropriate logging drivers, rotation, centralized backends, config validation, healthchecks, and rollback procedures for safe operations.
