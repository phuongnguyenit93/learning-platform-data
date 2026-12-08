# Deploying WARs, Directories, and Context Descriptors

Tomcat can deploy a web application from a **WAR file**, an **unpacked application directory**, or a **Context descriptor**. These three methods are closely related but represent different sources of information: the WAR and directory hold the application content; the Context descriptor describes deployment configuration and can point to the application's location.

To deploy accurately, you must distinguish three concepts:

- **appBase** is the directory a Host uses to discover automatically deployed web applications.
- **docBase** is the path to the application's content, usually an unpacked directory or a WAR file.
- **Context path** is the URL path segment after the hostname and port used to select the application, such as **/orders**.

Tomcat combines these components during deployment. Understanding the naming rules, descriptor locations, and Host attributes makes deployments repeatable, upgradeable, and safe to roll back.

## 1. Foundational concepts

### 1.1. Web application and Context

A web application is the deployment unit in the Servlet model. In Tomcat, each application is managed by a **Context**. A Context holds the configuration, classloader, resources, servlets, Filters, Listeners, and lifecycle state of the application.

Example:

~~~text
https://shop.example.com/orders/api/orders
                       └──────┬─────┘
                         Context path
~~~

With the URL above, the Context path is **/orders**. The remainder, **/api/orders**, is used to map to a Servlet within the application.

The Context path is not a physical path on disk. An application with Context path **/orders** can reside in a WAR file, a directory under `appBase`, or a directory outside `appBase` referenced via `docBase`.

### 1.2. appBase

**appBase** is a Host attribute that specifies the directory containing the web applications managed by the Host. The default value is usually **webapps**.

Example:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host
        name="localhost"
        appBase="webapps"
        unpackWARs="true"
        autoDeploy="true" />
</Engine>
~~~

If `appBase` is a relative path, Tomcat resolves it according to the instance configuration, typically based on `CATALINA_BASE`. You can use an absolute path if you want to place applications in a specific location.

Inside `appBase`, Tomcat can detect:

- WAR files, such as **orders.war**.
- Unpacked application directories, such as **orders/**.
- Special names such as **ROOT.war** or the **ROOT/** directory for the root application.

`appBase` belongs to a Host. If Tomcat has multiple Hosts, each Host can have its own `appBase`.

### 1.3. docBase

**docBase** is the path to the web application content used by a Context. The path can point to:

- A WAR file.
- An unpacked application directory.

`docBase` can be an absolute path or a relative path following Host/`appBase` rules. When an application is placed directly in `appBase` and Tomcat automatically detects it from the WAR or directory name, declaring `docBase` is usually unnecessary; Tomcat infers it from the discovered artifact.

For example, a Context descriptor outside `appBase` can point to a WAR located in a separate deployment directory:

~~~xml
<Context docBase="/srv/tomcat-apps/orders/orders.war" />
~~~

In this case, `docBase` specifies where the application content is stored; the descriptor filename determines the Context path.

### 1.4. Context descriptor

A Context descriptor is an XML file that configures a specific Context. Two common locations:

- **META-INF/context.xml** inside the WAR or application directory.
- **$CATALINA_BASE/conf/[engine]/[host]/[context].xml** outside the application.

For example, with Engine named `Catalina` and Host named `localhost`:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

This descriptor configures the Context of the Orders application. It can contain Context attributes, `Resource`, `Environment`, `Valve`, or other configurations supported by Tomcat at the Context scope.

A Context descriptor is different from **WEB-INF/web.xml**. `WEB-INF/web.xml` is the Servlet deployment descriptor, declaring Servlets, Filters, Listeners, mappings, and application metadata. A Context descriptor is Tomcat-specific configuration for the Context.

## 2. Structure of a WAR

A WAR (Web Application Archive) is a ZIP file following the web application deployment layout. A typical WAR looks like:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/orders/
│   └── lib/
│       ├── orders-service.jar
│       └── json-library.jar
└── META-INF/
    └── context.xml
~~~

Role of each component:

| Component | Role |
|---|---|
| Resources at WAR root | HTML, CSS, JavaScript, images, and resources accessible by URL |
| `WEB-INF/web.xml` | Servlet deployment descriptor of the application |
| `WEB-INF/classes` | Application classes and resources |
| `WEB-INF/lib` | Application-specific JAR libraries |
| `META-INF/context.xml` | Optional Context descriptor for Tomcat |

Contents inside **WEB-INF** cannot be accessed directly over HTTP. The container uses the classes, libraries, and metadata there during deployment.

A valid WAR must have a structure compatible with the application and target Servlet API. If a WAR contains classes using the `javax.servlet` namespace but is deployed on a Tomcat version that only supports `jakarta.servlet`, the application may encounter class loading errors or fail to start.

### 2.1. Inspecting WAR contents

You can list files in a WAR using the JDK tool:

~~~bash
jar tf orders.war
~~~

You can check several key items:

- Presence of `WEB-INF/classes` or `WEB-INF/lib` if the application requires them.
- Presence of `WEB-INF/web.xml` if the application uses a descriptor.
- Presence of `META-INF/context.xml` if the application packages a Context descriptor.
- Package names and class locations match the Java structure.
- No accidental inclusion of environment configuration files, passwords, or private keys.

Do not include log files, temporary build directories, or container libraries already provided by Tomcat inside the WAR unless the application has a clear reason.

## 3. Deploying a WAR in appBase

This is the most common approach. Place the WAR in the Host's `appBase`, and Tomcat derives the Context path from the filename.

For example, `appBase` is **$CATALINA_BASE/webapps**:

~~~text
$CATALINA_BASE/webapps/
├── orders.war
├── admin.war
└── ROOT.war
~~~

Common mappings:

| Artifact in appBase | Context path |
|---|---|
| `orders.war` | `/orders` |
| `admin.war` | `/admin` |
| `ROOT.war` | Root context, URL without context prefix |

The filename plays a critical role. If you rename the WAR, the Context path may change accordingly.

### 3.1. Deploying the root application

An application with an empty Context path is called the **ROOT application**. Tomcat recognizes the special name **ROOT.war** or the **ROOT** directory in `appBase`.

Example:

~~~text
webapps/
├── ROOT.war
└── orders.war
~~~

A request to:

~~~text
https://example.com/
~~~

will be routed to the ROOT application if that Host deploys a ROOT application.

If you name the file lowercase **root.war**, the Context path will not automatically become the root under special naming rules. Use the exact name **ROOT**.

### 3.2. Deploying from an unpacked directory

Instead of a WAR, you can place an application directory directly in `appBase`:

~~~text
$CATALINA_BASE/webapps/
└── orders/
    ├── index.html
    ├── WEB-INF/
    │   ├── web.xml
    │   ├── classes/
    │   └── lib/
    └── META-INF/
        └── context.xml
~~~

Tomcat detects the **orders** directory and deploys it with Context path **/orders**.

This method is convenient for development or when a deployment system produces a complete application directory. However, in production, write permissions and file consistency must be controlled. Do not edit classes or resources directly in a running directory without a clear deployment process.

### 3.3. Coexistence of WAR and unpacked directory

When **unpackWARs** is enabled, Tomcat can unpack the WAR in `appBase` into a directory of the same name. For example:

~~~text
webapps/
├── orders.war
└── orders/
~~~

This can be a normal state: the WAR is the deployment artifact, and the directory is the unpacked copy used by Tomcat. Do not assume these two entries are two independent applications.

Avoid manually editing the unpacked directory while the WAR remains the primary deployment source. On redeploy, Tomcat may unpack again and overwrite your changes. Update the WAR or use a controlled directory deployment workflow.

## 4. Host attributes controlling deployment

Three common attributes are **deployOnStartup**, **autoDeploy**, and **unpackWARs**.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true" />
~~~

| Attribute | Meaning | Timing |
|---|---|---|
| `deployOnStartup` | Allows the Host to discover and deploy applications when Tomcat starts | Startup |
| `autoDeploy` | Allows the Host to monitor and deploy changes in `appBase` while Tomcat is running | Runtime |
| `unpackWARs` | Allows unpacking WARs into application directories | During WAR deployment |

Default values are typically `true` in a standard Host configuration, though you should check the documentation and effective configuration of the running version.

### 4.1. deployOnStartup

When `deployOnStartup` is enabled, the Host discovers configured applications to deploy during Tomcat startup. When disabled, applications in `appBase` are not automatically deployed during that startup phase.

This attribute is useful when you want explicit control over which applications get deployed or when the system uses a dedicated deployment mechanism.

### 4.2. autoDeploy

`autoDeploy` allows Tomcat to detect new applications or changes to artifacts in `appBase` while the server is running.

For example, when a new WAR is placed into `appBase`, the Host can detect and deploy the application. Monitoring behavior depends on background processing and Host configuration.

In production, `autoDeploy` must be weighed against the release process. If untrusted users or processes can write to `appBase`, they could trigger deployment of new code inside the Tomcat process. Therefore, `appBase` must be protected with filesystem permissions and a controlled release process.

### 4.3. unpackWARs

When `unpackWARs` is enabled, Tomcat unpacks the WAR into an application directory in `appBase`. When disabled, Tomcat can run the application directly from the WAR.

| unpackWARs | Result |
|---|---|
| `true` | The WAR is unpacked into a directory of the same name |
| `false` | The application runs directly from the WAR if supported by the configuration and application type |

Unpacking the WAR makes resource access and inspecting the application structure easier. Running directly from the WAR reduces the number of deployed files on the filesystem, though you must verify how the application and operational tools access resources.

Do not manually delete the unpacked directory while Tomcat is using it. Perform redeploy or undeploy through the appropriate procedure.

## 5. Context path derived from artifact name

When deploying automatically from `appBase`, Tomcat uses the WAR or directory name to derive the Context path.

Example:

~~~text
orders.war       -> /orders
admin.war        -> /admin
ROOT.war         -> Root context
reports/         -> /reports
~~~

The Context name affects the application's public URL. Renaming the artifact can change the URL if there is no separate deployment configuration.

### 5.1. Names with parallel version markers

Tomcat supports parallel deployment by placing a version in the application name with the **##** delimiter.

Example:

~~~text
webapps/
├── orders##001.war
└── orders##002.war
~~~

Both artifacts belong to Context path **/orders**, but have different versions. Parallel deployment allows application versions to coexist during a transition period. Existing sessions can stay attached to the version that created them, while new requests are routed according to Tomcat's active version selection rules.

This mechanism is useful for versioned rollouts without forcing all existing sessions to be lost immediately. However, you must verify session compatibility, serialization, and shared resources between versions.

### 5.2. Avoid arbitrary renaming

If the application is accessed through a reverse proxy, OAuth redirect URI, cookie path, or internal links, changing the Context path can impact multiple components.

Before renaming a WAR or directory, check:

- Public URLs exposed to clients.
- Reverse proxy and load balancer configurations.
- Login system redirect URIs.
- Cookie paths and session behavior.
- Calls from other applications.
- Health check and monitoring endpoints.

## 6. Context descriptor in META-INF/context.xml

An application can package a Context descriptor at:

~~~text
orders.war
└── META-INF/
    └── context.xml
~~~

When Tomcat permits processing embedded descriptors, this file supplies Context configuration alongside the application.

Example:

~~~xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        maxActive="30"
        maxIdle="10"
        maxWait="10000"
        username="orders_user"
        password="change-me"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders" />
</Context>
~~~

This example illustrates a Context resource. Pool attributes and the factory depend on the pool implementation used; the password in the example is merely a placeholder. Production should obtain secrets from an appropriate secret management mechanism and restrict access to the descriptor.

### 6.1. Do not set an arbitrary path in META-INF/context.xml

When a Context is deployed automatically from a WAR or directory in `appBase`, the Context path is derived from the artifact name. Therefore, do not set the `path` attribute in `META-INF/context.xml` to try to force a URL.

Recommended usage:

~~~xml
<Context>
    <!-- Resource, Environment, and Context configuration -->
</Context>
~~~

The WAR name **orders.war** determines the Context path **/orders**.

### 6.2. deployXML

The **deployXML** attribute of `Host` controls whether Tomcat processes Context descriptors embedded inside applications. In a standard Host configuration, the default usually permits processing; operators can disable it to restrict applications from supplying their own Context configuration.

When `deployXML` is disabled, Tomcat does not use the application's `META-INF/context.xml` under standard deployment behavior. This is useful when operators want centralized control over Context configuration.

Verify the exact Tomcat version and Host configuration before relying on this behavior.

### 6.3. Embedded Context descriptors and environment configuration

Putting environment configuration inside the WAR can tightly couple the artifact to a specific environment. For example, a development database URL differs from production.

You can keep the embedded descriptor for non-sensitive defaults while placing environment-specific configuration in a descriptor outside `appBase`. The layout must align with your release workflow and security policy.

## 7. External Context descriptors

Tomcat allows placing a separate Context descriptor in the Host's configuration directory:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

With Engine **Catalina** and Host **localhost**, the filename **orders.xml** maps to Context path **/orders**.

Example external descriptor pointing to a WAR placed outside `appBase`:

~~~xml
<Context
    docBase="/srv/tomcat-apps/orders/orders.war"
    reloadable="false">

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        maxActive="30"
        maxIdle="10"
        maxWait="10000"
        username="orders_user"
        password="injected-at-deploy"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders" />
</Context>
~~~

This is a configuration example. In production, do not store plaintext passwords in files if a better secret mechanism is available. Protect the descriptor file with appropriate filesystem permissions.

### 7.1. Filename determines the Context path

Example:

| Context descriptor | Context path |
|---|---|
| `orders.xml` | `/orders` |
| `admin.xml` | `/admin` |
| `ROOT.xml` | Root context |

There is no need to declare `path` in an external Context descriptor. Tomcat derives the Context path from the descriptor filename according to naming rules.

### 7.2. docBase when the application is outside appBase

If the WAR or application directory resides outside `appBase`, the external descriptor must explicitly specify `docBase`.

Example:

~~~xml
<Context docBase="/srv/tomcat-apps/orders" />
~~~

`docBase` can point to an exploded directory or a WAR. The path must exist, the Tomcat process must have read permissions, and the required files must be ready before the Context starts.

### 7.3. Do not declare a redundant docBase for apps already discovered in appBase

When a WAR or directory is deployed directly from `appBase`, Tomcat can infer `docBase` from the artifact. Adding another Context descriptor referencing the same artifact can create overlapping deployments or cause the Host to recognize the application from multiple sources.

Choose one clear deployment source:

- An artifact in `appBase` with a Context path derived from its name.
- Or a descriptor outside `appBase` pointing to a separately placed `docBase`.

If you must use an external descriptor whose `docBase` remains inside `appBase`, strictly follow the documentation for your Tomcat version and avoid having the same application detected as a second deployment.

### 7.4. External descriptors and META-INF/context.xml

If an external descriptor exists in `configBase`, it is where the Context configuration for that application in that environment is managed. Two Host attributes have distinct roles: **deployXML** determines whether to process an embedded descriptor; **copyXML** determines whether to copy the embedded descriptor into `configBase` on deployment. When `copyXML` is disabled, the embedded descriptor may be used directly from the application rather than being copied. Once an external descriptor exists for a Context, treat it as the server-managed configuration source and do not assume the embedded descriptor will override it.

Therefore, do not assume changes to `META-INF/context.xml` inside a WAR will always take effect immediately on a running application. When modifying a Context descriptor, redeploy or reload via the proper mechanism and check the effective descriptor file the Host is using.

## 8. Distinguishing server.xml, Context descriptors, and WEB-INF/web.xml

The three file types have different configuration scopes:

| File | Location | Scope |
|---|---|---|
| `server.xml` | `conf/server.xml` | Server, Service, Connector, Engine, Host, and server-level components |
| Context descriptor | `META-INF/context.xml` or `conf/[engine]/[host]/[context].xml` | A specific Context, Tomcat configuration for an application |
| `WEB-INF/web.xml` | `WEB-INF/web.xml` inside the application | Servlets, Filters, Listeners, URL mappings, and Servlet deployment metadata |

Example:

- Changing HTTP port 8080 to 8081 belongs to `Connector` in `server.xml`.
- Changing a Host's `appBase` belongs to `Host` configuration.
- Declaring a JNDI `DataSource` or Context attributes belongs to a Context descriptor.
- Mapping `/api/orders` to `OrderServlet` belongs to `WEB-INF/web.xml` or the corresponding Servlet registration mechanism.

Do not put all application configuration into `server.xml`. In particular, configuring a Context directly in `server.xml` typically makes deploy/redeploy harder to manage. Using separate Context descriptors decouples application configuration from server configuration.

## 9. Example: deploying a WAR via appBase

Assume Tomcat has:

- `CATALINA_BASE`: **/opt/tomcat-instance**
- Host: **localhost**
- `appBase`: **webapps**
- Artifact: **orders.war**

Structure:

~~~text
/opt/tomcat-instance/
├── conf/
│   └── server.xml
└── webapps/
    └── orders.war
~~~

Host in `server.xml`:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true" />
~~~

Workflow:

1. Build the WAR from source code.
2. Verify the structure and dependencies inside the WAR.
3. Deliver the WAR into `appBase` via the release process.
4. Tomcat detects the WAR at startup or via `autoDeploy`.
5. Tomcat creates the Context with path **/orders**.
6. If `unpackWARs` is enabled, Tomcat unpacks the application into **webapps/orders**.
7. The container reads metadata, initializes the application, and logs the deployment.
8. Send a request to verify the application endpoint.

URL:

~~~text
http://localhost:8080/orders/
~~~

No additional `docBase` needs to be declared in a Context descriptor if Tomcat already deploys the WAR directly from `appBase` in this way.

## 10. Example: deploying from a directory outside appBase

Some systems place artifacts in a separate directory for permissions and release management.

Example:

~~~text
/srv/tomcat-apps/
└── orders/
    ├── current/
    │   ├── WEB-INF/
    │   ├── META-INF/
    │   └── index.html
    └── releases/
        ├── 2026-11-01/
        └── 2026-11-15/

/opt/tomcat-instance/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

Descriptor:

~~~xml
<Context docBase="/srv/tomcat-apps/orders/current" />
~~~

Here:

- The filename **orders.xml** determines the Context path **/orders**.
- `docBase` points to the application directory.
- Because the application directory is outside `appBase`, the Host does not auto-discover it as another artifact inside `webapps`.
- The Tomcat process needs read permission for the entire application and write permission for required runtime directories such as `work`, `temp`, or logs per configuration.

This approach separates artifacts from the server configuration directory. It is suitable when the release process manages a release directory and external descriptors.

When changing the `current` directory or `docBase`, follow a controlled redeploy/reload workflow so the Context loads the right version.

## 11. Controlled production deployment workflow

A safe WAR release workflow should include clear steps:

### 11.1. Preparing the artifact

- Build from an approved commit or tag.
- Verify dependencies and Servlet namespace compatibility with the target Tomcat.
- Inspect `WEB-INF/web.xml` and `META-INF/context.xml` if present.
- Run tests and verify WAR contents.
- Generate a checksum to identify the exact artifact.
- Retain the previous WAR for rollback.

### 11.2. Placing the artifact in a staging location

Do not copy a large file directly to the final WAR name inside `appBase` while Tomcat has `autoDeploy` enabled, because Tomcat may detect the file before writing finishes.

One deployment approach is:

1. Upload the WAR to a staging directory outside `appBase`.
2. Verify checksum and file size.
3. Ensure the file write is complete.
4. Move the file into its final location using a rename/replace operation appropriate for the filesystem and operational process.
5. Monitor logs to confirm Tomcat picks up the right artifact.

If an atomic filesystem replacement is not possible, use a controlled undeploy/deploy workflow or pause `autoDeploy` during the release window.

### 11.3. Monitoring Context startup

After deploying, verify:

- Catalina logs and application logs.
- Whether the Context is in the `started` state.
- Whether Servlets, Filters, and Listeners initialized successfully.
- Whether JNDI Resources and dependencies are reachable.
- That health check requests return expected results.
- That access logs record requests hitting the new Context.

Do not rely solely on the WAR file appearing in `appBase` to conclude the application is ready.

### 11.4. Rollback

If the new version fails to start or exhibits business errors:

1. Stop receiving traffic or remove the instance from the load balancer if required by procedure.
2. Capture logs and error state before making changes.
3. Redeploy the previous artifact or switch `docBase` back to a known good release.
4. Reload/restart the Context according to the deployment workflow.
5. Verify health endpoints, sessions, and dependency connections.
6. Return the instance to service once readiness criteria are met.

Do not manually delete the `work` directory or a running application directory to roll back. Use undeploy/redeploy mechanisms or controlled release operations.

## 12. Filesystem permissions and deployment security

Tomcat runs under an operating system account. This account needs appropriate permissions for artifacts and runtime directories.

| Path | Permissions typically needed |
|---|---|
| `appBase` or `docBase` | Read WAR files and application contents |
| Context descriptor | Read Context configuration |
| `conf` | Read server and application configuration |
| `work` | Write compilation and runtime data as needed |
| `temp` | Write temporary files |
| `logs` | Write logs if using file handlers |
| Upload directory | Write only if the application needs to accept uploads |

Principles:

- Do not run Tomcat under an OS administrator account unless necessary.
- Only the release account should be allowed to write to `appBase` or release directories.
- Do not let web users access configuration files, WARs, or secrets directly.
- Restrict read permissions on Context descriptors because they may contain connection details and sensitive configuration.
- Do not leave the Manager application publicly exposed without authentication, network controls, and TLS.
- Restrict write permissions on upload directories to prevent arbitrary file uploads into deployment directories.
- Do not allow the application to write code or JARs into the running classpath.

## 13. Common deployment errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Application does not appear after deploy | WAR placed in wrong `appBase` or Host did not scan | Check `appBase`, Host, and startup logs |
| URL returns 404 | Derived Context path differs from called URL | Check WAR/directory/descriptor name |
| Context fails to start | `web.xml`, classloading, or init error | Read Context startup logs and stack traces |
| WAR is not unpacked | `unpackWARs` disabled or missing filesystem permissions | Check Host config and directory permissions |
| WAR changes are not picked up | `autoDeploy` disabled or artifact not detected | Check `deployOnStartup`, `autoDeploy`, and `HostConfig` logs |
| Context descriptor has no effect | Wrong location, wrong filename, or `deployXML` disabled | Check `configBase`, Context name, and Host config |
| Application runs wrong `docBase` | Descriptor points to wrong WAR/directory | Check path and read permissions |
| Two applications use the same Context path | Multiple overlapping deployment sources | Check WARs, directories, and descriptors with the same name |
| Application uses old configuration | Effective descriptor differs from recently edited file | Check external descriptor and redeploy process |
| `ClassNotFoundException` | Missing JAR or class in wrong location | Check `WEB-INF/classes` and `WEB-INF/lib` |
| `NoClassDefFoundError` `javax`/`jakarta` | Dependency incompatible with Servlet API | Check namespace and library versions |
| Application starts but requests fail | Wrong dependency, JNDI, database, or runtime config | Check application logs and health checks |
| Tomcat cannot read artifact | OS user lacks permissions | Check owner, group, and permissions |
| WAR deployed before upload finished | Direct copy into `appBase` while `autoDeploy` is enabled | Use staging and move file after verifying completion |

### 13.1. Checking logs

Logs typically worth inspecting:

- `catalina.out` or the equivalent OS log file.
- The Host's `localhost` log.
- Application logs.
- Access logs to confirm requests reached the Context.
- Reverse proxy logs if Tomcat sits behind a proxy.

Deploy messages usually indicate which WAR or directory Tomcat is deploying. If Context startup fails, find the first exception in the log chain rather than only looking at the final error in the browser.

### 13.2. Checking Context path and artifact

If a URL returns 404:

1. Identify the Host receiving the request.
2. Identify the WAR/directory name or Context descriptor name.
3. Check the derived Context path.
4. Verify `docBase` exists.
5. Confirm the Context has started.
6. Check servlet mappings in `WEB-INF/web.xml` or programmatic API registrations.
7. Check whether the reverse proxy rewrites the URL.

Do not rename the WAR immediately without checking redirect URIs, cookie paths, and routing in upstream layers.

## 14. Choosing the right deployment approach

| Deployment approach | When appropriate | Things to manage |
|---|---|---|
| WAR in `appBase` | Simple workflow, clearly packaged artifact | Filename, `autoDeploy`, `unpackWARs`, and `appBase` permissions |
| Exploded directory in `appBase` | Development or directory-managed deployment systems | File consistency, write permissions, and redeploy |
| WAR outside `appBase` + external Context descriptor | Separating artifacts from server directories, separate release management | `docBase`, read permissions, and Context lifecycle |
| Directory outside `appBase` + external Context descriptor | Release directory or symlink managed by release pipeline | `docBase` path and reload/rollback |
| WAR with `META-INF/context.xml` | Packaging default Context config with the application | `deployXML`, environment differences, and secrets |

No single deployment approach fits every system. What matters is choosing one clear deployment source, managing Context paths consistently, and controlling write access where Tomcat discovers applications.

## 15. Pre- and post-deployment checklist

### Before deployment

- [ ] WAR built from an identified source version.
- [ ] WAR structure is valid and includes required dependencies.
- [ ] Servlet API namespace is compatible with Tomcat.
- [ ] Context path determined from artifact or descriptor name.
- [ ] `docBase` and `appBase` point to the correct locations.
- [ ] Context descriptor has the right name, Host, and access permissions.
- [ ] No two unintended deployment sources exist for the same Context.
- [ ] Tomcat account has read access to artifacts and required runtime write permissions.
- [ ] Secrets and environment configuration are managed securely.
- [ ] Previous artifact is available for rollback.

### After deployment

- [ ] Logs confirm the Context deployed and started successfully.
- [ ] Servlets, Filters, Listeners, and resources initialized properly.
- [ ] JNDI resources and dependencies are operational.
- [ ] Health/readiness endpoints return expected results.
- [ ] Public URLs map to the correct Context path.
- [ ] Sessions and cookies behave according to policy.
- [ ] Access logs and application logs contain entries.
- [ ] No unresolved classloading errors or deployment warnings.
- [ ] Able to roll back to the previous artifact.

## 16. Key takeaways

Tomcat application deployment revolves around three elements:

- **WAR or exploded directory** contains the web application content.
- **appBase/docBase** determines where Tomcat locates and reads application content.
- **Context descriptor** describes Tomcat configuration for a Context; an external descriptor filename typically determines the Context path.

Remember the core rules:

- A WAR placed in `appBase` is usually deployed according to its filename.
- `ROOT.war` represents the root Context.
- `unpackWARs` controls WAR unpacking.
- `deployOnStartup` controls deployment when Tomcat starts.
- `autoDeploy` controls application discovery while Tomcat is running.
- `META-INF/context.xml` is an optional embedded descriptor; `deployXML` affects whether Tomcat processes it.
- External descriptors typically reside under `conf/[engine]/[host]/` and have names tied to the Context path.
- `docBase` points to a WAR or application directory; do not declare it redundantly when Tomcat already derives the artifact from `appBase`.
- `server.xml`, Context descriptors, and `WEB-INF/web.xml` have distinct scopes.

With controlled deployments, verification that the Context has started, and a rollback artifact kept ready, Tomcat can run WARs and exploded applications reliably across many releases.
