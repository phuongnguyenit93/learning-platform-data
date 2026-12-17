# Reproducing the Runtime Environment to Investigate Target-Only Failures

> **Chapter:** Packaging and Compatibility
> **Scope:** Runtime of programs and software in general, independent of programming languages. This lesson guides collecting, describing, and recreating target-machine execution conditions to investigate bugs that do not appear in the development environment.

## 1. Why Do Bugs Appear Only on the Target Machine?

A program may run steadily on a development machine yet fail when deployed elsewhere. Identical source code does not mean an identical execution environment. The target machine can differ in operating system, kernel, CPU architecture, runtime, system libraries, dependencies, configuration, environment variables, execution account, permissions, filesystem, locale, timezone, DNS, certificates, clock, or resource limits.

Failures can manifest in many ways:

- The program fails to start due to a missing library or wrong binary architecture.
- Only one operation fails because the target account lacks file or socket permissions.
- Results differ because locale, timezone, encoding, or file ordering differs.
- Timeouts occur only on the target machine due to differing DNS, routes, proxies, firewalls, or latency.
- Failures appear only after long runs due to differing resource limits, file descriptors, threads, memory, or disk.
- The program works in a terminal yet fails when run as a service due to differing working directory, environment, or identity.
- Failures occur only after deployment because actual artifacts, dependencies, or configuration differ from what was tested.

**Runtime environment reproduction** is the process of describing and rebuilding the execution conditions affecting a program so a bug can be reproduced in a controlled way.

The goal is not necessarily bit-for-bit replication of the entire target machine. The goal is identifying and recreating the conditions relevant to the failure, preserving evidence of artifacts and configuration, and narrowing differences until reproduction is reliable.

After this lesson, you should be able to:

1. Distinguish build reproduction, artifact reproduction, and runtime environment reproduction.
2. Enumerate environmental dimensions that can alter program behavior.
3. Safely collect target machine information without leaking secrets.
4. Package artifacts and dependencies with verifiable identifiers.
5. Create equivalent environments using suitable VMs, containers, or test machines.
6. Compare dev and target layer by layer to isolate the failure-inducing difference.
7. Build diagnostic bundles and repeatable reproduction procedures.

## 2. Three Concepts to Distinguish

### 2.1. Reproducible Build

A reproducible build is the ability to generate identical artifacts from defined inputs and build procedures. This helps verify which source and toolchain produced a binary/package.

A reproducible build does not guarantee the artifact behaves identically on every machine. Runtime, OS, drivers, config, permissions, and external dependencies can still differ.

### 2.2. Artifact Parity

Artifact parity means the test environment and target machine use the exact released artifact, or an artifact proven equivalent. If development runs a locally built binary while production runs a package that was stripped, signed, patched, or bundled with different dependencies, test results may not reflect the release.

Test the actual artifact to be deployed, identified by version, build ID, or digest.

### 2.3. Environment Parity and Environment Reproduction

Environment parity is the degree of similarity between the test environment and target environment. Environment reproduction is the act of rebuilding required conditions to reproduce behavior.

Exact identity everywhere is not always needed. If a bug depends on file permissions, recreate only the relevant identity and permissions; if a bug depends on kernel or drivers, use an environment with matching kernel/drivers. Reproduction scope must be driven by hypotheses and evidence.

## 3. Layered Model of the Runtime Environment

The execution environment can be viewed as a stack of interconnected layers:

~~~mermaid
flowchart TD
    A[Artifact and package] --> B[Runtime and dependencies]
    B --> C[OS, kernel, ABI, and system libraries]
    C --> D[Identity, permissions, and filesystem]
    D --> E[Config, environment, and secrets]
    E --> F[Network, DNS, clock, and locale]
    F --> G[CPU, memory, storage, and resource limits]
    G --> H[Application and observed behavior]
    I[VM / container / host platform] --> C
    I --> G
~~~

Layers are not completely independent. For example, containers share the host kernel; VMs have their own guest kernel yet still depend on the hypervisor and host hardware. An environment variable can change loader search paths, proxies, or locales, thereby altering dependencies or network behavior.

### 3.1. Narrow the Scope of Impact

Before building an environment, ask at which stage the failure occurs: build, package install, process startup, module loading, request handling, shutdown, or recovery. The failing stage narrows which layers to examine.

### 3.2. Distinguish Essential Differences from Incidental Differences

Do not copy every target detail mechanically. Hostname, user ID, or IP address may not matter to the bug; yet if the program uses them in policies, paths, certificates, or service discovery, they become part of the reproduction conditions.

## 4. Environmental Dimensions to Inspect

| Dimension | Differences that can cause bugs |
|---|---|
| OS and kernel | System calls, kernel behavior, permission model, drivers |
| CPU architecture | Instruction set, word size, alignment, endianness |
| ABI and loader | Calling conventions, symbols, binary format, shared libraries |
| Runtime | Runtime version, GC, memory model, features, or policies |
| Dependencies | Library versions, transitive dependencies, plugins |
| Configuration | Config files, defaults, feature flags, paths |
| Environment | Environment variables, working directory, startup arguments |
| Identity and permissions | User/group, ACLs, capabilities, tokens, service account |
| Filesystem | Case sensitivity, path separators, mounts, symlinks, quotas |
| Locale and time | Encoding, collation, timezone, clock, daylight saving |
| Network | DNS, proxies, routing, firewalls, TLS, service discovery |
| Resource limits | CPU, memory, process, thread, handle, file descriptor |
| Devices and host | GPU, storage controller, NIC, firmware, hypervisor |
| Operational policy | Service manager, sandbox, security policy, startup order |

This list is a starting point. Only relevant dimensions need detailed reproduction; however, record checked dimensions and why others were excluded.

## 5. Collecting Target Machine Information

Before modifying the target machine, capture a structured environmental snapshot. Record timestamp, application version, build ID, host/VM/container identity as needed, and the source of each datum.

### 5.1. Platform Information

Record:

- OS distribution/edition and version.
- Kernel version and patch level.
- CPU architecture, word size, and required instruction features.
- ABI and binary format.
- Runtime, system libraries, and loader versions.
- Relevant drivers, firmware, and devices.
- VM/hypervisor or container runtime if present.
- Effective resource limits and quotas.

### 5.2. Process Information

Record command line, startup arguments, working directory, process owner, group, umask, shareable environment variables, open handles, and process/thread limits. If launched by a service manager, also capture the unit/service configuration and applied policies.

### 5.3. Dependency Inventory

Collect the list of actually loaded libraries/modules, package versions, artifact paths, and checksums where possible. What the package manager declares can differ from what the loader actually loaded, especially with plugins or lazily loaded libraries.

### 5.4. Configuration and Feature Flags

Record config files, config precedence order, defaults, feature flags, startup arguments, and values fetched from secret/config services. Clearly note which values are defaults and which are overridden on the target.

### 5.5. Network and Dependent Services

Record DNS resolvers, proxy modes, routes, firewall policies, endpoints/service discovery, TLS trust stores, certificate chains, and timeouts. Not all internal addresses belong in shared documents; use masked labels or references to a properly access-controlled configuration system.

### 5.6. Do Not Collect Raw Secrets

An environment snapshot can inadvertently capture passwords, access tokens, private keys, cookies, connection strings, or personal data. Never put these values into logs, tickets, or debug artifacts.

Replace secrets with variable names, credential types, provisioning sources, and irreversible fingerprints when comparison is needed. If test secrets are needed, issue dedicated least-privilege, short-lived test credentials; never copy production credentials to a development machine.

## 6. Creating an Environment Description

An environment manifest is a structured description of conditions needed to run the program. Store the manifest with the release or diagnostic bundle, versioned and owned.

Conceptual content example:

~~~yaml
application:
  version: "4.8.1"
  build_id: "build-2026-12-03.17"
  artifact_digest: "sha256:<digest>"
platform:
  os: "Linux distribution and release"
  kernel: "target kernel version"
  architecture: "x86_64"
runtime:
  name: "runtime family"
  version: "runtime version"
dependencies:
  manifest: "dependency-lock reference"
  image_digest: "sha256:<image-digest>"
execution:
  user: "service-account"
  working_directory: "/srv/application"
  timezone: "UTC"
  locale: "C.UTF-8"
limits:
  memory: "configured limit"
  cpu: "configured quota"
  open_files: "effective descriptor limit"
~~~

This is an illustrative example, not a standard schema for any specific platform. Do not place secrets in the manifest; reference only the secret manager or credential name.

### 6.1. Manifests Must Distinguish Intended from Actual

A deployment manifest may describe intended configuration, while a runtime snapshot captures actual state. Compare the two. For instance, an image may declare one dependency while the loader picks up another version from a host path; or a service declares timezone UTC while the process receives an overriding environment variable.

### 6.2. Record Source and Timestamp

Each value should carry its source: package metadata, OS query, runtime diagnostic, deployment manifest, or direct observation. Stale info may no longer hold after updates or restarts; timestamps help assess reliability.

## 7. Packaging Artifacts and Dependencies

One way to minimize environmental differences is packaging the application with its required dependencies within licensing and architectural bounds. However, a package cannot carry everything: kernel, drivers, firmware, identities, network policies, and certain system libraries are still provided by the target machine.

### 7.1. Packaging Forms

| Form | Typically packaged components | Remaining dependencies |
|---|---|---|
| Native package/installer | Binaries, resources, metadata, install scripts | OS, ABI, system libraries, service manager |
| Application bundle | Application and part of libraries/runtime | OS, kernel, drivers, permissions, and external services |
| Container image | Root filesystem, application, user-space dependencies | Host kernel, container runtime, CPU architecture, mounts, network, and limits |
| VM image | Guest OS, runtime, packages, and machine config | Hypervisor, virtual devices, host capacity, external network/services |
| Portable archive | Binaries/resources and selected dependencies | Loader, runtime, or system libraries required on the target machine |

No packaging form automatically guarantees compatibility across all platforms. Explicitly determine the boundary between bundled items and host-provided items.

### 7.2. Pin Dependencies and Store Lockfiles

Locking dependency versions prevents resolvers from picking a different version on the next deploy. Archive lockfiles or package manifests with the release, including package sources and checksums when supported by the ecosystem.

Version pinning does not replace inspecting the artifact. The same version may have different builds, distributor patches, or target architectures.

### 7.3. Artifact Digests and Signatures

Checksums or cryptographic digests verify that a received artifact matches released content. Digital signatures verify publisher origin per trust policy. During investigation, compare the digest of the package/image on the target against the tested release artifact.

Do not rely solely on filename or version strings, as those can match even when contents differ.

### 7.4. SBOM and Provenance

A Software Bill of Materials (SBOM) lists software components and dependencies inside an artifact. Build provenance records source origin, toolchain, workflow, and builder identity. These two pieces of evidence help spot unexpected dependencies, vulnerable versions, or artifacts not built by a trusted pipeline.

SBOM and provenance must bind to the exact artifact digest; a dependency list unlinked to a specific binary may not describe what is actually running.

### 7.5. Testing the Released Package

CI should install or run the produced package/image in the same manner as deployment. Do not test only in the build directory or on developer machines with pre-installed dependencies. Verify install, upgrade, startup, health checks, shutdown, permissions, and uninstall/rollback where applicable.

### 7.6. Do Not Arbitrarily Bundle Platform Components

Bundling a system library may resolve a missing dependency yet conflict with the OS loader, ABI, or policies. Kernel modules and drivers must generally match the kernel/firmware tightly. Follow the support model of the platform and vendor.

## 8. Configuration, Environment Variables, and Startup Contracts

Applications often receive configuration from multiple sources: files, command lines, environment variables, secret stores, service managers, registries, or control planes. Unclear precedence can cause the target machine to run with unexpected values.

### 8.1. Define Precedence Order

Deployment documentation should state config sources and override order. For example, a config file may specify a 5-second timeout while an environment variable or startup argument on the target overrides it to 500 milliseconds.

### 8.2. Working Directory and Relative Paths

Relative paths resolve against the process's working directory. Running manually in the project directory may succeed while launching via a service manager from another directory fails to locate config, certificates, or data files.

Define the working directory explicitly and use absolute paths for resources needing stable resolution.

### 8.3. Startup Arguments and the Service Manager

Record command line, user, group, working directory, environment, restart policy, dependency ordering, timeouts, and service resource limits. A service may receive a different environment than a login shell; never assume terminal environment variables pass intact to a daemon.

### 8.4. Defaults and Feature Flags

Defaults can change across versions. Record effective values rather than only explicitly configured keys. A feature flag may enable a code path only on the target machine; include flag states in the reproduction snapshot.

### 8.5. Secrets and Trust Material

Secrets, certificates, and trust stores can vary across machines. In manifests, record secret references, issuers, subjects, expiry, and appropriate fingerprints; never record private keys or tokens. Use test credentials to reproduce authentication errors unless investigation strictly requires a tightly controlled production environment.

## 9. Identity, Permissions, and Filesystems

Access is governed by the process's actual identity and policies on the target machine. A user may read a file during interactive login while a service account lacks that permission.

### 9.1. User, Group, and Service Identity

Record user/group or service account, supplementary groups, capabilities, tokens, and related policies. On some platforms, services run under dedicated sandboxes or security contexts, so identical usernames may not share identical effective privileges.

### 9.2. File Permissions and ACLs

Verify permissions along the entire path, not just the target file. The process needs traverse access on parent directories, read/write access on the file, and access to mounts or volumes. ACLs, mandatory access control, sandbox policies, or security labels can add constraints beyond ordinary mode bits.

### 9.3. Case Sensitivity and Path Semantics

A path may work on a case-insensitive filesystem yet fail on a case-sensitive filesystem. Path separators, reserved names, Unicode normalization, symlinks, hard links, and path length limits can also differ across OSes or filesystems.

### 9.4. Mounts, Volumes, and Quotas

The target machine may mount different directories, use read-only volumes, network filesystems, or distinct quotas. Inspect mount points, filesystem types, free bytes, inodes, ownership, and mount options. Inside containers, paths visible inside the namespace may not correspond directly to host paths.

### 9.5. Temporary Directories and File Locking

Temporary directories may differ or lack write permissions. File locking and rename semantics can also differ between local and network filesystems. If a bug involves locks, atomic renames, or file watchers, recreate the same filesystem type and mount options.

## 10. Locale, Encoding, Timezone, and Clock

Locale and time can alter how data is parsed, formatted, sorted, and compared.

### 10.1. Locale and Encoding

Locale can affect decimal separators, grouping, collation, case conversion, and date formats. Default encodings can differ across machines; filenames or non-ASCII data can be processed differently.

Record the process's effective locale and the encodings of terminal, files, and protocols. For data with explicit contracts, specify encodings and formats instead of relying on machine defaults.

### 10.2. Timezone and Daylight Saving

A timestamp rendered in local timezone can fall on a different calendar date on another machine. Daylight saving rules and timezone database versions can also differ. When reproducing time bugs, record the UTC instant, timezone ID, timezone database version if available, and applied conversion rules.

### 10.3. Wall Clock and Monotonic Clock

Wall clocks can be adjusted by NTP or administrative actions; monotonic clocks suit measuring durations because they are not expected to step backward like calendar clocks. Timeouts, retry delays, and durations should rely on clocks matching their intended semantics.

### 10.4. Clock Drift and Time Synchronization

The target machine may experience clock skew or unstable synchronization. This affects certificate expiry, token validity, distributed leases, log correlation, and timeouts. Record time synchronization status and estimated skew rather than saving only log timestamps.

## 11. Network, DNS, Proxies, and TLS

Two machines running the same binary can observe completely different networks. Firewalls, routing, DNS, proxies, NAT, service discovery, and egress policies can alter request paths.

### 11.1. DNS and Service Discovery

Record resolvers, search domains, DNS caches, TTLs, and how service endpoints are discovered. One hostname may resolve to multiple addresses or vary by subnet, region, and time.

When bugs occur periodically, inspect TTLs, caching, load balancing, and endpoint churn. Do not record just one current IP address and treat it as a static configuration.

### 11.2. Proxies, Routing, and Firewalls

Processes may pick up proxies from the environment or dedicated configuration. Dev machines may connect directly while targets must go through a proxy; conversely, a proxy may block protocols or TLS features the application needs.

Record proxy mode, routes, DNS paths, egress policies, firewall rules, and relevant network namespaces. When building a reproduction environment, open only required connections and preserve security boundaries.

### 11.3. TLS and Trust Stores

TLS depends on certificate chains, trust stores, hostname validation, cipher/protocol support, client certificates, and clocks. The same endpoint can succeed on one machine and fail on another due to differing trust stores or time.

For diagnostics, record issuer, subject, SAN, expiry, chain validation result, protocol version, and verification error. Never export private keys, session secrets, or credentials into diagnostic bundles.

### 11.4. Network Namespaces and Port Availability

Containers, VMs, and hosts can have different network namespaces, NAT, or port mappings. A port free on the host is not guaranteed free inside the process's namespace. Check bind addresses, listen interfaces, ephemeral port ranges, and socket limits.

## 12. Resource Limits and Devices

A target machine may show the same CPU/RAM counts yet enforce different effective limits. A container may face CPU throttling or memory cgroup caps; a service may have its own file descriptor limit; a VM may face hypervisor overcommit.

### 12.1. CPU and Scheduling

Record logical CPU count, affinity, quotas, throttling, priority, and contention levels. Visible CPU count does not always reflect sustained usable CPU capacity.

### 12.2. Memory and Process Limits

Record memory limits, swap policy, overcommit behavior, process/thread limits, and OOM events. Distinguish process/container memory limits from physical host RAM.

### 12.3. File Descriptors, Handles, and Threads

Check limits on open files, process counts, thread counts, handles, or kernel objects. A target machine may enforce lower soft limits than a development machine even within the same OS family.

### 12.4. GPUs, Accelerators, and Drivers

If a program uses GPUs or accelerators, record device model, driver version, runtime/SDK, compute capability, firmware, and device permissions. A container may see a device node yet lack the needed host driver or capabilities.

### 12.5. Hardware Features and Firmware

Instruction sets, virtualization features, entropy sources, secure boot, or firmware settings can affect startup and behavior. Recreate only relevant hardware traits; do not assume a VM accurately emulates every physical device bug.

## 13. Choosing How to Build the Reproduction Environment

The environment tool should match the layer suspected of causing the bug. Containers, VMs, and physical test machines solve different problems.

| Option | Suitable when | Limitations to know |
|---|---|---|
| Container | Differences in user-space, packages, runtime, config, and dependencies | Shares host kernel; does not fully reproduce kernel, drivers, or firmware |
| VM | Differences in guest OS/kernel, services, filesystems, and machine config | Virtual hardware may differ from host; passthrough/drivers have limits |
| Physical test machine | Bugs depending on NIC, GPU, firmware, devices, or hardware timing | Hard to snapshot, resource-intensive, requires managing physical state |
| Chroot/application bundle | Filesystem and user-space differences in certain cases | Not a full kernel or security boundary |

### 13.1. When Using Containers

Use images pinned by digest, lock packages, and set user, working directory, mounts, environment, networking, and resource limits matching the target. Run the same entrypoint and startup arguments. Never use a mutable tag as the sole image identifier.

Containers reproduce the root filesystem and user-space dependencies while using the host kernel. If the bug depends on kernel version, syscall behavior, drivers, or kernel modules, use a host with a matching kernel or a VM.

### 13.2. When Using VMs

Use versioned VM images, specifying OS/kernel, virtual device models, CPU compatibility, disk layout, service identity, and resource limits. Snapshots preserve state, though record whether the snapshot covers disk, memory, and device state.

VMs reproduce guest OSes better than containers yet do not guarantee identical firmware, CPU features, timing, or physical hardware. Bugs appearing only on a specific GPU/NIC may require physical hardware or corresponding device passthrough.

### 13.3. When Using Physical Test Machines

Use a machine with matching hardware model and firmware, managed as a test environment. Preserve OS image, drivers, BIOS/UEFI settings, and input data. Maintain a reset workflow so subsequent runs are unaffected by prior runs.

### 13.4. Choose the Minimum Necessary Fidelity

Start with the cheapest, most repeatable environment capable of reproducing the hypothesis. If it fails to reproduce, layer on kernel, identity, mounts, networking, resource limits, drivers, or hardware incrementally. Adding layers one by one reveals exactly which condition triggers the bug.

## 14. Controlled Bug Reproduction Process

A repeatable workflow should include:

1. Record the original failure: symptoms, timestamp, requests/inputs, logs, and conditions of occurrence.
2. Verify the artifact: actual version, build ID, digest, and dependencies.
3. Capture an environment snapshot on the target with sources and timestamps.
4. Formulate a hypothesis about which environmental layer may cause the bug.
5. Build the closest matching environment from manifest, image, or VM snapshot.
6. Use the exact same artifact and sanitized test data.
7. Re-run with the same command, identity, working directory, and resource limits.
8. Compare outcomes with the target machine and record discrepancies.
9. Vary one factor at a time to pinpoint the necessary condition for failure.
10. Package the reproduction recipe, evidence, and findings so others can re-run it.

### 14.1. Hold Inputs and Execution Path Constant

If inputs, command line, or request order change, you cannot tell whether differing results stem from the environment or from data. Save a minimal shareable input set, exact command, working directory, identity, and steps leading to failure.

### 14.2. Narrow Down by Varying One Factor at a Time

Once the bug reproduces, change one factor per run: runtime version, dependency, locale, permission, network route, or resource limit. Changing multiple factors simultaneously obscures which condition made the bug vanish.

You can use binary search over package versions or configuration sets when combinations are large, provided the artifact and baseline data stay fixed.

### 14.3. Distinguish Intermittent Failures

An intermittent bug may depend on race conditions, load, clock, DNS rotation, or resource pressure. Run repeatedly, record reproduction frequency, and retain telemetry from both passing and failing runs.

### 14.4. When Direct Access to the Target Machine Is Unavailable

If direct login or snapshot capture is impossible, ask operators to supply the manifest, redacted logs, package digests, runtime/OS metadata, and specific check outputs. Document which data was operator-supplied and when it was collected.

## 15. Comparing Development and Target Environments

Compare dimension by dimension instead of visually scanning two huge logs. A diff table should record dev value, target value, degree of difference, likely relevance, and evidence.

| Item | Dev | Target | Related to bug? | Evidence/notes |
|---|---|---|---|---|
| Artifact digest |  |  |  |  |
| OS/kernel |  |  |  |  |
| CPU architecture/features |  |  |  |  |
| Runtime/system libraries |  |  |  |  |
| Dependencies/loaded modules |  |  |  |  |
| Config/feature flags |  |  |  |  |
| User/group/permissions |  |  |  |  |
| Working directory/paths |  |  |  |  |
| Filesystem/mounts |  |  |  |  |
| Locale/timezone/clock |  |  |  |  |
| DNS/proxy/TLS |  |  |  |  |
| Resource limits/usage |  |  |  |  |
| Devices/drivers |  |  |  |  |

### 15.1. Classify Differences

Each difference can be classified as:

- **Known and expected:** intentional, documented difference.
- **Known but untested:** real difference whose compatibility has not been verified.
- **Unexpected:** diverges from manifest or deployment intent.
- **Unknown:** lacks sufficiently reliable data.

Prioritize investigating unexpected differences and those with a plausible causal link to symptoms.

### 15.2. Example Collection Commands on Linux

The commands below are Linux examples only; other OSes require equivalent tools. Run inside the exact process or service context whenever possible:

~~~sh
uname -a
cat /etc/os-release
id
pwd
ulimit -a
df -h
df -i
mount
~~~

To verify artifacts, use appropriate digest and binary inspection tools, for example:

~~~sh
sha256sum /path/to/application
file /path/to/application
readelf -h /path/to/application
~~~

Run dependency inspection tools only on trusted artifacts. Cross-check loader inspection results against the modules actually loaded by the process.

### 15.3. Do Not Dump the Full Environment Arbitrarily

Commands listing the entire environment can print secrets. Instead, collect only allowlisted keys, mask sensitive values, and record config sources. Likewise, do not print full process command lines if arguments can carry tokens or passwords.

### 15.4. Compare Actual State Against the Manifest

After building a dev-target diff, build a target-manifest diff. The second diff reveals whether the target is running the intended deployment or has drifted due to hotfixes, package updates, manual edits, or out-of-band changes.

## 16. Shareable Diagnostic Bundles

A diagnostic bundle is the minimal evidence package enabling others to understand and reproduce an incident. Bundles should be structured, versioned, timestamped, and include extraction/re-run instructions.

### 16.1. Recommended Contents

- Reproduction recipe: steps to run, command, sanitized inputs, and failure conditions.
- Artifact identity: version, build ID, digest, and release origin.
- Environment manifest: OS, kernel, architecture, runtime, dependencies, config, and limits.
- Dependency inventory/SBOM: relevant packages and modules.
- Logs: relevant time window, timestamps, and filtered correlation IDs.
- Metrics/traces: resource pressure, latency, queues, dependency calls, and errors.
- Crash dump or core dump if needed, protected under data policy.
- Environment diff: verified differences among dev, target, and manifest.
- Expected/actual results: expected behavior, observed behavior, and reproduction rate.

### 16.2. Collect Only Necessary Data

Do not include the entire filesystem, memory dumps, or historical logs unless needed. Memory dumps can contain passwords, tokens, user data, and request payloads. Generate them only for clear technical reasons, with strict access controls and retention limits.

### 16.3. Redaction and Data Minimization

Before sharing, remove or replace:

- Passwords, API keys, access tokens, cookies, and private keys.
- PII, customer data, and unnecessary business payloads.
- Internal addresses or sensitive topology when irrelevant.
- Authentication headers, connection strings, and queries holding private data.

Preserve enough structure and data types to reproduce the bug. For example, replace tokens with placeholders of matching length or format if length affects parsing; replace hostnames with consistent pseudonyms if routing logic must be checked.

### 16.4. Integrity and Access Control

Generate bundle checksums, record author and timestamp, and store in a location with clear access controls and retention. If the bundle contains approved sensitive data, use encrypted transfer channels and restrict recipients. Never send bundles over public channels.

### 16.5. Reproduction Recipes Must Be Independent of the Creator's Machine

Document prerequisites, environment setup, artifact installation, inputs, command, expected output, and cleanup. Do not depend on undocumented files or environment variables existing solely on the creator's machine.

## 17. Narrowing Scope by Symptom

Symptoms do not pinpoint a single cause, yet help choose which layer to inspect first:

| Symptom | Layer to inspect first | Indicative evidence |
|---|---|---|
| Fails to start, missing symbol/library | Artifact, architecture, ABI, loader, dependencies | Digest, binary metadata, loaded modules, loader error |
| Works in terminal, fails as service | Identity, working directory, environment, service policy | Effective user, command line, service config, file access result |
| Fails only on target filesystem | Path semantics, case sensitivity, ACLs, mounts, quotas, locks | Mount info, owner/ACLs, exact path, filesystem type |
| Different date/time output | Locale, timezone, clock, encoding | Locale snapshot, timezone ID, UTC timestamp, clock sync |
| DNS/TLS/connection timeout | DNS, proxies, routing, firewalls, trust store, clock | Resolver result, endpoint, certificate chain, network trace |
| Fails after long uptime | Resource limits, leaks, queues, dependency saturation | Memory/handle/thread trends, queue age, open connections |
| Fails only under high load | CPU/memory quotas, concurrency, contention, rate limits | Throttling, queue wait, p95/p99, resource pressure |
| Fails only with GPU or device | Drivers, firmware, device permissions, runtime/SDK | Device model, driver version, capabilities, and error codes |
| Random failures post-deploy | Artifact drift, rollout, config/feature flags, host variance | Build digest, deployment history, canary comparison |

### 17.1. Decision Flow

~~~mermaid
flowchart TD
    A[Bug appears only on target machine] --> B{At which stage does it fail?}
    B -->|Startup/load| C[Artifact, ABI, runtime, dependencies]
    B -->|Request/runtime| D[Config, identity, filesystem, network]
    B -->|Over time/under load| E[Resource limits, queues, concurrency, clock]
    C --> F[Compare manifest and artifact digest]
    D --> F
    E --> F
    F --> G[Build reproduction environment]
    G --> H{Reproduced?}
    H -->|Yes| I[Vary one variable and isolate failing condition]
    H -->|No| J[Add missing environmental layers or data]
    J --> G
~~~

Decision flows guide investigation; they do not replace evidence. A single symptom may involve multiple interacting layers—for instance, clock skew causing TLS failures, whose retries then create resource pressure.

## 18. Real-World Scenario: Works in Terminal, Fails as a Service

A file-processing application runs normally when an operator logs into the target machine and launches it manually. When the service manager auto-starts the application after reboot, the application reports missing configuration files and cannot reach an external service.

### 18.1. Comparing the Two Contexts

Investigation reveals:

- The manual command ran from the install directory, whereas the service's working directory was a system directory.
- The program used relative paths to locate config files and certificates.
- The manual process ran under the operator's account; the service ran under a restricted service account.
- The terminal environment had proxy and config variables; the service did not receive them.
- The service configuration had a restart policy, causing error logs to repeat on every restart.

### 18.2. Building the Reproduction

1. Use the exact package digest installed on the target machine.
2. Create a VM or test environment with matching OS/runtime and filesystem semantics.
3. Create a service account with equivalent permissions, without using production credentials.
4. Use the exact command line, working directory, environment allowlist, and resource limits.
5. Launch through the service manager or a harness accurately simulating the startup context.
6. Confirm the error reproduces, then vary one factor at a time: absolute paths, permissions, or proxy settings.

### 18.3. Fix and Verification

The application is configured with an explicit working directory, uses stable paths for config/certificates, and declares proxies via managed configuration. The service account is granted read access only to needed files. After fixing, test automatic startup, restarts, upgrades, and execution in the minimal context.

### 18.4. Completion Evidence

Archive before/after manifests, package digest, redacted service configuration, permission report, startup logs, and the reproduction recipe. This enables other teams to verify the bug is resolved within the same deployment context.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Same source code means identical runtime behavior. | OS, runtime, dependencies, config, and permissions can alter behavior. |
| A successful build proves the package runs on target. | Loader, ABI, system libraries, identity, and resource limits can still differ. |
| Containers recreate the entire target machine. | Containers typically share the host kernel and do not recreate drivers/firmware. |
| VMs are identical to physical hardware. | VMs provide virtual devices; timing, firmware, and some features may differ. |
| Comparing version strings is enough. | Verify digests, build IDs, actual dependencies, and target architecture. |
| The environment manifest is proof of actual runtime state. | Manifests describe intent; capture process/machine snapshots to confirm. |
| Running in a terminal is the same as running as a service. | User, group, working directory, environment, and policies can differ. |
| Copying the entire production environment is best for reproduction. | Minimize data and never copy production secrets into test environments. |
| Dumping the entire environment speeds up diagnosis. | Environments and command lines can contain tokens, passwords, or sensitive data. |
| Bug disappearing after changing several settings means root cause is found. | Vary one variable at a time and re-reproduce to confirm causality. |
| Snapshots always include all required state. | Snapshots may cover only disk or also include memory/device state depending on platform. |
| Failure to reproduce means the bug is gone. | Load, timing, networking, hardware, or input data may still be missing. |

## 20. Runtime Environment Reproduction Checklist

Before concluding you have reproduced the target machine environment, check:

1. Have symptoms, timestamp, inputs, and failure steps been recorded?
2. Does the running artifact match the version, build ID, and digest?
3. Does the tested package/image match the deployed artifact?
4. Are OS, kernel, architecture, and ABI recorded?
5. Are the runtime, system libraries, and actually loaded dependencies verified?
6. Are matching lockfiles, SBOM, or dependency inventories available?
7. Are config, feature flags, startup arguments, and effective defaults recorded?
8. Are working directory and service startup context equivalent?
9. Are user, group, capabilities, ACLs, and permissions equivalent?
10. Have filesystems, mounts, path semantics, and quotas been compared?
11. Have locale, encoding, timezone, and clock synchronization been checked?
12. Have DNS, proxies, routing, firewalls, TLS, and trust stores been checked?
13. Are CPU, memory, process, thread, handle, and I/O limits recorded?
14. Are relevant drivers, firmware, GPUs, or devices verified?
15. Was container, VM, or physical machine chosen according to the failing layer?
16. Does reproduction use the same command, inputs, identity, and resource limits?
17. Was each variable changed individually to confirm the failing condition?
18. Has the diagnostic bundle been scrubbed of secrets and unnecessary data?
19. Are checksums, timestamps, data sources, and the reproduction recipe included?
20. Were fixes re-tested across restarts, upgrades, and relevant load conditions?

## 21. Applied Exercises

### Exercise 1 — Binary Fails to Start

A package runs on a development machine, yet the target machine reports a missing symbol at startup. List the evidence to collect to distinguish wrong architecture, ABI mismatch, missing dependency, and loader search path.

### Exercise 2 — Works in Terminal, Fails as Service

An application reads its configuration file when launched manually yet cannot read it when run via the service manager. List the differences in identity, working directory, environment, and permissions to inspect.

### Exercise 3 — Filesystem Differences

An application opens a file successfully on a development machine yet fails on the target machine. The filenames differ only in uppercase/lowercase. Explain the cause and design a minimal reproduction.

### Exercise 4 — TLS Error

Against the same endpoint, only the target machine reports certificate verification failed. List the trust store, certificate chain, hostname, clock, and proxy factors to compare.

### Exercise 5 — Container or VM?

A bug occurs only when the program issues a syscall on the target machine's kernel. Explain why a container using a shared host kernel may not suffice to reproduce it, and when a VM or physical test machine should be used.

### Exercise 6 — Dependency Drift

The deployment manifest declares one library version, yet the running process loads a different version from a host path. Propose how to verify the artifact, loader path, and dependency inventory.

### Exercise 7 — Bug Appearing Only Under High Load

A service works fine under light requests yet fails at production peak. Plan how to reproduce resource limits, concurrency, queues, networking, and dependency latency without copying sensitive production data.

### Exercise 8 — Diagnostic Bundle

Design a diagnostic bundle to share with another team. List the artifact, manifest, logs, metrics, inputs, and reproduction recipe needed; specify which fields must be redacted or replaced with safe references.

## 22. Conclusion

Bugs appearing only on the target machine typically stem from differences across the entire execution environment, not solely from source code. Artifacts, runtimes, OS/ABI, dependencies, config, identity, filesystems, locales, clocks, networking, resource limits, and devices can all alter behavior.

A reliable reproduction workflow starts by verifying the exact artifact, capturing manifests and actual state, choosing an appropriate container/VM/test machine, holding inputs and startup context constant, and varying one factor at a time to pinpoint the failing condition. Diagnostic bundles must carry enough evidence for others to re-run while stripping secrets and unnecessary data. When environments are described and versioned, target-only bugs become comparable, reproducible, and verifiable cases rather than phenomena observable only on site.
