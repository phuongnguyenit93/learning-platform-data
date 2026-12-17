# Minimal, Distroless, and Scratch Images

> **Chapter:** Image Design  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Focus:** Designing container images with a small runtime filesystem, few unnecessary components, and verifiable origin while preserving correctness, operability, updatability, and vulnerability visibility.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **small images**, **minimal images**, **distroless**, and **`scratch`**, instead of equating "fewer MB" with "secure."
2. Explain the attack surface created by shells, package managers, runtime libraries, admin utilities, dynamic linkers, system configs, and process privileges; distinguish real risk from unfounded assumptions.
3. Read **multi-stage build** Dockerfiles that separate build dependencies from runtime and control base images, versions, digests, and package sources.
4. Determine whether a program requires dynamic libraries (`glibc`/`musl`), shared objects, C libraries via CGO/FFI, CA certificates, timezone data, `/etc/passwd`, DNS resolvers, or writable directories.
5. Build and test a Go HTTP service with no C dependencies running on `scratch` or distroless; configure non-root execution, a high port, a read-only filesystem, and graceful shutdown signals.
6. Select appropriate runtime images for Go, Java, Node.js, Python, .NET, and apps with native extensions instead of forcing `scratch` at all costs.
7. Apply SBOMs, vulnerability scanning, image signing, provenance, digest pinning, CVE updates, CI/CD policies, and Kubernetes controls to protect the supply chain.
8. Design workflows for debugging, observability, rollback, and incident response when production images lack shells or package managers.

## 1. Context: Images Are One Layer of Defense in Depth

A container image is an artifact consisting of filesystem layers, image configuration (entrypoint, environment, user, working directory, etc.), and program content. When deployed, the container runtime creates a process from that image, providing namespaces, cgroups, mounts, networking, and other policies. In standard Linux containers, the image **does not bring an independent Linux kernel**; the kernel still comes from the host.

An image may contain:

- The application program.
- An interpreter or language VM (`python`, `node`, Java runtime, .NET runtime).
- Runtime libraries (`libc`, crypto libraries, DNS, database clients).
- Shells, package managers, diagnostic utilities (`sh`, `bash`, `curl`, `wget`, `apt`, `apk`).
- Config files, CA certificates, timezone data, resolver configuration.
- Account/group metadata and filesystem permissions/ownership.
- Leftover build artifacts, caches, docs, test files—even secrets if the build process was flawed.

When all you need is an HTTP server, leaving compilers, git, package managers, shells, and thousands of unused files inside the production image increases management overhead and tools an attacker can abuse after compromising the application.

### 1.1. Model from Source to Runtime

```mermaid
flowchart TD
  SRC["Source code + lockfile + build recipe"]
  B["Builder image: compiler, tools, dependencies"]
  OUT["Artifact: binary / application bundle"]
  R["Runtime image: app + mandatory dependencies"]
  OCI["Registry: digest, signature, SBOM, provenance"]
  D["Container process: non-root, policy, limits"]
  K["Host: kernel, OCI/CRI runtime, node agents"]
  SRC --> B --> OUT --> R --> OCI --> D --> K
```

This diagram models the workflow; not every app syscall goes through the registry or runtime daemon. At runtime, the process normally issues system calls directly to the host kernel within its granted privileges.

**A minimal image does not fix kernel bugs, runtime flaws, or Pod misconfigurations.** Pair it with image/SBOM scanning, artifact signing and verification, registry RBAC, secrets management, least privilege, seccomp/LSM, NetworkPolicies, node patching, and runtime monitoring.

### 1.2. Why "Smaller Image = Better Security" Is an Incomplete Argument

Removing unneeded components **can** reduce packages/libraries needing patches and tools available to attackers. However:

1. A tiny application binary with an RCE vulnerability is still dangerous.
2. A statically linked binary can embed vulnerable libraries that scanners relying only on OS packages miss.
3. Lacking a shell does not stop an attacker from running code through an interpreter, library, or other RCE path.
4. Images missing CA certificates or timezone data can break TLS/time logic, hurting availability and even tempting unsafe workarounds.
5. A base image labeled "minimal" that goes un-updated can be less secure than a larger base that is actively patched and verified.
6. Lacking a package manager hinders ad-hoc hotfixing, **yet** systems must still maintain clean rebuild/redeploy update paths.

The design goal is **minimizing components not required for functionality while preserving compatibility, updatability, observability, and recoverability**.

## 2. Definitions: Minimal, Distroless, and Scratch

### 2.1. "Minimal Image" Is a Design Goal, Not a Separate OCI Format

"Minimal image" generally means an image keeping **as few components as possible** to run a defined workload, though no global standard specifies an exact MB cutoff for "minimal." You can start from a small distribution like Alpine or a Debian/Ubuntu runtime-only image and strip unneeded packages.

A minimal image **may still include a shell and package manager**, depending on the choice. For example, Alpine typically includes BusyBox shell and `apk`; thus small Alpine is not synonymous with distroless.

### 2.2. Distroless: A Runtime Filesystem Without a Full Admin OS

**Distroless** describes packaging focused strictly on the application and components needed to **run**, typically **without a shell or package manager**. Different distroless image lines may serve:

- Static binaries.
- Dynamic binaries requiring `glibc` and system libraries.
- Java, Node.js, Python, or specialized language runtimes (depending on the published product/tag set).

A distroless image still contains select system files, libraries, certificates, and account metadata. Do not interpret "distroless" as "distro-free," "zero OS CVEs," or "runs every app."

For instance, Google Distroless offers lines such as `static`, `base`, and `cc` with `nonroot` variants built on Debian; tags, underlying distros, and versions evolve over time. **Check official pages and actual digests** when choosing for a project.

### 2.3. `scratch` Is an Empty Root Image in a Dockerfile

`FROM scratch` tells a build stage not to inherit a filesystem from any base image. It is **not** a Debian/Alpine package name or a runtime image with preinstalled utilities. The final stage contains **only files you explicitly `COPY` or create during the build**.

Example:

```dockerfile
FROM scratch
COPY --from=builder /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

This snippet is a **fragment**, unbuildable without a `builder` stage. It works only if `/server` and its runtime dependencies satisfy running in a nearly empty filesystem.

A dynamically linked binary needing `/lib64/ld-linux-x86-64.so.2` or `libc.so.6` will fail in `scratch` if those files are missing, even if the executable was copied into place.

### 2.4. Comparison Table

| Characteristic | Distro-Based Minimal (e.g., Alpine) | Workload-Appropriate Distroless | `scratch` |
|---|---|---|---|
| Default filesystem | Includes partial distro tools/userland | Only runtime components supplied by the image line | Virtually no initial files |
| Shell | Usually present, e.g., BusyBox `sh` | Typically **absent** in production variants | Absent unless explicitly copied |
| Package manager | May be present, e.g., `apk` | Typically absent | Absent |
| Dynamic libraries | Per distro; Alpine typically uses musl | Per image line (with/without glibc and extra libs) | Self-supplied if app needs them |
| CA certs/timezone | Depends on installed packages | Depends on publisher/image line | Must be explicitly provided if needed |
| Image footprint | Usually smaller than full distro | Usually carries only needed runtime | Only copied files + metadata |
| Debugging via `sh`/`apt` in container | Possible depending on image and policy | Usually no | No |
| Supports non-root | Yes | Yes; many lines offer `nonroot` variants | Yes, via `USER <numeric UID>:<numeric GID>` |
| Automatically 100% secure | No | No | No |
| Best suited for | Apps needing small userland/tools/libraries | Apps with known runtime deps and out-of-image debugging | Static binaries or deliberately assembled runtime file sets |

**Never pick an image by size alone.** Across different build backends, architectures, libcs, tar compression, or layer sharing, displayed sizes may not reflect real risk or cost.

### 2.5. When to Choose Which?

```mermaid
flowchart TD
  A["Are runtime dependencies well understood?"]
  B{"Can it be packaged as a static Linux binary?"}
  C["Try scratch or distroless static"]
  D{"Needs libc / dynamic language runtime?"}
  E["Choose matching distroless or runtime-only image"]
  F["Choose supported minimal distro, strip excess"]
  G["Verify TLS, DNS, timezone, user, filesystem, SLO, SBOM"]
  A --> B
  B -->|"Yes"| C --> G
  B -->|"No"| D
  D -->|"Yes"| E --> G
  D -->|"Unclear / needs special tooling"| F --> G
```

This is a technical decision flow, not a rigid rule that "Go is always scratch, Python is always Alpine." A Go app using CGO or native libraries may need `glibc`/`musl`; a Python app may need C extensions and a Python runtime; a tiny service may still need certificates and timezone data.

## 3. Attack Surface and What to Strip from Runtime Images

### 3.1. Components Present That the App Does Not Need

| Category | Examples | Why Consider Removing? |
|---|---|---|
| Build toolchain | Compilers, linkers, headers, make, git | Unneeded once built; abusable and expands patching scope |
| Package managers | `apt`, `apk`, `dnf` | Production images should be immutable artifacts, not self-modified via package managers |
| Shells & debug tools | `bash`, `sh`, `curl`, `wget`, `netcat` | Expands attacker post-RCE toolkit; yet absence does not eliminate RCE |
| Build metadata | Source, test data, caches, build temps, extra docs | Can expose paths, internal info, or unnecessary data |
| Credentials | `.npmrc`, SSH keys, cloud tokens, `.docker/config.json` | Can leak secrets via image layers/history/registries |
| Unused runtimes | Extra language packages, CLIs, DB drivers, optional modules | Expands dependency and CVE surface |
| Over-privileged files | SUID/SGID binaries, unneeded file capabilities | Can enable container/host escalation paths depending on config |

Do not remove a component if the app **genuinely needs** it for correctness. For example, CA certificates are public data required for TLS trust; deleting them can break server verification.

### 3.2. Realistic Threat Model

Suppose an HTTP API has an RCE bug and an attacker executes code under the application's privileges.

1. **With shell/tooling:** attacker can leverage preinstalled utilities, though exploit impact still depends on filesystem/network rights, seccomp, capabilities, and other layers.
2. **Without shell:** some shell-based post-exploitation techniques are less convenient, yet the attacker can still use interpreter features, fetch payloads if network allows, issue syscalls, or abuse existing code.
3. **Image running UID 0:** risk of abuse inside the container can rise even though container root does not always equal host root.
4. **Non-root + read-only rootfs + drop ALL:** reduces file-write and kernel-operation scope, yet does not eliminate the RCE bug.
5. **Overly permissive network egress:** attacker can exfiltrate data over permitted network paths regardless of shell presence.

Image minimization is **one layer of attack-surface reduction**. Pair it with application security, secret isolation, identity/RBAC, and network policy.

### 3.3. Sensitive Data in Deleted Layers Can Still Persist

Bad design example:

```dockerfile
# DO NOT USE: illustrates a flaw only.
FROM alpine:3.21
COPY secret-token.txt /tmp/secret-token.txt
RUN do-something-with-secret
RUN rm /tmp/secret-token.txt
```

Even though `/tmp/secret-token.txt` is absent from the final merged filesystem, **earlier layers can retain the data** in image history/content stores once the secret was `COPY`ed into a layer. Deleting in a subsequent layer **does not undo** putting the secret into the prior layer.

**Correct approach:** never put secrets into the build context/layers; with BuildKit use proper secret mounts for build-time credentials, and verify secrets are absent from final artifacts/logs/provenance. Runtime secrets are delivered via secret management/identity systems, never hardcoded in Dockerfiles.

## 4. Technical Core: ELF, Linking, and Runtime Dependencies

### 4.1. Static vs. Dynamic Binaries

A Linux ELF binary can be:

- **Statically linked:** library code is compiled directly into the executable, requiring no specific shared libraries at runtime for its built execution paths (though still needing data files and kernel features).
- **Dynamically linked:** ELF contains `PT_INTERP` specifying a dynamic loader and `DT_NEEDED` entries for shared libraries. If the runtime lacks the loader/library, the process fails before or during execution.

Illustrative inspection commands **on a builder/lab machine**, not inside a `scratch` image:

```bash
# On a Linux environment with distro binutils/file/ldd:
file ./server
readelf -l ./server | grep -A1 INTERP || true
readelf -d ./server | grep NEEDED || true
ldd ./server || true
```

**Limits of reading results:**

- Absence of `PT_INTERP` and `DT_NEEDED` indicates static linking, yet you must still test the executable on the target runtime/architecture and verify data-file dependencies.
- `ldd` may report "not a dynamic executable" for static binaries or behave differently across distros. **Never run `ldd` on untrusted executables**: some implementations can execute code during analysis. Using `readelf`/`objdump` on suspect artifacts is safer.
- An ELF built for `aarch64` will not run on an `x86_64` host without emulation. Verify `GOOS/GOARCH` or target triple/ABI.
- Distroless images lack shells to run these commands; inspect in **the builder, CI, or a controlled debug environment**.

### 4.2. `glibc` vs. `musl`

| Aspect | glibc Ecosystem (e.g., Debian-based) | musl Ecosystem (e.g., Alpine-based) |
|---|---|---|
| Common libc | GNU libc | musl libc |
| Dynamic loader/library paths | Follows glibc ABI and architecture | Follows musl ABI and architecture |
| Native extensions | May depend on `glibc` and GNU-specific behavior | May need rebuilding for musl or specific compatibility |
| Debugging failures | Must reconcile toolchain, shared libraries, and ABI | Same reconciliation required; not a drop-in swap for glibc |
| Image choice | Preferred when binaries need glibc/system libraries | Suitable when toolchain and dependencies support musl |

Do not copy a binary compiled against `glibc` into Alpine and assume it works just because Alpine is small. Compatibility workarounds exist, yet must be evaluated per app/ABI. Likewise, do not put dynamic binaries into `scratch` without supplying every required linker/dependency.

### 4.3. Go, CGO, and Static Linking

In Go, `CGO_ENABLED=0` typically produces an executable using only the Go runtime without linking C libraries for pure Go programs, when dependencies allow. However:

- If a dependency requires CGO (e.g., native wrappers), builds can fail or lose features.
- Set `GOOS=linux`, `GOARCH=amd64/arm64` matching the target.
- Pure Go TLS clients still require **trusted root certificates** to validate servers.
- Pure Go DNS resolution has subtle differences from `glibc`/NSS; test in real Kubernetes environments.
- `os/user` lookups and timezones may need handling when `/etc/passwd`, `/etc/group`, and `/usr/share/zoneinfo` are absent.

**Do not force `CGO_ENABLED=0` at all costs** if it breaks essential functionality; instead pick a distroless/runtime base with the required libraries.

### 4.4. Rust, C/C++, Java, Node.js, Python, and .NET

| Language / Ecosystem | Common Deployment Path | Caveats |
|---|---|---|
| Pure Go | Static Linux binary runnable on `scratch`/distroless static | Still needs CA/timezone/file permissions per functionality |
| Rust | Statically linked binary for suitable target, e.g., musl where supported | Native libs, OpenSSL, allocators, and other targets can introduce shared libs |
| C/C++ | Can be static, yet check libc, NSS, licensing, native libs | Not trivially fully static; `dlopen`/plugins may need runtime files |
| Java | Runtime-only JRE or matching distroless Java | `scratch` lacks a JVM; needs CA, timezone, fonts/native libs per app |
| Node.js | Runtime-only Node or matching distroless Node | Interpreter and native modules must match OS/libc/arch |
| Python | Runtime-only/distroless Python | Interpreter, wheels/C extensions, stdlib, CA/tz, locales |
| .NET | Matching runtime-deps/chiseled/distroless variants; native AOT where compatible | Not every .NET app can publish AOT/static |

For every language, base decisions on **dependency analysis and testing**, never marketing claims of "slim images."

## 5. Principles for Designing Minimal Production Images

### 5.1. Define Exactly What the Application Needs at Runtime

Before writing a Dockerfile, build a **runtime dependency inventory**:

| Question | Example Evidence to Verify |
|---|---|
| How does the executable run? | Static ELF, dynamic ELF, Python/Node/JVM/.NET runtime |
| Which architecture and ABI? | Linux `amd64`/`arm64`, `glibc` vs. `musl` |
| Which libraries/loader? | `readelf -l`, `readelf -d` in builder |
| Runtime data files? | CA bundle, zoneinfo, locales, fonts, templates, ML models |
| DNS and outbound TLS? | DNS via cluster resolver, trusted CA chain, configured proxies |
| Process identity? | Numeric UID/GID; are `/etc/passwd`/`/etc/group` actually needed? |
| Writable paths? | Caches, temporary files, uploads, Unix sockets, PID files |
| Signals? | SIGTERM, graceful shutdown, exit codes, PID 1 behavior |
| Startup configuration? | Environment variables, mounted Secrets/ConfigMaps, CLI flags |
| Debug/forensics? | Metrics, stdout/stderr logs, traces, out-of-image debugging workflows |

If any correctness-critical item remains "unknown," **do not switch to `scratch` merely to shave off a few MB**.

### 5.2. Separate Build Stage and Runtime Stage

Multi-stage builds allow you to:

1. Build code in an environment with compilers, package managers, headers, and build tools.
2. Select the tested final artifact.
3. `COPY --from=build` only needed files into the runtime stage.
4. Run the runtime stage as an unprivileged identity.
5. Scan and sign the **built runtime artifact**, rather than treating the builder as what gets deployed.

```mermaid
flowchart LR
  S["Source + lockfile"]
  B["Builder: compiler + deps + tooling"]
  T["Test: unit + integration + security"]
  A["Artifact /out/app"]
  R["Runtime: scratch or distroless + app"]
  I["SBOM, scan, signature"]
  P["Registry / Deploy by digest"]
  S --> B --> T --> A --> R --> I --> P
```

**Having fewer files in the final stage does not automatically scrub build secrets from all metadata/registries/logs.** Ensure build contexts, BuildKit secret handling, CI logs, and provenance do not leak sensitive info.

### 5.3. Prefer Reproducibility Over Floating Tags

| Reference Style | Characteristics | Assessment |
|---|---|---|
| `FROM ubuntu:latest` | Tag can shift; hard to trace exact build | Unsuitable for strict release control |
| `FROM alpine:3.21` | Versioned, yet tag can still receive new patches/digests | Better than `latest` for version stream; still verify digests |
| `FROM base@sha256:<digest>` | Locks artifact at a point in time | Useful for reproducibility and provenance, yet needs regular **digest bumps** |
| Internal registry mirror + digest | Controls image source and approval timing | Ensure mirror does not become a single point of compromise |

**Do not pin a digest forever.** Digests prevent builds from silently shifting base images, yet keep old CVEs if pipelines lack refresh and retest schedules.

For multi-architecture builds, the **image index/manifest list** digest differs from a **single-architecture manifest** digest. Verify the actual image pulled on `linux/amd64` and `linux/arm64` along with corresponding signing/scanning policies.

### 5.4. Never Install Packages at Container Startup

Anti-pattern example:

```dockerfile
# DO NOT USE IN PRODUCTION.
FROM debian:bookworm
CMD ["sh", "-c", "apt-get update && apt-get install -y curl && ./server"]
```

Problems: runtime requires network/package manager access and usually root privileges; behavior is non-reproducible, prone to mirror failures, and alters the environment after scanning/signing.

The sound pattern is **install all dependencies in CI**, sign/scan the final artifact, and deploy an immutable image. To upgrade dependencies, build a new image and roll out cleanly.

### 5.5. Run Non-Root and Restrict Write Access

For Linux containers, consider:

- `USER 65532:65532` or a dedicated UID/GID matching app and volumes.
- `COPY --chown` with exact ownership for any files needing writes; read-only executables do not need to be owned by root to run, nor owned by the app user.
- Intentional `WORKDIR`, never defaulting to `/root`.
- App listening on a high port (e.g., 8080), avoiding `CAP_NET_BIND_SERVICE` in standard configurations.
- Runtime `--read-only` or Kubernetes `readOnlyRootFilesystem: true`; mount volumes/`tmpfs` only where writes are genuinely needed.
- Never create unneeded SUID/SGID files or file capabilities.

Even when choosing a `nonroot` distroless variant, still verify **OCI image `Config.User`** and **runtime `securityContext`**; a tag does not replace operational evidence.

## 6. Lab: From Go Source to `scratch` and Distroless Images

### 6.1. Lab Prerequisites and Safety Boundaries

This lab is designed for learners on an **authorized development Linux VM/laptop** with Docker Engine/BuildKit or a compatible builder, an approved Go builder image, and lab registry access. Never test on production nodes.

**Constraints/bounds:**

- No external secrets, databases, or APIs required.
- HTTP server binds only `127.0.0.1:18080` on the host when run.
- Pick a **vendor-supported** Go builder tag and distroless base; examples below use sample tags for clarity—**before real deployment replace with vetted, up-to-date digests**.
- Never run Docker `--privileged`, and never mount the runtime socket into application containers.
- Never call a small image "secure" until functional tests, signing/scanning, and runtime security checks pass.

**Expected deliverables:** Two images from the **same executable**:

1. `image-lab:scratch`: final filesystem containing only the binary and CA bundle.
2. `image-lab:distroless`: final image using a distroless static runtime with no added shell/package manager.

They serve HTTP on port 8080 internally, published on host loopback port 18080.

### 6.2. Lab Source Layout

Inside the learner's own lab workspace (not inside the training system's lesson directory):

```text
minimal-image-lab/
├── go.mod
├── cmd/
│   └── server/
│       └── main.go
├── Dockerfile
└── .dockerignore
```

No external Go modules are needed in this example to minimize dependencies and avoid pulling unrelated libraries. Real applications require `go.sum`, lockfiles, dependency controls, and language vulnerability scanning.

### 6.3. Contents of `go.mod`

```go
module example.com/minimal-image-lab

go 1.24
```

`go 1.24` here sets the **minimum language version for the example**, not a requirement to use an outdated compiler. In the lab, use a **supported, patched Go toolchain** per vendor policy.

### 6.4. Contents of `cmd/server/main.go`

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    mux := http.NewServeMux()
    mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("ok\n"))
    })
    mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "text/plain; charset=utf-8")
        _, _ = w.Write([]byte("image design lab\n"))
    })

    server := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    ctx, stop := signal.NotifyContext(
        context.Background(), syscall.SIGINT, syscall.SIGTERM,
    )
    defer stop()

    go func() {
        <-ctx.Done()
        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 10*time.Second,
        )
        defer cancel()
        if err := server.Shutdown(shutdownCtx); err != nil {
            log.Printf("shutdown: %v", err)
        }
    }()

    log.Printf("listening on %s", server.Addr)
    if err := server.ListenAndServe(); err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Fatal(err)
    }
}
```

Analysis:

- Uses only the Go standard library; zero external packages and zero C libraries required here.
- `/healthz` returns `200 OK` when the HTTP server is responsive; it does not pretend to check nonexistent DBs/queues.
- `ReadHeaderTimeout` reduces slow-header exposure; this is a **demo**, not a replacement for full production HTTP hardening.
- Listens on port 8080, needing no UID 0 under normal Linux configurations.
- `signal.NotifyContext` and `Shutdown` handle SIGTERM/SIGINT for graceful pod/container termination. Real behavior still depends on termination grace periods and in-flight traffic.
- Logs go to stdout/stderr, requiring no writable log files inside the image.
- The app needs no shell, package manager, timezone files, or writable paths for its basic flow.

### 6.5. `.dockerignore` File

```text
.git
.gitignore
.env
*.pem
*.key
*.p12
*.pfx
*.log
node_modules
dist
build
tmp
coverage
```

`.dockerignore` helps constrain the build context; **it is not a foolproof secret guard**. Never leave secrets in source workspaces or pipeline logs. Allowlists or dedicated named build contexts may suit larger repos better, yet always verify which files actually reach the builder.

Do not exclude `go.mod`, `cmd/server/main.go`, or the Dockerfile from the context; the example above keeps them allowed.

## 7. Multi-Stage Dockerfile: One Builder, Two Runtime Targets

### 7.1. Complete Lab Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
#
# LAB ONLY: tags below are readable examples. For CI/production,
# replace both builder and distroless with vetted, patched digests.

FROM --platform=$BUILDPLATFORM golang:1.25-bookworm AS build
WORKDIR /src

# Example uses no external Go modules.
COPY go.mod ./
COPY cmd/ ./cmd/

# These build args are populated by BuildKit for the target platform.
ARG TARGETOS
ARG TARGETARCH

# If outbound TLS is needed, verify the builder has a valid CA bundle.
RUN test -r /etc/ssl/certs/ca-certificates.crt

RUN mkdir -p /out && \
    CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -buildvcs=false -ldflags="-s -w" \
    -o /out/server ./cmd/server

# Runtime A: no default distro filesystem.
FROM scratch AS scratch-runtime
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
    /etc/ssl/certs/ca-certificates.crt
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]

# Runtime B: a distroless line for static binaries.
FROM gcr.io/distroless/static-debian12:nonroot AS distroless-runtime
COPY --from=build /out/server /server
USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/server"]
```

**Environment suitability depends on context:** `golang:1.25-bookworm` and `gcr.io/distroless/static-debian12:nonroot` are **example tags**, not claims that they are the latest or patched at all times. Before production use, pick currently supported Go/OS/distroless releases, pin **real digests**, verify signatures/provenance, and run scans and compatibility tests.

**Component breakdown:**

| Line | Role | Caveat |
|---|---|---|
| `FROM --platform=$BUILDPLATFORM` | Runs builder on host build architecture to cross-compile Go for target | Requires BuildKit automatic platform args |
| `ARG TARGETOS`/`TARGETARCH` | Captures target `linux/amd64`, `linux/arm64`... | Not all CGO/native apps cross-compile as easily as pure Go |
| `CGO_ENABLED=0` | Disables CGO for this build | Fails or alters behavior if dependencies require native code |
| `-trimpath`, `-buildvcs=false` | Reduces dependency on build machine paths/VCS metadata | Does not guarantee byte-for-byte reproducibility alone |
| `-ldflags="-s -w"` | Strips symbol/debug info from executable, shrinking size | Can complicate debugging/forensics; store symbols separately in pipeline |
| `RUN test -r ...CA...` | Fails build early if CA source is missing | Checks existence only; still needs trust/provenance, rotation, and TLS tests |
| `FROM scratch` | Inherits no filesystem from a distro base | Lacks linker/CA/user DB/shell/tz unless explicitly copied |
| `FROM distroless/static...` | Supplies dedicated runtime base | Must pick exact variant: static vs. base/cc/language |
| `USER 65532:65532` | Requests non-root execution with numeric UID/GID | Works without `/etc/passwd` if app/runtime needs no name lookups |
| `ENTRYPOINT ["/server"]` | Exec form, bypasses shell and forwards signals directly | Wrong architecture, missing loader, or bad permissions prevent startup |

For this Go server, `scratch` strictly needs only the executable. We **intentionally include the CA bundle** because it is a common runtime asset when extending apps to make HTTPS calls; the current HTTP demo **does not verify outbound TLS**.

### 7.2. Building the Two Targets Separately

From `minimal-image-lab` in an authorized lab VM:

```bash
# Verify build platform/engine in learner's environment.
docker version
docker buildx version

# Build same source targeting Linux on host-supported architecture.
docker build --target scratch-runtime \
  --tag image-lab:scratch .

docker build --target distroless-runtime \
  --tag image-lab:distroless .

docker image ls image-lab
```

With a suitable BuildKit/builder, you can pass `--platform linux/amd64` or `--platform linux/arm64`, yet **multi-arch builds are unnecessary when the lab runs on a single architecture**. `--platform` and `ARG TARGETOS/TARGETARCH` must match the actual platform, not just rename tags.

If errors occur due to missing `buildx`/BuildKit automatic args, use an organization-supported builder or adapt the Dockerfile in the lab VM per runtime docs. Never force an `amd64` binary onto an `arm64` node and blame `exec format error` on `scratch`.

### 7.3. Running Least-Privilege Docker Tests

Run **one** image at a time to avoid host port 18080 conflicts:

```bash
docker run -d \
  --name minimal-image-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  image-lab:scratch

# From the lab VM host, not inside the container:
curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
curl --max-time 5 -fsS http://127.0.0.1:18080/
docker logs minimal-image-demo
```

Expect `ok` and `image design lab`. Once verified, clean up that container before running the other variant:

```bash
docker stop minimal-image-demo
docker rm minimal-image-demo

docker run -d \
  --name minimal-image-demo \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --pids-limit=64 \
  --memory=128m \
  -p 127.0.0.1:18080:8080 \
  image-lab:distroless

curl --max-time 5 -fsS http://127.0.0.1:18080/healthz
docker logs minimal-image-demo
```

When finished:

```bash
docker stop minimal-image-demo
docker rm minimal-image-demo
```

**Never** run `docker system prune -a --volumes` to clean up exercises on a host shared with other workloads. Never publish host ports on `0.0.0.0` or public IPs, as the demo server lacks auth/TLS.

### 7.4. Why Does the Example Use Port 8080 and UID 65532?

On standard Linux systems, high ports require no capability to bind privileged ports. UID `65532` is common in non-root images, yet **is not mandatory or "magically safer"**; organizations can pick another UID/GID per policy.

What matters is that image, filesystem ownership, volumes, and `securityContext.runAsUser` **align**, without defaulting container UIDs to root.

### 7.5. Never Use a Shell for Healthchecks

Both runtime targets intentionally lack `sh`. Therefore:

```dockerfile
# WRONG PATTERN FOR SCRATCH/DISTROLESS:
HEALTHCHECK CMD sh -c 'curl -f http://localhost:8080/healthz'
```

This fails because shell/`curl` are absent even when the app is healthy. Prefer health endpoints with **Kubernetes HTTP readiness/liveness probes**, or exec healthchecks calling the app binary itself with a dedicated check subcommand; never add a shell to production images just to run healthchecks.

### 7.6. Inspecting Image Size Without Treating It as a Security Metric

```bash
docker image ls image-lab
docker image inspect image-lab:scratch \
  --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.Config.User}}'
docker image inspect image-lab:distroless \
  --format '{{.Os}}/{{.Architecture}} {{.Size}} {{.Config.User}}'
docker history --no-trunc image-lab:scratch
```

`Size` in image inspect reflects Docker-formatted layer data, not runtime RAM or risk level. `docker history` displays layer command metadata, **yet does not prove secrets were never present**. Inspect build contexts/layers/provenance and actual program contents.

## 8. Verifying Whether a Binary Truly Fits `scratch`

### 8.1. Inspecting Inside the Builder Stage

To inspect the binary **independently of whether the final image has a shell**, learners can work inside the builder stage or export `/out/server` to an approved analysis environment.

Illustrative commands on a Linux VM with compiler/`file`/`readelf` and a trusted artifact:

```bash
file ./server
readelf -h ./server
readelf -l ./server | grep INTERP || true
readelf -d ./server | grep NEEDED || true
```

In the lab Dockerfile, the artifact resides at `/out/server` in stage `build`. Use an **authorized artifact export** workflow to inspect externally, or temporarily add an analysis step **in the lab builder stage only**:

```dockerfile
# SUGGESTED LINE TO ADD TEMPORARILY TO LAB BUILDER STAGE,
# NOT automatically included in Section 7's example Dockerfile:
# RUN test -x /out/server && file /out/server
```

If the builder lacks `file`/`readelf`, run scanners/analyzers from a dedicated CI job against the artifact rather than installing binutils into the final `scratch` image.

### 8.2. Distinguishing Three Startup Failure Types

| Error / Symptom | Possible Cause | How to Check |
|---|---|---|
| `exec /server: no such file or directory` even when `COPY` succeeded | Missing ELF interpreter/dynamic loader or wrong executable path | `readelf -l`, file existence, `PT_INTERP`, target filesystem |
| `exec format error` | Wrong OS/architecture/ABI, or invalid executable | ELF header, `docker image inspect`, target platform |
| `permission denied` | Missing execute bit, mount permissions, LSM, `noexec`, or other policy | File mode, ownership, runtime/security logs |

`No such file or directory` **does not always mean `/server` is missing**. The kernel may simply fail to find the **interpreter** requested by the ELF binary. This is a classic mistake when copying a dynamic binary into `scratch`.

### 8.3. Static Linking Does Not Remove All Runtime Dependencies

A static program may still require:

- A CA certificate trust store to validate HTTPS.
- Resolver configuration for DNS (`/etc/resolv.conf`, usually mounted/injected by runtime).
- Hostname mappings (`/etc/hosts`) and `/etc/hostname`, usually created by runtime rather than the base image.
- Timezone/locale data if code relies on zone names instead of UTC and fixed offsets.
- User/group database if code looks up user/group names at runtime.
- Config files, templates, fonts, localization data, model files.
- Writable paths for caches, Unix sockets, temporary files, or crash dumps.

**"Static" describes library linkage only**, not a guarantee against everything else an app needs to run properly.

### 8.4. Why You Should Not Copy All of `/lib` from the Builder

A bad workaround:

```dockerfile
# ANTI-PATTERN ILLUSTRATION ONLY:
FROM scratch
COPY --from=builder /lib /lib
COPY --from=builder /usr/lib /usr/lib
COPY --from=builder /out/server /server
```

This drags unnecessary files back into the final image, reintroducing dependencies/CVEs, inconsistent ABI paths, and defeating minimization.

If an app genuinely needs dynamic libraries, it is usually better to:

1. Select a **distroless `base`/`cc` or runtime-only base** with matching ABI and supported libraries.
2. Copy only an explicitly analyzed set of libraries **if you take full ownership of transitive dependencies**, loader, and data files.
3. Generate and scan an SBOM of the **final image**, reconciling real runtime dependencies.
4. Test on the exact target architecture/host.

Trial-and-error copying of random `.so` files until errors stop is not a reliable production build method.

## 9. CA Certificates, TLS, and DNS on Minimal Images

### 9.1. What Does the CA Bundle Do?

CA root certificates enable TLS clients to validate server certificates along a trust chain. If an image lacks the required trust store:

- HTTPS calls to internal registries, APIs, database proxies, or public endpoints can fail.
- Apps may report `x509: certificate signed by unknown authority` or similar trust errors.
- Teams may feel tempted to set `InsecureSkipVerify=true` or disable certificate validation—**a dangerous mistake**.

**Proper fix:** Package an organization-approved trust store and test TLS; never disable certificate verification. For private CAs, use controlled CA distribution and update mechanisms; never bake private keys into images.

### 9.2. Is the Builder's Trust Store Automatically Right for Runtime?

**Not by default.** In the lab `scratch` Dockerfile, we explicitly copied the CA bundle from the builder to:

```text
/etc/ssl/certs/ca-certificates.crt
```

and set:

```dockerfile
ENV SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt
```

This helps applications/libraries supporting that trust-store path find certificates. However:

- The chosen builder must have a valid, current CA bundle from a trusted source.
- Not all libraries/languages honor `SSL_CERT_FILE`; JVM/Node/Python follow their own rules.
- Paths and trust mechanisms vary across Linux distros and runtimes.
- Having a trust store does not guarantee hostnames, certificate chains, and system clocks are valid.
- Test against a **valid lab HTTPS endpoint** exercising the app's real code path; the simple HTTP demo server tests only inbound HTTP.

On certificate errors, check hostname, chain, clock, private CA, and proxies before assuming you just need to copy one more file.

### 9.3. Never Put Private CA Keys into Images

**Public root CA certificates** and **private keys** are completely different classes of data. Images may need public trust anchors, yet must never embed **CA signing private keys**, client certificates with private keys, or registry tokens just to "make TLS work."

For mTLS client credentials, configure proper runtime secret/identity delivery mounted only into containers needing them, with rotation plans that avoid baking keys into image layers.

### 9.4. How Does DNS Work on `scratch`?

Docker/Kubernetes typically creates or mounts `/etc/resolv.conf`, `/etc/hosts`, and `/etc/hostname` into containers. Thus even though a `scratch` base image lacks these files in its layers, they **can appear at runtime**.

However:

- Runtime DNS config varies across Docker bridge, rootless networking, and Kubernetes.
- Go's pure resolver (`netgo`) differs subtly from `glibc`/NSS, especially with custom NSS modules.
- NetworkPolicies, proxies, `ndots`, search domains, IPv4/IPv6, and internal DNS can cause failures unrelated to `scratch`.
- Never depend on shell `nslookup` inside final images to verify DNS; test the app's real code paths and inspect externally.

### 9.5. Testing TLS/DNS Beats Checking "File Exists"

| Test Case | Expectation | Evidence |
|---|---|---|
| Resolve allowed hostname | App resolves target address in target environment | App logs/traces and valid client test |
| HTTPS to valid endpoint | TLS handshake and hostname verification succeed | Integration test, no `--insecure` |
| Endpoint with untrusted cert | App properly rejects connection | Negative test against controlled lab server |
| Rotate/change internal CA | Workload follows CA update procedure | Release/rollout test, secret/config ownership |
| DNS unavailable/timeout | App retries/fails cleanly | Error budget, timeout logs, SLO |

Avoid using production URLs or real data for negative TLS tests. When updating CA bundles, **re-evaluate the trust store** and revocation/update workflows rather than pinning stale CA bundles forever.

## 10. Timezone, Locale, User Database, and Temp Directories

### 10.1. Timezone and UTC

For backend services, storing and exchanging timestamps in **UTC** prevents many conversion bugs; however, apps may still need:

- Zoneinfo database to convert to `Asia/Ho_Chi_Minh` or named zones.
- Locale/formatting for regional display and parsing.
- Library calls reading `/etc/localtime`, `/usr/share/zoneinfo`, or embedded data.

On `scratch`, timezone data **does not exist automatically**; copy it from the builder or (in Go) embed `time/tzdata` if required. Base the decision on app needs—do not copy full timezone DBs for strictly UTC services.

Test business logic across DST transitions for DST-observing zones, not just ordinary days. Never assume "setting `TZ=Asia/Ho_Chi_Minh` is enough" when the binary/runtime requires a missing timezone database.

### 10.2. `/etc/passwd` and `/etc/group`

Docker and OCI runtimes can normally launch processes by **numeric UID/GID** even when a `scratch` image lacks `/etc/passwd`. However:

- Software calling `getpwnam` or looking up home directories by username can fail.
- Some CLIs/runtimes prefer displaying user names instead of numbers.
- Audit/logging tools using numeric UIDs continue working; name data is metadata.

If an app needs a minimal user DB, generate exact files in the builder and copy them in, e.g.:

```text
/etc/passwd (illustrative content):
appuser:x:65532:65532:Application:/nonexistent:/sbin/nologin

/etc/group (illustrative content):
appgroup:x:65532:
```

**Never** blindly copy `/etc/passwd`/`/etc/shadow` from the host or builder. Sample files above are valid only when properly written, reviewed for ownership/permissions, and free of credentials.

### 10.3. Read-Only Root Filesystem and `/tmp`

A `scratch` container may lack `/tmp` even when an application library expects to write temporary files. Under `readOnlyRootFilesystem: true` or Docker `--read-only`, every writable location must be mounted explicitly.

Lab Docker example with a bounded tmpfs:

```bash
# Example for apps requiring temporary files:
docker run --rm \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  --network=none \
  image-lab:scratch
```

**Note:** the lab HTTP server still binds inside its container network namespace; with `--network=none`, this command tests only process startup, not host HTTP requests. For apps that **create executables in `/tmp`**, `noexec` will fail; assess necessity before relaxing flags.

In Kubernetes, mount a memory-backed `emptyDir` at `/tmp` with `sizeLimit` and matching cgroup memory limits. Verify cluster eviction/memory-pressure behavior; `emptyDir.medium: Memory` counts toward the workload's cgroup memory usage.

### 10.4. When Should an Image Have Writable Directories?

| Need | Preferred Design | What Not to Do |
|---|---|---|
| App logs | stdout/stderr, log pipeline | Writing unbounded logs into rootfs layers |
| Temp cache | Bounded tmpfs or ephemeral volume | Making entire rootfs writable just for `/tmp` |
| Uploaded files | Object storage or dedicated volume | Keeping critical data in writable container layers |
| DB state | Stateful volume/PVC with backups | Putting DBs on scratch rootfs or non-persistent `emptyDir` |
| Unix socket | Dedicated writable directory with right owner | Running as root just to create a socket in `/run` |

Do not copy an empty directory to "allow writes" and forget that `readOnlyRootFilesystem` blocks writes there without an explicit mount.

## 11. Debugging When Images Lack a Shell

### 11.1. Missing Shell Is Intended Design, Not a Build Bug

Trying:

```bash
# Expected to fail on scratch/distroless runtimes:
docker exec -it minimal-image-demo /bin/sh
```

Receiving `/bin/sh: no such file or directory` does not mean the HTTP container crashed; the image intentionally omits shells. Never add `bash`/`curl`/package managers into final images merely for operator habits.

### 11.2. Four Preferred Debugging Approaches

| Approach | When to Use | What to Watch Out For |
|---|---|---|
| **Logs/metrics/traces** | Diagnosing most application errors | Never log secrets/PII; include correlation IDs, structured errors |
| **Runtime/host observation** | Checking exit codes, status, image digest, PID, OOM/cgroup | Node observation permissions must be controlled |
| **Dedicated debug image** | Reproducing bugs with same binary/deps/ABI | Debug image does not replace prod artifact; document env differences |
| **Ephemeral debug container / Kubernetes debugging** | Investigating inside authorized Pods/nodes | Govern `exec`/ephemeralContainers RBAC, namespace sharing, mounts, and audits |

The primary defense is **building observable applications**: health endpoints, readiness/liveness, structured logs, tracing, metrics, and clear error messages. A shell-less binary can still be thoroughly observable.

### 11.3. Inspecting via `docker inspect` / `docker logs`

```bash
docker ps -a --filter name=minimal-image-demo
docker logs minimal-image-demo
docker inspect minimal-image-demo \
  --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}'
docker image inspect image-lab:scratch \
  --format '{{.Config.User}} {{json .Config.Entrypoint}}'
```

`docker inspect` reads Docker configuration/state; **do not treat config alone as sufficient proof of seccomp, capability, or kernel/CVE enforcement**. Inspect actual runtime behavior and policies as needed.

### 11.4. Tool-Rich Debug Image — Never Ship It as Production

You can define a **debug target** with a shell and needed utilities for staging VMs:

```dockerfile
# Illustrative fragment inside the same Dockerfile having the build stage:
FROM debian:bookworm-slim AS debug-runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

**Do not treat this fragment as a complete debug image**: Debian slim lacks `curl`/`strace`/`readelf` out of the box. Install needed tools in the debug stage from approved, version/digest-pinned repos with controlled permissions. Because a debug target differs in filesystem/CA/libc from production, account for those differences in any conclusions.

Never push tool-laden, wide-privilege debug images to production registries or switch production Deployments to debug targets without formal authorization.

### 11.5. Kubernetes Ephemeral Containers: Key Points

In Kubernetes, `kubectl debug` can attach an ephemeral container to inspect **Pods where debugging is authorized**, yet:

- The ephemeral container uses its own image; **it does not copy a shell into the distroless container**.
- Seeing the target container's process namespace depends on Pod/runtime configuration (e.g., target/process namespace sharing).
- Being in the same Pod does not automatically grant access to the target container's filesystem/Secrets; check mounts and debug permissions.
- Admission/RBAC, security context, and Pod Security policies still apply.
- Live debugging can disrupt services or expose data; prefer reproducing in staging or cloning workloads.

**Never spin up arbitrary `privileged`/`hostPID`/`hostPath` debug Pods just to bypass distroless restrictions.** Define a least-privilege observability runbook with audit trails and clean teardown.

## 12. SBOMs, Vulnerability Scanning, and Image Provenance

### 12.1. Why Few OS Packages Does Not Mean Zero CVEs

A `scratch` image often lacks any package manager database. A scanner looking only for Debian/Alpine packages will report few or no components, yet **the application still has dependencies**:

- The Go standard library and Go toolchain version that built the binary.
- Go modules linked into the executable, if any.
- Runtime libraries copied into the image.
- CA bundle, data files, and app assets outside any package manager.
- Host Linux kernel and container runtime, which **image scanning alone does not fully cover**.

**Never conclude "0 CVEs = secure" just because a scanner found no packages.** Use scanners capable of analyzing binaries/app packages or build-time SBOMs, correlate advisories, and assess coverage gaps.

### 12.2. SBOMs Should Represent the Final Artifact

An **SBOM (Software Bill of Materials)** inventories components/versions and dependency relationships of an artifact. Two common models:

| SBOM Source | Strengths | Limitations |
|---|---|---|
| Source/build-resolution SBOM | Captures dependencies resolved via lockfiles/build tools | May list items absent from final image; needs scoping |
| Final container image scan SBOM | Reflects actual files/packages in the image | May miss libraries statically compiled into binaries |
| Combined build + final scan SBOM | Better completeness and provenance | Requires deduplication, provenance, and consistency verification |

For static Go binaries, combine build metadata with tools that inspect Go modules/binaries rather than looking solely for `/var/lib/dpkg/status`. For Python/Node/Java apps, include dependency lockfiles, app packages, and native extensions.

### 12.3. Illustrative Observation Commands with Provided Tools

If lab administrators installed `syft`/`grype` or `trivy` from approved sources, run as applicable:

```bash
# Example with Syft:
syft image-lab:scratch -o spdx-json > sbom-scratch.spdx.json
syft image-lab:distroless -o spdx-json > sbom-distroless.spdx.json

# Example with Trivy:
trivy image image-lab:scratch
trivy image image-lab:distroless
```

**Installing all of these tools is not mandatory.** Output, local image naming, flags, and detection depth vary by tool/version. In CI, store outputs in authorized locations and protect internal metadata. Generated SBOM files belong in the **learner's lab workspace**, not system lesson files.

Interpreting results:

1. Check whether the tool detected the binary, modules, and base filesystem properly.
2. Identify advisories applying to the **exact version and distribution**.
3. Distinguish non-applicable, patched/backported, and genuinely vulnerable CVEs.
4. Assess exposure and reachability, yet never claim "unreachable" based solely on package name.
5. If scanners cannot parse an executable, report a **coverage gap** and supplement with build-time SBOM/metadata.

### 12.4. Image Signing and Digest Verification

A pipeline can sign images using an organization-supported mechanism (e.g., Sigstore/cosign) and enforce signature and identity verification at admission. However:

- **Signatures prove an identity endorsed the artifact**, not that the code is free of CVEs or logic flaws.
- **Digests** identify artifact bytes, not that those bytes are safe.
- **Passing a scan** on build day does not keep an artifact unaffected as new advisories emerge.
- **Provenance** records how, from what source, and in what environment an artifact was built; claims must be verified against policy.

Release policies must link **source commit → build invocation → dependency versions → final digest → SBOM/scan → signature → deployment manifest**.

### 12.5. When and Where to Run Scans

```mermaid
flowchart TD
  SRC["Commit + lockfile + approved base digests"]
  BUILD["Multi-stage build"]
  ART["Final runtime image by digest"]
  SBOM["Generate/validate SBOM"]
  SCAN["CVE + policy + secrets + misconfig scans"]
  SIGN["Sign image + attest provenance"]
  REG["Trusted registry"]
  DEPLOY["Admission validate digest/signature/policy"]
  RUN["Runtime + continuous rescan"]
  SRC --> BUILD --> ART --> SBOM --> SCAN --> SIGN --> REG --> DEPLOY --> RUN
```

Minimal images can **reduce component counts**, yet vulnerability management still requires:

- Refreshing builder/runtime bases when vendors release patches.
- Rebuilding even when application source code has not changed.
- Re-scanning stored/deployed digests when new CVEs publish.
- Tracking host runtime/node kernel and CRI/OCI CVEs separately.
- Rolling out compatibly with canarying and rollback.

## 13. Kubernetes: Deploying Distroless/Scratch Under Least Privilege

### 13.1. Illustrative Deployment Manifest

This example is **for study and review**, not direct deployment: the image digest is a placeholder, namespace `security-lab` must exist first, and real policies/volumes/probes require verification.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: minimal-image-api
  namespace: security-lab
  labels:
    app: minimal-image-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: minimal-image-api
  template:
    metadata:
      labels:
        app: minimal-image-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/lab/minimal-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10
            timeoutSeconds: 2
          startupProbe:
            httpGet:
              path: /healthz
              port: http
            failureThreshold: 12
            periodSeconds: 5
```

**Why does this manifest fit shell-less images?**

- HTTP probes reach the app over the network, **never invoking `sh -c`**.
- The app listens on port 8080 with numeric UID/GID, needing no `/etc/passwd`.
- `seccompProfile: RuntimeDefault` restricts syscalls per the node's runtime policy (without replacing kernel isolation).
- Dropping `ALL` capabilities and `allowPrivilegeEscalation: false` trims extra privileges.
- Read-only root filesystem works with the Go demo requiring no file writes.
- Service account token automount is disabled since the app does not call the Kubernetes API.
- Resources are lab-sized; tune them using production profiling.

**Note:** `IfNotPresent` pairs with a **verified digest**, not as a loophole around updates. A pinned digest can still acquire new CVEs; pipelines must build new digests and roll them out.

### 13.2. When an Application Needs Writable Paths

Snippet for an app needing a temporary directory:

```yaml
# Addition inside Pod spec/container; not a standalone manifest.
spec:
  volumes:
    - name: runtime-tmp
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
  containers:
    - name: api
      volumeMounts:
        - name: runtime-tmp
          mountPath: /tmp
```

When merging into a real Deployment, **update the existing container** rather than creating duplicate `api` or `spec` blocks. For memory-backed volumes, account for memory quotas and pressure. For persistent data, use PVCs/object storage and backup policies instead of `emptyDir`.

### 13.3. PSS, Admission, and Image Provenance

Kubernetes Pod Security Standards define `Privileged`, `Baseline`, and `Restricted`. On supported Linux clusters, `Restricted` typically enforces non-root, non-privileged, dropped capabilities, and appropriate seccomp alongside other controls.

However, **PSS Restricted does not verify whether an image is distroless, signed, or scanned**. Enforcing image origin, digests, signatures, SBOMs, or registry allowlists requires separate admission/supply-chain policies.

Never treat tag names like `nonroot` or `distroless` as self-validating security guarantees. Anyone with push access can tag anything; trust only verified artifact attributes and enforced policies.

### 13.4. Inspecting the Actually Running Workload

```bash
# Read-only, requires appropriate RBAC:
kubectl get pods -n security-lab -o wide
kubectl get deployment minimal-image-api -n security-lab -o yaml
kubectl describe pod POD_NAME -n security-lab
kubectl logs POD_NAME -n security-lab -c api
kubectl get pod POD_NAME -n security-lab -o yaml
```

Cross-check:

1. Which digest is pinned in `spec.containers[].image`?
2. Does `status.containerStatuses[].imageID` match the expected artifact?
3. Are `securityContext` settings properly applied at both Pod and container levels?
4. Do HTTP probes pass without `CrashLoopBackOff`, `OOMKilled`, or `exec format error`?
5. Are there required Secrets/ConfigMaps/PVCs where the new image lacks permissions?
6. Was the Pod scheduled onto a node with a matching kernel/runtime/architecture?

`kubectl get pod` reflects Kubernetes API specs and status; high-assurance security reviews also examine node/runtime/admission evidence and real code-path behavior.

### 13.5. Rollout and Rollback Strategy

When migrating a base image from a full distro to distroless:

- Hold app version and dependency set constant when comparing.
- Run staging tests on the exact image digest and target kernel/runtime/architecture.
- Canary a fraction of replicas, comparing latency, memory, TLS/DNS errors, logs/traces, readiness, and SLOs.
- Manage PDBs, replicas, and traffic draining during Pod replacement.
- Roll back to the **previously verified digest** on regression, weighing CVE exposure if the older digest is vulnerable.
- Maintain clean rebuild capability from source/provenance; never "patch" live Pods via `apt install`.

## 14. CI/CD Gates: From Dockerfile to Deployed Artifact

### 14.1. Checks to Automate

| Gate | Checks | Purpose |
|---|---|---|
| Dockerfile lint | Multi-stage, `USER`, exec-form `ENTRYPOINT`, restrict `latest` | Prevents recurring configuration mistakes |
| Base provenance | Builder/runtime images from approved sources, digest-pinned | Protects supply chain |
| Dependency build | Lockfiles/checksums, build network policy, no secrets in layers | Curbs dependency drift |
| Artifact checks | Architecture/ELF linker/dependencies, entrypoint exists/executable | Prevents `scratch` startup failures |
| SBOM | Generate SBOMs from build and final image, check coverage | Tracks components |
| CVE scan | OS/app/language components against proper advisories | Detects vulnerabilities and enforces exception policy |
| Secret scan | Dockerfile, context, history, layers/metadata | Prevents embedding credentials in images |
| Security runtime tests | Non-root, caps, no-new-privileges, read-only rootfs | Verifies least privilege |
| Functional tests | HTTP, TLS/DNS, timezone, shutdown signals, filesystem | Catches regressions from missing runtime files |
| Sign/attest | Signatures and provenance tied to final digest | Establishes artifact origin |
| Deployment admission | Signatures, digests, registries, PSS, RuntimeDefault | Blocks non-compliant manifests/artifacts |
| Continuous review | Re-scan running digests, rebuild on CVEs | Addresses post-release risks |

### 14.2. A Reference Pipeline

```mermaid
flowchart LR
  A["Source + lockfile + review"]
  B["Builder pinned by digest"]
  C["Unit/functional tests"]
  D["Final runtime image"]
  E["ELF + permissions + SBOM + CVE"]
  F["Sign + provenance"]
  G["Registry artifact by digest"]
  H["Admission + canary"]
  I["Runtime monitoring + rescan"]
  A --> B --> C --> D --> E --> F --> G --> H --> I
```

In practice, several checks run concurrently and provenance may be generated during the build itself. The diagram shows a **logical control sequence**, not a rigid prescription for one tool.

### 14.3. Release-Blocking Criteria

A release candidate should be blocked or require a controlled exception when:

- Final image runs as UID 0 outside policy without approved justification.
- Entrypoint relies on `/bin/sh` yet the runtime is shell-less `scratch`/distroless.
- Binary has the wrong ABI/arch or lacks its dynamic loader.
- TLS validation is needed yet the trust store is missing; team proposes disabling verify.
- Dependencies have CVEs above risk thresholds without approved patches or exceptions.
- Reliable SBOMs cannot be produced or scanners suffer severe coverage gaps with no compensating control.
- Image lacks valid provenance/signatures required by policy.
- Build context/layers contain credentials or private keys.
- App must write to `/tmp` yet rootfs is read-only without a suitable volume mount.
- Healthcheck relies on absent `sh`/`curl`; readiness/liveness fail.

### 14.4. Separating Image Size from Image Delivery Cost

A smaller reported image size does not guarantee:

- Faster startup on all nodes (depends on bandwidth, caches, registry latency).
- Less runtime memory (heap/GC/JVM tuning are independent factors).
- Fewer CVEs if scanners miss embedded dependencies.
- Faster build times (multi-stage compilation still consumes CPU/network).
- Lower risk if static binaries embed vulnerable libraries.

Measure **image bytes, pull duration, cold start, memory, CPU, latency, and patch response time** rather than optimizing MB alone.

## 15. Troubleshooting: Diagnosing the True Cause When an Image Fails to Run

### 15.1. Common Failure Matrix

| Symptom | Likely Root Causes | Safe Inspection & Fix |
|---|---|---|
| `exec /server: no such file or directory` | Wrong path or missing dynamic loader for dynamic binary | Check `COPY` and `readelf -l` in builder; do not blindly add `/lib` |
| `exec format error` | Wrong target platform/architecture or invalid Linux ELF | `readelf -h`, `docker image inspect`, target build args |
| `permission denied` at entrypoint | File mode, ownership, `noexec` mount, LSM | Check permissions in builder and runtime; do not jump to root |
| App in `CrashLoopBackOff` with no shell | Entrypoint crash, missing data/config, resources, signals | `kubectl describe`, `logs --previous`, runtime events |
| TLS `unknown authority` | Missing CA bundle, private CA, chain/hostname mismatch | Verify CA/hostname/clock; never disable TLS verify |
| DNS fails to resolve | Resolver policy, DNS config, `netgo`/NSS, NetworkPolicy | Test from app code, logs, and node/CNI config |
| Wrong time/timezone | Missing zoneinfo or parsing/UTC assumptions | Add tzdata if needed or use UTC/embedded tzdata |
| `user: unknown` or lookup error | Missing `/etc/passwd`/`/etc/group` or app relies on username | Use numeric IDs; add minimal user DB only if genuinely needed |
| `mkdir /tmp: read-only file system` | Read-only rootfs lacking tmpfs/volume | Mount dedicated writable volume with bounded size/permissions |
| Native module `.so` fails to load | Wrong glibc/musl ABI, missing shared lib/loader path | Pick matching distroless/runtime base, trace transitive deps |
| Container cannot bind low port | `RunAsNonRoot` and capability/port policy | Bind port 8080; let Service/Ingress handle 80/443 |
| Healthcheck `sh: not found` | Shell-form exec probe or missing `curl` | Use HTTP probes or binary health subcommands |
| Scanner reports unusually few CVEs | Static binary or missing package DB blinded scanner | Generate build + final SBOMs; audit scanner coverage |
| Scanner flags base package CVE | Advisories, distro backports, fixed-version mapping | Check distro security tracker and exact package release |
| Works locally, fails on ARM node | Wrong architecture, runtime/OS, or multiarch digest | Check manifest index, `architecture`, test on target node |
| Debug container cannot see app process | Unshared process namespace or runtime target limits | Follow Kubernetes debug runbook; do not open `hostPID` lightly |
| `readOnlyRootFilesystem` behaves unexpectedly | Mounted volumes remain writable per policy | Inspect every mount; read-only rootfs does not make volumes read-only |

### 15.2. Sequential Diagnostic Tree

```mermaid
flowchart TD
  A["Container not functioning properly"]
  B{"Does the executable start?"}
  C["Check path, ELF, loader, arch, permissions"]
  D{"Does the app serve HTTP/health?"}
  E["Logs, config, ports, probes, resource limits"]
  F{"Failing only on DNS/TLS/timezone?"}
  G["CA, DNS, NSS, tzdata, environment"]
  H{"Failing only on file writes?"}
  I["UID/GID, read-only rootfs, mounts, LSM"]
  J["Monitor SLOs, CVEs/scans/provenance"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"Yes"| G
  F -->|"No"| H
  H -->|"Yes"| I
  H -->|"No"| J
```

**Never fix errors by switching to `USER root`, `--privileged`, disabling seccomp, running `chmod 777`, or copying an entire distro filesystem.** Identify the missing dependency, valid privilege, or deployment misconfiguration, apply the minimal fix, and retest.

### 15.3. Don't Confuse Functional Bugs with Security Failures

Examples:

- A service returning HTTP 200 with the wrong timezone → correctness bug, not proof of compromise.
- A static binary showing few package CVEs → not proof scanners analyzed every embedded module.
- A container receiving `SIGTERM` after rollout → normal lifecycle event, not necessarily a crash.
- `curl` failing to run inside the final image → **intentional design**, not a missing app dependency.
- `EPERM` opening a file → could stem from UID/GID, LSM, read-only filesystem, or seccomp; classify accurately rather than guessing.

## 16. Real-World Scenarios and Design Analysis

### Scenario A — Choosing Alpine Solely for Size

A team migrates a Python app with native extensions from Debian to Alpine because Alpine is smaller. During build, wheels lack `musl` compatibility; the team installs compilers and dev libraries into the final stage to force it to work.

**Analysis:** the once-small image balloons, and compiling native extensions pulls in extra dependencies/ABI shifts. CVE/patch feeds and distro support change as well.

**Resolution:** check whether extensions publish musl-compatible wheels; evaluate a supported runtime-only Debian/distroless Python base or build cleanly for the target ABI; keep compilers out of the final stage, run integration tests, and scan the final image. Never turn "use Alpine" into a mandatory security KPI.

### Scenario B — Copying a Go Binary to `scratch` Causes "No Such File"

A Go app builds with CGO enabled and a C dependency. The final `FROM scratch` Dockerfile copies only `/server` and fails at startup with a "no such file" error.

**Analysis:** the binary likely contains `PT_INTERP` for a dynamic loader and `DT_NEEDED` for libc. The executable file exists, yet the loader is missing.

**Resolution:** inspect ELF metadata via `readelf` and check whether static building works with full functionality. If not, use distroless `base`/`cc` or an ABI-matching runtime image; thoroughly test DB/DNS/TLS paths. Do not trial-and-error copy `/usr/lib`.

### Scenario C — `scratch` Serves HTTP Yet Outbound HTTPS Fails

The app passed local `/healthz` checks, yet its first outbound HTTPS API call fails certificate verification.

**Analysis:** inbound HTTP tests never exercised the TLS trust store. The `scratch` image likely lacked a CA bundle or private CA.

**Resolution:** inspect trust store, chain, hostname, proxies, system clock, DNS, and endpoint; include trusted root certificates via a controlled update workflow. Add HTTPS integration tests and negative certificate tests. **Never use `InsecureSkipVerify`/`--insecure` to restore production.**

### Scenario D — Running UID 65532 Without a Home Directory

An app caches files in `$HOME/.cache` or resolves user names via OS APIs. `scratch` has neither `/etc/passwd` nor a home directory, so the app crashes.

**Analysis:** numeric UIDs start fine, yet the app carried an implicit dependency on a user database or writable home directory.

**Resolution:** configure an explicit cache path via env vars, mount a bounded `tmpfs`/volume with proper ownership, or supply a minimal user DB. Avoid running as root or mounting host home directories as workarounds.

### Scenario E — Scanner Reports "0 CVEs" on a Static Binary

A team scans a `scratch` image, sees zero OS package findings, and declares "zero CVEs."

**Analysis:** the Go toolchain and dependencies live **inside the executable**, invisible as Debian packages. Node kernels/runtimes also form a separate scope.

**Resolution:** generate SBOMs from build dependency metadata and final images, verify scanners parse Go modules/binaries, cross-check advisories, and maintain continuous re-scanning. Never treat empty scanner output as sole proof.

### Scenario F — Lacking a Shell Blocks On-Call Investigation

A distroless service hits an intermittent network error. On-call asks to revert production to a full-tooling base image with `privileged`.

**Analysis:** the issue is a missing prebuilt debugging runbook, not proof distroless was wrong. Granting wide privileges opens new risks and alters the runtime environment.

**Resolution:** use structured logs, tracing, metrics, HTTP health endpoints, runtime logs/events, dedicated staging/debug containers under policy, and network checks from proper vantage points. Reserve `privileged`/`hostPID` strictly for evaluated, approved infrastructure tasks, never default shortcuts.

### Scenario G — Copying a Java JAR into `scratch`

A team takes `app.jar` and writes:

```dockerfile
# INVALID PATTERN WITHOUT A JAVA RUNTIME:
FROM scratch
COPY app.jar /app.jar
ENTRYPOINT ["java", "-jar", "/app.jar"]
```

**Analysis:** no JVM exists in `scratch`; copying a JAR cannot execute bytecode alone. Java apps also need a JRE, CAs, timezone data, and fonts/native libs depending on features.

**Resolution:** use an appropriate runtime-only/distroless Java image; optionally build a custom JRE with `jlink` if supported. Test class loading, HTTPS, timezones, native images/libs, and patching lifecycles. Do not measure image quality by deleting the JVM.

### Scenario H — Secret Deleted in the Final Layer

CI runs `COPY . .` when the context accidentally includes `.env.production`; the Dockerfile then runs `RUN rm .env.production`. Shell inspection hides the file, yet the registry retains the earlier layer containing its contents.

**Analysis:** the layer model preserves history. Secret scanners and build-context reviews must examine **all layers and metadata**.

**Resolution:** revoke/rotate the exposed secret, fix context leaks using `.dockerignore`/allowlists, use BuildKit secret mounts per policy, and rebuild cleanly. Deleting tags or files in the final stage **does not remediate** exposure across published layers.

### Scenario I — Pinned Version Tag Still Accumulates CVEs

A team pins `gcr.io/distroless/static-debian12:nonroot` in a Dockerfile and goes months without rebuilding. Scanners detect a vulnerability in a runtime library or component.

**Analysis:** a nice tag name does not represent current patch status; even digest pinning does not auto-update.

**Resolution:** verify the advisory, base digest, and real impact, move to a patched release, rebuild, re-scan, sign the new digest, and canary roll out. Maintain CVE-driven refresh policies even when app code does not change.

### Scenario J — Multi-Arch Build Fails with `exec format error`

CI builds on `linux/amd64` and pushes a single tag. Kubernetes schedules a Pod onto an `arm64` node, pulling an unsuitable image or an `amd64` executable.

**Analysis:** image tags and Go binary target architectures were not verified consistently.

**Resolution:** use supported `buildx`/multi-platform builds, publish a multi-arch image index, sign/scan by digest, and verify index and per-platform manifests. Test startup on each real architecture rather than trusting tags alone.

## 17. Exercises and Self-Assessment

### Exercise 1 — Choosing Images by Requirements

For each workload, recommend `scratch`, an appropriate distroless variant, or a minimal distro image, and justify:

| Workload | Suggested Dependencies | Justified Choice? |
|---|---|---|
| Pure Go HTTP API using stdout and HTTPS client | Can build statically, needs CA trust | ? |
| Node.js service with native addon | Needs Node runtime and matching native ABI | ? |
| Python worker using C-compiled wheels | Needs Python runtime and native libs | ? |
| Rust tool verified static on musl target | Minimal runtime libs, may need CA/tz | ? |
| Java web app packaged as JAR | Needs JRE or native-image per build design | ? |
| C++ service using `dlopen` plugins | Needs dynamic linker and shared libs | ? |

**Hint:** do not answer `scratch` for every row. Prove the dependency chain first; select language/ABI distroless or runtime-only images when static linking is unsuitable.

### Exercise 2 — Reviewing a Dockerfile Anti-Pattern

```dockerfile
# INTENTIONALLY FLAWED SAMPLE — FOR REVIEW ONLY:
FROM ubuntu:latest
WORKDIR /app
COPY . .
RUN apt-get update && apt-get install -y gcc git curl
RUN echo "TOKEN=example" > .env && rm .env
EXPOSE 80
CMD sh -c './server'
```

Find at least eight issues: floating tag, wide context, build tools in runtime, secret in layer, shell form, UID 0, uncontrolled package versions, privileged port, missing SBOM/digest/provenance, unseparated build/runtime, and more.

**Task:** design a multi-stage replacement copying only the needed artifact, non-root `USER`, exec-form `ENTRYPOINT`, port 8080, pinned base digests, and tests.

### Exercise 3 — Reading `readelf`

Given hypothetical output:

```text
ELF interpreter: /lib64/ld-linux-x86-64.so.2
NEEDED: libc.so.6
NEEDED: libcrypto.so.3
```

1. Can this binary run directly in an empty `scratch` image?
2. Why can `COPY /server /server` still produce "no such file or directory"?
3. Which tools should inspect transitive libraries?
4. When should you pick distroless `base`/`cc` instead of `static`?
5. Why is blindly copying all of `/lib` and `/usr/lib` suboptimal?

**Hint:** loaders and libraries are runtime dependencies; inspect ELF metadata in the builder and choose an ABI-compatible runtime.

### Exercise 4 — Distinguishing HTTP and TLS Tests

A `scratch` service returns `200` on `/healthz`, yet outbound TLS fails.

Build a hypothesis matrix covering:

- Missing/stale CA bundle.
- Untrusted private CA.
- Server hostname mismatching certificate.
- Clock skew or expired certificate.
- DNS/network proxy failure.
- Client library reading a trust store other than `SSL_CERT_FILE`.

Pair each hypothesis with **one safe verification check**, never disabling TLS certificate validation.

### Exercise 5 — Checking Non-Root Execution Privileges

For the `scratch` Dockerfile in this lesson:

1. Does `USER 65532:65532` require `/etc/passwd` for the Linux runtime to start the process?
2. When are `/etc/passwd`/home directories actually needed?
3. How do you let an app write `/tmp` under a read-only rootfs?
4. Does `FROM scratch` automatically tighten capabilities and seccomp?
5. How do you verify user/entrypoint from image metadata and runtime?

**Hint:** separate **image file contents** from **runtime policy**; numeric UID differs from username resolution.

### Exercise 6 — Analyzing SBOMs and Scanners

Two images:

- **A:** Minimal Debian image; scanner detects 12 OS packages and zero policy-violating CVEs.
- **B:** `scratch` containing a static executable; scanner detects 0 OS packages and 0 CVEs.

Questions:

1. Can you conclude B is safer than A?
2. What SBOM/build metadata is needed to detect Go/Rust libraries compiled into the binary?
3. Where are kernel/runtime CVEs managed?
4. Which field binds an SBOM to the deployed image digest?
5. Why does passing a scan at build time not guarantee zero CVEs six months later?

**Hint:** fewer detected packages do not equal fewer dependencies or fewer real vulnerabilities.

### Exercise 7 — Designing a Distroless Debugging Strategy

A shell-less production container reports database connection errors. Propose **six investigation steps requiring no `privileged` access**:

1. Check readiness/liveness, status, exit codes, and restart counts.
2. Read logs/metrics/traces and correlate with rollout timestamps.
3. Verify network policies/DNS/service auth at authorized layers.
4. Verify CA trust/secrets/configs and UID/volume permissions.
5. Reproduce in staging with the identical binary/digest and matching environment.
6. Use a debug container or node utilities under an RBAC-audited runbook if genuinely required.

**Hint:** never swap the production image to a full-tooling base before identifying root cause.

### Exercise 8 — Designing CI Quality Gates

Design a release pipeline for the lab's `scratch` and distroless targets. Specify ordering and PASS/FAIL evidence for:

- Base digests and source provenance.
- Static/dynamic ELF + target arch.
- Unit/integration tests and shutdown signals.
- Non-root, read-only filesystem, capabilities/seccomp.
- CA/DNS/timezone/volume compatibility.
- Source and final image SBOMs.
- CVE scanning with coverage assessment.
- Secret/layer/history scanning.
- Signature/provenance and admission.
- Canary and continuous re-scanning.

**Criteria:** every gate must specify its rationale and PASS/FAIL evidence, not merely tool names.

### Exercise 9 — Choosing Between Distroless `static` and `base`

A Go service has two versions:

- V1 uses only the standard library and `CGO_ENABLED=0`.
- V2 adds a library using native `libsqlite3` via CGO.

Explain why `static` or `scratch` fits V1 yet must be re-evaluated for V2. Describe how to check `readelf`, transitive libraries, licensing, filesystem access, database file permissions, and how to test both builds.

### Exercise 10 — Threat Model for a Small Image

One image is only 8 MB, runs as UID 0, mounts the host Docker socket, embeds a registry token, and runs `--privileged`; another image is larger, runs non-root, mounts no secrets/host sockets, and has `RuntimeDefault` and image signing.

Analyze why size **is not the sole deciding factor**. List needed controls in priority order and distinguish controls at **image**, **runtime**, **host**, and **supply-chain** layers.

## 18. Pre-Release Image Review Checklist

### 18.1. Build and Dependencies

- [ ] Identified whether the app runs as static ELF, dynamic ELF, or interpreter/JVM/.NET runtime.
- [ ] If using `scratch`, verified ELF architecture, `PT_INTERP`, `DT_NEEDED`, and runtime data files.
- [ ] If using distroless, picked the matching `static`/`base`/`cc`/language variant and ABI.
- [ ] Did not pick Alpine/musl solely for size if native dependencies require untested glibc behavior.
- [ ] Multi-stage build isolates compilers, git, headers, and package managers from the final runtime.
- [ ] Builder and final base images come from trusted sources; versions/digests are managed and refreshed.
- [ ] Build context uses a proper allowlist/`.dockerignore`, containing no secrets.
- [ ] Build-time secrets use protected mounts and leave zero traces in history/layers/logs.
- [ ] Verified rebuildability from source commit, dependency lockfile, and target platform.

### 18.2. Runtime and Functionality

- [ ] App runs as a numeric unprivileged UID/GID; does not depend on UID 0 without approved justification.
- [ ] App listens on an unprivileged port and needs no unnecessary capabilities.
- [ ] Exec-form `ENTRYPOINT` invokes the binary cleanly without needing `/bin/sh` in production.
- [ ] Read-only root filesystem and writable paths/volumes are explicitly designed.
- [ ] CA certificate trust store, TLS hostname checking, and private CAs (if used) are tested.
- [ ] DNS, IPv4/IPv6, proxies, and required NetworkPolicy paths are tested.
- [ ] Timezone/locale, user DB, fonts/templates/models are supplied where needed.
- [ ] SIGTERM/shutdown, exit codes, graceful termination, and timeouts work properly.
- [ ] HTTP/gRPC/readiness/liveness probes do not depend on absent shells/`curl`.
- [ ] App provides structured logs, metrics/tracing, and a non-privileged debugging runbook.
- [ ] Resource requests/limits are configured and measured in the target environment.

### 18.3. Supply-Chain Security

- [ ] SBOM accurately covers the final artifact and build dependencies, especially static modules.
- [ ] Scanners inspect OS/app/runtime components and coverage gaps are evaluated.
- [ ] CVEs are triaged by advisory/package release/reachability/risk; exceptions have owner and expiry.
- [ ] No registry tokens, signing keys, or cloud credentials exist in images, layers, or configs.
- [ ] Final image is signed and provenance-attested by digest where policy requires.
- [ ] Registry pull/push permissions and deployment admission are enforced.
- [ ] Base digest refresh schedules and CVE-triggered rebuild/rescan workflows exist.
- [ ] Host kernel/CRI/OCI runtimes also have inventory/patch policies, not just image scans.

### 18.4. Rollout and Operations

- [ ] Tested on target architectures/node pools and supported Kubernetes/runtime/LSM versions.
- [ ] Canarying, SLO/error-budget thresholds, and rollback to approved digests are in place.
- [ ] Debug images are controlled separately and never accidentally released to production.
- [ ] Never use `--privileged`, hostPath/host sockets, or `CAP_SYS_ADMIN` just to "fix errors."
- [ ] Classify missing loader/CA/DNS/user/volume failures before relaxing protections.
- [ ] Records retain owner, image digest, SBOM/signature, build commit, approval date, and test results.

## 19. Key Principles to Remember

1. **Minimal does not equal distroless:** a small Alpine image may still contain BusyBox shell and `apk`.
2. **Distroless does not equal `scratch`:** distroless supplies necessary libraries/runtimes and system data, while `scratch` starts virtually empty.
3. **Static does not mean zero dependencies:** static binaries still use the kernel, CA/DNS/timezone/configs, and can embed vulnerable libraries.
4. **No shell does not mean no RCE:** attackers can abuse the app, interpreters, syscalls, network, and granted permissions.
5. **Size does not replace security:** patch cadence, source trust, ABI, SBOMs, runtime privileges, credentials, and testing still matter.
6. **Multi-stage helps only when the final stage is truly minimal:** never copy excess compilers/caches/secrets from the builder.
7. **Numeric UIDs run without `/etc/passwd`**, yet apps looking up usernames/homes still need explicit handling.
8. **Keep TLS verification enabled:** fix missing CAs properly—never disable certificate validation in production.
9. **Design for debugging upfront:** logs/metrics/traces, runtime telemetry, separate debug images, and RBAC-audited ephemeral containers.
10. **Verify the final artifact:** digest, SBOM, scan, signature/provenance, tests, and runtime health.
11. **Never pin a digest forever:** maintain patch, rebuild, rescan, canary, and rollback plans.
12. **The host is an independent boundary:** a tiny container image does not replace kernel/runtime patching or Pod restrictions.

## 20. References

- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): building artifacts in a builder and copying to a final stage.
- [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM scratch`, `USER`, `COPY`, `ENTRYPOINT`, `ARG`, and build stages.
- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): managing bases, dependencies, layers, context, and reproducibility.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): avoiding build-time secrets in image layers or build args.
- [GoogleContainerTools — Distroless](https://github.com/GoogleContainerTools/distroless): distroless image lines, variants, debug tags, and usage guidance.
- [Open Container Initiative — Image Specification](https://github.com/opencontainers/image-spec): image format, config, layers, manifests/indexes, and digests.
- [Go — cgo documentation](https://pkg.go.dev/cmd/cgo): Go's interaction with C libraries and cross-compilation.
- [Go — net package](https://pkg.go.dev/net): DNS/resolver behavior and networking library mechanics.
- [Go — crypto/x509 package](https://pkg.go.dev/crypto/x509): certificate verification and platform trust roots.
- [Linux manual — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): program execution requirements and errors when loaders are missing.
- [SPDX — Specification](https://spdx.dev/specifications/): SBOM data model and origin metadata.
- [CycloneDX — Standard](https://cyclonedx.org/): SBOM format and supply-chain metadata.
- [Sigstore — Documentation](https://docs.sigstore.dev/): signing and verifying artifacts with identities/provenance.
- [SLSA — Supply-chain Levels for Software Artifacts](https://slsa.dev/): build integrity and provenance criteria.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, read-only filesystems, Linux capabilities, seccomp.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/): shell-less health probes.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline and Restricted policies.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): managing image, runtime, host, and registry risks.

These URLs are topical references. When applying in an organization, **verify documentation versions against your actual Docker/BuildKit, language, distro, runtime, and Kubernetes releases**; never assume all tags, versions, paths, or features match identically.

## Summary

Good image design is not measured by a single MB number. An image brings real security value when it **keeps only components genuinely required at runtime**, leaves behind no build tools or secrets, enforces proper identity and permissions, handles libraries/CAs/DNS/timezones/filesystems cleanly, comes from verifiable sources, and can be rebuilt/patched promptly.

**Minimal distro images** suit apps still needing some userland; **distroless** suits specialized runtimes free of unneeded shells/package managers; **`scratch`** suits deliberate packaging of executables and all required runtime data. None of these choices replaces secure application code, Kubernetes policies, network/secret isolation, SBOM/CVE management, or Linux host patching.

In a DevSecOps pipeline, the target outcome is **an appropriately small, functional, observable, signed/scanned, traceable, and recoverable image**—not the smallest image at any cost.
