# Passing Build Secrets or SSH Forwarding Where Supported in Docker Compose

## Lesson Objectives

Some images cannot be built solely from public sources: installing dependencies may require a token for a private package registry, or fetching libraries from Git may require SSH authentication. Passing tokens via `ARG`, `ENV`, or copying private keys into the build context can accidentally persist sensitive data in image layers, metadata, build history, or logs.

Docker Compose supports declaring **build-time secret inputs** via `build.secrets` and **forwarding SSH authentication** via `build.ssh` when supported by your active builder, Dockerfile frontend, and Compose version. These are features of the **image build** process, distinct from secrets consumed by containers after startup.

After this lesson, you will be able to:

- Distinguish `build.args`, `build.secrets`, `build.ssh`, and `services.<service>.secrets` by timing, purpose, and usage.
- Declare a build secret from a local file and read it within a `RUN --mount=type=secret` instruction in a Dockerfile.
- Identify when `RUN --mount=type=ssh` is appropriate, how SSH agents work, and the prerequisites for fetching private Git dependencies.
- Check BuildKit/Compose support and troubleshoot missing secrets, missing agents, permission errors, or host key failures.
- Keep secrets out of Git, build contexts, images, logs, and pipelines; understand the limits of temporary mounts.
- Practice building a service, running a healthcheck, and verifying that build secrets do not automatically become runtime secrets.

> Examples below use the Compose v2 interface (`docker compose`) with a builder supporting Dockerfile BuildKit mounts. Feature availability depends on your Docker Compose, Docker Engine, BuildKit/Buildx, builder driver, and operating system versions. Do not assume all CI environments, remote builders, or older Docker installs behave identically; verify tool capabilities before adopting.

## 1. Two Distinct Stages of the Container Lifecycle

When declaring services in Compose, separate **build time** from **run time**:

~~~mermaid
flowchart LR
    Host["Build host / CI<br/>secret file or SSH agent"]
    Compose["Docker Compose<br/>build.secrets / build.ssh"]
    Build["BuildKit: Dockerfile RUN<br/>temporary mount per instruction"]
    Image["Resulting image"]
    Run["Running container<br/>service + network + volume"]
    Runtime["Runtime secrets (if declared)"]
    Host --> Compose --> Build --> Image --> Run
    Runtime --> Run
~~~

| Mechanism | Timing | Typical Delivery Path | Purpose |
|---|---|---|---|
| `build.args` | Build | `build.args` → Dockerfile `ARG` | **Non-sensitive** build parameters, e.g., target selection or feature flags. |
| `build.secrets` | Build | Secret source → `RUN --mount=type=secret` | Temporarily supply tokens, registry config files, or certificates to a build step. |
| `build.ssh` | Build | SSH agent/key source → `RUN --mount=type=ssh` | Authenticate to private Git servers without copying private keys into the image. |
| `services.web.environment` | Run | Environment variables → container process | Runtime config such as `APP_MODE` or database host. |
| `services.web.secrets` | Run | Secret source → file inside running container | Passwords or keys that the application must read **after** the image is built. |
| `volumes` | Run | Named volume or bind mount → container filesystem | Persistent data or file sharing at runtime. |

**Key rule:** Placing a secret under Compose's top-level `secrets` key only declares the **source**. To use it at build time, the service must list it under `build.secrets`; to read it at runtime, the service must list it under `services.<name>.secrets`. Neither scope **automatically grants access to the other**.

The purpose of `RUN --mount=type=secret` and `RUN --mount=type=ssh` is to deliver inputs strictly to the build step that needs them instead of storing them in a layer. However, commands inside `RUN` can still intentionally or accidentally write secrets to output files, stdout, application caches, or artifacts. Temporary mounts **do not protect against an untrusted Dockerfile or builder**.

## 2. Why Not Pass Secrets via `ARG`, `ENV`, or `COPY`?

The following pattern carries risk:

~~~dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
RUN echo "using token: $PRIVATE_TOKEN"
~~~

~~~yaml
services:
  app:
    build:
      context: .
      args:
        PRIVATE_TOKEN: ${PRIVATE_TOKEN}
~~~

With this pattern, tokens can leak into build logs, metadata/provenance, image history, layer data, or CI systems. Even though exact details vary by builder and Dockerfile instructions, **build args are not designed to protect secrets**.

Another unsuitable approach:

~~~dockerfile
COPY .ssh/id_ed25519 /root/.ssh/id_ed25519
RUN git clone git@github.com:example/private-repo.git
RUN rm /root/.ssh/id_ed25519
~~~

Running `rm` in a later layer does not reliably remove the private key from the earlier layer. Putting keys into the build context or copying them into the image leaves exposure risk even when the file is absent from the final filesystem.

Similarly, avoid `ENV TOKEN=...`, embedding credentials in URLs like `https://token@host/...`, or putting passwords directly into `command` just for builds. Those values can leak via image configs, logs, or config inspection commands.

**Proper alternative:** Use BuildKit secret mounts for files/tokens; use SSH forwarding for SSH-based Git authentication; and design build steps so outputs contain no credentials.

## 3. Verifying Support Before Practicing

On a machine with Docker installed, check:

~~~bash
docker compose version
docker buildx version
docker info
docker compose build --help
~~~

- `docker compose version` confirms Compose v2 is active; older versions may lack or handle parts of the Compose Build Specification differently.
- `docker buildx version` confirms the Buildx CLI is available. `RUN --mount=type=secret` and `RUN --mount=type=ssh` require BuildKit frontend/builder support.
- `docker info` checks Docker Engine connectivity and environment details.
- `docker compose build --help` confirms available build flags in your actual version; combine with `docker compose config` to validate Compose declarations.

Example Dockerfiles begin with:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

This directive selects the stable v1 Dockerfile frontend in environments able to pull and run that frontend. If the builder is blocked from pulling the frontend image or is too old, the build may fail before reaching secrets. Address infrastructure requirements or select a compatible frontend rather than falling back to `ARG` for secrets.

**When do you need an alternative?** If your active builder lacks `build.secrets` or `build.ssh`, upgrade Compose/BuildKit or use a build workflow supported by that environment with equivalent credential protection. Never downgrade to `COPY`ing private keys or putting passwords in `ARG` just to "make the build pass."

## 4. Lab A: Passing a Build Secret from a File

This example deliberately **uses no real token to reach external services**. It verifies that BuildKit mounts a temporary secret file during a build step without leaking it into the running container, allowing safe testing on a developer workstation.

Create the following layout:

~~~text
build-secret-lab/
├── compose.yaml
├── Dockerfile
├── .dockerignore
├── .gitignore
├── public/
│   └── index.html
└── secrets/
    └── build_token.txt
~~~

### 4.1. Prepare the Secret File

On Linux/macOS/WSL with Bash:

~~~bash
mkdir -p secrets public
printf 'local-demo-token-change-me\n' > secrets/build_token.txt
~~~

This is a **dummy value for the lab**, not a production token. When using real credentials in advanced workflows, obtain them from an authorized source, restrict file permissions appropriately, and never print contents to terminals, commits, or logs.

In `.gitignore`:

~~~gitignore
secrets/
.env
~~~

In `.dockerignore`:

~~~dockerignore
secrets/
.git/
.env
~~~

`.gitignore` keeps local secrets out of Git; `.dockerignore` excludes secrets from the **build context** so later `COPY . .` instructions cannot inadvertently pull them into the image. Both serve different roles. Compose can still read the secret file **from the host** as a dedicated BuildKit secret source even though `secrets/` is excluded from the build context.

Create `public/index.html`:

~~~html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>Build secret lab</title>
  <body><h1>Image built successfully</h1></body>
</html>
~~~

### 4.2. Dockerfile Reading the Secret in a Single `RUN`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /srv

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token && \
    echo "Build secret mount is available"

COPY public/index.html /srv/index.html

EXPOSE 8000

CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
~~~

The `RUN` instruction uses a `secret` mount with `id=build_token` and `required=true`. At the default mount location, the secret appears **inside that RUN step** at `/run/secrets/build_token`. `test -s` only checks that the file exists and is non-empty without printing the token.

`echo` prints only a fixed message. Do not run `cat /run/secrets/build_token` in build logs, do not copy the secret into `/srv`, and do not export its contents to `ENV`. Subsequent `RUN` instructions do not automatically see the same mount unless they declare `--mount=type=secret` again.

`required=true` ensures early failure if BuildKit does not receive a mandatory secret. Cache state can affect whether the `RUN` step re-executes; Section 7 covers this behavior.

### 4.3. Compose Declaration: `build.secrets`

Create `compose.yaml`:

~~~yaml
name: build-secret-lab

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - build_token
    image: local/build-secret-lab:dev
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 3
      start_period: 5s

secrets:
  build_token:
    file: ./secrets/build_token.txt
~~~

Notice **two references to the same name**:

1. `secrets.build_token.file` defines the host secret file source; relative paths resolve per project/Compose file rules.
2. `services.web.build.secrets: [build_token]` grants that secret to the `web` service build.

In the Dockerfile, `id=build_token` matches the secret name passed to the build. `services.web.secrets` is omitted because the running HTTP server **does not need** this token.

### 4.4. Build, Run, and Verify

From the lab directory:

~~~bash
docker compose config -q
docker compose build --no-cache web
docker compose up -d web
docker compose ps
docker compose logs --tail=50 web
curl -i http://127.0.0.1:8080/
~~~

Expected:

- `config -q` returns exit code 0 if Compose accepts the model.
- `build` runs the `RUN --mount=type=secret` step and prints `Build secret mount is available` without printing token contents.
- `web` starts and transitions to `running` then `healthy` once the healthcheck succeeds.
- `curl` returns HTTP `200` and `Image built successfully` from the HTML file.

Verify that the secret **is not declared for runtime**:

~~~bash
docker compose exec -T web sh -c \
  'if [ -e /run/secrets/build_token ]; then echo unexpected-runtime-secret; exit 1; else echo no-runtime-secret; fi'
~~~

Using this lesson's Compose/Dockerfile, the expected result is `no-runtime-secret`. Not mounting the secret automatically into the container **does not prove by itself that another build command didn't persist the secret inside the image**; protecting real credentials requires auditing the Dockerfile, build scripts, and output artifacts.

After finishing:

~~~bash
docker compose down
~~~

This stack needs no named volumes. When extending to database-backed apps with persistent data, regular `down` preserves named volumes whereas `down -v` deletes project-managed volumes. Build secrets and runtime volumes solve unrelated concerns.

## 5. Real-World Secret Pattern: Private Package Registry

In practice, build secrets are valuable when installing private dependencies. Suppose a Node.js application has `package.json` and `package-lock.json` referencing packages in a private registry; `npm` needs an `.npmrc` file with authentication details.

Compose example:

~~~yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ./secrets/npmrc
~~~

Partial Dockerfile example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev

COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Here:

- `id=npmrc` links to the build secret declared in Compose.
- `target=/root/.npmrc` mounts the credentials where `npm` (running as `root`) expects to read them.
- `npm ci` uses that file during **only this `RUN` step** to fetch dependencies.
- The `.npmrc` from the secret mount is not baked into the layer by BuildKit, provided scripts do not copy or write its contents elsewhere.

If the Dockerfile switches to `USER node` before installing dependencies, `/root/.npmrc` and its permissions may not be readable. Set `target` to a path readable by the active user or configure mount options like `uid`, `gid`, and `mode` per frontend capabilities. Verify with an actual build without enabling debug modes that dump tokens.

This example **requires a real registry and valid `.npmrc` file**; it illustrates an application pattern rather than a standalone copy-paste lab. `secrets/npmrc` must be provisioned securely by authorized personnel or a CI secret store, never committed to the repository. In CI, write temporary secret files safely via CI mechanisms and delete them securely after the build.

Some package managers maintain their own caches or verbose logs. Mounting a secret properly does not guarantee third-party dependency install scripts behave safely; enforce build policies and vet downloaded packages.

## 6. When to Use SSH Forwarding Instead of a Secret File

An **SSH build mount** fits when a Dockerfile step needs to reach a Git server or service supporting SSH public-key authentication. The idea is letting the builder use the **agent's signing/authentication capability** rather than copying a private key into an image layer.

Example fetching from a private repository:

~~~text
git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git
~~~

This is an **illustrative** address. To run it for real, substitute a repository you have read access to and configure the SSH host properly. It will fail without an authorized key or if the builder cannot reach the SSH agent.

### 6.1. Checking the SSH Agent on the Build Host

On Linux, macOS, or WSL, common checks are:

~~~bash
echo "$SSH_AUTH_SOCK"
ssh-add -l
~~~

- `SSH_AUTH_SOCK` typically holds the socket path of the running SSH agent.
- `ssh-add -l` lists identities managed by the agent without printing private keys.
- If the agent holds no keys, start/configure the agent and load **only authorized keys** per your environment's workflow.

Windows PowerShell, Windows OpenSSH agent, WSL, and Docker Desktop integrate differently; `ssh-add -l` succeeding on the host **does not guarantee** a Docker builder inside a VM or remote host can access the agent. Verify agent forwarding support on your chosen builder. In CI, use platform-supported service/credential forwarding rather than assuming a developer socket exists on runners.

### 6.2. Declaring `build.ssh` in Compose

A separate example placed in `compose.ssh.yaml`:

~~~yaml
name: ssh-build-lab

services:
  verify-private-repo:
    build:
      context: .
      dockerfile: Dockerfile.ssh
      ssh:
        - default
    image: local/ssh-build-lab:dev
~~~

`build.ssh: [default]` asks Compose to forward the SSH identity named `default` to the builder using the SSH agent or source supported by the build environment. `services.verify-private-repo.secrets` is absent because this authentication serves the **build**, not granting private keys to the final container.

Where supported and when specifying an explicit source, Compose syntax may accept forms like `default=${SSH_AUTH_SOCK}` or an SSH ID mapped to a key source. Source selection varies by Compose/builder and OS; prefer controlled agent forwarding and check `docker compose build --help` plus version-specific docs. Never commit private key paths or contents into the project.

### 6.3. Dockerfile Using `RUN --mount=type=ssh`

Example `Dockerfile.ssh`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN apk add --no-cache git openssh-client
RUN mkdir -p -m 0700 /root/.ssh

# This file contains verified SSH host public keys only,
# never private keys or agent details.
COPY build/known_hosts /root/.ssh/known_hosts
RUN chmod 600 /root/.ssh/known_hosts

RUN --mount=type=ssh,id=default,required=true \
    git ls-remote git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git HEAD > /dev/null

CMD ["sh", "-c", "echo SSH verification image built"]
~~~

In this example:

- `id=default` must match the SSH ID supplied by Compose.
- `required=true` causes the build to fail if mandatory SSH forwarding is unavailable.
- `git ls-remote` verifies repository read access without copying private keys or the whole repository into the image.
- `build/known_hosts` contains **verified public host keys from trusted sources** so SSH validates the server. Never blindly trust `ssh-keyscan` output without verifying fingerprints against vendor-published values or organizational trust procedures.

If cloning a real dependency, you might write:

~~~dockerfile
RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:YOUR_ORG/PRIVATE_REPOSITORY.git /tmp/private-src
~~~

However, when cloning private code, **repository contents** may remain in that build stage's image layer; only the **private key** is forwarded temporarily. Use multi-stage builds and copy only permitted artifacts to the final stage. Do not equate "the SSH key isn't in the image" with "private source fetched via SSH won't appear in the artifact."

### 6.4. Running an SSH Build Once the Environment Is Ready

From the directory holding `compose.ssh.yaml`, `Dockerfile.ssh`, and prepared `build/known_hosts`:

~~~bash
docker compose -f compose.ssh.yaml config -q
docker compose -f compose.ssh.yaml build --no-cache verify-private-repo
~~~

Success requires **all** of: BuildKit SSH mount support, properly forwarded SSH agent/identity, verified host keys, and repository read permissions. Missing any condition causes connection or authentication failures.

This command is not expected to succeed verbatim with `YOUR_ORG/PRIVATE_REPOSITORY.git`. Substitute a repository you have access to. When troubleshooting, test host connectivity, SSH IDs, and host keys; never disable `StrictHostKeyChecking` just to bypass host verification errors.

## 7. Comparing the Two Mount Types and Cache Lifecycles

### Comparing BuildKit Mounts

| Property | `RUN --mount=type=secret` | `RUN --mount=type=ssh` |
|---|---|---|
| Source | File or secret source supplied to the builder. | SSH agent/socket or SSH auth source supported by the builder. |
| Dockerfile | `id=build_token`, optionally `target`, `required`. | `id=default`, typically with `required=true`. |
| How tools use it | Reads token/config file during build step. | SSH client authenticates via forwarded socket/agent. |
| Compose declaration | `build.secrets`. | `build.ssh`. |
| Persisted in final image? | Not automatically from temporary mount; build commands could still leak it. | Private keys are not copied from SSH mounts; cloned contents can stay in layers. |
| Present at container runtime? | No. | No. |
| Requirements | BuildKit secret mount and valid secret source. | BuildKit SSH mount, valid agent/identity, repo access, trusted host key. |

### Cache Does Not Automatically Invalidate When Secrets Change

A common surprise: **build secret contents do not automatically generate a new cache key** for a `RUN` step. If you edit `secrets/build_token.txt` while tracked build inputs remain unchanged, the builder may reuse the cached layer and **skip re-running** the secret-consuming step.

To force re-execution during lab investigation:

~~~bash
docker compose build --no-cache web
~~~

In real pipelines, design a deliberate cache policy. You can use a non-sensitive build parameter as a cache-invalidation signal if needed, or explicitly refresh a stage; **never** put real tokens in `ARG` solely to bust cache.

Similarly, build outputs depend on network state, private registries, fetched commits/refs, and timing. Build secrets or SSH grant access; they **do not guarantee byte-for-byte reproducible images**. For private dependencies, pin versions/commits, use lockfiles, and control sources.

### Each `RUN` Instruction Has Its Own Scope

Example:

```dockerfile
RUN --mount=type=secret,id=build_token,required=true \
    test -r /run/secrets/build_token

RUN test -e /run/secrets/build_token
```

The second `RUN` step **lacks the secret mount** and normally fails if the file existed solely via the previous step's mount. To read the secret in another `RUN`, re-declare the mount on that instruction. Never work around this by copying the secret onto the intermediate filesystem.

Likewise, `RUN --mount=type=ssh` grants SSH capability only within that specific `RUN` instruction. A `git clone` in a separate `RUN` does not inherit agent forwarding.

## 8. Preventing Credential Leaks in Build Pipelines

Even a valid declaration becomes unsafe if build commands print or write credentials. Follow these rules:

1. **Never put tokens in Dockerfiles, Compose files, `ARG`, `ENV`, or URLs with embedded credentials.** Use build secrets or SSH agents where appropriate.
2. **Never `cat` secrets to stdout/stderr.** Build logs often persist in CI systems, artifacts, or observability platforms.
3. **Never `COPY` folders holding secrets/private keys into the build context.** Use `.dockerignore` and inspect artifacts; `.gitignore` only governs Git commits and does not replace `.dockerignore`.
4. **Grant only the exact secret/SSH ID required by each service build.** Never expose all organizational credentials to every build.
5. **Verify build sources are trusted.** Untrusted Dockerfiles, `npm install` scripts, or dependencies can read mounted secrets and exfiltrate them over the network.
6. **Protect host and CI source files.** BuildKit does not manage credential lifecycles, rotation, or host file permissions. Secret stores, access policies, and TTLs remain the environment's responsibility.
7. **Never share raw `docker compose config --environment` output or verbose logs containing sensitive values.** `docker compose config` can print interpolated values inside `environment`/`build.args`; build secret files normally show only source references, yet always review before posting.
8. **Inspect output artifacts per security requirements.** Secret mounts do not enter images automatically, yet build commands can still write credentials into files, package-manager caches, layers, or exported artifacts.

When passing passwords or tokens to **applications at runtime**, use `services.<service>.secrets` and `*_FILE` variables/APIs supported by the image. Never keep build secrets inside the image for the application to read after startup.

## 9. Common Troubleshooting

| Symptom | Possible Cause | Check / Resolution |
|---|---|---|
| Compose rejects `build.secrets` or `build.ssh` | Older Compose/Build Specification implementation lacking support | Check `docker compose version`, `docker compose config -q`, version docs, and consider upgrading. |
| Dockerfile fails on `RUN --mount` | Builder/frontend lacks BuildKit Dockerfile mount support | Check `# syntax=docker/dockerfile:1`, BuildKit/Buildx, and active builder. |
| `RUN --mount=type=secret` reports secret not provided | Missing from `build.secrets`, wrong `id`, missing source file, or builder didn't receive source | Match top-level secret name, `build.secrets`, Dockerfile `id`, host path, and read permissions. |
| Secret file exists yet tool fails to read it | Wrong `target`, execution user lacks permission, or tool looks elsewhere | Check path/`uid`/`gid`/`mode` and `RUN` user; never print secret value. |
| Edited secret contents yet build step does not re-run | `RUN` layer came from cache | Test `docker compose build --no-cache SERVICE` in lab; design CI cache policy. |
| `SSH_AUTH_SOCK` empty or `ssh-add -l` lists no identities | Agent not running or authorized key not loaded | Configure agent per OS/CI; verify identities without exporting private keys. |
| Build reports `invalid empty ssh agent socket` or missing SSH ID | Builder did not receive forwarded agent/SSH ID | Match `build.ssh` with Dockerfile `id`, agent socket, and builder capabilities. |
| `Permission denied (publickey)` | Agent forwarded, yet key lacks access or Git host rejected it | Check account, registered public key, repo permissions, and SSH URL. |
| `Host key verification failed` | Missing/mismatched `known_hosts` or host key changed | Verify fingerprint from trusted source and update host keys; never disable host verification. |
| SSH build succeeds locally yet fails in CI | Runner lacks agent/key, network blocked, or forwarding differs | Check CI secret/SSH setup, repo access, and runner BuildKit support. |
| Build succeeds yet runtime app cannot find token | Secret supplied only at build time; no runtime secret configured | If app needs token at runtime, declare `services.<name>.secrets` appropriately; never bake token into image. |
| `docker compose config -q` passes yet `build` fails | Valid Compose parsing does not prove builder access to registries, keys, or secret files | Read step-by-step errors in `docker compose build`, separating config from permissions and infrastructure. |

### Layered Investigation Flow

~~~mermaid
flowchart TD
    Start["Build fails"] --> A{"Does Compose accept YAML?"}
    A -->|No| B["Check build.secrets / build.ssh<br/>and Compose version"]
    A -->|Yes| C{"Does BuildKit understand RUN --mount?"}
    C -->|No| D["Check Dockerfile frontend<br/>BuildKit / builder"]
    C -->|Yes| E{"Using secret or SSH?"}
    E -->|Secret| F["Check source file, id, target,<br/>required, read permissions, cache"]
    E -->|SSH| G["Check agent/SSH ID,<br/>host key, repo permissions, network"]
    F --> H["Fix root cause, rebuild<br/>without printing credentials"]
    G --> H
~~~

Viewing detailed logs can help:

~~~bash
docker compose build --progress=plain web
~~~

However, **use this only when logs are protected and the Dockerfile does not print secrets**. Plain mode makes command steps more visible without inherently making secrets safer or riskier; risk lies in command contents, invoked tools, and where output is stored.

## 10. Choosing Mechanisms for a Multi-Container Stack

An application may simultaneously need **build secrets**, **SSH forwarding**, and **runtime secrets**, each serving a distinct purpose:

~~~yaml
services:
  api:
    build:
      context: ./api
      secrets:
        - npmrc
      ssh:
        - default
    environment:
      DB_HOST: db
      DB_NAME: app
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy

  db:
    image: mariadb:11.4
    environment:
      MARIADB_DATABASE: app
      MARIADB_USER: app
      MARIADB_PASSWORD_FILE: /run/secrets/db_password
      MARIADB_ROOT_PASSWORD_FILE: /run/secrets/db_root_password
    secrets:
      - db_password
      - db_root_password
    volumes:
      - db_data:/var/lib/mysql
    healthcheck:
      test: ["CMD-SHELL", "healthcheck.sh --connect --innodb_initialized"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 30s

volumes:
  db_data:

secrets:
  npmrc:
    file: ./secrets/npmrc
  db_password:
    file: ./secrets/db_password.txt
  db_root_password:
    file: ./secrets/db_root_password.txt
~~~

This is an **architectural pattern for analysis**, not a standalone runnable app: `./api` needs a matching Dockerfile, source code, and package registry; an SSH agent is only needed if the Dockerfile uses `--mount=type=ssh`; MariaDB needs valid password files. In practice, connect `api` and `db` via a network (Compose's default network works if none is declared) and verify logs, healthchecks, and live requests.

Access flows:

- `npmrc` is passed to `api`'s build via `build.secrets`; the Dockerfile must explicitly mount and use it.
- The `default` SSH ID is passed to the build via `build.ssh`; omit it if the Dockerfile does not use SSH mounts.
- `db_password` and `db_root_password` are **runtime secrets**. They are listed on each service needing them, and images read the `*_FILE` paths.
- `db_data` is a named volume persisting MariaDB data across container recreations; it does not store or transport build secrets.
- `depends_on: condition: service_healthy` waits for the database to become healthy during API startup; runtime connections still need retry logic if the DB drops later.

In a CI pipeline, a sensible flow is: provide properly scoped secrets/agents → `docker compose config -q` → `docker compose build` → `docker compose up -d --wait` (if supported by Compose) → run HTTP/DB tests → collect logs on failure → clean up scoped resources. Each step has its own exit code, so never rely on build success alone to claim the multi-container app works.

## 11. Practice Exercises to Verify Understanding

### Exercise A — Does the Temporary Mount Work?

Create the `build-secret-lab` project from Section 4. Run:

~~~bash
docker compose config -q
docker compose build --no-cache web
docker compose up -d web
docker compose ps
curl -i http://127.0.0.1:8080/
~~~

**Pass criteria:** Build succeeds when the secret file exists and is non-empty; output does not contain the token value; HTTP server responds; runtime container does not contain the build-only secret.

### Exercise B — Missing Secret Must Fail

Using the lab with dummy credentials, temporarily rename `secrets/build_token.txt` (never do this with production secrets), then run:

~~~bash
docker compose build --no-cache web
~~~

**Pass criteria:** Compose/builder fails because the secret source is missing or `required=true` did not receive the secret; never assume the build will fall back to an environment password. Restore the file afterward.

Note that `--no-cache` prevents mistaking a cached layer hit for a successful secret mount execution.

### Exercise C — Choose the Mechanism per Scenario

Explain the right choice:

| Scenario | Recommended Mechanism |
|---|---|
| Build needs `npm ci` against a private registry using an `npmrc` file | `build.secrets` + `RUN --mount=type=secret`. |
| Build needs `git clone` over SSH from a private repository | `build.ssh` + `RUN --mount=type=ssh`. |
| Running API needs a password to connect to MariaDB | `services.api.secrets` or suitable runtime credential mechanism. |
| Build selects `NODE_ENV=production` or a non-secret target | `build.args` / appropriate config variable. |
| Database needs to retain records across container recreations | Named `volume`; unrelated to build secrets. |

### Exercise D — Analyzing an SSH Failure in CI

Suppose `ssh-add -l` and cloning work on a developer machine, yet CI fails with `Permission denied (publickey)`. Identify at least four checks to perform: Compose/builder `build.ssh` support, matching SSH ID in Dockerfile, CI agent forwarding, and repository permissions for the public key. Also check `known_hosts` and network connectivity if host verification or connection symptoms appear.

Never put private keys in `compose.yaml` or the Dockerfile to work around auth failures.

### Exercise E — Designing Leak Prevention

Review a Dockerfile snippet:

~~~dockerfile
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" https://private.example.invalid/archive -o /tmp/archive
~~~

Identify where the token can leak (arg, metadata, logs, command invocation) and outline how to replace it with a secret mount in `RUN` where the downloader reads credentials securely as supported. Ensure the token is never printed or saved in artifacts; do not attempt to reach `example.invalid` as it is purely illustrative.

### Self-Check Questions

1. Why should `build.args` never pass passwords or private registry tokens, even though `ARG` differs from runtime `ENV`?
2. In Compose, why is declaring top-level `secrets: {build_token: ...}` alone insufficient for `RUN --mount=type=secret` in a Dockerfile to receive the secret?
3. Why don't secret mounts automatically persist in the final image? What could still leak a secret?
4. What prerequisites outside the Dockerfile must be satisfied for `RUN --mount=type=ssh` to work with private Git?
5. Why should you verify `known_hosts` rather than disabling host key checking when SSH fails?
6. Why might editing a secret file sometimes fail to re-run the `RUN` step?
7. When must you use `services.<name>.secrets` even when `build.secrets` is already configured?
8. After an image builds cleanly, what else must be verified to confirm the multi-container stack, network, volume, and healthcheck work properly?

**Key takeaway:** `build.secrets` supplies secret files to `RUN --mount=type=secret` steps that need them; `build.ssh` provides temporary SSH auth to `RUN --mount=type=ssh` where supported by the builder. Both serve **build time** and never automatically grant credentials to running containers. Verify BuildKit/Compose capabilities, protect source secrets and logs, audit build outputs, and then validate the application with healthchecks and live requests.
