# Temporary Directories, Read-Only Filesystems, and Writable Data

A Java application running on **Apache Tomcat** can boot cleanly on a developer's laptop yet fail immediately inside a container with a read-only root filesystem: Servlet uploads throw errors creating temporary files, JSPs fail to compile, `AccessLogValve` fails to write logs, or Tomcat fails to unpack a WAR. Conversely, solving this by granting the process write access across the whole image or saving customer uploads inside `webapps` destroys immutable deployment benefits and risks data exposure and file loss when Pods are replaced.

This lesson belongs to the **Services and Containers** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**: covering Tomcat architecture and operations as a Java servlet container—from Connectors, Servlets, classloaders, WARs, and sessions/JNDI to configuration, logging, monitoring, and production troubleshooting. The direct topic here is **designing writable locations for Tomcat on a read-only filesystem**, distinguishing ephemeral temp resources from durable data, managing permissions/quotas, and verifying behavior in Docker, Kubernetes, or VM services.

Paths, UIDs, quotas, and manifests are examples only, not turnkey configs for every Tomcat/JDK/image. Standalone Tomcat via scripts, Spring Boot embedded Tomcat, and customized container images may use different default paths. **Verify the actual paths used by your specific process** before opening permissions or creating volumes.

## 1. Classify Data Before Creating Directories

The first decision is not "where should `/tmp` be mounted?"—it is **which category does this data belong to and how long must it survive?**

| Category | Examples in Tomcat or the app | Needs writes at runtime? | After restart/redeploy? |
|---|---|---|---|
| Immutable image/code | JARs, WAR, `WEB-INF/lib`, static CSS/JS, baked configs | Usually **no** | Restored from image/artifact |
| Regenerable work data | JSP generated classes, caches/intermediate files | Possibly | Regenerated when needed |
| Per-request temp files | Multipart spools, in-progress uploads, temp exports | Yes | Usually deleted; unfinished jobs recover properly |
| Logs/runtime diagnostics | Access log files, stack traces, temporary dumps | Depends on logging/diagnostic policy | Shipped to collectors or stored per retention rules |
| Durable business data | Customer records, uploaded documents, orders, confirmed files | Yes | **Must persist**; never rely on container ephemeral layer |
| Secrets/certificates | Keystores, credentials, service account tokens | Usually read-only | Loaded from secret manager/dedicated volume |
| Runtime sockets/locks | Unix domain sockets, PID files, lock files if needed | Possibly | Never retained as persistent user data |
| Application session/state | `HttpSession`, queue checkpoints, job state | Depends on architecture | Decide externalization/replication across replica changes |

A PDF **successfully submitted by a user that must remain downloadable next week** is durable data; a `.part` file spooling the first half of that PDF mid-request is temporary data. Both may stem from the same upload, yet must pass **validation and explicit ownership handoff** before being treated as committed.

### Three Invariant Principles

1. **Images and application binaries are read-only:** whatever revision deploys serves strictly that revision's contents.
2. **Only genuinely required write directories are writable**, with explicit owners, quotas, cleanup, and retention.
3. **Never use temp/work directories as durable storage**, unless backed by specifically engineered and verified storage guarantees.

Caching regenerable files under `/tmp` can work fine; for user-committed data, temporary caches **are never the source of truth**.

## 2. What Is a Read-Only Root Filesystem?

Container images consist of immutable layers; container runtimes normally stack a writable layer atop the image so processes can modify files while running. Enabling a policy like **Kubernetes `securityContext.readOnlyRootFilesystem: true`** blocks writes into the container's root filesystem layer. Even then, **a mounted writable volume inside the container still permits writes at that mount point**.

~~~mermaid
flowchart TD
    I["Container image: JDK, Tomcat, WAR, config"] --> RO["Read-only root filesystem"]
    RO --> R1["/usr/local/tomcat/conf"]
    RO --> R2["/usr/local/tomcat/webapps"]
    RO --> R3["/app/orders.jar"]
    V["Controlled writable mounts"] --> T["/tmp or /run/tomcat/tmp: short-lived files"]
    V --> W["/run/tomcat/work: JSP/temp cache"]
    D["Persistent storage / remote storage"] --> P["/data/orders or object storage"]
    S["Read-only Secret volume"] --> C["/run/secrets: credentials/certs"]
~~~

**Read-only root does not mean the entire filesystem namespace is read-only.** Write access also depends on mounts, UID/GID, modes/ACLs, SELinux/AppArmor, and runtime policy. A writable mount can reject a user lacking permissions; conversely, mounting excessive writable folders defeats the purpose of keeping root read-only.

### Why Enable Read-Only Root?

- Reduces the chance an app bug or attacker modifies binaries/configs inside a live container.
- Surfaces misplaced writes immediately instead of silently writing into the container's writable layer.
- Forces explicit design of which data must survive Pod replacement.
- Improves deployment repeatability and narrows what needs backup and monitoring.

**Do not mistake this for a complete sandbox.** A compromised process can still tamper with any writable mount its account can access; combine with least privilege, non-root execution, secret protection, network controls, and API authorization.

## 3. Tomcat Paths That Must Be Distinguished

Traditional Tomcat distinguishes `CATALINA_HOME` (binary installation) and `CATALINA_BASE` (single instance space). Embedded Tomcat or Spring Boot chooses its own base directory rather than creating the full standalone tree. Directory names `work`, `temp`, and `logs` are conventions—**actual paths depend on active configuration**.

| Path/property | Purpose | Guidance for read-only filesystems |
|---|---|---|
| `CATALINA_HOME` | Tomcat binaries, libraries/scripts | Keep read-only |
| `CATALINA_BASE/conf` | Instance configuration | Bake in or mount read-only |
| `CATALINA_BASE/webapps` | WAR/exploded apps | Bake read-only unless dynamic deploy needed |
| `CATALINA_BASE/work` | Work files, JSP scratch/compiled output | Dedicated writable mount if workload uses it |
| `CATALINA_BASE/temp` or `CATALINA_TMPDIR` | Launcher/config temporary files | Point to a writable location per process |
| `CATALINA_BASE/logs` | Log files if JULI/`AccessLogValve` writes files | Dedicated mount/policy or log to stdout/stderr |
| Context `docBase` | Web application source files | Read-only when artifact is immutable |
| Context `workDir` | Work directory for one webapp Context | Writable, isolated per context/instance |
| `java.io.tmpdir` | Default temp directory for JVM/Java APIs | Point to a writable path from startup |
| `ServletContext.TEMPDIR` | Webapp temp directory per Servlet API | Verify container-provided path |
| Dedicated multipart dir | In-progress upload staging | Writable with size quota and cleanup |
| App data directory | Confirmed uploads, checkpoints, durable files | Appropriate PVC/remote object storage/database |

Example running a packaged WAR:

~~~text
/opt/tomcat/                 # image; read-only
  bin/
  lib/
  conf/
  webapps/
    orders/
      WEB-INF/
      assets/

/run/tomcat/                 # writable ephemeral mount
  work/
  temp/
  multipart/

/data/orders/                # persistent volume or external storage
  committed-uploads/
~~~

Tomcat does not automatically convert arbitrary directories into the layout above. If `CATALINA_BASE` is `/opt/tomcat` while `work`/`temp` in the image are read-only, you must **reconfigure writable paths** or mount exactly what Tomcat writes to. Renaming directories without updating configuration fixes nothing.

## 4. `java.io.tmpdir` Differs from Tomcat `workDir` and Servlet Tempdir

Components create temporary files through different APIs:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

// Uses the JVM default temp directory.
Path a = Files.createTempFile("work-", ".tmp");

// Uses an application-specified directory.
Path explicit = Path.of("/run/tomcat/multipart");
Path b = Files.createTempFile(explicit, "upload-", ".part");
~~~

The first call depends on the **JVM default temp directory** (typically `java.io.tmpdir`). The second writes to an explicit location if it exists and the account has write rights, independent of Tomcat's `workDir`.

### Setting `java.io.tmpdir` at JVM Startup

~~~sh
java -Djava.io.tmpdir=/run/tomcat/temp -jar /app/orders.jar
~~~

Or pass the Java option via launcher/service config so it takes effect **before the JVM and libraries initialize**. Do not call `System.setProperty("java.io.tmpdir", ...)` mid-execution expecting every Java library to adopt the new path; many runtimes/APIs cache the initial value early.

This example does not create `/run/tomcat/temp` automatically. Provision/mount the directory and permissions before startup. When launching Tomcat via `catalina.sh`, the launcher can set `java.io.tmpdir` via `CATALINA_TMPDIR` or its own logic; inspect **effective JVM options** rather than setting three variables and guessing precedence.

### Web Application Temporary Directory

The Servlet API exposes **`ServletContext.TEMPDIR`** per Context. For components holding a `ServletContext`:

~~~java
import jakarta.servlet.ServletContext;
import java.io.File;
import java.nio.file.Path;

File temporaryDirectory = (File)
    servletContext.getAttribute(ServletContext.TEMPDIR);

if (temporaryDirectory == null) {
    throw new IllegalStateException("No servlet temporary directory");
}

Path tempPath = temporaryDirectory.toPath();
~~~

On Tomcat 9, the Servlet API package is `javax.servlet` rather than `jakarta.servlet`. Verify the returned path exists, is writable, resides in an approved location, and has cleanup policies. **Never assume `ServletContext.TEMPDIR` equals `java.io.tmpdir`**, and never store durable business files there past the response.

### Work Directory and JSPs

With JSPs, Jasper compiles JSPs into Java sources/classes inside a **scratch/work directory**. If this area is read-only, JSP requests fail on first hit or recompilation even while REST APIs and static CSS work fine. Precompiling JSPs during build is an option when appropriate, provided both packaging and runtime work behavior are tested.

Do not merge JSP compilation output, temp uploads, and user files into a single unbounded folder. Each has a different lifecycle and risk profile; separation lets you see which consumer eats disk or inodes.

## 5. What Properties Must a Writable Path Have?

Running `mkdir -p /tmp` is not enough. A production runtime writable directory needs:

1. **Owner/permissions:** matching process user/group; avoid world-writable unless strictly needed.
2. **Namespace:** exact path inside the filesystem the JVM sees, not confused with host paths.
3. **Quota/capacity:** caps on bytes, file counts, inodes, memory, or ephemeral storage per volume.
4. **Lifecycle:** who creates, who cleans, when cleanup runs, and whether survival across restarts is needed.
5. **Isolation:** separate instances/tenants/jobs must not collide on filenames or shared temp files.
6. **Security:** paths never built directly from user input; defend against symlinks, traversal, and leaks.
7. **Monitoring:** free space, free inodes, bytes written, file counts, and cleanup failures.
8. **Failure handling:** graceful behavior on disk full, permission denied, request cancellation, and SIGKILL.

On Linux, using `chmod 777` to "fix permissions" is almost always wrong: it lets every local user/process write to the directory, inviting symlink attacks or interference from co-located processes. Prefer explicit mount ownership/groups or minimal ACLs; shared folders rarely need group/world writes and deserve special scrutiny.

### Isolate Per Instance

Never let two Tomcat JVMs share a writable `workDir` just because they run the same WAR version. Resource caches, JSP-generated classes, upload spools, and cleanup from one process collide with the other. When multiple Pods share a PVC, mount only data **explicitly engineered for concurrent durable access**, never an arbitrary shared `work` directory.

## 6. Why Never Write Directly Into WARs, webapps, or Classpath?

A WAR in an image or JAR on the classpath is a **deployment artifact**, not runtime storage. Saving uploads into static asset folders to serve via direct URLs invites:

- Files vanishing when Pods update images or reschedule across nodes.
- Desynchronized files across replicas.
- `Servlet`/`DefaultServlet` inadvertently serving sensitive files directly.
- Overwriting code/configs or serving stale cached assets.
- Permission failures under read-only root filesystems.
- Image rollbacks accidentally altering or deleting runtime data.

For example, saving files to `getServletContext().getRealPath("/uploads")` is brittle: `getRealPath` can return `null` on unexploded WARs, and paths inside `docBase` shift across deployments. Store user data in **private storage** outside webroot, enforce object-level authorization, and stream downloads via authenticated endpoints or signed URLs.

## 7. What Real Failures Happen When Directories Are Read-Only?

Inspect root-cause stack traces and distinguish **failure classes** instead of searching only for "Permission denied".

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| `Read-only file system` / `EROFS` | Root layer or mount forbids writes | Mount flags, actual path, `readOnlyRootFilesystem` |
| `Permission denied` / `AccessDeniedException` | UID/GID, ACL, or MAC policy mismatch | Process `id`, `stat`, SELinux/AppArmor |
| `No space left on device` / `ENOSPC` | Out of bytes or out of inodes | `df -h`, `df -i`, volume usage |
| `Disk quota exceeded` / `EDQUOT` | User/group/project/volume quota reached | Quota metrics/events |
| `No such file or directory` | Missing parent directory, wrong path, unmounted volume | `ls`/`stat` path inside container |
| JSP compile failure | Jasper scratch/work unwritable | Context `workDir`, Jasper logs, mounts |
| Multipart request 500/413 | Spool unwritable, upload size cap, or proxy cap | Multipart config, temp dir, error chain |
| Log rotation failure | Logs directory read-only or FD/permission bug | JULI/`AccessLogValve` config, log collector |
| WAR fails to deploy or unpack | Host `appBase`/work dir requires writes on read-only layer | Host config, `unpackWARs`, startup logs |
| Pod `OOMKilled` while writing `/tmp` | `/tmp` uses memory-backed `emptyDir`, eating memory budget | cgroup memory events, `emptyDir` medium |

**HTTP 500 alone does not prove a filesystem error**: database failures, Servlet exceptions, and timeouts return 500 too. Read the root cause on the exact instance matching the request ID and timestamp.

### Different Limits Can Trigger the Same Symptom

A 100 MiB upload can be rejected by the ingress (HTTP 413), Spring multipart max request size, Servlet multipart config, filesystem quota, or business validation. Changing `java.io.tmpdir` does not fix a proxy limit; raising proxy body limits does not fix disk full. Identify the **first layer that rejected the request**.

## 8. Differences Across Standalone Tomcat, Embedded Tomcat, and Spring Boot

| Run mode | Common config sources | Write paths to inspect |
|---|---|---|
| Standalone Tomcat via `catalina.sh` | `CATALINA_BASE`/`HOME`, `CATALINA_TMPDIR`, `server.xml`, Context | `work`, `temp`, `logs`, `appBase` if deploying/unpacking |
| Programmatic Embedded Tomcat | `Tomcat.setBaseDir`, `Context.setWorkDir`, Servlet mappings | Selected base dir, Context `work`/`temp`, app uploads |
| Spring Boot embedded Tomcat | Spring Boot properties/customizers, JVM flags, app code | `server.tomcat.basedir` if supported, `java.io.tmpdir`, `multipart.location` |
| WAR on external Tomcat | Standalone settings + webapp Context | `ServletContext.TEMPDIR`, JSP/`work`, multipart spool |
| Pod with read-only root | Container `securityContext`, image, mounts | Every write path actually used by app and native libs |

In Spring Boot, `server.tomcat.basedir` and `spring.servlet.multipart.location` work in supported versions. Never assume setting `server.tomcat.basedir` automatically relocates JVM temp, framework logs, third-party library caches, and upload folders. Configure each component explicitly and measure actual writes.

There is no need to make all of `CATALINA_BASE` a writable volume just because one temp folder needs writes. If standalone Tomcat wants to write work/logs/deployments inside `CATALINA_BASE`, adjust individual paths or packaging so **nothing writes to read-only areas**.

## 9. Preparing WARs/JARs Before Runtime to Minimize Writes

A clean container image contains **binaries and resources prepared at build time**. Containers write only into designated runtime paths instead of downloading dependencies or unpacking arbitrarily on startup.

Two common strategies:

**A. Standalone Tomcat with pre-exploded webapp baked into the image**

~~~text
/opt/tomcat/
  conf/server.xml
  lib/
  webapps/orders/
    WEB-INF/classes/
    WEB-INF/lib/
    assets/
~~~

When `appBase`/`webapps` is read-only and dynamic auto-deploy is unnecessary, avoid making Tomcat extract a WAR there on startup. Check Host attributes like `autoDeploy`, `deployOnStartup`, and `unpackWARs` for your version/setup. **Do not blindly disable all deployment features without verifying how the app loads its WAR**. Even exploded apps may still need writable `work`/`temp` for JSPs or Context scratch files.

**B. Spring Boot executable JAR**

~~~text
/app/orders-api.jar      # immutable application artifact
/run/tomcat/             # writable runtime base
/tmp/                    # writable JVM temp, if used
/data/orders/            # private durable data storage, if needed
~~~

Spring Boot configures embedded Tomcat via application settings without copying `app.jar` into `CATALINA_BASE/webapps`. Native libraries/agents may still extract binaries or write caches into temp; test using the **final packaged artifact**, not just inside an IDE.

### Build Time vs. Runtime

| Task | Where it belongs | Exception |
|---|---|---|
| Downloading JAR dependencies | CI / image build | Never download on every Pod boot |
| Compiling Java/classes | Build/CI | Dynamic JSP compilation may need runtime `work` |
| Minifying CSS/JS | Build/CI | Dynamic user content differs from static assets |
| Signing/verifying artifacts | CI and deployment pipeline | Signature verification may run at startup |
| Validating config/mount permissions | Startup/readiness | Never skip |
| Creating per-request temp files | Runtime directory | Must enforce quotas and cleanup |
| Storing customer data | Durable storage/database | Never store inside image layers |

When updating an image, never assume runtime files written to an old container's writable layer carry into the new artifact. Survival across restarts **depends on volume type and how the container is recreated**.

## 10. Docker Example: Read-Only Root with Dedicated Runtime Directories

Suppose an image holds a Spring Boot executable JAR at `/app/orders.jar`. Test running with read-only root and mounts for runtime data:

~~~bash
docker run --rm \
  --read-only \
  --user 10001:10001 \
  --tmpfs /tmp:rw,nosuid,nodev,size=128m,mode=1777 \
  --mount type=tmpfs,destination=/run/tomcat,tmpfs-size=268435456 \
  -e JAVA_TOOL_OPTIONS="-Djava.io.tmpdir=/tmp" \
  -e SERVER_TOMCAT_BASEDIR="/run/tomcat" \
  -e SPRING_SERVLET_MULTIPART_LOCATION="/run/tomcat" \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/orders:demo
~~~

**Experimental template only**, not a complete production setup. Depending on Docker version/OS, `tmpfs` mount ownership/mode handling for non-root users differs; verify under the container's real UID. Setting `mode=1777` on `/tmp` improves compatibility with libraries, yet never treat files inside `/tmp` as public: always create temp files with restrictive permissions and unpredictable names.

In practice, verify Docker `--tmpfs`/`--mount` flag compatibility for your version. If `/run/tomcat` rejects writes from UID 10001, fix mount ownership/permissions in permitted ways—**never drop `--read-only` or switch to root by default**.

Standalone Docker mount types:

| Mount | Properties | Intended use |
|---|---|---|
| `tmpfs` | Memory-backed, vanishes as durable volume on container stop | Small temp, sockets/locks, ephemeral cache |
| Named/local volume | Managed outside container writable layer | Data needing retention, backups/ownership |
| Bind mount | Maps host folder into container | Only with clear ACL, lifecycle, and host-coupling rules |
| Read-only secret/config mount | Read-only inputs for the app | Keystores/configs; never use as temp dir |

Docker volumes are not automatically **durable across hosts**: a local named volume on host A does not exist on host B. Across multiple nodes or Kubernetes, use appropriate storage classes/replication or object storage.

## 11. Kubernetes: `readOnlyRootFilesystem` and `emptyDir`

Example Deployment targeting writable paths for **Spring Boot embedded Tomcat**, assuming port 8080, UID 10001 support, and stdout/stderr logging:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/orders-api:1.2.3
          ports:
            - containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-Djava.io.tmpdir=/tmp"
            - name: SERVER_TOMCAT_BASEDIR
              value: "/run/tomcat"
            - name: SPRING_SERVLET_MULTIPART_LOCATION
              value: "/run/tomcat/multipart"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
              ephemeral-storage: "256Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
              ephemeral-storage: "1Gi"
          volumeMounts:
            - name: jvm-temp
              mountPath: /tmp
            - name: tomcat-runtime
              mountPath: /run/tomcat
            - name: multipart-temp
              mountPath: /run/tomcat/multipart
      volumes:
        - name: jvm-temp
          emptyDir:
            sizeLimit: 128Mi
        - name: tomcat-runtime
          emptyDir:
            sizeLimit: 256Mi
        - name: multipart-temp
          emptyDir:
            sizeLimit: 256Mi
~~~

This illustrative manifest is **incomplete**: it omits Service/Ingress, readiness/liveness probes, network policies, app authentication, secrets, rollout strategy, tracing, and durable storage. CPU/memory/storage values are examples; size production from peak loads.

### Five Checks Before Deploying

1. **Image startup:** startup command and Java properties actually read the environment variables. Never assume every framework/launcher honors these exact env names.
2. **Runtime paths:** `/run/tomcat` and `/run/tomcat/multipart` have writable owner/mode. On some container runtimes, test nested mounts on the real cluster.
3. **Java temp:** `/tmp` exists, is writable, and the JVM uses it from boot.
4. **Tomcat/work:** the framework actually sets Context `workDir` inside the writable volume rather than another default path.
5. **Application dependencies:** no library or native agent tries writing caches under `/home`, `/var/cache`, or another read-only folder.

`fsGroup` helps align group access on supported volume types, yet **never guarantees fixing every owner/mode across all drivers or image directories**. Verify real permissions rather than running an init container running `chmod -R` or root hacks.

### Why Three Separate `emptyDir` Volumes?

Separating `/tmp`, Tomcat work/runtime, and multipart staging isolates metrics, prevents cross-interference, and shows exactly where bytes/inodes grow. Since they share node ephemeral storage, individual `sizeLimit`s **do not replace** tracking total Pod and node `ephemeral-storage`.

To persist data at `/data/orders`, attach a dedicated PVC/volume protected by app ACLs. Never convert `multipart-temp` into a PVC **just to keep temp files** that ought to be deleted after each request; persist only data committed by the application.

## 12. Disk-Backed `emptyDir` vs. Memory-Backed `emptyDir`

Kubernetes `emptyDir` shares the **Pod** lifecycle. Data survives container restarts inside the same Pod, yet **vanishes when the Pod is deleted or replaced**. It fits work/caches/temp, not long-term business records.

| Criterion | Default `emptyDir` | `emptyDir` `medium: Memory` | PVC/remote storage |
|---|---|---|---|
| Backing store | Node local ephemeral disk | `tmpfs`, RAM-backed | Network volume/object store |
| After Pod deletion | Lost | Lost | Retained per reclaim policy/design |
| Main constraint | Node disk, `ephemeral-storage`, `sizeLimit` | Memory cgroup and `sizeLimit` | Capacity/quota/IOPS/retention |
| Suitable workloads | JSP work, upload spools, regenerable caches | Tiny files needing fast I/O, RAM headroom permitting | Committed records, recoverable checkpoints |
| Risks | Node disk/inode exhaustion, eviction | Memory pressure/`OOMKilled`, node swap issues | Network latency, outages, permissions, concurrency |

Example memory-backed `emptyDir`:

~~~yaml
volumes:
  - name: small-temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

Assigning `medium: Memory` to a 1 GiB upload spool inside a 512 MiB Pod invites OOM: **`tmpfs` does not turn file writes into free memory**. Per kernel/cgroup accounting, `tmpfs` pages charge against the container's memory budget alongside Tomcat's heap and native memory. For large uploads, prefer disk-backed staging with quotas and housekeeping.

### `sizeLimit` Does Not Replace Capacity Management

`sizeLimit` caps `emptyDir` size per Kubernetes/kubelet mechanics, yet is **not a single foolproof limit** across filesystem differences, enforcement intervals, and node conditions. Pods also consume ephemeral storage via writable layers (if enabled), logs, and disk-backed `emptyDir`s. Monitor **Pod/node aggregates** and handle evictions.

### When to Use a PVC?

Use durable storage when data must survive **Pod recreation, rescheduling, or node failures**. A PVC does not automatically add backups/replication, multi-writer safety, or transactional consistency. Evaluate `StorageClass`, access modes, reclaim policies, consistency, snapshots, backups, encryption, ownership, and IOPS.

For example, a `ReadWriteOnce` PVC restricts multi-node access; never assume multiple replicas on separate nodes can write concurrently. Across multi-replica services, object storage or a dedicated data service is usually cleaner than shared POSIX filesystems when latency permits.

## 13. Configuring Spring Boot and Tomcat Multipart Separately

With **Spring Boot embedded Tomcat**, a recommended layout given the three writable paths:

~~~yaml
server:
  tomcat:
    basedir: /run/tomcat

spring:
  servlet:
    multipart:
      enabled: true
      location: /run/tomcat/multipart
      file-size-threshold: 1MB
      max-file-size: 20MB
      max-request-size: 25MB
~~~

These are standard Spring Boot properties in supported releases; verify against your exact branch and multipart auto-configuration. **The `location` directory must exist and be writable when requests execute.** In the Kubernetes example, this path is a dedicated volume mount; elsewhere, pre-create and permission it.

### Role of Each Property

| Property | Meaning | What it does not control |
|---|---|---|
| `server.tomcat.basedir` | Embedded Tomcat base dir managed by Spring Boot | Arbitrary paths used by other libraries |
| `spring.servlet.multipart.location` | Staging directory for multipart file items | Final destination storage after app commits |
| `spring.servlet.multipart.file-size-threshold` | Memory-vs-disk threshold for multipart resolver | Total Pod memory consumption |
| `spring.servlet.multipart.max-file-size` | Size limit per uploaded file | Proxy upload limit or `/tmp` capacity |
| `spring.servlet.multipart.max-request-size` | Total multipart request size limit | Filesystem quotas or business upload quotas |

Setting `file-size-threshold` too high under concurrent uploads keeps excessive data in RAM/heap, straining GC/memory. Setting it too low increases disk I/O, FDs, and disk-full exposure. **Choose the threshold from file size distributions and peak concurrency**, not one passing test request.

### Direct Servlet Multipart Configuration

In a Servlet using Jakarta Servlet multipart processing:

~~~java
import jakarta.servlet.MultipartConfigElement;

// Example: location, maxFileSize, maxRequestSize, and fileSizeThreshold.
MultipartConfigElement config = new MultipartConfigElement(
    "/run/tomcat/multipart",
    20L * 1024 * 1024,
    25L * 1024 * 1024,
    1024 * 1024
);

registration.setMultipartConfig(config);
~~~

This snippet assumes an existing `ServletRegistration.Dynamic registration`; it is not a complete class. If using `@MultipartConfig`, ensure the container processes annotations in lifecycle. With frameworks providing a multipart resolver, **never mix overlapping configurations without knowing which resolver handles requests**.

### Multipart vs. Raw Request Body Streaming

Endpoints streaming `application/octet-stream` directly from `InputStream`, or custom frameworks, may bypass Spring's multipart location. PDF, TIFF, or ZIP libraries may default straight to the JVM temp directory. Never assume **all temp files land under `spring.servlet.multipart.location`**; verify in code and metrics.

## 14. Size Temp Storage by Concurrency, Not Just `maxFileSize`

Suppose an app allows 20 MiB uploads and processes 40 uploads concurrently. Staging alone **can** require roughly:

~~~text
40 uploads × 20 MiB = 800 MiB
~~~

That excludes multi-part requests, exports, JSP/work, TLS/network buffers, logs, or uncleaned error leftovers. Beyond `max-file-size`, align `max-request-size` and concurrency with **real traffic and storage capacity**.

Budgeting formula:

~~~text
T_peak_temp ~= N_in_flight_upload × bytes_spooled_per_upload
             + N_export_jobs × bytes_per_export_temp
             + JSP/work/cache footprint
             + cleanup-delay headroom
             + safety margin
~~~

This estimates instantaneous peak demand rather than summing a full day's cumulative bytes. Measure peak concurrency, percentiles, cleanup speed, and temp retention windows.

### Why Request Size Caps Alone Are Insufficient

- Clients send many valid concurrent requests.
- One multipart request carries multiple parts; enforce total request caps.
- Temp files can linger during post-processing or delayed cleanup.
- Export jobs may produce temp files larger than compressed responses.
- Client disconnects/timeouts can skip custom cleanup code paths.

Pair storage and size caps with **bounded concurrency**, timeouts, per-tenant quotas, and safe spooling. Never raise every limit on HTTP 413 without evaluating valid upload profiles and business needs.

## 15. Saving Uploads Safely: From Staging to Durable Storage

Upload workflows need a crisp boundary between **temporary staging** and **committed durable files**:

~~~mermaid
flowchart TD
    R["Multipart request arrives at Tomcat"] --> L["Proxy/Servlet limits and quotas"]
    L --> S["Temporary spool: short-lived volume"]
    S --> V["Auth check, size/type/content validation"]
    V --> W["Write to private durable staging"]
    W --> C["Create DB record/commit per app protocol"]
    C --> F["Publish/rename final object and metadata"]
    S --> E["Error/cancel -> cleanup + retry semantics"]
    W --> E
~~~

For durable filesystems, stream from `MultipartFile` into **private staging on the durable filesystem itself**, then atomically rename within that filesystem if supported. Never call move between `emptyDir` and a PVC assuming atomicity: **cross-filesystem moves are usually non-atomic**.

Spring MVC example for **small-file demos**, assuming `/data/orders/.staging` and `/data/orders/objects` are pre-provisioned on the same filesystem:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public final class PrivateUploadStore {
    private static final long MAX_BYTES = 20L * 1024 * 1024;
    private final Path staging = Path.of("/data/orders/.staging");
    private final Path objects = Path.of("/data/orders/objects");

    public String save(MultipartFile part) throws IOException {
        // Both directories must be provisioned with secure ACLs and quotas.
        if (!Files.isDirectory(staging) || !Files.isDirectory(objects)) {
            throw new IOException("Private upload storage is unavailable");
        }
        Path temp = Files.createTempFile(staging, "incoming-", ".part");
        boolean published = false;
        try {
            try (InputStream in = part.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     temp, StandardOpenOption.WRITE,
                     StandardOpenOption.TRUNCATE_EXISTING)) {
                byte[] buffer = new byte[8192];
                long count = 0;
                int read;
                while ((read = in.read(buffer)) != -1) {
                    count += read;
                    if (count > MAX_BYTES) {
                        throw new IOException("Upload exceeds size limit");
                    }
                    out.write(buffer, 0, read);
                }
            }

            // TODO: scan/verify file type, content, and business authorization.
            String objectId = UUID.randomUUID().toString();
            Path destination = objects.resolve(objectId + ".bin");
            Files.move(temp, destination, StandardCopyOption.ATOMIC_MOVE);
            published = true;
            return objectId;
        } finally {
            if (!published) {
                Files.deleteIfExists(temp);
            }
        }
    }
}
~~~

**Important:** This teaches lifecycle mechanics—**it is not a production-complete upload service**. It lacks malware/content scanning, tenant authorization/quotas, database metadata transactions, multi-writer collision safeguards, auditing, backpressure, checksums, `fsync` durability, and rollback. `ATOMIC_MOVE` can throw `AtomicMoveNotSupportedException` depending on the filesystem; **never silently fall back to non-atomic moves** when consistent publication is required. Implement idempotent retry/cleanup and a proper transaction protocol.

Never use user-supplied filenames in destination paths due to parent traversals, separators, collisions, and Unicode normalization quirks. Generate safe object IDs and store original filenames strictly as **sanitized metadata**. Never let Servlet/`DefaultServlet` serve `/data/orders` directly; downloads must pass authentication/authorization or time-limited signed URLs.

## 16. Crash Consistency: Writing a File Does Not Mean Business Commit

Upload services normally coordinate a **filesystem/object store** with **database metadata**. There is no built-in ACID transaction spanning Java `Files.move` and database `COMMIT`.

Example sequence:

~~~text
1. Write staging file
2. Move to final object
3. INSERT metadata in DB
4. Return 201 Created to client
~~~

If the JVM dies between steps 2 and 3, an orphan object remains. If metadata commits before object publication fails, clients hold dangling references. Use `PENDING → READY` states, idempotent object keys, atomic publication within storage, transactional outboxes, or reconciliation jobs to clean up interrupted states.

**Never** rely on graceful shutdown alone here: SIGKILL, `OOMKilled`, node crashes, or network partitions happen anytime. Return HTTP success only when both file and metadata reach the required business state.

In Kubernetes, `emptyDir` is invalid for files returning `201` that must survive Pod recreation. On object storage, verify upload completion, checksums, permissions, and provider consistency rules before exposing download paths.

## 17. Closing Files and Deleting Temp Cleanly on Every Branch

Temporary files in Tomcat follow varied lifecycles: some managed by the Servlet container/multipart resolver, others created by app code. **Never assume Tomcat cleans up every arbitrary temp file written by your code.**

### Stream Closing Rules

~~~java
Path file = Files.createTempFile(
    Path.of("/run/tomcat/temp"), "report-", ".tmp");
try {
    try (OutputStream out = Files.newOutputStream(file)) {
        writeReport(out); // App manages data and deadlines.
    }
    deliverReport(file); // Example; streaming downloads need their own lifecycle.
} finally {
    Files.deleteIfExists(file);
}
~~~

`writeReport` and `deliverReport` are placeholders illustrating `try`/`finally`. If `deliverReport` streams asynchronously and returns immediately, **you cannot delete the file before the consumer finishes**. Tie cleanup to completion/error/cancel callbacks, plus orphan sweeping on process crash.

### Characteristics of Java-Created Temp Files

- `Files.createTempFile` generates unpredictable names per implementation; parent directories still require tight ACLs.
- Never take temp filenames from clients or default to world-readable modes.
- Unlinked files still consume disk blocks on Unix while an open FD persists.
- On `SIGKILL`, `finally` blocks and shutdown hooks do not run.
- On restart, sweep **only temp files owned by your app** based on TTLs and leases.
- Temp files holding personal data require encryption, tight ACLs, and policy retention.

Never schedule a blind cron deleting everything under `/tmp` without checking owners, ages, and open handles. Files owned by another app may be active; deleting mid-write corrupts live requests.

### Detecting Deleted-But-Open Files

On Linux, unlinked files held open by a process keep consuming blocks until the last FD closes. If `df -h` shows a full volume while `du` reports far less, check **deleted-but-open descriptors**:

~~~bash
# Read-only inspection; requires permissions and lsof installed.
lsof -nP +L1
~~~

Filter by the exact process/mount and avoid posting private filenames/paths in public tickets. Recovery requires closing the FD or stopping the holding process safely; **deleting more filenames never frees an inode held open by a process**.

## 18. Logging: stdout/stderr or File Writes on a Volume?

Standalone Tomcat often uses JULI and `AccessLogValve` targeting `CATALINA_BASE/logs`, whereas containerized Spring Boot usually logs to console for runtime collection. Embedded Tomcat has no mandatory `catalina.out`.

| Logging style | Benefit | Limits to manage |
|---|---|---|
| Console `stdout`/`stderr` | Fits container collectors; avoids app-managed rotation | Kubelet/container logs still consume node disk; needs retention/shipper |
| Files on writable mount | Fits file-based collectors and strict file log policies | Disk quotas, rotation, permissions, deleted-but-open files |
| Direct remote logging | Eliminates local file growth | Network outages, buffering/backpressure, secret protection |

**Switching to stdout does not remove logs from node disks.** Container runtimes/kubelet still store host log files; high-volume apps require rotation, size caps, sampling, and central collection managed at the infrastructure layer.

### AccessLogValve on a Read-Only Root Filesystem

When `AccessLogValve` writes to a relative `directory="logs"`, the path resolves under `CATALINA_BASE`. If unwritable, startup/rotation fails or access logs drop. Mount a scoped writable log directory or switch to an approved pipeline—**never make all of `CATALINA_BASE` writable just so `AccessLogValve` can write one file**.

Logs recording IPs, URIs, cookies, or IDs can hold sensitive data. Never enable full request body/header logging to debug filesystem errors and leave unbounded dumps in `/tmp` or unredacted streams.

## 19. Session Persistence Is Not an Ordinary Temp File

Tomcat maintains `HttpSession` in memory or via a configured Session Manager/persistence store. Some managers serialize sessions to disk on stop or per request. On ephemeral container volumes, those session files **do not survive Pod deletion/recreation**, even if they survive a container restart inside the same Pod.

Do not conflate three concepts:

1. **Graceful shutdown:** finishing active requests and stopping components cleanly.
2. **Tomcat session persistence:** saving/restoring `HttpSession` per manager and store config.
3. **Cross-replica failover:** routing a user to another Pod with valid session/state intact.

If sessions must survive rollouts, use an **external session store** (e.g., Redis/Spring Session) or stateless token auth. Session serialization/replication has limits around non-serializable objects, security contexts, and version compatibility. Mounting `CATALINA_BASE/work` onto a PVC **does not turn Tomcat into a clustered session store**.

### When the work Directory Vanishes

Components normally regenerate `work`/cache on restart. If the app mistakenly stored session state or critical business data there, volume loss exposes the design flaw. Reclassify data properly rather than extending retention or sharing a `workDir` PVC across Pods.

## 20. Heap Dumps, Java Crash Logs, and Large Diagnostic Files

During JVM incidents, **very large** files can emerge outside regular logs:

- Java heap dumps from `HeapDumpOnOutOfMemoryError` or diagnostic tools.
- Fatal JVM logs like `hs_err_pid*.log`.
- JFR recordings, thread dump exports, or native profiler outputs.
- Agent/APM temporary files, native library extractions, or crypto providers.
- Core dumps if enabled by OS and process policies.

If the image is read-only and dump paths point to read-only folders, you lose diagnostic evidence or trigger secondary failures mid-incident. Conversely, writing a 2 GiB heap dump into a 256 MiB `emptyDir` fails and worsens disk pressure.

### Choosing Diagnostic Paths Deliberately

Example options supported by HotSpot/JDK:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/diagnostics
-XX:ErrorFile=/diagnostics/hs_err_pid%p.log
~~~

Provision/mount `/diagnostics` **writable only when truly required**, with capacity caps, retention, and strict access control. Heap dumps contain passwords, tokens, request payloads, user objects, and business data; never expose them in public webroots or open log pipelines.

In Kubernetes, ship diagnostics to secure persistent/remote storage per approved workflows. **Never enable unconditional heap dumps on every replica** if memory/disk budgets cannot absorb simultaneous OOMs.

### What Happens When a Container Is OOMKilled?

Kernel/cgroup `OOMKilled` generally terminates the process before the JVM writes a heap dump or runs shutdown hooks. Missing heap dumps **do not prove** the app lacked memory issues. Rely on pre-kill `memory.current`/`max`/`events`, process RSS, and heap/GC/direct-buffer metrics.

## 21. Disk Capacity, Inodes, and Node Eviction

A volume can reject new files not only when bytes fill up, but also when **inodes**, quotas, or filesystem limits exhaust. Storing millions of tiny files can exhaust inodes even when `df -h` shows gigabytes free.

Read-only Linux inspection commands:

~~~bash
# Check the exact filesystems backing temp/work.
df -h /tmp /run/tomcat /data/orders
df -i /tmp /run/tomcat /data/orders

# Check directory sizes used by the service (can incur I/O).
du -sh /run/tomcat

# Verify mount options, owners, permissions, and inodes.
findmnt -T /run/tomcat
stat /run/tomcat
~~~

**Never run recursive `du` or `find` across huge file trees during peak traffic** without assessing I/O cost. Run commands inside the exact container/node namespace, since host `/tmp` differs from Pod `/tmp`.

### Signs of Node Ephemeral-Storage Pressure

- Pods evicted or node reporting `DiskPressure`.
- Kubelet/container runtime logs growing rapidly.
- Local `emptyDir` and writable layers consuming heavy bytes.
- Image/container garbage collection lagging behind expectations.
- Multipart spools and export jobs creating files faster than cleanup deletes them.

A Pod `ephemeral-storage` limit bounds one accounting scope per Kubernetes rules. Across co-located Pods and container logs, **node-level disk pressure can still strike**. For PVC/network storage issues, inspect storage-tier metrics rather than blaming `ephemeral-storage` limits alone.

### Never Substitute CPU/RAM Graphs for Disk Metrics

Tomcat heap can look spotless while a filesystem fills completely. A JVM with plenty of spare CPU still returns 500/503 if it cannot create logs, upload spools, or JSP classes. Production dashboards must track disk bytes, available inodes, temp usage, file counts, and cleanup-lag alerts.

## 22. Monitoring Across Process, Volume, Pod, and Node

Track metrics at every tier:

| Tier | Metrics / sources | Purpose |
|---|---|---|
| Tomcat/Servlet | Upload requests, multipart errors, temp cleanup failures, JSP compile errors | Measure functional impact |
| JVM/process | Open FDs, heap/native memory, threads, Java `tmpdir` | Spot resource retention and memory pressure |
| Directory/mount | Bytes used/free, inodes, inode usage, FS errors | Pinpoint exhausted write targets |
| Pod/container | `ephemeral-storage` usage/limit, `OOMKilled`, `Evicted`, restart count | Track runtime constraints |
| Node | `DiskPressure`, free disk/inodes, container log footprint | Assess multi-workload impact |
| Durable storage | Object errors/latency, PVC capacity/IOPS, permissions, replication | Protect committed data |

Exact metric names vary across kubelet, cAdvisor, Node Exporter, and app instrumentation (e.g., `node_filesystem_avail_bytes`, `node_filesystem_files_free`, `kubelet_volume_stats_available_bytes`—not all exporters emit identical names or semantics across volume drivers). Verify mountpoint/device/PVC labels, units, and collection sources.

### Alert Thresholds Shouldn't Just Be 90%

A 1 GiB temp folder at 20% usage growing **100 MiB per minute** with broken cleanup will fill shortly. Meanwhile, a bounded static cache sitting steady at 85% with active eviction is benign.

Combine:

1. Usage/limit ratios and absolute remaining bytes/inodes.
2. Growth rate per minute/hour.
3. Space needed for upcoming bursts and cleanup windows.
4. HTTP 5xx, upload failures, servlet errors, or Pod evictions.
5. Per-node/namespace/instance identity and real budget limits.

Specifically, evaluate memory-backed `tmpfs` alongside **container memory usage, OOM events, and JVM heap/native memory**. It contributes directly to memory pressure, not free disk buffering.

## 23. Access Permissions, Symlinks, and Temp-File Security

A writable filesystem in a Pod is not automatically private. Multiple processes in a container or Pod can share mounts, and shared volumes can span containers. Audit trust boundaries and identities across all readers and writers.

### Common Risks

- Predictable temp filenames allowing overwrites or cross-request reads.
- Using client-supplied filenames directly as paths; path traversal via separators or `..`.
- Symlinks in public folders pointing to secrets or directories outside permitted roots.
- Race conditions (TOCTOU) between path checks and file opens by local processes.
- Overly broad file modes exposing uploads or heap dumps.
- Malicious archives extracting entries outside target directories (Zip Slip).
- Mounting private upload directories as static resources served by `DefaultServlet`.
- Init containers running broad recursive `chmod` or altering ownership of unrelated data.

### Mitigations

1. Use `Files.createTempFile`/`createTempDirectory` or equivalent secure APIs; never construct names from timestamps.
2. Enforce minimal ACLs on private directories; on POSIX use `0700`/`0750` as needed.
3. Resolve canonical/real paths and verify symlinks against target roots; `Path.normalize` is syntactic only and **does not prevent symlink races**.
4. Never accept destination paths from clients; generate object IDs and enforce authorization on every request.
5. When unpacking ZIP/TAR archives, validate canonical entry paths, symlinks, file counts, total expanded size, and depth against traversal and zip bombs.
6. Never log secrets, tokens, sensitive paths, or upload bodies in public application logs.
7. In multi-tenant systems, enforce per-tenant quotas and access controls rather than relying on folder naming alone.

**Standard file deletion does not equal secure erase** on SSDs, copy-on-write filesystems, volume snapshots, or object storage. Protect sensitive files with encryption, key management, retention, and compliant purge workflows beyond `Files.delete`.

## 24. Configs and Secrets: Read-Only Fits Their Purpose

Keystores, certificates, and application secrets are **read-only inputs**, never runtime scratch space alongside multipart/work. In Kubernetes, ConfigMap and Secret volumes follow specific update mechanics; `subPath` mounts differ, and not all libraries reload updated files automatically.

Example layout:

~~~text
/app/orders.jar                 read-only application artifact
/etc/orders/application.yml     read-only config, free of plaintext secrets if avoidable
/run/secrets/tls-keystore.p12   read-only secret volume
/run/tomcat                     writable work/temp
/data/orders                    private durable data volume
~~~

If Tomcat's TLS Connector reads a keystore from `/run/secrets` at startup, the secret file needs no write access. On secret rotation, rely on verified Connector/framework reload mechanisms or rolling restarts. **Never copy private keys to `/tmp` and forget cleanup**; if a library forces temp key files, enforce tight permissions, short lifecycles, and encryption/retention controls.

Credential-bearing `application.properties` must never sit in a WAR's static webroot or `/assets` mount. Read-only root does not protect files already exposed over HTTP; **audit resource mappings and authorization independently**.

## 25. Running Tomcat Under systemd with Separate State/Runtime Paths

Read-only filesystems are not exclusive to containers. On Linux VMs, systemd provides hardening and managed directories:

- **`ProtectSystem=strict`:** mounts most of the filesystem read-only for the service per systemd sandbox mechanics.
- **`RuntimeDirectory=...`:** provisions a directory under `/run` for ephemeral runtime data scoped to service lifetime.
- **`StateDirectory=...`:** provisions persistent state under `/var/lib` for the service.
- **`CacheDirectory=...` and `LogsDirectory=...`:** manage dedicated cache/log directories.
- **`PrivateTmp=true`:** gives the service isolated `/tmp` and `/var/tmp` per systemd semantics without making them durable.

**Illustrative** unit file for Spring Boot embedded Tomcat:

~~~ini
[Unit]
Description=Orders API - embedded Tomcat
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
ExecStart=/usr/bin/java -jar /opt/orders/orders-api.jar

ProtectSystem=strict
ProtectHome=true
PrivateTmp=true

RuntimeDirectory=orders-tomcat
RuntimeDirectoryMode=0750
StateDirectory=orders
StateDirectoryMode=0750

Environment="JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=/run/orders-tomcat"
Environment="SERVER_TOMCAT_BASEDIR=/run/orders-tomcat"
Environment="SPRING_SERVLET_MULTIPART_LOCATION=/run/orders-tomcat"

TimeoutStopSec=45s
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

systemd creates and assigns ownership on declared directories automatically. However, **exact behavior of hardening options, symlinks, mount permissions, and isolation boundaries depends on systemd/Linux versions**. Check official docs and test inside the service context rather than guessing from another user's shell.

In this example, binaries under `/opt/orders` stay read-only; runtime base/temp point to `/run/orders-tomcat`; durable files live in `/var/lib/orders` if the app writes there. **Never confuse persistent `StateDirectory` with Servlet multipart temp.** For standalone Tomcat, also inspect every path used by `catalina.sh`, JULI, and Context `workDir`.

### PrivateTmp Does Not Clean Every App File

`PrivateTmp` isolates a service's temp namespace; it does not manage exports in `/var/lib`, clean up failed business transactions, close leaked open FDs, or force every library to honor `java.io.tmpdir`. Know the permissions, namespace scope, and when systemd purges temp on service exit.

## 26. Verifying a Read-Only Filesystem Before Opening Traffic

Tests must verify both **permitted writes** and **blocked writes**, not merely clean startup.

### A. Verify Startup and Identity

- Record image digest, Tomcat/JDK/Boot versions, UID, and GID.
- Identify real Tomcat `base`/`work`/`temp`, JVM temp, Multipart location, and log paths.
- Verify mounted volumes and ownership inside the exact namespace.
- Verify read-only resources (JARs, WARs, `conf`, secrets) are not accidentally writable.
- Verify `ServletContext.TEMPDIR` and third-party libraries point to the intended directories.

Reference read-only Linux commands when a shell/tools exist:

~~~bash
id
pwd
mount
df -h /tmp /run/tomcat
df -i /tmp /run/tomcat
stat /tmp /run/tomcat
~~~

Distroless images omit shells, `mount`, and `stat`; use approved debug tooling, ephemeral debug containers, or runtime metrics. **Never swap a production image for a shell-equipped privileged image just to inspect once.**

### B. Verify Permitted Write Paths

In **staging**, test creating/closing/deleting a tiny file in `/tmp` and `/run/tomcat` as Tomcat's runtime user. Also verify writing into `/app` or `/usr/local/tomcat/webapps` **fails** when configured read-only.

~~~bash
# Staging only: these operations create and delete a temp file.
tmpfile="$(mktemp /run/tomcat/write-test.XXXXXX)"
printf 'ok\n' > "$tmpfile"
rm -f -- "$tmpfile"

# Staging negative test: writing to an image path must fail.
# touch /app/should-not-be-writable
~~~

Never run arbitrary write tests in production, especially near customer data. For negative tests, pick a clear image path and a unique filename that cannot collide with real files.

### C. Functional Tomcat Tests

1. `GET` static assets from the WAR/exploded `docBase`.
2. Hit a Servlet/JSP route first after startup; confirm Jasper work writes if using JSPs.
3. Complete a small multipart upload and confirm temp files clean up.
4. Trigger an over-limit upload and confirm proper errors with **zero orphan/temp leaks**.
5. Cancel a client upload mid-stream and verify cleanup.
6. Download a committed file, restart the Pod, and download again.
7. Verify log rotation, startup/shutdown, and diagnostic policies.
8. Test graceful shutdown and forced `SIGKILL` recovery in an isolated environment.

### D. Verify Survival Across Pod Recreation

Do not stop at restarting a container inside the same Pod: verify durability via **Pod replacement or rescheduling**. `emptyDir` survives container restarts inside a Pod yet **vanishes on Pod deletion**; testing only process restarts leaves durability unproven.

## 27. Scenario A: REST Works Yet JSP Returns HTTP 500

**Context:** A Tomcat image holds a JSP-enabled WAR. After enabling `readOnlyRootFilesystem`, JSON APIs and CSS return 200, while the first hit to `/orders/report.jsp` returns 500 with Jasper/permission/class-creation errors in logs.

**Hypothesis:** Jasper tries generating sources/classes inside `work`/scratch on the read-only image layer.

**Investigation and fix:**

1. Read the root-cause stack trace rather than stopping at HTTP 500.
2. Identify the actual Context `workDir`/JSP scratch path and process account permissions.
3. Verify the mount, free bytes/inodes, and whether the folder existed prior to boot.
4. Mount a writable `work` volume at a runtime path, or precompile JSPs in an approved build pipeline.
5. Never make all of `webapps`/WAR writable just to compile JSPs.
6. Test first requests on a fresh Pod, after warm-up, across restarts, and across replicas.

For apps without JSPs, do not reserve huge `work` volumes merely because Tomcat docs mention `work`. **Grant write permissions strictly for verified needs.**

## 28. Scenario B: 20 MiB Upload Fails Even Though `/tmp` Has Free Space

**Context:** A Pod mounts `emptyDir` at `/tmp`, yet Spring Boot configures multipart `location` at `/run/tomcat/multipart`. Large uploads throw `IOException` even with >1 GiB free in `/tmp`.

**Explanation:** The multipart resolver/Servlet writes **not to `/tmp`**, but to the explicit `location`. That folder may be missing, unwritable, or out of quota regardless of `/tmp`.

**Procedure:**

1. Check multipart properties and resolve the active path on the target Pod/version.
2. Inspect `mountPath`, owner/mode, and free bytes/inodes at **`/run/tomcat/multipart`**.
3. Cross-check proxy upload caps, Spring `max-file-size`, and `max-request-size`; never blame disk prematurely.
4. Check concurrent upload counts and leftover temp files after failures.
5. If quota is genuinely tight, size capacity by concurrency and cleanup lag, then tune carefully.
6. Test over-limit uploads, disconnects, and retries.

Raising `java.io.tmpdir` without changing multipart `location` **never fixes the wrong staging path**. Raising `max-file-size` never cures permission denied.

## 29. Scenario C: Moving `/tmp` to tmpfs Causes Pod OOMKilled

**Context:** To speed up uploads, ops switches `/tmp` to `emptyDir` with `medium: Memory`. Previously stable at a 1 GiB Pod memory limit, concurrent large uploads now trigger `OOMKilled` while Java heap used stays well below `-Xmx`.

**Hypothesis:** Data written to `tmpfs` adds to cgroup memory charges, competing with heap/native buffers until the kernel OOM-kills the Pod. This is **not necessarily a Java heap leak**.

**Investigation:**

1. Inspect `memory.current`/`max`/`events` prior to termination, Pod termination reason, and `tmpfs` usage.
2. Compare against heap used/GC, process RSS, direct buffers, and concurrent uploads.
3. Review `sizeLimit` and memory requests/limits; never imagine `sizeLimit` adds bonus RAM.
4. Move large spools to disk-backed `emptyDir` with quotas, or cap concurrency/file sizes.
5. If keeping `tmpfs` for small files, cap total bytes and verify headroom under peak load.
6. Re-verify with controlled load tests and shutdown/restart checks.

**Never raise `-Xmx` to cure `tmpfs`-induced OOMKilled** under a fixed memory limit: a bigger heap squeezes native/`tmpfs` headroom even tighter.

## 30. Scenario D: Upload Returns 201 Yet Disappears After Rollout

**Context:** `POST /documents` returns `201` after writing to `/run/tomcat/uploads`. Next day after a rolling deployment, `GET /documents/{id}` returns `404`.

**Likely cause:** `/run/tomcat` was an `emptyDir` tied to the old Pod. The API used an ephemeral folder as durable storage and acknowledged success prematurely.

**Fix:**

1. Assess lost file scope; never claim files are recoverable without backups.
2. Separate staging paths from durable destinations (object storage/PVC/DB per design).
3. Write and verify durable storage before returning success per business contract.
4. Implement `PENDING`/`READY` metadata states, idempotency, and crash reconciliation.
5. Test restarts and full Pod recreation, not just JVM restarts.
6. Alert if `READY` metadata points to missing durable objects.

Swapping `emptyDir` for local `hostPath` **does not deliver multi-node durability**. Rescheduled Pods land on new nodes with empty or unrelated disks. Use managed durable storage with tested backups/restores.

## 31. Scenario E: Out of Inodes With Tens of Gigabytes Free

**Context:** A web app creates small files in `/run/tomcat/temp` on every request without deleting them post-response. Days later, Tomcat fails to create temp files while byte-only dashboards still show 70% free capacity.

**Analysis:** Filesystems can exhaust inodes or hit file-count quotas. A million 1 KiB files barely dent gigabytes yet exhaust inodes and stall directory scans/cleanup.

**Resolution:**

1. Run `df -i` on the exact mount alongside `df -h` and quota events.
2. Measure file creation rates, counts, and ages using low-I/O methods that don't overload the filesystem.
3. Audit code paths creating files for missing `finally`/`onError`/cancel cleanup.
4. Throttle or pause the leaking producer if user impact is severe.
5. Clean up **only files verified to belong to the app and no longer in use**, respecting retention.
6. Fix lifecycle cleanup, bound concurrency, and add lease/TTL orphan sweeping; test crash recovery.
7. Alert on free inodes and file-count growth rates, not bytes alone.

**Never** run blanket recursive deletes across `/tmp` or `/run/tomcat` without ownership/age filters in production; deleting active JVM files breaks valid requests.

## 32. Scenario F: Log Rotation and Deleted-But-Open Files

**Context:** An app writes access logs to a writable volume. Large log files were deleted or rotated by renaming, yet `df` still shows the volume full.

**Hypothesis:** The process holds open FDs to old inodes; unlinking filenames does not free blocks until the final FD closes. Writers/appenders may need explicit reopen/rotation mechanics.

**Investigation:**

~~~bash
# In authorized environments; avoid generating extra writes.
df -h /run/tomcat
lsof -nP +L1
~~~

1. Confirm deleted-but-open files belong to the right Tomcat PID or log collector.
2. Check rotation policies in JULI, Logback, Log4j2, or `AccessLogValve`.
3. Never copy sensitive logs into tickets; record only paths, inodes/FDs, and sizes.
4. Consider switching to `stdout`/`stderr` + central collectors or native appender rotation.
5. If restarting to release FDs, drain traffic and collect evidence first.
6. Re-measure volume usage and open FDs across multiple rotation cycles post-fix.

Never subtract `du` from `df` naively to jump to conclusions: filesystem metadata, mount namespaces, open unlinked files, and block accounting all affect discrepancies.

## 33. Scenario G: Writable Assets Directory Leaks Private Files

**Context:** Ops mounted `/data/orders` at `/orders/assets` so uploaded files could download directly via URL. That folder also held private invoices, metadata, and an internal symlink.

**Risk:** Tomcat `DefaultServlet` serves resources mounted under HTTP paths whenever mappings/permissions permit. With misconfigured `WebResourceRoot` or reverse proxy aliases, users can guess URLs or reach unauthorized files—even with `readOnlyRootFilesystem` enabled.

**Remediation:**

1. Remove public static mapping from sensitive directories immediately; audit logs for potential exposure.
2. Move private data outside `docBase`, public asset mounts, and static aliases.
3. If secrets/keys may have leaked, execute rotation and incident response protocols.
4. Serve private files strictly through controllers enforcing auth/authz and tenant/owner checks, or short-TTL signed URLs.
5. Use generated object IDs, guard against traversal/symlinks, and set safe `Content-Type`/`Content-Disposition`.
6. Add negative tests verifying User A cannot fetch User B's files and weird paths/filenames fail cleanly.

**Read-only root does not replace authorization.** A writable PVC mounted under `/assets` can still expose private data via HTTP if static resource mappings are misconfigured.

## 34. First 15 Minutes Runbook: Tomcat Filesystem or Storage Errors

During an incident, **locate the failing write path, assess blast radius, and recover under control**. Resist `chmod`ing the whole image or rewriting every mount hastily.

### Step 1: Capture Symptoms and Scope

Record UTC timestamp, namespace/Pod or systemd unit, image digest, service/context path, HTTP status, request ID, and recent deploy/config changes. Determine:

- Are failures limited to uploads, JSPs, exports, logging, or full startup?
- Is one replica failing or all replicas?
- Were there `Evicted`/`OOMKilled` events, `DiskPressure`, or new read-only policies?
- Did request sizes or upload concurrency jump unexpectedly?
- Did failures start at boot or after hours (pointing to permissions vs. capacity/leaks)?

### Step 2: Pinpoint the Exact Path and Errno

Inspect root causes in app/JVM/container logs: `AccessDeniedException`, `Read-only file system`, `NoSuchFileException`, `No space left on device`, `Disk quota exceeded`, or timeouts. Note the exact path (redacting usernames/sensitive tokens).

Example:

~~~text
java.nio.file.FileSystemException:
  /run/tomcat/multipart/upload-...:
  No space left on device
~~~

This message is **illustrative**, not evidence from a real incident. Confirm the error targets `/run/tomcat/multipart` rather than `/tmp` or `CATALINA_BASE/work` before modifying volumes.

### Step 3: Compare Configuration Against Live Mounts

~~~bash
# Read-only Linux commands; run inside exact namespace with permissions.
id
findmnt -T /run/tomcat
findmnt -T /tmp
stat /run/tomcat /tmp
df -h /run/tomcat /tmp
df -i /run/tomcat /tmp
~~~

In Kubernetes, inspect `describe pod`/events, Pod spec volumes/mounts, `ephemeral-storage` consumption, memory events, and node `DiskPressure`. Under systemd, inspect `ProtectSystem`/`RuntimeDirectory`/`StateDirectory` and unit user. On distroless images lacking these tools, use approved out-of-container debug tooling rather than mutating a live service.

### Step 4: Branch by Observed Evidence

| Signal | Priority remediation branch |
|---|---|
| `EROFS` on an image path | Wrong target config; redirect writes to a runtime mount |
| `AccessDeniedException` with free space | UID/GID/ACL, SELinux/AppArmor, mount ownership |
| `ENOSPC`, bytes near capacity | Temp files, logs, image/node disk, upload concurrency |
| `ENOSPC`, inodes near 0 | Rapid small-file growth, orphan cleanup/inode pressure |
| `EDQUOT` with free disk | Per-volume/user/project quota |
| `OOMKilled` after using `medium: Memory` | `tmpfs` + JVM heap/native cgroup memory |
| Files lost after Pod recreation | Broken durable storage design; `emptyDir` inappropriate |
| High `df`, small `du` | Deleted-but-open descriptors, namespace/accounting |
| 404/500 on JSPs only | `workDir`/`scratchdir` or JSP compile permissions |

### Step 5: Mitigate Safely Within Authorized Scope

- If upload jobs exhaust temp, cap concurrency/admission or temporarily pause heavy routes.
- Under disk/node pressure, isolate the growing workload and clean up **only verified owner/lease files**, never blindly.
- On post-rollout permission errors, roll back configs or fix volume ownership through proper pipelines.
- If `tmpfs` drives OOM, shrink memory-backed spools or switch to quota-capped disk mounts.
- On lost durable data, prioritize restoring from backups/object stores—never claim a restart restores lost files.
- On private file leaks, invoke security incident response to scope exposure and rotate credentials.

Changing mounts, Pod `securityContext`, or JVM flags requires restarts/rollouts; check surviving replica capacity and drain in-flight requests gracefully.

### Step 6: Verify Recovery and Prevent Recurrence

1. Run smoke tests across small/large uploads, JSPs, exports, and log rotations.
2. Test client cancellations, timeouts, and idempotent retries.
3. Confirm temp file counts and bytes settle back down once traffic eases.
4. Confirm zero read/write errors, HTTP 5xx, or abnormal Pod evictions.
5. Re-test negative read-only paths so fixes didn't open image/webroot writes.
6. For durable data, delete/recreate a Pod and read the file from another replica.
7. Document root cause, path owners, storage quotas, alert thresholds, and cleanup duties.

## 35. Pre-Deployment Checklist for Tomcat on Read-Only Root Filesystems

1. Classify **immutable assets**, temp/work, logs/diagnostics, secrets, and business data.
2. Keep JARs/WARs, `webapps`, `conf`, classpaths, and static resources read-only unless dynamic deployment is explicitly engineered.
3. Identify exact `CATALINA_HOME`, `CATALINA_BASE`, Host `appBase`, Context `docBase`, and Context `workDir`.
4. Set JVM `java.io.tmpdir` via startup options and app config instead of trusting shell env alone.
5. Verify `ServletContext.TEMPDIR` and multipart spool paths for your exact version/resolver.
6. Pre-create writable directories before startup with narrow owner/group and modes.
7. Give each Tomcat instance an isolated `work`/`temp` namespace.
8. If using JSPs, test compilation on fresh Pods or precompile in verified build pipelines.
9. Never store private uploads in `DefaultServlet` or public webroots.
10. Cap per-file and total multipart sizes, concurrency, and per-tenant quotas.
11. Size temp storage for **peak concurrent requests**, export jobs, and cleanup delays.
12. Prefer disk-backed `emptyDir` for large spools; never assume `tmpfs` saves memory.
13. When using `emptyDir medium: Memory`, include file pages inside cgroup memory headroom.
14. Monitor `emptyDir.sizeLimit`, Pod `ephemeral-storage`, and node `DiskPressure` together.
15. Store committed files in PVCs or remote object storage; verify backups/retention/replication.
16. Never rely on `hostPath` or local Docker volumes for cross-node durability.
17. Save files under generated IDs, block path traversal, and validate authorization and contents.
18. Separate staged vs. committed states; handle crash consistency between storage and DB.
19. Clean up across success, error, timeout, and cancel paths; sweep orphans after SIGKILL.
20. Never delete all temp blindly while processes run; verify file owners/leases.
21. Track free inodes, deleted-but-open FDs, and file-count growth.
22. Route logs to stdout/central collectors or writable log mounts with rotation/quotas.
23. Give heap dumps/JFR/crash logs dedicated capacity and restricted sensitive-data permissions.
24. Mount TLS secrets/keystores read-only; never copy private keys loosely into `/tmp`.
25. Test actual `readOnlyRootFilesystem`, `runAsNonRoot`, UID/GID/`fsGroup`, and mount permissions.
26. Under systemd, distinguish `RuntimeDirectory` from `StateDirectory` and hardening settings.
27. Never use `chmod 777`, root processes, or whole-filesystem mounts as workarounds.
28. Alert on capacity, inode/quota exhaustion, temp cleanup failures, upload errors, and Pod evictions.
29. Test final packaged artifacts under read-only root, not just IDEs or default writable Docker.
30. Test Pod replacement, rollbacks, scaling, and failover—not merely container restarts.
31. Ensure app and proxy return accurate 413, 507, or 5xx on storage errors without masking disk failures as 200.
32. Maintain clear rollback runbooks and explicit owners for every writable path, volume, quota, and cleanup task.

## 36. References and Version Scope

- Apache Tomcat 10.1 — Context Configuration (`workDir`, resources, and deployment): https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Host Configuration (`appBase`, deployment): https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Logging: https://tomcat.apache.org/tomcat-10.1-doc/logging.html
- Jakarta Servlet Specification (multipart and `ServletContext`): https://jakarta.ee/specifications/servlet/
- Spring Boot Reference Documentation (embedded server/multipart config by version): https://docs.spring.io/spring-boot/reference/
- Kubernetes — Volumes, `emptyDir`: https://kubernetes.io/docs/concepts/storage/volumes/#emptydir
- Kubernetes — Local Ephemeral Storage Resource Management: https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Persistent Volumes: https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Docker — `tmpfs` mounts: https://docs.docker.com/engine/storage/tmpfs/
- Docker — volumes: https://docs.docker.com/engine/storage/volumes/
- systemd.exec (`RuntimeDirectory`/`StateDirectory`/`ProtectSystem`/`PrivateTmp`): https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html
- Java NIO Files API: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html

These references are **starting points for verification**, not guarantees that every environment runs Tomcat 10.1, Java 21, or specific Kubernetes/systemd releases. Verify your own service's runtime: standalone and embedded Tomcat have different defaults; Spring Boot 2 and 3 changed Servlet namespaces; container runtimes, storage classes, and mount drivers enforce ownership, size caps, and persistence differently.

Before production rollout, test on the **final image, real service account, real `securityContext`, real volumes, and real storage backend**, exercising startup, upload/cancel, JSPs, log rotation, Pod replacement, and crash recovery.

## Conclusion

**A read-only root filesystem is a valuable operational boundary, not a ban on Tomcat writing necessary data.** Applications still need **`work`/scratch for JSPs, `temp` for JVM and multipart processing, logs/diagnostics, runtime sockets, and durable business data**. The key is placing **each data class in its proper home** with matching ownership, quotas, and lifecycles—without mixing static assets or secrets into writable public paths.

In Docker/Kubernetes, keep JARs/WARs and webroots immutable, attach **budgeted `emptyDir` or `tmpfs`** for short-lived temp files, and store committed records in **PVCs/object storage/databases**. Under systemd, separate `RuntimeDirectory` from `StateDirectory`. Never assume `java.io.tmpdir`, `ServletContext.TEMPDIR`, Tomcat `workDir`, and multipart `location` share the same path; verify active configurations. Return upload success only after durable storage and metadata reach the required business state—even if the Pod gets killed immediately afterward.

A well-engineered deployment **boots and serves cleanly on read-only root**, rejects misplaced writes, enforces least privilege, preserves committed data across replica replacements, prevents temp leaks from exhausting disks/inodes, and equips responders with clear runbooks for EROFS, ENOSPC, EDQUOT, or `OOMKilled`. The ultimate goal is **reproducible deployments, data safety, and reliable production operations**—not merely passing a naive file-write check.
