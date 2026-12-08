# unpackWARs and Managing Unpacked Directories

When deploying a Java web application to Apache Tomcat, we often place a `shop.war` file in the deployment directory and then see a `shop/` directory appear alongside it. These two items are directly related, yet serve different roles: the WAR is the **released application package**, whereas the directory of the same name is usually the **unpacked copy Tomcat creates to serve the application**. If you edit the unpacked directory directly, delete the wrong file, or replace the WAR while Tomcat is scanning deployments, the system may run inconsistent code, restart the application unexpectedly, or lose manual edits.

The `unpackWARs` attribute of `Host` controls whether Tomcat unpacks a WAR into a directory on disk during deployment. This attribute interacts with `appBase`, `deployOnStartup`, `autoDeploy`, Context descriptors, and change-detection mechanisms. Understanding those interactions helps operate WARs reliably, treat unpacked copies as derived data, inspect deployment structure, design rollbacks, and avoid unwanted production disruptions.

## 1. WARs, unpacked copies, and Contexts

A WAR (Web Application Archive) is a ZIP file following the Servlet specification layout, containing the application's classes, libraries, configuration, and web resources. Example:

~~~text
shop.war
├── index.html
├── assets/
│   └── app.css
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/shop/OrderServlet.class
    └── lib/
        └── jackson-databind-2.x.jar
~~~

When `unpackWARs="true"`, Tomcat can create a directory containing the files extracted from the WAR:

~~~text
$CATALINA_BASE/
└── webapps/
    ├── shop.war               # Deployment artifact
    └── shop/                  # Unpacked copy
        ├── META-INF/
        │   └── war-tracker
        ├── WEB-INF/
        │   ├── web.xml
        │   ├── classes/
        │   └── lib/
        └── assets/
~~~

In modern Tomcat versions, when automatically unpacking a WAR, the container adds a `META-INF/war-tracker` file to detect changes to the WAR while Tomcat was not running. This file is container-managed metadata and may not appear if the directory is a standalone exploded application deployed independently rather than unpacked from a WAR by Tomcat.

A **Context** is the object representing a web application in Catalina. The same application can be deployed from a compressed WAR or from an exploded directory. Do not interpret "having an unpacked directory" as "having two running applications"; normally, a WAR and a directory of the same name are two artifacts associated with **one** Context, provided they follow Tomcat deployment conventions.

### General deployment flow

~~~mermaid
flowchart TD
    A["WAR in appBase"] --> B{"Host.unpackWARs?"}
    B -->|"true"| C["Tomcat creates unpacked copy"]
    B -->|"false"| D["Tomcat serves content from WAR"]
    C --> E["Create and start Context"]
    D --> E
    E --> F["Servlets, Filters, JSPs, web resources"]
    G["Replace WAR with autoDeploy on"] --> H["Tomcat detects change"]
    H --> I["Update deployment by artifact type"]
    I --> B
~~~

This diagram is a high-level model. Actual sequence and outcomes may differ when Context XMLs, external `docBase`s outside `appBase`, standalone exploded apps, or Context-specific configurations exist.

## 2. Configuring unpackWARs in Host

`Host` resides in `CATALINA_BASE/conf/server.xml`, usually inside an `Engine`. Example configuration of a Host serving WARs from `webapps`:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="true"
          deployOnStartup="true">
    </Host>
</Engine>
~~~

According to Tomcat 11 documentation, `unpackWARs` defaults to `true`. `appBase` defaults to `webapps`, resolved relative to `CATALINA_BASE` unless an absolute path is specified. `autoDeploy` and `deployOnStartup` also default to `true`, though they determine **when** Tomcat automatically discovers and deploys artifacts, whereas `unpackWARs` determines **whether to unpack the WAR**.

| Host attribute | Purpose | Default in Tomcat 11 |
|---|---|---|
| `appBase` | Directory containing WARs or exploded apps for auto-deployment | `webapps` |
| `unpackWARs` | Allows unpacking WARs into corresponding directory structures | `true` |
| `deployOnStartup` | Scans and deploys apps from `appBase` when Tomcat starts | `true` |
| `autoDeploy` | Watches for new/modified artifacts while Tomcat is running | `true` |
| `xmlBase` | Directory of Host Context descriptor XMLs | `conf/<engine>/<host>` |
| `deployXML` | Allows using `META-INF/context.xml` embedded in apps | `true` |
| `copyXML` | Allows copying embedded Context XMLs to `xmlBase` | `false` |

The two deployment flags are independent:

- `deployOnStartup=true`: processes artifacts already present when Tomcat starts.
- `autoDeploy=true`: periodically scans for changes while the JVM is running.

If both are `false`, copying a WAR into `appBase` does not automatically turn it into a running application. In that case, a separately managed deployment mechanism must be used, such as a statically configured Context or Tomcat Manager appropriate to the architecture.

## 3. Two modes: unpacking and running from WAR

### Mode unpackWARs=true

This is the default mode. When a new WAR is recognized and deployed by Tomcat, Tomcat creates a directory with the same base name to access application contents via a file hierarchy:

~~~text
webapps/
├── catalog.war
└── catalog/
    ├── index.jsp
    └── WEB-INF/
        ├── classes/
        └── lib/
~~~

Common advantages:

- Most application resources are accessed from a filesystem directory structure.
- Convenient for inspecting deployed contents and diagnosing missing files, classes, or JARs.
- Avoids some overhead of reading and scanning resources directly from an archive.
- Older libraries or tools expecting resources as files on disk may work more smoothly.

Drawbacks:

- Requires extra disk space for both the WAR **and** the unpacked copy.
- Unpacking consumes startup time, I/O, and inodes.
- Write access to `appBase` and sufficient disk space become prerequisites for successful deployment.
- Operators might accidentally edit the generated directory and lose changes when Tomcat updates the WAR.

### Mode unpackWARs=false

Example:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="false"
      autoDeploy="false"
      deployOnStartup="true" />
~~~

In this mode, Tomcat can serve the web application directly from the WAR archive without creating a corresponding exploded copy. The `WEB-INF/classes` and `WEB-INF/lib` layout remains the application's logical structure inside the WAR rather than disappearing.

Points to understand:

- `unpackWARs=false` does not mean Tomcat will never create temporary files; JSP compilation, temporary files, and other components can still use `workDir`/`tempdir`.
- An **independently** deployed exploded directory remains a valid deployment format; `unpackWARs` controls WAR expansion, not prohibiting all directory deployments.
- Running directly from a WAR can increase resource reading/scanning overhead. Tomcat documentation warns of performance impacts, especially for class scanning and Servlet pluggability; consider scanner settings or `ExtractingRoot` when supported by performance evidence.
- Do not switch to `false` merely to save a few hundred MB while ignoring startup time, framework requirements, and actual I/O behavior.

| Criterion | unpackWARs=true | unpackWARs=false |
|---|---|---|
| Original WAR | Kept in `appBase` | Kept in `appBase` |
| Exploded directory created by Tomcat | Yes | No |
| Disk space | WAR + unpacked content | Mainly WAR, plus other temp data |
| Inspecting unpacked files | Easy | Requires inspecting archive contents |
| Class/resource scanning | Often more convenient | Can incur higher overhead |
| Risk of accidentally editing exploded copy | Yes | Reduced, as no exploded copy is created |
| Auto-discovery of new WARs | Controlled by `autoDeploy`/`deployOnStartup` | Controlled by `autoDeploy`/`deployOnStartup` |

## 4. Can unpackWARs be overridden for a single Context?

Tomcat 11 provides the `unpackWAR` attribute on `Context` (singular name). If `unpackWAR="false"` is set, that Context does not expand the WAR even when the Host permits unpacking. If `unpackWAR="true"` is set or omitted, the Host's `unpackWARs` value continues to govern.

Example in an administrator-created Context descriptor:

~~~xml
<Context unpackWAR="false" />
~~~

If the Host defaults to `unpackWARs=true`, this Context will use the compressed WAR. With a Host set to `unpackWARs=false`, setting `unpackWAR=true` **does not force** Tomcat to unpack the WAR because the Host setting still takes precedence.

Distinguish exact attribute names:

| Location | Attribute name | Rule |
|---|---|---|
| `<Host>` in `server.xml` | `unpackWARs` | Host-wide policy |
| `<Context>` in descriptor | `unpackWAR` | `false` can disable unpacking for the Context |

Do not add `<Context>` to `server.xml` arbitrarily. Tomcat recommends using a separate Context descriptor, such as `CATALINA_BASE/conf/Catalina/localhost/shop.xml`, to reduce duplicate configuration risk and simplify management. Follow the `docBase` and `appBase` rules below.

## 5. appBase, docBase, and unpacked directory names

With the default Host, auto-deployed applications are discovered in:

~~~text
$CATALINA_BASE/webapps/
~~~

`appBase` is the Host-level directory for discovering artifacts. `docBase` is the actual content source of a Context, which can be a WAR or a directory. These two concepts are related but not synonymous.

Artifact naming examples:

| Artifact in appBase | Context path | Unpacked directory if created |
|---|---|---|
| `ROOT.war` | `/` (root context) | `ROOT/` |
| `shop.war` | `/shop` | `shop/` |
| `shop#api.war` | `/shop/api` | `shop#api/` |
| `shop##002.war` | `/shop` version `002` | `shop##002/` |
| `ROOT##20261128.war` | `/` version `20261128` | `ROOT##20261128/` |

Tomcat uses the filename to determine the Context during automatic deployment. Rules use `#` to replace `/` in nested context paths, and `##` to denote versions for parallel deployment.

### When using an external Context XML outside the WAR

A Context descriptor can be placed at:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Example referencing a WAR located outside `appBase`:

~~~xml
<Context docBase="/srv/releases/shop/shop-20261128.war" />
~~~

If you want `docBase` to have a non-standard name while automatic deployment remains enabled, place the source WAR/directory **outside** `appBase`. If you both have a Context descriptor pointing to content inside `appBase` and allow Tomcat to auto-discover the same content as an independent artifact, you risk duplicate deployments or configuration conflicts.

When multiple artifacts relate to the same application, the base names of the Context XML, WAR, and exploded directory must follow consistent conventions. Tomcat prioritizes recognizing Context descriptors first, then WARs, and finally unrecognized directories.

## 6. What happens when Tomcat starts?

When `deployOnStartup=true`, Tomcat automatically deploys existing applications. Deployment documentation describes the general order:

1. Deploy Context descriptors first.
2. Deploy exploded directories not referenced by a Context descriptor.
3. Deploy WARs not yet recognized in the previous steps.

If an exploded directory has a matching WAR in `appBase` and the WAR is newer according to Tomcat's tracking mechanism, the container may delete the unpacked copy and redeploy from the WAR.

### Role of META-INF/war-tracker

When Tomcat unpacks a WAR itself, it writes `META-INF/war-tracker` into the exploded directory. The purpose is to detect that the WAR changed while Tomcat was **not running**. On the next startup, Tomcat can identify the stale unpacked copy and delete it to expand the updated WAR.

Example state before updating:

~~~text
webapps/
├── shop.war                   # Release A
└── shop/
    ├── META-INF/war-tracker   # Created by Tomcat
    └── WEB-INF/
~~~

An operator stops Tomcat, replaces `shop.war` with release B, and restarts. Tomcat detects the WAR changed and rebuilds `shop/` from release B according to deployment mechanics. If someone manually edited `shop/WEB-INF/classes/config.properties` without including that change in the WAR, the edit may vanish.

**Do not edit, delete, or manually create `war-tracker` to control deployment.** It is internal metadata, not a public flag to force Tomcat to use a different build. Use artifact release pipelines, Context/Host configuration, and official deployment tools.

### Do not equate mtime with application version

Tomcat uses resource modification info to decide updates/redeploys. However, filesystem timestamps cannot replace artifact versions and checksums. Two files with the same name but different content can cause diagnostic confusion if a copy tool preserves timestamps or if deployment happens while the file is still being written. Administrators should record the SHA-256 checksum of released WARs and use a workflow that completes copying before placing files into `appBase`.

## 7. What happens while Tomcat is running?

If `autoDeploy=true` and background processing is active, Tomcat periodically checks for new, modified, or deleted artifacts. Main scenarios:

| Action in appBase | Typical behavior with autoDeploy enabled |
|---|---|
| Add new `shop.war` | Tomcat detects and deploys Context `/shop` |
| Add standalone exploded directory `shop/` | Tomcat can deploy the directory as an application |
| Replace deployed WAR | Tomcat processes the update; WAR-created exploded copy may be deleted and re-unpacked |
| Modify `WEB-INF/web.xml` or Context `WatchedResource` | May trigger reload |
| Modify Context descriptor | May trigger redeploy |
| Delete watched WAR or directory | May undeploy or switch active deployment source depending on remaining artifacts |
| Add directory with same name when WAR exists and `unpackWARs=false` | Directory may be ignored and Tomcat logs a warning |

Exact behavior depends on the combination of Context XML, WAR, directory files, `deployXML`/`copyXML`/`unpackWARs` flags, and `docBase` location. Tomcat publishes a complete use-case matrix on the **Automatic Deployment** page, so a single formula cannot cover every case.

### How does reload differ from redeploy?

**Reload** stops and restarts the existing Context, reloading configuration/`web.xml` and classes. **Redeploy** destroys the old Context and creates a new Context. Both can affect in-flight requests and sessions; neither should be treated as zero-downtime deployment.

In certain paths, Tomcat can save/restore sessions across reloads depending on the Session Manager and settings; the use-case documentation also notes cases where `StandardManager` sessions are not preserved. Therefore, never assert that sessions always survive reload or redeploy. Test your application's exact session configuration and plan request draining at the load balancer when changing releases.

### Why not edit the exploded directory directly?

When `shop/` is unpacked from `shop.war` by Tomcat, treat that directory as **derived data**. Editing files there introduces risks:

- Some classes/resources may be cached; disk changes are not guaranteed to take effect immediately.
- Impact varies across classes, JSPs, static files, and configuration files.
- It can trigger a reload or cause partial file reads.
- When the WAR is updated or Tomcat recreates the directory, edits are lost.
- The WAR stored in the release repository no longer represents what is actually running.

If source or dependencies need updating, change them in the application repository, build a new WAR, test, and deploy that artifact. If you want to use an exploded directory as the primary deployment source, manage it explicitly as an independent artifact and avoid placing a WAR of the same name alongside it.

## 8. Exploded directory is not workDir or tempdir

Tomcat has several distinct directory types:

| Directory | Purpose | Is it a source of truth? |
|---|---|---|
| `appBase/shop.war` | Deployed WAR | Yes, if releasing via WAR |
| `appBase/shop/` | Exploded copy from WAR or standalone directory deploy | No, if unpacked from WAR by Tomcat |
| `CATALINA_BASE/work/...` | Working data, such as compiled JSP classes and caches | No |
| `CATALINA_BASE/temp` | Instance temp directory, depending on startup/runtime | No |
| `CATALINA_BASE/logs` | Container and application logs per config | No |
| `CATALINA_BASE/conf/.../*.xml` | Administrator-managed Context descriptor | Yes, for Context configuration |

Tomcat provides `jakarta.servlet.context.tempdir` for applications to access a Context temporary directory. The `workDir` attribute on Context/Host controls where the corresponding scratch directory is provisioned; it is not synonymous with the unpacked WAR directory.

**Do not store uploaded images, invoices, user data, or persistent session state inside the exploded directory.** That data can be deleted during a redeploy. Use object storage, a database, or a data volume managed outside the artifact with its own backup policy.

Example to avoid:

~~~text
webapps/shop/uploads/customer-photo.png
~~~

Better design example:

~~~text
/srv/app-data/shop/uploads/customer-photo.png
~~~

If the application runs in containers, use a persistent volume or external storage service as required. Data paths should be configured via environment variables or external configuration files rather than hardcoded relative to the exploded directory.

## 9. Context descriptors and copyXML: impact on unpacked copies

A WAR can contain `META-INF/context.xml`. Tomcat reads or copies this descriptor according to Host flags:

- `deployXML=true`: Tomcat can use the Context XML embedded in the WAR.
- `deployXML=false`: Tomcat ignores the embedded descriptor; cases relying on security configuration inside it may fail to start without a valid external descriptor.
- `copyXML=true` with `deployXML=true`: the embedded descriptor can be copied out to `xmlBase`.
- Once a Context XML has been copied to `xmlBase`, it may take precedence over a newer descriptor inside the WAR on subsequent startups.

This is why replacing a WAR may still leave old Context settings in use. If you need to change a JNDI `Resource`, `DataSource`, security `Valve`, or Context attribute, verify **which XML file is actually effective**, rather than only looking at `META-INF/context.xml` inside the new WAR.

In production, operations should own external Context descriptors if the application needs environment-specific resources or policies. Never place production secrets inside a WAR or an XML file prone to being copied, committed, or broadly shared.

## 10. Controlled WAR deployment workflow

A viable workflow for systems with maintenance windows:

1. Build the WAR in CI using a pinned toolchain—do not take a running exploded copy as input.
2. Verify the artifact contains required `WEB-INF/classes`, `WEB-INF/lib`, descriptors, and resources.
3. Record the version, SHA-256 checksum, and Java/Tomcat target.
4. Transfer the WAR to a staging area **outside `appBase`** to prevent Tomcat from seeing an incomplete copy.
5. Back up the running WAR and related environment configs; retain an immutable copy in the release repository.
6. Remove the node from the load balancer or stop accepting requests as planned; wait for critical requests to complete.
7. Move the complete artifact into the deployment location via the environment's mechanism: Tomcat Manager, atomic rename/move on the same filesystem if supported, or deployment while Tomcat is stopped.
8. Monitor Catalina/Host logs and verify the new Context starts successfully.
9. Test health endpoints, a real request, JSPs, static resources, and JNDI resources if applicable.
10. Return the node to the load balancer, then proceed to the next node.

When `autoDeploy=true`, avoid copying a large WAR directly to its final filename in `appBase` while Tomcat is running. If the auto-deployer scans while the file is still being written, Tomcat may encounter an incomplete file and report archive errors.

Do not use a `.war` extension for a staging file inside `appBase`, because Tomcat may recognize it as another application. Atomic rename is guaranteed only when the filesystem and copy/move process genuinely support it; verify in your specific environment.

### Checking the WAR before deployment

On a machine with the JDK:

~~~bash
jar tf shop.war
~~~

On Linux/macOS, compute the checksum:

~~~bash
sha256sum shop.war
~~~

On Windows PowerShell:

~~~powershell
Get-FileHash -LiteralPath .\shop.war -Algorithm SHA256
~~~

Checksums verify that the received artifact matches the CI-released artifact, preventing deploying the wrong build or a corrupted copy. They do not replace signature/supply-chain verification if the organization requires verifying release provenance.

### When autoDeploy is disabled

If production sets `autoDeploy=false`, file changes in `appBase` will not be scanned and deployed automatically while running. You must establish an explicit procedure: restart so `deployOnStartup` runs, use Manager deploy with appropriate permissions, or use orchestration managing instance lifecycles.

Do not assume changing a file on disk equals completing a deployment. Always verify the Context actually started by Tomcat matches the intended checksum/version.

## 11. Rollback and multi-version releases

### Traditional WAR rollback

For `shop.war`, rollback means redeploying a previously tested WAR. Operational steps mirror deploying a new release:

1. Identify the previous release stored in the release repository.
2. Verify checksum, external dependencies, and database schema compatibility.
3. Drain requests or stop the instance as planned.
4. Redeploy the old WAR via the chosen mechanism.
5. Let Tomcat handle the exploded copy through its deployment mechanism; avoid manually editing the old directory.
6. Check health, application behavior, and logs; restore traffic.

Rolling back an application does not automatically roll back database migrations, emitted messages, or accumulated state. If the new schema is not backward-compatible, design expand/contract migrations or a separate data rollback plan.

### Parallel deployment

Tomcat supports multiple versions of the same Context path. Example:

~~~text
webapps/
├── shop##20261120.war
└── shop##20261128.war
~~~

Both share context path `/shop` but have different versions. When a request has no corresponding session, Tomcat usually picks the latest version; when a session is found in an older version, the request can continue going to that version.

Tomcat compares versions as **strings**, so `shop##11.war` and `shop##2.war` will not sort numerically. If using numeric versions, zero-pad them, e.g., `shop##002.war` and `shop##011.war`.

Host has the `undeployOldVersions` attribute to consider removing unused old versions when `autoDeploy=true`. Its default is `false`. Do not enable automatic removal of old versions until rollback and session requirements are verified.

Parallel deployment supports controlled version transitions without automatically guaranteeing zero downtime: active-session requests, background tasks, JDBC transactions, memory, and cross-version data compatibility must still be engineered.

## 12. Disk space, performance, and file permissions

### Disk space

If a WAR is 120 MB and requires 260 MB once unpacked, one instance may need at least 380 MB just for those two artifacts, excluding `work`, `temp`, logs, caches, old versions, and space for the next update. During deployment, space usage can spike temporarily.

Therefore, capacity planning must account for:

- total size of WARs and exploded directories;
- multiple Contexts and retained versions;
- temporary files during unpacking/updating;
- small file counts, inodes, and metadata;
- generated content in `work` and logs;
- backup or staging areas.

### Performance

There is no rule that `unpackWARs=false` is always faster by skipping extraction. Tomcat warns that running directly from a WAR can incur significant penalties in some workloads, particularly class scanning at startup. Measure these metrics:

| Metric | Purpose |
|---|---|
| Startup/deploy time | Shows extraction and context initialization cost |
| JAR count, WAR size | Estimates resource scanning workload |
| File I/O and CPU | Detects archive reading or disk bottlenecks |
| File/inode count | Detects filesystems running out of inodes |
| First-request latency | Detects lazy initialization, JSP compilation |
| Extraction/resource read errors | Identifies corrupted archives, missing permissions, or disk full |

If running from compressed WARs is genuinely required, investigate the `ExtractingRoot` resource implementation and `JarScanner` tuning in the documentation for your exact Tomcat branch. Only disable scanning when you know precisely which Servlet annotations, `web-fragment`s, SCIs, TLDs, or pluggability features the application uses.

### File permissions

The service account running Tomcat needs read permissions on WARs and, if `unpackWARs=true`, permissions to create/write the exploded directory at the configured location. Do not grant unnecessary write permissions to regular user accounts or broaden system permissions just to fix deployment errors.

A secure production workflow typically separates:

- the person/process building and signing artifacts;
- the person/process delivering artifacts to the deployment location;
- the least-privilege account running Tomcat;
- persistent data storage areas separate from application directories.

Do not allow user uploads to write directly into `WEB-INF/classes`, `WEB-INF/lib`, JSPs, or any executable code path in the web application.

## 13. Common errors

| Symptom | Possible cause | Check and resolution |
|---|---|---|
| `shop.war` exists but no `shop/` | `unpackWARs=false` or Context `unpackWAR=false`; or deployment failed | Check Host/Context configuration and startup logs |
| `shop/` exists but new WAR is not running | Tomcat missed change, `autoDeploy=false`, or Context XML prioritizes another source | Check deployment logs, `docBase`, and checksum |
| Exploded directory deleted after restart | Tomcat detected WAR change and recreated directory | Check WAR, `war-tracker`, and update timestamp |
| Edited files in `shop/` lost on next deploy | Directory is derived from WAR | Put edits into source/build and deploy a new WAR |
| App not deployed when copying WAR at runtime | `autoDeploy=false` or background processing inactive | Check Host flags and deployment method |
| Partially copied WAR read by Tomcat | Direct copy to final path in `appBase` | Stage outside `appBase`, promote complete artifact |
| Duplicate Context or wrong path name | Context XML/`docBase` conflicts with artifact in `appBase` | Check naming conventions and deployment sources |
| Deploy reports ZIP/JAR error | Corrupted WAR, incomplete copy, or missing read permission | Check checksum, `jar tf`, and logs |
| Unpack fails | Out of disk space/inodes, permissions, read-only filesystem | Check `appBase`, quotas, OS logs |
| JSP errors after update | Stale JSP class/cache, incomplete deploy, or dependency mismatch | Check Jasper logs, `workDir`, and artifact |
| WAR works in dev but fails in production | Missing provided libraries, file permissions, or different env config | Check `WEB-INF/lib`, classloader, JNDI, and config |
| Sessions lost after redeploy | Context replaced, Session Manager did not restore data | Review session policy and deployment strategy |
| Changed `META-INF/context.xml` has no effect | Descriptor copied to `xmlBase` takes precedence | Check `copyXML`, external XML, and logs |
| Old directory remains after setting `unpackWARs=false` | Standalone directory exists or artifact left over from prior deployment | Identify actual deployment source; do not delete while Tomcat uses it |

When investigating, prioritize logs with timestamps and actual Context paths rather than just looking at directory names. If Tomcat runs multiple Hosts, each Host may have a different `appBase` and `xmlBase`.

## 14. Practice: observing the unpacked directory lifecycle

Practice on an isolated test Tomcat instance with a simple `demo.war`. Do not test directly on production.

### Part A: unpacked mode

1. Check `CATALINA_BASE` and confirm the Host uses `appBase="webapps"`, `unpackWARs="true"`.
2. Place a complete `demo.war` in `webapps` while Tomcat is stopped.
3. Start Tomcat, inspect deployment logs, and access URL `/demo/`.
4. Inspect `webapps/demo/`, `WEB-INF/classes`, `WEB-INF/lib`, and `META-INF/war-tracker` if unpacked by Tomcat.
5. Record the WAR checksum and deployment timestamp.

Example inspection using PowerShell:

~~~powershell
Get-ChildItem -LiteralPath .\webapps -Name
Get-ChildItem -LiteralPath .\webapps\demo -Name
Get-FileHash -LiteralPath .\webapps\demo.war -Algorithm SHA256
~~~

### Part B: updating the WAR

1. Build WAR version B with an identifiable marker such as a `/version` endpoint returning a new build ID.
2. Stop Tomcat.
3. Back up WAR A outside `appBase`.
4. Replace `demo.war` with checksum-verified WAR B.
5. Start Tomcat and monitor logs; verify the app returns build ID B.
6. Check whether the exploded directory contents match build B.

Do not edit `webapps/demo/` directly and assume it will persist long-term.

### Part C: running from compressed WAR

1. Stop Tomcat and use a fresh test instance or clean up artifacts through a controlled process.
2. Configure `unpackWARs="false"`.
3. Deploy the complete WAR; verify the URL and logs.
4. Observe that Tomcat does not create an exploded copy from the WAR under proper test conditions.
5. Compare startup time, file count, and filesystem I/O with Part A.

If changing the flag on an instance that already has an old exploded directory, determine which deployment resource it represents before interpreting results. A leftover directory from a previous deployment does not prove Tomcat just unpacked the WAR when `unpackWARs=false`.

## 15. Unpacked directory management checklist

- [ ] Identified the instance's exact `CATALINA_BASE`, Host, and `appBase`.
- [ ] Chosen `unpackWARs` based on operational, filesystem, and performance requirements.
- [ ] Checked whether any Context sets `unpackWAR=false`.
- [ ] Identified deployment mechanism: startup, `autoDeploy`, Manager, or orchestration.
- [ ] Used a single clear artifact source per Context and avoided configuring `docBase` overlapping `appBase`.
- [ ] Standardized `ROOT`, `#`, and `##version` naming rules.
- [ ] Kept original WAR immutable with stored version and checksum.
- [ ] Separated persistent application data from `webapps`, `work`, and `temp`.
- [ ] Verified read/write permissions and sufficient disk space/inodes for unpacking.
- [ ] Avoided copying incomplete WARs directly to the final path while `autoDeploy` is enabled.
- [ ] Verified the Context actually loaded the desired artifact via logs, health checks, and build ID.
- [ ] Planned handling of requests/sessions during reload/redeploy.
- [ ] Maintained previous WAR and rollback plan including related data/schema changes.
- [ ] Verified the effective Context XML location if using `deployXML` or `copyXML`.
- [ ] Documented old version cleanup, backup, and retention policies.
- [ ] Avoided manually editing or deleting Tomcat-managed exploded directories.

## Conclusion

`unpackWARs` determines whether Tomcat expands a WAR into an application directory on disk. When `true`, the unpacked directory created by Tomcat is derived data that can be deleted and rebuilt from the WAR; `META-INF/war-tracker` helps detect WAR changes while Tomcat was not running. When `false`, Tomcat can serve directly from the WAR, though it still uses temporary working areas and may incur archive reading/scanning costs.

For reliable deployments, treat tested, versioned WARs as release artifacts, never edit unpacked copies directly, understand `autoDeploy`/`deployOnStartup` alongside Context XMLs, and always verify what is running via logs, checksums, and health checks. Protect persistent data in a location separate from the application deployment lifecycle.

## References

- [Apache Tomcat 11 — The Host Container: unpackWARs and Automatic Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 — Tomcat Web Application Deployment](https://tomcat.apache.org/tomcat-11.0-doc/deployer-howto.html)
- [Apache Tomcat 11 — Automatic Deployment: Use cases](https://tomcat.apache.org/tomcat-11.0-doc/config/automatic-deployment.html)
- [Apache Tomcat 11 — The Context Container: unpackWAR and docBase](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
