# Keeping Secrets Out of Images, Build Arguments, and Logs

## 1. Why Is Keeping Secrets Out of Images a Core Requirement?

Applications running in Docker often need database passwords, API tokens, private keys, registry login credentials, signing keys, or credentials to fetch dependencies from private repositories. This data has two properties distinct from source code: **access to view it must be restricted** and **it must be rotatable and revocable without rebuilding the entire application**.

A flawed design can leak secrets into the Dockerfile, `docker build --build-arg`, image layers, image environment variables, config files copied via `COPY`, build stdout, or CI/CD logs. Even if the container runs properly afterward, anyone authorized to inspect the artifact or logs can extract the value.

Illustrative scenario:

1. A developer creates `.env.production` containing `DATABASE_PASSWORD` and `API_TOKEN`.
2. The Dockerfile uses `COPY . /app`, accidentally pulling that file into the build context and image.
3. `RUN rm -f /app/.env.production` removes the file in a later layer; the developer assumes the value is gone.
4. The image is pushed to a registry and remote build cache is exported by CI.
5. Anyone able to read image layers or an old cache snapshot can still extract the bytes of the sensitive file.

This mistake is not just about picking the right Dockerfile syntax. It is a matter of **managing secrets across the entire lifecycle: build → image → registry → deployment → process → logs → backups**.

This lesson belongs to the **Container Security** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: mastering Docker Engine, images, containers, networking, volumes, Dockerfile, BuildKit, Compose, resource controls, supply-chain security, and operational deployment.

After this lesson, you will be able to:

- Identify secret exposure surfaces across **image config, layer history, build context, build args, exported cache, provenance, CI logs, and application logs**.
- Explain why **`ARG`, `ENV`, `COPY secret then delete`, and improperly configured multi-stage builds** are not safe secret-passing mechanisms.
- Use **BuildKit `RUN --mount=type=secret`** for secrets needed only at build time and **`RUN --mount=type=ssh`** for authorized Git/SSH authentication flows.
- Distinguish **build-time secrets** from **runtime secrets** provided to running containers.
- Design Docker Compose `secrets`, file-backed credentials, and `*_FILE` patterns when supported by the image/application.
- Avoid printing secrets via shell tracing, package managers, HTTP URLs, process arguments, healthchecks, or log pipelines.
- Apply image scanning, Git secret scanning, artifact reviews, registry access controls, rotation, and auditing as complementary defenses.
- Practice with **dummy data** to verify BuildKit secret mounts do not persist as files in the final image.
- Build a checklist and incident-response runbook if a secret has been embedded into an image, registry, or logs.

## 2. Identifying Secrets, Where They Live, and Who Can Read Them

### 2.1 Data Categories Requiring Protection

| Category | Example | Why Sensitive? |
| --- | --- | --- |
| Database credential | `DB_PASSWORD`, connection string with username/password | Data read/write privileges |
| Access token | Git hosting token, cloud API key, registry token | API access or artifact pull/push rights |
| Private key | SSH private key, TLS private key, signing key | Authentication or signing impersonation |
| Encryption material | Data encryption key, KMS token | Can decrypt data or request decryption |
| Service account credential | JSON key, client secret | Workload identity privileges |
| Build-only credential | Private dependency token, SSH agent | Needed when building image; **must not exist at runtime** |
| Runtime-only credential | DB password, external API token | Needed when app runs; **must not reside in the image** |

**Not every configuration value is a secret.** Settings like `LOG_LEVEL=info` or `HTTP_PORT=8080` normally do not require password handling; conversely, `DATABASE_URL` can embed credentials inside a single string. Classify by **privilege scope and impact if leaked**, never solely by variable name.

### 2.2 Data Flow Model

```mermaid
flowchart TD
    DEV["Source + Dockerfile"] --> CONTEXT["Build context"]
    CONTEXT --> BUILDKIT["BuildKit / Docker builder"]
    CI["CI secrets / secret provider"] --> MOUNT["Secret mount scoped only to needed RUN"]
    MOUNT --> BUILDKIT
    BUILDKIT --> IMAGE["Image artifact: layers + config"]
    IMAGE --> REG["Registry / export / build cache"]
    REG --> ENGINE["Docker Engine"]
    RUNTIME["Runtime secret file / secret manager"] --> ENGINE
    ENGINE --> APP["Container process"]
    APP --> LOG["stdout/stderr / application logs"]
    BUILDKIT --> BLOG["Build logs / CI artifacts"]
    REG --> AUDIT["Registry access + image scanning"]
```

Secure design does not mean “having zero secrets anywhere.” Applications legitimately need secrets to talk to services. The goal is **delivering secrets at the right stage, to the right principal, for the right duration**, without inadvertently **copying secrets into more widely distributed artifacts/logs**.

### 2.3 Perspective Across Roles

- **Developers with source read access:** should not automatically read production credentials.
- **Builders/CI jobs:** receive only build secrets they need; never grant production DB rights to an image-build job.
- **Anyone permitted to pull images:** can inspect image filesystems, configs, and metadata; therefore images are not secret vaults.
- **Docker Engine administrators:** can typically inspect container configs, mounts, and runtime data, so restrict Docker API privileges.
- **Log/observability viewers:** should not see passwords/tokens simply while triaging errors.
- **Runtime application:** receives credentials matching business need, tightly scoped and rotatable.

**Trust boundary:** a secret embedded in an image travels everywhere the image is copied, mirrored, cached, exported, and stored—far beyond who should hold that secret.

## 3. Why Are Images Not Secret Vaults?

### 3.1 Images Are Metadata and Filesystem Layers

Docker/OCI images comprise an image config, one or more filesystem layers, and manifests linking them. Builders produce layers from build steps; registries store and distribute artifacts by tag/digest.

A secret can end up in multiple places:

- Bytes of a file `COPY`ed or `ADD`ed into a layer.
- Strings written by `RUN` into files inside the image filesystem.
- Values in `ENV` inside the image config.
- Sensitive strings visible in command history/metadata depending on builder and usage.
- Artifact or config files written by package managers during builds.
- Values in build logs, exported caches, or build attestations/provenance depending on config and builder.

Deleting a path from the **final filesystem view** does not guarantee its bytes are absent from earlier layers accessible in the image artifact or cache.

### 3.2 Anti-Pattern: COPY Then Delete

Example **not to use**:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY . .

RUN ./download-private-package.sh \
 && rm -f .env.production

CMD ["sh", "-c", "echo app-started"]
```

If the build context held `.env.production` and `COPY . .` placed it in the earlier layer, `RUN rm` only alters the filesystem view in a subsequent layer. Earlier layers and caches can still retain the secret.

**Never treat a `rm` after `COPY` as proof that sensitive files were scrubbed from the image.**

### 3.3 Anti-Pattern: Writing Secrets Inside One `RUN`

Even without landing in a separate layer, running:

```dockerfile
# INSECURE CONFIGURATION — for recognition only.
ARG PRIVATE_TOKEN
RUN echo "$PRIVATE_TOKEN" > /tmp/token \
 && ./fetch-dependency --token-file /tmp/token \
 && rm /tmp/token
```

still injects the secret into the build step environment, risking leaks via build metadata/history, logs, process inspection, child programs, or exported caches/artifacts. Never treat “write and delete in the same `RUN`” as sufficient protection.

Some metadata behavior varies across builders/versions/configs; the principle is **`ARG` is not designed to carry secrets**, even if inspecting one image output happens not to show it.

### 3.4 How Is `ENV` in a Dockerfile Dangerous?

```dockerfile
# INSECURE CONFIGURATION — never use real credentials.
ENV DATABASE_PASSWORD="example-secret"
```

`ENV` stores environment settings in image metadata and passes them to containers unless overridden. Anyone allowed to read the image config can read it. To reuse one image across multiple environments with distinct passwords, **never store passwords in `ENV`**.

Even clearing `ENV DATABASE_PASSWORD=""` in a later stage does not automatically purge secrets previously injected into build records/layers.

### 3.5 What Do Multi-Stage Builds Help With, and What Do They Not?

Multi-stage builds let you `COPY --from=build` only needed artifacts into the runtime stage, keeping build tools/dependencies out of the final image. When designed properly, they **reduce file exposure**.

Yet multi-stage builds **do not turn `ARG` into a secret mount**. Values can still leak via build logs, cache exports, intermediate stages, or outputs if a command copies/writes credentials. If you run `COPY --from=builder /root/.npmrc /app/.npmrc`, the final image still embeds authentication material.

**Principle:** use multi-stage builds to isolate build dependencies; use BuildKit secret mounts for **build-time secrets**, and copy **only secret-free artifacts** into the runtime stage.

## 4. Build Arguments, Build Environments, and Metadata Are Not Secret Stores

### 4.1 `ARG` Is for Non-Sensitive Build Parameters

Appropriate examples:

```dockerfile
ARG TARGETPLATFORM
ARG APP_VERSION=dev
ARG BUILD_MODE=release
```

These steer builds without granting access. Conversely:

```bash
# Contraindicated example: never pass credentials via --build-arg.
docker build --build-arg API_TOKEN=some-real-token -t example/app:bad .
```

The token can leak across multiple surfaces: recorded CI command lines, builder history/metadata in certain cases, provenance/attestations depending on mode, logs, or child tools.

**Guidance:** never pass passwords, private keys, or access tokens via `--build-arg`. Naming it `SECRET_TOKEN` does not keep its value secret.

### 4.2 `ARG` and `ENV` Differ in Lifecycle Yet Neither Should Hold Secrets

| Property | `ARG` | `ENV` |
| --- | --- | --- |
| Primary purpose | Build control parameters | Image/container environment config |
| Scope | Per stage per Dockerfile scoping rules | Written into the stage's image config |
| Can appear in build metadata/history? | **Yes**, depending on builder and usage | Observable via image config |
| Inherited at runtime? | Not automatically like `ENV` | Yes, unless overridden |
| Suitable for secrets? | **No** | **No** when placed in a Dockerfile |
| Appropriate examples | `APP_VERSION`, `TARGETARCH` | `PYTHONUNBUFFERED=1`, `LOG_LEVEL=info` |

**Note:** never reason “`ARG` isn't present at runtime, so it's safe.” Build outputs, intermediate images, or CI logs can still retain the value.

### 4.3 Image History, Provenance, and SBOMs

Modern pipelines generate **provenance attestations** and **SBOMs** to strengthen supply-chain traceability. These are valuable controls, yet you must understand what data gets emitted and who can read it.

- Image history/metadata may record instructions or build arguments depending on tooling.
- Build provenance can record build parameters at varying detail levels; never pass secrets in those parameters.
- SBOMs inventory components—they are not secret filters; a misplaced sensitive config file remains a risk.
- Build caches exported to registries or object storage have separate lifecycles/permissions; never treat caches as secret stores.
- Builder logs/CI artifacts may outlive images and be readable by wider audiences.

**Never solve leaks by disabling provenance/attestations.** The real fix is keeping secrets out of ARG/ENV/COPY and governing log/artifact access.

### 4.4 Secrets in Command-Line Arguments

Even outside Dockerfiles, a command like:

```bash
# Not recommended: token appears in command-line arguments.
some-client --token "actual-secret-value"
```

can leak via shell history, process argument listings, logs, or monitoring agents depending on OS/permissions. Prefer file descriptors, secret files, or tool-native credential helpers. Avoid embedding credentials inside URLs like `https://user:password@host/path`.

## 5. BuildKit `RUN --mount=type=secret`: Passing Secrets Strictly at Build Time

### 5.1 Mechanism

BuildKit supports **secret mounts** on `RUN` instructions. Secrets supplied by the CLI/builder session **appear only during the scoped build step** per BuildKit mechanics, without automatically committing into image filesystem layers.

```mermaid
flowchart LR
    CI["CI secret provider / host file"] --> BUILD["docker buildx build --secret ..."]
    BUILD --> RUN["RUN --mount=type=secret,id=..."]
    RUN --> FETCH["Tool reads file at /run/secrets/..."]
    FETCH --> ART["Secret-free artifact"]
    ART --> FINAL["Final runtime image"]
    RUN -.->|"Secret mount not committed to layer"| NIL["Secret mount absent from released image"]
```

Safety conditions:

- The secret file **must not simultaneously sit inside the build context and get `COPY`ed**.
- Build commands must not `echo`/`cat` the secret to stdout.
- Never copy the secret mount into the committed filesystem.
- Tools reading the secret must not write credentials into logs or exported cache outputs.
- Dockerfiles/base images/build scripts must be trusted; secret mounts **do not stop a malicious Dockerfile from exfiltrating the secret**.

### 5.2 Minimal Dockerfile Syntax

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=repo_token,required=true \
    test -s /run/secrets/repo_token \
    && echo "build authentication input available"
```

- `id=repo_token` identifies the secret at build time.
- `required=true` fails the step if the secret is missing, avoiding silently building broken artifacts.
- Default mount path is typically `/run/secrets/repo_token`.
- `test -s` verifies the file is non-empty **without printing its contents**.
- `echo` prints a fixed string without interpolating secret data.

This is a syntax sample. Production images require actual build/app logic and complementary hardening.

### 5.3 Supplying a Secret from a Host File

Assume the secret file lives **outside the build context**, or is properly excluded from it:

```bash
docker buildx build \
  --secret id=repo_token,src=/secure/path/repo-token.txt \
  -t example/app:dev \
  --load \
  .
```

`src=...` points to a file on the CLI host where supported. It is a placeholder path, not a literal path to create blindly. `--load` imports the image into the local Docker store when supported by builder/output format, avoiding registry pushes in labs.

**Never pass real secrets into an unreviewed Dockerfile/project**, since `RUN` itself can read and exfiltrate any mounted secret if altered maliciously.

### 5.4 Supplying a Secret from the CLI Environment

```bash
# Meaningful only when the variable is injected by a trusted secret manager/CI.
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag example/app:dev \
  --load \
  .
```

Here:

- `BUILD_REPO_TOKEN` is the **source environment variable** where the build CLI runs.
- `repo_token` is the **mount ID** inside the Dockerfile.
- This feeds BuildKit's secret mount, **not** `--build-arg repo_token=...`.
- Never run `printenv`, `echo "$BUILD_REPO_TOKEN"`, or `set -x` to debug the job.
- Use short-lived, read-only tokens scoped solely to required repositories wherever possible.

Some CLI variants have slightly different source/type flags; check `docker buildx build --help` for your installed version. Do not assume every Docker build backend supports secret mounts identically.

### 5.5 Mounting a Secret at a Tool-Expected Path

A package manager may look for a token inside a specific config file. For example, when `npm ci` pulls from a private registry:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps

WORKDIR /app
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --ignore-scripts

# Continue build, then copy only required artifacts into the runtime stage.
```

Corresponding build command:

```bash
docker buildx build \
  --secret id=npmrc,src=/secure/path/build.npmrc \
  -t example/private-app:dev \
  --load .
```

**Audit `.npmrc` contents carefully**: it may hold real credentials and registry URLs; never put it inside the build context or image stages. `--ignore-scripts` lowers risks from install-time scripts, though packages needing compile scripts may break—test that trade-off per project.

Important warning: `npm`, toolchains, or malicious dependencies can still read the mounted secret file during `RUN`. Never supply high-privilege tokens to builds running untrusted code/dependencies.

### 5.6 Ephemeral Does Not Mean Absolutely Immune

BuildKit secret mounts prevent **accidental** embedding of credentials into image layers. They **do not** block:

```dockerfile
# Contraindicated example: intentionally copying the secret into an artifact.
RUN --mount=type=secret,id=repo_token,required=true \
    cp /run/secrets/repo_token /app/bad-token-copy
```

If `/app/bad-token-copy` enters a committed layer/output, the secret still leaks. Redirecting `cat` to stdout/logs or baking the token into artifact names, cache keys, or generated files poses the exact same risk.

**Never certify safety merely by spotting `--mount=type=secret` in a Dockerfile.** Review every command executing while the mount is active and all emitted outputs.

## 6. BuildKit SSH Mounts: Proper Pattern for Git/SSH Access

### 6.1 Why Never `COPY` a Private Key?

Some projects clone private Git repositories over SSH during build. The wrong approach:

```dockerfile
# Insecure: never copy private keys into an image.
COPY id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@example.invalid:team/private-repo.git
RUN rm -f /root/.ssh/id_ed25519
```

Even when deleted in a subsequent layer, the private key can survive in image history/cache. Moreover, placing the private key in the build context already widens exposure.

### 6.2 Use SSH Agent Forwarding via BuildKit When Permitted

Dockerfile example:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS source

RUN apk add --no-cache git openssh-client

# known_hosts must be pinned/verified via a trusted channel.
RUN mkdir -p -m 0700 /root/.ssh \
 && printf '%s\n' 'example.invalid ssh-ed25519 <verified-host-public-key>' \
    > /root/.ssh/known_hosts

RUN --mount=type=ssh,required=true \
    git clone git@example.invalid:team/private-repo.git /src
```

The host key line is a **placeholder unsuitable for real builds**; in practice, supply a **host public key verified via a trusted channel** instead of disabling host key verification.

Illustrative build invocation:

```bash
docker buildx build --ssh default --tag example/app:ssh --load .
```

Prerequisites: the caller's SSH agent is running with keys scoped to the target repo, and the builder supports SSH mounts. Instead of baking the private key into the image, the build step uses scoped agent forwarding.

### 6.3 Limitations to Remember

- An SSH agent can be asked to sign/authenticate during that step; a malicious build script can **abuse agent access** while mounted.
- Never default to `StrictHostKeyChecking=no` just to make cloning succeed.
- Never omit proper `known_hosts` trust management.
- Never forward an agent holding push/admin keys when the build only needs read-only clone rights.
- Never let `git remote -v` log URLs containing HTTPS tokens.
- BuildKit SSH mounts and secret mounts serve **distinct purposes**: use SSH mounts for SSH/agent auth, secret mounts for secret files or env-backed secrets.

## 7. Build Context, `.dockerignore`, and Source Control

### 7.1 The Build Context Is Sent to the Builder

When running:

```bash
docker buildx build -t example/app:dev .
```

`.` defines the current directory as the build context. Files inside the context not excluded by ignore rules are accessible to the builder, and any `COPY . .` pulls them into filesystem layers.

If the directory contains `.env`, backups, private keys, or service-account JSONs, **do not expect the Dockerfile to magically know they are secrets**.

### 7.2 Sample `.dockerignore`

```dockerignore
.git
**/.env
**/.env.*
**/secrets/
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/service-account*.json
**/backups/
**/*.dump
**/*.sql.gz

# Exclude output files that accidentally contain resolved configs.
resolved-compose.*
debug-logs/
```

This is a **reference sample**: test actual patterns/paths against your context and Dockerfile. Projects with non-sensitive `.env.example` files can add negation rules where needed; avoid blindly excluding build-critical files.

**Limitations:** `.dockerignore` is not a secret manager, does not scrub data already committed to Git, does not protect secrets passed via `ARG` or `ENV`, and does not stop build scripts from printing external secrets.

### 7.3 Govern Both Git and CI Workspaces

- Use `.gitignore` to reduce accidental commits of untracked sensitive files.
- Enable secret scanning on commits/PRs and scan Git history when needed.
- Never keep real credentials in source; adding `.gitignore` after committing **does not erase Git history**.
- CI workspaces may hold temp files left by earlier steps; keep them out of build contexts.
- With remote Git contexts, Dockerfile-specific ignores, and advanced builder features, verify exactly which files get transferred; do not assume one vague rule fits every backend.
- Store `--secret src=...` files in a protected path, **not created inside source and forgotten**.

### 7.4 Prevent Download Scripts from Writing Token-Bearing Artifacts

A build tool can write credentials into cache files:

```text
/root/.npmrc
/root/.config/...
/home/build/.cache/...
/app/.env.generated
/build/output/settings.json
```

These paths are **tool-specific examples to check**, not universal across every tool. If a tool writes sensitive files inside the committed filesystem, BuildKit's secret mount alone is no longer enough. Configure tools not to persist credentials, or keep sensitive outputs out of exported artifacts/caches.

## 8. Build and CI/CD Logs: An Overlooked Leak Surface

### 8.1 Secrets Can Leak Even When the Final Image Is Clean

Suppose the built image holds zero tokens, yet CI runs:

```bash
# Contraindicated:
set -x
echo "$PRIVATE_REGISTRY_TOKEN"
npm config list
curl -v -H "Authorization: Bearer $PRIVATE_REGISTRY_TOKEN" https://example.invalid
```

These commands can emit tokens into stdout, shell tracing, or verbose headers depending on tooling and logging. Never use real tokens in practice examples.

**A clean image scan does not prove CI logs are clean.** Build logs often outlive tokens in pipeline systems and are readable by people unauthorized to view production secrets.

### 8.2 Log Sources to Govern

| Source | Leak Vector | Control |
| --- | --- | --- |
| Shell xtrace `set -x` | Expanded command lines printed verbatim | Disable tracing around secret-handling steps; never echo sensitive commands |
| BuildKit `--progress=plain` | Raw output from `RUN`, package managers, scripts | Never print secrets in `RUN`; restrict raw log access |
| Package managers | Verbose auth configs; error dumps | Disable verbose auth logging, review tool logs, use narrow token scopes |
| `curl -v` / HTTP debug | Headers, URLs, request details | Suppress Authorization/headers/tokens; use safe logging modes |
| `docker compose config` | Interpolated env and resolved `env_file` values | For validation only, run `docker compose config --quiet` |
| `docker inspect` | Image/container configs and environment values | Extract only allowed fields; restrict access |
| App stdout/stderr | Exceptions, request headers, config dumps | Structured logging, allowlist redaction, strip sensitive fields |
| Healthcheck logs | Probe command outputs persisted in container state | Lightweight probes; never echo credentials or pass them in argv |
| CI artifacts | Resolved YAML/JSON, test reports, caches | Never emit sensitive outputs; enforce minimal access/retention |
| Terminal history/screenshots | Literal tokens typed on commands | Never pass tokens in argv, shell history, or chat |

### 8.3 Why Can't You Rely Solely on Secret Masking?

Many CI platforms mask configured secrets automatically. However:

- Tokens can be base64-encoded, URL-encoded, or escaped.
- Strings can split across lines, spaces, or chunks.
- Secrets may land in artifact files rather than masked stdout.
- URLs embedding `username:password` may not match the registered secret pattern.
- Tools can log hashes, signed URLs, or derived short-lived session credentials unknown to the masker.

**Not emitting sensitive data in logs upfront is far stronger.** Masking is a secondary safety net, never permission to run `printenv` or dump full configs.

### 8.4 Secrets in Failed Command Output

A failing program might print:

```text
Request failed for https://user:password@private-host/path
Unable to load config with API_TOKEN=...
Command invoked: external-tool --token ...
```

These are **risk patterns**, not real system logs. Design error logging to capture operation codes, service/trace IDs, and diagnostic context **without embedding raw credentials in exception strings**.

## 9. Runtime Secrets Differ from Build-Time Secrets

### 9.1 When Is Each Secret Needed?

| Secret | Needed at Build? | Needed at Runtime? | Preferred Handling |
| --- | --- | --- | --- |
| Private package pull token | Yes | No | BuildKit secret mount or SSH agent mount |
| Private npm registry credentials | Yes | Usually no | Secret-mounted `.npmrc` scoped to install step |
| Database password | No | Yes | Runtime secret file or secret manager |
| OAuth client secret | No | Yes | Runtime secret manager/file scoped to service |
| Signing private key | Usually no | Yes for signing service | KMS/HSM or minimal-permission secret file |
| Public feature flags | Possibly | Yes | Non-sensitive build arg/env |
| Registry pull credentials | Needed by Engine/builder to pull | Not needed inside app image | Credential helper/registry auth of pulling environment |

**Never solve runtime DB passwords by feeding them to `docker build`.** At build time, the app should not connect to production databases anyway, and a single image should work across environments.

### 9.2 Pros and Cons of Runtime Environment Variables

Passing runtime credentials via env vars is widely supported, yet remember:

- Users with Docker Engine rights can read env vars in `docker inspect` or process introspection.
- App exception handlers/config dumps may accidentally log env vars.
- Spawned child processes/containers can inherit env vars.
- Credentials become tied to container/process lifetime, complicating refresh/rotation.
- Some apps only accept env vars—when unavoidable, harden context/CI/`inspect` access and runtime controls.

Thus **runtime env vars carry lower distribution risk than Dockerfile `ENV`**, yet remain weaker than dedicated secret mechanisms.

### 9.3 File-Backed Secrets and `*_FILE`

Many official images/entrypoints support `*_FILE`. For instance, PostgreSQL accepts its initialization password via:

```yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
```

The env var holds a **path**, not the password. Note that `*_FILE` works only when the **image/entrypoint explicitly implements it**—it is not a universal feature applied automatically by Docker Engine to arbitrary variables.

Custom apps can read secret files directly with minimal permissions and clean missing-file handling. Plan for rotation: know whether your app reloads files dynamically, reads once at startup, or needs coordinated restarts.

## 10. Docker Compose `secrets` and Security Limits

### 10.1 PostgreSQL Sample with File-Backed Secret

Compose example (illustrative only, **not a complete production stack**):

```yaml
name: runtime-secret-example-010

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

`./secrets/db_password.txt` holds a secret provisioned from a safe source. Never commit real passwords to repos or place that file inside a build context.

### 10.2 Key Characteristics to Understand

- Top-level `secrets` declares the source; each service must be **explicitly granted access** via `services.<name>.secrets`.
- Secrets typically mount at `/run/secrets/db_password` in supporting Compose implementations.
- In **local** Docker Compose, file-backed secrets generally rely on host file mounts **without automatically providing a full encrypted secret vault**.
- Depending on backend/source type, `uid`/`gid`/`mode` options have limitations; never assume bind-mounted files apply every override identically.
- Host administrators or broad Docker Engine controllers can still read the data—enforce RBAC, host hardening, and auditing.
- Compose secret files do not automatically rotate or force apps to reload when edited.
- Avoid printing full `docker compose config` outputs in CI when sensitive data exists; use `config --quiet` for syntax validation.

### 10.3 Do Not Confuse Compose Secrets with Swarm Secrets

Standalone Docker Compose and Docker Swarm implement secrets differently. **Never claim local Compose secrets are encrypted inside a Raft store or managed identically to Swarm secrets.** Understand the actual backend, filesystem permissions, and lifecycle of your system.

In cloud/Kubernetes/other orchestrators, use each platform's policy-compliant secret delivery; Compose files alone do not provide equivalent security guarantees everywhere.

### 10.4 Should Passwords Live in `.env`?

A `.env` file can be convenient for dev configuration, **yet is not encrypted**. `.env` also feeds Compose interpolation, so full `docker compose config` outputs can expose resolved values wherever referenced.

For real secrets:

- Never commit `.env` to Git; protect local file permissions.
- Never upload `.env` as a CI artifact.
- Prefer a secret manager or controlled file-backed secrets.
- Never print `docker compose config --environment` to logs containing sensitive values.
- Never pass sensitive `.env` values into Dockerfile `ARG`/`ENV`.

## 11. Application Code: Avoiding Leaks in Logs, Exceptions, and Healthchecks

### 11.1 Draw a Boundary Between Config Data and Logs

Unsafe code:

```python
# Contraindicated example, never run with real secrets.
import os
print(dict(os.environ))
```

If the container env holds credentials, `docker logs` or centralized log aggregators will store them.

Better pattern:

```python
import logging
import os

logger = logging.getLogger("app")

def startup():
    db_host = os.environ.get("DB_HOST", "db")
    logger.info("Starting database client", extra={"db_host": db_host})
    # Credential is read inside an authorized scope; never log secret content or URL with password.
```

Here only `DB_HOST` is logged as an example; in environments with sensitive hostnames, logging policy should restrict internal metadata too. Never interpret “don't log passwords” as “log everything else freely.”

### 11.2 Keep Secrets Out of URLs, Argv, and Tracebacks

When drivers take a connection string, never log raw strings like:

```text
postgresql://user:password@db.internal:5432/appdb
```

If an error object embeds that URL, `logger.exception(...)` can send it straight to error aggregators. Configure drivers/apps to **redact credentials**, avoid dumping raw config objects into exceptions, and test failure paths.

Similarly, passing `--password actual-secret` to subprocesses leaks via process argv. Use secret files, stdin, or safe credential helpers wherever supported.

### 11.3 Redaction Should Be Allowlist-Based

Simply replacing `PASSWORD=...` with `PASSWORD=***` is fragile because secrets also appear in `Authorization` headers, cookies, signed URLs, query parameters, JWTs, or differently named fields.

Better practices:

- Log an **allowlist** of explicitly needed diagnostic fields: event, code, duration, trace ID, retry count.
- Never serialize entire HTTP request/response headers or environments.
- Separate business, audit, and security logs with explicit retention/ACLs.
- Test redaction using **dummy values**, including special characters, newlines, and base64/URL encodings.
- Never treat masking as sole proof; minimize generating sensitive log data in application code first.

### 11.4 Healthchecks Need No Command-Line Passwords

Healthchecks may probe databases or APIs. Never run `curl -H "Authorization: Bearer ..."` with a literal token in YAML, command arguments, or probe output.

Instead:

- Expose a local `/health` endpoint with narrow access returning no sensitive data.
- Use credential-file/secret-manager-capable tools if auth is needed.
- Cap probe timeouts/concurrency to avoid retry storms.
- Never print full DB URLs with passwords to stdout/stderr.
- Ensure probes cause no data-mutating side effects.

## 12. CI/CD Workflows to Keep Secrets Out of Artifacts and Logs

### 12.1 Separate Trust Levels Across Pipeline Steps

```mermaid
flowchart LR
    PR["Untrusted PR"] --> VALID["Lint, unit tests, secret-free build or dummy fixtures"]
    VALID --> SAFE["PASS/FAIL result"]
    MAIN["Protected branch / approved release"] --> ACCESS["Short-lived, narrowly scoped build secret"]
    ACCESS --> BUILD["BuildKit secret mount / SSH mount"]
    BUILD --> SCAN["Check image + metadata + logs"]
    SCAN --> PUSH["Push tested image digest"]
    PUSH --> DEPLOY["Runtime receives separate deploy secrets"]
    DEPLOY --> ROTATE["Monitor, revoke/rotate per lifecycle"]
```

**Never grant production credentials to jobs running code from untrusted pull requests.** A modified Dockerfile or install script can print/exfiltrate mounted secrets; BuildKit secret mounts do not protect against a malicious script authorized inside that step.

### 12.2 Command Template in a Trusted Build Job

An approved pipeline might invoke:

```bash
# Conceptual example: BUILD_REPO_TOKEN provided safely by CI secret store.
# Never enable set -x or dump env.
docker buildx build \
  --secret id=repo_token,env=BUILD_REPO_TOKEN \
  --tag registry.example.invalid/team/app:release-123 \
  --load \
  .
```

**Never run against real registries/credentials without protection workflows, Dockerfile reviews, and image scanning.** This illustrates the mechanism, not an automated deploy script.

After building, test by version/digest; `push` requires separate narrowly scoped rights. **Build-time tokens** for private dependencies must never appear in the final runtime image.

### 12.3 Recommended Control Sequence

1. **Source review and secret scan** before granting credentials.
2. **Dockerfile review:** no `ARG SECRET`/`ENV PASSWORD`, no `COPY` of secret files, no env dumps.
3. **Dependency review:** trusted package install scripts and sources.
4. **Trusted build job:** attach BuildKit secrets solely to permitted steps.
5. **Policy-compliant build log review:** prevent tokens, credentialed URLs, or debug dumps in logs.
6. **Artifact verification:** check final image config, history, filesystem outputs, and metadata/attestations.
7. **Registry push:** approved artifacts only, separate push/pull permissions, clear retention.
8. **Runtime deployment:** inject environment-specific secrets at deploy time without rebuilding images per DB password.
9. **Runtime monitoring:** alert on secret leaks in logs, track image digests and permissions.
10. **Rotation/revocation:** support swapping secrets and validating recovery afterward.

### 12.4 Build Caches and Remote Builders Require Separate Review

When builders run remotely, secrets mount onto trusted builder workers. Verify:

- Who controls the remote builder and build workers?
- Are caches exported to a registry, and who can read them?
- Is debug/tracing enabled that could leak secrets into logs?
- Do tools persist secrets into artifacts captured by remote caches?
- Can untrusted PR builds share a stateful/credentialed builder?
- Are credentials short-lived/scoped and revoked post-job?

**Never promise a secret can never exist on any machine merely because BuildKit was used.** BuildKit protects image layers cleanly, yet the host/builder and authorized scripts remain part of your trust boundary.

## 13. Exercise A: BuildKit Secret Mount with a Dummy Token

**Objective:** build an image where `RUN` sees a **temporary** secret file, yet the final image contains only a non-sensitive artifact. Verify the mount path is absent at runtime **without ever using a real token**.

**Prerequisites:** Docker Engine with active BuildKit/Buildx, ability to pull `alpine:3.21`, permission to build images in a **dedicated lab environment**. Commands use POSIX shell; adapt file creation for PowerShell. Never run against production builders/registries with strict policies.

### 13.1 Directory Layout

```text
secret-build-lab-010/
├── Dockerfile
├── .dockerignore
└── secrets/
    └── lab_token.txt
```

`secrets/lab_token.txt` holds a **dummy fixture**, not a live credential.

### 13.2 Create the Dummy Token

```bash
mkdir -p secrets
printf '%s\n' 'fixture-only-not-a-real-secret-010' > secrets/lab_token.txt
chmod 600 secrets/lab_token.txt
```

Never put a real password in and call it a “fixture.” This string holds zero rights on any API, registry, or database.

### 13.3 `.dockerignore` to Keep Secrets Out of Context

Create `.dockerignore`:

```dockerignore
secrets/
.git
.env
.env.*
*.pem
*.key
```

`.dockerignore` prevents `secrets/` from entering the **build context**, while `--secret src=...` passes the file independently to BuildKit's secret mount. These are two **separate** data channels: context files vs. secret mounts.

### 13.4 Complete Dockerfile

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

RUN --mount=type=secret,id=lab_token,required=true \
    test -s /run/secrets/lab_token \
    && mkdir -p /out \
    && printf '%s\n' 'artifact-built-without-embedded-token' > /out/result.txt

FROM alpine:3.21

COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

Breakdown:

- The build step verifies `/run/secrets/lab_token` **exists and is non-empty**.
- It writes `/out/result.txt` with a static string, **copying no secret**.
- The final stage copies only `result.txt`.
- No `ARG`/`ENV` carries the token.
- Nothing prints the token to stdout/stderr.
- `test -s` is a simple technical check, not formal verification of every real script's safety.

### 13.5 Build with the File-Backed Secret

From the lab folder:

```bash
docker buildx version

docker buildx build \
  --secret id=lab_token,src=./secrets/lab_token.txt \
  -t secret-build-lab-010:good \
  --load \
  .
```

With BuildKit support, the build succeeds. Missing the file fails immediately due to `required=true`. **Never disable `required=true` just to push past missing-secret errors** when real dependencies require authentication.

### 13.6 Run the Image and Confirm the Mount File Is Absent

```bash
docker run --rm secret-build-lab-010:good

docker run --rm \
  --entrypoint sh \
  secret-build-lab-010:good \
  -c 'test ! -e /run/secrets/lab_token && echo secret-mount-not-present'
```

Expected output of the first command:

```text
artifact-built-without-embedded-token
```

Expected output of the second command:

```text
secret-mount-not-present
```

These outputs are **expected** results, not executed during authoring. Finding `/run/secrets/lab_token` absent at runtime aligns with the design, **though it is not formal proof that zero sensitive bytes remain across all caches or layers**.

### 13.7 Inspect Metadata Within Lab Scope

Because this image used only a **dummy token**, you can safely inspect:

```bash
docker image inspect \
  --format '{{json .Config.Env}}' \
  secret-build-lab-010:good

docker history --no-trunc secret-build-lab-010:good
```

These display metadata/build instructions. **Never post raw production image outputs to public channels** without review; inspecting production artifacts requires proper authorization.

Even when a grep against image config finds no fixture string, remember risks across layers, caches, logs, and auxiliary files. Verification must be **multi-layered**, never relying solely on `grep`.

### 13.8 Clean Up the Lab

```bash
docker image rm secret-build-lab-010:good
```

Remove the lab image only when no container references it. Removing a local tag does not purge remote caches, pushed images, or copies elsewhere. Never run `docker system prune -a` to clean up a lab on a shared Engine.

## 14. Exercise B: File-Backed Compose Runtime Secrets Without Printing Content

**Objective:** separate **runtime secrets** from images and env vars; the service verifies the mounted secret exists **without printing secrets to logs**.

This uses the same **dummy token** concept inside an independent Compose lab folder. Recreate the fixture string as in Section 13.2 if needed.

### 14.1 Layout and Compose File

```text
runtime-secret-lab-010/
├── compose.yaml
└── secrets/
    └── runtime_token.txt
```

Create `secrets/runtime_token.txt` with a dummy value:

```bash
mkdir -p secrets
printf '%s\n' 'runtime-fixture-not-a-real-token-010' > secrets/runtime_token.txt
chmod 600 secrets/runtime_token.txt
```

Create `compose.yaml`:

```yaml
name: runtime-secret-lab-010

services:
  reader:
    image: alpine:3.21
    command:
      - sh
      - -ec
      - |
        test -s /run/secrets/runtime_token
        printf 'runtime-secret-file-present\n'
        sleep 60
    secrets:
      - runtime_token
    restart: "no"

secrets:
  runtime_token:
    file: ./secrets/runtime_token.txt
```

Here `reader` receives only `runtime_token`; the source file resides on the host per local Compose semantics. There is no `ENV API_TOKEN=...`, no build args, and zero content printed.

### 14.2 Validate Model and Run

```bash
docker compose version
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 reader
```

Expected log while running:

```text
runtime-secret-file-present
```

`test -s` verifies file existence/non-emptiness without printing its contents. If the file is missing, Compose or the command fails; check exact lab path/permissions rather than loosening host-wide permissions.

### 14.3 Verify What to Avoid

**Never** run:

```bash
# Contraindicated with real secrets:
docker compose exec reader cat /run/secrets/runtime_token
docker compose exec reader env
docker compose config --environment
```

Even with dummy fixtures granting no real access, this lesson builds the **habit of never printing secrets**. To verify presence, use an exit-status-only probe:

```bash
docker compose exec -T reader sh -c 'test -s /run/secrets/runtime_token'
```

Exit code 0 indicates the file exists and is non-empty without emitting its value.

### 14.4 Clean Up Only This Project

```bash
docker compose down
```

The lab container is removed; host file `secrets/runtime_token.txt` **is not automatically deleted**. Clean up the test file via standard filesystem steps when done. Never run `down --volumes` or Docker prune across unrelated projects.

**Combined takeaway:** build-time secrets enter via **BuildKit RUN mounts**, while runtime secrets enter **container services** when the app runs. Never merge both into a credential-laden image.

## 15. Exercise C: Verifying Safety Using Fixtures, Never Real Secrets

**Objective:** establish a repeatable review checklist without spreading live credentials.

### 15.1 Checks to Run

1. **Source scan:** any `.env.production`, private keys, or tokens accidentally committed?
2. **Dockerfile scan:** any `ARG PASSWORD`, `ENV API_KEY`, `COPY .env`, `RUN echo token`, or `ADD secrets`?
3. **Build context review:** do `.dockerignore` and the source tree exclude sensitive files from context?
4. **BuildKit mount review:** do secrets mount only on needed `RUN` steps without being copied into layers/outputs?
5. **Image metadata review:** any sensitive fields in `ENV`, entrypoints/commands, or history?
6. **Image content scan:** any configs/tokens/private keys inside the final filesystem?
7. **Cache/attestation review:** do exported caches or provenance embed sensitive parameters?
8. **Log review:** do stdout/stderr, build logs, CI artifacts, app logs, or healthcheck state leak the fixture string?
9. **Registry/access review:** who can pull images, fetch caches, read logs, and access provenance?
10. **Rotation drill:** if a build/release token is revoked, can pipeline and runtime swap secrets without rebuilding for a DB password?

### 15.2 Never Test with Real Secrets

Create a clearly synthetic token-shaped fixture to verify logging redaction, such as:

```text
fixture-token-for-testing-only-010
```

Never use strings resembling valid live credentials. When testing redaction, limit tests to **authorized test files/images/logs** and never upload artifacts holding live tokens.

### 15.3 Why Substring Search Alone Is Insufficient

A secret may be:

- Base64-encoded or URL-encoded.
- Split into chunks before writing.
- Stored in binary formats or SQLite caches.
- Partially logged inside error URLs.
- Retained in earlier image layers or remote caches skipped by final-filesystem scans.
- Preserved in older unpurged logs.

Hence **not finding a literal string** never proves full system safety. Audit data flows and restrict access upfront, treating scanners as corroborating evidence.

## 16. Operating Secrets: Authorization, Rotation, and Auditing

### 16.1 Principle of Least Privilege

Every secret needs an explicit:

- **Owner and purpose**.
- **Authorized subject**: service, build job, release operator.
- **Scope**: read-only repo, specific database schema, specific API endpoint.
- **Lifetime/expiry**: short-lived tokens wherever feasible.
- **Usage boundary**: exact build step, container, and path.
- **Revocation/rotation path**: without editing source or rebuilding images containing new secrets.
- **Audit trail**: issuer, usage, failures, abuse alerts.

For instance, a token reading one private package should never hold permissions to push images, edit source repos, or touch production cloud resources.

### 16.2 Separate Build Identity from Runtime Identity

A CI pipeline building from a private Git repo must never receive the **production database password**. Likewise, a runtime API needs no registry admin token just to read business data.

Workflows benefit from distinct identities:

| Identity | Need | Recommended Credential |
| --- | --- | --- |
| Approved CI builder | Read private deps/source | Narrow read-only token or SSH agent mount |
| Registry image pusher | Push tested artifact | Repo-scoped registry push credential |
| Docker Engine puller | Pull image | Dedicated registry pull auth |
| Runtime API | Call downstream DB/APIs | Narrow, rotatable runtime secret |
| Migration job | Alter schema on release | Dedicated DDL credential, withheld from API |
| Observability | Collect logs/metrics | Scoped viewer rights; never reads secrets by default |

### 16.3 Rotate Secrets Without Rebuilding Images

A major benefit of **keeping secrets out of images** is promoting the **exact same image digest** across dev/staging/production while each environment supplies its own runtime credentials.

When rotating a secret:

1. Provision the new credential via protected secret manager/file.
2. Verify whether the app reloads/reconnects automatically or plan a controlled restart.
3. Switch workloads to the new credential and monitor auth errors.
4. Revoke the old credential after the overlap window per policy.
5. Check logs and audits; confirm the new credential is never logged.
6. Record the release/runtime config version **without storing credential values**.

Never rotate secrets by editing `ENV API_TOKEN=...` in a Dockerfile and pushing a new image.

### 16.4 Credential Previously Embedded in an Image: Tag Overwrite Is Not Enough

If a secret ever entered an image layer and that image was pushed, re-tagging `latest` to a clean image **does not delete the old digest everywhere**. Copies can linger in registries, caches, developer laptops, CI runners, mirrors, and backups.

Always **revoke/rotate the secret first**, then clean up copies/artifacts per retention policies and tighten access. Registry garbage collection/retention follows its own rules; deleting a tag never guarantees immediate byte erasure.

## 17. Incident Response: When a Secret Leaks

### 17.1 Recognizing Leak Scenarios

- Token appears in `docker history` or image config.
- Credential sits in an earlier filesystem layer even though removed in the final layer.
- `.env` or private key committed to Git.
- `docker build --build-arg ...` secret exposed in logs, CI jobs, or provenance.
- `docker compose config` prints interpolated passwords into PR logs.
- App logs `Authorization` headers or DB URLs to `docker logs`.
- Remote cache or artifact retains auth files copied from a builder.
- Over-scoped Docker Engine/registry credentials accessed without authorization.

### 17.2 Eight-Step Response Process

1. **Stop further spread:** disable leaking log/debug paths or failing pipelines; restrict artifact read permissions.
2. **Classify the secret:** token, password, signing key, cloud credential; map its privileges, blast radius, and receiving systems.
3. **Revoke/rotate:** revoke active credentials immediately; for signing keys, evaluate impact on previously signed artifacts.
4. **Inventory copies:** Git history/forks, image digests, registries/mirrors, builder caches, CI logs/artifacts, developer machines, backups.
5. **Audit access:** check registry pulls, CI downloads, cloud API calls, and app auth events across the exposure window.
6. **Remediate root cause:** remove secrets from Dockerfiles/source/build args/logging; switch to mounts/secret managers and narrow scopes.
7. **Verify post-fix:** rebuild clean artifacts, scan, test, roll out/rotate, verify app functionality, and prove leak paths are closed.
8. **Document and improve policy:** post-incident review, retention, training, detection rules, owners, and timelines.

**Simply deleting logs or untagging images is insufficient if anyone could have read/copied the secret.** Assess real exposure and severity per organizational policy.

### 17.3 When a Credential Cannot Be Revoked Immediately

Some legacy keys shared across multiple apps cannot rotate instantaneously. Interim mitigations:

- Restrict network/IP allowlists or narrow credential permissions if supported.
- Cap rate/transaction scope and enable abuse alerts.
- Plan a controlled transition supporting dual active keys during rollout if needed.
- Ensure logging records zero additional copies.
- Prioritize permanent rotation—never treat interim mitigations as long-term fixes.

## 18. Common Mistakes and Fixes

| Mistake / Symptom | Cause | Fix |
| --- | --- | --- |
| `ARG PRIVATE_TOKEN` used for private registry login | Confused build arg with secret transport | Switch to BuildKit secret mount or credential helper |
| `ENV PASSWORD=...` in Dockerfile | Baked runtime credential into image config | Remove from image, rotate, pass runtime secret separately |
| `COPY . .` pulls `.env` into image | Unfiltered build context | Keep secrets out of source, add `.dockerignore`, audit `COPY` |
| `RUN rm .env` yet token still exposed | File remained in prior image layer | Never `COPY` initially; rebuild clean and rotate credential |
| Multi-stage build yet cache retains token | Builder stage/remote cache persisted file | Use secret mounts, inspect tool outputs and cache exports |
| `RUN --mount=type=secret` still leaks | Build script echoed/copied secret or tool saved config | Audit `RUN`/logs/filesystem; write no credentials to artifacts |
| Build fails on `required=true` | CLI missed passing `--secret id=...` | Fix secret ID/source safely; never disable the guard |
| `npm ci` fails against private registry | Wrong `.npmrc` mount path/user or missing token scope | Fix mount target, permissions, registry, CI secret scope |
| Private Git repo clone fails | Missing SSH agent key/rights or unverified host key | Use SSH mount/agent with verified `known_hosts` |
| Pipeline withholds secrets on PRs | Untrusted PR isolation working | Correct behavior; use dummy fixtures, never prod secrets |
| CI prints token via `set -x` | Shell xtrace logs expanded commands | Disable tracing on sensitive steps; rotate if leaked |
| `curl -v` logs Authorization | Verbose HTTP debugging | Switch to header/secret-free logging |
| `docker compose config` leaks env | Prints interpolated model | Run `config --quiet` for validation |
| `docker inspect` exposes DB URL | Password stored in container env | Restrict Engine access; switch to file secrets where supported |
| Secret file present yet app complains missing | Wrong mount path, permissions, or app lacks `*_FILE` | Check path/scope/user without printing contents |
| Edited secret file yet app uses old key | App reads once at startup/caches value | Perform controlled reload/restart; test rotation |
| Container logs password on exception | Serialized full config/error URL | Redact in app code; use logging allowlist |
| Image scan clean yet CI logs leaked token | Artifact and log surfaces differ | Govern and protect logs, caches, and artifacts alike |
| Deleted old image tag yet secret still exposed | Digest/layers/caches/backups remain | Rotate secret and purge copies per retention/IR |
| `.dockerignore` exists yet secret is in Git | Ignore filters only build context | Scrub/rotate/enforce history policy and secret scanning |
| Token appears in build provenance | Token passed as build arg/parameter | Keep secrets out of build parameters; use mounts and inspect metadata |
| App uses registry admin token to read DB | Overly broad identity, credential reuse | Separate build/registry/runtime identities under least privilege |
| Healthcheck echoes connection string | Probe printed config for debugging | Redesign check to emit no credentials |
| Secret mount used in untrusted build script | Script can read and exfiltrate secret | Grant secrets only to reviewed builds on trusted runners |

### 18.1 Quick Diagnostic Sequence

When suspecting a leak:

1. **Which surface?** Source, image, history, cache, attestation, CI logs, or runtime logs?
2. **Is the credential still active?** Revoke/rotate before continuing releases.
3. **Who had read access?** Registry readers, CI log viewers, Docker Engine admins, Git readers.
4. **How did it enter?** `ARG`, `ENV`, `COPY`, `RUN` script, `env_file`, stdout, or debugging.
5. **Where are copies?** Old digests, remote caches, Git history, artifacts, screenshots.
6. **What is the replacement?** BuildKit mounts or narrowly scoped runtime secret files/managers.
7. **How to verify?** Static review, fixture lab, metadata/content scans, log assertions, rotation tests.
8. **How to prevent recurrence?** CI policies, branch protection, scanning, reviews, RBAC, auditing.

## 19. Security Review Checklist for Dockerfiles, Compose, and CI

### Dockerfile and BuildKit

- [ ] No literal secrets in `ARG`, `ENV`, `LABEL`, `RUN`, or `CMD`.
- [ ] No `COPY/ADD` bringing `.env`, keys, or tokens into layers.
- [ ] `.dockerignore` excludes sensitive files from build context.
- [ ] Build-only credentials passed via BuildKit secret mounts or SSH mounts.
- [ ] `RUN` steps with secret mounts never print, copy, or serialize credentials.
- [ ] Package managers never persist auth configs into exported layers/caches.
- [ ] Multi-stage builds transfer only secret-free artifacts into the final stage.
- [ ] Builds never run untrusted Dockerfiles/scripts alongside production secret rights.
- [ ] Image config/history/provenance reviewed per policy.
- [ ] Build caches, registry mirrors, and builder trust governed explicitly.

### Docker Compose and Runtime

- [ ] Docker image is reusable across environments without baking DB passwords.
- [ ] Runtime secrets granted strictly to the **exact needed service**, never every container.
- [ ] Host secret files protected and kept out of Git/CI artifacts.
- [ ] App/entrypoint genuinely supports `*_FILE` if used.
- [ ] Full `docker compose config` never run unchecked in jobs holding credentials.
- [ ] Never print env vars, secret contents, or raw `inspect` to public channels.
- [ ] Least privilege enforced across Docker Engine, registries, and DBs.
- [ ] Rotation/reload runbooks and credential audits maintained.
- [ ] Healthchecks, command args, and startup logs disclose zero secrets.

### CI/CD and Incident Response

- [ ] Untrusted PRs receive zero production secrets.
- [ ] Shell tracing, full env dumps, and verbose HTTP headers disabled around tokens.
- [ ] Secrets are short-lived and narrowly scoped per job.
- [ ] Build logs/artifacts and remote caches enforce access/retention policies.
- [ ] Source, image metadata/filesystems, and artifacts scanned appropriately.
- [ ] Alerts configured for committed or logged secrets.
- [ ] Pipelines emit only PASS/FAIL or allowlisted metadata where needed.
- [ ] Leak response covers revocation/rotation, copy inventory, and audit inspection.
- [ ] Untagging or log deletion never treated as replacing rotation.
- [ ] Rotation drills tested without rebuilding images.

## 20. Self-Check Questions

1. **Why not put a DB password in Dockerfile `ENV`?** Its value resides in image config and distributes everywhere the image is shared.
2. **Does `ARG` not existing automatically at runtime make it safe for tokens?** No; build metadata, logs, history/provenance, and command usage can still leak it.
3. **Why is `COPY .env` followed by `RUN rm .env` still dangerous?** The secret likely persists in the earlier layer.
4. **Do multi-stage builds replace BuildKit secret mounts?** No; they trim runtime artifacts without protecting build args, logs, or caches.
5. **What problem do BuildKit secret mounts solve?** Supplying temporary secrets scoped to `RUN` without committing the mounted file into an image layer.
6. **Do secret mounts protect if a malicious Dockerfile intentionally prints the token?** No; a script given the mount can read and exfiltrate it.
7. **What does `required=true` help with?** Fails the build explicitly when a needed secret is missing.
8. **Should you use `--build-arg TOKEN=...` or `--secret id=...` for private dependencies?** Secret mounts.
9. **Why is `.dockerignore` still needed when using secret mounts?** To avoid accidentally sending/copying sensitive files from the build context.
10. **Does `.dockerignore` remove credentials already committed to Git?** No.
11. **Why must `.npmrc` not be copied from the builder to the final stage?** It can contain registry tokens.
12. **How does `RUN --mount=type=ssh` differ from a secret mount?** It exposes SSH agent/SSH authentication per supported mechanics instead of copying private keys.
13. **Why must SSH host keys still be verified?** To mitigate connecting to spoofed hosts.
14. **Should BuildKit secret mounts be enabled on untrusted PR builds?** No; untrusted code/scripts can read and exfiltrate them.
15. **Why is `set -x` a risk?** Shell tracing can print commands with expanded secret variables.
16. **What does `docker compose config --quiet` help with?** Validates the model without printing full resolved configs on success.
17. **Does `docker compose config --quiet` guarantee runtime secrets are safe?** No; it only reduces config command output exposure.
18. **Are runtime environment variables completely safe?** No; actors with matching Engine/process access can inspect them.
19. **Does `POSTGRES_PASSWORD_FILE` work with every image?** No; the entrypoint/app must explicitly support it.
20. **Are local Compose secrets automatically encrypted stores?** No; they depend on file mounts, host/backend, and permissions.
21. **Why must Docker socket access be restricted?** Anyone controlling the Engine can inspect and manipulate containers and mounts with high privileges.
22. **Should build tokens and production DB passwords share the same credential?** No; separate identities, scopes, and lifecycles.
23. **Why shouldn't full `docker inspect` dumps be pasted into issues?** Environments and metadata can hold secrets.
24. **If CI masks tokens in logs, can you freely print env vars?** No; masking may miss encoded, split, or artifact-stored variants.
25. **If a token leaked to a registry and the tag was deleted, is the risk over?** No; digests, layers, caches, and copies may remain—revoke/rotate first.
26. **Must a new image be built every time a DB password rotates?** No, when runtime secrets are injected separately and the app supports refresh/restart.
27. **Do secret mounts automatically delete credential files written by package managers?** No; tool-created outputs must be controlled separately.
28. **Why is embedding secrets in URLs dangerous?** They can leak via argv, logs, error messages, history, and tracing.
29. **Upon spotting a leak, prioritize deleting logs or rotating credentials?** Stop further spread and revoke/rotate by risk priority; deleting logs alone is insufficient.
30. **How do you prove a lab is safe without using real tokens?** Use dummy fixtures, verify mount behavior/exit codes, and review outputs free of secrets.
31. **Why should image provenance still be kept?** It supports traceability; keep secrets out of build parameters rather than disabling provenance.
32. **What is the core lesson of separating build-time and runtime secrets?** Each secret appears only at the stage/service needing it, never packaged into distributable artifacts.
33. **Is a clean image scan proof of zero secret leaks?** No; check logs, caches, Git history, CI artifacts, and runtime environments.
34. **Why should logs use allowlists?** Redacting fields named `PASSWORD` misses tokens in URLs, headers, or other structures.
35. **What is a solid release flow for images using private dependencies?** Review source/Dockerfile, mount a short-lived read token via BuildKit, build/test/scan, audit artifacts/logs, and push the approved digest.

**Key Takeaway:** **Images are copyable artifacts and must never be used as secret vaults.** Keep credentials out of `ARG`/`ENV`, `COPY`-then-delete patterns, and CLI/logs; multi-stage builds and `.dockerignore` help but do not replace proper secret delivery. Use **BuildKit `--mount=type=secret`/`--mount=type=ssh` for build time**, and **Compose runtime secrets or secret managers** for running containers. Always minimize privileges, withhold credentials from untrusted builds, keep secrets out of CI/healthcheck/app logs, audit images/caches/metadata, and prepare **rotation/revocation** if leaks happen. The goal is **the right secret, at the right stage, for the right service, with minimal privileges, never turning into an uncontrolled artifact or log**.
