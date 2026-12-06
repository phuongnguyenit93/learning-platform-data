# Planned Updates for Host OS, Daemon, and Base Images

A team discovers a security vulnerability patched in an OS library. They run `apt upgrade` on the Docker host, see the host package update, and mark the ticket “resolved.” Yet the application continues running inside an image built three months earlier containing the old library version. Elsewhere, a team rebuilds their image from a patched base image while delaying Docker Engine updates; a host runtime/daemon vulnerability remains unpatched. Another organization upgrades the daemon directly on a server running a database with no outage plan, and is surprised when containers are disrupted.

These three scenarios show that **patching the host OS, patching the Docker platform, and patching image contents are three interconnected yet independent change lifecycles**. No single `docker pull` or `apt upgrade` command secures the entire stack. Every update must also be scheduled, compatibility-tested, rolled out, monitored, and backed by a recovery plan.

This lesson belongs to the **Container Security** chapter of the Docker module. Its goal is establishing a continuous update program across Linux/Windows/macOS hosts, Docker Engine/daemon, runtimes, BuildKit/Compose/Docker Desktop, and base images—applying risk-based prioritization, evidence-backed verification, reduced exposure windows, and avoiding reckless updates that break apps or corrupt data.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the layers: **host OS/kernel**, **Docker daemon/runtime**, **Docker Desktop**, **base image**, **application dependencies**, and **running containers**.
2. Explain why updating the host OS **does not patch packages inside existing images**, and rebuilding an image **does not patch the host kernel/daemon**.
3. Collect version inventories, package sources, base image digests, container image IDs, SBOMs, and exposure scope to prioritize patching.
4. Design a regular update cadence alongside a **risk-based emergency patching** path with owners, deadlines, exception approvals, and verification evidence.
5. Understand the operational impact of updating the kernel, Docker Engine, `containerd`, `runc`, Buildx/BuildKit, Compose, and Docker Desktop—without mistaking `live-restore` for a zero-downtime guarantee.
6. Use `docker build --pull --no-cache` properly, manage base digests, and roll out **new containers** from updated images.
7. Design staging/canary/maintenance-window workflows, healthchecks/readiness, data backups, rollbacks, and post-update monitoring.
8. Build a safe, isolated candidate image, inspect its base image, and run it unprivileged without touching the real daemon/host.

## 1. Map of Layers Requiring Updates

A containerized application depends on multiple software layers. Vulnerabilities at each layer require different remediation paths:

```mermaid
flowchart TB
    H["Host OS + kernel + firmware / hypervisor"] --> D["Docker Engine / dockerd + containerd + runc"]
    D --> B["Buildx / BuildKit, Compose, and image store"]
    B --> I["Image: base OS userspace + language runtime"]
    I --> A["Application libraries + source + config"]
    A --> C["Running container: image ID + mounts + privileges"]
    C --> S["DB/volumes/secrets + external services"]
```

This diagram shows **responsibility boundaries**, not necessarily strict nesting. For instance, the Compose CLI runs externally, and BuildKit may run as a separate builder.

| Layer | Example Components | Where to Update? | Evidence to Verify |
| --- | --- | --- | --- |
| **Host OS/kernel** | Linux kernel, networking, filesystem drivers, cgroups, host OpenSSL, systemd | OS package manager/image + reboot when needed | `uname -r`, OS package inventory, booted kernel, host tests |
| **Docker Engine** | `dockerd`, API/daemon, networking/storage integration | Docker Engine packages/releases on daemon host | `docker version`, daemon logs, service health |
| **Container runtime** | `containerd`, `runc`/OCI runtime, shims | Per distro/Docker packaging and dependency support | Package/runtime versions, container lifecycle tests |
| **Build/deploy tooling** | Buildx, BuildKit, Docker Compose plugin | Plugin packages, builder images/containers, CI images | `docker buildx version`, `docker compose version`, build/deploy tests |
| **Docker Desktop** | Desktop app/backend VM, embedded Engine, WSL integration | Vendor-supported Desktop update channels | Desktop release notes, diagnostics, file sharing/network tests |
| **Base image** | Alpine/Debian/Ubuntu userspace, Python/Node/JRE | Update tag/digest in Dockerfile and rebuild | Base digest, OS/package versions, scan/SBOM |
| **App dependencies** | npm, pip, Maven, Go modules, native libs | Lockfiles/manifests, rebuild/test | Dependency inventory, CI tests, scans |
| **Running containers** | Containers spawned from old image IDs | Recreate/roll out with new image | Container `.Image`/image digest, health/smoke tests |
| **State and external services** | Databases, proxies, object storage, secret managers | Product/backend-specific upgrade workflows | Backup/restore, schema, compatibility, auth/TLS |

**Principle:** match every vulnerability to the **component that actually contains it**. A kernel CVE is not fixed by upgrading Alpine packages inside a container; an image library CVE does not vanish merely because the Linux host rebooted.

## 2. Linux Containers Do Not Carry an Independent Kernel

On standard Linux Docker Engine, Linux containers share the **host's kernel** via namespaces, cgroups, and related isolation layers. Linux images typically package **userspace** components—shells, libc, language runtimes, and libraries—not a separate running kernel per container.

Implications:

- **Kernel/driver** bugs can impact multiple containers on the same host, even with freshly updated images.
- A kernel patch installed on disk while the host still runs the older booted kernel **is not yet active**; verify platform-supported live patching or schedule a reboot.
- Updating packages like `openssl` or `libc` **on the host** does not touch same-named packages **inside immutable images**.
- A running container holding libraries already loaded in memory may need restart/recreation to pick up updated artifacts, depending on packaging.

### Docker Desktop Adds a VM Layer

On macOS/Windows, Linux containers run inside Docker Desktop's Linux backend/VM. You must track the **user machine OS**, **Desktop/VM/WSL backend**, **Engine inside**, and **container images**. Patching Windows/macOS does not automatically update the Linux backend or container base images.

For Windows containers, kernel and host/image compatibility follow Windows isolation modes and Windows versions; do not apply Linux package-manager recipes verbatim there.

## 3. An Update Is Complete Only with Evidence

“Upgraded” can mean at least four different states:

1. **Patch available:** vendor published a fix.
2. **Patch downloaded/installed:** new package or image exists on host/registry.
3. **Workload running new version:** daemon runs the new version, host booted the patched kernel, containers recreated with the approved image.
4. **Operational safety verified:** functional, security, data, logging, and traffic checks pass post-rollout.

Never close a ticket simply because one command returned exit code 0. A new image might sit pulled while the service still runs the old image ID, or the Engine package upgraded while the daemon failed to restart properly.

### Evidence Table

| Question | Available Evidence |
| --- | --- |
| Which host was patched? | Host/VM inventory, environment, Docker context |
| Before/after OS/kernel? | `/etc/os-release`, `uname -r`, package inventory, reboot record |
| Which daemon/runtime is live? | `docker version`, `docker info`, package/version metadata |
| Which build produced the image? | Commit, Dockerfile, lockfiles, base digest, CI/build provenance |
| Which image sits in the registry? | Repository + **manifest digest** of pushed artifact |
| Which image is the container running? | `docker inspect CONTAINER --format '{{.Image}}'`; match against approved image/digest |
| Was the vulnerability resolved? | Post-build scan + advisory + package version/fix state |
| Does the release work? | Healthcheck, API smoke tests, latency/error rates, data checks |
| Can we recover? | Data backups, old artifacts, rollback steps, restore tests |

**Never rely solely on tag names** as version proof: `latest` and even version tags can be overwritten. Digests uniquely identify artifact content, yet a digest **does not prove** publisher trustworthiness, clean source, or zero vulnerabilities.

## 4. Inventory: Start by Observing, Not Modifying the System

On a **Linux Docker Engine host** you are authorized to administer, these **read-only** commands establish baseline context:

```bash
cat /etc/os-release
uname -r
docker context show
docker version
docker info --format 'name={{.Name}} os={{.OperatingSystem}} driver={{.Driver}} root={{.DockerRootDir}}'
docker compose version
docker buildx version

docker ps --format 'container={{.Names}} image={{.Image}} status={{.Status}}'
docker image ls --digests
```

In multi-context setups, `docker version` displays the **local CLI version** alongside the **remote server/daemon version**. Record both; never assume `uname -r` on a laptop CLI matches the **remote Docker daemon's** kernel.

### Check Package Inventory Based on How Engine Was Installed

For example, on Ubuntu/Debian hosts installed from Docker's official repository:

```bash
dpkg-query -W \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

apt-cache policy docker-ce containerd.io
```

Do not assume these exact package names across every distro. Hosts using distro `docker.io`, rootless installs, binary tarballs, Docker Desktop, or other package managers have different package lists and update channels.

### Record Key Configuration for Running Containers

```bash
docker inspect CONTAINER \
  --format 'image_id={{.Image}} restart={{json .HostConfig.RestartPolicy}}'
docker inspect CONTAINER \
  --format 'mounts={{json .Mounts}}'
docker inspect CONTAINER \
  --format '{{json .State.Health}}'
```

Fields like `.State.Health` are absent if the image/container defines no HEALTHCHECK. Full inspect outputs can also reveal sensitive metadata or env vars; extract only needed fields.

**Never paste full secrets or token-bearing outputs into public tickets.** Inventories need owners, assets, release versions, fix deadlines, and sufficient evidence.

## 5. Triage Risk Before Selecting Patches

Not every scanner-reported CVE carries identical priority or remediation paths.

Triage should weigh:

- **Impact:** host escape, daemon compromise, service RCE, privilege escalation, data leakage, denial-of-service.
- **Exploitability:** public/active exploitation, authentication required, local access vs. Internet reachability.
- **Exposure scope:** Internet-facing ingress, privileged containers, shared hosts, registries/build runners, production nodes.
- **Is the package actually invoked?** Presence in an image does not mean reachable code paths. Assess via SBOM, VEX/reachability, and supporting evidence.
- **Fix availability:** patched package version, updated base image, runtime release, distro security backport, or interim mitigations.
- **Change risk:** kernel reboot, daemon/storage driver changes, ABI/binary compatibility, database migrations, rollback feasibility.
- **Business criticality and SLA/SLO:** user count, data sensitivity, environment, outage tolerance.

### Practical Priority Matrix

| Scenario | Typically Appropriate Action |
| --- | --- |
| Host/kernel or runtime container-escape bug under active exploitation | **Emergency priority**; reduce exposure, schedule immediate maintenance/canary |
| RCE in runtime package of public API with fixed version | Upgrade dependency/base, test, and roll out replacement containers per risk SLA |
| Vulnerability solely in CI build tools where runner holds high rights | Do not ignore: audit runner privileges, access tokens, inputs, and update builder |
| Package in build stage absent from final runtime image | Assess build/CI surface separately; exclude from runtime findings once proven absent |
| CVE fixed via distro backport while scanner checks upstream version | Verify vendor advisory/package revision and document evidence before marking open |
| No supported fix available yet | Apply mitigations, restrict privileges/networking, monitor advisories, set review date |
| End-of-life (EOL) OS/base image | Plan **migration to a supported branch** instead of endlessly rebuilding the dead tag |

**Never equate “fewer CVEs” with “sufficient risk reduction.”** One privileged container holding a single critical flaw can outweigh an app carrying lower-exploitability findings.

## 6. Organizing Cadence: Regular Cycles Plus an Emergency Fast Track

Practical patch management uses two loops:

1. **Routine cycle:** review advisories, bump bases/dependencies, rebuild, scan, test, and deploy in predictable maintenance windows.
2. **Emergency cycle:** detect actively exploited or severe vulnerabilities, activate responders, shrink exposure immediately if needed, prepare fixes, and roll out cleanly.

**Illustrative internal guidelines** (not legal SLAs or mandatory targets):

| Change Type | Illustrative Cadence | Trigger for Escalating Priority |
| --- | --- | --- |
| Host OS security packages | Weekly review, deploy in maintenance window | Active host/kernel exploitation → emergency |
| Docker Engine/containerd/runc | Per advisories/release notes and maintenance schedule | Daemon/runtime escape or isolation bypass → emergency |
| Docker Desktop dev fleet | Per IT policy and approved release channel | Critical flaw affecting dev/CI machines |
| Base images & app libraries | Routine release build/scan, track EOL | Fixed critical flaw on exposed service |
| Buildx/BuildKit/Compose/CI runners | Per release compatibility matrix | Compromised build/release pipeline or supply-chain advisory |
| EOL base OS/language runtime | Migrate ahead of end-of-support date | Existing risk with no upcoming fixes |

Each organization must set deadlines matching its risk tolerance—never turn an example like “weekly” into an unconditional promise across all systems.

### What Should an Update Ticket Include?

```text
Change ID:
Asset/host/service owner:
Environment and failure domain:
Related CVE/advisory/release note:
Current version / target version:
Image/OS/runtime digest or package revision:
Affected user scope:
Data backup and rollback constraints:
Staging test and canary results:
Maintenance window, on-call engineer, go/no-go:
Post-change verification:
Closure date and evidence:
```

Without explicit owners and post-deploy evidence, patch schedules degrade into lists of “downloaded updates” instead of real risk reduction.

## 7. Updating the Host OS: Packages and Kernel

On Linux hosts, OS updates cover system maintenance, security packages, kernel, firmware, and host components critical to networking/storage/container isolation.

### Before Updating

1. Record **OS version, currently booted kernel, filesystem/storage driver, Docker Engine version**.
2. Read distro/kernel/vendor security advisories and release notes.
3. Confirm free storage capacity, backups, and restore readiness.
4. Identify whether the host is standalone or a cluster node; can traffic drain cleanly?
5. Check compatibility of the new kernel with overlayfs, cgroups, iptables/nftables, network drivers, and kernel modules.
6. Confirm maintenance window, console/SSH recovery access, and on-call owner.
7. Verify on staging or a matching canary node before production.

### Package Inspection Example on Ubuntu/Debian

```bash
# OBSERVATION COMMANDS, do not upgrade the system directly:
cat /etc/os-release
uname -r
apt list --upgradable
```

An **administrator-authorized** update follows distro package workflows rather than blindly running full upgrades on live hosts. Specifically, `apt update` refreshes package metadata **without installing** patches. Install/upgrade steps must be planned and checked for dependency impact.

### When Does a Kernel Update Take Effect?

Installing a new kernel package **does not immediately switch the running kernel**. Compare installed packages against:

```bash
uname -r
```

After an approved maintenance reboot, confirm the **booted kernel** version and verify containers, networking, volumes, and storage. If the platform uses **kernel live patching**, confirm the exact CVE patch is applied and whether a reboot is still required next maintenance cycle.

**Never try to “patch” the host kernel by rebuilding container images.** Linux containers share the host kernel.

## 8. Upgrading Docker Engine, `containerd`, and `runc` via Packages

Docker Engine is more than a single `docker` executable. An installation typically comprises:

- Docker CLI: sends user requests.
- `dockerd`: daemon managing images, containers, networks, volumes, and API.
- `containerd`, `runc`, and shims: create, manage, and execute containers.
- Buildx/BuildKit, Compose plugins: build/deploy workflows, often updated as separate packages.
- Storage/image store, networking components, and daemon configuration.

### Read Release Notes and Check Compatibility

Before upgrading:

- Check OS support, CPU architecture, and minimum kernel requirements of the target release.
- Review release notes for **API/version compatibility**, storage/image stores, networking, rootless mode, daemon config changes, and deprecations.
- Confirm which package supplies `containerd`/`runc` patches in your **current installation method**.
- Verify whether CLI and daemon versions can differ temporarily; never assume arbitrary version pairs stay compatible indefinitely.
- Check Buildx/Compose plugins and CI jobs using newer APIs/flags.
- Verify vendor-supported rollback paths; **downgrading after metadata/storage format upgrades may be unsupported**.

### Example **Approved** Workflow on Ubuntu Using Docker's CE Repo

```bash
# READ-ONLY: inspect available package versions.
apt-cache policy docker-ce docker-ce-cli containerd.io
apt-cache policy docker-buildx-plugin docker-compose-plugin
```

During an **administrator-controlled** maintenance window, Docker's Ubuntu documentation describes upgrading via:

```bash
# ILLUSTRATIVE SYSTEM CHANGE; DO NOT RUN ON LIVE TRAFFIC HOSTS
# WITHOUT A PLAN AND APPROVAL.
sudo apt update
sudo apt install \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

This pulls the **latest version** from the configured repository and restarts services, causing disruption. In production, **pin exact approved package versions** instead of floating upgrades. This recipe does not apply to distro `docker.io` packages, Docker Desktop, rootless setups, or non-APT installs.

**Never purge installs, wipe `/var/lib/docker`, or reset image stores to “finish an upgrade.”** Preserve container/volume data unless an approved migration explicitly removes it.

## 9. Docker Daemon Restarts and `live-restore`: Know the Limits

Daemon/host upgrades can interrupt container management or running apps. Docker offers **live restore** in certain scenarios to keep standalone containers running while the daemon restarts.

Daemon config example:

```json
{
  "live-restore": true
}
```

This is an **illustrative config snippet**, not advice to overwrite an existing `daemon.json`. Some environments support daemon config reloads; test and roll out live-restore under change management first.

### Mandatory Limitations to Remember

- **Does not cover every upgrade type:** Docker documentation limits live-restore across daemon upgrades to **compatible patch releases**, without guaranteeing major version jumps.
- **Does not survive host/kernel reboots:** if the host shuts down, container processes stop too.
- **Does not replace schedulers/HA:** containers stay pinned to that single host rather than migrating elsewhere.
- **Substantial daemon config changes:** changing bridge IPs, storage drivers, or core flags can prevent the daemon from reattaching to running containers.
- **Bounded log pipes:** if the daemon stays down too long and pipe buffers fill, apps writing stdout/stderr can block.
- **Differs from restart policies:** restart policies restart crashed containers/processes; live-restore keeps containers alive during daemon unavailability with specific caveats.
- **Swarm services do not use live-restore the same way as standalone containers**; Swarm orchestration depends on the Swarm control plane.

Therefore, saying “we enabled live-restore so Docker Engine upgrades have zero downtime” is an **overstatement**. Test on matching staging setups and keep maintenance plans ready in case containers still restart.

### When the Host Must Reboot

For high-availability services, **drain traffic, upgrade node by node**, verify sufficient replicas remain healthy elsewhere, and monitor readiness. Single-host Compose provides no automatic multi-host scheduling; maintenance reboots disrupt containers on that host.

## 10. Docker Desktop, Windows/macOS, and WSL: Never Copy Native Linux Recipes

In development, Docker Desktop manages its own update package covering the Desktop app, backend/Engine, VM/WSL integrations, and bundled CLI plugins.

Proper steps:

1. Identify **Docker Desktop version**, host OS version, backend type, and active context.
2. Read Docker Desktop **release notes** and security advisories.
3. Check **Software updates / Check for updates** in Desktop UI per IT policy.
4. Back up critical data/volumes via supported methods and gracefully stop protected workloads before Desktop/backend restarts.
5. Update Desktop from official vendor distribution channels per organizational governance.
6. Re-verify Linux containers run, port publishing, file sharing, WSL integration, proxies, VPNs, certs, and Buildx/Compose.
7. Check application base images: updating Desktop **does not rebuild** images you built earlier.

**Windows/macOS hosts and the Linux VM can patch on different schedules.** A vulnerability in a Python/Alpine image is not fixed simply because Docker Desktop shows a new version.

### Remote Daemons and Docker CLI

When a laptop CLI targets a remote server:

```bash
docker context show
docker version
```

The **Client** version reflects your CLI machine, while **Server** reflects the remote Engine endpoint. Never upgrade Docker Desktop on a laptop and assume a production server daemon is patched.

Never expose an unauthenticated Docker TCP API for patch automation. The daemon holds immense host authority; enforce authenticated, authorized, audited, network-restricted management channels.

## 11. Base Images: Patches Take Effect Only After Rebuilding App Images

Docker images are immutable content artifacts. An application image built from an old base does not change automatically when a registry pushes a newer base tag.

Consider a Dockerfile:

```dockerfile
FROM python:3.13-alpine
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

When the publisher updates `python:3.13-alpine` with patched packages, running app containers **still execute layers from the previous build** until you:

1. Pull/fetch the updated base per policy.
2. **Rebuild** the application image.
3. Scan/test the resulting image.
4. Push to the registry with governed references/versions.
5. **Recreate/roll out** containers onto the new image.
6. Verify the live running artifact and monitor post-deploy.

### `docker pull` Does Not Update Running Containers

```bash
docker pull python:3.13-alpine
```

This updates only the image reference in the local image store. It **does not** patch filesystems of running app containers, does not rebuild app images, and does not swap old containers to new image IDs.

Similarly, `docker compose pull` downloads service images without **deploying** new containers. After approving the image, run `docker compose up -d` or your rollout workflow to recreate containers against the target image/config.

### Never “Patch” Production via `docker exec apt upgrade`

Running a package manager **inside a running container** mutates only its ephemeral writable layer, disappears on recreate, leaves registry artifacts unpatched, and breaks reproducibility, auditing, and rollback.

Honor immutable infrastructure: **update Dockerfile/dependencies, rebuild, test, release a new image, and replace containers**. Any emergency in-container hotfix must be logged as a short-lived exception and replaced immediately by a proper image release.

## 12. What `--pull` and `--no-cache` Do—and Do Not Do

Docker distinguishes two caches:

- **Base image cache:** previously pulled base images in the local store.
- **Build instruction cache:** intermediate layer outputs from past Dockerfile steps.

Test with a lab image:

```bash
docker build --pull --no-cache -t patch-lab:candidate .
```

Effects:

| Option | Primary Effect | What Is Not Guaranteed |
| --- | --- | --- |
| `--pull` | Checks/fetches newer base image for referenced tag | Does not pin tags, does not fix other dependencies |
| `--no-cache` | Ignores cached build-step layers per builder rules | Does not force newer base images, nor clear all cache mounts/volumes |
| Combined | Rebuilds all steps against freshly checked base | Does not guarantee byte-for-byte reproducibility, zero CVEs, or deployment |
| `--platform` | Targets specific architecture where supported | Does not functionally test all platforms |
| Pin `FROM ...@sha256:...` | Locks exact verified base artifact | Does not receive patches until digest is updated |

**Two builds can produce different image IDs due to metadata/timestamps/toolchains even when the base digest hasn't changed.** To verify the base changed, inspect **base manifest digests and package versions**, not merely comparing random image IDs.

### Manage Tags and Digests Together

```dockerfile
# Syntax template; replace with real verified digest:
FROM python:3.13-alpine@sha256:<DIGEST_DA_KIEM_CHUNG>
```

Digests prevent silent upstream drift; the trade-off is **new patches do not pull automatically**. Pair digest pinning with automated dependency-update PRs, Docker Scout recommendations, or scheduled CI bumps reviewed, scanned, and tested.

Never paste sample digests from documentation into real builds. Digests can reference multi-arch indexes or single-platform manifests; confirm target platforms match.

## 13. Updating OS Packages **Inside an Image** Properly

A Debian/Ubuntu-based Dockerfile installing APT packages must avoid reusing stale package indexes cached in an earlier layer:

```dockerfile
# Illustrative for Debian/Ubuntu images with apt; do not use on Alpine.
FROM debian:stable-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Principles:

- Combine `apt-get update` and `apt-get install` in the **same `RUN`** so cached layers never install against stale indexes.
- Clean up `/var/lib/apt/lists/*` unneeded at runtime to shrink image size.
- Minimize installed packages; omit compilers/debuggers from runtime stages.
- **Avoid blindly running full distro upgrades** in production Dockerfiles; govern base OS selection and package policies via review.
- Updating base OS packages **does not automatically upgrade** pinned pip/npm/JAR lockfile dependencies.

Alpine bases use `apk` rather than `apt-get`; distroless and `scratch` images typically **omit package managers entirely**, relying on rebuilding from patched base images in CI.

### Avoid Uncontrolled “Install Latest”

`RUN apk add some-package` or `RUN apt-get install some-package` pulls shifting patch versions over time. That picks up fixes yet hurts build reproducibility unless repository snapshots or package versions are pinned.

**Freshness** and **reproducibility** do not conflict when managed cleanly: pin bases and dependencies by digest/version, and bump them **deliberately via PRs and CI**, preserving full audit history.

## 14. Base Image, App Runtime, and Multi-Stage Builds

Vulnerabilities span multiple layers:

- OS packages: `libc`, `openssl`, `zlib`, CA bundles.
- Language runtimes: Python, Node.js, JRE, .NET.
- Application libraries: npm, pip, Maven, Go modules.
- Build tools/compilers: GCC, Maven plugins, CI binaries.

An image can have patched OS packages while running vulnerable app libraries; conversely, fresh lockfiles cannot patch an OS CVE.

### Multi-Stage: Track Which Stage Holds Which Vulnerabilities

```dockerfile
# Conceptual example; not ready verbatim for production.
FROM golang:1.27 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server ./cmd/server

FROM alpine:3.23
COPY --from=build /out/server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
```

The build stage carries the Go toolchain; the runtime stage holds only the compiled binary and runtime OS. Updating the **build stage** vs. **runtime stage** base impacts different layers. Runtime image scanners may not report tools living strictly in the builder stage, yet the builder remains a **supply-chain attack surface** needing patching and hardening too.

**Note:** language/distro tags above are illustrative; verify real releases, support status, and compatibility when deploying. Never assume every CGO-disabled binary runs identically across all architectures/OSes just because it compiled.

## 15. SBOMs, Vulnerability Scanning, Provenance, and Signatures Are Four Distinct Evidence Types

A reliable update pipeline tracks:

| Evidence | Question Answered | Limitation |
| --- | --- | --- |
| **SBOM** | Which packages/components are inside the image? | Does not prove packages are safe or builds untampered |
| **Vulnerability scan** | Which components match known advisories/CVEs? | False positives, advisory lag, backport nuances |
| **Provenance/build attestation** | Which source, builder, and workflow built the image per recorded claims? | Requires evaluating trust in builder identity and process |
| **Signature/verification** | Was the artifact/digest signed by a trusted identity per policy? | A signature does not prove zero vulnerabilities |
| **Runtime inventory** | Which artifacts are containers currently executing? | Does not enumerate all CVEs or exploitability |
| **Smoke/security tests** | Does the app still work with key controls enforced? | Cannot guarantee zero unknown vulnerabilities |

### Scanners: Dependent on Environment and Permissions

For instance, if Docker Scout plugin/entitlements are available and allowed by organizational policy:

```bash
# Assess target image; requires compatible Docker Scout setup.
docker scout cves patch-lab:candidate
docker scout recommendations patch-lab:candidate
```

Alternatives such as Trivy or Grype/Syft may be standard in your organization; never assume any specific scanner is pre-installed.

**Data governance warning:** cloud/SaaS scanners may upload image metadata—including env vars, labels, or component lists—to external services. For internal images, review data governance, access controls, and retention before scanning.

### Methodical Vulnerability Gating

Avoid rigid rules like “block every High CVE unconditionally forever.” Better gating combines:

1. Block findings above approved risk thresholds **that have available fixes**.
2. Prioritize actively exploited flaws, Internet exposure, host escapes, and high privileges.
3. Support **documented exceptions with owners, expiration, mitigations, and evidence** when no fix exists.
4. Re-evaluate exceptions whenever advisories/patches change.
5. Verify the exact registry artifact **by digest** before deployment.

Raw CVE counts alone are a poor measure of security.

## 16. Release-Cadenced Base Image Update Workflow

A typical image-update lifecycle:

```mermaid
flowchart TD
    A["Advisory / base image update"] --> B["Create change ticket + assess severity"]
    B --> C["Select base tag/digest + dependency updates"]
    C --> D["Build on clean CI/builder"]
    D --> E["SBOM + vulnerability/policy + tests"]
    E --> F{"Policy passes?"}
    F -->|"No"| G["Fix or log owner-approved exception"]
    G --> C
    F -->|"Yes"| H["Push image + verify registry digest"]
    H --> I["Staging smoke/data/security tests"]
    I --> J{"Ready to roll out?"}
    J -->|"No"| K["Roll back candidate / fix and rebuild"]
    K --> C
    J -->|"Yes"| L["Canary/rolling deployment per platform"]
    L --> M["Verify live digest, health, SLOs"]
```

Implementation details vary between single-host Compose and orchestrators, yet **registry digest verification**, testing, and runtime checks remain essential everywhere.

### Digest Pinning and Automated Digest Bumps Work Together

- Digest pinning guarantees **you know exact build inputs**.
- Automation opens pull requests whenever publishers update base tags.
- CI rebuilds against the new digest, scans, tests, and produces a new artifact.
- Owners review, approve, and roll out per policy.

You get full reproducibility **plus reliable security updates** without uncontrolled floating tags.

## 17. Staging, Canary, and Rollout: Change Small First, Expand Later

For critical services, never roll out new images across every node/container simultaneously without prior evidence.

### Pre-Rollout Checks

- Test the new image on matching architecture/OS/kernel.
- Verify ports, DNS, TLS, CAs, filesystem permissions, and read-only rootfs if used.
- Validate schema compatibility against test data or safe copies.
- Confirm logging/metrics pipelines capture post-upgrade errors.
- Confirm sufficient disk space for layers/caches/volumes and pull bandwidth.
- Take persistent data backups and verify restore readiness.
- Record **currently running** versions/digests for rollback.
- Define go/no-go criteria, soak time, and on-call ownership.

### Rollout by Failure Domain

Across multiple hosts with managed ingress/orchestration:

1. Drain one instance/node from new traffic.
2. Allow in-flight requests to finish where supported.
3. Patch the host or deploy the new container/image.
4. Wait for readiness/smoke tests to pass.
5. Return the instance to the pool; watch error rates/latency.
6. Repeat across remaining units; halt if metrics breach thresholds.

**Stay realistic:** standalone Docker Compose on a single daemon does not schedule across multiple hosts or provide full rolling-update orchestration. `docker compose up -d` recreates containers without promising zero downtime on a single host.

### Single-Host Environments

Usually require a scheduled maintenance window or **pre-provisioned** failover onto another host. If API and DB share one host, a kernel reboot causes downtime regardless of replica count on that host.

## 18. Updating with Compose: New Images Do Not Apply Automatically

For a service referencing a registry image:

```yaml
services:
  app:
    image: "registry.example.org/team/app@sha256:<RELEASE_DIGEST_DA_DUYET>"
    restart: unless-stopped
```

This is a **syntax template**; substitute real host/repository/digest values rather than literal placeholders.

Illustrative workflow:

```bash
# Observe before changing.
docker compose config
docker compose ps --all
docker compose images

# Once the new artifact is approved:
docker compose pull app
docker compose up -d --no-build --wait app

# Observe post-rollout.
docker compose ps
docker compose logs --tail 100 app
```

**Caveat:** `up --wait` requires a supporting Compose version; without a container healthcheck, `running` does not prove business readiness. Run smoke tests through real endpoints.

### `restart` Does Not Deploy a New Base Image

`docker compose restart app` stops and restarts the **existing container**, preserving the old image ID bound at creation. After editing a Dockerfile or updating an image digest in Compose, **build/pull the image, then recreate via `up`** per plan.

### `up --build` Differs from `build --pull --no-cache`

For services using `build:`:

```bash
# Build fresh image from updated base.
docker compose build --pull --no-cache app

# Deploy from freshly built image.
docker compose up -d --no-build --wait app
```

This does not mean Compose automatically verified vulnerabilities, attestations, or signatures—building, scanning, registry checks, and deployment remain distinct stages.

**Never run `docker compose down -v` to update an image.** `-v` deletes named volumes; software upgrades and data destruction are separate operations.

## 19. Backups, Migrations, and Rollback Belong in the Same Change Plan

Updates can impact **data schemas, filesystems, or backward compatibility**:

| Asset | Backup/Snapshot Needed | Rollback Limitation |
| --- | --- | --- |
| Host OS/kernel | Vendor snapshot/backup, configs, boot entries | OS/kernel downgrades follow OS workflows and likely reboot |
| Docker Engine/runtime | Daemon config, package inventory, and **data backups** per policy | Downgrades may fail if storage metadata changed |
| Application image | Retain old digests in registry, release manifests | Rolling back an image does not roll back DB schemas/data |
| Database/volumes | Consistent backups, restore tests, migration/replication state | Data written under new schema may break older binaries |
| CI/build tooling | Builder configs, policies, versions, cache strategy | Old builds may fail if upstream repos/registries changed |
| TLS/secrets/configs | Versioned config/secret refs and permissions | Never restore revoked or leaked secrets during rollback |

### Never Rely on Downgrades as the Sole Recovery Plan

If a daemon upgrade alters internal storage/image-store metadata, reinstalling the older package **may fail to restore service**. Recovery may require valid host snapshots, shifting workloads to another node, or restoring data into a compatible environment.

For databases, a non-backward-compatible schema migration stops old app binaries from working. Design **expand/contract migrations**, compatibility windows, or restorable backups beforehand.

### Persistence Is Not Backup

Named volumes let data survive container recreates on the same backend, **yet offer zero protection** against host disk failures, ransomware, `down -v`, or buggy migrations.

## 20. Safe Lab: Building a Fresh Candidate Without Modifying Your Real Machine

This exercise works strictly with a **short-lived test image and container**. Never run OS package upgrades on the Docker host, edit `daemon.json`, restart `dockerd`, use `--privileged`, mount the Docker socket, or touch other projects' volumes.

**Requirements:** Docker Engine or Docker Desktop running Linux containers; ability to pull `alpine:3.23`; an empty lab directory; unused tag `patch-lab:candidate` (rename **across all lab commands** if taken). With a remote Docker context, build/run occur on the selected daemon.

### 20.1. Check Active Versions

```bash
docker context show
docker version
docker buildx version
docker compose version
docker info --format 'daemon={{.Name}} os={{.OperatingSystem}}'
```

Record outputs for your lab notes. Reading these requires no host root privileges once your account can invoke Docker.

### 20.2. Create `probe.sh`

Inside the empty lab directory:

```sh
#!/bin/sh
set -eu

printf 'base_os='
cat /etc/alpine-release

printf 'uid='
id -u

printf 'gid='
id -g

test -r /etc/os-release
echo "SMOKE_TEST=PASS"
```

The script only reads OS metadata and prints UID/GID—zero networking, zero persistent writes, zero databases.

### 20.3. Create Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
ARG BASE_IMAGE=alpine:3.23
FROM ${BASE_IMAGE}

COPY probe.sh /usr/local/bin/probe.sh
RUN chmod 0555 /usr/local/bin/probe.sh

USER 10001:10001
ENTRYPOINT ["/bin/sh", "/usr/local/bin/probe.sh"]
```

Design notes:

- `ARG BASE_IMAGE` allows swapping candidate base images cleanly.
- `COPY` copies only `probe.sh`, keeping unrelated local files out.
- `USER 10001:10001` sets an unprivileged numeric UID/GID.
- `ENTRYPOINT` runs a simple verification; no listening server or exposed port.

Never rely on floating `latest` base tags in real releases. The lab uses a supported branch tag for clarity; production requires digest policies.

### 20.4. Add `.dockerignore`

```dockerignore
.git
.env
.env.*
*.log
data/
secrets/
tmp/
```

Prevents unintended files from entering the build context so secrets, logs, or dev state never leak into images.

### 20.5. Build Candidate Against Freshly Checked Base

```bash
docker build \
  --pull \
  --no-cache \
  --build-arg BASE_IMAGE=alpine:3.23 \
  -t patch-lab:candidate .
```

Inspect the image:

```bash
docker image inspect patch-lab:candidate \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}'

docker history patch-lab:candidate

docker buildx imagetools inspect alpine:3.23
```

`imagetools inspect` displays registry manifest/index metadata when network/registry access allows. Tags and digests evolve; **record the live registry digest**, never copy fixed example strings. `docker history` lists build steps without proving provenance.

### 20.6. Test Under Restricted Privileges

```bash
docker run --rm \
  --network none \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  patch-lab:candidate
```

Illustrative expected output:

```text
base_os=<Alpine version inside image>
uid=10001
gid=10001
SMOKE_TEST=PASS
```

Why these constraints fit the lab:

- `--network none`: removes network access for an offline smoke test.
- `--read-only`: confirms the image needs zero writes to its rootfs.
- `--cap-drop ALL`: drops Linux capabilities unneeded for file reads.
- `no-new-privileges`: blocks privilege gains via exec.
- `--rm`: removes the container upon exit **without deleting the image**.

**Never conclude “completely secure” from this pass alone.** It checks compatibility with runtime privilege restrictions—not CVE scanning, fuzzing, kernel checks, or exploit immunity.

### 20.7. Optional: Compare Before/After Base Digests

If your team maintains an **approved baseline digest** in the lab environment, compare it against the new candidate digest. Never intentionally pull known critically vulnerable images just for a demo.

Fields to compare:

```text
Base repository/tag:
Old base digest:
Candidate base digest:
OS package differences:
Target platforms (amd64/arm64/...):
Fixed CVEs/advisories:
App smoke/integration results:
Decision: approve / reject / exception
```

Merely seeing a different image ID does not prove packages were patched; confirm base digests, package inventories, and security advisories.

### 20.8. Scoped Cleanup

Once certain `patch-lab:candidate` belongs strictly to this lab and no container uses it:

```bash
docker image rm patch-lab:candidate
```

Never run `docker system prune -a --volumes`, wipe shared builder caches, or remove base images needed by other workloads. Docker may retain layers referenced by other images—normal image-store behavior.

## 21. Verification After Upgrading Host/Daemon in Staging

The lab above verified an image candidate. When actually updating host OS or Docker Engine in an **approved environment**, follow a distinct verification checklist:

### Pre-Maintenance

```bash
docker context show
docker version
docker info
docker ps -a
docker compose ls
docker system df -v
```

Store inventories securely and scrub sensitive data. `docker info` can expose daemon configs/paths; never publish raw output uncontrolled.

### Post-Maintenance

```bash
# On the Linux daemon host itself:
uname -r
cat /etc/os-release

# From CLI with matching context:
docker version
docker info --format 'name={{.Name}} driver={{.Driver}}'
docker compose version
docker buildx version
docker ps --format 'name={{.Names}} image={{.Image}} status={{.Status}}'
```

Beyond CLI checks, verify:

- Starting/stopping containers, network DNS, and published ports.
- Pulling/building through registries, proxies/TLS, and CA trust.
- Mounts/volumes, read/write permissions, and rootless/user namespaces.
- Healthchecks/readiness, logs, and metrics/alerts.
- App business smoke tests through real ingress, including auth and DB.
- Data consistency and downstream service connectivity.
- Actual patched runtime/library versions in use.
- No unexpected kernel, storage driver, firewall, or `containerd`/`runc` errors.

If `docker version` fails to connect after a daemon upgrade, **never delete image stores or volumes**. Pull service and kernel logs, check config/version compatibility, and follow your recovery runbook.

## 22. Distinguishing Rollout Types Requiring Separate Schedules

| Change Type | Direct Target | Potential Restart/Reboot Needed | Verification Outcome |
| --- | --- | --- | --- |
| **Host OS userspace patch** | Daemon host packages | Processes using patched libs may need restarts | Host package/version updated and active in processes |
| **Kernel/security module patch** | Kernel/drivers/modules | Typically reboot or valid live patch | Host runs verified patched kernel/fix |
| **Docker Engine/containerd/runc patch** | Daemon/runtime | Daemon/runtime restarts; downtime depends on config | Daemon version and container lifecycle tests pass |
| **Docker Desktop update** | Desktop app/VM/tooling | Desktop/VM restarts; affects file sharing/network | Desktop + Engine/tool versions updated; dev workloads pass |
| **Base image OS patch** | Image userspace layers | **Rebuild + redeploy/recreate container** | Running container digest and packages updated |
| **App dependency patch** | Dependency graph/source | Rebuild + redeploy/recreate | Dependency/lockfile versions updated and tests pass |
| **CI builder/tooling patch** | Buildx/BuildKit/runner plugins | Recreate builders or job runners | Build outputs/policies/provenance remain valid |

A single “patch Tuesday” may span multiple rows, yet **evidence from one row never substitutes for another**.

## 23. Disciplined Emergency Response for Actively Exploited Vulnerabilities

When facing a severe advisory with active exploitation:

1. **Identify actually affected assets:** host kernel, daemon/runtime, image dependency, registry, or builder? List owners.
2. **Shrink exposure while patches build:** disable vulnerable features, tighten ingress/egress, drop unneeded privileges, isolate runners/nodes per policy.
3. **Verify the fix:** vendor advisories, fixed versions, package revisions, target compatibility.
4. **Prioritize canary/staging** with essential tests—accelerate without skipping data-safety checks.
5. **Coordinate emergency rollout:** downtime/drain plan, backups, on-call staff, emergency change approvals, rollback readiness.
6. **Capture live runtime evidence:** host/daemon versions, image digests, app health, scan results, patched vs. pending hosts.
7. **Bound unpatched exceptions:** assign mitigations, owners, expiry dates, and heightened monitoring.
8. **Post-incident review:** diagnose slow detection, slow rebuilds, or deployment drift.

Never apply reckless “quick fixes” like opening unauthenticated Docker TCP endpoints, adding `--privileged`, or wiping volumes just to force an updater through. Those raise risk higher than the vulnerability itself.

## 24. Common Troubleshooting

```mermaid
flowchart TD
    A["Post-patch CVE still reported / runtime error"] --> B{"Which layer holds CVE?"}
    B -->|"Host/kernel"| C["Check OS packages, booted kernel, advisory"]
    B -->|"Daemon/runtime"| D["Check dockerd/containerd/runc packages & services"]
    B -->|"Image/dependency"| E["Check build inputs, base digest, scan, running image ID"]
    C --> F{"Patch actually live?"}
    D --> F
    E --> F
    F -->|"No"| G["Finish update/reboot/recreate per plan"]
    F -->|"Yes"| H["Check scanner, backports, package paths, residual risk"]
    G --> I["Run staging health/data/security tests"]
    H --> I
    I --> J["Record evidence/exception or roll back"]
```

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Host ran `apt upgrade` yet image scanner still reports CVE | Host packages differ from image userspace | Rebuild image from patched base/deps; scan new artifact |
| Pulled new base yet app runs old version | App image un-rebuilt; container un-recreated | Dockerfile, running container's image ID/digest |
| `--no-cache` built with old base digest | Base pinned old digest, omitted `--pull`, registry un-updated | Dockerfile `FROM`, registry manifest, advisory |
| Base digest changed yet CVE persists | App/transitive dependency unchanged or fix unreleased | SBOM, package graph, scanner DB/advisory |
| Scanner flags CVE despite distro backport | Upstream version ignores distro revision | Vendor security tracker and package release |
| `docker version` shows new client yet old daemon | CLI and server on different machines/contexts | `docker context show`, Client/Server versions |
| Docker Engine fails to start post-upgrade | Stale daemon config, dependencies, storage/network compatibility | Logs, release notes, package versions, rollback plan |
| Containers stop during daemon upgrade | Live-restore off or scenario unsupported | Daemon restart mode, policy, platform support |
| Running container logs block while daemon down | Live-restore log pipe buffer filled | Daemon recovery/logging behavior; never assume zero downtime |
| New kernel package installed yet `uname -r` unchanged | Pending reboot or inactive live patch | Booted kernel, reboot schedule, live patch status |
| Desktop updated yet volumes missing | Switched backend/VM/context or data path | Context, volume metadata, Desktop backups/recovery |
| Minor base upgrade crashes app | ABI/runtime, native libs, CA/path differences | Staging smoke tests, architecture, release notes |
| Upgraded image fails DB schema | Missing or incompatible migration | Schema version, backups, migration/rollback |
| `docker compose restart` skips new image | Restarted existing container | Run `docker compose up` after planned build/pull |
| CI passes yet prod fails | Different network/secrets/cgroups/volumes/kernel/arch | Runtime contract and prod-parity staging |
| Registry unreachable during update | Wrong proxy/DNS/TLS/CA/firewall | Context, certificates, auth, mirrors |
| Updates exhaust disk | New caches/layers, nearly full filesystem | Host `df -h`/`df -i`, `docker system df -v`, selective cleanup |
| Image rollback fails to restore data | Irreversible schema/data migration | DB backups/restore and compatibility policies |
| Scan flags package absent from runtime image | Package existed only in build stage or stale metadata | Scan exact runtime artifact/platform, SBOM, stage analysis |
| Two nodes running same tag behave differently | Mutable tag, pull timing, divergent mirrors | Live digests on each node and release manifest |

### Non-Destructive Diagnostics

```bash
docker context show
docker version
docker info
docker compose config
docker compose ps --all
docker compose logs --tail 100 app
docker image ls --digests
docker system df -v
```

These commands only gather state; target the right project/context and redact secrets before sharing. **Never run `docker system prune --volumes` reflexively when an upgrade fails.**

## 25. Controlled Update Runbook Template

```text
CHANGE: SECURITY_PATCH_<RELEASE_ID>

1. DISCOVER
   - Host/service owners; OS/kernel/daemon/build tool versions
   - Image base digest, app dependencies, SBOM, running image ID
   - Vulnerability/advisory and exposure scope

2. DECIDE
   - Fix target (host / daemon / runtime / base / app)
   - Chosen version/digest, support matrix
   - Risk-based deadline and maintenance window
   - Expected outage window, approver, on-call engineer

3. PROTECT
   - Backups + restore tests for critical data
   - Retain old release artifacts; note rollback constraints
   - Confirm capacity, network, and alternate management paths

4. BUILD & TEST
   - Clean/reproducible build inputs, base bump
   - SBOM/CVE/provenance/signature policy gates
   - Unit/integration/security tests, staging smoke tests
   - DB migration/backward compatibility

5. ROLL OUT
   - Canary or maintenance by failure domain
   - Drain traffic and apply update/recreate
   - Verify host kernel / daemon version / image digest

6. OBSERVE
   - Readiness, error rates, latency, logs, security alerts
   - Data consistency, storage, resource pressure
   - Go/no-go decision; roll back per criteria

7. CLOSE
   - Record live evidence; log exceptions with owner/expiry
   - Schedule next base/dependency review cycle
```

This scales from small Compose setups (partially manual) to automated clusters. **There is no step saying “upgrade everything blindly.”** Target assets, blast radius, and post-rollout evidence must stay explicit.

## 26. Quick Pre-, During-, and Post-Maintenance Checklists

### Before Version Changes

- [ ] Confirmed target host/daemon/Compose context **matches the right environment**.
- [ ] Recorded current OS/kernel, Engine/`containerd`/`runc`, and plugins.
- [ ] Identified image digests/base digests/lockfiles and relevant CVEs.
- [ ] Checked OS/base/runtime end-of-support dates.
- [ ] Read advisories, release notes, compatibility/deprecation notices.
- [ ] Classified data: named volumes, bind mounts, external DBs, backups.
- [ ] Verified backups **are restorable** ahead of risky changes.
- [ ] Prepared staging/canary validation and maintenance/rollback runbooks.
- [ ] Assigned maintenance owner, window, alert silencing/monitoring, and approver.
- [ ] Checked disk/CPU/RAM/network capacity and traffic-drain plans.

### During Rollout

- [ ] Patched the **exact affected layer**: host, daemon/runtime, image/dependencies.
- [ ] Built bases/digests and artifacts from reviewed sources.
- [ ] Ran tests/scans/policies on the **actual deployed artifact**.
- [ ] Preserved business data during recreates and upgrades.
- [ ] Recreated containers whenever images/configs changed.
- [ ] Maintained halt triggers if health/SLOs degrade.

### After Rollout

- [ ] Host booted expected kernel or verified live patch active.
- [ ] Docker daemon/runtime/tool versions reflect upgraded release.
- [ ] Running containers reference the approved new image.
- [ ] Healthchecks, ingress, TLS, DNS, volumes, and app smoke tests pass.
- [ ] Scanners/SBOMs/advisories confirm target flaw fixed or documented as accepted risk.
- [ ] Logs/metrics/alerts show no regressions.
- [ ] Change ticket closed with evidence, owner, date, and next review schedule.

## 27. Common Misconceptions

| Statement | True or False? | Explanation |
| --- | --- | --- |
| “Updating the Linux host automatically patches packages inside old images.” | **False** | Host OS and image userspace are separate layers |
| “Changing the base image patches the kernel.” | **False** | Linux containers share the host kernel |
| “Pulling a new image automatically upgrades running containers.” | **False** | Must recreate/roll out |
| “`docker compose restart` deploys the new image.” | **False** | Restarts the old container without changing its image ID |
| “`docker build --no-cache` always pulls the latest base.” | **False** | Need `--pull` when using mutable base tags |
| “`--pull --no-cache` guarantees byte-for-byte reproducible images.” | **False** | Mutable tags, dependencies, platforms, timestamps, and toolchains vary |
| “Pinning a digest automatically fetches security updates.” | **False** | Digests never move; bump intentionally |
| “A verified digest proves the image is clean and trustworthy.” | **False** | Digests only identify content; trust/provenance/policy still apply |
| “Every High CVE is immediately remotely exploitable.” | **False** | Must evaluate context, reachability, fixed versions, backports |
| “Zero CVE scan findings means zero vulnerabilities.” | **False** | Scanners have knowledge and scope limits |
| “Enabling `live-restore` gives zero-downtime for every Docker upgrade.” | **False** | Limited by release jumps, config changes, log pipes, and host reboots |
| “Updating Docker Desktop patches every local Linux image.” | **False** | Images must be rebuilt separately |
| “Updating Docker CLI upgrades the remote daemon.” | **False** | CLI and daemon can reside on separate hosts |
| “Running `apt upgrade` inside a running container is a lasting patch.” | **False** | Mutates only a disposable writable layer; breaks reproducibility |
| “Using named volumes removes the need for backups before upgrades.” | **False** | Volumes do not protect against host faults, human error, or bad migrations |
| “Rolling back the container image rolls back database schemas.” | **False** | Data has its own lifecycle |
| “Three replicas on one host provide HA across host reboots.” | **False** | Single failure domain |
| “A successful package install command closes the change.” | **False** | Needs live version, health, security, and data verification |
| “Build stages aren't in runtime images so they never need patching.” | **False** | Build pipelines remain a supply-chain attack surface |
| “Running prune is mandatory when upgrading Docker Engine.” | **False** | Can wipe data/images you wanted to keep |

## 28. Self-Check Questions and Exercises

**Exercise 1 – Layer Identification.** A Linux host has a critical kernel CVE; the app uses the newest `alpine:3.23`. Why is the fresh base image insufficient to mark the flaw resolved?

**Exercise 2 – Stale Image.** The host distro updated OpenSSL, yet scanning the API image still detects a vulnerable OpenSSL CVE. Where should you inspect and update?

**Exercise 3 – CLI vs. Daemon.** `docker version` shows Client 29.x and Server 28.x over a remote context. Has the daemon upgraded to 29.x? What else should you check?

**Exercise 4 – Mutable Tags.** `FROM python:3.13-alpine` builds twice a month apart using `--pull --no-cache` and yields different image IDs. List at least four reasons and how to capture evidence.

**Exercise 5 – Digest Pinning.** A team pins a base by digest for reproducibility and leaves it untouched for a year. What risk accumulates? Propose a workflow receiving patches with change review.

**Exercise 6 – Daemon Maintenance.** Production runs Compose on one Linux host; an admin plans to upgrade Engine and reboot the kernel mid-peak. Why is `live-restore` insufficient, and how should this be run?

**Exercise 7 – App Vulnerabilities.** A scanner flags a pip CVE; rebuilding with `docker build --pull --no-cache` leaves it present. What should you inspect in lockfiles and the dependency graph?

**Exercise 8 – Backports.** A scanner compares upstream versions and flags a CVE, yet the distro advisory states a backport patch is included. How do you distinguish a false positive from real exposure?

**Exercise 9 – Docker Desktop.** A Windows user updated Docker Desktop. Can you claim Node containers running old images now have patched dependencies? Why?

**Exercise 10 – Image Rollout.** CI pushed a new digest to the registry, yet `docker compose restart api` on the server still runs the old image ID. Which commands/checks fix and confirm?

**Exercise 11 – Data & Rollback.** A new release ran a forward-only DB migration. Why can rolling back the image digest fail to restore service?

**Exercise 12 – Risk Prioritization.** Compare an actively exploited container-escape flaw on a shared host against a library CVE confined to an offline build stage. How do you prioritize and with what evidence?

**Exercise 13 – Lab.** `docker run --network none --read-only --cap-drop ALL --security-opt no-new-privileges ...` prints `SMOKE_TEST=PASS`. What does this prove and what does it not prove?

**Exercise 14 – Multi-Host.** A Compose service runs three replicas, all on one node. When rebooting that node for a kernel patch, can you promise zero downtime? What architecture is missing?

**Exercise 15 – Process.** A team closes a patch ticket as soon as `apt install docker-ce` succeeds. List at least six pieces of evidence required before closing.

**Exercise 16 – Emergency Patching.** An OS runtime flaw lacks a patch yet affects an Internet-facing service. List exposure-reduction measures and how to govern a temporary exception.

### Answer Guide

1. The CVE lies in the shared host kernel. Patch/update the host kernel, verify booted kernel/live patch, and test operations.
2. Inspect the API's SBOM/packages and Dockerfile base image; rebuild base/app from patched versions, re-scan, and recreate containers.
3. No. Client and Server are independent; verify Docker context, daemon/server version, package source, and target host.
4. Mutable base tags/digests, upstream dependency repos, build args, timestamps/toolchains, architecture, or builder differences. Record base manifest digests, lockfiles, platforms, and build provenance.
5. Pinned bases receive no automatic fixes. Use dependency-update PRs, advisories/Scout, CI rebuild/scan/tests, and controlled digest bumps.
6. Live-restore does not protect kernel reboots or arbitrary daemon upgrades. Schedule maintenance, take backups, drain/use multi-host redundancy, compatibility-test, and prepare recovery.
7. Lockfiles pin vulnerable versions; upgrade dependencies/transitive graph, rebuild/test/scan, and evaluate runtime reachability.
8. Check distro security trackers/package revisions and advisory fixed versions, confirm whether the scanner parses backports, and record evidence/exceptions cleanly.
9. No. Desktop updates do not mutate existing app images; update Node/base/deps, rebuild/redeploy, and verify.
10. Pull/verify registry digest, update Compose ref if needed, run `docker compose up -d` to recreate, and inspect live image ID/digest.
11. Older binaries can break against newer schemas; plan backward-compatible migrations or matching data restores.
12. Prioritize the actively exploited host escape due to exposure and blast radius; still assess build-stage supply-chain/runner privileges separately.
13. Proves compatibility with simple runtime restrictions in a basic probe; does not prove zero CVEs, production readiness, or kernel safety.
14. No; all three stop on reboot. Distribute replicas across failure domains with load balancing and matching data strategies.
15. Verify daemon running target version, active OS/kernel fix, live container image versions, health/ports/storage, logs, smoke tests, scans, and backup/rollback readiness.
16. Restrict ingress/egress, disable risky features, drop privileges, isolate workloads, monitor closely; track exception with owner, deadline, mitigations, and re-review once patched.

## References

- [Docker Docs – Building best practices](https://docs.docker.com/build/building/best-practices/): frequent rebuilds, `--pull`, `--no-cache`, and base digest pinning.
- [Docker Docs – Install/upgrade Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/): package sources and supported Engine upgrade workflows.
- [Docker Docs – Live restore](https://docs.docker.com/engine/daemon/live-restore/): prerequisites, upgrade caveats, logging limits, and Swarm behavior.
- [Docker Docs – Restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): distinguishing restart policies from live restore.
- [Docker Docs – Docker Desktop release notes](https://docs.docker.com/desktop/release-notes/): Desktop changes and security fixes per release.
- [Docker Docs – Docker Desktop settings and maintenance](https://docs.docker.com/desktop/settings-and-maintenance/settings/): updating Desktop via UI and settings.
- [Docker Docs – Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): deploying images/configs and inspecting containers.
- [Docker Docs – Docker Scout](https://docs.docker.com/scout/): SBOMs, CVE evaluation, base image recommendations, and policies.
- [Docker Docs – Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): reducing daemon/container privileges and support boundaries.
- [Docker Docs – Dockerfile best practices](https://docs.docker.com/build/building/best-practices/): build contexts, dependencies, multi-stage builds, and minimal images.

## Conclusion

**Safe Docker patching is a continuous change program, never a single upgrade command.** Host OS/kernels, Docker Engine/`containerd`/`runc`, Desktop/BuildKit/Compose, base images, and app libraries each follow separate lifecycles. Patches take effect only when the exact vulnerable component is updated, the daemon/kernel/container actually executes the new release, and health, security, and data integrity remain verified.

Maintain inventories, risk-based triage, regular cycles plus emergency fast tracks, controlled build inputs, digest pinning with reviewed bumps, SBOM/scan/test gates, staging/canary rollouts by failure domain, and live runtime checks. Remember: **`--pull` does not update running containers**, **`--no-cache` does not patch the kernel**, **`live-restore` does not survive reboots**, and **image rollbacks do not roll back data**.

When every change carries an owner, deadline, target version, protected data plan, outage/recovery strategy, and post-deploy evidence, you shrink vulnerability exposure windows while safeguarding service quality and supply-chain integrity.
