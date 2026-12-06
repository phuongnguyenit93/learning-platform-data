# Checking OS, Java, and Machine Architecture Requirements by Nexus Repository Version

## Lesson Objectives

**Sonatype Nexus Repository** is where artifacts for builds and releases are stored, distributed, and controlled: Maven dependencies, npm packages, Docker images, and many other formats. For **hosted**, **proxy**, and **group** repositories and CI/CD pipelines to operate reliably, operators must verify the installation platform before downloading packages, starting the service, or migrating production data.

In the **Installation** chapter, this lesson guides you through identifying the **target Nexus version**, cross-checking the **operating system**, **Java runtime**, **CPU architecture**, **distribution package type**, and minimum infrastructure prerequisites. After this lesson, you will be able to:

1. Build a technical requirements table **for the exact version and deployment method**: native installation, Docker image, or Kubernetes.
2. Run read-only commands to inspect the OS, CPU, Java, RAM, disk, and system limits before installation.
3. Distinguish between Java for the **Nexus server** and Java for **Maven/CI jobs**, and recognize cases where Java is already bundled.
4. Detect `amd64`/`arm64` mismatches, wrong Java major versions, or host-versus-container differences.
5. Make a **PASS / BLOCKED / NEEDS_VERIFICATION** decision, backed by reproducible evidence for upgrades.

> **Rule:** There is no single fixed answer such as "Nexus Repository 3 always requires Java X" or "it can run on any 64-bit machine." Support changes by version milestone, operating system, architecture, installation package, and the actual Java runtime used by the Nexus process.

## 1. Identify the Exact System to Install

Before asking whether a server is suitable, lock down the **target deployment**:

| Attribute | Example Record | Why It Matters |
|---|---|---|
| Product | Sonatype Nexus Repository, self-hosted (`self-hosted`) | Avoid confusion with Nexus Repository Cloud, Sonatype IQ, or other products |
| Full version | `3.x.y`, including patch version where applicable | Java requirements and packaging can change by release |
| Edition | Community/Pro/licensed edition | Features and deployment architectures may depend on the edition |
| Deployment method | Native archive/installer, Docker, Kubernetes | Determines which OS and Java actually run the process |
| OS/architecture | Linux x86-64, Linux AArch64, Windows x86-64, macOS arm64… | Native packages and images have architecture-specific builds |
| Artifact source | Official download site, `sonatype/nexus3` image, internal registry | Internal mirrors may lack tags/manifests or use custom images |
| Data storage method | Local data, volume, PostgreSQL, blob store | Affects disk requirements, permissions, and recoverability |

**Do not select a version using only the `latest` label.** For Docker, pin a specific version tag and record the digest if reproducible deployment is required; for native installers, record the package filename, checksum, and release notes. The running build may differ from the tag declared in deployment configuration if a rollout has not occurred or a cached image is used.

Decision workflow:

```mermaid
flowchart TD
    A["Select Nexus version and edition"] --> B["Choose native / Docker / Kubernetes"]
    B --> C["Cross-check OS and CPU architecture"]
    C --> D["Determine which Java Nexus will use"]
    D --> E["Check RAM, disk, user, file limits, storage"]
    E --> F{"Sufficient evidence and compatible?"}
    F -->|Yes| G["PASS: allow trial installation in staging"]
    F -->|Missing data| H["NEEDS_VERIFICATION: verify docs/manifest/runtime"]
    F -->|No| I["BLOCKED: change version, package, or infrastructure"]
```

## 2. Key Java Milestones by Version

Sonatype publishes the [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html). This document must be cross-referenced with the target version's release notes, especially when using an **external Java** (`external JVM`). Key operational milestones include:

| Nexus Repository Line | Java to Verify | Operational Notes |
|---|---|---|
| **3.70.x and earlier** | Java 8/11 generations or other Java depending on version, database, and official matrix | Many legacy installations still use OrientDB. Do not assume the newest Java automatically works with older versions |
| **3.71.x–3.86.x** | **Java 17** per the support matrix | Releases in this range have passed the milestone dropping Java 8/11 support. Check both package type and Java selected at startup |
| **3.87.0 and later** | **Java 21** | Official installers and images from 3.87.0 bundle Java 21. If using an external JVM, ensure it matches the release compatibility matrix |

The rows above are **milestones to guide verification**, not a replacement for the detailed matrix. For example, the 3.69/3.70 group has differences depending on the database and Java 17 support; when migrating older systems, read the matrix for **both the exact source and target versions**.

Another notable change: starting from **3.78.0**, official distributions began bundling the recommended runtime. From **3.87.0**, official installers and images include **Java 21**. Therefore, running `java -version` in the host terminal **does not by itself prove** that Nexus uses that Java. Refer to [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) and the [3.87.0 release notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html).

### When do you need to install Java on the host?

- **Distribution with bundled runtime:** usually no additional system Java needs to be installed just to run Nexus. You still must verify the bundled runtime and any override options.
- **Distribution using an external JVM:** select a JDK/JRE supported by Sonatype for the specific Nexus version, matching the CPU/OS architecture. Do not infer from the interactive shell's `JAVA_HOME`.
- **Container from official image:** Java runs **inside the image**; `java -version` on the Docker host only describes the host's Java and is usually unrelated.
- **Custom image or self-built container:** verifying Java, OS libraries, base image, CPU architecture, and startup mechanism is the responsibility of the image-building team.

### Three "Java versions" commonly confused

1. **Java installed in the OS**: the output of `java -version` or `JAVA_HOME`.
2. **Java running Nexus**: the runtime **actually selected** by the launcher/service/container. This value determines server compatibility.
3. **Java used by Maven/Gradle pipelines**: the JDK used by CI to compile code, which can be Java 8/17/21 depending on the project. It **does not need the same major version** as the Java running Nexus, as long as the artifact/package manager and plugins meet the build requirements.

For example, a CI build using Java 17 can publish a JAR file to a Maven hosted repository on Nexus running Java 21. Nexus manages artifacts and metadata; it normally does not execute the uploaded application bytecode. Installing Java 21 for Nexus also **does not automatically upgrade the JDK on a Jenkins runner**.

## 3. Checking Operating System and CPU Architecture

The [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html) documentation lists **Linux, Windows, and macOS** as supported OS families. However, not every distribution, OS version, CPU build, or installation package has the same level of support. Sonatype's [Download](https://help.sonatype.com/en/download.html) page distinguishes native packages, including:

| Environment | Architecture String to Look For | Key Notes |
|---|---|---|
| Linux Intel/AMD 64-bit | `x86_64` / `amd64` | Choose **Linux x86-64**, not Windows or macOS archives |
| Linux ARM 64-bit | `aarch64` / `arm64` | Choose **Linux AArch64**, verify package availability for the exact version |
| Windows Intel/AMD 64-bit | `x86_64` / `amd64` | Use the Windows x86-64 distribution released for that version |
| macOS Intel 64-bit | `x86_64` | Use the corresponding macOS Intel package |
| macOS Apple silicon | `arm64` / `aarch64` | Use the macOS ARM64/AArch64 package when available; do not mistakenly use a Unix/Linux archive |
| Docker/Kubernetes | `linux/amd64` or `linux/arm64` | Check the manifest **of the specific image tag** and the actual node platform |

The official `sonatype/nexus3` image is currently published as multi-platform for **`linux/amd64`** and **`linux/arm64`** on current tag lines, but you must verify when using older tags, forks, or registry mirrors. This is a **Linux container image**, not a Windows container image. See [Sonatype Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) and [Docker Hub tags](https://hub.docker.com/r/sonatype/nexus3/tags).

CPU architecture is reported by tools under several names:

| Observed Value | Interpretation |
|---|---|
| `x86_64` in `uname -m` | 64-bit Intel/AMD CPU, typically matches Docker `linux/amd64` |
| `aarch64` or `arm64` | 64-bit ARM CPU, typically matches Docker `linux/arm64` |
| `i386` / `i686` | 32-bit environment; unusable when packages require 64-bit |
| `armv7l` | 32-bit ARM; not ARM64 |

**Instruction-set compatibility is more than just the CPU name.** Verify that the OS is 64-bit, the image/native package has a matching build, Java matches the architecture, and runtime libraries are compatible. An Apple silicon machine running Docker Desktop uses a Linux VM/container; a `linux/arm64` image does not mean the application is using a macOS native binary. Do not rely on emulation for production without proper testing and support verification.

## 4. Gathering Evidence on Linux

Run the **read-only** commands below on the VM/bare-metal host or the intended Docker host. Results characterize the host; for containers, also perform the image checks in Section 7.

### 4.1. OS, kernel, CPU

```bash
uname -s
uname -r
uname -m
getconf LONG_BIT
cat /etc/os-release
```

Explanation:

- `uname -s`: kernel family; `Linux` is standard.
- `uname -r`: kernel release, used to cross-check container/runtime requirements if needed.
- `uname -m`: machine architecture, e.g., `x86_64` or `aarch64`.
- `getconf LONG_BIT`: bitness of the current userland environment; typically must be `64`.
- `/etc/os-release`: distribution ID, version, and name. Record the **exact release**, not just "Linux."

### 4.2. Java currently on PATH

```bash
command -v java || true
java -version
java -XshowSettings:properties -version 2>&1 |
  grep -E 'java\.home|java\.vendor|java\.version|os\.arch|sun\.arch\.data\.model'
```

Sample output may contain:

```text
java.version = 21.0.x
java.vendor = Eclipse Adoptium
os.arch = amd64
sun.arch.data.model = 64
```

This is **illustrative**; the Java patch number may differ. If `java` does not exist on `PATH` but you intend to use a Nexus package with bundled Java, inspect the launcher and distribution before concluding failure. If using an external JVM, record the **full version/patch, vendor, `java.home`, and architecture** against the compatibility matrix.

Do not rely solely on `JAVA_HOME`: systemd services, an operator's shell, and Docker containers may receive different environment variables.

### 4.3. CPU, RAM, disk, and file descriptors

```bash
nproc
free -h
df -h
df -i
id
ulimit -n
```

`free` and `nproc` are standard on Linux; minimal distributions may require equivalent commands. Specifically:

- **RAM**: must account for JVM heap, off-heap memory, OS page cache, and actual workload. Sonatype's sizing guide recommends budgeting capacity by profile; never allocate all host RAM to the JVM heap.
- **Disk**: artifact data from Maven, npm, and Docker can far exceed the Nexus application package size. Per System Requirements, keep **at least 4 GiB of free disk space**; production requirements are usually much higher depending on scale.
- **Inodes/quota**: `df -h` reports space but cannot rule out all filesystem errors; also check `df -i` and quotas if applicable.
- **File handles**: `ulimit -n` in a terminal reflects the current shell and **is not guaranteed** to be the service limit. Sonatype requires raising the open file descriptor limit on Linux/macOS.
- **Service account**: use a dedicated account with write permissions to the data directory and a valid shell; do not run Nexus as `root`.

If using systemd and the service already exists:

```bash
systemctl show nexus -p User -p Group -p LimitNOFILE -p MemoryMax
```

The name `nexus` is just an **example service name**; replace it with the actual unit name. `systemctl show` prints the effective unit configuration and helps catch cases where `ulimit` was changed in a shell while the service limit was overlooked.

## 5. Gathering Evidence on Windows

For native Windows installations, PowerShell helps inspect the environment before extracting or configuring the Windows Service:

```powershell
# Operating system information
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, OSArchitecture

# CPU and system architecture
Get-CimInstance Win32_Processor |
  Select-Object Name, AddressWidth, NumberOfLogicalProcessors

[Environment]::Is64BitOperatingSystem
[Environment]::Is64BitProcess

# Java from PATH (if present)
where.exe java
java -version

# RAM and drives
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory
Get-PSDrive -PSProvider FileSystem
```

`Is64BitOperatingSystem` must be cross-checked against the **Windows package architecture** published by the vendor. `Is64BitProcess` only indicates whether PowerShell is running 32-bit or 64-bit, not direct evidence about Nexus. If multiple Java installations exist on the OS, `where.exe java` reveals the `PATH` order, though the Nexus launcher may still choose another runtime.

Windows on ARM, environments running under compatibility layers, or Windows packages for the wrong CPU must be treated as **unverified** until checked against the Download/System Requirements page for the exact Nexus version. Do not rely solely on the fact that a JVM can launch under emulation.

For a Windows Service, check the **service logon account**, data directory location, filesystem permissions, and the Java runtime actually used by the service. An administrator's PowerShell session may have a different `JAVA_HOME` than the service environment.

## 6. Gathering Evidence on macOS

On Intel or Apple silicon macOS:

```bash
sw_vers
uname -s
uname -m
sysctl -n hw.memsize
df -h
ulimit -n

command -v java || true
java -version
/usr/libexec/java_home -V
```

`uname -m` typically displays `x86_64` on Intel or `arm64` on Apple silicon. If running a terminal via Rosetta or using a native distribution for a different CPU, verify the architecture **of the actual Nexus process and installation package**, not just the hardware model. `/usr/libexec/java_home -V` lists Java runtimes discovered by macOS, though when Nexus uses a bundled runtime this list may not include the service's Java.

Do not use a Linux archive directly on macOS simply because both have a Unix shell. With packaging, runtime, and native library changes across OSes, you must use the correct OS-specific build.

## 7. Checking Docker Images and Kubernetes Nodes

When using Docker, **at least three architectures** must be distinguished: the host machine architecture, the published image platforms, and the actual container platform. With Kubernetes, there is also the node selected by the scheduler for the Pod.

### Docker: verify tag and manifest

```bash
# Replace 3.x.y with the version tag approved by your team.
docker buildx imagetools inspect sonatype/nexus3:3.x.y

# If buildx is unavailable, you can try:
docker manifest inspect sonatype/nexus3:3.x.y
```

Manifest inspection commands require network access to the registry and may require registry read permissions. Look for `os` and `architecture` values such as `linux/amd64` or `linux/arm64`. **Do not infer backward** that all historical tags support both architectures just because newer tags are multi-arch.

After pulling the image into a test environment:

```bash
docker image inspect sonatype/nexus3:3.x.y \
  --format 'Image={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

This shows information for the image **currently stored locally**, which may be one platform variant selected from a manifest list. Once the container is running, use `docker inspect <container-name>` to verify the actual image ID/digest used by the workload. Manifest support for the desired architecture is not enough if a custom image, entrypoint, or volume has issues.

### Java inside the container

Official Nexus images include the application runtime; check startup logs, image configuration, or the in-container process to confirm the effective Java version. If the image provides `java` on `PATH`:

```bash
docker exec <nexus-container> java -version
```

This command is a **conditional check**: some minimal images may not put `java` on `PATH` even though the runtime exists at another path. Cross-reference the image documentation/configuration and logs rather than treating `command not found` as proof that Java is missing.

Do not test Nexus with the `latest` tag and use that result to certify the specific version tag you intend to deploy. Testing against the **exact tag/digest and exact platform** is required.

### Kubernetes: check nodes and where the Pod is scheduled

```bash
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,OS:.status.nodeInfo.operatingSystem,ARCH:.status.nodeInfo.architecture,KERNEL:.status.nodeInfo.kernelVersion

kubectl get pods -n <namespace> -o wide
```

For example, if a node reports `arm64` while the image is published only as `linux/amd64`, the Pod may fail to pull or run. If the cluster contains both `amd64` and `arm64` nodes, ensure the image works on all eligible nodes; check node selectors, affinity rules, and the architectures available in any internal registry mirror.

Errors like `ImagePullBackOff`, `ErrImagePull`, and `exec format error` can have **multiple causes**, from registry permissions to architecture mismatches. Read `kubectl describe pod` and events before drawing conclusions. Platform error messages are more reliable than guessing from node labels.

## 8. Determining Which Java the Nexus Process Actually Runs

Common variables and configuration paths to check by release and deployment type are `JAVA_HOME`, `APP_JAVA_HOME`, `INSTALL4J_JAVA_HOME_OVERRIDE`, and launcher/installer configurations. Not every release uses all of these variables, and precedence may vary. Consult the [Java upgrade guide](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html) for the target version.

For **Nexus running on Linux**, locate the JVM process:

```bash
pgrep -af java
```

Select the exact Nexus PID after cross-checking with the service or container. With an illustrative PID `12345`:

```bash
readlink -f /proc/12345/exe
tr '\0' '\n' < /proc/12345/environ |
  grep -E '^(APP_JAVA_HOME|INSTALL4J_JAVA_HOME_OVERRIDE|JAVA_HOME)='
```

Reading `/proc/<pid>` may be restricted by OS permissions. The filter above only prints Java-related variables; **do not** print or share the entire environment because it may contain passwords, CI tokens, or connection keys. `/proc/<pid>/exe` is Linux-specific and may return an in-container path; in Kubernetes, inspect inside the appropriate namespace/container.

What to confirm:

| Checkpoint | Example Evidence | Conclusion |
|---|---|---|
| Nexus release | UI About / System Information, release package | Identifies the required Java major version |
| Selected JVM | Executable/runtime path or startup logs | Confirms the Java used by the **service** |
| Java major/patch | Runtime version, logs, bundled JDK info | Matches against the Java Compatibility Matrix |
| JVM architecture | `os.arch`, binary platform, image architecture | Matches OS and CPU |
| Truststore on upgrade | Trusted certificate configuration applied to the new runtime | LDAP, proxy upstreams, SSO/TLS avoid certificate errors |

**Example of a change when upgrading from pre-3.87 to 3.87+:** official packages switch to bundled Java 21. Internal certificates previously imported directly into the old JVM's truststore **do not automatically carry over** to the new default truststore. This can break HTTPS connections to Maven/npm upstreams or LDAP even though Nexus starts cleanly. Plan to audit and import certificates following the official guide; never disable TLS verification to mask errors. See [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html).

## 9. OS Conditions Directly Tied to Installation

Having the right Java version and CPU does not automatically mean the server is ready. Gather evidence for these items as well:

| Item | Check | Impact If Missed |
|---|---|---|
| Supported OS | OS family, release, patch, package architecture, EOL policy | No matching distribution or lack of vendor support during incidents |
| OS permissions | Dedicated user, valid shell, write access to app/data/log | Nexus fails to write data, service errors, or elevated risk if running as root |
| File descriptors | Process/service `ulimit` or container limits | File handle exhaustion, request failures, and potential data corruption |
| RAM and CPU | Actual capacity, resource limits, load profile | JVM OOM, long GC pauses, degraded Maven/npm/Docker throughput |
| Disk | Free space, filesystem, inodes, write permissions | Cannot download/cache/publish; risk of database impact |
| Storage | Work directory, blob store, latency, durability, backup | Slow Nexus performance, difficult recovery, or storage constraint violations |
| Network and TLS | DNS, proxy, ports, certificate trust, upstreams | Proxy repositories cannot reach external registries |
| Database | Embedded/external by version and deployment architecture | Newer versions incompatible with legacy data; migration required |

Sonatype recommends using a **dedicated OS account for Nexus**, never running as `root`, and raising file handle limits as required. Artifact repositories can open many concurrent connections and files; filesystem capacity and actual I/O are often just as critical as CPU.

For **upgrades** in particular: milestone **3.71.0** removed OrientDB support and requires planning migration to H2/PostgreSQL; upgrading Java or replacing the installer package alone does not replace data migration. Refer to [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html). This version-dependent gate must be in the checklist whenever the target server is not a fresh installation.

### Example: small-scale vs. production sizing

A machine used for learning and a machine serving as a production registry cannot use the same RAM/disk numbers. Per [System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html), Sonatype sizing guidance groups deployments by load profile and requires leaving RAM headroom for the OS. In production, estimate artifact count, build velocity, concurrent jobs, Docker pull traffic, retention windows, blob store growth rate, and recovery objectives.

**Do not treat specifications in old blog posts as official minimums.** With low load, the minimum needed merely to boot differs from the resources needed for stable CI/CD operations. Size according to the documentation for your **running edition/version/architecture** and benchmark in staging before allowing production publishing.

## 10. Pre-Installation Decision Matrix

The examples below illustrate how to evaluate conditions; **they are not measurements of an existing system**.

| Scenario | Analysis | Decision |
|---|---|---|
| Linux `x86_64`, official Nexus 3.87+ x86-64 package, bundled Java 21, RAM/disk meet design | OS/CPU/runtime match assumptions; still verify permissions and storage | **Conditional PASS** |
| Linux `aarch64`, `sonatype/nexus3` image with `linux/arm64` manifest for exact tag | Image matches platform; verify pull/start and node limits | **Conditional PASS** |
| Linux `aarch64`, image only has `linux/amd64` on selected tag | No native compatible image for the node | **BLOCKED**; pick an arm64-capable image/tag or an amd64 node |
| Nexus 3.87+ configured to use external Java 17 | Java major mismatches Java 21 requirement | **BLOCKED**; use bundled Java 21 or a supported JVM |
| Nexus 3.86 on host with Java 21, unclear bundled/launcher setup | Host `java -version` does not prove service JVM | **NEEDS_VERIFICATION** |
| Windows ARM64, only Windows x86-64 native installer found | No evidence of native Windows ARM64 package | **NEEDS_VERIFICATION**; do not assume emulation is supported |
| Correct Java, but data volume nearly full and service lacks write permission | Operational requirements unmet despite compatible runtime | **BLOCKED** |
| Kubernetes cluster with `amd64`/`arm64` nodes, image verified for both, suitable storage | Still needs pull/start smoke test on scheduled nodes | **PASS after smoke test** |

Note: `PASS` here only means **ready for trial installation**; you must verify application startup, authentication, repositories, upstream connectivity, and backup/restore before declaring production readiness.

## 11. Common Errors and Troubleshooting Analysis

| Symptom | Likely Causes to Check | Verification and Remediation |
|---|---|---|
| `UnsupportedClassVersionError` or class version error | Java runtime too old or incompatible with application code | Identify the JVM used by the service and check the version matrix |
| `exec format error` on container start | Image or binary does not match CPU architecture | Check `uname -m`, `docker manifest inspect`, Pod/node platform |
| `java: command not found` on Docker host | Host lacks Java, while image may bundle its own | Inspect the actual image/runtime before concluding failure |
| `java -version` looks right but Nexus fails to start | Service uses another Java, wrong permissions, or config errors | Check launcher, `APP_JAVA_HOME`/override, unit, and startup logs |
| `Permission denied` on data/work directory | Service account or container UID lacks write access | Check ownership, mounts/volumes, `runAsUser`, filesystem permissions |
| JVM `OutOfMemoryError` or Pod `OOMKilled` | Insufficient RAM, improper heap or resource limits | Compare heap and memory limits, workload, logs, and metrics |
| `Too many open files` | Low file descriptor limit | Check the **actual process** limit, systemd/container config, and load demand |
| Nexus boots but proxy repo fails TLS | New runtime/truststore missing internal CA certificates | Check certificate chain and active truststore; import valid CA |
| Image pull failure | Wrong tag, missing platform, registry auth, or network | Check events/pull errors; verify tag, digest, manifest, and registry |
| Service cannot access DB or old data | DB version/migration incomplete during Nexus upgrade | Follow upgrade/migration docs for the source/target version milestone |
| Maven/npm/Docker cannot download artifacts after install | Ports, DNS, TLS, reverse proxy, permissions, or repo config | Test each client individually against the configured Nexus endpoint |

**Distinguish installation errors from package manager errors:** when the Nexus UI opens but Maven/npm/Docker fail to resolve artifacts, the cause may lie in repository configuration, credentials, or reverse proxy rules. Do not blame the Java version if the JVM process and health checks are healthy.

## 12. Complete End-to-End Preflight Workflow

**Scenario:** A DevOps team needs to deploy Nexus Repository for three ecosystems—Maven, npm, and Docker—running in containers on a Kubernetes cluster with both `amd64` and `arm64` nodes. Once installed, Nexus will provide hosted repositories for CI publishing, proxy repositories to cache upstreams, and group repositories for application teams to download dependencies. The team also plans to configure retention policies, access controls, and backups.

### Step A — Lock down version and download source

Fill in:

```text
TARGET_PRODUCT    = Sonatype Nexus Repository (self-hosted)
TARGET_VERSION    = <exact-version>
EDITION           = <community/pro/...>
DEPLOYMENT        = <native/docker/kubernetes>
PACKAGE_OR_IMAGE  = <exact-filename-or-tag>
IMAGE_DIGEST      = <sha256... if using image>
REFERENCE_DOCS    = <system-requirements + java-matrix + release-notes>
```

At the end of this step, anyone else should be able to fetch the exact chosen artifact; no vague values like "latest Nexus" remain.

### Step B — Verify OS and architecture

On the appropriate host/container node, record `uname -s`, `uname -m`, `/etc/os-release`, and `getconf LONG_BIT`; on Windows/macOS use the commands in Sections 5–6. For Kubernetes, list all nodes and architectures and cross-check with the image manifest for the exact tag.

**Pass criterion:** the package or image has a build matching the chosen OS/CPU without relying on unverified emulation.

### Step C — Determine effective Java

Check the Java matrix for **TARGET_VERSION**, then confirm whether Java comes from a bundled runtime or an external JVM. If using an external JVM, record the full `java.version`, `java.home`, vendor, and `os.arch`. If bundled, record the image/installer package and post-startup JVM inspection results.

**Pass criterion:** the actual Java running Nexus matches Sonatype's compatibility matrix and is configured to persist reliably across reboots/rollouts.

### Step D — Verify operational readiness

Cross-check CPU, RAM, filesystem capacity, disk speed, user/permissions, file limits, network/TLS, database, and backup strategy against System Requirements and expected load. Document each storage area: installation directory, working/data directory, blob store, database, and backup location.

**Pass criterion:** the platform has sufficient resources and permissions for the expected workload, with a plan for storage saturation or node failure.

### Step E — Smoke test in staging

Once approved for staging installation:

1. Start the **exact version, image digest, and architecture** intended for use.
2. Verify the process does not crash-loop, logs confirm startup completion, and health checks and Nexus version match.
3. Confirm the actual bundled/external Java, RAM limits, and file descriptors.
4. Test **reading** a Maven dependency, an npm package, and a Docker manifest through the configured repositories.
5. Test **publishing** with a CI account into a staging hosted repository, re-read the artifact, and verify checksum/digest.
6. Verify read-only permissions, planned retention policies, upstream connectivity, and the backup/restore mechanism for your deployment architecture.

### Step F — Document the preflight report

| Item | Evidence to Store | Status |
|---|---|---|
| Nexus version and release notes | Build/edition, download source, checksum/digest | PASS / BLOCKED / NEEDS_VERIFICATION |
| OS | Distro, version, kernel, and support status | PASS / BLOCKED / NEEDS_VERIFICATION |
| CPU architecture | `uname -m` / Windows Architecture / node architecture | PASS / BLOCKED / NEEDS_VERIFICATION |
| Package/image platform | Package file, Docker manifest, tag/digest | PASS / BLOCKED / NEEDS_VERIFICATION |
| Java runtime | Java Compatibility Matrix, bundled/external, actual runtime | PASS / BLOCKED / NEEDS_VERIFICATION |
| RAM/CPU/disk | Host measurement commands and workload resource limits | PASS / BLOCKED / NEEDS_VERIFICATION |
| OS permissions and file limits | User/UID, ownership, service/container limits | PASS / BLOCKED / NEEDS_VERIFICATION |
| Storage/DB and backup | Volume, blob store, DB, restore-test plan | PASS / BLOCKED / NEEDS_VERIFICATION |
| Maven/npm/Docker smoke test | Redacted logs (no credentials), URLs, and status codes | PASS / BLOCKED / NEEDS_VERIFICATION |

Never mark `PASS` without real evidence, especially for image architecture and the running Java version. If a step depends on unverified version-specific documentation, mark `NEEDS_VERIFICATION` to block promotion to production until resolved.

## 13. Pre-Production Checklist

- [ ] Exact Nexus version, edition, distribution channel, tag/digest, and release notes recorded.
- [ ] OS, kernel, distribution, CPU architecture, and corresponding installation package type verified.
- [ ] Java milestones verified for the target version, distinguishing bundled vs. external JVM.
- [ ] **Actual** JVM used by the Nexus service/container verified; not relying solely on host `java -version`.
- [ ] Docker manifest and node architecture verified for container/Kubernetes deployments.
- [ ] CPU, RAM, disk, inodes/file descriptors, service user, and data write permissions evaluated.
- [ ] Database, storage layout, backup/restore, and upgrade migration gates cross-checked.
- [ ] TLS/DNS/ports/proxies prepared for Nexus serving Maven, npm, and Docker registries.
- [ ] Staging smoke tests completed with test artifacts, proper CI permissions, and recoverable data.
- [ ] Preflight report archived with status, evidence, reviewer, and verification timestamp.

## 14. Self-Assessment Questions

1. A Linux server runs `aarch64`, while a Docker tag only has a `linux/amd64` manifest. What needs to change to meet requirements?
2. The host reports `java -version` as Java 17, but Nexus 3.87+ runs via the official image. Can you conclude Nexus uses Java 17? What additional evidence is needed?
3. Why can a Nexus server running Java 21 still store and distribute artifacts built by CI using Java 8/17?
4. A Windows Service fails to start even though Java 21 is in the administrator account's `PATH`. Why is `java -version` from that account insufficient to diagnose the issue?
5. When upgrading a Nexus instance running OrientDB from an older release to 3.87+, why are swapping Java and the installer insufficient? Name the reference documents/version gates to check.
6. A Kubernetes cluster has both `amd64` and `arm64` nodes. Describe how to verify that the same Nexus image tag can run on all nodes where the Pod might be scheduled.

## 15. References and Keeping Information Current

Official sources to review before every installation or upgrade (verified for this lesson on **2026-11-30**):

1. [Sonatype Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): OS, Java, sizing, disk, file handles, storage, and operational prerequisites.
2. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html): supported Java versions for each Nexus Repository range.
3. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled runtime, external Java, and override configuration.
4. [Sonatype Nexus Repository 3.87.0 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-87-0-release-notes.html): Java 21 transition milestone.
5. [Download Nexus Repository](https://help.sonatype.com/en/download.html): native files by OS and CPU architecture.
6. [Sonatype Container Deployment](https://help.sonatype.com/en/cloud-deployments.html) and [Docker Hub image tags](https://hub.docker.com/r/sonatype/nexus3/tags): Linux `amd64`/`arm64` platforms and image tags.
7. [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): changes required when crossing release milestones, including the Java truststore.

**Takeaway:** An environment meets installation requirements when **Nexus version + distribution package + OS + CPU architecture + actual Java runtime + operational prerequisites** have all been verified together. Archiving preflight evidence helps DevOps teams prevent startup failures, keep Maven/npm/Docker registries stable, and assess risk before every upgrade.
