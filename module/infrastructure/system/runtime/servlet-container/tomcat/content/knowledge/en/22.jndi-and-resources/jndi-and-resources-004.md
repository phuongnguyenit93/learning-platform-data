# JDBC Connectivity and Driver Placement

In Apache Tomcat, a Servlet application can access a database using **JDBC** in two common ways: initializing a driver/connection pool inside the WAR itself, or using a **DataSource managed by Tomcat and exposed via JNDI**. Both rely on Java's JDBC API, yet they differ in **who creates the pool, which classloader must see the JDBC driver, where the JAR is placed, and who is responsible for closing resources when the application stops**.

A very common error occurs when a WAR bundles the PostgreSQL/MySQL driver inside `WEB-INF/lib`, application code compiles cleanly, yet a JNDI `DataSource` configured in Tomcat reports **JDBC driver not found**. This error is not merely about the JAR path: the container's DataSource factory typically resides in the **Common ClassLoader** and does not automatically look down into libraries belonging solely to the Webapp ClassLoader. Understanding the boundary between `CATALINA_BASE/lib`, `CATALINA_HOME/lib`, and `WEB-INF/lib` is essential for reliable database connectivity.

This lesson walks through the full workflow: what a JDBC driver is, using `javax.sql.DataSource`, declaring JNDI Resource/ResourceLink, opening connections, handling transactions, pool sizing, TLS and credentials, classloading diagnostics, handling connection leaks, upgrading drivers, and practicing on production-like Tomcat. Application examples use Jakarta Servlet (Tomcat 10.1); on Tomcat 9, replace `jakarta.servlet` with `javax.servlet`, while `java.sql` and `javax.sql` **remain Java SE APIs**.

## 1. Objectives to master

After this lesson, learners will be able to:

1. Distinguish `Driver`, `DriverManager`, `Connection`, `DataSource`, and a connection pool.
2. Explain the role of JNDI and the `java:comp/env` namespace in Tomcat.
3. Choose the right driver placement for a **container-managed JNDI pool** vs. an **application-managed pool**.
4. Configure `<Resource>`, `<resource-ref>`, and use `InitialContext` or `@Resource`.
5. Use JDBC safely with `try-with-resources`, PreparedStatement, and transactions.
6. Assess pool size, timeouts, validation, connection leaks, and the risk of DB connection exhaustion.
7. Diagnose `NameNotFoundException`, `ClassNotFoundException`, `No suitable driver`, and pool exhaustion.
8. Design driver upgrade strategies, credentials, TLS, and redeploys aligned with the Tomcat lifecycle.

## 2. Which layer does JDBC sit at in Tomcat architecture?

JDBC is Java's standard API for applications to interact with databases via a vendor- or community-provided driver. Tomcat acts as a **servlet container**; it does not understand the native wire protocols of PostgreSQL, MySQL, or Oracle without the corresponding JDBC driver.

```mermaid
flowchart TB
    USER["HTTP client"]
    CONN["Tomcat Connector"]
    APP["Servlet / DAO<br/>orders.war"]
    JNDI["Tomcat JNDI naming context<br/>java:comp/env/jdbc/OrdersDB"]
    POOL["DataSource / connection pool<br/>Tomcat-managed"]
    DRIVER["JDBC driver<br/>PostgreSQL / MySQL / Oracle"]
    DB["Database server"]
    USER --> CONN --> APP
    APP -->|"Lookup DataSource"| JNDI --> POOL
    APP -->|"getConnection()"| POOL
    POOL --> DRIVER -->|"TCP + DB protocol"| DB
```

Distinguish two **connections**:

- HTTP client → Tomcat connection belongs to the Connector/Servlet.
- JDBC Tomcat → database connection belongs to the driver/pool.

An HTTP request may borrow one or more JDBC connections while executing and then return them to the pool. **Never hold a physical JDBC connection per HTTP session** or per WebSocket connection unless there is a specially managed requirement.

## 3. Driver, DriverManager, DataSource, and Connection

| Component | Role | Who typically supplies it? |
|---|---|---|
| `java.sql.Driver` | Understands JDBC URLs and creates connections using DB protocol | JDBC driver JAR |
| `java.sql.DriverManager` | Manages and selects registered/visible drivers when opening connections | Java SE |
| `javax.sql.DataSource` | Contract for obtaining a Connection; may use pooling | Java SE interface, implementation from Tomcat/library |
| JDBC `Connection` | Represents a logical DB session, transactions, statements | Driver or pool wrapper |
| Connection pool | Maintains/reuses connections, enforces limits and timeouts | Tomcat DBCP 2, Tomcat JDBC Pool, HikariCP, etc. |
| JNDI `Context` | Registry for applications to look up resources by name | Tomcat naming implementation |
| `PreparedStatement` | Executes parameterized SQL, separating data from SQL | JDBC API/driver |

Direct JDBC example without pooling:

```java
String jdbcUrl = "jdbc:postgresql://db.internal.example.test:5432/orders";

try (Connection connection =
        DriverManager.getConnection(jdbcUrl, username, password)) {
    // Use connection for a single task.
}
```

The snippet above only illustrates the API; it does not define `username`/`password` or secret distribution. Each `DriverManager.getConnection()` call may open a brand new DB connection; repeating that per request incurs handshake, authentication, and DB resource overhead. A pooled DataSource is usually the better choice for web applications.

## 4. What problem does JNDI solve?

**Java Naming and Directory Interface (JNDI)** lets code locate a resource via a logical name rather than knowing how to initialize the entire resource itself.

In a Tomcat application, code might only know:

```text
java:comp/env/jdbc/OrdersDB
```

While Tomcat configures the DataSource outside the code:

```text
JNDI Name                   Container Resource
java:comp/env/jdbc/OrdersDB → Pooled DataSource
                                  ↓
                             JDBC driver
                                  ↓
                             PostgreSQL
```

Benefits:

- The WAR does not need hardcoded passwords or DB hosts.
- Staging and production can run the same code with different resource configurations.
- Tomcat manages pool lifecycle per Context/Resource.
- Multiple Servlets/DAOs share one authorized DataSource.
- Operations can manage pool sizing, logging, secrets, and driver versions under shared policies.

**JNDI is not a database**, nor is a JNDI name a JDBC URL. JNDI simply gives the application a reference to a resource object such as a `DataSource`.

## 5. What scope does the java:comp/env namespace belong to?

For web applications, the standard environment namespace is:

```text
java:comp/env/
```

In our example, `jdbc/OrdersDB` is the **relative logical name** of the resource in the application environment. A full lookup is typically:

```java
DataSource ds = (DataSource)
        new InitialContext().lookup("java:comp/env/jdbc/OrdersDB");
```

Or looking up from `java:comp/env`:

```java
Context env = (Context)
        new InitialContext().lookup("java:comp/env");

DataSource ds = (DataSource) env.lookup("jdbc/OrdersDB");
```

Note:

- The name `jdbc/OrdersDB` in the Resource configuration must match the lookup name in code.
- Case, slashes, and every segment of the name must match exactly.
- A Resource in Context A does not automatically appear in Context B.
- `java:comp/env` is a container-provided namespace within the application context, not an arbitrary JNDI server on the Internet.

When running a standalone `main()` outside Tomcat or unit tests without initializing a naming context, `InitialContext` may throw `NoInitialContextException`. That is not proof the PostgreSQL driver is broken; the test program needs its own DataSource or an appropriate JNDI environment.

## 6. Configuring Resource in a Tomcat Context

A Tomcat-managed `DataSource` is usually declared via a `<Resource>` element in Context configuration. Example for PostgreSQL using the default pool based on Tomcat DBCP 2:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example.test:5432/orders"
        username="${orders.db.username}"
        password="${orders.db.password}"
        initialSize="3"
        minIdle="3"
        maxIdle="10"
        maxTotal="30"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        timeBetweenEvictionRunsMillis="30000"
        testWhileIdle="true" />
</Context>
```

Attribute breakdown:

| Attribute | Purpose |
|---|---|
| `name` | Relative JNDI name under `java:comp/env` |
| `auth="Container"` | Container is responsible for configuring/authenticating resource access per resource metadata |
| `type="javax.sql.DataSource"` | Java SE API type of the exposed object |
| `factory` | Implementation creating the DataSource for the Resource |
| `driverClassName` | JDBC driver class name that must be visible to the factory |
| `url` | JDBC URL specifying DB server, port, and database |
| `username/password` | Credentials for the pool to open DB connections |
| `maxTotal` | Limit on active and idle connections in the pool |
| `maxWaitMillis` | Maximum wait for an idle connection, in milliseconds |
| `validationQuery` | Database-specific SQL checking connection health |

**Placeholders `${orders.db.username}` and `${orders.db.password}` only work if the Tomcat instance has configured an appropriate property replacement mechanism** (system properties, `catalina.properties`, or a custom PropertySource). Never assume every environment variable is automatically substituted. Production must use a managed secret mechanism and avoid placing real passwords in Git-tracked files, readable JVM arguments, or logs.

`SELECT 1` is valid on PostgreSQL/MySQL and many DBs, though the validation query can differ by RDBMS (for example, traditional Oracle uses `SELECT 1 FROM DUAL`). Confirm driver/DB support and TLS policy before applying.

## 7. Which file should hold the Context Resource?

Several configuration locations exist with differing scopes and deployment mechanics:

| Location | Scope | Caution |
|---|---|---|
| `CATALINA_BASE/conf/context.xml` | Default config applied to Contexts per Tomcat mechanics | May accidentally provision resources to multiple apps |
| `CATALINA_BASE/conf/Catalina/localhost/orders.xml` | Context for app `/orders` on Host `localhost` | Convenient for externalizing config outside the WAR |
| `META-INF/context.xml` in WAR | Packaged with the app if policy allows | Subject to `deployXML` and deployment policies |
| `<Context>` declared in container config | Specific location/context | Manage config changes carefully; avoid duplicates |
| Server `GlobalNamingResources` | Global registry; only apps with matching links can use it | Does not appear automatically in webapp namespaces |

For example, with `orders.war` deployed on Host `localhost`, you can use:

```text
CATALINA_BASE/
  conf/
    Catalina/
      localhost/
        orders.xml          # <Context><Resource ... /></Context>
  webapps/
    orders.war
```

With externalized configuration, CI/CD or operations can change DB URLs and secrets per environment without rebuilding the application artifact. However, **never declare two separate Contexts for the same application without understanding deployment rules**: this can cause double deployment, wrong docBase selection, or unused resources.

## 8. resource-ref in WEB-INF/web.xml

The application can declare that it expects a JNDI resource named `jdbc/OrdersDB` via `<resource-ref>`:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <resource-ref>
        <description>Orders application JDBC pool</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
```

Fields that must match:

- `res-ref-name`: logical name looked up by Servlets.
- `res-type`: `javax.sql.DataSource` API, not `jakarta.sql.DataSource`.
- `res-auth`: describes container vs. application role in resource authentication.

**`resource-ref` neither creates a pool nor installs a JDBC driver.** Tomcat still needs the resource implementation and proper configuration to supply the DataSource object. Meanwhile, if Tomcat configures the Resource to allow direct lookup, code might work without the WAR declaring all metadata; nevertheless, declaring `resource-ref` keeps the application contract clear and more portable.

## 9. Java code: looking up DataSource via InitialContext

Example Servlet reading order status by ID using a JNDI DataSource and PreparedStatement. The SQL assumes a table `orders(id BIGINT, status VARCHAR)` exists.

```java
package com.example.orders;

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
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@WebServlet("/order/status")
public class OrderStatusServlet extends HttpServlet {

    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException ex) {
            throw new ServletException(
                "Required JNDI DataSource is unavailable", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, ServletException {

        long orderId;
        try {
            orderId = Long.parseLong(request.getParameter("id"));
        } catch (NumberFormatException ex) {
            response.sendError(HttpServletResponse.SC_BAD_REQUEST);
            return;
        }

        String sql = "SELECT status FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setLong(1, orderId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    response.sendError(
                        HttpServletResponse.SC_NOT_FOUND);
                    return;
                }

                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println(rs.getString("status"));
            }
        } catch (SQLException ex) {
            throw new ServletException(
                "Database query failed", ex);
        }
    }
}
```

**Security limitation of this example:** there is no check for identity, role, tenant, or order ownership. In real applications, combine principal/tenant checks with query predicates to prevent IDOR/BOLA; never let users view someone else's order simply by changing the ID.

Resource-wise, each request borrows a Connection and returns it to the pool via `close()` inside `try-with-resources`, even if an SQL error occurs or 404 is returned.

## 10. @Resource: injection instead of InitialContext.lookup()

For container-managed components, injection can be declared:

```java
import jakarta.annotation.Resource;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

import javax.sql.DataSource;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {

    @Resource(name = "jdbc/OrdersDB")
    private DataSource ordersDataSource;

    // Once injected by container, call getConnection().
}
```

This is a declarative approach reducing manual JNDI lookup code. Still, distinguish:

- `jakarta.annotation.Resource` belongs to Jakarta Annotations on Tomcat 10+.
- `javax.sql.DataSource` remains in Java SE.
- Injection applies to classes/components instantiated and supported by the container; **it does not work by default** if the app manually calls `new OrdersServlet()`.
- The Resource still must be declared, named, and provisioned properly.
- If the app uses its own DI framework like Spring, verify whether the framework reads JNDI, creates its own DataSource, or injects beans using its own mechanism.

Stick to one consistent pattern across the project to avoid two DataSources representing the same thing with conflicting configurations.

## 11. How does a connection pool work?

A pool normally maintains a set of pre-opened **physical database connections** and lends logical connection handles to application code.

```mermaid
sequenceDiagram
    participant S as Servlet / DAO
    participant P as DataSource Pool
    participant D as Database
    S->>P: getConnection()
    alt Valid idle connection available
        P-->>S: Logical connection handle
    else Pool below limit
        P->>D: Open physical DB connection
        D-->>P: New connection
        P-->>S: Logical connection handle
    else Pool at limit
        P->>P: Wait for returned connection
        P-->>S: Connection or timeout/exception
    end
    S->>D: SQL over connection
    S->>P: connection.close()
    P->>P: Return handle/connection to pool
```

When a DataSource is pooled, `Connection.close()` usually **returns the logical connection to the pool** rather than closing the physical database socket every time. The container/pool decides when to keep, validate, discard, or recreate physical connections.

Design rules:

- `DataSource` can be shared across Servlets/DAOs per the pool's contract.
- **Never share a single `Connection` concurrently across multiple requests/threads.**
- Borrow connections as late as practical and return them as early as possible.
- Never store connections in `HttpSession`, static fields, or WebSocket sessions.
- Properly close `ResultSet`, `Statement`, and `Connection` after work completes.
- Never close the entire container-managed DataSource at the end of **a single request**.

## 12. Where should the driver JAR live? Decision rules

In Tomcat, the two most frequently asked locations are:

```text
CATALINA_BASE/lib/postgresql-driver.jar
CATALINA_HOME/lib/postgresql-driver.jar

or

orders.war/WEB-INF/lib/postgresql-driver.jar
```

**Practical rules:**

| Who manages the connections/pool? | Where are factory/driver loaded? | Typical right place for JDBC driver |
|---|---|---|
| Tomcat JNDI Resource using container pool factory | Tomcat Common ClassLoader | `CATALINA_BASE/lib` or `CATALINA_HOME/lib` per policy |
| App manages HikariCP/DBCP inside WAR | Webapp ClassLoader | `WEB-INF/lib` |
| App uses `DriverManager` directly | Depends on defining/caller loader and registration | Typically `WEB-INF/lib` if wholly app-managed |
| Multiple WARs share one container Resource | Common and JNDI Resource/ResourceLink | Driver in Common, watch pool and tenant boundaries |
| Two WARs require different driver versions | Inspect pool ownership | Separate app-managed dependencies or separate Tomcat instances |

Tomcat's default Common loader typically scans `CATALINA_BASE/lib` and `CATALINA_HOME/lib` according to `common.loader` in `catalina.properties`. Always inspect the actual instance configuration rather than guessing from directory names if Common loader was customized.

**Never place the driver in both Common and the WAR just to "be safe".** Duplicate JARs complicate diagnostics, increase class identity/version conflict risks, and cause leaks on redeploy.

## 13. Why can't Tomcat's factory see a driver inside the WAR?

Tomcat uses multiple classloaders with separate scopes:

```mermaid
flowchart TB
    JAVA["Java platform<br/>java.sql / javax.sql"]
    SYSTEM["System ClassLoader"]
    COMMON["Common ClassLoader<br/>Tomcat DBCP factory + shared driver"]
    WEB1["Webapp /orders<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp /billing<br/>WEB-INF/classes + WEB-INF/lib"]
    DB["PostgreSQL"]
    JAVA --> SYSTEM --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
    COMMON -->|"Factory loads Driver"| DB
    WEB1 -. "Does not make its JARs visible in Common" .-> COMMON
```

A parent classloader cannot automatically see classes located solely in a child classloader. When a JNDI DataSource is instantiated by a factory in Common, the factory needs to load `org.postgresql.Driver` using a classloader visible to it. If the JAR sits solely in `orders.war/WEB-INF/lib`, the Common-side factory may report a missing driver.

Inside a Servlet, running:

```java
Class.forName("org.postgresql.Driver");
```

and seeing it succeed **does not prove** the driver is visible to the container pool factory. The Servlet may use the Webapp ClassLoader while the factory uses the Common ClassLoader. Always verify the classloader of the **party that actually loads the driver**.

## 14. Choosing CATALINA_BASE/lib vs. CATALINA_HOME/lib

Tomcat allows separating the installation from each instance:

- `CATALINA_HOME`: Tomcat installation containing `bin`, `lib`, and shared binaries.
- `CATALINA_BASE`: instance-specific data/config, including `conf`, `webapps`, `logs`, and optionally `lib`.

When multiple instances share one installation, placing the driver in:

```text
/opt/tomcat/                   CATALINA_HOME
  lib/                         Shared Tomcat JARs

/srv/tomcat-orders/            CATALINA_BASE for orders
  lib/postgresql-driver.jar    JDBC driver for this instance
  conf/
  webapps/
```

helps manage versions per instance and prevents driver upgrades from simultaneously impacting every BASE sharing HOME.

However, some distributions, Docker images, or OS packages use different layouts. Decisions must be grounded in the **Common loader config** and your organization's deployment workflow. Simply copying a file into `CATALINA_BASE/lib` does not ensure a running JVM discovers the new JAR: **a Tomcat instance restart is normally required so the Common loader reloads the new classpath**.

Never swap a JAR in a running Common directory expecting active DataSources to switch versions automatically.

## 15. Which JDBC API to use on Tomcat 9, 10, and 11?

A frequent source of confusion is Tomcat 10 moving the Servlet namespace from `javax.servlet` to `jakarta.servlet`.

| API | Tomcat 9 | Tomcat 10.1/11 |
|---|---|---|
| Servlet | `javax.servlet.*` | `jakarta.servlet.*` |
| WebSocket | `javax.websocket.*` | `jakarta.websocket.*` |
| JDBC Connection/Statement | `java.sql.*` | **Still `java.sql.*`** |
| DataSource / pooling interface | `javax.sql.DataSource` | **Still `javax.sql.DataSource`** |
| JNDI InitialContext | `javax.naming.InitialContext` | **Still `javax.naming.InitialContext`** |

Valid imports on Tomcat 10.1:

```java
import jakarta.servlet.http.HttpServlet;
import javax.naming.InitialContext;
import javax.sql.DataSource;
import java.sql.Connection;
```

Do not rename interfaces to `jakarta.sql.DataSource` or `jakarta.naming.InitialContext`, because those are not the namespaces of those Java SE APIs. Modern JDBC drivers must also be compatible with the running JDK and database version; upgrading Tomcat alone does not guarantee every driver version fits.

## 16. Automatic JDBC driver registration via Service Provider Interface

Many modern JDBC drivers support `ServiceLoader` discovery via a descriptor inside the JAR:

```text
META-INF/services/java.sql.Driver
```

For example, the descriptor may list the implementation class name:

```text
org.postgresql.Driver
```

Java's `DriverManager` supports discovering visible drivers via Java's Service Provider mechanism and registering/initializing them accordingly. Yet this **does not remove classloader boundaries**:

- A driver in the Webapp ClassLoader is not automatically visible to a factory in Common.
- `DriverManager` and `ServiceLoader` can be affected by initialization timing, TCCL, and caller classloader.
- Self-registered drivers may still need cleanup when a Webapp stops if managed separately by the app.

Do not use "JDBC 4 auto-discovers drivers" as an excuse to ignore JAR placement. When Tomcat manages the JNDI DataSource, place the driver in the classloader visible to the **pool factory**, following your chosen deployment model.

## 17. How do Tomcat DBCP 2 and Tomcat JDBC Pool differ?

Tomcat can bundle or support multiple DataSource/pool implementations:

| Pool implementation | Typical factory | Notes |
|---|---|---|
| Tomcat DBCP 2 (repackaged Apache Commons DBCP) | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | Common choice in Tomcat distributions |
| Tomcat JDBC Pool | `org.apache.tomcat.jdbc.pool.DataSourceFactory` | Requires `tomcat-jdbc` artifact available per distribution |
| HikariCP in WAR | Framework/app creates `HikariDataSource` | Not Tomcat's default Resource factory |
| Custom DataSource factory | Organization-provided class | Must inspect loader, lifecycle, properties, and security |

Pool properties differ:

- DBCP 2 typically uses `maxTotal`, `maxIdle`, `minIdle`, `maxWaitMillis`.
- Tomcat JDBC Pool typically uses `maxActive` and corresponding attributes for that implementation.
- HikariCP uses `maximumPoolSize`, `connectionTimeout`, `idleTimeout`, etc.

Do not copy one pool's entire attribute set to another factory assuming they remain active. In particular, `maxActive` and `maxTotal` are not interchangeable names.

## 18. Application-managed pool: when a driver in WEB-INF/lib is right

Sometimes an application does not use a container-created JNDI DataSource. For example, a WAR configures HikariCP via a framework, fetches URL/credentials from a secret manager, and manages bean lifecycles itself.

```mermaid
flowchart LR
    APP["orders.war"]
    FRAME["Framework / HikariCP<br/>in WEB-INF/lib"]
    DRIVER["JDBC driver<br/>in WEB-INF/lib"]
    DB["Database"]
    APP --> FRAME --> DRIVER --> DB
```

In this model, `WEB-INF/lib` is the natural place to package the driver alongside the application. The advantage is that each WAR can pin its own driver version; the drawback is that the application must configure the pool, close the pool, coordinate versions, and handle redeploy leaks itself.

Conceptual Gradle dependency example:

```kotlin
dependencies {
    // Only when the application manages its own JDBC driver/pool.
    runtimeOnly("org.postgresql:postgresql:VERSION_APPROVED")
}
```

`VERSION_APPROVED` is a placeholder to replace with a compatibility- and security-vetted version; it is not a literal valid Gradle version.

**When using container-managed JNDI DBCP**, there is normally no need to package the runtime driver in the WAR. If code uses only `javax.sql.DataSource` and `java.sql`, the application might not even need a compile dependency on the vendor driver. If code directly references PostgreSQL/MySQL vendor classes, design compile scope and runtime ownership carefully to avoid accidentally bundling duplicate drivers inside the WAR.

## 19. GlobalNamingResources and ResourceLink

Beyond per-Context Resources, Tomcat has a global registry in `<GlobalNamingResources>`. Web applications **cannot access** a global resource solely by its global name; using it through the environment naming context requires an appropriate `ResourceLink`.

Example global resource declaration under `Server`:

```xml
<GlobalNamingResources>
    <Resource
        name="sharedOrdersDatabase"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example.test:5432/orders"
        username="${orders.db.username}"
        password="${orders.db.password}"
        maxTotal="30"
        maxWaitMillis="10000" />
</GlobalNamingResources>
```

Link inside the authorized Context:

```xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="sharedOrdersDatabase"
        type="javax.sql.DataSource" />
</Context>
```

Application code continues looking up:

```java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
```

Remember **global resources have shared scope**: multiple applications can point to the same object/pool and DB credentials. This helps reuse configuration, yet increases the risk of crossing tenant boundaries, sharing overly broad credentials, and pool contention across multiple WARs.

Never create a ResourceLink to another application's data merely because they run on the same Tomcat. Manage DB privileges and resource ownership by application and data classification.

## 20. Pool sizing: maxTotal is not concurrent HTTP requests

Suppose a Tomcat instance has a pool:

```text
maxTotal = 30
maxIdle  = 10
minIdle  = 3
maxWaitMillis = 10000
```

This **does not** mean Tomcat handles at most 30 concurrent HTTP requests; one request might not touch the DB, while another might use multiple Connections or hold a connection longer.

General meaning:

- `maxTotal=30`: upper limit on total connections managed by the pool, not just idle ones.
- `maxIdle=10`: maximum idle connections kept according to pool policy.
- `minIdle=3`: target/minimum idle connections per pool mechanics, not a guarantee they are always ready at every instant.
- `maxWaitMillis=10000`: requests borrowing a connection may wait; exceeding the limit can throw an exception.

With three Tomcat nodes, each capped at 30, the database could see **up to roughly 90 connections** from this pool group alone, before counting admin jobs, migrations, reporting, replicas, or other services.

```text
Potential DB connections ≈
    Tomcat instances × maxTotal per pool
  + connections from other apps/consumers
```

If each node has multiple DataSources, sum the limits of **every pool**. Choose pool sizes based on DB `max_connections`, CPU/IO, query latency, transaction duration, and actual load; raising the pool size will not fix slow queries.

## 21. Connection validation and stale connections

The database can close idle connections due to network resets, server restarts, firewall timeouts, or DB policies. The pool must detect broken connections before handing them to a Servlet.

Common DBCP 2 attributes:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal.example.test:5432/orders"
    username="${orders.db.username}"
    password="${orders.db.password}"
    maxTotal="30"
    maxWaitMillis="10000"
    testOnBorrow="true"
    validationQuery="SELECT 1"
    validationQueryTimeout="3"
    testWhileIdle="true"
    timeBetweenEvictionRunsMillis="30000" />
```

Verify which attributes are supported on your specific DBCP/Tomcat release. Avoid turning on every check at high frequency when the DB is under heavy load: validating on every borrow can add round trips and increase latency.

Some pools/drivers can use `Connection.isValid(timeout)` instead of SQL validation depending on configuration. Which is better depends on the DB driver, connection reliability, and acceptable overhead.

**Do not equate validation success with guaranteed transaction/business query success.** A connection can break right after validation; code must still handle `SQLException` and perform controlled retries for appropriate operations.

## 22. JDBC transactions, autoCommit, and returning connections to the pool

By default, a JDBC Connection normally has `autoCommit=true` unless configured otherwise. For multi-statement atomic operations, the application can disable auto-commit and explicitly commit/rollback.

Example DAO updating an inventory quantity (illustrative, without full concurrency control):

```java
public void updateStock(DataSource dataSource, long productId,
                        int delta) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        boolean oldAutoCommit = connection.getAutoCommit();

        try {
            connection.setAutoCommit(false);

            try (PreparedStatement statement =
                    connection.prepareStatement(
                      "UPDATE inventory SET quantity = quantity + ? "
                    + "WHERE product_id = ?")) {

                statement.setInt(1, delta);
                statement.setLong(2, productId);

                int changed = statement.executeUpdate();
                if (changed != 1) {
                    throw new SQLException("Unexpected row count");
                }
            }

            connection.commit();
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback();
            } catch (SQLException rollbackEx) {
                ex.addSuppressed(rollbackEx);
            }
            throw ex;
        } finally {
            try {
                connection.setAutoCommit(oldAutoCommit);
            } catch (SQLException resetEx) {
                // Pool/connection may be broken: propagate to caller.
                throw resetEx;
            }
        }
    }
}
```

This example clarifies lifecycle yet needs adjustment for real transaction policies. **Never rely on this simple template alone to enforce inventory business invariants**: you need locking/queuing/non-negative checks and proper isolation. In production code, use a proven transaction manager/framework when appropriate, and avoid letting session-state reset errors mask the original transaction failure.

A physical connection reused by a pool can carry session state such as autoCommit, isolation, readOnly, and session variables. The pool needs proper reset configuration/behavior, and the application should not leave session state altered indefinitely.

## 23. PreparedStatement and SQL injection

Whether using JNDI or a dedicated pool, **SQL injection** remains the application code's responsibility. Never concatenate request values into SQL:

```java
// Unsafe - solely to illustrate the flaw.
String sql = "SELECT * FROM orders WHERE code = '"
        + request.getParameter("code") + "'";
```

Use bind parameters:

```java
String sql = "SELECT id, status FROM orders WHERE code = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(sql)) {

    statement.setString(1, request.getParameter("code"));

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Apply ownership/tenant checks before returning data.
        }
    }
}
```

PreparedStatement does not replace validation or authorization. Dynamic table/column names and SQL identifiers generally cannot be bound with question marks like regular data; use allowlists for SQL structure choices.

Never grant DDL or database admin privileges to the runtime account simply to work around a query permission error.

## 24. Credential security and TLS on JDBC connections

The Tomcat → DB path is a separate network connection from browser → Tomcat. HTTPS at the Connector **does not encrypt JDBC traffic**. Evaluate TLS for the DB according to driver and policy.

Example PostgreSQL URL requiring server certificate and hostname verification:

```text
jdbc:postgresql://db.internal.example.test:5432/orders?sslmode=verify-full
```

`sslmode=verify-full` is specific to the PostgreSQL JDBC driver; do not copy it verbatim to MySQL, SQL Server, or Oracle. To connect successfully, the client must have appropriate CA/trust material and the certificate hostname must match DNS. How CA, keystore/truststore, or certificate files are configured varies by driver/JDK/version.

Production rules:

1. Provision DB credentials with **least privilege** by schema/table and app role.
2. Never hardcode usernames/passwords in Java source or WARs.
3. Use a secret manager, protected config, or operations-managed PropertySource.
4. Restrict secret read permissions strictly to the Tomcat runtime user and authorized groups.
5. Configure TLS/mTLS if your threat model or policy requires it.
6. Never disable hostname/certificate verification to work around PKIX errors.
7. Rotate credentials/drivers/certificates on a schedule with a pool reload/restart plan.
8. Never write JDBC URLs with passwords, `Connection` properties, or sensitive exceptions to public logs.

If Tomcat hosts multiple WARs sharing a global Resource and DB credentials, a vulnerability in one WAR can expose DB permissions used by another WAR. Split pools/credentials per application when isolation is needed.

## 25. Filesystem permissions and driver placement in production

When Tomcat runs under an unprivileged service user, driver JARs in Common must be **readable by Tomcat** yet should not be **writable by Tomcat**.

Linux example (illustrative commands; verify paths/owners in staging first):

```bash
# Admin/deployer manages the driver file.
sudo chown root:tomcat \
  /srv/tomcat-orders/lib/postgresql-driver.jar
sudo chmod 0640 \
  /srv/tomcat-orders/lib/postgresql-driver.jar

# Service account must be able to read the JAR.
sudo -u tomcat test -r \
  /srv/tomcat-orders/lib/postgresql-driver.jar

# Runtime account should not have permission to replace the JAR.
sudo -u tomcat test ! -w \
  /srv/tomcat-orders/lib/postgresql-driver.jar
```

Parent directory traverse permissions, service owner/group, and ACLs must align. Never use `chmod 777`. If the driver lives in `CATALINA_HOME/lib` shared across instances, upgrading the driver requires assessing impact across all instances sharing that installation.

In Docker/Kubernetes, if the image contains the driver, prefer immutable image versions/digests. If mounting the JAR at runtime, ensure the classpath/Common loader sees the JAR before the JVM starts and that the volume is not writable by the application unnecessarily.

## 26. Lifecycle: pool creation, redeploy, and releasing JDBC drivers

Resources have different lifecycles:

| Resource | Typical owner | When to clean up |
|---|---|---|
| Tomcat JNDI Context Resource | Tomcat/container per Context scope | When Resource/Context/instance stops per container mechanics |
| Driver in Common loader | Tomcat instance | When restarting/stopping instance or replacing installation |
| Driver in `WEB-INF/lib` | WAR/Webapp ClassLoader | On Context undeploy; avoid references outside Context |
| App-managed HikariCP | Application/framework lifecycle | When application context stops |
| Borrowed JDBC Connection | Calling/transaction code | Returned to pool in `close()` |
| PreparedStatement/ResultSet | Query code | Closed in scope, usually try-with-resources |

Risks on redeploy:

- Application background threads holding a `Connection` or provider loaded by the Webapp ClassLoader.
- Unclosed app-managed pools keeping sockets and the classloader alive.
- JDBC drivers self-registered with `DriverManager` yet not properly deregistered.
- JNDI DataSource cached in a singleton/Common cache of the wrong scope.
- `ThreadLocal` holding objects whose classes came from the old WAR.

Tomcat has mechanisms to detect/mitigate certain resource leaks on undeploy, yet you should not rely solely on container warnings to clean up application-created pools.

With a container-managed DataSource, **never invoke internal pool shutdown methods from Servlet requests**. With an app-managed pool, use `@PreDestroy`, listeners, or framework lifecycle hooks to close the DataSource exactly once when the application stops.

## 27. Diagnose JNDI lookup before diagnosing the JDBC driver

If code fails with:

```text
javax.naming.NameNotFoundException:
Name [jdbc/OrdersDB] is not bound in this Context
```

check **JNDI binding** first, not the driver version:

1. Does `Resource.name` match `jdbc/OrdersDB`?
2. Does lookup code use `java:comp/env/jdbc/OrdersDB`?
3. Was the Context XML loaded for the right application/Host?
4. Are there multiple WARs or a different Context path than expected?
5. If using GlobalNamingResources, is there a `ResourceLink`?
6. Were there XML parsing or Resource factory startup errors?
7. Does `resource-ref` match and is the app actually running inside Tomcat?

Example type verification snippet, **for use only in authorized diagnostic environments**:

```java
Object resource = new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");

if (!(resource instanceof DataSource)) {
    throw new IllegalStateException(
        "JNDI resource is not a DataSource");
}
```

If lookup succeeds yet `getConnection()` fails, move on to the pool/driver/network/database layer. Separating these two steps avoids editing the wrong configuration.

## 28. Diagnosing driver classloading

Common messages:

```text
ClassNotFoundException: org.postgresql.Driver
NoClassDefFoundError: org/postgresql/Driver
SQLException: No suitable driver
```

Verify:

- Does the JAR actually exist in `CATALINA_BASE/lib` or `CATALINA_HOME/lib`?
- Does the instance's Common loader scan that path (`common.loader`)?
- Does the driver JAR contain the class in the expected package?
- Was Tomcat **restarted** after adding the JAR to Common?
- Is the pool factory loaded by Common and able to see the driver JAR?
- Are multiple driver versions in Common and the WAR causing confusion?
- Is the JDK/runtime version compatible with the driver's bytecode?
- Does the driver vendor match the JDBC URL (e.g., PostgreSQL driver with `jdbc:postgresql:`)?

Artifact inspection tools:

```bash
jar tf /srv/tomcat-orders/lib/postgresql-driver.jar \
  | grep 'org/postgresql/Driver.class'

jar tf /srv/tomcat-orders/lib/postgresql-driver.jar \
  | grep 'META-INF/services/java.sql.Driver'
```

On Windows, use `jar tf` and filter with PowerShell `Select-String` instead of `grep`. The JAR filename is illustrative; many JDBC drivers use different names.

You can print a class's defining loader in WAR debug code:

```java
Class<?> driver = Class.forName("org.postgresql.Driver");

System.out.println("Driver class loader: " +
        driver.getClassLoader());

System.out.println("Driver code source: " +
        driver.getProtectionDomain().getCodeSource());
```

**Note:** this output shows which loader the WAR code used, not whether the Common pool factory sees the driver. To verify the factory, inspect Tomcat startup logs, DataSource creation stack traces, and bounded classloading traces.

## 29. Diagnosing network connectivity and database credentials

Once the driver loads, the pool must reach the database. Common failure classes:

| Symptom | Common cause | How to check |
|---|---|---|
| `Connection refused` | DB not listening or wrong host/port | DB service, DNS, firewall, port listener |
| `Connect timed out` | Route/firewall, network policy, or unresponsive DB | Network path from the **Tomcat host** |
| Authentication failed | Wrong username/password or mismatched DB auth policy | Secret source, DB account, DB audit |
| Database does not exist | Wrong database name in URL | JDBC URL and database list |
| PKIX/SSL handshake failed | Mismatched CA, hostname, TLS policy | Driver TLS config, CA/truststore, certificate |
| Permission denied on query | DB role lacks SELECT/UPDATE/... | DB grants, actual schema/tables |
| Too many connections | DB exceeded connection capacity | Pools × nodes and other connections |
| No suitable driver | Driver unregistered/invisible or unsupported URL | JAR, classloader, DriverManager, URL |
| NameNotFoundException | JNDI resource not bound | Context config/ResourceLink |
| SQLTransientConnectionException waiting too long | Pool exhausted or slow DB connection creation | Pool active/idle/wait metrics, query latency |

Check DNS/network from **where Tomcat actually runs** (host or pod), not just an operator's laptop. PowerShell/Linux tools and DB clients must comply with security policies; avoid passing passwords directly on command lines or in script history.

## 30. Pool exhaustion and connection leaks

A pool hitting `maxTotal` forces new requests to wait. If wait time exceeds `maxWaitMillis`, the application receives an exception even while the database remains up.

Common causes:

- Code forgets `close()` on an exception path.
- Transactions hold connections across remote API/network calls.
- Queries lack indexes or suffer lock contention.
- Pool size is too small for concurrent DB operations.
- DB is slow or resource-saturated.
- Traffic bursts exceed capacity.
- Multiple pools on the same DB push total connections over the limit.

Diagram:

```mermaid
flowchart TD
    REQ["Multiple HTTP requests"]
    POOL["JDBC pool maxTotal=30"]
    ACTIVE["30 connections borrowed"]
    WAIT["New requests wait in queue"]
    RELEASE{"Connection returned within maxWait?"}
    OK["Connection borrowed"]
    FAIL["Timeout / SQLException"]
    REQ --> POOL --> ACTIVE --> WAIT --> RELEASE
    RELEASE -->|"Yes"| OK
    RELEASE -->|"No"| FAIL
```

Investigate in order:

1. Measure pool active/idle/waiters.
2. Observe DB active queries, locks, transaction durations, and slow queries.
3. Find code paths missing try-with-resources.
4. Check whether sessions/async tasks hold connections beyond reasonable processing durations.
5. Evaluate pool limits across **all nodes**, not a single JVM.
6. Throttle load, optimize queries, or tune pool sizing based on measurements.

Never assume raising `maxTotal` from 30 to 300 is the right fix: it can overload the DB faster and degrade latency across the entire system.

## 31. Leak detection and removeAbandoned: risky diagnostic tools

DBCP 2 provides mechanisms to detect and reclaim connections held too long, such as `removeAbandonedOnBorrow`, `removeAbandonedOnMaintenance`, `removeAbandonedTimeout`, and `logAbandoned` depending on version.

Example **for staging experiments only**:

```xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal.example.test:5432/orders"
    username="${orders.db.username}"
    password="${orders.db.password}"
    maxTotal="30"
    removeAbandonedOnBorrow="true"
    removeAbandonedTimeout="120"
    logAbandoned="true" />
```

Considerations:

- A long-held connection **is not necessarily leaked**; it could be a legitimate report/query/transaction.
- Forcibly reclaiming a connection mid-transaction can corrupt business work.
- Logging stack traces on borrow adds overhead and can bloat logs.
- Pool attributes/defaults can change across versions.
- The real fix remains correcting code lifecycles, transactions, and load limits.

In production, favor metrics, thread dumps, slow query logs, and scoped instrumentation. Enable abandoned reclamation only after understanding its impact on transaction semantics.

## 32. Health checks and readiness for JDBC connections

A container can be alive while the database is unreachable. Distinguish:

- **Liveness:** is the process/application healthy enough not to need a restart?
- **Readiness:** should this node accept DB-dependent requests right now?
- **Dependency health:** can the database currently open a connection and run a lightweight check?

Example JDBC connection check:

```java
public boolean databaseAvailable(DataSource dataSource) {
    try (Connection connection = dataSource.getConnection()) {
        // isValid takes a timeout in seconds.
        return connection.isValid(2);
    } catch (SQLException ex) {
        return false;
    }
}
```

Never use a heavy DB query as a liveness check every few seconds: during a brief DB blip, hordes of Tomcat nodes restarting simultaneously can worsen the outage. Readiness can evaluate the DB dependency per policy, but requires timeouts, result caching, bounded frequency, and circuit breaking.

A passing `isValid()` does not guarantee all SQL permissions and business queries work. To test SQL privileges, use staging tests or constrained synthetic transactions rather than turning health endpoints into mutating queries.

## 33. Deploying and upgrading JDBC driver versions

For a container-managed JNDI DataSource, follow these steps to upgrade the driver:

1. Confirm Tomcat version, JDK version, DB engine/version, and current JDBC driver.
2. Check compatibility matrices and CVE/patch policies for the new driver.
3. Inventory every DataSource/Resource sharing the driver in the same Common loader.
4. Obtain the checksum/signature-verified driver JAR per procedure.
5. Place the JAR in staging at the confirmed Common path.
6. Remove obsolete/duplicate JARs; avoid multiple versions running together ambiguously.
7. Restart staging so the Common loader picks up the new JAR.
8. Verify JNDI lookup, connection borrow, TLS, transactions, queries, and pool validation.
9. Test load, long-running transactions, DB failover, and timeouts.
10. Roll out via rolling/canary deployment across multiple Tomcat nodes.
11. Watch pool metrics, DB logs, and SQL/handshake errors after rollout.
12. Keep an artifact/rollback plan for the driver, Context config, and JDK if needed.

If the driver resides inside the WAR and the pool is app-owned, upgrades follow WAR rebuild/redeploy. If the driver lives in Common, updating it can affect multiple WARs **in the same instance**; per-app version pinning is no longer independent.

Avoid overwriting a driver JAR while Tomcat is actively using it without a restart/rollback plan, as loaded classes and disk files can drift out of sync operationally.

## 34. Step-by-step lab: PostgreSQL JNDI DataSource

**Goal:** prove JAR placement determines whether the factory can load the driver, while verifying the flow JNDI → pool → database.

### Part A: environment setup

1. Prepare staging Tomcat, compatible JDK, test PostgreSQL instance, and a simple schema/table.
2. Create a DB account with least privilege on the test table; configure environment secrets.
3. Confirm `CATALINA_BASE`, `CATALINA_HOME`, and Common loader config.
4. Place the approved JDBC driver JAR in `CATALINA_BASE/lib`.
5. Configure `orders.xml` with the JNDI Resource from Section 6, applying real CA/TLS policy if DB traffic crosses a network.
6. Add `resource-ref` in the WAR and deploy the lookup Servlet from Section 9.
7. Restart Tomcat and monitor Catalina logs during Resource initialization.

### Part B: verify success

8. Request `/orders/order/status?id=1` against prepared test data; confirm JDBC returns the record.
9. Check pool metrics if exposed via JMX/appropriate monitoring.
10. Send multiple valid requests; confirm the pool reuses connections instead of opening new ones endlessly.
11. Stop/restart the DB in an authorized environment and watch errors and validation/recovery.
12. Query a non-existent ID and a malformed ID; distinguish 404/400 from DB errors.

### Part C: controlled classloader error reproduction

13. On staging, **remove the driver from Common** after backing up and stopping Tomcat, leaving the driver solely inside the WAR's `WEB-INF/lib`.
14. Start Tomcat and observe the container pool factory; depending on init timing, errors may appear during Resource creation or on the first connection borrow.
15. Correlate `ClassNotFoundException`, `No suitable driver`, and stack traces with JAR placement.
16. Restore the driver to Common, remove unnecessary duplicates, restart, and confirm connectivity returns.
17. Document the app classloader, pool factory, and JAR loading scope conclusions.

### Part D: wrap up

18. Try lowering `maxTotal` on staging and applying bounded load to observe waits/timeouts.
19. Verify code uses try-with-resources so active connections do not grow indefinitely.
20. Restore staging config, clean up unneeded test resources, and report artifacts/versions/owners.

**Never perform DB-disruptive tests, delete JARs, or alter secrets on production.** Such actions belong only in authorized environments with non-sensitive data and rollback plans.

## 35. Production checklist: JDBC and driver placement

- [ ] Clearly identified **who owns the connection pool**: Tomcat JNDI vs. application-managed.
- [ ] If a Tomcat factory creates the JNDI DataSource, the driver sits in a Common loader visible to the factory.
- [ ] If the WAR owns the pool, the driver can live in `WEB-INF/lib` and must be cleaned up on redeploy.
- [ ] Avoid packaging duplicate drivers in Common and WAR without a verified reason.
- [ ] Decide between `CATALINA_BASE/lib` and `CATALINA_HOME/lib` based on instance lifecycle.
- [ ] `Resource.name`, `resource-ref`, and `java:comp/env` declared properly.
- [ ] Do not confuse `javax.sql.DataSource` with the new Jakarta Servlet namespace.
- [ ] Right DBCP 2 / Tomcat JDBC Pool factory chosen without mixing pool attributes.
- [ ] JDBC URL, driverClassName, port, and DB name verified.
- [ ] Least-privilege DB credentials pulled from a managed secret/property source.
- [ ] Database connection TLS and hostname/certificate verification configured per driver.
- [ ] `maxTotal` sized based on node count and DB connection limits.
- [ ] `maxWaitMillis`, validation, and idle/eviction configured for real needs.
- [ ] Every Connection/Statement/ResultSet closed via try-with-resources.
- [ ] Never store Connections in HttpSession, singletons, or unmanaged background tasks.
- [ ] SQL uses PreparedStatement; role, owner, and tenant checks enforced in business logic.
- [ ] Explicit transaction commit/rollback; never hold connections across long network calls.
- [ ] Metrics cover active/idle/waiters, query latency, timeouts, and DB connections.
- [ ] Do not use `removeAbandoned` indiscriminately on long transactions.
- [ ] Distinguish JNDI binding, driver classloading, pool exhaustion, and DB network errors.
- [ ] Sensible readiness/liveness without triggering restart storms during brief DB blips.
- [ ] Driver JAR read-only to the runtime account; never drop or swap JARs casually.
- [ ] Restart/rolling rollout planned when changing drivers in Common.
- [ ] Tested redeploy, DB restart, TLS failure, credential rotation, and pool exhaustion.
- [ ] Never log passwords, tokens, JDBC secrets, or personal data in connection errors.

**JNDI lets applications access a DataSource by logical name, yet whether the JDBC driver works depends on the classloader of whichever party creates the connection.** For a Tomcat-managed `DataSource`, the JDBC driver normally belongs in the **Common ClassLoader** (`CATALINA_BASE/lib` or `CATALINA_HOME/lib`); for a WAR-managed pool, `WEB-INF/lib` is usually right. Distinguishing ownership, JAR placement, and pool lifecycle prevents `No suitable driver` errors, connection exhaustion, and memory leaks in production Tomcat.
