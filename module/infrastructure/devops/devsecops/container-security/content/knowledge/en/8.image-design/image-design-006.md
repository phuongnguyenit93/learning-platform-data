# Removing Unnecessary Packages, Tools, and Accounts

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building container security thinking from image design, build, distribution, vulnerability scanning, SBOMs, and registry protection through Linux privilege restriction, secrets, Pod/Kubernetes controls, runtime monitoring, and incident response.  
> **Chapter:** Image Design.  
> **Focus:** Removing packages, binaries, admin utilities, and accounts that do not serve the **runtime** environment while preserving dependencies, compatibility, least privilege, and operability.

## 1. Why Can a Working Image Still Contain Too Many Components?

A development team packages a web API in a full Linux image. After building, the final image still contains Git, compilers, linkers, package managers, shells, text editors, an SSH server, and test files. In reality, the application needs only a binary or interpreter, runtime libraries, a few config files, and CA certificates.

If the API suffers a Remote Code Execution (RCE) vulnerability, leftover components can:

- Supply extra utilities an attacker can leverage after hijacking the process.
- Carry libraries or programs with known vulnerabilities.
- Introduce unnecessary services/ports, credentials, accounts, or paths requiring control.
- Bloat inventory, SBOMs, update cycles, and security patching scope.
- Make it hard to justify why a given component exists in production.

**The goal is not deleting as much as possible.** The goal is a runtime image containing **only components with a verified technical justification**. Accidentally stripping the CA bundle, dynamic linker, or config files breaks the application and can push operations toward unsafe workarounds.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **build/test** dependencies from dependencies needed at **runtime**.
2. Identify excess components that inflate attack surface and vulnerability management cost.
3. Compare full, slim, Alpine, distroless, and `scratch` images.
4. Apply multi-stage builds so compilers, Git, test tools, and build sources never enter the final image.
5. Understand the limits of deleting packages across separate Docker layers.
6. Inventory accounts/groups and pick non-root UIDs/GIDs without breaking NSS, filesystem ownership, or the app.
7. Write Go, Node.js, and OS-packaged Dockerfiles following minimal-component principles.
8. Keep CAs, DNS, timezones, native libraries, probes, and writable zones working properly.
9. Verify via image inspection, SBOMs, vulnerability scans, functional tests, and runtime security policies.
10. Propose debugging and incident response workflows when production images lack a shell.

## 2. Defining "Unnecessary" by the Runtime Contract

A component is genuinely unnecessary only if it **serves no verified runtime function and is not a mandatory dependency**.

| Group | Examples | How to Decide |
|---|---|---|
| Build-time only | Go compiler, GCC, headers, Git for fetching source, test runners | Move to build/test stage |
| Runtime-mandatory | Executable, interpreter, dynamic libraries, CA trust store for TLS | Keep and track updates |
| Feature-dependent | Timezone DB, locales, fonts, native addons, helper binaries | Keep if tests prove necessity |
| Unrelated to app | Editors, SSH daemon, demo scripts, debuggers, unneeded package installers | Remove from final image |
| Identities and groups | Runtime UID/GID, package accounts, root entry | Review privileges, processes, and dependencies before editing |
| Temp/build caches | Object files, package indexes, test sources, download caches | Do not copy to runtime, or clean in same layer |

For instance, `curl` is normally unneeded if the API makes HTTP calls via language libraries. Yet it could be a real dependency of an approved helper script. Similarly, `tzdata` may be unnecessary for purely UTC services, yet essential for timezone-aware scheduling logic.

**Never delete merely because a package name looks like a dev tool.** Determine which app or library uses it, when, and how.

### 2.1. Runtime Contract

Before minimizing, document:

- Primary executable/entrypoint.
- Required interpreter or VM.
- Dynamic libraries to link.
- Config files, templates, migrations, and non-sensitive data.
- CA certificates, DNS/resolver, timezones, locales, and fonts if used.
- Ports, protocols, outbound TLS, and health endpoints.
- Required writable paths, file ownership, and UID/GID.
- Logging, metrics, traces, and external debugging methods.
- Helper executables the app genuinely invokes via `exec`.

This is the **runtime contract**. Every package removal must be re-validated against this contract.

## 3. Threat Model: What Risks Can an Extra Package Create?

```mermaid
flowchart TB
    BASE["Base image + packages"]
    BUILD["Build tools, source, dependencies"]
    FINAL["Final runtime image"]
    VULN["Vulnerable binary/library"]
    TOOLS["Unneeded tools and accounts"]
    APP["App bug or leaked credential"]
    RISK["Larger post-exploit surface, harder patching & auditing"]
    BASE --> FINAL
    BUILD -->|"If entire build env is copied"| FINAL
    FINAL --> VULN
    FINAL --> TOOLS
    APP --> RISK
    VULN --> RISK
    TOOLS --> RISK
```

Risks arise from multiple angles:

- **CVEs and dependencies:** extra libraries/binaries can bring patchable vulnerabilities.
- **Living off the land:** shells, downloaders, compilers, or network utilities can make post-exploitation actions easier.
- **Unneeded services:** an SSH daemon or extra web server can expose another listener/auth surface if started.
- **Unneeded identities:** accounts, groups, file permissions, and credentials can widen access if misconfigured.
- **Supply chain:** more packages/repositories mean more sources and versions to verify.
- **Operations:** unowned components complicate patching, exceptions, SBOMs, and incident response.

### 3.1. No Shell Does Not Mean No RCE

A hijacked process can still use its own language/runtime to make network API calls, read secrets, or invoke syscalls within its granted privileges. Lacking `bash` removes one convenience tool, **not a sandbox**.

Similarly, a minimal image does not by itself:

- Fix code bugs or dependency vulnerabilities.
- Shrink Kubernetes service account, cloud IAM, or DB credential permissions.
- Block outbound network access without network policy.
- Remove `hostPath`/runtime socket privileges.
- Patch the host kernel or container runtime.

Minimization must pair with non-root execution, dropped capabilities, seccomp/MAC, read-only root filesystems, secrets management, NetworkPolicies, and node patching.

## 4. Separating Build-Time, Test-Time, and Runtime Dependencies

A pipeline can leverage powerful tooling without any reason to ship those tools inside live containers.

```mermaid
flowchart LR
    SRC["Source + lockfile"]
    BUILD["Build stage: compiler, package manager"]
    TEST["Test/quality/security tooling"]
    ART["Artifact and runtime dependencies"]
    FINAL["Minimal final runtime image"]
    SCAN["SBOM + scan + smoke test"]
    REG["Registry + deploy by digest"]
    SRC --> BUILD
    BUILD --> TEST
    BUILD --> ART --> FINAL --> SCAN --> REG
    TEST -. "Do not auto-copy test tools" .-> FINAL
```

| Stage | What Is Needed? | What Should Stay Out of Final by Default |
|---|---|---|
| Build | Compiler/linker, package installer, headers, source | Compilers, build headers, module caches |
| Test | Frameworks, fuzzers, linters, scanners, debug symbols per artifact | Test frameworks, linter binaries |
| Runtime | App, required interpreter, runtime libraries, configs | Git, editors, SSH server, package updaters |
| Incident response | Logs, traces, process/network telemetry, approved debug tools | Never force runtime images to carry a full host toolkit |

### 4.1. Inspecting the Dependency Graph

In Node.js, `typescript` is typically build-only while DB clients are needed at runtime. Yet if the app imports a package mistakenly listed under `devDependencies`, installing only production dependencies breaks runtime.

In Python, runtime libraries stay in the runtime environment, while compilers needed to build wheels usually stay out. In Go/Rust, binaries can self-contain most code yet still require dynamic libraries, CAs, or timezone data.

**Package manager `dev`/`prod` labels are inputs, not final proof.** Testing the final image itself confirms all needed components are present.

## 5. Choosing a Base Image: Full, Slim, Alpine, Distroless, or `scratch`?

| Base | Advantage | Risks / Compatibility to Check |
|---|---|---|
| Full distro/runtime | Easy to use, rich tools and libraries | Many unneeded packages, heavy patching burden |
| Slim | Fewer packages, usually preserves ecosystem compatibility | Still must review contents and dependencies |
| Alpine | Typically lean, uses musl and apk | musl/glibc differences, native addons, DNS/locales |
| Distroless | Minimal runtime only, typically lacks shell/package manager | Debugging requires external tools; must pick right variant |
| `scratch` | No default underlying filesystem | Must supply binary and every needed file/data; easy to miss CA/tzdata/libs |

**Size is not the sole security KPI.** Small images can still pack vulnerable libraries, embedded secrets, or severe app bugs. A larger yet maintained, patched, and tested image can be the right choice for complex runtimes.

### 5.1. Questions When Selecting a Base

1. Are the publisher and maintenance lifecycle clear?
2. Are approved base digests and update schedules in place?
3. Does it support your CPU architectures/kernels/runtimes?
4. Does the app need glibc, musl, OpenSSL, JVM, Python, or dynamic libs?
5. To what extent are CA trust store, timezones, locales, and NSS needed?
6. Do the organization's scanners/SBOM tools parse components in that image?
7. Does operations have shell-less debugging workflows for production?
8. Is there a rollback path if a new base breaks compatibility?

Digest pinning identifies content, **yet does not bring new patches automatically**. Pipelines must periodically bump digests, rebuild, test, and deploy.

## 6. Multi-Stage Builds: The Primary Structure to Drop Build Tools

Multi-stage builds use multiple `FROM` directives. Builders carry toolchains, while the final stage **copies only required artifacts**.

General pattern:

```dockerfile
FROM some-build-image AS builder
WORKDIR /src
COPY . .
RUN ./build-command

FROM approved-runtime-base AS runtime
COPY --from=builder /src/output/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
```

This is a structural template, not a verbatim runnable Dockerfile. Replace base/build names with real environment values.

**Core mindset:** needing a compiler in the builder **never requires** keeping the compiler in runtime. Never pick single-stage builds just to keep the Dockerfile shorter.

### 6.1. Copy Only Needed Artifacts

Avoid `COPY --from=builder / /` or copying whole source trees when the app needs only one executable. List exact runtime paths and document why each is copied.

### 6.2. Multi-Stage Does Not Automatically Guarantee Trusted Build Sources

If dependencies or CI are poisoned with malware, copied binaries remain untrusted. Maintain provenance, lockfiles, vulnerability scanning, dependency review, CI secret protection, and registry permissions.

## 7. Go Example: Runtime Image Holding Only the Needed Binary

Suppose a Go project has entrypoint `./cmd/server`, serves an HTTP API on port 8080, and needs no shell.

```dockerfile
# Multi-stage workflow example. In production, pin base digests
# and verify versions/tags remain actively maintained.
FROM --platform=$BUILDPLATFORM golang:1.26-bookworm AS builder
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

### 7.1. Why Does This Example Have Fewer Components?

- Go compiler and module cache stay inside `builder`.
- Source/test files are never copied into the final image.
- Final image holds only the base runtime and built binary.
- `USER 65532:65532` keeps the process off UID 0 by default.
- Exec-form `ENTRYPOINT` needs no shell.
- No Git, compiler, or package manager present while serving.

### 7.2. What Must Be Verified

- Go and distroless tags must be verified at adoption time; versions here are illustrative.
- `CGO_ENABLED=0` does not fit every Go program (e.g., those with cgo/native parts).
- Cross-builds must verify `TARGETOS`, `TARGETARCH`, and actual target architectures.
- Binaries may still need CA certificates, timezone data, or external configs.
- HTTPS, DNS, graceful shutdown, and logging tests must PASS.
- Using shell-less distroless requires external debugging/observability workflows.

### 7.3. `scratch` Variant

A truly self-contained binary can use this final stage:

```dockerfile
FROM scratch
COPY --from=build --chown=65532:65532 /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

This is a **final-stage replacement snippet**, not a standalone Dockerfile since it references `builder` *(note: `build` stage alias must match)*. `scratch` provides no CA bundle, timezone database, `/etc/passwd`, shell, or dynamic libraries. If TLS validation or data files are needed, supply them intentionally or choose another base. Never disable TLS verification to work around missing CAs.

## 8. Node.js Example: Separating Dev Dependencies from Runtime

Node.js apps typically need the Node runtime and production dependencies, yet not the TypeScript compiler, test runner, or Git inside the final image.

Suppose `npm run build` outputs `dist/server.js`:

```dockerfile
# Builder includes dev dependencies for compilation.
FROM node:22-bookworm-slim AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

# Install production dependencies only per lockfile.
FROM node:22-bookworm-slim AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

# Final image uses runtime, free of builder source/toolchains.
FROM node:22-bookworm-slim AS runtime
ENV NODE_ENV=production
WORKDIR /app

COPY --from=prod-deps --chown=node:node /app/node_modules ./node_modules
COPY --from=builder --chown=node:node /app/dist ./dist
COPY --chown=node:node package.json ./

USER node
EXPOSE 8080
CMD ["node", "dist/server.js"]
```

### 8.1. Conditions for This Example to Work

- Project has `package-lock.json` and build script outputs `dist/server.js`.
- Node base includes user `node`; do not assume this on custom bases.
- Runtime needs no templates, migrations, schemas, native binaries, or extra files; copy explicitly if needed.
- Native addons must match libc and runtime libraries.
- Node tag here is illustrative; production must use a supported release and pin verified digests.
- Build context must exclude unneeded files to keep out secrets and test data.

### 8.2. Why Is This Not Yet the Smallest Image?

The Node slim base still holds a shell/package tooling. Alternative compatible, maintained runtime bases can be evaluated, yet must pass tests. The first priority is **keeping excess dev/test/source/build outputs out of final**, not stripping so far that libraries break or updates fail.

### 8.3. Never Run Package Installers at Pod Startup

Running `npm install`/`apt-get install` right before starting the app ties runtime artifacts to networks, repositories, and credentials at deploy time. Images can mutate outside verified pipelines.

Build, scan, and test in CI; runtime **runs the exact released artifact by digest**. If a genuine use case fetches dynamic models or configs, design dedicated source and integrity verification rather than turning startup into an ad-hoc package installer.

## 9. Managing OS Packages and Caches in the Same Layer

If an app must use a system library on a Debian/Ubuntu base, install strictly what is required:

```dockerfile
FROM debian:bookworm-slim

RUN set -eux; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

- `--no-install-recommends` avoids merely recommended packages that are not hard dependencies.
- Cleaning `/var/lib/apt/lists` right after install **in the same `RUN`** keeps package cache metadata out of the final layer.
- `ca-certificates` is only an example runtime package, not mandatory for every app.
- Repositories and base images must stay patched/verified; cleaning caches does not replace patching.

### 9.1. Alpine and `apk`

On compatibility-verified Alpine:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
```

`--no-cache` avoids retaining package indexes/caches per `apk` semantics. Never pick Alpine solely for size if apps or native modules need glibc or conflict with musl. Verify the illustrated Alpine version remains maintained before use.

### 9.2. Don't Install Utilities "Just in Case"

Packages normally justified only in builder/debug images:

- `git`, `gcc`, `make`, `binutils`, headers.
- `curl`, `wget` used only to fetch dependencies at startup.
- `vim`, `nano`, `less`, `strace`, `tcpdump` for debugging.
- `openssh-server` for APIs with no SSH requirement.
- `sudo` for single-process non-root app containers.

If a binary serves a **genuine business function**, keep it with documented justification and monitoring; never blindly purge via rigid blacklists.

## 10. Docker Layers: Deleting in a Later Layer Does Not Clean the Image

Docker/OCI images consist of layered filesystems. Look at this flawed example:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y git gcc make
RUN apt-get purge -y git gcc make
```

Packages disappear from the merged filesystem, yet earlier layers still carry the added file bytes. Deletions in a later layer are represented via masking/whiteout entries rather than rewriting earlier layers.

```mermaid
flowchart TB
    A["Layer 1: base"]
    B["Layer 2: add Git/GCC/Make"]
    C["Layer 3: delete/hide files"]
    D["Merged filesystem hides packages"]
    E["Old layer remains part of artifact"]
    A --> B --> C --> D
    B -. "Bytes already baked into artifact" .-> E
```

**Better approach:**

1. Keep tools in a builder stage and copy only artifacts.
2. If temporary packages are needed within one stage, install, clean up, and clear caches in a single `RUN`.
3. Keep sources and secrets out of final layers.
4. Inspect history/layer inventories rather than just running `ls` in a live container.

### 10.1. Secrets in Layers Are a Special Risk

A private key/token `COPY`ed into a layer and deleted in a later layer can persist in the image/cache. Never store long-lived secrets in `ARG`/`ENV`; never print secrets in build logs.

When credentials are needed during builds, prefer BuildKit secret mounts or equivalent approved mechanisms:

```dockerfile
# Placeholder: fetch-private-package must be implemented and reviewed.
RUN --mount=type=secret,id=build_token \
    /usr/local/bin/fetch-private-package
```

Even with secret mounts, build scripts can still write secrets into outputs. Once credentials leak into images/layers/logs, **revoke/rotate and rebuild**—never just delete files in a later step.

## 11. Auditing Accounts and Groups Inside Images

Images typically contain `/etc/passwd`, `/etc/group`, and sometimes other NSS sources. Unneeded accounts expand configuration surface; however, **blindly deleting account files is rarely proper hardening**.

### 11.1. What to Inventory?

- UID/GID and account names.
- Shells, home directories, and file ownership.
- Whether runtime processes actually use those accounts.
- Which packages/services created each account.
- Whether any account holds credentials/SSH keys or real login paths.
- Whether groups affect volume/file access rights.

Read-only inspection commands when the image **has a shell**:

```bash
id
cat /etc/passwd
cat /etc/group
grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

For shell-less distroless images, use external image filesystem/SBOM inspection tools—never install a shell into the final image just to inspect.

### 11.2. Don't Confuse an Account Record with a Login Surface

Seeing `root:x:0:0:...` in `/etc/passwd` **does not mean** an SSH server is running or the app process uses UID 0.

SSH login requires sshd, networking, keys/passwords, PAM/account policies, and more. Distinguish:

- **Root entry:** Linux user metadata record.
- **Running UID:** process identity.
- **Authentication surface:** listening services/daemons and credentials.
- **Host privilege:** user namespaces, capabilities, mounts, and host policies.

### 11.3. System Accounts Can Be Dependencies

Libraries may call `getpwuid` to look up user/home directories; daemons or packages may require specific owners/groups. Deleting `/etc/passwd` or all system accounts can break lookups, startups, or file access.

Prefer omitting **packages/services** that create excess accounts instead of stripping all entries. Before removing any account, verify dependencies, file/volume ownership, and test.

### 11.4. `nologin` Does Not Block Every Execution Path

Setting shell to `/usr/sbin/nologin` or `/bin/false` blocks some interactive login paths, yet does not constrain what a service running as that UID can do. Still manage keys, sudo, processes, service configs, filesystem permissions, and tokens.

## 12. Creating a Non-Root Runtime Identity

### 12.1. Numeric UID/GID

If the application needs no username lookups, use simple numeric UID/GID:

```dockerfile
# Illustrative snippet; assumes binary exists in build context.
COPY --chown=10001:10001 app-binary /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

Advantage: avoids creating named accounts in the final image. Yet if runtimes/libraries require usernames or home directories, supply matching metadata.

### 12.2. Named Accounts When Needed

On Debian-based images with user-management tools:

```dockerfile
RUN groupadd --system --gid 10001 appgroup \
    && useradd --system --uid 10001 --gid 10001 \
       --home-dir /nonexistent --shell /usr/sbin/nologin appuser
USER 10001:10001
```

Snippet only; do not assume every base provides `groupadd`/`useradd` or `/usr/sbin/nologin`. If minimal final bases lack those tools, use numeric UIDs or generate metadata in a build stage cleanly instead of installing full user-admin suites.

### 12.3. File Ownership and Writable Directories

Running non-root can trigger `Permission denied` if copied files have wrong owners/modes.

- Identify exact paths requiring writes.
- Use `COPY --chown` or set ownership cleanly during build.
- Never make entire source/binary directories writable just to cover one cache directory.
- Under read-only rootfs, provide appropriately scoped temp/volume mounts.
- With user namespace remapping, calculate external UID/GID via `uid_map`/`gid_map` before adjusting host volumes.

Never fix permission errors with `chmod 777` or reverting to root unconditionally.

## 13. Removing Unneeded Daemons and Login Utilities

A typical API container needs no SSH server, cron, systemd, or extra background services.

### 13.1. Distinguish Installed Packages from Running Processes

A package may be installed while its daemon never starts. During reviews, check:

- Executable exists in the image.
- Entrypoint or service manager starts it.
- An actual network listener/socket opens.
- Corresponding accounts/credentials exist.

**Never report "SSH exposed" just from spotting `openssh-server`**; verify running processes/ports. Even when inactive, unneeded packages should still be removed to slim inventory and future abuse risk.

### 13.2. Never Run SSH Inside Containers for Debugging

Use Kubernetes logs, metrics, traces, Events, controlled `kubectl exec`, or policy-governed ephemeral debug containers rather than baking SSH daemons/keys into images.

Node SSH private keys must never be copied into application images. Nor should container runtime sockets or `hostPath` mounts be added "for debugging convenience."

## 14. Entrypoints and Shell-Form Commands

Distroless/`scratch` images usually lack `/bin/sh`. A Dockerfile with:

```dockerfile
CMD node dist/server.js
```

uses shell form, which depends on a shell at runtime. When images lack shells, prefer exec form:

```dockerfile
CMD ["node", "dist/server.js"]
```

Or:

```dockerfile
ENTRYPOINT ["/server"]
```

Exec form:

- Requires no shell to launch.
- Avoids an unnecessary shell-parsing layer.
- Specifies executables/arguments unambiguously.
- Typically forwards signals directly to the main process better than wrappers lacking `exec`.

However, **exec form is not an anti-RCE mechanism**. Process privileges are still governed by UID/GID, capabilities, mounts, seccomp/MAC, secrets, and policies.

### 14.1. Are Startup Scripts Needed at Runtime?

If the app uses shell scripts to:

- Run migrations.
- Generate configs from environment variables.
- Wait for DB readiness.
- Download packages at startup.
- Execute build commands.

Analyze each task and shift whatever fits into builds, Jobs, init containers, or application code. If a shell is genuinely mandatory, keep it with documented approval and narrow permissions rather than deleting it and forcing brittle workarounds.

## 15. Replacing Debug Tools with Designed Observability

Plan debugging **before** stripping shells, `curl`, `ps`, or `strace`:

- Structured app logs to stdout/stderr.
- Metrics and distributed traces.
- Readiness/liveness/health endpoints.
- Kubernetes Pod statuses, Events, and container restart history.
- Authorized node/runtime process, file, and network telemetry.
- Dedicated debug images or tool-enabled staging environments.
- Investigation runbooks needing no root access into containers.

### 15.1. Kubernetes Ephemeral Containers

Where cluster version and RBAC allow, ephemeral containers aid debugging. Remember a debug container is **a separate process/container**:

- It can have its own UID, capabilities, and filesystem.
- Process namespace/target visibility depends on Pod configuration.
- Never assume `id` output inside a debug container reflects the app's UID.
- Never grant `privileged` or open host mounts just to observe.
- Never print secrets into debug terminals/logs outside authorized tasks.

### 15.2. Lacking a Shell Does Not Eliminate Code Execution Paths

Language runtimes still interpret code and handle requests; RCE needs no shell. Protecting app logic, secrets, IAM/RBAC, NetworkPolicies, and syscall privileges remains mandatory.

## 16. Health Probes Without Pulling in `curl`

A common shell-form Docker HEALTHCHECK:

```dockerfile
HEALTHCHECK CMD curl -f http://localhost:8080/healthz || exit 1
```

This creates a dependency on `curl` and a shell. In Kubernetes, use kubelet-executed HTTP probes instead:

```yaml
readinessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 3
  periodSeconds: 10
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  initialDelaySeconds: 15
  periodSeconds: 20
```

Conditions: the app actually serves `/healthz`, and thresholds fit real startup and load behavior. Readiness controls traffic; liveness triggers restarts. Never copy probe timings blindly without testing, or restart loops can result.

## 17. Components Easily Removed by Mistake

| Component | Symptom When Missing | How to Verify |
|---|---|---|
| CA certificates | HTTPS/TLS verification errors | Call valid TLS endpoint, inspect trust chain |
| libc/dynamic loader | Binary fails to start or reports loader error | Inspect executable and linkage in build/staging |
| Native addons | Module import/runtime crash | Integration tests on final image |
| DNS/resolver | Cannot resolve service names | Test DNS inside deploy environment |
| Timezone data | Wrong times or named timezone not found | Test business dates/schedules |
| Locale data | Formatting/encoding failures | Test i18n/Unicode |
| Fonts/rendering libs | PDFs/images/charts render improperly | Visual regression/output tests |
| Account/group metadata | UID/home/group lookup errors | Test NSS and related libraries |
| Templates/migrations | Secondary code paths fail | Business, migration, and error-path tests |
| Writable temp dir | `EROFS`/`EACCES` | Test write/read/delete under real UID |
| Custom cert/key stores | Cannot authenticate to upstreams | Test environment trust stores/configs |

### 17.1. Checking Dynamic Libraries

In authorized build or staging environments:

```bash
file ./server
readelf -d ./server
```

The dynamic section lists `NEEDED` libraries for dynamically linked binaries. On untrusted executables, never run `ldd` carelessly; prefer static metadata inspection tools that do not execute code.

Statically linked binaries can still require CA files, timezone data, configs, or runtime-mounted DNS resolvers.

### 17.2. The Runtime Can Supply Some Files

`/etc/resolv.conf`, `/etc/hosts`, and `/dev` devices are typically mounted by the container runtime/Kubernetes. Never copy host files into images to "complete Linux"; distinguish what belongs in the image from what runtime mounts at startup.

## 18. Inventorying Packages, Accounts, and Executables Before and After

Reliable inventories combine:

1. Package manager database or artifact SBOM.
2. Filesystem/layer inventory.
3. Metadata: `USER`, `ENTRYPOINT`/`CMD`.
4. Runtime processes and network listeners.
5. Account/group lists and file ownership.

### 18.1. Commands to List Packages in Images with Tools

```bash
# Debian/Ubuntu:
dpkg-query -W

# Alpine:
apk info -vv

# RHEL/Fedora:
rpm -qa
```

Run only distro-appropriate commands in authorized environments. Distroless or `scratch` may lack package managers. **No `apt` inside an image does not mean zero OS vulnerabilities.**

### 18.2. Identities and Accounts

```bash
id
cat /etc/passwd
cat /etc/group
grep -E '^(Uid|Gid|Groups|CapEff):' /proc/self/status
```

In-image tools are not required in final images. Inventory externally via image filesystem/SBOM inspection, and observe process UIDs from runtime telemetry.

### 18.3. Image Inspection Commands

```bash
docker image inspect registry.example.com/team/api:review \
  --format '{{json .Config.User}}'
docker image inspect registry.example.com/team/api:review \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'
docker history --no-trunc registry.example.com/team/api:review
```

Notes:

- `Config.User` can be overridden by runtime/Pod specs.
- Image history can expose build commands or sensitive info from flawed pipelines; never publish raw output carelessly.
- Seeing a tool/package in history does not prove it remains in the merged filesystem, yet flags potential residue in earlier layers.
- To verify real running processes, inspect `/proc/<pid>/status` or runtime telemetry.

## 19. SBOMs and Vulnerability Scans: Evidence, Not Scorecards

DevSecOps teams should generate SBOMs and scan the **final image digest**. Tools can run inside CI/analysis environments rather than inside runtime images.

Examples using organization-approved tools:

```bash
# Replace placeholder digest with an authorized real digest.
syft registry.example.com/team/api@sha256:<verified-digest> -o table

trivy image --scanners vuln \
  registry.example.com/team/api@sha256:<verified-digest>
```

Syntax illustrates workflow; verify tool versions and registry auth. Equivalent tools providing comparable inventories and CVE analysis can be substituted.

### 19.1. Before/After Comparison

| Metric | Old Image | New Image | Required Evidence |
|---|---|---|---|
| OS package count | … | … | SBOM + package inventory |
| App dependencies | … | … | Lockfiles/runtime deps |
| Compilers/Git/debug binaries | … | … | Filesystem/layer inventory |
| Unneeded accounts/groups | … | … | Inventory and owners |
| CVE findings | … | … | Scans using same DB/tool where feasible |
| Image bytes | … | … | Registry/layer sizes |
| Runtime UID/capabilities | … | … | Process/Pod status |
| Functional tests | … | … | Tests on final artifact |
| Rollback | … | … | Prior digest and recovery procedure |

### 19.2. Don't Improve CVE Scores by Blinding Scanners

Findings may drop because packages were genuinely removed, yet also because scanners failed to parse metadata or statically linked binaries. Smaller sizes and green reports do not prove every dependency was analyzed.

A package with a CVE might not sit on a reachable code path; assess exploitability, yet if the package **is unnecessary at runtime**, removing it clearly cuts attack surface. If mandatory, patch/change bases and reduce exposure; **never delete metadata just to pretty up reports**.

## 20. Kubernetes `securityContext` Is Still Mandatory on Minimal Images

A binary-only image remains dangerous if its Pod enables `privileged`, mounts the runtime socket, or holds an overly broad service account.

Illustrative manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: minimal-api-demo
  namespace: demo-security
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      # Replace with real digest of a verified image.
      image: registry.example.com/team/api@sha256:<verified-digest>
      ports:
        - containerPort: 8080
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      readinessProbe:
        httpGet:
          path: /healthz
          port: 8080
        periodSeconds: 10
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 64Mi
```

This is a learning sample, **not directly deployable**: namespaces, image digests, endpoints, UIDs, and resource values must be prepared/tested.

### 20.1. Independent Policy Layers

- **Minimal image:** trims excess packages/files/tools.
- **Non-root:** process needs no UID 0.
- **Capabilities/no privilege escalation:** restricts kernel powers.
- **Seccomp/MAC:** restricts syscalls/access per policy.
- **Read-only rootfs:** blocks writes to rootfs; mounts/volumes keep their own permissions.
- **Kubernetes RBAC/IAM:** limits token/credential permissions at target systems.
- **NetworkPolicy:** enforces allowed network flows via CNI.
- **Node patching:** protects shared host kernel/runtime.

**Never think deleting `/etc/passwd` or omitting shells replaces these layers.**

## 21. Functional Test Plan After Component Reduction

| Test Group | What Must Be Proven |
|---|---|
| Startup | Executable runs cleanly with no missing loader/libs |
| Readiness/liveness | Endpoints respond reliably within thresholds |
| DNS/TLS | Service resolution and certificate validation succeed |
| Timezone/locale | Dates, times, and formatting meet business rules |
| Native dependencies | Required dynamic libs/addons work properly |
| File access | UID/GID permissions, volumes, and temp paths work |
| Graceful shutdown | Process handles `SIGTERM` and completes work within SLA |
| Fault handling | Upstream/DB failures, caching, retries, and diagnostics behave properly |

### 21.1. Test the Final Image, Not Only the Builder

Builders carry compilers, shells, and CAs. Final stages can miss runtime files. Therefore passing unit tests inside the build stage **does not prove** the final image runs.

Run smoke/integration tests against the **final artifact** in staging matching production runtime/kernel/network/storage conditions.

### 21.2. Test Failure Paths, Not Just Happy Paths

Helper binaries or templates may be invoked only on error requests, migrations, or shutdowns. Those files won't fail a simple `GET /healthz`. Build tests for recovery, retries, alternate TLS chains, full volumes, and restarts.

## 22. Supply Chain: Building Minimal Yet Trustworthy Images

```mermaid
flowchart LR
    S["Source + dependency lockfile"]
    B["Multi-stage CI build"]
    I["Final image digest"]
    Q["SBOM, scans, runtime tests"]
    P["Provenance/signatures per policy"]
    R["Registry with least-privilege push/pull"]
    D["Deploy by digest"]
    M["Runtime policies + monitoring"]
    S --> B --> I --> Q --> P --> R --> D --> M
```

Principles:

- Trusted base images with active update schedules.
- Isolated CI runners; never expose root/broad registry credentials to untrusted builds.
- Dependencies governed by reviewed lockfiles/manifests.
- No build secrets written into layers/logs.
- Final image scanned with SBOM generated.
- Registry tokens scoped tightly to repo/role and lifespan.
- Signing/provenance and admission policies enforced per organization rules.
- Digest-pinned deployments with tested rollback paths.

**Multi-stage builds do not cleanse malware already inside artifacts.** Nor do signatures prove apps lack vulnerabilities; all control layers must work together.

## 23. Scenario A — Compiler and Git Still Inside Final Image

**Current state:** Single-stage Dockerfile installs Git/GCC/Make and runs the app in the same stage.

**Analysis:**

1. List dependencies used solely for compilation.
2. Isolate the builder containing toolchains.
3. Create a runtime stage holding only the app and runtime libraries.
4. Copy exact binaries/compiled outputs.
5. Scan and build an SBOM from the final digest.
6. Test paths exercising native libraries.
7. Verify compilers/Git are absent from the final artifact.

**Avoid:** merely appending `RUN apt-get purge git gcc make` in a later Docker layer, since earlier layer bytes can remain.

## 24. Scenario B — `scratch` Missing CA Bundle

**Current state:** API starts cleanly yet outbound HTTPS fails with `x509: certificate signed by unknown authority` after switching bases.

**Likely cause:** `scratch` includes no default CA trust store. Verify actual chain, hostname, trust store, and TLS error rather than guessing solely from image name.

**Proper remediation:**

- Choose a runtime base with a maintained CA trust store, or copy an approved bundle.
- Test both valid certificates and untrusted certificates.
- Never switch to `InsecureSkipVerify` or disable TLS checks to "fix" the image.

**Lesson:** security means **preserving essential components**, not deleting CAs because they take bytes.

## 25. Scenario C — Deleting Accounts Breaks Application Startup

**Current state:** A minimization script strips most of `/etc/passwd`. The app runs with a numeric UID yet a library needs a username/home directory.

**Analysis:**

- Named accounts and runtime UIDs are distinct concepts.
- Some libraries depend on NSS lookups.
- Deleting root or system user records does not reduce kernel privileges.
- Blind deletion can break ownership/identity lookups.

**Remediation:** keep minimal required records or fix how the app resolves home/configs, testing under the real UID/GID. Prefer omitting excess packages/services rather than arbitrarily editing system files.

## 26. Scenario D — No Shell, Yet Credentials Abused

**Current state:** A distroless API suffers RCE; the attacker uses the app's Kubernetes token to call the API.

**Analysis:** Lacking a shell does not protect tokens readable by the app. Non-root Linux UIDs, dropped capabilities, and minimal images do not restrict Kubernetes RBAC.

**Response:**

1. Capture Pod/container IDs, image digest, node, and runtime events.
2. Preserve application/Kubernetes API audits and network telemetry.
3. Inspect token automount, service account, RoleBindings, and cloud identities.
4. Revoke/rotate potentially exposed credentials.
5. Patch RCE, tighten RBAC/IAM and network egress.
6. Rebuild/redeploy trusted artifacts and heighten monitoring.

## 27. Capstone Practice — Refactoring a Tool-Heavy Dockerfile

> **Environment:** lab/staging. Never insert real secrets into builds, never mount host Docker sockets into production Pods, and never require node root access to practice.

Initial Dockerfile:

```dockerfile
FROM node:22-bookworm

WORKDIR /app
RUN apt-get update && apt-get install -y git gcc make curl vim openssh-server

COPY . .
RUN npm install
EXPOSE 8080
CMD npm start
```

### 27.1. Issues

- Build and runtime share one stage without dependency separation.
- Git/compiler/editor/SSH server remain in the final image.
- APT package lists are not cleaned.
- `COPY . .` reflects an uncontrolled build context; can drag in unwanted files.
- `npm install` lacks lockfile repeatability compared to `npm ci` when using npm lockfiles.
- No non-root `USER` declared.
- Shell-form `CMD`.
- No scan/SBOM evidence, tests, or provenance.

### 27.2. Refactoring Requirements

1. Use a builder stage with dev/build dependencies.
2. Install production dependencies via lockfile in a separate stage.
3. Final stage includes only Node runtime, `dist`, dependencies, and truly needed assets.
4. Keep compilers, editors, Git, and SSH server out of runtime.
5. Run non-root with clean file/volume permissions.
6. Use exec-form `CMD` and an app-served health endpoint.
7. Test TLS/DNS/native dependencies/DB/shutdown on the final digest.
8. Generate SBOM/CVE scans and explain the package delta.
9. Check Pod `securityContext`, runtime UID, and NetworkPolicy.
10. Document rollback digest and shell-less production debugging workflows.

### 27.3. Guided Solution

The multi-stage Node.js pattern in Section 8 is the starting point. If a native addon needs a runtime shared library, install **only that library**, never the compiler. If the app needs migration scripts/templates, copy those exact directories and test. Never mark passing solely because image size shrank.

### 27.4. Evidence to Submit

| Evidence | Contents |
|---|---|
| Dockerfile diff | Stages and tools separated |
| Image digest | Verified final artifact |
| OS/app inventory | Actual remaining packages |
| Account inventory | UID/GID, required named accounts |
| Security baseline | Runtime UID, capabilities, mounts, tokens, seccomp |
| Tests | Startup, TLS, DNS, write paths, probes, shutdown |
| SBOM/scan | Reports bound to final digest |
| Deployment | Registry/provenance and rollback |
| Exceptions | Retained tools/packages, justification, and owner |

## 28. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Smaller image = always safer." | Size is only one metric; evaluate CVEs, origin, tests, and runtime policy. |
| "No shell means RCE is impossible." | Apps still have runtimes, syscalls, and credentials. |
| "Deleting packages in a later layer makes the image spotless." | Bytes in prior layers can persist. |
| "No `apt` means zero OS vulnerabilities." | Files/binaries/libraries can still exist. |
| "Must delete the root entry in passwd." | Root record does not set process UID; deletion can break NSS. |
| "Running `USER 10001` enables user namespaces." | Setting UID and user namespace remapping are separate mechanisms. |
| "Builder scan PASS means final stage PASS." | Final artifacts have different bases/dependencies and need separate scans. |
| "Having an SBOM means every binary was detected." | Coverage depends on tools, metadata, and artifact types. |
| "Adding curl and a shell is the only way to debug." | Use probes, logs, metrics, runtime telemetry, and separate debug images. |
| "A signed image means all packages are safe." | Signatures/provenance verify origin, not fix vulnerabilities. |
| "A low CVE count is enough." | Assess components, exploitability, scanner coverage, and functionality. |
| "Disabling TLS verify to use scratch is reasonable." | This weakens security; restore proper CA trust instead. |

## 29. Self-Assessment Questions with Answers

**Q1.** Does a genuinely self-contained Go binary need the Go compiler in the final image?  
**Answer:** Normally no; keep it in the build stage and copy only the binary and needed runtime files.

**Q2.** Does `RUN apt-get install git` followed by `RUN apt-get purge git` remove Git bytes from every layer?  
**Answer:** Not guaranteed. Multi-stage builds provide a cleaner boundary.

**Q3.** Does `root:x:0:0` in `/etc/passwd` mean the process runs as root?  
**Answer:** No. Check image `USER`, runtime config, and process `Uid`.

**Q4.** Can a shell-less distroless image still have its cloud credentials abused?  
**Answer:** Yes, if the process can read credentials and call cloud APIs.

**Q5.** After moving to `scratch`, an app fails TLS. Should certificate validation be turned off?  
**Answer:** No; supply an approved CA trust store or pick a suitable base.

**Q6.** Which stage's scan best reflects deployment?  
**Answer:** The released and executed final image digest.

**Q7.** Does `USER 10001` automatically create a user namespace?  
**Answer:** No. User namespaces are a separate runtime mapping mechanism.

**Q8.** Can you drop `curl` from an image and still have Kubernetes HTTP readiness probes?  
**Answer:** Yes, if the app serves an endpoint and uses `httpGet` probes.

**Q9.** A package has a CVE yet is needed by a native addon—should you delete it?  
**Answer:** Never delete blindly; patch/upgrade/change base and test, or adjust architecture.

**Q10.** Why compare before/after using digests instead of `latest`?  
**Answer:** Tags can change contents; digests identify exact artifacts.

## 30. Runtime Image Design Acceptance Checklist

### Component List

- [ ] Runtime contract exists for executables, interpreters, shared libs, CAs, DNS, timezones, configs, and writable paths.
- [ ] Compilers, Git, package build headers, test runners, caches, and excess source stay out of the final image.
- [ ] Every runtime package/binary beyond the app has a justification and owner.
- [ ] No SSH servers, editors, package installers, or debuggers included solely for convenience.
- [ ] No unneeded daemons or open ports running.
- [ ] Base image has trusted source, patch cadence, and managed digests.
- [ ] Alpine/distroless/`scratch` compatibility verified if used.
- [ ] Zero credentials/secrets in layers, history, or copied files.

### Identity and Privileges

- [ ] Process runs non-root where possible with proper file permissions.
- [ ] Accounts/groups inventoried; system accounts or `/etc/passwd` not stripped recklessly.
- [ ] No keys/tokens/passwords inside the image.
- [ ] Entrypoint uses exec form where appropriate; graceful shutdown tested.
- [ ] Read-only rootfs and writable volumes function under the real UID/GID.
- [ ] Seccomp/capabilities/`no-new-privileges` enforced independently.
- [ ] No `privileged`, `hostPath`, or runtime sockets outside approved exceptions.
- [ ] Service accounts, RBAC, cloud IAM, and NetworkPolicies follow least privilege.

### Release Verification

- [ ] SBOM and scans bound to the **final digest**.
- [ ] Package delta documented alongside CVE/coverage change explanations.
- [ ] Image inspect/history reviewed per sensitive-data rules.
- [ ] Startup, HTTPS, DNS, file writes, probes, graceful shutdown, and secondary failure paths tested.
- [ ] Logs, metrics, traces, and shell-less debugging workflows confirmed.
- [ ] Registry enforces push/pull limits and provenance/signatures per policy.
- [ ] Rollback digest and base/dependency patch rebuild schedules exist.
- [ ] Host kernel/runtime/nodes protected separately—never rely solely on minimal images.

## 31. Key Terms

- **Base image:** artifact serving as the foundation of a Dockerfile stage.
- **Final runtime image:** resulting artifact distributed/executed on container runtimes.
- **Build dependency:** packages, tools, and libraries used during build/test.
- **Runtime dependency:** components needed while the application runs.
- **Multi-stage build:** separating builder and final stages to ship only required outputs.
- **Attack surface:** interfaces/components exposed to impact or exploitation.
- **Distroless:** minimal runtime image family typically lacking shells and package managers.
- **`scratch`:** empty base carrying no default underlying filesystem.
- **Alpine/musl:** distro/libc that can differ from glibc compatibility.
- **Image layer:** filesystem layer forming an image; older layers can retain hidden bytes.
- **Whiteout:** representation deleting/hiding files in a new layer's merged filesystem.
- **SBOM:** inventory of an artifact's software components within tool capabilities.
- **CVE scan:** assessment of disclosed vulnerabilities across detected components.
- **Image digest:** content-based identifier binding scans/provenance to exact artifacts.
- **Provenance:** evidence of artifact build origin and process.
- **Non-root:** process executing with a non-zero UID inside the current user namespace.
- **User namespace remap:** UID/GID mapping between child and parent namespaces.
- **Exec form:** `ENTRYPOINT`/`CMD` written as an executable-and-arguments array.
- **Runtime contract:** documented dependencies and behaviors required for the app to run.
- **Read-only root filesystem:** blocks writes to rootfs; mounts/volumes retain separate permissions.
- **Least privilege:** granting strictly required components and permissions for the purpose.
- **Defense in depth:** layering multiple independent protective controls.

## 32. Summary: Fewer Components Must Still Operate Cleanly

Removing unnecessary packages, tools, and accounts is a **runtime design decision**, not a file-deletion contest. A solid image combines **clear inventory, right dependencies, low-privilege identities, and verifiable evidence**.

Remember six principles:

1. **Inventory before removing:** know which binaries, libraries, CAs, timezones, configs, users, and writable paths the app needs.
2. **Separate build and runtime:** multi-stage builds keep compilers, Git, test tools, and excess source out of production.
3. **Understand layers:** deleting in later layers does not guarantee old data vanishes; never embed secrets.
4. **Scope identities properly:** run non-root, audit accounts/groups, never break `/etc/passwd` blindly.
5. **Do not rely on in-image debug tools:** design logs, metrics, probes, traces, and external debugging workflows.
6. **Prove via the final artifact:** final digest, SBOM, scans, regression tests, runtime policy, provenance, and rollback.

**Core message:** minimal images deliver security value only when every remaining component has a clear justification, every removed component is proven unneeded by tests, and the full artifact operates within complementary DevSecOps controls. This keeps images easy to inventory, patch, strip of bloat, and run reliably in long-lived production container environments.
