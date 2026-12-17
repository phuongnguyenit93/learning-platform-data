# Impact Checking When Updating OS Packages and Libraries

## 1. The problem: patching vulnerabilities without breaking workloads

A security advisory calls for updating **OpenSSL, glibc, ca-certificates, zlib**, a Python/Java/Node.js library, or a container base image. Changing a seemingly simple package can trigger shifts in APIs/ABIs, transitive dependencies, TLS, locales, timezones, startup, memory, or application behavior on Kubernetes. Conversely, delaying every update out of fear of regressions prolongs exposure to CVEs that already have patches.

Within the **DEVSECOPS_CONTAINER_SECURITY** module, container security must be governed end-to-end across **image design → build → vulnerability/SBOM scanning → signing and registry distribution → running Pods → runtime monitoring → incident response/remediation**. Therefore, the outcome of an update is not merely "a newer package version," but must answer all five questions together:

1. **Which security risk is reduced?** Does the vulnerability actually affect the deployed package and version; what does the vendor advisory confirm?
2. **Which components changed?** Base image digest, OS packages, runtime, app libraries, transitive dependencies, configuration, and Pod resources.
3. **Is compatibility preserved?** API/ABI, TLS, database, serialization, file permissions, CPU architecture, gVisor/seccomp, startup probes.
4. **What test evidence exists?** Unit/integration/contract/e2e, security scans, SBOM diffs, runtime tests, resource/SLO checks, and negative tests.
5. **Can it be released and reverted safely?** Immutable image by digest, canary/rolling updates, observability, rollout controls, and rollback.

This lesson belongs to the **Updates and Remediation** chapter, directly covering **"Impact Checking When Updating OS Packages and Libraries."** Rather than simply memorizing version-bump commands, learners must build an **impact record** to decide whether to promote, hold, remediate further, or accept time-bound risk.

### Learning objectives

After this lesson, learners can:

- Separate updates across **in-image OS packages**, **language-level dependencies**, **base images**, **runtime/kernel/node OS**, and **vulnerability DBs**.
- Inventory dependencies and provenance using SBOMs, package managers, lockfiles, image digests, app releases, and registry records.
- Verify CVE applicability, **vendor backports**, fix availability, severity, exploitability, and workload impact.
- Compare before/after package sets, remaining CVEs, and API/ABI changes; never treat a clean scan as proof the application is safe.
- Design clean Dockerfile rebuilds with clear sources/digests, proper cache behavior, and zero embedded secrets.
- Execute smoke/regression/negative/performance tests covering foundation packages, CA/TLS, encoding, timezones, libc, and app dependencies.
- Run offline dependency diff labs, Docker baseline/candidate labs, and Kubernetes canary/rollback drills in isolated namespaces.
- Build approval checklists, phased rollouts, monitoring, and incident remediation when a patch breaks an application.

**Safety boundaries:** Only run labs on authorized test hosts/containers or test Kubernetes clusters. Never update packages directly inside a running production Pod, alter node kernels/CRI, use `hostPath`/privileged/debug Pods, mount production registry/cloud credentials, or delete shared caches/images/namespaces. Images and CVEs in labs are illustrative only; substitute real verified digests and advisories outside the lab.

## 2. Understanding the exact layers that can be updated

~~~mermaid
flowchart TD
    SRC["Source + lockfiles"] --> DEP["Library dependencies"]
    BASE["Base image digest"] --> PKG["OS package set"]
    PKG --> IMG["Built OCI application image"]
    DEP --> IMG
    APP["Application code + config"] --> IMG
    IMG --> REG["Registry: signature/SBOM/provenance"]
    REG --> POD["Kubernetes Pod/container"]
    NODE["Node OS + kernel + CRI + CNI"] --> POD
    POD --> OBS["Metrics, logs, traces, runtime alerts"]
    OBS --> DEC["Impact decision + rollout/rollback"]
~~~

| Target | Examples | Where fixed | What to check |
| --- | --- | --- | --- |
| **OS package in image** | libc6, libssl, ca-certificates, tzdata, curl | Dockerfile/base image/rebuild | ABI, package advisory, image SBOM |
| **Language library** | Python urllib3, Node.js framework, Java logging library | Manifest/lockfile/build artifact | API contract, transitive graph, tests |
| **Language runtime** | Python, JVM, Node.js, Go toolchain | Build stage and/or runtime stage | Runtime compatibility, bytecode/native modules |
| **Base image** | Debian/Ubuntu/Alpine/distroless | `FROM` tag/digest | Distro release, libc, package names, CA/timezone |
| **Node OS/kernel** | Kernel, kubelet, containerd, CNI | Node maintenance/OS rollout, not Dockerfile | Node drain/compatibility/Pod disruption |
| **Security scanner DB** | Vendor advisories, GHSA/CVE feeds | Scanner database | Findings can change even when the image does not |
| **Container/K8s config** | seccomp, UID, probes, volume permissions, NetworkPolicy | PodSpec/admission/GitOps | App runs under restricted policies |
| **Artifact/registry metadata** | Signature, SBOM, provenance | CI signing/registry admission | Exact subject image digest and source traceability |

**Updating packages in a container image does not patch the node kernel**: containers share the host kernel or run inside sandboxes/VMs depending on the runtime. Conversely, upgrading kubelet/containerd/node OS does not replace vulnerable packages inside application images.

### 2.1. The first two questions before bumping versions

- **How is the package installed?** Debian dpkg/apt, Alpine apk, RPM/dnf, pip, npm, Maven/Gradle, Go modules, vendored source, copied binary, or static build.
- **Which package is actually present in the final artifact and executed?** The build stage may use a vulnerable tool absent from the runtime image; a package of the same name may exist in both the OS layer and a venv/application layer.

Never infer runtime composition solely from a **requirements.txt** or lockfile; reconcile against the SBOM/image filesystem, build outputs, static linking, and runtime dependency loading.

## 3. Baseline before changing: know exactly what is deployed

### 3.1. Release identity bundle

~~~text
Service: payments-api (illustrative example)
Environment: staging / prod
Deployment revision: GitOps commit / release ID
Image reference: registry.example.invalid/payments-api:release-N
Runtime image identity: imageID from CRI/Pod status
Registry subject digest: sha256:... (real value retrieved from registry)
Architecture: linux/amd64 and linux/arm64
Base image reference/digest: recorded in provenance
OS identity: ID, VERSION_ID from /etc/os-release
Package inventories: OS + language-specific + vendored components
SBOM format/subject: SPDX or CycloneDX matching the image digest
Vulnerability scan: scanner version, DB/advisory timestamp, policy version
Observability baseline: SLO, resource metrics, startup/latency/error rate
Approved rollback image digest: available and verified
~~~

A **tag is mutable**. Digests identify selected content; for multi-platform images, distinguish the OCI image index digest from per-platform child manifest digests. Docker/CRI image IDs may not match the registry manifest digest. Never write "image digest" vaguely without specifying which artifact it identifies.

### 3.2. Before/after inventory

Before updating, capture at minimum:

- Installed OS packages with **name, epoch/version/release, architecture, and source/vendor**.
- App manifests/lockfiles: direct **and transitive dependencies**, plus integrity hashes where the ecosystem supports them.
- SBOM of the **running image** and SBOM of the **candidate image**, along with scanner DB/version.
- Triaged relevant vulnerability findings, vendor/maintainer advisories, fix status, and exploitation preconditions.
- Probes, ServiceAccount, `securityContext`, NetworkPolicy, resource requests/limits, runtime handler, node pool/architecture.
- Pre-patch SLO/SLIs, supported integration contracts, and test coverage.
- Build recipe/CI provenance, registry signature, release notes, owner, and rollback plan.

If package inventory cannot be read from a distroless/scratch runtime image, rely on SBOMs/build manifests/provenance and approved offline artifact inspection; **never install a shell or package manager into a production container** just to read packages.

### 3.3. Read-only commands to inspect packages in test environments

~~~bash
# Debian/Ubuntu-based image, when dpkg-query is present.
dpkg-query -W

# Details for specific base packages; errors if a package is absent.
dpkg-query -W libc6 ca-certificates openssl

# Alpine-based image when apk is present:
apk info -vv

# RPM-based image when rpm is present:
rpm -qa

# Python environment:
python -m pip list --format=freeze
python -m pip check

# Node.js project with installed dependencies:
npm ls --all

# Go project with modules when run inside an authorized workspace:
go list -m all
~~~

These are **ecosystem-specific** options; do not run all of them inside one container. They report installed versions but do not prove a CVE is fixed: check vendor advisories/affected ranges, package provenance, and scanner verdicts.

**Never collect environment variables or secret values** for inventory. Some CLI outputs include internal package names/paths; use synthetic samples or redact sensitive details in study reports.

## 4. Defining "remediated": CVEs, backports, and confidence

### 4.1. Never compare version numbers mechanically against upstream

Distribution vendors may **backport security patches** into older upstream software versions while preserving OS ABI stability. For instance, a vendor-patched package may retain an **older upstream major/minor** while carrying a newer revision/epoch/package release. A scanner checking only upstream versions without considering vendor advisories may produce a **false positive**.

Conversely, packages from **third-party repositories** or manual builds may fall outside the vendor security tracker's coverage, causing false negatives if a scanner relies solely on OS advisories.

Workflow:

1. Check CVEs against the advisory of the **vendor publishing the actual package**.
2. Distinguish upstream version from **distro package `epoch:version-release`** and architecture.
3. Verify the fixed version in the advisory, changelog, and installed package.
4. Inspect what data source drives the scanner's **affected/fixed/not-affected/unfixed/unknown** verdict.
5. If a VEX/waiver applies, verify **issuer, subject digest, scope, evidence, and expiry**.
6. Re-scan with an updated DB; record **scanner DB version/time** and avoid concluding from finding counts alone.

**Example:** A library patch may be backported by a distribution into a package carrying an older upstream number than the latest fixed release on the upstream website. This is not a contradiction when the vendor advisory confirms the fixed package release and provenance matches.

### 4.2. Questions about exploitability

| Question | Verification example | Unwarranted conclusion |
| --- | --- | --- |
| Package present? | SBOM and image filesystem | Presence means the app calls vulnerable code |
| Library loaded? | App traces/module map/tests | Loaded means the CVE is reachable |
| Vulnerable feature used? | App config, feature flags, call paths | Disabled feature is always safe in all contexts |
| Untrusted input present? | Exposed service, protocol, ingress | An open port means the CVE is definitely exploitable |
| Fix available? | Vendor advisory/package revision | Newer upstream version guarantees a distro-aligned fix |
| Temporary risk reduction? | NetworkPolicy, seccomp, WAF, feature disable | Mitigation replaces permanent patching |
| Candidate actually deployed? | Pod `imageID`/registry digest | Tag moved means Pods updated |
| Regressions present? | SLOs, tests, canary metrics | Clean scan means the update is safe |

### 4.3. Standard triage statuses

- **FIXED:** Candidate artifact reconciled against vendor/security advisory and patched package version; scan/verification agree.
- **NOT_AFFECTED:** Evidence shows the package/feature/architecture is unaffected; includes owner/expiry if using VEX.
- **OPEN_UNFIXED:** Vulnerability persists and the vendor has not released a fix for that distro/package.
- **OPEN_FIX_AVAILABLE:** Fixed package exists and requires update/regression testing.
- **MITIGATED_TEMPORARILY:** Exposure reduced via controls; not considered fixed.
- **UNKNOWN:** Missing SBOM/package provenance/advisory data or scanner coverage gap.
- **REGRESSION_BLOCKER:** Patch appears security-correct yet introduces unacceptable functional/availability failures.

Never use **--ignore-unfixed** or overly broad exceptions to "clear the security gate" without recording a risk record.

## 5. Changes that can break applications

### 5.1. OS packages and ABI

| Component | Update risks | Representative tests |
| --- | --- | --- |
| **glibc, musl** | ABI/linker, name resolution, native extensions, or NSS | Binary launch, smoke, libc ABI, DNS, amd64/arm64 |
| **OpenSSL/libssl** | TLS defaults, cipher/algorithm policies, cert parsing, native bindings | TLS client/server handshake, mTLS, cert chains, legacy peers |
| **ca-certificates** | Added/removed trust anchors, intermediate certs, internal PKI | TLS to valid test endpoints and negative reject of untrusted |
| **tzdata** | Timezone/DST rules, schedulers, business deadlines | Date/time round trips, timezone boundary tests |
| **ICU/locales** | Sort/collation/Unicode/normalization, formatting | Unicode, locale/collation, index compatibility |
| **zlib/brotli** | Decompression/compression behavior, memory | Golden files, large inputs, resource limits |
| **libxml, libjpeg, libpng** | Parser behavior, malformed-file rejection | Safe corpus, parser regressions, and limits |
| **curl/libcurl** | Protocol negotiation, proxies, TLS, redirects | External API mocks, proxy auth, TLS verification |
| **sqlite/libpq/ODBC** | Client protocol and schema compatibility | Database integration, transactions, reconnects |
| **libstdc++** | C++ symbols, ABI, prebuilt native modules | `ldd`/ABI checks, extension imports, FFI |
| **Kernel interfaces** | seccomp, capabilities, syscall availability | RuntimeClass, native/sandbox tests on staging nodes |

**Important:** Switching **Alpine musl ↔ Debian glibc**, or changing a distro major version, has a far larger blast radius than a patch-level update within the same distro. Never treat those two actions as equivalent.

### 5.2. Language libraries and transitive dependencies

| Ecosystem | What to preserve | Common regressions |
| --- | --- | --- |
| **Python/pip** | requirements/constraints + hash locks where supported, installed wheels | API changes, dependency resolver shifts, manylinux/musllinux wheels, native ABI |
| **Node/npm** | `package-lock.json` or equivalent lock, `npm ci` | Semver ranges, ESM/CJS, native addons, OpenSSL/Node ABI |
| **Java/Maven/Gradle** | effective dependency tree, resolution locks/version catalogs | Method/class errors, logging/security config, JVM bytecode |
| **Go modules** | `go.mod`/`go.sum`, binary build metadata | Static linking, CGO libc, TLS trust, rebuild with newer toolchain |
| **Rust/Cargo** | `Cargo.lock`, features, target platform | Features, native deps, semver/runtime behavior |
| **PHP/Composer** | `composer.lock` and platform requirements | Extensions/ABI, autoloading, transitive shifts |
| **.NET/NuGet** | dependency graph, runtime version | TLS/culture, serializers, native runtime |

An application may contain both an **OS OpenSSL package** and a **bundled static OpenSSL** inside a binary/library. Patching the OS package **does not alter bytes inside the static binary**. Likewise, editing **requirements.txt** without updating lockfiles/wheels/runtime artifacts **does not guarantee** the new version entered the image.

### 5.3. Pay special attention to CA/TLS, timezones, and serialization

- **TLS positive test:** Connect to a test endpoint with a valid certificate chain (including legitimately provisioned enterprise CAs).
- **TLS negative test:** Connections to test endpoints with untrusted certificates must **be rejected**. Never "fix" failures by disabling verification.
- **Timezone/DST:** For business deadlines, test UTC ↔ local timezone conversions across DST transitions in relevant regions. Store server timestamps in UTC where appropriate.
- **Locale/Unicode:** Compare sorting, casing, normalization, and hashing/serialization before and after; database collation shifts can affect indexes.
- **Serialization:** JSON/protobuf/gRPC clients need backward/forward compatibility during rolling updates when old and new Pods coexist.
- **Secret providers:** Test TLS/mTLS, workload identity, certificate rotation, and projected volume paths/permissions.

### 5.4. Performance is also a security impact

A package patch can raise CPU/memory usage, lengthen startup, or alter GC/IO behavior, causing Pods to hit `OOMKilled` or fail liveness probes. Measure **request latency p50/p95/p99, 5xx, throughput, memory RSS, startup duration, restarts, and ready ratio**, comparing only under equivalent traffic/profiles. Failing SLOs after a patch can trigger hasty rollbacks that undo security controls.

## 6. Choosing the right update strategy

### 6.1. Prefer immutable rebuilds over running "apt upgrade" on live Pods

~~~mermaid
flowchart LR
    ADV["CVE/vendor advisory"] --> PR["PR: base digest/lockfile change"]
    PR --> CI["Rebuild in isolated CI"]
    CI --> SBOM["SBOM + vulnerability scan + signatures"]
    SBOM --> TEST["Unit/integration/security/ABI tests"]
    TEST --> STG["Staging + canary"]
    STG --> PROD["Promote same tested digest"]
    PROD --> OBS["Metrics/logs/runtime alerts"]
    OBS --> DEC{"Gate pass?"}
    DEC -- "Yes" --> KEEP["Finish rollout"]
    DEC -- "No" --> ROLL["Stop/rollback + remediation"]
~~~

**Do:**

1. Read the advisory and identify exact package/distro/release and fixed version.
2. Update the **approved base image digest** or lockfiles within exact scope.
3. Rebuild the image from a controlled recipe; never swap packages via **exec** inside a running Pod.
4. Scan, generate SBOMs, verify provenance/signatures, and run tests before publishing.
5. Deploy the **tested candidate digest** to staging/canary and reconcile actual `imageID`s.
6. Apply rollout controls/rollback; document evidence and residual risks.

**Do not:**

- **`kubectl exec`** into a production Pod to run `apt`/`apk upgrade`: ephemeral changes, zero provenance, lost on Pod recreate, and drift across replicas.
- Rely on mutable tag **`latest`** hoping kubelet auto-patches running Pods.
- Update only the vulnerability scanner DB and claim the image was patched.
- Enable `privileged`/`hostPath` or disable TLS validation to bypass a post-update error.
- Delete lockfiles so the dependency resolver picks all latest versions during an emergency release.
- Push a patch onto an old registry tag without an explicit image digest and rollout policy.

### 6.2. Common decision choices

| Situation | Preferred choice | Additional controls |
| --- | --- | --- |
| Same-distro base patch release | Rebuild with newly approved base digest | OS package diff, app smoke, scanner |
| OS package has individual fix | Rebuild with targeted upgrade or pull upstream fixed base | Vendor advisory, apt/apk resolver, CVE re-scan |
| Old distro reaches end of support | Plan major distro/base upgrade | ABI, glibc/musl, runtime, DB integration, broad regression |
| Language dependency minor patch | Update lockfile and rebuild | Unit/contract/integration, transitive diff |
| Language dependency major | Separate PR and migration guide | API tests, feature flags, staged rollout |
| Vulnerable static binary | Rebuild binary with patched deps/toolchain | SBOM, binary scan, signing, contract tests |
| Vendor has no fix yet | Time-bound risk acceptance + compensating controls | Exposure reduction, tracking/expiry/re-evaluation |
| Patch causes outage | Stop rollout, roll back digest if approved | Security risk of old version, IR decision |

### 6.3. Backports differ from major distro upgrades

A **backport security patch** generally aims to preserve compatibility within the current distro branch; a **major distro migration** can alter libc, package names, OpenSSL defaults, timezones/locales, and runtime behaviors. If a package CVE is fixed only in a newer distro, upgrading the distro may be required, but must be evaluated as a broad migration rather than a "minor security update."

## 7. Dockerfiles: rebuilding OS packages without leaving cache or unnecessary tools

### 7.1. Debian/Ubuntu template (build stage, no real credentials)

~~~dockerfile
# syntax=docker/dockerfile:1
# Illustrative example; production CI must substitute an approved digest.
FROM debian:13-slim

# Refresh index and install in the SAME RUN to avoid stale apt cache.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       openssl \
    && rm -rf /var/lib/apt/lists/*

# Minimal runtime, non-root execution.
RUN useradd --system --uid 10001 --no-create-home appuser
USER 10001:10001

# Lab smoke only; production apps need a real entrypoint.
CMD ["openssl", "version"]
~~~

**Explanation:**

- **`FROM` tag** is shown for readability, yet production pipelines must resolve, verify, and **pin an approved digest** at build time; fixed digests require automation to track newer releases.
- **`apt-get update && apt-get install`** share one `RUN`; **`--no-install-recommends`** cuts unneeded dependencies; clearing **`/var/lib/apt/lists`** in the same layer prevents storing package indexes.
- **`CMD openssl version`** checks executable availability, **not** whether a CVE is fixed. The package/library actually loaded by the app may differ.
- Keep `apt`/build tools out of runtime images if the workload does not need them; use multi-stage builds or minimal bases.
- To patch an installed package, verify the vendor fixed version and rebuild with repository snapshots/approved bases; broad **`apt-get upgrade`** can pull unintended changes.

### 7.2. Alpine template for apps verified musl-compatible

~~~dockerfile
# syntax=docker/dockerfile:1
# Use only when the app/wheels/native modules are verified musl-compatible.
FROM alpine:3.22

RUN apk add --no-cache ca-certificates openssl \
    && addgroup -S app \
    && adduser -S -G app -u 10001 app

USER 10001:10001
CMD ["openssl", "version"]
~~~

**Note:** Distro tags in examples are illustrative; choose a release actively supported at deployment time. Do not treat switching **Debian/glibc ↔ Alpine/musl** as equivalent to a package patch; check native modules, DNS, ICU/locale, TLS, and binary compatibility.

### 7.3. Multi-stage and distroless

~~~text
Build stage:
  compiler, package managers, build dependencies, SCA tools
  |
  | copy ONLY built app binary/artifact and required runtime deps
  v
Runtime stage:
  minimal OS + CA certificates + timezone data if needed
  app runs as non-root UID, read-only rootfs where possible
~~~

With **distroless/scratch**, you cannot assume **`sh`, `apt`, or `dpkg-query`** exist in the image; capture SBOMs/build manifests in CI or inspect artifacts offline. When a dependency is **statically linked** into a binary, updating an external OS package may **not remediate** it; rebuilding the binary is mandatory. Preserve provenance linking builder image, toolchain, source, and runtime image.

### 7.4. Cache, fresh bases, and reproducibility

- **`docker build --pull`** checks/pulls newer base image tags; it does not force cached `RUN` steps to re-execute.
- **`docker build --no-cache`** bypasses the build cache; it does not guarantee base tags update unless combined with `--pull`.
- **`docker build --pull --no-cache`** helps in labs/controlled rebuilds to fetch fresh bases and re-run package managers, though reproducibility still demands recording resolved digests, repository states, and lockfiles.
- When **`FROM` pins a digest**, **`--pull`** will not pick a new digest automatically: a reviewed PR bumping the digest is required.
- Reproducible builds may require package repository snapshots, hash-locked dependencies, pinned toolchains, and deterministic build timestamps; **`latest`** is the opposite of repeatability.
- Digest bumps should be **reviewable actions**, not pulling mutable tags straight to production untested.
- Never embed cloud/registry credentials or passwords in **`ARG`, `ENV`, or `COPY`**; use scoped BuildKit secret/SSH mounts if private dependencies are genuinely needed.

## 8. Measuring impact for application-level libraries

### 8.1. Avoid updating the entire dependency tree at once unnecessarily

Prefer splitting PRs by failure domain:

1. **Base image/OS packages** to reduce lower-layer CVEs.
2. **Language runtime/toolchain** when fixes exist and ABI/binaries shift.
3. **Direct vulnerable library** plus resolver-required transitive dependencies.
4. **Major framework updates** when no smaller patch is possible.
5. **Node OS/kubelet/containerd/CNI** on a separate maintenance train.

Combining everything in one PR obscures root causes when an app fails. However, when two changes depend on each other (e.g., a native extension requiring a newer libc), document the coupling and test the combination together.

### 8.2. Lockfiles and build environments

**Python:**

~~~bash
# Inside a test/venv environment or approved build stage.
python -m pip freeze
python -m pip check

# When using CI-managed requirements with hashes:
python -m pip install --require-hashes -r requirements.lock
~~~

**Node.js:**

~~~bash
# Run in a test project with a matching package-lock.
npm ci
npm ls --all
npm test
~~~

**Java/Go/Rust:** Extract dependency graphs and lock/checksums via Maven/Gradle, `go list -m`/`go.sum`, or `cargo tree`/`Cargo.lock`; run builds/tests under supported runtimes. These commands **may access the network when installing dependencies**, so run them only inside authorized runners/test workspaces—never inside production containers.

### 8.3. API/ABI compatibility and "negative behavior"

If a patched library rejects input it previously accepted, that may be an **intentional security fix**. Never immediately disable validation just to keep old test cases green.

A solid impact report distinguishes:

- **Expected security behavior change:** forged certificates rejected, dangerous parser inputs blocked, weak algorithms disabled.
- **Unintended regression:** valid certificates rejected, legitimate clients disconnected, valid data serialization breaks contract.
- **Compatibility debt:** clients still relying on deprecated protocols/ciphers; create a migration plan instead of re-enabling insecure settings.
- **Operational side effect:** higher memory/CPU/startup time, readiness/liveness failures, larger image size, slower cold starts.

Pay particular attention to **native libraries** (`cryptography`, `numpy`, `grpc`, database drivers, Java JNI), as dependency bumps may require newer libc/`libstdc++` ABIs or toolchains.

## 9. Minimum test matrix before passing the gate

| Test group | Positive check | Negative check / blocking failure |
| --- | --- | --- |
| **Inventory/version** | App and OS packages match target/revision | Unchanged package, wrong architecture, unknown source |
| **Security** | Advisory/scan confirms fix; signature/SBOM/provenance valid | Fix-available CVE remains without risk acceptance |
| **Startup** | App starts cleanly; readiness/liveness stable | `CrashLoopBackOff`, missing dynamic linker, permission denied |
| **Core functionality** | Contracts, DB, message queues, serialization | Business flow regression, incompatible schema |
| **TLS/CA** | Valid CA/mTLS connections succeed | Invalid cert still accepted or valid cert rejected |
| **DNS/network** | Expected service discovery and egress | NetworkPolicy violation, lost DNS, or unexpected hosts |
| **Timezone/locale** | UTC and DST/Unicode round-trips accurate | Wrong scheduling, corrupt encoding, collation drift |
| **Native ABI** | Shared libs load, extensions import | Missing symbol, wrong ELF architecture, musl/glibc mismatch |
| **K8s security** | Non-root, seccomp/volume permissions compliant | App requires `privileged`, writable rootfs, or new `hostPath` |
| **Performance** | p95/errors/CPU/memory within SLO | Startup/readiness timeout, latency spike, OOM |
| **Rollback** | Previous immutable digest + runbook ready | Mutable tag only, rollback blocked by irreversible DB migration |

**Do not validate impact solely with `docker run openssl version`**. That checks executable availability, not whether the application actually loads the new shared library or whether all code paths remain healthy.

## 10. Impact assessment template before writing code

~~~text
Change ID: PATCH-003-DEMO
Owner: devsecops + application owner + SRE
Reason: vendor advisory (ID/source, published date)
Baseline image digest: APPROVED_BASELINE_DIGEST
Candidate image digest: APPROVED_CANDIDATE_DIGEST
Target OS: distro release + architecture
Scope: OS packages, language libraries, build/runtime stages
Package changes: added/removed/upgraded/downgraded by ecosystem
CVE assessment: fixed / open / not affected / unresolved, advisory provenance
Dependency ABI/API: native modules, TLS, locale, timezone, DB/gRPC
SBOM before/after: subject digest, format/version, generated time
Scanner: tool/db version, policy and triage decisions
Signature/provenance: verified subject + CI identity
Build: source revision, lockfiles, package repository snapshot
Tests: unit/integration/contract/negative/security/perf
Deployment: staging namespace, canary size, image digest and PDB
Observability: readiness, error rate, latency, restarts, egress alerts
Rollback: exact approved digest and limitations (schema/data)
Risk owner: exception if no fix, expiry date and compensating controls
Go/No-Go: explicit decision and evidence links
~~~

A **GO** decision is valid only when required package changes landed in the candidate artifact, mandatory test gates PASS, regressions have clear resolutions, security exceptions carry owners/expiries, and a realistic rollback plan exists. Merging a PR or seeing a scanner report zero CVEs **does not mean** the application was promoted and actually runs the candidate digest.


## 11. Lab A — Offline dependency diff, CVE gate, and checking unintended changes

### 11.1. Objective, prerequisites, and safety

This lab **requires no Docker, Kubernetes, root, or internet**. Use Bash and the Python 3 standard library inside a **temporary directory**. Learners compare two synthetic package inventories, simulate fixing one CVE while a new fix-available CVE appears in the candidate, and verify the gate **BLOCK**s. After updating the candidate fixture to fix the new issue, the gate **PASS**es.

**Important:** IDs like **`DEMO-CVE-*`** and package versions **`demo-r*`** below are completely **fictional**; these are **not** real CVEs, CycloneDX/SPDX SBOMs, or advisories. The simplified JSON format teaches comparison logic only; production requires full package identity (ecosystem, PURL/CPE, distro/vendor, release, architecture, advisory source, image digest).

### 11.2. Preparing baseline JSON

~~~bash
set -eu
LAB_A="$(mktemp -d)"
chmod 700 "$LAB_A"
cd "$LAB_A"

cat > baseline.json <<'JSON'
{
  "subject": "sha256:DEMO_BASELINE",
  "packages": [
    {"type": "deb", "name": "libssl-demo", "version": "demo-r1"},
    {"type": "deb", "name": "ca-trust-demo", "version": "demo-r1"},
    {"type": "python", "name": "client-lib-demo", "version": "demo-1.0"}
  ],
  "findings": [
    {"id": "DEMO-CVE-A", "component": "deb:libssl-demo", "status": "affected", "fix_available": true},
    {"id": "DEMO-CVE-B", "component": "python:client-lib-demo", "status": "affected", "fix_available": false}
  ]
}
JSON
~~~

**Expected:** Baseline has 3 packages and 2 findings; A has a fix available, B does not.

### 11.3. Creating candidate JSON simulating a newly introduced risk

~~~bash
cat > candidate.json <<'JSON'
{
  "subject": "sha256:DEMO_CANDIDATE",
  "packages": [
    {"type": "deb", "name": "libssl-demo", "version": "demo-r2"},
    {"type": "deb", "name": "ca-trust-demo", "version": "demo-r2"},
    {"type": "python", "name": "client-lib-demo", "version": "demo-1.1"},
    {"type": "python", "name": "new-helper-demo", "version": "demo-0.1"}
  ],
  "findings": [
    {"id": "DEMO-CVE-A", "component": "deb:libssl-demo", "status": "fixed", "fix_available": true},
    {"id": "DEMO-CVE-B", "component": "python:client-lib-demo", "status": "affected", "fix_available": false},
    {"id": "DEMO-CVE-C", "component": "python:new-helper-demo", "status": "affected", "fix_available": true}
  ]
}
JSON
~~~

**Expected:** Package **`libssl-demo`** updates and A becomes fixed, yet candidate adds **`new-helper-demo`** carrying finding C with **`fix_available=true`**. Never approve merely because total CVE count dropped or CVE A disappeared.

### 11.4. Writing the package and finding comparison checker

~~~bash
cat > compare.py <<'PY'
import json
import sys
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: python3 compare.py baseline.json candidate.json")

before = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
after = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))

def packages(doc):
    return {
        (p["type"], p["name"]): p["version"]
        for p in doc["packages"]
    }

b, a = packages(before), packages(after)
print("SUBJECTS:", before["subject"], "->", after["subject"])

for key in sorted(set(b) | set(a)):
    old, new = b.get(key), a.get(key)
    if old is None:
        state = "ADDED"
    elif new is None:
        state = "REMOVED"
    elif old != new:
        state = "CHANGED"
    else:
        state = "UNCHANGED"
    if state != "UNCHANGED":
        print("PACKAGE", state, key, old, "->", new)

def findings(doc):
    return {
        (f["id"], f["component"]): f
        for f in doc["findings"]
    }

fb, fa = findings(before), findings(after)
for key in sorted(set(fb) | set(fa)):
    old = fb.get(key)
    new = fa.get(key)
    old_status = old["status"] if old else "absent"
    new_status = new["status"] if new else "absent"
    if old_status != new_status:
        print("FINDING", key, old_status, "->", new_status)

blocking = [
    f for f in after["findings"]
    if f["status"] == "affected" and f["fix_available"] is True
]

if blocking:
    print("GATE=BLOCK; candidate has fix-available affected findings")
    for f in blocking:
        print("BLOCKER", f["id"], f["component"])
    raise SystemExit(2)

print("GATE=PASS in synthetic dataset")
PY

if python3 compare.py baseline.json candidate.json; then
  echo "FAIL: candidate with fix-available finding should block"
  exit 1
else
  echo "PASS: simulated new fix-available finding blocked"
fi
~~~

**Expected:** Output lists `PACKAGE CHANGED` for `libssl-demo`/`ca-trust-demo`/`client-lib-demo`, `ADDED` for `new-helper-demo`; finding **A `affected → fixed`**, **C `absent → affected`**; **`GATE=BLOCK`** and shell prints PASS. **Finding B** remains affected with **`fix_available=false`**, so this lab policy does not block it; in production it requires risk acceptance, owner, expiry, and compensating controls.

**Limitations:** This script uses synthetic statuses and does not evaluate scanner freshness, VEX, vendor advisories, or reachability. Outside the lab, **`fix_available=false`** must never be treated as risk-free automatically.

### 11.5. Positive test: synthetic candidate with C fixed

~~~bash
python3 - <<'PY'
import json
from pathlib import Path
source = json.loads(Path("candidate.json").read_text(encoding="utf-8"))
for f in source["findings"]:
    if f["id"] == "DEMO-CVE-C":
        f["status"] = "fixed"
Path("candidate-reviewed.json").write_text(
    json.dumps(source, indent=2) + "\n",
    encoding="utf-8",
)
PY

python3 compare.py baseline.json candidate-reviewed.json
echo "PASS: all fix-available findings resolved in reviewed fixture"
~~~

**Expected:** `GATE=PASS`, though B remains `OPEN_UNFIXED`. That is a **simulated** policy gate on fixtures; it does not equate to real approval without advisories, scans, tests, and risk records.

### 11.6. Negative test: changing version string without changing finding state

A common mistake is altering only a version string and assuming the CVE is resolved. Test:

~~~bash
python3 - <<'PY'
import json
from pathlib import Path
doc = json.loads(Path("candidate-reviewed.json").read_text(encoding="utf-8"))
for p in doc["packages"]:
    if p["name"] == "new-helper-demo":
        p["version"] = "demo-99.0"
for f in doc["findings"]:
    if f["id"] == "DEMO-CVE-C":
        f["status"] = "affected"
Path("candidate-still-vulnerable.json").write_text(
    json.dumps(doc, indent=2) + "\n",
    encoding="utf-8",
)
PY

if python3 compare.py baseline.json candidate-still-vulnerable.json; then
  echo "FAIL: version-only change should not bypass gate"
  exit 1
else
  echo "PASS: finding state controls gate, not newer version string"
fi
~~~

**Expected:** `GATE=BLOCK` despite the package version saying `demo-99.0`. In practice you must also verify scanner/advisory accuracy and package provenance; this script does not do that for you.

### 11.7. Acceptance and cleanup

| Result | Evidence | Not yet proven |
| --- | --- | --- |
| Baseline/candidate package diff | Clear changed/added packages | Package changes are more secure |
| Finding A fixed | Status in synthetic fixture | Vendor actually fixed a real CVE |
| Finding C blocks | `GATE=BLOCK` per simulated policy | Whether all CVEs have exploits |
| Candidate-reviewed passes | No remaining fix-available affected in simulation | App functional/ABI/TLS PASS |
| B remains open | Risk record requires governance | B can be ignored forever |

~~~bash
printf 'Review the synthetic lab directory before deleting: %s\n' "$LAB_A"
~~~

Clean up the lab temp directory only after checking the path. Never modify or delete SBOMs, scan reports, or lockfiles belonging to other projects.

## 12. Lab B — Docker: comparing OS package sets between two base image digests

### 12.1. Required inputs

This lab compares **real** package inventories of two **same-release Debian** images from two approved points in time, **requiring no internet access from inside the container**. It is a read-only inspection; never run **`apt upgrade`** on hosts or production Pods.

Prepare:

- An authorized **test** Docker CLI/daemon with permission to pull both images.
- Two real, distinct digests for the same OS release and platform, obtained from a trusted registry/publisher.
- Bash, **`awk`**, and **`sha256sum`** on a Linux/WSL host; do not copy Bash commands verbatim into PowerShell.
- Use **scanned/approved images only**; the lab does not require pulling known-vulnerable images to trigger CVEs.
- Base images containing **`/bin/sh`, `/etc/os-release`, and `dpkg-query`**. Distroless/scratch are unsuitable for this method.

Example of **finding image digests** on an authorized test host:

~~~bash
docker pull debian:13-slim

# Inspect available immutable references after pulling.
docker image inspect debian:13-slim \
  --format '{{json .RepoDigests}}'
~~~

**Do not copy an unverified example digest.** Choose an approved baseline digest from a prior release and a newer candidate digest for the same distro; record source, timestamp, architecture, and policy approval. **Two identical tags pulled at different times are not two identified artifacts** unless their separate digests were recorded.

### 12.2. Variables and error-blocking preflight

~~~bash
set -eu

# REPLACE both placeholders with real approved SHA-256 references.
BASELINE_REF='docker.io/library/debian@sha256:REPLACE_WITH_APPROVED_BASELINE_DIGEST'
CANDIDATE_REF='docker.io/library/debian@sha256:REPLACE_WITH_APPROVED_CANDIDATE_DIGEST'

# Refuse to run while placeholders remain.
case "$BASELINE_REF $CANDIDATE_REF" in
  *REPLACE_WITH*) echo "BLOCKED: supply approved real digests"; exit 1 ;;
esac

if test "$BASELINE_REF" = "$CANDIDATE_REF"; then
  echo "BLOCKED: same digest, cannot claim patch changed content"
  exit 1
fi

LAB_B="$(mktemp -d)"
chmod 700 "$LAB_B"
printf 'Lab evidence folder: %s\n' "$LAB_B"

docker pull "$BASELINE_REF"
docker pull "$CANDIDATE_REF"
~~~

**Expected:** Two immutable image references pulled. If registry/architecture is incompatible or unapproved, mark **BLOCKED_SOURCE_OR_PLATFORM**—never substitute an arbitrary production image for the lab.

### 12.3. Inventorying packages in network-disabled, non-root containers

~~~bash
docker run --rm \
  --network none \
  --read-only \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  "$BASELINE_REF" dpkg-query -W \
  > "$LAB_B/baseline.tsv"

docker run --rm \
  --network none \
  --read-only \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  "$CANDIDATE_REF" dpkg-query -W \
  > "$LAB_B/candidate.tsv"

test -s "$LAB_B/baseline.tsv"
test -s "$LAB_B/candidate.tsv"

wc -l "$LAB_B/baseline.tsv" "$LAB_B/candidate.tsv"
~~~

**Expected:** Two non-empty package inventory files. **`dpkg-query -W`** prints names and versions in default format, typically tab-separated. If no package manager exists or the image is distroless, never add **`--privileged`**; switch to SBOM/build-time inventories and record **NOT_SUPPORTED_BY_IMAGE**.

### 12.4. Comparing added/removed/changed (never use lexicographic version comparisons)

~~~bash
awk -F '\t' '
NR == FNR {
    before[$1] = $2
    next
}
{
    seen[$1] = 1
    if (!($1 in before)) {
        print "ADDED", $1, $2
    } else if (before[$1] != $2) {
        print "CHANGED", $1, before[$1], "->", $2
    }
}
END {
    for (name in before) {
        if (!(name in seen)) print "REMOVED", name, before[name]
    }
}
' "$LAB_B/baseline.tsv" "$LAB_B/candidate.tsv" \
  > "$LAB_B/package-diff.txt"

cat "$LAB_B/package-diff.txt"
~~~

**Expected:** Output varies depending on the two digests chosen; **never fabricate package counts or versions before running**. If `package-diff` is empty, mark **NO_PACKAGE_DELTA_OBSERVED**. An image digest change can stem from metadata/other files with an identical package list; **never claim a CVE was patched automatically**.

**Limitations:** This script compares `dpkg` name/version strings without **`epoch/release` comparison semantics, vendor/architecture/PURL**, so it provides only an initial delta list. Confirming a fix requires reading advisories by package release and scanner reports for the exact artifact.

### 12.5. Testing OS identity, package availability, and architecture

~~~bash
for ref in "$BASELINE_REF" "$CANDIDATE_REF"; do
  printf 'Inspecting immutable ref: %s\n' "$ref"

  docker image inspect "$ref" \
    --format 'OS={{.Os}} ARCH={{.Architecture}} ID={{.Id}}'

  docker run --rm \
    --network none \
    --read-only \
    --user 65534:65534 \
    --cap-drop ALL \
    --security-opt no-new-privileges:true \
    "$ref" sh -ec '
      cat /etc/os-release
      dpkg-query -W libc6 base-files
    '
done
~~~

**Expected:** Distro release/platform matches plan; package queries return versions. If OS release or architecture differs from expected, that is **scope drift**, requiring broad regression testing instead of patch-level approval.

### 12.6. Hashing and saving results per digest

~~~bash
(
  cd "$LAB_B"
  sha256sum baseline.tsv candidate.tsv package-diff.txt \
    > inventories.sha256

  sha256sum -c inventories.sha256
)
~~~

The hash ensures integrity of **the collected inventory**. Release evidence additionally requires source digest metadata, scanner/DB versions, advisory provenance, CI identity, artifact signatures, and chain of custody.

**No need to delete pulled images** if they share cache safely with others; clean up only the lab temp directory after checking ownership.

### 12.7. Running CVE scans as a separate step

If your organization has an approved scanner, such as Trivy:

~~~bash
# Example syntax; verify against the Trivy version installed in the test runner.
# Never run scans against credential files or production workloads.
trivy image --scanners vuln "$BASELINE_REF"
trivy image --scanners vuln "$CANDIDATE_REF"
~~~

**Do not conclude solely from reduced finding counts.** Retain tool/DB versions, fixed versions, and advisory sources; verify language packages/static binaries, false positives from vendor backports, and new findings surfaced by refreshed scanner DBs. Scanning an image is not runtime rollout proof.

## 13. Lab C — Testing API compatibility when a library changes behavior

### 13.1. Purpose

This offline lab uses a **fictional Python library with no internet package installs**, simulating a new validation patch that blocks dangerous input yet accidentally rejects **valid input accepted by the API contract**. Learners will detect:

- Baseline accepts unsafe input.
- Candidate blocks unsafe input (**security positive**).
- Candidate breaks valid data (**functional regression negative**).
- Candidate-reviewed preserves the contract while still blocking dangerous input.

**This is not a real CVE or production parser recommendation.** Production path and encoding validation requires dedicated threat models/standards.

### 13.2. Creating three library versions as fixtures

~~~bash
set -eu
LAB_C="$(mktemp -d)"
chmod 700 "$LAB_C"
mkdir "$LAB_C/baseline" "$LAB_C/candidate" "$LAB_C/reviewed"

cat > "$LAB_C/baseline/clientlib.py" <<'PY'
def parse_user_id(text):
    # Synthetic baseline: no validation.
    return text.strip()
PY

cat > "$LAB_C/candidate/clientlib.py" <<'PY'
import re

def parse_user_id(text):
    # Too strict: blocks traversal-like input but also legitimate dots.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", text):
        raise ValueError("invalid identifier")
    return text
PY

cat > "$LAB_C/reviewed/clientlib.py" <<'PY'
import re

def parse_user_id(text):
    # Synthetic reviewed policy: allow a legitimate dot, never "..".
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", text):
        raise ValueError("invalid identifier")
    if ".." in text or text.startswith(".") or text.startswith("-"):
        raise ValueError("invalid identifier")
    return text
PY
~~~

### 13.3. Test suite checking both functional and security behavior

~~~bash
cat > "$LAB_C/test_contract.py" <<'PY'
import importlib
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: python3 test_contract.py MODULE_DIR")

sys.path.insert(0, sys.argv[1])
clientlib = importlib.import_module("clientlib")

failures = []

for valid in ("alice_17", "customer.42"):
    try:
        result = clientlib.parse_user_id(valid)
        if result != valid:
            failures.append("valid input changed: " + valid)
    except (ValueError, TypeError):
        failures.append("valid input rejected: " + valid)

for invalid in ("../secrets", ".hidden"):
    try:
        clientlib.parse_user_id(invalid)
        failures.append("invalid input accepted: " + invalid)
    except ValueError:
        pass

for message in failures:
    print("FAIL:", message)

if failures:
    raise SystemExit(1)
print("PASS: safe input accepted and invalid input rejected")
PY
~~~

### 13.4. Negative tests: baseline and insufficiently compatible patch

~~~bash
if python3 "$LAB_C/test_contract.py" "$LAB_C/baseline"; then
  echo "FAIL: insecure baseline should not satisfy contract"
  exit 1
else
  echo "PASS: baseline failed security test as expected"
fi

if python3 "$LAB_C/test_contract.py" "$LAB_C/candidate"; then
  echo "FAIL: overly strict candidate should fail functional contract"
  exit 1
else
  echo "PASS: candidate functional regression detected"
fi
~~~

**Expected:** Baseline reports **invalid input accepted**; candidate reports **valid input rejected: customer.42**. Do not declare the candidate "safe to deploy" simply because it blocked traversal; production apps still depend on contract-valid inputs.

### 13.5. Positive test: reviewed candidate clears both gates

~~~bash
python3 "$LAB_C/test_contract.py" "$LAB_C/reviewed"
echo "PASS: reviewed candidate meets both checks"
~~~

**Expected:** PASS. In production, policies must also evaluate Unicode/normalization, encoding, length, case folding, and database/client dependencies; the example regex alone does not protect real path access if the application later joins paths unsafely.

### 13.6. Lessons applied to real library updates

| Finding | Meaning | Action |
| --- | --- | --- |
| Security test fails | Old version retains dangerous behavior in fixture | Reject old default |
| Contract test fails | Candidate rejects valid input | Migrate/fix code and tests |
| Test suite PASS | Both required behaviors hold in fixture | Does not prove entire system is secure |
| Native library ABI change | May fail import/load or crash | Add native ABI/platform smoke tests |
| Dependency graph adds transitive package | Attack surface or runtime size changed | SBOM, SCA, license review |

**Never resolve a security-related functional regression by disabling TLS verification, granting root, or stripping input validation**. Balance acceptance criteria with the API contract owner.

## 14. Combining three evidence types before deploying to Kubernetes

### 14.1. Security gate

- Vendor advisory: actual fixed package and version present in candidate.
- SCA/scanner: new/remaining findings triaged, tool DB freshness, and unsupported packages noted.
- SBOM delta: OS + language dependencies, added/removed packages, license policy.
- Signature/provenance: signed subject digest, builder identity, and source/lockfile revision.
- Policy: no packages from unapproved repos, no secrets in layers, no unexpected new privileges.

### 14.2. Functional/compatibility gate

- App unit/contract/integration tests and schema/message compatibility.
- Positive and negative TLS/CA trust tests; DNS, timezone, locale, native ABI.
- App startup/readiness/liveness; non-root/read-only rootfs runtime.
- Performance baseline: CPU, RSS/OOM, latency/error rate, startup.
- Platform matrix: amd64/arm64, distro/musl/glibc, gVisor/runtime and containerd versions where relevant.

### 14.3. Release operations gate

- Candidate digest has not shifted via tags; staging ran the exact artifact.
- Owner/on-call, change window, canary scope, SLIs, and stop thresholds defined.
- Previous **approved immutable digest** available for rollback, with returning security risk understood.
- DB/queue migrations are bidirectionally compatible during rolling updates or have separate data rollback plans.
- Pod Security/RBAC/NetworkPolicy/registry verification remain intact during rollout.
- Checked `maxUnavailable`/`maxSurge`, readiness, resource headroom, and PodDisruptionBudget if configured.

**If any critical gate is FAIL or UNKNOWN:** Halt promotion. When no fix exists or a regression blocks deployment, apply a time-bound risk decision with verified exposure controls rather than marking the pipeline green without evidence.


## 15. Lab D — Kubernetes staging: rolling update of a verified image and controlled rollback

### 15.1. Purpose, limits, and prerequisites

This lab demonstrates **deployment-layer impact checks** when changing runtime images (which may carry package/library updates): readiness, liveness, rolling mechanics, Pod identity, security configuration, and rollback. This is a **staging rehearsal**; it does not prove the candidate image fixed a CVE—that proof comes from **advisories + package inventories + SBOM/SCA** passed in earlier gates.

**Prerequisites:**

- **Test** Kubernetes cluster with permissions to create namespaces, Deployments, Services, and run `exec`/`logs` in managed namespaces.
- Namespace **`patch-impact-lab-003`** does not yet exist; if resources belonging to others exist, **do not use/modify/delete** them—pick another consistent name.
- Permitted Python image; demo manifest uses **`python:3.12-alpine`** for convenience. **This mutable tag is for lab use only**, unacceptable as production patch provenance.
- Candidate requires a **real image digest** approved by platform/security, containing a workload compatible with the manifest's Python HTTP server command. Never invent a digest.
- Cluster has CNI, image pull access, and Pod Security Admission enforcing Restricted.
- Never deploy `LoadBalancer`/`NodePort` Services or expose Pods to the internet for this test.

### 15.2. Verifying cluster context and namespace

~~~bash
kubectl config current-context
kubectl cluster-info

# If the command below prints an existing namespace, stop and choose another name.
kubectl get namespace patch-impact-lab-003 --ignore-not-found

# ONLY on an authorized test cluster; namespace must be new and lab-owned.
kubectl create namespace patch-impact-lab-003

kubectl label namespace patch-impact-lab-003 \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl get namespace patch-impact-lab-003 --show-labels
~~~

**Expected:** New namespace carries Pod Security Admission Restricted labels. If the cluster does not enforce PSA or applies exemptions, record **ADMISSION_NOT_VERIFIED**; never apply policy edits to production or another team's namespace.

### 15.3. Demo Deployment/Service running non-root with read-only rootfs

Save the manifest below as **`patch-impact-003.yaml`** in the learner's lab directory (not inside the module lesson files):

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: impact-demo
  namespace: patch-impact-lab-003
spec:
  replicas: 2
  revisionHistoryLimit: 5
  minReadySeconds: 5
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: impact-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  template:
    metadata:
      labels:
        app: impact-demo
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          # LAB ONLY: production must substitute an approved immutable digest.
          image: docker.io/library/python:3.12-alpine
          imagePullPolicy: Always
          command:
            - python
            - -B
            - -m
            - http.server
            - "18080"
            - --bind
            - 0.0.0.0
            - --directory
            - /tmp
          ports:
            - name: http
              containerPort: 18080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 192Mi
          startupProbe:
            httpGet:
              path: /
              port: http
            failureThreshold: 12
            periodSeconds: 5
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            failureThreshold: 3
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: impact-demo
  namespace: patch-impact-lab-003
spec:
  type: ClusterIP
  selector:
    app: impact-demo
  ports:
    - name: http
      port: 18080
      targetPort: http
~~~

**Safeguards:** Read-only rootfs, non-root container, `no-new-privileges`, `ALL` caps dropped, `RuntimeDefault` seccomp, ServiceAccount token automount disabled, bounded `emptyDir`, and internal-only Service. **No `hostPath`, `privileged`, or Docker socket**. The **`python http.server`** command is for lab use only; never treat it as a production HTTP server or proof of real app contracts.

**Readiness limitations:** Endpoint **`/`** returning HTTP 200 only confirms the server is listening—it does not test databases, queues, or TLS. Real services require readiness and integration tests reflecting business dependencies. **`maxUnavailable: 0`** at the Deployment level reduces update disruption, yet still requires capacity headroom, graceful termination handling, and properly designed PodDisruptionBudgets.

### 15.4. Dry-run apply, baseline rollout, and PodSpec verification

~~~bash
kubectl apply --dry-run=server -f patch-impact-003.yaml

kubectl apply -f patch-impact-003.yaml

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 get deployment impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo -o wide
~~~

**Expected:** 2 replicas Ready/Available when image and cluster are compatible. If Pods enter Pending/`ImagePullBackOff`, investigate source/arch/registry first; if Permission denied occurs, never switch the Pod to root/`privileged` to force it to run.

### 15.5. Verifying container permissions before updating

~~~bash
# Only exec into a lab Pod you created.
kubectl -n patch-impact-lab-003 exec deployment/impact-demo -c web -- \
  sh -ec '
    test "$(id -u)" = "10001"
    test ! -e /var/run/secrets/kubernetes.io/serviceaccount/token
    test ! -e /var/run/docker.sock
    test ! -e /run/containerd/containerd.sock

    if touch /etc/should-be-readonly-003 2>/dev/null; then
      echo "FAIL: root filesystem unexpectedly writable"
      exit 1
    fi

    echo "PASS: non-root, no auto token/socket, readonly rootfs"
  '
~~~

**Expected:** PASS. This checks configuration/permissions of **one selected Pod**, not proof that all Pods share identical settings. **`kubectl exec`** spawns a process inside the container; use only in labs or when authorized by IR.

### 15.6. Service smoke test via loopback port-forward

Run in **terminal A**:

~~~bash
# Forward only to the learner host's loopback, never 0.0.0.0.
kubectl -n patch-impact-lab-003 port-forward \
  service/impact-demo 18080:18080
~~~

Run in **terminal B** on the test host:

~~~bash
curl --fail --silent --show-error \
  http://127.0.0.1:18080/ > /dev/null

echo "PASS: staging service responds"
~~~

**Expected:** HTTP 200. Stop port-forward with Ctrl+C in terminal A after testing; never expose management/debug ports publicly. For real apps, add **mTLS/TLS/CA**, contract endpoints, 4xx/5xx negative cases, and database behavior; HTTP 200 from the sample server is a smoke test only.

### 15.7. Selecting an authorized candidate image digest

~~~bash
# REPLACE with an actual scanned/verified immutable image digest.
CANDIDATE_REF='docker.io/library/python@sha256:REPLACE_WITH_APPROVED_DIGEST'

case "$CANDIDATE_REF" in
  *REPLACE_WITH*)
    echo "BLOCKED: no approved candidate digest"
    exit 1
    ;;
esac

# Candidate must be compatible with the command in the demo Deployment
# and approved by security + app owner.
printf 'Approved candidate: %s\n' "$CANDIDATE_REF"
~~~

**Never** test an arbitrary digest just to watch a rollout. The candidate must contain a compatible Python executable matching node architecture—ideally the same app with base/library patches tested in CI. In production, also verify image signatures, provenance, and SBOM binding to the digest.

### 15.8. Drilling rolling update with the candidate digest

~~~bash
kubectl -n patch-impact-lab-003 set image \
  deployment/impact-demo web="$CANDIDATE_REF"

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 rollout history \
  deployment/impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo -o wide

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo \
  -o jsonpath='{range .items[*]}{.metadata.uid}{"\t"}{.status.containerStatuses[0].imageID}{"\n"}{end}'
~~~

**Expected:** Controller creates new Pods from the candidate template, readiness passes, and rollout completes when cluster resources suffice. **Reconcile actual `imageID` against CRI digest/artifact provenance**, as `imageID` syntax may not match the literal manifest index digest.

**Key point:** A rolling update replaces replicas gradually. It is **not full weighted canary traffic routing**: achieving 1%, 5%, or 20% traffic splits requires Service/mesh/ingress routing or separate stable/canary strategies with governed telemetry. This lab rehearses a Deployment rollout rather than claiming weighted canary traffic splitting.

### 15.9. Post-update tests and stop signals

~~~bash
kubectl -n patch-impact-lab-003 get deployment impact-demo

kubectl -n patch-impact-lab-003 describe deployment impact-demo

kubectl -n patch-impact-lab-003 get pod \
  -l app=impact-demo

kubectl -n patch-impact-lab-003 get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n patch-impact-lab-003 logs deployment/impact-demo \
  -c web --timestamps --tail=50
~~~

**Expected:** Available replicas reach 2, no `CrashLoopBackOff`/`ImagePullBackOff`, no abnormal restarts; Service smoke and negative tests still pass. **`kubectl logs deployment/...`** reads logs from one kubectl-selected Pod, not centralized logs across all replicas.

In production, halt if:

- Readiness drops, 5xx/p95/p99 breach guardrails, or memory/OOM/startup exceed approved thresholds.
- TLS/mTLS/CA failures, DNS/Service discovery issues, or database/gRPC contracts fail.
- Unauthorized runtime sockets/`hostPath`/capabilities/ServiceAccount mounts appear.
- Candidate `imageID`/signature/digest fails to match the approved artifact.
- Security scan/advisory gate or post-deploy CVE verification FAILS.
- Rollout exceeds `progressDeadlineSeconds` or missing capacity/PDB keeps replicas unready.

**Kubernetes does not auto-rollback on `ProgressDeadlineExceeded`**; the controller sets a condition, and authorized operators/automation must decide next steps.

### 15.10. Drilling Pod template rollback

~~~bash
# Only in the lab namespace, after recording observed outcomes.
kubectl -n patch-impact-lab-003 rollout undo \
  deployment/impact-demo

kubectl -n patch-impact-lab-003 rollout status \
  deployment/impact-demo --timeout=180s

kubectl -n patch-impact-lab-003 rollout history \
  deployment/impact-demo
~~~

**Expected:** Deployment reverts to the previous Pod template revision if history remains and readiness passes. If the prior revision used a **mutable tag**, the re-pulled image could differ from the original bytes; that is why production must roll back to a **previous approved immutable digest**.

**Risk:** Rollback can reintroduce known CVEs. Require a decision owner, replacement fix deadline, temporary exposure reduction, and awareness that database/schema/queue restorations lie outside **`kubectl rollout undo`**.

### 15.11. Controlled cleanup

~~~bash
kubectl -n patch-impact-lab-003 get deployments,services,pods

# ONLY when this new namespace belongs entirely to the lab.
kubectl delete namespace patch-impact-lab-003
~~~

Never delete namespaces holding others' resources. Never use wildcards to delete cluster resources. If an incident or test failure needs investigation, preserve logs/evidence before cleanup.

### 15.12. Lab D acceptance table

| Check | Expected | Limitation |
| --- | --- | --- |
| Isolated namespace & PSA | Enforces Restricted on test namespace | Does not prove all namespaces enforce |
| Pod `securityContext` | Non-root, RO rootfs, seccomp/caps | Does not prove unexploitable |
| Baseline 2 replicas Ready | Sample HTTP server responds | Does not verify real business app |
| Candidate pinned digest | Approved/verified source | Does not prove CVE fixed without advisory/SBOM |
| Rolling update | New Pod UIDs/approved `imageID`, Ready | Not a weighted canary |
| Negative writable test | `/etc` unwritable | Does not evaluate every volume |
| Rollback | Previous Pod template redeployed | Does not roll back DB/external state |
| Resource/SLO | No anomalies on test workload | Production SLO still needs real telemetry |

## 16. Go/no-go and phased rollout from staging to production

### 16.1. A workflow with multiple control gates

~~~mermaid
flowchart TD
    R["Remediation PR"] --> I["Inventory + SBOM diff + vendor advisories"]
    I --> SC{"Security gate"}
    SC -- Fail --> HOLD["Hold + fix/risk decision"]
    SC -- Pass --> T["Unit, ABI, contract, TLS and perf tests"]
    T --> FC{"Functional gate"}
    FC -- Fail --> HOLD
    FC -- Pass --> ST["Staging on supported node/runtime matrix"]
    ST --> CAN["Canary or bounded rolling update"]
    CAN --> SLO{"SLI/SLO + security checks"}
    SLO -- Pass --> P["Promote same immutable digest"]
    SLO -- Fail --> RB["Pause/rollback + investigate"]
    RB --> R
~~~

### 16.2. Phases and decision thresholds

| Phase | Required evidence | Approver |
| --- | --- | --- |
| **PR review** | Advisory, dependency diff, scope, rollback proposal | App owner + DevSecOps |
| **CI build** | Reproducible recipe, SBOM, vulnerability gate, signature/provenance | Platform/CI policy |
| **Staging** | API/ABI/TLS/DB tests, seccomp/PSA, perf baseline | QA/app team |
| **Initial canary** | Exact digest, small monitored traffic, alert routing | SRE/on-call |
| **Expand canary** | Sufficient sample window, stable errors/latency/memory and security signals | SRE + security owner |
| **Production rollout** | Change window, max surge/unavailable, PDB/DB compatibility | Change approver |
| **Post-rollout** | Actual `imageID`s, signed artifact, zero new critical findings, SLO | App/SRE/security |

**Never invent a "standard" canary percentage or p95 threshold for all systems.** Set thresholds from each service's baseline, traffic volume, risk profile, and impact window. For low-traffic services or long-running background jobs, HTTP 200 readiness is insufficient; tailor canaries to workload behavior.

### 16.3. Node OS updates differ from image updates

When a CVE affects the **kernel, kubelet, containerd, CNI, or node OS**, the workflow typically requires new/patched node pools + cordon/drain/reschedule under platform policy:

- Verify Kubernetes–CRI–CNI–kernel version compatibility.
- Ensure PodDisruptionBudgets, cluster capacity, and storage attach/detach behavior.
- Canary NodePools across amd64/arm64 and runtime isolation classes.
- Test CSI volumes, DNS, service mesh, eBPF/Falco/Tetragon, and GPU/device plugins where applicable.
- Verify the real kernel/CRI patch on nodes; rebuilding app images **does not fix** kernel CVEs.
- Have node rollback/reprovision procedures per provider runbook—never use **`kubectl exec`** to upgrade node packages.

Treat node patching as a separate change train; avoid bundling it with app dependency patches unless technically mandatory.

## 17. Post-deployment checks: right package and right application

### 17.1. Three non-interchangeable forms of evidence

1. **Artifact evidence:** Image digest, SBOM, package release, vendor advisory, signature.
2. **Runtime evidence:** Kubernetes actually runs the approved `imageID`/revision across replicas/nodes/platforms.
3. **Behavior evidence:** App tests, SLI/SLO, TLS/DB error rates, security posture, logs/traces, runtime alerts.

An artifact with a fixed advisory while Pods remain un-rolled still leaves exposure. A successful rollout whose app fails contracts is a regression. A healthy app with a signature mismatch still violates supply-chain policy.

### 17.2. Monitoring to have in place before updating

- **Application:** p95/p99 latency, error rate/5xx, business transactions, retries/timeouts, external dependency failures.
- **Container/Pod:** `OOMKilled`, restarts, memory RSS, CPU throttling, image pulls, readiness, startup probe failures.
- **Kubernetes:** Deployment conditions, ReplicaSet counts, scheduling, PSA admission, RBAC, NetworkPolicy flows.
- **Security:** New critical findings, runtime secret/socket access, image verification failures, unexpected egress.
- **Registry/CI:** Image digest/tag mutations, signatures/provenance, SBOM publication, and scanner DB version.
- **Native compatibility:** Missing-symbol crashes, TLS handshake errors, certificate validation, timezone/locale anomalies.

Record **pre/post timelines, build/deploy timestamps, change ID, image digest, node pool, and release revision**; never rely on a single dashboard or single point-in-time snapshot.

### 17.3. Lifecycle patch tracking

For immutable containers, patches apply by **replacing images and Pods**, not modifying packages on a container's live filesystem. Verify **all replicas** moved off the old digest before closing tickets. Scheduled Jobs/CronJobs, DaemonSets, StatefulSets, and ephemeral Pods each follow different rollover rules; inventory each type separately.

If an image tag is overwritten yet workloads use **`imagePullPolicy: IfNotPresent`** with that same tag, nodes may reuse cached artifacts. **`imagePullPolicy: Always`** re-resolves tags when new Pods start, yet **does not replace digest pinning** and **does not replace running Pods**.

## 18. Troubleshooting after updating OS packages or libraries

| Symptom | Possible cause | Safe investigation |
| --- | --- | --- |
| Scan flags old CVE despite version bump | Vendor backport, stale DB/advisory, or another package of same name | Check vendor-fixed release and artifact subject |
| CVE disappears with zero package delta | Scanner DB/rule shift or prior false positive | Compare scanner DB/source and real packages |
| Docker build uses old package | Cached layer, un-bumped base digest, stale repo snapshot | Check `--pull`/`--no-cache` and locked sources |
| Image has more packages than expected | New transitive dependencies or recommends | SBOM diff and package manager resolver |
| `ImagePullBackOff` | Wrong digest, registry auth, missing arch/manifest | Check signed subject, pull events; never open anonymous registries |
| `CrashLoopBackOff` | Missing shared lib, ABI, app config, UID | Logs/previous logs, linker/native smoke checks |
| Exec format error | Wrong CPU architecture/manifest | Compare target platforms and buildx outputs |
| Module import error | Wheel/native addon mismatch with libc/runtime | Dependency lock, manylinux/musllinux, toolchain |
| TLS handshake fails | OpenSSL defaults/ciphers, CA cert chain, mTLS | Positive/negative tests; never disable verify |
| DNS errors after base update | libc resolver, NSS, Alpine musl behavior | DNS search domains, `ndots`, network policies |
| Timezone/DST behavior shifts | `tzdata` update or hardcoded timezone assumptions | UTC/local conversions, fixed test dates |
| Unicode/collation drift | ICU/locale/database client change | Compare golden outputs and index rules |
| App previously wrote files, now permission denied | Rootless/non-root or read-only rootfs, volume UID | PodSpec, volume ownership; never enable `privileged` |
| Pod Ready yet business logic fails | Readiness ignores DB/queue/API | Contract/e2e and business SLIs |
| p95/memory increases | TLS/library implementation, native allocations | Canary baseline, CPU/memory profiling |
| Rollout stuck | Probe failures, quotas, node resources, PDB/scheduling | `kubectl describe`/events, status conditions |
| Rollback fails to restore data | Schema migration/external changes | DB rollback plan, compatibility windows |
| `docker exec apt upgrade` disappears | Mutable container loses changes on recreate | Rebuild image + digest deploy |
| Kernel CVE persists | Image packages differ from node kernel | Node patch plan, verify kernel/CRI |
| gVisor workload fails after patch | Syscall/ABI differences, sandbox compatibility | RuntimeClass/node tests and logs |

### 18.1. Diagnostic order

1. **Verify exact cluster/context and image digest**; never run commands in production thinking it is staging.
2. Compare **baseline/candidate sources**, package diffs, lockfiles, image architecture, scanner DB, and advisories.
3. Inspect linker/startup/app logs, probe failures, and Kubernetes Events.
4. Check **OS/runtime/library compatibility**, especially native addons, OpenSSL/CA, and glibc/musl.
5. Compare metrics/SLIs between canary and stable under equivalent traffic.
6. If risk is rising, stop rollout/roll back per runbook, documenting the decision and returning CVE risk.
7. Open a PR fixing the right component rather than disabling security policies to "make it work."
8. Rebuild, scan, test, and promote the newly verified digest.

## 19. Runbook: patch causes TLS failure or ABI regression in production

**Scenario:** A new app release uses an image with updated OpenSSL/CA packages. Rolling update begins, yet canary sees rising TLS/mTLS errors to a partner system, p95 spikes, and readiness does not cover that business path.

### 19.1. Detection and classification

1. Confirm **change ID, candidate digest, Pod UIDs/node pools**, rollout start time, and error onset.
2. Review staging **positive/negative TLS test results**; which evidence was missing?
3. Inspect alerts from app logs, network flows, gateways, mTLS trust bundles, and certificate rotation logs.
4. Determine whether the fault lies in **CA trust store, minimum protocol/cipher shifts, cert chain**, SNI, or app config—do not assume the CVE patch itself was wrong.
5. Compare raw SLOs vs. stable Pods and check request volume to avoid low-sample misreads.

### 19.2. Containment and rollback

1. **Pause/stop rollout** or route traffic off canary per existing design.
2. When customers are impacted, follow approved rollback to the **last-known-good digest** if state/schema-compatible and owner-approved.
3. Record security risk of returning to the old image and apply time-bound compensating controls (NetworkPolicy, firewall, feature disable) where appropriate.
4. If **CA/certificate validation fails**, **never** disable TLS verification, allow insecure ciphers, or drop mTLS as a temporary fix.
5. If a partner uses legacy crypto configs, coordinate migration/PKI remediation with service owners before retrying.
6. If exploitation is suspected, correlate runtime logs, credential scopes, and registry audits; IR may be required beyond rollback.

### 19.3. Fix and redeploy

- Fix trust chains, CA bundles, or app integration in reviewed source; never add arbitrary CAs from untrusted sources.
- Add TLS positive/negative/contract tests to CI.
- Rebuild a new candidate, pin its digest, scan, and re-sign; never edit running images.
- Test on production-equivalent nodes/runtimes/architectures and inspect metrics.
- Drill a bounded canary and rollback before promoting.
- Conduct a postmortem on root cause, test gaps, and required policy updates.

**Rolling back a workload does not roll back database schemas, external system configs, or secret rotations.** If any of those changed, execute separate recovery plans rather than assuming one Kubernetes command restores the entire service.

## 20. Runbook: CVE persists after update while the app passes health checks

**Scenario:** App smoke/contract tests PASS and Pods are Ready, yet the scanner still flags a critical finding supposedly fixed in an OS library.

### 20.1. Verify before concluding the update failed

1. Check **actual `imageID`** of all Pods in that revision; does any Pod still run the old digest?
2. Confirm the scanner scanned the **candidate runtime image** rather than a build stage, stale cache, or mutable tag.
3. Reconcile distro/vendor, package `epoch:version-release`, and advisory fixed version.
4. If the package is **third-party, vendored, or a static binary**, does the OS vendor scanner cover it?
5. Check scanner DB timestamp, source, and vulnerability description; a newer DB may reveal newly disclosed issues absent from the previous scan.
6. Verify whether any VEX/`NOT_AFFECTED` assertion binds cryptographically to the exact subject digest rather than an ad-hoc waiver.
7. Inspect all published image architectures; arm64 and amd64 hold different package sets.
8. Record **`FIXED`/`NOT_AFFECTED`/`OPEN_UNFIXED`/`OPEN_FIX_AVAILABLE`/`UNKNOWN`** with evidence links.

### 20.2. Decisions

| Outcome | Action |
| --- | --- |
| Package still vulnerable, fix available | BLOCK promotion or open new remediation PR |
| Vendor backport fixed, upstream scanner wrong | Record vendor advisory and scoped false-positive triage |
| Third-party package lacking advisory | Escalate vendor/source, add binary/SCA scanning |
| No current fix available | Risk exception with owner, expiry, exposure reduction, re-evaluation |
| Pods not yet on candidate digest | Complete rollout/redeployment per change plan |
| Newer scanner DB surfaced new CVE | Open a new ticket; never rewrite past gate history |
| App tests PASS yet security gate FAILS | **Never** self-approve just because the service runs |

**All waivers require package/provenance/advisory grounding and expiries.** Never ignore an entire severity tier or disable scans to make CI green.

## 21. Remediation policies and measuring effectiveness

### 21.1. Useful metrics

| KPI | How to measure | Pitfalls to avoid |
| --- | --- | --- |
| Time to remediate | Advisory/triage → rollout of fixed digest | Never measure from PR merge date alone |
| Fix coverage | Replicas running the corrected digest | Never count new tags alone |
| Residual exposure | Remaining affected findings + reachability/risk | Treating all CVEs as equal risk |
| Regression rate | Test/canary failures and rollback incidents | Measuring only green build rate |
| Artifact traceability | % images with SBOM/signature/provenance | Treating a signature as "app secure" |
| Scan data freshness | Age of scanner DB/advisory sources | Mixing finding counts across DB versions silently |
| Multi-arch parity | OS/app packages, scans, smoke tests per platform | Assuming amd64 PASS = arm64 PASS |
| Exception hygiene | Owners, expiries, re-evaluations, and evidence | Unexpiring exceptions |
| Recovery readiness | % releases with approved immutable rollback artifacts | Mutable tag rollbacks hard to reproduce |
| Post-deploy health | p95/p99, error rates, OOMs, SLOs | Checking `rollout status` alone |

**SLA thresholds** for Critical/High/Medium depend on environment, real-world exploitation, internet exposure, sensitive data, and organizational policy. Never fabricate a single universal deadline.

### 21.2. Admission/CI policies to protect

- Block unverified image digests in production when policy requires signatures.
- Require SBOMs bound to subject digests and scanner/advisory sources.
- Block fix-available CVEs per risk thresholds and owner-backed exceptions.
- Prevent unreviewed changes to package repos or trust roots.
- Scan for secret leaks in build contexts/artifacts; never place credentials in `ARG`/`ENV`/`COPY`.
- Never elevate capabilities, `privileged`, `hostPath`, or ServiceAccounts just to get a new image running.
- Define intentional business-continuity fail-open vs. fail-closed behavior when scanners/registries/admission are unavailable.
- Audit and review emergency waivers/rollbacks post-incident.

## 22. Common mistakes and quick reference

| Wrong practice | Why it is wrong | How to fix it |
| --- | --- | --- |
| "Higher version means fixed" | Distro backports, package provenance, and advisories differ | Check vendor-fixed versions |
| "Scanner sees no CVEs so image is safe" | Coverage gaps, static binaries, third-party sources, DB freshness | Combine SBOM, SCA, VEX, threat model |
| "`apt upgrade` inside a Pod is enough" | Ephemeral instances, untraceable, replica drift | Rebuild immutable images |
| "I changed the `FROM` tag" | Mutable tags, caching, and separate rollouts | Resolve digest, rebuild, deploy exact digest |
| "Image digest changed so patch succeeded" | Metadata or unrelated files can alter digests | Package delta + CVE advisory + tests |
| "`--no-cache` pulls fresh bases" | Base pulls and build-layer cache are separate | Use `--pull` for tags; PRs to bump digests |
| "Changing major libc is like a minor patch" | ABI and binary compatibility shift | Broad regression/migration testing |
| "`apt` updates resolve kernel CVEs" | Kernel runs on the host node | Node OS/kernel maintenance |
| "Unit tests alone are enough" | TLS/DB/integration/perf/runtime remain untested | Workload-matched test matrix |
| "Readiness 200 proves business health" | Probe tests only a single endpoint | Business SLI/contract tests |
| "`rollout undo` fixes everything" | DB/state/credential changes live outside Pod templates | Dedicated rollback plan |
| "Disable TLS verify if mTLS fails" | Loses peer authentication, increases risk | Fix PKI/CA/compatibility |
| "Image signature guarantees zero CVEs" | Signatures only cover identity/integrity | Separate scan/advisory/tests |
| "No need to test arm64" | Package resolution and native ABIs differ | Multi-arch build/test matrix |
| "Disable scans / ignore-unfixed to go green" | Hides risk and breaks audit trails | Scoped exceptions with owner/expiry |
| "K8s image update patches Node kernel" | Two separate failure domains | Independent node patch train |

## 23. Implementation checklist for patching OS packages and libraries

### Before starting

- [ ] Confirm owner/service, threat model, CVE/vendor advisory, and actual exposure.
- [ ] Confirm OS release/support lifecycle, platform/architecture, and base image provenance.
- [ ] Capture baseline immutable image digest, running `imageID`s, and package inventory.
- [ ] Capture OS/app SBOMs, lockfiles, build metadata, scanner DB/version, and findings.
- [ ] Classify package sources: OS vendor, third-party, language registry, or static binary.
- [ ] Build compatibility matrix: libc/musl, OpenSSL, CA, timezone, locale, DB, network, runtime backend.
- [ ] Confirm last-known-good digest and state/schema rollback plan.

### Build and security gates

- [ ] Update base digest or dependencies/lockfiles cleanly in scope with code review.
- [ ] Never patch live Pods via `apt`/`pip`/`npm`; always rebuild images.
- [ ] Run `apt-get update`/install in the same `RUN`; use approved package repos and clean caches.
- [ ] Zero tokens in Dockerfile `ARG`/`ENV`/`COPY` or image layers.
- [ ] Inspect added/removed transitive dependencies, native binaries, and license shifts.
- [ ] Rebuild via trusted CI, generate SBOM, and sign the exact candidate digest.
- [ ] Scan OS/language packages against vendor advisories; verify fixed/affected/unknown.
- [ ] Backports/VEX/waivers backed by evidence, owners, and expiries.
- [ ] Test multi-arch if the organization releases multiple platforms.

### Functional and negative testing

- [ ] Unit, contract, integration, e2e, and migration tests PASS.
- [ ] Positive/negative TLS tests without disabling certificate verification.
- [ ] Test DNS/NSS, CA trust, timezone/DST, Unicode/collation, ABI/native extensions.
- [ ] Non-root, read-only rootfs, seccomp/caps, and Secret volume permissions remain compliant.
- [ ] Performance, startup, memory/OOM, and readiness/liveness meet SLOs.
- [ ] Lab A synthetic package/CVE gate negative and positive cases PASS.
- [ ] Lab B package diff accurately compares two approved image digests without guessing counts.
- [ ] Lab C catches valid-input regressions while enforcing security validation.
- [ ] Lab D staging Pods Ready, `imageID` verified, rollback tested.

### Staging, rollout, and response

- [ ] Staging runs the exact candidate digest and production-matching platform/runtime.
- [ ] Canary/rolling strategy, `maxUnavailable`/`maxSurge`, resource headroom, and PDB reviewed.
- [ ] Stop thresholds defined for latency/error rate, availability, and security alerts.
- [ ] Never use mutable tags as rollback proof; retain immutable baseline digest.
- [ ] Both rollout status and **actual Pod `imageID`s** verified.
- [ ] No policy-violating `hostPath`/`privileged`/ServiceAccount added to "fix" permission errors.
- [ ] On-call/security owner, change record, blast radius, and rollback conditions documented.
- [ ] Post-deploy check confirms all relevant replicas/Jobs/DaemonSets moved to the new digest.
- [ ] Ticket closed only when the corrected version runs live, tests/SLOs hold, and residual risk has an owner.

## 24. Scenario exercise and rubric

**Scenario:** A team owns an order-processing API on Kubernetes using a Debian-based image with HTTP libraries installed via `pip`. A security scan flags a CVE in a crypto library. SRE wants to update the base tag within the same distro; a developer wants to upgrade all Python packages to `latest`; another group proposes switching straight to Alpine to cut scanner CVE counts. CI turns green, yet canary hits TLS handshake failures with a partner and startup time doubles. The registry only stores tag **`orders:stable`** with no recorded image digest or release provenance.

### 24.1. Tasks

1. Classify whether the CVE sits in a distro OS package, Python package, bundled binary, or node kernel, and explain how to tell.
2. Collect baseline image digest, package versions, lockfiles, SBOM, and scanner DB version.
3. Consult vendor/maintainer advisories, distinguishing backports from upstream versions.
4. Separate base-patch PR scope from Python dependency upgrades and state the risks of bundling both.
5. Design tests for OpenSSL/CA, positive/negative TLS, database protocols, and Unicode/serialization.
6. Explain why **Debian → Alpine** is not a simple patch bump and plan musl/native wheel testing.
7. Design a package/SBOM delta report, policy for added transitive deps, and CVE gate.
8. Describe pinning the exact candidate digest, signing/provenance, and checking runtime `imageID`s.
9. Define canary guardrails, stop thresholds, evidence collection, and rollback.
10. Explain why rolling back the Kubernetes Pod template does not roll back DB schemas.
11. Build a risk record if the vendor lacks a fix or temporary rollback to a CVE-bearing image is required.
12. Explain how to fix the TLS failure **without disabling certificate verification**.
13. Design amd64/arm64 tests and gVisor node pool checks where applicable.
14. Issue a GO/HOLD/NO-GO decision spanning security, functional, and operational gates.
15. Describe post-deploy monitoring required to close the remediation ticket with evidence.

### 24.2. Rubric

| Criterion | Required evidence |
| --- | --- |
| Scope | Distinguishes image OS, app libraries, node kernel, and scanner DB |
| Advisory | Vendor-fixed version/backport, affected status, reasoned residual risk |
| SBOM/version diff | Added/removed/changed deps, transitive graph, and source provenance |
| Security | SCA/CVE gate, signature/provenance, secret-free build |
| Compatibility | ABI/TLS/CA/DNS/locale/timezone/DB and platform coverage |
| Functional tests | Positive/negative/contract/performance criteria met |
| Rollout | Tested digest, real Pod `imageID`s, readiness/SLI guardrails |
| Rollback | Immutable prior artifact, DB/external state plan, returning CVE risk |
| Operations | Owners, observability, audit, waiver expiry, and remediation SLA |
| Evidence | Data-backed GO/HOLD/NO-GO, never guessed from tags or scanner counts |

### 24.3. Self-check questions

1. Why must a CVE in an image still be triaged even if the app does not call that package?
2. Why can an OS vendor backport fix carry an older upstream version number?
3. How does a language-level package differ from an OS package of the same name?
4. Why might upgrading the `libssl` OS package fail to patch a static binary?
5. When `docker build` uses a tag, how do `--pull` and `--no-cache` behave differently?
6. Digest pinning aids reproducibility, yet what drawback arises without update automation?
7. Why not run `apt upgrade` directly inside a production Pod?
8. When switching from glibc to musl, which native extensions/ABIs must be tested?
9. Why can a `ca-certificates` patch break partner mTLS?
10. Why must negative TLS tests confirm untrusted certificates are still rejected?
11. Why doesn't a disappearing scanner finding always mean a package was fixed?
12. When PURL/package identities are wrong, how can an SBOM diff mislead?
13. Why store the scanner DB version alongside scan output?
14. Do `rollout status PASS` and actual `imageID PASS` prove no business regressions occurred?
15. Does `maxUnavailable: 0` guarantee absolute zero downtime?
16. Why is `python http.server`'s `/` returning 200 only a smoke test?
17. Why isn't a rolling update automatically a weighted canary?
18. Does rolling back a Deployment roll back PVCs or database schemas?
19. When returning to an image with a CVE, who must accept the risk and for what duration?
20. Why must kernel CVEs be handled on nodes rather than in Dockerfiles?
21. What parity evidence is needed for systems running both amd64 and arm64?
22. When no vendor fix exists, what exposure-reduction measures can be considered?
23. Why test runtime-specific backends like gVisor/Kata separately?
24. What reasons force holding a release even when the image is signed and scans clean?

## 25. References and key takeaways

**Official technical documentation for verifying syntax and tool-version behavior:**

- Docker — Building best practices: https://docs.docker.com/build/building/best-practices/
- Docker — Build cache: https://docs.docker.com/build/cache/
- Docker — Pull by digest: https://docs.docker.com/reference/cli/docker/image/pull/
- Docker — Multi-platform builds: https://docs.docker.com/build/building/multi-platform/
- Docker — Dockerfile reference: https://docs.docker.com/reference/dockerfile/
- Kubernetes — Deployments and rollout status: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- Kubernetes — Rolling update walkthrough: https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Configure security context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Kubernetes — Disruptions/PDBs: https://kubernetes.io/docs/concepts/workloads/pods/disruptions/
- Kubernetes — Image management: https://kubernetes.io/docs/concepts/containers/images/
- Trivy — Vulnerability scanner/advisory sources: https://trivy.dev/docs/latest/guide/scanner/vulnerability/
- Debian — Security tracker: https://security-tracker.debian.org/tracker/
- Ubuntu — Security notices: https://ubuntu.com/security/notices
- Red Hat — Security updates: https://access.redhat.com/security/updates/
- SPDX — SBOM specification: https://spdx.dev/
- CycloneDX — SBOM specification: https://cyclonedx.org/
- OWASP — Software Component Verification Standard: https://owasp.org/www-project-software-component-verification-standard/

### Core takeaways

- **Updating is not remediation:** prove the package is fixed per advisory, the artifact was rebuilt, and runtime executes the exact candidate digest.
- **CVE scans are only one source:** vendor backports, third-party packages, static binaries, VEX, SBOM completeness, and scanner DBs all shape results.
- **OS package bumps can alter ABI/TLS/CA/`tzdata`/locale**, while language library bumps can alter APIs/transitive graphs; test contracts and negative behaviors.
- **Never patch live Pods via `apt`/`pip`/`npm`:** immutable image rebuilds and digest promotion with provenance provide the control path.
- **Digest pinning + update automation** deliver both artifact traceability and reviewed patches; mutable tags are insufficient for auditing.
- **Staging/rolling updates need probes + SLI/SLO + security gates**, not just `kubectl rollout status PASS`.
- **Rollbacks always have limits:** prior images may retain CVEs, DB/external state does not self-revert, and Pod templates do not represent all system state.
- **Record owners, evidence, and expiring exceptions:** a change is DONE only when the fixed image actually runs live, tests stay PASS, and residual risk is governed.
