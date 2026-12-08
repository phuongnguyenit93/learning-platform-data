# deployOnStartup, autoDeploy, and Change Detection Mechanisms

Tomcat can deploy a web application when a Host starts, detect new artifacts while the server is running, or receive deployment commands from administrative tools. Two attributes of `Host`, `deployOnStartup` and `autoDeploy`, control two distinct automatic deployment scanning phases. Misunderstanding them can result in applications not being deployed, reloading unexpectedly, or redeploying while actively serving requests.

This lesson explains how Tomcat locates WARs, application directories, and Context descriptors; distinguishes startup detection from runtime detection; identifies changes that trigger deploy, reload, or redeploy; and establishes a controlled release workflow for production environments.

## 1. Overview of automatic deployment

A Tomcat instance can contain multiple `Host` elements. Each Host has an application directory (`appBase`), may have its own Context configuration directory, and uses deployment mechanisms to create `Context` instances corresponding to web applications.

There are three common ways to introduce an application into Tomcat:

1. **Deployment at Host startup:** Tomcat scans deployment sources that are already present; this behavior is controlled by `deployOnStartup`.
2. **Automatic deployment while the Host is running:** Tomcat periodically checks deployment sources to detect additions, modifications, and deletions; this behavior is controlled by `autoDeploy`.
3. **Explicit deployment:** operators or pipelines use Tomcat Manager, administrative APIs, or controlled restart/deploy workflows.

`deployOnStartup` and `autoDeploy` do not mean "Tomcat will automatically reload every configuration change." They are mechanisms of the Host deployer that primarily monitor application deployment sources.

### 1.1. Participating components

| Component | Role |
|---|---|
| `Server` | Top-level container of a Tomcat instance |
| `Service` | Groups Connectors with an Engine |
| `Engine` | Selects the appropriate Host for a request |
| `Host` | Manages web applications/Contexts within a virtual host |
| `HostConfig` | Automatic deployment component tied to the Host lifecycle |
| `Context` | A deployed web application |
| `appBase` | Directory used by a Host to locate WARs or exploded applications |
| Host configuration directory | Holds external Context descriptor XML files outside WARs |
| Tomcat Manager | Interface/API for deploy, reload, and undeploy operations with admin permissions |

During Host startup, the deployment mechanism can read Context descriptors, WARs, and application directories. While the Host is running, if `autoDeploy` is enabled, the Host continues checking those sources for changes.

### 1.2. Deployment timing diagram

~~~mermaid
flowchart TD
    A["Host starts initializing"] --> B{"deployOnStartup?"}
    B -->|true| C["Scan initial deployment sources"]
    B -->|false| D["Skip startup scan"]
    C --> E["Create discovered Contexts"]
    D --> F["Host continues running"]
    E --> F
    F --> G{"autoDeploy?"}
    G -->|true| H["Periodically check deployment sources"]
    H --> I{"Added / modified / deleted?"}
    I -->|Yes| J["Deploy, reload, redeploy, or undeploy depending on source"]
    I -->|No| H
    J --> H
    G -->|false| K["Do not auto-scan runtime changes"]
    K --> L["Manager / admin workflows remain available"]
~~~

This diagram illustrates the mechanism at an operational level. The exact action taken when a change is detected depends on the resource type, `Context` configuration, WAR/exploded directory state, and Tomcat version.

## 2. Host, appBase, and Context configuration directory

Before analyzing the two flags, you must identify where Tomcat is scanning.

### 2.1. appBase

`appBase` is the root directory where a Host searches for applications. With a common configuration:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="true">
</Host>
~~~

`appBase="webapps"` is a path relative to `CATALINA_BASE` in standard configurations. If the instance uses `CATALINA_BASE=/srv/tomcat/shop`, the application directory is typically:

~~~text
/srv/tomcat/shop/webapps/
├── ROOT.war
├── orders.war
└── reports/
~~~

- `ROOT.war` represents the root application at context path `/`.
- `orders.war` typically represents context path `/orders`.
- `reports/` is an exploded application, typically representing `/reports`.

Tomcat can use a custom `appBase`; do not assume every server uses `$CATALINA_HOME/webapps`. Always verify `CATALINA_BASE` and the actual Host configuration.

### 2.2. External Context descriptors outside WARs

An application can also be described by an XML file outside the WAR, placed in the Host configuration directory, for example:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Here `Catalina` is the common default Engine name and `localhost` is the Host name. The descriptor can reference an artifact elsewhere:

~~~xml
<Context docBase="/opt/releases/orders-2.4.1.war">
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              maxActive="20" />
</Context>
~~~

This example illustrates `docBase` placement and how a Context references resources; actual production use requires complete DataSource configuration, drivers, and credentials supplied securely from the environment. For automatically deployed Context descriptors, the context path is typically derived from the XML filename—do not arbitrarily set the `path` attribute inside the XML.

If a WAR or directory with a matching name also exists in `appBase`, you must understand the precedence rules and relationship between the descriptor and the artifact to avoid duplicate Contexts or unwanted redeployments.

### 2.3. Sources a Host can recognize

| Source | Typical location | Example |
|---|---|---|
| Context descriptor XML | `conf/<Engine>/<Host>/` | `orders.xml` |
| WAR archive | `appBase` | `orders.war` |
| Exploded directory | `appBase` | `orders/` |
| Embedded Context XML | `META-INF/context.xml` inside WAR or directory | Artifact-specific configuration |
| Administrative command | Manager text API or equivalent tool | Deploy artifact to `/orders` |

Not all sources share the same precedence and processing policy. Choose one canonical deployment source per application; any other files must remain consistent with that source.

## 3. What is deployOnStartup?

`deployOnStartup` is a Host attribute that controls automatic deployment of applications discovered when the Host starts running.

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="false"
      unpackWARs="true" />
~~~

In this example, when the Host starts, Tomcat still scans applications already present in `appBase` and Host configuration sources. Afterward, because `autoDeploy="false"`, the Host does not continue auto-detecting changes at runtime.

### 3.1. When deployOnStartup=true

If the following exist:

~~~text
webapps/
├── ROOT.war
├── catalog.war
└── reports/
~~~

Tomcat can create the corresponding Contexts during startup without requiring an operator to invoke Manager for each application.

Consequences:

- Host startup time may increase with the number and complexity of applications.
- Deployment errors usually surface early in startup logs.
- Applications with eager-start Servlets, Filters, or Listeners can slow down startup.
- Source artifacts and file permissions must be valid prior to startup.

### 3.2. When deployOnStartup=false

Tomcat skips the Host's initial automatic deployment scan. However, explicit deployment mechanisms via API/administration can still be used.

If `autoDeploy=true` is enabled at the same time, existing artifacts may be detected in subsequent background scan cycles after the Host is running. Therefore, `deployOnStartup=false` does not mean "applications will never auto-deploy."

### 3.3. deployOnStartup does not control JVM bootstrap

This attribute has no effect on:

- Changes to JVM arguments, heap, or Java runtime.
- Tomcat reading `server.xml` to create Server/Service/Connector.
- Connector-level TLS configuration.
- Bootstrap configuration in `catalina.properties`.
- Components that are not application deployment sources.

For bootstrap/Server-level changes, an instance restart is typically required to reload the configuration. The Host's automatic deployment mechanism does not replace a restart.

## 4. What is autoDeploy?

`autoDeploy` is a Host attribute indicating whether Tomcat continues checking deployment sources while the Host is running.

~~~xml
<Host name="localhost"
      appBase="webapps"
      deployOnStartup="true"
      autoDeploy="true"
      unpackWARs="true" />
~~~

When enabled, Tomcat periodically inspects deployment resources. If it detects significant changes, it can deploy new applications, redeploy modified applications, reload a Context, or undeploy deleted applications, depending on the resource type and related state.

### 4.1. autoDeploy does not mean instant updates

Detection capability depends on the container's background processing cycle, file timestamps, filesystem synchronization behavior, and deployment policy. Consequently:

- Modifying a file does not guarantee the Context updates at the exact moment of the write.
- There may be a delay before log entries appear.
- Copying a large WAR can span multiple check intervals.
- Preserved or inconsistent timestamps can make exact detection timing hard to predict.

Do not rely on a fixed wait time like "5 seconds will definitely redeploy." Observe logs and Context state to confirm.

### 4.2. autoDeploy does not watch every file

The Host deployer is not a general-purpose file watcher. For example:

- Editing `server.xml` does not automatically change a running Connector port.
- Editing JVM options does not change heap size automatically.
- Changing environment variables does not update the running process automatically.
- Editing business configuration files outside watched resources is not guaranteed to reload.
- Changing values read once by the application during `init()` usually requires an application lifecycle refresh.

Only changes to deployment sources or resources that Tomcat/frameworks are configured to watch can trigger corresponding automatic behavior.

### 4.3. Why does production often restrict autoDeploy?

When `autoDeploy=true`, any manipulation of the deployment directory can take the application out of service outside planned release windows:

- A sync tool pushes a partial WAR.
- A pipeline accidentally copies an older artifact over the current file.
- A script edits a Context descriptor while running.
- File timestamps get updated by backups, packaging, or manual actions.
- Multiple people share management of `appBase` or `configBase`.

In production environments with CI/CD pipelines, many teams choose `autoDeploy=false` and use Manager or controlled rolling deployments. If `autoDeploy` must remain enabled, ensure uploads are complete before placing artifacts in scanned paths and monitor every deployment event.

## 5. Four combinations of deployOnStartup and autoDeploy

The two attributes are independent, yielding four operational modes.

| deployOnStartup | autoDeploy | At Host startup | After Host is running |
|---|---|---|---|
| `true` | `true` | Scans and deploys existing artifacts | Continues scanning; can detect additions/edits/deletions |
| `true` | `false` | Scans and deploys existing artifacts | Does not auto-scan runtime changes; explicit deployment |
| `false` | `true` | Skips startup scan | Can deploy artifacts on subsequent background scan cycles |
| `false` | `false` | Does not auto-scan at startup | Does not auto-scan at runtime; requires explicit deployment |

### 5.1. Combination for development

In local development, `deployOnStartup=true` and `autoDeploy=true` can be convenient because you drop a new WAR into `appBase` and wait for Tomcat to process it.

Drawbacks: automatic redeploys can drop sessions or break in-flight requests; build tools creating intermediate files directly in `appBase` can trigger incomplete deployments.

### 5.2. Combination for production with versioned artifacts

`deployOnStartup=true` and `autoDeploy=false` is often suitable when artifacts are fully prepared before the node starts, such as immutable container images or instances provisioned prior to restart.

Applications are deployed at startup; subsequent changes must go through the pipeline, Manager, or controlled restarts by design.

### 5.3. Combination for admin-command-only deployment

`deployOnStartup=false` and `autoDeploy=false` fits organizations that want every application created by an explicit deployment operation. Ensure the administrative tooling itself deploys required Contexts and that recovery procedures after a restart do not depend on automatic scanning.

## 6. Source discovery and Context naming

Tomcat must determine which web application a WAR, directory, or XML corresponds to.

### 6.1. Deriving context path from artifact name

| Name in appBase or configBase | Common context path |
|---|---|
| `ROOT.war` or `ROOT.xml` | `/` |
| `shop.war` or `shop.xml` | `/shop` |
| `admin#metrics.war` | `/admin/metrics` |
| `shop##v2.war` | `/shop` with deployment version `v2` |

The `#` and `##` conventions serve nested context paths and parallel deployment under Tomcat naming rules. Do not arbitrarily set `path` in a Context descriptor for an auto-deployed application assuming it will override naming rules.

### 6.2. Deployment source precedence

When multiple entries could represent a Context, the Host deployer applies rules to handle Context descriptors, WARs, and exploded directories to avoid deploying the same Context multiple times. In principle, an external XML descriptor can define `docBase`, while WARs and directories are artifact sources.

For example, a Host has:

~~~text
conf/Catalina/localhost/shop.xml
webapps/shop.war
webapps/shop/
~~~

These three entries are not automatically three independent applications. They may belong to the same Context and be affected by how Tomcat picks the primary source, monitors changes, or unpacks again.

In production, clearly determine:

1. Is the Context managed by an external XML?
2. Where is the actual `docBase` located?
3. Is the WAR or directory the primary artifact source?
4. Is `unpackWARs` enabled or disabled?
5. Are there stale files left over from a previous deployment?

Do not modify the WAR, exploded directory, and XML of the same application simultaneously without fully understanding their relationship.

## 7. WARs and exploded directories with unpackWARs

`unpackWARs` controls whether Tomcat unpacks a WAR during deployment.

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="true" />
~~~

### 7.1. unpackWARs=true

A `shop.war` can be unpacked into:

~~~text
webapps/
├── shop.war
└── shop/
    ├── index.html
    ├── WEB-INF/
    │   ├── classes/
    │   ├── lib/
    │   └── web.xml
    └── META-INF/
~~~

The WAR can still be treated as the source artifact. If the WAR changes, Tomcat may redeploy and re-unpack the directory depending on deployment rules. Therefore, do not manually edit files in the exploded directory expecting those edits to survive the next deployment.

### 7.2. unpackWARs=false

Tomcat can serve the application from the WAR without creating the corresponding exploded directory in the usual way. Exact behavior for JSPs, static resources, or resources requiring extraction depends on the implementation.

Changing `unpackWARs` is not a way to trigger reloading running code. The attribute belongs to Host configuration, so when changing Host settings in `server.xml`, a restart is required for the new configuration to be created and applied consistently.

### 7.3. Directory without an accompanying WAR

If only `webapps/shop/` exists containing an unpacked application, it can be a direct deployment source. However, changing a file inside the directory does not always mean redeploying the entire application. You must distinguish resources watched specifically by Tomcat from resources read directly or cached.

## 8. Detecting added, modified, and deleted artifacts

There are three main event classes: a new source appears, an existing source changes, and a source is removed.

| Event | Possible behavior when autoDeploy is enabled | What to check |
|---|---|---|
| New WAR appears in `appBase` | Deploys new Context | Whether context path conflicts with existing apps |
| Deployed WAR is replaced with another build | Redeploys Context | Whether requests/sessions are disrupted and artifact is complete |
| New Context descriptor XML appears | Deploys Context from descriptor | `docBase`, resources, and path |
| Context descriptor XML is modified | Redeploys or recreates Context per version rules | Resources, classloader, and logs |
| Source WAR or descriptor is deleted | May undeploy or switch deployment source | Whether exploded directory or descriptor remains |
| Watched resource changes | May reload Context | Where and how that resource is watched |
| Static file in exploded directory changes | May reflect on subsequent reads | Tomcat, proxy, CDN, and browser caches |
| Class/JAR changes when `reloadable` is off | Should not assume automatic reload | Requires controlled redeploy/reload |

The "Possible behavior" column is intentional: behavior depends on the exact deployment source recognized by the Host, the relationship between WAR/descriptor/directory, and the Tomcat version. Do not treat this table as a guarantee for every individual file.

### 8.1. Why do timestamps matter?

Tomcat needs a signal to determine that a resource has changed. File modification times and resource metadata are part of detection.

Operations that can make checks confusing:

- Overwriting a file while preserving its old timestamp.
- Syncing files over a filesystem with coarse timestamp resolution.
- Writing a WAR in multiple steps.
- Build tools updating file metadata in unexpected ways.
- Multiple deployment sources pointing to the same Context.

When suspecting misdetection, inspect the artifact's timestamp, size, and checksum alongside `HostConfig` logs. Do not just look at the filename and assume the new version is running.

## 9. Distinguishing deploy, reload, redeploy, and restart

These operations differ in scope and consequence.

| Operation | Meaning | Typical scope of impact |
|---|---|---|
| Deploy | Creates and starts a Context from an application source | One web application |
| Reload | Stops and restarts an existing Context, recreating the web app lifecycle | One web application |
| Redeploy | Removes and redeploys a Context from a deployment source | One web application/artifact |
| Undeploy | Removes a Context from the Host; may alter deployment files depending on tool | One web application |
| Restart Tomcat | Stops and recreates the JVM/server instance | All applications in the instance |

### 9.1. Reload when application configuration needs refreshing

Reload can reinitialize Servlets, Filters, Listeners, and the Context classloader, as well as reread application resources according to lifecycle. It can be triggered via Manager or via a resource watched by Tomcat for reloads.

Reload does not replace deploying a new WAR when source artifacts and deployment metadata have changed and release control is required.

### 9.2. Redeploy when a WAR or descriptor changes

Redeploy is appropriate when replacing an artifact, Context descriptor, or deployment metadata. It can create a new Context and discard the old Context. This affects in-memory sessions, async tasks, WebSockets, and web-application-scoped resources.

### 9.3. Restart when Server configuration changes

Changing `Server`, `Service`, `Connector`, `Engine`, or `Host` components in `server.xml` typically requires restarting Tomcat. Changing `deployOnStartup` or `autoDeploy` in this file also requires the appropriate startup/configuration lifecycle for changes to take effect.

Do not expect the Host to detect edits to `server.xml` and update running flags automatically.

## 10. WatchedResource and Context reload mechanisms

Tomcat can monitor resources specified by a Context. For example, a Context descriptor can declare:

~~~xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
    <WatchedResource>WEB-INF/tomcat-web.xml</WatchedResource>
</Context>
~~~

Paths in the example are relative to the web application. When monitoring is configured appropriately and the Host is running automatic checks, changing a watched resource can trigger a Context reload.

### 10.1. WatchedResource is not an arbitrary file watcher

Do not add every business file to `WatchedResource` expecting "hot refresh." Reload means stopping and restarting the Context, not mutating values directly on running objects.

Distinguish:

- File changes and application re-reads via API/config service: **runtime refresh** designed by the application.
- Tomcat detects a `WatchedResource` change and reloads the Context: **lifecycle reload**.
- Source WAR or Context descriptor changes: typically **deployment/redeployment**.
- JVM/Server configuration changes: typically requires **restart**.

### 10.2. Context reloadable

The `reloadable` attribute lets Tomcat monitor class and JAR changes in `WEB-INF/classes` and `WEB-INF/lib`:

~~~xml
<Context reloadable="true" />
~~~

This is useful in development, but incurs overhead and can cause unexpected Context reloads when files change. In production, `reloadable="false"` (or the default) is normally set and versioned artifacts are released.

`reloadable` is not equivalent to `autoDeploy`:

| Attribute | Scope | Purpose |
|---|---|---|
| `autoDeploy` | Host | Monitors deployment sources while the Host runs |
| `deployOnStartup` | Host | Scans deployment sources at startup |
| `reloadable` | Context | Monitors certain application classes/JARs |
| `WatchedResource` | Context | Specifies resources that can trigger a reload |
| `unpackWARs` | Host | Determines how WARs are unpacked |

## 11. Embedded Context XML and deployXML/copyXML

A WAR can contain:

~~~text
shop.war
└── META-INF/
    └── context.xml
~~~

Tomcat enforces policies on accepting embedded descriptors inside artifacts.

- `deployXML` relates to whether Tomcat uses the embedded Context XML inside a web application.
- `copyXML` controls copying the embedded Context XML to the Host configuration location when appropriate.

These two attributes differ from `autoDeploy` and `deployOnStartup`. A Host can enable deployment scanning while enforcing a policy restricting embedded XML descriptors.

### 11.1. Why must embedded descriptors be controlled?

Context XML can reference JNDI resources, file paths, Session Manager configuration, or components affecting the application. Allowing arbitrary artifacts to supply these configurations enables WAR creators to unintentionally impact the server environment.

Therefore:

1. Decide whether embedded Context XMLs are permitted.
2. Ensure all WAR sources are built and approved from trusted pipelines.
3. Separate environment-dependent resources and secrets from artifacts where appropriate.
4. Understand the relationship between embedded XML and descriptors copied to `configBase`.
5. Check deployment logs to verify which descriptor is actually effective.

Editing `META-INF/context.xml` inside a WAR does not guarantee Tomcat uses the new version if an external Context or a copied version is the active configuration source.

## 12. WAR release workflow when autoDeploy=true

Automatic deployment is convenient but creates the risk of detecting incomplete files. The workflow must prevent the Host from scanning an artifact still being written.

### 12.1. Do not copy a partial WAR into appBase

Dangerous example:

~~~bash
cp /build/orders.war /srv/tomcat/webapps/orders.war
~~~

If `autoDeploy=true`, Tomcat may check while the file is being copied; depending on timing and filesystem, deployment can encounter an incomplete artifact. Consequences include ZIP errors, extraction failures, or unintended redeploys.

### 12.2. Prepare outside scanned directories

A safer workflow:

1. Build the WAR and run archive validation.
2. Compute the SHA-256 of the approved artifact.
3. Copy the artifact to a staging area not scanned by the Host.
4. Verify the checksum on the target server.
5. Remove the node from the load balancer if needed.
6. Move/rename the complete artifact into the deployment location using an atomic operation where supported by the filesystem.
7. Monitor `HostConfig` logs, Context startup, and application health.
8. Return the node to traffic once all checks pass.

Atomic rename is guaranteed only under specific conditions, usually when source and destination are on the same filesystem. Do not assume copy operations over network shares or across two volumes are atomic.

### 12.3. Versioned artifacts

When using Tomcat's parallel deployment, the WAR filename can include a version, such as `orders##20261128.war`. This supports multiple Context versions on the same context path and helps transition new requests.

It does not automatically solve database migrations, session formats, or client compatibility. You must test how sessions bind to versions and when old versions are retired.

## 13. Release workflow when autoDeploy=false

In tightly controlled environments, pipelines can disable runtime auto-deploy and use explicit deployment.

### 13.1. Manager text API

If Tomcat Manager is installed and proper permissions are configured, the admin API allows deploying WARs. Example endpoint:

~~~text
/manager/text/deploy?path=/orders&update=true
~~~

`update=true` allows replacing an existing application via Manager. Endpoint usage, Manager roles, and upload paths must match the Tomcat version and the instance's security configuration.

Other common operations:

~~~text
/manager/text/list
/manager/text/reload?path=/orders
/manager/text/undeploy?path=/orders
~~~

- `list` inspects deployed applications.
- `reload` restarts an existing Context.
- `undeploy` removes the application; depending on the deployment method and source, it may delete deployed files.

Do not use `undeploy` casually for experimentation in production. Always know which artifacts are managed by Manager and have a rollback artifact before removing one.

### 13.2. Restricting Manager permissions

Tomcat Manager is a powerful administrative surface. You must:

- Restrict access to management networks.
- Use TLS and proper authentication.
- Grant only the appropriate role for text API management.
- Avoid storing administrative passwords in shell history or CI logs.
- Audit who or which pipeline deployed which version.
- Prevent two pipelines from operating on the same Context concurrently.

Setting `autoDeploy=false` does not disable Manager deployment; they are separate mechanisms.

### 13.3. Startup-based deployment

For immutably packaged instances, another workflow is assembling the image or complete application directory before Tomcat starts, enabling `deployOnStartup=true`, and starting the instance. When a new release is needed, spin up new nodes and shift traffic via rolling rollout.

This ensures each node runs the exact tested artifact set and avoids modifying live application directories.

## 14. Consequences for requests, sessions, and resources

Every reload/redeploy impacts the application even while the Tomcat JVM keeps running.

### 14.1. In-flight requests

Synchronous requests currently being processed may be interrupted or fail. WebSocket, long polling, and asynchronous processing connections may be closed. If deployment occurs automatically without traffic draining, clients may see 5xx errors or connection resets.

Best practices:

- Stop sending new requests to the node.
- Drain connections within a measured timeout.
- Set timeouts for requests and dependencies.
- Deploy one node at a time when multiple replicas exist.
- Verify health and error rates after each deployment.

### 14.2. Sessions

Sessions may be lost or restored depending on the session manager, persistence/replication, and attribute serializability. Do not assume auto-redeploy always preserves sessions.

If the system requires user-level zero downtime, verify:

- Session cookies and route affinity.
- Session recovery or sharing capability.
- Session schema compatibility between versions.
- WebSocket reconnection.
- Idempotency of requests that might be retried.
- Data compatibility when multiple application versions run simultaneously.

### 14.3. Classloader and thread leaks

Reload/redeploy creates a new application lifecycle. Threads, schedulers, JDBC connections, or `ThreadLocal`s that are not cleaned up can retain references to the old classloader, causing memory leaks across repeated deployments.

Applications must perform cleanup via `ServletContextListener.contextDestroyed()`, `Servlet.destroy()`, or framework lifecycles, and ensure tasks honor interruption.

## 15. Inspecting the active server configuration

Before concluding a change "was not auto-deployed," verify the actual configuration.

### 15.1. Identify the instance and Host

Record:

- `CATALINA_HOME` and `CATALINA_BASE`.
- The Engine/Host serving the request.
- The active `appBase`, even if it is not `webapps`.
- `deployOnStartup`, `autoDeploy`, and `unpackWARs`.
- Primary Context source: external XML, WAR, or directory.
- Actual `docBase` and context path.
- Whether Manager, pipelines, or other operators also have deploy access.

One server can run multiple Tomcat instances or multiple Hosts, so editing the wrong `appBase` will not affect the application users are accessing.

### 15.2. Check logs

Logs to inspect, depending on logging configuration:

- Catalina log or service stdout/stderr.
- `HostConfig` deployment logs.
- Application logs during Context start/stop.
- Servlet, Filter, Listener, or JNDI errors.
- WAR unpacking, archive, classloading, and resource errors.

Look for event sequences showing Tomcat deploying a WAR, deploying a directory, deploying a descriptor, reloading, or undeploying. Correlate timestamps with artifact modifications and request states.

### 15.3. Verify the exact binary

Do not just look at the filename `orders.war`. Check the WAR's SHA-256, the version exposed by the application, and the build revision recorded in the manifest or metadata. If the Context is deployed from an exploded directory, identify the source artifact that created that directory.

If a new WAR is present yet responses still reflect the old version, check the actual Context, logs, proxy caches, routing, and whether requests are hitting another node.

## 16. Troubleshooting common scenarios

| Symptom | Possible cause | Verification / resolution |
|---|---|---|
| WAR present at startup but not deployed | `deployOnStartup=false`, wrong `appBase`, faulty artifact | Check effective Host, Manager list, and startup logs |
| New WAR copied with no change | `autoDeploy=false` or deployment source not scanned | Check Host flags, artifact path, and explicit deploy commands |
| `deployOnStartup=false` yet app still appears | `autoDeploy=true` scanned after startup | Check deploy timestamps in logs and both flags |
| App restarts unexpectedly at runtime | WAR, Context XML, or watched resource changed | Check `HostConfig` logs, timestamps, and sync scripts |
| Edited `server.xml` but Connector unchanged | Host auto-deploy does not apply to bootstrap configs | Perform controlled restart after validating config |
| WAR replaced but old classes still run | Wrong artifact edited, Context deployed from another XML `docBase`, requests routed to another node | Identify `docBase`, checksum, version endpoint, and routing |
| Exploded directory lost manual edits | WAR redeployed/re-unpacked | Do not edit exploded output; edit source and release a new WAR |
| WAR reports ZIP error on deploy | Partial file copy or corrupted archive | Check `unzip -t`, checksum, and atomic promotion workflow |
| Two sources represent one app | Unclear relationship among external XML, WAR, and directory | Identify canonical source and avoid duplicate Contexts |
| Edited `web.xml` but no reload | `autoDeploy` or watched resource not behaving as expected | Check `HostConfig`/Context config and trigger explicit reload |
| JAR replacement does not trigger reload | `reloadable=false` and file is outside active watch mechanisms | Redeploy a versioned WAR |
| Sessions lost after redeploy | No compatible persistence/replication or requests interrupted | Check session manager, draining, and rollout |
| WAR deploys but API errors occur | Context start does not mean application works | Run smoke tests, check JNDI, connection pool, logs, and readiness |
| Manager deploy succeeds but `autoDeploy` interferes | Two mechanisms manipulating the same app source | Choose one management workflow and unify artifact ownership |

## 17. Lab: observing deployOnStartup and autoDeploy

Perform this in a local or staging Tomcat dedicated to learning. Do not test against a Context serving production traffic.

### Step 1: Prepare a small application

Build `demo.war` with a `/demo/version` endpoint returning versions like `v1` or `v2`. Clearly log web application initialization and destruction events using a `ServletContextListener`.

Prepare the files:

~~~text
lab/
├── demo-v1.war
└── demo-v2.war
~~~

Verify both WARs are readable and identify each version by checksum.

### Step 2: Deploy only at startup

Configure the Host:

~~~xml
<Host name="localhost"
      appBase="webapps"
      unpackWARs="true"
      deployOnStartup="true"
      autoDeploy="false" />
~~~

Place `v1` as `webapps/demo.war` before starting Tomcat. Start it and verify `/demo/version` returns `v1`.

Replace the WAR with `v2` while Tomcat is running per the lab procedure. Observe that the Host does not auto-scan at runtime because `autoDeploy=false`. After restarting, startup deployment can pick up `v2`. Record logs and change timestamps.

### Step 3: Enable autoDeploy

Change the Host configuration to `autoDeploy=true` and restart to apply the new setting. Replace WAR `v1` with `v2` using a safe lab operation.

Observe:

- Log indicating WAR change detection.
- Timestamps when the Context stops and restarts.
- Response from `/demo/version`.
- Affected requests and downtime duration.

Do not assume detection is instantaneous or has a fixed delay.

### Step 4: Test the autoDeploy-only combination

Set `deployOnStartup=false` and `autoDeploy=true`, then restart Tomcat with `demo.war` already in `appBase`. Observe the Host skipping the startup deploy pass while picking up the artifact during a subsequent background check cycle.

Record the startup timestamp, deploy timestamp, and version response.

### Step 5: Test WatchedResource and reloadable

In an isolated lab, configure `WatchedResource` for `WEB-INF/web.xml` or `reloadable=true` to monitor classes/JARs. Modify the exact resource according to lab instructions.

Compare logs and behavior with replacing a WAR:

- Replacing a WAR generally follows the deployment path.
- Modifying a watched resource can trigger a Context reload.
- Modifying classes/JARs is only monitored according to `reloadable` rules and environment.

Restore `reloadable=false` after the lab and avoid leaving it enabled unintentionally in production.

### Step 6: Record results

| Experiment | deployOnStartup | autoDeploy | Change | Observed result |
|---|---|---|---|---|
| A | `true` | `false` | WAR present before startup | Record log and version |
| B | `true` | `false` | Replace WAR while running | Record whether redeploy occurred |
| C | `true` | `true` | Replace WAR while running | Record redeploy timestamp |
| D | `false` | `true` | WAR present before startup | Record background scan timestamp |
| E | As configured | `true` | Modify watched resource | Record actual reload/redeploy |

Base conclusions on the logs and Context state of the tested Tomcat version, not solely on whether the endpoint returns new data.

## 18. Production deployment checklist

### Before release

- [ ] Identify the exact Tomcat instance, Host, and `appBase`.
- [ ] Confirm `deployOnStartup` and `autoDeploy` match policy.
- [ ] Identify the single artifact source for the Context: WAR, directory, or XML + `docBase`.
- [ ] Verify checksum, Java/Tomcat compatibility, and WAR integrity.
- [ ] Check `unpackWARs`, `deployXML`, `copyXML`, `WatchedResource`, and `reloadable` where used.
- [ ] Ensure no other watcher or pipeline unintentionally touches the same Context.
- [ ] Prepare health checks, logs, metrics, and rollback artifacts.

### During release

- [ ] Upload the complete WAR outside auto-scanned directories before promotion.
- [ ] Drain traffic if deployment affects in-flight requests.
- [ ] Monitor deploy/reload/redeploy events in logs.
- [ ] Verify exact context path, `docBase`, and build revision.
- [ ] Do not touch the WAR and exploded directory simultaneously.
- [ ] Roll out one node at a time when multiple replicas exist.

### After release

- [ ] Check Manager list or equivalent observation tool.
- [ ] Check version endpoint, health/readiness, and critical business flows.
- [ ] Monitor HTTP 5xx, latency, sessions, thread pool, and connection pool.
- [ ] Ensure no unexpected repeated deployments occur.
- [ ] Record the actual artifact checksum and deployment timestamp.
- [ ] Retain the old artifact along with a verified rollback procedure.

## 19. Expected learning outcomes

After this lesson, learners should be able to:

- Explain the difference between `deployOnStartup` and `autoDeploy`.
- Predict the basic behavior of the four `true`/`false` combinations.
- Identify `appBase`, Context descriptors, `docBase`, WARs, and exploded directories.
- Distinguish deploy, reload, redeploy, undeploy, and Tomcat restart.
- Understand the scope of `WatchedResource`, `reloadable`, `unpackWARs`, `deployXML`, and `copyXML`.
- Analyze why a file change is or is not detected.
- Avoid unintended redeploys when copying WARs and operating `autoDeploy=true`.
- Build an explicit release workflow using Manager, staging, rolling deployment, and rollback.
- Use logs, checksums, build revisions, and health checks to verify the served version.

## References

- [Apache Tomcat 10.1 – Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `autoDeploy`, `deployOnStartup`, `appBase`, and Host policies.
- [Apache Tomcat 10.1 – Automatic Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): deployment sources and behavior when artifacts change.
- [Apache Tomcat 10.1 – Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `reloadable`, `WatchedResource`, and Context descriptors.
- [Apache Tomcat 10.1 – Manager App HOW-TO](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): deploy, reload, list, and undeploy operations.
- [Apache Tomcat 10.1 – Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/): packaging and organizing web applications.

**Operational principle:** `deployOnStartup` governs the scan when the Host starts; `autoDeploy` governs checks while the Host is running. You must also examine deployment sources, watched resources, and actual administrative mechanisms to determine which changes trigger reload, redeploy, or require a restart. In production, prioritize verified artifacts, clear ownership, and controlled rollouts.
