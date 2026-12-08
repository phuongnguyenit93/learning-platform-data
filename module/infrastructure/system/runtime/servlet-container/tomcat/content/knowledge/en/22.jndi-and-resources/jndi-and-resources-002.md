# Resource, ResourceLink, and Shared Resources

In a Java web application running on **Apache Tomcat**, many components need to connect to external services: a database, SMTP, a configuration object, or a user store. If every servlet created its own JDBC pool, read connection passwords itself, and hardcoded server addresses into source code, multi-environment deployments would be hard to control. Tomcat provides a **JNDI naming context** so applications request a resource by **logical name**, while the container decides where the real resource is created and how it is configured.

The two most important configuration elements are:

- **`<Resource>`:** declares a resource and the attributes needed to create/use it, either at the **Context** level or within the Server's **GlobalNamingResources**.
- **`<ResourceLink>`:** lets a Context **reference** a resource already created in **GlobalNamingResources**. ResourceLink is not a separate copy of the DataSource or target object.

A globally declared database pool can be used by multiple WARs through separate ResourceLinks. This reduces the number of independent pools but increases shared coupling: pool exhaustion, configuration changes, or credential updates can affect multiple applications simultaneously. This lesson explains when to share and when to keep resources separate.

## Learning objectives

After this lesson, you will be able to:

- Distinguish an application's `java:comp/env` from Tomcat's global JNDI namespace.
- Explain the relationship between `web.xml`, `Context`, `Resource`, `GlobalNamingResources`, and `ResourceLink`.
- Declare and use a Context-local JDBC `DataSource` for a WAR.
- Create a global DataSource and grant links to two applications under two different logical names.
- Write a Servlet that looks up JNDI properly, closes connections back to the pool, and handles errors safely.
- Distinguish shared pools, shared credentials, `singleton`, and independent per-Context resources.
- Recognize the roles of factories, drivers/classloaders, lifecycle, and secret management.
- Diagnose `NameNotFoundException`, `ClassCastException`, missing drivers, pool errors, and configuration conflicts.
- Plan restarts/rolling deployments, monitoring, and protection of shared resources in production.

## 1. What problem does JNDI solve in Tomcat?

**JNDI (Java Naming and Directory Interface)** is a Java SE API, typically used via `javax.naming.InitialContext`, that lets programs look up objects by name. Tomcat supplies a naming implementation for deployed web applications, with an isolated **component environment naming context** per application.

For example, code inside the WAR only knows the name `jdbc/CatalogDB`, without hardcoding:

~~~java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/CatalogDB");
~~~

In development, `jdbc/CatalogDB` can point to a local PostgreSQL instance. On staging and production, the exact same WAR and logical name can be configured as DataSources pointing to different systems. Separating the **resource name** from the **resource configuration** makes applications much easier to deploy.

JNDI here is **not a remote HTTP service**, and Tomcat does not automatically become a full Jakarta EE application server simply by providing a naming service. Tomcat supports naming/resource factories suited to a servlet container; JTA, JMS, or other EE services must be evaluated separately and never assumed to be fully available by default.

### 1.1. Participating components

| Component | Role | Scope |
|---|---|---|
| `InitialContext` / `Context.lookup()` | API called by application code to find a name | Java code within a valid naming environment |
| `java:comp/env` | Root of logical resource names per component/webapp | Single web application |
| `<resource-ref>` in `WEB-INF/web.xml` | Declares dependencies required by the WAR | Application metadata |
| `<Resource>` in `<Context>` | Defines a resource owned by a Context | Single web application |
| `<GlobalNamingResources>` | Defines Server-level resources | Entire Tomcat instance |
| `<ResourceLink>` in `<Context>` | Provides a reference path from a Context to a global resource | Context granted access |
| `ObjectFactory` / DataSource factory | Creates the real object from configuration attributes | Depends on resource/factory type and classloader |

**ResourceLink does not make every global resource visible to a Context.** Each link points to **one name** in the global context, with an explicitly declared local name and type.

## 2. Two namespaces: Context-local and Global

Tomcat maintains one namespace per application and one global namespace belonging to the Server. This can be visualized as:

~~~text
Tomcat Server
|
+-- GlobalNamingResources
|   |
|   +-- jdbc/SharedOrdersPool  ---> DataSource/Pool G
|   +-- UserDatabase          ---> UserDatabase object
|
+-- Host
    |
    +-- Context /catalog
    |   |
    |   +-- java:comp/env/
    |       +-- jdbc/CatalogDB ------ ResourceLink ------> Pool G
    |       +-- mail/CatalogMail ---- Local Resource
    |
    +-- Context /reports
        |
        +-- java:comp/env/
            +-- jdbc/ReportingDB --- ResourceLink ------> Pool G

Without ResourceLink:
Context /other does not automatically see jdbc/SharedOrdersPool.
~~~

In the diagram, `jdbc/CatalogDB` and `jdbc/ReportingDB` are **two separate names in two namespaces**, yet both point to the same `DataSource`. If the DataSource creates a single connection pool, both WARs share its pool limit, backend database, and credentials.

### 2.1. JNDI naming rules

- In `<Resource name="jdbc/CatalogDB">` or `<ResourceLink name="jdbc/CatalogDB">`, `name` is the **relative** name under `java:comp/env`.
- Applications look up using the full path `java:comp/env/jdbc/CatalogDB` or look up `java:comp/env` first and then call `lookup("jdbc/CatalogDB")`.
- `global` on `ResourceLink` is the **name of the resource in GlobalNamingResources**, not a full Java URL.
- JNDI names are strictly case- and spelling-sensitive; `jdbc/CatalogDB` differs from `jdbc/catalogdb`.
- Each Context has its own naming environment, even on the same hostname and inside the same Tomcat JVM.

Do not confuse `java:comp/env` with `java:global` from full Jakarta EE application servers. In Tomcat, the documented access pattern for webapp resources is `java:comp/env/...`.

## 3. Local Resource: one Context owning its own DataSource

Suppose `catalog.war` needs to read its own DB. If no other application needs to share its credentials or pool, the simplest approach is to declare `<Resource>` directly inside its Context.

### 3.1. An application's Context descriptor

Example `$CATALINA_BASE/conf/Catalina/localhost/catalog.xml` file for Context `/catalog` on Host `localhost`:

~~~xml
<Context>
    <Resource name="jdbc/CatalogDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/catalog"
              username="catalog_app"
              password="REPLACE_WITH_MANAGED_SECRET"
              initialSize="0"
              maxTotal="20"
              minIdle="2"
              maxIdle="10"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</Context>
~~~

This is an **illustrative configuration**, not a secret-hardened production configuration. You must install the right JDBC driver version on a classpath loadable by Tomcat, size the pool for the database, and protect account credentials. The actual Host path may not be `localhost`, especially with virtual hosting.

| Attribute | Meaning | Operational notes |
|---|---|---|
| `name` | Local logical name under `java:comp/env` | Must match the name used in the app |
| `type` | JNDI object type | For JDBC, `javax.sql.DataSource` |
| `auth="Container"` | Container manages resource authentication details | Does not turn the DB account into web user permissions |
| `factory` | Object factory used to create the resource | Compatible class must exist in Tomcat |
| `driverClassName`, `url` | Driver and DB endpoint | Driver may require separate TLS/CA config |
| `username`, `password` | **DB connection** credentials | Never commit plaintext secrets to a repository |
| `maxTotal` | Total connections borrowable concurrently | Must balance against DB `max_connections` |
| `maxWaitMillis` | Wait limit when the pool has no free connections | Waiting too long causes cascading timeouts |
| `validationQuery`, `testOnBorrow` | Verifies connection before checkout | Incurs query cost; benchmark it |

Tomcat provides a default JDBC pool based on DBCP 2 for typical DataSource factories; some deployments use `tomcat-jdbc` pool or a chosen factory. Property names can **differ** across pool implementations, so never copy DBCP2 attributes to another factory without checking its documentation.

### 3.2. Impact of local scope

A Resource inside Context `/catalog` is only published in `/catalog`'s naming environment. `/reports` cannot call `java:comp/env/jdbc/CatalogDB` and expect to see `/catalog`'s resource by default. If two Contexts both define a Resource named `jdbc/CatalogDB`, they are normally **two distinct resource configurations**, not a shared pool.

As the number of applications grows, having each application run its own pool with `maxTotal=20` can impose a very high total connection count on the database. Even so, **separate pools** offer capacity and credential isolation, so do not switch to global just to reduce the number of config files.

## 4. Declaring requirements in WEB-INF/web.xml

A WAR can declare a resource dependency using `<resource-ref>`:

~~~xml
<resource-ref>
    <description>Catalog JDBC connection pool</description>
    <res-ref-name>jdbc/CatalogDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

This is a **fragment** placed inside a valid `<web-app>`, following the element order of the corresponding Servlet schema.

Tomcat can expose a Resource defined directly in `Context` even without a matching `resource-ref` in `web.xml`. Nevertheless, Tomcat documentation **recommends keeping `resource-ref` declarations** to document dependencies clearly and improve maintainability/container portability.

Common pitfall: `<resource-ref>` does not itself contain the JDBC URL, username, password, or pool size. Those deployment attributes belong to `<Resource>` or factory/container configuration. Having only `web.xml` without a valid factory/config can cause lookups to fail.

### 4.1. Java namespaces do not change with the Servlet namespace

| Feature | Tomcat 9 | Tomcat 10.1/11 |
|---|---|---|
| Servlet API | `javax.servlet.*` | `jakarta.servlet.*` |
| JNDI API (Java SE) | `javax.naming.*` | `javax.naming.*` |
| JDBC DataSource (Java SE) | `javax.sql.DataSource` | `javax.sql.DataSource` |
| Jakarta API Mail resource | Depends on mail branch/API | `jakarta.mail.Session` with suitable library |

**Do not change `javax.sql.DataSource` to `jakarta.sql.DataSource`:** that type does not exist. Likewise, `InitialContext` still belongs to `javax.naming`, not `jakarta.naming`.

## 5. Java code to obtain the resource and follow proper lifecycle

In a `catalog` application running on Tomcat 10.1/11, a servlet can look up a DataSource once at initialization and then **borrow a connection per request**. The example below uses `SELECT 1` for illustration, not as a production-ready public health endpoint.

~~~java
package com.example.catalog.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/internal/db-check")
public final class DatabaseCheckServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/CatalogDB");
        } catch (NamingException | ClassCastException ex) {
            throw new ServletException("Catalog DataSource unavailable", ex);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement("SELECT 1");
             ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                response.sendError(503);
                return;
            }
            response.setContentType("text/plain");
            response.setCharacterEncoding("UTF-8");
            response.getWriter().write("ready");
        } catch (SQLException ex) {
            getServletContext().log("Database check failed", ex);
            response.sendError(503);
        }
    }
}
~~~

In production, allow only trusted monitoring networks or appropriate service accounts to access such endpoints; never expose DB details, exceptions, server names, or secrets to clients. A `SELECT 1` only proves the ability to run a query on the current connection; it **does not** prove all business functions or downstream dependencies are ready.

**Critical rule:** A `DataSource` is normally shared and thread-safe by pool design. Each request borrows a `Connection`, uses it within a short scope, and calls `close()` to **return it to the pool**. Never store a `Connection` or `ResultSet` in a static field, session, or shared Servlet field. Never call `close()` on a **global DataSource/pool** from the application to "clean up" after a request.

### 5.1. Looking up via the environment context

The two approaches below are equivalent for a local resource named `jdbc/CatalogDB`:

~~~java
javax.naming.Context initial = new InitialContext();
DataSource a = (DataSource) initial
        .lookup("java:comp/env/jdbc/CatalogDB");

javax.naming.Context env = (javax.naming.Context) initial
        .lookup("java:comp/env");
DataSource b = (DataSource) env.lookup("jdbc/CatalogDB");
~~~

Do not look up `jdbc/SharedOrdersPool` in the global naming context from application code simply because that name exists in `server.xml`; the name application code should use is the one **granted via its Context**.

### 5.2. Annotation injection

Tomcat supports resource injection for certain container-managed components:

~~~java
@jakarta.annotation.Resource(name = "jdbc/CatalogDB")
private javax.sql.DataSource dataSource;
~~~

Whether this works depends on the actual component/lifecycle and having the Resource configured in the Context. Never assume Tomcat injects into **every Java object** created via `new`, arbitrary framework-instantiated objects, or standalone threads. Explicit lookup via `InitialContext` is often easier to diagnose when injection boundaries are unclear.

## 6. Global Resource: declare once Server-wide

If `catalog` and `reports` genuinely need to share the same pool, a resource can be defined in `GlobalNamingResources`, under `Server` in `$CATALINA_BASE/conf/server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrdersPool"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="orders_shared"
              password="REPLACE_WITH_MANAGED_SECRET"
              maxTotal="30"
              minIdle="2"
              maxIdle="10"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</GlobalNamingResources>
~~~

This is an example of **part of a Server configuration**; do not add a second `<GlobalNamingResources>` when the Server already has one. Add `<Resource>` inside the existing element while preserving other resources, especially `UserDatabase` which a Realm may be using.

**Important:** after placing the Resource here, `/catalog` and `/reports` **still cannot see it**. Tomcat documentation specifies that the global JNDI context is completely separate from per-webapp contexts; to grant access to a WAR, you must create a `<ResourceLink>`.

## 7. ResourceLink: exposing a global resource to a Context

In `/catalog`'s Context descriptor:

~~~xml
<Context>
    <ResourceLink name="jdbc/CatalogDB"
                  global="jdbc/SharedOrdersPool"
                  type="javax.sql.DataSource" />
</Context>
~~~

In `/reports`'s Context descriptor:

~~~xml
<Context>
    <ResourceLink name="jdbc/ReportingDB"
                  global="jdbc/SharedOrdersPool"
                  type="javax.sql.DataSource" />
</Context>
~~~

The two links have **different local names**, yet both point to the same global name. The `catalog` application calls:

~~~java
new InitialContext().lookup("java:comp/env/jdbc/CatalogDB");
~~~

The `reports` application calls:

~~~java
new InitialContext().lookup("java:comp/env/jdbc/ReportingDB");
~~~

Neither application needs to know the global name in its source code. This allows changing how the resource is provisioned through configuration without having to modify each WAR, provided the DataSource contract and DB schema remain compatible.

### 7.1. Exact meaning of attributes

| ResourceLink attribute | Example value | Interpretation |
|---|---|---|
| `name` | `jdbc/CatalogDB` | Name that **this application** looks up under `java:comp/env` |
| `global` | `jdbc/SharedOrdersPool` | Name of the Resource in `GlobalNamingResources` |
| `type` | `javax.sql.DataSource` | Java type expected by the application |
| `factory` (optional) | Matching ObjectFactory | Used for advanced linking behavior, unnecessary for default setups |

`ResourceLink` **does not** repeat the JDBC URL, `maxTotal`, driver, or password in standard configurations; those attributes belong to the global Resource. If you accidentally add `<Resource name="jdbc/CatalogDB">` in the same Context, you can hit unpredictable conflicts/precedence issues. Keep **one definition source per local name** and test the lookup.

### 7.2. Can ResourceLink be used at the global level?

Do not place `<ResourceLink>` inside `GlobalNamingResources` and assume it automatically grants access to all WARs. Application links are declared in the **Context** (or default Context applied to applications). Tomcat documentation describes `GlobalNamingResources` as where resources are defined; Context `ResourceLink` is the bridge bringing a resource into the per-webapp namespace.

If you want to apply a ResourceLink to **every application** via `$CATALINA_BASE/conf/context.xml`, recognize that this is a broad permission change: every Context inheriting the default configuration can look up that resource, including WARs deployed later. Use this only when all applications in the instance share the same trust level.

## 8. Properly understanding "shared resources"

A shared configuration file **does not mean** a shared pool. Distinguish these three patterns:

| Configuration placement | Typical resource count | Impact when one app exhausts its pool |
|---|---|---|
| Each Context has its own `<Resource>` | One resource/pool per Context | Affects mainly that app, though shared DB still bears load |
| `<Resource>` in `GlobalNamingResources` + multiple `<ResourceLink>`s | One global resource referenced by multiple apps if singleton | Can force the other apps to wait for connections |
| `$CATALINA_BASE/conf/context.xml` contains default `<Resource>` | Resource config applied **per Context** | Each Context gets its own resource by lifecycle, not a single global pool just because config looks identical |

The actual number of objects also depends on `singleton`, the object factory, Context lifecycle, and pool implementation. Still, the design rule is: **if two WARs should reference the same global DataSource, use GlobalNamingResources + ResourceLink**, not duplicate XML blocks.

### 8.1. Capacity planning for a shared pool

Suppose the global `DataSource` has `maxTotal=30`:

- `/catalog` might hold 28 connections concurrently.
- `/reports` trying to borrow 10 new connections will only find around 2 slots if `catalog`'s connections have not been returned.
- `reports` requests must wait up to `maxWaitMillis` or fail due to no available connections.

These numbers are a **theoretical illustration** for a single pool; reality also involves database limits, active connection counts, query costs, and pool lifecycle. Two ResourceLinks do not grant 30 connections per WAR. This is why a shared pool can cause the **noisy-neighbor effect**.

### 8.2. Shared pool means shared credentials

If two Contexts both reference the same default global `DataSource`, they typically access the database using the **same DB account**, with the exact same granted privileges. ResourceLink only restricts **which applications see the resource**; it does not isolate schemas, rows, or tenants that the JDBC account is permitted to read.

Tomcat has an advanced `DataSourceLinkFactory` mechanism for certain cases requiring links with different credentials, but this depends on the specific factory/version and still requires understanding pool and DB privilege boundaries. Never assume changing the `name` of a ResourceLink isolates credentials or tenants. In multi-tenant systems with differing trust levels, prefer **separate pools/credentials** and enforce permissions at the DB layer.

### 8.3. Level of sharing is not the same as trust level

Two Contexts sharing a JVM do not necessarily share the same owner or sensitivity level. If one WAR is compromised and holds a ResourceLink to a pool privileged to read another application's data, JNDI **does not** stop the WAR from exercising those DB permissions. Apply least privilege at the DB layer and in deployment policies; in mutually untrusted environments, consider separate instances/processes/clusters.

## 9. singleton and closeMethod: do not confuse with "shared"

A `<Resource>` has attributes:

- `singleton="true"` (normally the default): multiple lookups of the **same resource** return the same Java object.
- `singleton="false"`: the factory may create a different object per lookup, suitable for certain custom resources.
- `closeMethod`: lets Tomcat invoke a cleanup method when the resource's lifecycle ends, if the factory/object supports it.

Example custom resource solely to illustrate the attributes:

~~~xml
<Resource name="bean/ReportFormatter"
          type="com.example.shared.ReportFormatter"
          factory="com.example.shared.ReportFormatterFactory"
          singleton="true"
          closeMethod="close" />
~~~

This is **not yet runnable** because real classes and a factory with the matching cleanup method signature are required per configuration/documentation. For a global resource, cleanup belongs to the Server/global naming lifecycle and should not be closed arbitrarily by a referencing WAR.

For `javax.sql.DataSource`, Tomcat documentation requires `singleton=true` for JMX DataSource registration; the default is true. Do not flip it to false to try creating a "separate pool per ResourceLink" without understanding the object factory and lifecycle. When you need an independent pool, declare a separate Resource.

## 10. Where can JNDI configuration live?

| File/location | Purpose | Scope/impact |
|---|---|---|
| `WEB-INF/web.xml` | Declares `resource-ref`, `resource-env-ref`, `env-entry` | WAR contract |
| `META-INF/context.xml` inside WAR | Packages Context resources with the app if deployment policy allows | That WAR's Context |
| `$CATALINA_BASE/conf/Catalina/localhost/catalog.xml` | Dedicated Context descriptor for `/catalog` on Host `localhost` | One specific Context |
| `$CATALINA_BASE/conf/context.xml` | Instance default Context | Applies to Contexts per Tomcat policy |
| `$CATALINA_BASE/conf/server.xml` / `GlobalNamingResources` | Global resources | One Server instance |
| Container classpath, typically `$CATALINA_BASE/lib` | Container-side JDBC drivers/factories | Visible to multiple Contexts and Tomcat internals |

If a WAR embeds `META-INF/context.xml` while the instance manages Context descriptors elsewhere, verify Tomcat's deploy/override rules and release tooling. Never edit multiple copies of context.xml hoping to guess which one applies; pick **one authoritative configuration source**, document how it deploys, and verify at runtime.

### 10.1. CATALINA_HOME and CATALINA_BASE

`CATALINA_HOME` holds the Tomcat installation binaries/libraries; `CATALINA_BASE` holds the configuration, appBase, and data of **one instance**. With multiple instances sharing HOME, placing global resources in each BASE allows different configurations across instances.

"Global resource" means global only **within a single Tomcat Server**, **not** shared across JVMs or a cluster. If you run Tomcat A and Tomcat B, two Servers with identical configurations create separate resources/pools, unless both connect to an external system that itself serves multiple processes.

## 11. Classloaders, JDBC drivers, and resource factories

A resource may be instantiated by classes at the **Tomcat/Common** layer, while consuming code resides in the **Webapp classloader**. Loader boundaries directly affect lookup/casting:

- JDBC drivers used by Tomcat-level factories normally must be placed where the **Common loader** can see them, such as `$CATALINA_BASE/lib` (or the appropriate installation lib). A driver solely in `WEB-INF/lib` may not be loadable by a global factory.
- The type returned by the resource must be visible to both the factory and the application with **matching class identity**. Two copies of a JAR defining the same interface under different loaders can trigger `ClassCastException` despite identical FQCNs.
- For a custom ObjectFactory, the factory implementation class must be visible to the loader Tomcat uses for JNDI, usually outside the WAR alone.
- Placing the same driver or library in both Common **and** `WEB-INF/lib` is not a reliable fix for classpath conflicts.

Tomcat 9, 10.1, and 11 all include Java SE `javax.sql.DataSource` and `javax.naming`. Migrating from Tomcat 9 to 10+ changes Servlet imports to `jakarta.servlet`, while JDBC/JNDI APIs stay unchanged.

### 11.1. Do JDBC drivers register automatically?

A driver can register with `DriverManager` or be loaded by a pool factory. With a container-managed `DataSource`, let the factory and `driverClassName`/driver discovery handle it rather than writing a servlet that initializes the driver in a static initializer and builds another pool.

During reload/redeploy, a JDBC driver or thread registered under the wrong loader scope can pin the old classloader and cause a leak. Tomcat has some leak-prevention mechanisms, but they do not replace application-managed cleanup. For a **global pool**, never close the resource when a single WAR undeploys, since another WAR might still be using it.

## 12. Resources are not always DataSources

Tomcat supports multiple types of resource factories depending on version and installed JARs:

| Resource | Typical type | Purpose | What to verify |
|---|---|---|---|
| JDBC DataSource | `javax.sql.DataSource` | Database connection pool | Driver, secrets, pool, DB rights |
| Mail Session | `jakarta.mail.Session` (newer Tomcat) | Email sending config | Jakarta Mail API/impl on the right classpath |
| UserDatabase | `org.apache.catalina.UserDatabase` | User/role source for UserDatabaseRealm | Global resource, file/JMX permissions |
| Generic JavaBean | App/library class | Custom configuration object | BeanFactory, JavaBean setters, and loader |
| UserTransaction | `jakarta.transaction.UserTransaction` per matching API | Certain container-assisted transactions | Tomcat servlet container is not a full JTA transaction manager |
| Env entry | `java.lang.Integer`, `String`, etc. | Simple scalar config value | Type conversion, override policy |

**Do not use the same XML template for every type.** A JDBC pool requires a factory/driver and has complex lifecycle rules. Mail requires Jakarta Mail libraries in the appropriate loader and is not bundled in full by default in Tomcat. UserDatabase typically lives in GlobalNamingResources and is referenced by a Realm; do not link it to a WAR just to let the WAR read the user file unless specifically required.

### 12.1. Environment entry vs. Resource

If you only need a small configuration parameter like a maximum item count:

~~~xml
<Context>
    <Environment name="feature/maxItems"
                 type="java.lang.Integer"
                 value="100"
                 override="false" />
</Context>
~~~

Application:

~~~java
Integer maxItems = (Integer) new InitialContext()
        .lookup("java:comp/env/feature/maxItems");
~~~

`<Environment>` fits simple scalar values; `<Resource>` constructs objects/services via a factory; `<ResourceLink>` references a global resource. The `override` attribute controls interactions between Environment and `env-entry` in the deployment descriptor: read the docs for your exact Tomcat version to avoid accidentally overriding production values.

## 13. ResourceLink and Realm/JNDI: same name, different lookup

An advanced case is `DataSourceRealm`: a Realm can reference a Tomcat-managed JNDI DataSource. However, **an Engine/Host-level Realm and web application code do not necessarily see the same namespace**.

For example:

- Global resource: `jdbc/AuthDB` in `GlobalNamingResources`.
- Engine-level Realm: `dataSourceName="jdbc/AuthDB"` and `localDataSource="false"` to resolve from the global naming context per Realm rules.
- WAR: `<ResourceLink name="jdbc/IdentityReadOnly" global="jdbc/AuthDB" type="javax.sql.DataSource"/>`, then look up `java:comp/env/jdbc/IdentityReadOnly`.

Do not configure a global Realm with a name **renamed by a local ResourceLink** and expect an Engine-level Realm to see inside a WAR's Context namespace. Tomcat documentation states clearly that a Realm must reference the **DataSource by its name in GlobalNamingResources or the appropriate Context**, not an alias created by ResourceLink.

Conversely, granting the same global AuthDB to a WAR means the WAR can use those DB credentials. Only create a ResourceLink when genuinely necessary and following least privilege; do not expose the identity management DB to every application.

## 14. Security: restricting permissions and configuration sources

### 14.1. Least privilege at the database

Do not share a DB account holding `CREATE/DROP/ALTER` privileges or read access across all schemas with every WAR. If `reports` only needs SELECT and `catalog` needs INSERT/UPDATE on a subset of tables, design separate pools/credentials or appropriate DB views/roles. ResourceLink is not an isolation mechanism at the row, user, or tenant level.

### 14.2. Protecting secrets

`server.xml` and Context descriptors may contain plaintext `password` values. In production:

- Restrict OS file permissions, backups, and repository/CI access.
- Fetch secrets from a secret manager via a deployment/PropertySource mechanism that your Tomcat instance **actually supports and has configured**.
- Do not assume an environment-variable-style placeholder string is automatically expanded by Tomcat in every version/setup.
- Avoid logging JDBC URLs containing credentials, raw Resource attributes, exceptions containing connection strings, or `Authorization` headers.
- Establish a rotation procedure: update the secret, reinitialize the appropriate pool/instance, verify new connections, and prepare rollback.

Strings like `REPLACE_WITH_MANAGED_SECRET` in examples **must not be used for real**. An XML file containing only a placeholder is not a runnable configuration.

### 14.3. Trust boundaries and JNDI lookups

Never accept a JNDI name from an end user and pass it directly to `InitialContext.lookup()`. Only look up names from an application-owned **allowlist**. Never accept JNDI provider URLs/factories/codebases from untrusted data. Local Tomcat JNDI is not an arbitrary Internet object-lookup service; enabling remote naming or custom ObjectFactories expands the attack surface.

If an untrusted WAR were allowed to deploy arbitrary Context descriptors, it might request overly broad ResourceLinks or resource sources depending on deployment policy. Protect WAR deployment permissions, Context descriptor edits, and GlobalNamingResources; only trusted administrators should be permitted to link sensitive resources.

### 14.4. Shared credentials and multi-tenancy

For two tenants with different trust levels, **do not** treat two ResourceLinks pointing to one global pool as a security boundary. A buggy code path in tenant A can exercise any privileges granted to the shared pool. For strong isolation, use separate DB accounts/pools, namespaces/processes/instances, and network controls as needed.

## 15. Resource lifecycle management and deployment

Resources are created and scoped to the lifecycle where they are declared:

- **Context-local Resource:** normally tied to the Context lifecycle. On reload/undeploy, the resource object can be closed and recreated according to factory/cleanup mechanisms.
- **Global Resource:** belongs to the Server; multiple Contexts may have ResourceLinks pointing to it. Stopping/reloading one Context **is no reason** to close a global pool still used by another WAR.
- **ResourceLink:** is a local binding. When a Context stops, the link is no longer resolvable through that Context's naming environment.
- **JDBC Connection:** an object borrowed from the pool that must be closed at the end of the transaction/request, never held across shutdown or stored in `HttpSession`.

Modifying `server.xml` or libraries in the Common loader usually requires **restarting the Tomcat instance**; redeploying a single WAR does not guarantee that global resources and factory classes are recreated. Modifying a Context descriptor can trigger Context redeploy/restart depending on deployment policy, and requirements around preserving sessions and transactions should be evaluated beforehand.

### 15.1. Instance restart vs. multi-node rollout

Two Tomcat instances in a cluster **do not share a global Java object**. If both define `jdbc/SharedOrdersPool`, each JVM owns its own pool even when connecting to the same database.

If the global pool has `maxTotal=30` per instance across 4 instances, potential connections from that group can reach **120**, not counting other apps' dedicated pools. Calculate DB capacity and total connection limits across the entire fleet, not just `maxTotal` on a single host.

### 15.2. Upgrading an application while sharing a pool

When the `catalog` WAR reloads, in-flight requests may be impacted. A global resource used by `reports` stays alive, yet DB schema or credential changes made for the new `catalog` version can break `reports`. Evaluate **backward compatibility of database migrations** and deploy in order rather than treating schema changes as internal to a single WAR.

## 16. Monitoring: shared resources need dedicated metrics

Key metrics for a JDBC pool:

| Metric | Purpose |
|---|---|
| Active/borrowed connections | Shows how many connections are currently in use |
| Idle connections | Shows available idle connections |
| Wait count/wait time | Detects pool contention |
| Borrow timeout/errors | Identifies pool exhaustion or DB unavailability |
| Connection validation failures | Detects network/database closing connections |
| Query latency / DB CPU / locks | Distinguishes insufficient pool capacity from a bottlenecked DB |
| Per-application request rate | Identifies which WAR is overloading the shared pool |
| DataSource JMX registration | Monitors the resource via appropriate tools when `singleton=true` |

Depending on the factory (DBCP2, Tomcat JDBC pool, custom), metric names and MBean registration differ. Never expose JMX or the Manager JMX Proxy publicly to collect metrics; use a least-privilege monitoring agent or exporter on a dedicated management network.

### 16.1. Illustrative calculation

Suppose:

~~~text
Global pool maxTotal = 40
catalog  : 25 active connections
reports  : 12 active connections
analytics:  3 active connections
Total    : 40 / 40 borrowed connections
~~~

A new request arriving at `reports` will have to wait for a connection to be returned, even though `reports` itself only uses 12 connections. Raising `maxTotal` to 80 will not necessarily fix the bottleneck if the DB lacks CPU, queries hold locks too long, or transactions are not closed. Measure connection hold times and trace which application/query drives the load.

## 17. Common JNDI errors and how to investigate

| Symptom | Possible cause | Check |
|---|---|---|
| `NameNotFoundException: jdbc/CatalogDB` | Wrong name or resource not bound into Context | Compare `Resource/ResourceLink name` with lookup |
| Global resource exists but WAR does not see it | Missing `ResourceLink` in Context | Check the active Context descriptor |
| `Cannot create resource instance` | Wrong factory/driver or missing dependency | Read Tomcat startup/Context logs and Common classpath |
| `ClassNotFoundException: org.postgresql.Driver` | JDBC driver invisible to resource factory's loader | Check JAR in `CATALINA_BASE/lib` and restart |
| `ClassCastException` casting DataSource/custom type | Mismatched `type`/classloader/JAR version | Print defining classloader and check for duplicate JARs |
| `SQLException: timeout waiting for idle object` | Pool exhausted or connections not returned | Check active/idle/wait, leaks, and DB latency |
| App A slows down App B | Two WARs sharing a global pool | Measure per-app usage, rate-limit, consider splitting pools |
| DB login error | Wrong, expired, or under-privileged secret | Check vault rotation, DB logs, privileges |
| `javax.naming.NoInitialContextException` | Code runs outside naming environment/no provider | Check call site, test runner, and Tomcat config |
| Context reloaded yet resource change had no effect | Resource actually lives in global/Common driver | Verify scope and plan an instance restart |
| Resource missing in staging | Descriptor/ResourceLink not deployed or wrong Host | Compare against authoritative release config |
| Runtime hits wrong backend DB | Local name mapped to wrong Global Resource | Check `ResourceLink global` and pool config |
| MBean missing | `singleton=false`, factory lacks JMX, different domain | Check Resource attrs and factory JMX support |

### 17.1. Layered debugging procedure

1. Record the application Context path, Host, Tomcat/JDK version, and the JNDI path looked up by code.
2. Verify `<resource-ref>` in the WAR has the right name and type (if declared).
3. Locate the **effective Context descriptor** and corresponding Resource or ResourceLink, rather than reading an undeployed context.xml.
4. If it is a ResourceLink, verify the `global` name exists in `GlobalNamingResources` on that exact instance.
5. Check classes/factories/drivers on the classpath Tomcat uses, without assuming JARs in the WAR are enough.
6. Read logs from the time the resource was created or first looked up, capturing the **root cause** of NamingException/SQLException.
7. For a shared pool, compare active/wait/errors and traffic across **all** sharing applications.
8. If secrets are involved, check the right source and rotation timing; never print passwords into tickets.
9. Test a small least-privilege connection in staging, then run monitored load/failover tests.
10. Fix the right scope, restart/redeploy accordingly, run smoke tests across all related apps, and keep a rollback ready.

### 17.2. Listing global resources via Manager

Tomcat's Manager text API has commands to list global resources if the account has appropriate admin permissions:

~~~text
/manager/text/resources
/manager/text/resources?type=javax.sql.DataSource
~~~

This reports **global naming resources**, not proof that `/catalog` has a ResourceLink or that DB connectivity works. Access only over HTTPS on an authorized management network; never open Manager/JMX Proxy to the Internet to diagnose JNDI.

## 18. Testing local Resource and global ResourceLink

In a lab, prepare Tomcat 10.1/11, a test PostgreSQL, a compatible JDBC driver, and two apps `catalog.war`/`reports.war` with operator-only endpoints.

### 18.1. Experiment A — local pool

1. Place `<Resource name="jdbc/CatalogDB">` in `/catalog`'s Context.
2. Declare `<resource-ref>` in `catalog/WEB-INF/web.xml`.
3. Deploy the WAR and invoke the Servlet from Section 5 from an authorized test network.
4. Confirm `lookup("java:comp/env/jdbc/CatalogDB")` succeeds and DB returns `SELECT 1`.
5. In `/reports`, try looking up the same name **without** configuring a Resource; observe the expected `NameNotFoundException`.
6. Measure active/idle on `catalog`'s pool, send concurrent requests, and verify connections return after each request.

### 18.2. Experiment B — global pool

1. Create `jdbc/SharedOrdersPool` under the Server's `GlobalNamingResources` and restart the instance as needed.
2. Remove/avoid the local Resource `jdbc/CatalogDB` to prevent collisions.
3. Create ResourceLink `jdbc/CatalogDB` in Context `/catalog` and `jdbc/ReportingDB` in Context `/reports`.
4. Leave `catalog`'s source code unchanged; `reports` looks up its local name.
5. Verify both Contexts reach the DB via the single global pool; measure active connections from both apps.
6. Set a low `maxTotal` limit **in the lab**, create concurrent connections, and observe noisy-neighbor contention.
7. Remove `reports`'s ResourceLink and redeploy the right Context: `reports`'s lookup must fail, while `catalog` keeps its link.
8. Restore configurations, resource permissions, and test secrets properly.

Never run destructive pool/secret experiments on production. Never use databases containing real data in lab exercises.

## 19. Misconceptions to avoid

- **"If a Global Resource exists, every WAR can look it up."** False: a ResourceLink must be granted in the Context or via default Context policy.
- **"Two Contexts with the same jdbc/X name share a pool."** False: local names live in separate namespaces; if both declare a local Resource, they are normally two resources.
- **"ResourceLink creates an additional DB pool."** False in typical singleton global setups: the link references the existing resource.
- **"ResourceLink guarantees tenant isolation."** False: underlying DB privileges, pool capacity, and data can still be shared.
- **"Having the JDBC driver in WEB-INF/lib is always enough."** False for factories loaded by Tomcat/Common; inspect the classloader.
- **"Tomcat 10 changed javax.sql to jakarta.sql."** False: JDBC and JNDI remain Java SE.
- **"Close the DataSource after every request to prevent leaks."** False: only close the borrowed `Connection`/`Statement`/`ResultSet`; never shut down a shared pool.
- **"Editing server.xml and reloading one WAR applies it."** False: changing global resources normally requires an instance restart.
- **"A shared global resource is shared across Tomcat nodes."** False: global only means within one Server/JVM.
- **"A single powerful shared DB account simplifies operations."** Easy to set up, yet widens the blast radius; prefer least privilege and splitting pools when needed.

## 20. Production deployment checklist

- [ ] Clearly decided whether each resource belongs in a dedicated Context or GlobalNamingResources.
- [ ] `java:comp/env/...` names in code, `resource-ref`, and `Resource/ResourceLink name` match.
- [ ] `ResourceLink global` points to a real resource existing in the same Tomcat Server.
- [ ] Every Context granted a link is reviewed for permissions; sensitive links are not placed carelessly in the default Context.
- [ ] `type`/factory/JAR class identity are compatible; JDBC driver is visible to the container loader.
- [ ] `javax.sql.DataSource` and `javax.naming` are used accurately on Tomcat 10+/Jakarta Servlet.
- [ ] Connections are closed with try-with-resources to return to the pool, never held across requests/sessions.
- [ ] Shared pools have capacity, maxWait, validation, and monitoring suited to the combined load of all apps.
- [ ] DB accounts, schema permissions, DB TLS, and secrets adhere to least privilege.
- [ ] Never log credentials, raw JNDI configurations, or full JDBC URLs containing sensitive info.
- [ ] Authoritative config source and restart/redeploy lifecycle per scope are defined.
- [ ] Tests confirm each WAR hits the right DB and not the wrong environment or tenant.
- [ ] Rollback plan exists for global resource/schema/credential changes, plus smoke tests for all linked Contexts.
- [ ] JMX/Manager are restricted to management networks; public endpoints never expose global resources.
- [ ] Pool exhaustion, DB loss, driver errors, secret rotation, and failover have been tested.

## 21. Summary

- `<Resource>` defines a resource; `<ResourceLink>` gives a Context a local name referencing a global resource.
- Tomcat separates `GlobalNamingResources` from each web application's `java:comp/env`; global resources do not appear automatically in every WAR.
- `<resource-ref>` in `web.xml` describes a dependency; URL/driver/credentials/pool belong to container configuration.
- A shared global DataSource can save connections and unify config, yet shares pool limits, credentials, and failure domains.
- Local resources isolate capacity/permissions, though they can increase total system connections.
- Classloaders, ObjectFactories, secret management, pool lifecycles, and scope must all be verified at deployment.
- JNDI naming is neither a tenant isolation boundary nor a secret management system.
- When production runs multiple Tomcat instances, global resources remain per-JVM; plan total capacity and test rollouts accordingly.

## References

- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — GlobalNamingResources Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html)
- [Apache Tomcat 11 — Context Configuration: Resource/ResourceLink](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Manager App: List Global Resources](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html)
- [Java SE 21 — InitialContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html)

Once you distinguish **local Resources**, **ResourceLinks to global resources**, and the **true scope of each connection pool**, you can configure Tomcat more consistently, reuse resources safely, avoid JNDI lookup confusion, and proactively diagnose incidents affecting multiple web applications in production.
