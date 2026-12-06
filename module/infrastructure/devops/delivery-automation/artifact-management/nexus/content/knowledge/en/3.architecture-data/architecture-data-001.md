# Identifying the Nexus Application, Database, and Blob Store

## 1. Three Core Components in the Artifact Storage Architecture

**Sonatype Nexus Repository** is a service for managing, distributing, and controlling software packages during the build and release process. When operating Nexus, it is important to distinguish between three concepts that are often referred to collectively as “Nexus”:

1. **Nexus Repository application (application/service):** the service process that provides the web UI, REST API, and format-specific endpoints for Maven, npm, Docker/OCI, etc.; handles authentication, authorization, request routing, repository management, and background task execution.
2. **Database (DB):** stores state and **metadata** so the application knows which repositories exist, which artifacts are recorded, the logical locations of assets, their relationships, and related configurations.
3. **Blob store:** stores the **binary content** of artifacts/assets, such as JAR files, npm packages, and container image manifests and layers. A blob store can be filesystem-based or object-storage-based if supported by the product, version, and edition.

These three components **work together to serve an artifact**, but they do not substitute for one another’s functions. Reinstalling the Nexus program without restoring data will not bring back old artifacts. Conversely, having all binary files in the blob store without the corresponding metadata or configuration means the application cannot reliably locate or serve them.

> Rule of thumb: **The application handles requests; the database tracks what an artifact is and where it belongs; the blob store holds the artifact’s data bytes.**

The goal of this lesson in the **Architecture and Data** chapter is to identify each component when designing, monitoring, backing up, or troubleshooting Nexus—especially across hosted/proxy/group repository workflows, CI/CD, Maven, npm, and Docker registries.

## 2. Logical Architecture Diagram

~~~mermaid
flowchart TB
    CI["CI / Maven / npm / Docker client"] --> NX
    CD["CD / Developer / Runtime"] --> NX

    subgraph Nexus["Nexus Repository"]
        NX["Nexus application: API, repository protocols, access permissions, background tasks"]
        META[("Database: metadata and state")]
        BLOB[("Blob store: asset content bytes")]
        NX <--> META
        NX <--> BLOB
    end

    NX <-. "Proxy: fetch packages when needed" .-> UP["Upstream registry / repository"]
~~~

This is a **logical component diagram**, not an assertion that they always reside on three separate servers. In small environments, a single Nexus instance and its data may reside on the same host with persistent storage. In other deployments, the service may connect to an external database or object storage according to a supported configuration. Multi-node/high-availability modes must be based on the supported architecture and features for the specific version/edition; you cannot simply run multiple Nexus containers sharing a single data directory and treat that as HA.

**Repository** is the concept users interact with; **blob store** is where the backend stores data. A system can have multiple repositories sharing a single blob store; you should not assume each repository maps to its own separate directory or disk.

## 3. What Is the Nexus Application Responsible For?

The Nexus application receives HTTP(S) requests, enforces policies, and coordinates the data systems:

| Responsibility | Operational example |
|---|---|
| Protocol and API delivery | Maven downloads POM/JAR; npm downloads tarballs; Docker pulls manifests and layers |
| Authentication and authorization | CI account is allowed to upload to hosted; CD account has read access |
| Repository routing | A Maven group URL queries member repositories according to configuration |
| Metadata processing and content storage | On upload, updates asset state and writes bytes to the blob store |
| Reading, caching, and distribution | Proxy fetches from upstream, caches results according to policy, and returns them to the client |
| Background operations | Cleanup, blob store compaction, metadata checks/repairs, or maintenance tasks depending on version and configuration |

The application is not a build tool replacing Maven, npm, or Docker. CI **produces artifacts**; Nexus **stores and serves artifacts**. An upload request typically touches both the database and the blob store through application logic, so you should **never directly manipulate** DB or blob files to “quickly register” an artifact.

When starting or recovering the service, there is also **runtime configuration** (for example, ports, reverse proxy, JVM resources, data directory location, DB connection parameters, and secrets). Not all configuration necessarily lives in the DB: it can reside in configuration files, environment variables, or a secret manager. System backups must therefore account for configuration stored outside the database as well.

## 4. What Metadata Does the Database Store?

The database tells Nexus which **logical objects** exist and the relationships between them. Depending on the version, package format, and deployment model, data groups may include:

- **Repository configuration and state:** hosted, proxy, group, format, endpoint, policies.
- **Component and asset information:** package coordinates, versions, paths, attributes, and retrieval details.
- **Blob references:** links between client-visible assets and physical payloads in the blob store.
- **Administrative state:** access permissions, tasks, related settings, and other system metadata.

Do not view the DB as a “simple list table”: Nexus maintains data structures, relationships, indexes, and state suited to the running version. Finding a file in the blob store and manually inserting a DB record with SQL statements is risky and can break consistency.

### The Database Management System Is Not Fixed Across All Nexus Versions

Generations of Nexus Repository 3 previously used **OrientDB**. Other deployments use embedded **H2** or external **PostgreSQL** depending on what is supported by the version and edition. These options have **distinct compatibility limits and migration procedures**.

Therefore, when inspecting an actual system, you must verify:

1. The Nexus version and edition in operation.
2. The actual database type, data location, or connection endpoint.
3. The backup, migration, restore, and support documentation corresponding to that version.

**Do not** assume that every Nexus 3 uses OrientDB, that you can switch to PostgreSQL simply by changing a URL, or that copying the DB directory across versions is a valid migration strategy.

## 5. What Data Does the Blob Store Hold?

A **blob** is stored content that the application serves back to clients. In the context of Nexus, the blob store is the payload storage layer for assets. Depending on the repository format, this can be:

| Artifact type | Example stored content |
|---|---|
| Maven | <code>.jar</code>, <code>.pom</code> files, and corresponding metadata/checksum files |
| npm | Package <code>.tgz</code> tarballs and distribution data to be served |
| Docker/OCI | Image manifests and layer/config blobs |
| Raw repository | Binaries, release packages, or documents uploaded by teams |

Two commonly encountered backend types:

- **File blob store:** data placed on a persistent filesystem, which may use a volume/PVC mounted into the Nexus host or container. Filesystem capacity, inodes, I/O, and recoverability affect the service.
- **Object storage blob store:** uses objects in an S3-compatible service if supported by the Nexus version/edition and properly configured. Access permissions, latency, availability, capacity, and storage/data-transfer costs must be monitored.

An internal **blob ID/key** may not resemble the package path seen by the client. Do not assume that a JAR file at a specific Maven coordinate sits at a filesystem path directly concatenated from <code>groupId/artifactId/version</code>. Internal key organization and metadata are Nexus implementation details.

In particular, **a blob store does not replace the database**. A list of files or bucket objects is not sufficient to reliably reconstruct all repositories, permissions, metadata, and system state.

## 6. Distinguishing Repository, Component, Asset, and Blob

The four concepts below are critical when reading the admin UI or analyzing storage usage:

| Term | Meaning | Example |
|---|---|---|
| **Repository** | Logical endpoint serving a package format and storage/distribution policy | <code>maven-releases</code>, <code>npm-hosted</code>, <code>docker-proxy</code> |
| **Component** | Package/version object according to format semantics | <code>com.example:catalog-api:1.8.0</code> |
| **Asset** | File or resource requested by a client via a path/identifier | <code>catalog-api-1.8.0.jar</code> or <code>catalog-api-1.8.0.pom</code> |
| **Blob** | Payload content managed by Nexus in a blob store | Bytes of a JAR, POM, or container layer |

Conceptual relationship for Maven:

~~~text
Repository: maven-releases (hosted)
  └─ Component: com.example:catalog-api:1.8.0
       ├─ Asset: catalog-api-1.8.0.pom ──> Blob: POM content
       └─ Asset: catalog-api-1.8.0.jar ──> Blob: JAR content

Database: component, asset, repository info, and blob references
Blob store: actual payload bytes of the assets
~~~

For Docker, the model consists of manifests, image configs, and multiple layers, which can involve multiple references/assets. Do not mechanically assume **one Docker tag = one file = one blob**. Similarly, the number of components or assets **does not translate directly** into the number of physical files or bytes consumed, because each format and storage strategy has its own characteristics.

### How Do Hosted, Proxy, and Group Relate to the Blob Store?

| Repository type | What does Nexus do? | Relationship with data |
|---|---|---|
| **Hosted** | Receives and serves artifacts published by the organization | Requires storage for payloads and metadata of uploaded content |
| **Proxy** | Forwards queries to upstream and caches according to policy | Cached content may occupy blob store space; cache state metadata must also be managed |
| **Group** | Provides an aggregated read endpoint across member repositories | Acts as an aggregation/routing layer; do not picture a group as an independent byte store holding copies of every member’s artifacts |

For example, <code>maven-public</code> (group) can include <code>maven-releases</code> (hosted) and <code>maven-central</code> (proxy). When Maven downloads a JAR via the group, the actual bytes are served from the appropriate hosted or proxy repository. **A group does not necessarily have its own blob store.**

## 7. Write Flow: From CI to Database and Blob Store

Suppose a Maven pipeline has built and tested <code>catalog-api</code> version <code>1.8.0</code>, and then uploads it to a Nexus hosted repository:

~~~mermaid
sequenceDiagram
    participant CI as CI / Maven
    participant NX as Nexus application
    participant DB as Database
    participant BS as Blob store
    CI->>NX: Upload JAR/POM to hosted endpoint
    NX->>NX: Authenticate, authorize, validate repository and policies
    NX->>BS: Write asset payload
    BS-->>NX: Confirm payload stored
    NX->>DB: Write/update metadata and blob reference
    DB-->>NX: Confirm metadata state
    NX-->>CI: Upload result
~~~

This diagram illustrates **logical responsibilities**, not the exact internal commit order or transaction mechanism of every Nexus version. Writing content and updating metadata can involve multiple steps; you cannot treat the database and blob store as a single ACID transaction merely because they sit on the same disk.

To verify that a publish is usable, CI should:

1. Check the response of the upload/deploy command.
2. Query the exact artifact via the **repository endpoint** using an account with read permission.
3. Compare the checksum or digest against the build output; do not merely verify that the version name appears in the UI.
4. Record the coordinates/version, CI run, commit, and checksum/digest in the release metadata.

With Nexus, **access via the HTTP API or ecosystem clients** is the primary integration interface. Do not copy build files straight into the blob store directory structure and expect Nexus to recognize them as assets.

## 8. Read Flow: Hosted, Proxy, and Group

### When a Client Reads from Hosted

1. The client sends a request by URL/path or package coordinates.
2. The Nexus application checks permissions and metadata to locate the matching asset.
3. Nexus retrieves the corresponding payload from the blob store.
4. Nexus returns the content to the client with the appropriate HTTP status and metadata.

If the DB recognizes the asset but the corresponding blob was deleted out of band, the client may fail to download even though the entry still appears in search results. Conversely, if only the physical payload remains while metadata is lost, that file does not automatically become an asset resolvable by Maven or npm.

### When a Client Reads Through Proxy

~~~mermaid
flowchart TD
    A["Client requests dependency"] --> G["Nexus group / proxy endpoint"]
    G --> M{"Valid content/cache available?"}
    M -- "Yes" --> B["Return stored content"]
    M -- "Not present / needs revalidation" --> U["Query upstream per policy"]
    U --> C{"Upstream returns result?"}
    C -- "Content available" --> W["Write/update cache via Nexus"]
    W --> R["Return to client"]
    C -- "Error / not found" --> E["Return appropriate status, possibly applying negative cache"]
~~~

When a proxy checks upstream, how long it retains cache, or how it responds when upstream fails depends on configuration policies. **Proxying does not guarantee every dependency is already cached.** Caching increases blob store storage requirements and can affect build behavior when upstream changes.

### When a Client Reads Through Group

The application evaluates member repositories in order, along with access permissions and content availability. The download path may resolve to an internal hosted repository or an upstream proxy depending on configuration. Member ordering and package name collisions must be managed to avoid pulling unintended dependencies; in particular, consider **dependency confusion** risks.

## 9. Identifying the Three Components on a Live System

A safe identification workflow should start from **deployment information and the admin UI**, and only then inspect underlying storage if authorized:

| What you need to know | Appropriate source to observe | Significance |
|---|---|---|
| Which Nexus version is running? | Admin UI, service version info, or deployment management tool | Determines operational documentation and support capabilities |
| Which repositories exist? | Administration → Repositories or corresponding REST API | Shows format, hosted/proxy/group type, endpoint, and policies |
| Which blob store is a repository linked to? | Repository/Blob Stores configuration in the UI | Traces the content storage backend and capacity scope |
| Which database type is used? | Deployment config, documentation for the running version | Determines backup/migration methods and monitoring points |
| Which backend is the blob store using? | Administration → Blob Stores and deployment config | Distinguishes filesystem, object storage, and related locations |
| Is the data actually downloadable? | Maven/npm/Docker client or repository API | Confirms metadata, blob payload, and access permissions together |
| Are there cleanup or compact tasks? | Scheduled tasks, logs, maintenance schedule | Explains gaps between logical deletion and reclaimed space |

Menu names, APIs, and screen layouts may vary by version and user permissions. **Seeing a repository in the UI does not prove the blob store is still healthy.** Actual verification must include an artifact read path.

### Example Read-Only API Query

In environments with appropriate permissions, you can list blob stores via the REST API. The following example illustrates a commonly used endpoint in Nexus Repository 3; replace the address and account with your actual configuration:

~~~bash
# Example Nexus base URL: https://nexus.example.internal
# curl will prompt for the corresponding password/token; do not embed secrets in commands.
curl -fsS -u "$NEXUS_USER" \
  "https://nexus.example.internal/service/rest/v1/blobstores"
~~~

This endpoint only **lists blob store configurations** when the account has sufficient permissions; it is not an API for fetching raw blobs. In production integrations, avoid printing tokens to logs and check the REST API documentation for the exact running version.

### Example Identifying Data When Running in a Container

In many Docker deployments of Nexus Repository 3, the persistent data directory is commonly mounted to <code>/nexus-data</code>. However, actual paths and storage layout must be verified from the live configuration; object storage will not reside under a local blob directory.

~~~text
Nexus container (illustrative)
  /opt/sonatype/nexus/     application installation
  /nexus-data/             persistently mounted runtime data
     blobs/                file blob store data if configured this way
     db/                   embedded DB data in applicable deployments
     log/                  operational logs
     ...                   configuration, cache, and other runtime data
~~~

Do not treat this illustrative directory layout as an exact map for all versions. If you want to check disk usage with OS-level permissions, prefer **read-only** commands such as <code>df</code> and <code>du</code> on confirmed paths. Do not manually move, rename, or delete files inside <code>blobs</code>/<code>db</code>.

## 10. Storage Capacity and Data Lifecycle

Nexus consumes storage not only through artifacts uploaded by development teams. Proxy caches, Docker layers, metadata, indexes, logs, and temporary data can also grow over time.

### Why Doesn’t Deleting a Component Immediately Free Disk Space?

On supported backends and workflows, deleting an asset/component may update logical state first, while blob bytes must be reclaimed via a **compact** task or subsequent cleanup process. Cleanup policies, maintenance tasks, blob store type, and version determine when physical space is returned.

Do not assume that deleting a 1 GB package will immediately free up exactly 1 GB on the filesystem. Nor should you run compact operations back-to-back indiscriminately: this task can be I/O-intensive and should be scheduled during appropriate maintenance windows.

Distinguish between:

| Operation | Primary target | Consequences to verify |
|---|---|---|
| Cleanup policy | Components/assets meeting lifecycle criteria | Could it accidentally delete a version still needed for deployment/rollback? |
| Delete asset/component | Metadata and data references of selected content | Should artifact download requests remain valid? |
| Compact blob store | Blob data marked as reclaimable | Is physical space freed as expected? |
| Backup and retention | Recovery copies and retention period | Can active, valid releases still be restored? |

For Docker, tags, manifests, and layers have their own reference relationships; cleanup policies must consider impacts on images currently running or needed for rollback. For npm and Maven, it is also necessary to protect released versions, versions pinned in lockfiles, or versions used by live environments.

### Metrics Worth Monitoring

- **Application:** HTTP error rate, upload/download latency, JVM heap, CPU, threads, logs, and background task status.
- **Database:** connection availability, capacity, performance, transaction errors, backlog, and backup status according to the DB type used.
- **Blob store:** free space, I/O, latency, read/write errors, object store/bucket permissions, and data growth rate.
- **Per repository:** artifact/cache size and count, growth rate, cleanup, and data groups requiring long-term retention.
- **Across the CI/CD chain:** failure rates for dependency resolution, artifact publishing, and image pulls; timestamps of errors and target repositories.

These metric groups are not interchangeable. A dashboard that only tracks disk usage may miss an unresponsive DB or denied access to an object store.

## 11. Backup and Restore: DB and Blob Store Must Be Consistent

A complete Nexus backup must account for **DB metadata/state, blob store payloads, and related configurations/secrets**. When Nexus uses an external DB or object storage, these parts may live on different systems; snapshotting only the container disk will not cover everything.

### Backup Timestamp Skew Scenario

Suppose at 10:00 Nexus wrote metadata for <code>catalog-api:1.8.0</code>, while the blob store backup was taken at 09:55. When restoring this snapshot pair, the DB may reference a JAR that does not exist in the backed-up blobs. Conversely, a blob backup newer than the DB may contain payloads that the DB does not recognize.

Therefore, the goal is not merely “having a copy of the DB and the blobs folder,” but **restoring a logically consistent state**.

~~~mermaid
flowchart LR
    A["Nexus service / config"] --> P["Consistent backup plan"]
    B[("DB metadata")] --> P
    C[("Blob payload")] --> P
    P --> K["Versioned backups with appropriate retention"]
    K --> V["Test restore in an isolated environment"]
    V --> T["Query repositories, download artifacts, verify checksum/digest"]
~~~

The specific procedure must follow **vendor-supported guidance for the DB type, blob store, and Nexus version**: this may require quiescing/stopping writes, coordinated snapshots, database backup tools, or corresponding backup mechanisms. Do not treat arbitrary hot-copying of DB and blob store directories during active uploads as a consistent backup.

A meaningful restore drill includes:

1. Restoring the necessary configuration, DB metadata, and blob payloads from a matching point-in-time pair.
2. Starting Nexus in a test environment with controlled endpoints and secrets.
3. Verifying hosted, proxy, group repositories, and expected access permissions.
4. Downloading several key Maven artifacts, npm packages, and Docker images.
5. Verifying checksums/digests against release manifests while monitoring application logs.
6. Recording actual RPO/RTO from the drill; verifying rollback capability for versions within the retention window.

If the entire database or blob store is lost without a compatible backup, **restoring repository configuration alone** is typically insufficient to reconstruct internal artifact content.

## 12. Component-Based Incident Diagnosis Matrix

| Symptom | Initial hypothesis | Targeted checks |
|---|---|---|
| Nexus UI fails to open, API returns widespread errors | Application, reverse proxy, network, JVM, or DB | Health/logs, process status, DB connection config, resources |
| UI opens but multiple repositories fail reading assets | Blob store or DB ↔ blob linkage | Storage status, access errors, blob query logs, test downloading a specific asset |
| Asset appears in UI but downloading it fails | Metadata intact, payload unreadable or read permission missing | Check account, HTTP status, blob store, logs, and checksum |
| Files/objects exist in blob store but search cannot find them | Payload lacks valid metadata or index issue | Query via API, compare state, use official repair tools if appropriate |
| Maven dependency download via proxy fails while hosted works | Upstream, proxy cache, routing, permissions, or DNS | Upstream network, proxy config, cache/negative cache, access logs |
| Docker push succeeds but pulling some layers fails | Blob payload, permissions, storage, or reverse proxy path | Check manifest/digest, layer downloads, Docker connector config, and logs |
| Disk usage does not drop much after cleanup | Physical space not yet reclaimed or data still referenced | Cleanup policy, compact task, blob store metrics, and retention plan |
| Nexus fails to start after upgrade | DB version/schema, file permissions, or configuration | Read migration logs, support matrix, upgrade guide; do not manually alter schema |

These are **hypotheses for narrowing down scope**, not definitive diagnoses from a single symptom. For example, HTTP 403 commonly suggests permissions, while 5xx errors can originate from the application, DB, blob store, or proxy; you must inspect responses, logs, and concurrent observations before concluding.

### Sequence for Investigating a CI Upload Failure

1. **Identify the request:** which pipeline, which repository, which format, artifact/version, timestamp, and HTTP status.
2. **Application:** did Nexus receive the request, does the credential have upload permission, and does the hosted repository allow writes?
3. **Database:** are there connection errors, metadata write errors, locks, or overload in the logs?
4. **Blob store:** is there sufficient space and write permission? Is the filesystem/object storage throwing errors, timing out, or hitting quota?
5. **Verify the outcome:** if the upload reported success, can the artifact be downloaded back and its checksum/digest verified?
6. **Controlled recovery:** use supported APIs, tasks, and procedures; record findings before modifying data.

Similarly for pull failures, start from URL, permissions, and HTTP status, then trace **repository → asset metadata → blob payload**. Avoid clearing caches or running compaction as a first reflex before isolating the root cause.

## 13. Operational Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| “Nexus stores everything in the database.” | The DB mainly stores state/metadata; artifact payloads typically reside in the blob store. |
| “Putting files in blobs makes packages appear in Nexus.” | Clients locate artifacts through metadata, repositories, and protocols managed by Nexus. |
| “Each repository is a separate directory.” | A repository is a logical configuration; multiple repositories can share a blob store. |
| “A group is a full copy of all hosted and proxy repos.” | A group is an aggregated endpoint and does not inherently duplicate every payload. |
| “Backing up the DB is enough to restore Nexus.” | You also need blob payloads and related configuration, plus consistency across all parts. |
| “Deleting a package immediately frees disk space.” | Appropriate cleanup/compaction workflows may be required to reclaim physical space. |
| “You can share a volume to run multiple Nexus nodes.” | HA topologies must adhere to supported requirements for clustering, DB, and storage. |
| “Object storage does not need backups.” | Storage durability does not replace versioning, backups, and consistent recovery with metadata. |

## 14. Non-Destructive Identification Exercise

In a test Nexus instance or an environment where you have read access, answer the following:

1. Which version is the service running? Does it use an embedded DB or an external DB? Where do you find that information?
2. How many **hosted**, **proxy**, and **group** repositories exist? Which repositories serve Maven, npm, and Docker?
3. Which blob store does each hosted/proxy repository reference? Which repositories share the same storage backend?
4. Pick an existing JAR or npm tarball. Distinguish its **component**, **asset**, download path, and **content bytes** in the blob store.
5. For a Docker image, identify the registry/repository, tag, and manifest digest. Why can an image not be treated as a single file?
6. In the maintenance schedule, how do cleanup and compact behave differently? Which artifacts must be retained for rollback?
7. If the database is lost while the blob filesystem remains intact, what breaks? What if only the blob store is lost? Has the restore procedure been rehearsed?

You do not need to inspect or modify database structures directly to complete this exercise. All questions can be answered from deployment configurations, the admin UI, REST APIs, logs, and authorized artifact download operations.

## 15. Architecture Summary

Trace a Maven JAR download, npm package install, or Docker image pull: the **Nexus application** receives the request and checks policies; the **database** provides identification and metadata references; the **blob store** supplies the requested payload bytes. For proxies, the application may also access upstream and cache content; for groups, it routes to member repositories.

Understanding these three boundaries lets operators design CI/CD permissions, forecast storage capacity, protect data, and investigate failures systematically. The core principle is **never decouple metadata from payload**: an artifact is truly usable only when Nexus both identifies it accurately, retrieves its content, and serves it according to access policies.
