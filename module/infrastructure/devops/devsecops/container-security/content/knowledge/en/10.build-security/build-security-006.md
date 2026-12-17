# Controlling Network Access and Dependency Sources at Build Time

> **Course Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building container security across build, distribution, and workload execution: image design, vulnerability scanning, SBOM, registry protection, Linux privilege restrictions, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Build Security.  
> **Focus:** Identifying, restricting, and verifying **every path through which data enters a build over the network**: base images, OS packages, language libraries, Git sources, binaries/archives, remote contexts, and build caches. Combining network policies, approved dependency sources, checksums/signatures, secret isolation, and release evidence.

## 1. Introduction: Why "Build Succeeded" Is Not Enough to Trust an Artifact

An order service is built in a CI pipeline. The Dockerfile uses a base image from a registry, installs OS packages via APT, downloads npm libraries, and pulls a vendor binary from an HTTPS URL. All commands succeed. A few days later, the team discovers the new image contains an unexpected executable not in the design and a different library version from what was reviewed.

Investigation shows the Dockerfile did not change, yet:

- The base image tag had pointed to a new digest.
- A dependency resolved from a public registry instead of the private registry.
- An install script downloaded extra data during `npm ci`.
- The builder had overly broad Internet access, while operations only inspected Pod network policies post-deployment.
- Nobody recorded all hostnames and artifact digests used by the builder.

This incident highlights two separate issues: **where the builder is allowed to communicate** and **which sources it accepts content from**. Blocking networking without managing dependencies can break builds; pinning dependencies while letting the runner call arbitrary endpoints still leaves paths open for secret exfiltration and unexpected code downloads.

**Lesson objective:** design builds with minimal network paths, clear dependency origins, and controlled updates that are explainable, reproducible, and auditable.

### 1.1. Learning Outcomes

Upon completion, learners can:

1. Enumerate network access sources in Docker/BuildKit and CI, including sources **outside `RUN`**.
2. Distinguish build-step network isolation, builder daemon networking, host/runner egress, and Pod runtime networking.
3. Use `RUN --network=none` within its true scope, and understand `default`, `host`, and the `network.host` entitlement.
4. Design network allowlists, internal proxies/mirrors, trusted CAs, and DNS controls without "disabling TLS to make builds pass."
5. Manage APT/RPM/APK, npm, pip, Go, and Git package sources; mitigate dependency confusion, typosquatting, and mutable URLs/tags.
6. Pin versions, digests/commits, checksums/signatures, and repository trust per ecosystem.
7. Structure pipelines separating fetch/verify from offline build/test and final runtime.
8. Keep registry passwords, tokens, and private SSH keys out of images, logs, cache, or untrusted build jobs.
9. Produce traceable egress evidence, SBOMs, provenance, scans, and build artifact digests.
10. Diagnose network/DNS/TLS/dependency build failures without indiscriminately relaxing permissions.

## 2. Network Boundaries in a Build Pipeline

There is no single "Docker build network." Software can access the network at multiple stages and from different processes.

```mermaid
flowchart TB
    CI["CI orchestrator / source checkout"]
    BUILDER["BuildKit daemon / builder"]
    SRC["Git + remote build context"]
    REG["Base/external image registry"]
    RUN["Dockerfile RUN process"]
    ADD["ADD remote URL/Git resolution"]
    DEPS["APT / npm / pip / Go / Maven"]
    CACHE["Remote build cache"]
    FINAL["Final image + SBOM"]
    PUSH["Registry push/sign"]
    CI --> SRC
    CI --> BUILDER
    BUILDER --> REG
    BUILDER --> ADD
    BUILDER --> CACHE
    BUILDER --> RUN
    RUN --> DEPS
    BUILDER --> FINAL --> PUSH
```

### 2.1. Different Network Paths

| Activity | Who typically executes it? | Key risks and controls |
|---|---|---|
| Git source checkout | CI runner or builder with remote context | Repo allowlist, host key/TLS, commit, token permissions |
| Pull Dockerfile frontend | Builder when `# syntax=...` is used | Registry trust, image digest, frontend version |
| `FROM` base image | Builder/registry resolver | Registry mirror/allowlist, digest pinning, provenance |
| `COPY --from=external-image` | Builder image resolver | External image trust, digest, and SBOM |
| `ADD` URL or remote Git | Builder per Dockerfile frontend | URL/ref/checksum, publisher origin |
| `RUN apt-get` / `npm ci` / `pip install` | Process inside build step | Egress, index routing, signed metadata/hashes, secrets |
| Remote cache import/export | BuildKit/CI | Trust domain, cache scope, credentials, cache poisoning |
| Push image, signatures, attestations | CI/builder/publisher | Registry ACLs, publisher identity, artifact digest |

**Key point:** `RUN --network=none` controls networking solely for **processes inside that specific `RUN` step**. It does not automatically block sources such as `FROM`, remote `ADD`, remote contexts, or remote caches, because those may be handled by other builder components. To control the entire pipeline, combine policies at the runner, builder, proxy, registry, and CI layers.

### 2.2. Different from Pod Runtime Networking

Standard Kubernetes `NetworkPolicy` controls Pod runtime traffic as enforced by the CNI. It **does not implicitly apply** to build jobs or a BuildKit daemon running elsewhere. A production Pod blocked from reaching the Internet does not prove the image was built without Internet access.

Similarly, proxy environment settings inside a Dockerfile `RUN` may differ from the proxy/CA/routing used by `buildkitd` when pulling images. Always measure at the **exact process and network layer**.

## 3. Threat Model: Network Egress and Data Sources

A build system typically has access to source repos, package caches, registry credentials, and artifact outputs. If untrusted build code or dependencies can make arbitrary network calls, consider these possibilities:

- **Exfiltration:** sending tokens, source code, environment variables, or runner files to external endpoints if privileges and isolation permit.
- **Dependency substitution:** pulling a package with the same name from the wrong registry (dependency confusion) or a lookalike package (typosquatting).
- **Upstream compromise:** mirrors, CDNs, publisher accounts, or repositories serving tampered artifacts.
- **Mutable references:** branches/tags, `latest`, tarball URLs, or package version ranges drifting over time.
- **Malicious install scripts:** dependencies or build tools fetching extra URLs inside `RUN`.
- **Build cache poisoning:** reusing outputs/cache from lower-trust sources.
- **Metadata/management access:** untrusted build code attempting to reach infrastructure resources accessible only from the runner's network.
- **Trust downgrade:** ignoring TLS errors, repository signatures, or checksums to let a build proceed.

```mermaid
flowchart LR
    ENTRY["Untrusted source / dependency / Dockerfile"]
    EXEC["Build step runs code"]
    NET{"Broad build egress?"}
    GET["Fetch extra payloads outside lockfile"]
    SEND["Send readable data outward"]
    IMAGE["Output image altered"]
    CONTROL["Allowlist, mirror, isolation, integrity check"]
    ENTRY --> EXEC --> NET
    NET -->|"Yes"| GET --> IMAGE
    NET -->|"Yes"| SEND
    CONTROL -. "Restrict network paths and sources" .-> NET
```

The diagram depicts **capabilities when conditions allow**, not an assertion that every build environment exposes secrets or host control. The goal is reducing blast radius when a build input is compromised, rather than merely hoping every package is benign.

## 4. Build an Inventory Before Writing Network Rules

To block egress effectively, first know what the build fetches, from where, and why.

A minimal **dependency/network inventory** should record:

| Field | Meaning | Simulated example |
|---|---|---|
| Build stage | Accessing phase | `deps`, `builder`, `publish` |
| Source type | Registry, APT, npm, pip, Git, CDN | Private npm registry |
| Hostname/endpoint | Required network destination | `packages.example.invalid` |
| Port/protocol | HTTPS 443, SSH 22, custom | HTTPS/443 |
| Resource | Package, Git commit, artifact | `@team/payments` |
| Immutable identity | Digest/hash/full commit | `sha256:<verified>` |
| Trust root | CA, repository key, signing identity | Corporate CA + approved publisher |
| Credential | Identity and scope | Read-only repository token |
| Owner | Responsible team | Platform build |
| Update cadence | Review and rotation schedule | Monthly, emergency on CVE |
| Audit | Proxy/registry/CI logs | Job ID + artifact digest |

### 4.1. Separating Standing Flows from Exceptions

- **Standing:** fetching from internal artifact proxies, registry mirrors, approved source repositories.
- **Change-driven:** onboarding new packages, key rotation, adding providers.
- **Emergency:** direct upstream access during an internal mirror outage, with approval and expiration.
- **Disallowed:** arbitrary endpoints in build scripts, cloud management APIs, personal services, unowned URLs.

A rule allowing `*.example.com` can be overly broad if multiple projects and resources have different permissions. Review hostnames, methods, identities, paths/repositories where proxies support them, and redirect targets.

### 4.2. Identifying Phases That Need Networking

A sound design usually needs network access in only a small part of the build:

1. Resolver/prefetch fetches base images, packages, sources, or artifacts.
2. Verify integrity/authenticity and store inputs.
3. Compile/test from provisioned inputs, preferably offline.
4. Package the final image.
5. Scan/sign/push over a separate controlled network path.

By separating phases, security teams can grant network permissions by **task**, not across the entire pipeline.

## 5. Three Architectures for Managing Build-Time Egress

### 5.1. Model A — Builder Reaching the Internet with Controls

The builder calls upstream directly through an egress firewall/proxy:

- Allowlist required hostnames/ports.
- Enforce TLS validation and corporate trust stores.
- Use per-repository credentials.
- Audit DNS/proxy requests per job.
- Restrict access to management networks, metadata services, and unneeded private services.
- Pin package hashes/commits so contents do not rely entirely on upstream mutability.

This model is easy to adopt initially, but managing allowlists/CDNs can get complex; an approved domain can still host unapproved packages.

### 5.2. Model B — Internal Mirror/Proxy

```mermaid
flowchart LR
    DEV["Repo + dependency manifest"]
    CI["CI runner"]
    PROXY["Internal artifact proxy / mirror"]
    REG["Approved registry mirror"]
    UP["Upstream repositories"]
    FINAL["Final digest"]
    DEV --> CI
    CI --> PROXY
    CI --> REG
    PROXY -->|"Restricted/inspected egress"| UP
    REG -->|"Controlled sync"| UP
    CI --> FINAL
```

Advantages:

- Fewer egress destinations from runners.
- Enables centralized package allowlists, retention, checksums/scans, and quotas.
- Easier artifact retention for rollbacks or builds during upstream outages.
- Single audit point for served versions.
- Reduces sensitivity to DNS/CDN changes.

Disadvantages: a compromised or misconfigured mirror can distribute artifacts to many builds. Requires publish access controls, overwrite protection, logs, backups, and trust/patching workflows.

### 5.3. Model C — Verified Prefetch, Offline/Network-Restricted Build

An approved CI job downloads and verifies all inputs; the builder receives a locked bundle and only compiles/packages. `RUN --network=none` can be used on steps needing no network.

Advantages: clear source boundary, reduces chances of fetching extra payloads or exfiltration during compile/test. Disadvantages: requires managing provisioned vendor/wheelhouse/cache bundles across multiple platforms/architectures, scheduled updates, and source evidence.

### 5.4. Which Model Should You Choose?

| Criterion | Restricted Internet | Internal mirror | Offline build phase |
|---|---|---|---|
| Maintenance | Fewer initial architectural changes | Requires mirror administration | Requires input preparation pipeline |
| Domain control | Direct | Centralized via mirror | No egress in isolated phase |
| Reproducibility | Depends on pinning and upstream | Better if mirror retains immutable blobs | Strong when inputs are locked and verified |
| Risk of install scripts calling unknown URLs | Mitigated by firewall/proxy | Reaches only mirrored sources if egress locked | No Internet calls in offline phase |
| Failure point | Upstream/CDN | Mirror | Artifact bundle or prefetch step |
| Required evidence | Proxy + checksums | Mirror access + package manifests | Fetch attestations + offline build logs |

In practice, a pipeline can **combine all three**: mirrors for dependencies, allowlisted egress for new vendor artifacts, and `network=none` for compilation phases.

## 6. BuildKit `RUN --network`: Three Modes to Distinguish

The Dockerfile frontend supports:

```dockerfile
RUN --network=default <command>
RUN --network=none <command>
RUN --network=host <command>
```

These lines are **syntax templates**, not directly runnable Dockerfiles because `<command>` is a placeholder.

| Mode | Meaning | When appropriate |
|---|---|---|
| `default` | `RUN` process uses the build environment's default network | Fetching deps from approved mirrors/endpoints |
| `none` | `RUN` process has no external network access; loopback may still exist in the isolated namespace | Compiling/testing/installing from local files |
| `host` | `RUN` process uses the builder host's network environment per supported semantics | Narrowly reviewed exceptions, never as a default |

### 6.1. `RUN --network=none` Example

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS verify

COPY checksums/manifest.sha256 /checks/manifest.sha256
COPY vendor/ /vendor/

RUN --network=none \
    cd /vendor && sha256sum -c /checks/manifest.sha256
```

This is an **illustrative snippet**: `vendor/` and a manifest with matching hashes/filenames must be prepared. Its purpose is to **prove the verification step can read all inputs locally** without downloading files from the Internet in this `RUN`.

### 6.2. `RUN --network=none` Is Not "Entire Build Offline"

It does not automatically block:

- The builder pulling `FROM` base images from a registry.
- The builder resolving the Dockerfile frontend in `# syntax=...`.
- The builder fetching remote URLs/Git via `ADD`.
- CI checking out Git/remote build contexts before `RUN`.
- Importing remote cache or pushing images.
- **Other** `RUN` steps that do not set `--network=none`.

Therefore, if the goal is **zero egress from the entire job**, design builder/runner isolation, registry mirrors, network firewalls/proxies, and prefetched sources.

### 6.3. `RUN --network=host` Is an Elevated Privilege

In BuildKit, using `RUN --network=host` requires the `network.host` entitlement to be enabled on `buildkitd` and requested in the build per supported docs/versions. This is a privileged mechanism to avoid in default CI.

If a dependency "only works with host networking," check routing, DNS, proxies, mirrors, and service discovery first. Do not enable host networking to mask broken network configuration.

### 6.4. Do Not Turn Examples into One-Size-Fits-All Dogma

Not every `RUN` must be `none`: steps downloading approved dependencies need networking. The objective is **partitioning which steps are allowed network access**, not creating artificial build failures and then abandoning all controls.

## 7. `docker build --network` and Build Step Networking

Docker/Buildx CLI provides options to configure networking for build run instructions, depending on the builder driver/version. Conceptual example:

```bash
# Practice example on a project with a Dockerfile and local inputs.
docker build --network=none -t app:offline-test .
```

The main effect to understand is configuring networking for **`RUN` steps**, which does not guarantee blocking all resolver operations by `buildkitd` or CI before/after the build command.

### 7.1. What Should an Offline Test Prove?

- `RUN` performs no new downloads.
- Package managers are configured to use local artifacts.
- No install hooks attempt external Internet calls.
- The build does not rely on mutable endpoints during the offline phase.
- Artifacts match digests, pass functional tests, and produce SBOMs post-build.

### 7.2. Why Might a Build Still Show Network Traffic?

Possible reasons:

1. The base image is not cached locally, so the builder pulls it.
2. The Dockerfile frontend is resolved.
3. The Dockerfile contains a remote URL/Git `ADD`.
4. A remote context or external image is fetched.
5. Cache import/export talks to a registry.
6. CI runs checkout before the build or push/sign after the build.
7. Another job step runs outside `RUN --network=none`.

If you observe traffic, do not conclude Docker/BuildKit ignored the flag without identifying **which process generated it**.

## 8. Sources Not Blocked Simply by Disabling Networking in `RUN`

A Dockerfile can contain no `RUN curl` at all and still pull external data:

```dockerfile
# syntax=docker/dockerfile:1
FROM registry.example.invalid/platform/base:stable

ADD https://downloads.example.invalid/client/tool.tar.gz /tmp/tool.tar.gz

COPY --from=registry.example.invalid/tools/helper:approved \
     /bin/helper /usr/local/bin/helper
```

- `FROM` must resolve/pull an image.
- `ADD URL` is processed by the builder as a remote source.
- `COPY --from` with an external image causes the builder to resolve another artifact.
- Tags like `stable` or `approved` can be mutable unless the registry enforces immutability.
- `RUN --network=none` on another step **does not protect** these sources.

### 8.1. Replacement Patterns

- Pin base/external images by approved digests.
- Restrict which registries/mirrors the builder can reach.
- When HTTP artifacts are needed, use SHA-256 checksums and publisher trust.
- Prefetch/verify in CI and pass files via a narrow context when tighter control is needed.
- Track provenance for sources, external images, and the Dockerfile frontend.

### 8.2. Remote Build Contexts

When the build command receives a Git URL or remote source instead of local `.`, the builder can fetch the context over a separate path. Thus egress design must govern **build command inputs**, not solely commands inside the Dockerfile.

## 9. Egress Allowlists: Which Network Policies Belong Where?

An effective policy should be layered:

| Layer | What can be controlled? | Pitfalls to avoid |
|---|---|---|
| CI orchestrator | Job credentials, approved repos, runner selection | Letting untrusted PRs access protected secrets |
| Runner VM/Pod network | IP/CIDR, ports, DNS, proxy access, metadata isolation | Relying only on Dockerfile flags and skipping firewalls |
| BuildKit daemon | Resolvers, registry mirrors, network entitlements, remote cache | Enabling host networking or insecure entitlements broadly |
| Proxy/artifact gateway | Host/repo/path, auth, auditing, TLS, rate limits | Overly broad domain allowlists without package checks |
| Package manager | Trusted indexes/repos, keyrings, signatures, lockfiles | Skipping verification when errors occur |
| Builder `RUN` | `--network=none` for steps needing no egress | Confusing with pipeline-wide networking |
| Image registry | Push/pull scopes, immutable digests, signing | Giving admin tokens to every job |

### 9.1. Limits of DNS Hostname Allowlists

CDNs can rotate across many IPs/hostnames; L3/L4 network layers cannot easily inspect **package names or repository paths**. Combine:

- Gateways/proxies that understand HTTP(S) or artifact repositories within permitted scopes.
- Proper TLS/CA trust with redirect policies.
- Logging hostnames and repositories/artifacts as supported by the proxy.
- Registry/package ACLs to restrict specific packages, not just domains.
- Auditing DNS flows while recognizing DNS logs do not show full HTTPS request paths.

### 9.2. Do Not Treat Wildcards as Safe Defaults

A rule permitting all of `*.github.com` or `*.npmjs.org` can expose many sources outside your dependency list. Network rules are only one part; lockfiles, publisher trust, commits/digests, and artifact allowlists bind **the content**.

### 9.3. Separating Inbound and Outbound

Build jobs typically require outbound access to sources/mirrors yet rarely need **inbound access from external networks**. Do not open ports to debug runners outside approved use cases. Consider ephemeral runners and dedicated networks for release pipelines.

## 10. DNS, Proxy, TLS, and CAs: Configuring Without Bypassing

Builds sometimes fail downloads due to:

- The runner's DNS resolver cannot resolve the mirror host.
- Proxies are not configured for the builder or `RUN`.
- The corporate CA is missing from the relevant trust store.
- TLS inspection proxies are unmanaged or unapproved.
- `NO_PROXY` is missing or overly broad.
- Egress firewalls block endpoints or redirects.
- Clock skew breaks certificate or repository signature validation.

### 10.1. Never Disable Certificate Verification

Do not use these as routine workarounds:

```bash
# Examples of flags to avoid in production builds:
curl -k https://downloads.example.invalid/tool.tar.gz
wget --no-check-certificate https://downloads.example.invalid/tool.tar.gz
```

Nor set `GIT_SSL_NO_VERIFY=1` or `npm config set strict-ssl false` to force a build to PASS. Doing so weakens endpoint authentication and opens the door to data from spoofed servers.

### 10.2. Right Trust Store, Right Process

The builder daemon, CI checkout process, and `RUN` container can use **different trust stores**. Installing a corporate CA in one Dockerfile stage does not guarantee the builder daemon uses that CA when pulling base images. Conversely, configuring a CA on the host does not ensure it is copied into the runtime container.

Diagnose individually:

1. Which process initiates the connection?
2. Which DNS/proxy/CA does it use?
3. What are the actual endpoint and redirects?
4. Does the certificate chain/fingerprint match trust policy?
5. Is it a package signature/key mismatch rather than a TLS error?

### 10.3. Secrets in Proxy URLs

Proxy URLs can embed credentials. Never hardcode `https://user:password@proxy...` in Dockerfiles, `ARG`/`ENV`, command lines, or build logs. Use runner/builder secret delivery with narrow scope. Avoid accidentally exposing proxy credentials when enabling verbose logs.

## 11. What Is an Internal Artifact Repository/Mirror?

An **artifact proxy/repository manager** can store and serve:

- OS packages/snapshots.
- npm/PyPI/Maven/Cargo modules depending on the platform.
- Container images and OCI artifacts.
- Vendor binaries/archive files.
- Approved caches and SBOMs/signatures.

### 11.1. Minimum Components of a Secure Mirror

- Accept only approved upstreams.
- Verify TLS, metadata/keys, and artifact digests.
- Retain immutable blobs or audit any changes.
- Separate read and publish permissions.
- Prevent untrusted CI jobs from overwriting release artifacts.
- Manage keys/tokens, rotation, and scope.
- Log package name/version/hash/job identity.
- Support scanning, quarantine, and promotion workflows as needed.
- Monitor disk quotas, availability, and backups.

A mirror **does not automatically make a malicious package safe**. It is a control point, not proof that code has been reviewed.

### 11.2. Promotion Workflow

Example states:

```mermaid
flowchart LR
    UP["Upstream artifact"]
    QUAR["Quarantine / fetch"]
    VERIFY["Hash/signature/license/scan"]
    APPROVE["Review / approve"]
    PROD["Promoted immutable repository"]
    BUILD["Protected release builder"]
    UP --> QUAR --> VERIFY --> APPROVE --> PROD --> BUILD
```

Only artifacts validated on the release channel should be consumed by production builds. The workflow needs owners, review SLAs, and exception management so it does not become an unmanaged bottleneck.

## 12. Pinning: Requiring Version and Content Identity

### 12.1. Commonly Mutable References

- `FROM language:latest`.
- `npm install some-package@^1.2` without a lockfile.
- `pip install package>=1.0` without locked dependencies.
- `ADD https://vendor/.../latest/tool.tar.gz`.
- `git clone -b main ...`.
- `COPY --from=tools:stable`.
- Remote cache tags without provenance.

### 12.2. Pinning Layers

| Source | Proper pinning | What still needs checking? |
|---|---|---|
| Base OCI image | `repo@sha256:...` | Registry/publisher trust, patch cadence |
| OS packages | Version + repository snapshot/keys | Repo metadata/signatures, architecture |
| npm | `package-lock.json` + integrity | Registry source, maintainers, install scripts |
| Python | Exact versions + wheel hashes | Index routing, transitive deps, sdist builds |
| Go | `go.mod`/`go.sum` + checksum database where applicable | Module source, private exceptions |
| Git | Full commit ID, signed releases when needed | Repo/owner and build scripts |
| Vendor archives | SHA-256 + signatures/provenance | Archive contents, executables, licenses |
| Build cache | Scoped trusted cache identity | Cache isolation, input consistency |

**Pinning and security patching do not conflict:** fixed digests let you know what runs; maintain a workflow to update digests/versions when patches arrive. Freezing versions forever without rebuilding is also a risk.

### 12.3. Hashes Do Not Prove Publisher Identity

If a checksum is downloaded from the same compromised source and accepted automatically, you only verify bytes match **an untrusted hash**. Expected digests must come from reviewed manifests or signatures/attestations tied to publisher trust.

## 13. APT: Restricting Repositories, Trusting Signed Metadata

On Debian/Ubuntu, APT typically verifies signed repository metadata linking to package hashes. This is not an automatic model that checks standalone signatures on every `.deb` file identically across every ecosystem.

### 13.1. Dockerfile Example with APT and Metadata Cleanup

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS deps

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

- Run `update` and `install` in the same `RUN` to reduce the chance of using stale indexes from layer cache.
- Use approved repositories/keyrings; if an internal proxy exists, configure it per policy.
- `--no-install-recommends` limits extra packages.
- Do not install shells/curl in final images just to inspect packages.
- The tag in the example is not a guarantee of the latest version; production should pin digests and rebuild.

### 13.2. Third-Party Repositories with `Signed-By`

For sources outside the distro, sample Deb822 configuration:

```text
Types: deb
URIs: https://apt-mirror.example.invalid/vendor
Suites: stable
Components: main
Signed-By: /usr/share/keyrings/vendor-approved.gpg
```

The URL is a placeholder. The keyring must hold the exact key whose fingerprint and owner were verified **before the build**. `Signed-By` scopes the key to that specific source; never import vendor keys into the global trust store indiscriminately.

### 13.3. Never "Fix" Signed Metadata Errors by Disabling Verification

Ban or require strict exceptions for:

- `apt-get --allow-unauthenticated`.
- `trusted=yes` on uncontrolled repositories.
- Ignoring `InRelease`/`NO_PUBKEY` errors without verifying key rotation.
- Adding arbitrary Internet mirrors because an internal proxy failed.
- Disabling TLS verification or package signature policies.

A package verification error can stem from clock skew, expired keys, proxy caching, or an upstream incident. **Stop and investigate**; never treat it as a "non-security" build error.

### 13.4. Version Pinning and Snapshots

`apt-get install pkg=version` stays reliable only while the repository retains that version. For long-term reproducible builds, use maintained snapshots/mirrors, pin the base digest, and record package+version+architecture lists. Old snapshots still require patch plans.

## 14. RPM/DNF and APK: Do Not Apply One Check Mechanically Everywhere

### 14.1. RPM-Family

DNF/RPM uses signature verification per distro and repository configuration. Common repo attributes:

```text
# Illustrative configuration, not a complete repo file.
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://keys.example.invalid/vendor/repo-signing.gpg
```

`gpgcheck` and `repo_gpgcheck` carry distinct semantics depending on tooling/repo support. Verify keys from approved origins and check actual distro behavior. Never disable signature verification for speed.

### 14.2. Alpine APK

`apk` uses its own repository configuration and trusted keys. Example:

```dockerfile
FROM alpine:3.21 AS deps
RUN apk add --no-cache ca-certificates
```

The version illustrates syntax only; verify which Alpine release branch is supported at implementation time. Mirrors/keyrings must be reviewed; `--no-cache` cleans cache rather than replacing signature verification.

### 14.3. Use the Base Image's Native Package Manager

A Debian image should not mix in RPM repos or arbitrary scripts fetching `.deb` files outside repositories unless specifically validated. Never bypass built-in signed metadata/package verification for "quick installs."

## 15. npm: Lockfiles, Registry Scopes, and Install Scripts

Node.js builds typically use `npm ci` rather than `npm install`, which may disregard the lockfile:

```dockerfile
FROM node:22-bookworm-slim AS deps
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev
```

**What is right:** `npm ci` enforces the lockfile and checks package tarball integrity when metadata is present. **What is not enough:** registries/publishers and install scripts can still be abused; this remains a step that executes dependency code.

### 15.1. Scopes and Registry Routing

Example public `.npmrc` without tokens:

```text
registry=https://npm-mirror.example.invalid/repository/npm-public/
@company:registry=https://npm-mirror.example.invalid/repository/npm-private/
strict-ssl=true
```

This is a placeholder; real configurations must match organizational policies, CAs, and authentication. Internal scopes must avoid resolver fallback to identically named packages on the public registry.

### 15.2. Is `npm ci --ignore-scripts` Appropriate?

It restricts lifecycle scripts in certain workflows, reducing install-time code execution from dependencies. However, many native addons or legitimate packages require scripts to build. **Do not enable unconditionally**: test, review package scripts, prefer vetted binaries, and isolate low-privilege build stages.

### 15.3. Offline Installs

`npm ci --offline` can restrict installation to existing cache; never treat a cache as an approved artifact if it lacks provenance or was written by untrusted jobs. For stronger hermeticity, use verified vendor bundles or internal repository exports, keeping dependencies locked and caches controlled.

### 15.4. Runner Accounts and Tokens

npm private registry tokens need only **read** access to dependencies during builds. Never share publish/admin tokens, and never write tokens into an `.npmrc` that is `COPY`ed into the image. Inject temporary credentials via secret mounts/CI policies, redact logs, and revoke after the job finishes.

## 16. pip/Python: Index Routing, Wheelhouse, and Hash Checking

Python dependency resolution typically depends on package indexes, wheel availability, Python versions, and architectures.

### 16.1. Beware of `--extra-index-url`

Using public PyPI alongside a private index can cause **dependency confusion**: an internal package shares a name with a public package, and the resolver may pick an unintended candidate. Never assume a private index always takes absolute priority simply because it is passed to `--index-url`.

Prefer:

- A single trusted internal index/proxy with proper routing.
- Controlled package namespaces and ownership.
- Exact versions/hashes and reviewed lockfiles.
- Inspecting resolved URLs/sources when needed.
- Scoped index credentials.

### 16.2. Installing from an Offline Wheelhouse

Once a wheelhouse has been fetched/verified by CI:

```bash
python -m pip install --no-index --find-links=/wheels \
  --require-hashes -r requirements.lock
```

Conditions:

- `/wheels` contains all wheels matching the target platform/architecture/Python ABI.
- `requirements.lock` contains exact versions and hashes for the entire dependency closure pip will install.
- No build backend needs to download dependencies.
- The wheelhouse contains no unapproved extra packages.
- Installation is tested on the corresponding image stage.

`--no-index` disables package index lookups; `--find-links` points the resolver to a file source. When the path is local, this enables Internet-free installation, though you must still check for install hooks or custom commands in subsequent steps.

### 16.3. Avoid Uncontrolled Source Distribution Builds

`sdist` / build backends can execute arbitrary code when building wheels. `--only-binary=:all:` is an option when compatible verified wheels exist; otherwise, build native dependencies in a privilege-restricted environment rather than pulling arbitrary tarballs.

## 17. Go Modules: Sources, Proxies, and Checksum Database

Go uses `go.mod`/`go.sum` and its checksum database configuration, typically supporting verification of public module contents.

```bash
# In a controlled build environment:
go mod download
go mod verify
```

### 17.1. Configuring GOPROXY

Example using an internal proxy:

```text
GOPROXY=https://gomod-mirror.example.invalid
```

This placeholder specifies a single source; in practice `GOPROXY` supports comma- or pipe-separated fallback semantics. Allowing unintended fallback to public sources can bypass allowlist/mirror policies.

### 17.2. Private Modules and `GOPRIVATE`

`GOPRIVATE` declares private module patterns and affects related proxy/sumdb behavior per Go tooling. `GONOSUMDB`/`GONOPROXY` can be tuned, yet bypassing the public checksum database for private modules requires **compensating trust**, such as repo ACLs, signed commits, internal proxies, or checksum inventories.

Do not set `GOSUMDB=off` broadly to suppress errors. On a checksum mismatch, investigate the module source and cache instead of deleting `go.sum` and re-fetching everything.

### 17.3. Vendoring Modules and Offline Builds

You can prepare `vendor/` from verified sources and compile with `-mod=vendor` and `RUN --network=none`. Yet `vendor/` is still a dependency input needing review/SBOM; it is not automatically safe simply because it sits in the repo.

## 18. Maven/Gradle, Cargo, and Other Ecosystems

The principles are identical, though tooling differs:

| Ecosystem | Common mechanisms | Required controls |
|---|---|---|
| Maven | `settings.xml` mirrors, repository metadata, dependency tree | Trusted mirrors, plugin repositories, checksum policy, signatures/provenance where applicable |
| Gradle | Repository declarations, dependency locking/verification | Verification metadata, plugin portal routing, dynamic version restrictions |
| Cargo | `Cargo.lock`, registry checksums, alternate registries | Trusted registries, git revision pins, `build.rs` scripts, supply-chain review |
| Ruby Bundler | `Gemfile.lock`, gem sources | Single trusted source/mirror, checksum/signing support per tooling |
| NuGet/.NET | NuGet config, lock files, package signatures/hashes | Package sources/mappings, trusted signers, dependency pinning |

### 18.1. Build Plugins Can Also Download and Execute Code

Not just application dependencies: Maven/Gradle plugins, Cargo build scripts, JS install scripts, or codegen tools can run build-time logic. Pinning app libraries while leaving plugins/toolchains unpinned leaves an open source path.

### 18.2. "Offline Mode" Does Not Exempt Input Verification

Maven `-o`, Gradle offline, or npm offline commonly rely on local caches. Caches written by lower-trust jobs remain a risk source. To stay auditable, bind caches to repository provenance, isolate write access, and verify artifact digests.

## 19. Git/Source Checkout: Right Repository, Commit, and Host Identity

Source retrieval paths include:

- CI checkout from Git hosting.
- Docker remote Git contexts.
- `ADD` Git in supported Dockerfile frontends.
- Submodules and Git LFS.
- Build scripts running `git clone` for another dependency.

### 19.1. Why Branches/Tags Are Insufficient

`main` moves over time; tags can be moved if repository settings permit. Builds must record the reviewed **full commit SHA** and trust repositories/publishers per policy.

### 19.2. Git SSH Host Keys

When checking out over SSH, verify server host identity. Fetching a host key via `ssh-keyscan` and immediately trusting it **over the same unauthenticated network path** is merely TOFU, not independent verification.

Pin host key fingerprints or SSH host certificate CAs from approved channels, verify DNS/`known_hosts`, and restrict agent access. Never default to `StrictHostKeyChecking=no`.

### 19.3. Git Credentials

CI deploy keys/tokens should be read-only, environment-separated, and never leak into image layers/logs. Use build SSH/secret mounts if the builder directly clones private sources; prefer verified CI checkouts with narrow contexts when deeper auditing is required.

### 19.4. Submodules and Git LFS

Pinning the superproject commit does not automatically govern every external remote source: submodule commits and LFS object digests also require inventories, ACLs, and network policies. Check for secondary repositories or URL redirects outside the approved list.

## 20. Remote Binaries/URLs: Restrict Sources and Verify Exact Bytes

A risky pattern:

```dockerfile
# Not recommended: latest URL does not pin content.
RUN curl -fsSL https://downloads.example.invalid/tool/latest/tool \
    -o /usr/local/bin/tool && chmod +x /usr/local/bin/tool
```

For downloaded files:

1. Select an approved release/version.
2. Pin SHA-256 from a trusted source or verify signatures/provenance.
3. Restrict HTTPS/redirects by policy; never disable TLS.
4. Download once and **verify the exact file that will be used**.
5. Inspect archive entries, binaries, licensing, file ownership/modes.
6. Never execute untrusted sources on an overly privileged runner.
7. Copy only needed artifacts into the final stage.

### 20.1. Fetch/Checksum Inside Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool.sha256 ./vendor-tool.sha256
RUN set -eu; \
    curl -fsSL --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      -o tool.tar.gz; \
    sha256sum -c vendor-tool.sha256
```

**This is an instructional pattern, not runnable as-is**: `example.invalid` serves no real files and the checksum manifest must come from a reviewed process. If the digest mismatches, the build fails; never blindly update the checksum just to pass.

### 20.2. `ADD --checksum`

Another option when supported by the frontend:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# SHA-256 placeholder must be replaced with a verified digest.
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
    /tmp/tool.tar.gz
```

`ADD --checksum` binds the bytes of an HTTP(S) source to the specified checksum. It does not prove publisher identity if the hash value itself lacks trust, and `ADD` on a remote URL does not auto-extract tarballs like local tar archives.

### 20.3. A Common Dangerous Command

```dockerfile
# NOT RECOMMENDED: script fetched from network is executed before verification.
RUN curl -fsSL https://install.example.invalid/install.sh | sh
```

The script can download extra files, run sub-steps, add repository keys, access metadata, or read secrets. Fetch, verify, review, and execute within a restricted environment. Strict organizations ban "curl pipe shell" patterns in CI/Dockerfile policies.

## 21. Build Secrets: Permitted Network Does Not Mean Exposed Credentials

Builds sometimes must fetch packages from private registries. **Credentials authenticate the download path—they are not data for the final image.**

Practices to avoid:

- Putting `ARG TOKEN` or `ENV TOKEN` in a Dockerfile as long-lived secrets.
- `COPY`ing `.npmrc`, `pip.conf`, `id_rsa`, or `.netrc` containing credentials into the final image.
- Embedding tokens in URLs where they can appear in process lists, command history, or logs.
- Letting untrusted pull request builds use production repository tokens.
- Sharing registry admin credentials across all projects.
- Logging response headers or network debug output containing `Authorization` without redaction.
- Downloading private dependencies without checking versions/hashes under the assumption token authentication suffices.

### 21.1. BuildKit Secret Mounts

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS deps

WORKDIR /app
COPY requirements.lock ./

# /root/.config/pip/pip.conf is supplied temporarily via secret mount;
# never COPY a pip.conf containing tokens into the image.
RUN --mount=type=secret,id=pip_private_config,\
target=/root/.config/pip/pip.conf,required=true \
    python -m pip install --require-hashes -r requirements.lock
```

This command illustrates the mechanism only; it does not prove `requirements.lock` has complete hashes or that the private index is safe. Scripts/installers can still print or copy credentials into layers/logs if abused; secret mounts **do not eliminate that risk on their own**.

**Least-privilege design:**

1. CI issues a read-only token scoped to a single repository/namespace.
2. Tokens are short-lived or revoked after the job.
3. Tokens are present solely in the step that performs the download.
4. Runners are isolated by source trust level.
5. Verify integrity, publisher, and lockfiles even over private endpoints.
6. Never export build caches/stages containing sensitive outputs to broadly accessible locations.

### 21.2. BuildKit SSH Mounts

A private Git repo may require an SSH agent:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS sources
RUN apk add --no-cache git openssh-client

# known_hosts must be prepared from verified host keys.
COPY ci/known_hosts /root/.ssh/known_hosts

RUN --mount=type=ssh,required=true \
    git clone --branch v2.4.0 \
      git@git.example.invalid:team/approved-library.git /src/library
```

This is a learning example: dummy URL, tag not pinned to full commit; you must still verify commits/owners and keep Git repos/keys out of runtime. **Never run `ssh-keyscan` over an unauthenticated network path and immediately trust the received key**; compare against approved fingerprints/CA trust.

### 21.3. Tokens Do Not Replace Content Verification

Authenticating to a package server proves only repository access permission. If a package publisher or registry is compromised, the server can still serve malicious binaries. Always pair tokens/ACLs with lockfiles, checksums/signatures, and artifact inventories.

## 22. Remote Cache and Cache Mounts: An Easily Forgotten Trust Boundary

BuildKit can use local/remote caches; package managers have caches of their own. Caches speed up builds, yet can turn **inputs not directly visible in the Dockerfile** into factors determining the output.

### 22.1. Common Cache Sources

- BuildKit local cache on the builder.
- OCI registry cache import/export.
- CI artifact cache per project/branch.
- npm package cache, pip wheel/cache, Go module cache, Maven local repository.
- Shared runner cache.
- Docker layer cache of base/build stages.

### 22.2. Risks of Overly Broad Cache Sharing

- A lower-trust job writes cache consumed by protected releases.
- Cache holds an artifact with matching name but no digest/source metadata.
- Cache inadvertently retains private source/packages or secrets.
- Pipeline assumes no network download happened and skips input verification.
- Overly broad CI cache keys across branches/environments.

### 22.3. Controls

- Partition caches by organization/repo/trust level and read/write permissions.
- Protected releases import cache only per policy; never trust unverified cache.
- Never export secrets into cache.
- Retain lockfiles/hashes/signatures and verify packages after cache hits where supported.
- Log cache sources, build inputs, and image digests.
- Enforce retention/TTLs and quarantine procedures upon suspected poisoning.
- Never treat `--no-cache` as a security substitute for content verification.

### 22.4. Cache Mounts Are Not a Dependency Allowlist

Example:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-bookworm AS builder
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
```

Module cache optimizes downloads, yet **allowed modules remain governed by manifests, checksum databases, and mirror policies**. Know who writes the cache and whether integrity is guaranteed.

## 23. CI Runners and BuildKit Daemons: Never Give Untrusted Code Release Privileges

A Dockerfile is not merely a file-copying script: `RUN` can execute arbitrary programs during the build. Install hooks and code generators can too.

### 23.1. Classifying Jobs by Trust Level

| Job type | Input | Appropriate policy |
|---|---|---|
| Untrusted PR/fork | Unreviewed source | Isolated runner, no production secrets, heavily restricted network, no release publish |
| Internal development | Team source, unprotected | Read-only dependencies, scoped cache, no registry admin |
| Protected release | Approved commit/tag | Controlled egress/mirrors, short-lived secrets, role-based signing and publishing |
| Security scanning | Artifacts/files to inspect | Dedicated tooling, no registry push or broad secrets |
| Production deploy | Signed/verified artifacts | Never run untrusted Dockerfiles; pull artifacts strictly by digest |

**Never let a fork PR trigger protected build secrets** simply because the job is also named `build`.

### 23.2. Choosing Builder Isolation

- Ephemeral builders/runners for sensitive jobs or lower-trust inputs.
- Use rootless builders where appropriate, without treating rootless as solving every risk.
- Never mount the host `/var/run/docker.sock` into jobs that do not need it.
- Never enable `security.insecure` or `network.host` entitlements broadly.
- Restrict access to host filesystems, metadata services, secret stores, and registry credentials.
- Enforce resource quotas, timeouts, auditing, and cleanup.
- Separate production runners from runners testing external packages/code.

### 23.3. Metadata and Management Endpoints

Some cloud environments expose metadata/credential endpoints on the VM/runner network. You do not need to memorize specific endpoint addresses to design the control: **runners may only reach infrastructure resources required for their task**; all traffic to other metadata/management planes must be blocked and monitored per cloud architecture.

If an untrusted package is suspected of having executed on a runner, inspect cloud/IAM credentials and network logs—not just the final image's contents.

## 24. Offline/Hermetic Builds: Concepts and Limits

An **offline build** means a phase or entire pipeline requires no Internet access. A **hermetic build** aims for outputs that depend strictly on declared/locked inputs and environments, pulling no implicit external data or state.

These two concepts relate but are not identical:

- A build using local cache can be offline, yet an unpinned/unverified cache hurts reproducibility.
- A build from locked inputs can have strong provenance while the builder still uses the network to pull base images from an internal registry.
- A single `RUN --network=none` does not prove CI checkout/remote cache/push are offline.
- Byte-for-byte reproducibility also depends on compilers, timestamps, filesystem ordering, and environment settings.

### 24.1. Two-Stage Pipeline Pattern

```mermaid
flowchart TB
    M["Reviewed manifest / lockfile"]
    FETCH["Job A: egress to approved mirror"]
    VERIFY["Verify hashes / signatures / source"]
    BUNDLE["Input bundle/wheelhouse/vendor tree with digest"]
    BUILD["Job B: offline compile / install"]
    FINAL["Final image"]
    QA["SBOM + scan + test + provenance"]
    PUB["Publish/registry under separate role"]
    M --> FETCH --> VERIFY --> BUNDLE --> BUILD --> FINAL --> QA --> PUB
```

### 24.2. Preparation Before Enabling Offline Mode

1. All transitive dependencies are resolved and stored.
2. Native wheels/binaries match OS, CPU, and interpreter/ABI.
3. Required repository metadata and signing keys are present if using a package manager.
4. Install scripts do not fetch hidden external resources.
5. Toolchains and base images are pinned/available.
6. Checksum/lockfiles are reviewed and matched against the bundle.
7. CI knows which jobs permit egress and which block it.
8. Processes exist to update bundles, roll back versions, and remediate CVEs.

If a package genuinely requires downloading during the compile phase, treat that as an **undeclared dependency** to move into prefetch rather than immediately abandoning the offline policy.

## 25. Practical Example: Python Wheelhouse and Offline Dependency Install

Suppose a Python application has a `requirements.lock` with complete versions/hashes and CI produces a verified `wheelhouse`.

### 25.1. Preparation Step in Controlled CI

```bash
# Run only in an environment authorized to reach the approved mirror.
# requirements.lock must pin the full dependency closure and include hashes.
python -m pip download --require-hashes --only-binary=:all: \
  --dest wheelhouse -r requirements.lock
```

Requirements:

- `pip` uses the approved index via CI/mirror config.
- No private index tokens inside artifacts/logs.
- If a compatible wheel is missing, fail rather than pulling unreviewed source distributions elsewhere.
- Review/checksum the entire wheelhouse and mirror source.
- Transfer the bundle into the build context through an ACL- and checksum-protected channel.

### 25.2. Dockerfile Installing from Local Files

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS deps
WORKDIR /build

COPY requirements.lock ./
COPY wheelhouse/ ./wheelhouse/

# Use only local wheels; never query package indexes.
RUN --network=none \
    python -m pip install --no-index \
      --find-links=/build/wheelhouse \
      --require-hashes \
      -r /build/requirements.lock

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
# Incomplete final image example:
# Must explicitly copy the environment/runtime dependencies appropriately.
COPY app/ ./app/
CMD ["python", "-m", "app"]
```

**Important completeness warning:** the example above illustrates only the **offline install step in `deps`** and does not copy installed Python packages to `runtime`. In real projects, create a virtual environment/installation target in the `deps` stage and copy it to a runtime matching Python/OS/architecture, or install offline directly in the final stage, then verify `site-packages` and the entrypoint. Never deploy this example verbatim to production.

### 25.3. More Complete Variant Using Virtualenv

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS builder
WORKDIR /build
COPY requirements.lock ./
COPY wheelhouse/ ./wheelhouse/

RUN --network=none \
    python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-index \
         --find-links=/build/wheelhouse \
         --require-hashes -r requirements.lock

FROM python:3.13-slim-bookworm AS runtime
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY app/ ./app/
USER 10001:10001
CMD ["python", "-m", "app"]
```

The template still assumes `app/` exists, dependencies have sufficient wheels, and no extra dynamic OS libraries are needed beyond the base. Builder/runtime bases should share the same family/version/architecture; in production, pin digests and test the final image, user permissions, TLS/DNS, signals, and startup. Never copy secrets or caches.

### 25.4. Why Combine `--no-index` and `--network=none`?

- `--no-index` constrains **pip's resolver behavior**.
- `--find-links` points to the local repository.
- `--require-hashes` binds **installed bytes** to the manifest.
- `--network=none` restricts **`RUN` process networking**, including auxiliary code trying to phone out.
- Mirrors/proxies/runner isolation govern the **preceding fetch phase**.

These are multiple layers, not four ways to write the same control.

## 26. Practical Example: Go Build with Vendored Dependencies

When Go source already has `go.mod`, `go.sum`, and `vendor/` updated/verified by CI:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-bookworm AS builder
WORKDIR /src

COPY go.mod go.sum ./
COPY vendor/ ./vendor/
COPY cmd/ ./cmd/
COPY internal/ ./internal/

# Compiler needs no network downloads of Go modules in this step.
RUN --network=none \
    CGO_ENABLED=0 go build -mod=vendor -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
COPY --from=builder --chown=65532:65532 /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

Conditions:

- `vendor/` is generated from approved dependencies; requires review and SBOM.
- All packages required to compile are present; real projects may have directories besides `cmd/` and `internal/`.
- `CGO_ENABLED=0` does not suit every Go application.
- Base versions/digests must be maintained and runtime compatibility tested.
- `RUN --network=none` constrains only the compile step, not `FROM` pulls.
- Final artifacts must be tested on the real CPU/OS and runtime.

If a code generator or linker requires network access, prefetch that input or justify a narrow exception—never drop controls for the whole build.

## 27. CI Policy: Automate Instead of Just Writing Guidelines

An organization needs enforceable, verifiable rules:

| Policy | Implementation suggestion | Mistakes to watch for |
|---|---|---|
| Registry allowlist | Builder mirror/config/CI policy | Forgetting external `COPY --from` |
| No `:latest` in releases | Dockerfile lint/manifest checks | Dynamic sources outside Dockerfiles |
| Mandatory hashes/commits for remote artifacts | CI source review + artifact manifests | Hashes not coming from trusted sources |
| No insecure TLS flags | Dockerfile/script linters | Package manager configs bypassing TLS too |
| No broad host networking | BuildKit entitlement policy | Uncontrolled runners/daemons |
| Protected build secrets | CI environment permissions | Untrusted PRs receiving the same token |
| Restrict install scripts/network phases | Build stages + egress proxies | DevDeps/tool plugins also executing code |
| Local/offline compilation when feasible | `RUN --network=none` + vendored inputs | Unverified caches |
| SBOM/scan of final digest | CI artifact gates | Scanner coverage and database staleness |
| Provenance/signatures | Protected publisher identity | Trusting signatures without checking owner |

### 27.1. "Deny by Default" Needs a Legitimate Exception Path

When a new package legitimately needs upstream access:

1. Developer submits dependency name, source, owner, release version, and digest.
2. Security/platform reviews publisher, license, advisories, and necessity.
3. Mirror/proxy is updated per approval.
4. CI runs package tests, network checks, and vulnerability scanning.
5. Rules carry expiry/review and audit trails.
6. Release consumes the promoted artifact.

If every change forces removing the firewall, the policy collapses in practice. The goal is **opening exactly what is needed through a clear workflow**, not blocking indefinitely.

### 27.2. Multi-Layer Policy as Code

- Source/Dockerfile linting to flag URLs, `--network=host`, and `curl | sh`.
- CI controls separating credentials and protected branches.
- Proxies enforcing destinations, traffic rates, and logging.
- Artifact repos enforcing package allowlists and immutability.
- Image registries attaching provenance, digests, and signatures.
- Kubernetes admission accepting runtime images only from approved origins.

Kubernetes admission alone cannot see network requests made during build unless provenance and egress logs are preserved.

## 28. Logging and Auditing: Observing Build-Time Network Flows

Useful data to capture:

- CI job/run ID, source commit, branch/tag, and runner identity.
- Builder ID/driver, base image digest, frontend version.
- DNS queries or proxy hostnames, destination IPs/ports, timestamps.
- Repository/package name/version/resolved URL when exposed by tooling.
- Redirect chains or upstream mirrors involved.
- Artifact checksum/signature verification results.
- Credential role/scope used (never log secret values).
- Remote cache sources/digests and cache-hit provenance.
- Final image digest, SBOM, scan reports, publisher signature.

### 28.1. Log Limitations

- DNS queries do not prove which HTTP requests occurred.
- HTTPS traffic may hide paths/queries when only network metadata is collected.
- Proxy logs can miss direct connections unless firewalls block bypasses.
- Package managers can hit caches, so "no fetch observed" does not prove a dependency is absent.
- Pod runtime service meshes/observability do not automatically capture `buildkitd` traffic.
- Unsynchronized timestamps and timezones can break log correlation.

### 28.2. High-Priority Alerts

- Release builder contacts a new endpoint outside the allowlist.
- Package manager switches indexes or registry URLs.
- Unexpected request to management/metadata/private control-plane hosts.
- `RUN --network=host` or new entitlements activated.
- Repo signing keys or CA trust change without a change record.
- Hash/checksum mismatch.
- Install scripts spawn out-of-band commands/network connections.
- Cache imported from sources/roles outside the trust tier.
- Image pushed missing provenance/SBOM gates or with wrong publisher identity.

### 28.3. Protecting Logs

Never log `Authorization` headers, tokens in URLs, private keys, environment dumps, or sensitive source code. Audit evidence should be immutable/append-only or protected against modification by monitored actors, with proper retention and access controls.

## 29. Troubleshooting: Network Failure or Source Failure?

| Symptom | Possible cause categories | Safe check |
|---|---|---|
| `Temporary failure in name resolution` | DNS resolver/proxy/network policy | Check namespace/job, DNS, and approved hostnames |
| TLS `unknown authority` | CA/trust store/inspection proxy | Verify certificate chain for the exact process |
| HTTP 403/401 | Insufficient token scope, expired, repo ACL | Check scope, short-lived identity, audit |
| HTTP 404 | Missing package/version or wrong URL | Release manifest, repo path, snapshot |
| Upstream timeout | Firewall/proxy/mirror outage | Egress logs, mirror health, approved reroute |
| Checksums mismatch | Different artifact, cache, upstream change, compromise | Compare expected vs. observed and publisher evidence |
| APT `NO_PUBKEY`/invalid signature | Key rotation, clock, repo metadata, compromise | Verify key fingerprint; never bypass |
| pip dependency from public index | Resolver/multiple indexes | Check `--extra-index-url`/proxy routing |
| npm lifecycle script fails offline | Script depends on undeclared URL | Review script/dependency and prefetch source |
| Go module fetch under `--network=none` | Missing vendor/cache, resolution needs network | Validate module graph/vendor; do not drop flag immediately |
| `FROM` still pulls from registry | Builder resolver runs outside `RUN` | Check mirror/`buildkitd`/registry access |
| `ADD URL` still creates egress | Remote source handled by builder | Pin/checksum, check builder egress policy |
| Build cache returns stale output | Cache key/scope, mutable inputs | Check cache provenance, digests, controlled rebuild |

### 29.1. General Diagnostic Sequence

1. Identify the failing **command and phase**: checkout, resolver, `RUN`, cache, scan, or push.
2. Identify **which process** opened the connection.
3. Compare URL/hostname/port against the inventory.
4. Verify DNS/routing/proxy/CA/credentials at that exact layer.
5. Compare version/digest/signature against approved manifests.
6. Inspect cache, lockfiles, and environment differences.
7. Fix at the **right layer**, then retest with controls still enabled.
8. Record change/incident evidence and update runbooks.

### 29.2. Never Fix by Broadly Relaxing Permissions

When a build fails to fetch packages, avoid immediately:

- Opening runner egress to the entire Internet.
- Switching `--network=none` to `host`.
- Disabling SSL/certificate validation.
- Disabling APT/RPM signature checks.
- Deleting lockfiles/checksums.
- Using registry admin tokens.
- Copying local `.npmrc` or SSH private keys into the image.

These workarounds undermine traceability and frequently introduce new risks beyond the initial failure.

## 30. Case Study A — Build Still Calls the Internet Despite `RUN --network=none`

**Context:** A team deploys `docker build --network=none` and sees firewall logs showing requests to a registry and a CDN domain.

**Hypotheses:**

- `FROM` base image was uncached/resolved.
- Dockerfile frontend `# syntax=...` was pulled.
- Remote `ADD` URL fetched outside `RUN`.
- Buildx imported remote cache.
- CI checkout/push ran outside Dockerfile steps.

**Investigation:**

1. Record CI job ID, builder driver, and Dockerfile stages.
2. Correlate network events with process/daemon identity.
3. Separate `RUN` traffic from image/context/cache resolvers.
4. Compare destinations against approved inventory.
5. Apply mirror/registry allowlists, pin digests, and disable unneeded remote inputs.
6. Retest the offline phase without relaxing networking for `RUN`.

**Lesson:** An offline build step does not mean every builder operation is offline.

## 31. Case Study B — Private Package Replaced by Public Package of the Same Name

**Context:** A Python project uses a private `--index-url` and public `--extra-index-url`. A dependency unexpectedly resolves from the public source.

**Risk:** Name/version resolution does not guarantee the private index takes absolute priority. If a public package ranks better to the resolver, unapproved code can enter the image.

**Remediation:**

- Use a single trusted internal proxy/index enforcing private/public separation policies.
- Pin exact versions and hashes across the entire dependency closure.
- Review repository URLs, publishers, and lockfile diffs.
- Block public fallback unless explicitly justified.
- Purge/rotate credentials if the build ran suspect code.
- Rebuild from promoted artifacts and verify scans/provenance.

**Lesson:** Allowlisting the PyPI domain is insufficient; constrain **package identity and index routing**.

## 32. Case Study C — Team Wants to Disable Signature Verification When Mirror Fails

**Context:** An internal APT mirror fails `InRelease`/signature checks. A developer proposes adding `--allow-unauthenticated` to avoid delaying the release.

**Analysis:** Causes can include key rotation, clock skew, corrupted metadata, proxy caching, or an upstream incident. Skipping verification risks accepting packages from wrong origins or unverified bytes.

**Handling path:**

1. Halt publishing.
2. Collect logs, inspect fingerprints and system clocks.
3. Confirm key/repository ownership via trusted notices.
4. Inspect mirror sync, cache, and metadata consistency.
5. Update keys via change review if valid.
6. Re-run scans/tests from the new artifact/digest.
7. File an incident/exception if service availability was impacted.

**Lesson:** Mirror availability must be solved via HA/caching/rollbacks, never by turning off trust.

## 33. Case Study D — Install Script Calls Another URL Inside the Builder

**Context:** An npm package has its tarball integrity pinned in the lockfile, yet its lifecycle script downloads a binary from a CDN absent from the inventory.

**Investigation:**

- In which phase and under which UID does the script run?
- Does runner networking allow reaching that CDN?
- Does the downloaded binary have a specific version and checksum/signature?
- Does it log/cache tokens or read CI secrets?
- Does the final image copy the binary produced by that script?
- Is there an alternative dependency without an install script?

**Controls:**

- Prefer vetted prebuilt artifacts stored in an internal mirror.
- Restrict egress during the dependency installation phase.
- Use `--ignore-scripts` if compatible after testing.
- Isolate untrusted install scripts onto sandboxed runners with no release credentials.
- Pin/add binary artifacts into the dependency manifest.

**Lesson:** Lockfile integrity binds the package tarball—it does not guarantee no **network side effects** occur after extraction.

## 34. Case Study E — Shared Runner/Cache Between Fork PRs and Production

**Context:** Untrusted PRs and protected releases share a cache repository and runners holding secrets to read private packages/registries.

**Risk:** If an untrusted job can write content trusted by protected builds or read credentials, impact extends beyond the PR.

**Remediation:**

- Separate runners, caches, and credentials by trust tier.
- Protected releases must never import caches writable by untrusted contexts without verification and isolation.
- Grant PRs only read-only public dependencies or trusted mirrors.
- Never grant release signing/push rights to PRs.
- Verify provenance, SBOMs, and final digests independently.

**Lesson:** Even when outbound networking is restricted, **cache and artifact imports** remain inputs that must be governed.

## 35. Lab A — Mapping Sources and Egress for a Project

> **Prerequisite:** perform only on authorized repositories/runners. Requires no live network commands or production secrets.

**Prompt:** A Dockerfile contains a Node `FROM`, `npm ci`, an HTTPS binary `ADD`, and an external image `COPY --from`. CI uses `docker buildx` and pushes to a registry.

Build this table:

| Phase | Process | Source | Destination | Control | Evidence |
|---|---|---|---|---|---|
| CI checkout | Git client | Git repo | Runner source dir | Full commit, host auth | Commit + job log |
| Builder resolve | BuildKit | Base registry | Base layers | Digest + registry trust | Digest |
| `RUN npm ci` | npm in build stage | Internal npm proxy | `node_modules` | Lockfile/integrity | Package inventory |
| `ADD URL` | Builder resolver | Vendor URL | Build filesystem | SHA-256/publisher trust | Checksum record |
| `COPY --from` | Builder resolver | External image | Runtime executable | Image digest/signature | Provenance |
| Publish | CI/publisher | Final image | Registry | Push role + signing | Final digest |

**Tasks:**

1. Fill in hostnames/ports, owners, and credential scopes.
2. Identify where `RUN --network=none` can be applied.
3. Identify traffic outside `RUN` scope.
4. Name at least two dependencies that must be pinned.
5. Propose one egress enforcement point outside the Dockerfile.
6. Draft a review checklist for adding a new package.

**Guidance:** `RUN --network=none` cannot replace builder resolver firewalls; use mirrors for registries/URLs, pin inputs, and run offline builds for artifact-only steps.

## 36. Lab B — Proving a Build Step Needs No Network

Use a simulated context holding a harmless `input.txt` file and this Dockerfile:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS lab
WORKDIR /work

COPY input.txt ./
RUN --network=none \
    test -s input.txt && cp input.txt verified.txt
```

### Lab Execution

1. Create a non-sensitive `input.txt`.
2. Build on an authorized machine, pre-pulling the base image if **zero overall traffic** is required.
3. Verify `RUN --network=none` completes without downloading dependencies.
4. Observe builder/runner traffic to distinguish `FROM` pulls from `RUN` steps.
5. Record logs, digests, and results rather than just a "build successful" screenshot.

**Conclusion:** The `RUN` step needs no network when inputs are present. However, if the builder must pull `alpine` for `FROM`, network traffic still occurs even though `RUN` is completely offline.

## 37. Lab C — Designing an Offline Wheelhouse and Reviewing pip Sources

**Input:** `requirements.lock` pinning all versions/hashes and a `wheelhouse/` created by CI from an internal PyPI proxy.

**Requirements:**

1. CI fetches packages from the approved mirror without arbitrary public fallback.
2. Verify hashes and scan packages.
3. Store wheelhouse artifact/digest with ACLs.
4. Dockerfile installs using `--no-index --find-links --require-hashes`.
5. Enable `RUN --network=none` during offline installation.
6. Verify the final image runs under a non-root UID.
7. Scan the final digest and record provenance.

**Troubleshooting:** If pip reports "No matching distribution found," check wheel availability, Python ABI/platform, and lockfile before relaxing networking. If a package has an install hook needing a download, add that extra artifact to the inventory/preparation phase.

## 38. Lab D — Triaging Package Download Incidents by Layer

The team receives four failure outputs:

```text
1. DNS lookup failure for approved mirror
2. TLS unknown CA from build process
3. Repository signature verification failed
4. SHA-256 mismatch for vendor binary
```

**Expected answer table:**

| Failure | What must be verified? | What NOT to do? |
|---|---|---|
| DNS | Runner DNS, proxy, hostname allowlist | Switch to arbitrary host |
| TLS | Chain, process CA trust, inspection proxy | `curl -k`, disable strict SSL |
| Repo signature | Key fingerprint, rotation, clock, metadata | Enable unsigned/`trusted=yes` |
| Hash mismatch | Expected/observed, publisher, mirror cache | Auto-accept new hash |

The lab passes when learners pinpoint the **exact control layer** and propose fixes that preserve verification.

## 39. Lab E — Testing a Dependency Change Against Policy

A developer proposes adding a new library fetched from `https://packages.example.invalid`:

**Evaluation template:**

```text
CHANGE-ID:
Workload / builder / source commit:
Dependency package/artifact:
Business justification:
Owner:
Registry/URL + protocol:
Required CI job/stage:
Approved origin and publisher identity:
Version and immutable hash/commit:
Signature/trust root:
Network allowlist rule required:
Build token scopes:
Install/build scripts:
Cache isolation:
SBOM/CVE/license status:
Functional test:
Exception expiry and reviewer:
Rollback artifact digest:
```

Analyze missing `owner`, missing hash, or requesting full Internet access: insufficient evidence to approve a production build. Require complete inputs and prefer mirrors/CI prefetch.

## 40. Quick Decision Flowchart When a Build Needs Networking

```mermaid
flowchart TD
    START["A build step wants network access"]
    NEED{"Is fetching truly needed in this step?"}
    LOCAL["Use bundle/vendor/local inputs<br/>RUN --network=none"]
    ORIGIN{"Is the source in approved inventory?"}
    REVIEW["Open dependency/source review"]
    MIRROR{"Is an approved mirror/proxy available?"}
    FETCH["Fetch via controlled egress"]
    VERIFY{"Checksum/signature/trust PASS?"}
    STOP["Fail closed + investigate"]
    BUILD["Build/test from verified inputs"]
    QA["SBOM + scan + final digest provenance"]
    START --> NEED
    NEED -->|"No"| LOCAL --> BUILD
    NEED -->|"Yes"| ORIGIN
    ORIGIN -->|"No"| REVIEW --> MIRROR
    ORIGIN -->|"Yes"| MIRROR
    MIRROR -->|"Yes"| FETCH
    MIRROR -->|"No"| REVIEW
    FETCH --> VERIFY
    VERIFY -->|"No"| STOP
    VERIFY -->|"Yes"| BUILD --> QA
```

The workflow can add signed repo verification, package-namespace routing, or security exceptions per ecosystem. Never let the "no mirror" branch turn into "skip all verification."

## 41. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Enabling `RUN --network=none` makes Docker build completely offline." | Constrains only that `RUN` step; `FROM`, remote `ADD`, context/cache can still use networking separately. |
| "Kubernetes NetworkPolicy protects every CI build." | Protects only workload/Pod traffic managed by the CNI within policy scope, not external builders. |
| "Allowing the official domain is enough." | Domains host many packages and mutable refs; verify package identity/hashes/signatures. |
| "HTTPS proves a package publisher is clean." | TLS protects transport, not code safety or version correctness. |
| "An internal mirror automatically makes every dependency trustworthy." | Mirrors require trust roots, checksums, ACLs, immutability, and scanning. |
| "`--network=host` stabilizes builds so enable it by default." | Host networking expands privileges and requires entitlement/review. |
| "No network requests observed means no external dependencies." | Caches and prefetch steps may have already provided dependencies. |
| "An npm lockfile stops all other network access." | Install scripts can fetch extra data, and registry mapping still needs control. |
| "pip's private index always takes priority over an extra public index." | Resolvers rank candidates by rules; dependency confusion remains a risk. |
| "Go `GOSUMDB=off` only speeds things up." | It disables an important verification mechanism for those modules. |
| "A fast cache is a trusted cache." | Caches need verified provenance, origins, and scopes. |
| "Disabling signature verification is a safe outage workaround." | Breaks the trust root; fix the mirror/key/clock properly instead. |
| "A rootless builder cannot leak secrets." | Isolation limits privileges, yet the job can still read secrets granted to it. |
| "An image signature guarantees no bad artifacts were downloaded at build time." | Signatures/provenance require publisher policies and input checks; signed images can still contain malicious dependencies. |
| "Pinning a digest means no rebuilds are needed." | Digests lock content; they do not automatically pull in new patches. |

## 42. Checklist for Securing Docker Build Networking and Dependencies

### Inputs and Sources

- [ ] Inventory all `FROM`, external `COPY --from`, remote `ADD`, and Git contexts.
- [ ] Package versions, image digests, Git commits, and vendor hashes are pinned per policy.
- [ ] Every source has a clear owner, publisher, and trust root.
- [ ] No mutable `latest`, branches, or arbitrary tags in protected releases.
- [ ] No packages/indexes/repositories outside the allowlist.
- [ ] Transitive dependencies and install/build scripts reviewed.
- [ ] Never alter hashes/keys just to make CI pass.

### Networking, Builder, and CI

- [ ] Egress policies enforced at the right layers: runner, `buildkitd`, `RUN`, proxy, and registry.
- [ ] `RUN --network=none` applied to offline compile/test/install steps where suitable.
- [ ] `RUN --network=host` and `security.insecure` not granted broadly.
- [ ] Untrusted PRs never use protected release credentials.
- [ ] Runners, caches, and remote cache imports separated by trust tier.
- [ ] Metadata/management endpoints unreachable unless explicitly required.
- [ ] Network allowlists have owners, expiry/review, and audits.
- [ ] DNS, proxies, and CA/trust stores configured properly without TLS bypass.

### Secrets and Package Managers

- [ ] APT/RPM/APK repository signature checks never disabled.
- [ ] npm registry scopes, pip index routing, and Go module proxies/checksums reviewed.
- [ ] Secrets supplied via scoped mounts/CI, not image layers/logs.
- [ ] Build credentials have minimal lifetimes and permissions.
- [ ] Package caches have provenance and proper write permissions.
- [ ] Install scripts do not download arbitrary unapproved URLs.
- [ ] Offline bundles scanned, verified, and governed by retention/rollback.

### Artifacts and Operations

- [ ] SBOM/vulnerability scans for the **final image digest** stored.
- [ ] Provenance records source commit, builder identity, and key input digests.
- [ ] Registry push/pull/signing roles clearly separated.
- [ ] Runtime images carry no unneeded build tools/credentials.
- [ ] Kubernetes Pod security, secrets, RBAC/IAM, and network policies verified separately.
- [ ] Egress/audit logs sufficient to correlate requests back to CI jobs.
- [ ] Hash/signature/network anomalies block publishing and trigger investigation.
- [ ] Workflows exist to update dependency/base digests and rebuild for CVEs.
- [ ] Digest-based rollback rehearsed for upstream/mirror compromise.

## 43. Build Audit Template

```text
BUILD-EVIDENCE-ID:
SERVICE_NAME / workload:
Source repository + commit:
CI job/run ID + time:
Builder type/version/runner identity:
Trust tier: PR / internal / protected release
Dockerfile path + effective frontend:
Base image digests:
Remote ADD / external COPY --from sources:
Package repositories/indexes:
Internal mirror/proxy identity:
Allowed egress destinations and ports:
Observed DNS/proxy/registry access logs:
Lockfile/package versions + hashes:
Signature/trust-key verification:
Git commit/SSH host verification:
Build cache sources and trust:
Build secrets scope and retention:
Phases with RUN --network=none:
Exceptions (reason, approver, expiry):
Final image digest:
SBOM + vulnerability scan result:
Functional/security tests:
Provenance/signature verification:
Deployment digest and rollback:
Result: PASS / INVESTIGATE / BLOCKED
```

Store results under policy-defined ACLs and retention. Never place API tokens, private SSH keys, proxy passwords, application secrets, or customer data in the report.

## 44. Key Terms

- **Build egress:** outbound network traffic leaving runners/builders and build steps.
- **BuildKit daemon:** component executing the build graph, resolvers, caches, and Dockerfile operations.
- **Build stage:** a Dockerfile phase starting with `FROM` and its build instructions.
- **`RUN --network=none`:** restricts networking for a single RUN command; loopback may still exist inside the isolated namespace.
- **`network.host` entitlement:** permission required for BuildKit host network mode in supported setups.
- **Remote context:** source/context received by the builder via URL/Git rather than a local directory.
- **Artifact proxy/mirror:** managed intermediary storing, controlling, and serving dependencies.
- **Dependency confusion:** resolver selects a package from the wrong source due to matching names/namespaces.
- **Typosquatting:** package with a deceptive lookalike name to trick users.
- **Trusted repository:** repository with defined owner, keys, ACLs, and verification policies.
- **Lockfile:** manifest pinning exact versions/dependency metadata per ecosystem.
- **Integrity hash:** digest used to confirm exact approved bytes.
- **Signature verification:** verifying data against a signing identity and trust root.
- **Provenance/attestation:** verifiable evidence of an artifact's origins and build process.
- **SBOM:** inventory of components in an image/artifact per scanner capabilities.
- **Immutable digest:** content-addressed reference, unlike mutable tags.
- **Hermetic build:** build aiming to rely strictly on declared/locked inputs with no implicit external data.
- **Offline build phase:** a step/stage requiring no network connectivity.
- **TOCTOU:** data changing between time of check and time of use.
- **Cache poisoning:** intentionally tampering with outputs/cache so builds reuse wrong contents.
- **Trust tier:** distinct trust levels separating PRs, development, and protected releases.
- **Fail closed:** halting execution when verification/policy checks fail.
- **Least privilege:** granting only minimal networking, files, identities, and credentials.
- **Defense in depth:** multiple independent layers limiting the impact of a single failure.

## 45. References for Verifying Tool Versions

When implementing in production, consult documentation for your **exact frontend/engine/package manager versions**:

- Dockerfile reference — `RUN --network`, `COPY`, `ADD`, secret/cache mounts: https://docs.docker.com/reference/dockerfile/
- Docker Build secrets: https://docs.docker.com/build/building/secrets/
- Docker build contexts and remote contexts: https://docs.docker.com/build/concepts/context/
- Docker Buildx build options/entitlements: https://docs.docker.com/reference/cli/docker/buildx/build/
- pip installation/index/no-index: https://pip.pypa.io/en/stable/cli/pip_install/
- pip hash checking: https://pip.pypa.io/en/stable/topics/secure-installs/
- Go module authentication: https://go.dev/ref/mod#authenticating
- npm `ci`: https://docs.npmjs.com/cli/commands/npm-ci

These links serve as technical configuration references; selecting versions/toolchains, network policies, and providers must be approved by your organization. `example.invalid` URLs in examples **intentionally do not point to real services**.

## 46. Summary: Controlling Network Paths and Controlling Downloads Go Hand in Hand

A secure Docker build cannot be judged solely by a green CI status or a small final image. You must demonstrate **where the builder can reach**, **what content travels along those paths**, and **how the final artifact was verified**.

Seven principles to remember:

1. **Map every source:** `FROM`, remote `ADD`, external `COPY --from`, Git contexts, package managers, remote caches, and publishing.
2. **Place controls at the right layer:** `RUN --network=none` constrains `RUN`, yet does not replace runner/`buildkitd` firewalls, proxies, or registry policies.
3. **Restrict networking by function:** fetch in approved phases; compile/test offline when local inputs suffice; never enable host/insecure entitlements by default.
4. **Trust the right origin and exact bytes:** package repository signatures, exact versions/lockfiles, checksums, full commits, image digests, and publisher provenance.
5. **Isolate runners, secrets, and caches:** protected builds use short-lived credentials; untrusted inputs never share release privileges.
6. **Keep evidence and recovery paths:** retain egress logs, artifact inventories, SBOM/scans, final image digests, and rollback plans.
7. **Fail safely:** network denials, TLS/key/signature mismatches, or checksum differences must trigger layer-appropriate diagnosis—never relax permissions or disable verification to proceed.

**Core message:** Secure builds do not mean "never use the Internet"—they mean **using the network only in the right steps, to the right sources, fetching the right approved artifacts, and proving it with audit data**. Combined with minimal image design, trusted registries, Kubernetes least privilege, and runtime monitoring, DevSecOps teams cut both supply-chain risk and blast radius if a dependency or builder is compromised.
