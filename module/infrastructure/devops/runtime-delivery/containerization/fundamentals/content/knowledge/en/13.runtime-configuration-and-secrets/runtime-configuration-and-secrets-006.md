# Risks of Exposing Sensitive Information via Inspect, Logs, and Command History

## 1. Objectives and Scope

Containers commonly receive configuration at startup: service URLs, database names, feature flags, access tokens, passwords, API keys, and certificates. Some values are ordinary configuration; others are sensitive information that could allow someone to access systems or data. Putting secrets in the wrong places can expose them in container metadata, application logs, command output, shell history, image layers, or CI/CD systems.

The risk is not limited to an application printing a password to the screen. A value passed via command-line arguments can appear in the process list; an environment variable can be displayed via inspect; a build command can be saved in image history; a secret file deleted in a later layer can still remain in an earlier layer. These copies can persist in centralized logs, caches, artifacts, backups, and pipeline histories.

This lesson belongs to the **Runtime Configuration and Sensitive Information Management** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and the deployment lifecycle. Proper secret management is part of securing container configuration and supply chains.

After this lesson, learners can:

- Identify places where secrets can appear via inspect, logs, process arguments, shell history, and image history.
- Distinguish the risks of `ARG`, `ENV`, CLI arguments, configuration files, and secret mounts.
- Design secret-passing approaches appropriate for Docker, Compose, BuildKit, and Kubernetes.
- Restrict read permissions on metadata, logs, registries, and CI/CD systems.
- Spot indicators of exposed secrets and perform revocation, rotation, and investigation.
- Establish safe logging, redaction, and artifact storage rules.

## 2. Secrets and Sensitive Configuration

### 2.1. Data Requiring Protection

A secret is data that allows anyone possessing it to authenticate, decrypt, sign, or perform protected actions. Examples:

- Database passwords, service accounts, and registry login credentials.
- API keys, access tokens, refresh tokens, and session cookies.
- TLS private keys, SSH keys, signing keys, and encryption keys.
- Credentials for cloud providers, message brokers, object storage, or payment systems.
- Connection strings with embedded usernames/passwords.
- Configuration files containing credentials or paths to secret stores.

Some data is not an authentication secret per se yet still requires control, such as internal addresses, tenant names, personal information, customer data, topology configurations, and error details that could reveal system architecture.

### 2.2. Classifying Before Passing into Containers

| Data Type | Examples | Typical Handling |
|---|---|---|
| Non-sensitive configuration | PORT, LOG_LEVEL, feature names | Environment variable or config file |
| Routing parameters | SERVICE_HOST, REGION | Config or service discovery |
| Short-lived secrets | Access tokens, temporary credentials | Secret manager or time-limited secret mount |
| Long-lived secrets | Private keys, integration credentials | Secret manager, rotation, and least privilege |
| Sensitive data | PII, business payloads | Restrict logging, encrypt, and apply retention policies |

Do not treat every environment variable as a secret. However, if a variable contains credentials, apply secret protection policies to it. Conversely, do not put all non-sensitive configuration into a secret store if doing so adds unnecessary complexity.

### 2.3. Core Protection Principles

Overarching principles:

1. **Keep secrets out of images:** images are artifacts that can be pulled, cached, inspected, scanned, and distributed widely.
2. **Limit secrets on command lines:** arguments can appear in process lists, inspect output, or shell history.
3. **Never write secrets to logs:** application logs, startup logs, debug output, and CI logs all require control.
4. **Minimize access permissions:** anyone authorized to read the Docker daemon, Pod specs, logs, or hosts may reach far more information than application users.
5. **Use a secret store or secret mount:** supply secrets to the right workload at the right time with least privilege.
6. **Ensure rotatability:** credentials must have an owner, lifetime, and revocation workflow.
7. **Assume data can be copied:** once a secret appears in logs or artifacts, deleting the original does not guarantee all copies vanish.

## 3. How Secrets Can Leak via docker inspect

### 3.1. Environment Variables in Container Config

When running a container with `-e` or `--env`, values are placed into the container's environment configuration:

~~~bash
docker run -d \
  --name orders-api \
  -e DB_HOST=db.internal \
  -e DB_PASSWORD='example-placeholder' \
  registry.example.com/team/orders-api:1.0
~~~

Container configuration can be viewed with:

~~~bash
docker inspect orders-api
~~~

In the inspect output, the `Config.Env` field can contain environment variables and their values. Anyone with access to the Docker daemon or permission to inspect containers can read values passed this way.

Do not put unfiltered inspect output into tickets, chat, CI logs, or support documentation. Those locations often have a broader audience than runtime access permissions.

### 3.2. Inspect Shows More Than Environment Variables

Container metadata can include:

- Image reference, image ID, command, and arguments.
- Environment variables in the configuration.
- Labels and annotations attached by the deployment system.
- Mounts, host paths, and network configuration.
- User, working directory, capabilities, and security options.
- Status information, runtime timestamps, and runtime configuration.

These fields can expose internal hostnames, account names, data paths, system layout, or secret names. Even when secret values do not appear, metadata can help an attacker map the system.

### 3.3. Restricting Inspect Usage

If you only need a single non-sensitive field, query that exact field rather than printing the entire JSON:

~~~bash
docker inspect --format '{{.State.Status}}' orders-api
docker inspect --format '{{.Config.Image}}' orders-api
~~~

If you need mounts or network details, output only the required part and review before sharing. Never use `--format` to print `Config.Env` into public logs or pipeline output.

Administrative tools can generate reports with sensitive fields filtered out, but ensure redaction covers nested fields, labels, errors, and values encoded inside connection strings. Redaction does not replace restricting inspect access permissions.

### 3.4. Docker Daemon Permissions Are a Critical Boundary

Access to the Docker daemon can allow users to inspect containers, create new containers, mount the host filesystem, or run processes with elevated privileges depending on configuration. Therefore:

- Do not grant Docker socket access to arbitrary applications or users.
- Do not mount `/var/run/docker.sock` into containers without clear need and strict controls.
- Limit members of the `docker` group and CI accounts allowed to control the daemon.
- Protect Docker daemon API endpoints with authentication and network policies.
- Use rootless mode or isolated build/runtime environments when appropriate.

Redacting inspect output is meaningless if any user has permission to control the Docker daemon.

## 4. How Secrets Can Leak via Logs

### 4.1. Application Logs

Applications can accidentally log secrets when:

- Printing the entire environment at startup.
- Logging database connection strings or resolved configuration.
- Recording `Authorization` headers, cookies, or query strings containing tokens.
- Logging request/response bodies containing sensitive data.
- Logging exceptions containing URLs with usernames/passwords.
- Enabling debug mode that exposes variables, objects, or payloads.

Unsafe example:

~~~python
import os
print("Application environment:", dict(os.environ))
print("Database URL:", os.environ["DATABASE_URL"])
~~~

A safer example logs only the verified status without logging the value:

~~~python
import os

configured = bool(os.environ.get("DATABASE_URL"))
print("Database configuration present:", configured)
~~~

Even status-style logs should avoid exposing unnecessary system names or sensitive details. Log error codes, correlation IDs, and dependency names at an appropriate level.

### 4.2. docker logs and Logging Drivers

The command:

~~~bash
docker logs orders-api
~~~

reads stdout/stderr emitted by the container. If the application writes secrets to stdout/stderr, `docker logs` can display them. Logging drivers can forward content to journald, syslog, fluentd, cloud logging, or other centralized systems.

Consequently, protect the entire path of logs:

- Log read permissions on hosts and platforms.
- Access permissions to centralized logging systems.
- Retention, export, and backups.
- Channels for downloading logs to personal machines.
- Tickets, chats, or attachments used during investigations.

Deleting logs from a UI does not mean data has vanished from the backend, backups, or export systems.

### 4.3. Startup and Debug Logs

Some frameworks automatically print configuration at startup, such as datasource URLs, proxy settings, or the entire environment when debug is enabled. HTTP libraries may log request headers; cloud SDKs may print credential details when overly verbose tracing is turned on.

Review logs across modes:

- Normal startup.
- Startup when a secret is missing.
- Failed dependency connections.
- Debug or trace mode.
- Error request handling.
- Shutdown and exception handling.

Do not enable production debug logging just to diagnose issues without evaluating log contents and read permissions. If temporarily needed, set a time limit, scope, and owner, then disable it afterward.

### 4.4. Designing Multi-Layer Redaction

Redaction can be applied at the application, log collection agent, and storage platform. Examples:

- Do not log authentication headers or cookies.
- Partially mask identifiers when needed for correlation.
- Strip query parameters containing tokens.
- Do not serialize configuration objects containing secret fields.
- Sanitize exceptions to strip credentials from URLs.
- Use an allowlist of log fields instead of logging entire requests.

Do not rely solely on simple regex string replacement and assume all secrets are masked. Secrets can be encoded, cased differently, split apart, embedded in URLs, or appear inside stack traces. The best approach is keeping secrets out of logged data from the start.

## 5. How Secrets Can Leak via Process Arguments

### 5.1. Command-Line Arguments Are Observable

Some programs accept credentials via arguments:

~~~bash
docker run --rm registry.example.com/team/tool:1.0 \
  --password='example-placeholder'
~~~

Values passed as command arguments can appear in:

- `docker inspect` via command/path/args configuration.
- Process listings on the host or within the PID namespace.
- Process monitoring tools and crash diagnostics.
- Shell history or terminal transcripts.
- CI logs if commands are echoed or printed on error.

Do not pass passwords, tokens, or private keys directly via command-line options. Use secret files, stdin, or a secret manager as supported by the application.

### 5.2. Avoiding Commands with Secrets in Arguments

For example, logging into a registry should not be written as:

~~~bash
docker login registry.example.com --username user --password 'example-placeholder'
~~~

Use `--password-stdin`:

~~~bash
printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.com \
  --username "$REGISTRY_USERNAME" \
  --password-stdin
~~~

This command avoids placing the password directly in `docker login` arguments. However, the source supplying `REGISTRY_PASSWORD` still must be protected; do not echo the variable, enable shell tracing, or write the value to log files.

In CI, retrieve credentials from the CI secret store and pass them via stdin using platform-supported mechanisms. Restrict token permissions and set appropriate lifetimes.

### 5.3. Process Environment Also Carries Risks

Passing secrets via environment variables avoids showing them directly in command arguments, but does not make secrets invisible. Values can appear in container config, inspect output, diagnostic dumps, or process environments. Users with sufficient privileges on the host or runtime can read them.

Thus, environment variables suit non-sensitive configuration and certain controlled secret scenarios, yet you should consider secret files or a secret manager when stronger protection is needed. No method is secure if the host, daemon, or application process itself is compromised.

## 6. Shell History, Terminals, and CI History

### 6.1. Shell History

Commands entered directly in a shell can be recorded in history files such as `.bash_history` or PowerShell history. Example:

~~~bash
docker run -e API_TOKEN='example-placeholder' app:1.0
~~~

Even if a shell skips saving history in certain sessions, commands can still remain in terminal scrollback, recordings, audit logs, or session management tools.

Do not rely on clearing history after typing a secret. Copies may already have been made, and shell history can be synchronized or backed up.

### 6.2. Scripts and Pipelines

Secrets can leak in CI/CD when:

- Scripts run with tracing enabled, such as `set -x`.
- Pipelines print the full command after variable interpolation.
- Jobs dump the environment for debugging.
- Command failures display arguments or temporary files.
- Artifacts store configuration files or logs containing credentials.
- Build steps write secrets into caches or image layers.

CI secret variable masking is only one layer of defense. Masking may fail to recognize encoded, split, or transformed values. Never echo secrets and never put them in artifacts.

For example, shell scripts should disable tracing around secret handling:

~~~bash
set +x
printf '%s' "$REGISTRY_PASSWORD" | docker login registry.example.com \
  --username "$REGISTRY_USERNAME" \
  --password-stdin
~~~

CI masking and protected variables should be enabled, but do not replace the rule against writing secrets to output.

### 6.3. Temporary Files and Workspaces

If a pipeline writes a secret to a file to mount into a container:

- Create the file inside a protected temporary workspace.
- Set minimal read permissions.
- Keep the file out of the build context.
- Add matching paths to `.dockerignore`.
- Do not upload that file as an artifact.
- Delete the file in a cleanup step, even if the job fails.
- Prefer CI secret files or temporary mount mechanisms over writing files into shared workspaces.

Deleting a file after use reduces persistence, but does not guarantee secure erasure from SSDs, snapshots, backups, or copy-on-write filesystems.

## 7. Secrets in Dockerfiles, Image History, and Layers

### 7.1. Do Not Use ARG or ENV to Package Secrets

Unsafe example:

~~~dockerfile
ARG NPM_TOKEN
ENV API_SECRET=example-placeholder
RUN npm config set //registry.example.com/:_authToken=$NPM_TOKEN
~~~

`ARG` is designed for build parameters; `ENV` sets environment variables in image config and container runtime. Neither is a secret store. Values can be stored in metadata, build history, provenance, or layers depending on usage and builder.

Do not assume `ARG` is safe merely because it is not declared as `ENV`. If a `RUN` instruction expands `ARG` into a command string, the value can appear in build history or other records.

### 7.2. Deleting Files in a Later Layer Does Not Remove Secrets from Earlier Layers

Unsafe example:

~~~dockerfile
COPY credentials.json /root/credentials.json
RUN tool --use-credentials /root/credentials.json
RUN rm -f /root/credentials.json
~~~

Each step can create its own filesystem layer. Deletion in a later layer hides the file in the final filesystem without removing content from the earlier layer. Anyone with access to image layers or the registry can extract the old data.

The proper approach is keeping credentials out of the build context and image layers. Use BuildKit secret mounts to provide temporary secrets only to the exact build step.

### 7.3. Using BuildKit Secret Mounts

Example using a secret file during a build step:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci

COPY . .
RUN npm run build
~~~

The build secret is provided at build time:

~~~bash
docker build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  -t web-app:1.0 .
~~~

BuildKit mounts the secret into a temporary filesystem for that specific `RUN` command and does not place the secret content into the image layer via this mount mechanism. Even so, the executed command can still read and expose the secret if it prints contents, copies them elsewhere, puts them in output, or sends them to external systems.

Check `.dockerignore` so secret files are not accidentally sent in the build context. Secret mounts solve delivering secrets to the build step; they do not replace access controls on builders, logs, or secret sources.

### 7.4. Inspecting Image History and Filesystems

You can view layer history:

~~~bash
docker history --no-trunc web-app:1.0
~~~

This command is useful for finding build commands or configuration traces, though it is not a tool that proves an image contains no secrets. You can inspect an image's filesystem with a diagnostic container or image scanning tools. Note that inspecting the final filesystem does not necessarily detect files deleted in later layers; full layer analysis may require specialized tools.

If a secret is found in a pushed image, treat the secret as exposed to anyone authorized to pull the image or access related caches/artifacts. Deleting a tag does not remove every copy of a layer.

## 8. Docker Compose and Configuration Files

### 8.1. Environment in Compose

Compose lets you declare environment variables:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    environment:
      LOG_LEVEL: info
      DB_PASSWORD: ${DB_PASSWORD}
~~~

`DB_PASSWORD` can be interpolated from the environment or a `.env` file. `.env` files are convenient for local configuration, but do not automatically become secure secret stores. If a file contains credentials, restrict permissions, avoid committing to Git, exclude from artifacts, and manage backups.

The following commands can display interpolated configuration:

~~~bash
docker compose config
docker compose config --environment
~~~

Do not send unfiltered output to CI logs or tickets if sensitive variables exist. Understand your Compose version and how it displays/masks values; do not rely on automatic masking as your sole protection layer.

### 8.2. Compose Secrets

Compose supports declaring secrets and mounting them into services as files:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Inside the container, the secret is typically provided under `/run/secrets/db_password` via Compose's mechanism. The application must support reading secrets from files, or a wrapper must pass the file into application configuration without printing the value.

Distinguish standalone Docker Compose from Docker Swarm. Compose secrets in local environments are typically a file-mount mechanism and do not automatically provide Swarm's full encrypted secret management, distribution, and rotation capabilities. Protecting source files, host permissions, workspaces, and daemon access remains the operator's responsibility.

### 8.3. Do Not Commit Secret Files

Practical rules:

- Add local secret files to `.gitignore` and check `.dockerignore`.
- Provide template files containing only variable names or placeholders.
- Never write real credentials in Compose YAML, Dockerfiles, or READMEs.
- Use a secret manager or CI protected files for deployment environments.
- Review diffs and artifacts before committing or publishing.

If a secret was ever committed, deleting the file in a new commit does not remove the secret from Git history, forks, clones, or caches. Revoke/rotate the credential first, then handle history and copies per organizational policy.

## 9. Kubernetes and Orchestration Systems

### 9.1. Do Not Put Secret Values Directly in Pod Specs

Do not declare passwords directly:

~~~yaml
env:
  - name: DB_PASSWORD
    value: "example-placeholder"
~~~

Pod specs can be read via the API by anyone with appropriate permissions, and appear in `kubectl get -o yaml`, audit logs, or configuration management systems. Reference a Kubernetes Secret instead:

~~~yaml
env:
  - name: DB_PASSWORD
    valueFrom:
      secretKeyRef:
        name: orders-db
        key: password
~~~

In this case, the Pod spec contains the Secret name and key, not the secret value directly. However, anyone with permission to read Secrets or exec into the container may still reach the value depending on how the application receives the secret.

### 9.2. Mounting Secrets as Files

For applications that support reading files, you can mount the secret:

~~~yaml
volumes:
  - name: db-credentials
    secret:
      secretName: orders-db
      defaultMode: 0440

containers:
  - name: api
    image: registry.example.com/team/api:1.0
    volumeMounts:
      - name: db-credentials
        mountPath: /var/run/secrets/orders
        readOnly: true
~~~

The application can read `/var/run/secrets/orders/password`. Ensure UID/GID and file permissions allow the process to read without granting overly broad access. Mounting files keeps values out of Pod specs, though processes and users with container/host access can still read the file.

### 9.3. Kubernetes Secrets Are Not Automatically Full Encryption Stores

Kubernetes Secrets are typically represented using Base64-encoded data in API objects. Base64 is encoding, not encryption. Depending on cluster configuration, data in etcd may not be encrypted at rest unless an appropriate encryption provider is enabled.

Measures to consider:

- Enable encryption at rest for Secret data in etcd.
- Restrict RBAC permissions for `get`, `list`, and `watch` on Secrets by namespace and workload.
- Restrict permissions to read Pod specs, `exec`, and ephemeral containers.
- Use an external secret manager or CSI driver when appropriate.
- Monitor audit logs for Secret access.
- Establish rotation and workload update workflows.

Do not grant broad `list secrets` permissions to a service account just so one application can read one credential. Grant only the exact scope needed.

### 9.4. kubectl describe and Orchestration Logs

`kubectl describe pod` often displays status, events, images, volumes, environment references, and other configuration metadata. Referenced Secret values are not necessarily shown directly, yet the output can still reveal resource names, mount paths, images, nodes, and deployment topology.

Do not share `kubectl get -o yaml`, `describe`, audit logs, or events externally without reviewing for sensitive data. When investigating, extract only the needed fields and redact unnecessary metadata.

## 10. Secret Exposure Surface Matrix

| Surface | How Secrets Appear | Primary Safeguard |
|---|---|---|
| `docker inspect` | `Config.Env`, command, labels, or metadata | Restrict daemon permissions; avoid passing secrets via ENV/args when avoidable |
| Process list | Command-line arguments or environment | Do not put secrets in CLI; restrict process read permissions |
| `docker logs` | App printing config, headers, tokens, or exceptions | Never log secrets; redact and restrict log read permissions |
| Logging backend | Forwarded, exported, or backed-up logs | RBAC, retention, encryption, and export controls |
| Shell history | Commands with literal secret values typed directly | Do not type literal secrets; use stdin/secret manager |
| CI/CD logs | Command tracing, variable echoing, debug dumps | Protected secrets, disable trace, never echo |
| Dockerfile/history | `ARG`/`ENV` or `RUN` containing secrets | Do not use `ARG`/`ENV` for secrets; use BuildKit secret mounts |
| Image layers | Credential file COPYed then deleted in a later layer | Keep secrets out of build context/images |
| Compose config | Interpolated values or `.env` files | Do not dump sensitive config; protect source files |
| Kubernetes API | Secret objects, Pod specs, audit logs | RBAC, encryption at rest, external secret manager |
| Artifacts/caches | Temp files, logs, images, or build caches | Access controls, retention, scanning, and controlled cleanup |

A single secret can appear across multiple surfaces simultaneously. When investigating, trace the data's origin and path rather than checking only a single configuration file.

## 11. Designing a Secure Secret Delivery Flow

### 11.1. Separating Configuration and Secrets

Place regular configuration in environment variables or config files as appropriate. Put credentials in a secret manager or secret mount. Applications should support reading secrets from files, for instance via a variable containing only the path:

~~~text
DB_PASSWORD_FILE=/run/secrets/db_password
~~~

`DB_PASSWORD_FILE` does not contain the password; it only indicates the file location. The application reads the file with least privilege and never writes its content to logs.

### 11.2. Using a Secret Manager

A secret manager can issue credentials based on workload identity, policies, and lifetimes. Typical flow:

~~~mermaid
flowchart TD
    A["Workload starts"] --> B["Authenticate with workload identity"]
    B --> C["Secret manager checks policy"]
    C --> D["Issue secret or file mount"]
    D --> E["Application reads secret into memory"]
    E --> F["Application connects to dependency"]
    G["Rotation policy"] --> C
    H["Audit log"] --> C
~~~

Prefer short-lived credentials, least privilege, and automated rotation when the platform supports them. The secret manager itself must also be protected with RBAC, auditing, encryption, and recovery procedures.

### 11.3. Never Printing Secrets During Startup

Instead of logging the full configuration:

~~~text
DB_PASSWORD=...
API_TOKEN=...
DATABASE_URL=...
~~~

log status:

~~~text
Database configuration loaded
Database connection established
External API credential present
~~~

If a connection fails, log only necessary error codes, hostnames, or correlation IDs; strip passwords, tokens, and credential-bearing URL portions. Avoid logging entire exceptions or request headers if libraries might include secrets.

### 11.4. Secrets in Memory and Files

File-based secret mounts usually avoid putting values into image config and command arguments. Still, once the application reads the file, the value resides in process memory. Depending on the system, it may exist in core dumps, heap dumps, debug dumps, or swap.

Therefore:

- Restrict read permissions on secret files and parent directories.
- Do not enable uncontrolled core dumps/heap dumps in production.
- Protect hosts and `exec`/debug permissions.
- Delete temporary copies when no longer needed; avoid writing secrets to world-readable directories.
- Do not assume a secret file is encrypted simply because it is mounted read-only.

## 12. Verification and Prevention Workflow

You can incorporate these steps into development and operations workflows:

1. **Data classification:** identify which fields are secrets, personal data, or internal configuration.
2. **Source verification:** do secrets come from a CI secret store, orchestrator secret, external manager, or protected file?
3. **Command review:** ensure no literal passwords/tokens exist in Dockerfiles, scripts, command lines, or commands recorded in history.
4. **Image review:** ensure no secrets exist in the build context, image config, history, or layers.
5. **Inspect review:** identify who can inspect containers and whether environment/metadata hold sensitive values.
6. **Log review:** check startup, debug, error, access logs, traces, and centralized logs.
7. **Artifact review:** do not store secret files, dumps, caches, or sensitive logs in pipeline artifacts.
8. **Permission review:** restrict Docker daemon, registry, CI, Kubernetes API, log backend, and secret manager access.
9. **Rotation testing:** confirm credentials can be revoked and replaced without rebuilding images.
10. **Incident drills:** rehearse the response workflow using a dummy test token and verify all copies are accounted for.

## 13. Handling an Exposed Secret

Once a secret has appeared in inspect output, logs, history, image layers, or artifacts, treat that credential as compromised for everyone able to read that surface.

Recommended response order:

1. **Revoke or disable the credential:** prioritize preventing continued use of the exposed secret.
2. **Generate a replacement credential:** apply least privilege and an appropriate lifetime.
3. **Update workloads:** supply the new secret via a secret manager or secret mount and redeploy per workflow.
4. **Check for unauthorized use:** inspect audit logs, access logs, registry access, CI runs, and target systems.
5. **Scope all copies:** centralized logs, terminal transcripts, shell history, artifacts, image registries, caches, backups, and tickets.
6. **Remove or restrict copies per policy:** coordinate with system owners to handle old logs, artifacts, and images.
7. **Verify rotation:** check that new workloads use the new credential and the old credential is no longer valid.
8. **Record root cause and prevention:** fix the log generator or secret-passing method to prevent recurrence.

Deleting a log line or image tag is not enough to conclude the secret is gone. The secret may have been copied to other systems or downloaded. Rotation is the most critical step to render old credentials invalid.

## 14. Before-and-After Design Examples

### 14.1. Passing a Password via Command Line

Avoid:

~~~bash
docker run --rm app:1.0 \
  --db-password='example-placeholder'
~~~

Prefer supplying the secret as a file:

~~~bash
docker run --rm \
  --mount type=bind,source=/secure/runtime/db_password,target=/run/secrets/db_password,readonly \
  -e DB_PASSWORD_FILE=/run/secrets/db_password \
  app:1.0
~~~

`/secure/runtime/db_password` is an example path; protect the file on the host, restrict read permissions, and keep it out of source/build contexts. If using a platform with a built-in secret manager, prefer the platform's secret-delivery mechanism.

### 14.2. Writing Secrets in Dockerfile

Avoid:

~~~dockerfile
FROM alpine:3.21
ARG API_TOKEN
RUN echo "$API_TOKEN" > /app/token.txt
~~~

Use a BuildKit secret mount when the secret serves only a build step:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
RUN --mount=type=secret,id=api_token \
    tool-that-needs-token
~~~

The secret value is supplied to the builder via `--secret`; do not pass it via `ARG` or `ENV`. The invoked tool must still be configured not to print the token to output or save it into artifacts.

### 14.3. Logging Entire Requests

Avoid:

~~~python
logger.debug("request headers=%s body=%s", headers, body)
~~~

Prefer selecting an allowlist of fields and stripping sensitive headers:

~~~python
safe_headers = {
    "content_type": headers.get("Content-Type"),
    "request_id": headers.get("X-Request-ID"),
}
logger.debug("request metadata=%s", safe_headers)
~~~

This example only illustrates the principle. Payloads may still contain personal data or tokens in the body; define schemas and logging policies for your application.

## 15. Pre-Deployment Checklist

- Secrets are not hardcoded in Dockerfiles, Compose YAML, source code, or scripts.
- Passwords/tokens/private keys are not passed as CLI arguments.
- `ARG` or `ENV` are not used to store secrets in image builds.
- Secrets are absent from build contexts and image layers.
- BuildKit secret mounts are used for build steps needing credentials.
- `docker inspect` does not expose secrets via `Config.Env` or unnecessary metadata.
- Applications do not log environments, credentials, auth headers, or URLs containing passwords.
- CI does not echo secrets and disables shell tracing around secret handling.
- Shell history, terminal recordings, and artifacts are protected.
- Logging backends have RBAC, retention, and export controls.
- Docker daemon/socket access and inspect permissions are restricted.
- Kubernetes Secrets have appropriate RBAC and encryption at rest.
- Secret mounts are readable only by workloads that need them.
- Credentials have lifetimes, owners, and rotation workflows.
- Team knows how to revoke and investigate if a secret is exposed.

## 16. Conclusion

Sensitive information can leak across many surfaces of the container lifecycle. `docker inspect` can display environments and metadata; logs can contain configuration or requests; process arguments and shell history can record parameters; Dockerfiles, image history, and layers can retain build data; CI and orchestration systems can store copies of configuration.

Never pass secrets directly via the command line, write them to logs, or package them in images using `ARG`, `ENV`, or files deleted in later layers. Use secret managers, secret mounts, BuildKit secrets, and stdin mechanisms appropriately, while restricting access to daemons, logs, registries, CI, and the Kubernetes API. Every system still requires controlling host and process permissions because applications must use secrets at some point.

If a secret exposure is detected, revoke and rotate the credential first, then investigate copies in logs, history, artifacts, registries, and backups. Erasing traces does not invalidate old credentials; rotation, auditing, and fixing the root source of leaks reduce the risk of recurrence.
