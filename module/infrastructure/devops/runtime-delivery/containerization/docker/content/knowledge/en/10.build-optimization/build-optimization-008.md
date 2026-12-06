# Choosing Base Images for Compatibility, Updatability, and Diagnostics

The base image chosen when writing a Dockerfile directly affects **whether the application runs properly**, **whether operations can patch vulnerabilities promptly**, and **whether enough tooling exists to investigate incidents**. Picking the smallest image is not always optimal: it may lack system libraries, CA certificates, timezone data, a shell, or essential utilities; conversely, a bloated image with unneeded packages complicates distribution, patching, and attack-surface management.

This lesson belongs to the **Build Optimization** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It bridges Docker Engine, images and layers, Dockerfiles/BuildKit, containers, networking, and volumes with build optimization, resource control, supply-chain security, and deployment troubleshooting. The focus is an **evidence-based decision process**, not a rigid ranking among Debian, Alpine, distroless, or `scratch`.

## 1. Why Is Choosing a Base Image an Architectural Decision?

A Dockerfile usually opens with:

```dockerfile
FROM python:3.12-slim
```

`FROM` sets the starting point for the stage being built. The base image supplies the initial filesystem and metadata; subsequent `RUN`, `COPY`, `ENV`, `USER`, and `ENTRYPOINT` steps shape the final image. The same program can run atop different base images, yet **outcomes are not automatically equivalent**.

For example, a Python service using native extensions: on a Debian/glibc base, the package manager can pull prebuilt `manylinux` wheels; on Alpine/musl, it may require `musllinux` wheels or compilation from source. A statically compiled Go binary can run on `scratch`, yet if it needs CA certificates, a timezone database, or external executables, `scratch` will lack those essentials.

Four questions to answer before deciding:

1. **Compatibility:** do the binary, runtime, and dependencies function accurately on the base image's OS, architecture, libc, and filesystem?
2. **Maintainability:** is the image source actively updated, patched, published with verifiable digests/tags, and backed by adequate support?
3. **Observability/diagnostics:** can you investigate process, DNS, TLS, network, filesystem, and permission failures even if a minimal image has no shell?
4. **Efficiency and risk:** do download size, caching, build speed, runtime footprint, package count, and supply-chain evidence meet your targets?

```mermaid
flowchart TD
    A["Application and operational requirements"] --> B{"Native dependencies or OS requirements?"}
    B -->|Yes| C["Choose compatible runtime / libc / packages"]
    B -->|No or verified| D["Consider minimal image"]
    C --> E["Assess patch cadence and upstream source"]
    D --> E
    E --> F["Design logging, healthcheck, debug workflow"]
    F --> G["Build and run real tests"]
    G --> H{"Meets measurable criteria?"}
    H -->|No| I["Adjust base, dependencies, or workflow"]
    I --> E
    H -->|Yes| J["Pin artifact, deploy, and track updates"]
```

**Principle:** the best base image is one that **meets requirements at an acceptable total operational cost and risk**, not merely the one with the lowest `SIZE` column.

## 2. Categories of Common Base Images

| Category | Defining characteristics | Strengths | Trade-offs to evaluate |
| --- | --- | --- | --- |
| **General-purpose distro** (Debian, Ubuntu, UBI, etc.) | Relatively complete OS package and runtime ecosystem | Easy to install libraries, familiar troubleshooting | More packages, larger size, maintenance policies to govern |
| **`slim`/minimal variants** | Trimmed-down variants of mainstream distros | Retains familiar libc/ABI, balances size and debuggability | Does not guarantee every utility, locale, or library is preinstalled |
| **Alpine-based** | Small footprint, typically musl libc and BusyBox | Small base, lightweight package manager | Native binary/wheel compatibility, DNS, and libraries must be tested |
| **Distroless/chiseled runtime** | Retains only components needed to run the app; typically lacks shell/package manager | Fewer unnecessary tools at runtime | Direct debugging is harder; CA certs, timezones, dynamic libs, users require verification |
| **`scratch`** | Empty image with no underlying OS filesystem | Ideal for self-contained static binaries | No shell, no package manager; must supply needed CAs/data/files yourself |
| **Vendor/hardened runtime** | Maintained by a vendor under a defined support/policy scope | May offer clear patching, signing, support SLAs, and security reporting | Verify contracts, versions, cost, provenance, and compatibility |

These categories **do not form an absolute security ladder**. An image with more packages is not automatically insecure; a shell-less image does not automatically stop every exploit. Evaluate runtime privileges, actual packages, patch turnaround, build provenance, signatures/attestations, and deployment posture.

### Illustrative Reference Names

```dockerfile
FROM python:3.12-slim
```

```dockerfile
FROM python:3.12-alpine
```

```dockerfile
FROM scratch
```

The two Python tags merely illustrate different image variants; **tags can move over time**, and exact installed packages depend on version. `scratch` is not pulled like a regular distro; it signifies an empty filesystem stage. For distroless or chiseled images, pick an existing repository, runtime, and version, and consult the vendor's documentation.

## 3. Compatibility: OS, Architecture, libc, and Native Dependencies

### 3.1. Linux/Windows and Architectures Are Not Interchangeable

Images carry platform metadata such as `os`, `architecture`, and sometimes `variant`. A Linux `amd64` image does not natively run identically as Linux `arm64` or Windows. Docker Desktop includes a Linux VM layer, and some builders/runtimes support cross-architecture emulation, though emulation introduces speed and compatibility limits.

Inspect an image already present on your Engine:

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  python:3.12-slim
```

To verify multi-platform support for a tag on a registry, use installed tooling such as:

```bash
docker buildx imagetools inspect python:3.12-slim
```

`buildx imagetools inspect` queries registry metadata; `docker image inspect` typically describes the specific platform image stored locally on the Engine. Never treat multi-platform tag support as proof that your own application binary works across all those platforms.

### 3.2. glibc, musl, and ABI

Many distros like Debian and Ubuntu use **glibc**, whereas Alpine uses **musl libc**. These two C libraries differ in ABI, dynamic linking behavior, and certain system semantics. This matters for:

- Python packages containing native modules (e.g., C/C++ extensions).
- Node.js native add-ons.
- Precompiled C/C++ binaries, database/SSL libraries, or drivers.
- Java using JNI, native libraries, or OS font/rendering stacks.
- Go with cgo enabled or calling C libraries.

Python `manylinux` and `musllinux` wheels target distinct compatibility environments. If a dependency lacks a wheel compatible with Alpine, `pip` may have to **compile from source**, requiring compilers/headers and increasing build duration, complexity, or failure rates. Do not claim all Python packages break on Alpine: pure-Python packages and `musllinux` wheels generally run fine.

Example loader error:

```text
exec /app/server: no such file or directory
```

When `/app/server` **genuinely exists**, this message can mean the ELF interpreter (dynamic loader) required by the binary is absent from the image—not that the file path itself is wrong. Inspect architecture, dynamic linking, and shared libraries rather than merely adding execute permissions.

### 3.3. Runtime Components and System Data Beyond libc

Beyond libc, applications may depend on:

| Component | Workloads relying on it | Symptom if missing |
| --- | --- | --- |
| **CA certificate bundle** | HTTPS clients, TLS connections to APIs/databases | `certificate verify failed`, `x509: certificate signed by unknown authority` |
| **Timezone data** | Regional time formatting, scheduled jobs | Wrong offsets or missing timezone errors |
| **Locale/ICU** | String collation, date/number formatting, Unicode | Inconsistent behavior across environments |
| **Dynamic loader / shared libs** | Dynamically linked binaries, native extensions | Binary fails to start, missing library errors |
| **Font/graphics libraries** | PDF/image export, text rendering | Missing fonts, rendering glitches, layout drift |
| **`/etc/passwd`, proper UID/GID** | User lookup APIs, ownership, file permissions | User lookup failures or permission errors |
| **Shell and helper utilities** | Shell-based entrypoints, scripts, subprocesses | `sh: not found`, missing `curl`, `ps`, `tar` |
| **Writable paths** | Temp files, app caches, PID files | `Read-only file system`, `Permission denied` |

Verify what the application truly needs. A simple API needs no fonts, whereas a report-rendering service may require them. `scratch` and many distroless images omit most rows in this table by default; some minimal runtimes still bundle CA certs, timezone data, or user metadata. **Never guess from a "minimal" label**; inspect the image and test functionality.

## 4. Updatability: From Tags to Patching Policies

A base image that works today can become risky months later if it reaches end-of-life or stops receiving critical dependency patches.

### 4.1. Evaluating Sources and Support Lifecycles

Before approving a base image for production, answer:

1. **Who publishes and maintains it?** An upstream project, organization, vendor, or an unverified repository?
2. **Are maintenance schedules and support commitments documented?** Are the OS distro, language runtime, and major/minor versions still supported?
3. **How are security patches delivered?** Are images rebuilt when base packages update; are release notes/advisories published?
4. **Which architectures are covered?** Is your target deployment platform officially supported?
5. **Are vulnerability feeds available?** Scanners, SBOMs, security advisories, package metadata.
6. **Is artifact evidence available?** Digests, signatures, provenance/attestations where required.

A "recently updated date" on an image does not prove all needed patches were applied. Conversely, a CVE flagged by a scanner does not automatically mean your application is exploitable; check package versions, exposure scope, available fixes, and exploit conditions.

### 4.2. Tags Are Convenient Yet Mutable

```dockerfile
FROM python:3.12-slim
```

This tag makes picking up updates easy, yet it can be repointed to a new image over time. Two builds of the same Dockerfile on different dates can pull different bases if the builder refreshes the tag.

To lock down artifacts, pipelines can pin by digest:

```dockerfile
# The digest below is a placeholder; replace with a verified value from the registry.
FROM python:3.12-slim@sha256:<verified-digest>
```

A digest references a specific registry image/manifest or index object by content, though **pinning alone does not guarantee that content is secure**. Pinning too long without updates has a downside too: you stop receiving upstream patches automatically.

**Sound strategy:** pin for reproducible builds **and** actively update digests on a schedule or risk trigger, rebuild, scan/test, and release new artifacts. Update cadence should align with availability targets and testing scope.

### 4.3. Pulling a Fresh Tag May Not Affect Cached Builds

Build caches, builder choices, and pull policies can keep a build using locally cached layers. To instruct the builder to check for a newer base image:

```bash
docker build --pull -t service:candidate .
```

`--pull` requests checking/fetching a newer version of the referenced base image; it does not guarantee every package inside is patched. `--no-cache` forces build steps to re-execute, yet is **not a security patch** either. To apply updates, update base references and dependencies within your release workflow rather than merely clearing cache.

### 4.4. Rebuilding the Final Image Is Part of Patching

When a base image receives a security fix, containers running from the **old image** do not automatically update just because upstream pushed a new base.

```mermaid
sequenceDiagram
    participant Up as Base provider
    participant CI as CI / BuildKit
    participant Reg as Registry
    participant Prod as Runtime
    Up->>Reg: Publishes patched base image
    CI->>Reg: Pulls or updates base digest
    CI->>CI: Rebuilds + tests + scans
    CI->>Reg: Pushes new app image
    Prod->>Reg: Pulls approved image
    Prod->>Prod: Recreates containers
```

Running `docker restart` on an old container does not load a new image. With Compose, use `docker compose pull` / `docker compose up -d` or `docker compose up -d --build` depending on whether services are pulled or built; confirm rollout of the new image/config via actual container IDs and image IDs/digests.

## 5. Diagnostics: Having a Shell Is Only One Piece

When a service misbehaves, operators routinely run:

```bash
docker logs CONTAINER
docker inspect CONTAINER
docker top CONTAINER
docker stats CONTAINER
docker exec -it CONTAINER sh
```

The commands `logs`, `inspect`, and `top` require no shell inside the image. `docker exec ... sh` works only if the container is running and actually includes a `sh` binary.

Images like distroless, chiseled, or `scratch` intentionally **omit shells and package managers**. That trims runtime components while changing how incidents are investigated.

| Diagnostic need | Image with shell/tools | Minimal shell-less image |
| --- | --- | --- |
| Reading app logs | `docker logs`, telemetry | Same; rely on stdout/stderr |
| Viewing processes | `ps` via exec, `docker top` | `docker top` via Engine |
| Inspecting config/runtime | `cat`, `env` via exec, `docker inspect` | `docker inspect`, safe startup config logs, diagnostic endpoints |
| Checking DNS/TLS | `getent`, `nslookup`, `curl` if present | Separate debug container, approved network tools, app logs |
| Inspecting container files | Shell + read utilities | `docker cp` for permitted files, inspect mounts, or supported debug tools |
| Investigating native errors | `ldd`/tools if installed | Analyze in a separate debug stage matching the runtime ABI |
| Ad-hoc tool installation | Possible via package manager yet causes drift | Never install at runtime; use pre-built debug images |

**Production images do not need—and should not be forced to carry—Bash.** What matters is having **tested alternative observability channels** before an incident hits.

### 5.1. Separating Runtime Images from Debug Images

An effective approach keeps the runtime image lean while providing a **separate debug stage/image** carrying diagnostic tools matching the app and ABI:

```dockerfile
# Illustrative stage layout; real builds must compile/copy the actual program.
FROM debian:bookworm-slim AS debug
RUN apt-get update \
    && apt-get install -y --no-install-recommends procps ca-certificates \
    && rm -rf /var/lib/apt/lists/*

FROM debian:bookworm-slim AS runtime
COPY --from=debug /etc/ssl/certs /etc/ssl/certs
# COPY compiled application binary as appropriate
```

This snippet illustrates **stage separation**, not a runnable app image; packages and CAs in the final stage must reflect real requirements. In multi-stage builds, only files explicitly selected via `COPY --from` reach the target stage; debug utilities are not carried over automatically.

If debugging a live container, never attach a debug image indiscriminately to the host network, PID namespace, or production volumes. Sharing namespaces opens sensitive visibility and must follow approval and access controls.

### 5.2. Image-Independent Diagnostic Channels

- **Logs/metrics/tracing:** emit to stdout/stderr and centralized observability backends; avoid logging secrets.
- **Healthchecks/readiness:** define clear health criteria; any in-container healthcheck command must use binaries actually present in the image.
- **Docker inspect and events:** inspect status, config, image ID, mounts, networking, and OOM flags.
- **Dedicated debug containers:** attach to the same network when authorized to test DNS/ports without necessarily sharing filesystems or PIDs.
- **Platform tooling:** some Docker editions provide extra debug utilities depending on version and permissions.
- **ABI-matched staging:** reproduce bugs using an equivalent debug-enabled image/config rather than hot-patching production.

If you ship a shell-less image without logging, telemetry, or a debug runbook, incident-recovery cost will outweigh saving a few megabytes.

## 6. Image Size and Resources: What Are You Optimizing?

Numbers that are easy to misread:

| Metric | Meaning | Do NOT infer |
| --- | --- | --- |
| **Image size** | Total size reported per Docker's image/store model | Exact bytes transferred over the network |
| **Compressed layer blobs** | Registry transfer payloads, potentially shared across images | Total unpacked size on disk |
| **Shared layers/cache** | Content reused across multiple images/builds | Summing `docker image ls` sizes equals total disk used |
| **Build time** | Impact of package installs, native compilation, cache | Smaller base automatically builds faster |
| **Pull/startup time** | Depends on network, I/O, cache, app startup | Driven solely by base image megabytes |
| **Runtime CPU/RAM** | Actual workload and dependency resource usage | Predictable from image size |

For instance, Alpine has a smaller base footprint than Debian slim, yet installing compilers and headers to build native dependencies can make **CI build times and complexity higher**. Debian slim may be larger while installing prebuilt binary wheels quickly and reliably.

Use `docker image ls`, `docker image inspect`, and `docker system df -v` for partial visibility into size. Benchmarks must hold **application code, dependencies, platform, cache state, and network conditions** constant. Measure final image size, clean build time, warm build time, pull time, and runtime CPU/RAM separately.

A smaller image does not directly reduce cgroup usage limits. CPU and memory limits come from container/runtime configuration, not base image selection.

## 7. Workload Selection Matrix

The table below is an **evaluation starting point**, not a rigid mandate:

| Workload | First base to evaluate | Why | When to switch choices |
| --- | --- | --- | --- |
| Python API with native packages | Distro `slim`-based Python | Usually smooth for glibc/`manylinux` and easier diagnostics | Alpine if all deps have `musllinux` wheels/builds; distroless once verified |
| Node.js with native add-ons | Supported glibc/`slim` Node runtime | Lowers native-module ABI mismatch risk | Alpine once ABI, binaries, and runtime are thoroughly tested |
| Java service | Minimal JRE/runtime matching JDK version | Typically needs only runtime in final image | Distroless/chiseled once fonts, CAs, timezones, and JNI are verified |
| Pure Go binary, `CGO_ENABLED=0` | Minimal runtime or `scratch` | Minimal OS dependencies | Fuller runtime if CAs, zoneinfo, or external executables are needed |
| Dynamically linked C/C++ binary | Distro/runtime matching libc and required libs | Avoids loader/ABI failures | Minimal base once shared libraries are cataloged and bundled |
| Troubleshooting utilities | Distro with debug toolchain | Flexible for investigations | Keep in dedicated debug image, out of production |
| Regulated / vendor-supported workloads | Base with explicit support policy | Advisories, lifecycle, provenance, and vendor SLAs | Change only after compliance and compatibility assessment |

Real images have many variants, and no single rule dictates "best for Python/Java/Go." **Use your dependency graph and concrete application tests** rather than choosing by OS logo.

### A Repeatable Decision Process

1. List runtime dependencies: interpreter, native libraries, certificates, timezone, fonts, locales, shell/subprocesses, write paths.
2. Identify target OS/architecture, libc, and security constraints.
3. Shortlist **at least two plausible candidates** (e.g., `slim` and Alpine).
4. Review update policies, support lifecycles, and artifact provenance for each candidate.
5. Build/install dependencies and run tests on each base; log any failures.
6. Evaluate the debugging workflow when the **application is unhealthy**.
7. Measure build/pull times, sizes, startup latency, CPU/RAM, scan results, and compatibility issues.
8. Pick the base against agreed thresholds, documenting rationale and review triggers.

## 8. Practice: Comparing Debian slim and Alpine with the Same Python Service

This exercise uses Python's **standard library** so both images run without `pip` installs. The goal is to evaluate base differences systematically rather than proving one platform is universally superior.

**Prerequisites:** Docker Engine / Docker Desktop running Linux containers, Docker CLI with build rights, and ability to pull `python:3.12-slim` and `python:3.12-alpine`. Create a dedicated directory `base-image-lab/`. If ports or container names collide, pick alternatives; never delete unrelated containers.

### Step 1 — Create Application `app.py`

```python
import json
import os
import platform
import ssl
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/healthz":
            self.send_error(404)
            return

        payload = {
            "ok": True,
            "python": sys.version.split()[0],
            "system": platform.system(),
            "machine": platform.machine(),
            "libc": platform.libc_ver(),
            "openssl": ssl.OPENSSL_VERSION,
            "uid": os.getuid(),
        }
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print("Starting app on port 8080", flush=True)
HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

The `/healthz` endpoint outputs runtime metadata for comparison. `platform.libc_ver()` **is not a full ABI check**; it may fail to detect musl on Alpine. Use this only for lab observation—not for production inventory or public healthchecks. In production, avoid exposing excessive internal runtime details on client-facing endpoints.

### Step 2 — Create Two Dockerfiles

File `Dockerfile.slim`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

File `Dockerfile.alpine`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
EXPOSE 8080
USER 65532:65532

CMD ["python", "-u", "/app/app.py"]
```

Both Dockerfiles are identical except for `FROM`. Numeric UID/GID avoids creating named users in the image, though the app can only read/write paths permitted to that ID; if it must write under `/app`, set permissions intentionally instead of falling back to root.

Create `.dockerignore`:

```dockerignore
.git
.venv
__pycache__
*.pyc
*.log
.env
.env.*
```

### Step 3 — Build with the Same Build Context

From `base-image-lab/`:

```bash
docker build --pull \
  -f Dockerfile.slim \
  -t base-lab:slim .

docker build --pull \
  -f Dockerfile.alpine \
  -t base-lab:alpine .
```

`--pull` requests checking for newer base images, without pinning artifacts. For rigorous reproducible comparisons, replace tags with verified digests and hold platform and builder constant.

### Step 4 — Inspect Configuration, Images, and History

```bash
docker image ls base-lab

docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} size={{.Size}} user={{.Config.User}}' \
  base-lab:slim

docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} size={{.Size}} user={{.Config.User}}' \
  base-lab:alpine

docker image history base-lab:slim
docker image history base-lab:alpine
```

Record sizes, IDs, and image history steps. `Size` reflects Docker Engine's accounting, not registry pull transfer bytes. Base image updates over time can also alter results.

### Step 5 — Launch Both Containers

```bash
docker run -d --rm \
  --name base-lab-slim \
  -p 127.0.0.1:18081:8080 \
  base-lab:slim

docker run -d --rm \
  --name base-lab-alpine \
  -p 127.0.0.1:18082:8080 \
  base-lab:alpine
```

With a local Engine, query both endpoints:

```bash
curl http://127.0.0.1:18081/healthz
curl http://127.0.0.1:18082/healthz
```

If the CLI targets a remote daemon, published ports live on the **Engine host**, not automatically on your laptop. You can inspect logs/exec via Docker CLI without publishing ports if network conditions restrict access.

Check context inside each container:

```bash
docker exec base-lab-slim id
docker exec base-lab-alpine id

docker exec base-lab-slim cat /etc/os-release
docker exec base-lab-alpine cat /etc/os-release

docker logs base-lab-slim
docker logs base-lab-alpine
```

Expected output: both serve `/healthz` and run with UID 65532. Underlying OS identities differ; the `libc` tuple returned by Python is not sole proof of the C library. Although both example bases include a shell and basic utilities, **do not assume other minimal images do**.

### Step 6 — Measure and Record Results

Use an empirical worksheet:

| Criterion | `base-lab:slim` | `base-lab:alpine` |
| --- | --- | --- |
| Build succeeded? | Record observed | Record observed |
| `/healthz` returned 200? | Record observed | Record observed |
| OS/architecture | Record observed | Record observed |
| Size via `image inspect` | Record actual bytes | Record actual bytes |
| Runtime UID/GID | Record observed | Record observed |
| Available debug tools | Record verified tools | Record verified tools |
| Extra native dependency test | Record result if run | Record result if run |
| Patch/update workflow | Record verified source | Record verified source |
| Image scan result | Record scanner/advisory and date | Record scanner/advisory and date |

You can view a resource snapshot:

```bash
docker stats --no-stream base-lab-slim base-lab-alpine
```

Point-in-time stats are insufficient for performance benchmarking. For CPU-intensive workloads or real native libraries, run load tests and stack-specific dependency checks; this standard-library demo does not prove full production stack compatibility.

### Step 7 — Clean Up

```bash
docker stop base-lab-slim base-lab-alpine
docker image rm base-lab:slim base-lab:alpine
```

Containers started with `--rm` are removed automatically upon stopping. Remove only the images created for this exercise, leaving caches/images used by other workloads intact.

## 9. Multi-Stage Builds: Trimming Runtime While Keeping Builds Convenient

When an application needs compilers, package managers, or debug tools during build time, they do not belong in the **final image**. Multi-stage builds let one stage carry the toolchain and another serve as a smaller runtime.

Illustrative Go example:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS build

WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM scratch AS runtime
COPY --from=build /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

This assumes the repository has a Go program at `./cmd/server` buildable without cgo. Depending on Go modules, add dependency download steps and proper cache/Dockerfile structure. `scratch` lacks a shell, CA bundle, timezone data, and dynamic libraries by default; if outbound HTTPS needs CAs, copy a verified CA bundle from a trusted source or pick a runtime base that includes one.

Do not apply `scratch` blindly to every Go program: binaries using cgo, OS libraries, or external commands may require a fuller runtime. Check architecture and dynamic linking; a successful compilation **does not prove** the binary will execute inside an empty filesystem.

Likewise in Java/Node/Python, multi-stage builds separate build tools/assets from runtime, yet the final runtime still needs **the right interpreter/JRE, native libraries, and system data**.

### Comparing Multi-Stage vs. Installing Tools and Deleting Them Later

Installing compilers and build packages in one layer and removing them in a later layer can leave their bytes inside earlier layer blobs. Multi-stage builds copy only **selected artifacts** into the final stage, avoiding shipping the entire toolchain. Still, secrets in earlier stage build logs, caches, or layers must be protected using proper BuildKit mechanisms; multi-stage is not an eraser for every trace.

## 10. Supply-Chain Security: Small Size Does Not Equal Secure

Choosing a base image is also a decision to **trust a supply chain**. An image with fewer packages may present fewer items to maintain, yet security is never determined by package count alone.

### Controls to Pair with Base Image Selection

- **Release source:** approved registry, repository, and maintainers.
- **Digest and platform:** record exact manifest/index digests alongside OS/architecture.
- **Signatures and provenance:** verify artifact origin, builder identity, and build process per policy.
- **SBOM:** maintain an inventory of components and dependencies to trace vulnerability impact.
- **Vulnerability scanning:** scan the final image and triage CVEs by real exposure, fix availability, exceptions, and SLA timelines.
- **Proactive updates:** monitor advisories, update Dockerfiles/dependencies, rebuild, and recreate containers.
- **Runtime hardening:** run as non-root, drop capabilities, use read-only root filesystems where suitable, and restrict networking and cgroups.
- **Secret hygiene:** never `COPY` credentials or embed them in `ARG`, `ENV`, or `LABEL`; use BuildKit secrets when needed.

Scanners vary in vulnerability databases, package detection, and how they interpret distro backport patches. Never compare **raw CVE counts** alone across bases and declare the lowest count "safest." Check whether vulnerabilities are actually exploitable, whether patches exist, upgrade paths, severity, and exposure conditions.

### Tool-Assisted Checks

Some environments include Docker Scout or another scanner:

```bash
# Run only if Docker Scout is available and permitted by your organization.
docker scout cves base-lab:slim
docker scout cves base-lab:alpine
```

If unavailable, use the scanner approved in your CI pipeline or registry. Scanning **does not patch an image** and does not replace application testing. Record scan timestamps/database versions and tie reports to artifact digests.

## 11. Diagnosing Classic Failures from Picking the Wrong Base Image

| Symptom | Likely cause | How to investigate |
| --- | --- | --- |
| `exec ... no such file or directory` even though binary exists | Missing ELF interpreter or wrong architecture | Inspect with `file`/`readelf` in a debug environment; check platform and loader |
| `error while loading shared libraries` | Missing dynamic library at runtime | List library dependencies and align ABI |
| `pip` compiles native packages from source on Alpine | Missing matching `musllinux` wheel | Check wheel availability, compiler headers, or test a glibc/`slim` base |
| TLS certificate verification fails | Missing or broken CA bundle/chain, or clock skew | Check CA files, trust store, system time, and endpoint |
| Timezone not recognized | Missing zoneinfo or timezone config | Check `tzdata` and app timezone requirements |
| PDF/text renders incorrectly | Incomplete fonts, locale, or ICU data | Check fonts, locales, and render regression tests |
| `docker exec ... sh` fails | Distroless/`scratch` image has no shell | Use Engine logs/inspect/top or a dedicated debug image |
| `RUN apt-get ...` command not found | Alpine uses `apk`; minimal runtimes may lack any package manager | Identify the base distro before writing install commands |
| Image runs on x86 yet fails on ARM | Missing manifest/binary or native dependency issue | Check multi-platform manifest and test per platform |
| Using old image tag, scanner still flags CVEs | Base digest/dependencies/rebuild not updated | Check advisory source, tag digest, and pipeline |
| Image is small yet CI builds slowly | Native compilation, cache misses, downloads, emulation | Profile each step, preserve cache, pick suitable base |
| Container crash-loops after base change | CMD/entrypoint, permissions, missing files or native libs | Run `docker inspect`, `docker logs`, `docker top`, check exit codes and tests |
| App cannot write to `/tmp` or `/app` | Non-root UID lacks permissions or read-only rootfs | Check directory permissions, user, mounts, and state paths |
| New image not reflected in running service | Old container was not recreated | Compare image ID/digest and redeploy containers per workflow |

### Scenario Example: Moving from Alpine Back to Slim

A Python API runs on a `slim` base. The team switches to Alpine after noticing its smaller base size, yet CI discovers an extension lacks a matching wheel and compiles for minutes. In staging, the app then fails due to a native library dependency.

The right response is not declaring "Alpine is unusable," but checking ABI/wheels, system packages, build times, and runtime errors. If migration costs outweigh benefits, staying on `slim` may be the optimal overall choice. If dependencies fully support `musllinux` and all tests pass, Alpine can still be viable.

### Scenario Example: Moving from Slim to Distroless

A team migrates its runtime image to a distroless variant to trim unneeded tools. Deployment runs smoothly until a DNS issue hits and the team cannot run `docker exec ... sh`.

The fix is preparing logs, telemetry, safe health endpoints, `docker inspect`, debug stages, or authorized debug containers beforehand. **You do not necessarily need to put Bash back into production images**, yet diagnostics must be adequate for incident response without exposing sensitive data.

## 12. Production Base Image Approval Checklist

| Question | Evidence to record |
| --- | --- |
| Does the base support the target OS/architecture? | Manifest/index/platform metadata, tests on target platform |
| Are runtime, libc, and native packages compatible? | Integration tests, binary dependencies, package/wheel availability |
| Are CAs, timezones, locales, fonts, and users sufficient? | TLS tests, time formatting, rendering, write permissions, and UID checks |
| Is the image source trustworthy? | Registry, owner/maintainer, release policy |
| Is the version still supported? | Verified lifecycle, advisory, and maintenance policy |
| Is the digest-update and rebuild workflow clear? | Automation, owners, test coverage, rollout/rollback plan |
| Can the image be diagnosed without a shell? | Logs, metrics, readiness probes, debug workflow, and runbook |
| Are size and build/pull times acceptable? | Measurements in comparable environments, cache state |
| Do security scans satisfy policy? | Reports tied to image digest, CVE triage, and documented exceptions |
| Is supply-chain evidence complete? | SBOM, signatures, attestations/provenance if required |
| Free of secrets, toolchains, and extra files? | Dockerfile review, `.dockerignore`, image scan, content inspection |
| Least-privilege runtime and durable data? | `USER`, capabilities, mounts, resource limits, backups |
| Is there an EOL base replacement plan? | Owner, upgrade schedule, regression testing |

**Lock in a choice only after observing both normal operation and failure modes.** When goals conflict, document the trade-off rationale: e.g., choosing a larger base for vendor support, or choosing a shell-less runtime backed by standardized debug workflows.

## 13. Self-Check Questions

1. Why does picking the smallest image not guarantee optimizing the entire Docker workflow?
2. How does the difference between glibc and musl affect Python wheels and native dependencies?
3. Which applications require CA certificate bundles, timezones, fonts, or locales in their runtime image?
4. When a binary exists yet fails with `no such file or directory`, why must you inspect the dynamic loader and architecture?
5. How do base images referenced by tag vs. by digest differ in stability and updates?
6. Why cannot digest pinning replace an active vulnerability-patching policy?
7. When upstream releases a patched base image, does running `docker restart` on an existing container apply the patch?
8. Distroless and `scratch` images lack a shell: which observability tools remain usable from Docker Engine?
9. Why design a separate debug image/stage instead of installing every troubleshooting tool into production runtime?
10. How do multi-stage builds reduce the risk of shipping toolchains in runtime images?
11. For Go, what does `CGO_ENABLED=0` solve, and which runtime needs does it still leave unaddressed?
12. How do image size, compressed blobs, shared layers, and container memory usage differ?
13. Why are raw CVE counts insufficient to rank the security of two base images?
14. When comparing `slim` vs. Alpine, which test conditions must be held constant?
15. If switching bases dramatically slows CI builds, how should caching and native compilation be evaluated?
16. How do you confirm a running container uses the exact approved digest, OS/architecture, and version?
17. What evidence should be recorded before concluding a base image meets diagnostic requirements?
18. Why must base patching be paired with rebuilding, scanning/testing, and recreating containers?

**Takeaway:** Choose a base image based on **application compatibility**, **patchability and support**, **diagnostics when failures occur**, alongside **performance/size measurements and supply-chain risk**. `slim`, Alpine, distroless, and `scratch` each excel in the right context; there is no universal winner. Verify with real workloads, record digests, and proactively rebuild/redeploy when updates are needed.
