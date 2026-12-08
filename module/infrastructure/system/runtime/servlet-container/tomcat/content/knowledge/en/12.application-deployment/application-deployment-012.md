# Immutable Deployment Instead of Editing Running Applications Directly

Immutable deployment is a release approach in which every deployment uses an artifact that has been built, tested, and explicitly identified. Once the artifact enters an environment, its contents are never modified directly on the server. Whenever source code or application resources must change, the development team produces a new artifact and deploys the new version through a controlled workflow.

With Apache Tomcat, the artifact is typically a WAR file. Tomcat may unpack a WAR into an application directory, yet that unpacked directory still belongs to a specific release and should be treated as read-only content. Environment-specific configurations, secrets, logs, temporary files, and user data must be managed in separate locations. This practice makes it possible to know exactly which build an instance is running, redeploy the exact same content, and roll back to a verified artifact.

## 1. Why avoid editing running applications directly?

### 1.1. Common manual edits

When operating Tomcat, administrators sometimes log onto a server and:

- Edit `.class`, JSP, HTML, JavaScript, or CSS files inside the unpacked WAR directory.
- Replace a configuration file inside `WEB-INF/classes`.
- Copy a handful of files over `webapps/orders` to hotfix a bug.
- Edit files inside the WAR using archive tools directly in production.
- Swap JAR libraries in `WEB-INF/lib` without rebuilding the application.
- Modify application contents on only one of several load-balanced instances.

These actions may patch an immediate incident, yet cause actual server state to diverge from the tested artifact. With two instances, one may hold new files while the other still holds old ones. A subsequent redeploy or restart can overwrite manual edits and bring the bug back.

### 1.2. Risks of in-place editing

| Risk | Operational consequence |
|---|---|
| Unclear which files changed | Hard to reproduce bugs and verify actual running version |
| Inconsistent instances | Users get different results depending on which instance serves them |
| WAR and unpacked directory diverge | Next deploy may revert to old content or behave unpredictably |
| No reproducible artifact | Cannot rebuild the exact environment if a host fails or scales out |
| Incomplete rollback | Restores only some files, missing related libraries or configs |
| Untested changes | Syntax, compatibility, security, or performance bugs hit production directly |
| Secrets embedded in app | Credentials get packaged, backed up, or shared alongside the artifact |
| No history or ownership | Hard to audit who changed what, when, and why |

### 1.3. What does immutable deployment solve?

An immutable release exhibits these characteristics:

1. The artifact is produced from an identified commit/build.
2. The artifact is tested prior to release.
3. The artifact is stored in a repository under a unique version or digest.
4. The exact same artifact is promoted through staging and production without rebuilding with different contents.
5. Runtime never modifies packaged source code, libraries, or resources.
6. Environment configurations and secrets are supplied separately at runtime.
7. Each instance reports the version/digest it runs and can revert to a previous artifact.

"Immutable" does not mean the application can never be upgraded. Each upgrade produces a new artifact; previous releases are retained for traceability or rollback per policy.

## 2. Immutable artifacts in the Tomcat model

### 2.1. WAR as the unit of release

A WAR is an archive holding a Java web application, typically structured as:

```text
orders.war
├── META-INF/
│   └── context.xml             # If the app packages a Context descriptor
├── WEB-INF/
│   ├── classes/                # Application classes and resources
│   ├── lib/                    # Dependency JARs
│   └── web.xml                 # Deployment descriptor if present
├── index.jsp
└── static/
```

The WAR must be built from identified source and dependencies. Never alter WAR contents after CI produces the artifact. If a JSP, class, library, or static asset needs updating, build a new WAR.

### 2.2. The unpacked directory is not a place for production edits

When a Host has `unpackWARs="true"`, Tomcat may unpack the WAR into an application directory inside `appBase`, e.g.:

```text
$CATALINA_BASE/
└── webapps/
    ├── orders.war
    └── orders/
        ├── WEB-INF/
        ├── META-INF/
        └── static/
```

The `orders/` directory holds deployed content unpacked from the WAR. Even if the filesystem permits writes, do not edit contents there as a release mechanism. Editing directly causes directory contents to drift from the WAR, obscuring which file Tomcat is serving and whether changes survive redeploy.

If you want to avoid unpacking WARs, configure `unpackWARs="false"` per application requirements and Tomcat version. This decision impacts resource access, JSP compilation, and performance; test first. Whether unpacked or served directly from the WAR, the principle holds: released artifacts are never edited at runtime.

### 2.3. Distinguishing `CATALINA_HOME`, `CATALINA_BASE`, and `appBase`

Tomcat supports separating installation distribution from per-instance configuration and data:

| Component | Role |
|---|---|
| `CATALINA_HOME` | Directory holding Tomcat binaries, scripts, and installation libraries |
| `CATALINA_BASE` | Directory holding configuration, logs, temp, work, and applications of one instance |
| `Host appBase` | Directory the Host scans for deployed WARs and applications, usually `webapps` |
| `docBase` | Location of application content served by a Context; can be a WAR or directory |

Example instance:

```text
/opt/apache-tomcat-11/             # CATALINA_HOME
└── bin/

/srv/tomcat-orders/                # CATALINA_BASE
├── conf/
│   ├── server.xml
│   └── Catalina/localhost/
├── logs/
├── temp/
├── work/
└── webapps/                       # Host appBase
    └── orders.war
```

Multiple instances can share one `CATALINA_HOME` when configured and operated properly, yet each instance needs its own `CATALINA_BASE`, ports, logs, and release workflow. Never share a single writable `webapps` directory across multiple instances without explicitly designing ownership and synchronization.

### 2.4. What content is allowed to change at runtime?

An immutable application still requires mutable data during execution. Separate content types:

| Content | Suitable management location | Should it be in the WAR? |
|---|---|---|
| Classes, JARs, JSPs, static assets | WAR/artifact repository | Yes |
| Non-secret environment configuration | External Context descriptor, environment, system properties, or config store | Design-dependent; usually do not bake env-specific values into WAR |
| Passwords, tokens, private keys | Secret manager or runtime secret injection | No |
| Logs | `CATALINA_BASE/logs`, logging backend, or log collection platform | No |
| Uploads, generated reports, user data | Database, object storage, or dedicated data volume | No |
| Temporary files and compiled JSP output | `CATALINA_BASE/temp` and `CATALINA_BASE/work` | No |
| Runtime sessions | Session manager, shared store, or persistence/replication | Do not package in WAR |

Never let the application write uploads, logs, or business data into the unpacked WAR directory. Replacing the artifact can delete those files or leave them behind across builds.

## 3. Building reproducible artifacts

### 3.1. Build once, promote across environments

Pipelines should build an artifact once from an identified source commit, then promote that exact file across environments:

```mermaid
flowchart LR
    A[Source commit] --> B[Build WAR]
    B --> C[Unit / integration tests]
    C --> D[Security and quality checks]
    D --> E[Publish immutable artifact]
    E --> F[Deploy staging]
    F --> G[Acceptance / smoke tests]
    G --> H[Promote same artifact]
    H --> I[Deploy production]
    I --> J[Verify health and version]
```

Never rebuild a separate WAR for production merely to swap URLs or passwords. If build outputs differ between staging and production, test results cannot be trusted across promotion. Supply endpoints and secrets at runtime.

### 3.2. Identifying artifacts

Each artifact needs a unique identifier that is never reused for different contents. Use:

- Release version, e.g., `orders-2.8.4.war`.
- Commit SHA or build number in metadata.
- SHA-256 checksum of the WAR file.
- Build provenance, SBOM, and artifact signatures if supported by the pipeline.

Example computing SHA-256:

```bash
sha256sum orders-2.8.4.war
```

On Windows PowerShell:

```powershell
Get-FileHash .\orders-2.8.4.war -Algorithm SHA256
```

Checksums verify the received file matches published bytes. Checksums do not replace signatures or repository access controls; anyone able to alter both the WAR and its checksum can forge both.

### 3.3. Never overwrite the same version

Artifact repositories should treat release versions as immutable. Never upload new contents to the same `orders:2.8.4` coordinates or filename `orders-2.8.4.war` after publishing. For bugfixes, create `2.8.5` or a new version per release rules.

This rule ensures:

- Deployment records always point to the exact running contents.
- Rollbacks can reliably re-fetch older artifacts.
- Environments never accidentally receive different bytes under the same version name.
- Incident investigations and audits have consistent evidence.

### 3.4. Locking dependencies and the build environment

To reproduce artifacts, control:

- JDK and build tool versions.
- Direct and transitive dependencies.
- Build plugins, compiler options, and profiles.
- Lockfiles/BOMs or appropriate dependency management.
- Build input variables and source commit.
- Base images if building inside containers.

Never use floating dependency versions such as `LATEST`, wildcards, or uncontrolled snapshots in production builds. If dependencies shift without source changes, the WAR can change even from the same commit.

## 4. Decoupling runtime configuration from the artifact

### 4.1. One WAR for multiple environments

Suppose the `orders` app runs in development, staging, and production. The WAR should keep identical content; database endpoints, log levels, service hostnames, and credentials are supplied per environment.

| Configuration | Development | Staging | Production |
|---|---|---|---|
| Database URL | `jdbc:postgresql://db-dev/orders` | `jdbc:postgresql://db-stg/orders` | `jdbc:postgresql://db-prod/orders` |
| External API | Sandbox | Pre-production | Production endpoint |
| Log level | Bounded DEBUG | INFO | INFO/WARN per policy |
| Secrets | Dedicated dev credentials | Dedicated staging credentials | Dedicated production secrets |
| Upload storage | Local test or dev bucket | Staging bucket | Production bucket |

Never bake production passwords into the WAR. Never copy production secrets to staging just to make test environments look closer to production.

### 4.2. Context descriptor outside the WAR

Tomcat lets you configure a Context via an external descriptor outside the application, typically at:

```text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
```

This descriptor can hold `Resource`, `Environment`, `Valve`, or environment-specific config references. When using external descriptors, never put real secrets into Git; use placeholders and runtime secret providers verified for your Tomcat version.

Illustrative `DataSource` example:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="${ORDERS_DB_URL}"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30" />
</Context>
```

Placeholders require an active property source in the running Tomcat version. Do not assume Tomcat automatically reads every environment variable unless the property replacement source is enabled. Secrets must be injected into the process securely and omitted from version-controlled config files.

### 4.3. Application configuration inside the WAR

If a framework reads `application.properties`, YAML, or XML inside the WAR, its placeholder mechanics may differ from Tomcat's property replacement. Choose one of the framework-supported methods:

- Environment variables read by the framework on startup.
- Non-sensitive system properties.
- External config files mounted outside the artifact.
- Secret manager APIs or platform-provided integrations.

Do not assume `${ORDERS_DB_PASSWORD}` in arbitrary files is substituted by Tomcat like in `server.xml` or Context descriptors. Identify which component parses each file and test configuration loading in the target runtime.

### 4.4. Externalizing writable data

If the application must write uploads or reports, configure paths outside `webapps/orders`:

```properties
orders.upload.directory=/var/lib/orders/uploads
orders.export.directory=/var/lib/orders/exports
```

Example paths must have appropriate permissions for the Tomcat service account. In container environments, use volumes or object storage instead of writing to container filesystems if data must survive image/container replacement.

## 5. Workflow for deploying immutable WARs on Tomcat

### 5.1. Pre-deployment preparation

Before altering production:

1. Identify the instance, `CATALINA_BASE`, Host, `appBase`, Context path, and Tomcat version.
2. Fetch the WAR from the artifact repository by approved version/digest.
3. Verify checksum/signature and build metadata.
4. Confirm runtime configuration and secret references are ready.
5. Confirm database schema compatibility with the new build.
6. Prepare health checks, smoke tests, and rollout halt criteria.
7. Confirm the prior artifact remains available for rollback.

Never build or edit WARs on production servers. Deployment servers should receive only artifacts produced and tested by the pipeline.

### 5.2. Stop-and-redeploy for a single instance

For a simple standalone instance, a workflow may include:

1. Put the app into maintenance/drain if fronted by a reverse proxy.
2. Stop the Context or stop Tomcat per operational procedure.
3. Record the current version/digest and verify writable data resides outside the app directory.
4. Deliver the new WAR to a staging path on the same filesystem.
5. Verify checksum one last time.
6. Deploy the artifact via the chosen mechanism: Tomcat Manager, startup deploy, or organizational automation.
7. Wait for the Context to start and run health/smoke tests.
8. Reopen traffic only after the application meets readiness criteria.

When stopping all of Tomcat, use the service manager or proper scripts. When stopping only a Context, ensure in-flight requests and background tasks follow application lifecycle handling.

### 5.3. Controlled deployment when using `autoDeploy`

Tomcat `Host` has attributes such as `deployOnStartup`, `autoDeploy`, and `unpackWARs`:

- `deployOnStartup` governs deploying apps in `appBase` when the Host starts.
- `autoDeploy` allows the Host to monitor changes and deploy/redeploy apps while Tomcat runs.
- `unpackWARs` governs unpacking WARs into application directories.

When `autoDeploy=true`, copying files into `appBase` can trigger deploy/redeploy via Host rules. Never copy a WAR mid-transfer directly to its final filename watched by Tomcat; doing so can create incomplete archives or trigger deployments prematurely.

One approach is uploading to a staging directory outside `appBase`, verifying checksums, and moving the complete file into the deploy location in a controlled final step. If the organization enforces strict release windows, disable `autoDeploy` and use explicit deployment workflows. Consult the Host Configuration Reference and test behavior on your exact Tomcat version before choosing a method.

### 5.4. Avoid overwriting a WAR while the Context is active

Never replace WAR bytes or files inside an application directory while the Context is serving requests. In-place file swaps can produce mixed states: classes loaded from the old build, resources read from the new build, JSPs compiled at different times, or mismatched libraries.

Use controlled deploy/redeploy workflows or spin up new instances. When replacing artifacts, ensure Tomcat receives a complete package and initializes the Context only once contents are ready.

## 6. Release strategies

### 6.1. Stop-and-start

Stop-and-start stops the application/instance, swaps the artifact, and starts again. This is straightforward and suits small systems or scheduled maintenance windows.

Advantages:

- Simple and easy to control.
- Only one version serves at a time.
- Easy to restore the old artifact if the new startup fails.

Limitations:

- Involves downtime.
- In-flight requests must drain or risk interruption.
- In-memory sessions may be lost without persistence/replication.

### 6.2. Rolling deployment

With multiple Tomcat instances behind a load balancer, update instances sequentially:

```mermaid
flowchart TD
    A[Load balancer: Instance A + B + C] --> B[Drain A]
    B --> C[Deploy new artifact to A]
    C --> D[Health check A]
    D --> E[Return A to pool]
    E --> F[Drain B]
    F --> G[Deploy and verify B]
    G --> H[Return B to pool]
    H --> I[Drain C]
    I --> J[Deploy and verify C]
    J --> K[Complete rollout]
```

Each instance rejoins the load balancer only after passing health checks. If an instance fails, halt rollout and evaluate rollback before updating subsequent instances.

Rolling deployment requires:

- Old and new instances can serve concurrently during transition.
- Database schemas remain compatible with both versions during rollout.
- Session or request routing is properly designed.
- Load balancers support draining/readiness.
- Artifacts and configs per instance are managed independently.

### 6.3. Blue-green deployment

Blue-green uses two environment pools:

- **Blue:** the version currently serving live traffic.
- **Green:** the new instance group deployed with the new artifact and tested.

Once Green is ready, switch the route/load balancer to direct traffic to Green. If issues emerge, shift traffic back to Blue within data compatibility bounds.

```mermaid
flowchart LR
    U[Users] --> LB[Load balancer]
    LB -->|Before cutover| B[Blue: version N]
    LB -.->|After cutover| G[Green: version N+1]
    B --> DB[(Shared database)]
    G --> DB
```

Blue-green minimizes downtime and offers rapid traffic rollback. However, it requires resources to run two instance groups simultaneously and requires database schemas, message formats, caches, and sessions to stay compatible during parallel operation.

### 6.4. Canary deployment

Canary deploys the new version to a small traffic share or user cohort first. Monitor error rate, latency, saturation, business metrics, and logs. If metrics stay within thresholds, ramp traffic up gradually; otherwise, halt rollout and revert to the stable build.

Canary requires routing capable of consistent grouping. Do not merely send random individual requests if sessions or user flows need to stay pinned to one version.

### 6.5. Strategy comparison

| Strategy | Disruption | Extra resources needed | Rollback capability | Suitable for |
|---|---|---|---|---|
| Stop-and-start | Possible downtime | Low | Restore old artifact and restart | Single instance, small systems |
| Rolling | Low if enough replicas remain | Moderate | Roll back individual instances or cluster | Multi-instance clusters |
| Blue-green | Low with clean route cutover | High; usually needs two environments | Switch route back to old group | Systems needing fast releases and traffic rollback |
| Canary | Low, ramps by percentage | Moderate to high depending on routing | Stop ramping and shift back to old build | Systems with telemetry and traffic segmentation |

No strategy automatically guarantees zero data loss. You must coordinate sessions, database migrations, message processing, and external state.

## 7. Tomcat version-based parallel deployment

### 7.1. Versioned Context mechanism

Tomcat supports parallel deployment for the same Context path by adding a version suffix to the WAR or directory name in the format:

```text
orders##2026-11-28.war
orders##2026-12-05.war
```

Both artifacts map to context path `/orders` with different versions. Tomcat can keep multiple Context versions coexisting to serve sessions bound to the older version while routing new users to the newer version per parallel deployment rules.

The version name is an identifier string; follow Tomcat's version ordering rules. Do not use version-suffixed filenames unless your team has tested routing/session behavior on your exact Tomcat version.

### 7.2. Session-aware routing

Parallel deployment exhibits specific session behavior:

- Requests without a session can be routed to the latest version.
- Requests carrying a session created by a version continue being served by that version while it remains deployed.
- Older versions can be retired once no associated sessions remain per Tomcat rules and configuration.

This helps when deploying stateful session apps, yet does not fully replace rolling or blue-green deployments. Check session timeouts, session persistence, serialization compatibility, and behavior when clients present stale session cookies.

### 7.3. Example deploying two versions

```text
$CATALINA_BASE/webapps/
├── orders##2026-11-28.war
└── orders##2026-12-05.war
```

Tomcat recognizes the shared context path `/orders` and two distinct versions. On deploy, check Host/Context logs, application state, session routing, and when the old version gets undeployed. If both WARs declare configs or use shared external resources, ensure they coexist safely.

### 7.4. Limitations to note

- Not all applications are safe to run two versions inside one JVM.
- Both versions may connect to the same database and message broker; schemas/contracts must remain compatible.
- Serialized session objects may be incompatible across versions.
- Static state, local caches, or shared files can cause cross-version interference.
- Old versions can linger for a long time if sessions do not expire.
- Account for CPU, heap, thread, and connection pool budgets for two concurrent builds.

## 8. Database migrations and persistent data

### 8.1. Immutable artifacts do not make databases immutable

Applications often need database schema changes for new releases. However, rolling back an artifact does not automatically roll back data. If the new version dropped a column or altered data semantics, the old version may break once traffic shifts back.

Therefore, database migrations must be engineered for compatibility across rollout and rollback windows.

### 8.2. Expand-and-contract pattern

A standard sequence:

1. **Expand:** add new tables/columns/indexes while retaining old structures.
2. **Deploy compatible app:** release code capable of reading/writing compatibly with both old and new schemas.
3. **Migrate data:** backfill or convert data in controlled batches.
4. **Switch behavior:** transition the app to the new structures once verified.
5. **Contract:** in a later release, once no old version uses the old structures, remove old columns/tables.

Never drop columns or alter data types in the same release if an older build might still be started on rollback.

### 8.3. Migrations must be versioned and audited

Use migration tools such as Flyway or Liquibase where appropriate. Migrations should be versioned, reviewed, executed via controlled pipelines, and leave verifiable applied-state records.

Never let every Tomcat instance run destructive or uncoordinated migrations concurrently on startup. If migrations need locking or single execution, run them via a dedicated job/release step.

### 8.4. Store data outside application directories

Do not store data meant to survive redeploy inside:

- `webapps/orders/uploads`.
- `webapps/orders/exports`.
- `WEB-INF/classes` or paths inside the WAR.
- Unpacked directories that Tomcat can delete on redeploy.

Prefer databases, object storage, or dedicated data volumes. Backups, retention, access controls, and recovery workflows should be independent of the WAR.

## 9. Sessions, caches, and background work during rollout

### 9.1. Sessions

When replacing a Context or Tomcat instance, in-memory sessions can be lost. If users must stay logged in across deployments, consider:

- Appropriate session persistence.
- Session replication or a shared session store.
- Sticky sessions during transition windows.
- Parallel deployment if session-aware behavior fits.
- Designing the app to prompt users to re-authenticate gracefully when needed.

Never serialize sessions containing objects incompatible across versions. Avoid putting services, JDBC `Connection`s, threads, or classloader-bound objects into sessions.

### 9.2. Caches

In-JVM local caches do not synchronize across instances or versions. During rollout, old and new versions may read/write the same external cache. Manage cache keys, schemas, and invalidation so the two versions do not misinterpret cached entries.

If a cache key's payload changes, version keys or apply dual-read/dual-write during transition. Never flush the entire production cache arbitrarily, as doing so can trigger thundering-herd load spikes on the database.

### 9.3. Message consumers and background jobs

Rolling deployments can cause two versions to run consumers concurrently. Check:

- Are leader election or consumer groups preventing duplicate processing?
- Are message schemas compatible across both versions?
- Does shutdown pause/stop consumers and drain in-flight messages?
- Are handlers idempotent on message redelivery?
- Can cron jobs fire simultaneously across multiple instances?

If a job must execute only once, use distributed locks, clustered schedulers, or dedicated job runners instead of assuming only one Tomcat instance exists.

## 10. Rolling back an immutable release

### 10.1. Application rollback

Application rollback means redeploying the stored previous artifact together with its compatible runtime configuration. Never attempt recovery by copying a handful of old files into a running directory.

A rollback workflow:

1. Halt the rollout and scope affected instances.
2. Drain faulty instances or shift traffic away from the failing pool.
3. Retrieve the prior artifact by its recorded version/digest.
4. Restore matching runtime configuration if config changed too.
5. Deploy the old artifact via the complete workflow.
6. Run health checks, smoke tests, and inspect metrics.
7. Reopen traffic only once the old version stabilizes.
8. Record root cause, timestamps, artifacts, and rollback outcome.

### 10.2. Rollback does not necessarily revert the database

When database migrations follow expand-and-contract, you can usually roll back the artifact without immediately rolling back the schema. This is safer than reversing migrations that might destroy newly written data.

If a migration introduced destructive or irreversible data changes, rely on backups/restores and explicit operational decisions. Never declare rollback successful solely because the old WAR started; verify data integrity and critical business flows.

### 10.3. Retaining release artifacts and configurations

Each release should record:

- Exact WAR or image digest.
- Source commit and build ID.
- Checksums/signatures/SBOM if available.
- Runtime configuration or config bundle version.
- Applied database migrations.
- Deploy timestamp and instance list.
- Health/smoke test results.
- Operator or pipeline identity.
- Previous artifact designated for rollback.

Never store plaintext secrets inside release manifests; record only secret reference names or secret store versions where applicable.

## 11. Security and filesystem permissions

### 11.1. Tomcat account should not have permission to edit artifacts

Where the deployment model permits, use a deploy account to write artifacts into release directories, then grant read-only access to the Tomcat runtime account. The Tomcat account only needs to read application content and write to designated runtime directories such as `logs`, `temp`, `work`, and data volumes.

Do not grant broad write access across all of `CATALINA_BASE` unnecessarily. In particular, prevent web applications from writing into `webapps` or WAR storage directories.

### 11.2. Least privilege per directory

Example permission split:

| Directory | Deploy user permission | Tomcat user permission |
|---|---|---|
| WAR/release artifact | Write during release | Read |
| `conf` | Managed via config workflow | Read |
| `logs` | Read/collect per policy | Write |
| `temp`, `work` | Routine write not needed | Write |
| Upload/data volume | Per data policy | Write only to app-required dirs |
| Secret mount | Managed by secret platform | Read-only if workload requires |

This is a reference model; exact permissions depend on OS, service account, and deployment tooling. Never use `chmod 777` or grant world-writable access to bypass permission errors.

### 11.3. Do not expose Tomcat Manager as a public API

Tomcat Manager can deploy, reload, and undeploy applications. If using Manager in pipelines:

- Enable the Manager app only when genuinely needed.
- Restrict access via network policy/IP allowlists.
- Use dedicated accounts, least-privilege roles, and securely managed secrets.
- Never place Manager credentials in source code or public scripts.
- Write audit logs for deploy/undeploy actions.
- Disable unnecessary management endpoints in production.

Never expose Manager to the Internet just so pipelines can upload WARs. Run deployment agents or pipeline runners inside an isolated management network instead.

## 12. Verifying immutability after deployment

### 12.1. Verifying version and checksum

Post-deploy, record:

- Application version from build metadata or an internal version endpoint.
- SHA-256 of the deployed WAR.
- Tomcat version and Java runtime.
- Instance/Host/Context path.
- Config bundle version or config revision.

When Tomcat unpacks a WAR, the directory checksum will not match the WAR checksum because storage layouts differ. Therefore, record the original artifact checksum in deployment records and verify the source WAR before deploying. To verify unpacked directories, use pipeline-generated file hash manifests and compare accordingly.

### 12.2. Inspecting the filesystem

Post-deploy:

- Confirm the WAR matches the expected version and has not been altered.
- Check the application directory for unexpected manually edited files.
- Confirm the Tomcat account lacks write permission to artifacts where architecture allows.
- Verify `logs`/`temp`/`work` and data volumes are in their designated locations.
- Confirm no secrets appear inside WARs, images, logs, or release manifests.

### 12.3. Health checks and smoke tests

Health checks should distinguish:

- **Liveness:** the process/app is alive and able to continue running.
- **Readiness:** the app is ready for traffic and required dependencies work.
- **Startup:** the app finished initial bootstrap.

Do not fail liveness merely because a database is briefly slow if continuous restarts worsen the outage. Readiness can reflect essential dependencies, but avoid turning health endpoints into heavy queries across every downstream system.

Smoke tests should verify critical flows such as login, data reads, safe test transactions, upload/download, and dependency connections—not merely HTTP 200 on the home page.

### 12.4. Post-rollout monitoring

Monitor at minimum:

- HTTP 4xx/5xx and exception rates.
- Latency p50/p95/p99.
- Thread pool and connection pool saturation.
- Heap, GC, CPU, and thread count.
- Database latency and downstream errors.
- Queue lag, consumer errors, and retries.
- Business metrics such as order creation success rate.

Compare against pre-deploy baselines. If thresholds are breached, halt rollout or roll back according to predefined criteria.

## 13. Example release workflow from CI to Tomcat

Suppose the `orders` application is releasing `2.8.5`.

**Step 1 — Build.** CI checks out an identified commit, uses pinned JDK/build tools and locked dependencies, and builds `orders-2.8.5.war`.

**Step 2 — Test.** Run unit tests, integration tests, dependency checks, security scans, and smoke tests in a test environment.

**Step 3 — Publish.** Compute SHA-256 and publish the WAR and metadata to the artifact repository. Mark the version immutable against overwrites.

**Step 4 — Staging.** Pipeline fetches the artifact by version/digest, supplies staging config and secrets, deploys to staging Tomcat, and runs acceptance tests.

**Step 5 — Release approval.** Confirm compatible database migrations, rollout plan, health checks, rollback artifact, and release window.

**Step 6 — Production.** Pipeline fetches the exact WAR used in staging, verifies its checksum, drains each instance, and deploys via rolling or blue-green.

**Step 7 — Verify.** Check version endpoint, Context readiness, access logs, error rates, latency, and business metrics.

**Step 8 — Complete.** Write release records containing digest, config revision, migrations, instances, and outcome. Retain artifact `2.8.4` for rollback if needed.

### 13.1. Example artifact verification commands

Linux:

```bash
sha256sum orders-2.8.5.war
unzip -t orders-2.8.5.war
```

Windows PowerShell:

```powershell
Get-FileHash .\orders-2.8.5.war -Algorithm SHA256
```

`unzip -t` only verifies archive structure, not that the app runs properly. Deploy to a test environment and execute real tests.

### 13.2. Example release manifest

```yaml
application: orders
release: 2.8.5
artifact: orders-2.8.5.war
sha256: "<sha256-from-build-pipeline>"
source_commit: "<git-commit-sha>"
build_id: "<ci-build-id>"
tomcat_target: "11.0.x"
java_target: "17+"
config_revision: "orders-production-config-42"
database_migrations:
  - "V20261128_01"
previous_release: "2.8.4"
```

This manifest stores only identifiers and configuration references; it never stores passwords, tokens, or private keys. Deployment timestamps, instances, and smoke test results can be added in the release management system.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Editing files in `webapps/orders` | Runtime diverges from released WAR | Build a new WAR and redeploy |
| Copying WAR while still uploading into `appBase` | Tomcat may see an incomplete archive | Upload to staging outside `appBase`, verify, then deploy |
| Overwriting artifact under same version | Unknown which bytes each environment runs | Issue a new version for any new content; never overwrite published releases |
| Rebuilding separately for production | WAR differs from tested artifact | Promote exact artifact/digest from staging |
| Baking production URLs/passwords into WAR | Secret leakage and inability to promote same artifact | Externalize configs and secrets |
| Writing uploads into app directory | Data lost on redeploy | Use volumes, databases, or object storage |
| Copying entire old `conf` to new instance | Carries over obsolete settings | Start from target version stock config and port selective deltas |
| Not draining traffic before deploy | Requests interrupted or fail | Use readiness and load balancer draining |
| Rolling back WAR after breaking schema change | Old build fails against new database | Use expand-and-contract and verify compatibility |
| Exposing Manager to the Internet | High risk of unauthorized deployment | Restrict networks, accounts, and least-privilege roles |
| Checking only HTTP 200 | Dependencies or business flows still broken | Smoke test real flows and business metrics |
| Letting Tomcat user write all of `webapps` | App can alter its own artifacts | Separate deploy and runtime identities; restrict permissions |

## 15. Immutable deployment checklist

### Before release

- [ ] WAR built from an identified commit with locked dependencies.
- [ ] Unit/integration/security tests passed.
- [ ] Artifact is versioned and checksummed; repository blocks overwrites.
- [ ] Previous artifact remains available for rollback.
- [ ] Runtime configs and secrets are externalized.
- [ ] Writable data lives outside the WAR/app directory.
- [ ] Database migrations are compatible with rollout and rollback.
- [ ] Health checks, smoke tests, and rollout halt criteria are defined.

### During deployment

- [ ] Fetch the exact artifact by version/digest.
- [ ] Verify checksum prior to deploy.
- [ ] Never edit running WAR or unpacked directory.
- [ ] Control `autoDeploy`/`deployOnStartup` per plan.
- [ ] Drain traffic before stopping instances.
- [ ] Deploy via chosen stop-start, rolling, blue-green, canary, or parallel deployment.
- [ ] Return instances to traffic only after readiness and smoke tests.

### After deployment

- [ ] Actual version/digest recorded.
- [ ] Logs, metrics, and business flows within thresholds.
- [ ] No artifact files edited at runtime.
- [ ] No secrets in artifacts/logs/manifests.
- [ ] Threads, connection pools, sessions, and background jobs stable.
- [ ] Release record includes config revision and applied migrations.
- [ ] Old artifact and rollback plan remain ready.

## 16. Key takeaways

- Immutable deployment means each release is a distinct identified artifact; changing the application means producing a new artifact.
- Both the WAR and Tomcat's unpacked copy of the WAR are release contents; never edit them directly while running.
- `CATALINA_HOME` holds the Tomcat distribution; `CATALINA_BASE` holds instance config and data; Host `appBase` holds deployed apps.
- Externalize environment-specific configuration, secrets, logs, uploads, data, and temporary files.
- Build once, test, and promote the exact same artifact through staging and production; never rebuild or overwrite published versions.
- Control `autoDeploy`, `deployOnStartup`, and `unpackWARs`; never let Tomcat ingest a half-copied WAR.
- Rolling, blue-green, canary, and parallel deployments have distinct requirements for traffic, sessions, and database compatibility.
- Use expand-and-contract for databases so old and new versions can coexist during rollouts.
- Roll back using stored old artifacts and compatible configs; never patch a few files to try restoring an old state.
- Verify digests, readiness, smoke tests, metrics, and business flows after every deployment.

## Official references

- [Apache Tomcat 11 — Deployment How-To](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Host Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Context Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — Parallel Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html#Parallel_deployment)
- [Apache Tomcat 11 — Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
