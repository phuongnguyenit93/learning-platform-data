# Rebuilding Images When Base Platforms or Dependencies Require Patching

## 1. The problem: a previously built image does not stay safe forever

A Docker image can pass unit tests and security scans at release time, yet weeks later new vulnerabilities emerge in the **base image, OS packages, language libraries, runtime tools, or a transitive dependency**. Even if the application's source code has not changed, the released image can still contain components that must be updated.

For example, a Python application runs on an image built from `python:3.13-slim-bookworm`. A security patch is released by the Debian distributor or the Python project. **Restarting the running container** does not replace the filesystem or binaries coming from the old image. If you rebuild while BuildKit still uses layer caches or the Dockerfile pins an old base digest, the new artifact may **still lack the patch**.

The goal of this lesson is understanding and executing the lifecycle:

**Detect → identify affected components → select patch → rebuild image → verify artifact → publish new digest → replace running containers → monitor/roll back.**

This lesson belongs to the **Supply Chain Security** chapter of module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, focusing on Docker Engine, images/containers, Dockerfiles, BuildKit, Compose, networks/volumes, resource limits, and operations during security updates.

After this lesson, you will be able to:

1. Explain why immutable images must be **rebuilt/republished** when platforms or libraries need patching, rather than just restarting containers.
2. Classify vulnerabilities across **base images, OS packages, language dependencies, build tools, and application code**.
3. Understand differences among **mutable tags**, **immutable digests**, local image IDs, multi-platform manifests, and running containers.
4. Understand why `docker pull`, `docker compose pull`, `docker compose build`, and `docker compose up` address **different stages**.
5. Use `--pull`, `--no-cache`, and intentional cache invalidation rather than treating a successful build as proof the patch is present.
6. Update lockfiles/dependencies and use SBOMs, vulnerability scanning, severity policies, and vendor advisories to verify patches.
7. Design CI/CD with image digests, testing, scanning, appropriate provenance/signatures, promotion, and rollback capability.
8. Rebuild and run a Python + Compose lab app, verifying the deployed image ID without using production images.
9. Distinguish **urgent patching** from **assessing exploitability and compatibility**, avoiding reckless version bumps.
10. Troubleshoot stale build caches, unchanged registry tags, unchanged lockfiles, un-recreated containers, or scanners still reporting CVEs.

## 2. Which layers must a patch pass through?

### 2.1 Multi-layered image supply chain

A container contains more than application code. It can include:

- Base OS/distribution, underlying libraries, and CA certificates.
- Runtimes or compilers such as Node.js, Python, Java, .NET, Go.
- Additional OS packages installed via `apt`, `apk`, or another package manager.
- Direct libraries in `package.json`, `requirements.txt`, `pom.xml`, `go.mod`.
- Transitive dependencies pulled in by direct libraries.
- Binaries manually fetched from the Internet in `RUN curl ...`, build tools, and plugins.
- Artifacts copied from other build stages.
- Application configurations and executables.

```mermaid
flowchart TB
    SOURCE["Source + dependency manifests + lockfiles"] --> BUILD["BuildKit / Dockerfile"]
    BASE["Base image / OS packages / language runtime"] --> BUILD
    TOOL["Build tools and third-party artifacts"] --> BUILD
    BUILD --> IMAGE["New image: layers + config + manifest"]
    IMAGE --> SBOM["SBOM + vulnerability scan"]
    IMAGE --> REG["Registry: release tag and digest"]
    REG --> DEPLOY["Compose/Engine deploy and recreate container"]
    DEPLOY --> VERIFY["Verify runtime, metrics, logs, and inventory"]
```

If a distribution-provided OpenSSL library is patched, your Python source **may need no edits**, yet the image containing that library must still be rebuilt with the patched package. Conversely, if the flaw lives inside an application package pinned by a lockfile, updating only the base image will **not fix** that package.

### 2.2 Matrix of vulnerability sources

| Affected location | Example cause | Action to consider | How to verify |
| --- | --- | --- | --- |
| **Base image** | Runtime or base OS has an advisory | Select patched base tag/digest and rebuild | Base digest, image scan, OS/runtime versions |
| **Added OS package** | `apt-get install` pulled an old package or cached layer | Refresh package sources, rebuild install step | Package inventory + distro security advisory |
| **Direct library** | Package pinned at an affected version | Update manifest + lockfile, test | Dependency tree, package versions, scanner |
| **Transitive dependency** | Sub-package affected | Update parent/apply override appropriately and regenerate lock | Lockfile + transitive dependency scan |
| **Build tool** | Compiler, plugin, or downloader has a CVE | Update tool/build image and review artifacts | Tool version, build trace, provenance |
| **Application code** | Bug in business logic | Fix source, add regression tests | Tests, code review, security tests |
| **Manually downloaded artifact** | Binary fetched from a mutable URL | Verify checksum/signature, choose patched artifact | Verified release digest/signature |
| **Platform-specific layer** | CVE affects `amd64` or `arm64` specifically | Rebuild and scan each published architecture | Per-platform manifest/image/SBOM |

**No single Docker command automatically patches every layer.** You must locate the exact *affected component* and the *actual version inside the deployed artifact*.

## 3. Four objects never to equate: source, image, tag, and container

### 3.1 Source code unchanged, yet the image may need to change

A Git commit describes only source and manifests. With a Dockerfile like:

```dockerfile
FROM python:3.13-slim-bookworm
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

image contents also depend on **which digest `python:3.13-slim-bookworm` points to** at build time and builder/cache behavior. If the upstream base updates, the same Dockerfile can yield different images at different times.

Conversely, if BuildKit skips fetching the newer base or the Dockerfile pins an old digest, source stays unchanged and the image stays old. Hence **a successful build run does not guarantee the new patch arrived**.

### 3.2 A tag is a reference name; a digest is a content identifier

Example:

```text
example/app:1.2.3
example/app:security-2026-11
example/app@sha256:<verified-digest>
```

- A **tag** is a human-readable name referencing an image; in principle, registry tags can be updated to another manifest unless the registry enforces immutable tags.
- A **digest** identifies an object's content in the OCI/Docker registry model. The digest changes whenever the corresponding artifact content changes.
- **Image ID** displayed by local Docker Engine is typically the image config digest, **never assumed equal to the registry manifest digest**.
- For multi-platform images, an **index/manifest list digest** can reference different **platform-specific manifest digests**.

Do not use timestamps, `latest` tags, or release names as the sole proof of patching. Record the exact **digest of the scanned, tested, and approved artifact**.

### 3.3 Why digest pinning is both beneficial and creates responsibility

Pinning:

```dockerfile
# Syntax example; replace placeholder digest with an actual verified digest.
FROM python:3.13-slim-bookworm@sha256:<verified-digest>
```

prevents a drifting tag from silently altering builds. Yet **a pinned digest does not move automatically when vendors release new patches**. To receive patches, you must actively verify the new digest, update the Dockerfile, review, build, and test.

This is not a contradiction: **reproducibility** and **patch freshness** are two goals that must be managed together. Controlled builds mean updating intentionally, not letting every build grab whatever is newest regardless of compatibility.

### 3.4 Running containers stay bound to the image ID at creation time

```mermaid
flowchart LR
    OLD["Image digest A"] --> C1["Current container"]
    PATCH["Rebuild image → digest B"] --> REG["Registry/local image store"]
    REG --> RECREATE["Recreate / rollout container"]
    RECREATE --> C2["New container running digest B"]
    OLD -.->|"Restarting old container does not swap image"| C1
```

If you tag a new image `example/app:patched` without replacing the running container, the process continues using the old image's filesystem. **Build, push, and deploy are three separate operations.**

## 4. When must an image be rebuilt?

### 4.1 Triggering events

- New advisory/CVE for the base OS, runtime, or a package inside the image.
- Image scanner detects an affected dependency in a running artifact.
- Upstream base image releases a security patch confirmed by the distributor.
- Older language runtime reaches end of security support.
- Lockfile contains a package with an appropriate fixed version available.
- CA certificate bundles, trust stores, or TLS policies require updating.
- Toolchain/builder receives a patch affecting artifact trust.
- A component must be rebuilt due to periodic policy, even with unchanged app source.
- Incident response requires rotating exposed credentials and **verifying no credentials are baked into the image**.
- A specific base distribution or architecture is no longer maintained.

**Do not turn every patch release into an uncontrolled major-version upgrade.** Evaluate impact, exploitability, patch availability, compatibility, and recovery plans.

### 4.2 Must every CVE halt production immediately?

Not all CVEs carry equal risk. Combine:

1. **Is the affected component actually present in the image or runtime?**
2. **Does the installed version fall within the affected range?**
3. **Has the vendor/distribution released a fix or backport?**
4. **Does the application actually use the vulnerable code path?**
5. **Is the service exposed to the Internet or low-trust network zones?**
6. **Is there real-world exploit evidence or active exploitation alerts?**
7. **Are reliable temporary mitigations available before deploying the patch?**
8. **Does the patch introduce API/ABI/schema/protocol changes?**

CVSS and CVE counts help prioritize, yet **they are not the sole criterion**. Exploitability intelligence, business impact, exposure, and official advisories can elevate a lower-severity CVE to high priority.

### 4.3 When no patch exists yet

If no fixed version is available:

- Verify the exact affected package/path and vendor advisory.
- Check whether features can be disabled or privileges/network exposure narrowed.
- Consider switching to a still-supported package/base distribution if feasible.
- Restrict traffic, process/container privileges, egress, and sensitive data access.
- Increase monitoring/alerting for exploitation signs.
- Create an exception with owner, expiration date, and review conditions.
- Track advisories to rebuild immediately once an appropriate fix arrives.

**Never randomly delete packages or force major-version bumps in production just to clean up scanner reports.**

## 5. Classify the exact patch source before rebuilding

### 5.1 Base images and OS packages

A base like `python:3.13-slim-bookworm` includes distro packages and the Python runtime. There are two update paths:

- **Base image refresh:** an upstream official/trusted image tag was rebuilt with OS/runtime patches.
- **OS package install/update in Dockerfile:** the application's `apt-get` or `apk` layer may need to re-run to pull newer packages.

If the Dockerfile uses a digest-pinned base image, even when the upstream tag has a patch, `--pull` will not automatically swap the pinned digest. You must choose a new verified digest.

**Warning:** the displayed upstream version may still look “old” because the distribution **backported the patch** without bumping the upstream version number in the way scanners expect. Cross-check distro security advisories/changelogs rather than assuming every version lower than upstream is vulnerable.

### 5.2 Language dependencies and lockfiles

For Node.js apps:

```text
package.json
package-lock.json
```

For Python, this may be `requirements.txt` with versions/hashes, a package-manager lockfile, or corresponding project files. For Java, dependency graphs/build tools and locking or BOMs; for Go, `go.mod`/`go.sum`.

An image rebuilt from the **same lockfile still installs the old version**, even when the upstream package has a patched release. Update **manifest/lockfile** under control, then run compatibility tests.

### 5.3 Transitive dependencies

A CVE can sit in a package **absent directly** from `package.json`, pulled in by another library. Avoid hand-editing lockfiles to swap a transitive version when your package manager manages the dependency graph; use the resolver, overrides/dependency constraints where appropriate, and review all changes.

A single dependency update can shift many transitive packages. Always run regression tests rather than assuming `npm ci` succeeding is enough.

### 5.4 Build dependencies differ from runtime dependencies

A compiler, bundler, or test framework can have a CVE yet **be absent from the runtime image**, especially with multi-stage builds. Its risk can still affect the **build pipeline** or produced artifacts (build output tampering), yet it is not equivalent to runtime risk in an Internet-facing library.

SBOMs/scanners must reflect the **exact stage/image under assessment**, never confusing “builder dependency has a CVE” with “runtime container has a CVE”. Maintain separate controls for builder trust at the same time.

## 6. Mutable tags, digest pinning, and update cadence

### 6.1 Tags can change, yet containers do not follow automatically

```bash
# Queries/pulls the image; does not recreate the running app container.
docker pull python:3.13-slim-bookworm
```

After this command, the local image store may hold a new version of the base tag. **Old containers do not upgrade automatically.** Application images built on top of the old base do not change automatically either. You must **rebuild the app image**, then recreate containers using the new image.

### 6.2 Registry source of truth: tag and digest

When using Buildx:

```bash
docker buildx imagetools inspect python:3.13-slim-bookworm
```

This command reveals manifest/index info in the registry per access rights, driver, and Internet connectivity. In multi-platform setups, carefully read manifest digests and platform descriptors.

Do not compare a **local image ID** against a **manifest list digest** and conclude they differ because of tampering. Always compare matching object/digest levels.

### 6.3 Controlled base updates

A sound workflow:

1. Identify the base image and digest currently used in production images.
2. Locate candidate patched versions/digests from trusted advisories/image sources.
3. Verify support lifecycle, distribution, architecture, and compatibility.
4. Update `FROM ...@sha256:...` if the project pins digests, or follow tag/rebuild policy if using tags.
5. Rebuild, check SBOM, and run security scans.
6. Run integration/performance tests before promoting.
7. Deploy the **approved artifact digest**, not a tag that could shift mid-pipeline.
8. Monitor drift, save release records, and continue the update cycle.

**Pinning must never become an excuse to delay patches**; run bots or workflows that proactively propose new digests with review.

## 7. BuildKit cache: faster builds, yet can mask missing updates

### 7.1 What does the build cache do?

BuildKit analyzes dependencies across steps, sources, build parameters, and layers. When a step has matching inputs and cache keys, the builder can **reuse the old result** instead of re-executing it.

This is great for speed, yet for instructions pulling external content such as:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl \
 && rm -rf /var/lib/apt/lists/*
```

a `RUN` step can hit the cache if cache inputs remain unchanged. **Having `apt-get update` in the Dockerfile does not guarantee it runs on every build.** If that step is reused, previously installed packages can remain outdated versions.

### 7.2 Flags with different roles

| Flag/command | Effect | What it does not guarantee |
| --- | --- | --- |
| `docker buildx build --pull ...` | Asks builder to check for newer base image when using tags | Does not update pinned digests, lockfiles, or all cached `RUN` steps in every case |
| `docker buildx build --no-cache ...` | Disables cache for Dockerfile build steps | Does not automatically update pinned dependency versions or old digests |
| `docker buildx build --pull --no-cache ...` | Fresh base resolution and re-executes steps per config | Does not fix CVEs if upstream lacks a fixed version |
| `docker compose build --pull ...` | Requests pulling base for built services in supporting Compose contexts | Does not deploy new containers |
| `docker compose build --no-cache ...` | Rebuilds selected service without layer cache | Does not automatically alter lockfiles/`FROM` digests |
| `docker compose up -d ...` | Applies model/runtime and can recreate containers | Not a CVE-scanning or patch-selection command |
| `docker compose pull` | Fetches service images from registry per config | Does not automatically rebuild `build:` services from newer bases |

Avoid adding `--no-cache` to every routine build without weighing build duration and registry load. Use **controlled caching** for normal builds; when suspecting cached OS/package layers block updates, run an intentional clean rebuild and compare results.

### 7.3 Beware of external dependencies

With `RUN curl https://example.invalid/tool/latest -o tool`, results depend on remote content at execution time. Caching can hold an old file; `--no-cache` can pull a new file that **has never been verified**.

Better approach:

- Select a specific artifact version.
- Verify hashes/signatures from a trusted channel.
- Use HTTPS and trusted registries/repositories.
- Record source digest/version in release metadata.
- Restrict egress and build secrets.
- Re-evaluate if the upstream artifact changes.

**Freshness does not replace trust.**

### 7.4 Secret mounts and caching

BuildKit secret mounts supply temporary secrets; **secret contents must not be treated as inputs that automatically alter cache keys**. If a build step depends on remote content accessed via credentials, rotating the credential does not automatically alter downloaded artifacts or ensure the step re-runs.

Never put secrets into `ARG` just to force cache invalidation. When forcing a rebuild of a step depending on remote sources, use controlled non-sensitive cache invalidation options and inspect the resulting artifact.

## 8. Updating packages in Dockerfiles and source lockfiles

### 8.1 Disciplined OS package installation

Debian-based pattern:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
```

Good practices:

- Combine `apt-get update` and `apt-get install` in **one `RUN`** to avoid using a stale package index from an earlier layer.
- Never install extra system tools unless needed by the application.
- Select a still-supported distribution/repository.
- In emergencies, rebuild with refreshed base and package lists.
- Check distro advisories for fixed versions, especially security backports.
- Verify runtime does not run as root unnecessarily.

Running `apt-get upgrade` in a Dockerfile **is not the sole long-term patching strategy**: it can introduce unpredictable build changes without snapshots/pinning and does not replace controlled base/runtime updates. Depending on policy, select maintained rebuilt bases or explicit, targeted package updates.

### 8.2 Node.js: update lockfile then build with `npm ci`

Example Node.js application Dockerfile illustrating the **production dependency install stage**:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm-slim AS prod-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

FROM node:24-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production
COPY --from=prod-deps /app/node_modules ./node_modules
COPY --chown=node:node package.json ./package.json
COPY --chown=node:node src ./src
USER node
CMD ["node", "src/server.js"]
```

This is a template: source must provide valid `package.json`, `package-lock.json`, and `src/server.js`. It is not the main lab app.

**Workflow when an npm dependency has a CVE**:

1. Verify the affected package and fixed version from advisories, package tree/SBOM.
2. Update manifest and lockfile via the package manager and review the diff.
3. Run `npm ci` to confirm the lockfile installs cleanly and consistently.
4. Run tests/typechecks/builds.
5. Rebuild the image with approved artifacts and base.
6. Scan the new image and verify the actual package version.
7. Deploy the exact tested image digest.

`npm ci` **does not automatically pick a newer patched version** if the lockfile still pins the old one. `npm audit` provides signals, yet results must be cross-checked against advisories and product context; never run unreviewed `npm audit fix --force` just to reduce CVE counts.

### 8.3 Python, Go, and Java share similar requirements

- **Python:** update dependency constraints/lockfiles; optionally use hashed requirements (`pip install --require-hashes ...` when all deps have valid hashes), rebuild wheels/venvs, then scan the image.
- **Go:** update `go.mod`/`go.sum` via module tooling, check transitive module versions, recompile binaries with a patched toolchain; static binaries can retain compiled-in vulnerable libraries.
- **Java:** update dependency versions/BOMs/build plugins and JDK/JRE images; test compatibility and rebuild JARs/native images. Updating only the JRE will not patch a vulnerable library inside an application JAR.
- **.NET:** update NuGet dependencies/locks and .NET runtime/SDK images; rebuild/test/rescan.

**Common thread:** reviewed source/lockfile updates and artifacts actually installed/compiled from the patched versions.

### 8.4 Preventing “dependency drift” between build and deploy

Differences can emerge between:

- Manifests declared in the repository.
- Committed lockfiles.
- Actual packages inside the image.
- SBOMs generated by scanners.
- Libraries dynamically loaded at runtime (if the app does so).

Never treat a `package.json` that “looks right” as sufficient. Verify the **built artifact**. Containers that download code/packages at startup should also be controlled; otherwise, the image digest no longer fully describes the components running.

## 9. Security rebuilds differ from “just clicking rebuild”

### 9.1 Defining the required outcome

A valid **security rebuild** requires evidence that:

- The **old image/digest** and affected component/version are known.
- A base/package/dependency version with an accepted patch or mitigation was chosen.
- The new image was built by a trusted builder/runner from tested source.
- The new artifact has a package inventory used for CVE checks.
- The patch is proven in the **exact component**: version, distro fix status, package metadata, or advisory.
- CI tests, policy gates, scans, and compatibility checks pass.
- Release records bind the approved image digest.
- Containers were recreated/rolled out with the new artifact.
- Runtime inventory proves no instances required to upgrade remain on the old image.
- Rollback/fix-forward plans and monitoring exist.

**If any step is missing, “build success” is only an intermediate state.**

### 9.2 Rebuilds are needed even when code does not change

For base tags that received patches, sometimes changing the base digest and rebuilding suffices. For images with OS packages installed from repositories, the build must re-execute install steps when versions lagged. For application dependencies, lockfiles must be edited.

The new image digest may change even though Git code did not. That is why you must track both **source revision** and **dependency/base provenance**, rather than relying solely on commit hashes.

### 9.3 When the new image produces the exact same digest

Do not assume every rebuild yields a different digest. If all inputs match and builds are reproducible, two builds can yield identical content/digests.

That **can be valid** when nothing changed. However, if the goal was patching a CVE and the image digest stayed identical, check:

- Has the upstream base/package released a patch yet?
- Does the Dockerfile pin an old digest?
- Did the lockfile change?
- Did the builder reuse a stale cache?
- Does the affected package actually exist in the artifact?
- Is the build targeting the right platform?
- Is the scanner reporting a distro-backported CVE or false positive?

Never try to force a digest change by injecting timestamps if the artifact did not actually receive a patch. **Changing an identifier is not a patch.**

## 10. CVE scans, SBOMs, provenance, and signatures: each proves something different

### 10.1 Image scanning is decision input, not absolute truth

Vulnerability scanners compare image packages against advisory feeds. A report can:

- Pinpoint genuinely affected packages.
- Miss atypically packaged software or static binaries.
- Misreport CVEs when distros backported patches.
- Lag behind vendor advisories.
- Flag a dependency off any reachable runtime path.
- Miss logic flaws or malicious dependencies without CVEs.

Therefore, pair scans with **vendor advisories, SBOM inventories, and risk assessments**. When scanners disagree, never turn off scanning; investigate package identity, version normalization, and source feeds.

### 10.2 SBOM answers “which components exist?”

A **Software Bill of Materials (SBOM)** is an inventory of components/dependencies and recorded relationships in an artifact.

It helps:

- Identify which images contain an affected package when a new CVE breaks.
- Compare components **before/after a rebuild**.
- Support audits and vulnerability management.
- Feed inputs to scanners/VEX or compatibility tools.

An SBOM **does not by itself prove** an artifact is safe or built from trusted sources. SBOM quality depends on collection methods; dynamic libraries or custom binaries may need separate investigation.

### 10.3 Provenance answers “from what was the artifact built?”

Build provenance/attestations can record:

- Builder identity and declared build method.
- Source reference/commit.
- Build parameters and dependency inputs per supported mode.
- Linkage between the artifact and its creation process.

**Security note:** never put secrets into `ARG`/parameters assuming attestations will redact them automatically. Provenance is **origin evidence**, not a secret filter.

### 10.4 Signatures and artifact verification policies

Signing images/digests confirms an artifact was attested by a policy-trusted identity/key. Yet signatures do not mean CVE-free: **a vulnerable image can still be validly signed**.

Deployment gates may require:

1. Permitted registry and repository.
2. Digest matching the approved artifact.
3. Valid signer identity/signature.
4. Provenance matching a trusted pipeline.
5. Scan/SBOM/exception status satisfying policy at deploy time.
6. Passing application tests.

Specific tooling (cosign, notation, or equivalents) must be configured per environment and policy; do not assume Docker Compose automatically verifies signatures before `up`.

### 10.5 Buildx SBOM/provenance reference

With builders/registries supporting attestations and proper permissions, **conceptual** example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --sbom=true \
  --provenance=true \
  -t registry.example.invalid/team/app:patched-release \
  --push \
  .
```

This command **is not a lab to run verbatim**: the registry domain is a placeholder, requiring login, a multi-platform builder, and valid source code. Image stores/build drivers differ in storing/displaying attestations; verify the pushed artifact in the registry actually holds the expected metadata.

**Never pair an SBOM from an arbitrary source with the digest of a different image and call it evidence.**

## 11. Rebuilding and scanning per CPU architecture

### 11.1 Multi-platform manifests are not a single binary

When releasing images supporting:

```text
linux/amd64
linux/arm64
```

a registry can store an index/manifest list pointing to **two platform-specific images**. A patch on amd64 does not prove arm64 also has fixed packages.

Buildx example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.invalid/team/app:release-patched \
  --push .
```

This is a template for a properly configured pipeline, **not executed in the lab**.

### 11.2 Checkpoints

- Each platform has its own base digest and potentially different package versions.
- Are distro/runtime patches published for every supported architecture?
- Do custom-compiled binaries target the right `GOARCH`/architecture and toolchain?
- Are per-architecture downloaded dependencies checksum/signature-verified?
- Did scanners/SBOMs evaluate each platform's artifact rather than only an abstract manifest?
- Did CI run smoke tests on real target architectures or under emulation limits?

A scanner marking an image index clean without inspecting platform-specific layers thoroughly can give false confidence. Bind **index-level digests and per-platform digests** in inventories for high assurance.

### 11.3 Remember to rebuild all product variants

If an organization publishes variants like `alpine`, `debian-slim`, `debug`, `fips`, or `arm64`, a CVE in a shared dependency can require rebuilding **multiple tags/artifacts**. Updating only `:latest` leaves staging/production/customer variants unpatched.

## 12. CI/CD workflow when a patch is released

### 12.1 Gated pipeline

```mermaid
flowchart TD
    ALERT["Advisory / scanner alert / vendor patch"] --> INVENTORY["Locate affected images, packages, digests, environments"]
    INVENTORY --> DECIDE["Choose fixed version / mitigation + priority"]
    DECIDE --> CHANGE["Update FROM digest / package lockfiles / build inputs"]
    CHANGE --> BUILD["Trusted BuildKit rebuild"]
    BUILD --> CHECK{"Scan + tests + policy PASS?"}
    CHECK -->|"No"| HALT["Block promotion; investigate / controlled exception"]
    CHECK -->|"Yes"| SIGN["Record SBOM, provenance, signature per policy"]
    SIGN --> PUSH["Push new digest to registry"]
    PUSH --> ROLL["Controlled rollout"]
    ROLL --> VALID["Verify running image ID/digest + app metrics"]
    VALID --> CLOSE["Close remediation ticket and update inventory"]
```

### 12.2 Suggested separation of responsibilities

| Step | Accountable person/team | Required evidence |
| --- | --- | --- |
| Detection and triage | Security/Platform/Owner | CVE/advisory, affected package, severity/exposure |
| Patch selection | Application + Platform | Fixed version, compatibility/risk notes |
| Update Dockerfile/lock | Developer/reviewer | Pull request, source diff, tests |
| Rebuild | Trusted CI runner | Secure build logs, source revision, base digest |
| Scan and test | Security gate/QA | Scan report, SBOM, automated tests |
| Release promotion | Release owner | Image digest, signer, approval |
| Deploy | Operations/Platform | Change record, target environment, rollout outcome |
| Verify | Service owner/SRE | Runtime inventory, health, metrics, rollback readiness |
| Closure | Security/Owner | Remediation/exception evidence, follow-up |

**Separating duties** prevents someone from simply moving a tag and marking a CVE resolved without checking runtime.

### 12.3 What should be stored in a release record?

A minimal record:

```text
release_id: patched-2026-11-example
service: orders-api
source_revision: <verified-git-commit>
base_image: <verified-base-ref-and-digest>
app_image_digest: sha256:<registry-manifest-digest>
platforms: linux/amd64, linux/arm64
patched_components: <package/fixed-version>
tests: PASS
vulnerability_policy: PASS / reviewed exception
sbom_ref: <artifact-bound-to-exact-digest>
provenance_ref: <verified-attestation>
deployment_status: VERIFIED
rollback_digest: sha256:<previous-digest>
```

Every field in this block is a **workflow placeholder**, not evidence of an actual patch on any specific system.

### 12.4 Conditions that must block deployment

- Unknown which image is running or which DB/host is targeted.
- No fixed version identified for a critical component.
- Patch is not reflected in the SBOM/package inventory.
- Scan retains policy-blocking vulnerabilities without an approved exception.
- Compatibility/schema/data migration tests fail.
- New image lacks policy-mandated digest/signature/provenance.
- A released platform was not built/scanned/tested.
- No rollback plan or data recovery capability when schema-impacting changes occur.

Never “temporarily turn off all scans” just to ship fast during an urgent incident. If an exception is needed, require an approved owner, risk assessment, expiration date, and compensating controls.

## 13. Practice A: rebuilding a Python image when the base needs refreshing

**Goal:** build an application image from a base tag, record identities before and after rebuilding, and understand the difference between `--pull`/`--no-cache` and recreating containers. This lab **requires no real CVEs**, secrets, or production registries.

**Prerequisites:** Docker Engine running Linux containers, working Docker Compose plugin and BuildKit/Buildx, ability to pull `python:3.13-slim-bookworm`, build/test permissions, and free host port `18089`. Run on an **isolated lab** Docker Engine or with approved permissions. Shell commands are POSIX-style; Windows/PowerShell requires adjusting quoting and substitution syntax.

### 13.1 Project structure

```text
rebuild-patch-lab-009/
├── Dockerfile
├── app.py
├── compose.yaml
└── .dockerignore
```

Fix the project name to `rebuild-patch-lab-009`. Before running, verify this name is unused on the Engine and conflicts with no one else's resources. **Never run on a production Compose project.**

### 13.2 Python HTTP code using the standard library

Create `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import platform


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            status = 200
            body = b"ok\n"
        elif self.path == "/":
            status = 200
            info = (
                "revision=" + os.getenv("APP_REVISION", "lab")
                + " python=" + platform.python_version() + "\n"
            )
            body = info.encode("utf-8")
        else:
            status = 404
            body = b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

This is an **illustrative server** lacking authentication/TLS/rate limiting and unsuitable as a production HTTP server. Using the standard library isolates **base image patching** from updating external Python packages.

### 13.3 Dockerfile

Create `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

WORKDIR /srv/app
COPY --chown=65532:65532 app.py /srv/app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/srv/app/app.py"]
```

Explanation:

- `FROM` uses an **illustrative base tag**, not yet digest-pinned; the lab observes refreshing when the base tag can move.
- No `apt-get` or external Python libraries; if the upstream base was patched, rebuilding with `--pull` can pick up the patch.
- `COPY --chown` and `USER 65532` run the process as non-root.
- `EXPOSE 8080` is metadata only and **does not publish a host port**.
- No passwords/tokens appear in the Dockerfile.

**Production:** use base digests or approved update workflows, scan, and check support lifecycles. Never treat any specific tag as “always patched” at all times.

### 13.4 Compose file

Create `compose.yaml`:

```yaml
name: rebuild-patch-lab-009

services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: rebuild-patch-lab-009:local
    environment:
      APP_REVISION: lab
    ports:
      - "127.0.0.1:18089:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 4
      start_period: 5s
    restart: "no"
```

There is only one service, no data volumes, and no secrets. The host port **binds loopback only**; it does not serve the Internet. With remote Docker contexts, loopback sits on the **daemon host**, not the CLI laptop; this lab assumes a local Engine.

### 13.5 `.dockerignore`

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
*.pem
*.key
```

Although the lab holds no credentials, excluding unneeded files from the build context prevents a common supply-chain risk. `.dockerignore` does not replace filesystem permissions or secret managers.

### 13.6 Preflight

```bash
docker context show
docker version
docker compose version
docker buildx version
docker compose config --quiet
docker compose config --services
```

Verify the right Engine/project. `config --quiet` checks only the Compose model; it does not run containers or prove images are patched.

### 13.7 Initial build and run

```bash
docker compose build api
docker compose up -d api
docker compose ps
curl -i http://127.0.0.1:18089/health
curl -i http://127.0.0.1:18089/
```

If the image pulls/builds cleanly and the app starts, `/health` returns HTTP 200 with body `ok`, and `/` displays the app revision and Python version.

Record the local **image ID**:

```bash
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

This returns the local image ID, **not always the registry manifest digest**. Record it in your lab notes instead of renaming artifacts to fake differences.

### 13.8 Rebuild with fresh base and no cache

In the lab:

```bash
docker compose build --pull --no-cache api
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

Meaning:

- `--pull` requests pulling a newer base if available in the registry per builder mechanics.
- `--no-cache` avoids reusing cached build step outputs.
- This command **updates only the tagged local image**; it does not replace running containers.
- If the upstream base and source have not changed, the image ID may **stay identical or differ due to build metadata/reproducibility**; never treat a different ID as proof of patching.
- If the source pins an old digest or upstream lacks a patch, a clean rebuild does not fix the CVE.

To verify patch availability, **check package/runtime versions and advisories**, not just image IDs. In offline environments, `--pull` may fail; never bypass policy by pointing randomly to unauthorized registries.

### 13.9 Recreate container to apply the new image

```bash
docker compose up -d --force-recreate api
docker compose ps
curl -i http://127.0.0.1:18089/health
```

`--force-recreate` ensures the container is recreated in the lab even if image/config appear unchanged. In production, rollouts need strategies preserving availability, readiness, connection draining, and backups if stateful.

Check **which image ID the running container points to**:

```bash
docker inspect \
  --format '{{.Image}}' \
  "$(docker compose ps -q api)"
```

Compare against the local image ID recorded earlier:

```bash
docker image inspect \
  --format '{{.Id}}' \
  rebuild-patch-lab-009:local
```

These two values match at the **local image ID** level. If they differ, the container still uses another/older image, or the CLI targets a different context. Never compare them directly against a registry manifest index digest.

### 13.10 Observe the difference between restart and recreate

If you run only:

```bash
docker compose restart api
```

Docker **restarts the existing container**, fetching neither a new base image nor building a new image. That is why “restarting to patch a CVE in filesystem layers” fails.

When a new image exists, a deploy/recreate operation must replace the container. Do not confuse `docker compose pull` with `up` or `restart`.

### 13.11 Clean up lab

```bash
docker compose down
```

This stops/removes project containers/networks; the local built image may remain. Once confirmed no container uses it and it is the exact lab image:

```bash
docker image rm rebuild-patch-lab-009:local
```

Never run `docker system prune -a` or delete other projects' images/volumes just to clean up a lab. This lab declares no named volumes.

## 14. Practice B: updating an affected dependency

**Goal:** understand why running `--pull --no-cache` alone is still insufficient if the CVE sits in a library pinned in a lockfile.

### 14.1 Node.js application scenario

Suppose `package-lock.json` pins a dependency at an affected version. The Dockerfile contains:

```dockerfile
FROM node:24-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
USER node
CMD ["node", "src/server.js"]
```

A valid `src/server.js` app is required; this is a **case study**, not a standalone runnable lab like Section 13.

Even if you run:

```bash
docker buildx build --pull --no-cache -t example/node-app:test --load .
```

`npm ci` still installs exact dependency versions from the lockfile. Without updating the lockfile, rebuilding **reproduces the exact same affected package**.

### 14.2 Controlled dependency update workflow

In an authorized development branch:

1. Confirm the advisory and affected package, including transitive dependencies.
2. Identify a fixed version matching semantic versioning/compatibility.
3. Use the package manager to update the dependency to the approved version.
4. Commit both the manifest and updated lockfile together.
5. Run `npm ci` from the new lockfile in a clean environment.
6. Run unit/integration tests, API compatibility, and smoke tests.
7. Rebuild the image from the new lockfile and scan the artifact.
8. Promote the exact image digest and roll out with monitoring.

**No specific package version is recommended in this lesson**, because CVEs, advisories, and fixed versions depend on time and actual projects. Never bump every package to its highest version solely to make dependency scanners show fewer warnings.

### 14.3 Inspecting dependency trees without leaking secrets

Example Node commands:

```bash
npm ci
npm ls --all
npm audit --omit=dev
```

These are reference commands for a valid Node repo, not required steps in the Python lab. `npm ls --all` may exit non-zero when dependency trees have issues; `npm audit` may require network access and advisory feeds. Never print `.npmrc` holding registry tokens to logs.

**Never run `npm audit fix --force` on a production branch without review/testing**, as it can introduce major-version changes and compatibility regressions.

### 14.4 Recording evidence after an update

A report might record:

```text
affected_component: <package>
old_version: <installed-version>
fixed_version: <approved-version>
source_manifest_updated: yes
lockfile_updated: yes
image_digest_changed: checked
artifact_scan: PASS / exception-with-owner
unit_tests: PASS
integration_tests: PASS
rollout_verified: yes
```

This is a template, not executed results. If scans still report the CVE, return to verifying the actual installed package and distro/vendor advisories.

## 15. Deploying patched images without breaking applications

### 15.1 Releasing by digest instead of mutable tags

A proper management pattern:

```yaml
services:
  api:
    # Digest here is a placeholder; replace with an actual manifest digest.
    image: registry.example.invalid/team/orders-api@sha256:<approved-digest>
```

Docker Compose can reference images by digest. When releasing a patch:

1. Replace the referenced digest in the deployment file or configuration system.
2. Check registry permissions and confirm the image exists across required platforms.
3. Verify signatures/provenance/scans per policy.
4. Invoke the appropriate Compose deploy to spawn containers using the new artifact.
5. Wait for health/readiness, then verify critical request paths.
6. Record container/image inventory post-rollout.

**Not every Compose file can use placeholders like above**; supply the verified digest before execution.

### 15.2 `docker compose pull` is not enough

For services using `image:` from a registry:

```bash
docker compose pull api
docker compose up -d api
```

In allowed environments, this sequence updates the local image and applies the model so containers use the new image, yet **recreation conditions and pull policies** depend on state/config and Compose version. To guarantee selecting the right artifact, use explicit digests/versions and verify actual running image IDs post-deploy.

For services with `build:`, `docker compose pull` **does not replace rebuilding the Dockerfile** from patched bases/packages. Run `docker compose build --pull ...` or build artifacts via CI and deploy via registry `image:`.

### 15.3 `docker compose restart` does not deploy a new image

```bash
docker compose restart api
```

This restarts containers within the selected scope—it **neither builds, swaps image IDs, nor applies new environment/mount configs**. Running it after `docker pull` without recreating containers fails to remediate vulnerabilities in the active image.

### 15.4 State and data risks

A new image can alter:

- Runtime ABI and OS libraries.
- TLS defaults/certificate authorities.
- Language runtime behavior.
- Application dependency APIs.
- DB client/protocol handling.
- File ownership and volume mount permissions.
- Healthcheck outputs or signal handling.

Security patches must still be tested like any release. For databases, **never delete volumes** to deploy a new image. If schema migrations are required, run controlled migration jobs ensuring old/new app compatibility, with backup/rollback plans.

### 15.5 Controlled rollout and rollback

A production process may include:

- Deploying to staging with dummy/protected data.
- Running smoke/integration/performance tests and security checks.
- Canary or blue/green rollouts where architecture permits.
- Monitoring HTTP errors, latency, CPU/RAM/PIDs, and downstream connections.
- Retaining the previous digest in the release registry for rollback **if policy allows and risk is acceptable**.
- Never rolling back to an image with an actively exploited flaw just because the new build has a minor bug without assessing risk; consider fix-forward or mitigations.

Standalone Compose does not provide multi-node HA or canary traffic routing. Appropriate orchestration/infrastructure and procedures are needed if zero-downtime is required.

## 16. When to use scheduled rebuilds vs. urgent rebuilds?

### 16.1 Two complementary operational cadences

**Scheduled rebuilds** absorb routine security/quality updates on a planned cadence, even without application code changes. They pair well with dependency update bots, image scanning, and review schedules.

**Urgent rebuilds** occur when critical vulnerabilities affect running components, exploits are feasible, or urgent compliance demands arise. They use an expedited approval path while **never skipping artifact and runtime verification**.

### 16.2 Prioritizing by exposure

Examples:

| Case | Prioritization approach |
| --- | --- |
| RCE in runtime package of a public API with active exploits | Investigate and prioritize urgent mitigation/patching |
| CVE only in a build tool running on trusted CI | Assess impact on build pipeline/supply chain and schedule update |
| Package already patched by distro backport | Verify vendor advisory; avoid false conclusions from upstream versions |
| Library present in final image with no code path calling it | Still assess exposure and policy; may mitigate or clean up |
| Dev dependency absent from final image yet present in build | Assess builder trust rather than solely runtime exposure |
| Base distribution reached end-of-support | Create clear base/runtime migration plan; do not expect future security patches |
| No upstream patch available | Mitigation, controlled exception, advisory tracking |

**Scheduled rebuilds do not replace continuous CVE monitoring**, and hotfixes do not replace long-term update strategies.

### 16.3 Metrics operations teams should track

- Number of image deployments running an affected digest.
- **Time from advisory to triage**, and from patch availability to build/deploy.
- Percentage of images running on out-of-support bases.
- Age of base/runtime/dependency versions relative to policy.
- Count of policy exceptions, owners, and expiration dates.
- Percentage of releases with required SBOM/provenance/signatures.
- Instances where scans PASS yet runtime has not switched to the new image.
- Rollback/hotfix regression rates and test coverage.
- Patch status across all platforms/variants.

The goal is **reducing exposure time and increasing reliability**, not running extra rebuilds solely to improve dashboard metrics.

## 17. Incident runbook: CVE detected in a running image

### 17.1 Prepare before receiving an alert

Operations teams should maintain an inventory:

- Environment, service, owner, criticality.
- Registry URL and currently deployed image digest.
- Image platforms and variants.
- Base OS/runtime and image creation/build provenance.
- SBOM/dependency inventory.
- Build source revision, Dockerfile/lockfile.
- Release approvers, backup/rollback procedures, and dependencies.

Without an inventory, it is easy to patch a source tag while missing a production instance still running a different digest.

### 17.2 Eight-step triage

1. **Confirm alert:** CVE/advisory, affected/fixed versions, and component.
2. **Locate:** which artifact digests and environments actually contain that component?
3. **Classify exposure:** public/private, runtime/build-time, platform, exploit evidence, blast radius.
4. **Apply temporary mitigation:** if needed, WAF/network controls, disable features, block risky traffic, enforce least privilege; test impact.
5. **Select patch artifact:** approved base digest, OS package, or lockfile version.
6. **Build and verify:** trusted CI runner, SBOM/scanners, tests, and provenance.
7. **Deploy:** exact digest, controlled rollout, verify no instances remain on old artifacts.
8. **Close:** audit, metrics, patch evidence, update inventory, and preventive lessons learned.

### 17.3 Never firefight by running `apt upgrade` inside a running container

Someone might exec into a container and run:

```bash
# Not a container patching method to rely on.
docker exec -it <container-id> sh
# and manually run package-manager upgrades
```

This modifies only **one container's writable layer**, leaves the image artifact unchanged, misses other replicas, and vanishes when the container is recreated. It causes configuration drift and breaks auditability/rollbacks.

**Rebuilding images from controlled sources, scanning/testing, and deploying new artifacts** is the right fix under immutable infrastructure. Operate directly inside a container only under an approved emergency runbook with risk analysis—never treat it as an official patch.

## 18. Common issues when rebuilding images

| Symptom | Common cause | Diagnosis/remediation |
| --- | --- | --- |
| Build succeeds yet scanner still flags base CVE | `FROM` pins old digest, upstream unpatched, scanner lag/backport | Compare base digests, distro advisories, updated base candidates |
| `--pull` does not swap base | Pinned digest or unchanged registry tag | Update digest per policy; do not blame cache immediately |
| `--no-cache` still keeps vulnerable package | Package pinned in lockfile/requirements | Update manifest + lockfile; verify installed package |
| OS patch missing despite newer base tag | Distro hasn't released fixed package for that architecture | Check distro advisories, mitigation/exception |
| Scanner flags CVE yet version string looks “old” | Distro backport preserved upstream version | Check package release/build, vendor security status |
| `docker pull` done yet app stays vulnerable | Updated only local image, didn't rebuild/apply | Rebuild app and recreate containers; verify image IDs |
| `docker compose pull` done yet app runs old version | Service uses `build:` or didn't run `up` | Check image source, build/pull properly, and recreate |
| `docker compose restart` misses patch | Restart doesn't swap image filesystem | Apply new image digest via rollout/recreate |
| New tag yet digest unchanged | Artifact didn't actually change or only tag renamed | Verify package/version/vulnerability fixed; distrust tag names |
| New digest yet package version still vulnerable | Only metadata changed or dependency updated in wrong place | Inspect SBOM and installed packages in final image |
| Node dependency stays old after rebuild | `npm ci` used stale lockfile | Update `package-lock` under review, test, then build |
| Python package stays old | Requirements/lock pinned | Update constraints/hashes/lock; verify installed versions |
| Go binary still flags CVE despite base swap | Vulnerable library compiled into binary/old toolchain | Rebuild binary with fixed module/toolchain and scan |
| Multi-platform patched only on amd64 | Build/scan omitted arm64 | Inspect each manifest/platform; rebuild variants |
| CI scanner PASSES yet production alerts persist | Deployment didn't swap image IDs or alert inventory stale | Check runtime digests/IDs and inventory updates |
| Two tools report differently | Different data sources/package identities | Compare evidence, distro advisories, scanner versions |
| Build cache holds stale outputs | External inputs absent from cache key | Intentional rebuild, check remote artifact trust |
| `RUN curl latest` fetched risky artifact | Mutable URL, no checksum | Pin version/digest, verify signature/hash |
| Rebuild increases HTTP errors post-release | Runtime/API incompatibility | Smoke/regression tests, canary, evaluated fix-forward/rollback |
| Container startup fails over UID/volumes | Base image/user/paths shifted | Check ownership, mounts, non-root compatibility |
| New image fails to pull | Registry auth, repo policy, wrong architecture | Check digest/manifest/platform, permissions, and network |
| Same tag yet nodes run different images | Mutable tag and differing local caches | Deploy by digest and verify per instance |
| Dev scan clean yet production still affected | Scanned wrong image/stage/platform | Cross-check exact production digest |
| CI lacks SBOM/attestation after push | Unsupported builder/registry or metadata unsaved | Check buildx driver, registry artifacts, pipeline |
| Secrets leaked in provenance/logs | Token passed via build `ARG` or printed config | Rotate, switch to secret mounts, protect logs/artifacts |
| `docker system prune` deleted unrelated data | Used Engine-wide cleanup to “force fresh pull” | Avoid blind pruning; use proper build flags and project scope |
| App rolled back yet database already migrated | DB state doesn't revert with image | Expand-contract, DB migration plans, backups/fix-forward |

### 18.1 Light-to-deep debugging workflow

1. **Right Engine/context?** `docker context show`.
2. **Right project/service/image?** `docker compose config --services`, `docker compose ps -a`.
3. **Right base digest?** Check `FROM` and registry digests via authorized tooling.
4. **Right lockfile?** Confirm dependency updates were committed and installed in the build.
5. **Did the build actually re-run patched steps?** Inspect BuildKit logs and cache choices.
6. **Does the final image hold the fixed package?** Cross-check SBOM/scanners/vendor advisories.
7. **Which artifact was pushed/promoted?** Record registry manifest digest.
8. **Which artifact is the container running?** Compare actual deployed image ID/digest.
9. **Is the app healthy post-deploy?** Healthchecks, logs, metrics, smoke tests.
10. **Are inventory/security alerts synchronized?** Record evidence and handle false positives per policy.

Never post raw `docker inspect` output holding environment secrets or sensitive logs to public channels just to debug a CVE.

## 19. Safe image rebuild checklist

### Before building

- [ ] Identified CVE/advisory, affected/fixed packages, and exposure level.
- [ ] Know the exact running image digest per environment/platform.
- [ ] Selected reviewed fixed base digests or dependency versions.
- [ ] Manifests/lockfiles updated via the proper package manager.
- [ ] Distro backports and scanner false positives investigated when applicable.
- [ ] Dockerfile fetches no mutable binaries without checksums/signatures.
- [ ] Zero secrets in `ARG`, `ENV`, source, build context, or logs.
- [ ] CI builders and dependency sources are trusted.
- [ ] Identified which cached steps require invalidation.
- [ ] Compatibility tests and rollback plans ready if runtime/OS changes.

### After building and before releasing

- [ ] Build succeeded across all target platforms.
- [ ] Base/package versions in the final image verified.
- [ ] SBOM bound to the exact image digest/version.
- [ ] Vulnerability scan satisfies policy or has an approved exception.
- [ ] Unit/integration tests, startup, and readiness checks pass.
- [ ] Provenance/signatures present and verified per policy if mandatory.
- [ ] Image digest saved in the release record.
- [ ] Provenance/caches/logs leak no build tokens.
- [ ] Did not merely swap tags/timestamps to fake patching.
- [ ] Did not deploy an artifact different from the tested image.

### During rollout and post-deploy

- [ ] Exact Docker context, Compose project, and target environment confirmed.
- [ ] Containers recreated/rolled out to use the new image.
- [ ] Verified runtime image ID/manifest digest at the matching comparison level.
- [ ] All required service replicas/variants updated.
- [ ] Never deleted databases/volumes to “apply a patch”.
- [ ] Healthchecks/smoke tests and metrics show no regressions.
- [ ] Monitoring error rates, latency, CPU/RAM/PIDs, and logs.
- [ ] Never roll back to an image with unacceptable vulnerabilities without risk assessment.
- [ ] Security inventory/tickets updated with fix evidence.
- [ ] Next patch review schedule and owner clearly defined.

## 20. Self-check questions

1. **Why do Docker images still need rebuilding even when source code hasn't changed?** Base/runtime/OS packages or dependencies may need patches.
2. **Does restarting a container automatically pull a newer base image?** No; old containers remain on the image ID from creation time.
3. **Does `docker pull` automatically rebuild application images built on that base?** No.
4. **How do tags and digests differ?** Tags are updatable references; digests identify artifact content at the corresponding manifest/config level.
5. **Is a local image ID always equal to a registry multi-platform index digest?** No.
6. **Does pinning `FROM@sha256` automatically pick up new patches?** No; you must select and update to an approved digest.
7. **What does `--pull` do during a rebuild?** Requests refreshing base resolution when using tags per builder behavior.
8. **Does `--no-cache` automatically update lockfiles?** No.
9. **Why might `apt-get update` in a Dockerfile fail to run?** The build layer may be reused from cache.
10. **What is the right way to receive OS package patches?** Choose patched sources/bases, re-run install steps when needed, cross-check distro advisories, and scan artifacts.
11. **If a scanner flags an old upstream package version, is it always an unfixed vulnerability?** No; distros may backport security patches.
12. **Does `npm ci` automatically select a newer fixed dependency while `package-lock` stays old?** No.
13. **Why consider transitive dependencies?** CVEs can reside in packages pulled indirectly by other libraries.
14. **Is a builder-stage CVE always a runtime CVE?** No; yet it can still introduce build pipeline/supply-chain risks.
15. **What question does an SBOM answer?** Which components/dependencies an artifact contains within inventory capabilities.
16. **Does an SBOM prove an image has zero CVEs?** No.
17. **What can provenance prove?** Builder/source/parameter info per attestation—not absolute safety.
18. **Does an image signature prove CVEs were patched?** No; it helps verify artifact/signer identity, requiring separate scans/tests.
19. **Why scan each architecture?** Multi-platform indices can point to different layers and packages per architecture.
20. **Should unreviewed `npm audit fix --force` run on production branches?** No; it can introduce major changes and regressions.
21. **Why avoid `RUN curl latest` to update tools?** Mutable origins are hard to verify; require pinned versions and checksums/signatures.
22. **When a scanner flags a CVE yet the vendor says backported, what should you do?** Cross-check package releases/advisories and document conclusions per policy.
23. **If a new image digest exists while containers still run the old ID, is the patch deployed?** Not on those containers.
24. **Does `docker compose restart` swap images?** No.
25. **Does `docker compose pull` replace `compose build` to patch bases of self-built images?** No.
26. **Should `apt upgrade` be run inside production containers as an official patch?** Not under immutable image models; rebuild/deploy new images.
27. **Why retain old image digests for rollbacks while still evaluating CVEs?** Rollbacks restore functionality yet can reopen flaws; assess risk.
28. **When should hotfixes take priority?** When exposure/exploitability/business impact and advisories indicate high risk.
29. **What should happen when no fixed version exists?** Mitigations, owner/time-bound exceptions, and ongoing monitoring.
30. **Why is a successful build insufficient to close a remediation ticket?** It has not proven the package is patched or that runtime runs the new image.
31. **If a Go binary embeds a vulnerable library, is swapping the base image enough?** Not necessarily; you may need to update modules/toolchain and recompile.
32. **If a CVE affects only `linux/arm64`, must that exact platform be scanned?** Yes, because per-platform artifacts can differ.
33. **Should `--no-cache` be enabled on all builds forever?** Not by default; choose cache policies and invalidate intentionally, balancing speed and patch evidence.
34. **Why verify application compatibility after patching the base?** Runtime/ABI/TLS/CA/permission shifts can break apps.
35. **What are the three most important pieces of final evidence?** Artifact contains the fixed component, the image digest was tested, and running containers actually execute that artifact.

**Key takeaway:** **Patching a Docker image is not restarting containers or swapping tag names.** When base platforms, OS packages, runtimes, or dependencies need updating, **identify affected components and fixed versions → update base digests/lockfiles → rebuild with controlled caching → verify SBOM/scans/tests → publish approved artifact digests → recreate/roll out containers → verify runtime inventory**. Combine advisories, distro backports, multi-platform coverage, provenance/signatures, and rollback plans. Never skip the final step: **a patch protects workloads only when serving containers actually run the image holding the fixed components**.
