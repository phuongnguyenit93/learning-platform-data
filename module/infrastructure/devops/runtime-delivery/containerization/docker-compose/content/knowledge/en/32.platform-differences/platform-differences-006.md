# Distinguishing amd64 and arm64 Architectures When Selecting or Building Images

## 1. Scenario: Compose Works on Intel Yet Fails on Apple Silicon

A team develops a **Docker Compose** stack with an API, Redis, PostgreSQL, and a worker. On an x86-64 Linux machine, `docker compose up -d` starts normally. When a colleague on an Apple Silicon Mac or a CI pipeline switches to an ARM64 runner, the API service fails to start, reporting one of these errors:

```text
no matching manifest for linux/arm64 in the manifest list entries
exec /usr/local/bin/app: exec format error
```

Someone suggests adding:

```yaml
services:
  api:
    platform: linux/amd64
```

This may run if the platform has suitable emulation, yet it can also be slow, break native dependencies, or hide the fact that the image lacks ARM64 support. Adding `platform` does not automatically create an ARM64 image; and Docker Compose **does not translate a binary's instruction set**.

To diagnose and pick the right fix, you need to understand three independent layers:

1. **What architecture is the Docker Engine/runtime running on?** Do not look only at the laptop running the CLI.
2. **Does the registry have an image matching the target architecture?** A tag can point to **a single image** or a **manifest list/OCI image index** holding multiple platform variants.
3. **Are the code and dependencies inside the image truly compatible?** A container image labeled `linux/arm64` can still contain an `amd64` executable copied in by mistake.

This lesson belongs to the **Platform Differences** chapter of the **DEVOPS_DOCKER_COMPOSE** module. It helps you choose and build images for multi-container applications with services, networks, volumes, environments, healthchecks, and secrets so dev/test environments are reproducible on both **amd64** and **arm64**.

> **Principle:** Prefer **true multi-platform images** running **natively** on the target architecture. Force a different architecture via `platform` only after verifying builder/runtime support and understanding emulation costs.

## 2. Glossary: amd64, arm64, OS, and Platform

### 2.1. amd64 and arm64 Are Two Different CPU Instruction Sets

| Property | amd64 | arm64 |
|---|---|---|
| Architecture family | x86-64 (AMD64) | AArch64 (64-bit ARM) |
| Common Linux alias | `x86_64` | `aarch64` |
| OCI/Docker architecture value | `amd64` | `arm64` |
| Common Linux platform | `linux/amd64` | `linux/arm64` |
| Typical machines | Intel/AMD servers and desktops | Apple Silicon, ARM servers, ARM dev boards |
| Native binary | ELF machine x86-64 | ELF machine AArch64 |
| Cross-run natively without support? | No | No |

Do not confuse:

- `arm64` **differs from** 32-bit `arm`, such as `linux/arm/v7`.
- `x86_64` is commonly used by Linux/`uname`; in Compose, write `amd64`.
- `aarch64` is used by many toolchains; in Compose, write `arm64`.
- `linux/arm64/v8` occasionally appears as a platform with a variant. Most Compose examples use `linux/arm64`; never turn it into `linux/arm/v8` because `arm` is a different 32-bit architecture.
- A CPU supporting x86-64 **does not guarantee** every newer x86-64 instruction extension like AVX2/AVX-512; a valid `amd64` image can still raise `Illegal instruction` if the binary requires a newer CPU level.

### 2.2. Docker Platform Is a Combination of OS/Architecture/Variant

Common syntax:

```text
OS/ARCH[/VARIANT]
```

Examples:

```text
linux/amd64
linux/arm64
linux/arm64/v8
linux/arm/v7
windows/amd64
```

The `linux` and `windows` parts matter just as much as the CPU: a Windows container image will not automatically run on a Linux Engine just because both CPUs are AMD64. Docker Desktop on macOS/Windows typically runs **Linux containers inside a Linux VM**. Therefore, a `darwin/arm64` Mac can drive a `linux/arm64` Docker Engine.

### 2.3. Five Parameters Easily Confused

| Parameter | Example | Who determines it? |
|---|---|---|
| **CLI client OS/Arch** | `darwin/arm64` | Machine where you run `docker` |
| **Docker Engine OS/Arch** | `linux/amd64` | Daemon/VM/remote host of the Docker context |
| **Build platform** | `linux/amd64` | Node executing build steps |
| **Target image platform** | `linux/arm64` | `--platform` at build time or `build.platforms` |
| **Runtime requested platform** | `linux/arm64` | `services.api.platform` or Engine default |

Diagram:

```mermaid
flowchart LR
    CLI["Laptop running Docker CLI<br/>darwin/arm64"]
    ENG["Docker Engine / VM or remote<br/>linux/amd64"]
    BUILDER["BuildKit builder<br/>linux/amd64 + emulation if available"]
    REG["Registry tag<br/>OCI image index"]
    A["manifest linux/amd64"]
    B["manifest linux/arm64"]
    RUN["Compose service api<br/>runtime platform"]
    CLI -->|"Docker context"| ENG
    CLI -->|"buildx"| BUILDER
    BUILDER --> REG
    REG --> A
    REG --> B
    ENG --> RUN
    RUN -->|"select matching manifest"| REG
```

Do not assume `uname -m` on the CLI machine equals the platform used by a remote Docker Engine. When investigating, record **client, server, context, and builder**.

## 3. Accurately Identifying Machine and Docker Engine Architecture

### 3.1. Read-Only Inspection Commands

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker buildx version
docker buildx ls
```

`docker version` typically displays **Client** and **Server** sections, each with its own `OS/Arch`. `docker info` reflects the connected Engine; architecture may appear using an alias like `x86_64` rather than the OCI string `amd64`.

Example valid scenario:

```text
Client OS/Arch: darwin/arm64
Server OS/Arch: linux/amd64
Selected context: remote-linux-x86
```

This means you are typing on an ARM Mac yet containers run on a **remote AMD64 Engine**. Concluding "Docker will automatically pull ARM64 because the laptop is ARM" is wrong here.

On a Linux host, you can also check host CPU with:

```bash
uname -m
```

`uname -m` inside WSL2/Docker Desktop VM/remote shells also depends on **which machine and namespace executes the command**. Prefer `docker version` / `docker info` to identify the **Docker target**.

### 3.2. Inspecting the Builder Separately from Engine

```bash
docker buildx ls
docker buildx inspect --bootstrap
```

`docker buildx inspect --bootstrap` reports the builder driver, nodes, and `Platforms` advertised by BuildKit. A `docker-container` builder can be a separate BuildKit daemon; builder nodes can also run across multiple machines.

**Do not confuse** "the builder advertises `linux/arm64`" with "CI definitely runs native ARM64 tests." A builder can use QEMU to run `RUN` steps for another architecture. And build success does not prove the runtime/app works on real ARM servers.

### 3.3. Inspecting the Exact Image Pulled by Docker Engine

Once the image is in the local image store:

```bash
docker image inspect python:3.12-alpine \
  --format 'OS={{.Os}} Architecture={{.Architecture}} Variant={{.Variant}}'
```

The result is typically a **single local variant** per the daemon/image store, not necessarily representing every architecture the tag holds on the registry.

In newer Docker Engine/APIs supporting multi-platform image stores, `docker image inspect --platform linux/arm64 ...` can select a specific variant (Docker API **1.49+**); do not assume this flag exists on every CLI. Use `docker buildx imagetools inspect` to inspect **manifests on the registry** rather than only inspecting one pulled image.

### 3.4. Logging Guidelines for Bug Tickets

```text
Compose project: <actual project>
Docker context: <actual context>
CLI OS/Arch: <actual client>
Engine OS/Arch: <actual server>
Buildx builder: <actual driver/node/platforms>
Image reference: <repository:tag or digest>
Requested service.platform: <yes/no; actual value>
Local image .Os/.Architecture: <verified>
Runtime platform: <verified>
Error: <exact error and timestamp>
```

Do not treat example placeholders as measured data. Image metadata may be attached to a **mutable** tag; when needing to reproduce an incident, record the digest and deployment timestamp.

## 4. How Can One Image Tag Contain Multiple Architectures?

### 4.1. Single Manifest vs OCI Image Index

A registry can store:

- A specific **image manifest** for `linux/amd64`.
- Another image manifest for `linux/arm64`.
- An **OCI image index** or Docker manifest list pointing to both, each entry carrying `os`/`architecture`/`variant` and a digest.

```mermaid
flowchart TD
    TAG["registry.example.invalid/team/api:1.0"]
    INDEX["OCI image index<br/>digest sha256:INDEX"]
    AMD["Image manifest<br/>linux/amd64<br/>digest sha256:AMD"]
    ARM["Image manifest<br/>linux/arm64<br/>digest sha256:ARM"]
    CL["Docker Engine picks variant<br/>by requested platform"]
    TAG --> INDEX
    INDEX --> AMD
    INDEX --> ARM
    CL --> INDEX
```

`sha256:INDEX`/`sha256:AMD` are diagram labels only, **not valid digests to copy into commands**.

When you run:

```bash
docker compose up -d
```

with a multi-platform image and no forced `platform`, Docker typically selects the variant matching the Engine/runtime's needs. **A unified tag name does not mean every machine downloads the same image bytes**: each architecture can have different layers.

### 4.2. Inspect Manifests on the Registry Instead of Guessing from the Tag

```bash
docker buildx imagetools inspect python:3.12-alpine
```

Look for entries like `Platform: linux/amd64`, `Platform: linux/arm64` if the tag carries them. Registries can change lists across tags/releases; inspect **the exact tag/digest being deployed**, rather than assuming from a Docker Official Image badge or results for another tag.

Alternative command for raw JSON:

```bash
docker buildx imagetools inspect --raw python:3.12-alpine
```

Modern image indexes may include `unknown/unknown` descriptors used for attestations/provenance. **Do not** count `unknown/unknown` as a CPU architecture to run the app; confirm entries actually have `os=linux` and `architecture=amd64/arm64`.

### 4.3. Tag, Index Digest, and Variant Digest

| Reference | Effect |
|---|---|
| `team/api:1.0` | Tag may be mutable; platform selected per index/runtime |
| `team/api@sha256:<INDEX_DIGEST>` | Pins index; Engine still picks matching variant from the index |
| `team/api@sha256:<AMD64_MANIFEST_DIGEST>` | Pins one specific AMD64 manifest; never becomes ARM64 |
| `team/api-amd64:1.0` | AMD64-specific tag if publisher exports only a single variant |
| `team/api-arm64:1.0` | ARM64-specific tag |

If the goal is **one release usable on both AMD64 and ARM64**, pinning the **multi-platform index digest** ensures immutability while letting the runtime choose its variant. Pinning only the leaf AMD64 manifest digest and deploying to ARM64 usually fails to solve the problem.

**Supply chain security:** an index with the right platforms does not replace verifying image origin, signatures, SBOMs, provenance, CVEs, and policies. Each variant may hold a different set of native libraries, so both must be scanned and tested.

### 4.4. What Happens with an AMD64-Only Tag on an ARM Machine?

If the registry lacks a `linux/arm64` manifest for the requested tag, the Engine may return:

```text
no matching manifest for linux/arm64 in the manifest list entries
```

Preferred solutions:

1. Re-check the exact tag/digest used by Compose.
2. Inspect the manifest list and platforms published by the maintainer.
3. Choose a tag that includes an ARM64 variant if available.
4. If self-built, add an ARM64 build+test pipeline and publish a multi-arch index.
5. Consider running AMD64 via emulation only if the runtime supports it and performance/compatibility risks are acceptable.

Do not blindly add `platform: linux/amd64` to every service just to hide that one dependency lacks an ARM64 image.

## 5. What Does a Service's `platform` in Compose Control?

### 5.1. Omitting `platform`: Select the Platform Matching Engine

```yaml
services:
  api:
    image: python:3.12-alpine
```

This is the straightforward choice when an image has multiple platform variants: a Linux AMD64 Engine picks AMD64; a Linux ARM64 Engine picks ARM64, per image/registry availability.

**This does not guarantee** a cached local image is the right version: `docker compose pull`/`up --pull` may be needed per release policy, along with checking the resolved digest.

### 5.2. Setting `platform`: Requesting a Specific Runtime

```yaml
services:
  api:
    image: python:3.12-alpine
    platform: linux/amd64
```

This requests creating the service container for **linux/amd64**, even on a `linux/arm64` Engine. If the Engine has suitable emulation, the container may run, yet as **emulated AMD64**, not a native ARM64 binary. If unsupported, pull/start can fail.

Similarly:

```yaml
services:
  api:
    image: python:3.12-alpine
    platform: linux/arm64
```

requests the ARM64 variant. On an AMD64 Engine, running may require emulation or be unsupported.

### 5.3. The `platform` Value Applies to Both Pull **and** Build

Per the Compose Specification, `services.api.platform` specifies the container platform; when the service also has `build`, Compose also uses that platform when picking compatible build targets. If `build.platforms` is omitted, Compose puts the service's platform into the default target set.

Example:

```yaml
services:
  api:
    image: team/api:local
    platform: linux/arm64
    build:
      context: .
```

In intent, Compose needs an ARM64 image to run. **Do not** assume an AMD64 machine automatically cross-compiles all code to ARM64: the Dockerfile/build system still needs to execute/compile for the target platform with BuildKit support.

### 5.4. Watch Out for `DOCKER_DEFAULT_PLATFORM`

The Docker CLI can be influenced by the `DOCKER_DEFAULT_PLATFORM` environment variable. A shell holding this variable from an earlier test can make pull/build/run select an unexpected platform.

In Bash/Zsh:

```bash
printenv DOCKER_DEFAULT_PLATFORM
```

In PowerShell:

```powershell
Get-Item Env:DOCKER_DEFAULT_PLATFORM -ErrorAction SilentlyContinue
```

If permitted by your organization and the variable is **not an intentional configuration**, unset it in the current shell session to re-investigate:

```bash
unset DOCKER_DEFAULT_PLATFORM
```

In PowerShell:

```powershell
Remove-Item Env:DOCKER_DEFAULT_PLATFORM -ErrorAction SilentlyContinue
```

Do not arbitrarily modify someone else's CI/production environment. Document this variable in runbooks/preflights if the team uses it intentionally.

## 6. How Does `build.platforms` Differ from `services.platform`?

### 6.1. One Runtime Platform, a Set of Build Platforms

```yaml
services:
  api:
    image: registry.example.invalid/team/api:1.0
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/amd64
        - linux/arm64
```

- `platform: linux/amd64`: the service's API container **runs** as the AMD64 variant.
- `build.platforms: [...]`: tells the builder to produce images for **two target platforms**.
- The Build spec requires `build.platforms` to include the platform the service needs to run if `platform` is declared.
- A builder/image store that cannot export/store multi-platform images will reject it or require an appropriate output like a registry push.

Do not use `build.platforms` to ask Compose to **run two containers automatically, one AMD64 and one ARM64**. A service has only one `platform` when creating its container; `build.platforms` specifies **build outputs**.

### 6.2. Conflicting Configuration

```yaml
services:
  api:
    platform: linux/amd64
    build:
      context: .
      platforms:
        - linux/arm64
```

This example **conflicts**: it asks for AMD64 at runtime while building only ARM64. The Compose Build Specification requires a target matching the service's platform inside `build.platforms`.

**Do not** fix this by adding a dummy tag pretending it is AMD64; align the target architecture consistently.

### 6.3. Single-Platform Builds Are Usually Easier to Verify

During local dev, build **one** variant matching the Engine:

```yaml
services:
  api:
    build:
      context: .
    image: team/api:dev-local
```

When wanting to build for one specific target:

```yaml
services:
  api:
    platform: linux/arm64
    build:
      context: .
      platforms:
        - linux/arm64
```

The second config may build on a non-native builder (especially a Dockerfile without `RUN` requiring emulation), yet **running** an ARM64 container on AMD64 still depends on runtime support. Those are two separate questions.

### 6.4. Do Not Use `docker compose config` to "Test If the Image Runs"

```bash
docker compose config --quiet
docker compose config --images
```

`config --quiet` checks model syntax/consistency; `--images` lists **image references**, without verifying manifests, native dependencies, executables, or QEMU. Inspect registries/builders and run real smoke tests on each architecture.

## 7. Build Strategies for amd64 and arm64

### 7.1. Three Main Strategies per Docker Docs

| Strategy | Mechanism | When to use | Limits |
|---|---|---|---|
| **Emulation (QEMU/binfmt)** | Builder runs target-arch commands via emulator | Demos, images with little native compilation, small CI | Can be slow, especially compiling/compressing; depends on kernel/runner |
| **Multiple native nodes** | BuildKit orchestrates real AMD64 and ARM64 nodes | Multi-arch CI/prod needing speed/reliability | Requires infra, caching, secret isolation, and builder permissions |
| **Cross-compilation** | Compiler runs on build host, emits binaries for TARGETARCH | Go/Rust/C/C++ when toolchain supports it | Native libraries, CGO, linkers, and target packages must match |

### 7.2. Emulation Does Not Mean Recompiled Binaries

QEMU user-mode lets instructions of one architecture run on another. An AMD64 process on an ARM64 host can report guest-matching `platform.machine()` if emulation works; it is **not** a native ARM64 program.

- Emulation may be needed to run `RUN apt-get`/`RUN pip install` inside a foreign-arch image.
- Docker Desktop supports common multi-platform scenarios, though performance and options vary by VM manager/version.
- Self-managed Linux Docker Engines may need proper QEMU/binfmt registration; **do not install it by default** in this lab.
- Never run `docker run --privileged ... binfmt --install all` on a shared/production host just to bypass an error. Modifying host binfmt requires dedicated privileges and approval.
- A system with a cross-platform builder yet a runtime lacking foreign-binary execution can **build fine yet fail to run**.

### 7.3. Check the Buildx Builder First

```bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
```

`Platforms` in the output reveals targets advertised by the builder. If a target is missing, inspect the builder driver, nodes, and emulation availability. Do not blindly add `--platform linux/arm64` assuming the builder can definitely execute every `RUN`.

### 7.4. `--push` and `--load` Differ

For multi-platform publication:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/api:1.0 \
  --push .
```

**This example does not run verbatim** because `registry.example.invalid` is a fictional placeholder. Replace it with a registry/repository where you **have publish permissions**, log in securely, and use only reviewed source code.

- `--push` sends manifests/layers to the registry, creating a multi-platform reference for deployment.
- `--load` exports the image into the local Docker Engine image store, usually suitable for **single-platform**. With the `docker-container` builder driver and the **classic Docker image store**, you cannot load a multi-platform index the same way you push to a registry. Engines with the **containerd image store** supporting multi-platform behave differently.
- A buildx command using the `docker-container` driver **without `--push`/`--load`** may store results only in the build cache: a subsequent `docker compose up` will not find the built image.
- `docker compose build --push` is another command that can export/push service images when image/builder config allows; still verify the output contains the right variants.

### 7.5. Costs and Native Testing

QEMU works for basic compatibility checks, not production performance figures. To measure throughput, latency, or native extensions, prefer **real** AMD64 and ARM64 runners (or representative environments approved by operations).

A multi-arch release should include:

- Builds for all required targets.
- Smoke tests/healthchecks **on each architecture**.
- Tests for database drivers, crypto, compression, and native modules.
- Manifest index inspection before deploy.
- Digest pinning and security scan/attestation for both variants.
- Recording AMD64 and ARM64 results separately, not lumping them into a single "build passed" status.

## 8. Dockerfiles and Architecture-Dependent Binaries

### 8.1. Pure Python Code vs Native Wheels

A Python script using only the standard library is easy to package multi-arch: `python:3.12-alpine` provides the matching interpreter per platform, and `.py` scripts contain no machine code.

However:

- Python packages with `.so` native extensions (e.g., cryptography/numpy/psycopg binary variants) need wheels matching **OS + arch + ABI + libc**.
- Node.js native `.node` addons carry architecture and ABI specificity.
- Go/C/Rust native executables carry target architecture.
- Java bytecode is generally portable, yet JNI/native libraries, JRE base images, and system packages remain platform-specific.
- If you `COPY` a `node_modules`/`venv` folder or binary built on an AMD64 laptop into an ARM64 image, the ARM64 tag **does not rewrite the binary inside**.

### 8.2. Never Copy Host Native Dependencies into the Image

Anti-pattern:

```dockerfile
FROM node:22-alpine
COPY node_modules/ /app/node_modules/
COPY . /app/
CMD ["node", "/app/server.js"]
```

If `node_modules` was installed on an AMD64 host, it can contain AMD64 native addons inside an image built for ARM64. This is a very common cause of `exec format error`, `invalid ELF header`, or shared-library load errors.

Better practices:

- Exclude `node_modules`, `venv`, and host build artifacts in `.dockerignore`.
- Install dependencies **inside the build stage for the appropriate target**.
- With cross-compile toolchains, set `TARGETOS`/`TARGETARCH` explicitly.
- When fetching prebuilt binaries, pick download URLs/checksums per target architecture.
- Inspect binaries with `file`/`readelf` on Linux when tools exist; do not take image metadata as sole proof.

### 8.3. libc Is a Separate Compatibility Dimension

Even within `linux/amd64`, Alpine images typically use **musl libc**, whereas Debian/Ubuntu use **glibc**. A binary dynamically linked against glibc may fail to run inside Alpine even though the CPU architecture matches. Similarly, `manylinux` and `musllinux` wheels are not interchangeable.

Error classification:

| Symptom | Which dimension might it belong to? |
|---|---|
| `no matching manifest` | Registry lacks an image variant for the platform |
| `exec format error` | Binary/interpreter has wrong CPU arch or format |
| `no such file or directory` when binary exists | Dynamic loader/shebang interpreter missing, sometimes libc mismatch |
| `Error loading shared library` | Wrong libc/ABI/dependency |
| `Illegal instruction` | Binary requires missing CPU instruction extensions |
| Python `No matching distribution found` | Missing wheel/sdist for target/Python version |
| `qemu: uncaught target signal` | Application crash or emulation/native-dependency limit |
| Container `Up` yet healthcheck fails | Runtime started yet app/dependency is unhealthy |

## 9. Self-Contained Lab: Build a Native API and Read Runtime Architecture

The lab uses Python 3.12 Alpine and **needs no external packages**, making it ideal for verifying amd64/arm64 differences before introducing native dependencies.

**Objectives:**

1. Distinguish Client and Server OS/Arch.
2. Inspect the base image's platform list on the registry.
3. Build an image for the Docker Engine's default native architecture.
4. Use the `/arch` endpoint to observe what architecture the Python process reports.
5. Check `docker image inspect` and container ID to cross-verify.
6. Intentionally use the `platform: linux/amd64` or `linux/arm64` **override**, **only when the runtime permits**.
7. Separate builder/runtime platform limits from YAML errors.

**No Docker Hub account is needed** for the native lab, though you must be able to pull `python:3.12-alpine` if not cached; the later buildx publish section is **optional** and requires your own registry.

### 9.1. File Structure

```text
compose-platform-lab/
├── compose.yaml
├── compose.amd64.yaml
├── compose.arm64.yaml
├── Dockerfile
├── .dockerignore
└── app.py
```

Create a separate test directory on your machine; these files are **lab contents**, not files inside the current lesson repository. Do not practice against a production Docker context.

### 9.2. `app.py` — Endpoint Returning Runtime Architecture

```python
import json
import os
import platform
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def canonical_arch(machine):
    normalized = machine.lower()
    aliases = {
        "x86_64": "amd64",
        "amd64": "amd64",
        "aarch64": "arm64",
        "arm64": "arm64",
    }
    return aliases.get(normalized, normalized)


RAW_ARCH = platform.machine()
ACTUAL_ARCH = canonical_arch(RAW_ARCH)
EXPECTED = os.getenv("EXPECTED_TARGET_ARCH", "")

if EXPECTED and ACTUAL_ARCH != EXPECTED:
    print(
        "[PLATFORM_MISMATCH]",
        f"expected={EXPECTED}, actual={ACTUAL_ARCH}",
        file=sys.stderr,
        flush=True,
    )
    raise SystemExit(2)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, data):
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/ready":
            self.respond(200, {"ready": True})
            return
        if self.path == "/arch":
            self.respond(
                200,
                {
                    "service": "api",
                    "python_platform": sys.platform,
                    "machine_raw": RAW_ARCH,
                    "machine_normalized": ACTUAL_ARCH,
                    "expected_arch": EXPECTED or None,
                    "pid": os.getpid(),
                },
            )
            return
        self.respond(404, {"error": "not_found"})


print(
    "[START]",
    f"machine={RAW_ARCH}",
    f"normalized={ACTUAL_ARCH}",
    f"expected={EXPECTED or 'auto'}",
    flush=True,
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Measurement limits:** `platform.machine()` reports the architecture seen by the Python runtime inside the container. Under emulation, this is usually the **guest process architecture**, not the physical CPU. Therefore, read it alongside `docker version`/`docker image inspect`; do not use `machine_normalized` as proof the program runs natively.

### 9.3. `Dockerfile`: Do Not Carry Laptop Binaries Into the Container

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

- The base image is chosen according to the target platform.
- Copies only **pure Python source code**.
- Does not run `RUN` to install native packages, minimizing emulation needs during build.
- Runs under a non-root UID/GID; needs no writes to the root filesystem.
- No hard-coded AMD64 binary download commands inside the Dockerfile.
- `EXPOSE 8000` only documents the container port and does not open host ports automatically.

### 9.4. `.dockerignore`

```dockerignore
.git
__pycache__/
*.pyc
.venv/
venv/
node_modules/
dist/
build/
*.log
.env
secrets/
```

Prevents the build context from accidentally including host-built virtualenvs/node_modules/binaries, while lowering the risk of baking secrets/logs into the image. Do not treat `.dockerignore` as protection against secrets already committed to Git history or older image layers.

### 9.5. `compose.yaml` — Do Not Force Architecture

```yaml
name: compose-platform-lab

services:
  api:
    image: compose-platform-lab-api:native
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:18080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s
```

**Key point:** No `platform` and no `build.platforms`. By default, we want an image matching the Engine/builder of the lab environment. The API publishes only a loopback host port, with no real database/secrets or data volumes.

### 9.6. `compose.amd64.yaml` — Optional Override for AMD64

```yaml
services:
  api:
    image: compose-platform-lab-api:amd64
    platform: linux/amd64
    build:
      platforms:
        - linux/amd64
    environment:
      EXPECTED_TARGET_ARCH: amd64
```

### 9.7. `compose.arm64.yaml` — Optional Override for ARM64

```yaml
services:
  api:
    image: compose-platform-lab-api:arm64
    platform: linux/arm64
    build:
      platforms:
        - linux/arm64
    environment:
      EXPECTED_TARGET_ARCH: arm64
```

These two overrides **are not two services** run simultaneously. They are merged with the same base Compose in two **separate** test runs, each targeting one architecture.

`image` also uses distinct tags to prevent accidentally reusing a local AMD64 image during an ARM64 check. `build.platforms` intentionally holds one target matching the service's `platform`.

### 9.8. Preflight on the Test Engine

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker buildx inspect --bootstrap
docker buildx imagetools inspect python:3.12-alpine
docker compose config --quiet
```

`docker buildx imagetools inspect` accesses the registry; if offline, this step may fail. Do not mistake a network failure for proof the image lacks ARM64.

Note the **Server** platform and builder-supported targets in your lab notes rather than looking only at Client.

### 9.9. Build Native and Start

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=30 api
```

If Compose supports `--wait`, you can use:

```bash
docker compose up -d --build --wait --wait-timeout 90
```

If your CLI lacks `--wait`, monitor healthcheck via `ps` and wait for `healthy` before calling endpoints.

From the local Docker host:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/arch
```

**Illustrative output on an AMD64 Engine**:

```json
{
  "service": "api",
  "python_platform": "linux",
  "machine_raw": "x86_64",
  "machine_normalized": "amd64",
  "expected_arch": null,
  "pid": 1
}
```

On an ARM64 Engine, you typically see `machine_raw: aarch64` and `machine_normalized: arm64`. Do not expect every platform to print the exact same alias as this example; tools/runtimes may use different names.

### 9.10. Confirm the Actual Running Image/Container

```bash
docker image inspect compose-platform-lab-api:native \
  --format 'Image={{.Id}} OS={{.Os}} Arch={{.Architecture}}'
```

In Bash/Zsh:

```bash
id="$(docker compose ps -q api)"
docker inspect "$id" --format 'Container={{.Id}} ImageID={{.Image}}'
docker compose exec api python -c "import platform; print(platform.machine())"
```

In PowerShell:

```powershell
$id = docker compose ps -q api
docker inspect $id --format 'Container={{.Id}} ImageID={{.Image}}'
docker compose exec api python -c "import platform; print(platform.machine())"
```

Do not use fixed container names or guess IDs. If `id` is empty, inspect `docker compose ps -a` and build logs/output before running inspect.

**What this proves:** the local image has platform metadata, the container runs, and the process prints its architecture. **What it does not prove:** that the image runs on the *other architecture*, has no broken native dependencies, or matches production performance.

### 9.11. Deliberately Test AMD64 or ARM64 (Only When Supported)

First **stop the native lab** to avoid host port contention:

```bash
docker compose down
```

With an AMD64 Engine wanting to test **true native AMD64**:

```bash
docker compose -f compose.yaml -f compose.amd64.yaml config --quiet
docker compose -f compose.yaml -f compose.amd64.yaml up -d --build
docker compose -f compose.yaml -f compose.amd64.yaml ps
```

With an ARM64 Engine wanting to test **true native ARM64**:

```bash
docker compose -f compose.yaml -f compose.arm64.yaml config --quiet
docker compose -f compose.yaml -f compose.arm64.yaml up -d --build
docker compose -f compose.yaml -f compose.arm64.yaml ps
```

Then:

```bash
curl -i http://127.0.0.1:18080/arch
```

**Optional cross-architecture test:** only if the builder has the matching target and the runtime has emulation should an ARM64 Engine user test `compose.amd64.yaml`, or an AMD64 Engine user test `compose.arm64.yaml`. When QEMU/binfmt is missing or an image lacks support, the command may fail; that is a diagnostic finding, **not a reason to enable `privileged` on a shared environment**.

Note that `docker compose -f...` also affects `logs`, `ps`, and `down`. When using overrides, pass the same `-f` pair to avoid mismatching the running configuration.

### 9.12. Clean Up the Exact Stack

After using an override:

```bash
docker compose -f compose.yaml -f compose.amd64.yaml down
```

Or if using the ARM64 override:

```bash
docker compose -f compose.yaml -f compose.arm64.yaml down
```

If running only the base:

```bash
docker compose down
```

The lab creates no named volumes. There is no need to run `docker system prune` or delete other projects' images to "fix platforms." If removing demo images, verify the **exact tag/ID** in `docker images` and follow policies against deleting needed caches.

**Do not run `docker compose down -v` to resolve `exec format error`.** The lab has no persistent volumes, yet in real stacks `-v` can wipe named volumes holding PostgreSQL/Redis. CPU architecture errors must be fixed at the image, executable, builder, or runtime layer; there is no need to delete persistent data.

## 10. From Native Lab to Publishing Multi-Platform Images

### 10.1. Builder and Registry Must Be Ready

To publish an image carrying both AMD64 and ARM64, you need:

1. A registry/repository where you have **push** permissions.
2. A Dockerfile that does not copy wrong-architecture binaries.
3. A Buildx builder supporting the actual target platforms.
4. `RUN`/build dependencies capable of executing or cross-compiling appropriately.
5. Securely managed registry permissions and tokens, never hard-coded in the Dockerfile.
6. CI/tests able to verify both variants after publishing.

Do not use your organization's real registry or production tags as a testbed without authorization.

### 10.2. Example `buildx build --platform` with Two Targets

Using the exact lab `Dockerfile`/`app.py` once you have a test registry:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/training/compose-platform-api:1.0 \
  --push .
```

This is a **sample command**; `registry.example.invalid` must be replaced with a real registry you have write permission for. `--push` uploads the image to the registry; do not execute without approval or unreviewed source.

Because the lab Dockerfile has no `RUN`, cross-platform building may simply unpack/copy layers per target. Still, the builder must support exporting multi-platform artifacts and pulling the right base images; this **does not confirm** runtime emulation or native app extensions work.

### 10.3. Inspect Manifests After Pushing

```bash
docker buildx imagetools inspect \
  registry.example.invalid/training/compose-platform-api:1.0
```

After replacing the placeholder with the published image, you should see both:

```text
Platform: linux/amd64
Platform: linux/arm64
```

Additional `unknown/unknown` attestation manifests may appear; do not count them as CPU variants. If only one architecture appears, **do not** announce the release as multi-arch.

### 10.4. Compose Consuming a Published Multi-Platform Image

A conceptual production model:

```yaml
services:
  api:
    image: registry.example.invalid/team/api@sha256:<MULTIARCH_INDEX_DIGEST>
    # Leave platform unset if you want Engine to pick the native variant automatically.
    restart: unless-stopped
```

This is a conceptual template with an **invalid placeholder** for the digest. In real usage, substitute the index digest from the registry and follow image scan/provenance and deployment policies.

When a fleet contains both AMD64 and ARM64, the same image index digest lets each Engine pick its variant; **you do not need two separate service names just to split CPU architectures**. Networking, database schemas, volumes, secrets, and healthchecks still need normal design and verification.

### 10.5. Why Avoid Unnecessarily Pinning Dockerfile `FROM --platform=linux/amd64`?

```dockerfile
# Anti-pattern for a multi-arch image needing native runtime:
FROM --platform=linux/amd64 python:3.12-alpine
```

If `FROM` is hard-pinned to AMD64, the resulting image can end up containing AMD64 layers/binaries even when the pipeline targets ARM64. Docker build checks may warn about constant platform pinning.

For typical multi-arch Python apps, keep:

```dockerfile
FROM python:3.12-alpine
```

so BuildKit picks the base matching the target platform. **Exception:** multi-stage cross-compilation commonly pins the **builder stage** to `$BUILDPLATFORM`, not the final runtime stage to AMD64.

## 11. Proper Cross-Compilation with `BUILDPLATFORM` and `TARGETARCH`

### 11.1. Build Args Automatically Provided by BuildKit

In Dockerfiles, BuildKit exposes automatic build args such as:

- `BUILDPLATFORM`, `BUILDOS`, `BUILDARCH`: where the build tool runs.
- `TARGETPLATFORM`, `TARGETOS`, `TARGETARCH`, `TARGETVARIANT`: the requested target image platform.

They exist in **global scope**, though to use them inside a stage's `RUN`, declare `ARG` within that stage.

### 11.2. Multi-Stage Go Cross-Compile Example (Not the Python Lab)

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/app .

FROM alpine:3.21
COPY --from=build /out/app /usr/local/bin/app
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/app"]
```

This snippet **assumes** the repository holds valid `go.mod` and `main.go`; it illustrates a pattern, not the runnable Python lab in Section 9.

- The `--platform=$BUILDPLATFORM` builder stage runs the compiler **natively** on the builder node, avoiding emulation during compilation.
- `TARGETOS`/`TARGETARCH` emit a binary for the desired target.
- The final stage leaves platform unpinned so BuildKit picks the target's Alpine base; the binary is copied in accordingly.
- `CGO_ENABLED=0` simplifies native linking; if CGO/C libraries are needed, a target toolchain and ABI checks are required.
- Do not assume every language supports cross-compilation as smoothly as Go does here.

### 11.3. Very Common Error with `FROM --platform=$BUILDPLATFORM`

If the final stage also pins `--platform=$BUILDPLATFORM` while copying a binary of another target architecture, the image config/OS packages and binary can **mismatch**.

Be sure to inspect all of these:

- Architecture running the compiler.
- Architecture of the generated binary.
- Architecture of the final base image.
- Architecture of native libraries/dynamic loader.
- OCI manifest metadata of the published artifact.

**Build success** is insufficient if those dimensions do not align.

## 12. Platform Differences Across Multi-Service Stacks and Dependencies

A Compose stack is not just an API. When selecting amd64/arm64, inspect **every service in the business flow**.

For instance, check manifests of dependency images for **the exact tag** used in your project (read-only registry command):

```bash
docker buildx imagetools inspect postgres:17-alpine
docker buildx imagetools inspect redis:7.4-alpine
```

Results depend on the tag and check time; do not assume all PostgreSQL/Redis tags share identical variant lists.

| Service/stage | Example issue | How to evaluate |
|---|---|---|
| Self-built API image | Binary copied from AMD64 machine into ARM64 | Build per-target, inspect binary, test /ready |
| PostgreSQL/Redis | Tag/image/plugin lacks variant or native extension | Inspect **exact tag** manifest, test DB version/schema/volume |
| Worker | Native module/codec/ML dependency differs by architecture | Build matrix and test queue/ack/retry |
| Reverse proxy | Dynamic plugin/module mismatches CPU | Verify image and module compatibility |
| Database migration job | CLI DB driver ships only AMD64 wheel | Test running migrations on both platforms |
| Integration test container | Test runner image lacks ARM64 | Pick multi-arch runner or native CI matrix |
| Telemetry sidecar | Exporter image missing an architecture | Verify manifests, ports, health |
| Dev tool (mailcatcher/DB GUI) | Third-party image supports AMD64 only | Put in separate profile or find ARM64 alternative |
| Persistent data volumes | Data files/version/collation, host filesystem differences | Backup/restore/version compatibility; do not copy raw PGDATA blindly |
| Secrets/mounts/UID | Docker Desktop bind mounts differ from Linux server | Check paths, permissions, and user namespaces separately |

**Core insight:** adding `platform: linux/amd64` to the API **does not automatically switch** PostgreSQL, Redis, or workers to AMD64; each service resolves its platform individually. A dependency container may lack an ARM64 variant even if the API has one.

### 12.1. Do Not Blame Architecture for Every Compose Error

These failures typically belong to other layers:

- `port is already allocated`: host port conflict, unrelated to CPU arch.
- `Permission denied` on bind mount: UID/GID/ACL/file sharing.
- `database system is starting up`: readiness/startup dependency.
- `no space left on device`: disk or inode exhaustion.
- `healthcheck failed`: probe has wrong port/binary/dependency or app is not ready.
- Docker Desktop file-sharing path differs from Linux Engine: host/VM difference, not instruction set.

Diagnose from evidence rather than blaming ARM64 for every Apple Silicon issue.

## 13. Release and CI Test Matrix for Multi-Platform Images

### 13.1. Quality Gates to Pass

A release claiming support for `linux/amd64` and `linux/arm64` should have separate results for each architecture:

| Step | amd64 | arm64 | Passing condition |
|---|---|---|---|
| Base image manifest | Yes | Yes | Manifest/digest supports target |
| Target build | Yes | Yes | No compiler/native dependency errors |
| Image metadata | amd64 | arm64 | Correct `Os/Architecture` |
| Runtime smoke test | Yes | Yes | Binary starts; HTTP readiness and business logic pass |
| Compose stack test | Yes | Yes | API + DB/cache/worker connect properly |
| Native extension test | Yes | Yes | No ELF/libc/ABI errors |
| Security scan/SBOM | Yes | Yes | Per variant policy |
| Load/latency test if needed | Native representative | Native representative | Meets SLO; never use QEMU as baseline |
| Release manifest | Index | Index | Tag/digest points to proper OCI index |

### 13.2. Example Pipeline Flow

```mermaid
flowchart TD
    Git["Reviewed commit/tag"]
    BuildA["Native AMD64 builder<br/>or cross-compile"]
    BuildB["Native ARM64 builder<br/>or cross-compile"]
    TestA["AMD64 runtime tests"]
    TestB["ARM64 runtime tests"]
    Index["Publish multi-platform index"]
    Inspect["imagetools inspect<br/>amd64 + arm64"]
    Scan["Scan/SBOM/provenance<br/>both variants"]
    Deploy["Deploy by index digest<br/>native selection"]
    Git --> BuildA --> TestA --> Index
    Git --> BuildB --> TestB --> Index
    Index --> Inspect --> Scan --> Deploy
```

You can use multi-platform buildx in one invocation or two builders creating artifacts followed by index assembly. Regardless of pipeline structure, maintain **consistent source revision/configuration**, never mixing an older AMD64 build with a newer ARM64 build.

### 13.3. Testing Multiple Architectures Differs from Running Two Platforms in One Local Compose Project

Local Compose normally manages containers on **a single Docker Engine**. If the Engine is AMD64, a service set to ARM64 may run under emulation, which does not prove testing on a real ARM64 host.

For native coverage:

1. Run the same repository/tag/digest on an AMD64 runner/Engine.
2. Run the same repository/tag/digest on an ARM64 runner/Engine.
3. Run `docker compose config --quiet`, `up --wait`, healthchecks, and smoke/integration tests.
4. Record Server OS/Arch, image digest, runtime logs, and exit codes.
5. Combine both jobs into the release gate.

Do not try running `docker compose up --scale api=2` thinking two replicas automatically spread across an AMD64 host and an ARM64 host: local Docker Compose is **not** a multi-host orchestrator.

## 14. Troubleshooting: From Error to Evidence

| Symptom | First hypothesis | Check and remediation |
|---|---|---|
| `no matching manifest for linux/arm64` | Tag lacks ARM64 variant | `buildx imagetools inspect` exact tag/digest; pick multi-arch or build ARM64 |
| `no matching manifest for linux/amd64` | ARM64-only tag | Inspect registry and requested platform |
| `exec format error` immediately on start | Binary/script interpreter wrong arch/format | Inspect image `.Architecture`, `file` on binary, shebang, and Dockerfile COPY |
| Image metadata ARM64 yet binary AMD64 | Copied host artifact or wrong build stage | Exclude host artifacts from context; compile per TARGETARCH |
| `standard_init_linux.go ... exec format error` | Runtime cannot execute entrypoint | Check image manifest, executable, QEMU support |
| `Illegal instruction` | CPU lacks required extension/flag | Inspect binary/compiler flags, CPU features, and run native tests |
| `no such file or directory` though executable exists | Missing dynamic linker or bad shebang | `file`/`readelf -l`, glibc vs musl base |
| Python package lacks wheel | Missing arch/Python ABI/libc distribution | Pick supported version/package or build from source per-target |
| Node addon reports invalid ELF header | `node_modules` built for another CPU/libc | Exclude host modules; install inside target build |
| Buildx multi-arch fails output store | Builder/Engine store cannot save local OCI index | Use `--push` to registry or multi-arch-capable store |
| Buildx build finishes yet `docker images` lacks tag | `docker-container` builder only cached, did not export | Use `--load` for single arch or `--push` |
| Cross build `RUN` hangs/slow | QEMU emulation especially during compilation | Native nodes or cross-compile |
| ARM64 image runs yet very slow on AMD64 | Running via emulation | Switch to native variant or measure on target host |
| ARM Mac CLI yet AMD64 Engine image | Pointing to remote AMD64 context | `docker context show` + `docker version`; do not guess from Mac CPU |
| `docker compose config` passes yet container errors | Config validation does not execute binaries | Run/inspect/healthcheck on target platform |
| `platform` and `build.platforms` conflict | Runtime target missing from build list | Update list to include requested platform |
| `platform: linux/amd64` still fails on ARM | No emulation or unsupported runtime | Check builder/runtime; use proper ARM64 variant |
| A sidecar lacks ARM64 | Audited only the API | Audit manifests across all services; choose alternative |
| Windows Docker Desktop running Windows containers | OS mismatch with `linux/arm64` | Select proper Linux-container Engine, not just arch |
| Same CI tag regresses only on ARM | Different native libraries, config drift, mismatched variants | Pin index digest, test each variant, inspect build provenance |
| `docker image inspect` shows only one arch | Local image store holds one selected variant | Check registry `imagetools inspect` and Engine store |
| Data missing after changing image/platform | Project/volume changed or DB version/permissions differ | Check mounts/backups/schemas; do not delete volumes |
| API healthcheck fails yet process runs | Not strictly architecture | Logs, readiness, dependencies, config/environment |
| Foreign arch forced on production host | Emulation causes latency/risk | Policy enforcing verified native images in prod |

### 14.1. Low-Impact Diagnostic Commands

```bash
docker context show
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker compose version
docker compose config --quiet
docker compose config --images
docker buildx inspect --bootstrap
docker buildx imagetools inspect python:3.12-alpine
docker compose ps -a
docker compose logs --tail=100 api
```

These are primarily observational commands. Without permission to alter a stack, **do not** run `docker compose down -v`, `prune`, install privileged binfmt, or rebuild production images just to gather extra logs.

### 14.2. Flowchart for Handling a Non-Running Image

```mermaid
flowchart TD
    Fail["Image/container fails to run"]
    Engine["Engine OS/Arch and context?"]
    Manifest{"Registry has right<br/>platform variant?"}
    Missing["Pick multi-arch tag<br/>or build/publish target"]
    Image{"Image metadata<br/>matches target?"}
    Build["Check --platform,<br/>build.platforms, store"]
    Binary{"Entrypoint/binary valid<br/>ELF/ABI/libc?"}
    Compile["Check COPY, wheels,<br/>cross-compile, dynamic loader"]
    Emu{"Requested platform<br/>native to Engine?"}
    Emulator["If foreign:<br/>QEMU/binfmt + policy"]
    Test["Run smoke + health<br/>on each architecture"]
    Fail --> Engine --> Manifest
    Manifest -->|"No"| Missing
    Manifest -->|"Yes"| Image
    Image -->|"No"| Build
    Image -->|"Yes"| Binary
    Binary -->|"No"| Compile
    Binary -->|"Yes"| Emu
    Emu -->|"No"| Emulator --> Test
    Emu -->|"Yes"| Test
```

Progress from manifest to image metadata, binary, and runtime emulation; do not jump straight to "increase memory" or "install QEMU" before knowing which layer failed.

## 15. Common Misconceptions

### 15.1. "Just Adding `platform: linux/amd64` Solves It"

**False in many cases.** It forces Docker to request an AMD64 variant and may require emulation on an ARM64 host. It does not fix missing base images, libc differences, native dependencies, security, or performance.

**Proper approach:** prefer building/pulling a native ARM64 image when the target architecture is ARM64; force AMD64 only when foreign-arch operation is acceptable.

### 15.2. "Same Image Tag Means Same Binaries"

**No.** An OCI image index can point to multiple image manifests with different layers and binaries. A multi-arch release must verify that variants come from **the exact same source/version**.

### 15.3. "Buildx Build Succeeding Means Compose Will Run"

**No.** Build output may sit only in the BuildKit cache or on a registry; Compose still needs to pull/load the image. Moreover, running foreign binaries needs runtime support; application tests prove functionality.

### 15.4. "ARM64 Host CPU Means Compose Definitely Runs ARM64"

**Not always.** The Docker CLI may target an AMD64 Engine via remote context; or the service specifies `platform: linux/amd64`; or `DOCKER_DEFAULT_PLATFORM` is set. Read the actual Engine, image, and service model.

### 15.5. "Alpine and Debian on `linux/amd64` Share Native Wheels"

**Not guaranteed.** libc/ABI differ; distinguish musl vs glibc, Python ABIs, and compatible package wheels.

### 15.6. "QEMU Benchmarks ARM64 Performance on AMD64"

**No.** QEMU emulates the instruction set with overhead and does not represent a native ARM64 CPU. Use real ARM64 runners to evaluate production performance and resource requirements.

### 15.7. "Compose `build.platforms` Spawns Two Test Replicas"

**No.** Build platforms define artifact outputs; each service container has a single runtime requested platform. CI must run tests on each appropriate Engine/architecture.

### 15.8. "Deleting Volumes and Rebuilding Fixes `exec format error`"

**No.** Volumes store persistent data and do not control executable ABI. Deleting volumes can wipe DBs, Redis, and uploads without fixing a wrong-architecture image.

## 16. Checklist Before Selecting or Building Images

1. **Verify Docker context and Engine OS/Arch**, not just the laptop's architecture.
2. **Verify the Engine runs Linux containers** when target images are `linux/...`.
3. **List every service/dependency** needed on AMD64 and ARM64.
4. **Inspect the OCI manifest of the exact tag/digest** using `buildx imagetools inspect`.
5. **Distinguish tag/index digests from platform-specific manifest digests**.
6. **Prefer true multi-platform images** over forcing a foreign arch.
7. **Leave service `platform` unset unless needed**, letting Engine pick the native variant.
8. **If setting `platform`, ensure the target is accurate and runtime-supported**.
9. **If setting `build.platforms`, ensure the list includes `services.platform`**.
10. **Know your builder driver/nodes/Platforms** via `buildx inspect --bootstrap`.
11. **Do not assume QEMU is available or delivers native speed**.
12. **Do not register binfmt/privileged on shared hosts without approval**.
13. **Never copy host `node_modules`/venv/native artifacts into the target image**.
14. **Cross-compile using `TARGETOS`/`TARGETARCH`**, rather than just renaming tags.
15. **Inspect dynamic linkers, libc/ABI, and CPU extensions** when binaries fail to start.
16. **Use `--push`/`--load` appropriately for your builder and image store**; do not confuse build cache with deployed images.
17. **Run runtime healthchecks and smoke tests for both AMD64 and ARM64**.
18. **Inspect all database/worker/sidecar images**, not just the API.
19. **Benchmark performance on representative native hosts**, not via emulation.
20. **Pin image index digests and track provenance/SBOM/CVEs** per release policy.
21. **Keep environments, secrets, volumes, and schemas compatible**; do not treat arch switches as data migrations.
22. **Avoid arbitrary `down -v` and pruning** when fixing CPU architecture errors.
23. **Record Engine, builder, tag/digest, platform, and test outputs** when filing incidents.
24. **Have a rollback plan** if ARM64 variants aren't ready, avoiding unintended QEMU in production.

## 17. Self-Assessment Exercises

### Question 1 — Does `amd64` Differ from `x86_64`?

Docker Compose requests `linux/amd64` while a Linux machine prints `uname -m = x86_64`. Is there a conflict?

**Answer:** No. `amd64` is the OCI/Docker architecture name, while `x86_64` is the common Linux alias for the same 64-bit x86 CPU family.

### Question 2 — Are `arm64` and `arm/v7` the Same?

An image supports `linux/arm/v7` yet lacks `linux/arm64`. Will it definitely run natively on ARM64 userland?

**Answer:** No. `arm/v7` is 32-bit ARM; 32-bit execution support depends on the OS/runtime and does not replace an ARM64 variant.

### Question 3 — ARM Client, AMD64 Server

Your Mac is `darwin/arm64` yet `docker version` reports Server `linux/amd64` due to a remote context. Without setting `platform`, which image variant does Compose choose on the remote Engine?

**Answer:** Typically `linux/amd64` matching the Engine/runtime, not the Mac laptop.

### Question 4 — Image Tag Lacks an ARM64 Variant

`docker compose up` on an ARM64 Engine reports `no matching manifest for linux/arm64`. Preferred option?

**Answer:** Inspect the registry manifest of the exact tag; switch to a tag providing ARM64 or build/publish ARM64. Do not unconditionally force AMD64.

### Question 5 — `platform` Changes Runtime Choice, Not Binary "Translation"

On an ARM64 host, Compose sets `platform: linux/amd64`. Does the container automatically convert an AMD64 executable into ARM64?

**Answer:** No. If it runs, it relies on emulation/runtime support; the executable remains AMD64.

### Question 6 — `build.platforms` and `platform` Mismatch

`platform: linux/amd64` yet `build.platforms: [linux/arm64]`. Is this valid?

**Answer:** No. The Compose Build Specification requires build targets to include the service's runtime platform; fix the configuration for consistency.

### Question 7 — Two Platforms in `build` Means Two Containers?

`build.platforms` lists AMD64 and ARM64, and the service has no `scale`. Does `docker compose up` create two containers, one per CPU arch?

**Answer:** No. Build platforms define image outputs, not replica counts or multi-architecture scheduling.

### Question 8 — Local `image inspect` Shows Only AMD64

`docker image inspect python:3.12-alpine` prints `amd64`. Can you conclude the registry lacks an ARM64 image for this tag?

**Answer:** No. The local image store may hold only the pulled variant. Use `docker buildx imagetools inspect` to view manifests/indexes on the registry.

### Question 9 — Multi-Arch Index Digest vs Leaf Digest

Tag `api:1.0` points to a two-platform OCI index. If you pin the AMD64 manifest digest instead of the index, will an ARM64 runtime still pull the ARM64 image?

**Answer:** No. A leaf AMD64 digest identifies one specific variant. Pin the index digest to keep an immutable release while letting Engines pick matching native variants.

### Question 10 — `docker-container` Buildx Driver Does Not Auto-Load

You run `docker buildx build --platform linux/amd64,linux/arm64 -t app:1.0 .`, yet Docker Engine does not show the tag. Likely cause?

**Answer:** With the `docker-container` driver, outputs may reside only in the build cache. Use `--push` to export an index to a registry; `--load` is generally for single-platform on classic stores.

### Question 11 — Does QEMU Improve Performance?

An AMD64 API under QEMU on an ARM Mac runs slower than native. Can those numbers serve as an ARM64 production benchmark?

**Answer:** No. Emulation adds overhead; measure a native ARM64 variant on a representative host.

### Question 12 — `exec format error` Despite Valid ARM64 Metadata

Image inspect reports `arm64`, yet the entrypoint binary is still `x86_64` from being copied off the host. Can this happen?

**Answer:** Yes. Image metadata does not inspect every executable file inside. Check COPY/build stages, inspect binaries via `file`/`readelf`, and rebuild properly for the target.

### Question 13 — Python Wheels Across Platforms

A Python API runs on Debian AMD64 yet fails to import a native module on Alpine ARM64. Will changing `platform` alone definitely fix it?

**Answer:** No. Verify wheels against Python ABI, arch, musl/glibc, base image, and native dependency compatibility.

### Question 14 — `Illegal instruction` vs `exec format error`

A `linux/amd64` binary runs on an older AMD64 CPU yet exits with `Illegal instruction`. Is it definitely an ARM64/AMD64 mismatch?

**Answer:** No. The binary may have been compiled using a newer x86-64 ISA extension absent on that CPU.

### Question 15 — Compose Config Passes, App Fails

`docker compose config --quiet` passes on an ARM machine yet the API exits with `exec format error`. Is this contradictory?

**Answer:** No. Compose config validates the model; it does not execute binaries or guarantee emulation, native packages, and valid executables.

### Question 16 — Builder Supports arm64 Yet Runtime Does Not

Buildx advertises ARM64 and successfully outputs an ARM64 image on an AMD64 builder. Does that mean `docker compose up` for ARM64 on the AMD64 Engine will definitely succeed?

**Answer:** No. Running a foreign-arch image still requires runtime/QEMU or a matching native host; build capability does not equal run capability.

### Question 17 — Distinguishing Windows/Linux and CPU

Windows Docker Desktop is in Windows containers mode, and an image only has `linux/amd64`. Does adding `platform: linux/amd64` switch the Engine to Linux?

**Answer:** No. Platform OS and Engine mode must match; select the proper Linux-container Engine per Docker Desktop documentation.

### Question 18 — Why Inspect Sidecars?

The API is built multi-arch, yet ARM64 CI still fails to start the stack because an exporter image is AMD64-only. Lesson learned?

**Answer:** Compatibility applies to the **entire Compose stack**, not just the API. Audit manifests for DB, Redis, workers, migrations, and telemetry sidecars.

### Question 19 — Pinning Base AMD64 in Dockerfile

You write `FROM --platform=linux/amd64 python:3.12-alpine`, then build for target ARM64. Is this a good pattern for a multi-arch final runtime stage?

**Answer:** No. Leave the base stage aligned with target; when cross-compiling, pin only the build/compiler stage to `$BUILDPLATFORM` and pick a target-matching final runtime base.

### Question 20 — Should Volumes Be Deleted When Changing Architecture?

An app reports `exec format error` after changing `platform`. A teammate suggests `docker compose down -v` to reset. Should you?

**Answer:** No. Named volumes hold state that could be lost; executable architecture errors must be solved at the image/builder/runtime layer, not by deleting data.

---

## References

- [Docker Docs — Multi-platform builds: OCI index, emulation, native nodes, cross-compilation](https://docs.docker.com/build/building/multi-platform/)
- [Docker Docs — Build variables: BUILDPLATFORM, TARGETOS, TARGETARCH](https://docs.docker.com/build/building/variables/)
- [Docker Docs — Compose Container Specification: platform](https://docs.docker.com/reference/compose-file/container-spec/#platform)
- [Docker Docs — Compose Build Specification: build.platforms and consistency](https://docs.docker.com/reference/compose-file/build/#platforms)
- [Docker Docs — docker buildx build: --platform, --push, and outputs](https://docs.docker.com/reference/cli/docker/buildx/build/)
- [Docker Docs — docker buildx inspect and supported platforms](https://docs.docker.com/reference/cli/docker/buildx/inspect/)
- [Docker Docs — docker buildx imagetools inspect: registry manifests](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/)
- [Docker Docs — docker image inspect and --platform (API 1.49+)](https://docs.docker.com/reference/cli/docker/image/inspect/)
- [Docker Docs — docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Docker version, Client and Server OS/Arch](https://docs.docker.com/reference/cli/docker/version/)
- [Docker Docs — Docker Desktop settings: Rosetta/x86 emulation on Apple Silicon](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Docs — Image stores: classic vs containerd and multi-platform](https://docs.docker.com/build/building/multi-platform/#prerequisites)
- [OCI Image Specification — image index and platform](https://github.com/opencontainers/image-spec/blob/main/image-index.md)

**Remember:** `linux/amd64` and `linux/arm64` describe **different executable architectures**; `x86_64`/`aarch64` are corresponding common aliases. In Docker Compose, `services.platform` requests the **container runtime** architecture, whereas `build.platforms` selects the **build output** architectures. Check **Docker Engine Server OS/Arch**, builder, manifests/index, and actual binaries before setting `platform`. Prefer multi-platform images with **native variants**; use Buildx/emulation/multiple native nodes or controlled cross-compilation to publish both AMD64 and ARM64, then test each architecture separately. Never mistake build success for runtime success, and never delete volumes just to fix `exec format error`.
