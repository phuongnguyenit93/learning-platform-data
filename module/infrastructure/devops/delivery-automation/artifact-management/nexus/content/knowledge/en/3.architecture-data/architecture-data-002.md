# Distinguishing Repository, Component, Asset, and Blob in Sonatype Nexus Repository

## 1. Why Are These Four Concepts Easily Confused?

In **Sonatype Nexus Repository**, operators frequently encounter four terms: **repository**, **component**, **asset**, and **blob**. They describe different layers of the same package management system: from where clients connect, how Nexus groups content by format, down to each served file and the data persisted at the storage layer.

Suppose a CI/CD pipeline builds the Java service `order-api` version `2.4.0` and publishes it to Nexus. In the UI you see the repository `maven-releases`, the component `com.example:order-api:2.4.0`, and assets such as `order-api-2.4.0.jar` and `order-api-2.4.0.pom`. The binary content of these assets is stored by Nexus as **blobs** inside a **blob store**. These levels are linked together, yet they are not synonymous.

A helpful set of questions for quick identification:

- **Repository:** *Which logical store* does the client read from or publish to, with what format, URL, and policies?
- **Component:** *Which logical package or version* is Nexus managing?
- **Asset:** *Which file/object and path* is being uploaded or downloaded?
- **Blob:** *How is the actual content of that object* stored by Nexus at the storage layer?

This lesson belongs to the **Architecture and Data** section of Nexus operations: accurately distinguishing these layers is the prerequisite for configuring hosted/proxy/group repositories, integrating Maven, npm, and Docker, applying access controls, running cleanup and backups, and troubleshooting CI/CD incidents.

## 2. The Four-Layer Model

| Concept | Level | What does it represent? | Where is it viewed/queried? |
| --- | --- | --- | --- |
| **Repository** | Logical space and package-serving endpoint | A store with a format, type, URL, configuration, permissions, and policies | Repository list, registry/repository URL, REST API |
| **Component** | Package entity per format’s data model | A logical package or artifact version, which may contain multiple assets | Component list, package coordinates, REST API |
| **Asset** | Content object inside a repository | A downloadable file or object, with path, size, checksum, and metadata | Asset list, download URL, REST API |
| **Blob** | Physical/underlying stored content | The data bytes Nexus stores in a blob store and links to an asset | Storage/blob store system, Nexus diagnostics |

```mermaid
flowchart TD
    C[Client: Maven / npm / Docker / CI]
    C --> R[Repository: hosted or proxy]
    R --> P[Component: a logical package / version]
    P --> A1[Asset: .jar]
    P --> A2[Asset: .pom]
    P --> A3[Asset: -sources.jar]
    A1 --> B1[Blob: JAR content]
    A2 --> B2[Blob: POM content]
    A3 --> B3[Blob: source JAR content]
    B1 --> S[(Blob store)]
    B2 --> S
    B3 --> S
    G[Group repository: aggregated read endpoint] -.->|Queries members| R
```

This diagram shows **common relationships**, not a guarantee that every format shares an identical tree structure. Some assets are not attached to a specific component—for example, certain repository-level metadata files; how Nexus represents components and assets varies by format. A group is a routing/aggregation layer for reading from members, and does not automatically become a physical copy of all assets across its members.

A **blob** is a unit of content; a **blob store** is where multiple blobs are collected and managed. These two terms must be distinguished when inspecting storage usage, performing cleanup, or planning backups.

## 3. Repository: Access and Policy Boundary

A repository is the high-level configuration object clients interact with. Every repository has a **format** (such as Maven 2, npm, Docker, raw) and a **type** (hosted, proxy, or group). Those choices determine access paths, read/write behavior, and how packages are organized.

### 3.1. Hosted, Proxy, and Group

| Type | Function | Stores content in Nexus? | Usage example |
| --- | --- | --- | --- |
| **Hosted** | Receives content actively published/uploaded by the organization and serves it | Yes, in the configured blob store | CI publishes a JAR to `maven-releases`; pushes an image to `docker-hosted` |
| **Proxy** | Connects to an upstream registry and caches eligible content/metadata | Possibly, for data cached by the proxy | Maven resolves packages from Maven Central via `maven-central-proxy` |
| **Group** | Provides a unified read endpoint across multiple hosted/proxy members | Not an independent store holding copies of every member | Developers configure `maven-public` to use both internal and public packages |

Do not infer that **a repository physically contains all data a client can read from its URL**. For example, a client reads from `maven-public` (group), while the content is served by a hosted or proxy member. Conversely, a proxy may already store blobs fetched from upstream, whereas other packages have not yet been downloaded/cached.

Nexus also allows **multiple repositories to share a single blob store**. Therefore, a repository name is not a directory name on disk, and deleting a repository does not imply immediately freeing the corresponding bytes on the storage device.

### 3.2. Repositories Govern Permissions and Lifecycle

Operational questions are typically framed at the repository level:

- Which repository receives releases and which receives snapshots?
- Which hosted repository can a CI account publish to; which repositories can developers and runtimes read?
- Which upstream does a proxy pull from, and how does it handle metadata and cache expiration?
- Which cleanup policies, storage configurations, and component restrictions apply to each repository?
- Which endpoint must Maven, npm, or Docker clients use to resolve or publish?

In typical designs, **publish to the appropriate hosted repository**, while groups mainly simplify **read** endpoints. Repository access permissions do not replace per-artifact identity and integrity checks.

## 4. Component: Logical Identity of a Package

**Component** is the model Nexus uses to group related assets according to the rules of a package format. For Maven, a component typically corresponds to a coordinate tuple `groupId:artifactId:version`. It is not merely a file or a directory.

Example with a Maven release:

```text
Repository: maven-releases (hosted, Maven 2)
  Component: com.example:order-api:2.4.0
    Asset: com/example/order-api/2.4.0/order-api-2.4.0.pom
    Asset: com/example/order-api/2.4.0/order-api-2.4.0.jar
    Asset: com/example/order-api/2.4.0/order-api-2.4.0-sources.jar  (if published)
```

These assets have separate paths and can be downloaded individually, yet together they represent parts of one logical version `order-api:2.4.0`. When searching for a **component**, operators usually want to know *which package versions exist*; when searching for an **asset**, they usually need to know *which specific files are present*.

The component model is **format-dependent**:

- **Maven:** based on package coordinates; JAR, POM, and classifiers such as `sources` or `javadoc` can be assets of the same component. Maven metadata files at other levels do not necessarily belong to that component.
- **npm:** packages have a name (optionally scoped) and version; the tarball and related metadata are managed by Nexus according to the npm model. Do not force Maven’s JAR/POM scheme onto npm.
- **Docker/OCI:** tags, manifests, digests, layers, and indexes follow registry-specific relationships. How Nexus organizes or displays them as components/assets depends on format and deployment version; **do not equate each layer with a component**.
- **Raw or other formats:** asset grouping may differ from Maven/npm, and some assets have no associated component; observe the actual repository data and REST API output.

**Note on versioning:** a component represents a package identity per format, while asset contents can still be affected if the system permits redeploy/overwrite. For release artifacts, policies and workflows must prevent unintended overwrites.

## 5. Asset: The File or Object Served by Nexus

An **asset** is a unit of content with a path inside a repository. In Maven, `order-api-2.4.0.jar` and `order-api-2.4.0.pom` are **two separate assets** even though they belong to the same component. Each asset carries metadata for search, download, and verification, such as:

- **Repository and path:** logical location of the asset within the repository’s namespace.
- **Download URL:** the URL through which authorized clients or users can retrieve the content.
- **Content type and size:** identifies the data type and supports verification and storage calculations.
- **Checksum/hash:** e.g., SHA-256 when provided by Nexus, enabling comparison of downloaded content.
- **Creation/update timestamps or access info:** depending on format, version, and API output.
- **Link to component:** present when the format model defines a corresponding relationship.

Because **a component is a logical unit** while **an asset is a concrete object**, these two questions are distinct:

1. “Does `com.example:order-api:2.4.0` exist in Nexus yet?” → check the **component** and package attributes.
2. “Was `order-api-2.4.0-sources.jar` published?” → check the list of **assets** belonging to that version.

A metadata file, manifest, or checksum can be served as an asset depending on the format and how Nexus manages content. Do not assume every asset ends in `.jar`, `.tgz`, or `.tar`, nor assume each asset appears as a separate component.

## 6. Blob and Blob Store: Where Is the Actual Data Stored?

### 6.1. A Blob Is Content; a Blob Store Is the Container

When Nexus ingests an asset, the asset’s data is persisted at the blob storage layer. Nexus manages **metadata** about repositories, components, assets, and internal references via the system’s metadata storage mechanism; the **content bytes** reside in the blob store configured for the repository that stores the data.

A blob store can use a storage backend suited to the Nexus version/license edition and configuration—such as **file-based** or supported object storage. Do not assume the asset path in the URL is the physical path to the blob on the filesystem or the bucket object key.

Example:

```text
Logical asset URL:
  https://nexus.example.org/repository/maven-releases/
      com/example/order-api/2.4.0/order-api-2.4.0.jar

Nexus metadata:
  repository = maven-releases
  component  = com.example:order-api:2.4.0
  asset path = com/example/order-api/2.4.0/order-api-2.4.0.jar
  blob ref   = <internal reference managed by Nexus>

Blob store:
  <binary content of the JAR and corresponding storage management data>
```

The `blob ref` in the example merely illustrates the relationship; it is not a value for operators to construct manually. File/object layout and internal metadata may vary across versions and storage backends.

### 6.2. Why Not Access Blobs Directly?

Clients must **read or write through Nexus-supported endpoints and APIs**. Never manually rename, move, edit, or delete blobs on disk or in a bucket by guessing from artifact names. Doing so can desynchronize metadata and content, leaving assets visible in the UI yet impossible to download, or creating data that is difficult to recover.

Blobs can also carry a marked-for-deletion state or be involved in maintenance operations. Consequently, blob store byte usage does not necessarily drop immediately upon deleting a component or asset. Cleanup mechanisms, logical deletion, reclamation/compaction, and space recovery depend on the blob store type and maintenance tasks of the running Nexus version.

### 6.3. Do Not Conflate Checksum, Component ID, and Blob ID

These three identifiers serve different purposes:

| Data | What is it used for? | What should not be inferred |
| --- | --- | --- |
| Component coordinates (`group:name:version`, etc.) | Identify a logical package | Does not guarantee a single content file |
| Asset path and checksum | Locate/download a file and verify bytes | Not the physical path inside the blob store |
| Internal blob reference/ID | Lets Nexus link metadata to stored content | Not a stable public identifier for CI/CD to reference |

When deploying applications, use supported artifact identifiers such as Maven coordinates, npm package/version, or Docker image digests; when troubleshooting storage-layer issues, use Nexus diagnostic tools and operational procedures.

## 7. Two Typical Data Processing Flows

### 7.1. CI Publishes an Internal Artifact

```mermaid
sequenceDiagram
    participant CI as CI/CD pipeline
    participant NX as Nexus hosted repository
    participant MD as Nexus Metadata
    participant BS as Blob store
    CI->>NX: Upload order-api-2.4.0.jar / POM
    NX->>BS: Store byte content
    NX->>MD: Write/reconcile component, asset, blob reference
    NX-->>CI: Publish result per format protocol
    Note over CI,BS: Logical illustration, not describing internal transaction order
```

Pipelines publish via the Maven Deploy Plugin, `npm publish`, or `docker push` depending on format. Nexus authenticates and checks permissions per repository, enforces applicable policies, and stores content and metadata. A single component may be composed of multiple assets. The exact write sequence is a Nexus implementation detail; the diagram only represents layer responsibilities.

Clients then read the artifact back through the repository URL. CI should record **commit SHA, build ID, version, and checksum/digest** to trace the exact release, though those records serve their own purpose and do not replace Nexus internal metadata.

### 7.2. Client Downloads Dependencies Through Proxy and Group

```mermaid
flowchart LR
    M[Maven client] --> G[maven-public: group]
    G --> H[maven-releases: hosted]
    G --> P[maven-central-proxy: proxy]
    P -->|Only when needed| U[Maven Central: upstream]
    H --> A[(Internal blob store)]
    P --> A
```

When a client requests a dependency from `maven-public`, Nexus searches across members according to group rules. Hosted can serve internal packages; proxy can serve cached copies or contact upstream per configuration, then store necessary data for subsequent requests.

**Key takeaway:** the client sees the **group endpoint**, whereas the actual asset is managed by a **member repository** and cached data may sit in the proxy’s blob store. Arrows pointing to the same blob store in the diagram are merely an example of a shared configuration; hosted and proxy repositories can use different blob stores.

## 8. Comparison Example: Maven, npm, and Docker

| Item to identify | Maven | npm | Docker/OCI |
| --- | --- | --- | --- |
| Repository | `maven-releases` or `maven-public` | `npm-hosted` or `npm-group` | `docker-hosted` or `docker-group` |
| Logical component | `com.example:order-api:2.4.0` | `@example/ui-kit@1.8.0` | Image/manifest represented by Nexus according to the Docker rules of the corresponding version |
| Typical assets | `.jar`, `.pom`, `-sources.jar` | Package tarball, metadata served through the registry | Manifests, layers, and related registry objects |
| Blob | Stored content bytes of each asset | Stored bytes of package/metadata | Stored bytes of manifest/layer |
| How clients access | Maven repository URL | npm registry URL | Docker registry endpoint and image reference |

For Docker, an image **tag** such as `checkout-api:2.4.0` is a convenient reference but mutable; a **digest** identifies the manifest content. One manifest can reference multiple layers, and layers can be shared across images. Do not interpret component or asset counts in the UI as the actual count of images/layers without checking how that Nexus version represents Docker registries.

For Maven, the presence of a component **does not guarantee all expected assets are present**. A publish may be missing `-sources.jar` or an appropriate POM. Therefore, release checks typically must verify both the component and the actual assets.

## 9. Observing via the UI and REST API

With an appropriately permissioned account, operators can inspect repository lists and browse contents in the Nexus admin UI. For automated checks, the Nexus Repository 3 REST API provides endpoints at the component and asset levels; illustrative examples:

```http
GET /service/rest/v1/components?repository=maven-releases
GET /service/rest/v1/assets?repository=maven-releases
```

Responses typically include an `items` list and may include a `continuationToken` to fetch the next page. Depending on the endpoint and format, a component may have attributes like `group`, `name`, `version`, and an asset list; an asset may expose `path`, `downloadUrl`, `checksum`, `fileSize`, `contentType`, or additional fields. Do not assume every field is always present or that the JSON structure stays identical across Nexus versions.

Abbreviated mock example, **not data from a live system**:

```json
{
  "items": [
    {
      "repository": "maven-releases",
      "group": "com.example",
      "name": "order-api",
      "version": "2.4.0",
      "assets": [
        {
          "path": "com/example/order-api/2.4.0/order-api-2.4.0.jar",
          "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/example/order-api/2.4.0/order-api-2.4.0.jar"
        },
        {
          "path": "com/example/order-api/2.4.0/order-api-2.4.0.pom",
          "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/example/order-api/2.4.0/order-api-2.4.0.pom"
        }
      ]
    }
  ],
  "continuationToken": null
}
```

Do not treat the `id` returned by the REST API as a blob ID or construct URLs to the blob store from `path`. Only use fields and APIs for their supported purposes. Listing blob stores and running maintenance tasks usually require higher administrative privileges than reading components/assets.

## 10. Impact on Access Control, Cleanup, and Backup

### 10.1. Permissions and Endpoints

A CI account granted **publish** permission to a hosted repository can create new assets/components. A deployment account only needs **read** access to the repository holding approved artifacts. Read access to a group can grant access to content from its members according to Nexus’s effective permission rules; do not infer permission groups from internal blob paths.

Organizations should separate permissions for viewing metadata, downloading assets, uploading/pushing, deleting components/assets, and administering repositories/blob stores. Applying least privilege reduces the risk of accidentally deleting artifacts or altering storage configurations.

### 10.2. Cleanup, Retention, and Disk Space

During maintenance, operations carry different meanings:

1. **Identify content to keep** according to release versions, snapshots, rollback needs, and legal/operational requirements.
2. **Apply cleanup policies** appropriately at the repository level, based on criteria supported by the Nexus version.
3. **Delete components/assets through Nexus-supported mechanisms**, so metadata and content stay updated consistently.
4. **Monitor space reclamation / blob store compaction tasks** where applicable to the backend and version; physical usage may not drop immediately after logical deletion.

Note: deleting a component can affect **multiple assets**, not just one file. If you only want to check whether a single file is present, query the asset list before performing a deletion. For proxies, caches can be rebuilt from upstream when available; for internal hosted releases, deleted artifacts may be **impossible to reproduce byte-for-byte** if old pipelines, dependencies, or environments no longer exist.

### 10.3. Backup and Restore

A copy of the blob store directory or bucket **is not sufficient** to guarantee Nexus recovery, because components/assets and their references to blobs are also managed in metadata/database. A backup plan must ensure **consistency between Nexus metadata and the blob store**, while also including the configuration and data required by the documentation for the exact version and deployment backend in use.

Restore procedures should be rehearsed in a test environment: verify that repositories appear properly, components are found, assets download, and checksums/digests match. Do not verify a restore solely by checking the total byte count of the blob store.

## 11. Layer-Specific Troubleshooting

| Symptom | Layer to check | Investigation direction |
| --- | --- | --- |
| Client reports wrong endpoint, 401/403, or cannot access repo | Repository and permissions | Check URL, format, group members, auth, permissions, connector config |
| Expected package/version is missing | Component | Check name, version, scope/group, target publish repository, and CI results |
| Version is visible but a required file is missing | Asset | Inspect asset list; check whether the file was published and path is exact |
| Asset download fails while metadata still appears | Asset ↔ blob/storage | Check Nexus logs, blob store health, storage permissions, and integrity; do not edit files manually |
| Proxy misses new dependencies or returns stale metadata | Proxy repository/cache | Check upstream, TTL/cache policy, network connectivity, group config, and logs |
| Packages deleted but blob store usage has not dropped | Blob store/maintenance | Check logical deletion mechanism, compaction, and applicable task schedules |
| Need to roll back a release | Hosted repository, component, asset | Verify version and all required assets, read permission, checksum/digest, retention/backup |

An effective investigation sequence should follow: **repository URL and permissions → component identity → specific asset → blob/storage health**. Avoid starting by clearing caches or deleting blobs, as those steps can destroy diagnostic evidence or break data that is still referenced.

## 12. Practice Scenarios

### Scenario 1: One Version with Three Files

`maven-releases` contains `order-api-2.4.0.jar`, `order-api-2.4.0.pom`, and `order-api-2.4.0-sources.jar`, all sharing coordinates `com.example:order-api:2.4.0`.

**Question:** How many repositories, components, assets, and blobs are there?

**Suggested answer:** Within the scope of this example, **one repository**, **one component**, and **three assets**. Each asset has its content stored by Nexus at the blob store layer, though you cannot rigidly deduce the exact number of physical blobs or backend objects from three paths alone without knowing the actual deployment and storage state. The key takeaway is that three files do not become three components simply because there are three files.

### Scenario 2: A Group Serving Maven Central

A client configures `maven-public` and downloads `org.slf4j:slf4j-api` through a proxy member that has never cached this package before.

**Question:** Does the group create a duplicate copy of the asset in a group-specific blob store?

**Answer:** A group aggregates read sources; the proxy member fetches from upstream and caches according to its own configuration. Do not assume the group creates an extra separate physical copy.

### Scenario 3: Deleting Snapshots Yet Disk Remains Full

An operator deletes several snapshots via the UI, but device capacity does not drop proportionally.

**Question:** Should they open the blob store directory and delete large files directly?

**Answer:** No. They should check cleanup status, logical deletion, and the blob store space-reclamation mechanism in the running Nexus version. Filesystem or bucket operations that bypass metadata can corrupt the repository.

### Scenario 4: API Returns Component but Lacks Classifier

CI publishes component `com.example:order-api:2.4.0`, but a downstream consumer workflow also requires `order-api-2.4.0-sources.jar`.

**Question:** Is checking that the component exists sufficient?

**Answer:** No. You must inspect the component/version asset list and verify the exact classifier path, checksum, and download permissions. A component’s existence does not prove every file needed by consumers is present.

## 13. Key Takeaways

**Repository** defines the access point and policy; **component** identifies the logical package per format; **asset** is the specific file/object served by Nexus; **blob** is the content stored in a **blob store**. In Nexus, metadata and content work together so clients download the right artifact, yet they are not the same kind of data.

When operating build and release pipelines, use repositories to design endpoints/permissions/retention, components to query package-versions, assets to verify files and checksums, and blob stores to manage capacity, backup, and recovery. Understanding these boundaries prevents confusion between package structure, file content, proxy cache, and Nexus physical storage.
