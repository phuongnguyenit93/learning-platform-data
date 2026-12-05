# Size Limits and Reasonable Configuration Splitting

In the **ConfigMap** chapter of the **SPRING_CLOUD_KUBERNETES** module, size limits are not merely an error to handle during deployment. They help determine which data belongs in configuration, along what boundaries it should be split, and how the application must load, validate, and update those parts.

One large ConfigMap holding all configuration can make permission and update scope hard to control. Conversely, putting every key into its own ConfigMap creates more resources, dependencies, and failure points. The goal is to keep configuration groups small, clearly scoped by responsibility, and aligned with how the Spring application consumes them.

## 1. Fundamental limit: 1 MiB of data per ConfigMap

Kubernetes specifies that the data in a single ConfigMap must not exceed **1 MiB**, equal to **1,048,576 bytes**. This is a per-resource limit, not a separate quota per key or per embedded file. ConfigMap is intended for non-sensitive data; the documentation also recommends using another storage mechanism if configuration data grows too large. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Illustrative examples, using KiB with the convention 1 KiB = 1,024 bytes:

| Data inside one ConfigMap | Total | Assessment against the 1 MiB threshold |
| --- | --- | --- |
| One 700 KiB value | 700 KiB | Within limit |
| Two 600 KiB values | 1,200 KiB | Exceeds |
| Ten embedded files, 110 KiB each | 1,100 KiB | Exceeds |
| Three separate ConfigMaps, 400 KiB each | 400 KiB/resource | Each resource within limit |

This table evaluates only the data threshold. An object under 1 MiB can still be rejected due to invalid structure, oversized annotations, admission policies, or other errors.

The following actions do not add extra capacity to the same ConfigMap:

- Switching from many flat keys to a single `application.yaml` key.
- Splitting content into multiple files while keeping all of them in the same resource.
- Moving to another namespace.
- Mounting that same ConfigMap as a volume.
- Increasing JVM heap, replica count, or Spring retry settings.

The limit is enforced at the Kubernetes API before Spring ever has a chance to read the new version of the data.

## 2. Measure data bytes, not characters or YAML lines

To see how it is calculated, you can inspect the `ValidateConfigMap` function in Kubernetes v1.34.0 source code. The function sums the byte lengths of `data` and `binaryData` values and compares against the limit. For `binaryData`, this refers to the decoded binary payload from the API representation. See [ConfigMap validation source](https://github.com/kubernetes/kubernetes/blob/v1.34.0/pkg/apis/core/validation/validation.go).

Formula for the data portion under that validation check:

```text
payloadBytes =
    total UTF-8 bytes of data values
    + total binary bytes of binaryData values
```

The constant used in the check has value `1 * 1024 * 1024`; see [limit definition in Kubernetes](https://github.com/kubernetes/kubernetes/blob/v1.34.0/pkg/apis/core/types.go). When analyzing cluster behavior in detail, verify against the exact running version and policies.

Key names, metadata, and the outer manifest syntax are not included in the payload sum of that check. They still have their own validation rules and storage/transport overhead. Therefore, the size of the full YAML or JSON file is a supplementary metric, not an exact substitute measurement.

### Embedded content is also data

With this declaration:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-core
  namespace: checkout
data:
  application.yaml: |-
    # This comment is part of the stored string.
    app:
      client:
        timeout: 2s
```

Comments inside the `application.yaml` string, whitespace, and newlines in the string all count toward capacity. YAML comments outside the data field do not become a value in `data`.

The following metrics are not equivalent:

- Number of lines in the file.
- Number of visible characters.
- Java or PowerShell string length.
- Number of UTF-8 bytes.

Localized text such as Vietnamese can use multiple bytes per character. In Java, measure using UTF-8 encoding, for example:

```java
byte[] payload = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
int payloadBytes = payload.length;
```

Do not use `text.length()` as the byte count of a configuration string.

### Base64 and compression do not solve design issues by themselves

If you write a Base64 string into `data`, the encoded string still consumes capacity. Moving to `binaryData` also does not bypass the resource's total data limit.

Compressing and storing a data block can require custom decompression code and parsers. Spring Cloud Kubernetes does not automatically treat arbitrary compressed strings as configuration documents to decompress and bind. Choose that approach only when format and loading path are explicitly designed; do not treat it as a default fix for an oversized ConfigMap.

## 3. Distinguish data errors from annotation errors

A ConfigMap with a few hundred KiB payload can still fail with an error like:

```text
metadata.annotations: Too long ...
262144 bytes
```

This can be the **256 KiB** total annotation size limit, distinct from the 1 MiB payload threshold. Annotation validation sums bytes of both annotation keys and values; see [ValidateAnnotationsSize](https://github.com/kubernetes/kubernetes/blob/v1.34.0/staging/src/k8s.io/apimachinery/pkg/api/validation/objectmeta.go).

Client-side apply can write a copy of the applied configuration into the `kubectl.kubernetes.io/last-applied-configuration` annotation. For ConfigMaps holding substantial content, this copy can push annotations over the threshold even when data is under 1 MiB. That mechanism is described in [Declarative Management of Kubernetes Objects](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/).

Read the exact field reported by the API error:

| Symptom | Direction to investigate |
| --- | --- |
| Total data exceeds 1,048,576 bytes | Reduce data, split resources, or change storage |
| `metadata.annotations` exceeds 262,144 bytes | Inspect annotations and apply mechanism |
| Request too large at another layer | Inspect request size, tooling, and infrastructure |
| Valid data yet binding fails | Inspect property contract and Java types |

Server-side apply tracks field ownership via `managedFields`. It does not raise the ConfigMap data limit above 1 MiB. When switching apply modes, inspect legacy annotations and tool migration behavior; do not assume a new command automatically removes all existing metadata. See [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Do not arbitrarily delete annotations to "lighten the object" without understanding which pipeline relies on them for change management.

## 4. Measuring the size of an actual ConfigMap

Measure the **rendered output**, not only the template source file. Values injected during rendering can make the final manifest significantly larger than the template.

The PowerShell example below reads an existing ConfigMap, sums bytes, and prints only summary numbers. It does not print configuration contents:

```powershell
$ErrorActionPreference = 'Stop'

$configMapJson = kubectl -n checkout get configmap checkout-core -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Cannot read ConfigMap checkout-core'
}

$configMap = ($configMapJson -join [Environment]::NewLine) |
    ConvertFrom-Json

[long]$textBytes = 0
[long]$binaryBytes = 0

if ($null -ne $configMap.data) {
    foreach ($entry in $configMap.data.PSObject.Properties) {
        $textBytes += [System.Text.Encoding]::UTF8.GetByteCount(
            [string]$entry.Value)
    }
}

if ($null -ne $configMap.binaryData) {
    foreach ($entry in $configMap.binaryData.PSObject.Properties) {
        $binaryBytes += [Convert]::FromBase64String(
            [string]$entry.Value).LongLength
    }
}

[long]$payloadBytes = $textBytes + $binaryBytes
[long]$limitBytes = 1048576

[pscustomobject]@{
    Name = $configMap.metadata.name
    TextBytes = $textBytes
    BinaryBytes = $binaryBytes
    PayloadBytes = $payloadBytes
    LimitBytes = $limitBytes
    RemainingBytes = $limitBytes - $payloadBytes
    PayloadPercent = [Math]::Round(
        100.0 * $payloadBytes / $limitBytes, 2)
}
```

The example assumes the terminal receives valid Unicode JSON from `kubectl`. If data suffered encoding corruption before being parsed into an object, the UTF-8 measurement will no longer accurately reflect the original.

To inspect a manifest that has not yet been created, you can use JSON from the rendering step or from:

```bash
kubectl create --dry-run=client -f checkout-core.yaml -o json
```

Then feed the JSON of **one ConfigMap** into the same calculation logic. If the input is a `List` or contains multiple documents, measure each ConfigMap individually rather than summing the whole batch and comparing against a single-resource limit.

You should also test against the API server in an appropriate environment, such as:

```bash
kubectl apply --server-side --field-manager=config-size-check --dry-run=server -f checkout-core.yaml
```

A dry-run can be rejected due to permissions, conflicts, or admission; not every failure is a size error. The commands in this lesson are practice instructions, not commands from an executed run.

## 5. Select appropriate data before splitting

Faced with a fast-growing ConfigMap, ask which parts are genuinely application startup configuration.

| Content | Storage fit for purpose |
| --- | --- |
| Service URLs, timeouts, connection limits | ConfigMap if non-sensitive |
| A small set of feature flags | ConfigMap, with a defined update mechanism |
| Passwords, tokens, access keys | Secret or suitable secret management system |
| Product catalogs, price tables, per-customer data | Database or data service |
| Large rule files, multi-version datasets | File/object storage, volumes, or dedicated service |
| Models, images, large binary data | Artifact repository or suitable file storage |
| Default values tied closely to app code | Can be packaged inside artifact if lifecycle matches |

Secrets are not a "capacity upgrade" for large data. Choose storage based on sensitivity and access patterns, not on avoiding ConfigMap limits.

When using external storage, a small ConfigMap entry can hold just a version identifier, URI, or checksum. The application still needs the corresponding download path, authentication, error handling, and validation rules; Spring does not automatically fetch and apply every URI appearing in a property.

Volume mounts must also specify their backing source clearly. A volume referencing a ConfigMap still depends on the ConfigMap and its limits. Only a volume holding files from another storage backend represents a different architecture.

## 6. Split by responsibility, ownership, and change cadence

Good boundaries are usually identified by asking:

1. Do the keys serve the same component?
2. Are they owned by the same team?
3. Do they change together?
4. Who needs permission to edit or read this group?
5. Must they be updated atomically to preserve compatibility?

Example `checkout-service` application with three groups:

| ConfigMap | Core content | Change characteristics |
| --- | --- | --- |
| `checkout-core` | Client URL, timeout, retry limits | Changes alongside integration settings |
| `checkout-features` | Small feature flags | Can change independently |
| `checkout-observability` | Log levels and observability options | Adjusted by operations |

This is an illustrative design, not a requirement that every application must have three ConfigMaps.

Do not mechanically split into `part-001`, `part-002` just to fit each piece under the threshold. That approach preserves a single large data block while adding assembly work, ordering checks, and partial-failure handling.

Conversely, putting every key in its own resource increases resource count without necessarily creating useful operational boundaries. Keep together keys that must be understood and changed together.

## 7. Example of splitting and loading with Spring Cloud Kubernetes

Namespaces, ServiceAccounts, and compatible Kubernetes Config dependencies are assumed to be prepared. The manifests below use small datasets to show organization.

### Integration group

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-core
  namespace: checkout
data:
  app.client.base-url: "https://payments.example.invalid"
  app.client.timeout: "2s"
  app.client.max-attempts: "3"
```

### Feature group

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-features
  namespace: checkout
data:
  app.features.coupon-enabled: "true"
  app.features.express-checkout-enabled: "false"
```

### Observability group

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-observability
  namespace: checkout
data:
  logging.level.example.checkout: "INFO"
```

Application startup configuration:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        use-name-as-prefix: false
        include-profile-specific-sources: false
        sources:
          - name: checkout-core
            namespace: checkout
          - name: checkout-features
            namespace: checkout
          - name: checkout-observability
            namespace: checkout
      secrets:
        enabled: false
      discovery:
        enabled: false
```

The `sources` list loads three ConfigMaps; support for multiple named sources is described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

The example intentionally uses non-overlapping key groups. Disabling prefixes keeps the active property naming contract intact. If two sources accidentally contain the same key, override order still applies; splitting resources does not automatically namespace Spring keys.

Names like `checkout-core` or `checkout-features` also do not automatically tell Configuration Watcher to send refreshes to `checkout-service`. If dynamic watching is needed, the source-to-application mapping must be designed explicitly.

## 8. Costs of splitting into multiple ConfigMaps

Splitting one object into multiple objects can clarify ownership, yet does not guarantee a lighter system.

You can use an estimation model:

```text
Data volume each instance must process
    ≈ total size of sources the instance actually reads
```

This is an analytical model, not an exact predictor of heap or request counts. Clients may cache, batch-read, or read per resource; parsers and binders also allocate structures in memory.

Factors to measure when increasing source count:

- Environment preparation time and application startup time.
- Total data returned by the API, not just the selected resource count.
- Number of sources each instance genuinely needs.
- Number of instances starting or refreshing simultaneously.
- Blast radius when a shared ConfigMap changes.
- Partial configuration loading failures.

Some Spring Cloud Kubernetes branches support batch reading or per-name reading modes. Check the version in use before assuming "selecting three names means the client strictly downloads only three objects." [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) covers read modes and their impact on access permissions.

The same principle applies to DiscoveryClient, LoadBalancer, or health indicators: enable only the features needed. Do not add configuration groups and permissions for other features simply because they belong to Spring Cloud Kubernetes.

## 9. Permissions must align with the actual reading path

Splitting ConfigMaps by owning team can help organize edit permissions. However, an application's `sources` list only selects data; it does not restrict the ServiceAccount's Kubernetes permissions.

For example, if a Role allows `list` across all ConfigMaps in a namespace, the ServiceAccount has broader read access than the three listed names. If you want to restrict by `resourceNames`, ensure the client's requests are compatible; you cannot simply add name restrictions to the Role and assume all list mechanisms keep working.

Document for each source:

| Item to document | Example |
| --- | --- |
| Resource | `checkout/checkout-features` |
| Content owner | Feature team |
| Reading app identity | `checkout-service` ServiceAccount |
| Read method | Kubernetes Config Data via API |
| Required permissions | Per actual read mode |
| How new versions reach app | Designed rollout or refresh |

If a ConfigMap is shared across multiple services, one change can impact multiple consumers. Splitting by responsibility only pays off when edit permissions and deployment processes reflect those same boundaries.

## 10. Multiple ConfigMaps do not form a shared update transaction

Suppose there are two interdependent changes:

```text
checkout-core: use new protocol with payment system
checkout-features: enable feature requiring the new protocol
```

Updating both in one manifest file does not turn them into an atomic multi-resource transaction. The application or watcher can observe an intermediate state: one part is already new while the other is still old.

Therefore:

- Small keys that must remain mutually consistent may belong in the same ConfigMap.
- Independent groups can be updated separately.
- A large dataset requiring atomic consistency may need a different storage backend and versioning protocol.
- Refresh must be treated as an application update flow, not merely a "resource changed" event.

Configuration Watcher helps deliver refresh notifications, but requires properly configured watched sources, target applications, permissions, and endpoints or bus. It does not create transactions across multiple ConfigMaps. See [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Even once Environment is updated, a client already constructed from old configuration may still need to be recreated or updated via an appropriate mechanism.

## 11. Using versioning when deploying a configuration set

One approach is creating a new set of versioned resources:

```text
checkout-core-r17
checkout-features-r17
checkout-observability-r17
```

A deployment sequence can be:

1. Create and verify all resources for set `r17`.
2. Verify data contracts and compatibility across groups.
3. Update the new deployment's startup configuration to the `r17` names.
4. Create new Pods and confirm the configuration is actually loaded.
5. Retain the old set long enough to support rollback.
6. Clean up unreferenced versions per team procedures.

You can set `immutable: true` on ConfigMaps if choosing the model of creating new resources rather than mutating data under the same name. Marking immutable does not automatically update Deployment references or trigger a rollout.

Within the configuration set, give each part its own version identifier plus an expected version supplied by the deployment. The application checks that mandatory parts are present and compatible before accepting traffic.

Example contract:

```text
Expected by deployment: r17
Core group provides:    r17
Features group provides: r17
```

If a group is missing or reports a different version, the application should act according to defined policy rather than silently falling back to defaults. A duplicate version key overridden across all sources does not prove every part loaded; use distinct identifier keys per group.

This approach reduces the risk of reading a mixed-version set, though it does not turn a multi-Pod rollout into an instantaneous simultaneous switchover. During a rollout, old and new Pods can still coexist; protocols and data must tolerate that transition window.

## 12. Decision workflow when a ConfigMap grows rapidly

When a ConfigMap approaches the threshold, handle it in order:

| Step | Action | Expected outcome |
| --- | --- | --- |
| 1 | Measure rendered payload and check annotations | Identify the exact limit hit |
| 2 | List data groups and consumers | Spot redundant or misplaced data |
| 3 | Move oversized non-fit data to other storage | ConfigMap keeps its configuration role |
| 4 | Split by responsibility, lifecycle, and ownership | Establish clear operational boundaries |
| 5 | Declare sources and explicitly control duplicate keys | Effective values are explainable |
| 6 | Design updates, version checks, and rollback | Avoid mixed configuration sets |
| 7 | Re-measure startup, API reads, and refresh | Confirm the design meets production reality |

Set internal warning thresholds below the hard limit based on data growth rate, apply tooling, and operational needs. That is a team policy, not a new Kubernetes limit; nor is there a universal buffer percentage guaranteeing every manifest will be accepted.

If a ConfigMap update is rejected by the API due to size, do not assume the running configuration changed. Verify which resource version remains in place and what values the application is actually using. Increasing retries or re-triggering refresh will not make an unsaved configuration valid.

Reasonable splitting means each ConfigMap holds a configuration group you can explain: **who uses it, who owns it, how large it is, when it updates, and what else it must stay consistent with**. Resource count and individual sizes follow naturally from that design.
