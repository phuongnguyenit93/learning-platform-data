# Testing on Target Platforms Rather Than Relying Only on Build Results

A pipeline can report `docker buildx build --platform linux/amd64,linux/arm64` succeeded, the registry holds every manifest, and the image still **fails to run** on a real ARM64 machine. The reason may be a binary compiled for the wrong architecture, missing native libraries, an unsupported CPU instruction, missing CA certificates, or an app that fails only when talking to a real database and filesystem. **A successful build proves the builder produced an artifact; testing on the target platform provides evidence of behavior when that artifact actually executes.**

This lesson belongs to the **Multi-Platform Builds** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. Per-platform testing ties directly into Docker Engine, images/layers, Dockerfiles, BuildKit/Buildx, containers, networks, volumes, and Compose; it also helps catch errors before release, control resource usage, and verify supply chain security. The lesson focuses on **designing test matrices, selecting execution environments, verifying exact artifacts, and enforcing release gates**.

## 1. Why Is a Successful Multi-Platform Build Not Enough?

Suppose CI runs on a Linux AMD64 host:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/api:1.0 .
```

This command illustrates building and pushing multiple platforms; registry and push permissions must be configured beforehand. If the command succeeds, we know the builder can export those images to the registry. However, that **does not automatically prove**:

- The binary invoked by `ENTRYPOINT` or `CMD` has the right format and architecture.
- The runtime image contains the required ELF loader, shared libraries, CA certificates, and system data.
- A service starts up, listens on the right port, and serves requests.
- The program is compatible with actual CPUs, including instruction set extensions beyond the generic architecture level.
- DNS, TLS, database drivers, filesystem mounts, and user permissions work in the deployment environment.
- The application meets latency and memory requirements on each host type.
- The tested artifact is the **exact artifact** deployed later.

### Four distinct levels of evidence

| Level | Evidence | What Remains Unproven |
| --- | --- | --- |
| **Build** | Buildx builds the image without errors | Container starts and application works |
| **Manifest** | OCI index/manifest lists the declared platforms | Binaries/libraries inside are truly compatible |
| **Smoke test** | Container starts and passes basic checks | Integration with dependencies, performance, full regression |
| **Target-platform tests** | Workload passes tests on target hardware/OS/kernel and config | Does not prove every environment or future point in time is bug-free |

The goal is not always testing *every* imaginable combination, but defining **the committed supported platforms** and gathering commensurate evidence for each.

## 2. Identifying the Exact "Target Platform"

A Docker/OCI image platform has the form:

```text
os/architecture[/variant]
```

Examples:

```text
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

However, the **real deployment platform** typically also encompasses kernel, native libraries, CPU features, container runtime mechanisms, filesystems, and hardware:

| Layer | Values to Record | Risk Examples |
| --- | --- | --- |
| Image/Engine OS | Linux or Windows, compatible version | Linux binary cannot run directly in a Windows container |
| CPU architecture | `amd64`, `arm64`, `arm` | `exec format error` |
| Architecture variant | `arm/v6`, `arm/v7` when applicable | ARMv7 binary fails to run on ARMv6 |
| CPU instruction level | AVX/AVX2, ARM CPU features where relevant | `Illegal instruction` despite matching `amd64` |
| ABI/libc | glibc, musl, shared libraries, dynamic loader | `no such file or directory` even though binary exists |
| Host kernel / runtime | Kernel, capabilities, seccomp, cgroups | Syscall or permission errors appearing only at runtime |
| Connectivity and data | DNS, TLS, mounts, databases, timezones | Integration failures even after program starts |
| Operational policies | UID/GID, read-only filesystem, CPU/RAM limits | OOM, unable to write files, or startup failures |

**The same `linux/amd64` string does not mean two hosts are identical.** An older x86-64 machine and a newer one may differ in CPU ISA; two clusters using different seccomp profiles or filesystems may surface different failures.

### Native, emulation, and cross-compilation are three separate concepts

- **Native execution:** image/binary runs directly on a compatible CPU of the target host.
- **Emulation:** runtime uses QEMU/binfmt or another mechanism to execute cross-architecture binaries; helpful when target hardware is absent, but has limits.
- **Cross-compilation:** compiler runs on one architecture and **produces a binary** for another. Building the binary cleanly does not mean it has been executed.

```mermaid
flowchart LR
    SOURCE["Same source"] --> BUILD["BuildKit / Buildx"]
    BUILD --> A["linux/amd64 image"]
    BUILD --> B["linux/arm64 image"]
    A --> TESTA["Native testing on AMD64"]
    B --> TESTB["Native testing on ARM64"]
    TESTA --> GATE{"Tests and policy pass?"}
    TESTB --> GATE
    GATE -->|Yes| RELEASE["Publish approved artifact"]
    GATE -->|No| FIX["Investigate and fix"]
    FIX --> BUILD
```

If no native ARM64 runner exists yet, you can run ARM64 smoke tests under emulation for **early risk reduction**, yet explicitly mark results as *emulated* and never label them as target-hardware tests.

## 3. Designing a Test Matrix Matching Support Commitments

An API project running on x86-64 machines, ARM64 cloud instances, and ARMv7 devices might have this matrix:

| Platform | Test Environment | Minimum Scope | Additional Tests |
| --- | --- | --- | --- |
| `linux/amd64` | Native Linux AMD64 runner | Startup, HTTP, TLS, database, shutdown | Load, older CPU ISA, resource limits |
| `linux/arm64` | Native Linux ARM64 runner | Startup, HTTP, TLS, database, shutdown | Native libraries, benchmarks, OOM |
| `linux/arm/v7` | ARMv7 device or matching test farm | Startup, filesystem, network, health | Variant/toolchain, tight memory and storage |
| `windows/amd64` if required | Windows runner with matching base/kernel | Startup and Windows integration | Isolation mode, `os.version`, filesystem/paths |

Do not add `windows/amd64` to your support commitments just because Go/Rust or Docker can build for Windows. Windows containers require compatible images, Dockerfiles, and runtimes; many shell/mount/Linux-only steps cannot be used verbatim.

### Layered test suites

1. **Static/artifact validation:** valid index/manifests, OS/architecture/variant, digests, image config, and dependency inventory.
2. **Startup smoke:** main process launches, does not crash immediately, valid exit code/healthcheck.
3. **Functional:** API or CLI returns right results for sample inputs on each platform.
4. **Integration:** DNS, TLS, database/cache/message broker, volumes, auth, and service discovery.
5. **Lifecycle/resilience:** stop signals, restarts, timeouts, connection drops, cgroup limits, and recovery.
6. **Performance/resource:** latency, throughput, CPU/RAM, I/O, and startup; measured on target hardware.
7. **Security/supply chain:** vulnerability scans/SBOMs per image variant, signatures/provenance, and policies.
8. **Release validation:** tested image digest matches the digest to be deployed.

Deep checks like load testing can run on a scheduled pipeline or before major releases; **smoke and functional tests on every supported platform** should be the minimum bar for releasing.

## 4. Identifying the Platform of Builder, Image, and Runtime

Before trusting a test result, know **what was tested, and where**.

### Check Engine and builder

```bash
docker context show
docker version
docker info
docker buildx ls
docker buildx inspect --bootstrap
```

A Docker CLI on a laptop may be talking to a remote Engine. Thus the terminal or laptop's architecture is not necessarily the architecture of the machine running containers.

If the Engine supports it:

```bash
docker version --format \
  'server_os={{.Server.Os}} server_arch={{.Server.Arch}}'
```

`docker buildx ls` may list platforms the builder supports, yet that list **does not confirm the runner is native**. Emulation can allow an AMD64 builder to support building ARM64.

### Check image in local Engine

```bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}}' \
  IMAGE
```

Replace `IMAGE` with an actual tag/digest. Image inspect typically reports the image/platform the Engine holds, not always the full list of multi-architecture manifests on the registry.

### Check registry artifact

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:1.0
```

This tool reads artifact structure from the registry; requires access permissions and a valid reference. Some indexes include attestation descriptors or other metadata with platform `unknown/unknown`; do not count them as runnable application variants.

### Check runtime environment

On Linux machines, observe host CPU via system tools like `uname -m`, `lscpu`, and CI inventory. If a container includes a shell/tools:

```bash
docker run --rm IMAGE uname -m
```

However, `uname` inside a container or under emulation **is insufficient proof of native execution**. You need the host hardware details, runner/Engine configuration, and whether emulation is active. For shell-less distroless or `scratch` images, do not assume the image is broken simply because `uname` is absent.

**Record in test results:** runner ID/CPU model, OS/kernel, Docker context, image digest, selected platform, native/emulated mode, timestamp, and test suite version.

## 5. Errors That Surface Only When Running on the Target Platform

### 5.1. Wrong binary or entrypoint

A Dockerfile may build an ARM64 image from an ARM64 base yet accidentally `COPY` a binary prebuilt for AMD64. The image manifest can still state `linux/arm64`; an ARM64 runtime will hit `exec format error`.

Similarly, a script missing a shebang or containing CRLF can trigger exec errors; inspect **entrypoint format** as well as architecture.

### 5.2. Unsupported CPU instructions

A `linux/amd64` binary compiled with flags requiring AVX2/AVX-512 or too high a Go `GOAMD64` level may run on new CI runners yet fail with `Illegal instruction` on older production hosts. OCI platforms do not encode every CPU feature detail.

Test on **the lowest hardware tier committed to support**, or select a compatible compiler baseline with tested runtime dispatch/fallbacks.

### 5.3. libc, native extensions, and dynamic loaders

Two images both tagged `linux/arm64` yet differing in glibc/musl can differ in loading native dependencies. An error such as:

```text
exec /app/service: no such file or directory
```

when the file actually exists can stem from a missing **ELF interpreter/dynamic loader** or shared library, not necessarily a missing `/app/service` file. Inspect binaries with `file`, `readelf`, and `ldd` in an appropriate debug environment; do not assume those tools exist in distroless/scratch.

### 5.4. DNS, TLS, timezones, and runtime data

Minimal images may lack a CA bundle or timezone data. The application starts, `/healthz` returns `200`, yet fails only when making outbound HTTPS calls or running local-timezone logic.

Therefore **smoke checks are only the first gate**; integration tests in near-production environments are essential.

### 5.5. CPU, memory, filesystem, and kernel

A workload may perform well on AMD64 yet use more memory on ARM64; an ARMv7 device may have tight RAM or a different filesystem from cloud hosts. Differences in syscalls, seccomp, cgroups, file permissions, and mount flags can also cause platform-specific failures.

Never infer CPU/RAM limits from image size or architecture. Measure and test under the actual resource limits the service will use.

## 6. Hands-On: One Go App, Two Images, and Native Testing

This lab uses the Go standard library to minimize external dependencies. The Dockerfile cross-compiles on the build platform, producing Linux images for one or more architectures. The exercise checks **smoke commands and an HTTP endpoint**; running on native hardware of each platform is the full completion criterion.

**Prerequisites:** Docker Engine or Docker Desktop supporting Linux containers, Docker CLI with Buildx, access to pull `golang:1.24-alpine`, and permission to create images/containers. Create a dedicated practice directory named `target-test-lab/`. Image and container names in the lab are for test environments only.

### 6.1. Create the files

Structure:

```text
target-test-lab/
├── Dockerfile
├── go.mod
├── main.go
└── marker.txt
```

Contents of `go.mod`:

```go
module example.com/target-test-lab

go 1.24
```

Contents of `marker.txt`:

```text
runtime-artifact-v1
```

Contents of `main.go`:

```go
package main

import (
    "encoding/json"
    "fmt"
    "log"
    "net/http"
    "os"
    "runtime"
    "strings"
    "time"
)

func smoke() {
    expected := os.Getenv("EXPECTED_ARCH")
    if expected == "" || runtime.GOOS != "linux" || runtime.GOARCH != expected {
        log.Fatalf(
            "FAIL os=%s arch=%s expected_arch=%q",
            runtime.GOOS, runtime.GOARCH, expected,
        )
    }

    data, err := os.ReadFile("/app/marker.txt")
    if err != nil {
        log.Fatalf("FAIL reading marker: %v", err)
    }
    if strings.TrimSpace(string(data)) != "runtime-artifact-v1" {
        log.Fatalf("FAIL wrong artifact marker: %q", string(data))
    }

    fmt.Printf(
        "PASS os=%s arch=%s marker=%s\n",
        runtime.GOOS, runtime.GOARCH, strings.TrimSpace(string(data)),
    )
}

func main() {
    if len(os.Args) > 1 && os.Args[1] == "smoke" {
        smoke()
        return
    }

    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        w.Header().Set("Content-Type", "application/json")
        _ = json.NewEncoder(w).Encode(map[string]string{
            "status": "ok",
            "os": runtime.GOOS,
            "arch": runtime.GOARCH,
        })
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }
    log.Printf("listening on :8080 os=%s arch=%s", runtime.GOOS, runtime.GOARCH)
    log.Fatal(srv.ListenAndServe())
}
```

The program has two modes:

- `smoke`: verifies the injected target OS/architecture and reads an actual file inside the image; exits non-zero on failure.
- Default: opens HTTP listener `:8080`, serving `/healthz` to test internal networking/port binding.

`runtime.GOARCH` verifies the architecture of **the running binary**, yet **does not prove the host CPU is native**: under emulation an ARM64 binary still returns `arm64`. That is why combining runner hardware inventory is required.

### 6.2. Create the cross-compilation Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24-alpine AS build
WORKDIR /src

COPY go.mod main.go ./

ARG TARGETOS
ARG TARGETARCH

RUN CGO_ENABLED=0 GOOS="$TARGETOS" GOARCH="$TARGETARCH" \
    go build -trimpath -o /out/target-test .

FROM scratch AS runtime
WORKDIR /app

COPY --from=build /out/target-test /target-test
COPY marker.txt /app/marker.txt

USER 65532:65532
EXPOSE 8080
ENTRYPOINT ["/target-test"]
```

- The `build` stage runs the compiler on `BUILDPLATFORM`; `TARGETOS`/`TARGETARCH` are targets supplied by BuildKit and declared in the stage for `RUN`.
- The `runtime` stage picks the default target platform and uses `scratch`, including only the binary and marker file.
- Because the example uses only the Go standard library, `CGO_ENABLED=0` avoids target dynamic libc dependencies in this illustration.
- `scratch` **has no shell, `curl`, package manager, or CA bundle** by default. This exercise runs plain local HTTP; if a real application needs outbound HTTPS, timezones, fonts, or dynamic libraries, package the right data or pick an appropriate runtime base.
- `USER` uses numeric UID/GID; the example does not write files at runtime, avoiding special write-permission setups.

Create `.dockerignore` in the exercise folder if extra files exist:

```dockerignore
.git
.env
.env.*
*.log
*.pem
*.key
```

### 6.3. Build the image matching the native runner

On a **real Linux AMD64** runner, run:

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t target-test:amd64 .
```

On a **real Linux ARM64** runner, run:

```bash
docker buildx build \
  --platform linux/arm64 \
  --load \
  -t target-test:arm64 .
```

Each command builds **one** platform and `--load`s it into the image store where supported. You do not have to run both on the same machine. If you only have an AMD64 machine, you can build ARM64, yet **do not count that build as native ARM64 testing**.

### 6.4. Smoke test on the matching runner

On the native AMD64 runner:

```bash
docker run --rm \
  --platform linux/amd64 \
  -e EXPECTED_ARCH=amd64 \
  target-test:amd64 smoke
```

On the native ARM64 runner:

```bash
docker run --rm \
  --platform linux/arm64 \
  -e EXPECTED_ARCH=arm64 \
  target-test:arm64 smoke
```

Expected output, respectively:

```text
PASS os=linux arch=amd64 marker=runtime-artifact-v1
```

```text
PASS os=linux arch=arm64 marker=runtime-artifact-v1
```

If the command exits non-zero, the pipeline must treat it as **FAIL**. If it exits 0 under QEMU on a mismatched-architecture machine, you only have **emulated smoke pass** evidence, not a passing native target test.

### 6.5. Verify HTTP at runtime

On each runner, run the matching image. For example, on AMD64:

```bash
docker run -d \
  --name target-test-http \
  -p 127.0.0.1:18080:8080 \
  --platform linux/amd64 \
  target-test:amd64
```

On ARM64, substitute `linux/arm64` and `target-test:arm64`. Then, from the **host running Docker Engine**:

```bash
curl --fail http://127.0.0.1:18080/healthz
docker logs target-test-http
```

Expected JSON response has `status=ok`, `os=linux`, and `arch` matching the image. Because applications have startup timing, an immediate request may hit `connection refused`; in automated tests, use **bounded retries** rather than a fixed sleep.

Port `-p 127.0.0.1:18080:8080` binds to the Engine host's loopback. If the Docker context points to a **remote** daemon, `127.0.0.1` on your laptop will not automatically reach the port on the daemon's machine. If port 18080 is in use, pick another test port.

Clean up only the exercise container:

```bash
docker stop target-test-http
docker rm target-test-http
```

The images remain until intentionally removed; never wipe all images/containers on a shared host.

### 6.6. Verify platform via metadata

```bash
docker image inspect --format \
  'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  target-test:amd64
```

Substitute the tag on the ARM64 runner. Metadata provides evidence of the **selected image**, while smoke/HTTP provides evidence of the **running application**. When diagnosing `exec format error`, also check binary format using tools in a suitable debug environment, because image metadata may not reflect an accidentally `COPY`ed wrong binary.

## 7. Mandatory Tests Beyond Smoke Testing

A `smoke` command returning `PASS` is not enough for real workloads. Depending on application characteristics, expand testing across these layers.

### 7.1. Network, DNS, and TLS integration

Test from each target platform:

- Resolve service DNS names through the network namespaces and DNS setup used in staging.
- Connect via HTTPS to authorized endpoints using the **final runtime image's** CA trust store.
- Connect to databases/message brokers over real protocols with proper authentication methods.
- Verify timeouts, IPv4/IPv6, proxies, and certificate verification under production-equivalent settings.
- Send requests through reverse proxies/load balancers if the deployment passes through them.

Example check from a host or container **with tools installed**:

```bash
curl --fail --show-error https://example.com/healthz
```

The URL is an example, not a guaranteed live endpoint. Do not attach debug containers to production networks or use real credentials in exercises without authorization policies.

### 7.2. Filesystem, volumes, and UID/GID

An image running as UID 65532 can read files `COPY`ed into the image, yet when Compose bind-mounts a host directory, UID/GID ownership on each host may differ.

Check:

- Are config or data directories mounted at the right paths?
- Does the container's default user actually have read/write permissions?
- If running `read_only: true`, do writable paths have appropriate tmpfs/volumes?
- Do filesystem case sensitivity, permission semantics, or I/O limits affect logic?
- Is data written to a volume compatible if the pod/container moves to another node?

Never store frequently changing business data in the default writable layer and assume it persists when the container is recreated.

### 7.3. Lifecycle, signals, and recovery

For each platform, test `SIGTERM`/`STOPSIGNAL`, shutdown grace periods, PID 1 handling, draining open connections, restart policies, and state persistence across restarts. A shell script present in one image but absent in another can make entrypoints or signal forwarding behave differently.

`docker stop CONTAINER` sends a stop signal and waits a grace period before force-killing. Shutdown tests must verify logs, exit codes, and integrity of in-flight work, not merely watch the container disappear.

### 7.4. CPU, memory, and stability

On ARM64 and AMD64, measure latency/throughput/CPU/RSS using identical workloads and resource limits. Hardware differences make raw numbers hard to compare directly; record CPU model, core count, memory, kernel, and SLA targets for **each node group**.

Also test:

- Memory pressure and OOM at expected cgroup limits.
- CPU throttling, startup/cold-start times.
- I/O against real volumes/container filesystems.
- Concurrency, timers, lock-free algorithms, race conditions, and scheduling-sensitive tests.

Never use benchmark results collected under QEMU as representative of native ARM64 performance.

## 8. Multi-Platform Buildx: Build Artifacts Then Test Each Manifest

A release workflow should clearly separate **artifact building**, **testing each image build**, and **publishing the multi-platform tag**.

```mermaid
flowchart TD
    SRC["Approved commit + Dockerfile"] --> BA["Build AMD64 candidate"]
    SRC --> BB["Build ARM64 candidate"]
    BA --> DA["Record AMD64 manifest digest"]
    BB --> DB["Record ARM64 manifest digest"]
    DA --> TA["Native AMD64 test by digest"]
    DB --> TB["Native ARM64 test by digest"]
    TA --> G{"All gates pass?"}
    TB --> G
    G -->|Yes| IDX["Create OCI index / manifest list"]
    G -->|No| FIX["Block release and investigate"]
    IDX --> V["Inspect index, scan, sign, and publish release"]
```

### 8.1. Build separate per-platform candidate images

Suppose two runners have push permissions to an approved test registry. On AMD64:

```bash
docker buildx build \
  --platform linux/amd64 \
  --push \
  -t registry.example.com/team/target-test:candidate-amd64 .
```

On ARM64:

```bash
docker buildx build \
  --platform linux/arm64 \
  --push \
  -t registry.example.com/team/target-test:candidate-arm64 .
```

`registry.example.com` is a placeholder; use a real registry and valid credentials. Never push to production repositories without authorization.

**Important:** right after pushing, record **each candidate's manifest digest**. Tags can be repointed; a rigorous CI system extracts the digest from build output/registry and passes the verified digest to test jobs, rather than passing mutable tags.

### 8.2. Target runner tests candidate by digest

Template syntax:

```bash
docker run --rm \
  --platform linux/arm64 \
  -e EXPECTED_ARCH=arm64 \
  registry.example.com/team/target-test@sha256:<manifest-digest-arm64> \
  smoke
```

`<manifest-digest-arm64>` is a placeholder; replace with the actual manifest digest recorded by the build job. The test must run on a **native ARM64 runner** with verified hardware/Engine environment. On AMD64, run the matching AMD64 manifest.

Benefit of digest-based testing: reduces the risk of CI testing image A while a tag updates to image B before deployment. However, a digest only identifies content—it **does not automatically certify an artifact is safe**; source controls, signatures/provenance, and policies are still required.

### 8.3. Create the multi-platform index only after tests pass

Once both candidates pass testing, use Buildx imagetools to create the index:

```bash
docker buildx imagetools create \
  -t registry.example.com/team/target-test:1.0-rc \
  registry.example.com/team/target-test@sha256:<digest-amd64> \
  registry.example.com/team/target-test@sha256:<digest-arm64>
```

Both digests here must point to **approved single-platform manifests**. In multi-environment setups, CI may also need to handle annotations/provenance and matching registry policies. Never run placeholders verbatim.

Inspect:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/target-test:1.0-rc
```

Output must show `linux/amd64` and `linux/arm64` (plus auxiliary descriptors if produced by the build tooling). If the index misses a platform or binds the wrong digest, **do not publish the release**.

### 8.4. Final verification and release

Some pipelines build both platforms directly, push the index, and then test manifests by digest. That works too if **the release tag is not yet advertised/deployed to users** before gates pass. The strict rule is that the tested artifact must be the released artifact, digests must be recorded, and promotion cannot silently swap contents.

Record the index digest, each manifest digest, test results, runner platforms, SBOMs, scans/provenance/signatures, and release timestamp. For rollbacks, use these exact digests rather than relying solely on mutable tags.

## 9. Native CI Runners and Release Gate Conditions

There are many ways to orchestrate CI. The example below illustrates a GitHub Actions workflow **requiring two appropriately labeled self-hosted runner groups with Docker/Buildx**. This is not a drop-in workflow for every repository; runner access, action versions, and security policies must be configured properly.

```yaml
name: Target platform smoke

on:
  push:
    branches: [main]
  pull_request:

jobs:
  native-smoke:
    strategy:
      fail-fast: false
      matrix:
        include:
          - platform: linux/amd64
            arch: amd64
            runner: [self-hosted, linux, X64]
          - platform: linux/arm64
            arch: arm64
            runner: [self-hosted, linux, ARM64]

    runs-on: ${{ matrix.runner }}

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Buildx
        uses: docker/setup-buildx-action@v3

      - name: Record runner and Engine
        run: |
          uname -m
          docker context show
          docker version
          docker buildx ls

      - name: Build image for runner platform
        run: |
          docker buildx build \
            --platform "${{ matrix.platform }}" \
            --load \
            -t target-test:ci .

      - name: Smoke test native workload
        run: |
          docker run --rm \
            --platform "${{ matrix.platform }}" \
            -e EXPECTED_ARCH="${{ matrix.arch }}" \
            target-test:ci smoke
```

**Additions required before production use:**

- Self-hosted runners must be labeled according to **actual hardware and Engine**, not merely given an `ARM64` label on an x86 host running QEMU.
- Never run untrusted pull request code on runners or with credentials having privileged production access. The Docker daemon is a privileged surface; use isolated runners and secure policies.
- Add integration tests, resource limits, timeouts, and proper artifact retention.
- The sample above **only builds/tests locally on each runner**, without pushing or assembling an image index. A separate release job should run only after all platform jobs pass and digest-based artifact verification is satisfied.
- Action versions and runner support can change; verify current GitHub/CI policies.

A branch lacking an ARM64 runner might run an emulation step to catch bugs early, yet the pipeline must report **"native ARM64 gate not yet met"** rather than equating it with completed native testing.

## 10. How Do You Know Tests Actually Ran on the Target Platform?

Three risks commonly create **false confidence**:

1. **Platform requested yet runtime emulated:** `docker run --platform linux/arm64` on an AMD64 machine with QEMU can still succeed.
2. **New image built yet tests ran old tag:** CI failed to update the tag, hit a cached image, or ran against a different Docker context.
3. **Tested image differs from pushed image:** mutable tag shifted, concurrent jobs pushed the same tag, or an image was rebuilt after testing with newer base/dependencies.

### Minimum evidence for a PASS result

| Evidence | How to Collect | Purpose |
| --- | --- | --- |
| Host hardware and runner ID | CI inventory, CPU model, `uname`/`lscpu` from host | Distinguish native from emulation |
| Docker Engine/context | `docker context show`, `docker version` | Avoid accidentally testing a remote daemon |
| Artifact digest | Build output/registry manifest, image inspect | Identify exact tested image |
| Target platform | OCI index/manifest, `--platform` | Confirm selected image OS/arch/variant |
| Runtime result | Exit code, test output, HTTP responses | Prove application behavior |
| Test configuration | CI commit, test suite, safe environment variables | Enable reproduction and comparison |
| Deployment reference | Rolled-out manifest/index digest | Tie test evidence to released artifact |

Do not rely solely on `runtime.GOARCH=arm64` or `uname -m=aarch64` inside a container to certify native testing. Those values reflect the process's view, which may be running under emulation.

### Artifact immutability and promotion

A sound workflow keeps digests unchanged after testing: build the image, test by digest, and **promote the exact same content** to the release registry/tag where supported. If forced to rebuild after testing, treat it as a **new artifact** and re-test/re-verify proportional to change risk.

In multi-platform images, record digests for both the **index** and **each platform's manifest**. One index digest can encompass multiple distinct manifests; one platform passing PASS does not automatically prove the other passed.

## 11. Common Errors and Resolutions

| Symptom | Possible Cause | How to Investigate |
| --- | --- | --- |
| `docker buildx build` PASS yet container hits `exec format error` | Binary in image has wrong architecture, bad entrypoint/shebang | Inspect manifest/config and analyze binary |
| `no matching manifest for linux/arm64` | Image tag lacks ARM64 manifest | `imagetools inspect`, inspect build/push pipeline |
| `docker run --platform linux/arm64` PASS on AMD64 | Runtime is emulating | Verify runner hardware; do not record as native PASS |
| ARM64 service crashes due to native dependency | Wrong ABI/glibc/musl or shared library | Inspect linker, ARM64 packages/wheels/drivers |
| App hits `Illegal instruction` on older host | Compiler targeted higher ISA | Check CPU flags/compiler flags, lower baseline or dispatch |
| Startup PASS yet HTTPS fails | Missing CA/TLS config or DNS | Test real TLS inside the final runtime image |
| `docker image inspect` reports ARM64 yet binary is wrong | Copied wrong file or builder omitted `TARGETARCH` | Check build stage, artifacts, and compiler |
| Cross-build succeeds yet Go cgo binary fails | Incompatible toolchain/cross-libraries | Configure cross-compiler, test natively, check shared libraries |
| Works on one node, fails on another of same architecture | Different kernel/cgroup/seccomp/CPU ISA/filesystem | Compare inventory and runtime policies |
| HTTP health passes yet business logic fails | Health endpoint is too shallow | Add contract/integration tests |
| ARM64 is slow under QEMU | Emulation adds overhead | Measure on native host or use native builders |
| CI tests tag yet deployment pulls another image | Mutable tag, competing push/retag | Test and deploy by digest |
| Multi-platform `--load` fails | Image store/exporter lacks multi-platform support | `--push` to registry or use a supporting image store |
| Smoke script fails in `scratch` | No shell/curl present | Use binary self-test or test from host/sidecar |
| Container cannot write to volume | Different UID/GID or mount flags on target host | Check permissions, user, and volume configuration |
| Container gets OOM-killed only on smaller devices | Different resource budgets and workloads | Test cgroup limits, memory profiles, telemetry |
| Windows image with matching arch still fails | Windows OS/kernel version or isolation mismatch | Check `os.version`, base, and host compatibility |
| Test PASSes on `docker build` image yet fails after rebuild | Base tag/dependencies shifted or non-reproducible build | Pin digests/lockfiles, test exact released artifact |

### Ordered error investigation

1. **Confirm host/Engine:** OS, architecture, CPU features, native vs. emulated.
2. **Confirm reference:** Which index and manifest does the tag/digest point to?
3. **Confirm image:** OS, architecture, variant, image ID, and actual binary.
4. **Read logs and exit code:** loader, permissions, signals, DNS/TLS, or OOM?
5. **Isolate the failure:** container smoke test, host-to-container network test, native dependencies, and resource budget.
6. **Fix the root cause:** Dockerfile, build args, base, dependencies, platform selection, or runtime configuration.
7. **Produce a new artifact and rerun gates:** never reuse a PASS label from an old artifact.

Do not run `docker system prune -a` or mass-delete containers to "fix" a wrong-platform error. That can destroy data/caches for other workloads without solving the root cause.

## 12. Combining Docker Compose in Target Platform Testing

Compose spins up multiple services with shared networks and volumes, yet does not by itself prove multi-platform support. Example API service:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    platform: linux/arm64
    ports:
      - "127.0.0.1:18080:8080"
    read_only: true
    tmpfs:
      - /tmp
    mem_limit: 256m
```

This example is illustrative; `api:1.0` must exist and run cleanly with a read-only root filesystem, port 8080, and that memory limit. On an AMD64 runner with QEMU, setting `platform: linux/arm64` **does not turn the machine into native ARM64**.

When testing with Compose:

- Run on a host of the target platform and verify the selected image digest.
- Use production-relevant networks, DNS, volumes, UID/GID, and resource policies.
- Combine healthchecks, integration tests, and log inspection.
- When changing `platform`, image, or configuration, use an appropriate recreate workflow; `docker compose restart` does not recreate containers with new settings.
- Avoid `docker compose down -v` in environments holding important data; it removes project-managed volumes.

Compose `services.*.platform` specifies the **runtime** target. If the service also defines `build.platforms`, that is the **build** target; both configurations must align. Never treat a passing `docker compose build` as a replacement for testing on each platform's host.

## 13. Safety and Security When Running a Test Matrix

Testing across multiple runner types increases the number of environments with access to images and dependencies. Therefore:

- Use isolated runners, control Docker daemon access, and never expose production credentials to untrusted PR jobs.
- Grant registry permissions using least privilege; test jobs need image read access, while a separate release job holds push/promote permissions.
- Use BuildKit secrets for build-time credentials; never store them in Dockerfile `ARG`, image `ENV`, layers, or logs.
- Pin base images/dependencies and record SBOMs/provenance per artifact and platform.
- Scan every image variant, because packages and native libs can differ between AMD64 and ARM64.
- Never treat a tag signature alone as sufficient; verify signatures/attestations by digest and trust policy.
- Do not expose internal environment details through test HTTP endpoints; for example, `/healthz` in the lab should only be used on test networks.
- Clean up only the job's own containers, images, caches, and test data; prevent concurrent jobs from modifying/deleting shared-host resources.
- Ensure failing tests genuinely exit non-zero; never use `|| true` where it silently turns a failing check into PASS.

**BuildKit cache is not test evidence.** Fast cached rebuilds still require running tests on the final image and target platform.

## 14. Verified Multi-Platform Release Checklist

| Condition | How to Prove |
| --- | --- |
| Explicit list of supported platforms | Release requirements and hardware inventory |
| Buildx exports matching manifests/index | `docker buildx imagetools inspect` |
| Right-platform binaries and native libraries | Smoke/loader checks and runtime tests |
| Native tests genuinely ran on matching hosts | Runner hardware record + Docker Engine context |
| Emulation recorded separately, never replaces native gate | CI report classifying test mode |
| Platforms pass functional tests | Exit codes, logs, HTTP/CLI assertions |
| DNS/TLS, database, volumes, and user tested | Integration tests matching deployment model |
| Signals/shutdown/restart/resource limits pass | Lifecycle tests and telemetry |
| Performance meets thresholds per hardware group | Benchmarks with matching SLAs and cgroups |
| CVE/SBOM/provenance/signatures satisfy policy | Evidence tied to each digest |
| Tested artifact matches deployed artifact | Manifest digests and index digest recorded |
| Publish/promote only when all platform gates pass | CI branch protection / release approval |
| Per-platform rollback and investigation plan exists | Runbooks, release records, observability |

**Golden rule:** If an application claims support for both AMD64 and ARM64, a pipeline with only AMD64 PASS has the status **"not yet fully verified"**, not "multi-platform tested."

## 15. Self-Check Questions

1. What does a successful `docker buildx build --platform linux/amd64,linux/arm64` prove, and what does it leave unproven?
2. Why does having all manifests in an OCI image index still not guarantee an ARM64 binary runs properly?
3. How does native execution differ from emulation and cross-compilation?
4. Is `docker run --platform linux/arm64` proof that the container host uses a real ARM64 CPU?
5. Why must CPU ISA be checked beyond the `linux/amd64` string?
6. When a binary file exists yet fails with `no such file or directory`, which components should you inspect?
7. Why can a `scratch` image still be smoke-tested even without a shell?
8. Does a smoke test returning 0 suffice to prove database/TLS/DNS work?
9. Which filesystem/volume/UID conditions need testing when deploying to a different host?
10. Why should resource limits and performance be measured separately per architecture/hardware?
11. How do you design a support matrix covering AMD64, ARM64, and ARMv7?
12. Does Go's `runtime.GOARCH` prove binary architecture or native hardware?
13. Why should test results be tied to manifest digests rather than only mutable tags?
14. How do an image index digest and per-platform manifest digests differ?
15. What risk arises if you test first and then rebuild right before publishing?
16. At which stage of a release gate should the multi-platform index be created or promoted?
17. In CI, why must production registry write permissions not be granted to jobs running untrusted PR code?
18. What does Compose `platform` specify, and why does it not replace native runners?
19. An application PASSes on ARM64 QEMU yet has not been tested on native ARM64: how should its status be reported?
20. What minimum evidence should be recorded to investigate an incident occurring on only one platform post-release?

**Key takeaway:** **A successful build is a necessary condition, not sufficient proof** of multi-platform compatibility. For each committed OS/architecture/variant, confirm **manifests and binaries match**, execute **smoke, functional, integration, and lifecycle tests** on **real target platforms**, and evaluate performance and resources on matching hardware. Emulation helps test early yet does not replace native tests. Tie every result to **image digests**, and publish/promote a release only after all platform gates and security policies pass.
