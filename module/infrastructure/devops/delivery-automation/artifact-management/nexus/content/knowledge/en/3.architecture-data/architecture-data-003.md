# Relationship Between Binary Data and Metadata in Sonatype Nexus Repository

## Lesson Objectives

In the **Sonatype Nexus Repository** architecture, an artifact is not merely a file sitting on disk. To support search, access control, version verification, re-downloading, and distribution through CI/CD, the system must also manage **metadata** describing that artifact.

After this lesson, you will be able to:

1. Distinguish between **artifact content**, **repository-level metadata**, **package-format metadata**, and **configuration/administrative information**.
2. Explain how Nexus links blobs containing actual bytes to the components, assets, paths, and versions seen by clients.
3. Trace a publish and download flow involving coordination between metadata, binary data, authorization, and checksums/digests.
4. Recognize differences among Maven, npm, and Docker in naming, indexing, referencing, and content distribution.
5. Analyze data inconsistency risks, design backups/restores, and troubleshoot issues without directly modifying internal storage structures.

## 1. Two Data Layers That Always Travel Together

An artifact repository system simultaneously answers two questions:

- **“Which artifact should be retrieved?”** — supported by identity info, version, repository type, status, access permissions, and metadata.
- **“Which exact bytes should be returned?”** — handled by artifact content and the blob storage mechanism.

For example, a Maven pipeline requests `org.example:payment-core:1.4.0`. That string identifies the component and version; the specific JAR holds the bytes that get downloaded and executed. If only metadata remains while the JAR bytes are lost, builds will fail to download the dependency. If only the JAR bytes remain while repository path and mapping info are lost, clients have no reliable way to locate the JAR via Maven coordinates.

| Concept | Function | Example |
| --- | --- | --- |
| **Artifact content / binary data** | Bytes stored and transmitted to clients; may be archives, binaries, or text files carrying package content | `.jar`, `.tgz`, Docker manifest, Docker layer |
| **Repository-level metadata** | Binds content to repository, path, component, version, size, checksum, and administrative/state info | `maven-releases` repository, path to JAR, timestamp |
| **Protocol/format metadata** | Enables Maven/npm/Docker to understand versions, dependencies, files, tags, manifests, and relationships between parts | Maven `.pom` / `maven-metadata.xml`, npm packument, OCI/Docker manifest |
| **Configuration and administrative data** | Governs which repositories exist and who can perform which actions; may be stored in different places depending on version | Hosted/proxy/group definitions, roles, privileges, cleanup policies |

**Key distinction:** “metadata” does not mean everything lives in a single database table. Metadata can be internal Nexus records, search indexes, package-format metadata files/responses, or administrative configuration. A POM file or Docker manifest, though descriptive in purpose, is still stored and transmitted as **byte content**. How Nexus implements internal structures depends on version, edition, and repository format.

## 2. Logical Data Model: Repository, Component, Asset, and Blob

In the conceptual model commonly used when studying Nexus Repository 3:

- **Repository** is a storage space / access point with a defined format and role, such as Maven hosted or npm proxy.
- **Component** represents a logical package/version unit when the format defines such a concept; component grouping differs by format.
- **Asset** is a resource unit with a path/name accessible to clients, such as a JAR, POM, tarball, or manifest.
- **Blob** is the actual byte content stored by the backend, along with supporting data needed to manage the blob.

Visual overview of the relationships:

```mermaid
flowchart TD
    C["Client: package name + version / path / digest"]
    A["Repository endpoint"]
    X["Check permissions and repository rules"]
    M["Logical metadata: component, asset, path, checksum"]
    B["Blob store: byte content"]
    R["Response: matching metadata or artifact byte stream"]

    C --> A
    A --> X
    X --> M
    M -->|"references content"| B
    B --> R
    M -->|"when metadata is requested"| R
```

*This diagram illustrates functional relationships, not a table schema or mandatory internal call sequence across every Nexus version. A request may also pass through proxy caches, group repositories, search indexes, and format-specific processing layers.*

### 2.1. A Component Does Not Equal One File

A Maven release can consist of `payment-core-1.4.0.jar`, `payment-core-1.4.0.pom`, and their corresponding checksums/metadata. Multiple assets can serve **a single logical component**.

Conversely, in a Docker registry, an image tag relates to a manifest, a config, and multiple layers; layers can be reused across multiple images. Do not infer “one package version = one physical file = one blob,” because the relationship can be one-to-many or content-shared per protocol semantics.

### 2.2. Client-Visible Paths Differ from Physical Locations

A Maven client may use the URL:

```text
https://nexus.example/repository/maven-releases/
  org/example/payment-core/1.4.0/payment-core-1.4.0.jar
```

Here, the repository name and path belong to the **logical access interface**. Operators should not assume the disk contains an exact `org/example/...` directory tree holding the JAR. The blob store backend may use its own identifiers and layout; Nexus manages the mapping from logical resources to physical content.

Consequence: **never restore or move an artifact by arbitrarily copying files into the blob store directory**. That bypasses metadata, checksums, and content management transactions.

## 3. What Does Metadata Actually Enable?

### 3.1. Identification and Dependency Resolution

When Maven requests GAV coordinates (**groupId, artifactId, version**), or npm requests `@acme/ui@2.3.1`, the client needs to know which packages/versions exist, which resources they contain, and where to fetch them.

Metadata serves as the directory:

```text
Package / version identifier
        |
        v
Repository and resolution rules
        |
        v
Asset path / manifest / format metadata
        |
        v
Blob reference containing the bytes to download
```

If metadata points to the wrong content or has been deleted, requests can fail even when other data remains on disk.

### 3.2. Access Control and Policy Enforcement

Nexus must know which repository a request targets and what operation is occurring: read, publish, delete, or admin. Permissions are enforced based on user, role, privilege, and repository/format context—not simply filesystem permissions on files inside the blob store.

For example, a CI job may have permission to publish to `maven-snapshots` while only having read access to `maven-releases`. During an upload, Nexus must resolve the endpoint and permissions before accepting updates to content and related records.

**Do not confuse:** artifact metadata can show a name or path, but it does not replace IAM/RBAC mechanisms. Auditing who published a version and from which pipeline may require correlating Nexus logs, CI runs, tags, and external provenance data.

### 3.3. Search, Browsing, and Reporting

The admin UI or search API enables browsing packages by name, version, repository, and sometimes format. These capabilities rely on metadata and appropriate indexing mechanisms. **Search and download do not necessarily follow the same execution path**; therefore, delayed or missing search results do not always prove a blob is lost.

Metadata also supports size calculations, per-repository statistics, asset selection for cleanup, and version auditing. Distinguish **data reported through the API/UI** from **actual blob store disk usage**: logical deletion, caches, shared layers, or compaction mechanisms can cause those two numbers to differ.

### 3.4. Content Integrity and Release Traceability

Checksums or digests allow comparing bytes received by a client with expected bytes. For example:

```text
Name:          payment-core
Version:       1.4.0
Repository:    maven-releases
Asset:         payment-core-1.4.0.jar
Size:          2,048,000 bytes
Checksum:      SHA-256: <64 hex chars>
Build/run:     8174  (reference maintained by CI)
```

*This is an illustrative record to explain relationships, not an actual Nexus JSON/YAML schema.*

A checksum answers **whether the bytes match expected content**. It does not by itself prove the artifact was produced by a trusted author or that dependencies are vulnerability-free. Proving origin requires additional controls such as signatures, trusted CI pipelines, SBOMs, provenance, and release policies. Legacy checksums like MD5/SHA-1 may still appear for ecosystem compatibility, but should not be relied upon as modern cryptographic security; prefer stronger digests like SHA-256 where workflows support them.

## 4. How Must Metadata and Blobs Coordinate During a Publish?

Consider a CI job releasing the Maven library `org.example:payment-core:1.4.0` to a hosted repository.

```mermaid
sequenceDiagram
    participant CI as CI/CD publisher
    participant NX as Nexus hosted repository
    participant META as Metadata / logical index
    participant BLOB as Blob store
    participant CLIENT as Download client

    CI->>NX: Upload POM / JAR and identity info
    NX->>NX: Authenticate, authorize, validate format/policies
    NX->>BLOB: Store content and required blob info
    NX->>META: Write/sync asset, package, checksum references...
    NX-->>CI: Publish result
    CLIENT->>NX: Request exact package / path / version
    NX->>META: Resolve logical resource
    META-->>NX: Content reference and metadata
    NX->>BLOB: Read corresponding content
    BLOB-->>NX: Byte stream
    NX-->>CLIENT: Artifact and appropriate HTTP info
```

*The diagram shows logical steps. Write ordering, transaction mechanisms, immutability, and retry behavior depend on format and version; do not assume the database and blob store share a single atomic ACID transaction.*

All of the following conditions must hold simultaneously:

1. **Publish permission:** the job is authorized to write to the target hosted repository.
2. **Valid identity:** Maven coordinates and names/paths conform to format rules; POM metadata is consistent with the published package.
3. **Content persisted:** JAR/POM bytes are complete and accompanied by appropriate integrity verification.
4. **Resolvable references:** published resources resolve properly for clients via the repository.
5. **Version policies respected:** finalized releases should not be overwritten arbitrarily; snapshots follow their own lifecycle.

If CI fails mid-process, **do not rush to republish by overwriting or touching the blob store directly**. Inspect the actual state via supported APIs/download paths, verify checksums, and apply retries safe for that format’s policies. A single failed API call does not tell you whether the system wrote both the blob and metadata.

### 4.1. When Clients Download Back

For a download request, Nexus locates the target repository, resolves the resource from path or format coordinates, verifies permissions, and reads and streams the content. If it is a **group repository**, the lookup may resolve across group members; if it is a **proxy repository**, Nexus may serve from cache or query upstream as appropriate.

Note: group member ordering and cache policies affect which artifact is returned. When multiple repositories contain resources with the same name/path, examine configuration and resolution behavior to avoid serving an unintended version.

## 5. Three Ecosystems: Maven, npm, Docker

### 5.1. Maven: GAV Coordinates, POM, JAR, and Version Metadata

In Maven, an artifact is typically identified by `groupId:artifactId:version`, plus `packaging` and optional `classifier`.

```text
org.example:payment-core:1.4.0

maven-releases/
└── org/example/payment-core/1.4.0/
    ├── payment-core-1.4.0.jar
    └── payment-core-1.4.0.pom
```

The tree above represents the **logical Maven path** used by clients, not a physical blob store directory.

- **JAR** contains the built code/resource bytes.
- **POM** is an XML file containing dependency metadata, name, and version so Maven understands how to consume the package; the POM is also an asset that must be stored and distributed.
- **`maven-metadata.xml`** can list versions or snapshot info per Maven conventions; it may be generated or updated by repository operations.
- **Nexus internal metadata** links logical paths, repositories, and stored content with information needed for APIs and administration.

A `.pom` file is “protocol metadata” semantically, yet technically it is still **byte data** that Nexus must store or return. Similarly, `maven-metadata.xml` can be a metadata resource/response downloaded by Maven clients; it should not be equated with all internal Nexus metadata records.

**Example:** for the same version `1.4.0`, being able to download the JAR while the POM is missing will break certain dependency resolution workflows. Concluding an “artifact is complete” must be based on the full set of format-required assets and usage needs, not just checking a single JAR file.

### 5.2. npm: Package Metadata and Tarball

An npm package `@acme/ui@2.3.1` typically involves two resource types:

- **Package metadata** returned by the registry: versions, dependencies, distribution info, dist-tags, etc., depending on how the client requests it.
- **Tarball `.tgz`** containing the package version’s content that the client downloads to install.

Illustrative example of partial npm protocol metadata:

```json
{
  "name": "@acme/ui",
  "dist-tags": {
    "latest": "2.3.1"
  },
  "versions": {
    "2.3.1": {
      "name": "@acme/ui",
      "version": "2.3.1",
      "dependencies": {
        "react": "^18.0.0"
      },
      "dist": {
        "tarball": "https://nexus.example/repository/npm-hosted/@acme/ui/-/ui-2.3.1.tgz"
      }
    }
  }
}
```

*This JSON only illustrates the version → tarball relationship; it is not a complete Nexus response sample or a mandatory tarball URL format. Actual paths depend on the registry and endpoint configuration.*

An important scenario is that **the `latest` dist-tag can move to point to another version**, while the bytes of an older tarball remain unchanged. Hence, changing metadata can alter the result of `npm install @acme/ui@latest` without altering stored package content. For repeatable builds, lockfiles and corresponding registry policies are required.

Additionally, dependency info in `package.json` resides inside the tarball; registry metadata can hold a separate representation to support package resolution. Both sources play related roles but are not the same stored object.

### 5.3. Docker / OCI: Tag, Manifest, Digest, and Layer

For Docker/OCI images, pay attention to the **content-addressable reference structure**:

```mermaid
flowchart TD
    TAG["Tag: registry.example/team/api:1.4.0"]
    MAN["Manifest (digest sha256:...)"]
    CONF["Image config (digest sha256:...)"]
    L1["Layer A (digest sha256:...)"]
    L2["Layer B (digest sha256:...)"]
    L3["Layer C (digest sha256:...)"]
    TAG --> MAN
    MAN --> CONF
    MAN --> L1
    MAN --> L2
    MAN --> L3
```

- **Tag** is a human-readable reference name, such as `1.4.0` or `latest`; depending on registry policy, a tag can be reassigned to a different manifest.
- **Manifest** is a JSON document per registry/OCI specification declaring the config and required layers; the manifest itself also has bytes and a digest.
- **Config and layers** are blobs with their own digests. Content can be reused across multiple images, so total image size seen by clients does not equal total new physical space required.
- **Digest** identifies a specific content object via cryptographic hash; in workflows requiring immutability, deploying by digest is more reliable than using tags alone.

Example image recorded in a deployment manifest:

```text
registry.example/team/api@sha256:<digest-64-hex>
```

*The string above is an illustrative format, not a real digest to pull.*

Do not confuse two reference layers:

1. At the **Docker/OCI protocol layer**, a tag points to a manifest; a manifest points to config/layers by digest.
2. At the **Nexus storage layer**, the system also manages repositories, permissions, content mappings, and the blob store backend. Client-visible digests **are not necessarily physical file paths** on the Nexus disk.

To run a Docker registry via Nexus, endpoints, TLS, reverse proxy, or connectors must be configured appropriately for the Docker client and Nexus version. A Maven/npm-style URL like `/repository/<name>/` does not automatically apply verbatim to every Docker deployment.

### 5.4. Quick Comparison

| Format | Client-facing identifier keys | Metadata enabling resolution | Content to read/store |
| --- | --- | --- | --- |
| Maven | `groupId:artifactId:version[:classifier]` and packaging | POM, version/snapshot lists, repository info | JAR/WAR, POM, checksums, and related assets |
| npm | Package name, version, dist-tag | Package document/packument, dependencies, tarball URL | `.tgz` tarball and served metadata content |
| Docker / OCI | Image name, tag, or digest | Tag → manifest; manifest → config/layers | Manifest, config, layers, and digest-addressed blobs |

Each format’s design determines **what constitutes an asset**, **what constitutes protocol metadata**, and **how clients reference data**. Do not design retention, backup, or integrity checks assuming one format behaves like another.

## 6. How Do Hosted, Proxy, and Group Affect Data Relationships?

### 6.1. Hosted Repository

Hosted stores artifacts published by the organization. Nexus manages version info, asset paths, and corresponding blob references to support downloads, access control, search, and cleanup. When rollback is needed, it is critical to **retain both the required content set and metadata relationships**, along with knowing which pipeline produced the artifact.

### 6.2. Proxy Repository

A proxy acts as an intermediary and cache in front of an external repository. When a dependency is requested:

1. Nexus checks cached content/metadata and refresh policies.
2. If needed, Nexus connects to upstream to retrieve information or content.
3. Data is served and may be cached for future requests per format/configuration behavior.

Consequently, the cache may hold a **partial subset** of previously requested packages and metadata. Having metadata about an upstream version does not guarantee all bytes of that version reside locally. When upstream is unavailable, uncached packages may fail to download; certain metadata needing refresh can also affect resolution.

**Scenario:** upstream metadata just added a new version, while Nexus still holds stale cached metadata. Clients may not see the new version right away; check TTL/refresh policies, upstream, and cache behavior rather than editing the database directly.

### 6.3. Group Repository

A group creates a consolidated read endpoint across format-compatible member repositories. When a client requests a path or package, Nexus resolves across the member set according to format/configuration rules.

**A group is not an independent physical copy** containing all bytes of its hosted/proxy members. The logical chain group → member repository → asset → blob explains why changing member configuration or resolution order can alter the artifact seen by clients, even though bytes in the source repositories remain untouched.

## 7. Consistency: Having Metadata Does Not Guarantee Content, and Vice Versa

Because metadata and content have different storage lifecycles, failures can manifest in different ways.

| Scenario | Possible symptoms | Appropriate investigation |
| --- | --- | --- |
| Metadata/asset intact, blob missing or unreadable | Search still shows version, but download fails | Check logs, blob store health, capacity, and backups; follow supported recovery procedures |
| Blob intact, metadata reference lost | Storage space still occupied, but path cannot resolve | Check backup/restore and supported admin tools; do not manually insert DB records |
| Search index slow to update | Search does not yet show artifact, though exact URL downloads | Check API, task/index status, and Nexus version before concluding data loss |
| Stale proxy metadata or cache miss | New version not visible, upstream error or timeout | Check upstream connectivity, cache, and format metadata policies |
| Artifact replaced under the same tag/version | Different clients pull unexpected content | Compare digests/checksums, write permissions, and immutability policies |
| Cleanup targets versions that should be kept | Artifact in production use disappears from endpoint | Review retention rules, active deployment inventory, and backups before adjusting |

**Note on transactions:** updates to data and metadata must be orchestrated by Nexus. Do not assume both places share an atomic transaction or that mid-flight failures self-heal automatically. After power loss, disk exhaustion, backend errors, or inconsistent restores, inspect logs and operational documentation for the exact version/edition, use supported APIs/tasks, and avoid editing the blob store or database by hand.

### 7.1. Distinguishing “Content Lost” from “Not Found”

Three investigation questions in order:

1. **Is access permitted?** Check authentication, authorization, endpoint, repository name, format type, and TLS certificates. `401`/`403` may indicate an identity/permission issue rather than a missing blob.
2. **Can the logical resource be resolved?** Check the exact name, version, classifier, tag/digest, URL, and info from the appropriate API/UI. A `404` alone is not enough to conclude physical data loss.
3. **If the reference exists, is the blob readable with the right bytes?** Use logs, supported verification tools, checksums/digests, and tested backup/restore procedures to verify.

HTTP `5xx` errors can originate from multiple layers (server, blob store, upstream, reverse proxy); read error messages and context rather than guessing root cause from the status code alone.

### 7.2. Artifact Immutability and Build Reproducibility

Having the same version name does not guarantee identical bytes if the workflow allows overwrites. To achieve reproducible results:

- Pin dependency versions using ecosystem mechanisms (Maven version pinning, npm lockfiles, Docker digests where needed).
- Designate authoritative repositories and avoid sources sharing names with differing contents.
- Prohibit or restrict overwriting releases that require immutability; experimental snapshots/tags have separate lifecycles.
- Store checksums/digests alongside CI run, commit, test, and deployment environment metadata.
- Retain artifacts long enough to satisfy rollback policies.

Metadata helps **locate and link**, digests help **verify bytes**, and pipeline controls **govern how bytes are built and approved**. All three are needed when release traceability and auditing are required.

## 8. Cleanup, Deletion, and Space Reclamation

A cleanup policy typically evaluates asset or component metadata/attributes—such as age, last-used time, or format-specific criteria supported by the Nexus version. When an asset is logically deleted, physical storage space may not be reclaimed right away.

```mermaid
flowchart LR
    POLICY["Policy and usage/version info"] --> SELECT["Identify content eligible for deletion"]
    SELECT --> LOGIC["Delete/mark deleted via Nexus mechanism"]
    LOGIC --> RECLAIM["Appropriate blob cleanup / compact task"]
    RECLAIM --> SPACE["Physical space can be reclaimed"]
```

Because blobs may be shared or backends may use deferred deletion, **do not sum the sizes of all tags/images and treat that as guaranteed reclaimable space**. Monitor backend usage after cleanup and account for background tasks needing time or separate execution.

**Hazardous example:** a system automatically deletes every Docker tag older than 14 days, while production is running a 30-day-old image. During scale-out or rollback, the registry may no longer supply the required content. Actively deployed artifact/digest lists and rollback retention windows must be factored into policies.

Operational rules:

- Separate retention across snapshots, experimental artifacts, and releases needing long-term retention.
- Assess impact before applying broad cleanup rules.
- Monitor repository growth, backend storage, and cleanup task duration/status.
- Never use OS commands to delete files inside the blob store as a “cleanup” substitute for Nexus.

## 9. Backup and Restore: Protect the Relationship, Not Just the Bytes

Suppose you back up only the blob directory without backing up the required metadata/configuration components. After an outage, most artifact bytes may survive, yet you cannot restore the repositories and references clients need to download them. Conversely, a database/metadata backup without blobs contains artifact records with no content left to serve.

A recovery strategy must protect **a consistent system state**, covering the components required by your Nexus architecture and deployment version:

- **Blob store content** and related storage dependencies.
- **Metadata/database** used to resolve repositories, components/assets, and content locations.
- **System configuration** needed to rebuild endpoints, connections, policies, service accounts, and integrations (protecting secrets via dedicated processes).
- **External information outside Nexus** if needed to reconstruct release history—such as CI runs, commits, deployment manifests, or test results.

Backing up blobs and metadata at **two inconsistent points in time** can yield a restored state with orphaned references or unreferenced content. Therefore, use **vendor-supported backup/snapshot procedures for the specific version, backend, and deployment model**; coordinate checkpoints/quiescing if required and test restore capability. Never rely on ad-hoc file copying while the server is continuously writing data.

### 9.1. Minimum Restore Drill

1. Define **RPO** (acceptable data loss) and **RTO** (target recovery time).
2. Select a backup whose version/config metadata matches an isolated test environment.
3. Restore components following supported procedures; start Nexus and check health.
4. Log in with a test identity, inspect the repository list, and verify read permissions.
5. Download a known Maven version, an npm tarball, and an image by previously recorded digest.
6. Verify checksums/digests and confirm a test pipeline can consume the restored artifacts.
7. Record duration, errors, and unrecoverable data, and refine the runbook.

Do not declare a restore successful merely because the Nexus process started or the admin UI is reachable. **You must verify the retrieval path from metadata down to actual content.**

### 9.2. Do Not Confuse Backups with Caches

A proxy repository can re-cache public data while upstream exists, however:

- Upstream may be deleted, altered, access-restricted, or unreachable.
- Internal artifacts in hosted have nowhere else to be fetched from if no independent source backup is kept.
- Cached metadata, version state, and authorization workflows can affect reproducibility.

Therefore, backup scope must be driven by business requirements, reproducibility, and data policies; do not assume everything in a proxy is expendable or every artifact is easy to rebuild.

## 10. Observability and Operations Grounded in the Metadata–Blob Relationship

When Nexus serves multiple development teams, monitor at minimum:

| Metric / check | Significance for metadata–blob relationship |
| --- | --- |
| Download success rate, `4xx/5xx` errors | Detects resolution, permission, upstream, or content-read issues |
| Metadata vs. download latency | Distinguishes slow version/metadata resolution from slow large-blob transfers |
| Blob store usage and growth trend | Identifies ineffective retention or disk exhaustion risk |
| DB, storage, and background task health | Detects issues at the metadata or blob layer |
| Proxy/upstream errors and cache misses | Identifies external source dependencies |
| Periodic backup/restore test results | Proves references and bytes can be restored together |
| Checksum/digest mismatch rate on checks | Detects integrity failures or wrong artifact delivery |

**Sample runbook: “Artifact appears in UI but download fails”**

1. Record the repository, format, version, URL/manifest digest, timestamp, and related CI run.
2. Test with a valid read account, confirming endpoint, role, and path.
3. Cross-check metadata/UI/API against the client request and Nexus logs around the error time.
4. Inspect backend storage health, disk capacity, I/O errors, and upstream errors if using a proxy.
5. If missing blobs or broken references are suspected, halt cleanup/migration tasks that could worsen the state; check backups and apply version-appropriate supported tools/procedures.
6. Once recovered, download the real content, verify checksum/digest, and rerun a representative pipeline.

Never manipulate internal DB tables, blob files, or metadata structures directly to patch paths. Such edits can break synchronization or fail recognition in future Nexus versions.

## 11. Case Exercises

### Exercise 1 — Identify What Is Bytes vs. Metadata

A pipeline records:

```text
Repository: maven-releases
Package:    org.example:payment-core:1.4.0
Asset path: org/example/payment-core/1.4.0/payment-core-1.4.0.jar
Checksum:   SHA-256 = <digest-64-hex>
File:       payment-core-1.4.0.jar
CI run:     build-8174
```

Identify which data represents artifact bytes, which supports asset resolution, and which CI must maintain for provenance.

**Suggested answer:** the JAR file content is the actual bytes; repository, coordinates, path, and checksum identify/verify the asset; `build-8174` is a CI/provenance reference. Do not conclude that all items reside in a single metadata table or a single blob.

### Exercise 2 — Changing Docker Tag Scenario

On Monday, tag `team/api:stable` points to manifest digest A. On Tuesday, the same tag is moved to digest B. On Wednesday morning, a new pod pulls `:stable`.

**Question:** can we guarantee the new pod runs the exact bytes of A? To ensure the same image across staging and production, which identifier should be stored and passed?

**Suggested answer:** no guarantee if tags are allowed to change targets. Reference by **manifest digest** (for example `image@sha256:...`), store the tested digest, and check permissions/retention so that content remains pullable. For multi-architecture images, note the digest of the index/manifest list versus platform-specific manifests.

### Exercise 3 — Restoring Only from the Blob Store

After an outage, operations has yesterday’s blob store copy but lost the metadata/database for the repositories. State two risks and design three additional checks for future backups.

**Suggested answer:** inability to resolve paths/versions to blobs, and missing repository state/permissions; present blobs do not prove releases can be re-downloaded. Perform consistent DB–blob–config backups via supported procedures, rehearse restores in an isolated environment, download Maven/npm/Docker packages, and verify checksums/digests.

### Exercise 4 — Classifying Causes

An npm version appears in search results, yet `npm install` fails. List at least four cause categories to check before declaring “the blob is corrupted.”

**Suggested answer:** registry URL and authentication, repository read permission, mismatched dist/tarball metadata or stale cache, unavailable upstream, network/TLS errors, cleanup policy, or blob read failure/disk exhaustion. Collect logs and actual request responses to differentiate.

## 12. Summary

In Nexus Repository, **metadata tells what an artifact is, where to find it, which repository owns it, and how it relates to versions**; **the blob store supplies the byte content for clients to download**. Both layers are only valuable when the relationship between them is consistent and recoverable.

With Maven, POMs and version metadata enable resolving JARs and dependencies; with npm, package metadata and dist-tags lead to tarballs; with Docker/OCI, tags resolve to manifests, and from there to configs and layers by digest. Hosted/proxy/group add mechanisms for storing, caching, and aggregating resources, without removing the need for integrity controls, access management, and artifact lifecycle governance.

For CI/CD operations, the most important rule is: **identify artifacts with appropriate identifiers and checksums/digests; manage content through supported APIs/workflows; back up and test-restore both metadata and blobs; and always verify real byte downloads before declaring a release safe.**
