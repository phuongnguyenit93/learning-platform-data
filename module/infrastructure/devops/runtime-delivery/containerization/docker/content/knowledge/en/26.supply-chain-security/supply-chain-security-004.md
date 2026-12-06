# Software Bill of Materials (SBOM) for Dependency Inventory

## Learning objectives

After this lesson, you will be able to:

- Explain what a **Software Bill of Materials (SBOM)** is, which items are inventoried, and why an inventory must bind to **a specific software/image at a specific point in time**.
- Distinguish an SBOM from a **lockfile**, **vulnerability scan**, **VEX**, **image signature**, **provenance attestation**, and **runtime inventory**.
- Read key fields: SBOM author, supplier/producer, package name, version, ecosystem type, identifier (`purl`/CPE), checksum, license, dependency relationships, and creation timestamp.
- Understand how SPDX and CycloneDX represent packages/components/relationships, as well as why **having a JSON file** does not mean the inventory is complete or accurate.
- Determine the scope of **OS packages**, **application dependencies**, direct/transitive dependencies, manual binaries, multi-stage builds, and multi-architecture images.
- Know how to generate a Docker image SBOM using **Docker Scout**, **Syft**, or **BuildKit SBOM attestation**, along with the prerequisites for each tool and image store.
- Build a small lab Dockerfile with an explicit Python dependency, generate SPDX/CycloneDX inventories, inspect metadata, and cross-check against packages actually present in the image.
- Design workflows for storing, identifying, updating, comparing, and querying SBOMs when new CVEs or release changes occur.
- Evaluate SBOM quality by **coverage, completeness, accuracy, freshness, and linkage to image digest**, rather than judging solely by package count.
- Apply CI/CD steps and release policies for dependency inventory without leaking secrets or equating an SBOM with proof of completely safe software.

## 1. What question does an SBOM answer?

A Docker image is typically assembled from multiple sources:

- Base image containing OS libraries and runtime tools.
- Dependencies installed via `apk`, `apt`, `pip`, `npm`, Maven, Gradle, or other tools.
- Application code and binaries compiled by the development team.
- Libraries bundled inside JARs, wheels, `node_modules`, or statically linked binaries.
- Files copied from build stages, CI-generated artifacts, or components provided by third-party vendors.

When an alert arrives saying “library X has a new vulnerability”, the first question is usually: **Which releases and environments contain X?**

If an organization only records:

~~~text
service = payment-api
image = registry.example.org/team/payment-api:prod
~~~

that information is insufficient: the `prod` tag can be repointed to another image, and operators do not know which packages went into the image.

An SBOM is a **structured, machine-readable inventory** describing software components and their relationships inside an artifact/product. It helps answer:

1. **What do we have?** Packages, versions, identifiers, and who supplied each component.
2. **Where does it live?** Image digest, application, service/release, CPU/OS platform.
3. **How does it relate to other components?** Direct/transitive, contains, depends on.
4. **When a new alert arrives, who needs to act?** Owner, deployment, versions containing the relevant dependency.
5. **What needs to be checked next?** CVEs, licenses, origin, exploitability, patches.

**An SBOM is inventory data, not a conclusion that the software is safe.**

## 2. Visualizing where SBOM fits in the Docker supply chain

~~~mermaid
flowchart LR
    SRC["Source + lockfiles"] --> BUILD["Dockerfile / BuildKit"]
    BASE["Base image"] --> BUILD
    DEP["OS and app packages"] --> BUILD
    BUILD --> IMG["OCI image + digest"]
    BUILD --> SBOM["SBOM per artifact/platform"]
    IMG --> REG["Registry"]
    SBOM --> REG
    REG --> DEPLOY["Deploy / runtime inventory"]
    SBOM --> INDEX["Inventory / policy / CVE matching"]
    DEPLOY --> INDEX
    ADV["Security advisories / VEX"] --> INDEX
    INDEX --> OWNER["Owner triage + remediation"]
~~~

An SBOM can be generated at **build time** or by **scanning an existing artifact**. Each method has different strengths:

- **Build-time:** captures extra context on build stages and dependencies used to produce the artifact, if the scanner/configuration collects it.
- **Artifact-time:** inspects the contents of an already packaged image, useful when receiving images from vendors.
- **Runtime inventory:** connects image digests to active deployments/services; not always equivalent to an image SBOM.

A good inventory schema connects three keys: **component identity → image digest/platform → deployment/owner**.

## 3. An SBOM is not a package list from a single command

You can run:

~~~bash
docker run --rm alpine:3.21 apk info
~~~

This command lists packages recognized by the Alpine package manager **inside that container**. It is helpful, yet it may miss:

- Python packages installed via pip.
- Binaries `COPY`ed directly from another stage.
- Libraries inside executables/JARs with separate metadata.
- Statically linked dependencies.
- Packages placed via manual paths without registering with a package manager.
- Dependencies required to **build** the image that do not exist in the final stage.

A dedicated SBOM generator combines multiple catalogers to detect different package types. Still, **no scanner automatically guarantees finding every component**, especially if binaries have stripped metadata or were copied without identifying info.

### An inventory typically has multiple layers

| Layer | Examples | Detection source |
| --- | --- | --- |
| OS packages | `musl`, `busybox`, `openssl`. | `apk/dpkg/rpm` metadata, file patterns. |
| Language packages | `requests`, `idna`, `log4j`, `lodash`. | pip metadata, lockfiles, JAR/POM, npm metadata. |
| Native binaries | Internal executables, `*.so` libraries. | File analyzers, build metadata, binary/source mapping. |
| Build tools | Compilers, linkers, test/build plugins. | Build-stage scans, CI/source manifests. |
| Application source | First-party code and modules. | Source manifests/build provenance, sometimes declared separately. |
| External services | SaaS APIs, managed DBs. | Separate inventory/service graphs; standards support describing services, though image scanners cannot auto-detect them all. |

**Do not confuse “absent from the SBOM” with “definitely absent from the product”.**

## 4. Scope must be defined before inventorying

For example, a single `order-api` repository can produce:

~~~text
Source repository
├── web image (python runtime)
├── worker image (ffmpeg + app)
├── builder image (compiler, test tools)
└── deployment (web + worker + database)
~~~

If asked for “the SBOM of order-api”, clarify:

- **Which image?** Web, worker, build stage, or the entire product suite?
- **Which version?** Image tag, manifest digest, commit, release?
- **Which platform?** `linux/amd64`, `linux/arm64`, or multi-platform image index?
- **Which components?** Final runtime, build-time dependencies, source/transitive dependencies?
- **Which point in time?** Scanned during build, after push, or after image updates?

### A runtime image SBOM does not replace a full-system SBOM

An API image does not contain a PostgreSQL server if the DB runs in **a separate container**. If you only scan the API image, PostgreSQL is **not a package inside the API image**, even though the application system depends on the DB to function.

A system inventory can **aggregate multiple artifact SBOMs** and service/deployment relationships; never edit the API SBOM to claim “API contains PostgreSQL” just because the two services exchange data.

## 5. SBOM, lockfile, vulnerability scan, VEX, provenance, signature

| Artifact | Primary question | Cannot replace |
| --- | --- | --- |
| **SBOM** | Which components/dependencies are recorded in the artifact? | CVE scanning, authenticity, proof of proper build. |
| **Lockfile** | Dependency graph/versions chosen by resolver at install/build time. | Accurate inventory of final image contents, OS packages, manually copied files. |
| **Vulnerability scan** | Do specific components match any known advisories/CVEs? | Proof that all bugs were found or are exploitable. |
| **VEX** | Vendor/analyst declares impact/exploitability status of a CVE for a product. | A complete SBOM or automatic proof of harmlessness. |
| **Build provenance** | Who/what, from which source and process, created the artifact? | A full dependency list if no SBOM is present. |
| **Digital signature** | Does the signature match content/identity and a trusted key? | Proof that content is safe or inventory is complete. |
| **Runtime inventory** | Which artifact is actually running in which environment? | Package list if not linked to an SBOM. |

**Three statements to keep separate:**

1. `SBOM shows package X is present`.
2. `Scanner reports X may relate to CVE-Y`.
3. `Operations verifies whether this release is affected and must be remediated`.

They belong to **one analysis chain**, not three ways of saying the same thing.

## 6. Minimum fields for dependency inventory

A useful inventory generally needs:

| Information group | Question/value | What to watch out for |
| --- | --- | --- |
| **SBOM author/creator/tool** | Who/which organization or tool created this file? | Tool and software producer may differ. |
| **Created timestamp** | When was it generated? | Not the release date of every package. |
| **Primary artifact** | Which image/application does the SBOM describe? | Bind to image digest and platform. |
| **Supplier/producer** | Who supplied/packaged the component? | Not always the app author or SBOM creator. |
| **Component name + version** | What is the package name and version? | Needs namespace/ecosystem to avoid name collisions. |
| **Unique identifier** | PURL, CPE, SPDX ID, BOM ref, SWID... | Each solves a different identity problem. |
| **Relationship** | What does the parent contain; what depends on what? | Graph edges may be missing when scanners cannot infer them. |
| **Checksum/hash** | Which file/package/artifact shares the same content? | Not all packages have checksums; do not confuse with manifest digest. |
| **License info** | What license is declared, detected, or concluded? | Do not infer legal compliance from a single license string alone. |
| **Scope/completeness** | Where did data come from, and what is known missing? | “Unknown” should be recorded rather than fabricated. |

CISA/NTIA SBOM recommendations emphasize component identifiers, author, timestamp, and relationships; real SBOM standards can carry **many more fields** depending on purpose. See references at the end of the lesson.

## 7. SPDX and CycloneDX: two common formats

Both **SPDX** and **CycloneDX** are standards capable of representing component inventories and relationships, yet they have different models, profiles, and ways of expressing data.

| Criterion | SPDX | CycloneDX |
| --- | --- | --- |
| Organization/ecosystem | Linux Foundation SPDX project; ISO/IEC 5962 standard. | OWASP + Ecma International (ECMA-424). |
| Scope | Packages, files, snippets, relationships, licenses; extended profiles in SPDX 3.x. | Components, services, dependency graphs, vulnerabilities, compositions, metadata, and other BOM types. |
| Common form in Docker tools | SPDX **2.3 JSON** from many current scanners/BuildKit. | CycloneDX **JSON** with tool-supported schema version. |
| Internal identifiers | `SPDXID`, relationships. | `bom-ref` and `dependencies[].ref`. |
| When receiving a file | Check `spdxVersion` and matching schema. | Check `bomFormat` + `specVersion` and schema. |

At the time of writing, **SPDX 3.0** has been released and **CycloneDX 1.7** has a specification. Still, specific tools may **export/import SPDX 2.3 or CycloneDX 1.5/1.6**. Do not force a scanner output into a “latest version” simply by editing the version string in JSON.

### Choose the format based on the consumer

If internal governance systems read SPDX 2.3, produce valid SPDX 2.3 and record the tool version. If another system uses CycloneDX JSON, export the CycloneDX version supported by that parser. **Which format is better** depends on interoperability, required data exchange, receiving systems, and organizational policy—not just the standard's name.

Official sources: [SPDX Specifications](https://spdx.dev/use/specifications/), [CycloneDX Specification Overview](https://cyclonedx.org/specification/overview/).

## 8. Reading an SPDX 2.3 JSON snippet

The following snippet is **simplified to explain field meanings**, not a complete SBOM ready to ship in a release:

~~~json
{
  "spdxVersion": "SPDX-2.3",
  "SPDXID": "SPDXRef-DOCUMENT",
  "name": "example-app-image",
  "creationInfo": {
    "creators": ["Tool: example-scanner"],
    "created": "2026-11-30T00:00:00Z"
  },
  "packages": [
    {
      "name": "idna",
      "SPDXID": "SPDXRef-Package-idna",
      "versionInfo": "3.10",
      "downloadLocation": "NOASSERTION",
      "filesAnalyzed": false,
      "licenseConcluded": "NOASSERTION"
    }
  ],
  "relationships": [
    {
      "spdxElementId": "SPDXRef-DOCUMENT",
      "relationshipType": "DESCRIBES",
      "relatedSpdxElement": "SPDXRef-Package-idna"
    }
  ]
}
~~~

Meanings:

- `spdxVersion` tells consumers which structure to parse.
- `SPDXID` identifies an object **inside the SPDX document**; it does not replace an image digest or PURL.
- `name` + `versionInfo` describe a specific package.
- `relationships` includes types like `DESCRIBES`, `CONTAINS`, and `DEPENDS_ON` to link objects.
- `NOASSERTION` means no assertion is made under the standard's semantics; do not interpret it as “has no license” or “has no dependencies”.

**Do not copy this illustration as a real SBOM:** Validity requires other mandatory fields (such as `dataLicense`, `documentNamespace`, and standard metadata) plus consistent IDs/relationships. Use SBOM export tools and proper schema validators.

## 9. Reading a CycloneDX JSON snippet

A **condensed illustrative diagram**:

~~~json
{
  "bomFormat": "CycloneDX",
  "specVersion": "1.6",
  "version": 1,
  "metadata": {
    "component": {
      "type": "application",
      "name": "sbom004-demo",
      "version": "1.0",
      "bom-ref": "app"
    }
  },
  "components": [
    {
      "type": "library",
      "name": "idna",
      "version": "3.10",
      "purl": "pkg:pypi/idna@3.10",
      "bom-ref": "pkg:pypi/idna@3.10"
    }
  ],
  "dependencies": [
    {
      "ref": "app",
      "dependsOn": ["pkg:pypi/idna@3.10"]
    }
  ]
}
~~~

Key distinctions:

- `metadata.component` describes the **primary component** of the BOM.
- `components[]` are the recorded components.
- `bom-ref` is an internal identifier referenced by relationships.
- `purl` identifies the package within its ecosystem.
- `dependencies[]` represents the dependency graph if the BOM creator has that data.

In real-world BOMs, **missing `dependencies`** does not automatically mean the application has no package dependencies. The scanner may simply know the components without knowing all edges.

## 10. PURL identifiers: package name alone is not enough

A Package URL (PURL) has the form:

~~~text
pkg:<type>/<namespace>/<name>@<version>?<qualifiers>#<subpath>
~~~

The `namespace`, `version`, `qualifiers`, and `subpath` parts follow rules per package type and do not always appear.

Examples:

~~~text
pkg:pypi/idna@3.10
pkg:npm/lodash@4.17.21
pkg:maven/org.apache.commons/commons-lang3@3.14.0
pkg:deb/debian/curl@7.50.3-1?arch=i386&distro=jessie
~~~

These PURL strings only illustrate structure and **do not assert that those specific versions have been verified safe**. Each ecosystem has its own name/version normalization rules.

**Why do identifiers matter?**

- `log4j` in Maven, `log4js` in npm, and a similarly named package in another distro must not be treated as the same artifact.
- OS packages may have backported patches even if the upstream version looks “old”; check the distro namespace/release and distributor advisories.
- PURLs help link data across SBOMs, package registries, and some vulnerability databases; not every advisory maps cleanly via PURL.

Source: [Package URL specification](https://github.com/package-url/purl-spec).

## 11. PURL, CPE, checksum, and image digest are different

| Identifier type | Primary scope | Risk if misused |
| --- | --- | --- |
| `pkg:pypi/idna@3.10` | Specific package in the PyPI ecosystem. | Not the hash of a wheel file or image. |
| **CPE** | Product/ecosystem naming scheme in some advisory/NVD sources. | Overly broad CPE mappings can generate false positives. |
| **SPDXID/BOM ref** | Object linkage inside a single SBOM document. | Names can collide across documents without namespace/context. |
| **Package checksum** | Measured hash of a specific file/archive/package artifact. | Does not prove the entire image shares the same content. |
| **Image config digest/Image ID** | Content of image config object in local store. | Not synonymous with registry manifest digest. |
| **Image manifest digest** | Manifest of one platform/version image in a registry. | Does not necessarily represent the full multi-platform index. |
| **Image index digest** | Set of manifests/platforms described by an OCI index. | Does not identify a single platform unless paired with platform. |

**Do not use a mutable tag as the sole primary key for inventory.**

Example:

~~~text
registry.example.org/team/api:release-42
registry.example.org/team/api@sha256:<64-hex-digest>
~~~

The `<64-hex-digest>` string is just a placeholder. Digests must come from **real registries/manifests**, never invented or replaced by an image ID.

## 12. Direct and transitive relationships

An application:

~~~text
my-app
 ├─ requests
 │   ├─ urllib3
 │   ├─ idna
 │   └─ charset-normalizer
 └─ my-internal-library
     └─ package-X
~~~

Exact names/versions depend on the resolver, platform, and environment. This is an **illustrative** graph, not lockfile output for a fixed version of `requests`.

Distinguish:

- **Direct dependency:** actively declared by the application.
- **Transitive dependency:** required by another library.
- **Bundled/vendored dependency:** library packaged inside another package/binary, sometimes lacking intact metadata.
- **Optional/conditional dependency:** installed or used only under a specific platform/extra/runtime condition.
- **Build-time dependency:** used only to produce the artifact, not necessarily present in the final runtime.

An SBOM may **know all the nodes yet lack the edges**. In that case, it remains useful for package inventory, yet you must explicitly note **dependency graph confidence**. Never invent an edge “X depends on Y” simply because X and Y coexist in the image.

## 13. License and supplier: inventory to know, not to convict automatically

An SBOM can include:

- **Declared** license from the package.
- **Detected** license from files/text.
- **Concluded** license after review.
- Producer, supplier, repository URL, and distribution metadata.

**These fields can be incomplete or conflicting.** A package may carry multiple licenses or `AND`/`OR` expressions; sub-files can carry different licenses.

When compliance review is required:

1. Gather data from the SBOM and original manifests/NOTICE/license files.
2. Determine whether the product redistributes binaries/source and which terms apply.
3. Cross-check obligations against usage, distribution model, and legal policy.
4. Record the review outcome and owner.

**Do not equate:** “SBOM lists GPL” → “the product is violating the license”. That is a signal for review, not an automatic legal verdict.

## 14. Scope of OS packages and application packages in an image

A Python Docker image on Alpine can contain:

~~~text
Layers from base image:
  alpine/apk-managed packages
  Python runtime and native libraries

Application layer:
  pip package idna
  /app/app.py (first-party source)
~~~

**Scanners may list items differently** depending on the tool and how the image was built:

- `apk` packages typically have records in the APK database.
- `pip` packages typically have dist-info/metadata.
- First-party `app.py` is not a pip package, so it might **not appear as an independent component**.
- Manually copied or custom-compiled binaries may need extra build metadata for identification.

Therefore, inventory quality reviews should cross-check against **known authoritative sources**: package manager databases, lockfiles, copied artifacts, build graphs, and runtime containers. Do not require identical package counts between two scanners as an absolute rule.

## 15. Multi-stage builds: inspect the final image or the build toolchain too?

Example:

~~~dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY . .
RUN go build -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=build /out/app /app
CMD ["/app"]
~~~

This is illustrative only; real Go source is required to build. In the final image:

- Compiler/linker/build dependencies from the `build` stage may **no longer exist**.
- Some dependencies may be linked into the `/app` binary.
- Final-image scanners may detect some Go modules via build metadata, **if metadata remains and the tool supports it**.
- Compilers/build tools still remain components **affecting origin and build risk**, even if they do not run in production.

**Two questions need two inventory scopes:**

1. Runtime SBOM: *what does the final artifact contain?*
2. Build/materials inventory: *which tools/dependencies were used during the build?*

Per Docker BuildKit documentation, **default SBOM scans focus on the final stage**; additional stage/context collection can be enabled via configuration. Never claim “enabling default SBOM means all build dependencies have been inventoried”.

## 16. Docker images have layers; SBOMs must describe “what actually remains”

Consider this Dockerfile:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache curl
RUN apk del curl
~~~

The package manager database in the **final filesystem** may no longer list `curl` as an installed package. Yet data from earlier layers can still persist in image layer blobs, depending on build/squash behavior and file operations.

Implications:

- **Final filesystem** scanners typically focus on files present after layers are merged.
- **Layer/history-aware** scanners may see files that once appeared and were removed via whiteouts.
- Build-time scanners may record tools that were temporarily used.
- Do not merge everything into a single “runtime dependency” set without provenance/scope labels.

At the same time, never assume deleting a package/secret in a later layer reliably removes data from image history. If a build leaked a secret, handle the artifact/credential directly rather than merely editing the SBOM.

## 17. Multi-platform images: one tag can hold different software

An image index can point to:

~~~text
registry.example.org/team/api:1.0
  -> linux/amd64 manifest -> amd64-specific packages/binaries
  -> linux/arm64 manifest -> arm64-specific packages/binaries
~~~

The two variants can have:

- Different native libraries.
- Different package build/release suffixes.
- Optional dependencies present on only one architecture.
- Different vulnerability applicability across OS/distro/architecture.

**Good practice:** explicitly record whether the SBOM belongs to the image index or a platform manifest; when inventorying per platform, keep the mapping `index digest → platform manifest digest → SBOM`.

Tools provide `--platform` options or manifest/reference scanning. Never conclude “amd64 SBOM = arm64 SBOM” simply because they share a tag.

~~~bash
# Image must exist in the registry and you must have read permissions.
docker buildx imagetools inspect registry.example.org/team/api:1.0
~~~

This command is an example of reading metadata; hostname `registry.example.org` is a placeholder, not a live registry to run verbatim.

## 18. Three ways to generate an SBOM and their evidentiary meaning

| Method | Strengths | Common limitations |
| --- | --- | --- |
| Scan existing image (`docker scout sbom`, `syft`) | Fast inventory for third-party/legacy images; minimal Dockerfile changes. | May miss build-stage dependencies and source context. |
| Generate at build (`docker buildx build --attest type=sbom`) | SBOM binds to the build process and can be stored with the artifact in the registry. | Requires BuildKit/driver/store/exporter support; default scope is not all stages. |
| Aggregate SBOM from package managers/CI/source | Captures direct/transitive, build deps, first-party components. | May drift from the actual final image if lock/build/runtime diverges. |

**Better practical strategy:** combine source/lockfile data, final image SBOM, and build provenance to detect drift. Not every project needs every tool on day one; prioritize **actual deployed artifacts** and traceability.

## 19. Docker Scout: scanning images to inspect package inventory

When the Docker CLI has the **Docker Scout CLI plugin** installed and operational:

~~~bash
docker scout version

# List packages in human-readable form.
docker scout sbom --format list alpine:3.21

# Export SPDX inventory from image.
docker scout sbom --format spdx \
  --output alpine-3.21.spdx.json alpine:3.21

# Export CycloneDX when supported by tool/version.
docker scout sbom --format cyclonedx \
  --output alpine-3.21.cdx.json alpine:3.21
~~~

Per the Docker CLI reference, `docker scout sbom` supports `--format list/json/spdx/cyclonedx`, `--output`, and `--platform`. Note that Scout's **default `json` does not mean SPDX JSON**; to get SPDX, specify `--format spdx`.

### Selecting image source via prefixes

Docker Scout distinguishes:

~~~text
local://IMAGE       uses local image store, no fallback to registry
registry://IMAGE    fetches from registry, does not use local image store
image://IMAGE       checks local first, may fall back to registry
fs://PATH           analyzes a directory/file
archive://PATH      reads a suitable image tar archive
~~~

**Beware of artifact drift:** if you want the SBOM of an image just built locally, use `local://` or a specific image ID as supported by the tool. If inventorying a published image, use `registry://` and prefer a digest to avoid tag repointing.

Sources: [Docker CLI — docker scout sbom](https://docs.docker.com/reference/cli/docker/scout/sbom/), [Docker Scout SBOMs](https://docs.docker.com/scout/how-tos/view-create-sboms/).

## 20. Syft: open-source option for scanning images/filesystems

If the environment has an organizationally approved version of **Anchore Syft** installed:

~~~bash
syft version

# List packages.
syft alpine:3.21

# Export SPDX JSON or CycloneDX JSON.
syft alpine:3.21 -o spdx-json=./alpine.syft.spdx.json
syft alpine:3.21 -o cyclonedx-json=./alpine.syft.cdx.json
~~~

Syft supports many package ecosystems, sources, and output formats; specific options depend on the tool version. Exporting an SBOM **does not automatically run a vulnerability scan**. You can feed the SBOM into an appropriate scanner/advisory service for CVE analysis.

Do not force learners to run `curl | sh` from the Internet just to complete the lab. If Syft is not installed, use Docker Scout when available, or install via an organizationally verified package/asset channel.

**Record tool version:** two different Syft versions or differently configured catalogers can report different component counts on the same image. Do not conclude an image was modified merely because package counts shifted after a scanner upgrade.

Sources: [Anchore Syft](https://github.com/anchore/syft), [Syft CLI reference](https://oss.anchore.com/docs/reference/syft/cli/).

## 21. BuildKit SBOM attestation: binding inventory to the build

Docker Buildx/BuildKit can generate an **SBOM attestation**:

~~~bash
# ILLUSTRATIVE ONLY in CI authorized to push to an appropriate registry.
docker buildx build \
  --platform linux/amd64 \
  --attest type=sbom \
  --tag registry.example.org/team/app:1.0 \
  --push .
~~~

`--sbom=true` is the equivalent shorthand per Docker docs.

### What does BuildKit actually generate and store?

- BuildKit uses an **SBOM scanner generator**; by default, Docker documentation describes a Syft-based plugin.
- SBOM content is represented as an SPDX/in-toto attestation as supported by the exporter/registry.
- The attestation links to the image/manifest/index rather than being an anonymous JSON file on a laptop.
- It is **not a digital signature**; separate identity/signature/provenance verification is required if supply-chain policy demands it.

### Important note on the image store

Docker docs note: the **classic Docker Engine image store** does not preserve image attestations like an OCI-index-capable store. With incompatible builders or engine stores, `--load` can fail to retain attestations as expected. To retain attestations in supported workflows, **push directly to a registry** or use a compatible containerd image store/builder.

Therefore:

~~~text
docker buildx build --sbom=true --load .
~~~

**is not universal proof that the SBOM attestation was stored in the registry**. Without a push, nothing reaches the target registry yet. Verify directly after publishing.

Sources: [Docker Build — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/), [Build attestations](https://docs.docker.com/build/metadata/attestations/).

## 22. Options to scan build stages: default is final stage only

Docker BuildKit allows changing scanner scope via specific build arguments, for example:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.24-alpine AS builder
ARG BUILDKIT_SBOM_SCAN_STAGE=true
WORKDIR /src
COPY . .
RUN go build -o /out/app ./cmd/app

FROM alpine:3.21
COPY --from=builder /out/app /app
ENTRYPOINT ["/app"]
~~~

**This illustrates SBOM directives, not an immediately runnable Go project without source.** When supported by the generator, `BUILDKIT_SBOM_SCAN_STAGE=true` in the `builder` stage instructs BuildKit to collect that stage's components in addition to the final stage.

Common pitfalls:

1. Only stages actually **built** for the target can be scanned by the generator.
2. Build arguments must be **declared in the Dockerfile** in the appropriate scope; passing via CLI without declaring them may have no effect.
3. `BUILDKIT_SBOM_SCAN_CONTEXT` can extend scanning to the build context, yet avoid placing secrets/unnecessary files in the context.
4. Build-stage data should be labeled **build-time**, not assumed to be runtime packages present in the final image.
5. Verify Dockerfile frontend/BuildKit/scanner versions, generator config, and actual output.

**Never expand context scanning and publish the SBOM without reviewing sensitive data**; inventories can reveal internal package names, repository structure, and metadata unsuitable for public exposure.

## 23. Attestation, artifact, and signature are three separate stories

A complete system can retain:

~~~text
OCI image by digest
  ├─ SBOM attestation: components/packages
  ├─ Provenance attestation: source/build inputs/builder
  ├─ Signature: identity/integrity verification
  └─ VEX/scan reports: security assessment/claims
~~~

**At release time**, answer separately:

- Does the SBOM bind to the **exact digest** being deployed?
- Is the SBOM file or attestation intact and from a **trusted publisher**?
- Can signatures/identities be verified using managed policies or trust roots?
- Do packages in the SBOM match the real artifact?
- Does any VEX `not_affected` have valid justification and scope?

**A manually written SBOM file can be completely wrong.** Being formatted in SPDX/CycloneDX only proves **a data schema**, not complete and accurate contents.

## 24. Lab: requirements and standalone practice directory

The lab builds **a small image** from Python Alpine containing:

- Python runtime from base image `python:3.12-alpine`.
- One third-party package **`idna==3.10`** installed via pip.
- A Python script confirming that package works when run.
- An SBOM of the final image via Docker Scout **or** Syft, depending on available tooling.

**No databases, secrets, or pushing images to registries** in the core lab.

Prerequisites before running:

1. Authorized local or lab Docker Engine/CLI, **Linux containers**.
2. Connectivity to organizationally allowed registries/image/package indices, unless image/wheel are cached.
3. Docker Scout CLI plugin or Syft installed from a trusted source; **base Docker CLI does not guarantee `docker scout` is present**.
4. Text editor and, for reading JSON conveniently, `jq` or Python/PowerShell on the host.
5. Do not use a production Docker context; do not download or execute arbitrary tool-install scripts from the network.

### Directory structure created by the learner

~~~text
sbom004-lab/
├── Dockerfile
├── requirements.txt
├── app.py
├── .dockerignore
└── output/             (create if saving SBOMs here)
~~~

These files are **created by the learner inside a lab directory**. In the current worker workflow, only lesson Markdown/YAML is edited; do not create demo files inside the module repository.

### Distinguish two scopes

- **Image SBOM:** components detected by the scanner in the final image, including the base image.
- **Requirements:** `idna==3.10` declared by the application and processed by the installer.

You will **cross-check**, rather than automatically equating the two scopes.

## 25. `requirements.txt` and `app.py` files

Contents of `requirements.txt`:

~~~text
idna==3.10
~~~

Contents of `app.py`:

~~~python
import json
import platform

import idna


result = {
    "application": "sbom004-demo",
    "python_version": platform.python_version(),
    "idna_version": idna.__version__,
    "sample_ascii_domain": idna.encode("example.com").decode("ascii"),
}

print(json.dumps(result, ensure_ascii=False, sort_keys=True))
~~~

**Meaning of the example:**

- `idna` is a **direct dependency** locked to one version in requirements.
- Python interpreter, shared libraries, and OS packages come from the base image.
- Source `app.py` is **first-party code**, not a pip distribution; scanners may not create a separate component for it.

### Note on build reproducibility

`idna==3.10` is a **version pin**, yet it does not fully lock binary artifacts:

- The installer could fetch different wheels by platform/index.
- There are no hashes verifying wheels in this requirements file.
- Base image tag `python:3.12-alpine` can change over time.

In production, consider base image digests, lockfiles/file hashes (`pip --require-hashes` when appropriate), trusted indices, and build provenance. The lab is intentionally simple to focus on SBOM inventorying—**not a complete reproducible build template**.

## 26. `Dockerfile` and `.dockerignore` files

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY requirements.txt ./

RUN python -m pip install \
    --no-cache-dir \
    --disable-pip-version-check \
    -r requirements.txt

COPY app.py ./

ENV PYTHONDONTWRITEBYTECODE=1
USER 10001:10001

CMD ["python", "-B", "-u", "/app/app.py"]
~~~

`.dockerignore` file:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
output/
*.spdx.json
*.cdx.json
secrets/
~~~

**Why not `COPY . .`?** The Dockerfile copies only the two required files to limit irrelevant build context/source code and avoid accidentally putting SBOM output/secrets into the image.

**Why install packages before switching to non-root?** Pip writes into the Python environment during the build step; the runtime process runs as UID 10001 and needs no package-installation privileges. `--no-cache-dir` reduces install caches but does not remove dependency management obligations.

There is no `HEALTHCHECK` because the lab app runs once to print metadata and exit 0; it is not a long-running server.

## 27. Lab step 1 — verify Engine, tools, and image name

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker version
docker buildx version
docker image ls sbom004-demo
~~~

Proceed only if on the **lab** Docker Engine. If tag `sbom004-demo:1.0` is already used by other work, pick another name and replace it consistently across all steps.

Check SBOM tools:

~~~bash
docker scout version
syft version
~~~

If a command returns **command not found/unknown command**, do not report “Docker does not support SBOMs”; it simply means **that tool is not currently available**. You can still perform the build and OS/pip inventory parts and choose another organizationally approved SBOM tool.

### No need to push your image to a public registry

The lab works exclusively with a **local image**. Some tools/features may use the network for package metadata, advisories, or cloud analysis depending on version/settings; read privacy/config docs before scanning sensitive internal images. Do not enable uploads/telemetry outside organizational policy.

## 28. Lab step 2 — build and run the image

Inside `sbom004-lab`:

~~~bash
docker build -t sbom004-demo:1.0 .
docker image inspect --format '{{.Id}}' sbom004-demo:1.0
docker run --rm sbom004-demo:1.0
~~~

The app prints a JSON line similar to:

~~~json
{
  "application": "sbom004-demo",
  "idna_version": "3.10",
  "python_version": "3.12.x",
  "sample_ascii_domain": "example.com"
}
~~~

**This is illustrative output:** the real script prints JSON on **one line**, and the Python patch version depends on the base image at build time.

### Two independent checks

1. `docker run` succeeds → Python runtime and package `idna` work.
2. `docker image inspect` shows local **image ID/config digest** → built object; **not yet a registry manifest digest** since the image has not been pushed.

Do not copy `.Id` into a “registry manifest digest” field without verifying the manifest from a registry.

## 29. Lab step 3 — raw inventory from package managers

~~~bash
docker run --rm --entrypoint sh sbom004-demo:1.0 -c 'apk info -v'

docker run --rm --entrypoint python sbom004-demo:1.0 \
  -m pip list --format=json

docker run --rm --entrypoint python sbom004-demo:1.0 \
  -m pip show idna
~~~

**Expected:**

- `apk info -v` returns the Alpine OS package list.
- `pip list` returns Python distributions, including `idna`.
- `pip show idna` shows version/location/metadata for that specific distribution.

Package manager inventories **are not standardized SBOMs**; they do not automatically link all relationships, checksums, suppliers, and scopes. They serve as a **reference baseline** when evaluating scanners.

In Windows PowerShell, collapse multi-line Bash commands onto one line or use proper PowerShell line continuation. `--entrypoint` overrides the default executable without modifying the image.

## 30. Lab step 4 — generate SPDX SBOM with Docker Scout

If `docker scout version` succeeded:

~~~bash
docker scout sbom --format list local://sbom004-demo:1.0

docker scout sbom \
  --format spdx \
  --output sbom004.spdx.json \
  local://sbom004-demo:1.0
~~~

`local://` is used intentionally: Scout will not fall back to a same-named tag in a registry if the local image is missing. This reduces the risk of **scanning the wrong artifact**.

If `jq` is available:

~~~bash
jq -r '.spdxVersion, .name, (.packages | length)' sbom004.spdx.json

jq -r '.packages[]? | select(.name == "idna") |
  [.name, (.versionInfo // "unknown"), .SPDXID] | @tsv' \
  sbom004.spdx.json
~~~

If using Windows PowerShell:

~~~powershell
$sbom = Get-Content -LiteralPath .\sbom004.spdx.json -Raw | ConvertFrom-Json
$sbom.spdxVersion
$sbom.name
$sbom.packages.Count
$sbom.packages | Where-Object { $_.name -eq "idna" } |
  Select-Object name, versionInfo, SPDXID
~~~

**Do not prefill a package count in the answer key.** Counts depend on image release, scanner, and detection rules. Check whether `idna` appears, whether its version is right, and which OS packages appear.

**If `idna` is missing:** do not conclude the package is not installed. Cross-check `pip show idna`/`pip list`, scanner version, scan scope, and warnings. This is a **completeness** check.

## 31. Lab step 5 — CycloneDX and format comparison

If Docker Scout supports this format:

~~~bash
docker scout sbom \
  --format cyclonedx \
  --output sbom004.cdx.json \
  local://sbom004-demo:1.0
~~~

Inspect metadata:

~~~bash
jq -r '.bomFormat, .specVersion, (.components | length)' \
  sbom004.cdx.json

jq -r '.components[]? | select(.name == "idna") |
  [.name, (.version // "unknown"), (.purl // "no-purl")] | @tsv' \
  sbom004.cdx.json
~~~

In PowerShell:

~~~powershell
$cdx = Get-Content -LiteralPath .\sbom004.cdx.json -Raw | ConvertFrom-Json
$cdx.bomFormat
$cdx.specVersion
$cdx.components.Count
$cdx.components | Where-Object { $_.name -eq "idna" } |
  Select-Object name, version, purl
~~~

CycloneDX `components.Count` does not have to equal SPDX `packages.Count` even for the same image. Formats, mapping/deduplication, and sections can differ.

### Questions to record in the lab report

- Which file recorded the expected schema version?
- Was package `idna==3.10` detected?
- Is there a reliable PURL/external reference?
- Is the primary application/image described?
- Is the dependency graph complete enough to state the app depends on idna?
- Are any components missing versions or differing from actual runtime?

**Missing information must be noted**, never filled in by guessing from the package name.

## 32. Optional lab — Syft for scanner comparison

If Syft is installed and has access to the local image:

~~~bash
syft sbom004-demo:1.0 \
  -o spdx-json=./sbom004.syft.spdx.json \
  -o cyclonedx-json=./sbom004.syft.cdx.json
~~~

Record explicitly:

~~~text
Tool A: Docker Scout version X, artifact local image ID Y
Tool B: Syft version Z, artifact local image ID Y
~~~

If the two tools report different package lists:

1. Verify both scanned the **exact same image ID**.
2. Compare package type/namespace/version, not just display name.
3. Distinguish OS packages, language packages, and binary heuristics.
4. Check warnings where a scanner failed to parse metadata.
5. Record discrepancies for **investigation**, rather than assuming whichever scanner has a higher count is always better.

One tool may find binaries without versions, while another reads package manager metadata more accurately. **Coverage and accuracy must be evaluated together.**

## 33. Optional lab — SBOM after changing a dependency

In a **copy of the lab directory** or after saving your current `sbom004.spdx.json`:

1. Intentionally change a dependency to an organizationally approved version.
2. Build a **new tag**, e.g., `sbom004-demo:1.1`.
3. Run the smoke test.
4. Generate an SBOM from the **new local image**.
5. Compare by identity (`purl`/type/name/version/platform), not just plain JSON text diffs.

Example commands assuming the requirements file was updated:

~~~bash
docker build -t sbom004-demo:1.1 .
docker scout sbom --format spdx \
  --output sbom004-v1.1.spdx.json \
  local://sbom004-demo:1.1
~~~

If you rebuild without changing `requirements.txt`, the image may still differ due to base tag updates or build metadata. Record base image digest and tool versions to analyze root causes.

~~~text
Old SBOM: pkg:pypi/idna@VERSION_A
New SBOM: pkg:pypi/idna@VERSION_B
~~~

These are symbolic examples, not two valid PURLs with real versions. A single version change can pull in transitive dependencies, so diff the entire normalized inventory.

## 34. Advanced BuildKit — attestation on an authorized registry

This section is **outside the core lab**, because reliably storing attestations usually requires a compatible registry and builder/image store.

### 34.1. Inspect the builder

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Select a builder confirmed by the organization to support BuildKit attestations. Do not arbitrarily enable high-privilege entitlements or untrusted remote builders.

### 34.2. Test registry with push permission

~~~bash
# ILLUSTRATIVE ONLY, replace placeholder with a registry under your control.
docker buildx build \
  --platform linux/amd64 \
  --sbom=true \
  --tag REGISTRY_HOST/team/sbom004-demo:1.0 \
  --push .
~~~

**Do not run verbatim:** `REGISTRY_HOST` is a placeholder. Before pushing, verify hostname, credential scope, tag/digest policy, attestation storage, and permission to upload package inventories to that registry.

### 34.3. Inspect after pushing

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/team/sbom004-demo:1.0
~~~

Cross-check digest/index/platform and SBOM retrieval per tool. Docker docs show inspecting `.SBOM` in `imagetools inspect` on a registry image:

~~~bash
docker buildx imagetools inspect \
  REGISTRY_HOST/team/sbom004-demo:1.0 \
  --format '{{json .SBOM}}'
~~~

Output depends on Buildx version, exporter, registry, and how the publisher stores attestations. **`null` or missing SBOM** does not automatically mean the image contains no packages: the attestation may not have been generated/preserved/retrieved properly.

### 34.4. What must not be confused

**Image push succeeded ≠ SBOM attestation published ≠ SBOM signed/verified ≠ zero CVEs.** These are four distinct verification steps.

## 35. Linking SBOMs to image digests and release metadata

An inventory system can store a record like:

~~~yaml
# Illustrative internal inventory, NOT an SPDX/CycloneDX schema.
service: order-api
owner: team-orders
environment: staging
image_ref: registry.example.org/team/order-api:1.4.2
index_digest: sha256:ACTUAL_INDEX_DIGEST
platform: linux/amd64
manifest_digest: sha256:ACTUAL_PLATFORM_MANIFEST_DIGEST
sbom_format: spdx-json
sbom_schema_version: "2.3"
sbom_created_at: "2026-11-30T00:00:00Z"
sbom_tool: "scanner-name-and-version"
sbom_location: "artifact-store/path/to/sbom.spdx.json"
verification_state: pending-review
~~~

`ACTUAL_*` are **placeholders**, not valid hashes; do not use this record verbatim in production.

**Why is metadata needed alongside the SBOM?**

- An SBOM may lack deployment/business owner details.
- Release inventories need to know where an image is **currently running**.
- Registry tags can be repointed.
- One index can hold multiple platform manifests.
- Tool version/scan scope helps explain diffs when re-scanning.

### Consistency rules

1. Take the digest from the **pushed/deployed** artifact, never fabricate it.
2. If only a local image exists, record `image ID` and do not call it a registry digest.
3. If scanning after push, verify the **exact digest** in the registry.
4. If the artifact digest changes, re-inventory or document reviewed equivalence evidence.
5. If an SBOM is missing, mark `UNKNOWN`/fail per policy—never declare “no dependencies”.

## 36. SBOMs in CI/CD: multi-step workflow

~~~mermaid
flowchart TD
    CODE["Commit + lockfiles"] --> BUILD["Build image with BuildKit"]
    BUILD --> UNIT["Unit/smoke tests"]
    UNIT --> SBOM["Generate SBOM / attestation"]
    SBOM --> QA["Schema + metadata + coverage checks"]
    QA --> VULN["Advisory/CVE/license review"]
    VULN --> SIGN["Sign/verify per trust policy"]
    SIGN --> PUSH["Publish image + attestations"]
    PUSH --> RECORD["Index digest + SBOM + owner"]
    RECORD --> DEPLOY["Deploy approved artifact"]
    DEPLOY --> MON["Continuous inventory / advisories"]
~~~

This is a **reference workflow** and does not claim a single Docker command performs every step.

### Build

- Lock source commit and dependency inputs.
- Build, test, and produce the artifact.
- Generate the final image SBOM; include build materials if required.
- Record tool version/schema/scope/timestamp.

### Pre-release

- Validate the file against a supported schema.
- Cross-check known critical dependencies.
- Check for missing versions/first-party metadata.
- Match against advisories and review per risk policy.
- Bind SBOM/provenance/signature to the exact artifact.

### Post-deploy

- Link the actually running digest to service/environment/owner.
- When a new CVE emerges, **query the stored inventory** without necessarily rebuilding every image immediately.
- When patching/releasing, generate and compare the new SBOM.

| Maturity level | Requirements | Benefit |
| --- | --- | --- |
| **Initial** | Every production image has an SBOM saved per release. | Enables retrospective inventory. |
| **Basic** | Schema, primary artifact, tool version, package-count anomaly checks. | Catches empty/corrupt files. |
| **Verified** | Digest matching, known deps, and owner. | Reduces inventory/deployment drift. |
| **Advanced** | Signed attestations, multi-platform, build-stage, continuous CVE mapping. | Increases trust and traceability. |

**Do not enforce the same minimum package count on every image.** A `scratch` image with one static binary may yield few scanner-recognized records; evaluate source/build metadata rather than judging by raw count.

## 37. SBOM quality: completeness, accuracy, and freshness

A practical evaluation rubric:

| Quality attribute | Check question | Evidence |
| --- | --- | --- |
| **Identity** | Which artifact/platform does the SBOM describe? | Digest, platform, image name, and scan source. |
| **Coverage** | Which OS, application, native/bundled/build dependencies were scanned? | Scan scope, package managers, build graph. |
| **Completeness** | Are known components or key relationships missing? | Cross-check lockfiles/pip/apk/CI manifests. |
| **Accuracy** | Do names/versions/identifiers match reality? | Package metadata, checksums, artifact inspection. |
| **Freshness** | After which build was the SBOM created, and has the artifact changed? | Timestamp, commit, digest, retention. |
| **Authenticity/integrity** | Is there trustworthy proof of the SBOM's origin? | Signature/attestation verification and trust roots. |
| **Usability** | Can consumers parse and query it? | Schema validation, indexing, and search tests. |
| **Confidentiality** | Does the SBOM expose private packages or topology? | Access controls and metadata classification. |

### Warning signal example

~~~text
Python image with verified pip distributions
SBOM packages = 0
~~~

This is an **SBOM quality red flag** requiring investigation. Still, avoid rigid rules like “every SBOM must have at least 10 packages”: that triggers false alarms on minimal images or incentivizes fabricating entries.

### A solid validation pipeline

1. File is **parseable** and its schema version is supported by consumers.
2. **Bound to the right artifact**: digest/platform evidenced.
3. **Not abnormally empty** relative to the artifact type.
4. **Recognizes known direct dependencies**, like `idna==3.10` in the lab.
5. Unknowns/missing versions are **explicitly flagged**.
6. An owner/triage process handles coverage gaps.

## 38. Why can two SBOMs differ?

You scan the same image with Docker Scout and Syft; outputs can differ:

| Discrepancy type | Hypothesis to check |
| --- | --- |
| Package in `pip list` missing from SBOM A | Cataloger did not read Python metadata or wrong scope/source. |
| One scanner finds an executable without version | Binary heuristic detected file without package metadata. |
| One scanner records distro namespace, another only name | Different PURL/CPE normalization. |
| CycloneDX has fewer components than SPDX package count | Different mapping/deduplication/schema semantics. |
| New SBOM adds packages even though source is unchanged | Base image tag drift, package index, or scanner version changed. |
| SBOM includes a previously deleted package | May have scanned layer history/build stage instead of final filesystem. |
| Build compiler is missing | Generator defaults to scanning only the final stage. |
| ARM64 differs from AMD64 | Platform-specific packages/binaries/index selection. |
| Digest differs despite unchanged app version | Build inputs, base image, timestamps, or reproducibility issue. |
| Scanner reports package yet runtime doesn't load it | Installed differs from loaded/exploitable; triage required. |

**Standard mindset:** compare **artifact identity first**, then schema/scope/tool, and only then cross-check package identities and evidence. Diffing JSON line counts or total counts is rarely enough.

## 39. When a new CVE arrives: using SBOMs to scope impact

~~~text
New advisory / CVE
    |
    v
Identify package identity + affected versions/ecosystems
    |
    v
Query SBOM inventory by PURL/CPE/supplier
    |
    v
Link image digest -> deployment -> owner
    |
    v
Assess applicability / exploitability / VEX
    |
    v
Fix, test, rebuild, publish new SBOM
    |
    v
Verify deployed images no longer hold the affected artifact
~~~

### Hypothetical example

An advisory states that PyPI package `idna` within **a hypothetical version range** is affected:

1. Query `pkg:pypi/idna@...` across the inventory.
2. Identify images with versions in the affected range **per the official advisory**.
3. Link image digests to services running in environments.
4. Assess inputs/exposure, patches, and exploitability along business paths.
5. Upgrade to an approved version, rebuild, test, and generate a new SBOM.

**Do not interpret this example as a real CVE notice.** This lesson does not claim `idna==3.10` has a vulnerability. To evaluate current CVEs, consult advisories with proper sources, dates, and package identities.

### CVE matching cannot rely on version strings alone

- Same-named packages in different ecosystems do not necessarily share the same CVEs.
- OS distros can **backport security patches** while upstream versions still look “old”.
- Some advisories depend on compile flags, features, or code paths.
- VEX adds `not_affected` assertions, yet check issuer/trust and justification.
- Negative scans do not prove zero unknown vulnerabilities.

An SBOM helps **locate where to look**; security triage determines impact and remediation.

## 40. SBOM retention and sharing policy

While an SBOM may not directly contain source code or secrets, it can still reveal:

- Names of internal private packages.
- Package versions that can become attack targets.
- Repository names, suppliers, and build toolchains.
- Product architecture/component relationships if metadata is overly detailed.

Therefore:

1. Store in an artifact store/registry with retention and access controls.
2. Link SBOMs to image digests and release metadata when appropriate.
3. Enforce **read, write, edit, delete** permissions by role.
4. Set retention periods for incident response/contractual needs.
5. Evaluate sharing policies for customers, partners, and audits.
6. Never include tokens, credentials, or private registry passwords in SBOMs.
7. Keep SBOMs for older images while production/staging/customers may still run them.

**SBOMs are only useful for retrospective investigations if you retained the inventory of the exact release deployed at the time of the incident.**

## 41. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “Having an SBOM means the image has no vulnerabilities.” | An SBOM is an inventory, not a vulnerability-free certificate. |
| “`requirements.txt` alone is a Docker image SBOM.” | Misses base image packages, copied binaries, and build/runtime drift. |
| “A package absent from output does not exist.” | The scanner may lack coverage/metadata. |
| “SPDX and CycloneDX share the same JSON schema.” | They are two different standards; parse per exact version. |
| “SPDXID is a registry digest.” | SPDXID is an internal document identifier. |
| “Same tag means same SBOM.” | Tags are mutable; use digest/platform. |
| “Scanning AMD64 suffices for ARM64.” | Platform-specific packages and manifests can differ. |
| “BuildKit automatically scans every build stage.” | Defaults typically cover final stage only; extra configuration needed. |
| “`--sbom=true --load` always preserves attestations.” | Depends on image store/exporter/builder. |
| “An SBOM attestation is automatically signed and trusted.” | Attestation and signing/verification are separate steps. |
| “A tool with a higher package count is always better.” | Must evaluate false positives, identities, and coverage. |
| “SBOM created = deployment succeeded.” | Build/scan and deployment lifecycles are separate. |
| “Image scan inventoried the managed database.” | Image scans do not automatically cover external services. |
| “A CVE match is definitely exploitable.” | Requires advisory scope, backports, exposure/VEX, and triage. |
| “Old SBOMs aren't needed once a new release exists.” | Older releases may still run or need retrospective investigation. |

## 42. Practical troubleshooting table

| Symptom | Possible cause | Resolution step |
| --- | --- | --- |
| `docker scout` unknown command | Missing plugin or incompatible CLI/version. | Check plugin; select an approved SBOM tool. |
| `docker scout sbom` scanned wrong image | Local tag matches registry tag and fell back to another source. | Use `local://` or `registry://`, and exact digest. |
| Scout JSON lacks `spdxVersion` | Default `--format json` is not SPDX JSON. | Specify `--format spdx`. |
| `syft` cannot find image | Different Docker context/source/image store. | Check source selector and tool version. |
| SBOM missing `idna` | Scanner lacked cataloger/metadata or scanned wrong image. | Run `pip show idna`; check source/warnings. |
| SBOM lists only OS packages | Failed to detect app packages or app isn't a distribution. | Supplement coverage with lockfiles/build metadata. |
| SBOM missing build compiler | Scanned only final stage. | Configure `BUILDKIT_SBOM_SCAN_STAGE` and verify. |
| No attestation after `--load` | Image store does not support storing index attestations. | Check containerd store or push appropriately. |
| `imagetools inspect` lacks SBOM | Registry/exporter/attestation/tool incompatible. | Check build logs/pushed digest/attestation store. |
| Consumer cannot parse schema version | Tool output differs from supported version. | Select compatible format/schema and validate. |
| Valid file yet missing primary artifact | Missing metadata/mapping. | Supplement from a trusted source; never fabricate. |
| Wrong CVE due to package name collision | Missing ecosystem/PURL/distro/arch. | Normalize package identity. |
| OS version looks “old” despite vendor patch | Backport doesn't bump upstream version. | Check distro advisories and package release. |
| New SBOM differs despite unchanged source | Base tag/index/tool or dependency index changed. | Compare digests/lockfiles/tool versions/build inputs. |
| Unknown which service uses a package | Missing digest → deployment/owner mapping. | Build runtime inventory. |
| SBOM exposing private packages published | Misconfigured access controls/artifact sharing. | Restrict permissions and assess incident. |
| CI generates SBOM yet doesn't fail on missing file | Checked only build exit code, not output. | Add existence/schema/identity/coverage gates. |
| Very large SBOM file | Image has many packages/layer metadata or duplicates. | Check scope, compression, retention; do not delete needed evidence. |

### Ordered debugging workflow

1. **Which artifact?** Local image ID, registry manifest/index digest, platform?
2. **Which source?** Local store, registry, archive, filesystem?
3. **Which tool?** Docker Scout/Syft/BuildKit version/config/generator?
4. **Which schema?** SPDX/CycloneDX version and parser?
5. **Actual package metadata?** `pip list`/`apk info`/lockfiles/build graph.
6. **Which scan scope?** Final stage, build stages, context, multi-platform?
7. **Is there a release/deployment/owner mapping?**
8. **Is the issue in inventory, advisory matching, or remediation?** Fix at the right layer and re-verify.

## 43. Case study: library in base image, absent from lockfile

A Python application records application dependencies only in `requirements.txt`. When a C library in the base image gets a CVE, the team searches all Python lockfiles and **does not find** that package.

**Cause:** Python lockfiles usually do not inventory OS packages from the base image.

**Remediation:**

- Generate an SBOM from the **final image** to capture OS packages and Python distributions.
- Link image digests/base image provenance to identify affected services.
- Confirm distro advisories/backports before concluding.
- Update the base image, rebuild, test, and generate a new SBOM.
- Verify the **actually deployed** image, not just the repository tag.

**Lesson:** image SBOMs complement lockfiles; they do not replace lockfiles, and neither should be used as the sole source.

## 44. Case study: compiler used during build but absent from runtime SBOM

A Go application uses a multi-stage Dockerfile; the final stage contains only a static binary. Scanning the final image yields very few components, so the team assumes toolchain/build dependencies have no supply-chain risk.

**Problem:** compilers/build tools can still compromise the artifact even when absent from the runtime image.

**Handling:**

1. Distinguish runtime SBOM from **build-time materials inventory**.
2. Use BuildKit stage scanning when needed, alongside provenance/CI records.
3. If binaries contain linked dependencies, cross-check compile inputs and scanner limits.
4. Label scopes clearly so compilers are not called “installed runtime packages”.

**Lesson:** “absent from final filesystem” does not mean “no supply-chain impact”.

## 45. Case study: same tag, different digest—investigating the wrong target

A team deploys `api:prod` to production. Later they push a new image to `api:prod`, while production containers still run the **old digest**. The dashboard tracks only tags, so it queries the current SBOM of `api:prod` and concludes no affected dependencies exist.

**Remediation:**

- Store the actual resolved/pulled image digest at deploy time.
- Bind SBOMs to digest/platform, not tags alone.
- Runtime inventory records service/environment/owner/digest.
- For new advisories, query **running** images rather than “latest”.
- Retain SBOMs for older releases.

**Lesson:** an accurate SBOM for a new image still targets the **wrong subject** when used to evaluate an older running image.

## 46. Case study: accurate SBOM, yet findings still require security triage

A scanner flags a native package in an Alpine image with a CVE based on upstream version. The SBOM records the exact package release accurately. The team immediately marks all workloads with that package as “exploitable”.

**What to separate:**

- The SBOM can be **accurate** about the installed component/version.
- The vulnerability matcher may be overly broad or miss distro backport mappings.
- The flaw may affect only an unused code path.
- VEX `not_affected` requires issuer/trust/justification.

**Workflow:**

1. Read the official advisory and affected range.
2. Cross-check distro package release, patches, and actual binaries.
3. Evaluate runtime exposure/criticality.
4. Choose fix, mitigation, or VEX based on evidence.
5. Record conclusions bound to **artifact digest, CVE, and evaluation date**.

**Lesson:** SBOMs aid **location and traceability**; they do not replace vulnerability assessment.

## 47. Self-check questions

**Q1.** Is an SBOM a certification that an image has zero CVEs?

*Hint:* No. It is a component/relationship inventory requiring separate advisories and triage.

**Q2.** Why is `requirements.txt` insufficient to describe an entire Docker image?

*Hint:* Base images contain OS packages/native libraries, plus copied binaries/manual files.

**Q3.** Which fields help locate a package in an inventory?

*Hint:* Name, version, ecosystem/type, PURL/CPE, supplier, and artifact linkage.

**Q4.** Is `pkg:pypi/idna@3.10` a Docker image digest?

*Hint:* No. That is a package identity.

**Q5.** Why should the `prod` tag not be the sole key linking an SBOM?

*Hint:* Tags are mutable; use digest/platform.

**Q6.** Does SPDX `NOASSERTION` in license mean the package definitely has no license?

*Hint:* No. The SBOM author made no assertion.

**Q7.** If two scanners return different package counts, does that mean the image changed?

*Hint:* Not necessarily; compare digest/platform, tool versions/catalogers.

**Q8.** Is Docker Scout's default JSON always SPDX JSON?

*Hint:* No; use `--format spdx`.

**Q9.** Does BuildKit scan every build stage by default?

*Hint:* No. It normally scans the final stage; flags/ARGs exist to expand scope.

**Q10.** Does `--sbom=true --load` guarantee an attestation exists in the registry?

*Hint:* No. It depends on the exporter/store and whether a push occurred.

**Q11.** Can the same tag have different binaries between AMD64 and ARM64?

*Hint:* Yes. Multi-platform indices point to different manifests.

**Q12.** Does a package being absent from an SBOM prove it is absent from the binary?

*Hint:* No. Scanners have limits, especially with vendored/statically linked code.

**Q13.** Does VEX replace an SBOM package list?

*Hint:* No. VEX communicates vulnerability impact status.

**Q14.** The lab has `pip show idna` yet the SBOM lacks idna. What should you do?

*Hint:* Check scanner/source/metadata/version/scope and document the coverage gap.

**Q15.** How do you identify production services containing an affected package?

*Hint:* Package identity → image digest/platform → runtime deployment/owner.

**Q16.** What are the risks of making an SBOM public?

*Hint:* Exposing private package names, versions, and internal topology/metadata.

**Q17.** Is an SBOM file successfully exported by a tool automatically trustworthy in origin?

*Hint:* No. Integrity/signature/trust and artifact matching are needed.

**Q18.** Why keep SBOMs for old images?

*Hint:* Older versions may still be running or needed for incident investigation/audits.

## 48. SBOM governance checklist in Docker projects

- [ ] Defined SBOM scope: source, build stages, final image, multi-platform, or system.
- [ ] Every SBOM bound to a reliable **artifact identity**, not only a mutable tag.
- [ ] Index digests and platform manifests distinguished when needed.
- [ ] Tool/version, schema version, creation timestamp, and scan scope recorded.
- [ ] SPDX/CycloneDX selected per consumer and schema-validated.
- [ ] Appropriate package name/version/ecosystem/supplier/identifiers included.
- [ ] Unknowns and missing relationships recorded rather than fabricated.
- [ ] OS packages, app dependencies, `COPY`ed binaries, and vendored deps evaluated.
- [ ] Do not assume BuildKit scans all build stages; declare extra stages when needed.
- [ ] Cross-check SBOM against lockfiles/package managers and known dependencies.
- [ ] Quality gates for abnormally empty files, missing metadata, and artifact mismatches.
- [ ] Do not confuse local image ID with registry manifest digest.
- [ ] If using attestations, verify builder/exporter/store/registry preserve metadata.
- [ ] Distinguish SBOM, provenance, signature, scan, and VEX.
- [ ] When a new CVE arises, query package identity and trace to deployment/owner.
- [ ] Perform CVE/backport/not-affected triage rather than concluding from version alone.
- [ ] Generate a new SBOM after upgrading deps/base image or changing artifacts.
- [ ] Maintain retention/backup/access control for inventories to support investigations.
- [ ] SBOM/CI logs do not expose tokens/credentials/sensitive metadata.
- [ ] CI checks SBOM output exists and parses before release.
- [ ] Multi-stage builds evaluated for both runtime deps and build materials.
- [ ] Scanners/generators managed and upgraded with regression testing.
- [ ] Never run untrusted install scripts or push artifacts to unfamiliar registries.
- [ ] Labs use authorized Docker contexts and clean up only lab resources without deleting data volumes.
- [ ] Assigned owner accountable for inventory drift and low-quality SBOMs.

## 49. Summary

**An SBOM is the foundation of dependency inventorying for a clearly identified software piece or Docker image.** It describes components and, where data permits, relationships among them: OS packages, language dependencies, bundled files, and suppliers/licenses. SPDX and CycloneDX are two common standards, yet **accuracy/coverage depends on the scanner, build scope, and metadata**.

A useful SBOM does not stop at a JSON file. You must know **which digest/platform it belongs to**, which tool/version produced it, what was inventoried, what is missing, and how it links to services/owners. When CVEs appear, SBOMs aid impact queries; vulnerability assessment, VEX, and remediation are separate steps.

In Docker, you can use **Docker Scout or Syft** to scan images, or **BuildKit SBOM attestations** at build time. Multi-stage builds, multi-platform images, image stores, registries, and attestation retrieval all require verification. **An SBOM is not by itself a signature, provenance, or a guarantee that an image is safe.**

Workflow to remember: **define scope → build artifact → generate SBOM → validate/cross-check → bind digest/platform → store with release → link deployment/owner → update on new advisories and artifacts**. That turns SBOMs into high-value operational data in Docker supply-chain governance.

## Official references

- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): BuildKit, `--attest type=sbom`, final/build stage scope, scan context.
- [Docker Docs — Build attestations](https://docs.docker.com/build/metadata/attestations/): in-toto attestations, image indices, and builders/image stores.
- [Docker Docs — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--sbom`, `--attest`, `--push`, and `--load`.
- [Docker Docs — Docker Scout SBOMs](https://docs.docker.com/scout/how-tos/view-create-sboms/): generating/reading SBOMs, existing attestations, and image indexing.
- [Docker Docs — docker scout sbom CLI](https://docs.docker.com/reference/cli/docker/scout/sbom/): formats, source prefixes, `--platform`, `--output`.
- [Anchore Syft — project](https://github.com/anchore/syft): image/filesystem cataloging and SPDX/CycloneDX.
- [Anchore Syft — CLI Reference](https://oss.anchore.com/docs/reference/syft/cli/): outputs, scan sources, and version caveats.
- [SPDX — Specifications](https://spdx.dev/use/specifications/): SPDX 2.x/3.x.
- [SPDX 2.3 — Relationships](https://spdx.github.io/spdx-spec/v2.3/relationships-between-SPDX-elements/): `DESCRIBES`, `CONTAINS`, `DEPENDS_ON`.
- [CycloneDX — Specification Overview](https://cyclonedx.org/specification/overview/): components, services, dependencies, vulnerabilities.
- [Ecma International — ECMA-424](https://ecma-international.org/publications-and-standards/standards/ecma-424/): CycloneDX standard.
- [Package URL specification](https://github.com/package-url/purl-spec): `pkg:` syntax and ecosystem identity.
- [CISA — 2025 SBOM Minimum Elements](https://www.cisa.gov/sites/default/files/2025-08/2025_CISA_SBOM_Minimum_Elements.pdf): minimum SBOM fields.
- [CISA — Framing Software Component Transparency 2024](https://www.cisa.gov/sites/default/files/2024-10/SBOM%20Framing%20Software%20Component%20Transparency%202024.pdf): maturity, metadata, identity, and relationships.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): digest identity vs. tags.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifests, indices, layers, and OCI images.
