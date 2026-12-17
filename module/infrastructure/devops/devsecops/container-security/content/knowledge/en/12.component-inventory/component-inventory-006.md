# Reconciling an SBOM Against Actual Components in an Image

## 1. A Valid SBOM Does Not Guarantee It Describes the Right Image

A DevSecOps team has just generated a Software Bill of Materials (SBOM) for an API service image. The SPDX JSON file is schema-valid, contains hundreds of packages, and was archived alongside the release. However, a reviewer spots three warning signs:

1. The SBOM was generated from the repository's `package-lock.json`, whereas the final image runs on a different Linux base from the developer workstation.
2. The image contains a binary downloaded during a `RUN` step; that binary is absent from the lockfile.
3. The SBOM is bound to the `api:stable` tag, while Kubernetes is currently running a different digest after a recent tag update.

In this situation, **having an SBOM** does not mean **the actual components inside the released artifact were accurately inventoried**. An SBOM can be syntactically valid yet target the wrong artifact, wrong point in time, miss packages, include build-only dependencies, or list versions mismatched with the image.

This lesson belongs to the **Component Inventory** chapter of **DEVSECOPS_CONTAINER_SECURITY**, focusing on a challenging yet essential capability: **verifying an SBOM using independent evidence collected from the OCI image itself**. It bridges image design, building, and SBOM governance to CVE scanning, registry controls, Pod/Kubernetes protection, runtime monitoring, and supply-chain incident response.

**Core Principle:** Reconciling an SBOM is not counting JSON lines or matching package names as plain strings. You must confirm **the exact artifact, exact platform, and exact scope**, then account for **every discrepancy** between the SBOM and the image's independent evidence sources.

### Learning Objectives

After this lesson, learners can:

1. Explain SBOM scopes and the evidence sources used to reconcile against an image.
2. Distinguish image digest, index digest, manifest digest, config/image ID, and mutable tag.
3. Inspect package inventories across OS packages, language libraries, binaries, archives, and image metadata.
4. Build a reconciliation table keyed by name/version/package type/PURL/architecture instead of bare name matching.
5. Classify discrepancies as **missing, extra, version mismatch, identity mismatch, scope mismatch, or uncertain**.
6. Detect skew caused by multi-stage builds, multi-architecture images, deleted layers, package manager DBs, and scanner behavior.
7. Practice on lab images without secrets using Syft, Docker, and package database tools.
8. Build controlled CI gates, handle exceptions, update evidence, and reconcile against images actually running in Kubernetes.

## 2. Identifying the Target Before Reconciling

### 2.1. What Does "Actual Image" Mean?

In OCI, container images are defined by manifests or indexes, image configurations, and filesystem layer blobs. A name like `registry.example.org/team/api:stable` is merely a **reference**; tags can shift across pushes.

A multi-architecture release may look like:

~~~mermaid
flowchart TD
    T["Tag api:stable"] --> IDX["OCI image index digest I"]
    IDX --> A["linux/amd64 manifest digest A"]
    IDX --> B["linux/arm64 manifest digest B"]
    A --> L1["Layers/config amd64"]
    B --> L2["Layers/config arm64"]
    L1 --> S1["SBOM amd64"]
    L2 --> S2["SBOM arm64"]
    IDX -.-> E["Release evidence: index + subject mapping"]
~~~

If a pipeline generates an SBOM for `A` while workloads run `B`, component sets can diverge due to architecture, build steps, package revisions, or base images. Therefore, establish:

- Registry/repository and reference type.
- **Image index digest** if applicable.
- **Platform manifest digest** under analysis.
- `os/architecture/variant` where applicable.
- Image configuration ID and layer digests for deep investigation.
- Build ID, commit, Dockerfile target, and SBOM generation timestamp.

### 2.2. Distinguishing Commonly Confused Digest Types

| Identifier | What Does It Describe? | Role in Reconciliation |
|---|---|---|
| Tag | Mutable alias | Convenience UX; insufficient to pin audit results |
| Index digest | Object selecting multiple platform manifests | Multi-platform release identifier |
| Manifest digest | Descriptor for config and layers of one platform | Concrete subject for image scanning |
| Config digest / Docker image ID | Image configuration contents | Helps identify local images; **does not automatically equal registry manifest digest** |
| Layer blob digest | Contents of one distributed blob | Investigates filesystem diffs and deleted files |
| `rootfs.diff_ids` | Uncompressed layer diff digests | Does not necessarily equal blob digests in the manifest |

Never relabel identifiers casually: a runtime `imageID` field may use prefixes or reference a different object type than the digest in PodSpec. Explicitly record the **object type** rather than copying a 64-character hash and assuming equality.

### 2.3. Recording a "Verification Contract"

Before running tools, teams should agree on a target record:

~~~yaml
# PSEUDO-RECORD: model example, not a specific tool configuration.
verification_target:
  repository: registry.example.org/team/api
  requested_reference: release-2026-placeholder
  index_digest: sha256:REPLACE_WITH_VERIFIED_INDEX_DIGEST
  platform: linux/amd64
  manifest_digest: sha256:REPLACE_WITH_VERIFIED_MANIFEST_DIGEST
  build_id: REPLACE_WITH_APPROVED_CI_RUN
  source_commit: REPLACE_WITH_COMMIT_SHA
  final_stage: runtime
  inventory_scope: final_merged_filesystem
  generator: approved-sbom-tool
  generator_version: REPLACE_WITH_TOOL_VERSION
~~~

All digests and details in this example are **placeholders**, not runnable values. In practice, pull them from build outputs/registries and verify independently. Never use different objects for scanning, reporting, and deployment.

## 3. What Sources Serve as Evidence of "Actual Components"?

No single command produces "absolute truth" about every component in every container image. **Triangulate multiple independent sources**:

| Inspection Source | Sees Clearly | May Miss |
|---|---|---|
| OS package database | Packages managed by apk/dpkg/rpm, versions, revisions | Manually installed binaries; package files overwritten outside the manager |
| Language package metadata | npm/pip/JAR/Go/Rust/.NET packages if metadata remains | Vendored/minified/statically embedded code lacking metadata |
| Final filesystem (merged rootfs) | Files, binaries, shared libraries, archives present in the image | Files whited-out in newer layers; runtime mounts |
| OCI layer-by-layer | Files in older layers, including paths deleted later | Runtime behavior of binaries or runtime-only inputs |
| Source lockfiles | Declared/resolved source dependencies | Runtime OS/base packages, actual compiled outputs |
| Image config/history | Env, labels, commands, and build traces | Cannot reliably list every file/layer content |
| Build provenance | Toolchain, source, builder, inputs as attested | Does not prove SBOM completeness or builder trustworthiness alone |
| Registry/index metadata | Manifests, platforms, descriptors, and attestations | Individual package contents without layer inspection |
| Runtime/Kubernetes inventory | Actually running container image references/`imageID`s | Does not replace image package inventory |

**Never treat one source as absolute truth and use that same source to grade its own output.** For instance, if scanner A builds its package list from the apk database, checking A against the same apk database verifies the parser, yet misses unmanaged binaries.

### 3.1. Operating System, Libraries, and Application Are Three Distinct Layers

A Java image can contain:

1. OS packages (e.g., `libc`, `ca-certificates`) managed by the distro.
2. JVM/runtime with multiple modules.
3. Application JARs with nested dependencies inside.
4. Utility binaries/scripts `COPY`ed or downloaded outside any package manager.

An SBOM listing only OS packages does not prove the app is inventoried. An SBOM reading only `pom.xml` does not prove the OS layer is inventoried.

### 3.2. "File Present" Does Not Always Mean "Package Present"

A `/app/healthcheck.sh` file `COPY`ed into the image is a real filesystem component yet does not necessarily appear as a **package entry** in an SBOM. A separate **file inventory** or an application component with identity/hash per policy may be needed. Conversely, a package DB may list a package even if one of its files was deleted post-install.

Therefore, verification should separate:

- **Package identity completeness:** are packages with recognizable metadata captured?
- **Artifact/file coverage:** where are critical files/binaries declared and identified?
- **Provenance coverage:** is there evidence of how and from where components were built/copied?

## 4. Distinguishing "Present", "Registered", and "Exploitable"

Suppose the apk database records `example-lib` version X, yet `libexample.so` in the rootfs was overwritten with a custom build. Then:

- The package manager still reports **X as installed**.
- Present file bytes **no longer match** version X from the package manager.
- An SBOM derived from the package database legitimately lists X per that source, yet **does not prove the actual binary matches X**.
- CVE scanners require broader context: distro advisories, binary identity, runtime usage, build origin, and exposure.

Similarly, a package existing in an image does not automatically make its vulnerability exploitable in the workload. However, **"unused" is never a reason to strip a package from an SBOM**; SBOMs record inventory, while exploitability/VEX analysis is a separate layer.

### 4.1. Four Distinct Assertions

| Assertion | Appropriate Evidence |
|---|---|
| Package P version V **is registered by the package manager** | OS or language package database/metadata |
| Binary F **physically exists in the image filesystem** | File listing/hash from exact image rootfs |
| Binary F **was built from source/dependency S** | Build provenance, checksums, reproducible builds/forensic evidence |
| Vulnerability C **affects the running workload** | Package/advisory match + runtime/config/reachability analysis |

SBOM reconciliation mainly substantiates the first two assertions and supports the third; **it cannot prove the fourth on its own**.

## 5. Normalizing Package Identity Before Comparing

### 5.1. Identical Names Do Not Guarantee Identical Packages

`openssl` across Debian, Alpine, and a language package sharing the name do not share identical semantics. Even within Linux, packages differ in namespace, release, architecture, and vendor patch level.

Never use bare `name` strings as unique keys. A practical comparison key may combine:

~~~text
package identity candidate =
  ecosystem / package-manager
  + namespace or distribution
  + name (normalized)
  + version and revision
  + architecture or platform
  + qualifiers / source / PURL (if available)
~~~

**PURL (Package URL)** is a highly useful identifier, yet not every component has a PURL, and a PURL alone does not validate build origin or hashes. When a package lacks standard identifiers, mark **identity uncertain** rather than forcing a match.

### 5.2. Versions and Releases Differ

| System | Details to Preserve | Common Mistake |
|---|---|---|
| Alpine/apk | Version includes distro revision like `-r0` | Stripping revision and assuming identical builds |
| Debian/dpkg | Epoch/upstream/debian revision can matter | Comparing upstream version only |
| RPM | Name, epoch, version, release, architecture | Dropping release and architecture |
| npm | SemVer and resolution in installed tree | Assuming every lockfile package ships in production image |
| Python | Distribution metadata, wheel versions, editable installs | Confusing import/module name with package distribution name |
| Maven/Gradle | Group/artifact/version/classifier, shading | Matching only artifact name without group/classifier |
| Go | Module versions and replacement/vendor info | Assuming every `go.mod` module is linked into the executable |
| C/C++ | Binaries, SONAMEs, shared/static linkage | Asserting version from filename without inspection |

Version equivalence must follow **ecosystem-specific rules**. With distro backports, an older-looking upstream version may already carry a vendor security patch.

### 5.3. Package-to-File Relationships Must Be Verified

A database may hold a package record while the file on disk was manually replaced. When in doubt:

1. Read the package database.
2. Check file paths the package claims to own.
3. Inspect actual files and checksums against trusted data.
4. Check provenance of custom files or `COPY`/`RUN` steps.
5. Record separate results: **package metadata match** and **file integrity match**.

Never execute suspicious binaries on production hosts merely to run `--version`. Prefer static analysis inside sandboxes using organization-approved tools.

## 6. Building a Reconciliation Table: Missing, Extra, Mismatch

### 6.1. Set Model

Let:

- **A** be package identities extracted from the SBOM for digest/platform D.
- **B** be package identities observed from independent evidence sources in that exact image D.

Once normalized **over the same scope**, we have:

~~~text
Matched = A ∩ B
Only in SBOM = A − B
Only in evidence = B − A
~~~

Set comparison is only the starting point. A mismatch can arise from differing names, package types, version mismatches, scanner misses, or build-stage packages. **Classify the root cause** before deciding to fail.

### 6.2. Discrepancy Classification Table

| Status | Initial Meaning | Next Step |
|---|---|---|
| `MATCH_EXACT` | Identical package identity/version/scope | Retain evidence; check file integrity where risky |
| `MATCH_EQUIVALENT` | Different representation, equivalent under explicit rule | Record normalization rule and source |
| `SBOM_ONLY` | Present in SBOM, unseen in source B | Check dev/build-only, static/bundled, or missing metadata |
| `IMAGE_ONLY` | Present in image B, missed by SBOM | Triage priority: tool coverage, custom packages, archives/binaries |
| `VERSION_MISMATCH` | Same identity, differing version/release | Check digest, platform, stale SBOM, distro revisions |
| `IDENTITY_AMBIGUOUS` | Insufficient metadata for confident match | Record uncertainty; gather provenance/hashes |
| `SCOPE_MISMATCH` | One side is source/builder/old layer, other is final rootfs | Separate scopes accurately and re-compare |
| `EVIDENCE_CONFLICT` | Package DB and file bytes contradict | Investigate tampering, custom patches, integrity |

Never treat `SBOM_ONLY` as "the SBOM is wrong" by default. For example, a source SBOM listing test-only packages absent from the runtime image is a **scope** difference, not a scanner bug.

### 6.3. Sample Table for a Mock Image

| Component | SBOM Reports | Image Evidence | Verdict |
|---|---|---|---|
| `busybox` | Alpine package with revision V1 | apk database with same revision V1 | `MATCH_EXACT` |
| `ca-certificates` | Version V2 | apk database version V3 | `VERSION_MISMATCH`; verify digest/tooling |
| `private-client` | Absent | `/usr/local/bin/private-client` exists | `IMAGE_ONLY` at file level; trace origin |
| `test-framework` | npm dev dependency | Absent from final filesystem | `SCOPE_MISMATCH` if source SBOM was used |
| `static-crypto-lib` | Absent | Potentially embedded in ELF | `IDENTITY_AMBIGUOUS`; needs binary/build analysis |

`V1/V2/V3` are illustrative placeholders, not real Alpine versions. A lone file trace is a trigger to investigate, **insufficient by itself to conclude a specific package was installed**.

### 6.4. Remediation Priority

Not every mismatch carries equal severity. Suggested tiers:

- **Block release (per policy):** wrong digest, unreadable SBOM, unexplained potentially malicious component, version conflict in a critical package, scanner missing a mandatory platform scope.
- **Time-bound triage:** unidentified package, source/build-only discrepancy, stripped metadata with a trusted alternate source.
- **Justified acceptance:** differences from standard aliases, version schemes with verified equivalence rules, components explicitly declared out of scope.

These criteria require specific organizational owners and rules rather than treating every mismatch as a vulnerability.

## 7. OS Package Databases: Useful Yet Not Infallible References

### 7.1. Alpine and apk

In an Alpine image retaining `apk` and its package database:

~~~bash
# Only on authorized lab containers.
apk info
apk info -v
~~~

lists installed package names and versions/revisions. Alpine's package DB typically resides around `/lib/apk/db/installed`, though exact paths and accessibility must be verified on the target image. Never alter the database just to inspect it.

### 7.2. Debian/Ubuntu and dpkg

In an image with dpkg tools:

~~~bash
dpkg-query -W
~~~

outputs packages and versions in Debian format. Under multiarch, package architecture and installation status matter heavily. Differences between `dpkg-query` and an SBOM package list do not automatically indicate tool failure; check entries with incomplete install states, virtual packages, or architecture qualifiers.

### 7.3. RPM-Based Distributions

In an image with the rpm tool:

~~~bash
rpm -qa
~~~

When building reconciliation tables, consider **epoch/version/release/architecture**. Never strip revisions for superficial upstream version comparisons.

### 7.4. Distroless and Scratch

Some final images lack shells or package manager CLIs yet still carry package metadata, language runtimes, or binaries copied from builders. Others (like `scratch`) carry virtually no OS package info.

**Never install a shell or tools into a final image just to reconcile:** doing so mutates the evaluated artifact. Instead, use external scanners reading OCI images/archives, parse surviving package DBs, or add **source/toolchain SBOMs and binary provenance**.

### 7.5. Package-Manager Inventory vs. Filesystem Integrity

A package marked "installed" in a database can be missing files after a manual `RUN rm` in the Dockerfile. Conversely, files copied from another stage lack package DB entries. Inspect both directions:

- **Installed inventory:** what does the package manager report?
- **Observable files:** which files actually exist in the final image?
- **Ownership:** which package owns the file per metadata?
- **Integrity:** do checksums or provenance prove the file is unmodified?

Never collapse these questions into a single boolean "package exists".

## 8. Language Dependencies: From Manifest to Bytes in the Final Image

### 8.1. Node.js

`package-lock.json` may contain dev/test and optional packages. A production image built with `npm ci --omit=dev` will omit many lockfile packages.

Proper reconciliation:

1. Determine whether `node_modules` was actually copied/installed into the final stage or whether a bundle was built.
2. Inspect `package.json` and metadata inside installed packages.
3. Separate prod vs. dev/optional/peer dependencies.
4. If code is bundled/minified, combine source/lockfile SBOMs with build provenance; do not assert intact package directories remain.

### 8.2. Python

`requirements.txt` states requirements; the final image may contain installed distributions in `site-packages` with `.dist-info`/`.egg-info`, wheels, or binaries. Module import names need not match package distribution names.

When reconciling:

- Read installed distribution metadata (if present).
- Compare normalized distribution names/versions against Python packages in the SBOM.
- Identify editable installs, vendored code, or custom-built wheels.
- Verify platform-specific wheels and native extensions.

Never run `pip freeze` on a different host and treat it as the production image's inventory.

### 8.3. Java, Maven/Gradle, and JARs

A fat/uber JAR can pack numerous dependencies into one archive or shade/relocate classes. Reading `pom.xml`/Gradle lockfiles does not prove every dependency remains as a distinct JAR.

You need to:

- Inspect archive layers and nested JARs when supported by tooling.
- Reconcile group/artifact/version, classifiers, and shaded contents.
- Bind the application JAR to output digest and build provenance.
- Document limitations where metadata was stripped.

### 8.4. Go, Rust, and C/C++

A static Go binary can embed numerous modules without `node_modules` or OS package manager entries. Rust/C/C++ behave similarly with static linking or vendored libraries. Reconciliation may require:

- Module manifests + lock/vendor metadata.
- Embedded binary build-info if preserved and supported by tools.
- Symbol/library identifiers, ELF dependencies, and hashes.
- Reproducible builds or provenance from trusted toolchains.

For optimized or symbol-stripped binaries, certain components **cannot be conclusively proven from the final image alone**. Clearly state confidence levels instead of guessing packages/versions.

## 9. Inspecting Files, Binaries, and Libraries Outside Package Managers

### 9.1. Common Ways Unmanaged Files Enter Images

A Dockerfile might run:

~~~dockerfile
# Illustrative syntax; real sources must be approved.
COPY ./out/custom-helper /usr/local/bin/custom-helper
COPY ./vendor/bundle.dat /opt/app/bundle.dat
~~~

Both files exist in the final filesystem, yet without package metadata, scanners will not necessarily emit package entries for them.

Signals to inspect:

- Executables in `/usr/local/bin`, `/opt`, `/app`, or custom directories.
- Shared libraries `*.so` and dynamic loader requirements.
- Archives `.jar`, `.war`, `.whl`, `.zip`, `.tar` in runtime paths.
- Source maps, bundled JS/CSS, WASM modules.
- Shell scripts fetched via `RUN curl` or `ADD` URLs.
- Model/data assets carrying distinct supply-chain risks even though they are not packages.

### 9.2. File Inventory and SBOM Complement Each Other

A **file inventory** records path, file type, size, hash, and ownership. An **SBOM** describes package/component identities and relationships. If an executable lacks a package ID, never fabricate a PURL from its filename; flag it as an **unmanaged artifact** and require:

- Download source and publisher.
- Hash/checksum or signature.
- Build step that produced the file.
- Source commit/release reference.
- Owner and update process.

### 9.3. Inspecting Binaries Safely

You do not need to execute an untrusted binary to inspect its version. Use authorized static analysis tools in a sandbox to inspect ELF/PE/Mach-O headers, build metadata, or hashes. **Never unpack untrusted archives onto arbitrary paths on production hosts**; tars/zips can carry dangerous paths.

Strings extracted via `strings` are clues only, never authoritative proof of version; cross-verify with sources and hashes.

## 10. Merged Filesystem vs. Historical Layers: State the Scope Clearly

### 10.1. A File Deleted in a Later Layer

~~~dockerfile
# ILLUSTRATIVE ONLY — never use real secrets.
FROM alpine:3.20
RUN printf 'LAB_ONLY_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

The final container does not see `/tmp/marker.txt`, yet the earlier layer blob still holds those file bytes. Upper-layer whiteouts hide paths from the merged view without overwriting immutable lower-layer blobs.

### 10.2. Two Inventories Serve Different Purposes

| Scope | Question | When Needed? |
|---|---|---|
| **Final merged rootfs SBOM** | Which packages are detected in the final image filesystem? | Runtime vulnerability triage, release inventory |
| **All-layers inspection** | Did a file/package exist in any historical layer? | Secret/data leakage, supply-chain forensics, retention |
| **Builder/cache inventory** | Where do build toolchains/intermediate artifacts reside? | Build security, cache governance |

Never assume a scanner running on an image scans deleted layers by default. Check exact scanner mode and scope. A package installed and removed across layers is not an active runtime executable, yet **layer bytes can still be pulled and analyzed**. Keep the two risk classes separate.

### 10.3. History Differs from Layer Contents

`docker image history --no-trunc` shows commands that added and removed files, yet does not prove all bytes were identified. Metadata-only history entries create no filesystem layer. SBOM verification requires **file/package evidence**, not counting history rows.

## 11. Base Images, Multi-Stage Builds, and Builder/Final Differences

### 11.1. Inherited Scope

A final image inherits runtime base layers and copies only select artifacts from builder stages. Compilers, package managers, and test tools in the builder typically do not enter the final filesystem.

~~~mermaid
flowchart LR
    SRC["Source + build context"] --> B["Builder image/stage"]
    TOOL["Compiler & toolchain"] --> B
    B --> O["Approved output /out/app"]
    BASE["Runtime base image layers"] --> F["Final image"]
    O --> F
    B -.-> CACHE["Builder/cache provenance"]
    F --> S["Final image SBOM"]
    B -.-> T["Builder/toolchain inventory"]
~~~

Comparing a final SBOM against the builder's package list without adjusting scope produces noisy, misleading `SBOM_ONLY` or `IMAGE_ONLY` findings.

### 11.2. Two Necessary Controls

- **Runtime inventory:** components actually remaining in the final image that can appear in workloads.
- **Build supply-chain inventory:** toolchains and intermediate inputs used to build the artifact, even when omitted from the final image.

Especially if a compiler is compromised, a "clean" final-image SBOM never guarantees the compiled binary is clean. Assess builder provenance, cache/IAM, and integrity separately.

### 11.3. Distro Packages May Be Backported

If an OS package version string looks old, do not assume it is unpatched. Distro vendors backport fixes and bump release/revision suffixes. When matching CVEs, use exact distro package metadata and official advisories rather than upstream SemVer alone.

## 12. Multi-Platform: Verify Every Image Manifest Individually

### 12.1. Why One SBOM Does Not Cover an Entire Index

Example build:

~~~bash
# Illustrative syntax; requires authorized registry/builder:
docker buildx build --platform linux/amd64,linux/arm64 \
  -t registry.example.org/team/api:training --push .
~~~

The output is an index pointing to two manifests with distinct layers and binaries. Package versions and native libraries can differ by architecture.

**Explicit policy needed**:

1. Inventory the index-level release.
2. Retrieve all platform manifests and real digests.
3. Scan/bind SBOMs per published platform.
4. Verify index/child manifest relationships.
5. Reconcile against platforms actually running on Kubernetes nodes.

### 12.2. Do Not Equate "Same Tag" with "Same Component Set"

Even when two platforms build from the exact same commit and Dockerfile, compiler outputs and OS packages need not be byte-identical or version-identical. Each manifest needs its own SBOM and coverage check.

### 12.3. Scanner Results Must Record Platform

A solid report includes:

~~~text
Release index digest: verified sha256 value
Child manifest digest: verified sha256 value
OS/architecture: linux/arm64
SBOM generator/version: ...
Inventory scope: final merged filesystem
Known limitations: ...
Verification status: PASS/FAIL/REVIEW
~~~

Never use a source directory named `arm64` as a substitute for the platform recorded in the registry manifest.

## 13. A Reproducible Verification Workflow

### 13.1. Workflow Sequence

~~~mermaid
flowchart TD
    I["Input: verified digest + platform"] --> SB["Read SBOM + subject/schema"]
    I --> FS["Inspect actual image files/package DB"]
    I --> B["Inspect build provenance + context"]
    SB --> N["Normalize component identities"]
    FS --> N2["Normalize observed evidence"]
    N --> CMP["Reconcile component-by-component"]
    N2 --> CMP
    B -.-> CMP
    CMP --> TRI["Classify missing/extra/version/scope"]
    TRI --> G{"CI policy pass?"}
    G -->|"Yes"| OK["Approve digest + archive evidence"]
    G -->|"No"| FIX["Investigate, rebuild/rescan or exception"]
~~~

### 13.2. Step-by-Step Procedure

1. **Lock the target:** identify repository, digest, manifest/index, platform, and build run.
2. **Read the SBOM:** verify SPDX/CycloneDX version, producer, subject, timestamp, and generator warnings.
3. **Verify integrity/trust:** if attested, check subject, signature/builder identity per policy; if standalone file, verify auditable binding.
4. **Collect evidence:** OS package DB, language metadata, file/binary inventory, relevant build step history.
5. **Normalize:** package manager, distro, name/version/revision, PURL, architecture, confidence.
6. **Reconcile:** locate exact/equivalent matches and discrepancy categories.
7. **Explain:** evaluate scope (source/builder/final), scanner limits, build drift, and file integrity.
8. **Decide:** apply gates, owners, severity, and exception expiry.
9. **Archive:** digest, platform, SBOM hashes, evidence, tool versions, mismatches, and triage.
10. **Reconcile runtime:** verify workloads actually run the exact image with verified inventory.

### 13.3. Evidence That Must Not Be Missing

| Evidence | Reason |
|---|---|
| Manifest/index digest + platform | Prevents scanning the wrong tag/platform |
| SBOM file hash/attestation reference | Prevents undetected document substitution |
| Generator/version/schema | Explains detection capability and compatibility |
| Package DB snapshot or authorized source record | Provides independent metadata comparison |
| File inventory/hashes of critical binaries | Catches unmanaged components |
| Build provenance, base digest, source commit | Explains software origin |
| Classified mismatch table | Proves discrepancies were evaluated rigorously |
| Exception/owner/expiry | Governs inconclusive cases |
| Deployment `imageID`/digest | Connects verification to production |

**Never place raw secrets, private keys, sensitive image tars, or CI env dumps into tickets.** Store redacted evidence in access-controlled storage.

## 14. Lab A — Reconciling an SBOM Against the Image's Own apk Database

### 14.1. Objective and Prerequisites

This lab inspects an actual package via **two sources**: an SPDX JSON file generated by Syft from the image and the package list read by `apk` inside a container of that same image.

Prerequisites:

- Lab environment authorized for Docker Engine/BuildKit and Syft from approved sources.
- `jq` for inspecting JSON and a Bash-compatible shell.
- Base `alpine:3.20` is an academic example; production must replace it with a verified, supported base image digest.
- Never push lab images or include credentials or customer data in Dockerfiles.
- If no Docker runtime is available, work through as an analytical exercise without fabricating results.

### 14.2. Create a Temporary Directory and Dockerfile

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
LABEL org.example.training="sbom-reconciliation"
RUN mkdir -p /opt/training \
 && printf 'LAB_MARKER_NOT_A_SECRET\n' > /opt/training/marker.txt
USER 10001:10001
CMD ["sh", "-c", "cat /opt/training/marker.txt"]
DOCKERFILE

cat > "$LAB_DIR/.dockerignore" <<'IGNORE'
.git
.env
**/.env
**/.env.*
*.pem
*.key
sbom*.json
IGNORE
~~~

The marker is mock data for testing file inventory. It is **not a package** and need not appear in the SBOM `packages` list.

### 14.3. Build the Image Once

~~~bash
docker build --progress=plain \
  -t local/sbom-reconcile-006:lab "$LAB_DIR"

docker image inspect local/sbom-reconcile-006:lab \
  --format 'Local image ID={{.Id}}'
~~~

This is a **local image ID/config digest**; do not label it a registry manifest digest. Since nothing was pushed, the lab has no registry digest evidence.

### 14.4. Generate an SPDX JSON SBOM from the Exact Image

~~~bash
syft docker:local/sbom-reconcile-006:lab \
  --output "spdx-json=$LAB_DIR/sbom.spdx.json"

# Basic parse and structural check; does not replace full schema validation:
jq -e '.spdxVersion and (.packages | type == "array")' \
  "$LAB_DIR/sbom.spdx.json"

# Inspect a sample of package identities; no sensitive data in lab.
jq -r '.packages[]? | [.name, (.versionInfo // "")] | @tsv' \
  "$LAB_DIR/sbom.spdx.json" | head -n 30
~~~

If your installed Syft version differs in source or output syntax, consult its version-specific help/docs; never alter output manually to claim tool success.

### 14.5. Read the Package List via `apk` from the Same Image

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab apk info -v
~~~

This Dockerfile uses Alpine with `apk`; on other images never assume a package manager is present. The command runs the isolated lab image with networking disabled and minimal privileges. Never `docker run` untrusted images just to inspect metadata; extract and analyze suspect images externally in a proper sandbox.

### 14.6. Pick a Package for Manual Reconciliation

For example, many Alpine builds contain `busybox`; verify the package exists before concluding. If present:

~~~bash
# First command reads OS package DB:
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab apk info -v busybox

# Second command reads Syft-generated SPDX JSON:
jq -r '.packages[]? | select(.name == "busybox") |
  [.name, (.versionInfo // "")] | @tsv' \
  "$LAB_DIR/sbom.spdx.json"
~~~

Record:

| Field | Actual Value to Fill In |
|---|---|
| Image reference | `local/sbom-reconcile-006:lab` |
| Local image ID pre-scan | Output of `docker image inspect` |
| Reconciled package | `busybox` if present, otherwise another package |
| Distro/package DB name & version | Output from `apk` |
| SBOM package name & version | Output from SPDX JSON |
| Exact/equivalent match? | PASS/REVIEW/FAIL with rationale |
| Scanner version and warnings | Tool output |

**Never assume both outputs must match byte-for-byte.** `apk` may concatenate name-version while SBOMs split `name` and `versionInfo`; normalize first. If a package is absent from the SBOM, check scanner outputs/warnings and source/digest before declaring it missing.

### 14.7. Inspect the Separate Marker File

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/sbom-reconcile-006:lab \
  sh -c 'test -r /opt/training/marker.txt && cat /opt/training/marker.txt'
~~~

The marker exists in the final rootfs yet typically **lacks package metadata**. This empirically proves **file inventory** and **package SBOM** are not identical.

### 14.8. Guard Against Tag Drift During the Lab

~~~bash
docker image inspect local/sbom-reconcile-006:lab \
  --format 'Local image ID after scanning={{.Id}}'
~~~

If the image ID changed between checks due to a rebuild of the tag, the SBOM and package DB may refer to two different objects. In an isolated lab, ensure no other job touches the tag and record both IDs to detect races.

### 14.9. Clean Up Only the Exact Lab Files

~~~bash
docker image rm local/sbom-reconcile-006:lab
printf 'LAB_DIR=%s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
# Only after confirming LAB_DIR is this lesson's dedicated temp directory:
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/.dockerignore" \
  "$LAB_DIR/sbom.spdx.json"
rmdir -- "$LAB_DIR"
~~~

If `LAB_DIR` is empty, mispointed, or contains other data, **do not run cleanup**. Never run `docker system prune` or `docker image prune -a` on shared hosts.

## 15. Lab B — Reconciling SBOMs Against Filesystem Contents Unseen by Package DBs

### 15.1. Objective

This lab demonstrates a common fallacy: "If a file is absent from the SBOM package list, the file is not in the image." In reality, **files can exist unmanaged by any package manager**.

### 15.2. Dockerfile with a Small Shell Helper

~~~dockerfile
# LAB ONLY, contains no sensitive data.
FROM alpine:3.20
WORKDIR /app
RUN printf '#!/bin/sh\necho LAB_HELPER_ONLY\n' > /usr/local/bin/training-helper \
 && chmod 755 /usr/local/bin/training-helper
USER 10001:10001
CMD ["/usr/local/bin/training-helper"]
~~~

If authorized to use this lab Dockerfile, build and generate an SBOM using Lab A's workflow.

### 15.3. Two Independent Checks

**Observe the file:**

~~~bash
# IMAGE_REF is the lab image built from the Dockerfile above.
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  IMAGE_REF sh -c 'test -x /usr/local/bin/training-helper && echo FILE_PRESENT'
~~~

**Observe the package list:**

~~~bash
syft docker:IMAGE_REF --output spdx-json=lab-b.spdx.json
jq -r '.packages[]?.name' lab-b.spdx.json | head -n 30
~~~

Output may confirm the helper exists in the filesystem while **no package named `training-helper`** appears in the SPDX package list. If a scanner provides an alternate file/artifact cataloger, record its exact output without forcing absence.

### 15.4. Conclusions to Document

Where should custom files be governed?

- A file inventory recording `path` and `hash`.
- An application component in the SBOM if supported cleanly by tools/formats/policies.
- Provenance documenting the Dockerfile/build step/source of the file.
- Policies verifying file origin and update/revocation procedures.

**Never invent a baseless package version** from `echo LAB_HELPER_ONLY` just to inflate SBOM package counts.

## 16. Lab C — Distinguishing Multi-Stage Builders from Final Runtimes

### 16.1. Problem

In real builds, compilers and test tools typically reside only in builder stages. Comparing a final SBOM directly against a builder image produces false missing/extra noise.

Example:

~~~dockerfile
FROM alpine:3.20 AS builder
WORKDIR /build
RUN mkdir -p /out \
 && printf 'OUTPUT_FROM_BUILDER_LAB\n' > /out/app.txt \
 && printf 'INTERMEDIATE_BUILD_FILE\n' > /build/intermediate.txt

FROM alpine:3.20 AS runtime
WORKDIR /app
COPY --from=builder /out/app.txt /app/app.txt
USER 10001:10001
CMD ["sh", "-c", "cat /app/app.txt"]
~~~

### 16.2. Build Each Target in an Isolated Lab

~~~bash
docker build --target builder \
  -t local/reconcile-builder-006:lab .

docker build --target runtime \
  -t local/reconcile-runtime-006:lab .

syft docker:local/reconcile-builder-006:lab \
  --output spdx-json=builder.spdx.json

syft docker:local/reconcile-runtime-006:lab \
  --output spdx-json=runtime.spdx.json
~~~

Commands assume execution inside the lab directory holding that Dockerfile. Never run in another source repo without confirming context and authorization.

### 16.3. Correct and Incorrect Observations

- `/build/intermediate.txt` exists only in the builder stage and is never copied to final.
- `/app/app.txt` exists in the final stage via `COPY --from=builder`.
- Both stages share the Alpine base, so **package lists may look similar**; differing marker files do not necessarily appear in SBOM package lists.
- If the builder installs extra compilers/dependencies, the builder's package inventory exceeds final, yet cannot serve as runtime inventory.

**Question:** if a builder compiler has a CVE, should we delete the finding because the compiler is absent from the final image? No. Classify it as a **build supply-chain risk** rather than calling it a **runtime package CVE**.

### 16.4. Optional Extended Exercise

In a lab with network access and approved package registries, learners may install **one build-only package** like a compiler or `curl` in the builder stage and rescan both targets. This highlights package differences more sharply, yet run only with controlled repo/package versions in an authorized lab. Not required to complete the core lesson.

## 17. Lab D — Table-Based Reconciliation on Mock Data, Without Docker

### 17.1. Sample Data

Suppose the SBOM and package evidence for **the same mock image** are:

**SBOM input (abbreviated):**

| Ecosystem | Name | Version |
|---|---|---|
| alpine | busybox | 1.36.1-rX |
| alpine | libssl3 | 3.2.1-rX |
| npm | express | 4.19.0 |
| npm | dev-test-tool | 2.0.0 |

**Image evidence input:**

| Source | Name | Version |
|---|---|---|
| apk DB | busybox | 1.36.1-rX |
| apk DB | libssl3 | 3.2.2-rY |
| installed Node metadata | express | 4.19.0 |
| unmanaged file | /usr/local/bin/custom-agent | unknown |

Versions containing `rX/rY` are **mock data**, not real verified Alpine package versions.

### 17.2. Expected Reconciliation Results

| Component | Initial Classification | Follow-Up Step |
|---|---|---|
| busybox | `MATCH_EXACT` | Verify distro/package identity and evidence |
| libssl3 | `VERSION_MISMATCH` | Verify digest, stale SBOM, distro revision |
| express | `MATCH_EXACT` per metadata | Check whether package is intact in final image or bundled |
| dev-test-tool | `SBOM_ONLY` or `SCOPE_MISMATCH` | Check if SBOM pulled in source/dev dependencies |
| custom-agent | `IMAGE_ONLY` at file level | Trace origin, binary identity/hash, provenance |

### 17.3. Advanced Questions

1. If `dev-test-tool` exists only in the source lockfile and is absent from the final image, is that an SBOM bug or a scope difference?
2. If `custom-agent` is only a shell script, must you create a package PURL?
3. If `libssl3` received a backported patch, is upstream version alone enough to evaluate CVEs?
4. If the SBOM table came from `linux/amd64` while evidence came from `linux/arm64`, should every row be classified as a version mismatch?
5. Why should `MATCH_EXACT` never rely solely on `name`?

**Hint:** always align scope/digest/platform before comparing; only accept equivalence with an explicit normalization rule and trusted source.

## 18. Lab E — Reconciling SBOMs Against Images Running in Kubernetes

### 18.1. Objective

Investigation does not stop at the registry. A Pod may still run an **old digest** due to an incomplete rollout, node caching, or rollback. Reconcile verified SBOMs against actual `imageID`s of application, init, and sidecar containers.

Do not create or mutate workloads in this lab; the commands below are **read-only** within authorized namespaces.

### 18.2. Inspection Commands

~~~bash
# Replace namespace and label selector with authorized values.
kubectl -n training get deployments -o wide
kubectl -n training get pods -l app=example-api -o wide
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

# When init containers exist, also inspect their statuses:
kubectl -n training get pods -l app=example-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
~~~

If commands return empty output, check namespace/selector, Pod status readiness, or RBAC restrictions; **never conclude the cluster is not running the image**.

### 18.3. Linking Table

| Source | Fields |
|---|---|
| CI build | Git commit, run ID, output index/manifest digest |
| SBOM | Subject digest, platform, generator, package inventory |
| Registry | Tag→index/manifest mapping and retention |
| Deployment/PodSpec | Declared image reference |
| Running Pod | Container name, actual `imageID`, node architecture |
| Vulnerability result | Component finding bound to digest/platform |

`imageID` may reference a different object type and format than the index digest in PodSpec. Resolve **platform manifests** and digest types rather than doing naive string matching.

### 18.4. Situations to Handle

- App container has verified digest, sidecar lacks an SBOM → **Pod-wide coverage gap**.
- One replica still runs an old digest mid-rollout → do not mark deployment complete.
- Pod manifest uses a tag and runtime pulled a different digest previously → implement inventory keyed by actual resolved digest.
- Runtime `imageID` matches digest, yet SBOM misses a package → inventory gap persists regardless of deployment accuracy.

## 19. Assessing Coverage: Metrics, Confidence, and Evidence Quality

### 19.1. No Single Scanner Achieves "100% Completeness"

One tool may capture every apk DB package while missing manually copied binaries. Another finds binaries yet cannot identify versions. Therefore, **SBOM quality** spans multiple dimensions:

- Exact target digest/platform.
- Valid format and schema.
- Package manager records detected.
- Language dependencies detected.
- Binaries/archives and bundled code examined.
- Relationships/dependency graphs complete relative to goal.
- Unknown/uncertain components recorded.
- Explainable provenance and detection sources.

### 19.2. Measuring Match Rate with the Right Denominator

One metric **valid only over a ground-truth-verified package subset**:

~~~text
Observed package match rate =
  confirmed identity/version matches
  -------------------------------------------------
  observed package identities in the test set
~~~

For instance, if 18 package records from an independently verified apk DB set exist and the SBOM matches 17, that gives `17/18` over **this sample set**. That figure is **not whole-image coverage** and does not prove static binaries were detected. Also track counts of `IMAGE_ONLY`, `SBOM_ONLY`, and `VERSION_MISMATCH` by category.

### 19.3. False Positives and False Negatives

- **False negative:** real in-scope component missed or misidentified by the tool.
- **False positive:** tool reports a component absent from final-image scope or misidentifies a file as the wrong package.
- **Ambiguous:** insufficient evidence to prove presence/absence. Never force all ambiguities into false positives just to meet KPIs.

For images lacking a package DB, an empty package list may represent a **coverage issue**, not necessarily "no software".

### 19.4. Assessing by Image Profile

| Image Profile | Supplemental Evidence to Inspect |
|---|---|
| Alpine package image | apk DB, filesystem paths, package revisions |
| Debian/Ubuntu | dpkg status/installed records, distro revisions |
| UBI/RHEL/RPM | RPM database, architecture/release |
| Java service | OS packages, JAR archives/nested dependencies |
| Node/TypeScript bundle | Source lockfile, installed metadata, bundled output |
| Python wheel app | Installed distribution metadata, wheel origins |
| Static Go binary | Build info/modules/source SBOM and provenance |
| Distroless/minimal | External OCI filesystem scanners, source/binary evidence |
| Multi-platform | Separate child manifests and per-platform inventories |

Never apply one package-count threshold across all profiles.

## 20. Building a CI Gate That Validates SBOMs Instead of Only Generating Them

### 20.1. Ideal Pipeline

~~~mermaid
flowchart TD
    C["Source + reviewed Dockerfile"] --> BUILD["Build one immutable release artifact"]
    BUILD --> D["Capture manifest/index digest + platforms"]
    D --> SBOM["Generate/verify SBOM for exact image"]
    D --> OBS["Observe OS DB + language + binary evidence"]
    SBOM --> REC["Normalize and reconcile"]
    OBS --> REC
    REC --> TRI["Classify exceptions, severity and coverage"]
    TRI --> POLICY{"Quality and security gates pass?"}
    POLICY -->|"Yes"| PROM["Sign/approve/promote same digest"]
    POLICY -->|"No"| BLOCK["Quarantine/rebuild/review"]
    PROM --> DEP["Deploy by digest, verify runtime imageIDs"]
~~~

**One output image, one consistent subject identity.** If the pipeline rebuilds after SBOM generation, creating a new digest, rerun all gates and evidence bindings. Never transfer A's SBOM onto B solely because both share a tag.

### 20.2. Recommended Verification Policy

~~~yaml
# Illustrative PSEUDO-POLICY, NOT directly applicable to CI/Kubernetes.
sbom_reconciliation_policy:
  subject:
    require_manifest_digest: true
    require_platform: true
    reject_tag_only_attestation: true
    verify_image_id_and_digest_types: true
  sbom:
    allowed_formats: [spdx-json, cyclonedx-json]
    validate_schema_and_generator: true
    verify_subject_digest: true
    record_detection_limitations: true
  observations:
    use_os_package_database_when_available: true
    inspect_language_metadata: true
    inspect_custom_binaries_and_archives: true
    distinguish_rootfs_and_historical_layers: true
    verify_all_published_platforms: true
  reconciliation:
    normalize_per_ecosystem: true
    classify_missing_and_extra: true
    classify_version_and_scope_mismatch: true
    require_evidence_for_equivalent_versions: true
    require_owner_and_expiry_for_exceptions: true
  release:
    fail_on_subject_mismatch: true
    fail_on_unreviewed_critical_unknown_component: true
    retain_redacted_evidence: true
    promote_exact_approved_digest: true
~~~

These keys represent a **governance model**, not a concrete product schema. Translate them into tested rules with owners tailored to your CI platform, scanners, registries, and admission controllers.

### 20.3. Gates That Should Block Immediately

| Situation | Suggested Default Decision | Rationale |
|---|---|---|
| Wrong SBOM subject digest | BLOCK | Cannot tell if inventory matches released image |
| Unreadable/missing SBOM | BLOCK if required by release policy | No verifiable evidence |
| Scanned amd64 only when release includes arm64 | BLOCK or withhold unapproved platform | Incomplete coverage |
| Unexplained version mismatch on critical package | BLOCK/REVIEW per risk policy | Likely stale inventory or bad CVE triage |
| Executable file from unknown origin | REVIEW/BLOCK by risk tier | Potentially unmanaged software |
| Builder-only dependency absent from final SBOM | Do not auto-BLOCK | Address via separate builder supply-chain policy |
| Marker file absent from package list | Do not auto-BLOCK | Package SBOM is not a full file listing |
| Evidence-backed alias normalization difference | PASS after recording rule | Difference does not reflect inventory error |

### 20.4. Scanners Must Be Trusted Pipeline Components

Verify:

- Tool distribution/installer checksums and signatures.
- Version pinning and update policy.
- Cataloger configurations, excluded paths, and layer scopes.
- Logging to ensure raw secrets are never written.
- Permissions of builders, caches, registries, and artifact stores.
- Verification of report/attestation subjects.

If a scanner is compromised, a "schema-valid" SBOM can deliberately drop packages or inject false claims.

## 21. SBOM Attestations, Signatures, and Provenance: Checking All Three

### 21.1. An SBOM Does Not Authenticate Itself

An SBOM file containing package names is data to inspect. To trust that evidence, know **who created it**, **from which artifact**, **with which toolchain**, and **whether it changed**.

| Evidence | Answers | Does Not Prove on Its Own |
|---|---|---|
| SBOM | Package/component inventory | All packages were detected |
| SBOM attestation | Inventory linked to subject via statement | Subject/signature verified unless checked |
| Provenance | Inputs, builder, and process that built it | Build lacks backdoors |
| Signature | Which identity signed image/evidence per trust policy | Contents lack CVEs or secrets |
| CVE scan | Advisories relevant to inventory | Runtime exploitability in all cases |
| Runtime inventory | Which digest is actually running | Package list is complete |

### 21.2. The "Syntactically Valid SBOM, Wrong Subject" Problem

Suppose an attestation states subject digest `A`, while CD deploys digest `B`. A valid signature on statement `A` cannot prove `B` was inventoried. Gates must verify identity bindings.

When registries use multi-manifest indexes, clarify whether attestations bind to the index or individual manifests/platforms. An index-subject attestation does not prove the cataloger scanned **every** platform; verify scan scope and attached evidence.

### 21.3. Store Reports Under Access Control

SBOMs can reveal private package names, internal paths, image layers, and versions. Never publish full reports publicly without a disclosure policy. Mismatch reports may need hashes, paths, and origins, yet **never attach raw credentials, malicious binaries, or sensitive image tars** to open PRs.

## 22. SBOMs and CVE Scanning: How Discrepancies Skew Risk

### 22.1. Missing Package → Missed Advisory

If a real library exists in the final image yet is absent from the SBOM, SBOM-only CVE queries can miss the vulnerability. Never equate "zero findings" with safety when inventory quality is lacking.

### 22.2. Extra Package → Noise

If a source SBOM lists test-only dependencies absent from the final image, CVE scanners generate alerts unrelated to runtime attack surface. It may still represent a **build supply-chain** issue, requiring environment-accurate classification.

### 22.3. Version Mismatch → Wrong Patch Status

For example, the SBOM lists an older version while the image installed a patched distro version, or vice versa. Inspect full package revisions, vendor advisories, and digests. If scanners use upstream-only mappings, handle backports and VEX/exceptions from authoritative sources rather than dropping findings arbitrarily.

### 22.4. Runtime Reachability Differs from Inventory

Even an accurately cataloged package may be:

- Uninvoked in active execution paths.
- Present at runtime yet blocked by file permissions or LSMs.
- Invoked only via plugins or dynamic loading.
- Exposed over a critical network endpoint.

Reachability/exploitability depends on actual context; **never delete a package from an SBOM** claiming it is unused. When issuing VEX, statements must carry exact issuers, rationales, scopes, expiry/reviews, and subjects.

## 23. Triaging Conflicts Between SBOMs and Images

### 23.1. Step 1: Never Edit SBOMs by Guesswork

When a mismatch appears, the wrong reaction is opening the JSON to edit versions to match the DB, or deleting unfound components. That destroys evidentiary provenance and can hide vulnerabilities.

Prefer:

1. Verify the SBOM targets the exact digest, platform, and build.
2. Verify independent evidence sources target the exact image.
3. Inspect both tools' versions, scopes, and warnings.
4. Classify mismatches using ecosystem rules.
5. If a package was genuinely missed, fix/reconfigure the generator or add a **provenance-backed supplemental inventory**; never hand-edit original output and claim it came from the tool.

### 23.2. Step 2: Assess Technical Root Causes

| Possible Cause | Symptom | Action |
|---|---|---|
| Stale SBOM | SBOM timestamp/subject differs from image | Regenerate on exact digest and re-gate |
| Wrong platform | OS/arch or child digest mismatch | Select exact manifest; scan remaining platforms |
| Source-vs-image mix | Dev/test packages only in SBOM | Separate scopes before comparing |
| Missing scanner cataloger | DB lists package, SBOM omits it | Enable/switch cataloger; file tool issue |
| Missing package DB | Distroless/static image lacks DB | Add source/binary/provenance analysis |
| Package rename/alias | Different PURL/name, logically equivalent version | Establish evidence-backed normalization rules |
| Distro backport | Full release differs from upstream mapping | Consult vendor advisory |
| Overwritten file | DB records package, hash/file differs | Investigate Dockerfile, integrity, tampering |
| Unmanaged download | Binary from curl/ADD/COPY lacks package entry | Verify origin/hash and add component evidence |
| Malicious pipeline | Digest drift, forged evidence, rogue publisher | Incident response; inspect builders/caches/registries |

### 23.3. Step 3: Responding to Supply-Chain Risks

If unexplained unmanaged executables, subject digest mismatches, or signs of forged evidence appear:

- Block promotion/deploy per policy.
- Freeze/preserve scan evidence and registry manifests.
- Verify CI identity, build logs, cache inputs, base image digests, and commits.
- Inspect registry audit/pull/push events and mirrors.
- If credential compromise is suspected, rotate/revoke per runbook.
- Rebuild from clean inputs using a trusted builder; generate and verify new SBOMs and digests.
- Confirm runtime workloads migrated to approved digests.

Never unpack or run suspicious binaries on production hosts for a "quick check."

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "If the SBOM parses as valid JSON, it is accurate." | Schema validity differs from matching the right artifact and complete components. |
| "Source SBOM equals container image SBOM." | Runtime OS/base packages and compiled outputs may differ. |
| "Same tag means same image." | Tags are mutable; record digests. |
| "Local Docker image ID is always the registry manifest digest." | Image ID typically reflects config; manifest/index digests are distinct objects. |
| "One amd64 SBOM covers a multi-platform index." | Manifests may hold different package sets. |
| "Package manager databases are absolute truth." | Files can be overwritten or copied outside package managers. |
| "Every executable file must have a package entry." | File inventory and package inventory are distinct. |
| "Absent from SBOM means absent from image." | Scanners can miss items or lack metadata. |
| "An SBOM with more packages is always better." | May include dev/build dependencies and duplicates. |
| "Builder package CVEs mean production runs them." | Separate build supply-chain risk from final runtime inventory. |
| "A package removed in a newer layer stays a runtime component." | Final filesystem differs from historical layer contents; retained bytes pose separate leakage risks. |
| "Distroless lacks a shell, so SBOM scanning is impossible." | Use external scanners reading image filesystems/metadata. |
| "A signed SBOM means zero backdoors." | Signatures verify identity/integrity per trust policy, not content safety. |
| "Different scanner outputs mean one is definitely broken." | Scopes/catalogers and normalization can differ; investigate. |
| "New CVEs require rebuilding just to see impact." | Re-evaluate digest-bound SBOMs against new vulnerability intelligence, then patch as needed. |
| "PodSpec specifies a digest, so all Pod containers are inventoried." | Verify init, sidecars, actual `imageID`s, and an SBOM per image. |

## 25. Comprehensive Scenario Exercises

### Scenario 1 — Package Exists in apk DB Yet Missing from SBOM

The final image holds `libxml2` in the apk DB; the scanner omits it.

**Handling:** verify same digest/platform, inspect scanner warnings/cataloger support, check package entry and normalization. If genuinely missing, block per policy, update scanner/config, or supply supplemental evidence.

### Scenario 2 — SBOM Lists an npm Dev Dependency Absent from Image

A pipeline treats a `package-lock.json` SBOM as the final image SBOM.

**Handling:** this is a scope mismatch. Generate an SBOM from the final image, keep source SBOMs separate, and never equate build-time software with runtime packages.

### Scenario 3 — Binary `COPY`ed to `/usr/local/bin`

The SBOM is valid, the apk DB lacks a matching package, yet `custom-helper` exists on the filesystem.

**Handling:** do not assume scanner failure; this is likely an unmanaged artifact. Record file hash, build provenance, origin, publisher, and optionally declare a supplemental component per policy.

### Scenario 4 — Signed SBOM for Digest A While CD Deploys Digest B

Signature verification passes, yet the subject mismatches.

**Handling:** reject. Enforce subject/image digest checks, block B, and generate/attach evidence for B.

### Scenario 5 — Scanner Reports Few Packages on a `scratch` Image

The final image holds a static Go binary; the SBOM lists minimal entries or zero OS packages.

**Handling:** never claim "no dependencies." Add source module SBOMs, Go build info/binary inspection, and provenance, documenting scanner gaps.

### Scenario 6 — Multi-Arch Release Scanned on One Platform Only

Both `amd64` and `arm64` are published, yet the SBOM was generated on an `amd64` laptop.

**Handling:** scan/reconcile corresponding manifests and bind to the release index. Never interpolate package sets across architectures.

### Scenario 7 — Package DB Says X, File Hash Differs

A library belonging to package X was overwritten by a `COPY` instruction in the Dockerfile.

**Handling:** classify `EVIDENCE_CONFLICT`, investigate file origin, integrity, and build steps; potentially declare a custom binary component and re-check CVE matching.

### Scenario 8 — Rootfs Lacks File, Older Layer Retains It

A config file containing a token was deleted in the final Dockerfile stage.

**Handling:** separate runtime inventory from historical layer leakage. Rotate/revoke potentially exposed secrets, rebuild cleanly, and check registries/caches/mirrors; never treat file deletion as credential revocation.

### Scenario 9 — Vulnerability Scan Finds Nothing

A scanner reports zero findings, yet an executable remains unidentified.

**Handling:** insufficient inventory; zero findings do not prove zero CVEs. Perform artifact/binary analysis and establish trusted origin.

### Scenario 10 — Rollback to an Older Digest

Production rolls back to a previously approved digest whose SBOM and risk exceptions have expired.

**Handling:** re-evaluate the SBOM against current vulnerability intelligence; validate policy against the old digest instead of treating past approvals as perpetual.

### Scenario 11 — Sidecar Image Outside Scope

The app SBOM is verified, while the sidecar lacks an SBOM.

**Handling:** complete workload inventory and enforce gates across every deployed container image, including init containers.

### Scenario 12 — Two Scanners Disagree

Syft reports package P; a second scanner omits it on the same image digest.

**Handling:** compare tool versions, data sources, catalogers, scan scope, package namespaces, PURLs, platforms, and warnings. Never crown one output as absolute truth blindly.

### Quick Check Questions

1. Can an SBOM be syntactically valid yet describe the wrong target? **Yes**, if tag/digest/platform diverge.
2. Must a custom shell script appear as an SPDX package? **No**; distinguish files from packages.
3. Does the apk DB prove every binary file matches the original installed bytes? **No**; integrity evidence is required.
4. Can builder-stage packages be compared directly against a final SBOM? **No**, without scope adjustment.
5. Should SBOM JSON be hand-edited to match guessed versions? **No**.
6. How does a package present in an image yet missing from the SBOM affect CVE scanning? **Creates false-negative risk**.
7. Why know whether a scanner inspects historical layers or merged rootfs? **Different scopes and assessment goals**.
8. Can a digest-bound SBOM evaluate new CVEs without rebuilding? **Yes**, if coverage is adequate.
9. When runtime `imageID` differs from the index digest string, is it always drift? **No**; verify object type and platform manifest.
10. Does signing an SBOM automatically make its component list complete? **No**.

## 26. Pre-Release SBOM Reconciliation Checklist

### Scope and Artifact Identity

- [ ] Exact repo, index/manifest digest, platform, and build run recorded.
- [ ] Tag, image ID, config digest, manifest digest, and index digest distinguished.
- [ ] SBOM subject points to the exact artifact built and queued for deployment.
- [ ] Multi-platform releases have inventory/validation for every published child manifest.
- [ ] Two separate build outputs are never used for SBOM and release without matching digests.

### SBOM Validity and Trust

- [ ] SPDX/CycloneDX schema validated for the exact version.
- [ ] Generator, version, scan timestamp, and warnings archived.
- [ ] Attestations/signatures/provenance verified per policy when required.
- [ ] Reports stored with hashes, subject bindings, and appropriate access controls.
- [ ] No secrets or sensitive raw paths exposed beyond authorized scope.

### Actual Component Verification

- [ ] OS package databases (apk/dpkg/rpm) inspected where present, with distro revisions recorded.
- [ ] Language package metadata and source/lockfiles checked appropriately.
- [ ] Custom binaries, archives, and unmanaged paths inspected.
- [ ] Static/bundled code backed by supplemental evidence and coverage notes.
- [ ] File inventory, package inventory, and provenance kept distinct.
- [ ] Integrity/hashes and build steps checked if file tampering is suspected.
- [ ] Final runtime rootfs separated from historical layers and builder caches.

### Reconciliation and Decisions

- [ ] Package identities normalized by ecosystem, namespace, version/revision, and architecture.
- [ ] Every `SBOM_ONLY`, `IMAGE_ONLY`, and `VERSION_MISMATCH` classified with evidence.
- [ ] Version aliases/equivalences backed by reviewed normalization rules.
- [ ] Unknown components assigned owners, risk levels, and deadlines.
- [ ] CI gates never pass merely on SBOM file presence without subject/content checks.
- [ ] Exceptions have approvers, rationale, scope, expiry, and review cadence.
- [ ] Original SBOMs never hand-altered to mask mismatches.

### Deployment and Operations

- [ ] Registry stores retrievable artifacts/evidence under retention governance.
- [ ] CD deploys the exact gate-approved digest without silent rebuilds/retags.
- [ ] Kubernetes `imageID`s across app, init, and sidecars reconciled against inventory.
- [ ] SBOMs queryable by digest whenever new CVEs are disclosed.
- [ ] Non-root, capabilities, seccomp/LSM, secrets, and runtime monitoring remain enforced.
- [ ] Triage runbooks exist for inventory mismatches or suspected supply-chain compromise.

## 27. Report Quality Assessment Exercise

A practice submission should deliver more than two package lists. Reports should cover:

| Criterion | Passing Standard |
|---|---|
| Identity | Records exact local image ID, registry digest if applicable, platform, and object type |
| Reproducibility | Includes lab Dockerfile, tool versions, and read-only commands used |
| SBOM | Real generator-produced SPDX/CycloneDX file, never hand-crafted fake files |
| Package evidence | Includes package DB/metadata output from the exact image |
| File evidence | Demonstrates files present without necessarily being packages |
| Normalization | States rules comparing package name/version/revision/ecosystem |
| Classification | Documents matches/mismatches and explains each notable case |
| Completeness | Identifies packages/binaries/profiles scanners cannot prove |
| Security | No real tokens; never executes untrusted images on production hosts |
| Verdict | PASS/REVIEW/BLOCK per policy with evidence, owner, and follow-up actions |

A strong report distinguishes **what was proven** from **what remains unverified**. For example: "`busybox` matches the apk database of local image ID X" is properly scoped; "the SBOM detects 100% of software across all images with this tag" overreaches lab evidence.

## 28. References

Tools and syntax evolve across versions; verify against your organization's currently approved documentation:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, indexes, configs, layers, digests, and whiteouts.
2. [SPDX Specifications](https://spdx.dev/specifications/) — package, document, and relationship identification.
3. [CycloneDX Specification](https://cyclonedx.org/specification/) — component identities, dependencies, and BOM metadata.
4. [Package URL specification](https://github.com/package-url/purl-spec) — PURL standard and qualifiers.
5. [Anchore Syft](https://github.com/anchore/syft) — generating SBOMs from images, packages, catalogers, and output formats.
6. [Syft documentation](https://oss.anchore.com/docs/) — image sources, catalogers, layer scopes, and versioned output syntax.
7. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM/provenance and storage caveats.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image configs and local identity.
9. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — build history and `CreatedBy` metadata.
10. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — builder/final scopes.
11. [Docker — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — image indexes, manifest descriptors, and platforms.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, tags, digests, and pull behavior.
13. [Kubernetes — Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — containers, init containers, and workloads.
14. [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — complementary runtime hardening.
15. [OpenSSF SLSA](https://slsa.dev/) — build provenance, trust, and supply-chain integrity.
16. [Sigstore/Cosign documentation](https://docs.sigstore.dev/) — verifying signatures/attestations against identity policies.
17. [CISA — SBOM resources](https://www.cisa.gov/sbom) — principles of SBOM governance and software supply chains.

## 29. Summary: Inventory Has Value Only When Reconciled Against Running Bytes

**Reconciling an SBOM against actual components in an image** is not "compare two package lists and demand 100% identity." It is building scoped evidence across **package databases, language metadata, image filesystems, binary/archive analysis, OCI digests, and build provenance** to answer reliably:

1. **Right target?** Do the SBOM and inspection sources match the same image digest, platform, stage, and release time?
2. **Right scope?** Source dependencies, builder tools, final rootfs, and historical layers are separate layers—never conflate them.
3. **Right identity?** Are package names/versions/revisions, distros, PURLs, architectures, and vendor patches normalized properly?
4. **Known blind spots?** Manually copied files, static binaries, shaded archives, altered package DBs, and unscanned multi-arch images must be documented.
5. **Trustworthy and operable?** Are SBOM subjects/signatures/provenance and CI gates verified, and do Kubernetes workloads run the exact verified digest?

In **DEVSECOPS_CONTAINER_SECURITY**, the ultimate goal is **transforming SBOMs from auto-exported files into verifiable inventory evidence that explains discrepancies, drives CVE triage, and supports incident response on the actual container images distributed and operated**.
