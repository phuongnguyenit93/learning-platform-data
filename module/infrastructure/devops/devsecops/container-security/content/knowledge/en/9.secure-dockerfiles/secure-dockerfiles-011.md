# Reviewing Dockerfiles via Static Analysis and Image Testing

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Secure Dockerfiles  
> **Topic:** Reviewing Dockerfiles via Static Analysis and Image Testing  
>
> **Central Question:** A Dockerfile can pass linting rules while the resulting image still harbors secrets, runs as root, relies on a CVE-ridden base image, or crashes on a read-only filesystem. What must be verified **before build**, **after build**, and **during test execution** to reach an evidence-backed security conclusion?

## 1. Learning Objectives and Scope

A Dockerfile describes how to construct a container image, yet the final output depends on more than Dockerfile text alone. Base images, build context, remote packages, build arguments, secrets, toolchains, BuildKit/frontend versions, CPU architectures, and registry policies all shape the produced artifact.

**Static analysis** catches mistakes or anti-patterns in Dockerfiles and adjacent files *without running the application*. **Image testing** verifies that built images actually possess expected configurations, components, and runtime behavior. No single method suffices to confirm containers resist every attack vector.

After this lesson, learners can:

1. Distinguish Dockerfile linting, Docker Build checks, policy-as-code, secret scanning, image configuration inspection, vulnerability scanning, SBOMs, and runtime smoke/security tests.
2. Explain why **source Dockerfiles**, **build contexts**, **image layers/configs**, **registry artifacts**, and **running containers** are distinct inspection targets.
3. Apply Hadolint and Docker Build checks within their proper scopes; interpret rules, warnings, and version differences.
4. Audit `FROM`, `RUN`, `COPY`, `ADD`, `ARG`, `ENV`, `USER`, `WORKDIR`, `ENTRYPOINT`, `CMD`, `HEALTHCHECK`, and `SHELL` by risk.
5. Trace how secrets leak through build context, image layers, history, logs, or provenance.
6. Understand the benefits and limits of digest pinning, multi-stage builds, package version controls, `.dockerignore`, and BuildKit secret mounts.
7. Verify final image metadata: user, working directory, entrypoint, environment, labels, exposed ports, healthcheck, and image digest.
8. Design smoke tests verifying non-root, dropped capabilities, `no-new-privileges`, network isolation, and read-only root filesystems where supported.
9. Generate SBOMs and run vulnerability scans bound to **digests** and **platforms**, evaluating severities, policies, and false positives contextually.
10. Design release gates integrating provenance, signatures/attestations, registry policies, and rollback readiness.
11. Write evidence-based reports distinguishing **PASS / FAIL / UNKNOWN / NOT_APPLICABLE / ACCEPTED_EXCEPTION**.
12. Practice safely with lab images and audit CI pipelines without needing production Docker host privileges.

This lesson links across **DEVSECOPS_CONTAINER_SECURITY**: image design, SBOMs, CVE scanning, registry protection, Linux privilege restriction, secret hygiene, Pod/Kubernetes policies, runtime monitoring, and incident response.

## 2. Static Analysis and Image Testing Answer Different Questions

### 2.1. Four Levels of Evidence

| Layer | Target | Tools/Methods | Questions It Can Answer |
|---|---|---|---|
| **Source review** | Dockerfile, `.dockerignore`, CI, and build scripts | Code review, grep/secret scans, Hadolint, Docker Build checks | Are there obvious risky configs or syntax flaws? |
| **Build verification** | Build execution and metadata | BuildKit, build logs, reproducibility/provenance checks | Did the build succeed with intended inputs and target? |
| **Artifact assessment** | Image config, manifests, layers, package inventory | `docker image inspect`, SBOM, Trivy/Grype, signatures | What is actually inside the image, what are its defaults, and what findings exist? |
| **Runtime tests** | Test containers and runtime configuration | Restricted `docker run`, health/HTTP checks, integration, audits | Does the process run under least privilege and behave as expected? |

Beyond these four layers, **deployment verification** must inspect final Kubernetes PodSpecs, admission, resolved image digests, node kernels/runtimes, and runtime enforcement. A Dockerfile cannot configure Kubernetes RBAC or stop deployments from overriding `securityContext`.

### 2.2. Verification Pipeline Diagram

```mermaid
flowchart TD
    SRC["Dockerfile + source + lockfiles + build context"] --> SAST["Static: Hadolint / Build checks / secret scan / policy"]
    SAST --> BUILD["Build with approved builder"]
    BUILD --> ART["Image by digest + manifests/layers"]
    ART --> META["Inspect config and layers"]
    ART --> SBOM["SBOM + CVE/license scan"]
    META --> GATE["Security/quality gate"]
    SBOM --> GATE
    GATE --> TEST["Runtime smoke / negative security tests"]
    TEST --> SIGN["Signature, provenance/attestation"]
    SIGN --> DEP["Promote and deploy exact digest"]
    DEP --> RUNTIME["Admission, telemetry, drift, and incident response"]
```

Exact ordering between tests/scans/signing can vary per platform; what stays constant is **binding all evidence to the same artifact identity** and enforcing transparent blocking/remediation on failures.

### 2.3. Examples of False Conclusions

- “Hadolint PASS” **does not prove** the base image lacks CVEs.
- “BuildKit `--check` PASS” **does not prove** all Dockerfile instructions are safe.
- “Trivy found zero HIGH CVEs” **does not prove** zero malware, misconfigurations, secrets, or host kernel CVEs.
- “Dockerfile sets `USER 10001`” **does not prove** Kubernetes workloads run that UID if deployments override it.
- “Image ID starts with `sha256`” **does not prove** the signer or CI is trusted.
- “Container started cleanly” **does not prove** it survives `--read-only`, dropped capabilities, or production network policies.
- “One architecture passed tests” **does not mean** other child manifests in a multi-platform index pass.

The goal is not collecting green badges, but assembling **sufficient evidence to approve a release with understood risk**.

## 3. Threat Model: Dockerfiles Are Configuration Code Leading to Execution

### 3.1. Trust Boundaries During Builds

Dockerfiles are more than passive metadata. `RUN` invokes shells, package managers, build tools, and remote dependency downloads inside the build environment. Base images bring pre-existing users, shells, entrypoints, filesystems, and toolchains beyond the Dockerfile author's direct control.

Actors and assets:

| Component | Risk Surface | Potentially Affected Assets |
|---|---|---|
| Developer/PR | Modifies Dockerfiles and build scripts | CI jobs, artifacts, deployments |
| Base image publisher | Injects malicious packages/binaries or moves tags | Runtime images, build secrets if mis-scoped |
| Package registry | Dependency poisoning, compromised artifacts | Build outputs, SBOMs, credentials |
| CI runner/builder | Filesystem access, registry tokens, Docker sockets | Build hosts, caches, secret stores, sibling jobs |
| Build context | Source/`.env`/private keys accidentally sent to build | Secrets in layers/logs/caches |
| Image registry | Re-tagging, deletion, pushing, impersonation | Artifact identity, rollback readiness |
| Runtime deployment | Overrides user/capabilities/mounts | Host resources, workload data |
| Scanner/attestor | Coverage gaps, stale DBs, spoofed reports | False release confidence |

### 3.2. Typical Attack Chain

```mermaid
flowchart LR
    PR["PR edits Dockerfile / script"] --> CI["CI build job"]
    CI --> BUILDER["Builder with network and secrets"]
    BUILDER --> REG["Push image to registry"]
    REG --> K8S["Deploy workload"]
    V1["Untrusted base/package"] -. "Can execute at build time" .-> BUILDER
    V2["Missing .dockerignore"] -. "Sensitive files enter context" .-> BUILDER
    V3["Host Docker socket"] -. "Exposes management API" .-> CI
    V4["Unverified release digest"] -. "Artifact drift" .-> K8S
```

Reducing risk requires governing **input sources and builder privileges**—not merely setting non-root in the final image.

### 3.3. Keep Verification Low-Privilege

Static parsing and linting Dockerfiles should never demand `sudo` or rootful Docker daemons. When building/running is truly needed:

- Use approved **isolated lab or CI** builders/engines.
- Never mount production `/var/run/docker.sock` into untrusted jobs.
- Never pass `--privileged` just to make builds/labs “work.”
- Never mount home directories, SSH keys, or Kubernetes credentials into test containers.
- Never send raw logs containing secrets to unauthorized analysis platforms.
- Never run unverified-origin images on sensitive hosts just to test them.

## 4. Ordered Dockerfile Review Workflow

### 4.1. Eight Question Domains

1. **Origin:** which registry does `FROM` target, what tag/digest, and what trust/update policies apply?
2. **Build context:** what files reach the daemon/builder; does `.dockerignore` keep secrets out of context?
3. **Dependencies:** package versions/lockfiles, remote fetches, checksum/signature verification, OS/runtime packages?
4. **Build privileges:** do `RUN` shells/curls/scripts run as root, and are build secrets narrowly scoped?
5. **Artifacts:** does the final stage contain unneeded toolchains, package managers, caches, private data, or binaries?
6. **Runtime identity:** `USER`, `WORKDIR`, `ENTRYPOINT`, `CMD`, ports, volumes, file permissions?
7. **Runtime constraints:** does the image survive non-root, seccomp, NNP, read-only rootfs, and resource/network policies?
8. **Evidence:** are linter/checks, image inspect, SBOMs, CVE scans, test results, signed provenance, and artifact digests complete?

### 4.2. Finding Report Template

| Field | Example |
|---|---|
| Rule ID | `DF-SECRET-001` (illustrative internal ID) |
| File:line | `Dockerfile:18` |
| Control | Keep credentials out of images |
| Evidence | `ARG SERVICE_TOKEN` used in `RUN`/logs |
| Impact | Token may leak via history, layers, CI output, or attestations |
| Confidence | High / Manual review |
| Status | FAIL |
| Recommendation | BuildKit secret mount with scoped credentials |
| Owner | Service/Platform |
| Retest | Inspect image/history, secret-scan artifacts and logs, rebuild from trusted source |

Never conclude **a token was publicly exposed** solely from a rule ID. Trace everywhere the secret traveled, rotate keys if exposure is plausible, and document exact evidence.

## 5. Hadolint: Dockerfile Linter Integrated with ShellCheck

### 5.1. What Is Hadolint?

**Hadolint** lints Dockerfiles against best-practice rules and pipes shell expressions in `RUN` through **ShellCheck** to catch common shell bugs. It gives fast feedback in editors and CI prior to building.

Hadolint **does not** automatically audit final image CVEs, runtime capabilities, signing/provenance, or registry IAM. Findings depend on tool version and enabled rules/configs.

### 5.2. Local File Inspection Commands

Where Hadolint is installed/approved by the organization:

```bash
hadolint --version
hadolint Dockerfile
```

CI pipelines can fail builds at specific severity thresholds; reconcile syntax and rule sets against the **installed Hadolint version**. Never pull `latest` from arbitrary URLs or run `curl ... | sh` to install linters.

### 5.3. Typical Rule Categories

| Category | Anti-Pattern | Rationale |
|---|---|---|
| Base image | `FROM ubuntu:latest` | Mutable, unclear version, unpinned digest |
| Package install | `RUN apt-get install ...` without paired update and cleanup | Unstable caches and package state |
| Shell | `RUN curl URL \| sh` | Pipeline masks errors; unverified remote code execution |
| Paths | `RUN cd /app && ...` instead of `WORKDIR` | Harder to reason about across layers |
| File copies | `ADD` for ordinary local files | `ADD` carries extra semantics; prefer `COPY` |
| User | Final image defaults to root | Root increases blast radius upon app RCE |
| Runtime args | Shell-form entrypoint causing signal/arg issues | Breaks signal forwarding/PID 1 in some apps |

Frequent Hadolint IDs include `DL3006` (base tag), `DL3007` (`latest` tag), `DL3008` (pin apt packages), and `DL3009` (clean apt lists). **Never treat IDs or severities as universal constants**: verify against your active Hadolint version and corporate policy.

### 5.4. Rules Are Not Standalone Truths

For example, `DL3008` favors pinning exact package versions for reproducibility. Yet freezing versions indefinitely accumulates CVEs after distro patches release. Maintain **dependency update schedules** and follow vendor advisories rather than oscillating between “pin forever” and “always pull latest.”

Justified exceptions work when toolchains/distros use alternate locking/update workflows; record rationale, owner, and review date.

### 5.5. Should Rules Be Ignored?

Sometimes a rule is overly broad or incompatible with an app's architecture. Hadolint allows per-file/repository ignores per version syntax, provided you:

- Document **why** the rule does not apply.
- Fix the Dockerfile first before ignoring.
- Never silence whole rule sets just to turn CI green.
- Attach an exception owner and review deadline.
- Re-evaluate whenever Dockerfile/base versions upgrade.

**Anti-pattern:** defining linter PASS by disabling all high-severity rules. That proves only that the tool went quiet—not that risk fell.

## 6. Docker Build Checks: Checking Dockerfiles Before Building Images

### 6.1. BuildKit's Built-In Dockerfile Checks

Docker BuildKit/Buildx includes **Dockerfile build checks** flagging stage naming, instruction casing, undefined `ARG`/variables, `SecretsUsedInArgOrEnv`, and syntax/semantic warnings per frontend version.

In environments with compatible Docker Buildx:

```bash
docker buildx version
docker buildx build --check .
```

Some Docker CLI versions also support:

```bash
docker build --check .
```

This checks build definitions; **it is not equivalent to a full image build or runtime test**. Verify supported flags/behaviors against your Dockerfile frontend and Buildx version. It reads build context without executing `RUN` steps or pushing artifacts.

### 6.2. Example Conditions Flagged

```dockerfile
FROM alpine:3.21 as runtime
ARG SECRET_TOKEN
ENV API_TOKEN=$SECRET_TOKEN
WORKDIR /app
CMD ["sh", "-c", "echo ready"]
```

Two review points stand out:

- `ARG`/`ENV` using secret-like names triggers `SecretsUsedInArgOrEnv`; this is a **heuristic**, not proof a live token was passed.
- Mixing lowercase `as` with uppercase `FROM` triggers style warnings like `FromAsCasing`.

Even if warnings do not fire, **never pass secrets through `ARG`/`ENV`** in general, as values leak into image metadata/history/logs or provenance. Use BuildKit secret mounts instead.

### 6.3. Comparing Hadolint and BuildKit Checks

| Criterion | Hadolint | Docker Build Checks |
|---|---|---|
| Requires daemon / image build? | Normally no | Skips full build, yet needs compatible Docker Buildx/frontend |
| Target | Dockerfile best practices, select shell issues | Dockerfile frontend syntax/semantics and BuildKit lint rules |
| ShellCheck | Built in within supported scope | Does not replace full ShellCheck |
| Detects CVEs in final image? | No | No |
| Proves non-root runtime user? | Not automatically | No |
| Usable as CI gate? | Yes | Yes |
| Depends on tool version? | Yes | Yes |

Combining both expands static coverage, while still needing image inspect, vulnerability scanning, and runtime testing.

## 7. Auditing `FROM`, Base Images, and Digest Pinning

### 7.1. Why Base Images Are Critical Dependencies

Base images supply filesystems, binaries, OS packages, runtime libraries, and defaults such as `USER`, `SHELL`, and `WORKDIR`. A clean-looking Dockerfile inherits major risk if its base image:

- Comes from untrusted publishers/registries.
- Contains known CVEs or reaches EOL.
- Embeds unwanted entrypoint/background behaviors.
- Relies on mutable tags without pipeline digest pinning.
- Lacks manifests for your cluster's CPU architecture.
- Lacks provenance or corporate approval.

### 7.2. Tags Mutate; Digests Identify Objects

Reference example:

```dockerfile
# Unpinned example:
FROM python:3.13-slim
```

Digest-pinned version:

```dockerfile
# DO NOT run verbatim: replace placeholder with verified digest.
FROM python:3.13-slim@sha256:<REAL_BASE_INDEX_OR_MANIFEST_DIGEST>
```

Digest pinning stops base tag drift between builds, yet **never auto-applies patches**. Automate PRs to bump digests, re-test/re-scan, and release updated final images.

### 7.3. Never Confuse Image ID with Registry Digest

A Docker image ID typically hashes the **image configuration**, whereas `repository@sha256:...` points to a **manifest or index**. Sharing a `sha256` prefix does not make them the same object.

```bash
docker image inspect python:3.13-slim --format '{{.Id}}'
docker image inspect python:3.13-slim --format '{{json .RepoDigests}}'
```

These inspect locally cached images; verify registry digests directly against the registry at release time. For multi-platform indexes, one top-level digest maps to multiple child manifests; scan/test every deployed platform.

### 7.4. Immutable Base Digests Do Not Prove Safety

- You could have pinned a malicious image.
- Fresh CVEs emerge after the pinning date.
- Registries may garbage-collect/delete objects, breaking pulls.
- Bases are only part of the build; `RUN` and `COPY` still introduce malware/secrets.
- Signatures/provenance require trust policies—digests alone cannot replace them.

**Goal:** pin approved artifacts, verify provenance, and **maintain an update workflow**.

## 8. Auditing `RUN`, Package Managers, and Network Downloads

### 8.1. Build-Time Execution Risks

`RUN` executes commands during image construction. Altered inputs/commands inject malware into final artifacts or abuse build runner privileges. Typical hazards:

- `curl URL | bash` / `wget URL | sh` executing unverified scripts.
- Fetching binaries via mutable URLs/tags without checksums/signatures.
- Leaving package versions/lockfiles unlocked.
- Running untrusted package postinstall scripts as root.
- Fetching dependencies over plaintext HTTP without transport checks.
- Mismatched install and cache cleanup commands.
- Printing secrets in build logs via `set -x`, `echo`, or tool errors.
- Pulling toolchains/caches across mismatched runner trust domains.

### 8.2. APT Anti-Pattern Example

```dockerfile
# FOR REVIEW ONLY, NOT RECOMMENDED.
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y curl ca-certificates
```

Issues:

- Unpinned base tag.
- Split `apt-get update` and `apt-get install` layers skewing cache consistency.
- Package list caches left uncleaned inside the same instruction.
- Unclear whether installed packages are minimal.
- Unlocked package versions; repeatability depends on repo snapshots/vendor policies.
- Missing runtime `USER` and final artifact hygiene.

### 8.3. Basic Improvement Pattern

```dockerfile
# ILLUSTRATIVE ONLY — production still requires base pinning and package snapshot control.
FROM debian:bookworm-slim

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

Fits Debian-based images; **never run `apt` on Alpine/Distroless**. Where pipelines mandate strict package pinning, pair exact versions or repo snapshots with patching and vendor backport tracking. Never install packages “for debugging convenience” into production final images.

### 8.4. Shell Pipelines and `pipefail`

Shell pipeline pattern:

```dockerfile
# Anti-pattern: wget errors can be masked by shell pipeline semantics.
RUN wget -qO- https://example.invalid/install.sh | sh
```

Even with `set -o pipefail` in supporting shells, executing unverified remote scripts remains risky. Enforce:

1. Allowlisted download sources.
2. Verified TLS transport and server identity.
3. Artifact pinning via digests/checksums or verified signatures.
4. Reviewed toolchains/scripts running outside privileged builders.
5. Least-privilege credentials scoped to exact jobs/steps.
6. Build logs/provenance omitting secrets.

**Note:** `/bin/sh` in many base images (like `dash`) lacks `pipefail`; linters and Dockerfiles must match the real shell. Switching the whole image shell just to quiet a warning can shift behavior—prefer splitting download and explicit checksum checks cleanly.

## 9. `.dockerignore` and Build Context Security

### 9.1. Build Context Is Exposed to the Builder

With `docker build .`, build context ships the source directory per Dockerfile/frontend scope minus ignored patterns. If that directory holds `.env`, SSH keys, backups, or credentials, they **enter the context**; an overly broad `COPY . .` writes them into image layers.

Build contexts also originate from Git, remote URLs, or named contexts with differing collection and exclusion rules. Audit the **exact context supplied by CI**, not just the Dockerfile.

### 9.2. Helpful `.dockerignore` Template

```dockerignore
.git
.env
.env.*
*.pem
*.key
*.p12
**/.aws
**/.ssh
node_modules
coverage
dist
tmp
*.log
```

**Illustrative** template—adapt per project. Never paste blindly if apps package `dist` or keep benign `.env.example` files. Also watch for `Dockerfile.dockerignore` overrides whose precedence varies by Docker version and build path.

### 9.3. `.dockerignore` Is Not a Secret Manager

- Broken patterns let files slip through; test contexts empirically.
- Secrets `COPY`'d into a layer and deleted via `RUN rm` persist in layer history.
- Credentialed steps need BuildKit secret/SSH mounts instead of `ARG`/`ENV`.
- Source repos/history/CI logs require independent secret scanning.
- Absence from the final filesystem **never proves** files stayed out of build caches, history, provenance, or logs.

**Practical controls:** review `.dockerignore` + scan repos/contexts + use secret mounts + inspect image artifacts + isolate builder/cache trust domains.

## 10. Secrets: `ARG`, `ENV`, `COPY`, and BuildKit Secret Mounts

### 10.1. Classic Anti-Pattern

```dockerfile
# DO NOT DO THIS: credentials in build args or image metadata.
ARG NPM_TOKEN
ENV NPM_TOKEN=$NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken=$NPM_TOKEN
```

Secrets in `ARG`/`ENV` leak into image config, layer history, logs, or build metadata/provenance depending on builder and CI. Removing them in a later stage does not scrub previously committed layers.

### 10.2. BuildKit Secret Mount Example

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./

# Secret exists strictly during this RUN step.
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build
```

Illustrative snippet needing project-specific stages, npm scripts, and app layout—not a complete production Dockerfile. CI supplies the secret `npmrc` file:

```bash
# Run only on approved lab/CI builders; never print raw file to logs.
docker buildx build \
  --secret id=npmrc,src=/secure/ci/npmrc \
  --tag approved-registry.example.invalid/team/app:ci-123 \
  .
```

`/secure/ci/npmrc` and hostnames are placeholders; never run verbatim. Secret mounts live only inside that `RUN` step and **do not commit as layers by default**. Still, build scripts can **write/print secrets to outputs**, so monitor logs and scan final artifacts.

### 10.3. When SSH Is Needed to Fetch Dependencies

BuildKit supports SSH forwarding (`RUN --mount=type=ssh` with `docker buildx build --ssh ...`), avoiding baking private keys into images. Even so:

- SSH agents/user keys remain sensitive CI job privileges.
- Expose only to trusted builders/steps.
- Enforce known-hosts/server identity verification.
- Never set `StrictHostKeyChecking=no` to bypass verification.
- Never expose release signing/publishing SSH keys to untrusted PR builds.

### 10.4. If Secrets Leak into an Image

1. **Revoke/rotate** credentials immediately rather than merely editing the Dockerfile.
2. Audit layers, image config, caches, registries, scan artifacts, and CI logs for exposure.
3. Track tags/digests pushed or replicated across registries.
4. Purge/revoke per policy and retention, **without assuming deleting tags deletes old blobs immediately**.
5. Rebuild from trusted sources using secret mounts.
6. Verify clean artifacts, triage incident evidence, and strengthen detections.
7. Document root cause and owners without pasting raw secrets into tickets.

## 11. Final Image: User, Filesystem, Process, and Least Privilege

### 11.1. `USER` Is Necessary Yet Insufficient

Dockerfiles omitting `USER` inherit the base image's user or root depending on base. Root containers widen impact upon RCE, compounded if deployments add capabilities, host mounts, or sockets.

```dockerfile
WORKDIR /app
USER 10001:10001
ENTRYPOINT ["/app/server"]
```

However:

- UID/GID must hold read/execute rights on binaries/configs.
- Writable directories need scoped owners/modes—never `chmod 777`.
- Processes should bind high ports (e.g., 8080) unless exceptions are justified.
- Kubernetes Pod `securityContext` can override Dockerfile `USER`.
- Rootless daemons differ from non-root container processes; neither replaces the other.
- `USER 10001` alone does not block `--privileged` or Docker socket mounts.

### 11.2. Read-Only Root Filesystems

`readOnlyRootFilesystem: true` in Kubernetes or `docker run --read-only` blocks writes to the container rootfs. Apps may still legitimately write to:

- `/tmp` or caches.
- PID files or Unix sockets.
- Upload or runtime state directories.
- Runtime-generated certificates/CA caches.

Identify **exact required write paths**, mounting bounded `tmpfs` or scoped volumes with matching owners instead of making the whole rootfs writable to dodge startup errors.

### 11.3. `ENTRYPOINT` and `CMD`

JSON exec form:

```dockerfile
ENTRYPOINT ["/usr/local/bin/server"]
CMD ["--port", "8080"]
```

Exec form normally delivers signals directly to the main process, aiding graceful `SIGTERM` shutdown when handled cleanly. However:

- Exec form can still invoke shells if written `["sh", "-c", "..."]`.
- Processes may still need an init for zombie reaping or signal forwarding.
- `CMD` and `ENTRYPOINT` remain overridable by runtimes/Pod specs.
- Having a healthcheck does not prove zero vulnerabilities.

### 11.4. `EXPOSE` and Networking

`EXPOSE 8080` is descriptive metadata and **never publishes ports** to hosts or the Internet. Writing `EXPOSE 80` in a Dockerfile neither grants permission to bind port 80 as non-root nor guarantees rootless execution succeeds.

Verify network policies at **deployment**: port bindings, firewalls, NetworkPolicies, ingress/TLS, and egress rules.

### 11.5. Runtime Audits Must Separate Image Config from Container Config

| Check | Image Default | Can Runtime Deployment Override? |
|---|---|---|
| `Config.User` | Default UID/GID | Yes, via `docker run --user` or Pod `securityContext` |
| `Config.Entrypoint/Cmd` | Process command | Yes, via runtime args/command |
| `Config.Env` | Image environment | Yes, Pod `env`/`envFrom`; yet image env persists in artifact |
| `WorkingDir` | Working directory | Yes, per runtime config |
| `ExposedPorts` | Port metadata | Publishing/Service/Ingress governs exposure |
| `Healthcheck` | Default health logic | Runtime/orchestrator can override or use probes |
| `Volumes` | Volume mount metadata | Concrete runtime mounts can change |
| `RootFS layers` | Image bytes | Container writable layer and mounts added at launch |

**Never judge production security solely from Dockerfiles; audit final images and rendered Pod/Compose manifests.**

## 12. Multi-Stage Builds and Reducing Final Image Attack Surface

### 12.1. Why Separate Builder from Runtime?

Build stages need compilers, package managers, headers, VCS clients, shells, and test tools unneeded in production. **Multi-stage builds** copy strictly selected outputs into the final runtime stage.

```mermaid
flowchart LR
    SRC["Source + lockfiles"] --> B["Builder stage: compiler, package manager, test tools"]
    B --> TEST["Tested build artifacts"]
    TEST --> R["Final runtime stage: binary + needed runtime libs"]
    R --> I["Image config: USER, ENTRYPOINT, WORKDIR"]
    I --> DEP["Deployment: seccomp, NNP, volumes, network policy"]
    B -. "Does not auto-copy full toolchain" .-> R
```

Trimming size and components shrinks attack surface, yet **small images do not equal CVE-free images**. Final artifacts can still carry exploitable binaries or secrets copied across.

### 12.2. Go Multi-Stage Example

```dockerfile
# syntax=docker/dockerfile:1

# ILLUSTRATIVE ONLY: production requires digest-pinning base images.
FROM --platform=$BUILDPLATFORM golang:1.24 AS builder
WORKDIR /src

ARG TARGETOS
ARG TARGETARCH

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM alpine:3.21
COPY --from=builder --chown=10001:10001 \
    /out/server /usr/local/bin/server

USER 10001:10001
WORKDIR /
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/server"]
```

**Preconditions:** source must provide `./cmd/server` and work with `CGO_ENABLED=0`; otherwise builds fail appropriately. Alpine final stage tracks target platform on multi-platform builders; scan both amd64 and arm64 children if deploying both.

### 12.3. Multi-Stage Verification Checks

- Every `FROM` uses trusted sources with pin/update workflows.
- Builders lack signing keys or registry admin tokens except where strictly required.
- No `COPY --from=builder /` or wholesale build-tree copying into runtime.
- Keep only binaries and strictly required runtime libs/assets.
- Build outputs carry proper owners/modes for unprivileged UIDs.
- Secrets mount briefly without leaking into outputs.
- Compiler target architecture matches final runtime platform.
- Runtime images pass smoke tests on target OS/architecture.
- SBOMs/scans target the **final image**, not solely the builder stage.

### 12.4. Distroless and `scratch`

Distroless or `scratch` bases strip toolchains, shells, and package managers from final filesystems. However:

- **Lacking a shell does not guarantee absolute safety**; binaries can still hold vulnerabilities.
- Some scanners need extra dependency metadata; missing scan coverage is not PASS.
- Shell-less distroless cannot run `docker run image sh -c ...` probes directly.
- Account for CA certificates, timezones, NSS/user identities, dynamic libraries, and health checks per app.
- Use **governed debug variants or ephemeral debug workflows** rather than adding shells and root into production images.
- Dynamic binaries copied to `scratch` fail startup without loaders/shared libs.

## 13. Pre-Build Source and Build Context Checks

### 13.1. Before Running Linters

Inspect adjacent inputs:

| File/Artifact | What to Audit |
|---|---|
| Dockerfile | Instructions, stages, base refs, network downloads, users, secrets |
| `.dockerignore` | Excludes `.git`, `.env`, keys, build artifacts, unneeded files? |
| Lockfiles | Dependency versions/integrity, consistency with manifests |
| Build scripts | What code/network runs in `RUN`? Could secrets log? |
| Package configs | Registry domains, TLS verification, scoped tokens, signature/checksum rules |
| CI job configs | Builder trust, socket access, credentials, permissions, PR triggers |
| Registry policies | Allowed repositories, immutable tags, signing, retention |
| Deployment manifests | Runtime identity, capabilities, mounts, networking, image digests |

### 13.2. Source Scanning Differs from Dockerfile Linting

A Dockerfile with:

```dockerfile
COPY . /app
```

can pass lint rules yet copy private keys if `.dockerignore` lacks matching rules. Conversely, secret scanners may flag dummy test values; triage findings carefully without printing raw tokens in logs.

If `RUN` installs unpinned packages, linters may warn without seeing what packages arrive next month. Pair linters with integrity checks and artifact SBOM/scans.

### 13.3. Auditing Build Context Independently

Helpful questions:

1. What is the true context root in the CI `docker build PATH` command?
2. Are named contexts, remote Git contexts, or external `COPY --from` used?
3. Do Dockerfile-specific ignore files apply?
4. Do pre-build generated artifacts pollute or bloat the context?
5. Are secret files sitting in the source tree—and if so, why?
6. Do Docker build logs print credentialed URLs or sensitive filenames?
7. Where does builder cache live, and who can read/import it?

Distinguish **sent in context**, **copied into a layer**, **written to cache/logs**, and **present in final image**—connected yet distinct states.

## 14. Post-Build Config Inspection with `docker image inspect`

### 14.1. Why Image Config Is Independent Evidence

The Dockerfile is source code. Built images can reflect:

- A different Dockerfile.
- A different build target/stage.
- A shifted base tag.
- Different build args.
- A different platform.
- Pipeline-injected modifications.

**Inspecting the actual built image** confirms real user, entrypoint, env, workdir, ports, and labels inside the artifact.

### 14.2. Common Inspection Commands

With lab image `secure-lab:review`:

```bash
docker image inspect secure-lab:review --format '{{.Id}}'
docker image inspect secure-lab:review --format '{{json .RepoDigests}}'
docker image inspect secure-lab:review --format '{{.Config.User}}'
docker image inspect secure-lab:review --format '{{.Config.WorkingDir}}'
docker image inspect secure-lab:review --format '{{json .Config.Entrypoint}}'
docker image inspect secure-lab:review --format '{{json .Config.Cmd}}'
docker image inspect secure-lab:review --format '{{json .Config.Env}}'
docker image inspect secure-lab:review --format '{{json .Config.ExposedPorts}}'
docker image inspect secure-lab:review --format '{{json .Config.Healthcheck}}'
```

`Config.Env` reveals secrets if `ENV` was misused. **Never paste unredacted outputs** into public CI logs or tickets. These read local metadata; confirm you target the right Docker context/daemon.

### 14.3. Concise Summary Format

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Cmd={{json .Config.Cmd}}'
```

Quickly catches:

- Empty or `0` `Config.User` needing default-privilege review.
- Misconfigured working directories.
- Unexpected shell-form commands/entrypoints.
- Missing provenance labels.
- Architecture mismatches against target platforms.

Understand rootless stores, Kubernetes overrides, and distroless conventions: do not auto-fail numeric UIDs lacking usernames when policy permits numeric IDs.

### 14.4. Image Config vs. OCI Manifest Digest

`docker image inspect .Id` gives the image config digest, whereas `repository@sha256:...` references image manifests or indexes. Multi-platform top-level index digests contain distinct `amd64`/`arm64` child manifests.

Record distinctly:

```text
Registry/repository:
Top-level manifest/index digest:
Platform OS/arch/variant:
Resolved child digest:
Local image ID/config digest:
Image config USER/ENTRYPOINT/CMD:
Build job/commit/UTC timestamp:
```

Never mix digest types as if they meant the same thing.

## 15. Analyzing Image History, Layers, and Historical Data

### 15.1. Reading History to Spot Risks

```bash
docker image history --no-trunc secure-lab:review
```

Displays step/layer metadata known to Docker; **not necessarily a complete record of every command/file across the entire build graph**. Watch for:

- `ARG PRIVATE_TOKEN` or `ENV PASSWORD=...`.
- Broad `COPY . .` from large contexts.
- `RUN curl ...` pulling unchecksummed scripts.
- `RUN echo token ...` or `npm config set` embedding credentials.
- `COPY --from=builder` pulling directories that may harbor private keys.
- `RUN rm secret` deleting a file copied in an earlier layer.

**When detecting real secrets, never print raw values in reports.** Log redacted paths/finding classes, secure logs per incident policy, and rotate secrets promptly.

### 15.2. Does Deleting in a Later Layer Actually Remove Data from Artifacts?

Anti-pattern:

```dockerfile
# DO NOT DO THIS
COPY credentials.json /app/credentials.json
RUN rm /app/credentials.json
```

In layered filesystems, the prior layer retains the file's bytes even though the merged final rootfs hides it. Scanners inspecting only merged rootfs miss secrets buried in raw blobs; tooling must scan layer history/metadata or OCI layer blobs properly.

**Remediation:** keep secrets out of context/images, use BuildKit secret mounts, rebuild from trusted sources, revoke credentials, and retire old distributed artifacts.

### 15.3. Image Layers Differ from Container Writable Layers

Modifying/destroying a running container never edits immutable registry image digests. When sensitive data enters an image layer:

- Deleting files at container startup does not clean registry artifacts.
- Mounting volumes over files or running `rm` in containers never changes the image digest.
- Re-tagging a newer image never deletes older blobs automatically.
- Audit retention/garbage collection/mirrors and rotate exposed secrets.

### 15.4. Why Layer Audits Need Multiple Lenses

Combine:

1. Source/build-context secret scans.
2. Image history/config reviews.
3. Layer-aware content scans where appropriate.
4. SBOM/package inventories.
5. CI/build cache and log reviews.
6. Registry/retention/pull audits during incidents.

Never assert “grepping the container filesystem found no secrets, so none ever leaked.”

## 16. Post-Build Vulnerability Scanning: Scan the Exact Artifact

### 16.1. Purpose and Scope

Vulnerability scanners identify OS packages, release metadata, and app dependencies, matching them against CVE/advisory databases. Many also check misconfigurations/secrets/licenses depending on mode and version.

Two widely used tools:

- **Trivy:** container vulnerability scanning, also checking misconfigurations, secrets, and SBOMs per mode/version.
- **Grype:** vulnerability scanning for container images, SBOMs, and supported artifacts.

Use approved tool versions, keep vulnerability databases fresh, and retain logs. **Never** treat raw output from any unconfigured scanner as a policy gate by itself.

### 16.2. Reference Scan Commands

Assuming lab image built:

```bash
trivy version
trivy image secure-lab:review

grype version
grype secure-lab:review
```

Run in authorized environments, as scanners fetch/update DBs, inspect local daemons/registries, and generate traffic. For real releases, scan **release/child digests** rather than mutable tags.

### 16.3. Triaging Findings by Category

| Outcome | Action Required |
|---|---|
| Fixable HIGH/CRITICAL CVE | Verify package/advisory and prioritize updating |
| Vendor-backported CVE | Check distro advisories to avoid false positives based solely on upstream version strings |
| Unreachable CVE | Triage by usage/exposure; never suppress permanently |
| Unrecognized packages | Supplement with SBOM/build metadata/manual review; never mark PASS |
| Missing/stale scanner DB | Mark `UNKNOWN`/blocked per policy; never assume clean |
| Unscanned ARM64 child | Never substitute an AMD64 scan report |
| Scanner flags secret | Handle sensitively, redact raw values, rotate if at risk |
| Zero CVEs reported | Does not prove zero malware, logic bugs, or host kernel CVEs |

### 16.4. Severity-Gating Commands and Caveats

On compatible Trivy versions:

```bash
trivy image \
  --severity HIGH,CRITICAL \
  --exit-code 1 \
  secure-lab:review
```

Exits non-zero in CI on matching severities; **does not guarantee** complete coverage if default scanner settings omit checks. Pin Trivy version and policy, handle DB/network errors fail-closed, preserve reports, and avoid indiscriminate ignore flags.

### 16.5. Image Scanners Do Not Assess the Host Kernel

Linux container images omit the node's Linux kernel. Therefore:

- Image package/CVE findings cover one layer only.
- Node kernel, `containerd`, `runc`, Docker daemon, and CNI/host drivers require separate patching.
- Runtime capabilities/`hostPath`/Docker sockets need independent policies.
- Kernel-syscall CVEs require evaluating node user namespaces/seccomp/LSMs and host exposure.

## 17. SBOMs, Licenses, and Components Hidden from the Dockerfile

### 17.1. Why SBOMs Matter

A Dockerfile saying `FROM debian:bookworm-slim` and `COPY --from=builder /out/server` omits:

- Every shared library inherited from the base.
- Transitive dependencies across npm/pip/Go.
- Native addons and vendored binaries.
- Package architectures, sources, and advisories.
- Compilers/toolchains/build dependencies affecting the supply chain.
- Artifacts fetched dynamically inside `RUN`.

**SBOMs (Software Bill of Materials)** inventory components and dependency trees within tool capabilities, while still carrying coverage limits.

### 17.2. Generating an SBOM with Syft

Where Syft and image read access are authorized:

```bash
syft version
syft secure-lab:review -o cyclonedx-json
```

Saving locally in a lab:

```bash
syft secure-lab:review -o cyclonedx-json > sbom-lab.json
```

Creates an output file inside the learner's lab workspace (**no need to run this on documentation hosts**). SBOMs can reveal package names, internal modules, or URLs—store and share per policy.

### 17.3. Auditing SBOM Completeness

| Attribute | Question |
|---|---|
| Artifact identity | Which image/index/child digest does the SBOM bind to? |
| Platform | Does it distinguish `linux/amd64` vs. `linux/arm64`? |
| Source | Did data come from image filesystem, lockfiles, build provenance, or attestations? |
| Format | Which SPDX/CycloneDX version, and is schema valid? |
| Coverage | Were native binaries/vendored dependencies missed? |
| Scanner version | Which tool version and DB timestamp generated it? |
| Completeness | Are missing package DBs flagged UNKNOWN/manual? |
| Authenticity | Do SBOM/attestations carry valid subject signatures from trusted issuers? |

An SBOM itself is **not a CVE report**; it is a foundational input for tracking risk and dependencies.

### 17.4. Multi-Platform Images

An OCI index points to multiple child manifests. An SBOM generated from an AMD64 child **does not cover ARM64**. Buildx attestations/provenance may appear alongside manifests in indexes (sometimes labeled `unknown/unknown`); distinguish metadata entries from runnable platform images.

Release gates should enumerate **every runnable child digest** and require matching SBOMs/scans/tests across deployment scope.

## 18. Runtime Smoke Tests: Verifying Behavior Linters Cannot See

### 18.1. What Is a Smoke Test?

Smoke tests run the image in an **approved isolated environment** verifying at minimum:

- Container starts cleanly with expected exit codes.
- Entrypoint/process handles arguments and signals.
- Runtime UID/GID matches policy.
- Needed files/configs are readable; writable directories hold proper permissions.
- App needs no root, `privileged`, or Docker sockets.
- Endpoints/health checks respond properly.
- App works with a read-only root filesystem if required.
- App works with dropped capabilities, `no-new-privileges`/seccomp, and restricted network.
- CPU/memory/PID usage stays within smoke-test budgets.

Smoke tests do not replace integration testing, pentesting, fuzzing, or production monitoring. **Images passing smoke tests can still harbor logic bugs or CVEs.**

### 18.2. Simple Non-Root Lab Image

Self-testable Dockerfile:

```dockerfile
# Dockerfile.lab - FOR LAB USE ONLY
FROM busybox:1.36

WORKDIR /tmp
USER 10001:10001

CMD ["sh", "-c", "id; echo security-smoke-ok"]
```

Uses `busybox:1.36` for readability; real releases must pin base digests and scan per platform. Because it invokes `sh` in BusyBox, **this test pattern does not fit shell-less distroless**. `WORKDIR /tmp` and UID 10001 fit a read-only print command writing zero files.

### 18.3. Build and Run on Lab Docker Engine

```bash
# Run only after creating Dockerfile.lab in an authorized lab workspace.
docker build -f Dockerfile.lab -t secure-lab:review .

docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  secure-lab:review
```

**Expected:** prints `id` and `security-smoke-ok`, exiting 0. If rootless engines/cgroup delegation reject a specific limit flag, document the runtime limitation and adjust deliberately—never drop all controls or add `--privileged`.

### 18.4. Inspecting Evidence

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}'

docker image history --no-trunc secure-lab:review
```

`User=10001:10001` does not suffice across all workloads as runtimes can override it. With `--rm` containers exiting immediately, verifying live PID 1/capabilities requires inspecting while running or using authorized lab test instrumentation.

## 19. Negative Tests: Proving Disallowed Actions Fail

### 19.1. Positive vs. Negative Tests

- **Positive test:** app starts and works under intended minimal privileges/resources.
- **Negative test:** when requesting privileges outside policy, operations fail as expected.

Both are essential. Testing solely “does the app start” lets root/privileged images pass every smoke test.

### 19.2. Checking Effective UID

Using the BusyBox lab image above:

```bash
docker run --rm --network none secure-lab:review \
  sh -c 'test "$(id -u)" -ne 0 && echo non-root-pass'
```

If an image sets a custom `ENTRYPOINT`, trailing arguments may pass to the binary instead of executing a shell; inspect image config or use `--entrypoint` per authorized lab methods. On distroless lacking `sh`/`id`, never force shells into production images just to test UID.

### 19.3. Testing Read-Only Root Filesystem

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint sh \
  secure-lab:review \
  -c 'if echo TEST >/etc/secure-lab-check 2>/dev/null; then echo unexpected-writable; exit 1; else echo readonly-pass; fi'
```

This attempts a write **inside an ephemeral container with zero host mounts**; it is expected to fail due to `--read-only` and non-root. It **does not prove** all paths are unwritable: explicitly mounted volumes/tmpfs remain writable, and permissions depend on runtime settings.

Never run destructive negative tests against hosts or production Pods. Avoid baking `/etc/secure-lab-check` into images; `--read-only` and `--rm` keep checks strictly ephemeral.

### 19.4. Testing Without Network

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  secure-lab:review
```

A simple echo passes with `--network none`. However, web services connecting to real databases/APIs **need network access**; test egress against realistic allowlists rather than blindly banning networks when business logic requires them.

### 19.5. Checking Docker Sockets and Host Mounts

During runtime tests:

- Never mount `/var/run/docker.sock`.
- Never mount `/`, `/etc`, or host home directories.
- Never grant `--privileged`, host PID, or host network absent reviewed exceptions.
- Expose specific devices only if required, never all of `/dev`.
- Investigate privilege failures via permission/capability/LSM audits rather than running `chmod 777` on hosts.

**Security mindset:** strong negative tests **intentionally withhold privileges** and confirm sensitive actions are blocked while core functionality still runs.

## 20. Testing App Behavior, Healthchecks, Signals, and Readiness

### 20.1. Why Image Security Includes Runtime Behavior

An image with zero reported CVEs can still hang on `SIGTERM`, stalling Kubernetes rollouts or corrupting in-flight connections/data. A non-root service might still crash trying to write `/root` under least-privilege policies.

Runtime criteria:

| Criterion | How to Verify |
|---|---|
| Startup | Correct entrypoint/args and clean exit codes |
| Non-root | Effective process UID/GID |
| Read-only rootfs | Works with minimal scoped tmpfs/volumes |
| Signals | Handles `SIGTERM` with graceful shutdown |
| Health/liveness | Probes test real health rather than process existence alone |
| Readiness | Rejects traffic until dependencies/app are ready |
| Networking | Binds right interface/port; TLS/proxy settings work |
| Observability | Logs/metrics redact secrets and retain correlation IDs |
| Multi-platform | Native tests per deployed OS/architecture |
| Resource limits | Fits memory/CPU/PID budgets with clean OOM behavior |

### 20.2. `HEALTHCHECK` vs. Kubernetes Probes

Dockerfile `HEALTHCHECK` informs Docker Engine health state, while Kubernetes uses PodSpec **liveness/readiness/startup probes** and ignores image `HEALTHCHECK` semantics.

Dockerfile example:

```dockerfile
# Illustrative only if image already includes curl:
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
```

**Never** install `curl` into distroless final images solely for `HEALTHCHECK` when Kubernetes HTTP probes work without it. Protect `/healthz` from leaking sensitive status on public endpoints.

### 20.3. Distinguishing Dockerfile `USER` from Kubernetes `securityContext`

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
```

This is a **container `securityContext`** snippet, not a full Pod spec (which may also set `seccompProfile: RuntimeDefault`). Dockerfile checks cannot replace Kubernetes admission/Pod Security Standards or live host verification.

**Always verify final rendered manifests** after Helm/Kustomize/overrides, as repository templates often differ from deployed PodTemplates.

## 21. Static Checks and Policy-as-Code in CI

### 21.1. Policies Need Multi-Stage Gates

| Gate | Target | Common Failure Triggers |
|---|---|---|
| Dockerfile lint | Dockerfile + syntax | Rule severity exceeds policy threshold |
| Build checks | Dockerfile frontend | Undefined `ARG`/vars, secret-in-`ARG`/`ENV` warnings |
| Secret scan | Source/build context/history | Real credentials exposed |
| Base image policy | `FROM` registry/digest | Unapproved registry, mutable unreviewed base |
| Build verification | CI builder, source, metadata | Build failure or missing digest/provenance |
| Image config policy | Final image config | Default root where forbidden, env secrets, wrong entrypoint |
| SBOM/scan | Final artifact/platform | Missing coverage, disallowed CVEs/licenses |
| Runtime tests | Ephemeral test container | Fails under approved runtime security profile |
| Signature/provenance | Release digest | Unsigned/wrong signer/untrusted workflow |
| Deployment admission | Kubernetes manifests | Mutable image tag, `privileged`, `hostPath`, missing seccomp |
| Post-deploy monitoring | Live Pods/nodes | Runtime identity drift or policy violations |

Not every workload shares one rigid baseline: a host-monitoring agent differs from a standard web API. Still, **exceptions need owners and expirations**, never global rule disabling.

### 21.2. Fail-Closed Gate for Mandatory Evidence

Illustrative release gate logic:

```text
require lint_result.status == PASS
require build_check.status == PASS
require no_confirmed_secret_leak
require base_image_registry in approved_sources
require final_image_digest is present
require image_config.user is approved_non_root_identity
require test_artifact_digest == final_image_digest
require test_security_profile == approved_runtime_profile
require all_deploy_platforms_have_sbom_and_cve_reports
require signature_and_provenance_verified(final_image_digest)
require registry_retention_covers_rollback
require rendered_deployment_uses(final_image_digest)
```

**Pseudocode only**, not tool-specific syntax. Notice **image digest binding** across steps, preventing CI from scanning tag A and deploying tag A after another pipeline moved it to digest B.

### 21.3. Fail vs. Warn vs. Manual Review

- **FAIL:** enforced requirement violated or critical security gate lacks evidence.
- **WARN:** below blocking threshold; carries owner and review deadline.
- **MANUAL_REVIEW:** tool cannot verify; requires qualified human assessment.
- **UNKNOWN:** missing data/permissions/scanner DB; never treat as PASS.
- **NOT_APPLICABLE:** excluded by environment/architecture with documented rationale.
- **ACCEPTED_EXCEPTION:** time-bound risk acceptance; **never turns a technical FAIL into PASS**.

Pipelines full of warnings exiting 0 provide weak release assurance; review full policy reports and coverage.

## 22. Image Signing, Provenance, and Digest-Exact Verification

### 22.1. Why Scanning by Tag Is Insufficient

If CI builds and scans `registry/repo:staging` pointing to digest D1, another pipeline may overwrite `:staging` to D2 before deployment. Scan report D1 proves nothing about D2.

Stronger workflow:

1. Build/push and capture the **top-level image digest** from trusted output.
2. Verify image config/SBOM/CVEs on **that exact digest**.
3. Test that digest across deployed platforms.
4. Sign/attest that exact digest under a trusted signer identity.
5. Promote to target registry, verifying identity and any manifest transforms.
6. Render deployments as `repository@sha256:<RELEASE_DIGEST>`.
7. Audit resolved runtime image identities on live nodes.

### 22.2. Attestations and Provenance

Provenance records **source commit, build workflow, builder identity, source/build inputs, and output digest**. Signatures confirm a trusted identity/key signed the artifact/attestation when **verified against trust policy**.

Never assume:

- Having a digest means the image was signed.
- Any cryptographically valid signature means the signer is authorized for production.
- Having an SBOM means scanners checked every CVE.
- Having provenance means the app lacks logic flaws.
- A signed image index means all child platforms passed tests/scans.

### 22.3. Image Indexes, Manifests, and Multi-Platform Releases

If a release index holds `linux/amd64` and `linux/arm64`:

- Pin top-level index digest to lock descriptors.
- Verify child manifest digests and exact platforms.
- Generate SBOM/scan evidence for **every deployed child**.
- Run native tests/compatibility checks per platform.
- Verify provenance/signatures cover the right subjects.
- Confirm registry retention preserves index, children, layers, and attestations.

**Never approve a multi-arch release solely from an AMD64 child scan.**

### 22.4. Trust Policy Decision Flow

```mermaid
flowchart TD
    IMG["Release artifact @sha256:digest"] --> S["Signature verification"]
    IMG --> P["Provenance/attestation verification"]
    IMG --> C["Platform-accurate SBOM + CVE scan"]
    S --> G["Policy: signer identity, issuer, allowed registry"]
    P --> G
    C --> G
    G --> R{"Release approved?"}
    R -->|"Yes"| DEP["Deploy digest-pinned"]
    R -->|"No / missing evidence"| BLOCK["Block or manual risk exception"]
```

Signing services and release CI jobs are critical assets—protect credentials, separate privileges, audit, and rotate keys.

## 23. Sample CI Pipeline with Clear Gates

### 23.1. Logical Order

```text
PR / Source commit
  → Check Dockerfile + .dockerignore + lockfiles
  → Hadolint + BuildKit --check + secret scan
  → Build in isolated runner (approved base + scoped credentials)
  → Capture final image digest and build provenance
  → Inspect final image config/layers
  → SBOM + CVE/license assessment for every deployment platform
  → Ephemeral runtime smoke/negative tests
  → Verify approved builder/source/signature identity
  → Promote release digest and required attestations
  → Render Kubernetes manifest + admission/policy check
  → Deploy/canary + runtime identity/health verification
  → Retain artifacts and monitor drift/new advisories
```

Exact tool sequencing can vary or parallelize, provided every check binds to the **same artifact identity** with explicit handling for missing evidence.

### 23.2. Condensed Sample CI Shell Script (Template Only)

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run solely on an authorized LAB CI runner with Docker Engine/Buildx.
hadolint Dockerfile
docker buildx build --check .

# Build lab image using a temporary tag in an authorized namespace.
docker build -t secure-lab:ci .

# Inspect image metadata.
docker image inspect secure-lab:ci \
  --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}}'

# Run approved image in ephemeral runner.
docker run --rm --network none --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  secure-lab:ci

# Add scanner/SBOM/signature/provenance stages per policy and tool versions.
```

**Do not paste verbatim into production:** assumes the Dockerfile/image works with `--network none`, matching UID, and file permissions. Database-backed web services need realistic integration tests. Production pipelines must push to a registry and **anchor all evidence to the immutable digest** rather than local tag `secure-lab:ci`.

### 23.3. Why This Script Is Not Yet a Complete Release Pipeline

- Missing artifact signing/provenance verification.
- Missing builder/incoming-branch identity controls.
- Missing SBOM/CVE reporting.
- Missing registry digest tracking.
- Missing multi-platform/driver testing.
- Missing verification of final Kubernetes/Compose manifests.
- Missing `UNKNOWN`/waiver/retention policies.
- Missing rollback, monitoring, and incident response integration.

It is an **instructional skeleton** showing how checks chain together, not production-ready automation.

## 24. Practice 1 — What Anti-Patterns Does Hadolint Catch?

### 24.1. Setup

Lab environment with organization-approved Hadolint. **Never** fetch and run unverified binaries. No Docker daemon is required to lint an existing Dockerfile.

Sample risky Dockerfile for **paper review or creation in an isolated lab workspace**:

```dockerfile
# Dockerfile.review — ANTI-PATTERN
FROM ubuntu:latest
RUN apt-get update
RUN apt-get install -y curl
RUN cd /tmp && echo "installing..."
COPY . /app
WORKDIR /app
CMD echo "ready"
```

### 24.2. Commands Once Lab File Exists

```bash
hadolint --version
hadolint Dockerfile.review
```

Never run dangerous build steps against production repos; Hadolint only **parses text** without executing `RUN`.

### 24.3. Tasks and Expected Findings

| Line | Risk to Identify | Why It Matters |
|---|---|---|
| `FROM ubuntu:latest` | Unpinned mutable base tag | Release build drift |
| Separate `apt-get update` | Stale cache/package state mismatch | Reproducibility |
| `apt-get install -y curl` | Unneeded tool, missing cleanup/version policy | Extra CVE surface |
| `RUN cd /tmp` | Fragile path state compared to `WORKDIR` | Maintenance bugs |
| `COPY . /app` | Risk of copying whole context/secrets | Needs `.dockerignore` and selective `COPY` |
| `CMD echo ...` | Shell form vs. exec form | Signal/argument semantics |
| Missing `USER` | Likely defaults to root | Requires final image metadata audit |

Tools may not flag **every** line above, and rule IDs/severities vary by version. Learners must distinguish **what the linter reports** from **what human threat modeling catches**.

### 24.4. Report Template

```text
Hadolint version:
Dockerfile path:
Warnings/errors by rule ID:
Manual findings not reported by linter:
False positives/legitimate exceptions:
Owner:
Suggested fix:
Risk after fix:
```

**Passing bar:** identify at least five anti-patterns, explain mechanics, and never conclude “Dockerfile is secure because warnings are gone.”

## 25. Practice 2 — Docker Build Checks and Inspection Limits

### 25.1. Dockerfile for Review

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 as runtime
ARG API_SECRET
ENV API_SECRET=$API_SECRET
WORKDIR /work
CMD ["sh", "-c", "echo build-checks-lab"]
```

Used solely for rule analysis; **never pass live secret values** via `ARG` in labs.

### 25.2. Commands

With compatible Buildx inside the lab context directory:

```bash
docker buildx version
docker buildx build --check -f Dockerfile.checks .
```

`Dockerfile.checks` is learner-created inside the lab workspace. `--check` inspects build definitions per version/frontend support without proving final images run non-root or lack CVEs.

### 25.3. Analysis

Spot findings such as:

- `FromAsCasing` because `FROM ... as` mixes casing with `AS`.
- `SecretsUsedInArgOrEnv` from secret-like `ARG`/`ENV` naming.
- Additional warnings specific to your frontend/build-check version.

If your tool omits those two rules, **record exact version, frontend, and config** rather than fabricating outputs.

Fixed template:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS runtime
WORKDIR /work
USER 10001:10001
CMD ["sh", "-c", "echo build-checks-lab"]
```

This removes secret `ARG`/`ENV` and fixes casing, yet still requires base provenance/digest pinning, runtime tests, and policy alignment.

### 25.4. Questions

1. Can Docker Build checks read secrets stored in a CI vault? **No**.
2. Does `SecretsUsedInArgOrEnv` prove a live credential leaked? **Not automatically**; investigate further.
3. Does passing Dockerfile lint guarantee non-root execution? **No**; check final image config and deployments.
4. Do Build checks replace Syft/Trivy? **No**; they inspect completely different targets.

## 26. Practice 3 — Auditing a Secret-Leaking Dockerfile

### 26.1. Scenario

Node build Dockerfile:

```dockerfile
# REVIEW ONLY: intentionally depicts anti-patterns.
FROM node:22-alpine
WORKDIR /app
ARG NPM_TOKEN
RUN npm config set //registry.npmjs.org/:_authToken=$NPM_TOKEN
COPY . .
RUN npm ci
CMD ["node", "server.js"]
```

Source tree contains `.env`, `.npmrc`, and a backup folder. CI passes `--build-arg NPM_TOKEN=...`.

### 26.2. Identify Five+ Risk Paths

1. `ARG` exposes secrets in metadata/logs/provenance depending on builder.
2. `npm config set` writes credentials into a build-stage layer file.
3. `COPY . .` pulls `.env`/`.npmrc`/backups into layers if unignored.
4. `node:22-alpine` is an unpinned mutable tag.
5. Missing `USER` inherits base defaults.
6. Final image retains npm tooling, build caches, and dev dependencies.
7. Zero SBOM/scan/test evidence.

### 26.3. Guided Remediation

```dockerfile
# syntax=docker/dockerfile:1

# Illustrative; production requires base digest pinning and vetted dependencies.
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./

RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true \
    npm ci

COPY . .
RUN npm run build

# Final stage must match framework and actual build output.
FROM node:22-alpine
WORKDIR /app
COPY --from=build --chown=10001:10001 /src/dist ./dist
COPY --from=build --chown=10001:10001 /src/package.json ./
USER 10001:10001
CMD ["node", "dist/server.js"]
```

This is a **sketch, not a runnable template for all Node apps**. If `dist/server.js` requires `node_modules` at runtime, install production dependencies cleanly or bundle appropriately rather than pretending the snippet runs universally. Verify build scripts do not copy/print mounted secrets into outputs/logs.

### 26.4. Exercise Checklist

- [ ] Replaced `ARG NPM_TOKEN` with proper secret mount.
- [ ] `.dockerignore` excludes secrets from context.
- [ ] Zero secrets in final image/history/logs.
- [ ] Final image enforces non-root user and proper file ownership.
- [ ] Clear dependency boundaries between builder and final stages.
- [ ] Base digest update cadence and final image scans planned.
- [ ] CI scopes secret access away from untrusted PRs.
- [ ] Rotation plan prepared if old tokens were ever exposed.

**Passing bar:** explain **how secrets leak** and verify post-fix rather than blindly editing one line.

## 27. Practice 4 — Building a Lab Image and Inspecting Final Config

### 27.1. Safety Rules

Use an authorized lab Docker Engine allowed to **build and run images**. Never touch production hosts, mount Docker sockets, or request extra root/`sudo` just for labs. If Docker context targets remote/production, **do not build**—complete as a read/syntax review.

`Dockerfile.lab`:

```dockerfile
FROM busybox:1.36
WORKDIR /tmp
USER 10001:10001
CMD ["sh", "-c", "id; echo security-smoke-ok"]
```

Tag left unpinned intentionally for lab inspection; flag this in findings and never treat as production standard.

### 27.2. Build When Authorized

```bash
docker context show
docker build -f Dockerfile.lab -t secure-lab:review .
```

Ensure the lab tag does not collide with another job. Never use `:prod` or production service names.

### 27.3. Inspect Metadata

```bash
docker image inspect secure-lab:review \
  --format 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}} Cmd={{json .Config.Cmd}}'
docker image inspect secure-lab:review --format '{{.Id}}'
docker image inspect secure-lab:review --format '{{json .RepoDigests}}'
docker image history --no-trunc secure-lab:review
```

### 27.4. Observations to Record

| Field | Expected in Lab | Meaning |
|---|---|---|
| `Config.User` | `10001:10001` | Unprivileged default UID/GID |
| `Config.WorkingDir` | `/tmp` | Default working directory |
| `Config.Cmd` | Contains `sh` and `echo security-smoke-ok` | Default command |
| Image ID | Config-related SHA-256 | Not automatically the registry manifest digest |
| `RepoDigests` | Often empty for unpushed local builds | Normal locally, not an error |
| History | Instruction/layer metadata | Reveals leaked values if built insecurely |

### 27.5. Questions

- Must an unpushed local image have `RepoDigests`? **No**.
- Can an Image ID starting with `sha256:` be pasted onto a registry URL as `@sha256`? **No**.
- If final config is non-root, can Pods override it to another UID? **Yes**, subject to runtime policy.
- If the source Dockerfile says `USER 10001` yet `image inspect` shows a different user, what must you check? **Build target, build args, actual Dockerfile used, and image cache/artifact identity**.

## 28. Practice 5 — Runtime Smoke and Negative Tests

### 28.1. Restricted Positive Smoke Test

Using the lab image from section 27:

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  secure-lab:review
```

Expects `id` showing UID 10001 and `security-smoke-ok`, exiting 0. Adjust resource flags only if rootless cgroups/runtime lack support, **explicitly documenting limitations in reports**.

### 28.2. Negative Test: Process Must Not Run as UID 0

```bash
docker run --rm --network none secure-lab:review \
  sh -c 'test "$(id -u)" -ne 0 && echo non-root-pass'
```

Expects exit 0 and `non-root-pass`.

### 28.3. Negative Test: Root Filesystem Is Unwritable

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint sh \
  secure-lab:review \
  -c 'if echo TEST >/etc/secure-lab-check 2>/dev/null; then echo unexpected-writable; exit 1; else echo readonly-pass; fi'
```

Tests writing **inside an ephemeral container lacking host mounts**; expects kernel/runtime rejection. Success proves only this path is blocked—not that all paths are read-only or all production deployments enforce `--read-only`.

### 28.4. Deliverables and Acceptance

Learners must record:

| Test | Expected | Actual | Status |
|---|---|---|---|
| Non-root UID | `id -u` != 0 | ... | PASS/FAIL |
| Restricted smoke | Exit 0 | ... | PASS/FAIL |
| Read-only rootfs | Write to `/etc` denied | ... | PASS/FAIL |
| No network | Zero external network use | ... | MANUAL_REVIEW |
| No privileged/socket | Zero privileged flags/mounts | ... | PASS/FAIL |

**Note:** running under `--network none` does not prove an app **has zero egress** in production when deployed on normal networks. Test actual Pod/Compose network policies.

### 28.5. Cleanup

Once confirmed only you created the image and no other job references it:

```bash
docker image rm secure-lab:review
```

Remove only **your local lab tag/image** per approved housekeeping. Never run `docker system prune` or `docker image prune -a` where shared artifacts exist.

## 29. Practice 6 — SBOM, Vulnerability Scan, and Digest-Exact Reporting

### 29.1. Prerequisites

Lab scanner environment with approved tools, image read access, and authorized network access for DB updates. If scanners are missing or offline, mark `UNKNOWN` or `NOT_RUN`; **never fabricate PASS**.

### 29.2. Inspect Tool Versions

```bash
trivy version
grype version
syft version
```

Not every pipeline needs all three; labs use them for comparison. Output/behavior varies by version—report strictly what actually ran.

### 29.3. Scan Lab Image

```bash
trivy image secure-lab:review
grype secure-lab:review
syft secure-lab:review -o cyclonedx-json > sbom-lab.json
```

Tools may fetch vulnerability DBs and emit local files; execute only inside lab workspaces. Never upload private/internal SBOMs publicly. For pushed multi-platform images, scan **each child platform/digest** and link the index in reports.

### 29.4. Interpreting Results Without False Extrapolation

| Result | Interpretation |
|---|---|
| Trivy reports zero findings | Zero findings within current scanner/DB scope |
| Grype reports extra findings | Differing advisory feeds, matching rules, or normalization |
| Scanner reports unrecognized package DB | Coverage gap; never convert to PASS |
| Syft generates SBOM | Inventory within tool detection capabilities |
| SBOM lists package A while scanner reports zero CVEs | Package may lack advisory mappings; never guarantees total safety |
| Single-platform SBOM | Insufficient coverage for multi-arch index children |

### 29.5. Traceable Report Format

```text
Image repository:
Top-level digest (if registry):
Platform/child digest:
Local image ID:
Scanner name/version:
Vulnerability database version/time:
Scanner settings:
SBOM format/version:
Findings by package and severity:
Unknown coverage:
Exceptions/owner/expiry:
Approval/next action:
```

**Passing bar:** clearly separate `No findings` from `No risk`, identifying the exact scanned artifact.

## 30. Practice 7 — Multi-Platform Dockerfiles Cannot Scan Just One Child

### 30.1. Scenario

A team builds `team/api:v2.1.0` with Docker Buildx for `linux/amd64` and `linux/arm64`. CI runs solely on AMD64 using a scanner that omits platform details.

### 30.2. Inspect Registry Index When Authorized

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Reads a **public image** as an index example—not your team's app. Inspect top-level `Digest`, `MediaType`, and per-platform child manifests if present.

### 30.3. Coverage Matrix

| Evidence | AMD64 Child | ARM64 Child |
|---|---|---|
| Build output manifest | Yes | Yes |
| Native startup test | Yes | Missing |
| Image config policy | Yes | Missing |
| SBOM | Yes | Missing |
| CVE scan | Yes | Missing |
| Signature/provenance | Top-level index signed | Child mapping unverified |

**Question:** if an image index is digest-pinned and signed, does the ARM64 child automatically pass verification? **No.** Index signatures protect object integrity, not proof every platform binary was tested and CVE-scanned.

### 30.4. Remediation Plan

1. Enumerate runnable child platform descriptors from the index.
2. Build/test natively on every platform in deployment scope.
3. Audit `Config.User`/entrypoint and runtime least privilege per child.
4. Bind SBOM/scanner evidence to **child manifest digests**.
5. Verify attestation/provenance/signature identities.
6. Block deploying to ARM64 nodes until ARM64 evidence is complete.
7. Record index digest, child digests, and release approvals.
8. Audit Kubernetes node labels and live resolved image identities.

**Passing bar:** never certify an entire multi-arch release from an AMD64-only scan.

## 31. Practice 8 — Reviewing CI Release Gates and Catching Tag Races

### 31.1. Hypothetical Scenario

- Pipeline A builds image D1 and scans PASS on `:staging`.
- Pipeline B reassigns `:staging` to D2.
- Deployment C specifies `image: team/api:staging`.
- CI reports lack digests, SBOMs, and scanner DB timestamps.

### 31.2. Sequence Model

```mermaid
sequenceDiagram
    participant A as Build/Test Pipeline A
    participant B as Pipeline B
    participant R as Registry
    participant D as Deployment
    A->>R: Push D1, tag :staging
    A->>A: Scan :staging resolved to D1
    B->>R: Reassign :staging to D2
    D->>R: Pull :staging
    R-->>D: Returns D2
    Note over D: Running artifact is not scanned D1
```

### 31.3. Assignment

Design the fixed release gate:

```text
Build/push job -> capture digest D1
Test job -> verify target digest D1
Scanner/SBOM -> verify subject digest D1, platform coverage
Signer -> verify trusted identity signs/attests D1
Promotion -> verify destination digest D1 or approved mapping D2
GitOps -> render image@sha256:approved-digest
Admission -> reject unexpected tag-only images
Runtime -> verify resolved image identity
Rollback -> retain prior approved digests/blobs
```

**Warning:** if registry promotion performs manifest transforms, destination digests can change; verify and record exact mappings rather than assuming D1 persists unchanged across registries.

### 31.4. Passing Criteria

Prove all gates target the **exact same artifact**, show missing evidence cannot pass, and detail revocation/rollback procedures if a tag is tampered with.

## 32. Control Matrix: Requirements, Evidence, and Limitations

| Control | Static Check | Image Artifact Test | Runtime/Deployment Test |
|---|---|---|---|
| Approved base image | `FROM` registry/tag/digest policy | Resolve digest and verify provenance | Image pull source admission |
| No secret in artifact | Source/context scan, ban `ARG`/`ENV` secrets | History/config/layer secret scans | Logs/env/volumes/secret exposure reviews |
| Package security | Lockfiles, package install review | SBOM/CVE/license scans | App dependency behavior, kernel/runtime advisories |
| Minimize image | Multi-stage, selective copy | Inspect packages/files/layers | Zero debug tools needed in production |
| Non-root | `USER` presence/reasoning | `Config.User` | Effective UID/GID and Pod `securityContext` |
| Read-only rootfs | Dockerfile path/write review | File ownership/permissions | `--read-only` or Pod `readOnlyRootFilesystem` |
| Capabilities/NNP | Dockerfile cannot enforce alone | Limited config inspection | Docker/Pod `securityContext` and negative tests |
| Shell/signal | Exec form and init strategy review | EntryPoint/Cmd | `SIGTERM`/health/graceful exit tests |
| Network | `EXPOSE`, download/egress review | `ExposedPorts`/config | Port bindings/firewalls/NetworkPolicies/TLS |
| Multi-platform | `TARGETARCH`/base stage review | OCI index/child mapping | Native per-architecture tests |
| Provenance | CI definition and builder identity | Signatures/attestations | Admission verifies trusted signers |
| Rollback | Release metadata/retention spec | Digests/registry blobs retained | Workload/DB rollback compatibility tests |

**Usage:** never merge all columns into “PASS” from a single green linter. Each control needs multi-layer evidence commensurate with risk.

## 33. Prioritizing Findings and Managing Exceptions

### 33.1. Contextual Risk Ranking

Suppose a review surfaces:

| Finding | Indicative Priority | Rationale |
|---|---|---|
| Real credential inside pushed image layer | Critical | Secret exposure; requires rotation and blast-radius investigation |
| Untrusted CI holding rootful Docker socket | Critical | Can compromise entire build host and sibling tenants |
| Final image defaults to root + `privileged` deployment | High | Wide blast radius upon app RCE |
| Base image has severe fixable/reachable CVE | High | Depends on advisory, exploitability, and exposure |
| Scanned AMD64 only while deploying ARM64 | High / Manual review | Missing evidence for actual target platform |
| Missing Dockerfile `HEALTHCHECK`, yet K8s probes configured | Possibly N/A | Orchestration-dependent |
| Style warning `FromAsCasing` | Usually low | Primarily readability/consistency |
| `EXPOSE 8080` without publishing port | Not automatically a finding | `EXPOSE` is metadata only |

These priorities are **illustrative**, not universal CVSS scores or rigid organizational mandates.

### 33.2. Documented Exceptions

```text
Exception ID:
Rule/control ID:
Dockerfile/image digest:
Reason and applicability:
Threat scenario:
Compensating controls:
Owner/approver:
Expiry:
Review trigger:
Verification plan:
Residual risk:
```

Never equate `ACCEPTED_EXCEPTION` with a technical PASS. Grant exceptions only with owners, expirations, and remediation plans or reliable compensating controls.

### 33.3. False Positives and False Negatives

- Password-like placeholders may be harmless test data rather than live credentials.
- Package CVEs may be vendor-backported despite older-looking version strings.
- Scanners can miss statically linked binaries or vendored dependencies.
- Linters do not see runtime Pods enforcing `runAsNonRoot`.
- `.dockerignore` may exclude secrets locally while an external context still injects them.
- `docker history` can omit details from external stages/caches.
- Passing `--read-only` in smoke tests does not prove production apps stay inside scoped volumes.
- Passing BuildKit checks does not prove signed digest-pinned bases.

Common thread: **state measurement limits honestly rather than inflating conclusions**.

## 34. When an Image or Builder Is Suspected of Compromise

### 34.1. Potential Indicators

- Unreviewed secrets or binaries inside images/layers.
- Registry tag reassigned to an unexpected digest post-scan.
- Signature/provenance failing signer identity validation.
- CI job unexpectedly holding `docker.sock` or privileged runners.
- Sudden anomalous runtime process/network activity.
- ARM64 child carrying unexpected unapproved packages/binaries.
- Fresh critical CVEs disclosed on currently running digests.

### 34.2. Reference Response Flow

```mermaid
flowchart TD
    ALERT["Alert: secret / CVE / tampering / runtime anomaly"] --> ID["Identify image digest, platform, build job, affected workloads"]
    ID --> EVIDENCE["Preserve CI logs, artifact history, scanner reports, registry audit, runtime events"]
    EVIDENCE --> SCOPE{"Credential leak or compromise plausible?"}
    SCOPE -->|"Yes / strongly suspected"| CONTAIN["Revoke keys/tokens, isolate builder/workload per IR"]
    SCOPE -->|"Unclear"| TRIAGE["Review finding, vendor advisories, tool coverage"]
    CONTAIN --> FIX["Rebuild from trusted source/builder, sign and attest new digest"]
    TRIAGE --> FIX
    FIX --> VERIFY["Test/scan/SBOM/deploy verified digest"]
    VERIFY --> LEARN["Update Dockerfile/CI policies, monitoring, and retention"]
```

**Never** blindly delete images/containers on suspicion if it destroys critical volatile evidence; balance rapid containment with corporate runbooks. On secret exposure, editing the Dockerfile alone never revokes already-leaked credentials.

### 34.3. Evidence Checklist for Incident Reports

- Source commit, Dockerfile digest, and `.dockerignore` version.
- Build job/CI runner/BuildKit version and trusted builder identity.
- Base image digest and registry origin.
- Final top-level index/manifest digest and child platform digests.
- Image config, redacted history/layer findings.
- SBOM, CVE scanner name/version/DB timestamp, exception IDs.
- Signature/provenance subjects and signer identities.
- Registry push/tag/delete audits and artifact retention state.
- Kubernetes PodTemplate and live resolved image IDs.
- Pod/node `securityContext`, host/kernel/runtime versions.
- UTC timestamps, owners, approvals, remediation, and retest evidence.

Never paste raw passwords, private keys, or tokens into reports, chats, or tickets.

## 35. Common Misconceptions

| Misconception | Accurate Interpretation |
|---|---|
| “Green Dockerfile lint means the image is safe.” | Linting covers static rules only; artifact/runtime checks are required. |
| “Hadolint replaces CVE scanners.” | No; distinct targets and methods. |
| “BuildKit `--check` proves `RUN` is non-malicious.” | Does not execute full builds or inspect remote payloads. |
| “No token in final filesystem means zero exposure.” | May persist in layers/history/caches/logs. |
| “`.dockerignore` is a secret manager.” | Limits context only; secrets need proper mounts/lifecycles. |
| “`ARG` or `ENV` works fine for build passwords.” | Values leak into metadata/history/logs. |
| “Smaller images always mean fewer CVEs.” | Must inventory/scan actual components; small binaries still embed CVEs. |
| “No shell eliminates RCE risk.” | Logic flaws and non-shell attack paths persist. |
| “`USER 10001` makes the Docker daemon rootless.” | Sets container process UID only; daemon isolation is separate. |
| “`EXPOSE` opens public ports.” | Metadata only; publishing/ingress happens at runtime/host. |
| “`--read-only` blocks all writes everywhere.” | Writable volumes/tmpfs remain writable and need policies. |
| “`--cap-drop ALL` removes all host risk.” | Shared kernels, sockets, credentials, and mounts still require defense. |
| “Zero CVE findings means zero vulnerabilities.” | Coverage limits, DB lag, false negatives, and app bugs remain. |
| “An SBOM alone certifies safety.” | SBOMs are inventories requiring triage, policy, and verification. |
| “Signed digests guarantee non-malicious code.” | Signatures verify identity, not safe code logic. |
| “Tag `v1.2.0` is immutable by default.” | Registries must enforce immutability; pin digests. |
| “Scanning index on AMD64 suffices for ARM64.” | Child manifests and dependencies can differ. |
| “Non-root Dockerfile prevents Pods running root.” | Deployments can override; enforce admission/live checks. |
| “Passing healthcheck proves graceful shutdown works.” | Separate from `SIGTERM`/liveness/readiness tests. |
| “Host kernel CVEs appear in image SBOMs.” | Evaluate host kernels independently. |
| “Using `--privileged` to make tests pass is fine.” | Invalidates security tests and exposes hosts. |
| “Mounting Docker socket `:ro` makes the API read-only.” | Socket IPC still sends write requests; `:ro` does not restrict daemon APIs. |
| “Registry backups guarantee working rollbacks.” | Must retain exact digests, platforms, and compatible versions. |
| “Low warnings can always be ignored.” | Interpret severities against threat model and policy. |

## 36. Self-Assessment Checklist and Final Review Questions

### 36.1. Checklist

- [ ] I distinguish source linting, build checks, image scans, runtime tests, and deployment verification.
- [ ] I recognize source Dockerfiles may differ from final image configs.
- [ ] I can run Hadolint in CI or state limitations when unavailable.
- [ ] I understand BuildKit checks do not replace vulnerability scanning.
- [ ] I audit `FROM`, registry trust, tags/digests, and update workflows.
- [ ] I spot `RUN`, remote script, and package-manager anti-patterns.
- [ ] I review `.dockerignore` to exclude secrets and surplus context.
- [ ] I avoid passing build secrets via `ARG`/`ENV`.
- [ ] I understand BuildKit secret mounts and the risk of scripts printing/copying secrets.
- [ ] I use multi-stage builds to exclude toolchains from final images.
- [ ] I inspect `Config.User`, `Entrypoint`, `Cmd`, `Env`, and `RepoDigests`.
- [ ] I distinguish image IDs from manifest/index digests.
- [ ] I understand `docker history`/layer scan scopes and limitations.
- [ ] I can execute non-root smoke tests on approved lab images.
- [ ] I test read-only rootfs, NNP, and dropped capabilities without `--privileged`.
- [ ] I understand shell-less distroless requires alternate testing approaches.
- [ ] I evaluate CVE findings alongside tool/DB versions and false positives.
- [ ] I generate/audit SBOMs bound to final images and platforms.
- [ ] I ensure multi-platform indexes get child-specific scans/tests.
- [ ] I design CI release gates binding the exact digest end-to-end.
- [ ] I verify signatures/provenance against trusted signer identities.
- [ ] I never treat `UNKNOWN` or `ACCEPTED_EXCEPTION` as PASS.
- [ ] I know how to respond if secrets leak into images or registry tags drift.
- [ ] I tie image findings to Kubernetes Pod policies, host kernels, and runtime monitoring.

### 36.2. Review Questions (with Short Answers)

1. **What does Dockerfile linting check?** Static config patterns and rules inside the Dockerfile; does not confirm final artifact behavior.
2. **Do Hadolint and BuildKit checks differ?** Yes; distinct rules/engines complementing rather than replacing image scans.
3. **Why can two builds of the same Dockerfile yield different digests?** Base tags, dependencies, environments, platforms, metadata, and toolchains can vary.
4. **Is `FROM image:latest` always newest?** No; mutable tags depend on publisher updates.
5. **Does pinning digests stop future CVEs?** No; controlled digest bumps are needed.
6. **What is the risk of `RUN curl ... | sh`?** Runs unverified remote scripts, masks pipe errors, and invites supply-chain compromise.
7. **What does `.dockerignore` protect?** Restricts build context files; does not replace secret management.
8. **Does deleting a secret via `RUN rm` scrub all layers?** No; earlier layers retain bytes.
9. **When do BuildKit secret mounts fit?** When build steps need temporary credentials without committing them to layers/configs.
10. **If `RUN` code prints a secret to logs, does a secret mount stop it?** No.
11. **What do multi-stage builds reduce?** Unneeded build tools/dependencies inside final runtime images.
12. **Do smaller images guarantee fewer vulnerabilities?** Not necessarily; scan actual embedded dependencies/binaries.
13. **Can image `Config.User` and runtime UID differ?** Yes; runtime/PodSpecs can override defaults.
14. **Does `EXPOSE 8080` publish a port?** No.
15. **What does exec-form `ENTRYPOINT` help?** Cleaner signal/argument handling, though app/PID 1 logic still matters.
16. **Can Docker Image ID and repository manifest digest differ?** Yes; they hash different objects.
17. **Does `docker history` catch all leaked secrets?** No; combine context/config/layer/log/cache inspections.
18. **If scanners find zero CVEs, are there zero vulnerabilities?** No; coverage limits, DB lag, and unknowns exist.
19. **What is an SBOM?** An inventory of software components and relationships within tool capabilities.
20. **Does an AMD64 child SBOM cover ARM64?** Not automatically.
21. **If an artifact is signed, are scans still needed?** Yes; signatures/provenance do not replace vulnerability management.
22. **Does `--network none` testing prove production has zero egress?** No; production runtime network configs differ.
23. **Does passing `--read-only` test all volumes?** No.
24. **Can a non-root container still be dangerous via a Docker socket?** Yes; the daemon API is a separate privilege boundary.
25. **What bug occurs when CI scans D1 yet deploys mutable tag pointing to D2?** Artifact identity/TOCTOU race; pin/verify digests.
26. **If scanner DB fails to download, what status applies?** `UNKNOWN`/blocked per policy—never PASS.
27. **If an exception is approved, does the finding become PASS?** No; exceptions track accepted residual risk.
28. **Can host kernel CVEs be patched solely by editing Dockerfiles?** No; node/host patching is required.
29. **Does production `securityContext` come solely from the Dockerfile?** It may inherit defaults, yet Kubernetes/Compose override them—audit final deployments.
30. **If a secret was pushed to a registry, is fixing the Dockerfile enough?** No; rotate credentials and audit artifacts, logs, caches, and registry retention.

## 37. References and Conclusion

Consult official docs matching your exact **Docker/BuildKit/Buildx, linter/scanner, OS, runtime, and Kubernetes versions**. Test command examples in authorized labs before adopting in official pipelines:

- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — semantics of `FROM`, `COPY`, `RUN`, `ARG`, `ENV`, `USER`, `CMD`, and `ENTRYPOINT`.
- [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — multi-stage, dependency pinning, and image design.
- [Docker — Build checks](https://docs.docker.com/build/checks/) — Dockerfile build checks, rules, and running checks.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts and SSH mounts.
- [Docker — .dockerignore / Build context](https://docs.docker.com/build/concepts/context/) — build context composition and ignore patterns.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder vs. runtime stages.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — native, QEMU, and cross-compilation.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image config, ID, and RepoDigests.
- [Docker CLI — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) — inspecting layer history.
- [Docker CLI — docker run](https://docs.docker.com/reference/cli/docker/container/run/) — `--read-only`, `--cap-drop`, `--network`, and resource flags.
- [Hadolint](https://github.com/hadolint/hadolint) — Dockerfile linting and rules.
- [ShellCheck](https://github.com/koalaman/shellcheck) — shell script static analysis.
- [Trivy Documentation](https://trivy.dev/latest/docs/) — versioned image vulnerability/secret/misconfiguration scanning.
- [Grype](https://github.com/anchore/grype) — image/SBOM vulnerability scanning.
- [Syft](https://github.com/anchore/syft) — image/filesystem SBOM generation.
- [SPDX Specification](https://spdx.dev/specifications/) — SBOM format.
- [CycloneDX Specification](https://cyclonedx.org/specification/overview/) — dependency inventory spec.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests/configs/indexes/layers.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry references and distribution.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — runtime privilege boundaries.
- [Kubernetes — Configure Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — UID, capabilities, read-only filesystems, NNP.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — digest pinning, pull policies, and platform behavior.
- [Sigstore — Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — verifying signed artifacts and identities.
- [SLSA Framework](https://slsa.dev/) — build provenance and supply-chain assurance.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — full-lifecycle container security.

**Conclusion:** secure Dockerfile review does not stop at “zero lint warnings.” Govern **source and build context → base/dependency origins → builder privileges and secrets → final image config → components/SBOM/CVEs → runtime smoke/negative tests → signed provenance/digests → deployment policies → monitoring and incident response**. Hadolint and Docker Build checks catch mistakes early; image inspect/history, scanners/SBOMs, and runtime tests prove what real artifacts contain and how they run. Approve releases only when **evidence matches the exact digest, platform, and execution privileges**, handling findings/unknowns/exceptions transparently with update and rollback plans—turning Dockerfile reviews into repeatable, verifiable DevSecOps controls.
