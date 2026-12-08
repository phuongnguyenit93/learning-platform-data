# Avoiding Conflicts Between Same-Named WARs, Directories, and Descriptors

## 1. Why can deployment conflicts occur?

In Apache Tomcat, a web application can be represented simultaneously by a WAR file, an unpacked content directory, and an XML Context descriptor. When these items share the same name, they can be **valid representations of a single Context**, yet they can also cause source confusion, duplicate Contexts, serving stale builds, or unintended reloads/redeploys.

For example, a Tomcat instance has:

~~~text
$CATALINA_BASE/
├── conf/Catalina/localhost/
│   └── orders.xml
└── webapps/
    ├── orders.war
    └── orders/
        ├── META-INF/
        ├── WEB-INF/
        └── index.jsp
~~~

You cannot conclude solely from the file listing that Tomcat created three applications. If the Host sets `unpackWARs=true`, `orders/` may simply be Tomcat's unpacked output of `orders.war`, and `orders.xml` may be the configuration for that very `/orders` Context. Real risk arises when **these sources are managed by different processes or point to different contents**.

To operate safely, an operator must answer: Where is the Context path derived from, is content served from the WAR or which directory, which descriptor is effective, who updates the artifact, and will a change trigger a reload or a redeploy?

## 2. Distinguishing the three deployment objects

| Component | Example | Role | What to control |
|---|---|---|---|
| WAR | `webapps/orders.war` | Packaged application artifact containing `WEB-INF`, Java classes, libraries, and resources | Name, version, checksum, and release source |
| Application directory | `webapps/orders/` | Application resource tree, either unpacked by Tomcat or deployed standalone | Source creating the directory, write permissions, and sync with WAR |
| Context descriptor | `conf/Catalina/localhost/orders.xml` | XML configuring a Context; can specify `docBase`, `Resource`, `Manager`, `Loader` | Filename, location, and precedence over packaged descriptor |
| Packaged descriptor | `META-INF/context.xml` inside WAR | Context config bundled with the artifact | `deployXML`/`copyXML` policy and external configs |
| Default configuration | `conf/context.xml` | Baseline config for Contexts in the instance | Do not confuse with `/orders`-specific descriptor |

The WAR answers **what content to deploy**. The directory is one way Tomcat accesses that content. The Context descriptor answers **under which Context configuration the app runs**. They are not three independent application layers.

A Host can have many Contexts. Two different Hosts can also both have Context `/orders` without conflict, because each Host has its own application namespace. Conflicts occur within a single Host and a specific context path.

## 3. Context path derived from filenames

When a Host automatically deploys applications, Tomcat derives the context name/path from the WAR, directory, or Context descriptor filename by convention. Example:

| Artifact or descriptor name | Served context path | Meaning |
|---|---|---|
| `ROOT.war` | `/` | App at Host root, empty internal context path |
| `orders.war` | `/orders` | App at `/orders` |
| `orders/` | `/orders` | Application directory of the same name |
| `orders.xml` | `/orders` | Context descriptor matching `/orders` |
| `admin#reports.war` | `/admin/reports` | `#` convention denotes nested context path |
| `orders##v2.war` | `/orders` | Version `v2` under parallel deployment |

For example, `webapps/order-service.war` normally creates Context `/order-service`. If a reverse proxy forwards `/orders` to Tomcat, users may receive 404 even though the WAR deployed successfully.

Do not fix an artifact naming mistake by adding an inconsistent `path` attribute to the Context descriptor. Under automatic deployment, the context path is derived from the artifact/descriptor name; the durable fix is standardizing naming and routing conventions.

For `ROOT`, the special name `ROOT.war` or directory `ROOT/` represents the root Context. If another `ROOT` app coexists alongside `/orders`, they are two separate Contexts and can run together.

## 4. CATALINA_BASE, appBase, configBase, and docBase

Four concepts determine where Tomcat locates applications:

- **CATALINA_HOME**: Tomcat installation directory containing shared binaries and libraries.
- **CATALINA_BASE**: configuration, logs, `webapps`, `work`, and `temp` of a specific instance.
- **Host appBase**: directory Tomcat scans for WARs or application directories, usually `webapps` under `CATALINA_BASE`.
- **Host configBase**: location of Context descriptors, usually `conf/<engine-name>/<host-name>`, such as `conf/Catalina/localhost`.
- **Context docBase**: actual location of application content, either a WAR or directory, inside or outside `appBase` depending on the model.

Example:

~~~text
/opt/tomcat/                              # CATALINA_HOME
/srv/tomcat/instance-a/                  # CATALINA_BASE
├── conf/
│   ├── server.xml
│   └── Catalina/
│       └── shop.example.com/
│           └── orders.xml             # configBase
├── webapps/                             # appBase
│   └── ROOT.war
├── logs/
├── work/
└── temp/
~~~

One machine can run multiple instances sharing `CATALINA_HOME` with distinct `CATALINA_BASE` directories. Therefore, inspecting files in the shared installation directory is not enough to determine where a running instance loads its applications. Check the service configuration and the `CATALINA_BASE` path of the actual Java process.

When using an external descriptor specifying `docBase`, place the artifact outside `appBase` to prevent Tomcat from also auto-discovering a WAR or directory with the same content under other rules.

## 5. Same-named WAR and directory: when is it valid?

Suppose:

~~~text
webapps/
├── orders.war
└── orders/
    ├── WEB-INF/
    └── META-INF/
~~~

If `unpackWARs=true`, Tomcat can automatically unpack `orders.war` into `orders/`. These two items normally form a **Tomcat-managed pair for the same Context**. This is not inherently a sign of duplicate deployment.

Dangerous situations include:

1. One pipeline releases a new WAR while another pipeline copies an `orders/` directory built from an old version.
2. An operator edits classes, JSPs, or configs directly in the unpacked directory, and later Tomcat redeploys from the WAR and overwrites the changes.
3. A sync tool or antivirus alters timestamps, file locks, or contents in a location watched by `HostConfig`.
4. One party deletes the WAR while another expects the unpacked directory to persist across the next restart.
5. Two teams share the same context path without rules on who owns the deployment source.

Safe rule: if you choose **WAR as the release artifact**, treat the unpacked directory as container-managed output. Never edit the unpacked directory manually in production. To fix the app, edit source, rebuild the WAR, deploy, and verify status.

Conversely, if deploying via a standalone application directory, use a complete directory and avoid placing an unnecessary WAR with the same base name. Establish clear update and rollback workflows for that directory.

## 6. External Context descriptor as a separate config source

An external Context descriptor typically resides at:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Example:

~~~xml
<Context docBase="/srv/releases/orders/orders-20261128.war">
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_SECURE_CONFIGURATION" />
</Context>
~~~

The descriptor named `orders.xml` defines Context `/orders`. The `docBase` attribute points to a WAR **outside `appBase`**. Production configuration must inject credentials via a secret manager or suitable property replacement; the example contains no real credentials.

This model keeps WARs as immutable versioned artifacts while the descriptor selects which build is active. Whenever changing `docBase`, verify the target file exists, matches its checksum, and is readable by the Tomcat user.

**Double deployment risk:** if an external descriptor points to a WAR inside `appBase` whose filename or context path does not match, Tomcat may still auto-discover that WAR by its own name and create a second Context. Prevent two deployment mechanisms from discovering the same content. With an external descriptor specifying an explicit `docBase`, placing `docBase` outside `appBase` is the cleanest model to control.

Do not declare duplicate Context paths across both `server.xml` and `configBase` without strict governance. Configuring Contexts inside `server.xml` is also harder to update flexibly in normal deploy pipelines.

## 7. META-INF/context.xml, deployXML, and copyXML

A WAR can carry an embedded Context descriptor:

~~~text
orders.war
├── META-INF/
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
~~~

Tomcat has policies for handling packaged Context descriptors depending on Host settings and version. Two relevant attributes are:

| Attribute | Role | Risk if misunderstood |
|---|---|---|
| `deployXML` | Controls processing of application-packaged descriptors | Libraries or apps expect the descriptor to take effect, yet it is ignored |
| `copyXML` | Allows copying the packaged descriptor to `configBase` under matching conditions | The copied descriptor may stay in effect even after the WAR changes |

For example, the first WAR had `META-INF/context.xml` pointing to datasource A. If Tomcat copied it to `conf/Catalina/localhost/orders.xml`, and developers later deploy a new WAR containing datasource B, the external config may keep the app on datasource A. Looking solely at the new WAR while ignoring the external descriptor leads to misdiagnosis.

When encountering this, inspect both sources and deployment logs to see which descriptor is actually active. Never delete the external XML without verifying whether it is intentionally managed.

Another critical point: `deployXML`, `copyXML`, and `unpackWARs` do not replace filesystem permissions. Grant write access on descriptors and artifacts only to authorized personnel or pipelines.

## 8. deployOnStartup, autoDeploy, and unpackWARs

Several Host attributes directly affect the deployment lifecycle:

| Attribute | Function | Operational consequence |
|---|---|---|
| `deployOnStartup` | Checks and deploys applications when the Host starts | Artifacts can be loaded on Tomcat restart |
| `autoDeploy` | Watches application changes while the Host runs | Can trigger reload/redeploy at runtime |
| `unpackWARs` | Decides whether to unpack WARs into directories | Both WAR and same-named directory may be visible |
| `deployXML` | Policy for accepting packaged Context descriptors | Affects Context metadata inside WARs |
| `copyXML` | Policy for copying Context descriptors to `configBase` | May leave configuration outside the artifact |

Example Host for controlled deployment:

~~~xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host
        name="shop.example.com"
        appBase="webapps"
        unpackWARs="true"
        deployOnStartup="true"
        autoDeploy="false" />
</Engine>
~~~

With `autoDeploy=false`, copying a new WAR into `appBase` is **not sufficient** to guarantee the running application updates. You need a redeploy/restart mechanism per your workflow. With `autoDeploy=true`, the system reacts to file changes, making it even more important never to write incomplete artifacts directly into watched locations.

Do not assume a simplistic precedence rule like "WAR always wins over directory" in every situation. `HostConfig` applies rules across descriptors, WARs, directories, and watched resources; exact behavior depends on version, artifact name, `docBase` path, and prior state.

## 9. Distinguishing deploy, reload, redeploy, and undeploy

| Operation | What happens | Impact to evaluate |
|---|---|---|
| Deploy | Creates a Context from an artifact/descriptor | Application begins initializing and serving |
| Reload | Reloads part of the Context lifecycle and app components | Listeners, Servlets, and classloader may be recreated |
| Redeploy | Removes old deployment and deploys from chosen source | May disrupt requests and sessions |
| Undeploy | Removes Context from Host | Application URL is no longer served |

Editing a file in `WEB-INF/classes`, swapping a WAR, or editing a descriptor can trigger different actions under change-tracking rules. Never assume any manual edit inside an unpacked WAR directory equals releasing a new version.

If the application keeps `HttpSession` in memory, reload/redeploy can affect sessions. If session persistence or replication is enabled, verify the mechanism and cross-version compatibility. In production, enforce readiness/draining before changing a node receiving traffic.

## 10. Valid combinations vs. risky combinations

| Artifact combination | Assessment | Action |
|---|---|---|
| `orders.war` with Tomcat-unpacked `orders/` | Normally valid | Treat WAR as source; do not edit directory directly |
| Standalone `orders/` only | Valid if intentional | Manage directory via an explicit pipeline |
| `orders.xml` pointing to WAR outside `appBase` | Valid and easy to control | Descriptor serves as authoritative `docBase` selector |
| `orders.xml` pointing to differently named WAR inside `appBase` | Prone to double deploy | Move `docBase` outside `appBase` or unify sources |
| External `orders.xml` alongside `META-INF/context.xml` in WAR | Can be valid, prone to config drift | Verify effective descriptor and `copyXML` |
| `orders.war` and `orders##v2.war` | May be intentional parallel deployment | Check versions and session behavior |
| `ROOT.war` and `orders.war` | Two distinct Contexts | Verify routing per URL |
| Two pipelines updating `orders.war`/`orders/` | Ownership conflict | Assign one pipeline to own the Context |

When same-named files appear, first verify **their relationship to one another**. Deleting `orders/` while Tomcat runs can have different consequences depending on deployment settings; deleting an external descriptor can strip the application's `Resource` definitions.

## 11. Parallel deployment with `##`

Tomcat supports multiple versions of an application sharing the same context path:

~~~text
webapps/
├── orders##20261101.war
└── orders##20261128.war
~~~

These two WARs represent parallel versions of `/orders`. Tomcat routes requests/sessions to the appropriate build via parallel deployment. This is an official capability, not a duplicate-Context error.

However, running two versions in parallel adds requirements:

- Both builds must remain compatible with the database schema or migrations while coexisting.
- Sessions existing on the old build are not guaranteed to be readable by the new build.
- Background jobs and event consumers must avoid duplicating tasks or mishandling incompatible data.
- A plan must exist to retire the old build once transition completes.

Do not use `##` names when the goal is simply replacing a single WAR. If adopting parallel deployment, treat it as a tested release strategy with explicit versioning policies.

## 12. Choosing one authoritative deployment source

Three common models:

### Model A: WAR in appBase

~~~text
webapps/
└── orders.war
~~~

Let Tomcat manage unpacking if `unpackWARs=true`. The release pipeline manages only the WAR; the unpacked directory is not edited directly. This is simple for apps needing no external Context descriptor.

### Model B: Direct directory deployment

~~~text
webapps/
└── orders/
    └── WEB-INF/
~~~

The pipeline manages the entire application directory tree. Avoid placing a redundant `orders.war` alongside it without clear need. Releases should assemble a complete directory tree rather than copying piecemeal while `autoDeploy` is watching.

### Model C: External descriptor + external docBase

~~~text
conf/Catalina/localhost/orders.xml
/srv/releases/orders/orders-20261128.war
~~~

The descriptor selects which WAR version loads; the artifact stays outside `appBase` so auto-discovery does not spawn unexpected Contexts. Suitable when separating environment configuration or managing versioned release directories.

Common thread across all three models: **each Context should have one clearly managed deployment source**. Never let a WAR pipeline, a directory-sync script, and manual XML edits all compete to define production content.

## 13. Safe release workflow

A typical deployment workflow includes:

1. **Build an immutable WAR:** fixed version, recorded SHA-256 checksum, test results, and dependency info.
2. **Inspect active config:** confirm exact `CATALINA_BASE`, Host, `appBase`, `configBase`, `docBase`, and `autoDeploy` state.
3. **Inventory old artifacts:** WAR, unpacked directory, external descriptor, and `META-INF/context.xml` inside the WAR if any.
4. **Back up for rollback:** save the previous artifact and descriptor; back up business data separately.
5. **Deliver complete WAR to deployment location:** stage outside watched directories and promote in a controlled step, avoiding direct partial copies.
6. **Trigger deploy/redeploy/restart:** per Tomcat policy, without assuming a file change automatically takes effect.
7. **Verify:** `HostConfig` logs, health/readiness, build identifier, HTTP statuses, and key dependencies.
8. **Monitor and roll back:** watch 404/500/503 errors, latency, sessions, heap, and resources until the new build stabilizes.

In multi-node setups, drain traffic and update nodes sequentially. Redeploying all nodes simultaneously disrupts in-memory sessions and in-flight requests. Behind a reverse proxy, confirm the proxy targets the right Host/port/backend before concluding Tomcat failed to load the WAR.

Atomic file moves are guaranteed only under specific filesystem conditions and replacement methods; do not assume every copy/rename is atomic across every operating system.

## 14. Inspecting the filesystem of the right instance

Suppose `CATALINA_BASE` is `/srv/tomcat/instance-a`. To inspect sources for Context `/orders`:

~~~bash
ls -lah /srv/tomcat/instance-a/webapps/
ls -lah /srv/tomcat/instance-a/conf/Catalina/localhost/

find /srv/tomcat/instance-a/webapps -maxdepth 1 \
  -name 'orders*' -print

find /srv/tomcat/instance-a/conf/Catalina/localhost \
  -maxdepth 1 -name 'orders*.xml' -print
~~~

If a WAR exists, inspect its internal structure and metadata:

~~~bash
jar tf /srv/tomcat/instance-a/webapps/orders.war \
  | grep -E '^(META-INF/context.xml|WEB-INF/web.xml|WEB-INF/lib/)'
sha256sum /srv/tomcat/instance-a/webapps/orders.war
~~~

If an external `orders.xml` exists, read `docBase` and verify the target WAR/directory actually exists. Do not compare filenames alone; compare checksums and build identifiers to confirm the exact version. Never delete directories, WARs, or descriptors before confirming which source is authoritative.

Paths shown are examples; substitute the actual paths of your running service.

## 15. Using HostConfig logs to trace deployment sources

Tomcat typically logs deployment events in Catalina logs, which may include operations such as `deployWAR`, `deployDirectory`, `deployDescriptor`, `reload`, or `undeploy`. Logger names and details vary by version and logging configuration.

Example:

~~~bash
grep -Ei 'HostConfig|orders|deploy|reload|undeploy' \
  /srv/tomcat/instance-a/logs/catalina*.log
~~~

Questions to answer from logs:

- Which artifact or descriptor was discovered first?
- Which Context was created, on which host/path?
- Did one or multiple reloads/redeploys occur after the file changed?
- Were there errors loading the WAR, listeners, JNDI Resources, or Servlets?
- Do event timestamps match the release pipeline?

Seeing both `deployWAR` and `deployDirectory` in logs does not immediately confirm an error. Read the full sequence of events around that timestamp and cross-check against `unpackWARs`.

Test backend endpoints directly to rule out DNS/proxy effects:

~~~bash
curl -i -H "Host: shop.example.com" \
  http://127.0.0.1:8080/orders/health
~~~

HTTP 200 shows the endpoint responds, but does not prove it is the right build. In production, expose an internal build identifier or deployment metric to verify the running version.

## 16. Common errors and resolution

| Symptom | Potential cause | Investigation path |
|---|---|---|
| Old version still runs after deploy | Not redeployed, descriptor still points to old WAR, or proxy routes to wrong node | Check `autoDeploy`, `docBase`, checksum, and actual backend |
| Duplicate Context reported or app appears under two paths | Descriptor and artifact in `appBase` create two deploy sources | Inventory Context names, `docBase`, and `configBase` |
| Unpacked directory changes after restart | Tomcat re-unpacked from the WAR | Never edit unpacked dir; edit source and build WAR |
| Descriptor inside WAR changed but config stayed the same | Pre-existing external descriptor or `copyXML` | Compare `configBase` and `META-INF/context.xml` |
| `/orders` returns 404 despite deploy success | WAR has another name, Context failed to load, or wrong mapping | Check artifact name, deploy logs, and Context path |
| Repeated redeploys for no clear reason | Files synced/written continuously with `autoDeploy=true` | Check timestamps, pipelines, and `HostConfig` logs |
| Subset of users stays on old build | Parallel deployment pins old version by session | Check `##` WARs and session policy |
| Datasource fails after restart | Descriptor or `docBase` pulled from wrong environment | Check `CATALINA_BASE`, `Resource`, and startup logs |
| Only one node serves the old build | Rollout out of sync across instances | Check version manifests and each backend individually |

To pinpoint mistakes quickly, follow the sequence: **instance → Host → context path → configBase → docBase → WAR/directory → HostConfig logs → actual endpoint**. This order separates deployment mistakes from Servlet or reverse proxy bugs.

## 17. Sessions, readiness, and redeploy impact

Reload or redeploy can swap the classloader and application lifecycle; in-memory `HttpSession` state may be affected depending on the Session Manager. Do not assume logins, carts, or background tasks always survive a WAR replacement.

Safe workflow under traffic:

1. Mark the instance not ready for new requests.
2. Wait for the load balancer to remove the instance from the pool and drain in-flight requests.
3. Deploy/redeploy the target Context per procedure.
4. Wait for bootstrap, datasources, caches, and health/readiness to pass.
5. Verify the build identifier before returning the instance to the pool.

If using parallel deployment, test sessions and data compatibility across both versions. Do not treat a WAR appearing on disk as release completion.

## 18. Write permissions and security controls

WARs, unpacked directories, and Context descriptors can all influence the code or resources Tomcat executes. Therefore:

- Restrict write access on `appBase`, `configBase`, and release directories to authorized pipelines/operators.
- Prevent users from uploading files into Tomcat auto-deployment directories.
- Never store plaintext secrets in XMLs, WARs, or repositories; use a secret store or protected config mechanism.
- Restrict access to Tomcat Manager and deploy/undeploy operations.
- Audit who released, when, which artifact checksum, and which descriptor configuration.
- Never use `chmod 777` to fix permission errors; grant least privilege to the Tomcat user.

If an untrusted account can write to a directory, an attacker could alter JSPs/classes or descriptors and compromise application execution. Controlling pipelines and permissions is just as critical as Context naming rules.

## 19. Production deployment checklist

**Before deployment**

- Confirm exact `CATALINA_BASE`, Engine, Host, `appBase`, and `configBase`.
- Verify context path from WAR/directory/descriptor name.
- Designate one authoritative artifact and configuration source.
- Check `deployOnStartup`, `autoDeploy`, `unpackWARs`, `deployXML`, and `copyXML`.
- Inspect any legacy same-named WAR, directory, or descriptor.
- Save checksum, release artifact, and rollback plan.

**During deployment**

- Ensure the artifact is copied completely before Tomcat loads it.
- Never manually edit contents of a WAR-unpacked directory.
- Update descriptors or `docBase` in a controlled manner without mixing deployment sources.
- Use restart/redeploy mechanisms matching Host policy.
- Watch logs to ensure no Context is created from an unintended source.

**After deployment**

- Verify exact Context path, Host, and build identifier.
- Check health/readiness, live requests, status codes, and error logs.
- Confirm no repeated reloads/redeploys occur.
- Monitor sessions, throughput, latency, and resources.
- Record artifact, checksum, descriptor, and release timestamp.

## 20. Conclusion

A same-named WAR and directory are usually a valid pair when Tomcat unpacks the WAR itself. A same-named Context descriptor can also be valid configuration for that same application. Conflicts happen when multiple content sources or deployment processes try to control one Context without clear ownership.

The way to prevent them is standardizing context names, knowing exact `appBase` and `docBase` paths, placing descriptors in the proper location, understanding `autoDeploy`/`unpackWARs`, avoiding direct edits to unpacked directories, and verifying deployment sources via logs, checksums, and endpoints. A release is complete only when the right Context, right artifact, and right configuration are actively serving traffic.
