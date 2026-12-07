# Collecting Stdout, Stderr, and Container Logs

In containerized environments, applications typically write logs to stdout and stderr rather than managing separate log files. The container runtime receives these streams, handles them according to its logging driver or platform mechanism, and the collection component reads and forwards them to Datadog.

This approach ties logs to the workload lifecycle and allows enrichment with container metadata. However, printing a line to stdout does not mean it has been durably persisted or delivered to Datadog. You must understand what the runtime stores, where the Agent reads from, and how long data survives when containers are replaced.

This lesson covers the delivery path, source configuration, and verification with Docker/Kubernetes in authorized environments. Snippets illustrate only the relevant sections rather than serving as full Agent installations across all platforms.

## 1. What are stdout and stderr in containers?

Every process has standard streams. The two key output streams are:

| Stream | Typical role | What to remember |
| --- | --- | --- |
| Stdout | Primary output, commonly used for operational logs | Does not guarantee every line is INFO level |
| Stderr | Error/diagnostic output | Does not guarantee every line is an alertable application error |

A library may send all logs to stderr, while an application might print error messages to stdout. Severity classification must rely on the logging contract and how the pipeline detects the level field.

Node.js example emitting synthetic records:

```javascript
console.log(JSON.stringify({
  timestamp: new Date().toISOString(),
  level: 'INFO',
  event_name: 'container_log_test',
  sequence: 1,
  message: 'Synthetic stdout record'
}));

console.error(JSON.stringify({
  timestamp: new Date().toISOString(),
  level: 'ERROR',
  event_name: 'container_log_test',
  sequence: 2,
  message: 'Synthetic stderr record'
}));
```

Both records declare explicit severity levels. The pipeline still needs to parse and recognize fields according to configuration. Never emit real customer data or application keys to test log paths.

## 2. Path from application to Datadog

```mermaid
flowchart LR
    A[Application in container] --> O[Stdout]
    A --> E[Stderr]
    O --> R[Container runtime and logging mechanism]
    E --> R
    R --> C[Agent or container log collector]
    C --> M[Metadata enrichment and source processing]
    M --> D[Datadog]
```

Platforms may introduce additional forwarding layers. When troubleshooting, map the actual path instead of assuming every container uses the same file or logging driver.

### 2.1. The runtime may wrap records

Runtime records may include a timestamp, stream name, and the application payload. Formats vary by Docker logging driver or the container runtime standard used in Kubernetes.

A collector that understands container formats unwraps the outer envelope before parsing contents. Tailing a runtime file directly as plain text can preserve the outer JSON wrapper or split lines incorrectly.

### 2.2. Files inside a container are a different path

If an application writes only to `/app/logs/app.log` without emitting to stdout/stderr, a container stdout collector will not automatically read that file.

Collecting files requires a dedicated design: the Agent reading the source through a supported method, an appropriate volume, a sidecar, or another mechanism. Avoid enabling multiple paths that collect the same content without knowing they overlap.

## 3. Choose collection scope before enabling broadly

There are two main intents:

- Collect eligible containers under a broad managed scope.
- Collect only selected sources via configuration or Autodiscovery.

Starting with a single lab service lets you verify metadata, parsing, and volume before scaling out. Collecting every container can pull in system logs, test jobs, and high-volume sources.

Scope should align with operational needs. Do not drop necessary system logs simply to lower usage tables, and do not keep every source indefinitely without an owner.

## 4. Collecting container logs with the Datadog Agent

The Agent must be deployed using the supported method for Docker, Kubernetes, or your specific platform. Log config, source read access, and metadata access are separate requirements to confirm.

A general configuration snippet may look like:

```yaml
logs_enabled: true

logs_config:
  container_collect_all: true
```

This snippet illustrates enabling logs and broad container collection per Agent capabilities. It does not grant runtime read permissions, install the Agent, or define source exclusions.

In Agent deployments supporting environment variables for these options, you might have:

```yaml
environment:
  DD_LOGS_ENABLED: "true"
  DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL: "true"
```

This configures the Agent itself; placing these on an application container will not make its logs collected automatically.

### 4.1. The Agent must see the right runtime source

Depending on the platform, the Agent may need access to log files, metadata, or runtime interfaces per installation instructions. Use a supported deployment configuration and grant the minimum permissions required.

A running Agent container does not prove it can see other containers' data. A healthy metrics pipeline does not prove logs have valid sources and read access.

### 4.2. Keep configuration in the authoritative management source

If using Compose, charts, operators, or manifests managed by another tool, edit at that source. Direct changes inside a running Agent Pod or container may be lost when the resource is recreated.

After applying changes, inspect the actual running Agent configuration and workload—not just the YAML in a repository.

## 5. Docker: select sources and set metadata

### 5.1. Check data at the runtime

For an authorized container:

```bash
docker logs --since 5m --tail 50 <APP_CONTAINER>
```

Replace `<APP_CONTAINER>` with the real name or ID. Readability depends on the logging driver, configuration, and retained data.

If logs do not appear here, check where the application is writing and whether the runtime receives them. Do not start by changing Datadog pipelines when the source itself lacks expected records.

### 5.2. Use labels for Autodiscovery logs

An illustrative Compose snippet:

```yaml
services:
  checkout-api:
    image: "<CHOSEN_APP_IMAGE>"
    labels:
      com.datadoghq.tags.env: lab
      com.datadoghq.tags.service: learning-checkout-api
      com.datadoghq.tags.version: lab-v1
      com.datadoghq.ad.logs: '[{"source":"nodejs","service":"learning-checkout-api"}]'
```

The image is a placeholder. The Agent still needs to be deployed with label-reading and log-collection support.

Standard labels provide environment/service/version identity. The Autodiscovery logs label describes the source and service per configuration rules.

### 5.3. Verify labels on the actual container

Orchestration tools can attach labels at multiple object levels. What matters is that the container seen by the Agent carries the intended metadata.

Editing a Compose file does not necessarily update already-running containers. Apply changes through your deployment lifecycle, then inspect the live resource and newly emitted data.

### 5.4. The logging driver determines readability

Different logging drivers store or forward logs differently. Do not assume every driver writes the same local file or allows collectors to use the same method.

When selecting a driver or changing forwarding paths, check compatibility with your Datadog collection method. If logs are already shipped via another driver or forwarder, having the Agent read the same content can create duplicates.

## 6. Kubernetes: read the right Pod and container

In Kubernetes, stdout/stderr are handled by the container runtime on each node. Kubelet and related components provide log access; the Agent needs a collection path compatible with the runtime and deployment method.

### 6.1. Inspect with kubectl

```bash
kubectl logs -n <NAMESPACE> <POD_NAME> -c app --since=5m --tail=50
```

The name `app` must match a container in the Pod. In multi-container Pods, specify the container explicitly so sidecar logs are not mistaken for application logs.

For a restarted container whose data is still available, check the previous run:

```bash
kubectl logs -n <NAMESPACE> <POD_NAME> -c app --previous --tail=50
```

`--previous` is not an infinite history store. Availability depends on container lifecycle and logs still retained by the platform. Centralized collection retains data under policies independent of local Pod/node files.

### 6.2. Place annotations in the Pod template

For workloads like Deployments, log annotations belong on the object read by discovery. Pod template snippet:

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: learning-checkout-api
        tags.datadoghq.com/version: lab-v1
      annotations:
        ad.datadoghq.com/app.logs: '[{"source":"nodejs","service":"learning-checkout-api"}]'
    spec:
      containers:
        - name: app
          image: "<CHOSEN_APP_IMAGE>"
```

This shows only the relevant structure, not a complete Deployment manifest.

`app` in the annotation key must match the target container name. It does not automatically map to the Deployment name, Kubernetes Service name, or image name.

### 6.3. Deployment-level annotations are not Pod annotations

Metadata on a Deployment and metadata inside its Pod template have different scopes. Editing only the outer object's metadata may leave running Pods without the annotations required for discovery.

Inspect live Pods after rollout. Data from old and new Pods can appear together during a window, so filter by version and timestamp.

### 6.4. Configure the Agent via chart

With charts supporting corresponding values, the intent can be expressed as:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
```

This example enables logs without collecting every container, allowing selected sources by design. Value names and discovery coordination must be verified against the deployed chart version.

Do not paste raw `datadog.yaml` keys directly into chart values unless the chart explicitly supports that structure. Deployment tool inputs and the resulting Agent config are two separate layers.

### 6.5. Preserve accurate source metadata

Dimensions such as container, Pod, namespace, cluster, and node identify where a log originated. Service/env/version identify the workload based on config and enrichment capabilities.

A namespace containing multiple applications should not assign a single service to all records. Nor does a sidecar automatically share the logical service of the application container simply by residing in the same Pod.

## 7. Log severity does not depend solely on the stream

A record may carry a `level` field or other severity indicator. The pipeline must interpret it into the severity users search and alert on.

### Situations to distinguish

| Situation | How to interpret |
| --- | --- |
| Stderr line has `level:INFO` | May reflect library output config; check the logging contract |
| Stdout line reports an error | Does not become INFO just because it traveled over stdout |
| Multiline stack trace | May need merging into a single event |
| Runtime startup error | May differ from business application logs |
| One request emits multiple error lines due to retries | Line count does not equal failed request count |

If a pipeline uses the stream as a hint for inferring severity, confirm that suits the application. Do not build monitors solely on lines arriving via stderr without knowing what they mean.

## 8. Single-line JSON, stack traces, and split records

### 8.1. Prefer clear record boundaries

One JSON object per line helps collectors and parsers delimit each event. If a stack trace sits inside a string field with properly escaped newlines, the application can still preserve a single logical record.

For true multiline text, configure aggregation rules matching the format. Too broad a regex merges separate events; too narrow a rule splits one error into many records.

### 8.2. Runtimes can split long lines

Very long lines or runtime/collector buffers have limits. Understand how partial records, truncation, or reassembly work along your collection path.

Do not log massive full payloads just to trace an operation. Pick sufficient explanatory fields and keep sizes bounded.

### 8.3. Check both outer wrapper and application content

If Datadog displays a field holding an entire JSON string while inner fields are not queryable, check the corresponding parsing layer. Arriving at Datadog and being parsed properly are two distinct checks.

## 9. Rotation, restarts, and data loss

### 9.1. Local logs have their own lifecycle

Runtime files or storage areas can rotate, hit size caps, or be deleted when resources terminate. A collector lagging too far behind may find the source gone before it can read it.

Know local retention limits alongside log emission rates. Do not rely on `kubectl logs` or `docker logs` working at one point in time to assume history always remains available.

### 9.2. Applications can lose data before reaching the runtime

Asynchronous logging libraries can buffer logs in memory. When a process terminates abruptly, buffered records may never be flushed to stdout/stderr.

The Agent cannot collect what never reached the source it reads. Shutdown procedures and logging libraries must be validated against real application lifecycles.

### 9.3. Collectors also have buffers and state

The Agent maintains read state and shipping mechanisms per configuration. Do not assume all data is durably preserved across every restart or node failure.

When troubleshooting, avoid deleting read state arbitrarily. Doing so can cause re-reads or gaps depending on source behavior.

### 9.4. Logging can create resource pressure

High-volume log sources can stress I/O, CPU, disk, or egress paths. Whether writes block or drop depends on the driver, library, and configuration.

Monitor volume, collection errors, and dropped-data telemetry where available. Cut noisy or overly verbose logs before simply raising buffer sizes without limit.

## 10. Avoid collecting the same content multiple times

Common scenarios:

- Application writes to both a file and stdout, and both are collected.
- A sidecar tails a file to stdout while the Agent also reads that file directly.
- The Agent reads container logs while a logging driver/forwarder ships the same data.
- Multiple collection agents on the same node target the same source.
- Static configurations unintentionally overlap with autodiscovery.

Identical message text alone does not prove duplication; two operations can emit identical messages. Use source, timestamp, event fields, and specific identifiers to investigate.

By design, document one primary route per record set. If overlapping temporarily to validate a migration, bound the scope and timeframe and account for duplicates.

## 11. End-to-end verification using both streams

### Step 1: emit synthetic data

Emit two records like the earlier example, with sequences 1 and 2 and a stable `event_name`. Record the service, environment, container/Pod, and timestamps.

### Step 2: verify at the runtime

Use the appropriate Docker/Kubernetes CLI to view the output. If only one line appears, check the application, lifecycle, and logging setup before inspecting Datadog.

### Step 3: verify Agent configuration

Confirm logs are enabled, the source is discovered, labels/annotations target the right container, and runtime access permissions are valid.

On common Linux Agent deployments, inspect status for the relevant logs section:

```bash
sudo datadog-agent status
```

Invocation differs on Windows and containers. Share diagnostic output only within authorized boundaries, and never expose configurations or sensitive values publicly.

### Step 4: search in Datadog

In the right organization/site and time range, filter by service/env and then by the parsed event if available:

```text
service:learning-checkout-api env:lab @event_name:container_log_test
```

This syntax assumes `event_name` is recognized as a custom attribute. If contents remain inside an unparsed raw message, inspect the pipeline/parsing configuration before concluding logs are missing.

### Step 5: cross-check metadata

Confirm:

- Exactly two records from the test run in the collected/searchable set.
- Service/env/version are accurate where applicable.
- Container/Pod/namespace and cluster match metadata capabilities.
- Timestamps fall within the expected window.
- Severity matches the logging contract.
- Stream can be identified via the field provided by your actual route, if retained.

Stream field names can differ by source/pipeline. Do not assume an attribute has the same name across all deployments.

### Step 6: test restart in the lab

Where permitted, restart the test workload using standard platform procedures, emit new logs, and locate the new container/Pod/version. Check where prior-run logs remain and what local source limits apply.

Do not force abrupt terminations in shared environments just for basic tests. Forced-failure data-loss tests require an isolated, authorized scope.

## 12. Common diagnostic table

| Symptom | What to check |
| --- | --- |
| No logs at runtime | App writes to a different file, hasn't logged yet, or buffer hasn't flushed |
| Runtime logs exist, Agent shows no source | Logs enabled, discovery, read permissions, and runtime scope |
| Annotation present, not applied | Pod template placement, exact container name, rollout, and Agent support |
| Service gets an unexpected name | Conflicting labels, source config, and pipelines |
| All stderr lines marked as errors | Output conventions and severity detection rules |
| JSON stays as a raw string in message | Missing parsing layer or mismatched source/pipeline |
| Stack trace split into multiple records | Line boundaries and multiline configuration |
| Duplicate logs | Multiple routes reading the same file/stdout/runtime |
| Logs lost when Pod is replaced | Source lifecycle, read latency, rotation, and buffering |
| Old logs missing via kubectl | Runtime retention caps and available resources/runs |
| Data exists outside search window | Timestamp, timezone, latency, or parsing pipeline |
| Sudden volume spike | Log level, tight error loops, or broad collect-all scope |

## 13. Managing sources at scale

Maintain a compact inventory:

| Item | What to record |
| --- | --- |
| Workload/container | Logical name and deployment scope |
| Source | Stdout/stderr or dedicated file |
| Selection method | Collect-all, labels/annotations, or other config |
| Context | Service/env/source/version and source metadata |
| Owners | Application team and collection pipeline operators |
| Limits | Rotation, line size, lifecycle, and data policies |
| Verification | Test event and query for new records |

When changing images, logging drivers, or runtimes, re-verify the log path. When decommissioning a workload, update source selection, monitors, and docs so stale collection errors do not linger.

## 14. Practice exercise and completion criteria

In an authorized environment:

1. Identify whether the application writes to stdout/stderr or a file.
2. Emit two synthetic JSON logs with explicit levels and sequences.
3. Verify the content at the container runtime.
4. Select the Agent collection scope and configure metadata for the right container.
5. Apply labels/annotations in the authoritative deployment source.
6. Check the source and logs status on the Agent.
7. Find the new records in Datadog, verifying timestamp, severity, and service.
8. Explain why stderr line count does not automatically equal failed request count.
9. Identify one duplicate-collection risk and how to prevent it.
10. Describe log rotation/restart limits and where to find prior-run data.

The lesson is complete when you can trace a record from the application stream through the runtime to Datadog and explain the attached metadata. When stdout/stderr are collected with well-defined scope, clear record boundaries, and understood lifecycles, container logs become reliable evidence for application and infrastructure investigation.