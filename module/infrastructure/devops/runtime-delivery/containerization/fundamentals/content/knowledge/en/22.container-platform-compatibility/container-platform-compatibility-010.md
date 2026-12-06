# Testing the Same Artifact Across All Declared Supported Platforms

A container application may be released for multiple platforms such as linux/amd64, linux/arm64, or other OS/architecture variants. To ensure every platform truly runs, pipelines must test the released artifact in matching environments rather than checking only that the build succeeded. Building a binary for a target architecture does not prove that binary runs properly on real hosts; running under an emulator does not fully replace native testing either.

With multi-platform images, a release is typically referenced by the OCI image index digest. The index points to child manifests per platform. When pulling the same index digest on amd64 and arm64, the runtime selects the matching manifest; thus two hosts use the exact same release digest yet receive different image configs and layers by architecture. Pipelines should test every published variant, recording the index digest, child manifest digest, actual platform, test results, and test host/runtime.

In the **CPU Architecture and Operating System Compatibility** chapter, learners explore how to define supported platforms and verify artifacts on each of them. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice packaging and running images, managing networking, storage, resources, security, and deployment lifecycles.

## 1. Purpose of Multi-Platform Testing

An image can build cleanly yet fail when executed on a specific platform. Causes may include:

- Binaries compiled for the wrong CPU architecture.
- Image lacking a manifest for a declared supported platform.
- Runtime image missing a compatible dynamic loader or shared library.
- Differences in glibc/musl, ABI, syscalls, or kernel features.
- Native dependencies shipping artifacts only for certain architectures.
- Applications assuming specific byte order, instruction sets, or CPU behavior.
- Differences in host filesystem, network stack, cgroup, or runtime configuration.
- Windows images incompatible with the Windows host/container base version.

Testing aims to verify that the published artifact can be pulled, started, operated, and meet requirements on every declared platform. Results must be tied to exact digests so releases or rollbacks know precisely which variants were verified.

### 1.1. Distinguishing Builds, Emulation, and Native Tests

| Activity | What It Proves | What It Does Not Prove |
|---|---|---|
| Cross-build | Toolchain can produce output for target platform | Output runs properly on real hosts |
| Native build | Builder runs on target architecture and creates artifact | Application works properly in production runtime |
| QEMU/emulation testing | Certain behaviors execute in a simulated environment | Performance, timing, kernel behavior, and all instructions match native |
| Native runner testing | Artifact runs on real CPU/OS for that platform | Does not automatically prove every host/kernel variant is compatible |
| Production canary | Artifact operates in a slice of production | Does not automatically cover every region, node type, or peak load |

Combine manifest verification, native tests, integration tests, and representative deployment environment tests. QEMU is helpful for expanding test coverage, yet results must be explicitly labeled as emulated.

### 1.2. What Does "The Same Artifact" Mean for Multi-Platform Images?

For a single-platform image, the manifest digest identifies one specific image manifest. For a multi-platform image, the OCI image index digest identifies the collection of platform-specific manifests:

~~~text
registry.example.com/team/orders-api@sha256:INDEX_DIGEST
                         |
                         v
                  OCI image index
                         |
              +----------+----------+
              |                     |
              v                     v
       linux/amd64             linux/arm64
       manifest A              manifest B
          |                       |
       config A                config B
       layers A                layers B
~~~

Two hosts pull the same index digest yet select different child manifests. This still represents the exact same published multi-platform release, though not the exact same layer bytes. Therefore, test records should log both the index digest and the child manifest digest chosen by the runtime.

Do not rebuild the image separately inside each test job if the goal is verifying the same artifact. Build once, push, capture the digest, and have every test job pull that exact digest.

## 2. Declaring the Supported Platform Matrix

Before building, clearly define which platforms the product commits to supporting. For Linux containers, platforms typically take the form:

~~~text
linux/amd64
linux/arm64
linux/arm/v7
~~~

Some images declare variants or additional platform attributes. Do not infer support solely from runner CPU architecture. Determine OS, architecture, variant, libc, runtime, and kernel requirements whenever they affect the application.

Example matrix:

| Declared Platform | Test Runner | Runtime/Host Notes |
|---|---|---|
| linux/amd64 | Linux x86_64 native runner | Kernel, container runtime, cgroup, and image libc |
| linux/arm64 | Linux ARM64 native runner | ARM64 CPU, kernel, and native dependencies |
| linux/arm/v7 | ARMv7 native device/runner | CPU variant, ABI, and 32-bit dependencies |
| windows/amd64 | Matching Windows container host | Windows build/version and process/isolation mode |

This is illustrative; list only platforms the engineering team can build, test, and operationally support. If a native runner is unavailable for a platform, explicitly note the limitation and the type of evidence available.

### 2.1. Do Not Claim a Platform Merely Because Buildx Accepts the Flag

Running buildx with a list of platforms can generate a multi-platform manifest if the builder and Dockerfile permit it. Command completion does not prove all native dependencies exist or that the application runs properly.

Check:

- Whether base images have manifests for each platform.
- Whether package repositories carry matching packages.
- Whether compilers and linkers target the right architecture.
- Whether binaries and shared libraries in the final image share a compatible ABI.
- Whether runtime hosts support syscalls and kernel features required by the app.
- Whether bundled extensions/plugins include binaries for every target.

If a platform lacks dependencies or native testing, do not promote it as fully verified.

## 3. Build Once and Publish the Image Index

Use Buildx to build and push multi-platform images:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

After pushing, extract the digest from build output or query the registry. Save the full image index digest as the release identifier. Do not use mutable tags in subsequent test jobs.

### 3.1. Viewing Platforms Inside an Image

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

This displays the digest and published platforms. Once you have the digest, query it directly:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Check the list of child manifests, architecture, OS, and variant. If a platform is missing, the build/push release fails the support matrix.

### 3.2. Do Not Test Using Mutable Tags

Tag 1.4.2 could be overwritten if registry policies allow it. Test jobs should receive the digest produced by the build pipeline:

~~~text
IMAGE=registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Store this value as an immutable output of the build job or release artifact. Test jobs should not re-resolve tags because tags may change between build and test.

### 3.3. Recording Source and Build Metadata

Attaching OCI labels like source revision and version aids traceability:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.revision=GIT_COMMIT \
  --label org.opencontainers.image.version=1.4.2 \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

Labels are self-declared metadata, not substitutes for provenance or signatures. Store commit, pipeline run ID, builder version, base image digest, non-sensitive build parameters, and output digest together.

## 4. Inspecting Actual Manifests and Images per Platform

On each native runner, pull the exact same index digest:

~~~bash
docker pull --platform linux/amd64 registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

On an ARM64 runner:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Docker selects the child manifest matching the specified platform if the index contains a corresponding entry. If the manifest is missing or incompatible, the pull can fail.

### 4.1. Checking Runner Platform

~~~bash
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
uname -s
uname -m
~~~

docker info describes the daemon; uname describes the kernel of the environment executing the command. On runners using containerized jobs or remote Docker daemons, these two environments can differ. Record both the Docker context/daemon identity and the host runner identity.

### 4.2. Checking Image Config

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Output reports the image ID/config digest and platform of the selected local image. RepoDigests may show the pulled manifest digest or registry reference depending on how Docker stores metadata and version. Keep raw output intact; do not assume index digest and child manifest digest are equal.

### 4.3. Verifying Child Manifest Digests

docker buildx imagetools inspect prints the index digest and child manifests. Compatible OCI/registry tools can also query manifests for exact platforms. Record:

- Index digest used in deployment.
- Requested platform on the runner.
- Selected child manifest digest.
- Image config digest/Image ID from Docker Engine.
- Actual OS, architecture, and variant.

This forms an evidence chain linking the multi-platform release to the exact image each host executed.

## 5. Testing on Native Runners

A native runner is a machine with the actual CPU architecture and OS of the platform being verified. If a product declares support for linux/arm64, at least one test job should run on a native Linux ARM64 environment with a compatible container runtime.

A CI matrix might look like:

~~~yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - platform: linux/amd64
        runner: ubuntu-x64
      - platform: linux/arm64
        runner: ubuntu-arm64
~~~

Runner names are illustrative; substitute your CI platform's real runner labels. Do not assume ubuntu-latest natively runs all architectures.

### 5.1. Pulling the Same Digest in Each Job

Each job receives the same IMAGE variable containing the index digest:

~~~bash
docker pull --platform "$TARGET_PLATFORM" "$IMAGE"
~~~

Then log the image config digest, platform, and child manifest. Never run docker build inside test jobs when verifying that all platforms test the exact same release artifact.

### 5.2. Running Smoke Tests

~~~bash
docker run --rm \
  --platform "$TARGET_PLATFORM" \
  "$IMAGE" \
  --version
~~~

This example assumes the application accepts --version. Substitute an actual application check command. If the image uses a fixed ENTRYPOINT incompatible with overriding arguments this way, start the container with its default config and probe its health endpoint.

### 5.3. Verifying Startup and Shutdown

Verify:

- Container starts with the expected user and command.
- Application binds the right ports and interfaces.
- Health/readiness checks pass within timeout limits.
- SIGTERM is handled and the application shuts down cleanly.
- Exit code reflects actual status.
- No restart loops or loader/library errors occur.

Example:

~~~bash
docker run -d --name platform-smoke "$IMAGE"
docker inspect platform-smoke
docker logs --timestamps platform-smoke
docker stop --time 30 platform-smoke
docker inspect -f '{{.State.ExitCode}}' platform-smoke
docker rm platform-smoke
~~~

In production pipelines, enforce timeouts and clean up using trap or CI always() blocks so containers are not left behind when jobs fail. The commands above are an illustrative scaffold; configure ports, environment variables, and volumes suited to your app.

## 6. Functional and Integration Testing per Platform

Smoke tests only confirm the app can start and pass a quick check. Each platform's test suite should cover:

- Application unit/integration tests inside the container.
- Connectivity checks to databases, caches, message brokers, and external services.
- TLS, CA certificates, and DNS checks.
- File reads/writes to filesystems and volumes.
- Permissions, UID/GID, and unprivileged user checks.
- Network modes and required port bindings.
- Signal handling, child processes, and graceful shutdown.
- Resource limits and behavior under CPU/memory pressure.
- Health/readiness probes and logging.
- Behavior under representative load when platforms have differing performance characteristics.

The test suite must run against the image pulled by digest, not by executing binaries directly in the runner workspace and assuming the container image behaves identically.

### 6.1. Testing Native Dependencies

Dependencies such as OpenSSL, database drivers, image codecs, compression libraries, browser engines, or C/C++ extensions can vary across platforms. Check:

- Packages actually exist inside the image.
- Dynamic loaders and shared libraries resolve.
- Plugins or native extensions are compiled for the right architecture.
- Versions and ABIs are compatible.
- No silent fallback to unsupported implementations occurs.

### 6.2. Testing Filesystems and Permissions

Filesystem behavior can differ across hosts, storage drivers, and OSes. Verify:

- Path case sensitivity if the app relies on it.
- File permissions, ownership, and UID/GID.
- Symlinks and hard links as needed.
- Atomic renames and file locking.
- Read-only root filesystems if required by product policy.
- Volumes and bind mounts on the target runtime.

Do not test only image-layer filesystems. Production frequently attaches volumes or bind mounts that change permissions and semantics.

### 6.3. Testing Networking and TLS

Check DNS resolution, outbound connections, port binding, IPv4/IPv6 if supported, proxy settings, TLS handshakes, and CA bundles. When platforms use different network policies or kernels, run integration tests in representative environments.

Never bake private keys or production secrets into test images. Use least-privilege test credentials injected from CI secret managers.

## 7. QEMU and Emulation: Using Them Properly

QEMU user-mode emulation and binfmt_misc allow executing cross-architecture executables on a host. Buildx often uses emulation for build stages when the builder lacks a matching native worker.

Emulation is useful for:

- Running quick smoke tests for target platforms lacking runners.
- Checking basic binary startup.
- Running specific cross-platform build steps.
- Expanding early checks before native runners are ready.

However, emulation has limits:

- Performance and timing differ from native hardware.
- Certain syscalls, instructions, or kernel interactions may not mirror real hosts.
- Concurrency, memory pressure, and I/O tests can behave differently.
- Some software detects virtualization or depends on specialized instructions.
- QEMU does not fully simulate every host's kernel version and drivers.

Therefore, explicitly mark tests as emulated or native. If a product claims support for critical production platforms, require native evidence per release policy.

### 7.1. Distinguishing Target Builds from Runtime Hosts

Build command:

~~~bash
docker buildx build --platform linux/arm64 -t orders-api:arm64 .
~~~

only requests creating an ARM64 target artifact. If the builder runs on amd64, the build may use a cross-compiler or QEMU for build stages. It does not prove the image actually ran on an ARM64 host.

### 7.2. Recording Emulation Environments

When emulation is used, record:

- QEMU version or image/tool version.
- binfmt handler if relevant.
- Host architecture.
- Target platform.
- BuildKit version and builder driver.
- Test suite executed and which portions are limited.

Do not lump QEMU and native results under one undifferentiated pass label.

## 8. OS and Kernel Differences

OCI platforms specify image OS and architecture, yet containers share the host kernel per container runtime design. For Linux containers, the image filesystem does not carry a separate Linux kernel. Thus, the same image can be affected by kernel versions, syscalls, cgroups, security modules, and host runtime settings.

### 8.1. Linux Kernel Compatibility

Verify requirements:

- Minimum kernel version required by the app or runtime.
- Required syscalls and feature flags.
- cgroup v1/v2 and enabled controllers.
- Namespaces, seccomp, AppArmor, or SELinux policies.
- Filesystem/storage drivers and mount options.
- CPU features and instruction sets.

If an app requires a new syscall or kernel feature, a successful image build does not guarantee older hosts can run it.

### 8.2. Windows Containers

Windows containers enforce compatibility rules between base image versions and Windows hosts. Process isolation and Hyper-V isolation have distinct traits; do not carry over the Linux assumption that any host kernel supports any image.

When claiming Windows container support:

- Record the tested Windows base image version/build.
- Record the tested host Windows version/build.
- Specify process isolation vs. Hyper-V isolation.
- Check runtime and container mode.
- Test on Windows hosts matching customer/production environments.

Do not treat windows/amd64 as sufficient detail for all Windows container compatibility requirements.

## 9. Resource and Performance Testing per Platform

Platforms can differ in CPU clock speeds, core counts, memory bandwidth, storage, and networking. Do not compare raw performance numbers across architectures without normalizing environments.

Measure:

- Startup and readiness duration.
- CPU utilization and throttling.
- Memory working set, peak memory, and OOM behavior.
- Throughput and p50/p95/p99 latencies.
- Disk I/O, fsync, and volume behavior.
- Network throughput and connection handling.
- Garbage collection or runtime pauses if applicable.
- Behavior under production resource limits.

Establish separate baselines per platform. Compatibility targets may require identical functional correctness while hardware determines distinct performance thresholds.

### 9.1. Checking CPU Features

A binary may be compiled requiring newer instruction sets than some CPUs in that architecture family support. Optimizing builds for a specific builder host can cause illegal instruction failures on older CPUs.

Compile targeting the supported baseline CPU, or publish variants with explicit CPU requirements. Test on at least one CPU representing the lowest baseline in your support matrix.

### 9.2. Memory and cgroups

Test containers under memory limits and CPU quotas matching production. Kernel/cgroup versions affect how runtimes report and enforce resources. Verify memory limits, OOM events, CPU throttling, and process counts if your app is sensitive to them.

## 10. CI Matrix Testing the Same Digest

A pipeline should decouple the build job from the test matrix:

~~~text
                 Build once
                     |
                     v
              Push multi-platform
                     |
                     v
               Resolve index digest
                     |
          +----------+----------+
          |                     |
          v                     v
    Native amd64 job       Native arm64 job
    pull same digest       pull same digest
    test child manifest    test child manifest
          |                     |
          +----------+----------+
                     |
                     v
             Aggregate evidence
                     |
                     v
             Release/promotion gate
~~~

### 10.1. Build Job

Build once:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/orders-api:commit-123 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Extract the index digest from metadata or the registry, verify the manifest index, and publish the IMAGE_REF output to test jobs. Metadata files may contain build info; protect them per policy.

### 10.2. Matrix Test Jobs

Each job:

1. Runs on a native runner assigned to that platform.
2. Reads the exact IMAGE_REF published by the build job.
3. Pulls with the explicit --platform.
4. Logs child manifest digest, image ID, and host identity.
5. Runs smoke, integration, security, and resource tests.
6. Stores logs/test reports linked to commit, run ID, index digest, and platform.
7. Returns pass/fail status along with evidence.

Never rebuild inside test jobs. If a test job rebuilds, it is testing a different artifact and no longer validates the pushed release digest.

### 10.3. Aggregation and Promotion Gate

A release is promoted only when all required platforms pass policy. You can define:

| Platform | Runner Type | Required Tests | Result |
|---|---|---|---|
| linux/amd64 | Native | Smoke, integration, security, resource | PASS/FAIL |
| linux/arm64 | Native | Smoke, integration, security, resource | PASS/FAIL |
| linux/arm/v7 | Native or emulated per policy | Smoke and suitable tests | PASS/FAIL/WAIVED |

Never mark an entire release PASS if a required platform lacks results. Any waiver must record approver, scope, justification, and expiration.

## 11. Storing Test Evidence

Auditable test results should link to:

- Release ID and source commit.
- OCI index digest.
- Requested platform.
- Selected child manifest digest.
- Docker image ID/config digest.
- Runner/host identity and actual architecture.
- OS/kernel version.
- Docker Engine/containerd/BuildKit versions when relevant.
- QEMU/emulation status.
- Test suite version and test command.
- Start/end timestamps.
- Test report, sanitized logs, and exit status.
- Scan results, SBOM, and policy gate outcomes.

Example record:

~~~yaml
release: orders-api-1.4.2
source_revision: FULL_GIT_COMMIT
image:
  reference: registry.example.com/team/orders-api
  index_digest: sha256:FULL_INDEX_DIGEST
platform_test:
  - platform: linux/amd64
    mode: native
    manifest_digest: sha256:AMD64_MANIFEST_DIGEST
    image_id: sha256:AMD64_CONFIG_DIGEST
    runner: linux-x64-runner-01
    result: PASS
    report: reports/amd64.xml
  - platform: linux/arm64
    mode: native
    manifest_digest: sha256:ARM64_MANIFEST_DIGEST
    image_id: sha256:ARM64_CONFIG_DIGEST
    runner: linux-arm64-runner-02
    result: PASS
    report: reports/arm64.xml
~~~

This structure is illustrative; replace all sample values with real digests, runners, and outcomes. Never write secrets or full environments into reports.

### 11.1. Preserving Test Reports

Store XML/JSON reports, logs, exit codes, and metadata in an artifact store with retention policies. Compute checksums for reports if integrity verification is required. Maintain mappings from reports to job IDs, commits, and digests.

### 11.2. Never Store Only the Word PASS

A bare PASS string is insufficient for auditing. Store test suite versions, commands, environments, platforms, image digests, and runner identities. If tests ran under an emulator, state so explicitly so readers do not mistake them for native runs.

## 12. Security in Multi-Platform Testing

Test jobs may pull private images and reach test dependencies/services. Enforce least privilege:

- Use pull-only registry credentials inside test jobs.
- Do not grant release-image push permissions to test runners unnecessarily.
- Use narrowly scoped, short-lived test secrets.
- Do not persist credentials inside workspaces or package caches.
- Sanitize logs and reports before archiving.
- Run images under users and security profiles resembling production.
- Do not enable privileged mode merely to make tests pass when the workload does not require it.
- Isolate test environments and data between platform jobs.

If native runners are shared physical machines, clean up containers, volumes, and temp files after each job. Prevent one job from mutating host state and affecting subsequent jobs.

## 13. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Buildx build passes yet ARM64 runtime fails | Untested on native ARM64 or missing dependency | Pull exact digest and test on an ARM64 runner |
| No manifest found for platform | Index missing entry or wrong platform string | Run imagetools inspect and fix build targets |
| Test job runs newer image than build job | Job pulled mutable tag instead of digest | Pass immutable digest across jobs |
| AMD64 passes while ARM64 fails on native library | Dependency lacks variant or ABI differs | Check packages, loader, and shared libraries per platform |
| QEMU passes yet real device fails | Emulation differs from real CPU/kernel/timing | Add native tests on supported platforms |
| Same index digest yet different image IDs | Platform manifests/configs differ | Record index digest alongside per-platform child manifest/image IDs |
| Container starts yet API tests fail | Smoke test missed dependencies/behavior | Add integration and readiness tests |
| Performance varies widely across platforms | CPU, memory, I/O, or compiler targets differ | Establish per-platform baselines, standardize runners, and profile |
| Windows container fails on host | Incompatible host/image version or isolation mode | Check Windows build and container mode |
| Clean runner cannot pull image | Registry auth or network connectivity issue | Configure pull-only credentials and verify connectivity |
| Test report cannot trace back to artifact | Missing digest/run ID/platform mapping | Attach release metadata to every report |

## 14. Workflow for Testing Artifacts Across the Support Matrix

1. Publish the supported matrix of OSes, architectures, variants, and runtimes.
2. Assign native runners or representative devices for each platform.
3. Build the multi-platform image once and push to the registry.
4. Capture the index digest and inspect the manifest list.
5. Pass that exact digest to all test jobs.
6. Have each runner pull its matching platform from the index digest.
7. Log child manifest digest, image ID, and host identity.
8. Run smoke tests, startup/shutdown checks, and health probes.
9. Run integration tests against dependencies and storage/networking.
10. Run security/resource tests under production-like configs.
11. Use QEMU only for test portions explicitly accepted as emulated.
12. Aggregate per-platform reports and evaluate the promotion gate.
13. Archive test evidence linked to the release digest.
14. Promote the release only when all required platforms pass policy or hold approved waivers.

## 15. Pre-Declaration Platform Support Checklist

- Platforms explicitly specify OS, architecture, and variant.
- Base images and dependencies have matching manifests/packages.
- Binaries, loaders, libc, and shared libraries are compatible.
- Image index includes exact manifests for every declared platform.
- Test jobs pull the exact published index digest.
- Every critical platform has a native runner or documented waiver.
- Tests do not rebuild artifacts independently in each job.
- Smoke, integration, filesystem, networking, TLS, and shutdown are verified.
- Resource tests apply limits near production values.
- QEMU/emulation is clearly distinguished from native testing.
- Child manifest digests and image IDs are recorded per platform.
- Runner identity, OS/kernel, and runtime versions are preserved.
- Test reports link to source commit, release ID, and digest.
- Security scans/SBOMs/provenance apply to the exact artifacts.
- Release gate never skips failed or untested required platforms.
- Process exists to re-run tests on the same digest for investigations.

## 16. Concluding Principles

Multi-platform testing must verify published artifacts on every declared platform. Build and push one image index, capture the immutable digest, and have native runners pull that same digest for their respective platforms. Each host selects its own child manifest and image config; record the index digest, child manifest digest, image ID, platform, and runner identity to maintain clear evidence.

A successful build or QEMU test supplies only partial evidence. Native testing is required for critical production platforms, combining smoke, integration, filesystem, networking, TLS, resource, and shutdown checks. Release correctness is confirmed when all required platforms satisfy policy against the same release digest, backed by environment-linked reports that remain auditable later.
