# Supplying Build-Time Secrets Without Storing Them in Images or Shared Caches

A Docker build may need to download libraries from an internal registry, read artifacts from object storage, access a private Git repository, or call an authenticated API. In those cases, the builder **needs temporary access**, yet the image released to the runtime environment **must not contain the tokens, passwords, or SSH private keys used during the build**. If those secrets leak into image layers, metadata, build logs, or caches exported to a registry/CI, removing them from the Dockerfile in a later build **does not automatically revoke the exposed information**.

Docker BuildKit provides **secret mounts**, **SSH mounts**, and authentication mechanisms for **remote Git contexts** so the builder receives credentials only when needed, instead of using `ARG`, `ENV`, or `COPY` for secrets. However, mount mechanisms **do not automatically protect against malicious build commands or application configs writing out tokens**: the pipeline must still control who runs commands, which files are generated, logs, caches, and published artifacts.

This lesson is part of the **Supply Chain Security** chapter of the Docker module. After studying it, you can supply credentials into the exact `RUN` step, identify what data can leak into images/caches, design multi-stage and CI builds with clear trust scopes, check for leakage signs, and respond when tokens are exposed. The lab uses **a dummy string with no authentication value** and requires no real service logins.

> **Technical scope:** Docker Engine with BuildKit and Docker Buildx/Compose v2; primary examples use Linux containers, Bash, and `alpine:3.21`. Certain syntax, notably `RUN --mount=type=secret,...,env=...`, requires a supporting Dockerfile frontend (since Dockerfile v1.10.0). Remote builders, Docker Desktop, rootless setups, and CI differ in transport and cache storage capabilities; verify actual versions and trust models.

## 1. Threat model: where can secrets flow?

Consider a pipeline downloading a private library while building an API:

```mermaid
flowchart LR
    VAULT["CI secret store / Vault<br/>time-bound credential"] --> CLIENT["Build client / CI runner"]
    CLIENT --> BUILDER["BuildKit builder"]
    BUILDER --> STEP["RUN: fetch private dependency"]
    STEP --> ART["Application artifact"]
    ART --> IMAGE["Runtime image"]
    STEP --> CACHE["Build cache / cache mounts"]
    STEP --> LOG["Build logs / CI artifacts"]
    BUILDER --> ATTEST["Provenance / metadata"]
    IMAGE --> REG["Registry"]
    CACHE -. "May be exported/shared" .-> REG
```

The goal of a secure workflow is **not** forbidding the builder from seeing credentials—it must use credentials to authenticate. The goal is **limiting when, where, and with what consequences** that visibility occurs.

| Location | Can hold secrets if mishandled? | What to protect |
| --- | --- | --- |
| Machine/runner supplying secrets | Yes | Env vars, credential files, shell history, runner permissions, and lifecycle |
| Dockerfile and build context | Yes | Source, `.env`, `.npmrc`, `settings.xml`, SSH keys, Git history |
| BuildKit `RUN` using secret mount | Secret exists **temporarily during the step** | Executed commands must be trusted; never write credentials to other filesystems or stdout |
| Build output layers | Yes if `RUN`/`COPY` writes sensitive data | Inspect every layer, not just the final filesystem |
| Builder cache and cache exports | Yes if earlier steps wrote artifacts holding secrets | Avoid untrusted caches; control readers/writers |
| Cache mounts for package managers | May hold credentials, URLs, private artifacts, or debug logs | Isolate and clean; never treat cache mounts as secret stores |
| Image config, history, and attestations | Yes if `ARG`/`ENV`/labels are misused | Metadata can be distributed broadly |
| Build logs, CI artifacts, and telemetry | Yes when commands print tokens or enable verbose/trace | Mask, redact, restrict read access, manage retention |
| Registry holding images/caches | Yes if secrets were copied into artifacts/layers | Least-privilege access, auditing, rotation, revocation |

**Secrets** here include more than passwords/API tokens. SSH private keys, cloud credentials, client certificates, signed URLs, and credential-bearing config files all require similar treatment. Beyond secret values themselves, **secret names, internal paths, repository names, and private package names** can also be sensitive metadata.

## 2. Why `ARG`, `ENV`, and `COPY` are unsuitable for passing credentials

### 2.1. `ARG` is a build-time input, not a secret store

```dockerfile
# ANTI-PATTERN — READ ONLY, DO NOT BUILD WITH REAL TOKENS.
FROM alpine:3.21
ARG PRIVATE_TOKEN
RUN wget --header="Authorization: Bearer ${PRIVATE_TOKEN}" \
    -O /tmp/private-file https://example.invalid/private-file
```

`ARG` does not automatically become a runtime environment variable in the image like `ENV`, yet **build arg values can still leak via caches, build history, metadata, or provenance**, especially when detailed attestations are enabled. Never use `docker build --build-arg PRIVATE_TOKEN=...` for secrets, even if the stage containing `ARG` is not copied into the final image.

Furthermore, passing tokens into **shell commands** increases exposure risks via process arguments, tool diagnostics, or logs. Using secret mounts does not mean you can casually put tokens on command lines and enable tracing.

### 2.2. `ENV` persists longer than authentication requires

```dockerfile
# ANTI-PATTERN — READ ONLY.
FROM alpine:3.21
ENV ARTIFACT_PASSWORD="not-a-real-secret"
RUN echo "downloading..."
```

`ENV` creates environment metadata persisted in the image config and available to container runtimes unless overridden. Anyone with permission to read the image can inspect `.Config.Env`. The value in the example is a dummy string; **never place real passwords in `ENV`** to fetch dependencies.

### 2.3. `COPY` followed by `rm` in another layer does not erase history

```dockerfile
# ANTI-PATTERN — DO NOT CREATE THESE FILES WITH REAL CREDENTIALS.
FROM alpine:3.21
COPY private-token.txt /tmp/private-token.txt
RUN cat /tmp/private-token.txt >/dev/null
RUN rm /tmp/private-token.txt
```

An image layer is the immutable output of a build step. If a credential was added via `COPY` or written into a layer, **deleting it in a subsequent layer only hides the file from the final filesystem**, leaving data intact in the earlier layer, builder cache, or any distributed image/cache copy.

**Multi-stage builds reduce leaks into the final image yet do not automatically protect intermediate caches.** If you copied a secret into a builder stage, its layers and builder caches can still retain it, especially when exporting caches with modes that include intermediate layers.

### 2.4. Comparing options

| Credential-passing method | Use for real secrets? | Main risk |
| --- | --- | --- |
| `ARG TOKEN` and `--build-arg` | **No** | Build history/cache/attestation/logs |
| `ENV TOKEN=...` | **No** | Image config/runtime environment |
| `COPY .env /app/.env` | **No** | Build context/layers/final image |
| `RUN echo "$TOKEN" > config` | **No** | Output layer, command logs, cache |
| `RUN --mount=type=secret` | **Yes, if `RUN` is trusted and does not copy elsewhere** | Code reading the secret can still write it to artifacts or network |
| `RUN --mount=type=ssh` | **Yes, for appropriate SSH agents/keys** | Commands using the agent can authenticate while granted |
| `GIT_AUTH_TOKEN` for remote context | **Yes, for pre-flight Git HTTP auth** | Must still trust context source/builder and avoid leaking via other commands |

## 3. BuildKit secret mounts: the proper path for build-time credentials

A secret mount typically has **two independent ends**:

1. **Build client** supplies the secret via `docker build --secret` or `docker buildx build --secret`, sourcing from a file or runner environment variable.
2. **Dockerfile** specifies which `RUN` step may access that secret via `RUN --mount=type=secret,id=...`.

If either side is misconfigured or `id` mismatches, the step cannot read the secret as expected.

```mermaid
sequenceDiagram
    participant CI as Build client / runner
    participant BK as BuildKit
    participant R as RUN sandbox
    participant O as Image/cache output
    CI->>BK: --secret id=repo_token (value not written into Dockerfile)
    BK->>R: Temporarily mounts /run/secrets/repo_token
    R->>R: Authenticate, fetch dependency
    R-->>BK: Build result without credential
    BK->>R: Unmount when RUN finishes
    BK->>O: Commit step filesystem diff and metadata
    Note over O: Secret mount contents are not stored by default
```

**Conditional guarantee:** BuildKit does not automatically add **mount contents** to output layers or build caches. However, if `RUN` intentionally writes a copy of the secret to a regular directory, log, or package manager cache, **that copy is program-generated output** and can persist after the build. Secret mounts are not a sandbox against malicious builders.

### 3.1. Supplying from a runner environment variable

Syntax example with environment variable `PRIVATE_REPO_TOKEN`:

```bash
# PRIVATE_REPO_TOKEN must be provided by a secret manager/CI vault;
# never type real tokens on command lines or commit to source.
docker build \
  --secret id=repo_token,env=PRIVATE_REPO_TOKEN \
  -t example-app:local .
```

During the `RUN` step, `id=repo_token` defaults to `/run/secrets/repo_token`. The env variable name **on the client** does not have to match the secret ID **in the Dockerfile**.

**Distinction:** `--secret id=repo_token,env=PRIVATE_REPO_TOKEN` references an env source **on the client/runner**. It **does not turn `PRIVATE_REPO_TOKEN` into a persistent env variable** inside the Docker image or across other Dockerfile steps.

### 3.2. Supplying from a file outside the build context

```bash
# Path must be a file readable by the runner; never commit credentials.
docker build \
  --secret id=repo_token,src="$HOME/.config/private-repo/token" \
  -t example-app:local .
```

If storing temporary credentials on disk for builds, manage permissions, encrypted storage, lifetimes, and secure deletion per host policy. **Obtaining short-lived tokens from a secret manager is better** than creating plaintext files in repositories.

### 3.3. Secret mount file: `id`, `target`, and `required`

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -s /run/secrets/repo_token; echo "credential is present (value hidden)"'
```

- `id`: secret identifier shared between the build client and Dockerfile, **not the token content**.
- `target`: customizes the secret path inside the sandbox; defaults to `/run/secrets/<id>` for file mounts.
- `required=true`: fails the **executed step** if the secret is omitted; defaults to `false`, which can silently let builds succeed while skipping authentication.
- `mode`, `uid`, `gid`: control permissions on the **secret file** (default on Linux is `0400` owned by root for files). Choose according to the build step's user.
- The secret is active only in the **`RUN` step declaring the mount**, and never carries over automatically to subsequent `RUN` steps.

Example `target` compatible with a tool expecting a config file at a fixed path:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=tool_config,target=/root/.config/tool/credentials,required=true \
    sh -eu -c 'test -s /root/.config/tool/credentials; echo "configuration available temporarily"'
```

This only illustrates path and permissions; if parent directories or tool paths differ, verify against your Dockerfile frontend and specific image. **Never set `target` to a config file path that must persist in the final artifact.**

### 3.4. Secret mount as an environment variable for a single `RUN`

The Dockerfile frontend supports the `env` option for secret mounts (starting in v1.10.0):

```dockerfile
# syntax=docker/dockerfile:1.10
FROM alpine:3.21
RUN --mount=type=secret,id=repo_token,env=REPO_TOKEN,required=true \
    sh -eu -c 'test -n "$REPO_TOKEN"; echo "received secret without printing it"'
```

This syntax helps when a tool **only reads tokens from environment variables**. It differs completely from Dockerfile `ENV REPO_TOKEN=...`: an environment variable provided via secret mount exists **only within the scope of that `RUN` step**. Still, runtime environments carry risks of tools/debuggers printing env vars; **prefer file mounts whenever the tool supports them**.

## 4. Complete lab: supplying a dummy secret, building an image without storing it

The lab below **intentionally calls no private registry** and uses no real credentials. It demonstrates the mechanism: BuildKit mounts a temporary value for one `RUN` step, verifies its presence without **printing or copying its value**, and then produces only a public artifact.

### 4.1. Create a new lab directory

In a dedicated directory on the learner's machine, create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build

# Secret is present only for this RUN; only check that the file is non-empty.
RUN --mount=type=secret,id=demo_token,required=true \
    sh -eu -c 'test -s /run/secrets/demo_token; mkdir -p /out; printf "artifact-created-without-token\n" > /out/result.txt'

# In the next RUN, the previous secret mount is gone.
RUN test ! -e /run/secrets/demo_token

FROM alpine:3.21 AS runtime
COPY --from=build /out/result.txt /app/result.txt
CMD ["cat", "/app/result.txt"]
```

There is no `ARG DEMO_TOKEN`, `ENV DEMO_TOKEN`, `COPY token`, or action writing the secret value into the image. The runtime stage receives only the non-sensitive output file.

### 4.2. Build with a harmless dummy string

In Bash:

```bash
# Illustrative string, NOT a real credential.
export DEMO_TOKEN='DEMO_ONLY_NOT_A_CREDENTIAL'

docker build \
  --secret id=demo_token,env=DEMO_TOKEN \
  -t secret-mount-lab:1 .

docker run --rm secret-mount-lab:1
unset DEMO_TOKEN
```

Expected output when running the container:

```text
artifact-created-without-token
```

The app still runs without being given the secret again at runtime: the token was used solely during the build. Without a compatible Docker BuildKit/frontend, `RUN --mount=type=secret` may report a syntax error or unsupported builder; use modern Docker Engine/Buildx and BuildKit rather than reverting to `ARG`.

### 4.3. Test the missing-secret scenario

Intentionally **omit** the secret and disable layer cache so the `RUN` step actually executes:

```bash
# Expected BUILD FAIL because required=true; does not affect the already built image.
docker build --no-cache -t secret-mount-lab:missing .
```

**Why `--no-cache`?** Secret contents **do not participate in the cache key**. If a step hits the cache, the build reuses the prior result instead of re-executing `RUN`. Therefore, never use a cached build to prove a credential is always present; when testing `required=true`, force that step to execute.

### 4.4. Inspect image metadata and history

```bash
docker image inspect secret-mount-lab:1
docker history --no-trunc secret-mount-lab:1

# Search only for the DUMMY string; never put real tokens into shell history.
docker image inspect secret-mount-lab:1 \
  | grep -F 'DEMO_ONLY_NOT_A_CREDENTIAL' || echo 'fake-token-not-found-in-config'

docker history --no-trunc secret-mount-lab:1 \
  | grep -F 'DEMO_ONLY_NOT_A_CREDENTIAL' || echo 'fake-token-not-found-in-history'
```

Expected: the **value** of the dummy string does not appear in image config/history; you may still see the **secret ID name** `demo_token` or the `RUN --mount=type=secret` command description because metadata about **how it was built** is not the secret value.

**Check limitation:** `grep` on `docker inspect/history` is only a basic sanity check. It does not prove you scanned all layers, cache exports, CI logs, SBOMs/attestations, or encoded/transformed data. For real images, use image/secret scanners, registry audits, and build output controls; never put real tokens into `grep` commands or incident reports.

### 4.5. Clean up only the lab image

```bash
docker image rm secret-mount-lab:1
```

Do not wipe shared builder caches with `docker builder prune -a` or `docker buildx prune` just to clean up a lab: caches also serve others and may have dedicated retention policies. If cleaning up incident artifacts, coordinate with the builder/registry owner and follow the incident plan.

## 5. Secret is mounted, yet `RUN` commands can still leak it

Most important principle: **BuildKit controls the mount, not whether the program reading the secret is trustworthy.**

### 5.1. Obvious anti-pattern example

```dockerfile
# ANTI-PATTERN — READ ONLY, DO NOT RUN WITH REAL TOKENS.
# Even with --mount=type=secret, this RUN copies the secret into a layer.
FROM alpine:3.21
RUN --mount=type=secret,id=token,required=true \
    cp /run/secrets/token /app-token.txt
```

`/app-token.txt` is no longer on the secret mount: it is a **copy written into the layer's filesystem**. Thus the image/cache can hold the secret. If a later step deletes `/app-token.txt`, caches or earlier layers can still hold the old copy.

### 5.2. Non-layer leak paths

| Leak mechanism | Example behavior | Prevention |
| --- | --- | --- |
| Shell trace | `set -x` before a tool receives the token | Disable tracing during secret steps; review CI logging |
| Verbose HTTP/client logs | Tool prints Authorization headers | Redaction, avoid debug flags, check log levels |
| Error reporting | Command embeds token in exception/URL | Keep tokens out of URLs/command args; configure quiet tools |
| Build output artifacts | Writes real `.npmrc`/`settings.xml` into `/app` | Mount temporary files; never copy auth configs to artifacts |
| Package manager caches | Cache stores request metadata or private files | Isolate caches, audit tool behavior and sharing policies |
| Long-lived build logs | CI retains raw output and artifacts for months | Masking/retention/access control and log auditing |
| Network egress | Malicious script exfiltrates token outbound | Build only trusted code; protect runners/builders and egress |
| Untrusted dependencies | Install hooks or dependency scripts read env/files | Control dependency scripts, provenance, and isolation |
| Diagnostic dumps | Core dumps, crash reports, or debug snapshots capture memory/env | Restrict dumps and artifact access permissions |

**Never run untrusted Dockerfiles with production credentials**, even with `RUN --mount=type=secret`. An attacker modifying a Dockerfile can add commands to read and exfiltrate the token over the network while the mount is active. Secret mounts prevent **accidental storage**, not **intentional exfiltration** by code granted read access.

### 5.3. Principles for running a step with secrets

1. Grant secrets only to the **shortest `RUN` step that actually needs authentication**.
2. Use narrow scopes: read-only credentials, single repository/bucket, short lifetimes, and no production deploy permissions if the build only downloads libraries.
3. Avoid `echo`, `cat`, `printenv`, or traces that could print secrets; when checking presence, check existence/format without logging values.
4. Avoid URLs containing username/password/token; prefer tools reading secret files or agents.
5. Identify output directories and caches created by tools; never leave auth configs outside the secret mount.
6. Measure and restrict network egress where possible; sending secrets to a cloud/remote builder crosses into **another trust boundary**.
7. Check artifacts, logs, and cache policies before publishing/pushing.

## 6. SSH mounts: fetching private Git dependencies without `COPY`ing private keys

When build tools need to clone Git repositories over SSH, Docker BuildKit supports **SSH mounts**. With SSH agent forwarding, the build step receives a socket to **request agent signing/authentication**, avoiding copying private keys into the image filesystem. The agent can still be used while forwarded, so run only trusted build commands.

### 6.1. Dockerfile using SSH agent

Example model with an organizationally managed private Git repo:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS fetch
RUN apk add --no-cache git openssh-client

# known_hosts must come from a fingerprint-verified source.
COPY known_hosts /etc/ssh/ssh_known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:example-org/private-lib.git /src/private-lib

# Here you would still build/copy verified artifacts rather than shipping .git and tools.
```

`COPY known_hosts` in this example **copies only verified public host keys**, **never an SSH private key**. Do not use `StrictHostKeyChecking=no` to bypass host verification errors; that weakens MITM protection. `ssh-keyscan` only collects keys and does not automatically verify origin/fingerprints.

In Bash on a runner with a valid SSH agent and controlled keys:

```bash
# Illustrative syntax; requires a private repo and valid SSH agent to run.
ssh-add -l
docker buildx build --ssh default -t private-build:local .
```

Omitting `--ssh` or lacking a matching agent/key causes `required=true` to fail when that step executes. When Git needs an HTTPS token instead of SSH, use a **secret mount** or **pre-flight remote Git authentication**—do not assume SSH mounts handle both.

### 6.2. SSH agent forwarding is not “risk-free”

Any `RUN` command granted access to the agent socket can send authentication requests while the mount exists. If untrusted build scripts, install scripts, or sources run in the same step, they can abuse that capability. Restrict keys/agents to only the required sources, lifetimes, network targets, and host runners/builders.

In CI, use **read-only, single-repository** deploy keys if the task is only checkout. Consider Git tokens/OIDC or isolated builders where supported instead of broad personal SSH identities.

## 7. Remote Git build contexts: secrets used *before* the Dockerfile

Two scenarios are often confused:

1. **A `RUN` step in the Dockerfile** needs to download a private Git repo or artifact → use `RUN --mount=type=secret` or `type=ssh`.
2. **The build context itself is a private Git repository**, so the builder must fetch the context **before executing the Dockerfile** → use **pre-flight Git authentication**.

Docker BuildKit provides secret IDs `GIT_AUTH_TOKEN` and `GIT_AUTH_HEADER` for HTTP remote Git context authentication:

```bash
# GITHUB_TOKEN supplied by CI/vault; command is a configuration example only.
docker build \
  --secret id=GIT_AUTH_TOKEN,env=GITHUB_TOKEN \
  https://github.com/example-org/private-project.git
```

**Never pass tokens inside URLs** like `https://user:TOKEN@host/repo.git`: URLs can appear in shell history, build metadata, logs, or error messages.

### 7.1. Multiple Git hosts in the same build

When different credentials are needed per host, BuildKit supports hostname-suffixed IDs, such as `GIT_AUTH_TOKEN.github.com` or `GIT_AUTH_HEADER.gitlab.com`. This avoids sharing one broad token across unrelated hosts.

```bash
# Syntax example; requires real env vars supplied by a secret manager.
docker build \
  --secret id=GIT_AUTH_TOKEN.github.com,env=GITHUB_TOKEN \
  --secret id=GIT_AUTH_HEADER.gitlab.com,env=GITLAB_AUTH_HEADER \
  https://github.com/example-org/private-project.git
```

Pre-flight secrets serve **source retrieval before `RUN`**, and do not automatically appear in `/run/secrets` inside Dockerfile steps. If the Dockerfile also needs credentials inside `RUN`, pass a separate secret ID for that step.

## 8. Caches: why “absent from final image” is still not enough

BuildKit has several cache types with different storage scopes:

| Cache type | What it stores | Credential risk |
| --- | --- | --- |
| **Internal layer cache** | Results of `RUN`, `COPY`, and filesystem diffs | Copies of secrets written by `RUN` can exist in cached layers |
| **External build cache** (`registry`, `local`, `gha`, ...) | Exported layer/cache records per backend/mode | `mode=max` can include **intermediate layers**, even steps absent from final image |
| **Cache mount** (`RUN --mount=type=cache`) | Package manager/compiler directories reused across builds | Cached files may hold credentials, metadata, private artifacts; persists on builder |
| **Secret mount** (`type=secret`) | Temporary credential for one step | **Mount contents are not committed to image/cache by default**; `RUN` commands can still leak them |
| **SSH mount** (`type=ssh`) | Agent socket/SSH key access during step | No baked private key by design, yet agent can be abused while `RUN` executes |

**Subtle detail from Docker Docs:** contents of **cache mounts** stay in the builder's local storage and **are not directly included in standard exported build caches via `--cache-to`**, nor automatically restored via `--cache-from`. However, cache mounts can still be accessed again on **shared builders** or copied via non-standard cache backup/CI mechanisms. Therefore, never treat cache mounts as secure secret storage.

### 8.1. `mode=min` and `mode=max`

`registry`/`local` backends can use `mode=min` or `mode=max` when exporting caches:

- `mode=min`: focuses on layers needed for the final image result (per exporter semantics).
- `mode=max`: can include **all intermediate layers** from all build stages, making it easy to distribute data accidentally written in a builder stage.
- `inline` is a cache mechanism embedded in the image with its own limits, lacking all mode options of registry/local.

You cannot conclude `mode=min` is safe if a Dockerfile writes a token into a layer; if that layer enters the final image, it is still exposed. **The root solution is never writing secrets to any layer**, and only then picking the right cache policy.

### 8.2. Separating caches by trust level

**Design-level** configuration example—do not run without registry permissions and artifact identifiers:

```bash
# Example for a trusted pipeline with registry values configured by CI.
docker buildx build \
  --secret id=repo_token,env=PRIVATE_REPO_TOKEN \
  --cache-from type=registry,ref=registry.example.invalid/team/app:cache-trusted \
  --cache-to type=registry,ref=registry.example.invalid/team/app:cache-trusted,mode=min \
  --tag registry.example.invalid/team/app:build-123 \
  --push .
```

**Cache WRITE permissions must also be protected**: a cache from an untrusted branch/PR can affect build integrity, not just confidentiality. Define who can publish, who can import, how sources are bound, and how cache scopes are controlled. Never let unapproved PRs overwrite caches trusted by release builds.

With private registries, control image digests, signatures/attestations, and matching registry permissions. Caching does not replace verifying dependency checksums or test results.

### 8.3. Secret changes, yet cache keys do not automatically change

Per Docker Docs, **build secret contents do not participate in the cache key**. If a token changes, BuildKit may **reuse** the cached layer of a step using that token without re-running it:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS deps
ARG CACHE_EPOCH=stable
RUN --mount=type=secret,id=repo_token,required=true \
    sh -eu -c 'test -n "$CACHE_EPOCH"; test -s /run/secrets/repo_token; echo "download step would run here"'
```

If you need to force a private-dependency fetch step to re-run, update a **non-sensitive cache-bust value** (`--build-arg CACHE_EPOCH=revision2`), update the package lockfile, or invalidate cache for that stage via appropriate tooling.

**Never pass the token value itself or a hash derived from the token in `ARG CACHE_EPOCH`**: that puts secret-derived data back into metadata/cache. Token rotation schedules should be managed independently of artifact versioning.

### 8.4. Beware of package manager caches

Some tools only receive secrets when downloading libraries, yet they can still store:

- Artifacts fetched from private registries that the organization forbids sharing outside the team.
- HTTP request logs, URLs, or debug metadata containing internal information.
- Auth configurations generated by scripts/plugins inside the home directory.
- Build outputs holding private source maps, license keys, or generated configs.

Example **requiring strict review**, not safe by default for every tool:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./

# .npmrc containing credentials is mounted, never COPYed.
# npm cache may retain private artifacts/metadata, requiring its own policy.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    --mount=type=cache,id=npm-cache-trusted,target=/root/.npm \
    npm ci --ignore-scripts
```

`npm ci --ignore-scripts` suppresses running install scripts during dependency downloads, yet **is not compatible with all projects** (native modules/build hooks may need scripts). When scripts are required, review dependency code and withhold unnecessary credential access. Furthermore, npm may create unexpected caches/logs; never assume `--mount=type=secret` keeps the entire home/cache clean.

## 9. Multi-stage builds: separating authentication steps from runtime

Separating dependency fetching, building/testing, and final runtime reduces the chance of accidentally copying auth-bearing files into the deployed image:

```mermaid
flowchart LR
    BASE["Base/runtime dependencies"] --> FETCH["deps stage<br/>secret/SSH only in required RUN"]
    FETCH --> BUILD["build stage<br/>compile/test without tokens"]
    BUILD --> FINAL["runtime stage<br/>COPY minimal artifact"]
    FETCH -. "Intermediate layer cache<br/>still requires governance" .-> AUDIT["Cache/CI security review"]
    FINAL --> PUBLISH["Image registry"]
```

Real-world patterns can use Maven/Gradle, pip, npm, NuGet, or Go modules; each tool has distinct credential and cache behaviors. **Never use `COPY --from=deps /root /root` or copy the entire working directory** out of convenience: that can drag along configs, logs, private keys, or cache directories.

### 9.1. Maven example using a temporary `settings.xml`

Assuming the repository already has `mvnw`, `pom.xml`, and `.mvn`, and CI supplies a credential-bearing settings file mounted only during fetch:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /src
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw

RUN --mount=type=secret,id=maven_settings,target=/root/.m2/settings.xml,required=true \
    --mount=type=cache,id=m2-trusted,target=/root/.m2/repository \
    ./mvnw -B -s /root/.m2/settings.xml dependency:go-offline

COPY src/ src/
RUN --mount=type=cache,id=m2-trusted,target=/root/.m2/repository \
    ./mvnw -B test package

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
# Assumes a real project configured to build target/app.jar.
COPY --from=build /src/target/app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**This is a conditional template**, not a self-contained Java project: `target/app.jar` exists only when the Maven project configures that artifact name. Subsequent build/test steps must work with cached dependencies (or matching repository configs); if `mvnw test package` still needs to fetch private dependencies, grant the secret to that step as well or design a reliable offline build. Never ship `settings.xml` or `/root/.m2` into runtime.

**Cache warning:** `m2-trusted` can retain private JARs and metadata even though the mounted token file is absent from the cache mount. Use this cache only on builders/CI accessible solely to users authorized to read those private dependencies.

### 9.2. `.dockerignore` is a context gate, not a secret manager

Example minimal `.dockerignore` in a **learner's** repository:

```dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/.npmrc
**/.aws
**/.ssh
**/settings.xml
*.pem
*.key
node_modules
target
build
```

**Tune patterns** to your actual project layout so you do not accidentally exclude public config files needed for builds. `.dockerignore` blocks matching files from entering the build context, yet **does not erase secrets committed to Git history**, manage files outside the context, or stop a `RUN` command from writing credentials.

If a credential was ever committed, **revoke/rotate** it and remediate repository history/caches/registries per policy rather than merely adding a line to `.dockerignore`.

## 10. Docker Compose: distinguishing build secrets from runtime secrets

Compose provides **two paths** that are frequently confused:

- `services.<name>.build.secrets`: passes secrets into the **image build process** for requesting Dockerfile steps.
- `services.<name>.secrets`: passes secrets into the **running container** per the Compose model.

These two fields serve **two different lifecycles**. Top-level `secrets` merely declares sources; to let a build or runtime service use a secret, grant it in the right section.

### 10.1. Compose lab using an environment variable as a build secret source

Reuse the Section 4 lab Dockerfile and create `compose.yaml`:

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - demo_token
    image: secret-mount-lab:1

secrets:
  demo_token:
    environment: DEMO_TOKEN
```

In Bash:

```bash
# Dummy string only, no authentication privilege.
export DEMO_TOKEN='DEMO_ONLY_NOT_A_CREDENTIAL'

docker compose -p supply-secret-lab config
docker compose -p supply-secret-lab build
docker compose -p supply-secret-lab run --rm app
docker compose -p supply-secret-lab down

unset DEMO_TOKEN
```

`docker compose build` passes the secret to the Dockerfile `RUN`; at `run`, the app only reads the generated `/app/result.txt`. Because **`services.app.secrets` is not declared**, the secret is not passed as a runtime secret to the app.

This illustrates passing build secrets via Compose; **do not** put `environment: DEMO_TOKEN=...` on a service to “pass build secrets”, because runtime environments and build-time secret scopes are distinct.

### 10.2. A pattern to remember

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - build_repo_token
    # Declare runtime secrets only if the app truly needs them when running.
    secrets:
      - runtime_db_password

secrets:
  build_repo_token:
    environment: PRIVATE_REPO_TOKEN
  runtime_db_password:
    file: ./runtime-db-password.txt
```

**This template only illustrates scope separation** and will not run without valid secret sources. Runtime secret `runtime_db_password` is mounted into the container at runtime per Compose's mechanism; it does not live inside an image layer. Still, the source file on the operator's machine requires proper permissions, retention, and protection outside Compose. If runtime does not need the build repo token, **do not grant it in `services.app.secrets`**.

## 11. CI/CD: secrets belong only in trusted builds

A secure pipeline separates **source fetch rights**, **private dependency read rights**, **registry push rights**, **signing/release rights**, and **deploy rights**. Never give one token holding all of these rights to every build `RUN`.

### 11.1. GitHub Actions principle-level example

On a trusted repository, Docker's `build-push-action` offers `secret-envs`, `secret-files`, and `secrets`. Example illustrating secret flow from GitHub Actions into BuildKit:

```yaml
name: verify-build-secret

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v4
      - name: Build with short-lived credential from secret store
        env:
          PRIVATE_REPO_TOKEN: ${{ secrets.PRIVATE_REPO_READ_TOKEN }}
        uses: docker/build-push-action@v7
        with:
          context: .
          push: false
          secret-envs: |
            repo_token=PRIVATE_REPO_TOKEN
```

This is a **structural template**, not an executed workflow with pinned action digests or Vault integration. In real projects, verify action versions, pin commit SHAs per policy, ensure the environment supplies the right secret, and match `id=repo_token` in the Dockerfile.

**Never grant secrets to workflows running code from untrusted forks/PRs.** Even when secrets are mounted properly, a Dockerfile or dependency script can read and exfiltrate the credential. Use branch protections, approvals, isolated runners, and short-lived read permissions for trusted builds.

### 11.2. Staged permission model

```mermaid
flowchart TD
    PR["Untrusted pull request"] --> NOSECRET["Build/test without secrets<br/>separate sandbox; no release push"]
    TRUST["Approved commit on protected branch"] --> ISSUER["Secret manager / OIDC<br/>issues short-lived credential"]
    ISSUER --> FETCH["BuildKit secret mount<br/>read-only dependency access"]
    FETCH --> QA["Test + scan + SBOM"]
    QA --> SIGN["Sign provenance/image<br/>separate privilege"]
    SIGN --> REGISTRY["Push verified artifact"]
    REGISTRY --> DEPLOY["Deploy per policy<br/>separated permissions"]
```

Not every CI platform supports OIDC or workload identity. Where available, short-lived credentials with restricted audiences/scopes are generally better than **multi-month PATs**. If long-lived credentials must be used, enforce expiration, rotation, auditing, and managed storage.

### 11.3. Remote/cloud builders are also a trust zone

`--secret` sends values from the **build client** to the **builder** to mount into the sandbox when `RUN` executes. With remote BuildKit or cloud builders, this is a **decision to entrust the secret to a remote service**, even if the secret is not saved into output images by design. Verify transport security, account/project isolation, builder ownership, retention, logs, network egress, and incident response.

**Never use untrusted shared builders** for builds reading production credentials; instead use dedicated/trusted-tenant builders with clear access policies.

## 12. Provenance, SBOMs, and metadata: distinguishing evidence from secrets

Image supply-chain security is not only about avoiding token leaks. Pipelines can also emit **SBOMs** and **provenance attestations** describing dependencies/materials and how the image was created.

Docker Buildx supports provenance at varying detail levels:

| Mode | Information | Relationship to secrets |
| --- | --- | --- |
| `provenance mode=min` | Minimal build metadata: source/revision, platform, builder, and other version-dependent fields | Does not include build arg values and secret values like max mode |
| `provenance mode=max` | More detailed Dockerfile/build steps, build arg values, and sometimes secret IDs | **Can leak `ARG` values** if `ARG` was misused for secrets; omits secret mount values by design |
| SBOM | Package/component inventory | Can reveal private dependency names; not a secret list by default |
| Image history/config | Image configuration, history instructions | Can contain `ENV`, some build arguments/command strings; requires auditing |

A proper secret mount **does not place the secret value into provenance** per BuildKit semantics. However, the secret's name/ID or existence in detailed attestations may appear; **never put real tokens inside a secret ID**.

**Why not simply disable provenance?** Turning off provenance reduces origin traceability and integrity without fixing the root flaw if secrets already entered images/caches. **Fix how secrets are supplied**, then tailor attestations, signatures, SBOMs, and visibility to consumer policies.

## 13. Leak auditing: which layers must be inspected?

An image without tokens in `docker inspect` **is not enough** to conclude the entire pipeline stores no secrets.

### 13.1. Technical checklist

| Layer | Specific check | Limitations to understand |
| --- | --- | --- |
| Dockerfile | Look for `ARG`, `ENV`, `COPY`, `ADD`, `RUN` handling credentials | Secrets may hide inside invoked scripts |
| Build context | `.dockerignore`, `.env`, auth configs, SSH keys, lockfile metadata | Files may have been committed in Git history |
| Build CLI/Compose | Inspect `--secret`, `build.secrets`, env/file sources, and secret IDs | Never record secret values during audits |
| Image config/history | `docker image inspect`, `docker history --no-trunc` | Does not reflect all layer/cache contents |
| Image layers | Use authorized scanners/tar inspection without publishing sensitive data | Data may be encoded/transformed |
| Intermediate stages/cache exports | Who imports/exports, `mode=max`, cache refs, and read rights | Caches can retain intermediate layers |
| Builder cache mounts | Package manager configs, private artifacts, tool logs | Local builder storage may be shared across builds |
| CI/BuildKit logs | `--progress=plain`, verbose flags, traces, HTTP errors | Logs have their own retention/permissions |
| Attestations/SBOM | Build args, secret IDs, private repo paths, and dependency names | Do not confuse metadata with token values |
| Registry/remote builder | Push/cache artifacts, scopes, ACLs, audit events | Already distributed artifacts need separate handling |

**Never pass a real credential directly as a grep string in a shell** to “check if it leaked”: the command, process list, and logs of the check itself create additional exposure. Use authorized secret-scanning tools with redacted output and manage findings as security incidents.

### 13.2. Build checks and policy gates

Docker includes the `SecretsUsedInArgOrEnv` build check to flag **suspicious ARG/ENV names**; this is a helpful lint rule, not proof that `RUN` or source holds no credentials. Add policies enforcing:

- Dockerfiles/Compose files do not use `ARG`/`ENV` for variables whose names indicate secrets.
- Build secret IDs carry no sensitive values.
- No `COPY` of credential files or `RUN` commands writing tokens to output paths.
- Block exporting caches with public read permissions; separate caches by trust boundary and branch/release.
- Withhold secrets from builds triggered by untrusted PRs.
- Scan images and build artifacts before release, retaining redacted evidence.
- Assign exception approvers and enforce revoke/rotate procedures.

## 14. Common issues and remediation

| Symptom | Possible cause | Right fix |
| --- | --- | --- |
| Dockerfile doesn't understand `RUN --mount=type=secret` | BuildKit/frontend too old or legacy builder | Use BuildKit-capable Docker Engine/Buildx; check `# syntax=...` |
| `required=true` reports secret missing | Build client didn't pass secret or mismatched `id` | Match `--secret id=...` with Dockerfile ID |
| Build passes even after revoking token | `RUN` served from cache without re-fetching | Invalidate cache on that stage; verify job actually executed |
| Token rotated yet old dependency not re-fetched | Secret content does not affect cache key | Non-sensitive cache-bust, update lockfile, or build stage no-cache |
| Token appears in image config | Used `ENV` or wrote metadata wrongly | Refactor to secret mount, rotate credential, remediate old artifacts |
| Token appears in `docker history` | Used `ARG`, shell commands, or tool printed token | Remove leak source, invalidate/handle caches; rotate secret |
| Token absent in final image yet present in cache | Intermediate layer copied token, `mode=max` export | Stop distributing cache, revoke, clean cache under control |
| `npm ci` exposes auth config | `.npmrc` COPYed/written elsewhere or logs printed auth | Mount `.npmrc` in `RUN`, review npm caches/logs |
| SSH build fails | Missing agent/key, missing `--ssh`, or wrong `known_hosts` | Check agent, deploy key scope, and host fingerprint |
| Private Git context fails to download | Used `RUN` secret instead of pre-flight auth | Supply appropriate `GIT_AUTH_TOKEN` for context fetch |
| Local build works yet Compose build lacks secret | Declared only top-level `secrets`, omitted `build.secrets` | Grant secret under `services.app.build.secrets` |
| CI fails on fork PRs | Job properly withheld secrets from untrusted source | Design credential-free tests; separate trusted branch job |
| Provenance max contains auth details | Used `ARG` to carry credentials | Refactor `ARG` → secret mount, audit/rotate, check attestations |
| Private dependency missing after cache hit | Cache held stale output/out-of-sync lockfile | Rebuild stage, verify checksums and artifact origin |
| Remote builder treated as “safe because token isn't saved” | Granted credentials to untrusted builder/steps | Verify trust boundary, scope, egress, builder ownership |
| Runtime image still needs credentials to install packages | Designed runtime fetch instead of build-time | Align lifecycle; runtime secrets must be provisioned separately if needed |
| `--mount=type=cache` used and tool wrote credentials | Cache mount retains files across builds on same builder | Isolate paths/mounts, strip auth artifacts, protect builder/cache |

### 14.1. Investigation workflow without leaking more data

```mermaid
flowchart TD
    A["Suspected secret leak in build"] --> B["Halt publish/cache sharing,<br/>identify token and scope"]
    B --> C["Revoke/rotate credential<br/>and audit access logs"]
    C --> D["Inspect Dockerfile, RUN,<br/>logs, layers, caches, registry"]
    D --> E{"Where is the secret?"}
    E -->|"ARG/ENV/COPY"| F["Replace with BuildKit secret/SSH mount"]
    E -->|"RUN output/cache"| G["Fix scripts/tools/cache isolation"]
    E -->|"CI logs/attestation"| H["Redact, delete artifacts per policy,<br/>improve logging/provenance"]
    F --> I["Rebuild with new credential,<br/>verify from scratch"]
    G --> I
    H --> I
    I --> J["Rotate again if needed,<br/>postmortem and policy gate"]
```

Deleting a registry tag or moving `latest` **does not revoke** copied layers/caches, nor does it invalidate the old token. **Revoke/rotate is the top priority once credential exposure is known**, paired with artifact handling per retention policies.

## 15. Secure design patterns for three real-world scenarios

### 15.1. Java/Maven fetching internal dependencies

**Need:** CI downloads private artifacts from a Maven repository to build a JAR; runtime needs only the JAR. **Solution:** Generate `settings.xml` with credentials from a secret manager, mount it only during the Maven fetch step; cache dependencies only on trusted builders, never copying settings/cache into runtime.

What to verify: do Maven plugins log credentials into build output or target artifacts; does the JVM build execute untrusted lifecycle scripts; does the final JAR embed private configs; is the cache shared with groups unauthorized to read those artifacts?

### 15.2. Node/npm fetching private packages

**Need:** Install private npm packages. **Solution:** Temporarily mount `.npmrc` into `RUN npm ci`, avoiding `ARG NPM_TOKEN` or copying auth files into the image. Isolate npm caches and review install scripts.

What to verify: does the project truly require install scripts; does the committed lockfile contain internal registry URLs; do caches/logs contain tokens or private sources; does runtime `node_modules` contain proprietary code permitted for distribution to that target environment?

### 15.3. Private Git modules over SSH

**Need:** Builder clones a private repository to produce an artifact. **Solution:** `--ssh` agent forwarding with a read-only deploy key, verified `known_hosts`, scoped strictly to the clone step. Never copy private keys via `COPY` or pack them into tar contexts.

What to verify: are the builder and `RUN` trusted; does the host key have the exact fingerprint; does the key hold permissions beyond the needed repository; is source pinned to a commit/tag and verified via provenance/signatures per policy?

**All three patterns must combine dependency integrity controls, scanning, SBOM/provenance, and builder/cache permissions**, beyond the secret-mounting mechanism itself.

## 16. Review checklist before allowing builds to use real credentials

| Question | Acceptance criteria |
| --- | --- |
| Where is the secret sourced? | CI vault/secret manager, never in source, Dockerfile, or shell-history commands |
| Does the credential have least-privilege scope? | Read-only when fetching, limited to needed repo/bucket, short lifetime |
| Is the build code trustworthy? | Dockerfile, build scripts, and dependencies reviewed; untrusted PRs receive no secrets |
| Is the right supply mechanism used? | `RUN --mount=type=secret`, SSH mount, or pre-flight Git auth per need |
| Do Dockerfile ID and build client ID match? | `required=true` where appropriate; missing-secret test not fooled by cache |
| Can the tool print/save the token? | Checked verbose logs, config files, exceptions, and cache outputs |
| Is the final image minimal? | Multi-stage, copying only needed artifacts—never entire home/cache/context |
| Are internal caches and cache exports trusted? | Scoped registry/cache, read/write rights, retention; no untrusted cache in releases |
| Can cache mounts hold private artifacts? | Dedicated cache for trusted jobs; never shared with unauthorized users |
| When tokens change, does the right build step re-run? | Cache key/lockfile/stage invalidation managed via non-sensitive values |
| Have provenance and history been audited? | No ARG/ENV for secrets; attestation mode and metadata appropriate |
| Are logs and artifacts protected? | Masking, redaction, permissions, retention; no token values written to outputs |
| Is the remote builder trusted? | Transport security, isolation, operator/tenant rights, and egress evaluated |
| Is revoke/rotate ready? | Owner, expiry, audit events, and leak response playbook |
| Was it tested independently of real secrets? | Dummy lab verifying mechanics; release tested after trusted build |

## 17. Exercises and self-assessment questions

### 17.1. Safe practice exercises

1. Create the Section 4 lab Dockerfile, build with `DEMO_ONLY_NOT_A_CREDENTIAL`, run the image, and verify only `artifact-created-without-token` prints.
2. Rebuild with `--no-cache` **omitting** `--secret`; explain why `required=true` fails the `RUN` step.
3. Search for the dummy string in `docker image inspect` and `docker history --no-trunc`, then explain why negative results do not prove all caches/logs/artifacts are safe.
4. Use Compose build secrets from Section 10 with the **dummy string**, observe `docker compose build` and `docker compose run`; distinguish build secrets from runtime secrets.
5. Read a **hypothetical** Dockerfile containing `ARG NPM_TOKEN` and propose refactoring it to `RUN --mount=type=secret`. Do not test with real tokens.
6. Diagram cache types: layer cache, external cache `mode=min/max`, cache mounts, and secret mounts. Explain which types can store files created by build scripts.
7. Analyze on paper the anti-pattern `COPY private-token.txt` followed by `RUN rm`. Why does a clean final filesystem not mean clean layers?
8. Design a CI pipeline with separate trusted branches, short-lived read-only credentials, BuildKit, scoped caches, scanning, and artifact signing.
9. For private Git repos, distinguish `--ssh` in `RUN git clone` from `GIT_AUTH_TOKEN` for remote Git build contexts.
10. Act as a security reviewer: if a `RUN` step has a secret mount yet the script enables `set -x` and writes an auth config into `/root/.npm`, list the leak paths and remediation steps.
11. Explain why token rotation does not automatically invalidate BuildKit cache and how to use a cache buster **containing no token-derived information**.
12. Discuss when private package code or SBOM metadata also require distribution controls even though they are not credentials.

### 17.2. Reasoning questions

1. Why is `ARG` unsuitable for credentials even though it does not persist automatically as a runtime environment variable?
2. How can `ENV` values be viewed via image config?
3. Why does deleting a secret in a later Dockerfile `RUN` step not remove it from earlier layers?
4. Does a secret mount automatically persist in the final image/cache if uncopied?
5. If a script inside `RUN` intentionally copies a secret to `/out`, does BuildKit block it?
6. Why is `required=true` reliably meaningful only when the `RUN` step actually executes, especially with build caching?
7. How does `--secret id=token,env=CI_TOKEN` differ from Dockerfile `RUN --mount=type=secret,id=token,env=TOKEN` on the supplying vs. receiving sides?
8. Does an SSH mount require copying the SSH private key into the image? What risks remain with agent forwarding?
9. When the Docker build context is a private Git repository, at what stage must authentication occur?
10. Why can `mode=max` caching expose intermediate layers absent from the final image?
11. Are cache mounts automatically exported via standard `--cache-to`? Why must shared builders still be controlled?
12. Why does changing a secret value not alter the cache key?
13. How does provenance `mode=max` relate to leaking `ARG` values?
14. Why are Compose top-level `secrets` insufficient to pass a build secret to a service?
15. Why does `docker build --secret` not protect against a Dockerfile from an untrusted PR?
16. Once a token has been pushed to a public registry cache, is deleting the image tag sufficient? What is the first response step?

## 18. Summary and references

### 18.1. Principles to remember

| Concern | Principle |
| --- | --- |
| Passing credentials | `--secret` + `RUN --mount=type=secret`, `--ssh`, or pre-flight Git auth |
| `ARG`/`ENV`/`COPY` | **Never** use to pass real credentials |
| Secret lifecycle | Grant only to the exact step, scope, and time; not saved in output layers/caches by default |
| Privileged code | Must be trusted; commands/scripts can still copy/log/exfiltrate secrets |
| Multi-stage | Copy only authorized artifacts; never copy builder home/caches |
| Caching | Control layer/cache exports, cache mounts, read/write rights, and trust boundaries |
| Cache invalidation | Secret values stay outside cache keys; change lockfiles/stages or non-sensitive markers |
| CI | Never grant secrets to untrusted PRs; isolate runners/builders, use short-lived tokens |
| Compose | `build.secrets` and runtime `services.secrets` are two distinct lifecycles |
| Incident | Revoke/rotate first, then audit images/layers/caches/logs/attestations/registries |

**Conclusion:** A secure build **needs temporary authentication without any reason to retain credentials**. BuildKit secret/SSH mounts are the core mechanism to avoid accidental storage in images/caches; accompanying conditions are **trusted Dockerfiles and dependencies, inspected outputs, caches never shared across trust boundaries, and credentials that can be revoked rapidly**.

### 18.2. Official references

- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, pre-flight Git authentication, file/env sources.
- [Docker Docs — Dockerfile reference: RUN mounts](https://docs.docker.com/reference/dockerfile/#run---mounttypesecret): `id`, `target`, `required`, `mode`, `uid/gid`, and `env`.
- [Docker Docs — Build variables](https://docs.docker.com/build/building/variables/): why `ARG` and `ENV` are not for secrets.
- [Docker Docs — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): flagging Dockerfiles with sensitive ARG/ENV names.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): secret values excluded from cache checksums; non-sensitive cache busting.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): inline/registry/local/gha caches, `mode=min` and `mode=max`.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): runtime secrets vs. build secrets.
- [Docker Compose Build Specification](https://docs.docker.com/reference/compose-file/build/): `services.<name>.build.secrets` and granting build-time secrets.
- [Docker Docs — GitHub Actions build secrets](https://docs.docker.com/build/ci/github-actions/secrets/): action inputs `secrets`, `secret-envs`, `secret-files`.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min/max`, build args in provenance, and data exposure limits.
- [Docker Docs — Compose trust model](https://docs.docker.com/compose/trust-model/): risks when untrusted Compose configurations are executed.
