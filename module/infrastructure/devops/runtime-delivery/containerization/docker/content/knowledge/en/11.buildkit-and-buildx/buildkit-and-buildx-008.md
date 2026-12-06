# SSH Mounts for Accessing Private Dependencies During Builds

When building a Docker image, an application may need to fetch **libraries, modules, source code, or artifacts hosted in a private Git repository**. A developer's workstation or CI runner can access that repository over SSH, yet a `RUN git clone ...` process inside a Docker build does not automatically have access to the host's SSH keys. Common anti-patterns include `COPY`ing a private key into the image, passing the key via `ARG`, or disabling SSH host verification; all of these risk leaking identities and secrets into layers, logs, or artifacts.

**BuildKit SSH mounts** solve per-step build authentication: `docker buildx build --ssh` forwards SSH agent access to the builder, and only explicitly designated `RUN --mount=type=ssh` steps can use that temporary socket. Private keys remain managed by the SSH agent rather than being stored directly in the Dockerfile or image filesystem.

This lesson belongs to the **BuildKit and Buildx** chapter of the Docker module, connecting to Dockerfiles, multi-stage builds, caching, least-privilege build permissions, Docker Compose, and supply-chain security. The goal is to consume private dependencies properly, explain trust boundaries, and troubleshoot issues locally or in CI/CD.

> **Scope:** Primary examples use Linux containers, Docker CLI with Buildx/BuildKit, and an SSH agent configured on **the host invoking the build command**. Private repositories shown are illustrative placeholders; substitute sources you are authorized to access. Never put real private keys, tokens, or passwords into exercises or Dockerfiles.

## 1. The Problem: Builders Do Not Inherit Host SSH by Default

A standard Dockerfile can fetch public packages:

```dockerfile
FROM alpine:3.22
RUN apk add --no-cache git openssh-client
RUN git clone https://github.com/git/git.git /tmp/git-source
```

For a private repository over SSH, cloning instead requires:

- An **SSH identity** accepted by the Git server, such as a read-only deploy key or a CI runner identity.
- An **SSH agent** able to sign/authenticate with that identity, especially when the key is passphrase-protected.
- A valid **host key** for the Git server in `known_hosts` to verify you are connecting to the genuine server.
- Network reachability, DNS, TCP/22 (or configured SSH port), repository permissions, and compatible Git/SSH clients.

Builds run inside a builder environment, which may be a container, VM, or remote host; it **should not** automatically see `~/.ssh/id_ed25519` from the user's machine. That is an intentional security boundary.

```mermaid
sequenceDiagram
    participant U as Docker CLI / CI runner
    participant A as SSH agent on runner
    participant B as BuildKit builder
    participant R as RUN --mount=type=ssh step
    participant G as Private Git server
    U->>B: buildx build --ssh default
    U->>B: Forward SSH agent via build session
    B->>R: Mount temporary socket in permitted RUN
    R->>G: Git SSH handshake + verify host key
    G-->>R: Request proof of identity
    R->>A: Request agent signature over forwarded socket
    A-->>R: Signature returned without exporting private key
    R-->>B: Authorized Git fetch / clone data
    B-->>U: Produce image from RUN output
```

**Important:** SSH agent forwarding does not copy the private key into the build filesystem. However, **any command executing inside the `RUN` with the socket** can ask the agent to sign/authenticate while the mount is active. Only build trusted Dockerfiles, use minimally scoped keys, and never run untrusted code in a step that holds an SSH mount.

## 2. Two Sides of an SSH Mount: CLI and Dockerfile

**Both sides** are required, not just one:

| Configuration side | Syntax | Role |
| --- | --- | --- |
| Build command on host/CI | `docker buildx build --ssh default ...` | Allows the build session to access the SSH agent under ID `default` |
| Dockerfile, on the network-auth step | `RUN --mount=type=ssh,id=default,required=true ...` | Exposes the SSH socket **temporarily for that specific `RUN` step** |
| Host with CLI / CI runner | `ssh-agent`, `ssh-add` | Manages keys; identity must have repository access |
| Inside build environment | `git`, `openssh-client`, `known_hosts` | Performs Git SSH access and server verification |

Minimal Dockerfile illustrating only the syntax:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN apk add --no-cache git openssh-client
RUN --mount=type=ssh,id=default,required=true \
    git clone git@git.example.com:team/private-lib.git /src/private-lib
```

`git.example.com:team/private-lib.git` is a **fictional** repository and cannot run verbatim without a real Git server and access rights. This Dockerfile also **omits** `known_hosts` setup; it illustrates only the flag pairing and must not be used as-is for production builds.

For Buildx, the command on Bash/Linux/macOS (with an agent running) is typically:

```bash
docker buildx build --ssh default --progress=plain -t demo:private .
```

You can specify the socket path explicitly via `--ssh default=$SSH_AUTH_SOCK`. On Docker CLI and Buildx with BuildKit integrated, many setups also support `docker build --ssh default ...`. Whether the image appears in the local image store depends on the builder driver and exporter; with a `docker-container` builder, if you want to run the built image on the host, add `--load` (for a single-platform result) or export/push via `--output`/`--push`.

### 2.1. Meaning of `RUN --mount=type=ssh` Options

| Parameter | Default / meaning | When needed |
| --- | --- | --- |
| `type=ssh` | Selects SSH agent/socket mount type | Required |
| `id=default` | Name of the identity/socket provided by build command; defaults to `default` | Assign distinct IDs when using multiple SSH identities |
| `required=true` | **Fail fast** if mount is not supplied; defaults to `false` | Recommended on steps that definitely require SSH |
| `target=...` | Socket path inside the build step; defaults to `/run/buildkit/ssh_agent.N` | When a tool expects the socket at a specific path |
| `uid`, `gid` | Owner of the mounted socket; defaults to 0/0 | When `RUN` executes as a non-root user |
| `mode` | Permissions on the socket; defaults to `0600` | Adjust deliberately; never open permissions overly wide |

When using an ID, the name must **match** between Buildx's `--ssh internal=...` and the Dockerfile's `id=internal`. `RUN --mount=type=ssh` does not exist outside its `RUN` step; there is no socket available in `CMD` at runtime.

## 3. Preparing the SSH Agent Before Building

### 3.1. Checking on Linux/macOS Bash

If you have been issued a deploy key or valid SSH identity, verify the agent is running and holds the identity:

```bash
echo "$SSH_AUTH_SOCK"
ssh-add -l
```

- `SSH_AUTH_SOCK` points to the active SSH agent socket; it may be empty if no agent is connected.
- `ssh-add -l` lists public-key fingerprints held by the agent **without printing private keys**. If none are loaded, it reports `The agent has no identities`.
- To start an agent in the current shell (only in an authorized, managed environment):

```bash
eval "$(ssh-agent -s)"
ssh-add ~/.ssh/id_ed25519
ssh-add -l
```

`~/.ssh/id_ed25519` is only a **common path**; do not assume every host uses that key filename. Use an identity authorized by your organization with access to the exact target repository. The agent prompts for passphrases when needed; **never hardcode passphrases in Dockerfiles, `ARG`, or CI logs**.

### 3.2. Windows and CI Runners

On Windows/PowerShell, forwarding depends on the Docker CLI version, Buildx builder, SSH agent, and whether a compatible socket is exposed. If `--ssh default` cannot pick up the agent from PowerShell, running from WSL/Linux shell with an SSH agent is often simpler. Do not assume a Windows named pipe automatically acts identically to a Unix domain socket inside a Linux builder.

In CI, a **read-only deploy key scoped strictly to the needed repository** is typically loaded into a job-scoped agent, forwarded via `--ssh`, and torn down/revoked after the job. Never store private keys in Git repositories, image layers, Dockerfiles, or build artifacts. Each CI provider configures agents differently; confirm runner isolation and secret cleanup behavior.

### 3.3. Testing Agent Forwarding Without Accessing a Private Repo

You can run a **smoke test** checking only the socket and identity without needing any private repo. Create `Dockerfile.ssh-check` in a dedicated practice directory:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.22
RUN apk add --no-cache openssh-client
RUN --mount=type=ssh,id=default,required=true \
    test -S "$SSH_AUTH_SOCK" && ssh-add -l >/dev/null
CMD ["echo", "SSH agent forwarding check finished"]
```

Build on a host with a running agent and at least one loaded identity:

```bash
docker buildx build --no-cache --ssh default \
  --progress=plain -f Dockerfile.ssh-check -t ssh-mount-check:local --load .
docker run --rm ssh-mount-check:local
```

`--no-cache` here forces the SSH check step to execute **for real** rather than hitting cache; do not use `--no-cache` routinely in production builds. `--load` helps when the builder supports loading a single-platform result into the local image store to run the demo container. Running the container merely prints `SSH agent forwarding check finished`; **runtime needs no agent and receives no SSH socket**.

If the build fails because `ssh-add -l` exits non-zero, check whether the agent has an identity loaded. If BuildKit reports the `required` SSH mount is unavailable, verify `--ssh` and socket propagation from the CLI. This test **does not prove** the private repository granted access, that the SSH host key is valid, or that network reachability to the Git server works; those are separate checks.

## 4. Host Key Verification: Skipping It Is a Security Bug

SSH uses **two distinct directions of authentication**:

1. **Client verifies server:** host keys in `known_hosts` detect connecting to an impersonating server.
2. **Server verifies client:** the SSH agent signs to prove an identity authorized for the repository.

An agent with a valid key **does not replace `known_hosts`**. If host keys are missing during a non-interactive build, Git typically fails with `Host key verification failed`. Avoid "quick fixes" like:

```text
StrictHostKeyChecking=no
UserKnownHostsFile=/dev/null
```

Both options disable or weaken SSH server verification, increasing man-in-the-middle risk.

### 4.1. Creating a Trusted `known_hosts` File

The proper approach is providing a **pre-verified `known_hosts` file** containing **public host keys** inside the build context for the Dockerfile to copy. Server host keys are **public** information, not user private keys. Verify fingerprints/host keys against an independent trusted source (official Git provider documentation, infrastructure team, or admin channel).

`ssh-keyscan` can fetch advertised host keys as **candidate data for comparison**:

```bash
# Run on a host allowed to reach the Git server; do not blindly trust output
ssh-keyscan -t ed25519 git.example.com > candidate_known_hosts
ssh-keygen -lf candidate_known_hosts
```

**Only after** comparing the fingerprint against a trusted source should you adopt that content as the build's `known_hosts`. Running `ssh-keyscan ... >> known_hosts` blindly without verifying fingerprints **does not prevent MITM**, because the scan itself could hit a spoofed server.

Host keys can legitimately rotate when providers roll keys; establish a reviewed update procedure. Never disable verification or delete entries blindly just to make a build "go green." For GitHub, GitLab, or internal Git servers, retrieve official host keys from **the documentation of the exact service you use**.

### 4.2. File Permissions for `known_hosts` in the Builder

In the `fetch` stage, create `/root/.ssh` with `0700` permissions and copy the verified host key file:

```dockerfile
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts
RUN chmod 0644 /root/.ssh/known_hosts
```

If switching to a non-root `USER`, place `known_hosts` in the appropriate `HOME` or configure `UserKnownHostsFile` for the SSH client so the user can read it, and configure `uid/gid/mode` on the SSH socket accordingly.

## 5. Complete Example: Fetching a Private Dependency and Keeping Only the Needed Artifact

Suppose a team maintains a private repository `git@git.example.com:team/private-assets.git` containing an **approved-to-package** file `assets/schema.json`. In real use, replace the hostname, Git path, and ref with approved values. This lesson does not assume access to the example repo.

Build context directory:

```text
private-build-lab/
├── Dockerfile
└── known_hosts        # Holds public host key with verified fingerprint
```

Dockerfile contents:

```dockerfile
# syntax=docker/dockerfile:1

FROM alpine:3.22 AS fetch
RUN apk add --no-cache git openssh-client
WORKDIR /src
RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts
RUN chmod 0644 /root/.ssh/known_hosts

# Pin a specific ref to avoid shifting branch state.
ARG PRIVATE_REF
RUN --mount=type=ssh,id=default,required=true \
    test -n "$PRIVATE_REF" \
    && git clone git@git.example.com:team/private-assets.git /src/private-assets \
    && cd /src/private-assets \
    && git checkout --detach "$PRIVATE_REF" \
    && test -f assets/schema.json

# Final stage has NO git, openssh-client, or private keys.
FROM busybox:1.36 AS runtime
WORKDIR /app
COPY --from=fetch /src/private-assets/assets/schema.json ./schema.json
CMD ["cat", "/app/schema.json"]
```

Build:

```bash
# Use only an approved ref/tag/commit in an accessible repo
docker buildx build --ssh default \
  --build-arg PRIVATE_REF=v1.2.3 \
  --progress=plain --load \
  -t private-assets-demo:local .

docker run --rm private-assets-demo:local
```

`v1.2.3` is an illustrative tag and is not guaranteed to exist. For higher reproducibility, **prefer pinning a verified commit hash** (or immutable ref per organizational policy). Using `ARG PRIVATE_REF` is fine because a ref is not a secret; its value may appear in metadata and build logs. **Never pass private keys via `ARG`.**

Why is this pattern better than copying keys into the builder?

- The SSH mount is exposed to **only one `RUN` step** for cloning/checking out; other steps receive no agent connection.
- `known_hosts` authenticates the Git server; because it holds **public host keys**, it can be code-reviewed in source control.
- The final image contains only the **approved artifact**, without Git clients, `.git`, or the full private source tree.
- The Git repo and its objects can still reside in layers/caches of the **fetch stage** on the builder. Anyone with access to the builder/cache or intermediate artifacts can read them; do not assume private sources vanish from the entire build infrastructure.
- To keep secrets out of the image, **never copy** config files containing tokens, API keys, or credentials from the private repository to the final image. For runtime secrets, use Docker/Compose secrets or an authorized secret manager.

### 5.1. Difference Between Copying One Artifact and Bundling Private Source

Keeping a Git repository private **does not mean every file inside it is safe to include in an image**. Before `COPY --from=fetch`, confirm:

1. Does the application actually need the artifact at runtime, or only during build/testing?
2. Does the artifact contain sensitive data, private keys, tokens, environment configs, or distribution-restricted code?
3. Can it be replaced by a compiled/packaged artifact instead of shipping raw source or Git history?
4. Which registry will host the final image, who can pull it, and are access controls/logging/auditing in place?

In production environments, separate the **builder stage containing internal source** from a **minimal runtime stage**; usually copy only compiled binaries, built modules, static assets, or vetted packages into runtime.

### 5.2. Variant for Private Go Modules

A Go application consuming private modules over SSH may need `GOPRIVATE` configured and HTTPS Git URLs rewritten to SSH:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-alpine AS build
RUN apk add --no-cache git openssh-client
WORKDIR /src

RUN mkdir -p -m 0700 /root/.ssh
COPY known_hosts /root/.ssh/known_hosts

ENV GOPRIVATE=git.example.com/team/*
RUN git config --global url."git@git.example.com:".insteadOf \
    "https://git.example.com/"

COPY go.mod go.sum ./
RUN --mount=type=ssh,id=default,required=true \
    --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server
```

This is a **template snippet to adapt**, not a standalone project: it requires valid Go source, matching module paths, and pinned versions in `go.mod`/`go.sum`. Rewriting `https://git.example.com/` to `git@git.example.com:` depends on your actual Git server's URL conventions. If steps after `go mod download` ever fetch additional private dependencies (uncached or via other Git invocations), those steps must also receive an appropriate SSH mount.

For Go, `GOPRIVATE` configures how private modules are resolved, bypassing public proxies and checksum databases for matching patterns; however, it **does not provide SSH authentication itself**. Agent forwarding and Git SSH configuration are still required.

## 6. Usage in Docker Compose

For services with a `build` block, the Compose build specification supports an `ssh` list:

```yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      ssh:
        - default
      args:
        PRIVATE_REF: v1.2.3
    image: private-assets-demo:local
```

This example assumes the Dockerfile from section 5, a verified `known_hosts` file, and a host SSH agent. Run:

```bash
docker compose build app
docker compose run --rm app
```

`build.ssh` is a **build-time** configuration and does not grant the running service container access to the SSH agent. Do not add `~/.ssh` mounts or `SSH_AUTH_SOCK` under the service's `volumes` or `environment` just to "keep using SSH," unless an evaluated runtime requirement demands it.

In CI, Compose can similarly use a read-only agent identity; ensure the CI runner can reach the Docker daemon/builder and the Git server over DNS/network.

## 7. SSH Mounts, Secret Mounts, and Other Mechanisms

| Mechanism | Purpose | Notes |
| --- | --- | --- |
| `RUN --mount=type=ssh` | Provide SSH agent/socket for Git SSH in one `RUN` | Suits SSH identities, supports passphrase-protected keys |
| `RUN --mount=type=secret` | Provide temporary token or secret file to one `RUN` | Suits registry tokens, HTTP credentials, API keys; not SSH agent forwarding |
| `--build-arg` / Dockerfile `ARG` | Pass **non-sensitive** build parameters like ref or version | Values can leak via history, metadata, logs/provenance |
| Dockerfile `ENV` | Set environment variables saved in the image | Never use for keys/tokens |
| `COPY ~/.ssh/...` or putting keys in context | Bake key files into layers | **Not recommended**; high risk of key exposure in layers/caches/artifacts |
| Remote Git context or `ADD git@...` | Builder fetches source directly from Git | Auth may use **pre-flight** or Git-source auth; check docs for exact method |

For **remote Git build contexts** over HTTPS, BuildKit provides pre-flight secrets such as `GIT_AUTH_TOKEN` or `GIT_AUTH_HEADER`, which differ from `RUN --mount=type=ssh` pulling dependencies **inside the Dockerfile**. When using an SSH Git URL as a build context or `ADD` source, the builder may also accept SSH credentials via `--ssh` without going through a manually written `RUN` instruction.

Do not confuse `--secret` with `--ssh`: both avoid baking secrets directly into images, yet their **protocols, APIs, and authorization flows differ**. Pick the right mechanism for your dependency.

## 8. Security of SSH Agent Forwarding

SSH mounts are safer than `COPY`ing private keys into an image **when used properly**, but they do not make every build automatically safe.

### Boundaries to Protect

- **Untrusted Dockerfiles:** commands inside a `RUN` step with the socket can attempt to use the agent to authenticate against any server that key unlocks. Never expose agents to Dockerfiles from unreviewed pull requests, external sources, or unvetted dependency scripts.
- **Least privilege:** use **read-only** deploy keys scoped to the exact repository; avoid push/admin rights and issue dedicated pipeline identities rather than broad personal keys.
- **Step scoping:** attach `--mount=type=ssh` strictly to the `RUN` step fetching dependencies, not every build step; use `required=true` to fail fast.
- **Verify Git host keys:** maintain a reviewed `known_hosts` file; never disable `StrictHostKeyChecking` to silence errors.
- **Protect caches and outputs:** the SSH socket does not appear in the final image, yet **cloned Git files and command outputs** remain in builder layers/caches. Audit the final stage, BuildKit cache exporters, logs, and registry ACLs.
- **Never log credentials:** never run `env` to dump CI variables, never enable `set -x` in shell steps holding tokens, and never save keys or sensitive outputs as build artifacts.
- **Manage lifetimes:** CI should load identities only for the active build; clear agents and rotate/revoke keys upon suspicion; never pass agents into runtime containers.

An often-underestimated attack vector is **supply-chain dependency scripts**: while `RUN` holds agent access, hooks/scripts inside untrusted dependencies can exploit the socket. Fetch dependencies deliberately, pin commits, and avoid running untrusted scripts while an SSH mount is active.

### Auditing What Lands in the Final Image

After building (with a real repo and authorized outputs):

```bash
docker image inspect private-assets-demo:local
docker image history --no-trunc private-assets-demo:local
docker run --rm private-assets-demo:local
```

`image inspect` and `history` inspect metadata/history, **not absolute proof** that no sensitive bytes remain. For internal artifacts, scan files/layers, enforce registry ACLs, inspect SBOMs, and verify final stage contents. Avoid publishing full inspect outputs if they contain sensitive metadata.

## 9. Caching and Reproducibility with Private Dependencies

BuildKit caches prior `RUN` steps. **Private key contents or agent state do not normally invalidate caches**; the builder can treat the clone step as already satisfied and **skip contacting the Git server on the next build**.

Suppose a Dockerfile has:

```dockerfile
ARG PRIVATE_REF
RUN --mount=type=ssh,required=true \
    git clone git@git.example.com:team/private-assets.git /src/private-assets \
    && cd /src/private-assets \
    && git checkout --detach "$PRIVATE_REF"
```

Building with the **same** Dockerfile and `PRIVATE_REF` can hit cache even if a mutable branch/tag changed on the Git server. This makes mutable-ref builds hard to control:

1. **Pin dependencies** by immutable commit/digest where possible; avoid tracking moving branches like `main`.
2. Record ref, commit, toolchain version, and Git origin in release logs; `ARG PRIVATE_REF` makes the ref a tracked input to the step.
3. To **truly test** SSH connectivity/permissions again, run `docker buildx build --no-cache ...` or intentionally bust cache—never conclude "the key works" from a cached build.
4. Separate dependency fetching from the runtime image; pass only approved artifacts via `COPY --from`.
5. If a dependency or key is revoked, check whether builder/CI caches retain internal data and purge/govern caches per access policy.

Caches save time, yet **they are not secret vaults**. Never export builder caches holding private sources to public registries or unauthorized readers.

## 10. Common Errors and Diagnostics

| Error / symptom | Common cause | Investigation path |
| --- | --- | --- |
| `invalid flag --mount`, Dockerfile syntax unrecognized | Build is not using BuildKit / matching Dockerfile frontend | Use BuildKit/Buildx and `# syntax=docker/dockerfile:1`; check builder version |
| `SSH_AUTH_SOCK` empty, `ssh-add -l` shows no keys | Agent not running or identity not loaded | Check host/CI agent, load proper deploy key, retry |
| `required SSH mount ... not found` | Forgot `--ssh`, wrong ID, agent socket unreachable | Match `--ssh default` with `id=default`, test with `--no-cache` |
| `Permission denied (publickey)` | Agent has key but lacks repo access, wrong SSH user/URL, server rejected | Check identity, repo ACL, SSH host/user, deploy key scope; never print private key |
| `Host key verification failed` | Missing/stale `known_hosts` or server rotated host key | Verify host fingerprint against trusted source, update file with review |
| `ssh: Could not resolve hostname` | Builder DNS/network cannot reach Git server | Check DNS inside builder, proxy/VPN/network policies |
| `Connection timed out` / `Connection refused` | Firewall/SSH port, routing, proxy, VPN, service outage | Check connectivity from builder environment and Git host SSH port |
| `git: not found` / `ssh: not found` | Builder image lacks git/openssh-client | Install tools in **builder stage**, no need to keep in final image |
| `Permission denied` on socket mount with non-root `USER` | Mismatched socket UID/GID/mode | Adjust `uid`, `gid`, or run scoped fetch step as root |
| Build succeeds despite no agent supplied | Fetch step hit cache or `required=false` and command didn't really use SSH | Test forwarding with `--no-cache`, set `required=true` |
| Works locally, fails in CI | CI lacks SSH agent, different ref/ACL, builder driver, `known_hosts`, or network | Compare runner environment, secrets, and SSH build config |
| Runtime image contains unwanted source/private packages | Copied entire fetch stage or sensitive files to runtime | `COPY --from` only required artifacts, scan outputs and registry ACLs |
| Git tag updated yet output stays stale | Mutable tag, cache hit, unchanged build arg | Pin commit, record ref, control invalidation |

### Recommended Check Order

```mermaid
flowchart TD
    A["Build fails to fetch private repo"] --> B{"Does build-host agent hold identity?"}
    B -->|No| C["Start/load agent and check SSH_AUTH_SOCK"]
    B -->|Yes| D{"Are --ssh and RUN mount using same id?"}
    D -->|No| E["Fix --ssh / id, set required=true, test --no-cache"]
    D -->|Yes| F{"Host key error?"}
    F -->|Yes| G["Verify fingerprint and trusted known_hosts"]
    F -->|No| H{"Publickey error?"}
    H -->|Yes| I["Check repo permissions, user, and SSH identity"]
    H -->|No| J["Check DNS, port, VPN, Git URL, and Git client"]
```

**Never print private keys to debug.** If clearer BuildKit logs are needed, use `--progress=plain` without exposing tokens and never enable shell tracing on secret-bearing commands. Never replace host-key verification errors by disabling SSH verification.

## 11. CI/CD Adoption Checklist

1. **Trusted sources:** Dockerfiles and dependency fetch scripts must be reviewed; untrusted PRs must not automatically gain agents with internal repository access.
2. **Dedicated identities:** Use read-only deploy keys scoped to the exact repository; grant agents strictly for the needed job/scope.
3. **Trusted host keys:** Manage `known_hosts` in source/config with verified fingerprints and a server key rotation process.
4. **Valid builder:** Configure BuildKit/Buildx; verify `--ssh` ID matches `RUN --mount=type=ssh,id=...`.
5. **Stage separation:** Keep Git/SSH clients in the builder; ensure the final image holds no private keys, sockets, full repos, or unnecessary toolchains.
6. **Pinned dependencies:** Pin approved versions/commits and store needed provenance; avoid relying on mutable branches.
7. **Testing:** Verify without cache when needed, then run smoke/integration tests on the final image; check TLS, ports, UID/GID, and resource limits.
8. **Artifact protection:** Apply access policies to registries, builder caches, and build logs; scan images and govern internal data.
9. **No runtime credentials:** Docker Compose `build.ssh` is strictly for building; runtime secrets use separate mechanisms.
10. **Revocation readiness:** Maintain procedures to rotate/revoke keys and purge caches/artifacts holding private source if an incident occurs.

## 12. Hands-On Exercises and Questions

### 12.1. Lab Without Needing a Private Repository

1. Inspect your shell's SSH agent using `echo "$SSH_AUTH_SOCK"` and `ssh-add -l`. If authorized, use a minimal-privilege test identity already loaded.
2. Create `Dockerfile.ssh-check` from section 3.3 and build via `docker buildx build --no-cache --ssh default --progress=plain -f Dockerfile.ssh-check --load -t ssh-mount-check:local .`.
3. Omit `--ssh default` and rebuild with `--no-cache`. Explain why `required=true` catches missing agent setup before executing SSH commands.
4. If you have a **private Git repository you are authorized to access**, prepare a fingerprint-verified `known_hosts` and test the fetch Dockerfile in section 5 using an approved commit.
5. Compare the contents of the builder stage vs. runtime stage. Verify the final image holds only the needed artifact and no agent socket.
6. Remove the demo image on your machine with `docker image rm ssh-mount-check:local` once no containers reference it. Remove only the image created for the exercise.

### 12.2. Reasoning Questions

1. Why should you not run `COPY id_ed25519 /root/.ssh/id_ed25519` and delete it in a later `RUN`?
2. How do `--ssh default` in the build command and `RUN --mount=type=ssh,id=default` in the Dockerfile connect?
3. What benefit does `required=true` provide? Why does a cached build succeeding not prove the current agent has access?
4. Why is `known_hosts` needed even when the SSH agent already holds the right deploy key?
5. Does an SSH mount place the private key inside the final image? Why must builder caches and untrusted `RUN` code still be protected?
6. How do the causes and fixes differ between `Host key verification failed` and `Permission denied (publickey)`?
7. How does `GOPRIVATE` affect Go's handling of private modules, and why does it not replace SSH authentication?
8. When should you prefer `type=secret` over `type=ssh`? Why is `ARG PRIVATE_KEY=...` inappropriate?
9. Why can you not fetch dependencies from an unpinned `main` branch and claim the build is reproducible?
10. In Compose, does `build.ssh` grant running service containers access to the SSH agent?

## References

- [Dockerfile reference — RUN --mount=type=ssh](https://docs.docker.com/reference/dockerfile/#run---mounttypessh): syntax, `id`, `required`, `uid`, `gid`, `mode`, and agent forwarding examples.
- [Docker CLI — docker buildx build / --ssh](https://docs.docker.com/reference/cli/docker/buildx/build/#set-the-ssh-agent-socket-or-keys-to-expose-to-the-build---ssh): passing SSH agents/keys to builds.
- [Docker Docs — Build secrets, SSH mounts](https://docs.docker.com/build/building/secrets/#ssh-mounts): differences among SSH mounts, secret mounts, and Git authentication.
- [Docker Docs — Build secrets, Git authentication for remote contexts](https://docs.docker.com/build/building/secrets/#git-authentication-for-remote-contexts): pre-flight authentication for HTTPS remote Git contexts.
- [Docker Compose Build Specification — ssh](https://docs.docker.com/reference/compose-file/build/#ssh): `build.ssh` for services built with Compose.
- [Docker Docs — Using secrets with GitHub Actions](https://docs.docker.com/build/ci/github-actions/secrets/): patterns for private Go modules and SSH mounts in CI.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): why changing secrets does not automatically invalidate cache.
- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): separating tools/source in builders from runtime artifacts.
