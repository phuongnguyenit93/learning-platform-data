# JNDI Lookup Failures and Misconfigured Scope

## 1. Objectives and context

When running Java web applications on Apache Tomcat, many components need container-managed resources: a JDBC DataSource, environment settings, a Jakarta Mail Session, custom JavaBeans, or global resources. Applications typically perform a JNDI lookup to retrieve them. However, errors such as **NameNotFoundException**, **NoInitialContextException**, **Cannot create resource instance**, **ClassNotFoundException**, and **ClassCastException** can appear even when the resource name seems to be declared in an XML file.

Often the root cause is not JDBC or the network itself, but **the wrong namespace, wrong Context scope, declaring in the wrong config file, a missing/wrong ResourceLink**, or a custom factory/driver invisible to Tomcat's classloader. This lesson provides a layered diagnostic approach instead of guessing edits across server.xml and web.xml.

After this lesson, readers will be able to:

- Explain Tomcat JNDI and the standard java:comp/env namespace.
- Distinguish web application Context scope, default Context, and GlobalNamingResources.
- Write matching Resource, Environment, ResourceLink, and resource-ref configurations.
- Know when GlobalNamingResources requires a ResourceLink for a WAR to look it up.
- Identify which config actually loads when META-INF/context.xml, conf/context.xml, and conf/Catalina/localhost/<app>.xml coexist.
- Separate **name not found** errors from **object instantiation**, **type casting**, **connection acquisition**, and **query** errors.
- Understand classloader, JDBC driver, and Thread Context ClassLoader (TCCL) effects.
- Write clean lookup code, verify types, close Connections properly, and log safely.
- Diagnose failures after redeploys, multi-Context deployments, multiple Tomcat nodes, and global resource edits.
- Build a testing runbook, monitoring plan, and production checklist.

Examples use Tomcat 10.1, Jakarta Servlet 6.0, and Java 17 or 21, with a hypothetical **orders.war** application at context path **/orders**. In Java, JNDI remains in javax.naming and JDBC DataSource remains in javax.sql; this **does not conflict** with Tomcat 10.1 using jakarta.servlet. Hostnames, accounts, and resource names here are illustrative only; never copy passwords into source control.

## 2. What is JNDI and how does Tomcat expose resources?

JNDI (Java Naming and Directory Interface) is Java's object naming and lookup API. Tomcat provides an InitialContext following the Jakarta EE naming model for each web application.

~~~mermaid
flowchart TB
    subgraph JVM["Single Tomcat process"]
        G["GlobalNamingResources in Server"]
        subgraph A["Context /orders"]
            NA["java:comp/env of orders.war"]
            RA["Resource jdbc/OrdersDB"]
            EA["Environment feature/Mode"]
            NA --> RA
            NA --> EA
        end
        subgraph B["Context /reports"]
            NB["java:comp/env of reports.war"]
            RB["ResourceLink jdbc/ReportingDB"]
            NB --> RB
        end
        G -->|"Only via matching ResourceLink"| RB
    end
    CA["Servlet in /orders"] -->|"lookup java:comp/env/..."| NA
    CB["Servlet in /reports"] -->|"lookup java:comp/env/..."| NB
~~~

**Key point:** the name in an application's namespace is a *logical name* known to the app. Tomcat maps that logical name to an object or resource factory configured in the proper scope.

### 2.1. Components to distinguish

| Component | Where it lives | Role |
|---|---|---|
| javax.naming.InitialContext | JDK API | Starting point for JNDI lookups |
| java:comp/env | Container-provided component/webapp namespace | Holds entries/resources configured for the app to see |
| Tomcat Context | Per WAR or webapp | Configures app-specific Resource/Environment/ResourceLink |
| GlobalNamingResources | Under Server in conf/server.xml | Creates global namespace for the **Tomcat instance** |
| Resource | Inside Context or GlobalNamingResources | Defines resource name, type, factory/properties |
| ResourceLink | Inside Context | Exposes a local name pointing to a global name |
| resource-ref | WEB-INF/web.xml | Declares resource reference and type/auth for the webapp |
| ObjectFactory | Tomcat or custom library class | Builds the real object from resource config |
| JDBC Connection Pool | Created/managed by DataSource factory | Supplies Connections to app code |

Tomcat is not a full Jakarta EE application server. JNDI resource factories are supported by Tomcat per documentation; never assume every resource or injection mechanism from a full Jakarta EE server works identically.

### 2.2. JNDI lookup is not an LDAP connection

JNDI is a general API. JNDIRealm uses JNDI to query LDAP for authentication, whereas looking up **java:comp/env/jdbc/OrdersDB** retrieves a DataSource resource published by Tomcat. Both mention JNDI yet belong to distinct workflows.

To connect directly to LDAP using a JNDI provider, an application must configure an LDAP InitialContext/provider explicitly. Never place an ldap:// URL under java:comp/env expecting Tomcat to open an LDAP connection automatically.

## 3. Namespace rules and lookup syntax

Tomcat places entries accessible to a webapp inside the namespace:

~~~text
java:comp/env
~~~

Full name for the application's DataSource:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Meanwhile, the Resource name in XML is a **relative name**:

~~~xml
<Resource name="jdbc/OrdersDB" ... />
~~~

Never prepend java:comp/env to Resource.name when declaring it in Context. Tomcat automatically places the Resource underneath the app's namespace.

### 3.1. Two equivalent ways to look up

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.sql.DataSource;

public class NamingExample {
    public DataSource findDataSource() throws Exception {
        // Method 1: full name from InitialContext
        DataSource byFullName = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");

        // Method 2: look up env context first, then use relative name
        Context env = (Context) new InitialContext()
                .lookup("java:comp/env");
        DataSource byRelativeName =
                (DataSource) env.lookup("jdbc/OrdersDB");

        // Both lookups point to the same logical resource in this Context.
        return byFullName;
    }
}
~~~

This illustrates code running inside a Tomcat-managed component, not a standalone Java main. Never use a JNDI context as a global singleton outliving the webapp lifecycle.

### 3.2. Commonly mistyped name strings

| Lookup string used | Assessment |
|---|---|
| java:comp/env/jdbc/OrdersDB | Valid: full name of local resource |
| jdbc/OrdersDB | Valid **only if** looking up on the already-fetched env Context |
| java:/comp/env/jdbc/OrdersDB | Invalid namespace due to extra slash |
| java:comp/jdbc/OrdersDB | Invalid: missing env |
| jdbc/ordersdb | Invalid if resource was declared as jdbc/OrdersDB |
| jdbc/SharedOrdersDB | Global name is not automatically visible when only declared in GlobalNamingResources without ResourceLink |
| java:comp/env/jdbc/ReportingDB | Valid only inside a Context having Resource/ResourceLink named jdbc/ReportingDB |

JNDI names and subcontexts must **match exactly**. Never rely on case-insensitivity from a filesystem; JNDI names are not filesystem paths.

### 3.3. Distinguish logical names from physical names

~~~text
JNDI name: jdbc/OrdersDB
JDBC URL: jdbc:postgresql://db.example.internal:5432/orders
HTTP Context name: /orders
Global ResourceLink target: jdbc/SharedOrdersDB
~~~

None of these four strings are interchangeable. Specifically, the endpoint URI /orders belongs to HTTP routing, whereas jdbc/OrdersDB is a logical path inside the webapp's naming context.

## 4. Standard example: a Resource belonging solely to one webapp

Suppose Tomcat deploys orders.war and the app needs its own JDBC connection pool. Place a Context descriptor:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Illustrative contents:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
              maxTotal="20"
              maxIdle="10"
              maxWaitMillis="5000" />
</Context>
~~~

In this example, Tomcat's default DataSource factory uses DBCP 2; pool attributes apply to that factory. If switching to Tomcat JDBC Pool or another factory, check attribute names for that implementation. REPLACE_WITH_SECRET_AT_DEPLOYMENT is a placeholder and cannot be used literally. Runtime credential delivery must follow your organization's secret management and file permission policies.

### 4.1. WEB-INF/web.xml describes application requirements

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
            https://jakarta.ee/xml/ns/jakartaee
            https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <resource-ref>
        <description>Orders application DataSource</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
~~~

When the Resource is already defined in Tomcat Context, a `resource-ref` in `web.xml` **is not a Tomcat-specific prerequisite for the Resource to exist**, yet it is recommended to document WAR dependencies and aid portability/tooling.

Never add only `resource-ref` assuming Tomcat already knows the URL, username, pool size, and driver. Without the actual factory/Resource setup when the container cannot infer it, lookup or instantiation will fail.

### 4.2. Java Servlet using DataSource properly

~~~java
package com.example.orders;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/health/db")
public class DatabaseCheckServlet extends HttpServlet {
    private DataSource ds;

    @Override
    public void init() throws jakarta.servlet.ServletException {
        try {
            Object found = new InitialContext()
                    .lookup("java:comp/env/jdbc/OrdersDB");
            if (!(found instanceof DataSource)) {
                throw new jakarta.servlet.ServletException(
                        "JNDI resource type does not implement DataSource");
            }
            ds = (DataSource) found;
        } catch (NamingException e) {
            throw new jakarta.servlet.ServletException(
                    "Cannot resolve configured OrdersDB resource", e);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Illustrative endpoint for protected staging/internal checks only.
        // Never expose DB/network details publicly on the Internet.
        try (Connection conn = ds.getConnection()) {
            boolean valid = conn.isValid(2);
            response.setStatus(valid ? 200 : 503);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println(valid ? "ready" : "unavailable");
        } catch (SQLException e) {
            response.sendError(503);
        }
    }
}
~~~

This example separates two stages: **lookup in init()** and **getConnection per request**. If the resource name is missing, the Servlet may fail initialization; if the resource exists yet the database is down, lookup can succeed while getConnection throws SQLException. The connectivity endpoint is an example for staging; production must secure it with authentication/network ACLs and limit database load.

### 4.3. Never close the DataSource per request

DataSource represents the Context's shared connection pool. The app borrows a Connection, runs queries, and always closes the Connection via try-with-resources to return it to the pool. Never call close() on a pooled DataSource per request or keep a static Connection shared across all requests.

With Tomcat's default pool, the container can call closeMethod when the Context stops. With custom factories, check lifecycle docs so redeploys do not leak resources.

## 5. GlobalNamingResources: global resources do not automatically belong to every WAR

When a resource needs to be shared across multiple Contexts inside **the same Tomcat instance**, it can be declared in:

~~~text
$CATALINA_BASE/conf/server.xml
  <Server>
    <GlobalNamingResources>...</GlobalNamingResources>
  </Server>
~~~

Example global resource definition:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_shared"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
              maxTotal="40" />
</GlobalNamingResources>
~~~

**Declaring it globally alone is not enough for a Servlet in /orders to look up java:comp/env/jdbc/OrdersDB.** The global namespace is managed at Server scope; webapps have separate local naming contexts.

### 5.1. ResourceLink bridges the two scopes

In orders's Context descriptor:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/SharedOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

In reports:

~~~xml
<Context>
    <ResourceLink name="jdbc/ReportingDB"
                  global="jdbc/SharedOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Two apps use **different local names** while linking to **the same global resource**:

~~~mermaid
flowchart TD
    G["GlobalNamingResources: jdbc/SharedOrdersDB"]
    O["/orders: ResourceLink jdbc/OrdersDB"] --> G
    R["/reports: ResourceLink jdbc/ReportingDB"] --> G
    SO["orders lookup java:comp/env/jdbc/OrdersDB"] --> O
    SR["reports lookup java:comp/env/jdbc/ReportingDB"] --> R
~~~

Clarifying the two easily swapped attributes:

| ResourceLink attribute | Example value | Meaning |
|---|---|---|
| name | jdbc/OrdersDB | **Local** name under the application's java:comp/env |
| global | jdbc/SharedOrdersDB | Name declared in GlobalNamingResources |
| type | javax.sql.DataSource | Expected Java type of the linked object |

Swapping name and global causes the code's lookup name not to match the ResourceLink, triggering NameNotFoundException or pointing to the wrong resource.

### 5.2. Global means Server-scoped, not cluster-scoped

A GlobalNamingResources block belongs to **one Tomcat instance**. It does not synchronize configs, pools, or state to other nodes behind a load balancer.

For example, if `/orders` runs on tomcat-a and tomcat-b, both nodes need matching GlobalNamingResources/ResourceLink configs, secrets, and drivers. One node missing its link causes intermittent lookup errors depending on routing even though the WARs are identical.

### 5.3. Sharing a pool has operational consequences

When multiple Contexts link to the same global DataSource, they can share its pool and credentials, impacting one another via connection limits, load, and lifecycle management. Never share one pool across apps requiring tenant isolation or distinct DB privileges merely to shorten config files.

If one Context uses a local Resource and another Context also defines a local Resource with the same name, **local resources do not automatically merge into one pool**.

## 6. Environment, Resource, and Parameter are not the same

Three configuration elements often confused as "JNDI environment variables":

| Tomcat configuration | Accessed in application via | Purpose |
|---|---|---|
| Context/Environment | JNDI lookup java:comp/env/... | Typed scalar value |
| Context/Resource | JNDI lookup java:comp/env/... | Resource/object factory such as DataSource |
| Context/Parameter | ServletContext.getInitParameter(...) | Context initialization parameter, not JNDI |
| OS environment variable | System.getenv(...) | Process environment variable |
| JVM system property | System.getProperty(...) | JVM property |

### 6.1. Environment entry

~~~xml
<Context>
    <Environment name="feature/ExportEnabled"
                 type="java.lang.Boolean"
                 value="true"
                 override="false" />
</Context>
~~~

Code:

~~~java
Boolean enabled = (Boolean) new InitialContext()
        .lookup("java:comp/env/feature/ExportEnabled");
~~~

Do not call System.getenv("feature/ExportEnabled") expecting the same value. They are two completely separate namespaces.

### 6.2. Parameter is a ServletContext init parameter

~~~xml
<Context>
    <Parameter name="deploymentRegion"
               value="region-test"
               override="false" />
</Context>
~~~

Code:

~~~java
String region = getServletContext()
        .getInitParameter("deploymentRegion");
~~~

A Context Parameter does not create a java:comp/env/deploymentRegion entry. Use the right API for the data type configured.

### 6.3. Resource-ref and resource-env-ref

- resource-ref describes a resource reference like a JDBC DataSource or mail session, typically with res-ref-name, res-type, res-auth.
- resource-env-ref describes a resource environment reference without auth credentials.
- env-entry describes a typed scalar environment value.

Declaring the wrong XML element type or res-ref-type does not "extend" the JNDI namespace; it can render the deployment descriptor invalid or prevent resource creation.

## 7. Misconfigured Context scope: which file is actually in effect?

Tomcat reads Context definitions from multiple locations, and a file sitting on disk **does not prove it is active** for the running WAR.

| Location | Scope or role |
|---|---|
| WEB-INF/web.xml | WAR's deployment descriptor declaring requirements |
| META-INF/context.xml in WAR | Context descriptor carried by the WAR, if deployment policy permits |
| conf/Catalina/localhost/orders.xml | External Context descriptor taking precedence over an embedded WAR descriptor for the same app |
| conf/context.xml | Default Context applied across web applications in the instance |
| conf/Catalina/localhost/context.xml.default | Default Context applied to web applications on that Host |
| conf/server.xml / GlobalNamingResources | Server global namespace, not local app scope |
| conf/server.xml / inline Context | Supported, yet discouraged by Tomcat for routine deployments |

Catalina and localhost here represent common default Engine/Host names; if the server is configured differently, path segments change accordingly.

### 7.1. External descriptors take precedence over META-INF/context.xml

Suppose the WAR contains:

~~~text
orders.war!/META-INF/context.xml
  <Context>
    <Resource name="jdbc/OrdersDB" url="jdbc:postgresql://db-test..."/>
  </Context>
~~~

While the server contains:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
  <Context>
    <Resource name="jdbc/OrdersDB" url="jdbc:postgresql://db-prod..."/>
  </Context>
~~~

For the same Context, the external descriptor deployed at conf/Catalina/localhost/orders.xml overrides the embedded META-INF/context.xml. A developer reading only the XML inside the WAR and concluding the app uses db-test would be wrong.

**Never test** by modifying production data to see what changes. Identify the true Context descriptor Tomcat loads, read deployment logs, and inspect configurations safely.

### 7.2. Default Context creates resources per application

A Resource in conf/context.xml:

~~~xml
<Context>
    <Resource name="jdbc/SharedName"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_default"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT" />
</Context>
~~~

applies as a **default configuration for Contexts**, yet Resources are instantiated **separately per Context**. They do not become one shared global DataSource/pool simply because the database name/address matches.

To genuinely share a global resource, use GlobalNamingResources and ResourceLink intentionally. To isolate apps, place Resources in individual Contexts with per-app credentials and limits.

### 7.3. Do not confuse Context path with descriptor filename

Common Tomcat auto-deployment naming rules:

| Context path | Descriptor/WAR base name |
|---|---|
| /orders | orders.xml or orders.war |
| /orders/api | orders#api.xml or orders#api.war |
| Root context / | ROOT.xml or ROOT.war |
| /orders version 42 | orders##42.xml or orders##42.war |

Misnaming the descriptor file can make Tomcat create a different Context than expected, ignore the resource, or create duplicate deployments. With parallel deployment, check the exact context name/version and logs on the target instance.

Never set path="/orders" inside embedded META-INF/context.xml trying to force mapping under autoDeploy. Context paths are derived from WAR/XML filenames depending on Host deployment mechanics.

### 7.4. web.xml and Context Environment: override

For an Environment entry named feature/Mode:

~~~xml
<Context>
    <Environment name="feature/Mode"
                 value="production"
                 type="java.lang.String"
                 override="false" />
</Context>
~~~

If the WAR also declares:

~~~xml
<env-entry>
    <env-entry-name>feature/Mode</env-entry-name>
    <env-entry-type>java.lang.String</env-entry-type>
    <env-entry-value>development</env-entry-value>
</env-entry>
~~~

Per Tomcat documentation, Environment.override="false" prevents web.xml from overriding the Context-defined Environment value. When override="true" (the default), a matching env-entry in web.xml can override it.

Do not generalize Environment.override into a universal precedence rule applied identically across **all** Resources, ResourceLinks, Parameters, and Tomcat components. Each element has its own rules; when names collide, check the docs for that exact element and verify deployment behavior.

### 7.5. Avoid declaring the same local JNDI name twice in conflicting ways

Never declare both:

~~~xml
<Resource name="jdbc/OrdersDB" ... />
<ResourceLink name="jdbc/OrdersDB" global="jdbc/SharedOrdersDB" ... />
~~~

inside the same Context expecting Tomcat to "fall back to the link if Resource fails". Both compete for the same local name, causing ambiguous config or binding failures. Choose one strategy—either local Resource **or** ResourceLink to global—and ensure web.xml declares the matching reference.

## 8. Is JNDI naming currently enabled?

Tomcat Context has a useNaming attribute defaulting to **true**. The Tomcat system property:

~~~text
-Dcatalina.useNaming=false
~~~

if set, can disable JNDI naming across all Contexts, overriding individual useNaming settings. Thus a WAR whose lookups previously succeeded can break after modifying JVM startup arguments even when the Resource XML stayed untouched.

### 8.1. Distinguish two cases

**Case A: naming disabled**

~~~xml
<Context useNaming="false">
    <!-- Resource is declared yet naming is disabled -->
</Context>
~~~

Calling InitialContext.lookup("java:comp/env/...") inside the app lacks the naming environment present when useNaming=true.

**Case B: naming enabled, missing entry**

~~~xml
<Context useNaming="true">
    <Resource name="jdbc/AnotherDB" ... />
</Context>
~~~

Code looking up jdbc/OrdersDB fails because that name is unbound, not because naming itself is off.

Distinguish them via startup logs, JVM system properties, Context config, and testing a lookup on java:comp/env inside the real component.

### 8.2. A Java main outside Tomcat does not inherit app naming

Running:

~~~sh
java -cp app.jar com.example.orders.NamingExample
~~~

does not automatically access the java:comp/env created by Tomcat for orders.war, even on the same machine and JDK. A standalone JVM needs its own JNDI provider/setup; never treat NoInitialContextException from an out-of-container unit test as proof a Resource is missing in Tomcat.

Likewise, calling lookup from an app-created background thread after WAR undeploy, or when the Thread Context ClassLoader is detached from the webapp, can trigger naming context/classloader errors. Never use static out-of-lifecycle threads to carry JNDI references across redeploys.

## 9. Four failure stages to separate

~~~mermaid
flowchart TD
    A["Code creates InitialContext"] --> B{"Env naming context exists?"}
    B -->|No| X["Naming/context disabled or wrong runtime"]
    B -->|Yes| C{"Resource name bound?"}
    C -->|No| Y["NameNotFoundException / wrong scope / missing ResourceLink"]
    C -->|Yes| D{"Factory creates object?"}
    D -->|No| Z["NamingException root cause factory/classloader/config"]
    D -->|Yes| E{"Object has expected type?"}
    E -->|No| W["ClassCastException / wrong type"]
    E -->|Yes| F{"DataSource.getConnection() succeeds?"}
    F -->|No| Q["SQLException: DB credentials/network/pool"]
    F -->|Yes| G["Use Connection and close properly"]
~~~

An HTTP 500 on an endpoint can stem from any stage. Capture the exception class and **root cause**, not just the outermost message.

| Stage | Exception/symptom | Priority check |
|---|---|---|
| Create context | NoInitialContextException or naming context NamingException | Running inside Tomcat in the right Context? useNaming? catalina.useNaming? |
| Lookup name | NameNotFoundException, Cannot find name in this context | Name string, local namespace, ResourceLink, real XML |
| Instantiate object | NamingException, Cannot create resource instance, nested ClassNotFoundException | Factory, driver JAR, classloader, factory config |
| Cast object | ClassCastException | resource type, duplicated classes, wrong resource binding |
| Borrow connection | SQLException, timeout, authentication failed | JDBC URL, DB, pool, TLS, credentials, network |
| Execute SQL | SQLException from query or transaction | SQL/schema/permissions/transactions, no longer JNDI lookup |

Never try fixing a missing JNDI name by raising maxTotal or changing DB passwords. Similarly, when lookup succeeds yet getConnection times out, renaming ResourceLink.name will not cure pool exhaustion.

## 10. NameNotFoundException: wrong name, scope, or binding

A common error message looks like:

~~~text
javax.naming.NameNotFoundException:
  Name [jdbc/OrdersDB] is not bound in this Context.
  Unable to find [jdbc].
~~~

Exact wording varies by Tomcat/JDK and lookup call site. Investigation steps:

1. Record the **exact lookup string** in code; do not guess from Java field names.
2. Confirm the component belongs to the expected Context/WAR and running version.
3. Check whether **local** Resource.name or ResourceLink.name in Context matches.
4. If the resource lives in GlobalNamingResources, confirm the right ResourceLink.global.
5. Check whether an external descriptor overrides an embedded Context.
6. Check for case differences, slashes, java:comp/env prefix, or subcontexts.
7. Check startup logs to confirm the resource initialized/bound cleanly.
8. In clusters, repeat checks on every node to rule out config drift.

### 10.1. Case: declared globally yet forgot ResourceLink

~~~xml
<!-- In conf/server.xml -->
<GlobalNamingResources>
    <Environment name="feature/Mode"
                 type="java.lang.String"
                 value="global" />
</GlobalNamingResources>
~~~

The app calls:

~~~java
new InitialContext().lookup("java:comp/env/feature/Mode");
~~~

but the Context has no ResourceLink. The result is NameNotFoundException. The fix is adding a local ResourceLink to publish the global resource into the app:

~~~xml
<Context>
    <ResourceLink name="feature/Mode"
                  global="feature/Mode"
                  type="java.lang.String" />
</Context>
~~~

This does not automatically expose every global resource to every app. Each app receives explicit mappings to preserve access boundaries.

### 10.2. Case: confusing local name with global name

~~~xml
<ResourceLink name="jdbc/OrdersDB"
              global="jdbc/SharedOrdersDB"
              type="javax.sql.DataSource" />
~~~

Correct:

~~~java
lookup("java:comp/env/jdbc/OrdersDB");
~~~

Incorrect merely because that global name exists:

~~~java
lookup("java:comp/env/jdbc/SharedOrdersDB");
~~~

Unless the app also creates a local binding named jdbc/SharedOrdersDB, the global name is not exposed directly into the webapp namespace.

### 10.3. Case: renaming Context path without updating descriptor

If orders.war is renamed to billing.war, Tomcat deploys Context `/billing` using a different descriptor. The old resource in orders.xml does not move automatically to billing.xml. Even though Java code looks up the same JNDI string, the new app lacks the binding because the Context configuration does not match the deployment.

Verify the WAR name, Context descriptor, and startup logs as one unit rather than checking only the request URI.

## 11. Resource factories and classloader visibility

A JNDI Resource is a logical binding, yet the real object can be instantiated **lazily** on first lookup depending on the factory. A properly configured binding can still fail at object creation.

Typical causes:

- Custom factory class is not on a classpath/classloader accessible to Tomcat.
- JDBC driver sits solely in WEB-INF/lib while Tomcat's pool/factory initializes in the container classloader.
- Misspelled factory className or incompatible legacy library dependency.
- Mismatched JAR versions across CATALINA_BASE/lib, CATALINA_HOME/lib, and WEB-INF/lib.
- An object was instantiated by a different classloader than the identically named class code casts to.

### 11.1. Where should the JDBC driver live?

For a DataSource created by **Tomcat-managed DBCP pool**, the driver JAR must be visible to Tomcat's factory classloader. Tomcat's JNDI DataSource docs recommend installing the JDBC driver in Tomcat's shared lib directory, for example:

~~~text
$CATALINA_BASE/lib/postgresql-driver.jar
~~~

or the corresponding installation lib directory (per ops policy). This illustrates placement, not a literal artifact filename.

Tomcat's JRE Memory Leak Prevention Listener can trigger driver discovery at startup when classes are visible to the common classloader. A driver solely in WEB-INF/lib should not be assumed visible to Tomcat's shared pool like an app-created JDBC connection.

If the app **creates its own** datasource using libraries inside the WAR, classloader rules differ; distinguish who owns the DataSource factory.

### 11.2. Never bundle duplicate APIs or uncontrolled drivers

A WAR containing two versions of the same library—or a custom factory in common lib while the WAR bundles a second copy of the object's interface—triggers ClassCastException/LinkageError. Java defines class identity by both class name and defining classloader, so two classes with identical fully qualified names are not automatically the same type.

On Tomcat 10.1, **javax.naming** and **javax.sql.DataSource** still belong to the JDK; the Jakarta Servlet API is jakarta.servlet. Never run blind search-and-replace changing javax. to jakarta. (jakarta.sql.DataSource does not exist as an equivalent JDK class).

### 11.3. Custom Resource factories

Tomcat allows configuring factories implementing javax.naming.spi.ObjectFactory. Skeleton example:

~~~xml
<Resource name="bean/FeatureClient"
          type="com.example.shared.FeatureClient"
          factory="com.example.tomcat.FeatureClientFactory"
          endpoint="https://service.example.internal" />
~~~

To work, the factory must implement the right API, its dependencies must be visible to Tomcat, and the returned object must match the type expected by the app. Resource types are not directives to download classes from the Internet; never accept client-supplied URLs as factory classNames or LDAP/JNDI providers.

When a custom factory spawns threads/connections, it must clean up when the Context stops to prevent classloader/memory leaks. Verify closeMethod or lifecycle hooks against how Tomcat handles singletons and that resource type.

### 11.4. Thread Context ClassLoader and background-thread lookups

Tomcat binds naming contexts to the classloader/webapp context so each WAR sees its own resources. If code runs in an app-spawned thread, a callback from a global library, an out-of-Context thread pool, or after undeploy, the Thread Context ClassLoader may be wrong.

Resulting error:

~~~text
javax.naming.NamingException:
  No naming context bound to this class loader
~~~

Never work around this by keeping a static global InitialContext/Resource in a library shared across Contexts. Use container-managed lifecycles, look up during app startup when the context is valid, and store the DataSource reference within the app's lifecycle when appropriate. Thread/context propagation must be designed intentionally to avoid pinning old classloaders across reloads.

## 12. Lookup succeeds, yet the DataSource fails

A very common failure:

~~~text
DataSource ds = (DataSource) lookup("java:comp/env/jdbc/OrdersDB");
// ds != null, no NamingException
Connection conn = ds.getConnection();
// SQLException: Cannot create PoolableConnectionFactory ...
~~~

Here **JNDI already resolved the DataSource**. Investigate the factory/pool/database, not a missing resource name.

### 12.1. Classifying getConnection failures

| Symptom after lookup | Cause category |
|---|---|
| Connection refused / timed out | DNS, firewall, routing, DB listener, network |
| Invalid username/password | DB credentials, locked account, or unsynced rotation |
| Unknown database / schema | Wrong JDBC URL or database name |
| No suitable driver / ClassNotFoundException | JDBC driver/factory/classloader |
| Pool exhausted / timeout waiting for idle object | Connection leak, low maxTotal, slow or overloaded DB |
| SSLHandshakeException from JDBC driver | DB TLS trust/hostname/certificate and driver SSL options |
| Connection is closed / validation failed | Idle connection dropped by DB/LB, unsuitable validation policy |
| SQL syntax error / permission denied | Query/schema/GRANT, typically after obtaining Connection |

When catching SQLException, inspect SQLState, vendor code, and the cause chain; never output connection strings with secrets, full stack traces, or credentials in HTTP responses.

### 12.2. Pool timeout vs. JNDI timeout

Example:

~~~text
Cannot get a connection, pool error Timeout waiting for idle object
~~~

means the app obtained the DataSource yet could not borrow a Connection before the wait expired. Check:

1. Are all Connections, Statements, and ResultSets closed via try-with-resources?
2. Are maxTotal, maxIdle, and maxWaitMillis taking effect on the right factory?
3. Are long-running transactions or queries holding row locks?
4. Has the DB server hit its connection limit?
5. Are multiple Contexts/nodes sharing the DB and exceeding the DB quota combined?
6. Is abandoned connection logging/profiling available in test environments?

Never raise maxTotal endlessly to cover a connection leak. After redeploy, if leaks pin old classloaders/drivers, inspect cleanup and pool lifecycles.

### 12.3. Testing the two steps separately in code

~~~java
Object obj = new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
if (!(obj instanceof javax.sql.DataSource)) {
    throw new IllegalStateException("Wrong configured resource type");
}

javax.sql.DataSource ds = (javax.sql.DataSource) obj;
// Reaching here means naming and type checks passed.
try (java.sql.Connection c = ds.getConnection()) {
    boolean ok = c.isValid(2);
    // Check connectivity without exposing hostnames/secrets in responses.
}
~~~

In production, health checks should not open a new Connection at overly high frequency. Leverage existing pool monitoring and sensible readiness checks to avoid adding load during DB incidents.

## 13. Inspect the exception cause chain instead of just the first line

Tomcat often wraps resource creation errors in multiple layers:

~~~text
javax.naming.NamingException: Cannot create resource instance
  Caused by: java.lang.ClassNotFoundException: org.postgresql.Driver
~~~

or:

~~~text
javax.naming.NamingException: ...
  Caused by: java.sql.SQLException: Could not create connection
    Caused by: java.net.ConnectException: Connection refused
~~~

Both share the outer NamingException, yet require totally different fixes: the first requires checking JDBC driver visibility; the second requires checking the DB endpoint/network.

### 13.1. Cause classification by exception type

| Exception | General meaning | What NOT to do |
|---|---|---|
| NameNotFoundException | Name/subcontext unbound at lookup location | Immediately change DB password |
| NoInitialContextException | No suitable InitialContext/provider in current runtime | Spin up an unvetted remote JNDI service |
| NamingException with ClassNotFoundException | Factory/driver/type failed to load | Increase pool size |
| ClassCastException | Object is not the cast target type or classloader identity differs | Force casts via arbitrary reflection |
| SQLException on getConnection | Database/pool/credentials/network | Randomly rename ResourceLink.name |
| LinkageError/NoClassDefFoundError | JAR/dependency/classloader version conflict | Randomly drop more JARs into lib |
| IllegalStateException after shutdown | Using stopped resource/context | Retain old threads and references after redeploy |

### 13.2. Log just enough to identify the environment

On error, safe fields to log include:

- Context path and deployment version.
- Logical JNDI name (jdbc/OrdersDB).
- Failure stage: context, lookup, create, cast, borrow, query.
- Exception class, normalized error category, correlation/request ID.
- Tomcat instance ID and service start time.
- Approved SQLState/driver error category.

Never log passwords, full JDBC URLs with token query params, connection properties with secrets, raw environments, the entire JNDI tree, or private certificates. Logging the resource name is normally enough to isolate scope before enabling deeper debugging.

## 14. How resource configs can shift during deploy/redeploy

An app can work after a cold start yet fail after reload, or pass in staging yet lack a binding in production. Investigate deployment mechanics rather than assuming a Java code bug.

### 14.1. Separate app config from instance config

~~~text
Application artifact:
  orders.war
    WEB-INF/web.xml
    META-INF/context.xml (if deployed per policy)

Tomcat instance configuration:
  CATALINA_BASE/conf/context.xml
  CATALINA_BASE/conf/Catalina/localhost/orders.xml
  CATALINA_BASE/conf/server.xml
  CATALINA_BASE/lib/  (JDBC driver/factory visibility)
~~~

The same WAR may be deployed everywhere while host A's Context descriptor differs from host B's. Consequently one node binds jdbc/OrdersDB cleanly while another lacks the ResourceLink or points to a different DB URL.

Never compare only WAR hashes when investigating JNDI failures; compare Tomcat instance configurations, secret delivery, classpaths, and deployment logs.

### 14.2. Updating server.xml does not immediately reload Resources

GlobalNamingResources belongs to Server config in server.xml. Never copy a new server.xml or edit a Resource on disk assuming running webapps immediately refresh their DataSources.

Similarly, editing a Context descriptor can trigger reload/redeploy depending on Host deployment policy, affecting sessions, pools, and in-flight requests. Plan changes with drain/rollback and verify resources afterward.

### 14.3. Tomcat default context is not a global pool

When each WAR gets its own default Context Resource, redeploying WAR A closes and recreates A's pool while WAR B's pool survives under Context B's lifecycle. With a global ResourceLink, by contrast, multiple apps depend on the same Server-scoped resource.

Scope choices therefore govern lifecycles and blast radius across restarts, credential updates, or pool exhaustion—not just lookup syntax.

### 14.4. Context root and parallel deployment

Tomcat can run multiple versions in parallel:

~~~text
orders##001.war
orders##002.war
~~~

Both serve context path `/orders` under parallel deployment while remaining **distinct Contexts**. Depending on configuration, they may receive separate local Resources or share a global ResourceLink. When errors affect only certain sessions, check the Context version, descriptor path, and resource binding of that exact version.

### 14.5. Never build an out-of-lifecycle "fallback" DataSource

A dangerous workaround is catching a lookup failure and instantiating a brand-new DataSource using hardcoded credentials inside the WAR. That hides deployment mistakes, scatters secrets, creates unmanaged pools, and fails open on startup.

For mandatory business resources, prefer **fail fast**: emit a clear init/deployment error, let health/readiness report unready, and fix the instance config. Use fallbacks only when explicitly designed, safe, and tested.

## 15. JNDI via frameworks, annotations, and libraries

Not every app calls new InitialContext() directly. A framework may read a JNDI name from properties, annotations, or deployment descriptors and perform the lookup itself.

### 15.1. jakarta.annotation.Resource example

In a container-supported injection component:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrdersServlet extends jakarta.servlet.http.HttpServlet {
    @Resource(lookup = "java:comp/env/jdbc/OrdersDB")
    private DataSource ds;
}
~~~

Depending on component type and how Tomcat runs annotation processing, injection must be supported by the container at that site. If instantiating via new OrdersServlet() or a custom factory outside the container, never assume annotations are processed. Also verify whether frameworks with their own injection look up the full name directly or an alias.

### 15.2. Framework lookup aliases

Suppose a framework is configured with:

~~~properties
app.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

The app must pass this property to whichever component actually performs the lookup; `app.datasource.jndi-name` here is an illustrative property, **not** a universal key across frameworks. Spring or Jakarta EE configurations use their own specific keys.

When debugging framework startup exceptions, inspect the root cause log to see **which name** it looked up and **where**. Never assume a property loaded merely because it sits in a packaged file.

### 15.3. Impact of JDK/Tomcat migrations

Upgrading Tomcat 9 to 10.1 moves Servlet/Jakarta EE API namespaces from javax.servlet to jakarta.servlet. However:

- javax.naming.InitialContext remains a JDK API.
- javax.sql.DataSource remains a JDK JDBC interface.
- Certain other resources such as Jakarta Mail move to jakarta.mail.
- Custom factories/drivers may require version upgrades and classloader placement adjustments.

Never blindly search-and-replace javax. with jakarta. across all source files and JNDI XMLs. Classify which APIs belong to Jakarta EE vs. Java SE.

### 15.4. Caution when running embedded Tomcat

In embedded Tomcat models (e.g., apps launched via java -jar bootstrapping their own container), Context/Resource/naming configuration differs from standalone Tomcat's conf/server.xml and conf/Catalina/localhost. Dropping files into familiar disk paths does not mean an embedded container reads them.

When running embedded, check how the framework/bootstrap creates Tomcat, enables naming, and registers Resources at runtime. Never take a standalone server.xml expecting it to apply verbatim to every embedded Tomcat.

## 16. How to verify global resources exist

Tomcat Manager provides a text admin interface with an endpoint listing **global** JNDI resources:

~~~text
GET /manager/text/resources
GET /manager/text/resources?type=javax.sql.DataSource
~~~

Per the Tomcat Manager How-To, this returns global resources matching the specified type. Example run strictly on an authorized management network with appropriate Manager text role:

~~~sh
curl --user tomcat-operator --get \
  --data-urlencode 'type=javax.sql.DataSource' \
  'https://tomcat-admin.example.internal/manager/text/resources'
~~~

Never pass passwords on the command line; with --user username, curl prompts for the password. Protect Manager behind HTTPS, allowlists/VPN, and dedicated accounts; never expose Manager to the Internet.

### 16.1. What this endpoint proves and does NOT prove

**Proves:** a global resource with that name/type exists in the Server namespace and is listed by Manager.

**Does NOT prove:** `/orders` has a ResourceLink, `java:comp/env/jdbc/OrdersDB` resolves, the JDBC driver loads, the pool opens Connections, or SQL executes.

Never see a global resource in /manager/text/resources and declare every WAR ready. Check the local binding in the exact target Context.

### 16.2. Never list the full JNDI tree over public HTTP

A JNDI tree can leak database names, environment structure, mail session names, and sensitive parameters. A custom endpoint letting clients pass arbitrary JNDI names to look up and serialize objects poses severe risk. If a diagnostic endpoint is needed, restrict allowed names, return only existence and generalized error categories, require admin auth, and never return objects or credentials.

## 17. Eight symptom-based case studies

### 17.1. Staging works, production throws NameNotFoundException

**Context:** staging uses META-INF/context.xml in the WAR declaring Resource jdbc/OrdersDB. Production has a separate conf/Catalina/localhost/orders.xml missing that Resource.

**Cause:** the external descriptor takes precedence per deployment policy; the Resource seen by developers inside the WAR is ignored in production.

**Fix:** locate the active descriptor, diff Resource/ResourceLink lists, and deploy the binding in production's Context descriptor through change management. Never merge XMLs by tossing files into the same folder without understanding deployment precedence.

### 17.2. Global DataSource exists, yet the WAR cannot see it

**Context:** conf/server.xml defines Resource jdbc/CoreDB in GlobalNamingResources. Code calls java:comp/env/jdbc/CoreDB. The Context lacks a ResourceLink.

**Cause:** the global namespace is not published automatically to WARs.

**Fix:** add a matching local ResourceLink:

~~~xml
<Context>
    <ResourceLink name="jdbc/CoreDB"
                  global="jdbc/CoreDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Then test lookup from the **exact** Context. Never bypass isolation with a custom global JNDI lookup inside Servlets.

### 17.3. Load balancer routes traffic to a differently configured node

**Context:** both tomcat-a and tomcat-b run the same orders.war. Node A has the ResourceLink; node B lacks it or has a wrong ResourceLink.global.

**Symptom:** requests alternate between success and failure, or only sticky-routed sessions fail.

**Fix:** standardize and verify per-node configs (Context descriptors, GlobalNamingResources, secrets, driver JARs) with readiness checks before admitting nodes to the pool. Node A's GlobalNamingResources never syncs automatically to node B.

### 17.4. Driver ClassNotFound after moving JARs

**Context:** Tomcat's default DataSource factory creates the pool, yet after repackaging, the JDBC driver sits only in the WAR's WEB-INF/lib.

**Symptom:** NamingException or SQLException with cause ClassNotFoundException, No suitable driver, factory initialization failure.

**Fix:** place the driver JAR where the container factory sees it, verify JDK/DB compatibility, and remove duplicate copies. Never download JARs from the Internet straight into production.

### 17.5. DataSource lookup works, yet the connection pool times out

**Context:** InitialContext.lookup returns DataSource; requests block waiting on the pool.

**Cause:** exhausted Connections, connection leak, slow DB, or DB connection limit—not a missing JNDI name.

**Fix:** monitor active/idle/waiters, verify Connection closing, query latency, and DB health. Tune maxTotal against capacity and the connection budget of all apps/nodes, not just one WAR.

### 17.6. JNDI stops working after changing JVM startup flags

**Context:** app worked fine until a deploy script added -Dcatalina.useNaming=false or Context disabled useNaming.

**Cause:** naming is turned off even though the Resource XML still exists.

**Fix:** inspect live JVM args, Context settings, and Catalina logs; re-enable naming per policy and restart/reload under control. Never add a remote LDAP InitialContextFactory to "patch" a local naming context.

### 17.7. Environment variable is set, yet JNDI lookup still fails

**Context:** the OS defines ORDERS_DB_URL while code looks up java:comp/env/jdbc/OrdersDB; Context has no Resource configured.

**Cause:** System.getenv and java:comp/env are separate sources. An environment variable does not conjure a JNDI DataSource on its own.

**Fix:** pick one consistent contract: configure the JNDI Resource consuming the URL via supported deploy mechanisms, or switch code to use environment/framework datasources per design. Never silently fall back to hardcoded URLs.

### 17.8. Background thread fails after Context reload

**Context:** a scheduler keeps references to InitialContext, Session Manager, or custom factory objects from the old WAR and keeps running after reload.

**Cause:** thread/classloader lifecycles were not cleaned up; the old webapp's naming context unbound and its old pool closed.

**Fix:** shut down schedulers on Context destruction, clear references, avoid static fields in shared JARs holding WAR objects, and reinitialize resources under the new Context version.

## 18. Verification example without exposing configuration

To verify each layer, deploy a test Servlet in **staging** or a management-only Context. Never expose an API letting users choose arbitrary JNDI names.

~~~java
package com.example.orders;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/internal/jndi-check")
public class JndiCheckServlet extends HttpServlet {
    private static final String NAME =
            "java:comp/env/jdbc/OrdersDB";

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        // Endpoint must be protected by auth/network ACL on deploy.
        try {
            Context env = (Context) new InitialContext()
                    .lookup("java:comp/env");
            Object found = env.lookup("jdbc/OrdersDB");
            if (!(found instanceof DataSource)) {
                response.setStatus(503);
                response.getWriter().println("jndi-type-error");
                return;
            }

            DataSource ds = (DataSource) found;
            try (Connection conn = ds.getConnection()) {
                boolean ok = conn.isValid(2);
                response.setStatus(ok ? 200 : 503);
                response.getWriter().println(
                        ok ? "jndi-and-db-ready" : "db-not-ready");
            }
        } catch (NamingException e) {
            // Log separately on server with exception class and logical name;
            // HTTP response must not contain sensitive root causes.
            response.setStatus(503);
            response.getWriter().println("jndi-unavailable");
        } catch (SQLException e) {
            response.setStatus(503);
            response.getWriter().println("db-unavailable");
        }
    }
}
~~~

The NAME constant illustrates the logical JNDI name; the app uses only one fixed name rather than accepting names via query string. In real operations, remove unused constants or log them in protected structured logs. This test verifies lookup and connectivity from the running Context itself, yet covers only one DataSource and one small DB operation.

### 18.1. Interpreting results properly

| HTTP body | Initial conclusion |
|---|---|
| jndi-and-db-ready | Naming, type, and sample connection succeeded at probe time |
| jndi-type-error | Name is bound, yet object is not a DataSource |
| jndi-unavailable | NamingException occurred: check server-side cause and scope |
| db-unavailable | Naming/type passed, yet getConnection or validation failed |

Never take a single HTTP 200 as proof the pool will sustain Connections under load; a health check is a point sample, not a load test.

### 18.2. Controlled failure scenarios in staging

Design test cases changing one variable at a time in an authorized environment:

1. Change lookup name from jdbc/OrdersDB to jdbc/DoesNotExist: expect NameNotFoundException.
2. Put Resource only in GlobalNamingResources without ResourceLink: local lookup lacks binding.
3. Point ResourceLink.global to a nonexistent global name: lookup/link resolution fails.
4. Change Resource.type to an incompatible type: type check/cast or resource factory fails.
5. Remove JDBC driver: factory/driver loading or getConnection fails.
6. Block DB port: lookup may pass while getConnection throws network/SQL errors.
7. Use an under-privileged DB user: lookup passes, query is denied by DB permissions.
8. Deploy the same WAR on two nodes, deliberately omitting config on the second staging node: catch drift.
9. Redeploy the Context repeatedly: verify resource cleanup and zero classloader leaks.
10. Run JNDI lookup from a Java main outside Tomcat: demonstrate the WAR's naming environment does not exist standalone.

### 18.3. Testing via curl

Only against an authenticated internal staging host:

~~~sh
curl -i https://staging.example.internal/orders/internal/jndi-check
~~~

Record status, summary body, Context/version, and timestamp. Never add arbitrary query params printing passwords, full JDBC URLs, or stack traces. Never leave this endpoint as an administrative backdoor in production.

## 19. Quick troubleshooting matrix

| Symptom | Likely cause | Priority action |
|---|---|---|
| Name jdbc/... is not bound | Missing or wrong Resource/ResourceLink.name | Check local Context and exact lookup string |
| Namespace java:comp/env missing | useNaming=false, catalina.useNaming=false, or wrong runtime | Check JVM flags, Context, and execution environment |
| Global resource exists yet app fails lookup | Missing ResourceLink | Map global → local with matching type |
| Staging passes, production fails | Different external Context descriptor, secret, or driver | Compare active descriptors and startup logs |
| One WAR fails, another WAR works | Resource in different Context or different name | Confirm owning Context and separate scope |
| Subset of requests fail behind load balancer | Config drift across Tomcat nodes | Inspect every node, not just the WAR |
| Renaming Context breaks lookup | Descriptor filename no longer matches app | Verify WAR/Context names, ROOT/## versions |
| Environment.override behaves unexpectedly | Misunderstood Context vs. web.xml override rule | Check Environment.override alongside env-entry |
| Added resource-ref yet no DB works | Missing full factory/Resource config | Declare Resource with driver/url/credentials |
| javax.naming.NoInitialContextException | Outside Tomcat or missing provider/naming | Check runtime and InitialContext call path |
| Cannot create resource instance | Wrong factory, classloader, or config | Read nested cause of NamingException |
| ClassNotFoundException: JDBC Driver | Driver absent from appropriate classloader | Verify JAR in common lib and version |
| ClassCastException after lookup | Wrong type/duplicate classloader | Check Resource.type and classloader identity |
| Pool borrow timeout | Connection leak/exhaustion/DB lag | Pool metrics and try-with-resources |
| Database login failed | Wrong credentials or rotated password | Check secret delivery and DB account |
| SQLException on DB TLS | JDBC TLS trust/cert/hostname | Check driver SSL mode, CA, and DB cert |
| Lookup works yet query permission denied | DB GRANT/schema issue, not JNDI name | Verify least-privilege DB grants |
| Resource lost after redeploy | Context reload creates new scope or old thread holds old ref | Check lifecycle, pool close, WAR version |
| App custom factory not found | Class/factory missing dependencies in common loader | Fix packaging/classpath and ObjectFactory |
| Manager lists global resources yet WAR fails | Manager lists global only, ignores local ResourceLink | Test java:comp/env inside the exact WAR |
| Two WARs share Resource name yet have separate pools | Each Context owns a separate Resource | Use global+ResourceLink if sharing is truly needed |
| Upgrading Tomcat 9 → 10 breaks mail/session | Incomplete Jakarta EE API migration | Check jakarta.mail vs. javax.mail; keep javax.naming/javax.sql |

For every symptom, classify **naming, factory, type, resource operation, or deployment** before editing configs.

## 20. Production incident runbook

This procedure prioritizes isolating scope and root cause before modifying live resources serving users.

### Step 1. Pinpoint exact Context and node

Record:

- Actual Tomcat host and node serving the failing request.
- Context path (/orders), version, and deployment artifact.
- That JVM's CATALINA_BASE, plus exact Engine/Host names.
- When failures began and whether a restart/redeploy/secret rotation occurred.

If only a fraction of requests fail, inspect load balancer routing and other nodes before changing code.

### Step 2. Record the exact JNDI lookup string

Example:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Never summarize it as "Orders DB", because missing a prefix, wrong case, or swapping global/local names suffices to trigger NameNotFoundException.

### Step 3. Verify naming is enabled

Check Context.useNaming, JVM property catalina.useNaming, and whether code runs inside a managed Context. Code running in a standalone Java main outside the container does not share the namespace and does not represent the WAR.

### Step 4. Identify where the real Resource is configured

Check in order:

1. Does an app-specific Context descriptor exist under conf?
2. Does Host allow/copy embedded META-INF/context.xml?
3. Do default conf/context.xml or Host context.xml.default inject resources?
4. Is GlobalNamingResources declared in server.xml?
5. If global, does the Context have a ResourceLink with matching name/type?
6. Are there duplicate Resource/ResourceLink names, or overridden Environments?

Do not edit all files at once. Identify **the exact active file** before making adjustments.

### Step 5. Classify the exception

~~~text
NameNotFoundException -> check name/scope/ResourceLink
NamingException + factory cause -> factory/classloader/dependency
ClassCastException -> wrong type or classloader identity
SQLException on getConnection -> DB/network/pool
SQLException on query -> SQL/schema/permissions
~~~

An HTTP 500 alone never specifies the fix; inspect application and Catalina logs by correlation ID without showing stack traces to clients.

### Step 6. Verify factory and driver visibility

For Tomcat-managed DataSources, verify the JDBC driver JAR in lib is visible to the common classloader with no conflicting versions. For custom factories, verify the factory implements ObjectFactory and its dependencies are visible.

### Step 7. Test resource operation

If lookup works, check type and run a bounded getConnection plus a harmless query/validation. If that fails, pivot investigation to the DB. Do not rename the local JNDI name or ResourceLink once the name already resolves cleanly.

### Step 8. Compare across environments/nodes

Compare safely shareable attributes:

- Config hash/version of Resource and Context descriptor (with secrets stripped).
- Resource name, ResourceLink name/global/type.
- Driver and pool implementation/version.
- Tomcat, Java, and deployment versions.
- Secret version/reference and rotation timestamp, without logging secret values.

Rolling deployments must validate every node, not just the first one.

### Step 9. Apply a reversible change

Keep the patch minimal: for instance, add a ResourceLink, fix a lookup name, or restore a driver in common lib. Account for pool and session impacts during shutdown/reload.

Never invoke runtime JMX mutations or create ad-hoc JNDI Resources outside configuration management without approvals, persistence verification, and rollback plans.

### Step 10. End-to-end verification and close incident

After the change:

1. Verify local JNDI lookup in the target Context.
2. Verify object type and resource operation.
3. Verify across all nodes and any parallel Context versions.
4. Monitor app readiness, JDBC pool metrics, and request error rates.
5. Confirm no thread/pool leaks appeared after redeploy.
6. Remove temporary diagnostic endpoints or lock down permissions per plan.
7. Document root cause by category (scope/name/factory/DB/deploy) and preventive lessons.

## 21. JNDI security and trust boundaries

JNDI lets applications retrieve objects from a naming service/container; a logical name does not automatically make that resource safe for every user.

### 21.1. Never turn JNDI into a user-input lookup API

Anti-pattern:

~~~java
String name = request.getParameter("name");
Object object = new InitialContext().lookup(name);
response.getWriter().println(object);
~~~

Untrusted input must never control provider URLs or arbitrary JNDI lookups. Doing so leaks internal structure, triggers factory side effects, or opens JNDI injection/remote lookup surfaces when providers allow them.

Safer design:

- Look up only from an approved fixed list of logical names.
- Reject ldap://, rmi:// URLs or factory classes from requests.
- Never serialize returned objects into HTTP responses.
- Restrict diagnostic endpoints to authorized administrators.
- Never treat a successful lookup as user authorization.

### 21.2. Scope does not replace permissions

ResourceLink limits **which resources are exposed** to each webapp via its naming context, yet is not sufficient on its own for tenant isolation. If two apps share a DataSource with overly broad DB credentials, they can still read or modify unauthorized data.

Combine with:

- Dedicated DB credentials per app/tenant where needed.
- Least-privilege DB GRANTs and row-level/resource access policies.
- Network segmentation, database firewalls, and secret rotation.
- Least-privilege ResourceLink configuration.
- Auditing which WARs are permitted on the same Tomcat instance.

### 21.3. Managing secrets and configs

A Resource may hold passwords or tokens in XML. Ensure:

1. Real secrets are never committed to Git or public images.
2. Secret managers or trusted deployment mechanisms inject credentials.
3. OS/container config file read permissions are tightly restricted.
4. Raw server.xml/Context descriptors are never printed to error logs.
5. Credential rotation and DataSource/pool reinitialization workflows exist.
6. Usernames/passwords never appear in test URL query strings.
7. App-specific config variables are separated from shared Server configs.

If using property substitution in Tomcat XML, verify the property source is configured and substitution actually runs in your Tomcat release. Never treat a placeholder string in XML as a protected secret just because it contains dollar signs or braces.

### 21.4. Connection and classloader leaks are operational risks too

If an app omits closing Connections, the DataSource pool drains into an outage. If custom factories or schedulers pin old classloaders after redeploys, memory grows and WARs fail to unload. Managing lifecycles and diagnosing pools is part of availability and security, not just performance tuning.

## 22. Pre-release checklist

1. Confirmed whether each JNDI resource is Context-local or in GlobalNamingResources.
2. Every global resource accessed by a WAR has a local ResourceLink with matching name/type.
3. Full lookup names in code use java:comp/env/...; relative names appear only after obtaining the env Context.
4. Never place java:comp/env inside Resource.name or ResourceLink.name.
5. Verified exact casing and subcontexts of resource names.
6. WEB-INF/web.xml declares needed resource-ref/resource-env-ref with right type/auth.
7. Identified the true active Context descriptor rather than inspecting only WAR-embedded META-INF/context.xml.
8. No conflicting Resource and ResourceLink names in the same Context.
9. Environment entries use an appropriate override policy when web.xml defines matching env-entry names.
10. Context useNaming is enabled without unintended catalina.useNaming=false.
11. Drivers/factories reside on the classloader matching the resource creator.
12. No duplicate packaged JARs causing ClassCastException/LinkageError.
13. Resource.type matches the interface/class expected by code casts or injection.
14. Distinguished successful lookup from getConnection and query execution.
15. Pool maxTotal/maxWaitMillis/validation align with database capacity.
16. Connections always close inside try-with-resources; DataSource is never closed per request.
17. Across multiple nodes, names/resources/secrets/drivers are consistent or intentionally differentiated.
18. For parallel deployments, verified Context versions and resource lifecycles.
19. App includes sensible startup/readiness checks for required resources.
20. No hardcoded secret fallbacks when JNDI fails.
21. JDBC URLs, passwords, and configs never print to HTTP or public logs.
22. Diagnostic endpoints are internal-only and protected or removed after troubleshooting.
23. Changes have rollback plans and reload/redeploy testing where applicable.
24. Pool metrics, connection timeouts, JNDI init errors, and 5xx rates are monitored.
25. Verified app works on Tomcat 10.1/Jakarta Servlet API without mistakenly renaming javax.naming/javax.sql.

## 23. Self-check questions

**Question 1.** A DataSource appears in GlobalNamingResources, yet looking up java:comp/env/jdbc/OrdersDB throws NameNotFoundException. What should you check first?

**Hint:** Does the running Context have a ResourceLink.name=jdbc/OrdersDB pointing to the right ResourceLink.global and type? Global resources are not automatically exposed to every WAR.

**Question 2.** Does a Resource in conf/context.xml mean all WARs share a single pool instance?

**Hint:** No. A default Context Resource is instantiated per Context. To genuinely share via Server namespace, use GlobalNamingResources and ResourceLink after evaluating isolation.

**Question 3.** An app runs in staging yet fails in production despite an identical WAR. Which files should you inspect?

**Hint:** CATALINA_BASE and production Context descriptors—especially conf/Catalina/localhost/orders.xml which can override embedded META-INF/context.xml—along with driver JARs and secret delivery.

**Question 4.** When lookup returns a DataSource yet getConnection reports an SQL timeout, should you change java:comp/env to java:/comp/env?

**Hint:** No. Lookup already succeeded; inspect the pool, JDBC URL, database, network, and connection leaks.

**Question 5.** Why can a standalone Java main throw NoInitialContextException even though the exact same code works inside a Servlet?

**Hint:** A standalone JVM does not automatically inherit the per-webapp InitialContext built by Tomcat. It needs a different provider/runtime or to run inside a managed Context.

**Question 6.** After upgrading Tomcat 9 to 10.1, should javax.sql.DataSource be changed to jakarta.sql.DataSource?

**Hint:** No. javax.sql and javax.naming are Java SE/JDK APIs. Jakarta namespace shifts primarily affect Jakarta EE APIs such as Servlet and Mail.

**Question 7.** If org.postgresql.Driver cannot be found, where do you fix it?

**Hint:** Check whether the factory/pool is created by Tomcat and which classloader needs visibility to the driver; for Tomcat-managed default pools, common lib is usually the right location.

**Question 8.** Does using JNDI ResourceLink automatically enforce row-level authorization between two tenants?

**Hint:** No. You need separate DB credentials/GRANTs, service-layer authorization, and true tenant isolation; naming scope is only one layer.

## 24. Conclusion

JNDI errors in Tomcat are easily misdiagnosed because the same HTTP 500 can stem from any of several layers: missing naming context, unbound local name, wrong ResourceLink, unloadable factory/driver, failed type cast, or an existing DataSource unable to obtain a Connection from the database.

Three principles to remember:

1. **Right namespace and right Context:** apps look up resources under java:comp/env; global resources appear only when linked via a matching ResourceLink.
2. **Right active config and classloader:** check Context descriptor precedence, useNaming, library placement, and deploy/redeploy lifecycles.
3. **Right failure stage:** separate NamingException from ClassCastException and post-lookup SQLException; fix the failing layer rather than editing all configs at once.

Choosing local vs. global Resources affects not only syntax but application isolation, database permissions, availability, and blast radius. A solid runbook pins down the instance/Context, reads the root cause, tests layer by layer, and marks the incident resolved only after confirming both lookup and resource operations across **all** relevant nodes.

## 25. Official references

- Apache Tomcat 10.1 - JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 - JNDI DataSource Examples How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The GlobalNamingResources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/globalresources.html
- Apache Tomcat 10.1 - The Host Container / Automatic Deployment: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - System Properties (catalina.useNaming): https://tomcat.apache.org/tomcat-10.1-doc/config/systemprops.html
- Apache Tomcat 10.1 - Manager App How-To (List Global JNDI Resources): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Oracle Java - javax.naming.InitialContext API: https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html
- Oracle Java - javax.sql.DataSource API: https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html
- Oracle Java - Java Naming and Directory Interface: https://docs.oracle.com/javase/tutorial/jndi/
