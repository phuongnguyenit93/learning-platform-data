# Placing Configuration, Secrets, and Data in the Appropriate Locations

Apache Tomcat can run as a Linux/Windows service, a VM process, or a Docker/Kubernetes container. Regardless of deployment style, a Java web application still needs configurations for Connectors, Contexts, JDBC, logging, and TLS, plus several kinds of data: sessions, uploads, caches, logs, temporary files, or certificates. **All of these must not be treated as immutable parts of the WAR or container image**.

The central principle is **separating versioned code and runtime from environment-varying configurations, access-controlled secrets, and data that must outlive the process lifecycle**. This separation enables deploying the identical artifact across staging/production, rotating credentials without rebuilding code, preserving critical data across Pod replacements, and limiting blast radius if configurations leak.

This lesson guides where each asset type belongs when operating Apache Tomcat, from `CATALINA_HOME`/`CATALINA_BASE` to systemd, Docker, Kubernetes, secret stores, and persistent volumes. Configuration snippets are reference templates; adapt them in practice to your Tomcat/JDK version, infrastructure, organizational policies, and process access boundaries.

## 1. Three Asset Categories Never to Mix

Classify before choosing paths:

| Category | Examples | Key requirement | Usually suitable location |
|---|---|---|---|
| Immutable artifacts | Tomcat binaries, WAR/JAR, built static resources | Versioned, checksummed, reproducible | Package registry, image, or read-only release directory |
| Non-secret configs | Connector port, context path, timeouts, log levels, internal public flags | Environment-specific, reviewed/audited | External config file, ConfigMap, service config |
| Secrets | DB passwords, TLS private keys, API tokens, JMX credentials | Least privilege, rotation, excluded from logs/SCM | Secret manager, protected secret volume/file |
| Durable data | Business file uploads, user records, retained job results | Persistence, backups, concurrency control | Database, object storage, persistent volume |
| Temporary data | Multipart temp, regenerable work/cache | Size caps and cleanup mechanisms | Temp volume, `emptyDir`/ephemeral disk |
| Observability data | Access logs, application logs, metrics, thread/JFR dumps | Collection, access control, retention | Stdout/central collector; secured store for dumps |
| Session state | `HttpSession` or external session store | TTL, failover, logout semantics | Bounded memory or designed session store |

An `application.properties` file may mention both a port and a password; that **does not mean they belong in the same repository, read permissions, and lifecycle**. Separate general config, secrets, and durable data before deploying.

## 2. Responsibility Model Across Layers

~~~mermaid
flowchart TD
    A[Source / Build pipeline] --> B[WAR/JAR + Tomcat versioned image]
    C[Environment config] --> D[Runtime settings]
    E[Secret provider] --> F[Credential/certificate mounted securely]
    G[Persistent store] --> H[Business data]
    B --> I[Tomcat process / application]
    D --> I
    F --> I
    I <--> H
    I --> J[stdout / metrics / log collector]
    I --> K[Temporary work/cache]
~~~

Ownership should be explicit:

- **Application team** owns config-reading logic, data protection, and avoiding hard-coded secrets.
- **Platform/ops team** typically owns Tomcat/JDK runtime images, filesystems, mounts, runtime identities, Connectors/networking, and orchestrators.
- **Security/secret platform team** defines credential sources, IAM, rotation, and auditing.
- **Data team** owns backup/restore, schemas, and durability limits of DB/object stores.

Exact boundaries vary by organization. What matters is leaving no secret file or critical mount without a clear owner.

## 3. CATALINA_HOME and CATALINA_BASE: Foundation of Standalone Tomcat

Tomcat separates **installed software** from **an instance's operational data**:

- `CATALINA_HOME`: directory of Tomcat binaries, scripts, and shared libraries for a release.
- `CATALINA_BASE`: directory of configuration, webapps, and working areas for **one Tomcat instance**.

Conceptual layout:

~~~text
/opt/tomcat/releases/10.1.x/      (CATALINA_HOME)
    bin/
    lib/

/srv/tomcat/shop-instance/       (CATALINA_BASE)
    conf/
        server.xml
        context.xml
        web.xml
    webapps/
        shop.war
    logs/
    temp/
    work/
~~~

One `CATALINA_HOME` installation can be shared across multiple `CATALINA_BASE` instances when layouts and versions align. This separation enables:

1. Upgrading Tomcat binaries without mixing with runtime configs.
2. Running multiple instances with separate ports, Contexts, JDBC setups, and logs.
3. Limiting write access to BASE while keeping HOME read-only to the service user.
4. Diffing instance configurations via version control or config management.
5. Isolating temp/work/logs data from the Tomcat distribution.

**`CATALINA_BASE` does not mean "everything must be stored permanently inside BASE"**. Business uploads and secrets require dedicated storage/permissions, typically separated from BASE.

## 4. CATALINA_BASE: Mounting the Whole Directory Is Not Always Safe

By default in many deployments, Tomcat uses `conf`, `logs`, `temp`, `work`, and `webapps` under BASE. Each subdirectory has a distinct lifecycle:

| Directory | Typical role | Policy to consider |
|---|---|---|
| `conf/` | `server.xml`, Context defaults, Realm, other configs | Read-only post-deploy, change-audited, avoid plaintext passwords when possible |
| `webapps/` | WAR/exploded web applications | Versioned artifact deployment; never use as durable user storage |
| `logs/` | Tomcat/JULI logs when file logging is configured | Rotation/collector/retention; avoid filling filesystems |
| `temp/` | Runtime temporary files | Writable with quotas and cleanup |
| `work/` | Caches/work artifacts like JSP compilation | Writable when needed, normally regenerable, clean across version changes |
| `lib/` in HOME | Shared runtime libraries | Unwritable by app; version-managed and scanned |

Mounting all of `CATALINA_BASE` from a long-lived persistent disk without a cleanup plan risks retaining stale WARs, compiled JSPs, temp files, and outdated configs across upgrades. Decide **what is regenerable, what needs backup, and what must never be written**.

## 5. Never Package Environment Configs Inside the WAR

Example **undesirable** layout:

~~~text
shop.war
  WEB-INF/classes/application.properties
      db.url=jdbc:postgresql://prod-db/...
      db.password=real-password
      external.api.key=real-token
~~~

Consequences:

- Every environment needs a different WAR build, making it hard to prove the tested artifact matches production.
- Secrets leak into repos, CI caches, artifact registries, image layers, or backups.
- Credential rotation forces a rebuild even when business code is unchanged.
- Read permissions on the WAR artifact may be broader than permitted for secrets.
- Easy to accidentally ship production credentials into staging/dev.

Better pattern:

~~~text
Versioned release:
  shop.war (contains no environment-specific credentials)

Runtime config:
  /etc/shop/config.properties         (non-secret)

Secret source:
  /run/secrets/shop-db-password       (narrow permissions)

Durable business data:
  database + object storage

Ephemeral data:
  /var/tmp/shop-work
~~~

Paths are illustrative. In containers, config/secret mounts may use different paths; verify the application supports reading from them.

## 6. Which Settings Belong to Tomcat vs. the App?

Distinguish **container-level** from **application-level**:

| Parameter | Typical owner | Where configured |
|---|---|---|
| HTTP Connector port, `maxThreads`, `maxConnections` | Tomcat/platform | `server.xml`, embedded API, or framework server config |
| TLS Connector/`SSLHostConfig` | Platform/Tomcat if terminated at Tomcat | Tomcat config + certificate/key secret |
| Reverse proxy headers/`RemoteIpValve` | Platform and security | Proxy + Tomcat trust config |
| Context path, Host mapping | Tomcat/container or framework | Context descriptor/WAR name/embedded config |
| JDBC connection parameters | App/platform depending on JNDI | App config or Tomcat Resource/JNDI |
| DataSource password | Secret owner | Secret provider/file, never in source |
| Business feature flags | App | Externalized application config |
| App log levels | App/ops | Logging config or protected management controls |
| GC/`-Xmx` | JVM runtime/platform | Launch options/systemd/container image |
| Session state | App architecture | Local manager, cluster manager, or external store |

When deploying as a WAR onto external Tomcat, changing `server.port` in Spring Boot `application.properties` **does not change the external Connector's port**. With executable Spring Boot JARs, `server.port` controls the embedded server when supported by the framework.

## 7. Config Changes by Environment While the Artifact Stays Identical

A release should have explicit inputs:

~~~text
Same app artifact: shop-v5.2.0.war

Staging:
  app.mode=staging
  db.host=staging-db.internal
  request.timeout.ms=3000

Production:
  app.mode=production
  db.host=prod-db.internal
  request.timeout.ms=3000
~~~

This covers **non-secret** configs only. Passwords, tokens, and private keys must never share files with broad read access.

A sound release pipeline:

1. Build the artifact once.
2. Record checksums, SBOM, and version.
3. Deploy the same artifact to each environment.
4. Inject environment-specific configs/secrets.
5. Validate effective config without printing secret values.
6. Verify readiness, functional smoke tests, and HTTP SLIs.
7. Retain a rollback version compatible with data/schemas.

Separating artifacts from configuration does not bypass change control: **changing configuration is also a release-risk event** needing review and rollback plans.

## 8. Environment Variables: Convenient but Not a Secret Vault

Environment variables work well for simple configs like `APP_MODE`, `HTTP_PORT`, or hostnames. However, they have limits:

- Normally passed to the process only at startup.
- Updating values in the orchestrator does not automatically update a running JVM.
- Can leak via crash dumps, debug/process inspection tools, configuration endpoints, or incident logs depending on OS/permissions.
- Child processes inherit the environment.
- Values are strings; the app must parse/validate types.
- Multiline values/certificates require awkward quoting.

**Never assume environment variables are safer than secret files.** For sensitive credentials, protected secret managers/secret volumes with least-privilege read access offer tighter control; choice depends on threat model and whether the app supports reading files.

## 9. JVM System Properties Can Leak via Command Line

Example using non-secret configs:

~~~bash
java \
  -Dshop.http.readTimeoutMillis=3000 \
  -Dshop.mode=production \
  -jar shop-service.jar
~~~

Distinguish:

- **JVM system property** (`-Dkey=value`): read via `System.getProperty(...)`; visible in process arguments and diagnostic commands.
- **Environment variable**: read via `System.getenv(...)`; supplied by the launcher/service manager.
- **Application config file**: app/framework loads it per clear precedence.
- **Tomcat `server.xml` property substitution**: depends on configured property sources and Tomcat version.

Never pass `-Ddb.password=real-secret` or `--db.password=real-secret` on the command line expecting secrecy, as `argv` and command diagnostics expose it. Never print raw credential-bearing command lines into deployment logs.

## 10. Tomcat Property Substitution Does Not Read Every Secret File Automatically

`server.xml` supports Tomcat's property substitution mechanism, yet **do not assume every environment variable, disk file, or Spring Boot key is automatically substituted**.

Verify:

1. Tomcat version and supported `PropertySource`.
2. That the property source is properly registered via startup/config mechanisms.
3. That values resolve **before or while Tomcat parses config**.
4. How unresolved properties behave and whether startup fails fast.
5. Whether secret values get logged in parser error diagnostics.
6. Run `configtest` and observe effective behavior rather than guessing from XML.

With frameworks like Spring Boot, `application.yaml` and `server.xml` are **two distinct configuration systems**. Spring config does not automatically populate attributes of an external standalone Catalina instance.

## 11. Secrets: Lifecycle Must Outlast a Single Deploy

A secret should have:

- **Owner and source of truth:** a secret system managing versions.
- **Authentication/IAM:** runtime identity authorized only for needed secrets.
- **Least privilege:** app reads only required credentials, never lists an entire vault.
- **Rotation:** workflow to issue new values and revoke old ones.
- **Auditing:** tracking who or which service accessed/changed a secret.
- **Transport protection:** secured network/mount access.
- **At-rest protection:** encrypted secret store with controlled access.
- **Failure handling:** fail clearly when a secret is unavailable rather than falling back to hard-coded defaults.
- **Retention/cleanup:** no copies left in logs, core dumps, CI artifacts, or temporary files.

Distinguish **secret updated in the vault** from **secret actively used by the running app**. Rotation usually requires reloading connectors/pools or a rolling restart depending on credential type and app support.

## 12. Secret Files and the Read-Only Principle

In a Linux runtime, you might mount:

~~~text
/run/secrets/shop-db-password
/run/secrets/tls-keystore.p12
~~~

Appropriate permissions depend on service UID/GID and how the volume is provisioned. A secure model:

- The secret directory is not world-listable.
- Files are readable only by the exact process identity or authorized group.
- The process runs **non-root** with no write/delete rights on read-only secret mounts.
- Never `chmod 777` or copy secrets to public `/tmp`.
- Never place secret files inside WARs/JARs or final image layers.
- Never print secret contents during startup validation.
- Backups/incident dumps containing secrets receive special classification and retention.

A secret file does not automatically secure the whole JVM: once read, the value lives in heap, connection pool configs, or memory dumps. Guard diagnostic channels and process access.

## 13. TLS Private Keys, Keystores, and Truststores Belong in Protected Locations

When Tomcat terminates TLS directly, it needs the certificate chain and private key/keystore, plus potentially a truststore for mTLS.

| Asset | Secret? | Location/policy |
|---|---|---|
| Public server certificate | Usually non-secret | Managed config/certificate mount |
| PEM private key | Highly sensitive | Secret provider, read-only, narrow permissions |
| PKCS12 keystore holding key | Sensitive | Secret volume, rotated per certificate lifecycle |
| Keystore password | Sensitive | Separated from keystore when feasible, separate secret source |
| Public CA truststore | Usually non-secret, needs integrity | Versioned config/trust distribution |
| mTLS client private key | Highly sensitive | Secret provider, scoped strictly to client |

Another scenario: if HTTPS terminates at the **ingress/proxy**, the public private key stays at that tier and does not need to enter the Tomcat container. Still, proxy→Tomcat traffic may require TLS/mTLS depending on network trust boundaries; never assume internal HTTP is automatically safe.

Avoid sharing one TLS key/cert across unrelated Pods without justification and a clear rotation plan. Never store PKCS12 passwords in "public config files" just for convenient startup.

## 14. DB Credentials and Connection Pools

When Tomcat uses a JNDI `DataSource`, URL/pool settings can sit in the `Context` Resource while passwords come from an environment-supported secret mechanism. With Spring Boot embedded, the app can read external settings and construct HikariCP/Tomcat pools.

Do not assume an example declaration like:

~~~xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="shop_app"
    maxTotal="30" />
~~~

is a complete production-ready Resource: factory/pool settings, naming setup, and credential injection depend on your Tomcat version. This excerpt merely shows **URL/pool configs need not hold secrets inline**.

When rotating a DB password:

1. Provision the new credential and configure the DB to accept both during the rotation window.
2. Update the secret source.
3. Ensure Tomcat/the app actually reloads the DataSource/connection pool or performs a rolling restart.
4. Monitor existing pooled connections and authentication errors.
5. Revoke the old credential after confirming every node switched over.
6. Never enlarge the JDBC pool to "fix" authentication failures.

**Updating a secret file does not automatically change passwords on open connections.** Understand runtime caching and how the pool creates new connections.

## 15. Configuration Reload Does Not Mean Secret Rotation Completed

Systems use varied update mechanisms:

| Mechanism | When source changes | Applied immediately at runtime? |
|---|---|---|
| Process-start env vars | Deployment updates env spec | Running process usually unchanged; requires rollout/restart |
| Mounted config files | File contents may update | App must re-read/reload; not guaranteed automatically |
| Spring Boot config | Source updates | Depends on integrated reload mechanics; not by default |
| Tomcat `server.xml` | File updates | Most components require restart/reconfigure per lifecycle |
| TLS certificate/keystore | Secret mount updates | Connector reloads/restarts per supported version/API |
| DB password | Secret updates | Pool must use new credential for new connections |
| Dynamic config service | Provider pushes updates | Needs validation, rollback, consistency, and failure policy |

For every config/secret type, document **the exact reload mechanism, effective timing, observability, and rollback**. When uncertain, perform a **rolling restart with readiness/drain** rather than assuming safe automatic hot reload.

## 16. Durable Data Must Not Live in the Container Writable Layer

Container images and writable layers are short-lived: when a container is replaced or a Pod moves nodes, local data disappears.

Never store business data in:

- `/usr/local/tomcat/webapps/shop/uploads` in a Pod without a durable mount.
- `/tmp` or `$CATALINA_BASE/temp` as the sole store.
- Files edited inside an expanded WAR.
- Post-build container image layers as an upload target.
- Local node disks without backup/recovery if business data must survive node failures.

Alternatives:

| Data | Recommended location |
|---|---|
| Accounts/orders/payments | Transactional database matching consistency needs |
| Uploaded documents/images | Object storage or properly engineered PV |
| Long-lived downloadable job results | Durable object store + database metadata |
| Failover-capable HttpSession | External session store/replication per requirement |
| Regenerable caches | In-memory or bounded ephemeral cache |
| JSP compiled output | `work`/temporary writable volume |
| Temporary multipart files | Ephemeral volume with quota and cleanup |
| Long-term audit logs | Central log pipeline/storage with retention and integrity |
| Thread/heap/JFR dumps | Secured diagnostic artifact storage, never public |

A "persistent volume" does not automatically solve multi-Pod concurrent writes or backups. Define access modes, ownership, and application write consistency.
## 17. Filesystem Mounts and Data Lifecycles

Not every mount path needs the same durability:

~~~text
Tomcat runtime/container
  /opt/app/ or /usr/local/tomcat     immutable runtime
  /opt/shop/config                   read-only non-secret config
  /run/secrets/shop                   read-only secret material
  /var/tmp/shop                       ephemeral writable workspace
  /var/log/shop (if file-based)       log pipeline / rotation
  /mnt/shop-uploads                   durable store when needed
~~~

For uploads:

1. Request hits the Servlet via the Connector.
2. Multipart parser may spool temporary files into `temp`.
3. Application validates auth, MIME/type, size, and virus scan per policy.
4. Application writes **verified** data to durable staging/storage.
5. Metadata commits to the database, avoiding orphaned records.
6. Temporary files are deleted on completion or failure.

**Never treat renaming a file across two filesystems as an atomic transaction by default.** When temp and persistent volumes reside on different filesystems, use supported copy/move APIs, verify checksums, and handle rollback/cleanup on error.

## 18. Characteristics of Kubernetes Storage Types

| Storage type | Typical lifecycle | Best suited for |
|---|---|---|
| Container writable layer | Tied to container, lost on recreate | Never use for critical state |
| `emptyDir` | Lives for Pod lifetime, lost when Pod is deleted | Regenerable temp/cache |
| PVC/PV | Persists per reclaim policy, decoupled from Pod | Data needing survival across Pod recreation |
| `configMap` projected volume | Non-secret config data | Read-only config files |
| `secret` projected volume | Mounted secret files per policy | Credentials/certificates with tight permissions |
| Object storage/database | Decoupled from Pods and nodes | Business files/transactional state across replicas |
| Node `hostPath` | Tied directly to a specific node | Only with strong justification and strict security bounds |

`emptyDir` **is not persistent storage**: it can survive container restarts inside the same Pod, yet disappears when the Pod is deleted or rescheduled.

A PVC does not provide backups automatically; `ReadWriteOnce` restricts node attachment rather than letting multi-node replicas write concurrently. `ReadWriteMany` allows multi-client mounts, yet the application still needs concurrent write/locking safety.

For clustered Tomcat replicas, object storage or a database is usually cleaner than a shared filesystem for business uploads, depending on latency and transactional needs.

## 19. Temporary Data Still Needs Size Caps

Ephemeral does not mean unmanaged. `/tmp`, `work`, and multipart upload temp can fill disks/ephemeral storage, causing:

- HTTP 500 when temporary file writes fail.
- JSP compilation failures when `work` is full/unwritable.
- Pod eviction from ephemeral-storage pressure.
- Slow node I/O impacting sibling Pods.
- User payload files lingering longer than expected.
- Log rotation falling behind and filling disks.

Best practices:

1. Isolate dedicated temp directories with minimal write permissions.
2. Enforce multipart file/request body size caps.
3. Implement safe lifecycle retention/cleanup.
4. Monitor disk usage, inode counts, and file counts.
5. In Kubernetes, pair `emptyDir.sizeLimit` with ephemeral-storage resource requests/limits.
6. Never wipe `work`/`temp` indiscriminately on a live instance without knowing which files are active.

Handle partial errors when copying large files from temp to durable stores; never assume the app always has unlimited disk.

## 20. Log Files, stdout, and Collection Policies

Standalone Tomcat commonly uses JULI and files under `CATALINA_BASE/logs`, whereas framework-embedded Tomcat usually sends application logs to console. In containers, collecting **stdout/stderr** brings advantages:

- Eliminates dedicated persistent log volumes per Pod.
- Enables aggregation by service/node/pod labels.
- Provides centralized retention and search.
- Prevents log loss merely because an ephemeral filesystem vanished—**provided the collector already ingested and stored them**.

Still, never assume **all Tomcat logs** go to stdout automatically: JULI file handlers, `AccessLogValve`, app logging frameworks, and GC log flags have independent settings.

Suitable policy:

| Log type | Recommendation | Watch out for |
|---|---|---|
| Application logs | Structured stdout/stderr or approved sink | Never log tokens/PII/passwords |
| HTTP access logs | Collector or rotated file | Never log `JSESSIONID` or Authorization |
| Tomcat JULI logs | Verify handlers and actual output | Never let uncollected files fill disk |
| GC logs | Rotated, size-bounded | May contain paths/runtime details |
| Security audit | Durable, access-controlled, tamper-evident | Never store loosely on ephemeral disks |
| Thread/heap/JFR dumps | Secured incident artifact storage | May hold user data/secrets |

If using file logging inside containers, actively tail/ship them and configure rotation. "Having a `logs` directory" does not mean logs are preserved.

## 21. Running Tomcat as a systemd Service: Where Configs Live

On a Linux VM, Tomcat can run under a systemd unit. **Illustrative** example:

~~~ini
[Unit]
Description=Tomcat shop application
After=network.target

[Service]
Type=simple
User=tomcat-shop
Group=tomcat-shop
Environment="CATALINA_HOME=/opt/tomcat/current"
Environment="CATALINA_BASE=/srv/tomcat/shop"
EnvironmentFile=/etc/shop/tomcat-environment
ExecStart=/opt/tomcat/current/bin/catalina.sh run
Restart=on-failure
RestartSec=5
TimeoutStopSec=45
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/srv/tomcat/shop/logs /srv/tomcat/shop/temp /srv/tomcat/shop/work

[Install]
WantedBy=multi-user.target
~~~

**This is not a drop-in production unit.** Provision the service identity, directories, permissions, and paths first, and test startup/stop-signal behavior for your script/version. If `webapps` or the app needs writes, grant permission strictly where required without opening all of HOME/BASE.

`EnvironmentFile` fits **non-secret values** like app mode, host, or port. It does not encrypt credentials, and file/diagnostic exposure applies; avoid placing real passwords in shared environment files.

On systemd versions supporting `LoadCredential=`, secrets can pass as manager-controlled runtime files; the **application/JNDI must know how to read those file paths**, and OS/systemd versions must be verified. Do not assume Tomcat scripts read credential files automatically.

## 22. Directory Layout and Read/Write Permissions on VMs

Reference model:

~~~text
/opt/tomcat/current              root-owned, read-only Tomcat runtime
/srv/tomcat/shop/conf            read-only for tomcat-shop
/srv/tomcat/shop/webapps         deployed artifacts with clear owner
/srv/tomcat/shop/logs            writable, rotated/collected
/srv/tomcat/shop/temp            writable, bounded
/srv/tomcat/shop/work            writable, bounded
/etc/shop/config.properties      non-secret config, version-managed
/run/secrets/shop/*              secret files, least privilege
/mnt/shop-uploads                durable storage if needed
~~~

Never run Tomcat as root merely to write logs/temp. Grant `chown`/ACL access strictly on writable directories, and deploy artifacts via a separate account/CI pipeline. The HTTP runtime process needs **read access to WARs and configs**, not permission to alter binaries or overwrite sensitive config files.

A `server.xml` holding credentials or sensitive paths still requires tight permissions even when read-only to the service user.

## 23. What Should a Docker Image Contain?

A standalone Tomcat image normally includes:

- Supported JDK/JRE and version-locked Apache Tomcat runtime.
- Built/tested application WAR.
- Runtime libraries (no test/CI secrets).
- Reviewed, version-controlled bootstrap/health scripts if used.
- Zero production passwords, private keys, or user uploads.

Illustrative **structural Dockerfile** using an organizational placeholder base:

~~~dockerfile
# Select an internally approved image and pin its digest in the pipeline.
FROM registry.example.test/platform/tomcat:approved

# Immutable artifact; never COPY credentials or uploads.
COPY shop.war /usr/local/tomcat/webapps/shop.war

# Runtime config, secrets, and writable temp paths
# are managed in the deployment/pod spec outside the image.
~~~

Registry/tag names are illustrative, not publicly pullable images. Production should pin base images by reviewed digests and update regularly for CVEs.

Verify the base image's actual `appBase`/`CATALINA_BASE`: not all images use `/usr/local/tomcat`. When running non-root, provision write permissions for `work`, `temp`, `logs`, and required runtime paths **before** locking down a read-only filesystem.

Never inject secrets via `ARG PASSWORD=...` or `RUN echo token...` in a Dockerfile: build history, layers, caches, and logs retain values even if deleted in a subsequent layer.

## 24. Docker Compose Lab: Separating Config, Secrets, and Data

Example strictly for **authorized local/staging labs**, not a production standard:

~~~yaml
services:
  tomcat:
    image: registry.example.test/platform/shop-tomcat:approved
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      SHOP_CONFIG_FILE: /opt/shop/config/application.properties
      SHOP_DB_PASSWORD_FILE: /run/secrets/shop_db_password
    volumes:
      - ./config/application.properties:/opt/shop/config/application.properties:ro
      - shop-temp:/var/tmp/shop-work
    secrets:
      - shop_db_password

secrets:
  shop_db_password:
    file: ./local-secrets/db-password.txt

volumes:
  shop-temp:
~~~

Essential points:

- `SHOP_DB_PASSWORD_FILE` is a **file path**; Tomcat or the app **must implement file reading**. Setting that env var does not automatically feed a password into a JDBC pool.
- `./local-secrets/db-password.txt` is a **local lab** secret file that must be excluded from Git, public backups, and CI logs. Never treat it as a production secret manager.
- Compose secrets mount as files; **they lack automatic encryption/ACL guarantees of an external secrets manager**.
- Docker-managed `shop-temp` has a different lifecycle than Kubernetes `emptyDir`; use it strictly for temporary data in this example even though it can persist across container recreations.
- Bind-mounted configs require the source file to exist with valid permissions and the app designed to load external configs.
- Bind HTTP ports to loopback only in labs to avoid public exposure.

In production, replace the secret source with an approved provider and define rotation/restart workflows.

## 25. Kubernetes ConfigMap: Storing Non-Secret Configuration

Example ConfigMap for the shop app:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-config
data:
  application.properties: |
    shop.mode=production
    shop.read-timeout-ms=3000
    shop.upload-temp-dir=/var/tmp/shop-work
~~~

Non-secret keys can be:

- Injected as environment variables (with valid key names) into Pods.
- Projected as files in a read-only volume.
- Read by the application from a known path.

**Kubernetes does not automatically wire ConfigMap files into Spring, Tomcat `server.xml`, or JDBC pools.** Configure code/frameworks/entrypoints explicitly to load contents and precedence.

Never put passwords/tokens in a ConfigMap, as anyone authorized to read ConfigMaps sees plaintext. Even when mounted read-only, contents lack secret-manager encryption merely by living in Kubernetes.

## 26. Kubernetes Secrets: Provisioned Outside Source Code

A Secret object can be referenced by Pods via volumes or env vars, yet **Kubernetes Secrets are not guaranteed secure cryptographic vaults by default**:

- `data` uses base64 encoding, **not encryption**.
- Data stored in etcd requires encryption-at-rest and strict Kubernetes RBAC.
- Kubernetes audit/logging, workload identities, and secret-read permissions need review.
- Granting namespace-wide `list`/`watch` on Secrets is highly sensitive.
- Secret manifests with plaintext `stringData` must never be committed to Git or shared broadly.

The example below **does not embed fake Secret values**, assuming the platform team pre-provisioned a valid Secret named `shop-db-credentials` containing key `password`.

When syncing Secrets from external providers, verify sync mechanics, propagation latency, mount permissions, auditing, and outage behavior. Never expect rotation to take effect if the application does not reload.

## 27. Kubernetes Deployment: Mounting the Three Data Types Properly

This YAML illustrates **only the config/secret/temp mounts** for a workload; real deployments must add vetted images, readiness, storage, and networking:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop
  template:
    metadata:
      labels:
        app: shop
    spec:
      containers:
        - name: tomcat
          image: registry.example.test/platform/shop-tomcat:approved
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SHOP_CONFIG_FILE
              value: /opt/shop/config/application.properties
            - name: SHOP_DB_PASSWORD_FILE
              value: /run/secrets/shop/password
          volumeMounts:
            - name: config
              mountPath: /opt/shop/config
              readOnly: true
            - name: db-secret
              mountPath: /run/secrets/shop
              readOnly: true
            - name: temp
              mountPath: /var/tmp/shop-work
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
      volumes:
        - name: config
          configMap:
            name: shop-config
        - name: db-secret
          secret:
            secretName: shop-db-credentials
            items:
              - key: password
                path: password
        - name: temp
          emptyDir:
            sizeLimit: "512Mi"
~~~

Resource figures are examples only. **This Deployment is incomplete for production**: it omits startup/readiness/liveness probes, `securityContext`, ephemeral-storage requests/limits, Secret provisioning, network policies, Ingress, PDB, HPA, and Tomcat `logs`/`work`/base permissions.

Specifically:

- `SHOP_CONFIG_FILE` and `SHOP_DB_PASSWORD_FILE` are **application-defined contracts**; Tomcat/Java do not interpret them automatically.
- ConfigMaps/Secrets do not reconfigure an external Tomcat Connector unless bootstrap/container logic loads them.
- If Tomcat needs writes to `work`/`temp`/`logs`, mount dedicated writable paths matching the image layout.
- Read-only config/secret mounts still fail if the process user lacks read permission.
- `emptyDir` is temporary; never use it for business uploads needing survival across Pod recreation.

## 28. Mounting `server.xml`: Protect Default Configurations

Many teams mount a custom `server.xml` from a ConfigMap to tweak HTTP ports or thread limits. Proceed cautiously:

- `server.xml` defines the **entire Catalina Server/Service/Engine/Host/Connector**, not a small properties snippet.
- Mounting an **entire `conf/` directory** from a single-file ConfigMap shadows default files like `web.xml`, `context.xml`, and `catalina.properties`.
- Mounting single files via `subPath` avoids shadowing, yet **does not receive automatic projected ConfigMap updates**.
- For changes requiring Tomcat restarts, updating the file on disk does not reload Connectors.
- Keep secrets/certificate paths in separate secret volumes, never plaintext inside ConfigMaps.
- Align Tomcat base dir, owner/group, file permissions, and startup parsing.

A controlled design builds complete BASE configs via the image or an init/bootstrap step from **versioned sources**, mounts config files cleanly at Tomcat's real paths, verifies existence/permissions, and starts. Apply configuration changes via **rolling deployments with readiness** rather than relying on live file mutation.

## 29. ConfigMap/Secret Updates Are Not Application Hot Reloads

Kubernetes exposes configuration in different ways:

| Source | When Secret/ConfigMap updates | Applied immediately by JVM/Tomcat? |
|---|---|---|
| Container env from ConfigMap/Secret | Current Pod env usually stays unchanged | Normally requires new Pod |
| Projected ConfigMap/Secret volume | Kubelet updates with latency, barring exceptions like `subPath` | Only if the app re-reads/reloads |
| Volume with `subPath` | Does not receive automatic projected updates | Normally requires rollout/remount |
| External CSI/provider volume | Depends on driver/provider and rotation support | Depends on app reload and driver |
| Pre-packaged WAR config | Unchanged when ConfigMap changes | Must swap artifact/launcher or read external config |

To rotate a DB password, updating the Kubernetes Secret **does not make HikariCP/DBCP2 re-read the password**. To rotate a TLS keystore, the Tomcat Connector must reload certificates via a version-supported API or rolling restart.

The safe practice uses config/secret checksums or versions to trigger controlled rolling updates (when supported by the pipeline), gated by readiness probes, while watching auth/TLS errors and keeping rollback ready. Never mark "rotation complete" solely because the Kubernetes Secret object updated.

## 30. Non-Root Execution and Read-Only Root Filesystems

A Pod can configure:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
~~~

This is a **container-level `securityContext`** snippet—place it inside the Pod spec properly, not as a standalone manifest.

Benefit: limits process write and escalation abilities. Yet switching a default Tomcat distribution straight to `readOnlyRootFilesystem` without preparing mounts causes errors:

- `work` cannot write compiled JSP files.
- `temp` cannot write multipart uploads.
- File logs fail if JULI/access logs still target files.
- Runtime attempts to write inside a read-only BASE.
- Secret files are unreadable by UID 10001.
- WAR auto-deploy/unpack tries writing into a read-only `appBase`.

Proper fix: build the image with read-only paths and **minimal writable areas**, attach `emptyDir` or suitable volumes, and align permissions with UID/GID. Never revert to root or `chmod 777` to hide permission bugs.
## 31. UID/GID and Volume Access Permissions

Non-root works only when **process identity** and **file ownership/mode** match. Verify:

- Do `runAsUser`/`runAsGroup` match the image user and application directories?
- Can the process traverse parent directories (execute bit) to reach secret files?
- Do secret projections and volume drivers support ownership/`fsGroup` as expected?
- Are ConfigMaps/Secrets mounted read-only without the app attempting writes?
- Do `work`, `temp`, and file logging have separate writable spaces with quotas?
- Does the image tolerate dynamic runtime UIDs if used?
- Are privileged containers, `hostPath`, and overly broad `chmod` avoided?

Even with tight read modes on a file, missing traverse bits on a parent directory cause Permission denied. Fix permissions deliberately rather than making secrets world-readable.

## 32. Upload Data: PV or Object Storage?

Business uploads must pass authentication, size limits, content/MIME validation, and durable storage.

**Object storage** fits multi-replica services needing upload/download via APIs or signed URLs. Configure bucket IAM, encryption, versioning/retention, checksums, and backups.

**Persistent volumes** fit legacy apps requiring a POSIX filesystem, provided you evaluate:

- `ReadWriteOnce`/`ReadWriteMany` access modes and multi-node scheduling.
- Concurrent writes, file locking, atomic updates, and path traversal defenses.
- Capacity, permissions, backups/snapshots, and restore drills.
- Consistency between stored files and DB metadata.
- Storage failure domains and reclaim policies.

Returning `201 Created` when a file only sits in `emptyDir` breaks business contracts if users expect the file to survive Pod deletion.

## 33. Session State Needs a Dedicated Decision

`HttpSession` usually resides on one JVM's heap. Scaling Tomcat replicas does not make session state durable.

| Approach | Where state lives | What to test |
|---|---|---|
| Local session + sticky LB | One node's heap | Pod death, LB failover |
| Tomcat Tribes replication | Replicated across nodes | Serializable objects, membership, split-brain |
| External session store | DB/Redis via integration | TTL, revoke/logout, failover |
| Stateless design | Token/identity + business DB | Token rotation/revocation, security |

**Never treat session replication as a database transaction.** Orders and payments belong in durable business stores with explicit concurrency and idempotency semantics.

## 34. Startup Validation: Fail Clearly Without Leaking Secrets

At Tomcat/app startup, validate:

1. Mandatory config files exist and are readable.
2. Secret paths are valid and contents match expected format contracts.
3. Connectors, ports, and thread/pool limits parse cleanly.
4. `temp`/`work` are writable with sufficient ephemeral storage.
5. DB and critical dependencies have bounded timeouts/retries.
6. On permanent config errors, fail fast to block rollout; on transient dependency outages, reflect status via readiness.
7. Error logs report **only key/path names and reasons**, never raw secret values.
8. Smoke tests confirm actual runtime configs without exposing credentials.

Good message examples:

~~~text
ERROR: SHOP_DB_PASSWORD_FILE is missing or unreadable
ERROR: shop.read-timeout-ms must be a positive integer
ERROR: Catalina work directory is not writable
~~~

Messages to avoid:

~~~text
ERROR: DB password was SuperSecret...
DEBUG: Dumping all environment variables
~~~

## 35. Reading Secret Files in Spring Boot

A `_FILE`-suffixed environment variable is an **application- or entrypoint-defined contract**, not a built-in feature of Tomcat or all JDBC libraries.

Spring Boot + HikariCP example, assuming matching dependencies/framework versions:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import javax.sql.DataSource;
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ShopDataSourceConfiguration {

    @Bean
    DataSource dataSource(Environment env) throws Exception {
        String file = System.getenv("SHOP_DB_PASSWORD_FILE");
        if (file == null || file.isBlank()) {
            throw new IllegalStateException(
                "Missing SHOP_DB_PASSWORD_FILE");
        }

        String password = Files.readString(
            Path.of(file), StandardCharsets.UTF_8);

        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(
            env.getRequiredProperty("spring.datasource.url"));
        cfg.setUsername(
            env.getRequiredProperty("spring.datasource.username"));
        cfg.setPassword(password);
        cfg.setMaximumPoolSize(20);

        return new HikariDataSource(cfg);
    }
}
~~~

This is an **illustrative snippet**, not a complete production configuration. Add JDBC/TLS parameters, limits/timeouts, graceful shutdown, auditing, and explicit handling of trailing newlines in secret files. **Never blindly `trim()` secrets** because valid passwords can contain spaces; align file formatting with your secret provisioner.

This code reads the password **only when creating the bean**. After Kubernetes updates the secret file, HikariCP does not swap credentials on its own; use supported reload mechanisms or rolling restarts. If using a container-managed Tomcat JNDI DataSource, inject credentials at the **Resource/container layer** instead of creating a duplicate pool.

## 36. Startup, Readiness, and Liveness for WARs on Tomcat

If a WAR deploys at `/shop`, probes must target the **exact Context path**, not Tomcat's root page.

~~~yaml
startupProbe:
  httpGet:
    path: /shop/health/startup
    port: http
  periodSeconds: 5
  failureThreshold: 24

readinessProbe:
  httpGet:
    path: /shop/health/ready
    port: http
  periodSeconds: 5
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /shop/health/live
    port: http
  periodSeconds: 10
  failureThreshold: 3
~~~

This is only a container probe fragment; the app must implement and protect these endpoints properly, and `http` must match the named container port.

- **Startup** allows time for Catalina to initialize and deploy the WAR.
- **Readiness** gates new traffic until configs/secrets/dependencies suffice.
- **Liveness** checks whether the process can still progress—avoid tying it directly to external database outages that would trigger restart storms.

HTTP 200 on `/` does not prove `/shop` works, and readiness 503 does not mean the JVM needs restarting.

## 37. Rolling Updates When Configs or Secrets Change

~~~mermaid
sequenceDiagram
    participant Owner as Config/Secret owner
    participant CD as Deployment pipeline
    participant K as Kubernetes
    participant Old as Old Tomcat Pods
    participant New as New Tomcat Pods

    Owner->>CD: Approve new config/secret version
    CD->>K: Update source and workload revision
    K->>New: Create Pods with new revision
    New->>New: Validate, start and pass readiness
    K->>Old: Drain/terminate per policy
    K->>New: Ramp up traffic
    CD->>CD: Monitor 5xx, latency, auth, logs
    CD->>Owner: Complete or rollback
~~~

For safety:

1. Version configs with change IDs and reviews.
2. Provision new secrets before launching the new workload revision.
3. Validate file paths, permissions, and schemas at startup.
4. Wait for new Pods to pass readiness before withdrawing old Pods.
5. Ensure DB/HTTP upstreams have capacity for rollout surge.
6. Keep old and new credentials overlapping during transition when the provider allows.
7. Never let rollback depend on an already-revoked old credential.
8. Declare completion only when **live runtimes use the new version**, not merely when the Secret object updated.

Kubernetes **does not automatically restart Pods** when a ConfigMap/Secret changes. Trigger controlled rollouts via workload revisions when needed.

## 38. Runbook: Rotating a Database Password

**Goal:** change the secret without rebuilding the WAR/image and minimize downtime.

1. Inventory DataSource ownership: Tomcat JNDI Resource or app-managed pool?
2. Create the new credential and establish an overlap/grace window per DB policy.
3. Provision the new version in the secret store.
4. Verify workload IAM and secret mount permissions.
5. Canary one new node/Pod and verify connection creation.
6. Monitor JDBC authentication errors, pool borrows, HTTP 5xx, and p95/p99.
7. Roll out gradually without flooding the DB with a connection storm.
8. Confirm no node still opens new connections using the old credential.
9. Revoke the old credential once evidence confirms zero usage.
10. Confirm backup/rollback plans do not reference the revoked secret.
11. Record an audit trail **containing no real passwords**.

Updating a Secret volume does not make Tomcat DBCP2/HikariCP switch credentials on existing pooled connections. If the DB prohibits credential overlap, schedule a maintenance window or approved cutover plan.

## 39. Runbook: Rotating a TLS Certificate

1. Confirm whether TLS terminates at the ingress/proxy or Tomcat Connector.
2. Check domain/SANs, chain, expiry, key type, and mTLS requirements.
3. Obtain/issue the certificate and private key via an approved secret provider.
4. Mount the certificate/PKCS12 read-only with restricted key/password permissions.
5. Use a reload mechanism genuinely supported by your Tomcat/ingress version, or perform a rolling restart.
6. Canary-test HTTPS hostname/SNI/chain and TLS handshakes.
7. Monitor 4xx/5xx, TLS errors, and backend health.
8. Roll out across nodes and verify the new certificate is served everywhere.
9. Revoke/delete old keys per policy, including backups and temp copies.

When TLS terminates at the proxy, Tomcat may not need restarting. When TLS terminates at Tomcat, replacing the keystore file on disk **does not prove** the Connector loaded the new certificate; verify via live TLS handshakes.

## 40. Backup/Restore Must Track Business Data

| Asset | Recovery management |
|---|---|
| Tomcat binary/WAR/image | Retain artifacts/checksums and rebuild/redeploy policy |
| Non-secret configs | Version control, history/approvals |
| Secrets | Encrypted, access-controlled secret provider backup/recovery |
| Database | Backups/PITR and restore drills per RPO/RTO |
| Uploads/object storage | Backups/versioning aligned with metadata consistency |
| PVCs with business data | Snapshots/backups aligned with storage/app consistency |
| `temp`/`work`/cache | Usually regenerable, no backup needed |
| Access/audit logs | Retention/integrity per compliance |
| Heap/JFR dumps | Short retention, tightly protected as they may contain PII/secrets |

Backing up a container image **is not backing up your database or uploads**. Taking snapshots is not enough either; run restore drills in isolated environments, measure RPO/RTO, and confirm restored data serves cleanly.

## 41. When Files Changed Yet Runtime Keeps Old Configs

Common causes:

- Runtime `CATALINA_BASE` differs from the path you edited.
- ConfigMap mounted to a path Tomcat/the app does not read.
- Spring Environment overrides the file via higher-priority env vars/profiles.
- `server.xml` mounted or modified after Tomcat already parsed it; restart/reload never ran.
- Secret mounted with `subPath`, missing projected updates.
- DB pool caches the old password in memory.
- App still runs an older image/WAR version despite updated deployment specs.
- Some Pods remain on an older revision due to an incomplete rollout.
- Secret file is unreadable by the process UID/GID.
- ConfigMap mount shadowed default Tomcat `conf` files.
- Logs go to files under `logs` while the collector reads only stdout.

Verify **effective config paths, Pod image/revision, mounts, process identity, startup logs, and SLIs**. Never dump full environments/system properties or print secrets in a terminal to troubleshoot.

## 42. Troubleshooting by Symptom

| Symptom | Hypothesis | Checks |
|---|---|---|
| Pod `CrashLoopBackOff` | Bad config, missing secret, permissions, OOM | Exit reason, redacted logs, startup validation |
| Tomcat `Permission denied` | Read-only root FS or wrong UID | `work`/`temp`/`logs` volumes and ownership |
| Multipart upload 500 | Temp full or durable store down | Quotas, disk/inodes, storage health |
| Uploads lost after redeploy | Wrote to container layer/`emptyDir` | Durable store and backups |
| DB auth fails after rotation | Pool/Pod holds old credential | Secret version and rolling restart |
| Connection storm on rollout | Excessive simultaneous pool inits | Surge budget, backoff, DB max connections |
| TLS still serves old cert | Connector/ingress never reloaded | Handshake probes across every node |
| One Pod keeps old config | Revision/`subPath`/update lag | Pod age, mounts, rollout status |
| App misses ConfigMap | Wrong path or app doesn't load file | Source precedence, entrypoint |
| Tomcat restart storm on DB outage | Overly strict liveness dependency | Separate readiness from liveness |
| High RSS despite low heap | Native/direct memory/thread stacks | JVM metrics, NMT, cgroups |
| Access logs missing | JULI/Valve writes files outside collector | Handlers, shipper/rotation |
| Secret exposed in image history | Build `ARG`/layer contained secret | Rotate/revoke, audit, rebuild |
| Unreadable secret | Wrong UID/GID/file mode/driver | Mount permissions and process identity |
| Two Pods overwrite each other's files | Shared PV lacks concurrency control | Locking/DB/object-store approach |
| JNDI Resource ineffective | Container vs. embedded ownership mismatch | Resource config/lookup and pool |
| Unusable restore | Inconsistent snapshot, untested | Restore drill and data integrity |

Never work around issues by disabling TLS, disabling RBAC, or enabling privileged/root before establishing root cause.

## 43. Staging Practice Exercise

**Environment:** staging Tomcat with dummy data/credentials and no unneeded public Internet access.

### A. Classify and Externalize

1. Inventory artifacts, non-secret configs, secrets, durable files, temp, logs, and sessions.
2. Remove non-secret configs from the WAR/image.
3. Mount the ConfigMap/config file at the exact path the app reads.
4. Provision the secret file from an approved source.
5. Provision writable `temp`/`work` and a durable upload store.
6. Verify startup/readiness and confirm logs print zero secret values.

### B. Test Data Lifecycle

1. Upload a dummy file and verify metadata plus the durable object.
2. Restart/recreate the Pod.
3. Verify the file can still be downloaded under proper authorization.
4. Create cache/temp files and confirm losing them does not break business logic.
5. Verify logs are ingested and retained by the collector.

### C. Test Rotation

1. Rotate the lab DB credential with overlap if supported.
2. Perform a canary rollout and verify connections use the new password without printing it.
3. Revoke the old credential and confirm no node keeps using it.
4. Practice rolling back the image/config per plan.
5. Rotate a lab certificate and verify handshakes post-reload.

### D. Safe Failure Injection

1. Omit a mandatory config → clean startup failure.
2. Make a secret unreadable → error message leaks no contents.
3. Make the temp mount unwritable → reproduce and fix permissions properly.
4. Take the lab DB offline → readiness turns NOT_READY without a restart storm.
5. Update a ConfigMap when the app lacks hot reload → observe restart requirement.
6. Restore an object/record from a sandbox backup.

Record a table: **asset → source → runtime path → permissions → persistence → reload/rotation → backup → owner → evidence**. Never run these fault tests in production.

## 44. Production Checklist

- [ ] WAR/JAR and Tomcat binaries are versioned, images reproducible, containing zero secrets.
- [ ] Distinguished `CATALINA_HOME` and `CATALINA_BASE` and know exact runtime paths.
- [ ] Separated non-secret configs, secrets, durable data, temp, logs, and diagnostics.
- [ ] No hard-coded credentials in source, images, artifacts, or command-line flags.
- [ ] Environment variables align with threat model, never treated as a secret vault.
- [ ] Secret provider enforces IAM/RBAC, auditing, rotation, and controlled recovery.
- [ ] Secret volumes are read-only with exact UID/GID/mode, no broad `chmod`.
- [ ] Rotation covers actual reloading/restarting of Tomcat/DB pools/Connectors.
- [ ] No assumption that Spring config configures external Tomcat `server.xml`.
- [ ] TLS private keys live strictly at the actual TLS termination tier.
- [ ] No duplicate JDBC connection pools exceeding global DB budgets.
- [ ] Uploads/job results reside durably in DB/object storage/PVs with tested backup/restore drills.
- [ ] Container writable layers/`emptyDir` never act as business data stores.
- [ ] Multipart caps, temp quotas, disk/inode monitoring, and cleanup enforced.
- [ ] Logs have collectors or file rotation/shippers; heap/JFR dumps secured.
- [ ] Non-root process and read-only filesystem paired with scoped writable mounts.
- [ ] ConfigMap/Secret mounts do not shadow default Tomcat `conf` files.
- [ ] `subPath` limits and volume update delays are understood when ConfigMaps/Secrets change.
- [ ] Startup/readiness/liveness probes use accurate Context paths and dependency semantics.
- [ ] Rollouts track config versions, change approvals, canary checks, rollbacks, and smoke tests.
- [ ] Backup/restore plans, RPO/RTO, and session strategies match replica scaling.
- [ ] Runbooks exist for auth failures, permissions, missing files, and stale configs.
- [ ] Every asset has a clear owner, source of truth, access policy, and retention.

**Conclusion:** When running Apache Tomcat as a service or container, **never bundle all configs, secrets, and data inside the WAR or image**. Artifacts belong immutable and versioned; general configs vary by environment; secrets require trusted sources, strict permissions, and rotation; business data belongs in durable stores; logs and temp require collectors, quotas, and cleanup. Combining `CATALINA_HOME`/`CATALINA_BASE`, systemd, Docker/Kubernetes mounts, non-root permissions, startup validation, clean rollouts, and restore drills keeps Tomcat upgradeable, secure, and recoverable in production.
