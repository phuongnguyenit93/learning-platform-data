# Immutable Images, Non-Root Accounts, and File Permissions

## 1. Lesson Objectives

When running Apache Tomcat in Docker or Kubernetes, an application returning HTTP 200 only proves the servlet container can serve a request. A production-grade image must also have verifiable provenance, avoid root privileges, clearly restrict where data may be written, protect configurations and secrets, and support reproducible releases and rollbacks.

This lesson belongs to the **Services and Containers** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Content connects directly to real Tomcat operations for Java web applications: WARs, Connectors, Servlets/JSP, sessions, JNDI, TLS, logging, JVM memory, health checks, and troubleshooting.

Three core questions run throughout:

1. **Immutable images:** how do we guarantee the same artifact, the same Tomcat/JDK versions, and full traceability from source to production?
2. **Non-root accounts:** does the Tomcat process genuinely run under a restricted UID/GID instead of root, both at startup and when volumes are mounted?
3. **File permissions:** which areas should Tomcat only read, which must it write, and how should certificates, credentials, logs, temp, work, and session data be permissioned?

After completing this lesson, learners can design Dockerfiles and Kubernetes manifests under least-privilege principles, verify runtime state with real evidence, resolve Permission denied errors without `chmod 777`, and execute reliable rollouts and rollbacks.

## 2. What Does "Immutable Image" Mean Exactly?

A container image is a set of layers created at build time. Layers of an image identified by content digest have fixed contents; runtime file creation occurs in the writable container layer or mounted volumes, **never mutating the original image layers**.

~~~text
Source + locked dependencies
             |
          CI build
             |
             v
      Image layers (read-only)
             |
       image digest sha256:...
             |
             v
  Container created from image
             |
             +-- writable container layer (if permitted)
             +-- mounted volumes / tmpfs
             |
           Tomcat process
~~~

Distinguish clearly:

- **Immutable image:** a built artifact referenced by digest whose contents never change.
- **Tag:** names like `app:1.2.0` or `latest` can be repointed by a registry to another digest; a tag is not proof of immutability.
- **Container writable layer:** many runtimes allow writes onto the container filesystem even though image layers are immutable.
- **`readOnlyRootFilesystem`:** a runtime control blocking writes to the container root filesystem; distinct from merely using an immutable image.
- **Volume mount:** can still accept writes at permitted mount paths even when the root filesystem is read-only.
- **Immutable deployment:** every release uses a new artifact—never SSHing into a Pod to patch classes/JARs outside the pipeline.

Therefore, an image with a fixed digest **is not sufficient** to conclude Tomcat does not write files at runtime or cannot mutate state inside the container.

## 3. Why Are These Three Topics Directly Tied to Security?

A Tomcat process faces risks from Servlet/framework vulnerabilities, insecure admin configs, file uploads, native libraries, remote code execution, or deployment bugs. If the process holds broad privileges, an incident can spread from the app to the filesystem, host, or neighboring workloads.

| Control | Risk reduced | What it does not solve automatically |
|---|---|---|
| Digest-pinned image, reproducible build | Prevents unverified artifacts, aids rollbacks | Does not patch vulnerabilities inside old digests |
| Non-root user | Lowers privileges inside container, limits certain writes/admin actions | Does not replace sandboxing and kernel hardening |
| Read-only root filesystem | Restricts tampering with app contents and arbitrary rootfs writes | Does not block writes into writable volumes |
| Least-privilege file/dir permissions | Restricts read/write on JARs, keys, logs, data | Does not replace authentication/authorization |
| Dropped Linux capabilities | Removes extra kernel privileges | Does not prevent every container escape |
| Secret mounts and network policies | Limits secret exposure, isolates access paths | Does not scrub secrets logged by the application |
| Security updates | Reduces known vulnerabilities | Does not eliminate logic bugs or zero-days |

The objective is **defense in depth**: never hand full host control to a web service, and never expect one setting to eliminate every risk.

## 4. Tomcat File Layout in Containers

Tomcat separates `CATALINA_HOME` and `CATALINA_BASE`:

- `CATALINA_HOME`: Tomcat distribution, shared library JARs, and scripts.
- `CATALINA_BASE`: configuration and runtime data for one instance, typically `conf`, `logs`, `temp`, `webapps`, `work`.

In common Tomcat images, both may point to `/usr/local/tomcat`. In layouts intentionally separating instances, they can differ.

~~~text
/usr/local/tomcat/                 CATALINA_HOME (program files)
  bin/                            scripts / startup code
  lib/                            Tomcat libraries

/opt/tomcat-instance/             CATALINA_BASE (instance)
  conf/                           config: typically read-only at runtime
  webapps/                        deployed WAR / exploded webapps
  work/                           JSP compile, work files
  temp/                           temporary files
  logs/                           logs if configured to files
~~~

Do not assume **every** directory above always requires writes. Exact needs depend on Host `unpackWARs`/`autoDeploy`, JSPs, Tomcat logging, the application, Java temp dir, and other configs. The rule is **grant writes only to verified necessary paths**, keeping binaries/configs/webapp code read-only at runtime.

## 5. Why Not Run Tomcat as Root?

In Linux containers, UID 0 is root within the container namespace; effective privileges depend on user namespaces, Linux capabilities, and runtime policies. Still, running a web application as UID 0 increases risk—especially when host/secret volumes carry broad permissions or a capability is over-granted.

Prefer a dedicated UID/GID for the process, for example:

~~~text
Tomcat process user: UID 10001
Tomcat process group: GID 10001

Port: 8080 (non-privileged port)
Application code: read-only
Runtime temp/work: writable
Config and secrets: read-only, accessible to required UID/GID
~~~

UID `10001` is an example, not a standard user ID. If your organization assigns UIDs via policy, use matching IDs to prevent collisions on shared volumes or hosts.

**Never** keep `USER root` in the final Dockerfile just because Tomcat needs to write logs or `work`. Set ownership/write paths at build time and mount appropriate volumes at runtime.

Non-root does not make a container safe if it mounts the Docker socket, sensitive `hostPath`s, runs `privileged`, shares host network/PID namespaces, or lacks network segmentation.

## 6. Illustrative Dockerfile: Non-Root Tomcat

Assume Maven built `target/orders.war`. An image based on a Debian/Ubuntu Tomcat variant can be constructed as:

~~~dockerfile
# Illustrative tag only; production must pin an approved digest/patch.
FROM tomcat:10.1-jdk17-temurin

# User creation commands here assume the base image provides groupadd/useradd.
RUN set -eux; \
    groupadd --gid 10001 tomcatapp; \
    useradd --uid 10001 --gid 10001 --no-create-home \
      --home-dir /usr/local/tomcat --shell /usr/sbin/nologin tomcatapp; \
    mkdir -p /usr/local/tomcat/logs \
             /usr/local/tomcat/temp \
             /usr/local/tomcat/work \
             /usr/local/tomcat/webapps; \
    chown -R 10001:10001 \
      /usr/local/tomcat/logs \
      /usr/local/tomcat/temp \
      /usr/local/tomcat/work \
      /usr/local/tomcat/webapps

# Copy ownership is set at build time.
COPY --chown=10001:10001 target/orders.war \
     /usr/local/tomcat/webapps/orders.war

USER 10001:10001

EXPOSE 8080
CMD ["catalina.sh", "run"]
~~~

This is an **academic example with explicit assumptions**, not a universal recipe for every image. Check whether your base image supports `groupadd`/`useradd`, Tomcat location, `CATALINA_BASE`, and default command. On Alpine/distroless or custom images, account creation and startup differ.

Apply only after confirming the Tomcat/JDK version is supported, pinning the image digest, scanning CVEs, and verifying user permissions. `EXPOSE` is metadata—it **does not publish** ports; `docker run -p`/orchestrators control network exposure.

In this model, Tomcat may need to write to `webapps` to unpack the WAR at startup. Thus this Dockerfile supports **learning non-root execution** rather than achieving the strictest read-only rootfs. Approaches that avoid writing to `webapps` at runtime follow below.

## 7. Build-Time Chown vs. Container-Startup Chown

Two easily confused strategies:

~~~dockerfile
# Build-time: runs once when building the image.
RUN chown -R 10001:10001 /usr/local/tomcat/work

# Runtime: entrypoint script runs on every container start.
# chown -R ...
~~~

**Build-time chown** bakes ownership into image layer metadata so runtime runs cleanly as non-root. Conversely, **runtime chown** typically forces the entrypoint to run as root or hold elevated capabilities, weakening hardening and slowing startup on large volumes.

With `COPY --chown`:

~~~dockerfile
COPY --chown=10001:10001 target/orders.war \
    /usr/local/tomcat/webapps/orders.war
~~~

Ownership is assigned right during the copy step without an extra `chown` layer. However, if Kubernetes mounts a volume onto `/usr/local/tomcat/webapps`, that mount **shadows the image contents/permissions at that path**. Volume permissions must be handled separately; build-time `COPY --chown` has no effect over mounts.

Never blindly `chown -R` every directory under `CATALINA_HOME`. Libraries, scripts, and configs should belong to the builder/administrator and generally do not need to be writable by the Tomcat runtime user.

## 8. Image Digests, Tags, and Rollbacks

A tag:

~~~text
registry.example.com/orders-tomcat:1.4.2
~~~

can be rebuilt and pushed under the same name; two nodes pulling the same tag at different times can receive different digests if registry policy permits overwrites.

A deployment can reference a content digest:

~~~text
registry.example.com/orders-tomcat@sha256:<approved-digest>
~~~

`<approved-digest>` is a placeholder replaced by the pipeline with a real digest, not a literal string. Pinning by valid digest ensures the runtime pulls exact manifest/image contents, enabling traceability and rollbacks.

For reliable rollbacks:

1. Record commit, build ID, SBOM, base image digest, and Tomcat/JDK versions.
2. Run vulnerability scans, license policies, and artifact verification.
3. Sign or attest image provenance per organizational supply-chain standards.
4. Deploy by digest and retain prior digests needed for rollback.
5. Separate runtime configs/secrets and version them.
6. Verify database schema compatibility when rolling back apps.
7. Never `docker exec` into a Pod to patch JARs and call it a permanent hotfix.

**Immutable images do not make application data immutable**: databases, uploaded files, and external session stores still mutate; code rollbacks must account for compatibility with data written by the newer version.

## 9. Reproducible Builds Require More Than the Same Dockerfile

Running the same Dockerfile does not guarantee byte-for-byte identical images if using mutable base tags, unlocked dependencies, timestamps embedded in builds, changing remote resources, or varying build tool metadata.

A supply chain should flow like:

~~~text
Reviewed source commit
         |
Version-locked build dependencies
         |
Build WAR/JAR + verify tests
         |
Pinned base image digest
         |
Build container image
         |
Scan / SBOM / provenance / signature
         |
Publish immutable image digest
         |
Deployment references digest
~~~

Pipelines should store both **app artifact checksums** and **container digests**. During production investigations, verify the exact running artifact instead of asking "which team deployed yesterday?"

To patch Tomcat for a CVE, rebuild the image from a patched base, test the app, and release a new digest. Never `apt update` or hand-edit Tomcat libraries inside a live Pod, as those changes are unreproducible and vanish on Pod replacement.

## 10. Do Not Copy Every File Into the Image

A Docker build context can accidentally include:

- `.env`, `application-production.properties`, or temporary credentials.
- Private keys, client certificates, keystores/truststores with secrets.
- Test sources holding test tokens.
- Excess `target/` or `build/` artifacts.
- Git history or developer config files.
- Heap dumps, stack dumps, or logs containing session IDs.

Use `.dockerignore` to restrict the build context and `COPY` only required artifacts. Illustrative example:

~~~dockerignore
.git
.env
*.pem
*.key
*.jks
*.p12
*.hprof
logs/
tmp/
*.log
~~~

When copying a built WAR, never carelessly run `COPY . /app`. A `.dockerignore` lowers risk, yet **does not replace build-context reviews and secret scanning**; a secret added in one image layer and deleted in a later layer still persists in image history/layers.

Build secrets should use supported build-time secret mechanisms rather than `RUN echo ...` or `ARG`/`ENV` baked into image metadata.

## 11. Linux Permissions: Files and Directories Differ

On Linux, access depends on owner UID, group GID, permission bits, ACLs, mount flags, and sometimes SELinux/AppArmor. The three octal digits correspond to owner/group/other.

| Mode | File | Directory |
|---|---|---|
| `0644` | Owner read/write, group/other read | Unsuitable for directories (lacks execute) |
| `0640` | Owner read/write, group read | Lacks execute if applied to directories |
| `0600` | Owner read/write | Cannot traverse if applied to directories |
| `0755` | File executable/readable per bits | Directory: owner writes; all read/traverse |
| `0750` | Owner execute, group read/execute | Directory: owner manages, group traverses, other blocked |
| `0700` | Owner only | Owner-only read/traverse/write directory |

Directories need the `x` bit for processes to traverse into them and open files underneath; having `r` on a file is insufficient if a parent directory blocks traversal.

Example read-only configs and secrets with matching ownership:

~~~bash
# Lab use only with permission; UID/GID must be verified beforehand.
chmod 0750 /opt/tomcat-instance/conf
chmod 0640 /opt/tomcat-instance/conf/server.xml
chmod 0700 /opt/tomcat-instance/secrets
chmod 0400 /opt/tomcat-instance/secrets/db-password
~~~

If Tomcat does not own a `0400` file, even Tomcat cannot read it. Never use `chmod -R 777` to cure Permission denied: world-writable permissions let anyone modify code, configs, and secrets. Fix ownership, groups, mounts, or write paths at the root cause.

## 12. Separating Read-Only and Writable Areas

A file permission policy can look like:

~~~text
/usr/local/tomcat/bin/              code/script: read+execute
/usr/local/tomcat/lib/              libraries: read
/usr/local/tomcat/conf/             config: read only
/usr/local/tomcat/webapps/orders/   webapp: read only
/usr/local/tomcat/work/             generated work: writable
/usr/local/tomcat/temp/             temp files: writable
/usr/local/tomcat/logs/             writable if file logging enabled
/etc/tomcat/secrets/                read-only secret mounts
~~~

Paths and policies are **illustrative designs**, not exact defaults for all images. The process does not need to own all of `CATALINA_HOME`; libraries, scripts, and configs belong ideally to build/platform management and remain unwritable to the runtime user.

A writable directory allows replacing/renaming files inside it even if individual files are marked read-only. Therefore protect **parent directory** permissions, not just code files.

Some JVM libraries also write to `java.io.tmpdir` or `user.home`. When enabling read-only rootfs, check those paths as well rather than only making Tomcat's `work` and `temp` writable.

## 13. Numeric UID/GID and Supplemental Groups

Usernames inside an image are only labels: the kernel checks numeric UIDs/GIDs. When a container runs as `UID 10001`, a bind mount owned by UID 20001 with mode `0700` cannot be read/written by the process, even if both hosts name their account `tomcatapp`.

Example:

~~~text
Process: UID 10001 / primary GID 10001
Volume: owner UID 10001, group GID 10001, mode 0750
=> Process owner can traverse/write

Process: UID 20001 / primary GID 20001
Same volume and mode 0750
=> No default access
~~~

For shared storage, use managed groups plus ACLs/setgid directories per policy. Never grant all-user permissions as a shortcut.

Kubernetes `runAsUser`/`runAsGroup` can override the user declared in the image. Verify process identity, home directory, Java `user.home`, real file permissions, and runtime policies. A non-root process with an unexpected UID can still fail due to missing home or unwritable temp paths.

## 14. Root Is Not Needed to Serve HTTP Port 8080

A common design:

~~~text
Client -- HTTPS:443 --> Ingress / reverse proxy
                                |
                             HTTP:8080
                                |
                          Tomcat non-root
~~~

Traditional low ports may require Linux `CAP_NET_BIND_SERVICE` or specific kernel namespace settings. Instead of granting Tomcat privileges to bind 80/443, let the proxy/LB handle public ports while Tomcat listens on 8080/8443 inside a protected network.

`EXPOSE 8080` in a Dockerfile is metadata only—it **does not** open host ports. Verify Connector port/bind address, Service `targetPort`, ingress routes, and network policies. Avoid host networking or extra capabilities without evaluated justification.

## 15. Inventorying Every Place Tomcat Can Write

| Path/scope | Typical runtime writes from | Direction |
|---|---|---|
| `work/` | JSP compilation and Context work files | Writable volume with quota when needed |
| `temp/` | Servlet upload buffers, temporary files | Writable volume; limit size |
| `logs/` | JULI/file access logs | stdout/collector or writable log volume |
| `webapps/` | WAR extraction/auto-deploy | Pre-explode at build or design dedicated write area |
| `conf/` | Normally read-only | Do not grant write to Tomcat |
| `bin/`, `lib/` | Code and Tomcat JARs | Read-only |
| `java.io.tmpdir` | JVM/third-party temporary files | Point to writable mount |
| Upload file storage | User data | Object store/PV, never inside webapp code |

If the app generates PDFs, handles multipart uploads, or invokes the JSP runtime compiler, it may write outside the list above. Test on the **real artifact** and log actual writes. Read-only rootfs surfaces hidden write assumptions—it is not a reason to disable logging or drop features.

Temp/work/logs normally have ephemeral lifecycles; durable uploads or persistent sessions must not sit in `emptyDir` expecting survival across Pod replacement.

## 16. readOnlyRootFilesystem Is a Separate Runtime Control

Example container security context:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
~~~

`runAsNonRoot`/`runAsUser` constrain process identity, `readOnlyRootFilesystem` blocks direct writes to the root filesystem, and `allowPrivilegeEscalation: false` plus capability drops strip extra Linux privileges in compatible environments.

Writable mounts remain writable, and security contexts **do not replace** NetworkPolicies, TLS, app authorization, image scanning, or kernel patching. If Tomcat tries writing to `webapps`/`logs`/`work` on startup without writable volumes, it may fail or lose functionality.

Combine **immutable image code + read-only rootfs + specific writable mounts + non-root UID/GID + runtime testing**.

## 17. Avoid Unpacking WARs into webapps at Startup

Tomcat Hosts can deploy/extract WARs when configured to do so. If an image contains only `orders.war` in `webapps` and Tomcat must unpack it into the same directory at startup, a read-only rootfs triggers Permission denied.

One option is **unpacking the WAR inside a controlled build pipeline**:

~~~text
orders.war (built/verified)
         |
   Build-stage extract
         |
         v
Image contains an exploded webapp:
  /usr/local/tomcat/webapps/orders/
    WEB-INF/
      classes/
      lib/
    META-INF/
    static assets
~~~

At runtime, Tomcat reads webapp contents from the image, while the JSP compiler or runtime libraries write to `work`/`temp` volumes. This implements **code in the image, runtime data in writable mounts**.

Notes:

- Never leave inconsistent `orders.war` and `orders/` sharing a context path.
- Verify Host `autoDeploy`, `deployOnStartup`, `unpackWARs`, and Context descriptors per version.
- If JSP/TLD scanning is used, test on the final packaged image.
- Build-time extraction must consume trusted artifacts and guard against archive traversal/symlinks per policy.
- The application must never modify classes, JSP sources, or static assets inside `docBase`.
- If dynamic WAR deployment is used, design an appropriate deployment mechanism; you cannot simultaneously forbid code writes and rely on runtime overwrites.

Pre-exploding is not the only solution, yet you must adopt a clear strategy so Tomcat never mutates deployed code while serving traffic.

## 18. Illustrative Kubernetes Deployment

Assuming the image contains an exploded webapp, non-root UID is supported, and only `work`, `temp`, and `logs` need writes. This manifest **is not yet production-ready** and requires replacing the digest.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-tomcat
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-tomcat
  template:
    metadata:
      labels:
        app: orders-tomcat
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: tomcat
          image: registry.example.com/orders@sha256:REPLACE_WITH_REAL_DIGEST
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: work
              mountPath: /usr/local/tomcat/work
            - name: temp
              mountPath: /usr/local/tomcat/temp
            - name: logs
              mountPath: /usr/local/tomcat/logs
      volumes:
        - name: work
          emptyDir:
            sizeLimit: 256Mi
        - name: temp
          emptyDir:
            sizeLimit: 128Mi
        - name: logs
          emptyDir:
            sizeLimit: 128Mi
~~~

Add resource requests/limits, health probes, Service/Ingress, rollout policy, secret configs, and verify real capacities/features. Some apps write outside these three paths: add writable mounts only after confirming app behavior.

`fsGroup` can adjust group ownership on supported volume types, but does not act as a universal `chown` across all CSI drivers. Only pinning a valid digest guarantees approved contents; `REPLACE_WITH_REAL_DIGEST` is a placeholder, not for literal use.

## 19. emptyDir and tmpfs Do Not Persist Durable Data

Kubernetes `emptyDir` is bound to Pod lifecycle. Its data typically survives container restarts within the same Pod, yet **is lost when the Pod is deleted/replaced**. It fits temp/work, not durable uploads/sessions.

Options:

- Disk-backed `emptyDir`: ephemeral temp/work data subject to node ephemeral storage pressure.
- Memory-backed `emptyDir` via `medium: Memory`: tmpfs counts toward memory usage/limits under runtime accounting.
- PersistentVolumeClaim: use when business requires surviving Pod replacement, with matching storage class and access mode.
- Object storage/database: most durable business data belongs outside local container filesystems.

Example tmpfs:

~~~yaml
volumes:
  - name: temp
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
~~~

A large upload request can fill a temp tmpfs or cause OOM/memory pressure. Size `sizeLimit` from upload sizes and concurrency; never imagine memory-backed volumes give "free memory" outside container memory budgets.

## 20. Mounts Can Shadow Image Contents

Suppose an image contains:

~~~text
/usr/local/tomcat/webapps/orders/WEB-INF/web.xml
/usr/local/tomcat/webapps/orders/WEB-INF/classes/...
~~~

Mounting an `emptyDir` at `/usr/local/tomcat/webapps` **shadows the image contents at that path**. Tomcat may return 404 even though the WAR was built into the image.

To avoid this:

1. Never mount over code/`docBase` merely to tweak permissions.
2. Mount specifically onto runtime directories like `work` or `temp`.
3. If a volume must be populated from the image, implement an explicit copy step rather than expecting mounts to auto-copy files.
4. Inspect live mounts and test HTTP routes on a running Pod.
5. For ConfigMaps/Secrets, mounting an entire directory shadows sibling image files; evaluate `subPath` or separated config layouts while understanding `subPath` update limits.

This explains why an image that "runs on Docker locally" fails with missing webapps on Kubernetes: the bug often lies in `volumeMounts`, not Connectors or Servlet mappings.

## 21. fsGroup and CSI Storage: Practical Limitations

`fsGroup` in Pod `securityContext` helps configure group-based access on supported volumes. However:

- Kubelet or CSI drivers handle ownership differently.
- `fsGroupChangePolicy` effectiveness varies by volume type and driver.
- On NFS, UID/GID mapping and root-squash can reject ownership operations.
- On `hostPath`, host permissions may block non-root processes; `hostPath` itself carries security risks.
- Supplemental groups and filesystem ACLs affect real access.
- Mounted Secrets/ConfigMaps have their own mode, ownership, and read-only semantics.

Do not treat `fsGroup: 10001` as a guarantee that every directory is writable. On errors, check numeric identity, mode, mount options, driver, namespace, and security policies **on the actual Pod**.

If multiple containers share a volume, design controlled group permissions and storage access modes. Avoid privileged init containers running `chmod -R 777`.

## 22. Reading Secrets/Certificates from Read-Only Mounts

Illustrative Pod fragment mounting a secret:

~~~yaml
volumeMounts:
  - name: tls-material
    mountPath: /etc/tomcat/tls
    readOnly: true
volumes:
  - name: tls-material
    secret:
      secretName: tomcat-tls
      defaultMode: 0440
~~~

`defaultMode: 0440` in YAML illustrates octal notation; JSON or some generators represent numbers differently. Verify real UID/GID/mode after mounting, especially when running non-root.

Rules:

- Keystores/private keys should be readable only by the identity that needs them.
- Never bake secrets into `webapps`, logs, image layers, or Dockerfile `ENV`.
- If TLS terminates at the ingress, Tomcat may not need the public TLS private key.
- If using backend TLS/mTLS, configure `SSLHostConfig` and trust material properly with a rotation plan.
- Never solve "unreadable secret" by switching to `0777` or copying into a public static folder.
- Even a read-only mounted secret can still be read and exfiltrated by a running process: restrict egress, permissions, and diagnostics.

For Java truststores/keystores, verify paths, passwords, and certificate policies on the live JVM; never log password-bearing system properties just to prove a mount succeeded.

## 23. Separating Configurations and Secrets from the Image

An image aims to be reused across staging, production, and potentially multiple regions. Items like service ports, dependency endpoints, connection pool sizes, log levels, and trust policies belong in governed **externalized configuration** per environment.

Diagram:

~~~text
Immutable image (WAR + Tomcat + JDK)
             |
Deployment spec / ConfigMap (non-secret config)
             |
Secret manager / Kubernetes Secret (sensitive data)
             |
Mounted files or controlled environment
             |
Tomcat reads config at startup
~~~

Key rules:

- Never put passwords, access tokens, or private keys in Dockerfile `ARG`/`ENV`, source code, or image layers.
- Environment variables can leak via debug dumps or process diagnostics; never treat them as absolute secret vaults.
- Mount secret files with least privilege using an approved secret provider.
- Never expose Spring/Tomcat config dumps over HTTP.
- When rotating certificates/secrets, verify whether the app reloads dynamically or needs a rolling restart.
- Record ConfigMap/Secret versions alongside image digests to reconstruct deployments.

**Identical image digests do not guarantee identical runtimes** if two environments differ in configs, secrets, cgroup limits, or proxy routing. Therefore release artifacts and configurations together under a traceable release record.

## 24. Logging: stdout vs. Tomcat File Logs

Tomcat generates multiple log streams: JULI/Catalina logs, Valve access logs, application SLF4J/Logback logs, JVM GC logs, and launcher output. A container should not write unbounded logs into a writable rootfs.

Common approach:

- Send application and console logs to `stdout`/`stderr` for container runtime/collector ingestion.
- Format access logs carefully; ship via collector or short-lived log volume per policy.
- JULI file handlers, if kept enabled, need a writable directory or reconfiguration to console.
- GC logs written to files need a mounted/permitted path and rotation.
- Logs containing request URIs with tokens/queries or cookies are security risks; avoid logging sensitive data.

Specifically, running `catalina.sh run` directs console output appropriately for containers, while some Tomcat loggers may still write to `logs/`. Never assume switching app logs to stdout stopped **every** component from writing files.

To run without any log mounts, modify logging configuration and test every source. Otherwise, a small writable logs mount with quotas and rotation is far cleaner than `chmod 777 /usr/local/tomcat`.

## 25. JSP, TLD, and the work Directory

Tomcat can compile JSPs into Java sources/classes in a Context-specific work area. Thus a read-only rootfs can still serve JSPs if **the `work` directory is genuinely writable** and classloaders/Jasper can read the JSP sources.

~~~text
Read-only image:
  webapps/orders/WEB-INF/
  webapps/orders/WEB-INF/lib/
  webapps/orders/views/report.jsp
                |
          Jasper/JSP compile
                |
Writable work volume:
  work/Catalina/.../org/apache/jsp/...
~~~

Checks:

1. Matching JSP engine and EL/taglib dependencies.
2. `work/` has traverse/write permissions for the actual UID/GID.
3. Work volume capacity handles JSP counts/compilation artifacts.
4. Never use `webapps` as an arbitrary location for generated classes.
5. When deployments change JSPs, stale work data must not cause mismatches (verify on fresh Pods).
6. Other caching/templating libraries may write outside `work`; verify them separately.

If the app does not use JSP, Jasper dependencies and writes can be trimmed. Still, do not strip `work`/`temp` blindly if other Tomcat or app features rely on them.

## 26. Multipart Uploads, temp, and Size Limits

File upload APIs can buffer request bodies on disk/temp before processing. Limits such as `maxPostSize`, multipart configs, framework upload limits, and proxy limits each have distinct semantics; verify effective limits at every layer.

~~~text
Client POST multipart
          |
      Ingress/proxy
          |
    Tomcat Connector
          |
 Servlet multipart processing
          |
    temp / upload buffer
          |
    object storage / persistent data
~~~

A Pod with `temp emptyDir sizeLimit: 64Mi` can fail under concurrent large uploads even though Tomcat booted cleanly. Do not raise temp limits endlessly; apply streaming, size caps, backpressure, and disk/memory pressure checks.

**Never** store untrusted user uploads inside `webapps`/static `docBase` with execute rights or risk of being served as JSPs/classes. Separate storage paths, sanitize filenames, guard against path traversal, and use object storage/PVs with validation and malware scanning per policy.

Read-only rootfs helps block uploads from overwriting app code, but does not replace upload validation logic.

## 27. TLS Certificate Configuration and File Permissions

If Tomcat terminates TLS directly:

- Private keys/keystores must sit on paths readable by Tomcat's runtime identity.
- Only authorized processes/groups may read the private key.
- `SSLHostConfig`/Connector must point to the exact mounted paths.
- Certificates must be valid with proper SANs/chains; clients must still verify hostnames.
- Implement rotation and rolling replacement without editing secret files inside live containers.
- TLS debugging or Java system properties can leak keystore passwords; restrict logs/command-line diagnostics.

When TLS terminates at the ingress, Tomcat may receive plain HTTP on an internal network; still enforce network isolation and verify whether internal TLS/mTLS is required.

A secret mounted with mode `0440` may be readable via process group or supported volume `fsGroup`, but never **guess**. Test startup handshakes on staging and inspect permission/certificate errors. Never make TLS private keys world-readable to bypass non-root errors.

## 28. Sessions, Caches, and Data That Cannot Live in Images

In-JVM HTTP sessions are lost on Pod restart; if persistence/replication is configured, that state must still be managed outside the code image.

Examples of data with distinct lifecycles:

| Data | Better storage location |
|---|---|
| Java code, WAR, Tomcat libraries | Immutable image |
| Environment-wide general configs | External config/ConfigMap |
| Secrets/keys | Secret provider/mounted Secret |
| JSP compiled classes, temp | Ephemeral work/temp volume |
| Long-term access logs | Log pipeline/collector |
| Durable user-uploaded files | Object storage/PVC with policy |
| Database state | Externally managed database |
| Multi-node session state | External session store/replication if needed |
| Heap/thread diagnostics | Secure diagnostic volume/collector, never public |

If session persistence writes to a local file under `work` backed by `emptyDir`, state may survive container restarts **in the same Pod**, but disappears when the Pod is replaced. Never mistake that for session HA.

An immutable image guarantees reproducible packaging; session/database consistency across rollbacks remains a separate problem.

## 29. Patch Management and Software Supply Chain

Layers requiring version management: JDK runtime, embedded/standalone Tomcat, OS base image, Java libraries inside WARs, JDBC drivers, and helper tools.

Recommended workflow:

1. Pin versions via dependency management/BOM and image digests.
2. Run SCA/vulnerability scans and triage CVEs by actual exposure.
3. Generate SBOMs and provenance for artifacts/images via trusted build pipelines.
4. Prevent production from pulling a changed base tag without passing release gates.
5. When patches arrive, rebuild a new artifact, run integration/security tests, and publish a new digest.
6. Canary then roll out gradually; retain previous digests for rollback if compatible.
7. Monitor newly disclosed CVEs against running images, not only on build day.

An immutable digest becomes **insecure over time** as advisories emerge. "Immutable" is never an excuse to leave outdated JDK/Tomcat releases unpatched.

Never manually replace `tomcat.jar` inside a running container: such edits lack provenance, vanish on rollout, and cause library version mismatches.

## 30. Verifying Non-Root Execution on the Live Process

Do not just read the Dockerfile; inspect the real container process. In an authorized staging Pod:

~~~bash
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- id
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- sh -c 'id -u; id -g; umask'
~~~

Expected results show non-zero UID/GID matching policy. These commands require a shell and `id` in the image; for distroless images, use authorized debug tooling/metrics instead of adding shells to production images.

Next verify expected paths:

~~~bash
kubectl exec -n staging deploy/orders-tomcat -c tomcat -- \
  sh -c 'ls -ld /usr/local/tomcat/conf /usr/local/tomcat/webapps /usr/local/tomcat/work /usr/local/tomcat/temp /usr/local/tomcat/logs'
~~~

Note `kubectl exec deploy/...` picks one eligible Pod and **does not prove every replica** shares the same config. During rollouts, check Pods per revision/node and verify actual UIDs/permissions on target nodes.

Never run a write probe against production config/secret paths just to test read-only enforcement; you might accidentally alter data. Use staging test containers or read-only inspection tools/metadata.

## 31. Verifying Real Rootfs and Mounts

On a Pod configured with:

~~~yaml
securityContext:
  readOnlyRootFilesystem: true
~~~

Check on staging:

- Are `work`/`temp`/`logs` mounted at the right paths and writable as designed?
- Does `webapps` hold the expected image code/artifact without being shadowed by a volume?
- Can Tomcat boot and serve Servlets, JSPs, and uploads per contract?
- Do filesystem writes stay strictly inside approved paths?
- Does accidental writing to `/usr/local/tomcat/conf` fail clearly in startup or tests?
- When the Pod is replaced, does code stay on the exact digest without relying on old container files?

`mount` or `findmnt` (if available in the image) reveals mount flags; also inspect the Pod spec and container runtime metadata. Never use `kubectl exec -- chmod` to "quick-fix" a volume on a live Pod bypassing the release workflow.

**End-to-end HTTP testing** is essential: a filesystem can look right on paper while Tomcat returns 404 because the WAR failed to deploy or JSPs failed to compile.

## 32. Readiness and Startup Failures Due to File Permissions

When read-only rootfs or non-root exposes a write dependency, the typical pattern is:

~~~text
Container starts
    |
Tomcat reads configuration
    |
Attempts to create work/log/temp or unpack WAR
    |
Permission denied / Read-only file system
    |
Context initialization fails or functions unavailable
    |
Readiness should remain false
~~~

Some errors surface immediately; others appear only when a JSP is requested or a user uploads a file. Thus Pod `Running` or a `200` health check does not prove every feature works.

In startup logs, find the **denied file path**, process identity, and mount permissions. If `work` lacks write access, fix the manifest volume; if code writes to webapp root, fix the code/build layout; if a Secret is unreadable, fix group/mode/secret provider. Never fall back to root or `chmod 777` by default.

When a new Pod fails readiness, rolling deployments should keep old Pods serving traffic and roll back the new image/config if needed.

## 33. Resource Requests/Limits and JVM Budgeting

Non-root Tomcat can still hit OutOfMemory or exhaust ephemeral storage. Pair filesystem hardening with **resource budgets** and metrics.

Example Kubernetes container fragment:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "768Mi"
    ephemeral-storage: "256Mi"
  limits:
    cpu: "2"
    memory: "1536Mi"
    ephemeral-storage: "1Gi"
~~~

Values are illustrative, not baselines. `requests` drive cluster scheduling/capacity reservation; `limits` cap resources per runtime mechanism. A 1536 MiB memory limit does not mean setting `-Xmx1536m`.

The Tomcat process needs budget for:

- Java heap used/committed.
- Metaspace, code cache, GC structures.
- NIO/direct buffers, TLS buffers, and JNI libraries.
- Native thread stacks/Executor workers.
- Log/temp/tmpfs memory accounting and any helper processes in the container.

If heap approaches the memory limit, the kernel may OOM-kill the container before the JVM throws `OutOfMemoryError: Java heap space`. Use JMX/GC/RSS/cgroup metrics to measure peak usage under real load; never assume `-Xmx` equals total process footprint.

Ephemeral storage limits and `emptyDir.sizeLimit` differ in scope/accounting. A Pod with unbounded log growth can be evicted for disk pressure even with plenty of free RAM.

## 34. Rootless Runtime vs. Non-Root Process

Three distinct concepts:

1. `USER 10001` in an image: sets the default identity of the **process inside the container**.
2. Kubernetes `runAsNonRoot`: enforces that the container does not run under UID 0.
3. **Rootless container runtime/user namespaces:** the engine itself runs unprivileged on the host or maps user IDs across namespaces; storage/network behavior differs from traditional runtimes.

A rootless container runtime does not ensure the app inside uses minimal UID/GID and file permissions as intended. Conversely, running the app as UID 10001 under a root-managed runtime is still valuable, though it does not make the host engine rootless.

To evaluate a real environment, inspect process identity, container privileges, capabilities, namespace policies, and host mounts. Never claim "rootless" solely because a Dockerfile contains `USER tomcatapp`.

## 35. Seccomp, Capabilities, and Privilege Escalation

A common Linux security context:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
      - ALL
  seccompProfile:
    type: RuntimeDefault
~~~

Meanings:

- `allowPrivilegeEscalation: false` prevents processes from gaining extra privileges via mechanisms like setuid in supported contexts.
- `capabilities.drop: [ALL]` strips extra Linux capabilities from the process per policy.
- `seccompProfile.type: RuntimeDefault` applies the runtime's default syscall filter where supported.
- Read-only rootfs prevents mutating code/configs in the container's writable layer.

Never enable `privileged: true`, `hostPID`, `hostNetwork`, or Docker socket mounts to fix Tomcat startup errors. Those weaken security boundaries severely.

Some native libraries/JVM diagnostics require specific syscalls or permissions; if seccomp blocks one, examine events/logs and adjust policy strictly through approved channels. Never disable all sandbox controls just to run `jcmd`.

## 36. Network Isolation Remains Mandatory

A non-root Pod with read-only rootfs can still reach databases or internal endpoints if networking allows it. Remaining risks:

- Ingress permitting bypass of authentication gateways.
- Publicly exposed Admin/Manager/JMX endpoints.
- Unencrypted backend HTTP when the threat model demands TLS.
- Unrestricted service egress allowing token exfiltration.
- Unprotected internal Connectors (AJP, debugging).

Corresponding mitigations:

1. Expose only required ingress ports.
2. Enforce Kubernetes NetworkPolicies or firewall/mesh policies that genuinely block unwanted traffic.
3. Omit Tomcat Manager/Host Manager unless strictly needed.
4. When management is required, isolate endpoints and enforce auth/TLS/authorization.
5. Validate forwarded headers only from trusted proxies, never arbitrary `X-Forwarded-For`.
6. Protect metrics/JMX/Actuator/heap dumps to avoid exposing secrets and configs.

**Non-root and immutable images shrink blast radius; they do not replace application-layer security.**

## 37. Process to Verify the Running Artifact

A release should carry three layers of evidence:

| Layer | Question | Evidence |
|---|---|---|
| Source/build | Was the binary built from an approved commit? | Commit ID, CI run, artifact checksum, provenance |
| Registry/deploy | Does the image match the approved digest? | Registry digest, manifest/image reference, deployment revision |
| Runtime | Is the live Pod running the right image/UID/permissions? | Pod `imageID`, `securityContext`, process identity, file mounts |

Read-only reference commands on staging:

~~~bash
kubectl get deployment orders-tomcat -n staging -o yaml
kubectl get pods -n staging -l app=orders-tomcat -o wide
kubectl get pod -n staging <POD_NAME> -o jsonpath='{.status.containerStatuses[*].imageID}'
~~~

`<POD_NAME>` is a placeholder; do not run verbatim. `imageID` formatting varies by runtime/registry, so match the digest properly against the release record. `kubectl get ... -o yaml` may display env vars or secret references; share only filtered excerpts.

If the Deployment spec points to the right digest while old Pods still receive traffic, rollout is incomplete. Verify replica revisions, startup times, readiness, and `imageID` across **all target Pods**.

## 38. Runbook for Permission Denied or Read-Only File System

Prioritized workflow when encountering errors:

1. **Identify the exact denied path** from logs/stack traces.
2. **Identify the live Tomcat PID/UID/GID** inside the Pod.
3. **Identify the volume mount** and rootfs policy covering that path.
4. **Inspect owner/group/mode/ACL** and parent directory traverse rights.
5. **Classify the path:** should code/config/secrets stay read-only, or should temp/work/data be writable?
6. **Fix the right configuration source:** build ownership, mounts, UID/GID/`fsGroup`, or misdirected app writes.
7. **Canary deploy and test** related features, confirming no excessive permissions were opened.
8. **Roll back** if production risk is high, preserving evidence for root-cause analysis.

For example, if the JSP compiler cannot create classes under `work`, the fix is normally a properly permissioned writable `work` mount—**never** setting `CATALINA_HOME` to `0777`.

If Tomcat attempts to write into `webapps/orders/WEB-INF/classes`, investigate why a library writes into the code folder and redirect output to a runtime temp/data path instead of making webapp code writable.

## 39. Common Failure Scenarios Table

| Symptom | Possible cause | Verification / fix |
|---|---|---|
| Tomcat fails startup after enabling non-root | Wrong owner/mode on `work`, `temp`, `logs` | UID/GID, mounts, startup logs |
| Works in Docker, 404 in Kubernetes | Volume mount shadows `webapps` or app undeployed | Pod mounts, `docBase`, Context logs |
| WAR fails to unpack | `webapps` read-only while `unpackWARs` writes | Pre-explode in build or adjust deployment method |
| JSP returns 500 on first hit | Compiler cannot write `work` or Jasper missing | `work` mount, JSP stack trace |
| Large file uploads fail | Temp quota exhausted, multipart buffering | `emptyDir` usage/limits, request sizes |
| Log files not created | JULI/access log path read-only | Logging config, writable mount/collector |
| Keystore fails Permission denied | Wrong secret mode/group/traverse rights | Secret mount, UID/GID, TLS init |
| App runs as UID 0 despite Dockerfile USER | Runtime `securityContext`/entrypoint override | Process identity, Pod spec |
| Same image tag yet Pods run different code | Mutable tag, cache/pull policy, or revision lag | `imageID`/digest, release record |
| `OOMKilled` with free heap | Native buffers, thread stacks, tmpfs, or tight limits | RSS/cgroup/NMT/GC |
| Pod evicted for disk | Large logs/tmp/work, ephemeral storage pressure | Node/Pod storage metrics |
| ConfigMap mount hides `server.xml` | Directory mount shadowed base configs | `volumeMounts`, mount paths/layout |
| Uploads/sessions lost on restart | Using `emptyDir` for durable data | Data lifecycle, external storage |
| Root init container fixes perms every boot | Volume ownership not provisioned cleanly | CSI driver/`fsGroup`/build permissions |
| JMX/diagnostics fail on hardened Pod | Attach/security policy restrictions | Approved exporter/diagnostic workflow |

Never escalate privileges or switch a Pod to privileged just because of a permission error. Tie every row to a **real path, volume type, and process**.

## 40. Lab A: From Root Tomcat to Non-Root

**Objective:** observe the difference between merely putting `USER` in a Dockerfile and Tomcat running cleanly with proper ownership.

### Preparation

- A staging WAR without secrets, exposing `/health` or a simple endpoint.
- Approved Tomcat/JDK base matching Java/Servlet compatibility.
- Image built in CI/lab, never using production clusters.
- A lab-chosen numeric UID/GID, e.g. 10001.

### Steps

1. Build an image from the section 6 Dockerfile, substituting proper version/base digest.
2. Run the container as non-root on port 8080.
3. Verify process identity and HTTP endpoint.
4. Inspect ownership of `conf`, `webapps`, `work`, `temp`, and `logs`.
5. Exercise an endpoint creating a temporary file in a permitted path.
6. Test a JSP route if the WAR contains JSPs.
7. Stop and recreate the container from the same image digest; confirm code version stayed identical.

### Expected Results

- Process does not run as UID 0.
- HTTP requests succeed and logs/temp files land in intended directories.
- No need for `chmod 777` or privileged mode.
- Recreating the container from the same image does not rely on manual edits inside the old container.

## 41. Lab B: Read-Only Root Filesystem

**Objective:** uncover hidden write paths and standardize volume mounts.

1. Prepare an image with an exploded webapp or deployment method that does not write into `webapps` at startup.
2. Deploy a staging Pod with `readOnlyRootFilesystem: true`.
3. Mount writable `work`, `temp`, and `logs` with planned quotas.
4. Run smoke tests: HTTP GET, Servlet/JSP, bounded multipart upload, sessions, error handling.
5. Capture Permission denied/Read-only file system logs and identify exact paths.
6. Fix code/runtime config/mounts per error.
7. Test filling temp/log quotas and observe error handling.
8. Delete/recreate the Pod to confirm temporary data vanishes while code stays intact.

Never test writes against directories holding production secrets or code just to prove rootfs is read-only. Use staging images and isolated test resources.

Evaluation table:

| Item | Expected | Observed |
|---|---|---|
| Image ID | Approved digest | Record |
| Process UID/GID | 10001/10001 | Record |
| Rootfs | Read-only | Record |
| `webapps` | Read-only code, deploys cleanly | Record |
| `work`/`temp` | Writable, adequate quota | Record |
| Secret files | Read-only, restricted permissions | Record |
| HTTP + JSP + upload | Functional | Record |
| Resource usage | Within budget | Record |
| Pod recreation | Restarts cleanly | Record |

## 42. Lab C: Mounts and Group Permissions

**Objective:** understand why `fsGroup` does not replace proper storage ownership design.

In an authorized test environment:

1. Create a volume writable only by owner UID 10001, directory mode `0700`.
2. Run a Pod with `runAsUser: 10001` and confirm writes succeed.
3. Run a configuration using UID 20001 and inspect behavior if policy permits.
4. Test group-based access with an authorized group and matching directory mode.
5. Record differences between `emptyDir` and your cluster's volume driver.
6. Check parent directory traverse permissions and mounted `readOnly` flags.
7. Revert to the approved non-root configuration.

This lab must use a dedicated volume without real data. **Never run `chown -R` or `chmod -R` on shared production PVCs**, as that can disrupt other apps or alter data permissions.

## 43. Canary and Rollback of a Hardened Image

When migrating from a writable/root image to non-root + read-only rootfs, progress step-by-step:

~~~text
Review Dockerfile + UID/GID + writable paths
             |
Build new image digest + scan
             |
Run integration/security tests
             |
Deploy isolated staging
             |
Canary 1 replica / limited traffic
             |
Observe 2xx/5xx, p95/p99, JVM/FS, readiness
             |
Increase replica/traffic gradually
             |
Complete or rollback image+config versions
~~~

Evaluate:

- Does the app declare resources/Connectors matching topology?
- Do WARs/JSPs run when `webapps` is read-only?
- Do `temp`/`logs` have sufficient quota at peak load?
- Do any PVC/Secret mounts need pre-provisioned ownership?
- Does the Pod recover after node restarts or rescheduling?
- Do any endpoints write into disallowed paths?
- Are there session loss/duplicate processing risks during rollout?
- Is the rollback image compatible with the new DB schema and configs?

Rollback must pinpoint **image digest, manifest revision, and configuration version**. Rolling back a tag whose registry entry was overwritten does not guarantee returning to the previous artifact.

## 44. Production Checklist

**Images and supply chain**

- JDK, Tomcat, and WAR libraries are version-managed and patched.
- Builds trace to clear source commits with locked dependencies and retained build logs.
- Images deploy by digest with SBOM/provenance/scans per policy.
- No secrets or private keys inside Docker image layers.
- No hand-editing JARs/configs inside live traffic-serving Pods.
- Canary, rollback, and artifact checksum checks are in place.

**Users, permissions, runtime**

- Tomcat process runs under non-root UID/GID verified on live Pods.
- No `privileged`, sensitive `hostPath`, `hostPID`, or Docker socket mounts.
- Unnecessary capabilities dropped; `allowPrivilegeEscalation: false` and seccomp enabled.
- Rootfs is read-only where design allows.
- Code, JARs, scripts, and configs are read-only; temp/work are writable with quotas.
- No `0777` files/directories used to bypass permission errors.
- Secrets/keystores are read-only with minimal group/mode permissions.
- Volume ownership and `fsGroup`/CSI behavior verified in practice.

**Tomcat and application**

- `CATALINA_HOME`/`CATALINA_BASE`, Host/Context/`docBase` clearly defined.
- WAR deployment needs no runtime code overwrites or uses an approved mechanism.
- JSP, uploads, sessions, JNDI, TLS, and logging smoke-tested.
- Tomcat Connector bind address/port matches Ingress/Service.
- No public exposure of Manager, JMX, debug ports, or secret paths.
- JVM heap/native memory, FDs, logs, and ephemeral storage stay within budget.
- Readiness/liveness, graceful shutdown, and network policies properly configured.
- Dashboards cover 5xx, latency, GC, disk/temp usage, and restart/OOM events.

**Final rollout evidence**

- All target replicas run the exact `imageID`/digest.
- Process UID/GID and mount permissions verified.
- Business APIs function properly, not just Pod `Running`.
- Zero Permission denied, Read-only filesystem, or WAR/JSP errors.
- Release record and tested rollback procedure archived.

## 45. Conclusion

The three principles reinforce one another: **immutable images deliver traceable artifacts**, **non-root accounts limit the Tomcat process's privileges**, and **least-privilege file/mount permissions keep code, configs, and secrets read-only while granting runtime writes only where needed**.

For Tomcat, the challenge is not merely adding `USER 10001` or `readOnlyRootFilesystem: true`, but properly handling `CATALINA_BASE`, WAR extraction, JSP compilation, logs, upload temp, sessions, secrets, and storage drivers. A trustworthy production setup must be verified on **live Pods** across image digests, UID/GIDs, modes/mounts, and HTTP smoke tests, then rolled out via canary with rollback ready. Done right, hardening strengthens security without turning Java servlet container operations into unpredictable permission errors.
