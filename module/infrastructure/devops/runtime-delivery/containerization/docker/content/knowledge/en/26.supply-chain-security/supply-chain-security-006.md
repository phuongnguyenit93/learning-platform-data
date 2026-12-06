# Protecting Source Code, Dependencies, and Build Runners

A Docker image can pass functional tests, have zero known CVEs, and still be dangerous: the Dockerfile was modified by a compromised account; a same-named dependency published by someone else was downloaded into the build; or a CI runner holding registry write tokens was exploited by an untrusted pull request. **Software supply chain security** is the protection of the path from **source code and dependencies** through **build systems** to **published and deployed artifacts**, accompanied by sufficient evidence for tracing and verification.

In module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, you have studied Docker Engine, images, Dockerfiles, BuildKit, Compose, and runtimes. This lesson in the **Supply Chain Security** chapter focuses on **three assets that must be protected before a container can ever run**: (1) source code and build definitions, (2) direct/transitive dependencies and download sources, and (3) machines/runners/builders executing builds. Image signing, vulnerability scanning, and SBOM generation are vital supporting layers, yet they cannot compensate for a compromised builder or unapproved source code.

**After this lesson, you will be able to:** threat-model a Docker build pipeline; choose policies protecting repositories and CI workflows; use digests/lockfiles/checksums/registries properly; prevent secret leaks in Dockerfiles/BuildKit and build contexts; isolate runners/BuildKit caches by trust level; state requirements for generating and verifying SBOMs/provenance/signatures; respond to dependency or build-machine compromise incidents; and practice checks requiring neither host privileges nor production registries.

**Scope:** Linux containers with Docker Engine, BuildKit/Buildx, and a CI platform like GitHub Actions as an example. Principles apply equally to GitLab CI/Jenkins or other systems, though syntax, token scopes, runner isolation, and attestation support vary by provider/version. Image versions in this lesson are illustrative examples subject to support schedules; never treat an example tag as a safety certification.

> **Principle:** Supply chain security is a **continuous chain of controls**. Looking only at the final image or running a single `scan` tool does not verify who modified the source, which dependencies were downloaded, whether the build runner protected secrets, or whether the final artifact actually came from the approved commit.

## 1. Pipeline diagram and trust boundaries

```mermaid
flowchart LR
    DEV["Developer / commit"] --> SCM["SCM repository<br/>branch / PR / review"]
    SCM --> CI["CI workflow + runner"]
    DEPS["Registries / package indexes<br/>base images / tooling"] --> CI
    CI --> BUILD["BuildKit builder<br/>Dockerfile + context"]
    SECRETS["Secret manager / OIDC<br/>short-lived credentials"] --> CI
    CI --> BUILD
    BUILD --> ART["Image digest + SBOM<br/>provenance / signature"]
    ART --> REG["Artifact registry"]
    REG --> DEPLOY["Deployment / runtime"]
    POLICY["Policy / identity / audit"] -.-> SCM
    POLICY -.-> CI
    POLICY -.-> REG
    POLICY -.-> DEPLOY
```

### Three overarching questions

1. **Is the source code trustworthy?** Who can modify Dockerfiles, workflows, manifests/lockfiles, submodules, build scripts, and release configs? Is the approved commit the exact commit being built?
2. **Which dependencies are actually used?** Do base images, direct/indirect libraries, OS packages, compilers, plugins, and GitHub Actions have clear origins, locked/verified integrity, and active maintenance?
3. **Who controls the build machine?** Can the runner/builder read secrets, invoke the Docker daemon, write to registries, access caches/artifacts, or inherit directories left behind by untrusted jobs?

If an attacker modifies a branch before the build, **an image signature can still sign a malicious artifact**. If secrets are given to a runner executing untrusted pull request code, a single build step running arbitrary code can leak tokens even if the final image scans clean.

## 2. Asset classification and attack paths

| Asset | Examples | What attackers want | Typical controls |
| --- | --- | --- | --- |
| Source code and Dockerfile | `src/`, `Dockerfile`, `compose.yaml` | Inject backdoors, swap entrypoint, or fetch external scripts | Branch protection, PR review, CODEOWNERS, auditing |
| CI workflows and scripts | `.github/workflows/*.yml`, `ci/*.sh` | Steal tokens/secrets, bypass test gates | Authorized reviews, workflow policies, pin actions |
| Dependency manifests | `package.json`, `requirements.txt`, `go.mod` | Add counterfeit packages, change registry/URL | Allowlists, reviews, lockfiles, and hashes |
| Transitive dependencies | Packages pulled via other dependencies | Execute malicious code via install hooks | Lockfiles, auditing, provenance, source governance |
| Base image / build toolchain | `FROM`, compilers, package managers | Inject modified binaries/tools or drift tags | Digest pinning, trust policies, controlled updates |
| Build context | `COPY . .`, remote Git contexts | Pull in secrets, SSH keys, unwanted artifacts | `.dockerignore`, minimal context, file checks |
| Build secrets | PATs, registry tokens, SSH keys, OIDC credentials | Leak via logs/layers/history/provenance | BuildKit secret/SSH mounts, least privilege |
| Builder/CI runner | VMs, Docker socket, BuildKit daemon | Maintain persistence, read other jobs' secrets | Ephemeral/isolated, patched, no uncontrolled sharing |
| Cache/artifact stores | Registry caches, CI caches, build outputs | Cache poisoning, swapping trusted job outputs | Cache trust separation, write/read policies |
| Image and release evidence | Digests, SBOMs, provenance, signatures | Swap images post-build or forge builder identity | Identity signing, attestation and policy verification |

**Threat models must distinguish “executed code” from “copied files”.** A package install script, `RUN curl ... | sh`, or CI shell step can **execute immediately on the build runner** before the image is ever deployed. Conversely, a sensitive file copied into a layer can leak when pushing images/exporting caches even if it is never executed.

## 3. Source code and build definitions: who has change rights?

The build path reads more than `src/`. The following files are also **code capable of controlling the build**:

- `Dockerfile`, multi-stage Dockerfiles, or files containing `ONBUILD` instructions.
- `.dockerignore` and build context selections; changing them can pull secrets into the context.
- CI workflows, composite actions, reusable workflows, `Makefile`s, and scripts run by `RUN`/CI.
- Package manifests/lockfiles and lifecycle scripts such as npm `preinstall`, `postinstall`.
- Git submodules, Git LFS, generated code, git hooks (if actively executed by pipeline), compiler plugins, code generators.
- IaC, release/publish scripts, signing configurations, and admission policies.

### 3.1. Protecting repositories and release branches

Set policies matching risk level:

1. Enable MFA/strong authentication for users with write and admin access; restrict who can alter protected branches, rulesets, and CI secrets.
2. Require pull request reviews, status checks, and block arbitrary force-pushes/bypasses on protected release branches/tags.
3. Enforce **CODEOWNERS** or accountable approvals for `Dockerfile`, dependency manifests, lockfiles, workflow scripts, and pipeline/release policies.
4. Separate **change author** from **approver** on critical release paths; avoid self-approval without explicit policy.
5. Manage service accounts, PATs, deploy keys, and GitHub Apps with least privilege, setting expiration/rotation where available.
6. Enable secret scanning, dependency updates, and audit events; retain evidence of who merged, who changed policies, and which workflow built.
7. Protect tags/releases by policy; permit publishing only from **approved commits/branches**.

**Signed commits or signed tags only prove an identity/key signed content**—they do not prove the signer thoroughly reviewed the code or that the key was uncompromised. **Protected branches/reviews do not eliminate dependency or builder risks**; defense in depth is required.

### 3.2. Lock down the exact commit being built

A branch named `main` or a tag `v1.0` can change targets over time/policy. In CI, record the **full commit SHA** of the checked-out source and bind release evidence to that commit.

```bash
# Inside a cloned/trusted Git repository:
git rev-parse --verify HEAD
git status --short
git log -1 --format='%H %cs %an %s'
```

These are read-only operations. Output from `git status --short` indicates modified/untracked files in the workspace; it **does not by itself prove compromise**, yet building artifacts from a dirty workspace requires explanation. `git log` shows Git metadata, which is insufficient alone to prove the pipeline used the exact source commit and dependencies.

For traceability, record simultaneously **repository identity + commit SHA + workflow revision + builder identity + artifact digest**. Recording only `image:latest` or “built from main” leaves no stable artifact identifier to compare.

### 3.3. PRs from forks are untrusted input

A pull request can modify Dockerfiles, scripts, tests, and lockfiles to execute code in CI. With `pull_request_target` (or similar mechanisms running in the base branch's security context), checking out and running **untrusted PR code** alongside write-privileged tokens/secrets is a severe risk pattern.

Principles:

- Run untrusted PR checks on **isolated runners/VMs** with read-only tokens and no registry/signing/deploy secrets.
- Separate **untrusted build/test** from **trusted publish** (after merge into a protected branch, with attestations/approvals).
- Never run fork PR code on **long-lived self-hosted runners** with internal network access or secrets.
- Never interpret issue/PR body inputs as shell code; validate/quote inputs and avoid expression injection.
- If a privileged workflow only needs to label/comment on a PR, **never check out and run PR scripts** inside that privileged job.

Consult guidance for your specific CI platform; event/fork/token handling varies across providers, repository settings, and organizational policies.

## 4. Build context: pass only required files to the builder

With:

```bash
docker buildx build -f Dockerfile .
```

the trailing `.` is the **local build context**. With a local filesystem context, BuildKit treats files allowed by ignore rules as inputs available to instructions like `COPY` and `ADD`, as well as bind mounts in `RUN` under certain conditions. Remote builders can receive files over the network, so **never put private keys, Git credentials, cloud configs, or database dumps into the context**.

### 4.1. Use `.dockerignore` as an error-reduction barrier

```dockerignore
.git
.env
.env.*
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.aws
**/.ssh
node_modules
.venv
__pycache__
dist
build
test-results
coverage
*.log
```

Adjust this example list per project. `.dockerignore` applies **to the build context**; it does not remove files from Git history, runner workspaces, build logs, or previously exported caches. Negation rules `!` can re-include ignored files; with Dockerfile-specific ignore files, precedence rules may differ from root `.dockerignore`.

### 4.2. `COPY . .` is a security decision

```dockerfile
# Broad and likely to pull unintended files into the image:
COPY . /app

# Prefer copying only exact required artifacts:
COPY app.py /app/app.py
COPY static/ /app/static/
```

If `COPY . .` is unavoidable, require reviewing `.dockerignore` and context scope; inspect outputs/layers to prevent leaking secrets or developer-machine artifacts. Note that **a secret placed in one layer and deleted via `RUN rm` in a later layer can still exist in the earlier layer**; you must rebuild from a clean source, revoke tokens, and replace artifacts.

### 4.3. Remote Git contexts and mutable refs

```bash
# ILLUSTRATIVE URL: do not run without verifying trusted repository/commit.
# A branch ref can point to different commits over time:
docker buildx build 'https://github.com/ORG/REPO.git?branch=main'

# On versions supporting Git URL queries, add checksum/commit to
# reject the build if the ref does not match the expected commit:
docker buildx build \
  'https://github.com/ORG/REPO.git?ref=refs/heads/main&checksum=EXPECTED_COMMIT'
```

`ORG`, `REPO`, and `EXPECTED_COMMIT` are placeholders—**not ready-to-run commands**. Docker Buildx/Dockerfile frontend must support URL queries; verify exact syntax and minimum versions in Docker Docs. The goal is binding the selected Git source to a reviewed commit rather than silently accepting a drifting branch ref.

**Specifically:** when using remote tarball/URL contexts, the builder itself may fetch the URL contents. Assess **where the builder runs, TLS, URL origin, checksums/signatures, redirects, and network egress**, rather than assuming downloads happen on the laptop running the CLI.

## 5. Inspect and pin dependencies at every layer

A Docker build contains **multiple dependency layers**:

```text
App source
  ├── Language packages (direct + transitive)
  ├── Build scripts/code generators
  ├── OS packages (apk/apt/dnf)
  ├── Base image (OS, runtime, libc, CA bundle)
  ├── Dockerfile frontend / builder toolchain
  ├── CI actions/plugins
  └── Downloaded artifacts (curl, git clone, release tarballs)
```

**A project lockfile is insufficient** if the Dockerfile still uses `FROM something:latest`, `curl .../install.sh | sh`, or downloads executables from arbitrary URLs.

### 5.1. Common dependency attacks

| Attack/incident type | Signs | Defense |
| --- | --- | --- |
| **Typosquatting** | Package name closely resembles a real package | Review names/maintainers/namespaces, allowlists |
| **Dependency confusion** | Internal package name collides with public package; resolver picks wrong registry | Proper namespace scoping/private index pinning, registry policy |
| **Account/maintainer compromise** | New version contains malicious code despite legitimate package name | Lock/version review, provenance, anomaly detection |
| **Transitive dependency drift** | Sub-dependency updated without control | Lockfiles and frozen/CI install modes |
| **Tag mutation** | Base image tag points to a new digest | Digest pinning, scheduled monitoring/updates |
| **Install scripts** | `preinstall`/`postinstall` runs code during package install | Review scripts, sandbox runners, install flags where supported |
| **Unverified remote script** | `curl URL \| sh` | Never pipe network bytes into a shell; verify source/hash/signature |
| **EOL/abandoned dependency** | No longer receives patches/security fixes | Inventory, EOL policy, and replacement plan |

A dependency **having a checksum** does not mean it is **trustworthy**. A checksum confirms received bytes match an expected value; if the lockfile/checksum itself was modified by an attacker and merged, you are verifying **the exact malicious bytes**. Therefore, protect the source **of the expected value**.

### 5.2. Version pinning, digest pinning, checksums, and signatures

| Method | What it fixes | What it does not prove |
| --- | --- | --- |
| Semantic version/range | Version range allowed by resolver | Does not guarantee immutable bytes or prevent account compromise |
| Lockfile | Dependency graph and download/verification info per ecosystem | Does not prove packages are benign |
| SHA256 checksum | Received artifact bytes match expected value | Who produced the bytes, or whether vulnerabilities exist |
| Docker `image@sha256:...` | Referenced image manifest or index digest | Image is safe, reviewed, or matches platform |
| Signature with identity policy | Artifact bound to policy-trusted signer/issuer/key | Source/build process is benign if signer was compromised |
| Provenance attestation | Source/builder/materials details per schema | Truthfulness without verifying identity/builder/trust |
| SBOM | Component list within scanner scope | Does not guarantee all stages covered or zero backdoors |

### 5.3. From tags to digests

```dockerfile
# Tag can be updated to point to another image:
FROM python:3.13-alpine

# Digest-pinning syntax (PLACEHOLDER: replace with verified digest from registry):
# FROM python:3.13-alpine@sha256:<VALID_64_HEX_DIGEST>
```

Digest pinning prevents builds from silently pulling a different image when tags move. Yet **pinning an old digest forever misses security patches**. Maintain an update policy: bots open PRs updating digests, scans/tests run, reviewers approve, and new artifacts are published. For multi-platform images, distinguish **index digest** from **platform-specific manifest digest**; verify deployed artifacts/platforms match what was reviewed.

## 6. Lockfiles, controlled installs, and package sources

### 6.1. Lockfiles do more than speed up builds

Lockfiles pin dependency trees for subsequent installations. Depending on the package manager, they can record resolved URLs, integrity hashes, or module checksums; actual protection depends on how installation is invoked and **which registries are used**.

| Ecosystem | Related files/mechanisms | Common CI commands | Key caveats |
| --- | --- | --- | --- |
| Node/npm | `package-lock.json` or `npm-shrinkwrap.json` | `npm ci` | Requires lockfile matching `package.json`; still runs lifecycle scripts |
| Yarn | `yarn.lock` | Immutable/frozen install per exact Yarn version | Flags differ between Yarn Classic/Berry; pin toolchain |
| pnpm | `pnpm-lock.yaml` | `pnpm install --frozen-lockfile` | Check workspace/registry and pnpm version |
| Python/pip | Requirements with versions + hashes | `pip install --require-hashes -r requirements.txt` | Full protection requires hashes for **every** requirement/transitive dep; may vary by wheel/platform |
| Poetry/uv | Tool lockfile and synced/frozen CLI | Install/sync per lockfile | Pin tool version and indices |
| Go | `go.mod`, `go.sum` | `go mod download`, `go mod verify` | `go.sum` records module checksums; trust/proxy/sumdb policy matters |
| Rust/Cargo | `Cargo.lock` | `cargo build --locked` | Commit `Cargo.lock` per project policy |
| Java/Gradle | Dependency locking + verification metadata | Locked/verified resolution | Maven repositories/Gradle plugins are also build-executing code sources |
| OS packages | Repo metadata, appropriate version pinning/snapshots | `apk`/`apt`/`dnf` per distro | Version pinning can be brittle if repos advance |

**There is no single “frozen” command across all ecosystems.** Follow docs for your exact package manager version, set trust policies for public/private indices, and verify pipelines actually enable locked mode rather than merely committing a lockfile.

### 6.2. npm: `npm ci` vs. `npm install`

```bash
# In a Node repository with valid package.json and package-lock.json:
npm ci
npm audit --audit-level=high
```

`npm ci` is designed for automated installs: it requires a lockfile, fails if lockfile and manifest disagree, and never rewrites manifest/lockfiles at runtime. However, it **can still execute install/lifecycle scripts** (per configured dependencies/scripts) and **does not verify every package is safe**. `npm audit` relies on advisory databases/registry scope and only catches a subset of known vulnerabilities; it does not detect all malware.

When analyzing untrusted packages, consider `npm ci --ignore-scripts` **if the app needs no native builds or lifecycle hooks**. Many libraries require scripts to function; disabling scripts can break builds and should not be treated as a universal “always safe” switch. For new dependencies, require reviewing metadata changes, registry names, maintainers, and added scripts.

### 6.3. Python: pin both versions and hashes

Illustrative `requirements.txt` syntax, **not runnable verbatim because the hash is a placeholder**:

```text
# requirements.txt (mechanism illustration)
example-package==1.2.3 \
    --hash=sha256:<HASH_OF_VERIFIED_DISTRIBUTION>
```

`pip install --require-hashes -r requirements.txt` enforces matching hashes for packages, typically requiring pinning and hashing transitive dependencies across the graph as well. Across multiple platforms, the same version can have wheels/sdists with different hashes; lock the exact artifacts permitted by your environment. **Never copy an unverified hash and treat it as security assurance.**

When using private indices, configure them intentionally and prevent accidental fallback to public indices. **Dependency confusion** occurs when an internal package name is resolved from a public index instead.

### 6.4. OS packages and base images are dependencies too

A Dockerfile:

```dockerfile
FROM debian:stable
RUN apt-get update && apt-get install -y curl
```

depends on the **base image tag**, Debian repository metadata, transitively pulled packages, and build timing. `apt-get update` refreshes the index at build time; it **does not guarantee reproducibility** or safety. For strict releases, use verified image digests, distro-appropriate repository snapshots/versioning policies, and periodic updates. **Never force old OS package pins that vanished from repos and disable signature checks just to make a build pass.**

### 6.5. Which questions must policy answer?

- Which dependencies are **permitted** by origin, license, support lifecycle, and criticality?
- Who reviews new dependencies? Who reviews **registry/namespace/maintainer changes**?
- Are lockfiles committed, updated via PRs, and consistent with manifests?
- Do binaries/wheels/tarballs have checksums/signatures fetched via HTTPS with proper trust roots?
- Are build jobs allowed to run install scripts on runners holding secrets?
- When CVEs arise, is the policy to patch, backport, remove, or issue a temporary owner/expiry exception?

## 7. Preventing dependency confusion and fake “trusted sources”

With an internal package `company-utils`, if the build searches both private and public indices without strict ordering/trust policies, an external same-named package could be chosen under certain resolver rules.

### Risk reduction principles

1. Use managed **namespaces/scopes** for internal packages where supported by the ecosystem.
2. Explicitly specify the **registry/index** per scope/package and how resolvers combine multiple indices.
3. Never allow release jobs to fall back arbitrarily to public registries when private sources experience transient errors.
4. Grant registry credentials only to jobs needing them, limit tokens to package read-only, and separate publish tokens.
5. Enforce TLS validation/certificate chains when fetching artifacts; avoid careless `--insecure`/`--trusted-host`.
6. Internal artifact repositories can cache/mirror evaluated dependencies under policy; **mirrors do not guarantee cleanliness** if poisoned or lacking byte pinning.
7. Monitor alerts for typosquatting, maintainer changes, unusual releases, and binaries lacking source.

### A dangerous example to review

```dockerfile
# NOT RECOMMENDED: downloads and executes a script that can change over time.
RUN curl -fsSL https://downloads.example.invalid/install.sh | sh
```

This is a **risk analysis** example; `example.invalid` is intentionally non-functional. Even over valid HTTPS, third-party contents can change; the script executes with build-stage privileges and can read secrets/network if granted. Never run such pipeline commands in the lab.

A safer approach is downloading a release artifact via a trusted channel, verifying its **sha256 or signature against expected values from an independent source**, reviewing logic, or using a policy-governed package manager/repository. **Never treat a checksum hosted on the same potentially attacker-controlled page as independent proof.**

## 8. BuildKit secrets: supplying build-time credentials without baking into images or shared caches

When a build must read private packages, call internal APIs, or access private Git repos, **do not pass tokens via `ARG`/`ENV` or `RUN echo "$TOKEN"`**, and do not `COPY .npmrc` or private keys into the image and delete them in a later layer.

### 8.1. Common secret-leak patterns

```dockerfile
# ANTI-PATTERN: secret can leak via history/provenance/layers/logs.
ARG PRIVATE_TOKEN
RUN export TOKEN="$PRIVATE_TOKEN" && some-command

# ANTI-PATTERN: writing to a layer and deleting in a later layer leaves old layer bytes intact.
COPY credentials.txt /tmp/credentials.txt
RUN do-something /tmp/credentials.txt
RUN rm /tmp/credentials.txt
```

`ARG` is not a secret transport channel. Docker Build can record build arguments in history or **provenance mode=max** (and other metadata depending on exporter); once a token leaks, you **must revoke/rotate it** and replace artifacts/caches that may hold it, not merely edit the Dockerfile.

### 8.2. Proper pattern with `RUN --mount=type=secret`

Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Secret is mounted only for this RUN step, never copied to output.
RUN --mount=type=secret,id=private_token,required=true \
    sh -eu -c 'test -s /run/secrets/private_token && echo "Secret is mounted"'

CMD ["sh"]
```

Invoking Buildx:

```bash
# On a machine where PRIVATE_TOKEN is provided by a trusted environment:
docker buildx build \
  --secret id=private_token,env=PRIVATE_TOKEN \
  -t my-lab-image:secret-demo \
  --load .
```

`PRIVATE_TOKEN` is the **variable name**, not the token value. Never put secrets in command-line arguments like `--build-arg PRIVATE_TOKEN=...`; runner process listings/logs can expose them.

**Boundary:** BuildKit secret mounts are not **automatically** committed to image/layer/cache; however, the `RUN` command receiving the secret **can intentionally or accidentally print it to logs, copy it to outputs, exfiltrate over network, or write committed files**. Thus secret mounts are a **temporary provisioning mechanism**, not a guarantee against a malicious builder/step leaking secrets.

### 8.3. Secret files, SSH mounts, and remote Git authentication

| Case | Proper mechanism | Notes |
| --- | --- | --- |
| Token to read private API/packages in one `RUN` | `--secret id=...` + `RUN --mount=type=secret` | Manage lifetimes/logs and least privilege |
| SSH agent to clone private Git submodule/repo | `--ssh` and `RUN --mount=type=ssh` | Never copy SSH private keys into image; verify host keys |
| Private remote Git **build context** | BuildKit pre-flight `GIT_AUTH_TOKEN`/`GIT_AUTH_HEADER` per docs | Credential fetches context, distinct from secrets inside `RUN` |
| Registry push | `docker login --password-stdin` / provider OIDC integration | Only trusted publish jobs; credentials stay outside Dockerfile |
| Application runtime secret | Secret manager, Compose/K8s secrets, or runtime injection | Build-time secrets **are not runtime secrets** |

**SSH mount example (run only when you actually have an SSH agent and authorized repository):**

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23
RUN apk add --no-cache openssh-client git
RUN --mount=type=ssh \
    git clone git@your-approved-git-server:team/private-repo.git /tmp/private-repo
```

At build time, supply the SSH agent: `docker buildx build --ssh default .`. This file contains a placeholder server and **should not be run verbatim**; pin repo/private dependency revisions, verify `known_hosts` instead of disabling host key checks, and avoid shipping entire private sources in the final image unnecessarily.

### 8.4. Secrets in cache keys

BuildKit does not include **secret values** in normal cache checksums. If a token rotates while the `RUN` command is unchanged, a cached build step can be reused; that is not proof the new token was tested. When build step output **depends on secret content**, design proper cache invalidation/no-cache handling; never put secrets into `ARG` to force cache invalidation.

## 9. Build machines are high-privilege security zones

**Build jobs execute code.** Dockerfile `RUN` steps, package install hooks, compiler plugins, unit/integration tests, and CI shell scripts can have side effects on the builder, network, or external systems.

### 9.1. What build runners typically hold

- Checked-out source repositories, including private code.
- Workspaces, environment variables, service-account tokens, registry credentials.
- Docker/BuildKit sockets, permission to spawn containers/builds.
- Network routes to registries, package indices, internal services.
- CI caches and artifact upload/download permissions.
- Signing credentials or OIDC capabilities to mint identity tokens.
- Ephemeral disks, filesystem mounts, log outputs, daemon/image/cache stores.

A script in a PR only needs to run during the **build stage or test step** to exfiltrate tokens—it never needs to survive into the final image. Separating **permission to run untrusted code** from **permission to create releases and read secrets** is a core design principle.

### 9.2. A rootful Docker socket is not a minor privilege

On Linux rootful Docker, access to `/var/run/docker.sock` is typically equivalent to high host privilege because clients can ask the daemon to spawn privileged containers or mount host paths. A self-hosted runner executing untrusted PRs with Docker socket access **cannot be considered safely sandboxed just because the build runs “in a container”**.

Docker Rootless reduces daemon privileges on the host, yet **it does not automatically isolate jobs sharing the same user/daemon**, does not make untrusted dependencies safe, and does not prevent reading data/secrets accessible to that user.

### 9.3. Runner/builder isolation principles

1. Prefer **ephemeral VMs/runners** created fresh and destroyed after each job; never persist workspace/daemon state across trust zones.
2. Never run **PRs from forks** on persistent self-hosted runners with internal network access, registry tokens, or deploy secrets.
3. Separate builders for **untrusted validation** from builders for **trusted releases**; never share caches, credential stores, or signing identities across them.
4. Issue short-lived, least-privilege tokens; publish only from jobs with approvals/matching branches, preferring federated identity/OIDC where supported.
5. Patch runner OS, Docker Engine, BuildKit, package managers, and toolchains; minimize default packages and egress.
6. Control who can modify runner images, startup scripts, CI workflows, and artifact stores.
7. Log builder identity, OS/tool versions, workflow run/job ID, source revision, and output digest with audit trails without logging secrets.
8. Enforce CPU/RAM/PID limits/timeouts and isolate workspaces so faulty/malicious jobs cannot exhaust shared resources.

**Ephemeral runners reduce persistence and cross-job leakage yet do not prevent malicious code from reading secrets present inside the same job.** Therefore, untrusted jobs **must never receive** privileged credentials in the first place.

## 10. CI workflows: separating branches, identities, and publish rights

### 10.1. Two job classes with different trust levels

| Job | Source | Credentials | Runner/cache | Allowed to publish? |
| --- | --- | --- | --- | --- |
| PR validation | Code/lockfiles from pull request, **untrusted** | Read-only/no deploy or signing secrets | Isolated, ephemeral, cache never writes to trusted cache | **No** |
| Release from protected branch | Merged/approved commit | Scoped token/OIDC sufficient for push/attest/sign | Trusted builder; protected outputs and cache | Yes, when policy passes |

An untrusted PR source does not become trusted just because a reviewer opened the PR UI; policy-driven merges/reviews are required, and artifacts must be rebuilt **from the trusted commit** before publishing. Never blindly promote an image built by an untrusted PR and tag it for production.

### 10.2. Granting `GITHUB_TOKEN` permissions intentionally

Example **illustrating permission intent**, not a full release workflow:

```yaml
# .github/workflows/validate.yml — security structure illustration.
name: validate

on:
  pull_request:

permissions:
  contents: read

jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      # Must replace with verified full 40-character commit SHA.
      # uses: actions/checkout@<VERIFIED_FULL_COMMIT_SHA>
      - name: No-secret PR validation placeholder
        run: |
          echo "Use an isolated runner to validate untrusted source."
```

This file **only illustrates policy**—it does not check out or build source yet; for real CI, add a checkout action pinned to a **verified full commit SHA** and validation steps without copying `@<...>` literally. Hosted runner images also update over time; record tool versions and test when platforms change.

In trusted release jobs, apply:

- Triggers from protected branches/tags or approved release workflows per policy.
- Minimal `permissions`; `contents: read`, `packages: write`, or `id-token: write` **only if the step actually needs it** and provider/registry are configured.
- Tokens scoped to registry/repository with short lifetimes; prefer OIDC exchanging for short-lived tokens over long-lived PATs when better options exist.
- Never pass secrets into steps executing untrusted PR code, and never print them to logs/CLI args/attestations.
- Sign/attest the **exact digest** of the release artifact after build/push; record run ID, commit SHA, and builder identity.

### 10.3. Pin third-party CI actions, not only Docker dependencies

```yaml
# VERIFIED IMMUTABLE:
# uses: vendor/action@<VERIFIED_40_CHARACTER_COMMIT_SHA>

# MUTABLE TAG RISK (illustrative only, not recommended):
# uses: vendor/action@v1
```

Only the full commit SHA of an action from a **verified author repo** provides stronger code stability than mutable tags. GitHub offers action restriction/pinning policies at repo/org/enterprise levels; route workflow updates through review and bump SHAs when patches arrive. **SHA pinning does not eliminate vulnerabilities already present in that commit.**

### 10.4. Never pass PR data into shells as code

It is dangerous when workflow authors embed PR titles/bodies/branch names directly into `run` blocks where the shell interprets special characters. Prefer passing them via **quoted environment variables/arguments** and validating allowed inputs; avoid building shell commands from user-controlled strings. In privileged workflows, separate metadata handling from source execution.

### 10.5. Differences between GitHub-hosted and self-hosted runners

GitHub-hosted runners typically provision fresh per-job environments, reducing persistence compared to long-lived self-hosted runners. **Do not assume GitHub-hosted means it is safe to hand all secrets to untrusted code**: any step in the same job can be affected by executed code, and artifacts/caches/outbound networks still require control.

Self-hosted runners can retain state, credentials, sockets, and internal network trust across jobs; ensure provable ephemeral runners or isolation, access segmentation, cleanup, and patching before accepting untrusted workloads. Running the runner OS user as non-root is insufficient if it has rootful Docker socket access.

## 11. Caches, artifacts, and indirect inputs

BuildKit caching saves time, yet **caches must never cross trust boundaries by default**. A cache written by an untrusted PR/branch can contain unexpected content; a trusted release job must never **allow untrusted writers to influence output** through a shared cache namespace without controls.

### 11.1. Different types of cache

| Type | Where stored | Typical risk |
| --- | --- | --- |
| BuildKit local cache | Builder daemon state | Data/jobs sharing the same builder, retaining workspaces/binaries |
| BuildKit cache mount `type=cache` | Directory reused across steps/builds | Tampered package manager downloads/compiled outputs |
| Registry cache `cache-to=type=registry` | OCI registry or cache repo | Write permissions/tag mutation/importer trust |
| CI cache (GitHub Actions, GitLab...) | Platform cache keys/scopes | Cache poisoning/cross-branch reuse |
| Source/build artifacts `upload/download` | Artifact store | Job A could feed a binary to release Job B if trust policy is weak |

### 11.2. Cache rules for PRs vs. releases

- **Untrusted PR:** may read-only access cache or use a PR-isolated cache per security policy; never overwrite trusted release caches.
- **Trusted release:** pull caches from managed sources, build from reviewed source/lockfiles, verify outputs; never treat cache as a default trusted source of code.
- **Cross-project:** use separate namespaces/scopes; never share caches holding sensitive artifacts or secret material.
- **Cache invalidation:** define rules when toolchains/dependencies/secret access change to prevent stale outputs drifting into images.
- **Build outputs:** verify digest/tests/signatures before publishing; a cache hit is not proof that code was reviewed.

### 11.3. Declaring BuildKit cache backends

```bash
# REFERENCE SYNTAX; requires a separately authorized cache registry.
docker buildx build \
  --cache-from type=registry,ref=REGISTRY/TEAM/APP:buildcache \
  --cache-to type=registry,ref=REGISTRY/TEAM/APP:buildcache,mode=max \
  -t REGISTRY/TEAM/APP:VERSION .
```

`REGISTRY/TEAM/APP` and `VERSION` are placeholders, not authorized push destinations. Check Buildx builder driver/image store support for the chosen cache backend. **Never grant `cache-to` write permissions on the same ref to both untrusted and trusted jobs.**

### 11.4. Secrets must not enter caches

BuildKit secret mounts exist during a single `RUN` step and do not automatically become cache artifacts. Yet build commands/scripts can write secrets or sensitive data into **output files/cache mounts**, and `cache-to` can export layers/materials holding those bytes. Do not enable cache export on sensitive steps before reviewing contents, confirming Dockerfiles/installers write no secrets, and separating networks/permissions properly.

### 11.5. Protecting artifacts downloaded from other jobs

If a pipeline follows `build job → test job → release job`, bind artifacts to the **workflow run, commit, and digest**, and control who can upload/download. Prevent untrusted PRs from writing an identically named file that a trusted job could accidentally consume. For critical releases, rebuild or verify attestations/signatures from a trusted builder rather than relying solely on a filename like `app.tar.gz`.

## 12. Builder networking, downloads, and granted permissions

A build step may send HTTP requests to the Internet or internal networks. Network access is needed for package repositories, yet it also creates an **exfiltration path** if dependency scripts are compromised.

### 12.1. Network egress and policy

- Restrict outbound access to trusted registries/mirrors/dependency servers where feasible.
- Never allow direct routes from untrusted PR runners into production VPCs/databases, metadata services, or secret management endpoints.
- Separate package read tokens from image publish tokens; never place broad cloud credentials into build containers.
- Enforce valid TLS validation/CA trust; avoid careless `--insecure`, `curl -k`, or `git config http.sslVerify false`.
- Limit timeouts, bandwidth, and connections to reduce DoS; monitor anomalous destinations.
- For private registries, use OIDC/credential helpers/short-lived tokens at the build/CI layer rather than copying `~/.docker/config.json` into the build context.

**Do not blindly cut all network access for builds** if real projects must fetch dependencies; instead, design builds with clear offline caches/mirrors, defined stages allowed network access vs. offline stages, and artifact verification.

### 12.2. Downloading external binaries

A script:

```bash
# ILLUSTRATIVE VERIFICATION STEP ONLY, no real URL or checksum.
sha256sum -c artifact.sha256
```

shows a file matches the hash provided in `artifact.sha256`; it **does not prove the hash source is trustworthy**. For release artifacts, evaluate digital signatures, trust roots, certificate transparency/provenance, and maintainer/issuer policies—never rely blindly on a checksum file hosted alongside a compromised download.

### 12.3. Trade-offs of offline/restricted builds

Offline builds with vendored dependencies increase reproducibility and limit exfiltration, yet they risk **freezing outdated dependencies**. Maintain an update schedule, scanning, and verified artifact import workflows before transferring into network-restricted build environments.

## 13. SBOM, provenance, signatures: distinct pieces of evidence

After securing source/deps/builders, provide **evidence to deployers**:

- **SBOM (Software Bill of Materials):** list of components/packages per scan scope, typically in SPDX/CycloneDX.
- **Provenance:** describes source/commit, builder, build inputs/process, and artifact subject per schema (e.g., in-toto/SLSA).
- **Signature/identity attestation:** mechanism verifying who signed or which trusted system created the evidence, based on key/certificate/issuer policy.
- **Image digest:** content identity of the OCI image/index/manifest; binds those pieces of evidence to the exact digest.
- **Scan/test reports:** results of CVE, license, policy, and functional checks; separate evidence that does not automatically replace SBOM/provenance.

### 13.1. Docker BuildKit/Buildx attestations

Docker BuildKit supports generating **SBOM/provenance attestations**. Example syntax:

```bash
# Run only when the registry is approved and proper credentials exist.
# Do not run on a real namespace without publish rights.
docker buildx build \
  --sbom=true \
  --provenance=mode=min \
  --push \
  -t REGISTRY/TEAM/APP:VERSION .
```

`--sbom` requests component attestations; `--provenance` requests build provenance. In many BuildKit configs, provenance **mode=min** may be enabled by default; do not rely solely on defaults when pipelines mandate specific policies/attestations.

**Technical note:** attestations attach to the image index/manifest. The **classic Docker image store** does not retain all attestation types like the containerd image store; local `--load` can drop verifiable metadata, while `--push` to an OCI-artifact-capable registry is typically the right path when retaining attestations. Verify your actual builder/exporter/registry.

### 13.2. `mode=min` vs. `mode=max` regarding data leakage

**Mode min** focuses on minimal build metadata; **mode max** adds Dockerfile/LLB, build arguments, and extra details. **Build arguments can appear in provenance mode=max.** If tokens were passed via `ARG`, provenance artifacts can leak secrets externally.

For secure pipelines, **never “disable provenance to hide secrets”** as a primary fix. **Stop using ARG/ENV for secrets, rotate tokens, and switch to BuildKit secret mounts**, then choose the metadata level suitable for the organization.

### 13.3. SBOMs may not cover build-time dependencies

An SBOM of the **final image** may omit compilers/plugins/libraries existing only in the **build stage** of a multi-stage Dockerfile. If the goal includes protecting the build process, explore scanning build stages/build contexts and adding build-dependency SBOMs per BuildKit/toolchain docs.

### 13.4. Generating attestations ≠ verifying attestations

An attestation emitted by a build tool can be mere **self-declared metadata** until bound to a **trusted identity/builder, artifact digest, and verification policy**. Deployment systems must verify:

1. **Subject digest** matches the exact image about to be deployed, including platform when needed.
2. **Signer/issuer/builder identity** is in the trusted allowlist.
3. **Source repository + commit** belongs to an approved release branch/policy.
4. **Build invocation/workflow** matches the approved definition, not an unknown runner/job.
5. **Dependencies/materials** and scan findings satisfy policy.
6. **Attestation signature/chain/trust root** is valid, unexpired, and unrevoked per applicable mechanisms.
7. **Rejection rules** trigger when evidence is missing/unverifiable rather than merely printing warnings and deploying anyway.

### 13.5. SLSA: never claim a level solely because of a flag

SLSA is a framework evaluating **build process and provenance trustworthiness**, not just a file format. Having Buildx emit `--provenance` **does not prove a CI/build platform meets a specific SLSA level**; levels/tracks require satisfying immutability, build environment isolation, provenance generation, and verification requirements per the specification version.

When reporting “SLSA compliant”, specify **spec version, track, level, platform, evidence, and scope**. Avoid claiming “SLSA 3” just because the pipeline sets `sbom=true`.

## 14. From image build to release: binding digest and identity

A trusted release pipeline should produce a record containing:

```text
repository_id          = organization/project (verified)
source_commit          = <full commit SHA>
workflow_revision      = <workflow/reusable workflow commit SHA>
build_runner_identity  = <trusted CI/runner/builder identity>
toolchain_versions     = Docker/Buildx/BuildKit/compiler/package manager
material_digests       = base image/dependencies required by policy
image_digest           = sha256:<content digest>
sbom/provenance        = attestation subjects bound to image_digest
signature_identity     = <issuer/subject/key identity according to policy>
approval/run_id        = <protected branch, reviewer, CI run>
```

`<...>` values are schema placeholders. **Never put tokens/access keys in the record.** Avoid storing only image tags since tags are mutable: deployed artifacts must be referenced/recorded by digest, making every digest update a reviewable change.

### 14.1. Release flow that withholds privileges from PRs

```mermaid
flowchart TD
    PR["Untrusted PR"] --> VALID["Isolated check / build/test<br/>read-only token; no release secrets"]
    VALID --> REVIEW{"Review + branch rules pass?"}
    REVIEW -->|No| REJECT["Reject / revise"]
    REVIEW -->|Yes| MERGE["Merge trusted commit"]
    MERGE --> REL["Trusted release job<br/>short-lived credentials"]
    REL --> VERIFY["Verify deps, scan, tests<br/>SBOM + provenance"]
    VERIFY --> GATE{"Policy satisfied?"}
    GATE -->|No| BLOCK["Block publish/deploy"]
    GATE -->|Yes| PUBLISH["Publish digest + attestations"]
    PUBLISH --> ADMIT["Verify signer, source, builder<br/>digest at deploy"]
```

**Never** treat a PR test output as the final release artifact. Once the trusted commit merges, build/publish in a privileged environment with matching attestations, verifying it used the **exact source revision**.

## 15. Preparing the lab: a minimal image without real tokens

The upcoming labs use the **Python standard library**, installing zero third-party packages at build time to isolate build context, builder, and secret concepts. A separate npm lab at the end is **optional** if Node/npm is installed. No production registries, cloud credentials, or container Docker socket mounts are used.

**Prerequisites:** Docker Engine running Linux containers, Docker CLI with Buildx/BuildKit, permission to pull `python:3.13-alpine` and `alpine:3.23`, and permission to build/run test containers. If using a remote builder, recognize that source contexts/secrets from the CLI machine are sent to that remote builder. On shared Docker daemons, ensure permission to create local images and choose non-conflicting tags.

Directory tree:

```text
sc006-chain-lab/
├── .dockerignore
├── Dockerfile
├── Dockerfile.secret
├── lab-secret.txt             # FAKE string ONLY, not a credential
└── src/
    └── app.py
```

Create directory (Bash/POSIX shell):

```bash
mkdir -p sc006-chain-lab/src
cd sc006-chain-lab
docker context show
docker version
docker buildx version
```

**Never run labs directly at the root of a repo containing real data.** File creation/`docker build` commands below belong only in a dedicated lab directory. On Windows PowerShell, create files with an editor; `docker buildx` syntax is similar, though `mkdir`/`printf`/`sha256sum` need adaptation.

### 15.1. `src/app.py` file

```python
import hashlib
import os
from pathlib import Path


source = Path(__file__).read_bytes()
print("status=ok")
print("uid=", os.getuid())
print("source_sha256=", hashlib.sha256(source).hexdigest())
```

The program computes only the SHA256 of the **exact source file baked into the image** so learners can compare source vs. container bytes. This is **not signature verification**: a SHA256 computed on malware is still a valid hash.

### 15.2. `Dockerfile` file

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app

# Copy only the required file instead of the entire context.
COPY src/app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

CMD ["python", "/app/app.py"]
```

**Strengths:** the Dockerfile needs no package index, accesses no tokens, avoids `curl | sh`, does not default to UID 0, and copies only required source. **Not yet production-ready:** the base image pins only a tag (not a digest); the image lacks scan/provenance/signature verification, and the build runner still needs to be trusted.

### 15.3. `.dockerignore` file

```dockerignore
.git
.env
.env.*
lab-secret.txt
**/*.pem
**/*.key
**/id_rsa
**/id_ed25519
**/.ssh
**/.aws
node_modules
.venv
__pycache__
dist
build
coverage
*.log
```

`lab-secret.txt` is excluded from the normal **build context**, yet it can still be supplied **explicitly** via `--secret src=...` in Lab 3. Ignoring a file does not delete it from the host, Git history, or logs; its purpose is reducing the risk of pulling files into context via `COPY` or bind mounts.

### 15.4. `Dockerfile.secret` file

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.23

# Require supplying the secret during this exact RUN step.
# Do not print or copy the secret value.
RUN --mount=type=secret,id=probe,required=true \
    sh -eu -c 'test -s /run/secrets/probe && echo "secret-mounted-during-build"'

CMD ["sh", "-ec", "test ! -e /run/secrets/probe && echo secret-absent-at-runtime"]
```

This illustrates `RUN --mount=type=secret` properly so the mount exists temporarily during the build step; the dummy file is not copied into the image. The lab does not protect a real secret from malicious code: **builders and `RUN` commands granted a secret can still read/leak it**.

### 15.5. Create a dummy token, never a real credential

```bash
printf 'this-is-only-fake-lab-data\n' > lab-secret.txt
```

This string only verifies the mount has content. Never place real PATs/SSH keys in the lab folder. If a Git repository encloses this directory, ensure secret files are not committed; `.dockerignore` **does not replace `.gitignore`**.

## 16. Lab 1 — Inventorying source, context, and resulting image

### Step 1. Check toolchain and input files

```bash
docker context show
docker buildx version
docker buildx ls

sha256sum src/app.py
```

`sha256sum` is a Linux OS tool; if unavailable, use PowerShell `Get-FileHash` or the Python standard library to hash the file. Recording the source hash helps compare against the output image **within the lab scope**, yet does not replace commit identity.

### Step 2. Build locally without pushing

```bash
docker buildx build \
  --progress=plain \
  --load \
  -t sc006-chain-app:lab \
  -f Dockerfile .
```

`--load` loads the image into the local Docker image store of the daemon the CLI targets. **Without `--push`**, the lab uploads nothing to a registry. The image can still be built by a remote BuildKit builder depending on context/builder; if sources are confidential, evaluate the builder first.

### Step 3. Inspect artifact and process user

```bash
docker image inspect sc006-chain-app:lab \
  --format 'image_id={{.Id}} user={{.Config.User}}'

docker run --rm sc006-chain-app:lab
docker history --no-trunc sc006-chain-app:lab
```

**Expected:** the program prints `status=ok`, UID 10001, and `source_sha256` matching the hash of `src/app.py` on the host. `docker history` shows instruction/layer metadata; there is no `COPY lab-secret.txt` layer.

**Do not extrapolate beyond the data:** the image ID in the local Docker store **is not synonymous with the registry release manifest digest**, especially for multi-platform images. `docker history` is a quick inspection tool, **not proof that all layers/files are completely secret-free**. Production images require layer tooling, secret scanning, and policy checks.

### Step 4. Verify the whole context wasn't accidentally packed

The Dockerfile uses `COPY src/app.py`, so even if other files exist in the context, the image cannot automatically copy them without additional `COPY`/`ADD`/build instructions. This layer of protection is **independent of `.dockerignore`**.

If someone changes the Dockerfile to `COPY . .`, risk rises because more files enter the image; no need to test copying real secrets to learn the lesson. Cross-checking Git diffs of Dockerfiles and `.dockerignore` is an easy PR review check.

### Step 5. Compare tags and digests

```bash
docker image inspect sc006-chain-app:lab \
  --format '{{json .RepoTags}}'

docker image inspect sc006-chain-app:lab \
  --format '{{json .RepoDigests}}'
```

Because `sc006-chain-app:lab` was built only locally and never pushed, `RepoDigests` may be empty. **Do not assume an existing `RepoDigest` is proof of a valid signature/attestation.** In releases, store the digest **of the artifact pushed to the registry** and verify metadata for that exact digest.

### Post-lab question

Why is an identical source hash insufficient to guarantee two images have identical bytes? Because **base images, build toolchains, timestamps, file metadata, OS packages, environment, and output formatting** also affect builds. Reproducibility requires managing **all materials and environments**, not just a single file.

## 17. Lab 2 — Explaining `.dockerignore` boundaries accurately

Read these three key lines:

```dockerignore
.env
lab-secret.txt
**/*.pem
```

When building with the lab's `Dockerfile`:

1. `.dockerignore` excludes matching files from the **normal context**.
2. `COPY src/app.py` takes only one source file.
3. `Dockerfile.secret` can be selected with `-f` when needed, yet **`.dockerignore` does not grant secrets to it**.
4. Dummy file `lab-secret.txt` stays on the host and is not deleted by ignoring it.

### Investigate rather than trying to expose files

You can use `--progress=plain` output to observe build context transfer size, and review Dockerfiles for `COPY .`, `ADD`, or `RUN --mount=type=bind`. **A small context transfer size does not prove no small secret exists**; it is merely an auxiliary signal.

If a project has multiple Dockerfiles:

```text
Dockerfile
.dockerignore
Dockerfile.release
Dockerfile.release.dockerignore
```

Dockerfile-specific `.dockerignore` rules can take precedence per Docker Docs. **Review release-specific ignore files too**, not just root `.dockerignore`.

### Common mistake

“We have `.gitignore`, so Docker won't send `.env` to the builder.” This is false. `.gitignore` governs Git; Docker builds use **`.dockerignore`** and separate context scopes. An untracked file can still enter the local build context unless excluded.

## 18. Lab 3 — Supplying a fake token via BuildKit secret mount

### Step 1. Build requiring the secret without passing it

With `Dockerfile.secret` setting `required=true`, run:

```bash
# EXPECTED FAILURE: secret is required yet not supplied.
docker buildx build \
  --progress=plain \
  --load \
  -f Dockerfile.secret \
  -t sc006-secret-check:lab .
```

If the builder supports the syntax, BuildKit errors because the `probe` secret is missing. Never change it to `required=false` to bypass the requirement on builds needing real private packages.

### Step 2. Pass the fake token from a file outside context

```bash
docker buildx build \
  --progress=plain \
  --secret id=probe,src=./lab-secret.txt \
  --load \
  -f Dockerfile.secret \
  -t sc006-secret-check:lab .
```

**Expected:** logs print only `secret-mounted-during-build`, never the fake token string. The build succeeds even though `lab-secret.txt` is excluded from context by `.dockerignore`; that is because the secret mount is passed **explicitly from the CLI**, not via `COPY`.

### Step 3. Secret mount does not exist at runtime

```bash
docker run --rm sc006-secret-check:lab
docker history --no-trunc sc006-secret-check:lab
```

The program prints `secret-absent-at-runtime` because `/run/secrets/probe` existed only temporarily in the mounted `RUN` step, not in the runtime image. `history` should not contain the **dummy secret value**; however, absence in `history` **is not complete proof** that a different Dockerfile/installer could not write secrets to outputs.

### Step 4. Key takeaways

- `--secret` is a **temporary credential-passing path**, keeping secrets out of Dockerfile `ARG/ENV`.
- `.dockerignore` protects **normal context**, without blocking a secret explicitly passed via `--secret`.
- The builder and `RUN` commands still hold read access to supplied secrets; **never give secrets to untrusted build jobs**.
- If a job needs secrets to pull private deps, run that job from **trusted source** on a trusted builder.
- Secret mounts **are not runtime secrets** for containers launched later.

### Step 5. Clean up lab images if needed

```bash
# Inspect exact tags before deciding to clean up:
docker image inspect sc006-chain-app:lab --format '{{.Id}}'
docker image inspect sc006-secret-check:lab --format '{{.Id}}'

# OPTIONAL: remove only the 2 lab images you just created, do not prune daemon:
# docker image rm sc006-chain-app:lab sc006-secret-check:lab
```

Do not run cleanup on other Docker contexts or shared machines if these tags belong to someone else; choose a dedicated lab tag namespace during build if collisions are possible.

## 19. Lab 4 — Lockfiles and controllable installs (optional)

This lab uses npm to observe `npm ci`, **unrelated to the Python image in Labs 1–3**. Run it only if Node.js/npm are installed and permitted in a dedicated lab directory. If npm is unavailable, read the analysis without installing extra host tools.

### 19.1. Create a minimal Node project with zero external dependencies

In a directory **separate** from real applications:

```text
sc006-npm-lock-lab/
└── package.json
```

Contents of `package.json`:

```json
{
  "name": "sc006-npm-lock-lab",
  "version": "1.0.0",
  "private": true,
  "scripts": {
    "test": "node --version"
  },
  "dependencies": {}
}
```

**Note:** `package.json` above is valid JSON and the `test` script merely prints the Node version. The lab does not depend on running that script; the goal is observing lockfiles and `npm ci`. You may omit `scripts` to focus strictly on dependency resolution.

### 19.2. Generate the lockfile in an isolated directory

```bash
# Must be inside sc006-npm-lock-lab.
npm --version
npm install --package-lock-only --ignore-scripts --no-audit
```

This creates `package-lock.json` recording resolved versions/workspace/dependency graph. With zero external dependencies, the example needs no new library downloads; depending on npm version, the CLI may still check configs or reach the registry, so if network access is blocked, inspect output/failures first without relaxing TLS policies.

### 19.3. Install in CI mode

```bash
npm ci --ignore-scripts --no-audit
```

Expected to succeed when `package.json` and the lockfile match, without modifying `package-lock.json`. In a real project where they disagree, `npm ci` must fail rather than silently regenerating the lockfile.

**Why `--ignore-scripts`?** The lab needs no lifecycle hooks, so the flag reduces running install-time code during demonstration. Production projects with native modules/codegen may need scripts; evaluate intentionally and never treat the flag as the sole defense against malicious packages.

### 19.4. Pattern for real Node Dockerfiles

Example layer ordering to **cache dependency locking before copying frequently changing source**:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit

COPY src/ ./src/
CMD ["node", "src/server.js"]
```

This is a skeleton **not runnable on its own** without `src/server.js`; `node:24-alpine` is an example tag without digest pinning. For production, adjust `npm ci` flags per script/dev/prod dependency needs, use multi-stage builds, non-root users, image digests, scanning, and trusted builders. **Copying the lockfile before `RUN npm ci` for cache efficiency does not mean the dependencies are safe.**

### 19.5. Discussion prompt

A pull request edits `package-lock.json`, adding a new package with a `postinstall` script running `curl`. The `npm ci` pipeline still passes. Should it be published right away? **No.** `npm ci` merely executes per manifest/lockfile; reviewers must still inspect origins/maintainers, scripts, dependency-tree changes, and network/runner policies. If an untrusted PR received a deploy token, the bug lies in **CI privilege separation**, not the lockfile mechanism.

## 20. Lab 5 — Threat-modeling a hypothetical pipeline before allowing publish

No commands or repositories needed. Read the scenario:

```text
Repository: team/catalog-api
PR from fork: edits Dockerfile + package-lock.json + workflow
CI runner: self-hosted Linux, retains workspace and docker.sock
Token: registry write PAT + cloud key in environment
Build: docker buildx build --cache-from shared-registry-cache ...
Release: tags latest and runs docker push in the same PR job
```

### 20.1. Identify at least eight weaknesses

| Indicator | Attacked layer | Potential impact |
| --- | --- | --- |
| PR from fork can edit Dockerfile/CI scripts | Source/CI | Runs untrusted code |
| Long-lived self-hosted runner | Builder | Persistent compromise and cross-job residue |
| Rootful Docker socket access | Host/daemon | High privileges, loss of isolation |
| Registry write PAT granted to PR | Secrets/release | Exfiltration or pushing fake images |
| Long-lived cloud key in environment | Credentials | Over-scoped resource reads/writes |
| Shared registry cache for PR/release | Cache | Poisoning or cross-trust-zone reuse |
| Unpinned sources/actions/commits per policy | Source/toolchain | Mutable/unreviewed inputs |
| Direct publish from PR | Release | Bypasses review/trusted commit |
| `latest` tag without immutable digest | Artifact identity | Uncertainty over deployed artifact |
| No attestation verification | Deployment | Cannot verify source/builder/signature |

### 20.2. Minimal redesign

```mermaid
flowchart LR
    PR["PR from fork"] --> PRJOB["Ephemeral isolated runner<br/>read-only/no secrets<br/>separate cache"]
    PRJOB --> APPROVAL["Review + checks + protected merge"]
    APPROVAL --> COMMIT["Trusted commit"]
    COMMIT --> RELEASE["Trusted release builder<br/>short-lived scoped token"]
    RELEASE --> EVIDENCE["Digest + scan + SBOM + provenance"]
    EVIDENCE --> VERIFY["Verify identity/source/builder"]
    VERIFY --> DEPLOY["Release approved digest"]
```

**Design requirements:**

1. PR runner receives only code/tests with source read access and **no deploy/signing secrets**.
2. PR cache is separated from trusted cache (or limited to read-only under trust policy).
3. CODEOWNERS/reviews on Dockerfile, lockfiles, workflows, and release pipelines.
4. Release job rebuilds from the **merged/protected commit** in a trusted environment, never using unverified artifacts from the PR.
5. Short-lived, least-privilege registry tokens; deploy/secrets never flow to untrusted source builds.
6. Emit SBOM/provenance and sign/attest the digest where supported, then **verify before deploy**.
7. Auditing, retention, incident response, and backups for sources/artifacts.

### 20.3. Check privileges with questions, not dangerous demos

Instead of asking learners to escalate privileges via the Docker socket, ask: “If PR code runs arbitrary `sh`, which variables can it read? Can it call the Docker Engine API? Can it write to caches/release registries? Which internal networks can it reach? Do processes/files survive on the runner after the job?”

If any answer reveals an untrusted job **holds unnecessary high privileges**, fix isolation/permissions before publishing.

## 21. Staged reference CI/CD pipeline

A secure Docker pipeline defines clear checkpoints:

| Stage | Trusted inputs | Minimum gate | Output/evidence |
| --- | --- | --- | --- |
| PR creation | Untrusted source/lockfile | Auth, branch policy, secret/linter scans | PR diff, checks |
| PR validation | Untrusted source on isolated runner | No secrets/push, test and scan code/deps | Untrusted-release test reports |
| Review/merge | Reviewer + CODEOWNERS + protected branch | Approvals/status checks | Merged commit SHA |
| Trusted checkout | Protected commit + pinned workflows | Repo/commit identity | Source revision record |
| Dependency resolution | Lockfiles and allowlisted registries | Checksums/signatures/index policy | Dependency inventory |
| Build | Isolated trusted BuildKit + minimal credentials | No exposed Docker socket, mounted secrets | Image digest, build logs |
| Scan/assess | Final image + build dependencies | CVE/license/secret/policy thresholds | Scan report, SBOM |
| Provenance/sign | Trusted build identity | Signed provenance, digest subject | Verifiable attestation |
| Publish | Trusted registry namespace | Scoped credentials, immutable release policy | OCI digest/registry record |
| Deploy | Digest + verified attestations | Verify builder/source/approval/scan | Approved deployment |
| Operate | Inventory, observability, incident plan | Updates/rotation/rollbacks | Audit trail, remediation records |

Do not turn this table into “passing every step means 100% safety.” For example, a maintainer-poisoned dependency without a CVE yet will pass vulnerability scanners; provenance can be valid while source was maliciously modified by an authorized user; valid signatures can accompany compromised keys. **Review + least privilege + isolation + verification** must coexist.

## 22. Supply chain incidents: detection, containment, and recovery

When discovering a malicious dependency, leaked build token, or compromised runner, **never just edit the Dockerfile and rebuild in the same untrusted environment**. Assume **inputs, caches, artifacts, and credentials** may all have been affected.

### 22.1. Early symptoms

- Unapproved commit appears in lockfiles, Dockerfiles, or workflows.
- A new package makes unexpected network requests or runs abnormal lifecycle scripts during install.
- CI logs show connections to non-allowlisted endpoints or token-like output.
- Builder cache/tag overwritten by an untrusted job; image digest changes unexpectedly.
- Registry receives new artifacts not matching authorized release runs/commits.
- Provenance subject digest, source commit, builder identity, or signature fails policy.
- Runner shows leftover processes/containers from previous jobs or unauthorized Docker socket access.
- Source release tag moved, code review bypassed, or CI secret policy altered.

A single indicator does not prove compromise; **preserve evidence** and build a timeline rather than wiping all caches/runners immediately before investigating.

### 22.2. Minimal runbook

1. **Halt new releases and deployments** from the suspected pipeline/registry path per organizational approval rules.
2. **Preserve evidence**: commit history/PR approvals, CI run IDs/logs, builder image/version, artifact digests, SBOM/provenance/signatures, registry events, access logs, and change timestamps.
3. **Determine impacted trust scope**: source repo, workflow, build runner, dependency registry, image store, remote cache, signing credentials, or deployments.
4. **Revoke/rotate credentials** that may have leaked, including PATs, registry tokens, deploy keys, and cloud keys; restrict permissions and terminate active sessions.
5. **Isolate suspected runners/builders**, restricting network/tokens; never reuse that node/cache/VM to build trusted artifacts until reprovisioned/investigated.
6. **Trace all potentially affected artifacts** by source commit, dependency versions, build run, digest, and publish time; assess consumers that pulled/deployed them.
7. **Restore source/workflows/dependencies to verified versions** with independent review; never rely on mutable tags or unverified checksums.
8. **Rebuild on a new, clean, trusted builder** using short-lived credentials, lockfiles, verified materials, tests/scans; produce **new digests + new evidence**.
9. **Verify then promote** the new digest, roll back/remove affected deployments, monitor for signs of compromise, and revoke affected signatures/certificates per signer procedures.
10. **Postmortem and hardening**: root cause, access changes, monitoring, incident drills, cache/runner isolation, CODEOWNERS, and update cadence.

### 22.3. Boundaries of “clearing cache”

If cache poisoning is suspected, stop using the suspected cache for releases and rebuild in a clean environment. However, **do not delete all logs/caches immediately** when they remain forensic evidence. Capture snapshots/logs per incident response policy before purging; never run unscoped `docker system prune` on shared daemons.

### 22.4. When a token leaks in an image or provenance

If a token appears in `ARG`, `RUN echo`, `COPY`, or public metadata/provenance:

- **Revoke/rotate the token immediately**, and audit whether it was used.
- Identify images/tags/digests/layers/cache exports/provenance holding the data; **deleting a tag does not remove all blobs/replicas/downloads**.
- Replace secret injection with BuildKit secret mounts, narrow scopes, and withhold tokens from untrusted jobs.
- Rebuild from clean source and a clean builder; publish a new artifact and move consumers over.
- Inspect registry/CI access history to assess exposure scope; follow disclosure procedures if required.

### 22.5. When a dependency is compromised

Do not merely pin away from the malicious version and wait for CVE databases to catch up. Find the **first appearance of that package/version/hash across builds**, inspect which runners executed its scripts, and check which credentials/networks were exposed; then evaluate published images and affected data/hosts. A malicious `postinstall` script can exfiltrate tokens **during the build job itself**, even if the package never enters the final image.

## 23. Operational practice: checklists across the three assets

### 23.1. Source code and approval workflow

- [ ] Protected branches and release tags enforce policies without arbitrary bypasses.
- [ ] Pull requests require appropriate reviews/status checks, separating author and approver when needed.
- [ ] `CODEOWNERS` or special approvals cover Dockerfiles, CI workflows, lockfiles, and release/security configs.
- [ ] Build source binds to **full commit SHA**, not just branch/tag names.
- [ ] CI checkout actually fetches the exact approved repository/ref; never build fork code with privileged tokens.
- [ ] Secret scanning and remediation workflows handle tokens in Git history.
- [ ] Signed commits/tags/identity policies are understood with their limits, with key management and recovery.
- [ ] Minimal build context; `.dockerignore` and Dockerfile-specific ignore files reviewed.
- [ ] No `COPY .env`, private keys, cloud credentials, or tokens into image layers.
- [ ] Build scripts/external code generators reviewed as **code executing on the builder**.

### 23.2. Dependencies and materials

- [ ] Direct and transitive dependencies inventoried; lockfiles committed and frozen installs used per ecosystem.
- [ ] Base images come from trusted publishers, digest-pinned at release, with a digest/patch update schedule.
- [ ] Private package namespaces and registry/index policies mitigate dependency confusion.
- [ ] New packages, maintainer/registry changes, and install scripts are reviewed.
- [ ] Downloaded binaries verified with checksums/signatures per policy and independent trust roots.
- [ ] No `curl -k`/TLS disabling or `curl URL | sh` from unreviewed endpoints.
- [ ] CVE/license/secret scanning performed, without treating scanners as a complete solution.
- [ ] EOL status, security advisories, and owner/expiry exceptions evaluated.
- [ ] Build dependencies/compilers/toolchains tracked alongside final image packages.
- [ ] Lockfile/digest update policy includes PRs, tests, approvals, and rollbacks.

### 23.3. Runners, builders, caches, and releases

- [ ] Untrusted PRs never run on persistent privileged self-hosted runners.
- [ ] Docker socket/rootful daemon access never granted to untrusted apps/jobs.
- [ ] Ephemeral/clean runners per trust zone; workspace/artifact/cache stores permission-separated.
- [ ] CI tokens default to read-only; publishing runs only from trusted branches/jobs after approval.
- [ ] OIDC or scoped short-lived credentials used where supported; never print secrets to logs/args.
- [ ] BuildKit secret/SSH mounts used instead of `ARG`/`COPY` for credentials.
- [ ] Cache namespaces separate PRs from releases; untrusted writers cannot write to trusted caches.
- [ ] Network egress restricted to required repositories/mirrors; anomalies monitored.
- [ ] Builders/BuildKit/Docker Engine/CI actions and runner images patched/pinned per policy.
- [ ] Builds record commit/run/builder/toolchain identity and image digest.
- [ ] SBOM/provenance/signatures generated, stored, **and verified** per trust policy before deploy.
- [ ] Attestations do not leak secrets via build args (especially mode=max).
- [ ] Deployments use approved digests rather than only `:latest` tags.
- [ ] Plans exist to revoke keys/tokens, isolate builders, revoke affected artifacts, and rebuild cleanly.

### 23.4. Do not disable gates because pipelines are slow

If a gate fails due to an unpatched dependency, missing provenance, over-privileged token, or registry error, perform **triage and create an exception with an accountable owner, scope, justification, and expiration**—never silently set `continue-on-error: true` across security checks or drop signer verification. Emergency service recovery may need an expedited path, yet it must be audited.

## 24. Troubleshooting and decision table

| Symptom | Hypothesis | Controlled check | Action |
| --- | --- | --- | --- |
| Build context sends too many bytes | Insufficient `.dockerignore`, broad source directory | `docker buildx build --progress=plain`, review `COPY` and ignore patterns | Shrink context, add ignores, copy only needed files |
| Token appears in image history | `ARG`/`ENV` or `RUN` printed credentials | Review Dockerfile/history and logs in an authorized environment | Revoke token, use secret mounts, rebuild cleanly |
| Token appears in public provenance | `mode=max` recorded build arg | Check attestation + Dockerfile/build args | Rotate, remove secret ARG, use mounts; replace artifacts |
| Build with `required=true` reports missing secret | CI failed to pass secret ID or wrong source | CLI secret flag, job permissions | Pass secret via right channel for trusted job |
| `.dockerignore` excluded token yet `RUN` still reads it | Token explicitly passed via `--secret` | Review flags and RUN mounts | Expected behavior; review who is authorized to supply tokens |
| Image tag mismatches expected artifact | Tag changed or multi-platform mismatch | Registry digest/index/manifest | Deploy verified digest, record platform |
| `npm ci` fails with lock mismatch | Manifest/lockfile out of sync | PR diff and package manager version | Regenerate lockfile under review, do not auto-patch in CI |
| `npm audit` clean yet package malicious | No advisory yet, typosquatting/compromise | Source/maintainer/install scripts/trust | Review/allowlist/isolation; do not rely solely on scanners |
| `pip --require-hashes` reports hash mismatch | Different artifact/index/platform or tampered | URL/hash/lock source, trusted registry | Halt build, verify, do not remove hashes casually |
| Private package resolved from public registry | Wrong scope/index policy | Package manager config, resolved URLs | Pin index/source, use dedicated namespace |
| Base image changed despite unchanged Dockerfile | Used mutable tag | Resolved manifest digest and build logs | Pin digest and update under control |
| PR job accesses release registry | Over-privileged workflow token, shared runner | Permissions/context/runner audit | Block publish, split jobs, rotate credentials |
| Self-hosted CI compromised | Untrusted job ran on shared privileged host | Runner telemetry, leftover containers, access logs | Isolate, preserve evidence, rebuild clean runner |
| Trusted build reads PR cache | Wrong cache namespace/trust | `cache-from/cache-to`, platform cache policy | Separate caches, rebuild trusted without suspected cache |
| `--sbom` set yet absent in local `docker image inspect` | Exporter/image store doesn't retain attestations | Buildx driver, containerd store, registry index | Check exporter/push and attestation retrieval |
| Provenance has right source yet unknown builder | Attestation not policy-verified | Signer/issuer/builder identity and workflow | Reject artifact, rebuild in trusted pipeline |
| Runtime image lacks build tool packages in SBOM | Scanned final stage only | SBOM scope, multi-stage Dockerfile | Scan build contexts/stages as well |
| Build uses new token yet output unchanged | Cache hit; secret not in cache key | Cache diagnostics, build steps | Invalidate right step intentionally; do not put secret in ARG |
| Rootless builder treated as “fully isolated” | Confused rootless with cross-job isolation | Users, socket access, shared cache/workspace | Isolate jobs/daemons, withhold secrets |
| CI task times out when switched to offline build | Missing mirrored dependencies | Network/proxy/cache inventory | Prepare verified offline repo; do not disable TLS |
| Registry received unauthorized image push | Compromised release token/workflow | Registry audit, signatures, digests | Revoke credentials, block deploy, incident response |
| Signed commit/tag yet backdoor entered release | Signer compromised or weak review process | Approvals, key usage, source diff | Root-cause, independent review, key rotation |

## 25. Assessing maturity by verifiability

| Practice level | Signals | Remaining gaps |
| --- | --- | --- |
| Initial | Source manually reviewed, CI builds pass | Unclear deps/build runner/artifact identity |
| Input controlled | Protected branches, lockfiles, pinned base images | Builder/cache/secret boundaries incomplete |
| CI with trust separation | Isolated PRs, scoped release tokens, secrets properly handled | Artifacts lack end-to-end evidence |
| Evidenced | SBOM/provenance/signatures + immutable digests | Without verification at deploy, evidence is informational only |
| Enforced and recoverable | Admission policy verifies provenance/identity/source, update/rotation/incident drills | Still must manage new vulnerabilities, people, and platforms |

**This is an academic table for discussing improvements**, not an official SLSA tier scale or certification. Never equate “generated an SBOM” with “achieved supply-chain assurance”.

## 26. Self-check questions and exercises

**Q1.** Along what trust boundaries do protecting source, dependencies, and build runners differ? Name at least one risk for each.

**Q2.** Why can a validly signed image still contain malware?

**Q3.** Beyond `src/`, name at least five file types that can alter build results or privileges.

**Q4.** Why should CI workflows and `Dockerfile`s have review/CODEOWNERS rules similar to application source?

**Q5.** A PR from a fork can edit the Dockerfile. Should the PR job run on a persistent self-hosted runner with Docker socket and release tokens?

**Q6.** Why is `pull_request_target` combined with checking out and running untrusted PR code alongside secrets a risky pattern?

**Q7.** What type of evidence do `git rev-parse HEAD` and branch name `main` provide? Which identifies source more accurately?

**Q8.** Does `.gitignore` replace `.dockerignore` when running `docker buildx build .`?

**Q9.** If `.dockerignore` lists `.env`, can you guarantee that secret never appeared in any image, Git history, or logs?

**Q10.** Why does `COPY . .` increase risk compared to `COPY src/app.py ...`?

**Q11.** For remote Git build contexts, what is the risk of `?branch=main` vs. specifying a reviewed commit/checksum?

**Q12.** Explain dependency confusion and an important preventive configuration.

**Q13.** To what extent do lockfiles protect you? If an attacker edits a lockfile to point to a malicious package, can `npm ci` save you?

**Q14.** How does `npm ci` differ from `npm install` in controlling manifests/lockfiles?

**Q15.** Why shouldn't `npm ci --ignore-scripts` be applied blindly to every application?

**Q16.** What does digest-pinning a base image achieve, and why must the digest still be updated?

**Q17.** Distinguish version pinning, SHA256 checksums, signatures, SBOMs, and provenance.

**Q18.** Why is downloading a script via `curl URL | sh` a build-time supply-chain risk?

**Q19.** Why avoid passing a PAT via Dockerfile `ARG` or `ENV`?

**Q20.** What does BuildKit `--secret` guarantee, and what does it **not guarantee** against an untrusted `RUN` command?

**Q21.** What are the differences among build-time secrets, SSH mounts for Git, and runtime application secrets?

**Q22.** Why might a BuildKit secret be rotated while the build still reuses a cached step? What should you do if output depends on the secret?

**Q23.** Why must untrusted PRs not arbitrarily write to caches used by trusted release builds?

**Q24.** Does “running the entire build inside a container” isolate it from the host if the container has rootful Docker socket access?

**Q25.** Do ephemeral runners protect secrets already supplied inside the same job from malicious install scripts?

**Q26.** When should CI use read-only tokens, and when can push/attest/sign permissions be granted?

**Q27.** Why is relying solely on `:latest` insufficient for tracing release artifacts?

**Q28.** Does Buildx `--sbom=true --provenance=mode=min` achieve a SLSA level or prove an image is malware-free?

**Q29.** Why might a final multi-stage image SBOM omit all compilers/plugins executed during build?

**Q30.** An artifact has valid provenance, yet the builder identity is not on the allowlist. Can it be deployed?

**Q31.** Why does `--provenance=mode=max` increase secret-leak risk if pipelines pass credentials via `ARG`?

**Q32.** Why might `--load` on a classic image store fail to retain attestations like `--push` to a registry?

**Q33.** A new dependency shows zero CVEs in `npm audit`. Does that mean you can skip reviewing the package/maintainer/scripts?

**Q34.** If a publish token leaks into image history/provenance, is editing the Dockerfile and deleting the tag sufficient?

**Q35.** After suspecting build runner compromise, why isolate the builder/cache and produce new release artifacts in a clean environment?

**Q36.** State a minimal chain of evidence enabling deployers to verify an image truly came from approved source/builders.

### Answer hints

1. **Source:** who can merge/edit workflows; **deps:** which bytes/binaries are fetched and run; **runner:** under what privileges build code runs and which secrets/daemons/caches it holds.
2. Signatures confirm identity/integrity under trust policy; they do not prove source was reviewed or signer/builder wasn't compromised.
3. Dockerfile, CI workflows, Makefiles/scripts, `.dockerignore`, lockfiles, package hooks, submodules, codegen configs, release scripts.
4. They can directly execute code, supply secrets, modify build outputs, or bypass gates; blast radius can exceed an ordinary source file.
5. No. Untrusted PRs on persistent runners with sockets/release tokens risk exfiltration, host compromise, and persistence.
6. Privileged jobs can hold base-branch secrets/permissions while PR code can carry malicious shell commands; separate metadata handling from code execution.
7. `HEAD` full commit SHA identifies the exact revision; `main` is a mutable ref. Must also bind repo identity and verify source checkout.
8. No. `.gitignore` applies to Git; `.dockerignore` governs files in the Docker build context.
9. No. The file could have been committed earlier, logged, copied in an old build, or passed via another secret/context. Inventory, scan, and revoke if leaked.
10. Copying the whole context widens the surface of unintended files entering the image; explicit copies constrain inputs better.
11. Mutable branches can change commits; verified checksums/commits catch refs no longer pointing to the approved revision.
12. Resolver fetches a public package matching a private package's name; use scopes/namespaces, registry/index pinning, lookup policies, and proper credentials.
13. Lockfiles pin dependency resolution without evaluating package benignity; an accepted malicious lockfile remains malicious input.
14. `npm ci` demands lockfile consistency and never modifies it on install; `npm install` can resolve/update.
15. Some libraries need lifecycle scripts/native builds; ignoring scripts can break apps, so evaluate specific risks/toolchains.
16. Digests bind referenced bytes/indices, yet old digests can lack patches; update via PR/scan/test/review.
17. Version/lock controls selection; checksum checks bytes; signature binds identity; SBOM lists components; provenance describes build/source/materials per schema.
18. Scripts fetched from the network execute immediately in the builder, accessing available secrets/networks; remote content can change over time.
19. Can leak via layers/history/logs/provenance—not a safe channel for credentials; use secret mounts.
20. Secrets exist temporarily during the mounted step without entering the image automatically; **an authorized `RUN` command can still print, copy, exfiltrate, or write them to caches/outputs**.
21. Build secrets serve a Dockerfile step; SSH mounts pass an agent/socket per policy; runtime secrets enter **running containers** without needing build presence.
22. Secret values normally stay outside cache checksums; use no-cache/intentional invalidation, never turn tokens into build ARGs.
23. Caches can hold altered data or untrusted outputs, creating cache-poisoning/cross-job trust violations.
24. No. A rootful Docker socket allows requesting daemon operations on host resources; “containerized” is insufficient isolation.
25. No. Code inside the same job can read secrets supplied to it; never pass secrets to untrusted jobs.
26. PR validation uses read-only/no-secret tokens; publishing runs only from trusted/approved sources on isolated trusted builders with least-privilege, short-lived tokens.
27. Mutable tags do not identify exact content; use registry manifest/index digests bound to commits/runs/attestations.
28. No. Flags emit metadata; they do not prove the platform meets a SLSA level or that software is non-malicious.
29. Build dependencies exist only in the builder stage/context, while final image SBOMs may see only runtime packages; scan stages/contexts per policy.
30. No. Provenance must verify identity and policy; never accept unknown builders.
31. Mode max can record build arg values; tokens passed via ARG can leak via public attestations/metadata.
32. Attestations attach to image indices; classic Docker image stores lack full index/attestation retention, unlike OCI registries/compatible exporters.
33. No. Audits rely on advisory databases and miss malicious packages/0-days or account compromises.
34. No. Revoke/rotate tokens, investigate registry/cache/log/download scope, rebuild cleanly, replace artifacts, and assess affected users.
35. If the builder/cache was tampered with, rebuilding on the same environment can still be poisoned; preserve evidence, isolate, and rebuild on trusted infra.
36. Repository + approved commit + workflow revision + trusted builder identity + dependencies/materials + image digest + SBOM/provenance/signature verification and deployment policy pass.

## 27. Extended scenario exercises

### Scenario A — “Image is pinned so Dockerfile review isn't needed”

A team uses `FROM alpine@sha256:...`, yet the Dockerfile downloads an unversioned `install.sh` from a URL and runs it as root in the build stage. Identify the missing boundary.

**Hint:** digest pinning binds only the base image; the external script is a **new unpinned/unverified dependency** running with build privileges. Capture source/bytes/signatures, review, enforce network policy, and isolate the runner.

### Scenario B — “No secret in the image”

CI passes a cloud key as an `ARG` to fetch a private artifact. The final image lacks the key file. However, mode=max provenance was pushed to a public registry.

**Hint:** check build arguments/provenance, rotate the token, switch to `--secret`/short-lived credentials. Never treat a final filesystem scan as sufficient.

### Scenario C — “PR cache hit is super fast”

A trusted release job reads from a registry cache writable by every PR without verifying cache origin/permissions.

**Hint:** separate cache namespaces and write permissions by trust zone, isolate builders, re-verify artifact integrity/provenance, and rebuild without the suspected cache if needed.

### Scenario D — “Signed image from the wrong workflow”

An image has a valid signature under the organization's key, yet provenance shows the builder was an experimental workflow for forks; deployment was configured to verify only the signing key.

**Hint:** policy must verify **builder/workflow identity, source repo/commit, attestation subject digest, and approval**; a shared signing key alone is insufficient.

### Scenario E — “CI runner has no sudo”

The runner process runs as a non-root Linux user, yet belongs to the `docker` group and talks to a rootful Docker daemon over the socket.

**Hint:** the runner still wields powerful daemon privileges. Never equate removing `sudo` or using a non-root UID with builder isolation. Enforce host/VM isolation, restrict Docker API/secret access, and segregate jobs.

## Official references

- [Docker Docs — Build context and `.dockerignore`](https://docs.docker.com/build/concepts/context/): context sources, remote Git commit checks, ignore files, and named contexts.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `COPY`, `ADD`, `RUN --mount`, secret/SSH/cache mounts.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts, SSH mounts, and pre-flight Git authentication.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): minimal context, image pinning, and Dockerfile pattern choices.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): cache exporters and risks of storing secrets in caches.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): image attestations, SBOM/provenance, and exporter support.
- [Docker Docs — Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`mode=max` and risks of leaking build args.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): final/build stage SBOM scope, generation/inspection.
- [Docker Docs — Docker Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--secret`, `--ssh`, `--sbom`, `--provenance`, `--push`.
- [Docker Docs — GitHub Actions attestations](https://docs.docker.com/build/ci/github-actions/attestations/): generating SBOM/provenance in CI and mode/max caveats.
- [Docker Docs — GitHub Actions cache](https://docs.docker.com/build/ci/github-actions/cache/): cache policy, write restrictions, and cache poisoning.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): attack surface of Docker API/daemon and security controls.
- [GitHub Docs — Secure use reference for Actions](https://docs.github.com/en/actions/reference/security/secure-use): action SHA pinning, PR trust, and self-hosted runner risks.
- [GitHub Docs — Managing Actions settings](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository): organization/repository action policies.
- [npm Docs — npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci/): lockfile requirements and clean CI installs.
- [npm Docs — Dependency security auditing](https://docs.npmjs.com/auditing-package-dependencies-for-security-vulnerabilities/): scope and limitations of vulnerability audits.
- [pip Docs — Secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/): hash-checking mode and artifact controls.
- [Go Modules Reference](https://go.dev/ref/mod): module integrity, checksum database, and proxies.
- [SLSA specification](https://slsa.dev/spec/): build/source provenance, security tracks/levels, and trust requirements.
- [in-toto](https://in-toto.io/): supply-chain integrity/attestation framework.
- [Sigstore documentation](https://docs.sigstore.dev/): signing, identities, and artifact verification.

**Conclusion:** To protect the Docker supply chain, **(1) lock down source/workflow modification permissions and bind builds to reviewed commits; (2) control package registries, dependency trees, lockfiles, checksums/signatures, and base image digests; (3) isolate runners/builders and withhold secrets or Docker sockets from untrusted code; (4) pass build secrets via BuildKit mounts and separate caches by trust zone; (5) bind image digests to SBOM/provenance/signatures and enforce verification before deploy**. No single scanning tool or Buildx flag replaces that entire chain of controls. When an incident occurs, investigate **source, dependencies, build environments, caches, credentials, and published artifacts**, not just one line in a Dockerfile.
