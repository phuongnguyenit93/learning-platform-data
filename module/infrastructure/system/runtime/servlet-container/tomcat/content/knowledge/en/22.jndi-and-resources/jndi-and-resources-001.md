# JNDI and the java:comp/env Namespace

In a Java web application running on Apache Tomcat, a Servlet often needs access to a DataSource, configuration values, a mail service, or a container-managed object. If the source code creates database connections itself and embeds addresses, accounts, and passwords in each class, every environment change requires modifying the code or artifact. **Java Naming and Directory Interface (JNDI)** provides an API for looking up objects by name, while **java:comp/env** is the component environment naming context (often abbreviated as **ENC**) that Tomcat implements for each web application.

For example, in application code, a Servlet only knows the logical name **java:comp/env/jdbc/InventoryDB**. Tomcat is responsible for binding this name to a DataSource configured for the Context. The development environment can point to a test database, staging to a staging database, and production to a production database, while the code calling the JNDI lookup stays the same.

JNDI is an **object naming and lookup mechanism**, not synonymous with a database, JDBC connection pool, secrets system, LDAP directory server, or remote access protocol. Proper configuration requires distinguishing the logical name, Context scope, where the resource is declared, the object provider, and the resource lifecycle.

This lesson belongs to the **JNDI and Resources** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module, delving into the architecture and operation of Apache Tomcat as a Servlet container for Java web applications: Connectors, Servlet lifecycle, classloaders, WAR deployment, sessions, JNDI, TLS configuration, logging, monitoring, performance, and production troubleshooting. The goal here is to read **java:comp/env** names accurately, create and look up resources, explain NameNotFoundException/driver/pool errors, and apply secure configuration policies across multiple environments.

## 1. What problem does JNDI solve?

Suppose an Inventory application needs PostgreSQL:

~~~java
// Hardcoding in code only to illustrate a design that should not be used.
String url = "jdbc:postgresql://db-prod.internal:5432/inventory";
String user = "inventory_user";
String password = "HARDCODED_PASSWORD_NOT_ALLOWED";
~~~

This approach makes the code aware of infrastructure details and creates a risk of credential exposure. Switching to JNDI:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

The application only knows a **contract name**. Tomcat administrators configure the concrete DataSource for the Context, including the driver, URL, pool limits, and database identity. A single codebase can be deployed across multiple environments without changing the lookup name.

### 1.1. Practical benefits

- **Decoupling deployment from code:** backend details change per environment, while code uses a stable logical name.
- **Lifecycle management:** the container or resource factory can create and close objects according to the Context lifecycle, depending on the resource type.
- **Configuration reuse:** multiple Servlets within the same Context can look up the same managed DataSource.
- **Resource control:** pool size, validation, and timeouts are configured at the layer responsible for resources.
- **Name scoping:** two WARs can use the same logical name while binding to different resources.
- **Auditability:** the existence of names and binding configurations can be verified when the application starts.

These benefits do not happen automatically just by calling InitialContext. If the application looks up the wrong name, exposes secrets in XML, closes a shared DataSource, or leaves connections unbounded, the system can still fail and become insecure.

## 2. Understanding java:comp/env as a scoped name

The JNDI API allows looking up by a name string. In Tomcat, names starting with **java:comp/env/** reference the JNDI environment belonging to the current web application.

~~~text
java:comp/env/
├── jdbc/
│   └── InventoryDB            -> javax.sql.DataSource
├── config/
│   ├── maxItems               -> java.lang.Integer
│   └── featureEnabled         -> java.lang.Boolean
└── mail/
    └── Notifications          -> Mail Session, if configured
~~~

This example is a **logical** structure, not physical directories created on disk. JNDI names use slashes to represent subcontexts, but they are not equivalent to file paths.

### 2.1. Meaning of name parts

| Component | Meaning |
|---|---|
| java: | Namespace standardized for Java EE/Jakarta EE environments |
| comp | Component scope in the naming convention |
| env | Environment naming context dedicated to the component's resources/configuration |
| jdbc/InventoryDB | Logical name agreed upon by the application and deployer |

For a web application on Tomcat, the ENC is typically organized at the **Context/webapp** scope. Two independent applications both looking up java:comp/env/jdbc/InventoryDB can receive two different DataSources without conflict, because the lookup is tied to the executing Context/classloader.

Tomcat is **not** a full Jakarta EE application server providing every enterprise service. Using this namespace does not mean all features such as JTA distributed transactions, EJB, or a JMS broker are available.

### 2.2. Two semantically equivalent ways to look up

Looking up the full name:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

Or obtaining the environment context first:

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.sql.DataSource;

Context env = (Context) new InitialContext()
        .lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/InventoryDB");
~~~

Do not confuse env.lookup("jdbc/InventoryDB") with new InitialContext().lookup("jdbc/InventoryDB"). Relative names are resolved from the **current Context**; if starting from the root InitialContext without the prefix, the lookup may not find the right ENC.

### 2.3. Commonly confused names

| String | How to interpret |
|---|---|
| java:comp/env/jdbc/InventoryDB | Full JNDI name that the application looks up |
| jdbc/InventoryDB | Relative name in the ENC, used after looking up java:comp/env |
| jdbc:postgresql://... | JDBC connection URL, **not** a JNDI name |
| inventory-db.internal | DNS hostname, not a JNDI name |
| /inventory | HTTP Context path, not a JNDI namespace |

A JNDI lookup does not "log into the database" directly from the name string. It returns the object bound by the factory/Context to that name; DataSource.getConnection is what actually obtains a connection from the pool or creates one according to the implementation.

## 3. JNDI Naming model in Tomcat

Components to distinguish:

~~~mermaid
flowchart TD
    A[Inventory Servlet / Service] --> B[InitialContext lookup]
    B --> C["java:comp/env/jdbc/InventoryDB"]
    C --> D[ENC of Context /inventory]
    D --> E[Resource binding or ResourceLink]
    E --> F[DataSource / ResourceFactory]
    F --> G[(Connection pool)]
    G --> H[(Database)]
~~~

Tomcat provides a naming implementation to construct the ENC, process resource declarations, and invoke the appropriate resource factory. Declarations can come from web.xml, the Context descriptor, and server.xml depending on type and scope.

### 3.1. Three related types of metadata

| Declaration source | Example | Responsibility |
|---|---|---|
| WEB-INF/web.xml | resource-ref, env-entry | Application declares requirements or name/type contracts |
| Context XML | Resource, Environment, ResourceLink | Tomcat binds names to concrete configs/objects for the webapp |
| server.xml/GlobalNamingResources | Server-wide Resource and UserDatabase | Declares global resources; webapps only use them via ResourceLink |

In some setups, Tomcat can create a binding when declaring a Resource in Context without needing resource-ref in web.xml; however, declaring the contract in web.xml helps configuration and tooling know what resources the application requires, especially when deploying across different containers.

### 3.2. A Resource is not itself a JDBC pool

A Resource entry with type javax.sql.DataSource is a configuration instructing Tomcat to create or provide a DataSource through the appropriate factory. JNDI can manage other object types such as a mail session or a JavaBean supplied by a factory.

Be sure to distinguish:

- **JNDI name:** where to find the object.
- **Resource definition:** object type and configuration parameters.
- **Object factory:** mechanism that creates the object.
- **Connection pool:** implementation managing JDBC connections.
- **Actual connection:** concrete resource borrowed and returned to the pool.

## 4. What goes into web.xml?

For a DataSource, a standard application declaration is:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <resource-ref>
        <description>Inventory relational database</description>
        <res-ref-name>jdbc/InventoryDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
        <res-sharing-scope>Shareable</res-sharing-scope>
    </resource-ref>
</web-app>
~~~

This example is compatible with the Jakarta Servlet 6.0 / Tomcat 10.1 deployment descriptor structure. **javax.sql.DataSource remains in Java SE** and does not change to jakarta.sql.DataSource when migrating an application from Tomcat 9 to Tomcat 10.

Important elements:

| Element | Meaning |
|---|---|
| res-ref-name | Relative name under java:comp/env |
| res-type | Class/interface of the object to look up |
| res-auth | Who is responsible for configuring authentication for the resource (Container or Application per spec contract) |
| res-sharing-scope | Hint/declaration of the resource reference sharing scope in the Jakarta EE model |

**res-auth=Container does not automatically ensure passwords are encrypted or allow the container to log in on behalf of users across every source.** Supplying and protecting credentials still depends on the resource factory, Tomcat configuration, and secrets infrastructure.

### 4.1. A contract and a binding

web.xml defines: "The application needs a DataSource named jdbc/InventoryDB". Context XML defines: "For this specific deployment, the name jdbc/InventoryDB points to a pool with this URL, driver, sizing, and credentials".

~~~text
WEB-INF/web.xml
    resource-ref name="jdbc/InventoryDB"
              type="javax.sql.DataSource"
          |
          v
Context /inventory
    Resource name="jdbc/InventoryDB"
             url="jdbc:postgresql://db.internal:5432/inventory"
             ...
          |
          v
Application lookup java:comp/env/jdbc/InventoryDB
~~~

Names must match **both in letter case and slashes**. If web.xml declares jdbc/InventoryDB but the code looks up java:comp/env/jdbc/inventorydb, some naming implementations will not treat them as the same name.

## 5. Resource in Context XML

A sample DataSource in a dedicated Context descriptor:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/inventory"
        username="INJECT_USER"
        password="INJECT_SECRET"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="5000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

This XML snippet illustrates the structure and commonly used attributes for the DBCP 2 pool provided by Tomcat in a suitable default configuration. The values INJECT_USER/INJECT_SECRET **are placeholders and must not be used as real credentials**. Production requires a secure secret-injection mechanism and checking property substitution/secret provider support in the Tomcat version in use. Never store real passwords in a Context XML file committed to Git.

### 5.1. Where is the Context descriptor placed?

With the default Host Catalina/localhost and the Inventory application:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── inventory.xml
~~~

This example represents the Context path /inventory in a typical Tomcat instance. If the application is deployed at root, the descriptor may be ROOT.xml. If the Engine/Host or xmlBase differs from the default, the path differs as well.

META-INF/context.xml can be packaged inside the WAR when the Host allows it, but configuration external to the WAR is usually more convenient for managing secrets and differences across environments. Check deployXML and copyXML policies as well as Tomcat's precedence for external descriptors so you do not edit an ineffective file by mistake.

### 5.2. Pool parameters that do not belong to the JNDI API

| Sample attribute | Meaning | Risk when misconfigured |
|---|---|---|
| maxTotal | Maximum active connections in a DBCP 2 pool | Too high exhausts DB connections; too low queues requests |
| maxIdle | Maximum idle connections retained | Holds too many unused connections |
| maxWaitMillis | Wait time to borrow a connection when the pool is saturated | Setting unlimited can hang requests |
| testOnBorrow | Validates a connection before handing it to the caller | Adds overhead if the validation query is not optimized |
| validationQuery | Query to check the connection | Wrong/expensive SQL slows down and breaks the pool |
| driverClassName | JDBC driver to create connections | Driver JAR is not in the required classloader |
| url | JDBC URL | Wrong environment, bad TLS/driver settings, or unreachable DB |

**These are attributes of the pool/factory, not inherent rules of JNDI.** If you use Tomcat JDBC Pool, HikariCP, or another factory, attribute names and defaults may differ. Do not copy maxTotal into an implementation that only supports maxActive or maximumPoolSize without reading its documentation.

### 5.3. Connection pool and total node count

If maxTotal=30 and 10 Tomcat pods are deployed, the theoretical maximum can reach **300 connections** for this DataSource alone, not counting other services, batch jobs, and administrative connections. Pool configuration must match the database's connection limit and actual workload; do not size based on a single node.

### 5.4. Avoid conflicting Context definitions for the same app in multiple places

Having a WAR with META-INF/context.xml alongside an external descriptor can raise the question: which configuration is active? Tomcat applies deployment precedence rules for Context XML; certain changes may also trigger redeployment when autoDeploy is enabled.

During investigation, record the Context path, Host, CATALINA_BASE, xmlBase, and the effective descriptor instead of editing both files and guessing which one resolves the Resource.

## 6. Looking up DataSource in a Servlet and managing connections

Once the DataSource is bound at java:comp/env/jdbc/InventoryDB, a Servlet can look it up during initialization and reuse the DataSource object for subsequent requests.

~~~java
package com.example.inventory;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;

@WebServlet("/internal/db-check")
public class DatabaseCheckServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/InventoryDB");
        } catch (NamingException | ClassCastException error) {
            throw new ServletException(
                    "Unable to find DataSource InventoryDB", error);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.isValid(2)) {
                response.sendError(
                        HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                return;
            }
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("database reachable");
        } catch (SQLException error) {
            // Log internally with request ID; do not return URL/credentials.
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        }
    }
}
~~~

This example uses annotations and the Servlet API per Jakarta Servlet 6 / Tomcat 10.1, while **javax.naming** and **javax.sql** remain Java SE packages. It only illustrates lookup and closing connections. A database check endpoint must be restricted to the admin/health-check network, never exposed publicly along with SQL errors or internal paths.

### 6.1. Why look up once in init()?

Servlet init() runs when the container initializes the Servlet instance. Looking up here catches missing names or wrong types early rather than waiting until the first request.

Not every application has to look up in init(). A framework can manage dependency injection and its own lifecycle; what matters is that each component only uses the DataSource after the Context has initialized properly and avoids unnecessary repeated lookups on the hot path.

A NameNotFoundException at startup is usually a naming configuration error, but it **does not** prove the database is unreachable. Conversely, a successful DataSource lookup does not guarantee getConnection will succeed.

### 6.2. Share the DataSource, never share a Connection

~~~text
One DataSource (container-managed pool)
  ├── Servlet request A -> getConnection() -> close()
  ├── Servlet request B -> getConnection() -> close()
  └── Background task   -> getConnection() -> close()
~~~

A pool-managed DataSource is normally designed for concurrent use by many requests. Each JDBC Connection, however, is a unit of work carrying transaction state, statements, timeouts, and SQL session state. Never store a Connection in a Servlet field to be shared across threads.

With a pooled DataSource, calling Connection.close() normally **returns the connection to the pool**, rather than closing the physical database socket immediately. Always use try-with-resources to avoid leaks:

~~~java
try (Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement stmt = connection.prepareStatement(
             "SELECT id, name FROM products WHERE id = ?")) {
    stmt.setLong(1, productId);
    try (java.sql.ResultSet rs = stmt.executeQuery()) {
        if (rs.next()) {
            // Map results appropriately.
        }
    }
}
~~~

Never call dataSource.close() arbitrarily inside a request: many DataSource implementations expose an administrative method that closes the entire pool, which can drop connections for other requests. Typically the container/resource factory manages the DataSource lifecycle.

### 6.3. Borrowing a connection has its own timeout

A pool that has hit maxTotal can make requests wait for a free connection up to maxWaitMillis, then throw an SQLException or equivalent exception. This threshold differs from:

- Tomcat HTTP Connector connectionTimeout.
- Database query timeout.
- TCP connect timeout to the database.
- The request's business deadline.

The design must coordinate the pool wait budget and the total operation deadline. Simply increasing maxTotal does not fix the root cause if code is leaking connections or the database is already overloaded.

### 6.4. Clean up transaction state before returning the connection

With manual JDBC, explicitly commit or rollback the transaction and close ResultSet/Statement and Connection in the proper order. When returning a connection to the pool, states like autoCommit, isolation, or readOnly must be handled consistently. Many pools provide state reset mechanisms, but do not treat that as a reason to skip transaction management in the application.

When using a framework transaction manager, let the framework own the connection within the transaction scope. Do not open another connection outside the transaction and assume it automatically joins the same transaction.

## 7. Dependency injection with @Resource

In some Servlet components created and managed by the container, Jakarta Annotations can be used to request resource injection:

~~~java
package com.example.inventory;

import jakarta.annotation.Resource;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import javax.sql.DataSource;

@WebServlet("/inventory")
public class InventoryServlet extends HttpServlet {
    @Resource(name = "jdbc/InventoryDB")
    private DataSource dataSource;

    // Use dataSource in request handlers, borrowing/closing a Connection each time.
}
~~~

The **Resource name** in the annotation must match the application's ENC and resource declarations. Depending on usage and framework integration, the lookup attribute may be used with the full JNDI name. When debugging injection, record the name requested by the application and the Tomcat binding name; do not assume a Java field name automatically matches the JDBC name if the annotation specifies a different name.

### 7.1. Conditions for injection to work

- The object must be of a type and lifecycle for which the container supports injection.
- Tomcat must have an active naming context and a matching Resource binding.
- The annotation API library in the right namespace must be present in the compile setup.
- The target field/method must be valid and have a type compatible with the bound object.
- No deployment or framework setting disables the required annotation processing mechanism.

A plain Java class instantiated via new InventoryRepository() is not automatically scanned and injected with @Resource by Tomcat. Likewise, Spring/CDI beans have lifecycles managed by their frameworks, so you must understand the framework's adapter/integration rather than assuming every @Resource annotation is processed directly by Tomcat.

### 7.2. JNDI and dependency injection are not the same

| JNDI lookup | @Resource injection |
|---|---|
| Code calls InitialContext.lookup when needed | Container/framework injects dependency into target |
| Can choose lookup timing and handle NamingException explicitly | Automates wiring within supported lifecycles |
| Can be done in self-managed classes when naming context exists | Depends on supported injection target and lifecycle |
| Logical name must still be valid | Logical name and type must still be valid |

Do not use annotation injection as a reason to omit resource configuration documentation. An annotation does not spin up a PostgreSQL server, create secure credentials, or guarantee connectivity.

## 8. Environment entries: simple configuration, not a DataSource

The ENC can also hold environment values such as Integer, Boolean, or String. For simple configurations, web.xml supports env-entry:

~~~xml
<env-entry>
    <env-entry-name>config/maxItems</env-entry-name>
    <env-entry-type>java.lang.Integer</env-entry-type>
    <env-entry-value>100</env-entry-value>
</env-entry>

<env-entry>
    <env-entry-name>config/featureEnabled</env-entry-name>
    <env-entry-type>java.lang.Boolean</env-entry-type>
    <env-entry-value>true</env-entry-value>
</env-entry>
~~~

Lookup:

~~~java
import javax.naming.InitialContext;

InitialContext ctx = new InitialContext();
Integer maxItems = (Integer)
        ctx.lookup("java:comp/env/config/maxItems");
Boolean enabled = (Boolean)
        ctx.lookup("java:comp/env/config/featureEnabled");
~~~

These values are typed objects, not merely named strings. If the configured type is java.lang.Integer but the value cannot be parsed as a valid number, binding or conversion errors may occur during initialization/lookup.

### 8.1. Environment in Context XML

Tomcat can declare Environment in Context:

~~~xml
<Context>
    <Environment
        name="config/maxItems"
        type="java.lang.Integer"
        value="100"
        override="false" />
</Context>
~~~

The override attribute affects whether a value from the application's deployment descriptor can replace Tomcat's value. When using web.xml env-entry alongside Context Environment, check the merge/override rules of your Tomcat version to know which value takes effect; do not guess from XML order.

For frequently changing feature flags, a dedicated configuration system may be required. JNDI Environment is typically created for the Context lifecycle, not as an automatic dynamic configuration/watch-update mechanism.

### 8.2. Do not use env-entry as a vault

An env-entry inside a WAR can be read by anyone with access to the artifact. A Context XML containing secrets also requires ACLs and rotation processes. Placing a password in env-entry does not encrypt it, rotate it, or protect it from logs/debugging.

If you need secrets for a DataSource or external API, use an approved secret manager or injection mechanism, restrict who can read the files/properties, and audit access. Only store non-sensitive environment entries in the WAR when appropriate.

## 9. GlobalNamingResources and ResourceLink

Tomcat can declare Server-level resources under GlobalNamingResources and then let a Context use them via ResourceLink.

### 9.1. What is a global resource?

Abbreviated structure example in server.xml:

~~~xml
<Server port="-1">
    <GlobalNamingResources>
        <Resource
            name="jdbc/GlobalInventoryDB"
            auth="Container"
            type="javax.sql.DataSource"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal.example:5432/inventory"
            username="INJECT_USER"
            password="INJECT_SECRET"
            maxTotal="30"
            maxWaitMillis="5000" />
    </GlobalNamingResources>

    <!-- Listener, Service, Engine, and Connector configured separately -->
</Server>
~~~

A Resource in GlobalNamingResources exists in the global naming scope of the Tomcat server and **is not automatically exposed to every web application via the ENC**. To use it in a webapp, you normally create a ResourceLink in the Context.

### 9.2. ResourceLink maps a global name to a local name

In the Context descriptor of the Inventory application:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/InventoryDB"
        global="jdbc/GlobalInventoryDB"
        type="javax.sql.DataSource" />
</Context>
~~~

The application still looks up:

~~~java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

Mapping path:

~~~text
Server GlobalNamingResources
    "jdbc/GlobalInventoryDB"
             |
             | ResourceLink global="jdbc/GlobalInventoryDB"
             v
Context /inventory ENC
    "java:comp/env/jdbc/InventoryDB"
             |
             v
Application lookup -> DataSource
~~~

Do not require a webapp to look up a global name directly from the Server naming context as if java:comp/env were a public registry. The ResourceLink model creates an explicit binding so the webapp uses a local name.

### 9.3. When should you use a global resource?

A global resource may be appropriate for:

- UserDatabase serving a Realm/Manager.
- A service or resource intentionally managed centrally.
- A DataSource deliberately shared across multiple Contexts in the same instance.

However, a global resource is not always optimal. If multiple Contexts share one DataSource pool, they can compete for maxTotal connections and impact each other under overload. Changing the global resource's URL/credentials can affect every application using a ResourceLink. In multi-tenant or independent-workload architectures, per-Context Resources are usually easier to isolate.

**Practical rule:** only share a global resource when the sharing scope, owner, capacity, security boundary, and lifecycle changes have been explicitly designed.

## 10. Other resource types and custom factories

The JNDI ENC is not limited to JDBC. A Tomcat Context can declare environment entries, DataSources, mail sessions, or Java objects created by a resource factory.

| Resource | Sample name | Object type | Prerequisites |
|---|---|---|---|
| JDBC DataSource | jdbc/InventoryDB | javax.sql.DataSource | JDBC driver, pool factory, reachable DB |
| Mail session | mail/Notifications | jakarta.mail.Session | Jakarta Mail API/implementation and compatible factory |
| Environment scalar | config/maxItems | java.lang.Integer | Value parseable as the target type |
| Custom JavaBean | bean/NotificationPolicy | Application class | Supported factory or bean property binding |
| Global ResourceLink | jdbc/InventoryDB | Global object's type | Matching global resource and ResourceLink |

Tomcat core does not provide all services of a full Jakarta EE platform by itself. A name like java:comp/UserTransaction **does not exist by default** with a complete JTA transaction manager when only Tomcat is installed. Likewise, a mail resource only works when the required libraries/implementations are installed and visible to the factory.

### 10.1. resource-ref and resource-env-ref differ

In the deployment descriptor:

- **resource-ref** describes a reference to a resource with a resource manager contract (DataSource is a common example), including res-ref-name, res-type, and res-auth.
- **resource-env-ref** describes a resource environment reference having a type and name used in the ENC.
- **env-entry** describes a simple environment value convertible to a Java type.

Example resource-env-ref:

~~~xml
<resource-env-ref>
    <resource-env-ref-name>bean/NotificationPolicy</resource-env-ref-name>
    <resource-env-ref-type>com.example.inventory.NotificationPolicy</resource-env-ref-type>
</resource-env-ref>
~~~

For such custom types, there must be a Resource or ResourceLink of the same name and an appropriate factory to supply the actual object. Writing resource-env-ref alone is not enough for Tomcat to know how to construct an arbitrary object.

### 10.2. JavaBean factory and type boundaries

Tomcat provides factory mechanisms to instantiate objects and inject configuration parameters according to supported types. For custom beans or factories:

- The factory must be on a classpath loadable by the naming implementation.
- The declared type must be compatible with the type the code looks up/casts to.
- Properties must parse to the correct Java types.
- Objects must have their lifecycle and cleanup managed as needed.
- Never build a factory capable of executing arbitrary code from user input.

Do not place an externally provided custom ObjectFactory into Tomcat/lib without reviewing its dependencies, permissions, and how the factory receives configuration. A factory invoked during binding/lookup is executable code running inside the JVM.

### 10.3. Limits of "sharing objects"

Two web applications have separate classloaders. If an object's implementation class only exists in WEB-INF/lib of application A, yet a global Resource returns that object to application B, B may fail to load or cast the type due to differing classloaders.

For shared resources, prefer standard interfaces like javax.sql.DataSource in Java SE or an API managed in a shared classloader with a clear versioning contract. Do not share application-specific objects directly via GlobalNamingResources merely to avoid designing an API protocol.

## 11. Naming context tied to classloader and lifecycle

Tomcat serves multiple web applications within the same JVM. Each application has its own WebappClassLoader, while container/shared components sit under the Common loader. The JNDI ENC is an environment bound to a Context, not a JVM-wide Java Map that any thread can look up identically.

~~~text
Tomcat JVM
├── Common classloader
│   ├── Naming implementation
│   ├── DataSource factory / pool
│   └── JDBC driver for container-created pools
├── Context /inventory
│   ├── WebappClassLoader A
│   └── ENC: java:comp/env/jdbc/InventoryDB -> Resource A
└── Context /portal
    ├── WebappClassLoader B
    └── ENC: java:comp/env/jdbc/InventoryDB -> Resource B
~~~

This diagram simplifies the classloader hierarchy; exact JAR sources and loading order also depend on the Tomcat version, Common loader configuration, and class names. Keep in mind: **two lookups of the same name in two Contexts do not necessarily return the same object**.

### 11.1. Thread Context ClassLoader (TCCL)

During request dispatch and webapp initialization, Tomcat sets the bindings/context needed so application code can find its naming environment. A thread created outside the container lifecycle or a task continuing to run after undeploy may lack the proper TCCL/binding.

Symptoms:

- Lookup works in a Servlet request but fails in a background thread.
- A scheduled task runs before Context startup completes.
- After redeploy, an old task retains the old WebappClassLoader and references a closed DataSource.
- NoInitialContextException or NamingException appears only on specific threads.

Do not work around this by setting a JVM-wide TCCL or caching a JNDI Context in a static variable in a shared classloader without understanding the boundaries. If background processing is needed, create an executor with a clear lifecycle, start it when the Context is ready, stop tasks on Context shutdown, and safely pass dependencies obtained at the right time.

### 11.2. JDBC driver placement

If **Tomcat creates the DataSource pool** via a container-side factory, the factory must be able to load the JDBC driver. In many official Tomcat/JDBC setups, place the driver JAR in:

~~~text
$CATALINA_BASE/lib/
~~~

or a suitably managed Common classpath location. A driver located solely in WEB-INF/lib may not be visible to a pool factory in the Common loader.

Conversely, if the application **creates its own pool** using a library inside the WAR, placing the JDBC driver dependency in WEB-INF/lib can be completely appropriate. Distinguish the two models rather than moving JARs randomly between directories.

### 11.3. ClassCastException is not a simple naming error

If lookup returns an object but casting it to DataSource throws ClassCastException, possible causes include:

- The Resource was declared with the wrong type or the factory returned the wrong class.
- The webapp bundles its own copy of an interface/library causing a class identity conflict.
- A global resource is used across Contexts with incompatible dependencies.
- The pool/factory library was placed in the wrong classloader.

Inspect the runtime type, defining classloader, and code source when needed. Do not catch ClassCastException and treat it as "Resource does not exist"; those are two distinct classes of failure.

### 11.4. JDBC drivers and memory leaks on redeploy

If an application registers a JDBC driver itself or spawns threads/pools, it must deregister/close them according to lifecycle. Objects held by parent classloaders or long-lived threads can prevent the old WebappClassLoader from being garbage-collected after redeploy.

Tomcat includes warnings/mitigations for some memory leaks on undeploy, yet the application remains responsible for stopping schedulers, executors, and timers, clearing ThreadLocals, and closing clients it created itself.

Do not shut down a shared JNDI pool inside Servlet.destroy just because a Servlet stops serving. If the pool belongs to the container, let the container/factory manage its lifecycle; if the application owns the pool, implement an appropriate strategy to close resources when the Context stops.

## 12. How application deployment affects JNDI

The same WAR can run under several deployment methods:

| Method | Where resources are configured | Risk of confusion |
|---|---|---|
| WAR with META-INF/context.xml | Metadata packaged by the application | Disabled/overridden depending on Host deployXML and other descriptors |
| External Context descriptor | CATALINA_BASE/conf/Engine/Host/app.xml | Editing the wrong descriptor in the WAR or wrong hostname |
| GlobalNamingResources + ResourceLink | server.xml and Context descriptor | Global resource exists but ResourceLink is missing |
| Container image | Mount/config/secret + Context | Wrong secret mount or config file path/version |
| Embedded Tomcat inside app | Registering JNDI resources via embedded runtime API/config | Default standalone Tomcat configuration files do not exist |

### 12.1. Standalone Tomcat and embedded Tomcat are not the same

In standalone Tomcat, startup scripts, server.xml, context.xml, and naming lifecycle are orchestrated by the container. A Spring Boot application using **embedded Tomcat** may not create similar naming resources by default, and a standalone Tomcat's conf/Catalina/localhost/inventory.xml file is not read automatically.

When migrating an application from a standalone WAR to an embedded JAR, configure the DataSource in the platform-supported manner or explicitly enable/configure JNDI for the embedded container. Do not assume javax.naming.InitialContext lookup works simply because both use the Tomcat engine.

### 12.2. useNaming=false

A Tomcat Context has the useNaming attribute controlling whether a JNDI ENC is provided to the webapp. In environments requiring JNDI, naming must stay enabled in Tomcat configuration.

~~~xml
<Context useNaming="true">
    <!-- Environment, Resource, ResourceLink -->
</Context>
~~~

If useNaming is disabled, java:comp/env lookups may not work. Do not set useNaming=false as a performance trick if the application still needs a DataSource, env-entry, or ResourceLink.

### 12.3. When is configuration loaded?

Resource definitions and the ENC are tied to Context startup/redeploy. When modifying Context XML or server.xml:

- Adding/modifying a Context resource may require redeploying or restarting the Context depending on Host configuration and change-watching behavior.
- Modifying GlobalNamingResources/server.xml usually requires restarting Tomcat for the new Server configuration to take effect.
- Changing an external secret file does not mean an already created DataSource is rebuilt with the new value.
- A pool with existing connections may continue using old credentials until reinitialized or until new connections are created, depending on the factory.

Therefore, rotation procedures must clearly identify the resource lifecycle, in-flight connections, and request impact. Simply editing a file and checking its timestamp is not enough to prove the runtime picked up the new configuration.

## 13. JNDI, JDBC pools, and TLS at the database layer

JNDI is responsible for providing the DataSource, but database connectivity remains a network channel with its own authentication and encryption.

~~~text
Browser -- HTTPS --> Tomcat Connector
                         |
                         | JNDI DataSource lookup
                         v
                     JDBC pool
                         |
                         | JDBC/TLS (if configured)
                         v
                      Database
~~~

HTTPS from browser to Tomcat **does not automatically encrypt** JDBC connections from Tomcat to PostgreSQL/MySQL. If sensitive data or policy requires it, the JDBC driver and database server must be configured with TLS, CA/hostname verification, and proper credentials.

### 13.1. Controlling database credentials

- Provision dedicated accounts per application or workload; do not use superuser when only limited CRUD is needed.
- Scope schema/table/operation privileges appropriately to avoid unnecessary read access across the entire database.
- Store secrets via an approved mechanism with access control and rotation.
- Restrict network connectivity to the database by workload.
- Do not log full JDBC URLs if they contain username/password or tokens.
- Ensure staging cannot accidentally connect to the production database.

### 13.2. Distinguishing connection acquire, connection open, and query timeouts

| Timeout | When | Example owner |
|---|---|---|
| Pool acquisition | Waiting for an available connection in the pool | DBCP2 maxWaitMillis |
| TCP connect | Driver opens network connection to DB | JDBC driver properties |
| Login/handshake | Driver authenticates, possibly negotiating TLS | Driver/database |
| Query execution | Statement/query runs too long | Statement.setQueryTimeout or framework |
| Total business op | HTTP request exceeds deadline | Application/framework |

If the pool wait expires, an error may occur before the driver connects to the DB. If query timeout is left unset, a request can hang even when maxWaitMillis is only 5 seconds because a connection was already granted successfully.

### 13.3. Tuning validation

testOnBorrow=true combined with validationQuery can check a connection before handing it to a request, reducing errors from stale connections, though adding overhead if the query runs on every borrow. DBCP2 also offers settings for intervals between validations or eviction runs.

A real system should measure p95/p99 connection acquisition, broken connection rate, idle/active counts, and database CPU to choose a policy. Do not enable multiple redundant validations per request without measuring the impact.

## 14. Security boundaries when using JNDI

JNDI keeps physical configuration out of code, but it **is not an authorization mechanism or a secret manager**. A bound resource does not mean every Internet request is allowed to use it. All data access permissions must still be enforced at the application and database layers.

### 14.1. Never look up JNDI names from user input

Do not design endpoints such as:

~~~java
// UNSAFE APPROACH: do not use in real applications.
String name = request.getParameter("resourceName");
Object value = new InitialContext().lookup(name);
~~~

Untrusted input can cause the application to look up an unintended name or trigger unauthorized naming provider mechanisms. Some historical Java/JNDI environments had vulnerabilities involving fetching objects from unexpected naming services. Do not rely on newer JVM restrictions as an excuse to allow arbitrary JNDI names from HTTP input.

Instead, code should look up **constant names owned by the application**, or choose from a small predefined, tested whitelist with explicit resource access controls. Never concatenate URLs, hosts, or user input into InitialContext names.

### 14.2. Protecting write access to Context/Server configs

A user able to modify Context XML can change DataSource URLs, credentials, ResourceLinks, or custom factories. This privilege directly affects executable code and application resources. Recommended practices:

- Only allow authorized pipelines/operators to write naming configurations.
- Give the Tomcat service account read-only access when the deployment model allows.
- Never place configs/JNDI secrets inside the web root where DefaultServlet could serve them.
- Require diffs, reviews, and audits before promoting Resource changes across environments.
- Never drop custom factory JARs from untrusted sources into Common lib.

### 14.3. Do not expose Resource objects over HTTP

A JNDI lookup typically returns an object holding capabilities such as opening database connections or sending email. Never serialize a DataSource/JNDI Context object back to an API client; never log the entire object while debugging, as toString or configuration fields may reveal URLs and internal details.

When a lookup fails, return a generic HTTP message and correlation ID; detailed JNDI names/configs/paths belong only in controlled internal logs. Even internal logs should never record passwords, keys, or sensitive data.

### 14.4. ResourceLink does not replace permission partitioning

If two webapps are bound to the same global DataSource using a broad-privilege DB account, they can access the same data region unless business logic enforces further separation. ResourceLink is strictly a name mapping and does not create tenant isolation on its own.

For applications with different trust levels, consider separate pools and database accounts. Do not use a single high-privilege global pool simply for convenience across all Contexts.

### 14.5. Safe Java SE/Jakarta namespaces and packages

Tomcat 10.1 runs Jakarta Servlet, yet the JNDI API remains javax.naming and JDBC DataSource remains javax.sql. Do not introduce "jakarta.naming" or "jakarta.sql" into code under the assumption that every namespace changed when migrating from Tomcat 9.

For the @Resource annotation in Jakarta application code, use jakarta.annotation.Resource matching your dependencies; older Java EE versions used javax.annotation.Resource. Check both libraries and deployment descriptors rather than running uncontrolled find/replace on package names.

## 15. Layered troubleshooting when JNDI fails

Common failure categories:

| Symptom | Layer to check | Possible causes |
|---|---|---|
| NameNotFoundException | ENC naming | Wrong lookup name, missing Resource/ResourceLink, wrong Context |
| NoInitialContextException | Naming initialization | No naming environment, broken embedded setup, code running outside Context |
| NamingException creating Resource | Factory/config | Factory failed to load, wrong type/properties, missing dependency |
| ClassCastException after lookup | Runtime type/classloader | Resource returns wrong type or classloader identity conflict |
| lookup succeeds, getConnection fails | Pool/driver/network/DB | Wrong driver, wrong credentials, unreachable DB, pool timeout |
| Cannot load JDBC driver class | Classloader | Driver JAR not visible to container factory |
| Connection pool exhausted | Pool or application | Connection leak, slow queries, low maxTotal, database bottleneck |
| Fails only after redeploy | Lifecycle/classloader | Old threads, closed pool/driver, lingering resource references |
| Fails only on second node | Deployment config | Context XML/secret/driver missing on that node |
| Works locally, fails in container | Filesystem/secret/network | Wrong mount, different CATALINA_BASE, DNS or network policy |
| resource-ref present but lookup fails | Resource binding | web.xml declares contract but Context has not bound an object |
| Global resource exists, app misses it | ResourceLink | Missing ResourceLink or mismatched global name/type |

### 15.1. Start from the root exception

Example:

~~~text
javax.naming.NameNotFoundException:
    Name [jdbc/InventoryDB] is not bound in this Context.
    Unable to find [jdbc].
~~~

Ask:

1. Does the code look up java:comp/env/jdbc/InventoryDB or another name?
2. Is a Resource named jdbc/InventoryDB declared for the **right Context**?
3. Where is the active descriptor located: embedded in the WAR or external under CATALINA_BASE?
4. Is there a ResourceLink pointing to the matching global name?
5. Do Tomcat logs report errors creating naming resources during startup?

Do not treat NameNotFoundException by increasing the JDBC pool size; the database has not even been contacted at this stage.

### 15.2. Lookup works, but DB access fails

Example:

~~~text
javax.sql.DataSource  <-- lookup succeeded
       |
       v
getConnection()
       |
       +--> org.postgresql.util.PSQLException:
            FATAL: password authentication failed
~~~

This is a database authentication failure, not a JNDI naming issue. Focus on secrets, DB user, password rotation, JDBC URL, and network/TLS policy. Never print real passwords into logs or command lines.

### 15.3. Pool timeout

If getConnection fails because no free connection is available within maxWaitMillis:

- Inspect active, idle, waiters, and timeout counts on the pool.
- Check for long transactions/queries, missing try-with-resources, and connection leaks.
- Check whether the database has hit max_connections or is overloaded.
- Check whether request concurrency and the Tomcat thread pool exceed DB capacity.
- Check whether retries are amplifying load after errors.

Increasing maxTotal may be part of a capacity plan, but if the cause is a connection leak, it only delays pool exhaustion.

### 15.4. Fails only in background threads

If Servlet lookup succeeds yet a scheduler fails with NamingException, inspect when the scheduler starts, its TCCL, and the Context lifecycle. A durable approach is to pass the already-resolved DataSource from a container-managed component into the task, control task lifecycle, and avoid retaining the WebappClassLoader after redeploy.

Do not try to copy all global naming configuration across the JVM or override context factories on arbitrary threads to bypass the error, as that easily breaks Context isolation.

### 15.5. Driver JAR in the wrong scope

Example:

~~~text
Tomcat Common lib:
    tomcat-dbcp.jar
    (missing PostgreSQL driver)

Inventory WAR:
    WEB-INF/lib/postgresql-driver.jar

Tomcat-created Resource:
    driverClassName="org.postgresql.Driver"
~~~

When the factory is loaded from the container, the driver may not be visible to the required loader. The usual fix is installing the appropriate driver JAR on the Common classpath of the right instance followed by a controlled restart. Only place the driver in the WAR if the pool is initialized by the application's own classloader.

### 15.6. Wrong Context in a multi-WAR environment

Suppose:

~~~text
Context /inventory
  ENC jdbc/InventoryDB -> inventory-staging

Context /portal
  ENC jdbc/InventoryDB -> portal-staging
~~~

An operator edits the Resource for /portal and then tests /inventory, seeing no change. Always confirm the Host, Context path, descriptor file, CATALINA_BASE, and WAR checksum on the exact target node.

## 16. Step-by-step production diagnostic workflow

Diagnostics should proceed from least invasive to most invasive:

~~~mermaid
flowchart TD
    A[App reports JNDI usage error] --> B[Identify Context and root error]
    B --> C{Did lookup succeed?}
    C -->|No| D[Check ENC name and Resource binding]
    D --> E[Context descriptor / ResourceLink / naming enabled]
    C -->|Yes| F{Is object the right type?}
    F -->|No| G[Factory, classloader, package, and type]
    F -->|Yes| H{Did getConnection succeed?}
    H -->|No| I[Driver, pool, credentials, DB network/TLS]
    H -->|Yes| J[Query, transaction, and business logic]
    E --> K[Minimal change and retest]
    G --> K
    I --> K
    J --> K
~~~

### Step 1: Isolate scope

Record the Context path, Host, instance/pod, error start time, WAR version, and Tomcat/JDK version. Is a single node, single WAR, or every app failing after a common lib/secret update?

### Step 2: Read the full logs

Read the exception chain in Catalina/localhost/application logs according to the actual configuration and find the first root error, not just "one or more listeners failed to start". A framework-level RuntimeException often wraps a deeper NameNotFoundException or SQLException.

### Step 3: Verify the right name and right config file

Compare the lookup name in code, resource-ref, and Resource/ResourceLink. Verify which descriptor Tomcat actually uses rather than editing a context.xml in source that the runtime does not read.

### Step 4: Classify the failure

- **Naming:** NameNotFound/NoInitialContext → name, scope, lifecycle.
- **Type/classloader:** ClassCast/ClassNotFound → factory, JAR/loader.
- **Pool:** timeout/validation → sizing, leak, connection state.
- **Backend:** authentication/network/TLS/query → DB, driver, and secret.

### Step 5: Fix the exact layer

Do not change multiple things at once. If only the ResourceLink is wrong, fix the binding. If the driver is missing, place it on the right classpath. If DB credentials expired, rotate via the secret management process. If the pool is exhausted, hunt for leaks/slow queries before raising its size.

### Step 6: Readiness and rollback

After redeploy/restart, verify actual application readiness, lookup, acquiring a connection, running a lightweight query, and representative business paths. If changing a global resource, verify **every Context linked to that resource**. When rolling back, never reintroduce revoked or compromised secrets/credentials.

### Step 7: Preserve evidence

Save the artifact version, config diff (with secrets masked), request IDs, pool metrics, and test results. This helps distinguish recurring JNDI misconfigurations from completely separate database/network failures.

## 17. Lab exercise: configure, deploy, and verify JNDI

This exercise is meant for an editable **local/staging environment** and requires no changes to production databases. It assumes a standalone Tomcat 10.1, compatible JDK, test PostgreSQL, and instance administration access.

### 17.1. Prerequisites

- Inventory WAR with DatabaseCheckServlet and resource-ref in WEB-INF/web.xml.
- PostgreSQL JDBC driver version compatible with the JDK.
- A dedicated test database, least-privilege account, and dummy data.
- A Tomcat instance with a clearly defined CATALINA_BASE.
- Ability to supply secrets without putting credentials in source or public logs.
- Ability to redeploy/restart and roll back if misconfigured.

Never use production database credentials or real user data in the lab.

### 17.2. Step 1 — declare the contract in the WAR

In WEB-INF/web.xml:

~~~xml
<resource-ref>
    <res-ref-name>jdbc/InventoryDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

After building, inspect the released WAR artifact rather than just source files:

~~~bash
jar tf inventory.war
~~~

Confirm WEB-INF/web.xml is actually inside the WAR and the Servlet/classes are packaged properly. If using annotation mapping instead of web.xml servlet mappings, verify framework and deployment metadata take effect.

### 17.3. Step 2 — configure the DataSource in Context

Example external descriptor for an app at path /inventory:

~~~xml
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db-staging.internal.example:5432/inventory"
        username="SECRET_INJECTED_USER"
        password="SECRET_INJECTED_PASSWORD"
        maxTotal="15"
        maxIdle="5"
        maxWaitMillis="3000" />
</Context>
~~~

SECRET_INJECTED_USER and SECRET_INJECTED_PASSWORD are **placeholders**; do not use them as real credentials. Production configuration requires a tested secret provider/property substitution mechanism; do not place literal passwords in a repository. Use the staging config solely to verify the mechanics.

### 17.4. Step 3 — install the JDBC driver in the right classloader

If Tomcat creates the DataSource pool with the container factory, provision the driver JAR in the Common loader per the instance's documentation and operational policy:

~~~text
$CATALINA_BASE/lib/postgresql-<version>.jar
~~~

The `<version>` marker only indicates the actual filename, not literal command text to type. Ensure a supported JDBC driver version and avoid placing two conflicting versions on the same Common classpath. If a new driver was just added to Common lib, expect a restart so the shared classloader picks it up.

### 17.5. Step 4 — deploy and inspect logs

Start/redeploy the right Context according to the instance's procedure. Observe:

- Are there any Context XML or web.xml parse errors?
- Are there any Resource factory/DataSource initialization errors?
- Does driverClassName load cleanly?
- Does Servlet init() look up the DataSource?
- Does application startup/readiness succeed?

Tomcat can stay running even if a Context fails to start. Do not treat the Connector answering on port 8080 as proof that the Inventory Resource works.

### 17.6. Step 5 — call the test endpoint

Only from an authorized test network:

~~~bash
curl -i http://127.0.0.1:8080/inventory/internal/db-check
~~~

If the database connection is valid and the sample code works, the endpoint may return 200 with body database reachable. If the JDBC pool fails, the example returns 503. Exact status codes depend on security constraints/filters and implementation. Never expose this endpoint on the Internet or allow it to emit network credentials or SQL exception details.

### 17.7. Step 6 — test controlled failure cases

Run on staging, one case at a time:

1. Temporarily change the lookup name to a non-existent name to observe NameNotFoundException in Servlet init.
2. Restore the lookup name, then remove the Resource binding from the Context and redeploy.
3. Configure an invalid staging JDBC URL to observe that lookup can succeed while getConnection fails.
4. Use invalid **test** credentials and verify client responses do not leak passwords.
5. Set a low maxTotal and run a bounded load test to observe pool waits and timeouts.
6. Restore the valid configuration and verify the Servlet and readiness recover.

Never try to exhaust connections on a shared database or change production passwords to simulate errors. Every test must bound request counts, duration, and have a rollback plan.

### 17.8. Step 7 — test after redeploy

Redeploy the WAR without changing the JNDI name and verify:

- The new Context looks up the resource.
- Post-redeploy requests do not use Connections from the closed pool.
- No background thread from the old version retains objects/resources.
- Active/idle connections return to normal levels once load stops.
- Real business endpoints work, not just the health endpoint.

## 18. Case study: one WAR, three environments

A development team uses the same Inventory artifact:

~~~text
inventory-2.4.0.war
    |
    +--> Dev Tomcat     java:comp/env/jdbc/InventoryDB -> Dev DB
    |
    +--> Staging Tomcat java:comp/env/jdbc/InventoryDB -> Staging DB
    |
    +--> Prod Tomcat    java:comp/env/jdbc/InventoryDB -> Prod DB
~~~

Each instance has its own Context Resource binding, while code never changes the lookup string. During deployment, the pipeline uses the same artifact checksum and supplies environment-specific configs/secrets.

### 18.1. Separation of responsibilities

| Aspect | Application team | Operations/Platform team |
|---|---|---|
| Logical name jdbc/InventoryDB | Defines and maintains contract | Ensures binding exists |
| DataSource type javax.sql.DataSource | Uses standard API and handles SQL properly | Selects compatible factory/pool |
| JDBC driver version | Declares compatibility expectations | Installs right version in needed classloader scope |
| JDBC URL | Never hardcodes in source | Provides per environment and secures network |
| Database credentials | Never logs/commits | Secret provider, rotation, audit |
| Pool maxTotal/maxWaitMillis | Supplies latency/concurrency requirements | Plans capacity across nodes/DB |
| Readiness and errors | Writes proper probes/monitoring | Observes, alerts, and rolls back |

### 18.2. Hypothetical incident: staging OK, production fails after release

Symptom:

~~~text
Staging:
  java:comp/env/jdbc/InventoryDB -> DataSource -> getConnection OK

Production:
  java:comp/env/jdbc/InventoryDB -> DataSource -> getConnection fails
~~~

In this case, the lookup code and binding already work in production if the lookup truly returns a DataSource. No need to edit web.xml first. Check production credentials, DB firewall/routes, TLS trust, driver, and pool metrics.

Another variant:

~~~text
Production:
  InitialContext.lookup("java:comp/env/jdbc/InventoryDB")
     -> NameNotFoundException
~~~

This is a completely different signal: the Context Resource is not bound or the name/path is wrong. Focus on descriptors and naming lifecycle rather than jumping straight to DB logs.

### 18.3. Global pool and cross-application impact

Suppose two WARs both use a ResourceLink to jdbc/GlobalInventoryDB with maxTotal=30. When application A develops a connection leak holding 30 connections, application B can fail to obtain a connection even though its code is bug-free.

Solutions must look at the **shared pool** level:

- Define an owner and quota per consumer.
- Inspect active/waiters by pool and route.
- Detect and leak-test application A.
- Consider splitting pools, accounts, or DB resources based on isolation requirements.
- Do not merely raise global maxTotal, overloading the database further.

## 19. Common misconceptions

**"JNDI is a secure place to store passwords."** No. Naming binds a name to a resource. Passwords may still sit in XML, system properties, or secret mounts and must be protected separately.

**"Having resource-ref in web.xml means the database is configured."** No. That is primarily a dependency contract; you still need the actual binding and appropriate factory/DataSource.

**"java:comp/env is a hostname or remote lookup URL."** No. It is a Java component naming namespace within the container; external JNDI providers are a separate mechanism.

**"A successful DataSource lookup means the database is alive."** No. Pools may initialize connections lazily; getConnection/queries are what test network paths and credentials.

**"Every WAR sees a global resource automatically."** Not automatically. A corresponding ResourceLink must be declared to expose a global resource into a Context's ENC.

**"Putting the PostgreSQL driver in WEB-INF/lib is always enough."** Not if a Tomcat container factory requires the driver from the Common loader.

**"The JNDI name changes with port 8080 or context path."** No. Port/HTTP context path and ENC are two independent configuration axes, even when sharing a Context lifecycle.

**"Every request should call new InitialContext to create a new DataSource."** Lookup does not mean creating a new pool each time. In most apps, keeping a reference to the managed DataSource and borrowing a Connection per request is more appropriate.

**"Close the DataSource when a Servlet request finishes."** Wrong for a container-owned pooled DataSource. Close the borrowed Connection; let the container manage the pool.

**"Same JNDI name in two apps guarantees the same object."** No. Each Context has its own ENC; they are only shared if intentionally bound to the same global resource.

**"Tomcat has all Jakarta EE services because it has java:comp/env."** No. Tomcat is a Servlet/JSP container and does not automatically include a full EJB/JTA/JMS runtime.

**"Enabling naming on embedded Tomcat automatically reads standalone Tomcat Contexts."** No. Resources must be registered in the corresponding runtime/configuration.

**"Just editing XML makes the running DataSource use the new secret."** Not by default. Existing resources and active connection pools have their own lifecycles; a clear reload/restart/rotation strategy is required.

**"Any JNDI name from a query parameter can be passed to InitialContext.lookup."** No. JNDI names/providers must stay within an application-controlled list; never turn lookup into an arbitrary client-driven capability.

## 20. Production checklist for JNDI and java:comp/env

### 20.1. Contract design

- [ ] Logical names in code, web.xml, and Resource/ResourceLink match exactly.
- [ ] JNDI names, HTTP Context paths, DNS names, and JDBC URLs are clearly distinguished.
- [ ] Context scope, sharing needs, and resource owner are defined.
- [ ] Appropriate choice of resource-ref, resource-env-ref, or env-entry for type/usage.
- [ ] No reliance on full Jakarta EE features that Tomcat does not provide out of the box.
- [ ] No lookups of arbitrary JNDI names supplied by external users.

### 20.2. Container configuration

- [ ] Exact Tomcat version, CATALINA_BASE, Host, Context path, and active descriptor are known.
- [ ] Resource type and factory are compatible with the code.
- [ ] useNaming is not disabled in Contexts requiring JNDI.
- [ ] When using GlobalNamingResources, ResourceLinks are complete and sharing scope is clear.
- [ ] JDBC driver sits in a classloader usable by the pool factory.
- [ ] No conflicting duplicate JDBC driver/library versions exist.
- [ ] All cluster nodes have environment-appropriate resource/secret configurations.
- [ ] Reload/restart plans exist for Context or GlobalNamingResources changes.

### 20.3. Security and capacity

- [ ] Database user has least-privilege permissions for its workload.
- [ ] Secret configurations are neither committed nor logged and have rotation.
- [ ] Database network access is restricted; JDBC TLS/CA/hostname verification meets policy.
- [ ] Sum of maxTotal across nodes stays within the unintended-exhaustion-free DB budget.
- [ ] maxWaitMillis, query timeout, connect timeout, and request deadlines are coordinated.
- [ ] Connections are closed with try-with-resources; transactions are committed/rolled back properly.
- [ ] Pool metrics cover active/idle/waiting/timeout/leak signals.
- [ ] Custom ObjectFactories/resources undergo security and classloader review.
- [ ] High-privilege resources are not shared across untrusted tenants/applications.

### 20.4. Testing and operations

- [ ] Lookup, type cast, and getConnection are tested independently.
- [ ] Business smoke tests and readiness checks exist beyond pinging the Connector.
- [ ] NameNotFound, DB unreachable, bad credentials, and pool exhaustion are tested in staging.
- [ ] Redeploy/undeploy and background task cleanup are verified.
- [ ] Exception chains and correlation IDs are logged without leaking secrets.
- [ ] Runbooks exist for driver/classloader, ResourceLink, and missing Context descriptor issues.
- [ ] Rollout/canary/rollback procedures verify all apps sharing a global pool.

## 21. Official references

- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): JNDI environment, Context Resource, Environment, ResourceLink, and factories.
- [Apache Tomcat 10.1 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): DataSource, JDBC driver scope, pooling, and resource lifecycle issues.
- [Apache Tomcat 10.1 — The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context, useNaming, Resource metadata, and descriptors.
- [Apache Tomcat 10.1 — The Server Component](https://tomcat.apache.org/tomcat-10.1-doc/config/server.html): GlobalNamingResources and Server lifecycle.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common/Webapp classloader hierarchy and JDBC driver loading limits.
- [Apache Tomcat 10.1 — The Resources Component](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): web application resources and their relationship to classloaders.
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): UserDatabaseResource/Realm examples when using global resources.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): resource references, component lifecycle, and deployment descriptors.
- [Java SE — JNDI API Overview](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/index.html): Java SE InitialContext, Context, and naming service model.
- [Java SE — javax.naming.InitialContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html): lookup API and naming context initialization mechanism.
- [Java SE — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html): DataSource interface and JDBC connections.

The examples are based on Apache Tomcat 10.1 and Jakarta Servlet 6.0. When running Tomcat 9/11, embedded Tomcat, or a different pool factory, consult the exact version documentation for annotation namespaces, deployment descriptors, naming resources, and JDBC pool properties. Placeholders like INJECT_SECRET are not safe configurations to run directly in production.

**Conclusion:** In Tomcat, **java:comp/env** is the web application's naming environment. Application code looks up a **logical name**, Tomcat provides the Resource/Environment or ResourceLink per Context, and the factory and backend determine how the actual object operates. To use JNDI reliably, keep names and types consistent, place drivers in the right classloader, manage Connections and pools according to lifecycle, separate naming errors from JDBC/database errors, protect secrets, and verify startup, requests, and redeployments on the right instance.
