# META-INF/context.xml and External Context Descriptors Outside the WAR

Tomcat uses Context descriptors to configure a web application at the container level. This descriptor is usually an XML file with a `Context` root element containing Tomcat-specific settings such as JNDI Resources, session managers, Valves, resource links, or attributes controlling how the application is loaded and operated. You can package the descriptor inside the application at `META-INF/context.xml`, or have administrators manage it as an XML file outside the WAR in the virtual host's configuration directory.

These two locations address different needs. A descriptor inside the application travels with the artifact and is convenient when an application needs to carry its own Tomcat settings. An external descriptor allows the operations team to control environment-specific configuration, keep infrastructure details outside the WAR, and manage change permissions independently from application source code. Understanding how Tomcat locates and prioritizes descriptors helps prevent ignored settings, applications deploying to wrong context paths, or a WAR unintentionally affecting container configuration.

In the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, this topic connects with WAR deployment, classloaders, JNDI, sessions, connectors, TLS, logging, and production operations. This lesson focuses on choosing descriptor locations, naming rules, precedence order, deployment controls, and diagnosing when configuration does not take effect.

## 1. What Is a Context Descriptor?

In Catalina, a Context represents a web application running inside a Host. When receiving a request, Tomcat selects the Context by context path, and then selects the servlet by mapping inside the application. A Context descriptor is the configuration file dedicated to that Context.

Do not confuse these three types of configuration:

| File or component | Scope and purpose |
|---|---|
| META-INF/context.xml | Tomcat-specific configuration packaged with a web application |
| External Context descriptor outside WAR, e.g., inventory.xml | Tomcat configuration placed by an administrator in the Engine/Host configuration directory |
| WEB-INF/web.xml | Deployment descriptor per the Servlet specification, declaring servlets, filters, listeners, security constraints, and application web components |

`META-INF/context.xml` does not replace `WEB-INF/web.xml`. The two files serve different roles and can coexist in a WAR. An application can use `web.xml` or annotations to declare servlets/filters, while using a Context descriptor to declare JNDI DataSources or container-specific settings.

A typical Context descriptor has exactly one `Context` element at the root:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <!-- Tomcat-specific configuration for this web application -->
</Context>
~~~

Specific child elements and attributes depend on the Tomcat version. Do not place multiple sibling `Context` elements in the same descriptor.

## 2. META-INF/context.xml Inside the Application

For applications packaged as a WAR, the descriptor resides at:

~~~text
inventory.war
└── META-INF/
    └── context.xml
~~~

If the application is deployed as an unpacked directory, the corresponding location is:

~~~text
webapps/
└── inventory/
    └── META-INF/
        └── context.xml
~~~

Tomcat can read this descriptor during deployment if the Host permits processing Context XML packaged inside the application. The Host `deployXML` setting controls this behavior. When accepted, the descriptor's contents are used to configure the corresponding application's Context.

Example `META-INF/context.xml` declaring a DataSource:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="REPLACE_WITH_EXTERNALIZED_USERNAME"
        password="REPLACE_WITH_EXTERNALIZED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

The example only illustrates Resource structure with the Tomcat JDBC pool. The JDBC driver and pool library must be available in the exact classloader required by the configuration. In real environments, do not put database passwords into the WAR, Git, or artifacts shared across environments. Supply secrets via a secure configuration management mechanism suited to your deployment approach and property sources in use.

### When Should a Packaged Descriptor Be Used?

The `META-INF/context.xml` location is useful when:

- The application needs certain Tomcat-specific settings carried with the artifact.
- The development team owns both the application and Context configuration.
- Configuration can be identical across environments and contains no secrets or environment-dependent paths.
- The build/release process needs a self-describing WAR stating the application's container requirements.

A consideration is that anyone authorized to deploy a WAR can also influence settings Tomcat allows in a Context descriptor. In multi-tenant hosting environments or where artifacts originate from less-than-fully-trusted teams, this permission must be tightly controlled.

## 3. External Context Descriptor Outside the WAR

Administrators can place a separate XML file per application in the Host's XML base. In default configurations, the path is:

~~~text
$CATALINA_BASE/conf/[engine_name]/[host_name]/
~~~

In standard default installations, the Engine is named `Catalina` and the Host is named `localhost`, so the corresponding directory is:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/
~~~

Example descriptor for the `inventory` application:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── inventory.xml
~~~

Contents of `inventory.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/inventory"
        username="REPLACE_WITH_EXTERNALIZED_USERNAME"
        password="REPLACE_WITH_EXTERNALIZED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

If the Host has `appBase` set to `webapps` and the WAR is placed at `webapps/inventory.war`, the name `inventory.xml` maps to context path `/inventory`. External descriptors are prioritized by Tomcat over `META-INF/context.xml` inside the WAR. This is a good choice when administrators want to control DataSources, resource paths, session managers, or container settings per environment without rebuilding the WAR.

The XML base path can be changed using the Host's `xmlBase` configuration. Therefore, when a descriptor cannot be found, verify the actual Engine name, Host name, and `xmlBase` in `server.xml` rather than assuming every instance uses `Catalina/localhost`.

## 4. Filename Rules and Context Path

With automatic deployment, Tomcat derives the context path and context version from the XML file, WAR, or application directory name. Therefore, the external descriptor filename is part of the routing configuration.

| Context path | Descriptor filename |
|---|---|
| /inventory | inventory.xml |
| /admin/api | admin#api.xml |
| Default application at root | ROOT.xml |
| /inventory with version 42 | inventory##42.xml |

General rules:

- Empty context path (root application) uses the uppercase name `ROOT`.
- Context paths start with `/`; when forming the filename, drop the leading `/`.
- Remaining `/` characters in the context path are replaced with `#`.
- If using parallel deployment, the version part is appended with two `#` characters followed by the version identifier.

For example, `/admin/api` is represented as `admin#api.xml`. This is a filename convention; there is no need and you should not add a `path` attribute to a Context descriptor in `META-INF` or in the XML base. Tomcat infers the path from the filename. The `path` attribute is only for certain static Context declarations in `server.xml` per Tomcat's rules.

For example, the file:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/admin#api.xml
~~~

defines an application with context path `/admin/api`. If the file is placed in the wrong directory, under the wrong Host name, or uses the wrong separator characters, Tomcat may fail to deploy the application at the desired path.

## 5. Precedence Order When Both Descriptors Exist

An application may contain `META-INF/context.xml` inside the WAR while also having an external descriptor in the XML base. When a corresponding external file exists, Tomcat uses the external descriptor; this file always takes precedence over the Context descriptor packaged inside the application.

Example:

~~~text
CATALINA_BASE/
├── conf/Catalina/localhost/inventory.xml
└── webapps/inventory.war
    └── META-INF/context.xml
~~~

In this case, `inventory.xml` is the Context configuration used. If the development team modifies `META-INF/context.xml` and builds a new WAR while the external descriptor still exists, that change may not take effect. In that situation, inspect and update `inventory.xml` directly.

In addition to per-application descriptors, Tomcat supports default Contexts:

| Location | Scope |
|---|---|
| $CATALINA_BASE/conf/context.xml | Applies as default configuration for all web applications |
| $CATALINA_BASE/conf/[engine_name]/[host_name]/context.xml.default | Applies as default configuration for web applications of the corresponding Host |
| Per-application descriptor | Settings specific to a single Context |

Default configurations provide baseline values for multiple applications. Individual Context settings can override defaults. The Context `override` attribute can be used to request ignoring settings from the global or Host default Context; consult the documentation for the running version before using it.

## 6. deployXML and copyXML: Two Attributes to Distinguish

These two attributes are often confused because both relate to `META-INF/context.xml`, yet they control two different behaviors.

### 6.1. deployXML

`deployXML` is a Host attribute. It determines whether Tomcat parses Context descriptors packaged inside a WAR or application directory.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployXML="false">
</Host>
~~~

When `deployXML=false`, Tomcat ignores `META-INF/context.xml` supplied by applications. Administrators must place required settings in an external descriptor in the XML base. This is an important measure in environments with untrusted applications or deployers, because it prevents a WAR from injecting container settings during deployment.

If an application depends on a critical setting inside `META-INF/context.xml`, such as an access-control Valve, disabling `deployXML` without creating the corresponding external configuration can prevent the Context from starting or leave it unprotected as expected. Therefore, before enabling this policy, move required settings into administrator-controlled descriptors and check logs after deployment.

On a Standard Host, `deployXML` typically defaults to `true` when no Security Manager is present; when running with Security Manager, the default may be `false`. Do not rely on sample installation defaults: verify the actual Host configuration.

### 6.2. copyXML

`copyXML` is also an attribute of Standard Host. It determines whether Tomcat copies an embedded Context descriptor from the application into the XML base during deployment.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployXML="true"
    copyXML="true">
</Host>
~~~

`copyXML` defaults to `false`. When set to `true`, the descriptor is extracted from `META-INF/context.xml` and copied into the XML base with a filename matching the context path. On subsequent startups, the externally copied file takes precedence, even if the descriptor inside the WAR is newer.

This means that once `copyXML` has created `inventory.xml`, editing `META-INF/context.xml` inside the WAR will not necessarily update the running configuration. Administrators must know which file is the effective source and manage its lifecycle.

If `deployXML=false`, `copyXML` has no effect because Tomcat does not parse the packaged descriptor to copy it.

### 6.3. Comparison Table

| Attribute | Question it answers | When enabled |
|---|---|---|
| deployXML | Should `META-INF/context.xml` inside the application be read? | Tomcat accepts packaged Context configuration |
| copyXML | Should embedded descriptors be copied into the XML base? | Creates an external descriptor file; subsequent runs prioritize the external file |

For production environments with strict control requirements, a common practice is for administrators to maintain external descriptors and set `deployXML=false` so applications cannot modify container configuration themselves.

## 7. Examples of Choosing Descriptor Location by Environment

Suppose the Inventory application is deployed at context path `/inventory`, but each environment connects to a different database.

### Option A: Package Configuration with the WAR

~~~text
inventory.war
└── META-INF/context.xml
~~~

Choose this option when Tomcat settings are shared across environments and contain no environment-specific information. The development team can version the file alongside the application. Do not put passwords, private keys, internal infrastructure addresses, or secret information in the WAR.

### Option B: Separate External Descriptor per Environment

~~~text
Environment: staging
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
    -> DataSource points to staging database

Environment: production
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
    -> DataSource points to production database
~~~

Both environments use the same WAR but have Context descriptors deployed separately by administrators. This separates the artifact from infrastructure configuration. Ensure secrets are managed securely and each descriptor file has only necessary read permissions.

### Option C: WAR Located Outside appBase

When the WAR is stored outside `appBase`, an external descriptor can specify `docBase`:

~~~text
/srv/tomcat-apps/inventory.war
$CATALINA_BASE/conf/Catalina/localhost/inventory.xml
~~~

~~~xml
<Context docBase="/srv/tomcat-apps/inventory.war">
    <!-- Context-specific configuration -->
</Context>
~~~

In this example, the name `inventory.xml` defines context path `/inventory`; `docBase` points to the WAR outside `appBase`. If the WAR is already inside `appBase` with a name matching the context path, `docBase` typically does not need to be declared in the external descriptor.

Avoid placing a WAR inside `appBase` while simultaneously declaring a `docBase` pointing to that same WAR in an incompatible deployment setup. This can cause duplicate deployment or unpredictable auto-deployment behavior. If `docBase` must be used, place the application outside `appBase` and verify the Host's deployment rules.

## 8. Why Not Declare Context Directly in server.xml?

Tomcat still supports declaring `Context` inside the `Host` element of `server.xml`, but Tomcat documentation discourages this for ordinary application configurations. The reason is that `server.xml` is a Server-level configuration file; changing a Context there usually requires restarting Tomcat to reload the main configuration. In contrast, external Context descriptors allow per-application management and work with `autoDeploy`.

Static declarations in `server.xml` can also interact with default Context settings and automatic deployment mechanisms. If the same application is both statically declared and discovered in `appBase`, there is a risk of duplicate deployment. Use this approach only when you thoroughly understand the `deployOnStartup`, `autoDeploy`, `path`, and `docBase` attributes of Host/Context.

For ordinary applications, prefer:

1. Placing the WAR in `appBase` named after the context path when using automatic deployment rules.
2. Placing a dedicated Context descriptor in the XML base when administrator-controlled configuration is needed.
3. Using `META-INF/context.xml` when intentionally bundling Tomcat-specific configuration with the application and permitted by Host policy.

## 9. autoDeploy, deployOnStartup, and Impact of Descriptor Changes

Host has two attributes related to the deployment lifecycle:

- `deployOnStartup` determines whether Tomcat deploys applications found in `appBase` or XML base at startup.
- `autoDeploy` determines whether Tomcat periodically checks files in `appBase` and XML base while running to detect new/modified applications or descriptors.

On a Standard Host, both are typically enabled by default. When `autoDeploy=true`, changing an external Context descriptor can trigger a web application reload. Depending on the type of change and involved files, Tomcat may reload or redeploy. Redeploying can create a new Context and lose in-memory sessions if no appropriate persistence/recovery mechanism is in place.

Therefore, do not arbitrarily edit production descriptors during peak hours. Use a controlled release process:

1. Identify the exact XML base of the Host and the effective descriptor file.
2. Back up the current descriptor version according to configuration policy.
3. Verify the new XML has exactly one `Context` element, valid attributes, and valid resource paths.
4. Deploy the change during an appropriate window or via a standardized rollout process.
5. Read Tomcat logs to confirm the Context reloaded/deployed successfully.
6. Verify endpoints, DataSources, sessions, and related dependencies.
7. If errors occur, restore the previous descriptor and perform reload/redeploy per system operating procedures.

If the organization wants deployments only on restart or via approved release tools, evaluate the `autoDeploy`/`deployOnStartup` policy and management tools in use. Disabling `autoDeploy` does not automatically replace the entire deployment workflow; ensure the release method still creates the Context at the right time.

## 10. Security and Change Permission Management

A Context descriptor can declare resources, Valves, session managers, and attributes affecting how the container handles the application. Therefore, write permission on descriptor files is part of Tomcat administrative privilege.

Principles to apply:

- In hosting environments or with untrusted WARs, consider setting `deployXML=false` and maintaining administrator-owned external configurations.
- Restrict write access to `$CATALINA_BASE/conf`; the application runtime account should not have permission to edit descriptors.
- Do not place passwords, tokens, private keys, or secret information in WARs or repositories.
- Use a secret store or appropriate property source mechanism to supply secrets to runtime configuration.
- Grant only necessary permissions for `docBase` directories, certificate files, and resources that the Context must read.
- Review privileged settings or broadened access scopes before accepting descriptors from applications.
- Track descriptor changes in a configuration management system with designated approval ownership.

Placing a descriptor outside the WAR does not automatically make the system secure. If everyone has write access to `conf`, or if the file contains plaintext secrets readable by many accounts, risks remain. Combine OS permissions, secret management, deployment workflows, and change monitoring.

## 11. Troubleshooting When Context Descriptors Do Not Take Effect

| Symptom | Possible cause | Verification step |
|---|---|---|
| Application deploys but ignores settings in META-INF/context.xml | `deployXML=false` or an external descriptor takes higher precedence | Check Host attributes and files in the XML base |
| Edited META-INF/context.xml but old config is still used | External `inventory.xml` exists or `copyXML` previously copied the descriptor | Check external descriptors and update the actual effective source |
| External Context descriptor not found | Wrong `CATALINA_BASE`, Engine/Host name, or `xmlBase` | Cross-check `server.xml`, Host settings, and actual path |
| Application deployed at wrong context path | XML filename does not match ROOT, `#`, or version rules | Check base filename and expected context path |
| Context fails to start after setting deployXML=false | Required setting existed only in the embedded descriptor | Move required configuration to an external descriptor and redeploy |
| Application deployed twice or duplicate Context | `docBase` sits inside `appBase`, inconsistent filenames, or static declaration with `autoDeploy` | Check `appBase`, `docBase`, XML base, and Host settings |
| JNDI DataSource does not exist | Resource not loaded, wrong JNDI name, or missing library/driver | Read deploy logs, match Resource name and classloader containing driver |
| Descriptor edit triggers unexpected application reload | `autoDeploy` is watching the XML base | Check `autoDeploy` and file modification history |
| XML parse error | Malformed XML, improper escaping, or invalid attributes | Read parser error in logs and revalidate the XML file |

When investigating, check in order: Context path and filename; actual XML base; external descriptor; `deployXML`/`copyXML`; XML content; and finally resources such as JNDI, certificate files, or `docBase`. This order confirms Tomcat is reading the right file before debugging inside the configuration.

## 12. Context Descriptor Deployment Checklist

Before pushing changes to production, confirm:

- [ ] Identified the exact Host and XML base of the instance.
- [ ] Decided clearly whether configuration lives in `META-INF/context.xml` or an external descriptor outside the WAR.
- [ ] External descriptor filename accurately reflects the context path, including `ROOT` and `#`.
- [ ] No `path` attribute is declared in auto-deployed descriptors; context path is derived from the filename.
- [ ] If `docBase` is used, the path is verified and the application sits outside `appBase` per proper deployment rules.
- [ ] Checked whether an external descriptor is overriding `META-INF/context.xml`.
- [ ] `deployXML` and `copyXML` are intentionally configured per security and release policy.
- [ ] No real secrets exist in the WAR, Git, or configuration files readable by unauthorized users.
- [ ] XML is valid and has exactly one root `Context` element.
- [ ] Assessed reload/redeploy and session impact when changing the descriptor.
- [ ] Logs confirm Context started, Resources/JNDI loaded, and endpoints work.
- [ ] Previous configuration backup and rollback procedure are ready.

## 13. Official References

- [Apache Tomcat 10.1 - The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context descriptor locations, filename rules, Context attributes, and precedence.
- [Apache Tomcat 10.1 - The Host Container](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): `appBase`, `xmlBase`, `deployXML`, `copyXML`, `autoDeploy`, and `deployOnStartup`.
- [Apache Tomcat 10.1 - Automatic Application Deployment](https://tomcat.apache.org/tomcat-10.1-doc/config/automatic-deployment.html): behavior when WARs, application directories, and Context XML files are added or changed.
- [Apache Tomcat 10.1 - Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): deployment controls and risks of allowing applications to supply Context descriptors.

Examples in this article use the Tomcat 10.1 structure as a baseline. Certain attributes, defaults, or behaviors may vary across Tomcat branches. Before deploying, verify against the configuration documentation of the exact version in operation.

Context descriptors deliberately separate container configuration from application configuration. `META-INF/context.xml` suits cases where Tomcat-specific configuration can travel with the artifact; external descriptors suit cases where administrators need per-environment control and restricted application privileges. Understanding filenames, XML base, precedence order, `deployXML`, and `copyXML` enables development and operations teams to deploy WARs reliably, avoid ignored configurations, and reduce risk when modifying production systems.
