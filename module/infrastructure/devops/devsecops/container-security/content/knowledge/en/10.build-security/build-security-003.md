# SSH Forwarding When Downloading Private Dependencies

## 1. Context and Objectives

In container build workflows, applications frequently need to download source code or libraries from GitHub Enterprise, GitLab, Bitbucket, or an internal Git server. These dependencies may live in private repositories; commands such as **go mod download**, **npm ci**, **pip install**, or **git clone** must authenticate before fetching. If SSH keys are placed into a Dockerfile using **COPY**, **ARG**, or **ENV**, the keys risk leaking into layers, image history, build cache, or CI/CD logs.

**Docker BuildKit SSH forwarding** allows a **RUN** instruction to temporarily use an SSH agent from the machine issuing the build command. BuildKit provides a socket so processes in that build step can ask the agent to perform authentication operations; the private key stays managed by the agent and never needs to be copied into the image filesystem. The socket exists only inside the **RUN** instruction granted the mount.

This lesson belongs to the **Build Security** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. It focuses on protecting credentials when fetching private dependencies, while connecting to the rest of the container security chain: controlling dependency sources, producing minimal images, securing caches/registries, generating SBOMs, and scanning for vulnerabilities prior to distribution.

After completing this lesson, you can:

1. Explain why SSH agent forwarding is appropriate when builds need access to private repositories.
2. Configure the SSH agent, authorized identities, and host verification keys for BuildKit.
3. Write a Dockerfile that enables SSH mounts only on the instruction that actually downloads dependencies.
4. Verify a successful build with a valid agent and intentional failure when the agent is missing.
5. Identify remaining risks: agent abuse during the mount, private data in build cache, spoofed host keys, and overly broad CI permissions.

## 2. How It Works

An SSH agent holds keys or coordinates signing operations with keys; for hardware-backed keys, signing can occur inside the security device. Docker CLI/Buildx forwards the connection to the agent through the BuildKit session. The **RUN --mount=type=ssh** instruction receives a temporary socket and uses the SSH client/Git to request authentication.

~~~mermaid
sequenceDiagram
    participant C as Build Issuer / CI
    participant A as ssh-agent
    participant B as BuildKit builder
    participant R as RUN in Dockerfile
    participant G as Private Git Server
    C->>B: docker buildx build --ssh default
    B->>R: Provide temporary SSH socket
    R->>G: SSH connect, verify host key
    G->>R: Request SSH authentication
    R->>B: Request agent signature over socket
    B->>A: Forward signing request
    A-->>B: Authentication signature
    B-->>R: Agent response
    R->>G: Complete auth and download dependencies
    Note over B,R: Socket exists only during RUN with SSH mount
~~~

Comparison of ways to pass credentials into a build:

| Approach | Characteristics | Assessment |
| --- | --- | --- |
| Copy private key via COPY | Key becomes part of the build layer; deleting in a later layer does not erase earlier layer history | Do not use |
| Pass key/token via ARG or ENV | May appear in image configuration, build history, or logs | Do not use for secrets |
| BuildKit secret mount | Provides a temporary secret file inside a single RUN instruction, suited for HTTPS tokens | Recommended when tools require tokens |
| BuildKit SSH mount | Provides a temporary SSH agent socket to Git/SSH clients | Recommended for SSH access |

**Important distinction:** SSH mounts protect *key transmission*, not automatically everything produced by the download command. Private source code, downloaded modules, temporary files, and build outputs can still be written into layers or caches if the build command produces them. Multi-stage builds help control what enters the final image, but access to the build cache must still be protected.

## 3. Prerequisites Before Implementation

The main example uses a Go application depending on a private module at **github.com/ORG/private-lib**. Replace **ORG**, repository name, binary path, and versions with real values from your environment.

Requirements:

- Docker with BuildKit/Buildx support; verify using **docker buildx version** and **docker buildx ls**.
- An SSH client and SSH agent on the build-issuing machine or CI runner.
- An SSH key with read access to the dependency repository; prefer a *read-only deploy key* scoped strictly to the repository.
- Git server and host key verified via a trusted channel.
- A Go application with version-controlled **go.mod**, **go.sum**, and source code at **./cmd/app** (adjust for your application).

The terminal commands below use Bash on Linux/macOS or a compatible shell on CI runners. The Dockerfile runs on Linux inside the builder. On Windows, you need to start the OpenSSH Authentication Agent service or an equivalent agent and check how the Docker CLI receives **SSH_AUTH_SOCK**; do not assume Bash commands will run verbatim in PowerShell.

### 3.1. Starting and Loading Keys into the Agent

~~~bash
# Only run the start command if no agent is already available.
eval "$(ssh-agent -s)"

# Load the key granted read access to the private repository.
ssh-add "$HOME/.ssh/id_ed25519"

# Check loaded identities (displays fingerprints, does not print the private key).
ssh-add -l

# Test access according to GitHub's SSH mechanism.
ssh -T git@github.com
~~~

With GitHub, testing **ssh -T** typically prints an authentication success message yet exits with code **1** because the service does not provide an interactive shell. Read the message and also run **git ls-remote** against an authorized repository to truly verify access:

~~~bash
git ls-remote git@github.com:ORG/private-lib.git HEAD
~~~

If an SSH agent is already provided by your organization, reuse the existing agent; avoid spawning unnecessary agents. Never print private key contents to the screen, logs, Docker context files, or build variables.

### 3.2. Verifying Host Keys to Prevent Connecting to Spoofed Servers

The SSH client inside the build container needs to know the Git server's public key. Simply running **ssh-keyscan** and immediately trusting the result is not secure enough: an adversary in the middle could return a fake key on first fetch. The proper workflow is to fetch the key, compare its fingerprint against trusted documentation/channels published by the provider or Git administrators, and then save the verified key.

~~~bash
mkdir -p build-ssh

# Collect public host key; THIS STEP DOES NOT VERIFY AUTHENTICITY.
ssh-keyscan -t ed25519 github.com > build-ssh/known_hosts

# Display fingerprint to compare against an independent trusted source.
ssh-keygen -lf build-ssh/known_hosts -E sha256
~~~

Once the fingerprint matches, **build-ssh/known_hosts** can be managed in Git as a reviewed public configuration file. If your company uses an internal Git server, replace the hostname and fingerprint retrieval method with your company's official procedure. When a server rotates its host key legitimately, update the pinned file through review; never disable host key checking just to make a build "work."

**known_hosts is not a private key.** It contains public host keys used to identify servers. Distinguish it from **id_ed25519** or other private key files: never copy private keys into the build context.

## 4. Complete Example: Private Go Module over SSH

Suppose the application's **go.mod** declares a dependency on **github.com/ORG/private-lib**, and Go tooling downloads dependencies during the build. Git defaults to HTTPS URLs for GitHub; we need to configure Git inside the builder to use SSH for this organization.

### 4.1. Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.24-alpine AS build

# Tools required for Go to fetch modules using Git over SSH.
RUN apk add --no-cache git openssh-client ca-certificates

WORKDIR /src

# Include only verified host keys in the builder.
COPY build-ssh/known_hosts /etc/ssh/ssh_known_hosts

# Bypass public Go proxy/checksum database for private modules under ORG.
ENV GOPRIVATE=github.com/ORG/*

# Instruct Git to use SSH when Go accesses github.com via HTTPS URLs.
RUN git config --global url."ssh://git@github.com/".insteadOf "https://github.com/"

# Separate dependency manifests to leverage cache when source code changes.
COPY go.mod go.sum ./

# Only the dependency download step is granted agent access.
# required=true causes the build to fail clearly when SSH forwarding is missing.
RUN --mount=type=ssh,id=default,required=true \
    go mod download

# After dependencies are downloaded, subsequent steps do not need the SSH socket.
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/app

# The runtime image receives only the binary; no SSH config, Git, or Go cache.
FROM gcr.io/distroless/static-debian12:nonroot

COPY --from=build /out/app /app
USER nonroot:nonroot
ENTRYPOINT ["/app"]
~~~

Explanation of key points:

- **syntax=docker/dockerfile:1** selects the Dockerfile frontend supporting BuildKit's SSH mount syntax.
- **RUN --mount=type=ssh,id=default,required=true** creates a temporary socket strictly for the dependency download step. **id=default** must match the SSH forwarding name in the build command.
- **GOPRIVATE** tells Go which module scope should bypass the public proxy and public checksum database. Therefore, you must control the Git source, versions, **go.sum**, and organizational access policies. **GOPRIVATE** does not itself perform SSH authentication.
- The **insteadOf** setting rewrites HTTPS Git URLs to SSH when Git fetches dependencies. Without this, the build may still try HTTPS and prompt for a username/password even when an agent is forwarded.
- The final stage is a minimal image running as a non-root user. Git configuration and downloaded dependencies in the **build** stage are not automatically copied into the final stage.

**Scope note:** The Git configuration above rewrites all GitHub HTTPS URLs to SSH in the build stage. If the application also fetches public dependencies over HTTPS, you can narrow the rewrite to match how your organization manages repositories, or configure a dedicated host alias / Git setting to avoid requiring an SSH key for public repos.

To prevent Docker from accidentally sending private keys, environment files, or Git metadata into the build context, configure **.dockerignore** appropriately. Example:

~~~dockerignore
.git
.env
.env.*
**/id_rsa
**/id_ed25519
**/*.pem
~~~

This is an additional defensive layer; it does not substitute for keeping secrets outside the build context. If a project needs public PEM files or test fixtures, adjust the rules after review. **build-ssh/known_hosts** must remain in the context so the Dockerfile can COPY it.

### 4.2. Building with a Forwarded SSH Agent

~~~bash
# Confirm SSH agent and keys are available before building.
test -n "$SSH_AUTH_SOCK"
ssh-add -l

# Buildx enables SSH forwarding from the active agent.
docker buildx build \
  --ssh default \
  --progress=plain \
  --load \
  -t private-go-demo:local \
  .
~~~

**--ssh default** passes agent access over the build session rather than passing key contents as a Dockerfile ARG. **--load** loads the single-platform image into the local Docker image store for inspection; if your organization uses a different builder/registry, adjust the output flag to fit the pipeline. Ensure the machine issuing the build can actually access the agent: with remote builders, BuildKit forwards through the builder/build client connection, yet authentication still depends on the agent and client setup.

**Do not use** practices like the following:

~~~dockerfile
# WRONG: the private key can persist in layers/cache.
COPY id_ed25519 /root/.ssh/id_ed25519

# WRONG: build ARG is not a secure channel for secrets.
ARG SSH_PRIVATE_KEY

# WRONG: skips host key checking, accepting spoofed servers.
RUN ssh -o StrictHostKeyChecking=no git@github.com
~~~

Deleting the key in a later **RUN** does not remove data already written in an earlier layer. Likewise, **docker history** is not a method for proving all secrets have been eliminated.

## 5. Practical Variants for Git, npm, and Python

Not every project uses Go. The principle stays the same: the SSH client inside **RUN** needs a trusted host key, and only that command receives the SSH mount.

**Git clone from a private repository:**

~~~dockerfile
RUN --mount=type=ssh,required=true \
    git clone --depth 1 git@github.com:ORG/private-tools.git /tmp/private-tools
~~~

If fetching from the default branch, results can change over time. For supply chains requiring reproducibility, pin a reviewed commit and verify signatures/provenance when governed by policy. Do not keep private source code in the final image unless required at runtime.

**npm with Git-over-SSH dependencies:**

~~~dockerfile
# Assumes package-lock.json locks git+ssh dependencies.
COPY package.json package-lock.json ./
RUN --mount=type=ssh,required=true npm ci
~~~

Some packages run **install/postinstall scripts** during **npm ci**. While the SSH mount is open, these scripts can also access the agent. Grant the agent only to evaluated dependencies and scripts; consider **npm ci --ignore-scripts** if supported by the project, then run strictly necessary scripts after the mount ends. Do not blindly enable **--ignore-scripts** if the application requires native bindings or legitimate setup steps.

**pip with Git dependencies:**

~~~dockerfile
RUN --mount=type=ssh,required=true \
    pip install --no-cache-dir \
    "git+ssh://git@github.com/ORG/private-pkg.git@COMMIT_SHA"
~~~

**COMMIT_SHA** is a vetted commit, not a secret name. Configure `known_hosts` and install Git/OpenSSH client before this instruction. For Python, pin versions and use organization-approved hashes/sources whenever feasible.

**Multiple Git hosts or multiple agents:** Docker supports SSH mounts with distinct **id**s; the name declared in the Dockerfile must match the name passed to Buildx.

~~~dockerfile
RUN --mount=type=ssh,id=gitlab,required=true \
    git ls-remote git@gitlab.example.com:team/lib.git HEAD
~~~

~~~bash
docker buildx build --ssh "gitlab=$SSH_AUTH_SOCK" -t my-image:local --load .
~~~

In this example, **known_hosts** must also include the verified host key for **gitlab.example.com**. The agent must hold a key authorized by GitLab.

## 6. Usage in Docker Compose and CI/CD

### 6.1. Docker Compose

Declare SSH forwarding for a service with **build**:

~~~yaml
services:
  app:
    build:
      context: .
      dockerfile: Dockerfile
      ssh:
        - default
~~~

Once the SSH agent is active on the machine running Compose:

~~~bash
docker compose build app
~~~

The **build.ssh** field applies to *building*; it does not grant an SSH socket to the container at runtime. If a production program requires SSH connectivity, design a separate runtime mechanism governed by workload security policies.

### 6.2. Sample CI/CD Workflow

A Linux runner can retrieve a deploy key from the CI platform's secret manager, load it into an ephemeral agent, and invoke Buildx. Shell pseudocode for the build step:

~~~bash
# PRIVATE_DEPLOY_KEY must come from the CI secret manager with secret masking;
# never store this key in Git, Dockerfiles, or build contexts.
set +x
eval "$(ssh-agent -s)"
printf '%s\n' "$PRIVATE_DEPLOY_KEY" | ssh-add -

# Check identities without printing key contents.
ssh-add -l

# Build using the runner-managed agent socket.
docker buildx build \
  --ssh default \
  --progress=plain \
  --load \
  -t private-go-demo:ci \
  .
~~~

In some CI systems, each step runs a fresh shell: ensure **SSH_AUTH_SOCK** is properly passed between the agent-startup step and the build step, or put both in the same step. If the runner uses a passphrase-protected key, use a compatible agent/secret manager mechanism; never pass passphrases in Docker build arguments.

Implementation rules:

1. Use dedicated keys for CI, ideally read-only deploy keys scoped to the exact repository.
2. Limit permissions and lifetimes of runners/agents; revoke keys if exposed or no longer needed.
3. Grant agent access only to jobs on trusted branches, commits, and workflows. Avoid providing the agent to unreviewed pull requests.
4. Never enable shell tracing (**set -x**) in steps loading secrets; restrict access to logs and cache.
5. Push images to the registry only after completing dependency checks, vulnerability scans, SBOM generation, and organizational build policy gates.

## 7. Positive and Negative Verification

Test against a sample project with a valid private repository. If no private dependency exists yet, create or designate a test repository and read-only key before verifying the authentication flow; a test hitting only public Git will not prove SSH forwarding works properly.

| Check | How to run | Expected result |
| --- | --- | --- |
| Agent has key | **ssh-add -l** | Displays the fingerprint of at least one authorized key |
| Repository access | **git ls-remote git@github.com:ORG/private-lib.git HEAD** | Returns the HEAD commit without prompting for a Git password |
| Positive build | **docker buildx build --ssh default ...** | The **go mod download** step fetches the private module and the image builds |
| Missing forwarding build | Rebuild with **--no-cache**, omitting **--ssh** | Fails at the **RUN** command with **required=true** |
| Invalid host key | Use a test environment with a host key mismatching the pinned one | SSH rejects the connection rather than silently skipping |
| Final image | Inspect **docker image history**, **docker image inspect**, scan image filesystem | No private keys or SSH agent sockets; only required runtime components |

Negative test example without forwarding:

~~~bash
# Omit --ssh; --no-cache prevents cached results from masking the test.
docker buildx build \
  --no-cache \
  --progress=plain \
  --load \
  -t private-go-demo:no-ssh \
  .
~~~

Upon reaching **RUN --mount=type=ssh,required=true**, BuildKit must report missing SSH forwarding/valid SSH source. If an error occurs before that step (networking, base image, missing go.sum, etc.), fix the environment issue before drawing test conclusions.

Inspecting the final image:

~~~bash
docker image history --no-trunc private-go-demo:local
docker image inspect private-go-demo:local
~~~

You can use image scanning tools or export the filesystem into an **isolated inspection environment** to search for paths such as **.ssh/**, private key filenames, tokens, and unintended repositories. **Finding no secrets in history/inspect** is only a supporting signal; combine it with Dockerfile review, final filesystem checks, cache review, and pipeline logs. With the distroless image in the example, you cannot assume **/bin/sh** exists to run inspection commands inside the container.

For production pipelines, add unit/integration tests, vulnerability scans, SBOM analysis, and registry policy checks. SSH forwarding addresses one point in the container security lifecycle.

## 8. Common Issues and Remediation

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| **ssh agent requested but not provided** or missing SSH mount error | **--ssh** not passed; agent not running; socket unavailable | Run **ssh-add -l**, check **SSH_AUTH_SOCK**, add **--ssh default**, match **id** |
| **Permission denied (publickey)** | Agent lacks the right key or repository lacks permission | Check fingerprint, deploy key, repo read permission; test **git ls-remote** outside Docker |
| **Host key verification failed** | Missing known_hosts, wrong hostname, or server rotated key | Obtain fingerprint via trusted channel; update pinned file after verification |
| **terminal prompts disabled**, HTTPS username/password error | Git/Go still using HTTPS | Check **insteadOf** rewrite, dependency URLs, and **GOPRIVATE** scope |
| Works locally but fails in CI | CI step doesn't inherit **SSH_AUTH_SOCK**, secret branch-restricted, different runner privileges | Keep agent and build in the same step or propagate socket properly; check CI policies |
| Build uses stale result when permissions/dependencies change | BuildKit reuses cache; changing SSH keys does not automatically invalidate cache | Pin versions/commits, update lockfiles, try **--no-cache** while investigating |
| SSH authenticates yet dependency download still fails | Wrong module/repo name, missing tag, repo needs additional rights | Check path, version, **go.mod/go.sum**, Git server ACLs |
| Build command hangs or prompts for input | Key needs passphrase not loaded in agent; host key awaits interactive confirmation | Load key into agent beforehand; use verified known_hosts; avoid interactive prompts in builds |

If more logs are needed, use **--progress=plain** and enable Git/SSH verbosity in a controlled manner; do not use debug mode to print private keys, tokens, secret variables, or the runner's full environment to CI logs.

## 9. Risk Analysis: What Does SSH Mount Solve?

**Risk 1 — Agent abuse while mounted.** Processes running inside the same **RUN** instruction can connect to the socket and ask the agent to authenticate against other servers if the key allows it. Therefore, never run untrusted scripts, unvetted package postinstall hooks, or code from unverified pull requests while the mount is active. Separate the SSH download step from build/install steps capable of running scripts, scope keys per repository, and consider agents supporting confirmation policies or destination restrictions if your infrastructure provides them.

**Risk 2 — Private content in cache.** Downloaded files can enter builder layers, remote caches, or artifacts even when the key itself is never copied. Restrict cache access permissions, define retention/deletion policies, and never export caches containing private content to lower-trust environments. Separate the builder stage from the runtime image and COPY only required artifacts.

**Risk 3 — Spoofed servers.** Do not use **StrictHostKeyChecking=no** or **UserKnownHostsFile=/dev/null** as a "quick fix." Pin host keys verified against a trusted source and establish a rotation update procedure.

**Risk 4 — Tampered dependencies.** SSH proves Git access rights, not that the code inside is safe. Pin versions/commits, review dependency updates, maintain lockfiles, generate SBOMs for built artifacts, and perform vulnerability/policy scans before pushing images to a registry.

**Risk 5 — Overly broad CI privileges.** Use read-only keys, separate keys across project groups, restrict which jobs can access secrets, and monitor Git server access logs. An agent holding many broad keys increases blast radius if a **RUN** step is compromised.

## 10. Hands-On Exercise with Completion Criteria

**Scenario:** Your team has a Go application using **github.com/ORG/private-lib**. In CI, the image is currently built by copying an SSH key into the Docker context. Migrate it to BuildKit SSH forwarding.

**Step 1 — Preparation:** Create or use a read-only deploy key for a test repository; load it into the agent. Verify **git ls-remote** has real access.

**Step 2 — Pin Git server identity:** Collect the host key, verify its fingerprint against official sources, and place the verified key in **build-ssh/known_hosts**.

**Step 3 — Update the sample Dockerfile:** Remove copying the private key; add the Dockerfile frontend directive, Git/OpenSSH client, known_hosts, **GOPRIVATE**, Git URL rewrite, and **RUN --mount=type=ssh,required=true** on the **go mod download** step. Keep the runtime stage minimal.

**Step 4 — Test run:** Build with **--ssh default** and confirm module download succeeds. Then build with **--no-cache** without passing **--ssh** and verify the build fails at the protected step.

**Step 5 — Evaluate artifacts:** Review layers and final filesystem to ensure private keys, sockets, and builder configs are absent from the final image. Check who can view caches, logs, and images; document whether private dependencies need to be present in the artifact.

**Acceptance criteria:** (a) build fetches private dependencies using the SSH agent; (b) build without SSH forwarding is rejected; (c) host key is verified; (d) private keys are never copied into Dockerfile/context/image; (e) commands not requiring SSH do not receive an SSH mount; (f) evidence exists of cache, CI permission, and final image reviews.

**Self-check questions:**

1. Why does **RUN rm /root/.ssh/id_ed25519** in a later layer not fix **COPY**ing the key in an earlier layer?
2. When **go mod download** connects via HTTPS despite **--ssh default**, which settings should be checked?
3. Why cannot **ssh-keyscan** alone prove a Git server is genuine?
4. During **npm ci**, what risk can a postinstall script pose if the SSH mount remains enabled?
5. When the final image contains no SSH key, why must access to the build cache still be restricted?

## 11. Takeaways

- Forward the SSH agent using **docker buildx build --ssh ...** and mount the socket solely on the **RUN --mount=type=ssh,required=true** step that genuinely needs authentication.
- Verify host keys from trusted sources; **known_hosts** is server-identification config, not a private key.
- Avoid putting secrets into **COPY**, **ARG**, **ENV**, command lines containing secret literals, or build logs.
- Restrict deploy key/agent privileges, code sources, and scripts executed while mounted, and govern caches as resources that may hold private data.
- Combine multi-stage builds, dependency pinning, SBOMs, image scanning, registry permissions, and runtime policies to secure the entire container lifecycle.
