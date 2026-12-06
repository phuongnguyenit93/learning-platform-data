# Understanding Raw Limitations for Dependency Resolution and Metadata

> **Chapter:** Raw Repositories  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage and distribute artifacts across build/release pipelines; covering hosted/proxy/group repositories, Maven, npm, Docker registries, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain that Raw is a general-purpose file storage and distribution repository, not a package manager with its own dependency model.
2. Distinguish file storage/HTTP delivery from version resolution, dependency graphs, and protocol metadata in Maven, npm, NuGet, PyPI, Go, or Docker.
3. Choose Raw for static artifacts, bundles, binaries, configuration files, and custom content.
4. Design layouts/paths, manifests, checksums, and provenance so consumers download the right artifact.
5. Identify which responsibilities custom CI or tooling must assume when Raw is used for distribution.
6. Diagnose scenarios such as "file exists in Nexus but package manager cannot find it", missing metadata, unlisted versions, or wrong checksums.

## 1. What Is a Raw Repository?

**Raw** is a general-purpose repository format in Sonatype Nexus Repository used to store and distribute file-based content over HTTP. It fits data that does not need a specialized package manager to understand internal structure, such as:

- Installer bundles, ZIP/TAR archives, built binaries, or firmware.
- Release documentation, configuration files, static data, and test files.
- Internal toolkits, scripts, offline distributions, or artifacts from custom processes.
- Organization-generated manifests, checksums, signatures, SBOMs, and provenance.

A Raw hosted repository can contain a logical layout such as:

~~~text
agents/1.7.2/agent-linux-amd64.tar.gz
agents/1.7.2/manifest.json
agents/1.7.2/SHA256SUMS
agents/1.7.2/SHA256SUMS.sig
~~~

Clients download a file using the URL containing its corresponding path in the repository. Nexus stores and serves files, but it does not automatically infer which libraries a file depends on, pick platform-compatible versions, or build dependency graphs from arbitrary JSON.

## 2. How Does Raw Differ from Package Repositories?

Specialized-format repositories understand the protocols and part of the metadata of their ecosystems.

| Need | Suitable Repository | What the Client Expects |
| --- | --- | --- |
| Java/Maven library | Maven2 | GAV, POM, version metadata, dependency declarations |
| JavaScript package | npm | Package metadata, versions, dist-tags, tarball URLs |
| .NET package | NuGet | Service index/feed, package ID/version, dependency groups |
| Python package | PyPI | Simple API, wheel/sdist links, and metadata |
| Go module | Go | Module proxy protocol, .info, .mod, .zip, version list |
| Container image | Docker | Registry API, manifests, layers, tag/digest |
| Arbitrary file/bundle | Raw | HTTP path and file content |

Package managers need more than just the final file. Before downloading, they typically discover which packages exist, which versions are valid, which dependencies are required, and which content is compatible. Those operations depend on protocols and metadata formats.

### 2.1. Storing Files Does Not Mean Resolving Dependencies

Suppose a Raw repository contains:

~~~text
/repository/tools-raw/compiler/5.2.0/compiler.zip
/repository/tools-raw/compiler/5.3.0/compiler.zip
~~~

Nexus can serve both files at those URLs. However, from those two paths alone, Raw does not know:

- Whether the latest version is 5.3.0 or whether 5.4.0 exists at another path.
- Which runtime or libraries version 5.3.0 requires.
- How Linux ARM64 needs a different file from Linux AMD64.
- Whether version 5.2.0 has been revoked or superseded.
- Which checksums, signatures, or licenses clients must verify.
- Which child artifacts belong in the application's dependency graph.

Such meaning must come from path conventions, manifests, system-defined metadata, or a specialized package manager.

## 3. Distinguishing Types of Metadata

The word "metadata" has multiple meanings. Identify the right layer:

| Metadata Type | Example | Who Understands and Uses It? |
| --- | --- | --- |
| HTTP metadata | Content-Type, Content-Length, ETag, Last-Modified, Content-Disposition | HTTP clients, caches, browsers |
| Nexus metadata | Asset name, size, checksum per UI/API capabilities, component info | Nexus administration/operations |
| Package metadata | POM, npm package document, NuGet registration, PyPI project page, Go module info | Corresponding package manager |
| Dependency metadata | Requires/depends, version ranges, framework/OS constraints | Package manager resolver or custom tool |
| Release metadata | JSON/YAML manifest, SHA256SUMS, signatures, SBOM, provenance | Organization-managed scripts/agents/release tooling |

Raw can still **store metadata files** such as manifests, checksums, SBOMs, or indexes. However, a file's mere existence does not make Nexus understand its schema and execute its semantics.

For example, a manifest with a `dependencies` field is only meaningful if the consumer understands the schema, how to compare versions, platform selection rules, and how to handle cyclic dependencies.

### 3.1. HTTP Metadata Is Useful, Not a Substitute for Package Metadata

HTTP responses can tell clients a file's size, media type, or validators. ETag/Last-Modified can support caching/revalidation depending on requests and servers. Those headers do not express dependency graphs, version constraints, or compatibility rules.

Never treat Content-Type as proof that a ZIP file is a Maven/NuGet/PyPI package. MIME types only describe content at the HTTP layer.

## 4. Why Do Package Managers Not Automatically Resolve from Raw?

A resolver requires a concrete data contract. Maven must read POMs, handle parents/BOMs, scopes, exclusions, and version mediation. npm needs package documents, versions, dist-tags, and tarball metadata. NuGet needs service indexes/feeds alongside package metadata. PyPI clients need the Simple API and distribution links. Go needs the module proxy protocol along with module path/version rules.

Raw provides generic file paths. It does not automatically turn the following layout into a package index:

~~~text
/repository/raw/
  group-a/lib-one/1.0.0/lib-one.zip
  group-a/lib-one/1.1.0/lib-one.zip
  group-a/lib-two/2.0.0/lib-two.zip
~~~

A script can list files if an API or custom index exists, but that script is acting as a **custom resolver**. It must define:

1. How to identify package names and versions.
2. How to fetch and sort version lists.
3. Dependency syntax and version constraints.
4. How to detect conflicts/cycles.
5. How to select artifacts by OS, CPU architecture, runtime, or ABI.
6. Policies for yanked/revoked versions.
7. How to verify checksums, signatures, and provenance.
8. Backward compatibility when the metadata schema evolves.

If you do not want to own and maintain a resolver, use a format-aware repository matching your consumption tools.

## 5. When Should Raw Be Used?

Raw works well when each artifact is identified by a stable path and consumers know the exact file to fetch, or when the organization has custom tooling that understands its manifests.

| Case | Does Raw Fit? | Reason |
| --- | --- | --- |
| Downloading an installer for a known version | Yes | Client needs a URL and file |
| Distributing internal ZIP/TAR bundles | Yes | Does not necessarily require a package resolver |
| Storing release checksums, signatures, SBOMs | Yes | These are auxiliary release files |
| Serving static config/data maps | Yes | Consumer knows the schema |
| Multi-OS/architecture binaries | Yes, if layout/manifest is defined | Custom tool selects the variant |
| Standard Maven/npm/NuGet/PyPI dependencies | Usually no | Requires dedicated metadata/protocols |
| Automatically resolving transitive dependencies | Not built-in | Raw provides no resolver |
| Picking latest by semantic version | Not built-in | Requires custom index/version policy |
| Container image pull/push | No | Requires Docker Registry API |

### 5.1. Signs You Are Overstretching Raw

- CI has to scan thousands of paths to find the latest version.
- Every consumer writes custom code to find dependencies.
- Multiple incompatible index files emerge.
- There is no handling for conflicts, version ranges, or dependency cycles.
- Consumers download a ZIP without knowing if it supports their platform.
- A release is revoked, yet nobody knows which consumers must stop using it.
- Filenames/folders are overloaded to act as semantic version metadata.

These are typically signs to migrate that portion to an appropriate package repository or build an explicit, owned, tested metadata service/resolver.

## 6. Designing Raw Layouts/Paths

Raw does not impose universal package coordinates like Maven GAV. Therefore, organizations need consistent path conventions, avoiding ambiguous names and overwrites.

Reference layout:

~~~text
/releases-raw/
  <product>/
    <component>/
      <version>/
        <platform>/
          artifact.tar.gz
          manifest.json
          SHA256SUMS
          SHA256SUMS.sig
~~~

Examples:

~~~text
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/collector.tar.gz
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/manifest.json
/releases-raw/edge-agent/collector/1.7.2/linux-amd64/SHA256SUMS
~~~

Conventions to standardize:

- Product/component names have clear owning namespaces.
- Versions follow a published rule; prereleases and stable releases must be distinct.
- Platform/architecture/runtime sit at a deterministic position.
- Release paths are never reused for different content.
- Filenames are meaningful, not just `file.zip` or `latest.zip`.
- Metadata schemas include `schemaVersion` for controlled evolution.
- Policies exist for revoked, deprecated, or end-of-life artifacts.

Do not force users to guess versions from directory order or file modification timestamps. Aliases like `stable/current` are mutable pointers; release manifests must still point to immutable versions.

## 7. Designing Organization-Managed Manifests

A manifest can contain fields that Raw does not infer on its own:

~~~json
{
  "schemaVersion": 1,
  "product": "edge-agent",
  "component": "collector",
  "version": "1.7.2",
  "platform": {
    "os": "linux",
    "architecture": "amd64"
  },
  "artifact": {
    "path": "linux-amd64/collector.tar.gz",
    "sha256": "<sha256-of-archive>"
  },
  "requires": [
    {
      "name": "runtime",
      "version": ">=2.1.0 <3.0.0"
    }
  ],
  "source": {
    "gitCommit": "<commit-sha>",
    "pipeline": "release-4812"
  }
}
~~~

This is a custom schema, not a mandatory Raw schema. If a `requires` field is used, consumers must parse/validate the schema, check constraints, find matching versions, select platforms, detect missing/conflicting dependencies, download dependencies, and verify checksums.

Do not create a manifest and assume curl, browsers, or Nexus will automatically resolve dependencies. Version the schema, write validators, and test compatibility.

## 8. Versions, Immutability, and Release Indexes

To preserve reproducibility:

1. Every stable release has a unique version.
2. Different content is never uploaded to an already-published release path.
3. CI checks for collisions before publishing.
4. Store SHA-256 and signatures if required by process.
5. Maintain manifests pointing to commit, pipeline, approval, and platform.
6. Retain older artifacts per retention and rollback policies.

A static index can list releases:

~~~json
{
  "schemaVersion": 1,
  "component": "collector",
  "releases": [
    {
      "version": "1.7.1",
      "manifest": "1.7.1/linux-amd64/manifest.json"
    },
    {
      "version": "1.7.2",
      "manifest": "1.7.2/linux-amd64/manifest.json"
    }
  ]
}
~~~

Indexes are updated by pipelines/tooling. Raw does not automatically guarantee complete lists, proper SemVer sorting, synchronization with artifacts, or prevention of lost updates when multiple publishers run concurrently. Controlled publishers, schema validation, and proper update procedures are required.

Never use a mutable `latest.json` file as sole evidence for production. Release pipelines must record the specific approved manifest/version.

## 9. Checksums, Signatures, and Provenance

Nexus may display asset checksums per repository/API capabilities, but checksums only detect content differing from a reference value. If an attacker can replace both the artifact and the checksum file, the two can still match.

Better verification chain:

1. CI builds the artifact.
2. CI computes SHA-256.
3. CI generates a manifest containing path, version, checksum, commit, and pipeline.
4. Manifest/checksums are signed with separately managed keys if policy requires.
5. Consumer downloads the artifact, verifies the signature with a trusted public key, then verifies the hash.
6. Store provenance/SBOM and approval evidence for traceability.

Linux example:

~~~bash
BASE=https://nexus.example.com/repository/releases-raw/edge-agent/collector/1.7.2/linux-amd64

curl --fail --location --output collector.tar.gz "$BASE/collector.tar.gz"
curl --fail --location --output SHA256SUMS "$BASE/SHA256SUMS"

sha256sum --check SHA256SUMS
~~~

Filenames in `SHA256SUMS` must match the working directory and downloaded content. If the checksum file is also downloaded from the same source without an independent signature/trust proof, it does not establish a trust anchor. Obtain public keys via a trusted channel and verify signatures using standardized tools.

Raw is a file distribution store; it does not create signatures, provenance, or decide whether an artifact is approved.

## 10. Raw Hosted, Proxy, and Group: Roles and Limitations

Nexus can provide Raw repositories in types matching storage/distribution goals:

| Type | Role | Dependency-Related Limitations |
| --- | --- | --- |
| Raw hosted | Store files uploaded by the organization | Does not parse package manifests or resolve dependencies |
| Raw proxy | Proxy/cache files from remote HTTP repositories per configuration | Does not turn remote sources into Maven/npm/PyPI indexes |
| Raw group | Combine Raw members for access | Does not generate metadata or resolve across files |

Exact names, options, and detailed behaviors depend on Nexus version/edition and repository recipe. Inspect the UI/documentation for your actual version.

A Raw proxy can cache a ZIP from upstream; clients still need to know the URL or custom metadata to select the file. If upstream publishes a JSON catalog, consumers can read the catalog, though its semantics are defined by upstream and the client, not by a Raw package protocol.

Never mix Maven repositories into a Raw group or expect a group to mix multiple formats. Groups are created for compatible repositories of the same format as supported by Nexus.

## 11. When Should You Use a Format-Aware Repository?

Use a specialized format when consumers need to:

- Search packages by name/version.
- Read version/registration/feed/index metadata.
- Resolve transitive dependencies and constraints.
- Select artifacts by runtime/framework/platform.
- Support standard CLI publish/restore workflows.
- Use ecosystem authentication/publish workflows.

Examples include Maven for JAR/POM; npm for package documents/dist-tags/tarballs; NuGet for package ID/version/dependency groups; PyPI for wheel/sdist and Simple API; Go for module path/version; and Docker for manifests/blobs/layers/tags/digests.

Raw remains useful for auxiliary artifacts such as SBOMs, signatures, deployment bundles, release notes, or config files. That does not mean replacing package repositories with Raw for all dependencies.

## 12. Integrating CI/CD with Raw

A pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A["Git tag / release request"] --> B["Build artifact"]
    B --> C["Test and scan"]
    C --> D["Generate manifest + checksum"]
    D --> E["Sign metadata if policy requires"]
    E --> F["Validate path/version/collision"]
    F --> G["Upload to Raw hosted"]
    G --> H["Download readback"]
    H --> I["Verify hash/signature"]
    I --> J["Save release record"]
    J --> K["Consumer downloads pinned path/version"]
~~~

CI is responsible for the metadata semantics that Raw does not provide:

- Derive paths/versions from Git release metadata.
- Validate manifests/schemas and dependency declarations if present.
- Block overwrites on stable paths.
- Compute hashes, sign, and store provenance.
- Verify uploads by re-downloading assets.
- Record exact URLs in release manifests/consumer configs.
- Enforce dedicated publish permissions, with read-only access for consumers.

Nexus stores and serves files; the pipeline controls release meaning. Never allow developers to upload arbitrary files to stable paths if the process requires approval.

## 13. Hands-on Lab: Distributing a Bundle via Raw

**Context:** The Platform team releases `edge-agent` containing binaries, default config files, manifests, and checksums. Consumers download the right version per OS/architecture. The bundle does not require Maven/npm/PyPI dependency resolvers.

### Task A — Designing the Layout

Propose paths for:

- `edge-agent` version 1.7.2, Linux AMD64.
- `edge-agent` version 1.7.2, Linux ARM64.
- Manifest per platform.
- SHA-256 and signature.
- Shared release notes and SBOM.

Ensure versions/platforms are unambiguous and stable releases are never reused.

### Task B — Creating and Publishing

1. Create a Raw hosted repository `releases-raw`.
2. Define the path layout and read/write permissions.
3. Build bundles from CI with a manifest containing schema version, commit, and platform.
4. Compute checksums/signatures per policy.
5. Upload to versioned paths via the appropriate API/UI/client.
6. Ensure no secrets or temporary files are included in bundles.

### Task C — Consumer Testing

1. Create a consumer script taking version and platform.
2. Have the script read the manifest at the exact path, validate the schema, and select the artifact.
3. Download the artifact, verify signatures/hashes, and only then extract/install.
4. Test wrong versions, missing artifacts, bad checksums, and unsupported platforms.
5. Log used URLs/versions/digests for traceability.

### Task D — Comparing Against a Package Repository

Explain why, if the artifact becomes a Java library requiring Maven dependency graphs, the team should publish JAR/POM files to Maven hosted instead of continuing to build a custom resolver on Raw.

### Acceptance Record

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Raw repository | Name, hosted/proxy/group |
| Path convention | Product/component/version/platform |
| Metadata schema | Schema version and owner |
| Artifact | Filename, size, platform |
| Integrity | SHA-256, signature, and trust key |
| Provenance | Git commit, CI run, approval |
| Access | Publisher identity and consumer read role |
| Verification | Upload/readback, hash/signature result |
| Consumer | Script/tool version and pinned URL |
| Retention | Retention duration, rollback, and backup |

### Self-Assessment Questions

1. Why can Raw contain a ZIP without automatically becoming a Maven/NuGet/PyPI package?
2. How does HTTP metadata differ from package metadata and dependency metadata?
3. When only versioned folders exist, why does a client still not know which version is suitable?
4. If Raw contains a JSON manifest, what component must understand the schema and resolve dependencies?
5. Which fields should a release manifest contain for platform selection and traceability?
6. Why is `latest` unsuitable as the sole identifier for a production release?
7. Is a SHA-256 downloaded from the same source sufficient to authenticate an artifact's origin?
8. When is a Raw proxy useful, and what remains up to the client to decide?
9. Why can a Raw group not replace a Maven or npm group?
10. What are the signs that a team is reinventing a package manager on top of Raw?
11. What steps must CI take to protect release paths from overwrites?
12. When should you migrate to a format-aware repository rather than continuing to expand custom manifests?

## 14. Key Takeaways

- **Raw is a general-purpose file store.** It serves files over HTTP and can store manifests/checksums/SBOMs, but does not understand arbitrary schemas automatically.
- **Storage is not dependency resolution.** Raw does not automatically find compatible versions or resolve dependency graphs, version constraints, or platform selection per Maven/npm/NuGet/PyPI/Go/Docker standards.
- To use Raw for custom bundles, the organization must define paths, versions, manifest schemas, resolvers/consumers, checksums/signatures, and lifecycles.
- **Raw hosted/proxy/group** support file storage/access models; they do not add specialized-format package semantics.
- Use Raw when consumers know exact paths or have custom tools that understand manifests. Use format-aware repositories when package manager restore/search/publish and dependency resolution are needed.
- CI must check for collisions, validate metadata, generate hashes/provenance, publish, read back, and verify; consumers must pin specific versions/paths.
- Do not treat ETags, Content-Type, filenames, or unverified checksums as sufficient proof of version, compatibility, or artifact origin.

## References

- [Sonatype — Raw repositories](https://help.sonatype.com/en/raw-repositories.html)
- [Sonatype — Repository formats and types](https://help.sonatype.com/en/repository-management.html)
- [Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [npm — package.json](https://docs.npmjs.com/cli/v10/configuring-npm/package-json)
- [NuGet — Package restore](https://learn.microsoft.com/nuget/consume-packages/package-restore)
