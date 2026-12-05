# Avoiding Storing Business Data or Large Payloads in ConfigMaps

In the **SPRING_CLOUD_KUBERNETES** module, ConfigMaps deliver configuration into Spring applications running on Kubernetes. However, the ability to hold strings, YAML, or JSON does not turn a ConfigMap into a database or file repository. This lesson belongs to the **Configuration Design** chapter and focuses on defining that boundary and choosing the right integration approach.

An operable design typically keeps small parameters with configuration semantics in a ConfigMap: service addresses, timeouts, processing batch sizes, or references to a released dataset. Orders, customer profiles, inventory counts, product images, and large datasets need storage suited to their own lifecycles.

The running example is `catalog-service` in the `commerce-staging` namespace. The service reads product information from a database and uses a product taxonomy file released by version. The ConfigMap describes only how to access it and which version to use; the catalog contents are not embedded in the ConfigMap.

## 1. Distinguishing Configuration from Data Processed by the Application

You cannot classify purely by key name or file format. A value named `settings.json` can still contain thousands of business records; conversely, a small YAML document may describe only a few connection parameters.

Examine who creates the data, who modifies it, why the application reads it, and what guarantees updates require.

| Criterion | Usually Configuration | Usually Business Data |
| --- | --- | --- |
| Role | Controls how the application runs | Objects the application creates, processes, or queries |
| Updater | Development, operations, or configuration release workflow | Users, business systems, or integration flows |
| Change pattern | Controlled changes per environment or release wave | Append, edit, delete per transaction or event |
| Read pattern | Read a small set of parameters | Search, filter, paginate, aggregate, or look up by ID |
| Typical guarantees needed | Data type validation, configuration versioning, rollback capability | Data constraints, transactions, history, object-level permissions |

Concrete examples:

| Value | Design Direction |
| --- | --- |
| Inventory service call timeout of `2s` | ConfigMap |
| Maximum records per processing batch of `200` | ConfigMap; this is an algorithm parameter |
| List of 50,000 product SKUs in the current batch | Datastore or queue serving the job |
| JDBC URL containing no credentials | Can live in a ConfigMap |
| Database connection password | Secret or appropriate secret management system |
| Account balance, inventory, order status | Database or business service owning the data |
| URI and version of the taxonomy file | ConfigMap |
| Tens of MiB taxonomy file payload | Object storage, file service, or appropriate volume |
| Short list of allowed country codes to serve | Can be configuration if small and governed as configuration |

Not every business rule must leave ConfigMaps. A feature toggle or a small threshold can fit if modification permissions, validation, and blast radius are clear. When business users need to edit many records themselves, with effective date windows, approvals, audit history, and querying, consider a rule-management service or database.

A useful question is: **if you detached the application from Kubernetes, would this information still need to exist as system data, or only be supplied as deployment parameters?** That is a heuristic to inspect, not an absolute classifier.

## 2. Size Limits Are Hard Limits, Not Usage Targets

Kubernetes limits the data in a single ConfigMap to **1 MiB**, i.e., 1,048,576 bytes. Kubernetes documentation explicitly states that ConfigMaps are not designed to hold large chunks of data and recommends volumes, databases, or file services for larger needs. [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/)

Three points must be distinguished:

- Size in bytes differs from character count. Vietnamese content or Unicode characters can occupy multiple bytes in UTF-8 encoding.
- `binaryData` lets you represent binary data; it does not grant a separate quota to exceed the ConfigMap limit.
- A payload accepted by Kubernetes may still be inappropriate for its intended use.

A project team may choose a smaller budget—for example, requiring a review whenever a configuration ConfigMap exceeds 32 KiB. That is an **illustrative internal convention**, not a performance cliff or limit published by Kubernetes. Thresholds should reflect configuration style, application count, change frequency, and actual distribution method.

A 5 KiB list containing personal data still does not belong in a ConfigMap merely because it is small. A valid 80 KiB configuration file also is not automatically a bad design: examine its contents, update cadence, and security needs.

## 3. What Happens When Using a ConfigMap as a Data Store?

### 3.1. Business Flows Become Coupled to Kubernetes API Operations

Suppose every time a product's price changes, the system updates a ConfigMap. Business operations then depend on Kubernetes resource-modification permissions and pass through the Kubernetes API.

Such a design forces you to solve these problems yourself:

- Who may edit business data versus deployment parameters?
- How do you prevent two people from editing concurrently and overwriting each other's changes?
- How do you query one product by SKU?
- Where are price history and effective timestamps recorded?
- Does rolling back configuration accidentally roll back older business data too?

Kubernetes provides object update concurrency control, yet that does not provide a transaction and query model suited to a product catalog. Do not force the application to build those business guarantees on top of a configuration resource.

### 3.2. A Small Change Can Trigger Reprocessing a Large Payload

When many consumers watch the same object, an update can cause transmitting, re-reading, decoding, and reprocessing data in many places. Actual cost depends on watching, caching, mounting, and refresh mechanics; API request counts cannot be inferred solely from Pod count.

A simple calculation helps visualize **how much data consumers must reprocess**, not to predict exact cluster network load:

```text
configuration payload:          400 KiB
consumers that must reprocess:  30
updates per hour:               60

hypothetical processing volume:
400 × 30 × 60 = 720,000 KiB per hour
```

If editing one record requires reparsing the entire catalog, the ConfigMap has begun acting as a raw data synchronization mechanism. Moving the payload into a binary file or compressing strings does not solve that root cause.

### 3.3. Configuration Management and Data Management Have Different Lifecycles

An application often needs to roll back its configuration version after a bad deployment. For business data, rollback means something else: you cannot delete newly created orders just to revert to an older timeout.

Mixing both kinds of information inside one ConfigMap risks having application recovery actions affect data that must be preserved. Separating storage clarifies which objects get rolled back and which processes own data recovery.

## 4. Spotting a Bad Design Before the ConfigMap Hits Limits

The example below is a **counter-example**. It shows only two products for readability, yet the design assumes this list grows with business activity:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-service
  namespace: commerce-staging
data:
  application.yaml: |
    catalog:
      request-timeout: 2s
      products:
        - id: P1001
          name: Keyboard
          price: 490000
          available-quantity: 18
        - id: P1002
          name: Mouse
          price: 250000
          available-quantity: 42
```

The issue is not whether YAML parses or Spring binds into `List<Product>`. `products` contains entities needing updates and queries; `price` and `available-quantity` have their own business lifecycles.

If this snippet is read as a Spring property source, business data is also pulled into configuration loading. Inventory changes become application configuration source changes.

The sensible fix is keeping `catalog.request-timeout`, moving products to a datastore, and having the service read via a repository or API. For inventory owned by another service, `catalog-service` should consume that service's contract rather than copying the list into a ConfigMap.

Other warning signs to inspect:

| Symptom | Question to Ask |
| --- | --- |
| Keys shaped like `customer-123`, `order-456` | Is each key being used as a record? |
| ConfigMap edited every few seconds | Is this a configuration update or an event stream? |
| Operators repeatedly create extra ConfigMaps to hold more data | Are you sharding a datastore to dodge object limits? |
| Application must read the whole payload then filter by ID | Why not use datastore queries? |
| Need multiple versions with business effective dates | Do you need a dedicated data versioning model? |
| Contains customer content, credentials, or access-restricted data | Does ConfigMap satisfy that data protection model? |

## 5. Choosing Storage Based on Actual Requirements

| Kind of Information | Usually Appropriate Location | What Remains in the ConfigMap? |
| --- | --- | --- |
| Products, orders, inventory | Database or business service | Connection address, timeouts, schema name if applicable |
| Images, exported reports, large imports | Object storage or file service | Non-secret endpoint, bucket, or URI |
| Dictionaries, taxonomies, versioned models | Artifact repository, object storage, or suitable volume | Version, location, checksum, and load limits |
| Indexes or rebuildable temporary data | Cache or dedicated store | Cache policy and connection parameters |
| Job state, processing progress | Database, queue, or job orchestration system | Processing parameters and related resource names |
| Files needing shared filesystem access | PersistentVolume when workloads need that access model | Paths and application parameters |
| Small parameters changing with the deployment workflow | ConfigMap | The configuration content itself |

Moving data outside does not automatically require deploying a brand-new product. Reusing an existing database or object storage is often simpler than operating a new system. If a small file is truly tied to a program version and rarely changes, packaging it inside the image can also work; changing the file then means releasing a new image.

A volume provides a way to project data onto a filesystem. It does not by itself deliver transactions, per-object queries, edit history, or concurrent write semantics suited to every data type.

## 6. Keeping Only a Small Descriptor of External Data in the ConfigMap

For a large taxonomy file, split into two contracts:

1. **Configuration contract:** which dataset the application must use, where to fetch it, and processing limits.
2. **Data contract:** file format, schema version, contents, checksum, and release rules.

```mermaid
flowchart LR
    CM["Small ConfigMap: URI, version, checksum, limits"] --> CFG["Configuration of catalog-service"]
    CFG --> LOAD["Controlled data loader"]
    STORE["Object storage: versioned taxonomy file"] --> LOAD
    LOAD --> SNAP["Validated snapshot"]
    SNAP --> APP["Request handling"]
    DB["Product database"] --> APP
```

The reference should point to an identified version. A URI like `taxonomy/latest.json` can change content without changing the ConfigMap, making it hard to tell which data was used by a deployment. Versioned URIs and checksums detect such discrepancies.

Having a version number in the path alone does not guarantee immutable contents. The storage repository and release workflow must actually prevent overwriting published versions, or consumers must verify contents against a trusted checksum.

Never put access tokens, passwords, or credential-bearing URLs in a ConfigMap. For private repositories, design separate authentication via workload identity or properly managed secrets. The ConfigMap holds only the non-sensitive reference.

## 7. Small Configuration Example and Loading into Spring

The example uses a YAML file mounted into the Pod and Spring Boot's `spring.config.import`. This illustrates delivering configuration into Spring without requiring Java to call the Kubernetes API.

Namespace `commerce-staging` is assumed to exist. The URI, image, and checksum below are sample values to replace with resources from your practice environment. The placeholder checksum string is intentionally invalid so the application will not mistakenly accept a fake test value.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-runtime-v3
  namespace: commerce-staging
  labels:
    app.kubernetes.io/name: catalog-service
    app.kubernetes.io/component: api
immutable: true
data:
  application.yaml: |
    spring:
      application:
        name: catalog-service
    catalog:
      dataset:
        uri: https://artifacts.example.com/catalog/taxonomy/2026-11-01/taxonomy.json
        version: "2026-11-01"
        sha256: "<ACTUAL_SHA256_WITH_64_HEX_CHARACTERS>"
        max-download-size: 16MB
        download-timeout: 15s
```

The properties under `catalog.dataset` are application-defined. Kubernetes and Spring Cloud Kubernetes do not automatically download files or verify checksums just because these properties exist.

An illustrative Deployment showing how to mount it:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: commerce-staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: catalog-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog-service
    spec:
      automountServiceAccountToken: false
      containers:
        - name: catalog-service
          image: registry.example.com/catalog-service:1.4.0
          env:
            - name: SPRING_CONFIG_IMPORT
              value: file:/etc/catalog-config/application.yaml
          volumeMounts:
            - name: runtime-config
              mountPath: /etc/catalog-config
              readOnly: true
      volumes:
        - name: runtime-config
          configMap:
            name: catalog-runtime-v3
            items:
              - key: application.yaml
                path: application.yaml
```

Spring Boot supports directly importing external YAML files via `spring.config.import`. The `optional:` prefix is omitted here because missing mandatory configuration must be caught at startup. [Spring Boot externalized configuration mechanism](https://docs.spring.io/spring-boot/reference/features/external-config.html)

`immutable: true` aligns with the example's versioned configuration release model: to change contents, create a new ConfigMap and update the Deployment reference. It does not make the external data at the URI immutable.

The manifest focuses on configuration loading and is not yet a complete deployment with artifact-repo authentication, probes, and resource policies. Your practice image must include an application with the corresponding loader; `example.com` does not host a downloadable taxonomy.

`automountServiceAccountToken: false` is set because this sample does not call the Kubernetes API from the Java process. If the same application enables DiscoveryClient or another API-requiring feature, redesign identity and permissions for that feature. Loading mounted files does not require granting the application's ServiceAccount a Role to read ConfigMaps.

## 8. Binding the Data Descriptor Instead of Binding the Whole Product Catalog

With Java 17 or later and Spring Boot 3.x, you can represent the configuration with a small record. The example below validates the descriptor; it does not yet implement an HTTP client or taxonomy parser.

```java
package com.example.catalog;

import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.util.unit.DataSize;

@ConfigurationProperties(prefix = "catalog.dataset")
public record DatasetProperties(
        URI uri,
        String version,
        String sha256,
        DataSize maxDownloadSize,
        Duration downloadTimeout) {

    public DatasetProperties {
        if (uri == null
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "catalog.dataset.uri must be an HTTPS URI without user info");
        }
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException(
                    "catalog.dataset.version is required");
        }
        if (sha256 == null || !sha256.matches("[0-9a-fA-F]{64}")) {
            throw new IllegalArgumentException(
                    "catalog.dataset.sha256 must contain 64 hexadecimal characters");
        }
        if (maxDownloadSize == null || maxDownloadSize.toBytes() <= 0) {
            throw new IllegalArgumentException(
                    "catalog.dataset.max-download-size must be positive");
        }
        if (downloadTimeout == null
                || downloadTimeout.isZero()
                || downloadTimeout.isNegative()) {
            throw new IllegalArgumentException(
                    "catalog.dataset.download-timeout must be positive");
        }
    }
}
```

Register the configuration type in the application:

```java
package com.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(DatasetProperties.class)
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

This binding keeps the configuration source small and strongly typed. It does not create a `DatasetLoader`, download the URI, or inspect file contents. The application needs a separate component that accepts `DatasetProperties` and executes those steps.

A syntactically valid checksum is not enough to authenticate contents. The loader must compute the checksum of the actual bytes and compare it against the expected value. The trust model must also be clear: if an actor can alter both the URI and the checksum, the checksum does not stop that actor from swapping the data.

## 9. Designing the External Data Loading Lifecycle

Moving payloads out of ConfigMaps establishes the right storage boundary, yet the application still must handle downloading, validation, and version switching.

A reference workflow:

1. Read the descriptor and validate required parameters.
2. Download the artifact to a staging location with a timeout and a cap on bytes actually received.
3. Verify checksum, format, schema version, and required constraints.
4. Build the new snapshot or index without mutating the actively served snapshot in place.
5. Publish the new version through a controlled state transition.
6. Record the active version and clean up temporary data or expired versions per policy.

```text
Valid descriptor
        |
        v
Download new version to staging area
        |
        v
Verify size + checksum + schema
        |
        +-- failure --> do not publish new version
        |
        v
Build complete snapshot
        |
        v
Switch consumers to new snapshot
```

Do not trust `Content-Length` alone. Download limits must be enforced while reading the stream; if decompressing, cap the decompressed byte count too. Avoid reading an entire large file into a `String` before checking size.

Checksums should be computed over the exact agreed representation—for instance, the downloaded artifact bytes. Do not let publishers hash a compressed file while consumers hash decompressed content without an explicit contract.

Swapping a snapshot reference in memory updates state within a single process only. It creates no cross-Pod transaction, synchronizes no database, and does not guarantee every request across the cluster sees the same version. If the business requires cluster-wide consistency, design versioned routing, version tags on requests, or application-layer release coordination.

For datasets substantially larger than Pod memory, consider streaming reads, querying a data service, disk-backed indexes, or bounded caches. Do not turn a ConfigMap bloat problem into a Java out-of-memory problem.

### Handling Temporary Unavailability of the Data Repository

Decide separately for two moments in time:

| Situation | Candidate Handling Strategy |
| --- | --- |
| Initial startup, mandatory data unavailable | Do not receive traffic yet, or fail startup with a clear error |
| New version download fails, old allowed version still exists | Continue serving old version and report update failure |
| Old version exceeded its allowed business validity window | Disable the affected capability or stop taking traffic matching impact scope |
| Artifact fails checksum or schema check | Reject publishing that version; never silently skip verification |

Do not assume serving stale data is always safe. A product taxonomy file and data governing pricing or access rights can have very different freshness requirements.

If loading data is mandatory before serving, readiness must reflect that state. Liveness exists to detect process states requiring restart; do not turn every artifact-store connection hiccup into mass restarts. Startup probes can grant longer initialization time before remaining probes take over. [Kubernetes probes documentation](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

Probes do not inherently know whether a taxonomy snapshot is valid. The application must expose an appropriate health signal rather than just checking whether the HTTP port is open.

## 10. The Actual Role of Spring Cloud Kubernetes

Spring Cloud Kubernetes helps applications discover services and pull configuration from Kubernetes. Those capabilities do not make Kubernetes a business datastore.

| Component or Integration Style | Role in This Design |
| --- | --- |
| ConfigMap PropertySource | Places small configuration into Spring's property environment when reading via API |
| ConfigMap mount + Spring Boot file import | Loads configuration from filesystem; suited when apps do not need API calls for config |
| DiscoveryClient | Finds service instances when the application genuinely needs that discovery mechanism |
| Spring Cloud LoadBalancer | Picks target instances per configured integration |
| Configuration Watcher | Detects watched source changes and triggers the corresponding refresh flow |
| Database or object storage client | Reads, writes, or downloads data via the datastore's native protocol |

The ConfigMap PropertySource documentation describes using key–value pairs or an `application.yaml` file inside a ConfigMap as Spring configuration. That is why source contents must be curated rather than dumping entire datasets in and expecting binding to behave like a repository. [Spring Cloud Kubernetes ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html)

Enable only capabilities serving a concrete need. For the mounted-file example, do not add an API loader just to re-read the same configuration. If accessing the data service over Kubernetes Service DNS already suffices, adding DiscoveryClient and LoadBalancer requires a dedicated justification, such as client-side instance selection.

If choosing the API loader, verify config source read permissions against the client and Spring Cloud Kubernetes version in use. If deploying Configuration Watcher, design the controller's permissions separately from application permissions. Never grant ConfigMap write permissions to an application just so it can update a product catalog.

### Configuration Watcher Does Not Replace Data Synchronization

Mounted files updating on disk does not mean Spring refreshes application state automatically. Configuration Watcher provides a trigger mechanism to refresh Spring Cloud applications; file-based flows must still account for volume update propagation latency. [Configuration Watcher documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html)

Even once a new descriptor reaches the `Environment`, a loader still must fetch and validate the new artifact. Refreshing properties does not automatically:

- Download external files with bounded size/time limits.
- Validate checksums and schema compatibility.
- Swap business snapshots safely.
- Guarantee all Pods update simultaneously.
- Restore external data versions when an application rolls back.

Do not treat every single-product edit as a configuration refresh event. If you need near-real-time data sync, design a data API, event stream, or appropriate read/cache strategy.

## 11. Explicit Version-Based Updates and Rollbacks

The example uses immutable ConfigMaps and Pod rollouts. A taxonomy update workflow can be:

1. Publish a new artifact, such as `taxonomy/2026-12-01/taxonomy.json`.
2. Validate contents, compute checksum, and verify the artifact is reachable from the deployment environment.
3. Create a new ConfigMap, such as `catalog-runtime-v4`, referencing that exact artifact and checksum.
4. Change the Deployment's `spec.template.spec.volumes[].configMap.name` to the new ConfigMap.
5. Monitor the rollout and verify each Pod reports the expected loaded data version.
6. Retain previous configuration and artifact versions for as long as rollback requires.

Changing the reference in the Pod template causes the Deployment to create a new rollout. Conversely, editing the contents of a same-named ConfigMap does not cause a Deployment to replace Pods merely because ConfigMap data changed.

During a rolling update, old and new Pods can coexist. Before releasing, determine whether two taxonomy versions are allowed to serve side by side. If not, design a specific traffic-switching or data-compatibility strategy.

Rolling back the descriptor to `2026-11-01` works only if the old artifact still exists and the running code can parse that schema version. A Deployment rollback also does not revert product records changed in the database.

If using in-place refresh instead of rollout, add download-success verification, version-switch timeouts, and per-instance active version reporting. Do not mark a change successful just because the API accepted the ConfigMap update.

## 12. Workarounds That Dodge Limits While Keeping the Problem

| Approach | Why It Fails to Solve the Real Need |
| --- | --- |
| Split catalog across hundreds of ConfigMaps | Still pushes business data through the Kubernetes API; also forces reassembly and multi-object versioning |
| Compress JSON and store in `binaryData` | Reducing bytes still leaves data lifecycle, decompression, and query needs unsolved |
| Base64-encode an entire file into `data` | Base64 is a text encoding that increases size; provides zero security |
| Use a Secret instead of a ConfigMap for a large file | Secrets are for confidential data and share the size limit; not a large-file store |
| Put customer data into annotations or labels | Metadata is not for business payloads and imposes stricter limits |
| Create one custom resource per product record | May suit operator-managed resources, yet does not replace a business database by default |
| Grant every Pod permission to edit ConfigMaps | Widens Kubernetes privileges without a proper business transaction model |
| Pack into a single JSON key to reduce key count | Total payload and full-reparse overhead remain |

Splitting into multiple ConfigMaps remains useful when partitioning configuration cleanly by application or responsibility. What to avoid is sharding a large dataset solely to stay under single-object size limits and treating that as long-term storage.

Secrets carry their own 1 MiB per-Secret limit. Switching resource kind does not eliminate the need to choose an appropriate datastore. [Kubernetes Secret size limit documentation](https://kubernetes.io/docs/concepts/configuration/secret/#size-limit)

## 13. Observing What Actually Matters

During an incident, you need to know which configuration version and data version the application is actually running—not merely verify that the new ConfigMap was created.

Operational signals to consider:

| Information | Helps Answer |
| --- | --- |
| ConfigMap name referenced by the Pod | Which descriptor was the Pod deployed with? |
| Active data version | Has the application switched to the new version or stayed on the old one? |
| Timestamp of last successful load | How long since data was last updated successfully? |
| Downloaded bytes and download duration | Did payload size spike unexpectedly or did the artifact store slow down? |
| Checksum, schema, or timeout errors | Why was the new version rejected? |
| Per-Pod readiness status | Which instances can validly serve requests? |

Use structured logs for version codes and failure reasons; use metrics for load duration, failure counts, and payload size. Avoid putting arbitrary URIs, record IDs, or unboundedly generated versions into metric labels if doing so causes unbounded time-series cardinality growth.

Do not log the entire downloaded dataset or entire configuration merely to prove the application read it. A summary with version, checksum, size, and validation outcome is far more useful.

The commands below illustrate post-deployment observation only and were not executed in this lesson:

```shell
kubectl -n commerce-staging get configmap catalog-runtime-v3
kubectl -n commerce-staging get deployment catalog-service
kubectl -n commerce-staging get pods -l app.kubernetes.io/name=catalog-service
kubectl -n commerce-staging rollout status deployment/catalog-service
```

Rollout success reflects only the conditions declared on the Deployment and Pods. If readiness is not tied to taxonomy loading, a successful rollout still does not prove a valid taxonomy is ready.

### Estimating Value Size in a ConfigMap

In PowerShell, you can inspect a non-sensitive configuration ConfigMap and compute the byte size of its values:

```powershell
$catalogConfig = kubectl -n commerce-staging get configmap catalog-runtime-v3 -o json |
    ConvertFrom-Json

$catalogTextBytes = 0L
if ($null -ne $catalogConfig.data) {
    foreach ($entry in $catalogConfig.data.PSObject.Properties) {
        $catalogTextBytes += [System.Text.Encoding]::UTF8.GetByteCount(
            [string]$entry.Value
        )
    }
}

$catalogBinaryBytes = 0L
if ($null -ne $catalogConfig.binaryData) {
    foreach ($entry in $catalogConfig.binaryData.PSObject.Properties) {
        $catalogBinaryBytes += [System.Convert]::FromBase64String(
            [string]$entry.Value
        ).Length
    }
}

[pscustomobject]@{
    Name = $catalogConfig.metadata.name
    TextValueBytes = $catalogTextBytes
    BinaryValueBytes = $catalogBinaryBytes
    CombinedValueBytes = $catalogTextBytes + $catalogBinaryBytes
}
```

This calculates the **value payload**: UTF-8 strings and base64-decoded binary bytes. It does not measure the full JSON/YAML object size, metadata, or transport overhead, nor does it replace API server validation.

Monitor growth trends and update frequency alongside current size. Even a small ConfigMap holding continuously mutated state deserves scrutiny.

## 14. Practice: Migrating a Design to the Right Boundaries

Suppose `catalog-service` currently has three sources:

| Current Source | Contents |
| --- | --- |
| `catalog-runtime` | Timeouts, service addresses, and processing batch size |
| `catalog-products` | Product list, prices, and available quantities |
| `catalog-taxonomy` | Entire taxonomy JSON, growing with each release |

Execute the migration in this order:

1. Keep `catalog-runtime` in its configuration role; remove any credentials if present.
2. Identify the owner of products, pricing, and inventory. Move `catalog-products` to the appropriate database or business API.
3. Publish the taxonomy as an artifact with an explicit version, schema, and checksum.
4. Replace `catalog-taxonomy` contents with a small descriptor, or move that descriptor into the runtime ConfigMap per appropriate ownership boundaries.
5. Refactor code from binding business lists in configuration to using a repository/API and the artifact loader.
6. Add active-version status, load-failure policy, and appropriate readiness checks.
7. Test deployment with representative data and verify the right version is read before retiring old sources.

For migrating business data, maintain a plan to keep data consistent during transition. Never delete the old source the instant a new table is created or a new file is uploaded; confirm consumers have migrated and recovery plans remain valid.

The target outcome is being able to show clearly: ConfigMaps govern runtime behavior and version references; databases own business records; artifact stores own large files; the application validates and activates valid data for serving. DiscoveryClient, LoadBalancer, and Configuration Watcher are added only when a corresponding requirement exists in that design.
