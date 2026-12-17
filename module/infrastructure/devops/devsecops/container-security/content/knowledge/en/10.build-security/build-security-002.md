# BuildKit and Ephemeral Secret Injection Mechanisms

In the **DEVSECOPS_CONTAINER_SECURITY** module, container security must be designed across the entire build, distribution, and workload execution lifecycle. This lesson focuses on an often-overlooked point during the **build security** phase: creating an image sometimes requires tokens, SSH keys, or registry credentials to download dependencies, read private source code, or fetch internal artifacts. Those credentials must be present **during a specific build operation**, yet must never become part of the released image.

**BuildKit** is Docker's modern build engine, supporting temporary secret injection via `RUN --mount=type=secret` and SSH authentication forwarding via `RUN --mount=type=ssh`. This is the foundation for bringing the principle of least privilege into the container supply chain, complementing vulnerability scanning, SBOM, registry protection, runtime secret management, and Pod/Kubernetes policies covered elsewhere in the module.

## Learning Objectives

After this lesson, learners can:

1. Distinguish build-time secrets, runtime secrets, and non-sensitive configuration parameters.
2. Explain why `ARG`, `ENV`, `COPY`, and deleting files in a subsequent layer are not secret protection mechanisms.
3. Supply a secret file or environment variable temporarily to a single `RUN` instruction using BuildKit.
4. Use SSH agent forwarding when a build needs to read a private Git repository, and understand authentication when BuildKit fetches a remote Git context.
5. Integrate build secrets into CI workflows and perform basic checks to detect leaking configurations.
6. Identify the security limits of secret mounts regarding logs, cache, artifacts, and untrusted builders.

## 1. Why Are Secrets Easily Exposed During a Build?

For example, a Node.js application needs to download private libraries from an npm registry. A dangerous approach is passing the token via `ARG` and writing it to a config file:

```dockerfile
# DO NOT use in production
FROM node:22-bookworm-slim
WORKDIR /app
ARG NPM_TOKEN
RUN echo "//registry.npmjs.org/:_authToken=$NPM_TOKEN" > /root/.npmrc \
    && npm ci
RUN rm -f /root/.npmrc
```

The snippet above has multiple issues:

- `ARG` and `ENV` are not safe channels for passing secrets. Values risk appearing in build history, metadata, logs, or provenance data, depending on usage and builder configuration.
- The first `RUN` instruction writes `.npmrc` into a layer. The next `RUN rm` instruction only creates a new diff; data written in the earlier layer can still persist in stored image layers or cache.
- Copying `.env`, private keys, or credentials into the build context can send them to the builder, even if the Dockerfile does not actively use them.
- `echo`, `cat`, shell trace mode `set -x`, error logs from dependency installation tools, and debug steps can leak secrets through CI output.

**Principle:** A secret should only be granted to the operation that needs it, for the shortest possible duration; the build retains only the output artifacts that are genuinely required. Using a multi-stage build helps reduce the contents of the final image, but it does **not** replace safe secret delivery mechanisms because earlier stage layers/caches can still persist.

### Distinguishing Three Types of Data

| Data type | Examples | Appropriate mechanism |
| --- | --- | --- |
| Non-sensitive build configuration | `NODE_ENV` for the build step, optimization flags | `ARG` or `ENV` depending on purpose |
| **Build-time secrets** | npm token, keys for accessing private sources, artifact download credentials | BuildKit `type=secret`, `type=ssh`, or authentication for remote Git contexts |
| **Runtime secrets** | Database passwords, API keys used by the container when serving requests | Secret manager, Kubernetes Secret combined with RBAC/volumes and proper operational policies |

Do not bake runtime secrets into an image simply because the build pipeline happens to have access to them. Nor do build secrets automatically become runtime secrets: once the build finishes, the running application no longer receives that data.

## 2. What Lifecycle Does BuildKit Use to Provide Secrets?

`docker buildx build` uses BuildKit to resolve Dockerfile steps. The client (developer machine or CI runner) sends the secret value over the build session; when a `RUN` instruction requests the mount, BuildKit makes the secret temporarily available at the declared path or environment variable.

```mermaid
flowchart TD
    A["CI secret store or client-side file/env var"] --> B["docker buildx build --secret / --ssh"]
    B --> C["BuildKit session on a trusted builder"]
    C --> D["RUN --mount=type=secret or type=ssh"]
    D --> E["Build command authenticates and produces artifacts"]
    E --> F["Output filesystem of the RUN command"]
    F --> G["Final image"]
    D -. "Mount expires after RUN" .-> H["Secret is not committed as a layer solely from the mount"]
```

Key points to understand:

- **Scope:** a mount is only present during the `RUN` instruction that declares it; other `RUN` instructions do not inherit access by default.
- **Default path:** `type=secret,id=example` provides the file at `/run/secrets/example`. This can be changed with `target=...`, or passed via `env=...` when supported by the Dockerfile frontend.
- **Missing secret:** by default a secret mount can be optional; add `required=true` so the build **fails immediately** when mandatory data is missing.
- **File permissions:** you can adjust `uid`, `gid`, and `mode` for non-root build processes; the default configuration is typically owned by root with mode `0400`.
- **Protection boundary:** BuildKit does not automatically write mount contents into image layers. However, the build command itself can still intentionally or accidentally write the secret into artifacts, cache, logs, or send it externally.

The builder must be treated as a component that has access to secrets **while operations using those secrets are running**. For remote builders, you must control builder access, the connection channel, administrators, logs, and Dockerfile code trust policies.

## 3. Using a Secret File for a Single RUN Instruction

This is common when a package manager reads an authentication configuration file. For example, a Node.js project needs an `.npmrc` with permission to download private packages.

### Practical Dockerfile with Multi-Stage Build

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS deps
WORKDIR /app

# Copy only manifests to optimize caching for dependency installation.
COPY package.json package-lock.json ./

# .npmrc is only present while this RUN executes.
# Secret contents are not COPYed into the image.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci --omit=dev \
    && npm cache clean --force

FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY --chown=node:node . .
USER node

CMD ["node", "server.js"]
```

On the client side, the user provides **the path to an existing credential file**. This file should be placed outside the repository with restricted read permissions; for example:

```bash
docker buildx build \
  --secret id=npmrc,src=/secure/location/private.npmrc \
  --load \
  -t private-node-app:local \
  .
```

In the private `private.npmrc` file, credentials must match the real registry. Never place real tokens in Dockerfiles, documentation, source control, or command lines as literal values. Package managers can still log or write sensitive data if misconfigured, so verify their behavior. The example above assumes the project has `package-lock.json`, `server.js`, and Node.js-compatible dependencies; in production, manage base image versions/digests and update them regularly.

Reduce the risk of sending secrets via the build context using `.dockerignore`:

```gitignore
.git
.env
.env.*
.npmrc
**/*.pem
**/id_rsa
local-secrets/
node_modules/
```

`.dockerignore` does **not** prevent BuildKit from reading a file outside the context via `--secret src=...`: that is the controlled delivery channel. Add matching rules to `.gitignore`, manage credentials with a secret manager, and check for other sensitive files that might exist in the project.

### Mount Options to Remember

```dockerfile
# File at the default path: /run/secrets/service_token
RUN --mount=type=secret,id=service_token,required=true \
    test -s /run/secrets/service_token

# File mounted at a custom target with read permission for UID 1000.
RUN --mount=type=secret,id=config,target=/home/node/.config/tool/auth,uid=1000,gid=1000,mode=0400,required=true \
    /usr/local/bin/build-step
```

These examples show two independent mount declarations; `/usr/local/bin/build-step` illustrates a real tool inside the image. The parent directory of `target` and process permissions must be prepared appropriately.

## 4. Injecting a Secret via Environment Variable in a Single RUN

Some tools accept credentials via environment variables instead of reading a file. BuildKit supports `env=...` in `type=secret` on modern Dockerfile frontends. Declaration syntax:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work
COPY scripts/fetch-private-artifact.sh ./fetch-private-artifact.sh

# BUILD_TOKEN exists only in the environment of this RUN instruction.
RUN --mount=type=secret,id=registry_token,env=BUILD_TOKEN,required=true \
    sh ./fetch-private-artifact.sh
```

The build command passes the value from a **client-side environment variable**, without placing the secret value in the Dockerfile:

```bash
# BUILD_TOKEN has already been securely provided in the shell/runner.
docker buildx build \
  --secret id=registry_token,env=BUILD_TOKEN \
  --load \
  -t fetch-artifact:local \
  .
```

In this example, the script must read `BUILD_TOKEN` while fetching the artifact, avoid printing the token or authorization headers to logs, and avoid writing credentials into retained files. Distinguish `--secret id=registry_token,env=BUILD_TOKEN` on the CLI (reads the **client** environment variable) from `env=BUILD_TOKEN` in the Dockerfile (exposes the variable to the **RUN command**).

Do not use `ARG BUILD_TOKEN` followed by `ENV BUILD_TOKEN=...` to simulate this flow. If an older frontend reports it does not recognize `env=...`, update BuildKit/Dockerfile frontend or use a regular file mount rather than downgrading to `ARG`.

## 5. Using SSH Mounts When Cloning Private Source Code

For Git repositories accessed over SSH, BuildKit supports forwarding the **SSH agent/socket** into a `RUN` instruction. This is suitable when running `git clone` without placing private keys into the build context.

### Build Machine Preparation

The developer machine or runner needs a running SSH agent loaded with a key authorized to access the repository, and an appropriate `SSH_AUTH_SOCK` variable. You can check the agent with `ssh-add -l`; avoid printing or copying private key contents. Inside the container, you need an SSH client and `known_hosts` data whose **fingerprint has been verified through a trusted source**.

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS sources
RUN apk add --no-cache git openssh-client

# File contains only verified PUBLIC host keys.
COPY ssh_known_hosts /etc/ssh/ssh_known_hosts

# Forward the agent solely for the clone step.
RUN --mount=type=ssh,id=default,required=true \
    git clone --depth 1 git@github.com:example-org/private-lib.git /src/private-lib
```

```bash
docker buildx build \
  --ssh default \
  -f Dockerfile.ssh \
  --progress=plain \
  .
```

`Dockerfile.ssh` is an illustrative filename containing the Dockerfile snippet above. Do not run `ssh-keyscan` and immediately trust the result without verifying the fingerprint, as that does not protect against server spoofing. In reproducible builds, pin a vetted commit/tag rather than relying on a continuously moving Git branch.

**Distinction:** `type=ssh` forwards authentication capability via the agent; it does not mean copying the private key as a file into the image. However, the `RUN` instruction can use the agent while the mount is active; therefore, do not run untrusted scripts in the same step while the SSH mount is enabled.

### When a Git Context Is Fetched *Before* the Dockerfile

When the build command points directly to a remote Git URL, BuildKit needs to authenticate **before running any `RUN`**. In that case, there is a *pre-flight Git authentication* mechanism with predefined IDs, such as `GIT_AUTH_TOKEN` (and `GIT_AUTH_HEADER` when specifying header format). Example:

```bash
# GIT_AUTH_TOKEN is supplied by the secret store/runner; never hardcode the token here.
docker buildx build \
  --secret id=GIT_AUTH_TOKEN,env=GIT_AUTH_TOKEN \
  -t private-git-context:local \
  https://github.com/example-org/private-repo.git
```

The secret for fetching the Git context is **separate** from secret mounts used inside `RUN`. If the Dockerfile also needs to clone another repository, supply an appropriate mount for that command; do not assume pre-flight credentials are automatically available inside the build container.

## 6. Integrating with CI and Docker Compose

### GitHub Actions Example

With runners using Docker Buildx, the pipeline can read credentials from the CI secret store and pass them into the build action. The snippet below assumes the repository already has the artifact-fetching script from Section 4, workflow permissions are controlled, and the `REGISTRY_TOKEN` secret is configured:

```yaml
name: Container build
on:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - name: Build image with temporary token
        uses: docker/build-push-action@v6
        with:
          context: .
          push: false
          tags: example/app:ci
          secrets: |
            "registry_token=${{ secrets.REGISTRY_TOKEN }}"
```

With this configuration, the Dockerfile must request the exact `id=registry_token`. Control who can edit workflows/Dockerfiles, protect branches, and avoid granting secrets to untrusted pull request code. Pin actions to reviewed commits when tighter supply-chain control is needed; also review log retention policies, runner permissions, and builder privileges.

### Docker Compose Build Example

When using Compose, secrets for **building** belong under `build.secrets`—do not confuse them with `services.<service>.secrets` used by the running container:

```yaml
services:
  app:
    build:
      context: .
      secrets:
        - npmrc

secrets:
  npmrc:
    file: ../build-secrets/private.npmrc
```

The corresponding Dockerfile must declare `RUN --mount=type=secret,id=npmrc,...`. The source file in the example sits outside the build context; protect that file on the machine/runner and never commit it. Run `docker compose build app` to build. Compose build secrets do not automatically appear when the container runs; runtime needs must be provisioned and controlled separately.

## 7. Secret Mounts Do Not Eliminate Every Leak Path

| Risk channel | How it happens | Controls |
| --- | --- | --- |
| Image layers | `COPY`ing secrets, writing tokens to files and committing layers | Mount only in `RUN`; inspect output artifacts; never copy secrets |
| Build logs / CI logs | `echo`, `set -x`, HTTP debugging, errors printing headers or token values | Disable trace; CI log masking is only a supplemental layer; review commands and scripts |
| Cache | Build command writes secrets into a cache mount or output; cache gets exported | Never cache credentials; control cache export/import and builder access |
| Metadata / history | Passing secrets via `ARG`, `ENV`, or directly in commands | Use secret/SSH mounts; check `docker history` and image inspect |
| Generated artifacts | Config files, binaries, or reports embedded with tokens during generation | Inspect outputs, scan for secrets, and restrict write paths |
| Untrusted code or builder | Dockerfile/scripts can read or exfiltrate credentials | Grant only to vetted workflows, builders, and code; least privilege |
| Overly broad / long-lived credentials | Tokens abused after the build | Issue read-only scopes when sufficient, short TTL, rotate and revoke per procedure |
| Misconception about cache keys | Secret content changes yet the `RUN` layer is reused from cache | Explicitly invalidate cache on steps that must re-run; verify artifacts after token rotation |

An easily missed detail: **secret values are not used as part of the default cache key**. If a token changes while the Dockerfile and other inputs stay identical, BuildKit can reuse the cached `RUN` result. When you genuinely need to re-download dependencies or re-authenticate, build with `--no-cache` or use a non-sensitive cache-invalidation strategy. Never put tokens into `ARG` just to force a cache miss.

Secret mounts also do not guarantee that downloaded packages or artifacts are trustworthy: combine them with version pinning, checksum/signature verification, trusted registries, vulnerability scanning, and SBOM generation as part of supply-chain security.

## 8. Practice: Prove a Secret Is Present During Build and Absent After RUN

This lab uses a dummy string—**do not use real credentials**. In an isolated test directory, create the following three files.

**`Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

# If the demo secret is not provided, the build must fail.
RUN --mount=type=secret,id=demo,required=true \
    test -s /run/secrets/demo

# The mount exists only during the preceding RUN.
RUN test ! -e /run/secrets/demo

CMD ["sh", "-c", "test ! -e /run/secrets/demo && echo 'OK: secret absent at runtime'"]
```

**`.dockerignore`**

```gitignore
probe-secret.txt
.git
.env
```

**`probe-secret.txt`** (created locally with a dummy string)

```bash
printf '%s' 'demo-only-not-a-real-credential' > probe-secret.txt
chmod 600 probe-secret.txt
```

Build and verify:

```bash
docker buildx build \
  --secret id=demo,src=./probe-secret.txt \
  --no-cache --load -t secret-lab:local .

docker run --rm secret-lab:local
docker history --no-trunc secret-lab:local
docker image inspect secret-lab:local --format '{{json .Config.Env}}'
```

**Expected result:** the build succeeds; when run, the container prints `OK: secret absent at runtime`; neither history nor image config contains the dummy secret string. Checking history/config is a basic sanity check and **does not prove** that all layers, cache, and artifacts are leak-free. In real environments, supplement this with artifact/image secret scanning, build cache configuration checks, and CI testing.

Try rebuilding **without supplying the secret**:

```bash
docker buildx build --no-cache --load -t secret-lab:missing .
```

This time the build must fail at the `RUN` step with `required=true` because the `demo` secret is missing. This is a *fail-closed* mechanism, preventing builds from silently running unauthenticated and pulling unintended dependencies or artifacts. After the practice, delete the dummy file `probe-secret.txt` from the test directory.

### Post-Lab Check Questions

1. If you move `RUN test ! -e /run/secrets/demo` into the first `RUN` instruction, what happens? Why?
2. Why is `docker history` insufficient to prove no secrets were leaked?
3. If you change `id=demo` on the CLI to `id=other` while keeping the old Dockerfile, what error is expected?
4. If a script running inside `RUN` writes the secret contents to `/app/output.json`, will BuildKit automatically delete that file from the image?
5. If a token rotates while the build still hits cache, how must the workflow change to confirm the new artifact was fetched?

**Hints:** the mount remains present for the entire duration of the `RUN` instruction using it; ID names must match; data intentionally written by a command into the output filesystem is not automatically classified as secret by BuildKit.

## 9. Common Troubleshooting

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Build reports missing secret | `required=true` set, but CLI/CI did not pass secret or wrong `id` | Match `id` and CI secret name exactly |
| Tool reports auth file not found | Wrong `target`, package manager expects a different path | Check tool docs, mount to the exact expected path, check permissions |
| Permission denied reading secret | Build step runs as a user without read permission on mount file | Set appropriate `uid`, `gid`, `mode`; avoid overly broad permissions |
| Secret environment variable is empty | Client variable not set, or `env` name mismatch | Verify existence without printing value; synchronize names between CLI and Dockerfile |
| Dockerfile does not recognize `env=...` | Dockerfile frontend/BuildKit is too old | Update frontend or use a standard file mount |
| SSH clone reports permission denied | Agent not running, key not loaded/authorized, or missing `--ssh` | Check `ssh-add -l`, repository ACL, and `--ssh` flag |
| SSH reports host key verification failed | Missing or wrong verified host key | Supply trusted `known_hosts`; never disable host key checking |
| Rotated credentials yet download step doesn't re-run | `RUN` result reused from cache | Invalidate cache on the relevant step and verify artifact version |

When debugging, check only for **presence/absence** of the secret (`test -s`), exit codes, and permissions. Avoid printing token values, credential file contents, or HTTP headers to the terminal or CI logs. If credential exposure is suspected, revoke/rotate per incident response procedures and audit images, caches, logs, and registry access.

## 10. Project Adoption Checklist

- [ ] Clearly identify every build-time secret, its purpose, access scope, and authorized users/runners.
- [ ] Never place credentials in `ARG`, `ENV`, Dockerfiles, build context, source control, or literal command-line arguments.
- [ ] Use `RUN --mount=type=secret` or `type=ssh`, with `required=true` for mandatory secrets; separate remote Git context authentication.
- [ ] Mount secrets only in steps that genuinely need them; control scripts, dependency installs, and network endpoints invoked in those steps.
- [ ] Protect source files/secret stores, restrict runner and builder privileges; prefer short-lived, least-privilege credentials.
- [ ] Inspect `.dockerignore`, logs, image history, artifacts, cache, and cache export mechanisms; do not treat multi-stage builds as secret management.
- [ ] Ensure builds fail intentionally when credentials are missing; add regression checks to catch misconfigured secret delivery.
- [ ] Post-build, continue controlling registries, scanning images/SBOMs, signing/verifying artifacts, and provisioning runtime secrets via separate operational mechanisms.

**Key takeaway:** BuildKit enables **temporary access provisioning during build**, while secret safety still depends on Dockerfiles, scripts, builders, caches, CI, and access-control processes. The goal is an image that runs properly without carrying the credentials used to build it.
