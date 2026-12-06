# Tuning the JVM According to Your Version's Guidelines

> **Chapter:** Performance
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Tuning the JVM for Sonatype Nexus Repository according to the exact release, Java runtime, and database; allocating heap/direct memory, selecting the configuration location per package/container, observing GC and memory pressure, benchmarking, and rolling back.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Identify the Nexus version, Java runtime, database, and deployment model before tuning the JVM.
2. Distinguish heap, direct memory, OS page cache, process/container memory, and storage I/O.
3. Apply the rule of `-Xms` equal to `-Xmx` and allocate RAM according to Sonatype guidance.
4. Edit the right `nexus.vmoptions` file or `INSTALL4J_ADD_VM_PARAMS` variable based on installation type/version.
5. Avoid carrying legacy GC flags, JVM options, or Java runtimes into newer releases.
6. Measure heap, GC pauses, direct memory, RSS, OOMs, and latency before/after changes.
7. Tune by workload profile and benchmarks instead of increasing heap by intuition.
8. Plan restarts, rollbacks, and verification after JVM changes.

**Principle:** There is no single optimal JVM configuration for every Nexus instance. Verify the version, Java runtime, database, actual RAM allocated to the process/container, and workload first. Only modify parameters supported by Sonatype, one group at a time, with a baseline and rollback plan.

## 2. Why Must You Tune According to Version?

JVM options and Java packaging have changed across Nexus Repository releases. A configuration that was valid in an older version may have no effect or cause errors in a newer release.

### 2.1. Key Version Milestones

| Nexus release | Notable Change | Configuration Impact |
| --- | --- | --- |
| Before 3.78 | JVM options typically come from `bin/nexus.vmoptions`; Java runtime may depend on package or external config | Read the guide for the exact release; do not apply newer container configs by default |
| 3.78+ Docker image | `nexus.vmoptions` no longer applies to Docker images; JVM options are passed via `INSTALL4J_ADD_VM_PARAMS` | Update env/container config; do not edit vmoptions inside the image expecting it to take effect |
| 3.87+ official packages/images | Bundles the recommended Java 21 runtime | Typically no need to install separate system Java; check external JVM overrides if present |
| Current 3.98 | Release notes include additional runtime/security changes | Always cross-check release notes and new configurations before upgrading |

Nexus 3.87+ officially ships with Java 21. If an instance uses an external runtime via `APP_JAVA_HOME` or `INSTALL4J_JAVA_HOME_OVERRIDE`, check the Java Compatibility Matrix; do not arbitrarily switch to a JDK simply because the host has it installed.

### 2.2. Verify Runtime Before Making Changes

Record:

- Nexus version/build and edition;
- Actual Java vendor/version of the Nexus process;
- Linux/Windows service, Docker, or Kubernetes/Helm installation;
- Database: PostgreSQL or H2; very old versions may have used OrientDB;
- Host RAM, cgroup/container memory limit, and CPU quota;
- Blob store type, database location, and storage latency;
- Node count/HA topology;
- Current JVM options and configuration source;
- Most recent change date, restarts, and peak workloads.

Do not take `java -version` from a terminal as sole proof if Nexus uses bundled Java or a service with its own `APP_JAVA_HOME`. Inspect the process command line, startup logs, and runtime diagnostics.

## 3. Understanding Memory Regions

The JVM and Nexus use multiple memory regions; heap is only one of them.

### 3.1. Heap Memory

Heap stores Java objects created by the application. The Garbage Collector (GC) reclaims unreferenced objects.

- `-Xms`: initial/minimum heap size.
- `-Xmx`: maximum heap size.
- Sonatype requires both values to be equal in current memory guidelines.
- Increasing heap excessively does not automatically improve performance; it can starve the OS of RAM and lengthen GC pauses.

### 3.2. Direct Memory

Direct memory is allocated off-heap and supports I/O/buffers for handling large data. Flag commonly used to set the limit:

```text
-XX:MaxDirectMemorySize=<size>
```

Direct memory is not included in `-Xmx`; it must be added to the process budget. Do not set both heap and direct memory to 2/3 of RAM each, as the total will exceed host capacity.

### 3.3. Native/Process Memory

The process also needs:

- Metaspace and class metadata;
- Thread stacks;
- JIT/compiler and code cache;
- GC structures;
- Native libraries, TLS buffers, and memory-mapped files;
- JVM/runtime overhead;
- In-process agents/integrations if any.

Consequently, RSS/process memory is usually larger than heap committed/used. Container OOM can occur even when heap has not reached `-Xmx`.

### 3.4. OS Memory and Page Cache

Nexus needs RAM for the operating system, filesystem page cache, network buffers, database client, and background processes. Sonatype recommends keeping at least 1/3 of host RAM unallocated from Nexus heap/direct memory for the OS and buffers.

Do not treat unallocated RAM as wasted. The OS cache can improve blob read throughput; allocating too large a heap can shrink the cache and slow down the system.

### 3.5. Memory Budget Overview

```mermaid
flowchart TB
    RAM[Host or container memory budget]
    RAM --> JVM[JVM process]
    RAM --> OS[OS and filesystem page cache]
    JVM --> HEAP[Java heap: Xms/Xmx]
    JVM --> DIRECT[Direct memory]
    JVM --> NATIVE[Metaspace, thread stacks, JIT, GC, native overhead]
```

This is a conceptual model. In containers, the total memory limit must cover all memory charged by cgroups to the container, not just heap flags.

## 4. Memory Principles per Sonatype Documentation

The current Nexus Repository Memory Overview page (updated 20/11/2026) states the following guidelines:

1. `-Xms` and `-Xmx` must be equal.
2. The minimum heap stated on this page is `2703M`.
3. Do not increase heap above recommendations or set different min/max values without specific instruction.
4. For PostgreSQL/H2, sizing guidance references `-Xmx` around 50% of host RAM and Max Direct Memory around 25% of host RAM.
5. `max heap + max direct memory` must not exceed 2/3 of host RAM.
6. Reserve at least 1/3 of host RAM for OS/buffers.
7. If heap is above 8G, ensure the host has sufficient RAM and appropriate GC is enabled.

This is sizing guidance, not a formula replacing capacity planning. Container memory limits, database workload, page cache, HA node sizing, request rate, and storage latency all have an impact.

### 4.1. PostgreSQL/H2 Reference Examples

| Host RAM | Xms = Xmx | MaxDirectMemorySize | Minimum Remainder for OS/Overhead per Example |
| --- | --- | --- | --- |
| 8 GiB | 4 GiB | 2 GiB | 2 GiB |
| 16 GiB | 8 GiB | 4 GiB | 4 GiB |
| 32 GiB | 16 GiB | 8 GiB | 8 GiB |
| 64 GiB | 30 GiB | 16 GiB | 18 GiB |

These are example configurations published by Sonatype for PostgreSQL/H2, not recommendations to apply blindly. At 32 GiB, Compressed OOPs may be disabled, causing the JVM to consume more memory. Current documentation recommends PostgreSQL for new deployments; do not use the OrientDB column from older tables to design new deployments.

### 4.2. Checking Container Limits

For example, a container allocated 8 GiB:

- You cannot simply set an 8 GiB heap and expect the container to have enough memory;
- Heap and direct memory must fit within the container budget;
- Native memory and OS/container overhead still require room;
- Cgroup limits may be lower than host RAM; calculate based on the value actually allocated to the container.

For Kubernetes, check `resources.requests` and `resources.limits.memory`; JVM heap does not automatically equal the memory limit. If the limit is lower than heap + direct + native overhead, the container may get `OOMKilled`.

## 5. Choosing Heap and Direct Memory

### 5.1. Do Not Increase Heap to Fix Every Symptom

Heap pressure can be caused by:

- High concurrent requests or large metadata scans;
- Heavy search/query workloads;
- Many components/assets or metadata cache;
- Cleanup/compact tasks running alongside traffic;
- Plugins or integrations causing object retention;
- Memory leaks or bugs;
- Heap genuinely too small for the profile.

However, high latency can also come from disk I/O, network, database, upstream proxy, or GC pauses. Before increasing heap, cross-check GC logs, heap occupancy, CPU, database, storage, and request latency.

### 5.2. Budget Calculation Example

16 GiB host using PostgreSQL per Sonatype's example:

```text
Host RAM:                 16 GiB
Heap Xms/Xmx:              8 GiB
Max Direct Memory:         4 GiB
Remaining host RAM:        4 GiB
```

The remaining 4 GiB is for the OS, filesystem cache, and native/process overhead. If sidecars, monitoring agents, or the database run on the same host, they must also fit within the budget; configurations must be reduced or workloads separated.

### 5.3. H2 and PostgreSQL

Do not apply legacy database examples as a long-term production plan. Current System Requirements recommend PostgreSQL; embedded H2 is only suitable for small workloads within published limits, and container-based deployments are not supported with H2 per the requirements page.

When migrating from H2 to PostgreSQL, memory topology also changes because the database can run off-host from Nexus. Calculate heap/direct for the Nexus process, then size PostgreSQL separately; do not add off-host database RAM into the Nexus JVM budget.

### 5.4. HA

In HA, memory sizing applies per node. Do not divide total cluster RAM across nodes and configure each node as if sharing a single heap. Each node requires sufficient RAM, CPU, and its own memory budget per the profile and reference architecture.

## 6. Garbage Collection (GC)

GC reclaims heap but also consumes CPU and can introduce pauses. Check which collector is currently running before changing flags.

### 6.1. Current Java Runtime

Official Nexus 3.87+ bundles ship with Java 21. Modern JVMs have default GCs selected based on runtime/heap/platform. Do not add an old GC flag simply because you saw it in a blog post or a legacy release's `nexus.vmoptions`.

### 6.2. G1GC and Legacy Java 8

The Memory Overview page lists `-XX:+UseG1GC` under the **Legacy Java 8 Only** section for heaps of 8GB and above. That guidance applies to that legacy runtime; do not mechanically copy the flag to Java 21.

If running legacy Java 8/older Nexus, check the Java compatibility matrix and exact release documentation. Enabling G1GC does not replace proper heap/direct sizing and GC pause monitoring.

### 6.3. Reading GC Symptoms

| Symptom | Possible Indication | Next Check |
| --- | --- | --- |
| Heap occupancy remains high after full GC | Retained objects, cache, leak, or insufficient heap | Heap dump/GC logs, object histogram, allocation |
| Long GC pauses | Large heap, allocation pressure, or unsuitable collector/flags | GC logs, pause percentiles, CPU |
| Frequent GCs while heap is not high | High allocation rate or workload burst | Allocation profiling, request/task concurrency |
| High CPU during GC | GC pressure or heap/object churn | GC CPU time, allocation rate |
| Container `OOMKilled` while heap is under `Xmx` | Direct/native/threads/page cache or cgroup limit | RSS, cgroup memory, NMT if allowed |

Do not automatically try to reduce GC pauses by adding stacks of `-XX` flags unsupported by Sonatype. Collect logs/profiling over short windows with a data protection plan.

## 7. Configuring the JVM by Installation Type

### 7.1. Standard Self-Hosted Installation

Sonatype documents JVM startup options in:

```text
$install-dir/bin/nexus.vmoptions
```

Each JVM option sits on its own line. Before editing:

1. Confirm the process actually reads this file.
2. Back up the current file and record its checksum.
3. Edit the exact memory lines (`-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`).
4. Keep the remaining properties intact.
5. Ensure file ownership/permissions match the user running Nexus.
6. Restart Nexus per the service procedure.
7. Verify startup logs and runtime arguments.

Example structure:

```text
-Xms8G
-Xmx8G
-XX:MaxDirectMemorySize=4G
```

Only use this example when the host/process budget matches, such as the 16 GiB PostgreSQL/H2 example in the table above. Do not replace the entire file with these three lines, as the file may contain other necessary runtime properties.

### 7.2. Docker Images from Nexus 3.78 Onward

Starting with Nexus Repository 3.78, `nexus.vmoptions` does not apply to Docker images. JVM configuration uses the environment variable:

```text
INSTALL4J_ADD_VM_PARAMS
```

Docker Compose example:

```yaml
services:
  nexus:
    image: sonatype/nexus3:<version-pinned>
    environment:
      INSTALL4J_ADD_VM_PARAMS: >-
        -Xms4G -Xmx4G
        -XX:MaxDirectMemorySize=2G
    deploy:
      resources:
        limits:
          memory: 8G
```

This is an illustrative example for an 8 GiB container limit, not a universal sizing. Compose `deploy.resources` may behave differently depending on the runtime; verify that Docker/Swarm/Kubernetes actually enforces the limit. Do not use the `latest` tag in production.

### 7.3. Kubernetes/Helm

With Helm charts/operators, pass JVM params via the values/environment mechanism supported by the chart/version. Do not edit running pods directly because changes will be lost on reschedule/upgrade.

Check:

- Pod memory request/limit;
- `INSTALL4J_ADD_VM_PARAMS` env in the rendered manifest;
- Actual Java runtime;
- Restart rollout and readiness;
- `OOMKilled`/restart counts;
- Persistent data volume and database connection.

Charts/operators may have specific configurations for the JVM. Use the values schema for the exact chart release instead of guessing keys.

### 7.4. Windows Service

For Windows services, Sonatype documents configuring `nexus.vmoptions`, but when Nexus is already installed as a Windows service, file changes may not be picked up automatically by the service; installation documentation notes the service may need to be reinstalled to pick up configuration changes set by the installer.

Before changing:

1. Identify how the service was installed and its version.
2. Back up the service configuration and vmoptions.
3. Follow the Windows service instructions for your release.
4. Perform the restart/reinstall per supported guidance.
5. Verify the process command line and new JVM args.

Do not uninstall the service by guesswork; ensure the data directory and service identity are preserved.

## 8. Java Runtime and Upgrades

### 8.1. Bundled Java

Starting in Nexus 3.87, official packages/images include bundled Java 21. This reduces the need to manage a separate system Java, though it does not mean every custom Java option from an older runtime should be retained.

### 8.2. Java Compatibility Matrix

If using an external runtime, check:

- Which Java major versions are supported for your Nexus version;
- Tested vendor/distribution;
- `APP_JAVA_HOME` or overrides currently in effect;
- Whether native/JVM agents are compatible with the new Java;
- Truststore/certificates and DNS behavior after upgrade;
- Whether GC flags/diagnostic options are still valid.

### 8.3. Upgrades and Custom Options

Before upgrading:

1. Compare the new `nexus.vmoptions` against the old file.
2. Review each custom option individually; do not copy all blindly.
3. Verify options are still accepted by the new Java bundle.
4. Revalidate the memory budget and container limits.
5. Benchmark after the upgrade using the same workload.

Sonatype notes that the Java 21 bundle from 3.87+ has a new default truststore; custom certificates added to the old Java truststore may need to be reconfigured. Although not directly a memory setting, this can cause outbound integrations to fail after an upgrade; include it in smoke tests.

## 9. Not Just the JVM: System Limits Affecting Performance

System Requirements emphasizes that Nexus is typically more limited by I/O (disk and network) than by CPU. JVM tuning will not resolve:

- Blob store disk latency/throughput;
- PostgreSQL latency/connection pools;
- Network congestion or reverse proxy timeouts;
- DNS/upstream registry latency;
- File descriptor limits;
- Container CPU throttling;
- Cleanup/compact tasks competing for I/O;
- Excessive concurrent requests/threads.

Before increasing heap, check CPU, disk queues, storage latency, database waits, network, and file descriptors. Sonatype's sizing profile is an overall node guide (CPU/RAM/requests), not a direct heap table.

### 9.1. When to Upgrade Node/Profile Instead of Heap?

Consider upgrading the profile or scaling out when:

- Request rates consistently exceed the profile;
- CPU/thread pools or I/O saturate even while heap is healthy;
- Many parallel consumers cause queuing to grow;
- HA deployments need additional nodes per the reference architecture;
- Database/storage have been optimized and remain the bottleneck;
- A node needs to serve workloads in a different trust/availability domain.

Do not replicate nodes merely to mask a memory leak; identify the root cause first.

## 10. Observing the JVM After Tuning

### 10.1. Pre-Change Baseline

Record at minimum:

| Metric | Why It Is Needed |
| --- | --- |
| Heap used/committed/max | Identify heap pressure |
| Direct memory | Detect off-heap pressure |
| Process RSS/cgroup memory | Compare against `Xmx` and container limit |
| GC count/time/pause | Evaluate collector and pauses |
| CPU/process throttling | Distinguish GC/CPU contention |
| Thread count | Spot concurrency/thread growth |
| Request latency/errors | Determine user impact |
| Upload/download throughput | Measure actual repository workload |
| Disk I/O latency/queue | Detect storage bottlenecks |
| Database latency/connections | Detect DB bottlenecks |

### 10.2. GC Logs and Diagnostics

JVM logging flags change across Java versions. Prefer GC logging syntax supported by the actual Java runtime and Sonatype documentation. Do not use old Java 8 flags on Java 21 without verification.

When a heap dump/thread dump is required:

- Verify output path and free disk space beforehand;
- Protect dumps as they may contain repository metadata, credentials, or sensitive information;
- Capture during a controlled maintenance/diagnostic window;
- Do not capture multiple large heap dumps consecutively in production;
- Delete/retain according to policy after analysis.

### 10.3. Before/After Comparison

Keep the workload and measurement window comparable:

- Same client mix (Maven/npm/Docker);
- Same cache hit/miss ratio;
- Same artifact sizes;
- Same concurrency and request rate;
- Same database/blob store/network;
- Compare p50/p95/p99, 5xx, throughput, GC pauses, and RSS.

If you change heap while benchmarking a different load, you cannot conclude the new configuration is better.

## 11. Safe Tuning Workflow

1. Record version/runtime/database/deployment topology.
2. Collect baselines during peak and normal hours.
3. Identify the specific symptom: heap OOM, direct OOM, GC pauses, or host OOM.
4. Cross-check Sonatype memory guidelines and profile sizing.
5. Select one small change (heap/direct or runtime) backed by a hypothesis.
6. Back up configuration and prepare a rollback.
7. Test in staging with a representative workload.
8. Deploy via a supported maintenance window/rolling method.
9. Verify new JVM args, startup, readiness, and repository operations.
10. Monitor across enough peak cycles; compare with baseline.
11. Keep or roll back based on data, not intuition.
12. Update runbooks and configuration-as-code.

Do not change multiple JVM flags simultaneously. If performance worsens, changing one variable at a time isolates the cause.

## 12. Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Nexus fails to start after edit | Wrong unit, typo, unsupported option, or heap/direct exceeds memory | Read `jvm.log`/`nexus.log`, roll back vmoptions/env |
| Container `OOMKilled` | Heap + direct + native exceeds cgroup limit | Check cgroup/RSS; recalculate full memory budget |
| `OutOfMemoryError: Java heap space` | Insufficient heap, leak, or object retention | GC/heap analysis; increase heap only if budget allows |
| `OutOfMemoryError: Direct buffer memory` | Direct memory limit or workload buffers | Inspect direct allocation/I/O; check guidance before increasing |
| Prolonged GC pauses | Heap/GC/allocation pressure | GC logs, allocation rate, heap sizing, Java runtime |
| Low heap but high process RSS | Direct/native/threads/file mapping/page cache | OS/cgroup metrics, NMT if supported |
| Editing vmoptions has no effect | Docker 3.78+ or different Windows service config | Check the config source matching the deployment |
| Incompatible Java version | External JVM override or different bundle | Java compatibility matrix and process args |
| Slow after upgrade | Runtime/GC/database/storage/custom options changed | Compare release notes, GC, DB, and I/O baseline |
| Nexus slow while heap is normal | Disk/network/DB/upstream/thread saturation | Analyze layers outside the JVM first |
| License/custom certs lost after upgrade | Bundled Java truststore changed | Re-import CA per guide and test outbound |

### 12.1. Distinguishing Heap OOM from Container OOM

- `Java heap space`: JVM cannot allocate more objects on the heap.
- `Direct buffer memory`: direct memory region cannot satisfy an allocation.
- `OOMKilled`/exit 137: container runtime or OS terminated the process due to memory pressure; may not produce a Java stack trace.
- Host swap/major page faults: host is out of memory even if the JVM has not thrown an OOM.

Check exit reasons, kernel/container events, and memory cgroups; do not read `nexus.log` alone.

## 13. Hands-On Lab: Tuning Memory for a Nexus Node

### Lab Prerequisites

- Self-hosted Nexus Repository lab;
- Able to record Nexus version and Java runtime;
- Controlled host or container RAM;
- Lab PostgreSQL or H2;
- Access to Prometheus/JMX/OS metrics and logs;
- Configuration backup and rollback capability.

Do not practice changing production JVM memory in this lab.

### Step A — Survey

1. Record version, Java, database, and deployment type.
2. Determine host RAM and cgroup limit.
3. Capture currently running `-Xms`, `-Xmx`, and `MaxDirectMemorySize`.
4. Measure heap/direct/RSS/GC/CPU/storage/request latency.
5. Run a resolve/download/upload workload with defined sizes and concurrency.

### Step B — Calculate Budget

For a 16 GiB PostgreSQL lab host, refer to the configuration in Memory Overview:

```text
-Xms8G
-Xmx8G
-XX:MaxDirectMemorySize=4G
```

Verify roughly 4 GiB remains for OS/native/buffers and other processes. If the container limit is lower than host RAM or the database shares the host, recalculate; do not copy the example verbatim.

### Step C — Edit the Right Mechanism

- Standard install: back up and edit `bin/nexus.vmoptions`.
- Docker 3.78+: pass `INSTALL4J_ADD_VM_PARAMS` in the deployment manifest.
- Kubernetes: edit Helm values/env per chart version.
- Windows service: follow service configuration instructions and confirm the service picks up the new values.

### Step D — Restart and Verify

1. Restart the lab instance.
2. Check startup logs for absence of JVM option errors.
3. Verify the process uses the new `Xms`/`Xmx`/direct values.
4. Check health/readiness and UI.
5. Resolve dependencies via proxy/group.
6. Upload a test artifact to hosted.
7. Check logs and metrics.

### Step E — Compare

| Metric | Baseline | Post-Tuning |
| --- | --- | --- |
| Heap max | Fill in | Fill in |
| Peak heap used | Fill in | Fill in |
| Peak direct/RSS | Fill in | Fill in |
| GC pause p95 | Fill in | Fill in |
| CPU | Fill in | Fill in |
| Download p95 | Fill in | Fill in |
| Upload throughput | Fill in | Fill in |
| 5xx/error rate | Fill in | Fill in |
| Container/host memory headroom | Fill in | Fill in |

### Step F — Rollback

1. If startup fails or OOM occurs, stop the rollout.
2. Restore the backed-up vmoptions/env manifest.
3. Restart via the service/container orchestration procedure.
4. Verify health, repository reads/writes, and the task scheduler.
5. Document the root cause, logs, and metrics to plan the next tuning attempt.

**Pass criteria:** correct runtime and config source identified; heap/direct within RAM budget; instance starts; artifact reads/writes work; metrics prove no increase in GC pauses/OOM and no reduction in OS memory headroom.

## 14. Production Checklist

- [ ] Nexus version/build and Java runtime verified.
- [ ] External JVM overrides documented if present.
- [ ] Correct config source used per package/container/Windows service.
- [ ] `-Xms` equals `-Xmx` per guidelines.
- [ ] Combined heap and direct memory do not exceed budget.
- [ ] At least 1/3 of host RAM reserved for OS/buffers per guidelines.
- [ ] Container memory limits calculated from cgroup, not host RAM.
- [ ] GC flags match Java major version; legacy Java 8 flags not copied to Java 21.
- [ ] Database topology and sizing reviewed separately.
- [ ] CPU, I/O, network, DB, and file descriptors checked before increasing heap.
- [ ] Baseline exists for p95/p99, GC pauses, RSS, and throughput.
- [ ] Config backup, maintenance window, and rollback ready.
- [ ] Staging benchmark passed before production rollout.
- [ ] HA sizing applied per node.
- [ ] Custom JVM options reviewed after every Nexus upgrade.
- [ ] Heap dumps/GC logs secured with appropriate retention.
- [ ] Alerts configured for heap/direct/RSS/OOM/GC pauses.

## 15. References

Cross-reference Sonatype documentation for your exact Nexus release/deployment:

1. [Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, RAM budget, and sizing examples; page updated 20/11/2026.
2. [Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `nexus.vmoptions`, memory arguments, and container environment variables.
3. [Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java version, profile sizing, RAM, database, and I/O considerations.
4. [Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): package/service/container setup.
5. [Run as a Service](https://help.sonatype.com/en/run-as-a-service.html): service runtime and Windows service behavior.
6. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): comparing vmoptions and custom configurations during upgrades.
7. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 and external Java runtime.
8. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-runtime-compatibility-matrix.html): Java support by release.

## 16. Summary

JVM tuning for Nexus starts with version and topology, not with increasing `-Xmx`. Heap, direct memory, native memory, OS page cache, and container limits all consume resources; Sonatype recommends `-Xms` equal to `-Xmx`, bounding heap/direct within an appropriate RAM fraction, and reserving at least one-third of RAM for the OS/buffers. The 16 GiB PostgreSQL/H2 example sets heap to 8 GiB and direct to 4 GiB, but should only be used after confirming the actual budget.

Configuration paths have also evolved: standard installs use `nexus.vmoptions`, Docker from 3.78 uses `INSTALL4J_ADD_VM_PARAMS`, and Nexus 3.87+ ships with bundled Java 21. Legacy Java 8 GC flags should not be copied to Java 21. Before and after each change, measure heap/direct/RSS, GC pauses, latency, upload/download throughput, and I/O; if results do not improve or memory headroom drops, roll back and investigate database/storage/network instead of continuing to raise heap.
