# appBase, docBase, and Application Location

In Apache Tomcat, `appBase` and `docBase` are two related concepts with different scopes. `appBase` is the root directory that a Host uses to locate web applications deployed automatically. `docBase` is the content location of a specific web application: an unpacked directory (exploded application) or a WAR file. Understanding these two paths properly enables operators to place applications in the right virtual host, determine the context path, deploy WARs, separate artifacts from configuration, and avoid duplicate deployments.

Deployment location also depends on `CATALINA_BASE`, Host configuration, the `deployOnStartup` and `autoDeploy` mechanisms, and how Tomcat handles WARs through `unpackWARs`. Therefore, you cannot see a WAR file on a machine and assume Tomcat is serving it. Tomcat only deploys an application when the Host and deployment mechanisms are configured appropriately.

This lesson belongs to the Application Deployment chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. This module covers the architecture and operation of Apache Tomcat as a servlet container for Java applications, from connectors, servlet lifecycle, classloaders, WARs, sessions, and JNDI to TLS, logging, monitoring, performance, and production troubleshooting. This lesson focuses on directory structure and how Tomcat maps an application location to an HTTP-accessible Context.

## 1. Distinguishing appBase and docBase

### 1.1. appBase: the directory containing a Host's applications

`appBase` is an attribute of the `Host` element in `server.xml`. It specifies the directory that the Host uses to locate web applications when deploying from WARs or exploded directories.

Configuration example:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host
        name="localhost"
        appBase="webapps"
        unpackWARs="true"
        deployOnStartup="true"
        autoDeploy="true">
    </Host>
</Engine>
~~~

In this example, `appBase="webapps"` is a relative path under `CATALINA_BASE`. With the default structure, Tomcat looks for applications in:

~~~text
$CATALINA_BASE/webapps/
~~~

`appBase` can be an absolute or relative path. When using a relative path, it is resolved relative to `CATALINA_BASE`, not the terminal's current working directory. If you run multiple Tomcat instances with separate `CATALINA_BASE` directories, the same value `appBase="webapps"` points to each instance's own `webapps` directory.

A `Host` represents a virtual host in Tomcat. Each Host can have its own `appBase` to separate applications by hostname. For example:

~~~xml
<Engine name="Catalina" defaultHost="www.example.test">
    <Host
        name="www.example.test"
        appBase="webapps/public">
    </Host>

    <Host
        name="admin.example.test"
        appBase="webapps/admin">
    </Host>
</Engine>
~~~

When a request is routed to the corresponding Host, Tomcat looks for the Context within that Host's scope. `appBase` is neither a URL path nor the root directory of the entire Tomcat installation; it is the application deployment directory for a specific Host.

### 1.2. docBase: the content location of a Context

`docBase` (Document Base) is the path to the content of a web application. It can point to:

- An exploded web application directory containing structures such as `WEB-INF`, static resources, and application files.
- A `.war` file that Tomcat can deploy directly or unpack depending on `unpackWARs`.

For example, an exploded web application:

~~~text
/srv/tomcat-apps/inventory/
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
~~~

Or a WAR:

~~~text
/srv/tomcat-apps/inventory.war
~~~

In a Context descriptor, `docBase` specifies the exact location:

~~~xml
<Context docBase="/srv/tomcat-apps/inventory.war">
</Context>
~~~

`docBase` can be an absolute path or a path relative to the `appBase` of the Host that owns the Context. However, when using automatic deployment with an external Context descriptor, Tomcat documentation recommends placing the WAR/directory referenced by `docBase` outside `appBase` to prevent Tomcat from detecting and deploying the same application twice.

### 1.3. Comparison table

| Criterion | appBase | docBase |
|---|---|---|
| Belongs to | Host | A Context |
| Purpose | Directory for a Host to discover applications | Content location of a specific application |
| Can point to | A directory containing multiple WARs/application directories | A single WAR or a single application directory |
| Scope | One virtual host | One web application |
| Configuration location | `server.xml`, `Host` element | Context descriptor or statically configured Context |
| Example | `$CATALINA_BASE/webapps` | `/srv/tomcat-apps/inventory.war` |

Remember: `appBase` answers the question "Where does the Host look for applications?", whereas `docBase` answers "Where does this Context get its application content from?".

## 2. Default deployment directory structure

A Tomcat instance typically has the following structure:

~~~text
$CATALINA_BASE/
├── conf/
│   ├── server.xml
│   ├── web.xml
│   └── Catalina/
│       └── localhost/
├── logs/
├── temp/
├── webapps/
│   ├── ROOT/
│   ├── docs/
│   ├── examples/
│   └── manager/
├── work/
└── ...
~~~

With the default `localhost` Host and `appBase="webapps"`, Tomcat can deploy WARs or application directories located in `$CATALINA_BASE/webapps`, depending on the Host's deployment policy. When unpacking a standard Tomcat distribution, `CATALINA_BASE` is usually the same as `CATALINA_HOME`; in multi-instance deployments, these two directories can be separated.

Distinction:

- `CATALINA_HOME`: holds the Tomcat distribution binaries and libraries.
- `CATALINA_BASE`: holds the configuration, logs, applications, and runtime data of a single instance.
- `appBase`: the deployment directory of a Host, typically located under `CATALINA_BASE`.
- `docBase`: the content source of a specific Context.

Do not assume applications are always located in `$CATALINA_HOME/webapps`. If `CATALINA_BASE` is set separately or the Host has a custom `appBase`, the actual location may differ.

## 3. Application content formats

Tomcat can deploy a web application from a WAR or an exploded directory.

### 3.1. WAR archive

A WAR is a ZIP file following the web application structure. Example:

~~~text
inventory.war
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
        ├── application.jar
        └── dependency.jar
~~~

A WAR is a convenient artifact for CI/CD because it can be versioned, checksummed, stored in an artifact repository, and deployed consistently across environments. When `inventory.war` is placed in `appBase`, Tomcat can derive the `/inventory` context path from the filename if no separate Context descriptor maps it otherwise.

### 3.2. Exploded application

An exploded application is a WAR that has been unpacked into a directory:

~~~text
webapps/
└── inventory/
    ├── index.html
    ├── assets/
    └── WEB-INF/
        ├── web.xml
        ├── classes/
        └── lib/
~~~

Tomcat can deploy this directory directly. This deployment method is convenient during development or when inspecting unpacked contents, but production should manage artifacts and directory changes through a controlled process. Modifying classes or files directly in a running directory can create an inconsistent state and make rollback difficult.

### 3.3. unpackWARs controls unpacking

The Host attribute `unpackWARs` controls whether Tomcat unpacks WARs in `appBase` into directories.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    unpackWARs="true">
</Host>
~~~

- `unpackWARs="true"`: Tomcat unpacks the WAR into the corresponding directory; this is the common default.
- `unpackWARs="false"`: Tomcat can run the application directly from the WAR without creating an exploded directory.

When `unpackWARs` is enabled, if the WAR is redeployed, Tomcat can delete and recreate the unpacked directory from the WAR according to automatic deployment rules. Therefore, do not treat the generated exploded directory as an independent artifact source if the WAR remains the deployment source.

Running directly from a WAR can reduce the number of unpacked files, but it is not always suitable for every application or operational workflow. Test resource access, libraries, JSPs, and update behavior on the exact Tomcat version being used.

## 4. Context path derived from WAR or directory name

When a Host automatically deploys from `appBase`, the WAR or directory name usually determines the context path. Basic rules:

| File/directory name | Context path |
|---|---|
| `ROOT.war` or `ROOT/` | `/` (empty context path) |
| `inventory.war` or `inventory/` | `/inventory` |
| `admin.war` or `admin/` | `/admin` |
| `admin#api.war` or `admin#api/` | `/admin/api` |

The root application uses uppercase `ROOT`. Do not use `root.war` if the goal is the root context under default naming rules.

Example:

~~~text
$CATALINA_BASE/webapps/
├── ROOT.war
├── inventory.war
└── admin#api.war
~~~

The corresponding context paths are `/`, `/inventory`, and `/admin/api`.

### 4.1. Parallel deployment and version suffix

Tomcat supports deploying multiple versions of the same context using the `##version` suffix:

~~~text
inventory##001.war
inventory##002.war
~~~

Both artifacts share the `/inventory` context path, but have different version identifiers. Parallel deployment allows new sessions to be served by the new version while sessions bound to the old version can continue to be processed according to Tomcat's rules. This mechanism is useful for certain upgrade strategies, but sessions, cookies, shared data, and removing old versions must be tested.

Version identifiers are compared as strings, not integers. For example, `##11` is ordered before `##2` in string order; if using numbers, zero-pad them such as `##002` and `##011`.

### 4.2. External descriptor filename

If using an external Context descriptor in the Host's XML base, the filename also determines the context path:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
├── ROOT.xml
├── inventory.xml
└── admin#api.xml
~~~

For descriptors automatically discovered by Tomcat in the XML base, do not add the `path` attribute to the `Context` element. The context path is derived from the XML filename. This keeps application naming consistent across WARs, directories, and descriptors.

## 5. deployOnStartup and autoDeploy mechanisms

These two attributes determine when Tomcat discovers and deploys applications.

### 5.1. deployOnStartup

`deployOnStartup` belongs to `Host` and determines whether Tomcat deploys applications found when the Host starts. The default value is typically `true`.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true">
</Host>
~~~

When enabled, Tomcat scans Context descriptors in the XML base, WARs, and application directories according to deployment rules. If set to `false`, Host startup does not automatically deploy applications via that startup scan.

### 5.2. autoDeploy

`autoDeploy` also belongs to `Host`. When `true`, Tomcat monitors `appBase` and the XML base at runtime to detect new applications or changes requiring reload/redeploy. The default value is typically `true`.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    autoDeploy="true">
</Host>
~~~

Automatic deployment requires Host background processing; the default configuration usually has this enabled. When a new WAR is placed in `appBase`, Tomcat can deploy it without restarting the entire instance. When a deployed file changes, Tomcat decides whether to reload or redeploy depending on the type of resource changed.

### 5.3. Distinguishing deploy, reload, and redeploy

| Action | Meaning |
|---|---|
| Deploy | Creates a new Context and initializes the web application |
| Reload | Stops and restarts the current Context, reloading application classes and configuration per the reload mechanism |
| Redeploy | Destroys the old Context and creates a new Context from the deployment resource |

With the default Standard Manager, reload can preserve sessions through persistence; redeploy normally does not preserve in-memory sessions. Behavior also depends on the Session Manager and storage/replication configuration. Do not assume every redeployment method preserves login sessions.

### 5.4. When should automatic deployment be disabled?

In production, you may choose to disable `autoDeploy` if you want all changes deployed through an explicit release process. However, there must be another mechanism to deploy applications at startup or from an administration system.

Reference configuration:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="false"
    unpackWARs="true">
</Host>
~~~

In this configuration, applications in `appBase` are still deployed at Host startup, but Tomcat does not automatically monitor changes while running. Updating a WAR must follow the chosen deployment process, such as Manager or orchestration.

Do not disable both `deployOnStartup` and `autoDeploy` and still expect Tomcat to automatically find applications in `appBase`. Understand the active deployment mechanism thoroughly before making changes.

## 6. Simple deployment from appBase

This is suitable for applications whose context path matches the WAR filename.

Assume:

- `CATALINA_BASE=/opt/tomcat/instance-a`
- Host uses `appBase="webapps"`
- WAR is named `inventory.war`
- `deployOnStartup="true"`

Place the artifact:

~~~text
/opt/tomcat/instance-a/webapps/inventory.war
~~~

When the Host deploys it, the derived context path is `/inventory`. If `unpackWARs="true"`, Tomcat typically creates the directory:

~~~text
/opt/tomcat/instance-a/webapps/inventory/
~~~

The application is accessed at the URL corresponding to the Host and Connector, for example:

~~~text
http://localhost:8080/inventory/
~~~

If you want the application served at `/`, use `ROOT.war` or the `ROOT` directory. If you rename the WAR, the default context path changes accordingly.

### 6.1. Verification example on Linux

~~~bash
export CATALINA_BASE=/opt/tomcat/instance-a

# Verify the artifact has been placed in appBase.
ls -l "$CATALINA_BASE/webapps/inventory.war"

# Follow the instance deploy/start log.
tail -f "$CATALINA_BASE/logs/catalina.out"
~~~

Log filenames and contents depend on the logging configuration and how Tomcat is launched. When Tomcat runs in the foreground, monitor the console; do not assume every system has `catalina.out`.

### 6.2. Verification example on Windows PowerShell

~~~powershell
$env:CATALINA_BASE = 'C:\tomcat\instance-a'

Get-Item "$env:CATALINA_BASE\webapps\inventory.war"
Get-ChildItem "$env:CATALINA_BASE\logs"
~~~

After deploying, check the logs of the correct instance and call the application endpoint. Do not use the existence of the exploded directory as the sole proof that the Context started successfully.

## 7. Using docBase outside appBase

In some cases, artifacts are stored in a separate release directory outside `appBase`. In that situation, you can create an external Context descriptor outside the WAR in the Host's XML base.

Example structure:

~~~text
/opt/tomcat/instance-a/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── inventory.xml
└── webapps/
    └── ROOT.war

/srv/releases/inventory/
└── inventory-2.4.0.war
~~~

Contents of `inventory.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context docBase="/srv/releases/inventory/inventory-2.4.0.war">
    <!-- Context-specific configuration -->
</Context>
~~~

The name `inventory.xml` determines the `/inventory` context path; `docBase` points to the WAR outside `appBase`. With automatic deployment enabled, this is a clear way to keep artifacts in a separate release directory while still letting Tomcat manage the Context.

### 7.1. Why place docBase outside appBase?

When `autoDeploy` is active, the Host scans `appBase` for WARs and application directories. If the same application is both declared by an external descriptor and present inside `appBase`, Tomcat may detect two sources and cause duplicate deployment errors or unintended behavior.

Tomcat documentation recommends that when using automatic deployment, `docBase` in a Context XML should be located outside the `appBase` directory. If you need a WAR filename that differs from the context path or want to place the artifact in a separate location, use an external descriptor and a `docBase` path outside `appBase`.

### 7.2. Relative docBase

`docBase` can be a path relative to the Host's `appBase`:

~~~xml
<Context docBase="../releases/inventory/inventory.war">
</Context>
~~~

In this example, Tomcat resolves the relative path against `appBase`. However, relative paths easily cause confusion when switching environments or separating `CATALINA_BASE`. For production configurations, absolute paths are usually easier to verify.

### 7.3. docBase pointing to an external exploded directory

A WAR is not strictly required. A Context descriptor can point to an unpacked directory:

~~~xml
<Context docBase="/srv/releases/inventory/current">
</Context>
~~~

The `current` directory must have a valid web application structure, such as `WEB-INF/classes`, `WEB-INF/lib`, static resources, and `WEB-INF/web.xml` if the application uses it. Ensure the user running Tomcat has read permissions for all required contents.

If using a symbolic link for `docBase`, changing the symlink target may not take effect by merely reloading the Context; undeploy/redeploy or a restart may be required according to Tomcat documentation. Test the symlink strategy before using it for production rollouts.

## 8. Context descriptor and configuration location

Each Host has an XML base (`configBase`) to hold external Context descriptors. With default configuration, the path is typically:

~~~text
$CATALINA_BASE/conf/[engine_name]/[host_name]/
~~~

For example, Engine `Catalina`, Host `localhost`:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
~~~

This XML file contains a root `Context` element. The filename determines the context path, while `docBase` specifies the application content if it needs to point to another location.

Example:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context docBase="/srv/releases/inventory/inventory.war">
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="INJECT_USERNAME"
        password="INJECT_SECRET" />
</Context>
~~~

This is a structural example for Tomcat 9 using the `javax.sql.DataSource` namespace; in Tomcat 10/11, `DataSource` remains part of the Java SE `javax.sql` API, not the Servlet namespace. The driver and pool factory must be available in the appropriate classloader. Do not write real passwords in files committed to a repository; use your environment's secret management mechanism.

Do not set the `path` attribute in a Context descriptor automatically deployed from the XML base or in the application's `META-INF/context.xml`. Tomcat derives the path from the filename. Declaring `Context` directly in `server.xml` follows different rules and is not recommended for standard deployments.

## 9. Important rules to avoid duplicate deployment

Automatic deployment combines several resource types: Context XML, WAR, and exploded directory. Resources belonging to the same application must use matching base names. Tomcat looks for Context descriptors in the XML base first, then WARs in `appBase`, and finally directories in `appBase` that were not recognized in earlier steps.

Common error-prone scenarios:

**Scenario A: A WAR in `appBase` and an external Context XML pointing to that same WAR.**

If `inventory.war` is in `appBase` and `inventory.xml` also declares `docBase` pointing to `inventory.war`, Tomcat may detect the same application through multiple sources. When automatic deployment is enabled, choose one clear deployment method.

**Scenario B: Context path differs from the WAR name, yet the WAR remains inside `appBase`.**

If the WAR is named `inventory.war` but you want to deploy it at `/stock`, do not put the WAR in `appBase` and create `stock.xml` pointing to that WAR inside the same `appBase`. Place the WAR outside `appBase` and create the `stock.xml` descriptor with `docBase` pointing to the external artifact.

**Scenario C: Declaring `Context` in `server.xml` while keeping automatic deployment enabled.**

If a Context is statically declared in `server.xml` while the corresponding WAR/directory is still scanned by the Host from `appBase`, the application may be deployed twice. If you choose static declaration, intentionally manage `autoDeploy` and `deployOnStartup`, and check the documentation for your exact version.

**Scenario D: Both a WAR and an exploded directory exist.**

Tomcat has specific handling rules based on `unpackWARs`, modification times, and automatic deployment order. When `unpackWARs=true`, the exploded directory can be recreated from the WAR when the WAR changes. Do not edit the exploded directory as an independent release source if the WAR remains the canonical artifact.

## 10. Choosing a deployment model based on requirements

| Requirement | Recommended model | Reason |
|---|---|---|
| Simple application, context path matches artifact name | WAR placed in `appBase` | Minimal configuration, easy to understand |
| Want to run an exploded directory in development | Application directory in `appBase` | Easy to inspect contents and debug |
| Artifact stored in a separate release directory | Context XML outside `appBase` + `docBase` outside `appBase` | Separates artifacts from auto-scan directory |
| Context path does not match WAR name | External descriptor in XML base, WAR outside `appBase` | Avoids duplicate deployment and keeps mapping clear |
| Need parallel deployment of two versions | Artifact name with `##version` | Supports parallel deployment |
| Multiple virtual hosts | Each Host has an appropriate `appBase` | Separates application sets by hostname |
| Want controlled releases without auto-deploying on file changes | Planned `deployOnStartup` and `autoDeploy=false` | Prevents scanner from reacting outside release windows |

No single model fits every system. Start from context path, artifact location, release process, number of Hosts, and how Tomcat is managed.

## 11. Security and directory permissions

`appBase` is a directory with special significance: when automatic deployment is enabled, adding a WAR or application directory can cause Tomcat to deploy new code. Therefore, write permission to `appBase` is equivalent to application deployment permission.

Principles to apply:

- Only controlled deployment accounts or pipelines should have write permission to `appBase`.
- The Tomcat service account should only have read access to artifacts and write access to required runtime directories as designed.
- Do not allow untrusted users to upload files directly into `appBase`.
- Do not store application uploads, backups, secrets, or temporary files inside `appBase` if they could be misidentified as an application.
- Keep WARs and Context descriptors in a versioned and audited artifact/configuration management system.
- Do not grant broad write permissions across the entire `CATALINA_BASE`.
- Separate `appBase` and `CATALINA_BASE` across instances if you need to isolate lifecycles and deployment permissions.
- Do not let multiple Tomcat instances manage a shared `appBase` directory without explicitly designing deployment, unpacking, locking, and cleanup.

If a WAR comes from an external source, verify checksums, signatures/artifact provenance, dependencies, and approval workflows before placing it into `appBase`. Write permission on `appBase` can equate to code execution privileges inside the Tomcat JVM.

## 12. Troubleshooting: Tomcat does not find or deploy the application

| Symptom | Possible cause | How to check |
|---|---|---|
| WAR exists on disk but URL returns 404 | WAR is outside `appBase` or Host did not deploy the file | Check effective `appBase`, Host, and `deployOnStartup`/`autoDeploy` |
| Application deploys at an unexpected URL | WAR/directory name determines a different context path | Check `ROOT`, `#` character, filename, and descriptor |
| One hostname does not see the application | WAR is in another Host's `appBase` | Check `Host` header, `Engine`, and virtual host `appBase` |
| WAR is not deployed when Tomcat starts | `deployOnStartup=false` or Host did not recognize the artifact | Check Host configuration and startup logs |
| New WAR is not detected while Tomcat is running | `autoDeploy=false`, background processing disabled, or scanner has not detected change | Check Host config and automatic deployment logs |
| Context XML deploys but application does not start | Wrong `docBase`, file missing, or missing read permission | Check absolute/relative path, WAR/directory structure, and permissions |
| Application deploys twice or duplicate error | WAR/DIR in `appBase` conflicts with Context XML or static Context | Check XML base, `appBase`, `docBase`, and `server.xml` |
| WAR deploys but no unpacked directory exists | `unpackWARs=false` | Check Host attribute; application may be running directly from WAR |
| New WAR deployed but old code still runs | Wrong artifact replaced, scanner did not redeploy, or exploded dir is current source | Check timestamp, checksum, deploy logs, and redeploy rules |
| Tomcat cannot read WAR | File permissions, corrupted file, or filesystem error | Check service user, ZIP/WAR integrity, and logs |
| Root application does not appear | Wrong `ROOT` name used or another root Context exists | Check `ROOT.war`, `ROOT/`, `ROOT.xml` |

### 12.1. Ordered diagnostic procedure

1. Identify the exact PID and `CATALINA_BASE` of the Tomcat instance serving the request.
2. Determine which Engine/Host the request is routed to via hostname.
3. Read the actual `appBase` and `xmlBase` of the Host in `server.xml`.
4. Check the WAR/directory or Context XML name and the derived context path.
5. Check `deployOnStartup`, `autoDeploy`, `unpackWARs`, and `deployIgnore` if present.
6. If using a Context XML, verify `docBase` exists, is the right type, and is outside `appBase` when using automatic deployment.
7. Read the `catalina` log, Host log, and application log for deployment or startup errors.
8. Call the exact context path URL and `Host` header; verify the business endpoint.

Do not restart Tomcat immediately upon seeing a 404. A 404 may be caused by a wrong context path, wrong virtual host, an undeployed Context, or a missing resource at the URL. Identify the failing layer before changing configuration.

## 13. Safe WAR release workflow

A controlled deployment process for the `inventory` application may include:

1. Build the WAR in CI with an explicit version.
2. Run tests and verify the artifact before release.
3. Deliver the WAR to the right Host and `appBase`, or to a release directory outside `appBase` if using a Context descriptor.
4. Use a safe file replacement method so Tomcat does not read a partially copied WAR; you can upload to a temporary file outside the scan area and atomically rename upon completion on the same filesystem.
5. Monitor logs to confirm deploy/redeploy completion.
6. Verify the context path, health endpoint, database/JNDI connections, and required dependencies.
7. Only add the node to the load balancer once the application is ready.
8. Retain the previous artifact for rollback according to procedure.

When `autoDeploy=true`, Tomcat can detect a file as soon as it appears or changes. Therefore, copying a large WAR directly into `appBase` can expose an incomplete artifact to the scanner. Staging followed by rename reduces this risk.

During redeploy, sessions in the default Standard Manager may not be preserved. If the application requires preserving login sessions, evaluate session persistence, replication, parallel deployment, or load-balancer-level rollout strategies. Do not assume simply replacing a WAR has no impact on users.

## 14. Comprehensive example: two Hosts, two appBases, and an app outside appBase

Assume Tomcat serves two hostnames:

- `www.example.test` uses `appBase` `/srv/tomcat/public-webapps`.
- `admin.example.test` uses `appBase` `/srv/tomcat/admin-webapps`.
- The `inventory` application needs to be deployed at `/inventory`, but its artifact is stored in a separate release directory.

Host configuration section:

~~~xml
<Engine name="Catalina" defaultHost="www.example.test">
    <Host
        name="www.example.test"
        appBase="/srv/tomcat/public-webapps"
        deployOnStartup="true"
        autoDeploy="true"
        unpackWARs="true" />

    <Host
        name="admin.example.test"
        appBase="/srv/tomcat/admin-webapps"
        deployOnStartup="true"
        autoDeploy="true"
        unpackWARs="true" />
</Engine>
~~~

The descriptor for `inventory` is placed at:

~~~text
$CATALINA_BASE/conf/Catalina/www.example.test/inventory.xml
~~~

Contents:

~~~xml
<Context docBase="/srv/releases/inventory/inventory-2.4.0.war">
</Context>
~~~

The WAR resides outside the Host's `appBase`. The name `inventory.xml` determines the `/inventory` context path; `docBase` points to the artifact. When a request arrives with hostname `www.example.test` and path `/inventory/...`, the Engine selects the Host, the Host selects the Context, and the application processes the request.

This model separates three roles:

- `appBase`: the auto-discovery application directory for each Host.
- `inventory.xml`: defines the Context and context path in the XML base.
- `docBase`: the actual artifact location used by the Context.

## 15. Pre-production deployment checklist

- [ ] Identified the exact `CATALINA_BASE` of the instance.
- [ ] Identified the Engine and Host receiving requests.
- [ ] `appBase` points to the correct directory with appropriate permissions.
- [ ] Distinguished whether the artifact is a WAR or an exploded directory.
- [ ] Determined the context path from the WAR/directory name or Context XML.
- [ ] Checked `ROOT`, `#`, and `##version` naming if applicable.
- [ ] Understood `unpackWARs` and the state of the exploded directory.
- [ ] Chosen `deployOnStartup` and `autoDeploy` policies intentionally.
- [ ] If using an external Context descriptor, the file resides in the XML base for the right Engine/Host.
- [ ] `docBase` exists, is the right type, and is readable.
- [ ] When using automatic deployment, Context XML `docBase` is outside `appBase` to prevent duplicate deployment.
- [ ] `path` is not set in auto-deployed Context descriptors.
- [ ] No WAR, directory, and Context XML compete for the same application.
- [ ] Write permission on `appBase` is restricted to the deployment pipeline/account.
- [ ] Deployment logs, health checks, artifact checksums, and a rollback plan are in place.
- [ ] Evaluated redeploy impact on sessions and in-flight requests.

## 16. Official references

- [Apache Tomcat 10.1 - Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `deployOnStartup`, `autoDeploy`, `unpackWARs`, and automatic deployment rules.
- [Apache Tomcat 10.1 - Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): `docBase`, context path, descriptor naming, and rules to avoid duplicate deployment.
- [Apache Tomcat 10.1 - Automatic Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): how Tomcat handles WARs, directories, XML descriptors, and runtime changes.
- [Apache Tomcat 10.1 - Deployment How-To](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): static, dynamic, WAR, and exploded application deployment.
- [Apache Tomcat 10.1 - Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): deploying and managing web applications with Manager.

The examples use Tomcat 10.1 configuration structure. Default values and behaviors may vary by version, Host configuration, and deployment method. Before applying them, verify against the documentation for the exact Tomcat branch you operate.

`appBase` is the area a Host scans to discover applications; `docBase` is the content source of a single Context. For simple deployments, place an appropriately named WAR in `appBase` so Tomcat derives the context path. When you need to separate artifacts from `appBase` or use a context path different from the WAR name, use an external Context descriptor with `docBase` located outside `appBase`. Properly combining `deployOnStartup`, `autoDeploy`, `unpackWARs`, file naming, and directory permissions keeps deployments controllable, avoids duplicate deployments, and supports rollback in production.
