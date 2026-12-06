# Organizing Environment Configuration and JVM Parameters

> **Chapter:** Installation
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Context:** Sonatype Nexus Repository manages, distributes, and controls Maven, npm, Docker, and other artifacts in CI/CD. Runtime configuration must ensure reliable service startup, preserve data across upgrades, handle traffic smoothly, and support recovery after failures.

## 1. Objectives and Scope

After completing this lesson, you will be able to:

1. Distinguish between **application startup config**, **JVM parameters**, **Nexus runtime properties**, and **repository state**; identify where each is managed.
2. Structure configuration for Nexus Repository 3 installed natively on Linux, running in Docker, or deployed on Kubernetes.
3. Explain `-Xms`, `-Xmx`, `-XX:MaxDirectMemorySize`, and Java system properties, and how they relate to host/container RAM limits.
4. Execute safe configuration changes: inventory → prepare → edit config → start → verify → recover.
5. Diagnose errors caused by JVM flags, data paths, write permissions, secrets, and resource limits.

This lesson focuses on self-hosted Nexus Repository 3. **Paths, filenames, images, and JVM flags may change across versions or deployment models.** Before applying changes to production, verify your version, Java compatibility matrix, system requirements, and matching configuration docs. Sizing numbers here are educational examples, not universal recommendations.

## 2. Four Configuration Layers to Keep Separate

A Nexus installation has no single "master config file." Organize configuration by **origin**, **lifecycle**, and **responsibility** across four layers:

| Layer | Examples | Where Typically Managed | How Changes Apply |
| --- | --- | --- | --- |
| **1. Runtime environment** | Image/binary version, systemd service, port mappings, DNS, TLS proxy, volumes, CPU/RAM limits | OS, systemd, Docker Compose, Kubernetes/Helm, IaC | Infrastructure deployment and appropriate restart |
| **2. JVM/bootstrap** | `-Xms`, `-Xmx`, direct memory, `-Dkaraf.data`, `-Djava.io.tmpdir`, JVM logging | `bin/nexus.vmoptions` for archives; `INSTALL4J_ADD_VM_PARAMS` for newer Docker images | Usually requires process restart |
| **3. Nexus application** | Application port and context path, supported settings via `nexus.properties` | `$NEXUS_DATA/etc/nexus.properties` (overrides defaults) | Depends on property, usually requires restart |
| **4. State and domain config** | Hosted/proxy/group repos, upstream URLs, roles/privileges, blob stores, cleanup policies, scheduled tasks | Nexus-managed database/metadata via UI/API and backing storage | Managed via supported UI/API/admin tools |

**Crucial distinction:** JVM parameters govern how the Java process runs. They do not replace repository settings; creating `docker-hosted` or changing publish roles belongs to the application/domain layer. Conversely, raising `-Xmx` will never fix missing blob store read permissions or a misconfigured Docker registry mapping.

```mermaid
flowchart TB
    IA["IaC / OS / orchestration"] --> BOOT["Service, binary, or container image"]
    IA --> STORAGE["Volume, CPU/RAM, DNS, and network"]
    JVM["JVM options and Java system properties"] --> BOOT
    BOOT --> NEXUS["Nexus Repository process"]
    STORAGE --> NEXUS
    CFG["nexus.properties: application config"] --> NEXUS
    NEXUS <--> META["Metadata/database: repos, roles, policies"]
    NEXUS <--> BLOB["Blob store: artifact bytes"]
    CLIENT["Maven / npm / Docker / CI/CD"] <--> NEXUS
```

### 2.1. Installation vs. data

In archive distributions, the program directory typically contains `bin/`, `etc/`, and `system/`, while the default data directory is typically `sonatype-work/nexus3`. In official Docker images, the application typically resides at `/opt/sonatype/nexus` and data at `/nexus-data`, which requires a persistent volume mount.

| Component | Purpose | What to Preserve on Upgrade |
| --- | --- | --- |
| Installation/image | Executable code and JVM/bootstrap files of the current release | Record version, checksum/digest, replace with compatible build |
| Data directory | Instance config, logs, persistent state, and local stored data | Consistent backup/restore; do not mis-mount |
| External DB/blob store (if used) | Metadata or artifact bytes on dedicated storage services | Coordinate backup/restore with the data directory |
| Systemd/Compose/Helm manifests | Service execution, env vars, secret mounts, resource limits | Store in reviewed, version-controlled config repos |
| Secrets and certificates | Credentials, encryption keys, TLS/keystores | Manage in secret stores, protect permissions, ensure recoverability |

**Never store CI-published artifacts inside the installation directory**, and never expect data to survive container removal without a mounted persistent volume.

## 3. Effective Configuration Precedence

A parameter can appear in multiple places; never assume any environment variable can override any Nexus property. Loading order and precedence depend on **parameter type** and **packaging format**:

1. **Binary/image, version, and JDK:** select a supported distribution or image; Java is bundled or supplied as required by that release.
2. **JVM launcher:** reads arguments from the active bootstrap source. For archives, this is typically `$NEXUS_HOME/bin/nexus.vmoptions`. For **Sonatype Docker images from Nexus 3.78 onward**, JVM flags use `INSTALL4J_ADD_VM_PARAMS` rather than `nexus.vmoptions` as in older releases.
3. **Application defaults:** `$NEXUS_HOME/etc/nexus-default.properties` defines built-in defaults. Sonatype recommends leaving it untouched.
4. **Application overrides:** `$NEXUS_DATA/etc/nexus.properties` declares supported properties that override `nexus-default.properties`.
5. **Configured state inside Nexus:** repositories, privileges, scheduled tasks, and DB-backed settings are managed via UI/API. Do not try to express everything in `.properties` files.

For example, suppose a reverse proxy serves `https://repo.example.internal` while Nexus listens internally on port 8081. Container ports, proxy ingress, and `application-port` belong to **different layers**. If the reverse proxy routes traffic to the wrong port, changing `-Xmx` will not resolve a `502 Bad Gateway` error.

> **Version scope:** Sonatype currently documents self-managed Nexus Repository running with Java 21, and releases from 3.78 bundle the product-supplied JVM; older releases have different requirements. Changing `JAVA_HOME` does not guarantee the launcher uses that Java. Always verify the effective Java/JDK path for your exact version and image.

## 4. Organizing Configuration on Linux or VMs

### 4.1. Reference directory layout

```text
/opt/nexus/
  nexus-3.x.y/                 # Program files for one version
  current -> nexus-3.x.y/     # Symlink used by service (if designed this way)

/srv/nexus-data/              # Persistent data on suitable storage
  etc/nexus.properties        # Application config overrides (if used)
  log/                        # Logs
  tmp/                        # Temporary data
  ...                         # Metadata/blobs depending on backend

/etc/systemd/system/nexus.service  # Service definition
```

All paths above are **design examples**, not proof that an actual host uses the same layout. Use absolute paths for data, logs, and tmp when managing multiple versions. Place data on a filesystem with dedicated backups, capacity, I/O, and permissions; program binaries can be updated cleanly via release workflows.

### 4.2. JVM options file: `bin/nexus.vmoptions`

In archive installs using `nexus.vmoptions`, **each JVM argument occupies its own line**. The example below shows an instance with adequate RAM and custom data paths:

```text
-Xms4g
-Xmx4g
-XX:MaxDirectMemorySize=2g
-Dkaraf.data=/srv/nexus-data
-Dkaraf.log=/srv/nexus-data/log
-Djava.io.tmpdir=/srv/nexus-data/tmp
-Djava.util.prefs.userRoot=/srv/nexus-data/javaprefs
```

This is an **illustrative excerpt**, not the full `nexus.vmoptions` file of a distribution. When deploying, **keep all mandatory bootstrap flags of your release** and edit only required lines after backing up the original config. Never replace the entire original file with just these seven sample lines.

Explanation:

- `-Xms4g`: initial Java heap of 4 GiB (as interpreted by the JVM).
- `-Xmx4g`: maximum Java heap of 4 GiB. Sonatype recommends setting `-Xms` equal to `-Xmx`.
- `-XX:MaxDirectMemorySize=2g`: off-heap direct memory limit, separate from heap, mainly used for I/O and buffers.
- `-Dkaraf.data`: points to the instance data directory.
- `-Dkaraf.log`: runtime log directory.
- `-Djava.io.tmpdir`: Java temporary directory; must exist, have free space, and be properly writable.
- `-Djava.util.prefs.userRoot`: Java preferences location. In licensed deployments, keep this on persistent storage.

**Do not arbitrarily delete other `-D...` lines:** the launcher, Karaf, logging, and Nexus modules may depend on them. After changing `karaf.data`, cross-check log, tmp, storage, and backend paths, and verify permissions before starting.

### 4.3. Application properties file: `$NEXUS_DATA/etc/nexus.properties`

Example application settings:

```properties
# /srv/nexus-data/etc/nexus.properties
application-port=8081
nexus-context-path=/
```

If exposing a public URL via a reverse proxy/ingress, handle domain, TLS, and routing in network config. Never edit `$NEXUS_HOME/etc/nexus-default.properties` for environment settings, because upgrades can overwrite that file.

`nexus.properties` may initially contain few keys before customization. **Add only properties documented as supported for your version**; do not assume every Nexus option is configurable through this file.

### 4.4. Service account and startup

Run Nexus under a **dedicated least-privilege OS account** with read/write access to data, logs, and tmp. Systemd deployments must explicitly define `User`, `Group`, `WorkingDirectory`, and `ExecStart`; some versions/setups also use `nexus.rc`.

Read-only inventory commands for a running service:

```bash
# Inspect systemd unit including any installed overrides.
systemctl cat nexus

# Inspect archive JVM config if this is the true install path.
grep -E '^-Xms|^-Xmx|^-XX:MaxDirectMemorySize=|^-Dkaraf.data=|^-Djava.io.tmpdir=' \
  /opt/nexus/current/bin/nexus.vmoptions

# Check permissions and space on the example data dir.
ls -ld /srv/nexus-data /srv/nexus-data/log /srv/nexus-data/tmp
df -h /srv/nexus-data
```

These commands are **read-only** checks. Substitute paths based on your inventory; never conclude `-Dkaraf.data` is active from one file alone if the launcher or service overrides it elsewhere.

## 5. Docker: Passing JVM Options via Deployment Config

Sonatype documentation states that starting with **Nexus Repository 3.78**, the Docker image no longer reads JVM parameters from `nexus.vmoptions` in the old way; use `INSTALL4J_ADD_VM_PARAMS` instead. Verify your running image tag before following older guides.

### 5.1. Compose example with volume and JVM options

```yaml
services:
  nexus:
    image: sonatype/nexus3:VERIFIED_VERSION
    restart: unless-stopped
    ports:
      - "8081:8081"
    environment:
      INSTALL4J_ADD_VM_PARAMS: >-
        -Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g
        -Djava.util.prefs.userRoot=/nexus-data/javaprefs
    volumes:
      - nexus_data:/nexus-data

volumes:
  nexus_data:
```

Replace `VERIFIED_VERSION` with a real, tested tag/digest; the example cannot run verbatim with the placeholder. In production, pin the version/digest and control updates via CI/CD/IaC.

`/nexus-data` must be a persistent volume writable by the **actual UID/GID of the Nexus process**. Some Sonatype images use UID 200, though you should not assume UID 200 fits every variant and security context; inspect your image.

**Easily missed detail:** when setting `INSTALL4J_ADD_VM_PARAMS`, retain `-Djava.util.prefs.userRoot=/nexus-data/javaprefs` (or an equivalent persistent path) when required by your environment/license. Overwriting the variable with just `-Xms`/`-Xmx` can move Java preferences to non-persistent storage and cause license loss upon container recreation.

Read active configuration without printing tokens/secrets:

```bash
# Inspect image, mounts, and configured memory limit on the container.
docker inspect nexus --format '{{.Config.Image}}'
docker inspect nexus --format '{{range .Mounts}}{{println .Source " -> " .Destination}}{{end}}'
docker inspect nexus --format '{{.HostConfig.Memory}}'

# Check startup logs.
docker logs --tail 100 nexus
```

Avoid dumping the full environment or unfiltered `docker inspect` output into CI logs because env vars may hold secrets. When changing JVM options, **recreate the container with the updated config** via your deployment pipeline; editing files inside a running container is not durable.

### 5.2. What to keep separate from the Docker image

- **Image:** Nexus version, bundled runtime, and distribution libraries.
- **Persistent volume:** `/nexus-data`, repository data, and Java preferences to preserve.
- **Environment/Compose:** JVM arguments and runtime options actually supported by the image.
- **Secret manager:** passwords, keys, backend credentials, and TLS private keys.
- **External backends (if used):** external database or blob targets outside the volume.

Docker environment variables **are not a generic API to create hosted/proxy/group repositories**. Roles, repositories, and publishing pipelines still belong in UI/API and automation tooling.

## 6. Kubernetes: Separating Image, Resources, Volumes, and Secrets

Kubernetes can reschedule and recreate Pods at any time, so all durable config must live in manifests/Helm charts and persistent storage. Example **container spec snippet** (not a full Deployment/StatefulSet):

```yaml
containers:
  - name: nexus
    image: sonatype/nexus3:VERIFIED_VERSION
    env:
      - name: INSTALL4J_ADD_VM_PARAMS
        value: >-
          -Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g
          -Djava.util.prefs.userRoot=/nexus-data/javaprefs
    resources:
      requests:
        cpu: "2"
        memory: 8Gi
      limits:
        cpu: "4"
        memory: 12Gi
    volumeMounts:
      - name: nexus-data
        mountPath: /nexus-data
volumes:
  - name: nexus-data
    persistentVolumeClaim:
      claimName: nexus-data-pvc
```

This snippet uses a 12 GiB container memory limit to demonstrate that **4 GiB JVM heap + 2 GiB direct memory do not represent total RAM usage**; it does not prescribe RAM sizing for a real workload. CPU/memory requests govern scheduling while limits enforce runtime caps; base numbers on throughput, database backend, repository scale, benchmarks, and version docs.

**ConfigMaps and Secrets:** ConfigMaps suit non-sensitive settings, while Secrets protect sensitive values. If mounting `nexus.properties`, make sure you do not accidentally mask required contents of the `etc` directory when mounting volumes; evaluate `subPath` and update behavior, or use a tested init workflow. Nexus does not automatically honor arbitrary env vars like `APPLICATION_PORT` merely because a key exists in a ConfigMap.

**Stateful deployment:** plan PVC, StorageClass, permissions/`fsGroup` (if compatible with image/storage), Pod mobility, backups, graceful shutdown, and single-writer guarantees. Never allow multiple Pods to write to the same data directory outside a Sonatype-supported topology; genuine HA has strict requirements on edition, database, shared storage, and version.

### Reading live manifests and state

```bash
kubectl -n artifacts get pod -o wide
kubectl -n artifacts describe pod nexus-0
kubectl -n artifacts get pvc
kubectl -n artifacts logs nexus-0 --tail=100
```

These commands are illustrative; replace namespace `artifacts` and Pod `nexus-0` with real names. Check image, env, volumeMounts, `resources`, `securityContext`, events, `OOMKilled`, permission errors, and PVC status in order.

## 7. Understanding JVM Memory Before Choosing Flags

Nexus RAM consumption **is not limited to `-Xmx`**. A Java process allocates several memory regions:

| Region | Role | How to Observe / Tune |
| --- | --- | --- |
| **Java heap** | Java objects, caches, application state | `-Xms`, `-Xmx`; heap used/committed/max and GC metrics |
| **Direct/off-heap** | Off-heap buffers, I/O handling, library structures | `-XX:MaxDirectMemorySize`, native/direct memory metrics if exposed |
| **Metaspace and class metadata** | Metadata for loaded Java classes/modules | Monitor native memory/metaspace; avoid arbitrary tight caps |
| **Thread stacks** | Per-thread stacks, growing with active thread count | Thread count, stack size, thread dumps if needed |
| **JIT, native code, libraries, overhead** | Non-heap runtime and application allocations | RSS/container memory, JVM/native memory tracking |
| **Page cache and OS** | Filesystem buffers, networking, host background services | Host free RAM, I/O, swap pressure |

### 7.1. Role of each flag

```text
-Xms4g                        # Initial heap
-Xmx4g                        # Max heap; Sonatype recommends matching Xms
-XX:MaxDirectMemorySize=2g    # Direct memory ceiling; NOT a total RAM ceiling
```

If you set `-Xmx=8g` inside a container capped at 8 GiB, the process still needs direct memory, metaspace, thread stacks, and native regions. The container can be `OOMKilled` even when **JVM heap has not hit its limit**. With external PostgreSQL, also evaluate DB capacity, I/O, and network latency; raising heap will not fix slow storage or upstream registries.

**Sizing principles:**

1. Determine memory limits/available RAM and competing workloads on the host.
2. Measure throughput, concurrency, repository formats, artifact sizes, cleanup frequency, and DB/blob backend performance.
3. Set `-Xms` = `-Xmx` and direct memory per Sonatype guidance for your version/backend, **leaving headroom for native memory and the OS**.
4. Observe actual memory usage during Maven dependency resolution, `npm ci`, Docker push/pull, and scheduled tasks.
5. Change one parameter group at a time with before/after measurements; avoid the reflex "lots of GC ⇒ just raise heap."

Per Sonatype's Memory Overview documentation, capacity planning must account for heap, direct memory, and physical RAM without giving all host memory to the JVM; Sonatype's example specs vary with H2/PostgreSQL backends and scale.

### 7.2. Cgroups, CPU, and garbage collection

Modern Java detects container cgroup limits; still, verify the **effective cgroup memory/CPU limits** rather than trusting Pod requests alone. In Kubernetes, an 8Gi memory request and 12Gi limit do not automatically give the JVM an 8Gi heap if `-Xmx4g` is explicitly set—heap remains capped by `-Xmx4g`.

On current supported JVMs, never blindly copy GC flags from old Java 8 tutorials; flags may be obsolete, unsupported, or degrade performance. Change garbage collectors, thread counts, or GC tuning options only with measured GC pause, throughput, CPU throttling, memory telemetry, and guidance matching your Java/Nexus version.

### 7.3. Diagnosing OOM and GC problems

| Observation | Likely Causes to Check | Appropriate Action |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Heap too small or abnormal object retention | Analyze heap/GC, rebalance `-Xmx`, identify memory-heavy tasks |
| `OutOfMemoryError: Direct buffer memory` | Direct memory cap exceeded or heavy buffer demand | Inspect direct memory, workload, `MaxDirectMemorySize`, and RAM headroom |
| Container `OOMKilled`, exit code 137 | Total memory exceeded cgroup limit | Compare container memory/RSS against heap, direct, and native; check limits |
| Long GC pauses, sluggish app | Heap pressure, object promotion, I/O, or overload | Inspect GC logs and CPU; test adjustments in staging first |
| JVM refuses to start, `Unrecognized VM option` | Legacy Java flags unsupported or syntax error | Check active JDK, version matrix, restore default flags |
| Process killed by OS with no `OutOfMemoryError` | Host/container OOM killer | Check kernel/cgroup events and orchestration logs |
| Logs or heap dumps fill the disk | Diagnostic files lack rotation or caps | Apply retention, allocate separate space, protect sensitive contents |

## 8. Common Java System Properties

Distinguish **JVM flags** (`-Xms`, `-XX:...`) from **Java system properties** (`-Dkey=value`). Both can be passed to the launcher, though not every `-D` property is a public or recommended Nexus tuning knob.

| Property | Purpose | Configuration Notes |
| --- | --- | --- |
| `-Dkaraf.data=/...` | Data directory path in Karaf/bootstrap-based setups | Verify active path before migrating; avoid initializing a blank instance by mistake |
| `-Dkaraf.log=/...` | Runtime log directory | Service account must have write permission |
| `-Djava.io.tmpdir=/...` | Java temp directory | Needs ample space and mount options allowing required operations |
| `-Djava.util.prefs.userRoot=/...` | Java preferences (may store license-related info) | Prefer persistent storage; requires working file locking |
| `-Dnetworkaddress.cache.ttl=5` | Adjusts JVM DNS cache TTL in certain cloud environments | Apply only per documentation and DNS failover requirements |
| `-Djavax.net.ssl.trustStore=/...` | Points to custom JVM truststore if strictly required for TLS | Protect permissions and verify against the running Java version |

**Temp path (`tmp`):** Sonatype notes that Nexus may execute or load native libraries from the temporary directory; a `noexec` mount can trigger `UnsatisfiedLinkError`. Avoid deleting application-created files in `tmp` directly to "free space"; follow supported maintenance practices.

**DNS caching:** when external databases change IP during failover, long DNS cache TTLs can delay reconnection. Setting a short TTL is a situational choice, not a universal requirement.

**Secrets via properties:** some versions support `NEXUS_SECRETS_KEY_FILE` or `nexus.secrets.file` pointing to an encryption key in a separate file. Pass only the **path to the key file** in non-sensitive config; protect the key file itself via a secret store and include it in backup/restore plans.

## 9. Logging, Heap Dumps, and Observability

Key signals to monitor for Nexus serving CI/CD:

- Endpoint health, 4xx/5xx rates, response latency, throughput, and publish/download failures.
- JVM heap used/max, GC count/time/pauses, direct memory (if exposed), thread counts, CPU, and process restarts.
- Container RSS/working set, `OOMKilled` events, CPU throttling, and filesystem usage/inodes.
- Data directory, blob store, database latency, and application logs; upstream proxy outages can mimic JVM performance problems.

### 9.1. Example bounded GC logging

With modern Java Unified JVM Logging, consider this **reference** flag if supported by your JDK:

```text
-Xlog:gc*,safepoint:file=/srv/nexus-data/log/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Adapt the path to your environment, e.g., `/nexus-data/log/gc.log` inside containers. The log directory must exist and be writable **at JVM startup**; an invalid path can prevent the JVM from booting. Log rotation lowers disk-full risk, though log retention and monitoring remain necessary.

### 9.2. Heap dumps on `OutOfMemoryError`

Two standard flags on compatible JVMs:

```text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/srv/nexus-data/log
```

A heap dump can approach the size of the heap and contain in-memory objects, tokens, or sensitive data. Enable only after budgeting disk space, access permissions, and secure collection/deletion procedures. Never enable all debug flags blindly in production; I/O and logging overhead can worsen incidents.

## 10. Configuration Across Dev, Staging, and Production

Separate **version-controlled parameters** from **secrets**, and separate shared baselines from environment-specific overrides.

| Config Group | Dev | Staging | Production |
| --- | --- | --- | --- |
| Nexus image/version | Clear test version | Release candidate to deploy | Approved version/digest |
| CPU/RAM and JVM sizing | Sufficient for lab tests | Close to production profile for benchmarking | Sized from measured load, with reserve and monitoring |
| Data/volume | Persistent if keeping lab state | Reproducible storage with backup drills | Persistent storage with backup/restore, RPO/RTO |
| Domain/TLS | Test host | Staging DNS/ingress | Official domain, managed TLS, and reverse proxy |
| Secrets/keys | Dedicated test accounts/secrets | Dedicated staging accounts/secrets | Secret store, rotation, least privilege |
| Repositories/privileges | Sandbox repositories | Release and integration testing | Approved read/publish/retention rules |
| Logging/metrics | Debug-friendly | Verify metrics/alerts | Retained logs, active alerts, and dashboards |

An IaC layout can separate **base + environments** in source control, e.g., `base/`, `staging/`, `production/`. Version-control the **actual manifests and secret references**, never plaintext passwords or keys. Tie each change to a commit, reviewer, image reference, and staging test result to detect drift.

### Values to version-control

- Approved Nexus version/digest and linked release notes/upgrade path.
- CPU/memory requests/limits, JVM options, filesystem mappings, ports/ingress, and volume definitions.
- Non-sensitive references to secrets/keys.
- Health check, logging/monitoring, backup/restore, shutdown, and rollback procedures.

### Values to protect

- Admin passwords, CI publish tokens, database credentials, TLS private keys, and encryption keys.
- Heap dumps, logs containing credentials, and audit records per policy.
- Write access to `nexus.properties`, runtime environments, and storage backends.

Never commit raw `.env` files holding credentials; encrypt them or pull from a secret manager. Prevent secret leaks caused by printing full environments or command-line args in pipeline logs.

## 11. Controlled Workflow for Changing JVM Parameters

Example: Nexus serving Maven, npm, and Docker experiences repeated `OOMKilled` events when Docker pushes coincide with cleanup tasks. An admin plans to adjust sizing.

### Step 1: Confirm current state

Record **version and install method** (archive or image), active JDK, `-Xms`, `-Xmx`, direct memory, container memory limit/host RAM, CPU, data/log filesystems, and metadata/blob backends. Inspect heap graphs, RSS, OOM events, GC, request rates, cleanup schedules, and actual logs. If errors only come from the reverse proxy, you lack evidence to justify raising heap.

### Step 2: Select configuration and assess impact

Estimate heap/direct/native needs within host/container headroom. Determine whether node RAM/limits must increase before raising heap. Verify JVM flags against your supported Java version, avoiding obsolete flags. Save the previous config in Git/IaC with change history.

### Step 3: Verify data protection

Check data directory mounts, backup/restore status, and DB/blob health. Since Nexus serves multiple pipelines, schedule or coordinate reduced publishing during the restart window. JVM options take effect at startup; updating a ConfigMap or Compose file without restarting/recreating leaves the running process unchanged.

### Step 4: Roll out to staging, then production

Apply changes at the proper layer:

- Archive: edit `bin/nexus.vmoptions` via version-controlled deployment automation, changing only needed flags.
- Docker 3.78+: update `INSTALL4J_ADD_VM_PARAMS` in Compose/manifests and recreate the container against the exact volume.
- Kubernetes: update env/resources in manifests/Helm values matching your chart, roll out cleanly, and verify PVC attachment.

Keep Java preferences on a persistent volume, and keep secrets out of application files and command logs. In production, schedule a backup/maintenance window if changes impact startup or backends.

### Step 5: Verify after change

- Process boots cleanly with no `Unrecognized VM option`, `Could not reserve enough space`, `Permission denied`, or log/temp creation errors.
- Data, repositories, and roles remain intact; Maven resolve/publish works per role, npm installs packages, and Docker pull/push succeeds on the proper endpoint.
- JVM metrics reflect updated heap/direct settings, no `OOMKilled` occurs, and GC and latency stay healthy under equivalent load.
- Startup duration, disk usage, JVM logs, and alerts remain within thresholds.

### Step 6: Conditional rollback

If only JVM flags changed without changing Nexus version or data schema, restore the prior config/manifest and restart per procedure. If you **also upgraded binaries/images or ran DB migrations**, reverting JVM flags does not roll back the system: use a Sonatype-supported downgrade/restore plan. Never run two independent Nexus instances against the same data directory to "quickly compare."

## 12. Common Errors and Investigation Matrix

| Symptom | Common Causes | Priority Checks |
| --- | --- | --- |
| Edited `nexus.vmoptions` in new Docker image, heap unchanged | 3.78+ images use `INSTALL4J_ADD_VM_PARAMS` | Image tag, container startup env vars, active JVM runtime |
| JVM reports `Unrecognized VM option` | Syntax error or legacy flag unsupported on current JDK | Java compatibility matrix, bootstrap flags, startup logs |
| `Could not reserve enough space for object heap` | Heap exceeds available memory or system limits | `-Xmx`, RAM/limits, native memory, address space |
| Pod `OOMKilled` or Docker exit 137 | Total memory exceeded container/host limit, not just heap | Container limit, RSS, heap/direct, backend I/O and load |
| JVM log file not created | Invalid path, missing permissions, non-existent log dir | UID/GID, directory existence, JVM logging flags, volume |
| `UnsatisfiedLinkError` on startup | `tmp` non-writable or non-executable, e.g., `noexec` mount | `-Djava.io.tmpdir`, mount flags, logs, ownership |
| License/preferences lost after recreate | Java preferences stored on ephemeral storage or broken file locking | `java.util.prefs.userRoot`, persistent volume, filesystem |
| Nexus opens as blank instance, repositories missing | Wrong `karaf.data` or wrong data volume mounted | Effective data dir, mounts/PVC, backups |
| Nexus listens on right port but external clients get `502` | Reverse proxy/ingress/network misconfiguration | Backend service, liveness, upstream port, TLS/routing |
| Slow builds/publishes despite plenty of free heap | Storage latency, slow upstreams, thread/CPU contention | Proxy cache, I/O, CPU throttling, GC, network |
| Cannot open database/blobs | Permissions, full storage, or backend disconnected | Mounts, UID/GID, disk/inodes, external DB/blob connectivity |
| Edited `nexus-default.properties` and lost settings on upgrade | Environment config placed inside installation file | Move supported overrides to data dir; review rollback |

**Troubleshooting rule:** gather evidence in order **logs → process/JVM → container/host → data dir → backend → client endpoint** guided by the symptom. Never delete `db` or `blobs` for a "quick fix," never wipe `tmp` while the app is writing, and never change permissions recursively across an entire volume blindly.

## 13. Scenario Exercises

### Scenario A: Heap unchanged after redeploying Docker

An operations team runs Nexus 3.9x in Docker with `/nexus-data` mounted. They edit `/opt/sonatype/nexus/bin/nexus.vmoptions` inside the container to raise `-Xmx` from 4 GiB to 6 GiB and recreate the container. Logs still show the old heap setting.

**Question:** Why, and how should this be fixed?

<details>
<summary>Suggested Answer</summary>

Nexus Docker images from 3.78 onward configure JVM options via `INSTALL4J_ADD_VM_PARAMS`; edits inside the container's filesystem layer are also lost on recreation. Set the environment variable in Compose/Kubernetes or your official deployment config, preserve `-Djava.util.prefs.userRoot` pointing to persistent storage, size host/container RAM limits to cover heap + direct + native, recreate the container, and verify the JVM picks up the new settings.

</details>

### Scenario B: 8 GiB JVM config causes an 8 GiB container to repeatedly OOMKill

A container has an 8 GiB memory limit. An administrator sets `-Xms8g`, `-Xmx8g`, and `-XX:MaxDirectMemorySize=2g` to boost performance.

**Question:** Where is the flaw?

<details>
<summary>Suggested Answer</summary>

Max heap alone equals the entire container memory limit, while the process also allocates direct memory and other native regions. The container OOM killer can terminate the process before heap even reaches 8 GiB. Re-size heap, direct, native headroom, and the container/host limit together based on workload and Sonatype recommendations; you cannot simply raise heap while holding the container limit fixed.

</details>

### Scenario C: Kubernetes restart loses Nexus license state

A recreated Pod keeps the same image and PVC for `/nexus-data`, yet licensing becomes unstable after restart. `INSTALL4J_ADD_VM_PARAMS` now contains only `-Xms4g -Xmx4g -XX:MaxDirectMemorySize=2g`.

**Question:** Which setting must be checked?

<details>
<summary>Suggested Answer</summary>

Check the Java preferences path. Overriding the env var without `-Djava.util.prefs.userRoot=/nexus-data/javaprefs` can move preferences outside the persistent volume so they are lost or unwritable. Verify the filesystem supports file locking, process permissions, and version-specific license persistence docs; restore the proper flag and restart cleanly.

</details>

### Scenario D: Changed `application-port`, yet reverse proxy still returns 502

You set `application-port=8082` in Nexus `nexus.properties` and restart the app. The reverse proxy still forwards to 8081, and the Docker/Kubernetes service still maps 8081.

**Question:** What must be synchronized?

<details>
<summary>Suggested Answer</summary>

The port Nexus listens on, the exposed container/service port, the ingress/reverse proxy upstream port, and health checks must all match. Changing the application property alone does not alter port forwarding or service mappings. Unless there is a specific need to change the internal port, keep default 8081 and adjust external routing; verify direct endpoints first and trace layer by layer.

</details>

## 14. Pre-Production Configuration Checklist

- [ ] Confirmed version/edition, Java requirements, and actual JVM option loading mechanism for your deployment type.
- [ ] Distribution default files remain unmodified for environment overrides; `nexus.properties` is in the supported data location.
- [ ] `-Xms` equals `-Xmx`, and direct memory is balanced with native memory and RAM/container limits.
- [ ] `karaf.data`, `java.io.tmpdir`, logs, and Java preferences paths are verified active, writable, adequately sized, and on suitable storage.
- [ ] Docker/Kubernetes uses pinned version/digest images, persistent `/nexus-data` mounts, and verified UID/GID/PVC setup.
- [ ] Credentials and keys managed via secret manager and never printed in env dumps or logs.
- [ ] Consistent backup/restore exists for both data directory and external database/blobs (if used).
- [ ] Metrics and alerts cover JVM, GC, RSS, resource usage, filesystems, and throughput.
- [ ] Maven, npm, and Docker downloads/publishes tested after config changes.
- [ ] Config rollback plan documented alongside separate upgrade/migration procedures.
- [ ] Changes reviewed, version-controlled in IaC, and validated in staging.

## 15. References

Cross-check the official documentation below against your deployed Nexus and JDK versions:

1. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): `nexus.vmoptions`, `nexus.properties`, data/tmp directories, JVM options, and Docker 3.78+ changes.
2. [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): heap, direct memory, RAM, and backend sizing.
3. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java and current infrastructure requirements.
4. [Sonatype — Install Self-Hosted Nexus Repository](https://help.sonatype.com/en/install-nexus-repository.html): persistent storage and Java preferences in container/Kubernetes deployments.
5. [Sonatype — Docker Nexus 3 README](https://github.com/sonatype/docker-nexus3/blob/main/README.md): mounting `/nexus-data`, user setup, and `INSTALL4J_ADD_VM_PARAMS`.
6. [Sonatype — Directories](https://help.sonatype.com/en/directories.html): installation, data, log, tmp, DB, and blob store directories.

**Takeaway:** Organizing Nexus configuration requires separating four responsibilities: runtime/infrastructure, JVM parameters, application properties, and repository state. A sound configuration is reproducible from IaC, keeps data persistent, protects secrets, budgets RAM for the entire process, and verifies behavior after every deployment.
