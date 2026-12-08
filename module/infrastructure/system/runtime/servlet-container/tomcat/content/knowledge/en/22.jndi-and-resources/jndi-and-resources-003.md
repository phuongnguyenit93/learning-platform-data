# Declaring a DataSource in Context

A Java web application usually needs to connect to a database to process orders, manage accounts, or store business session state. If every Servlet calls `DriverManager.getConnection()` directly and keeps usernames/passwords in source code, the application easily runs into problems: expensive connection creation, too many concurrent connections, difficulty changing deployment environments, credential leaks, and poor pool observability.

**Apache Tomcat** supports declaring a JDBC `DataSource` resource at the **Context** level, placing that resource into each web application's **JNDI naming environment**. The application simply looks up a logical name such as `java:comp/env/jdbc/OrdersDB` to obtain a connection pool initialized and managed by the container for the application lifecycle.

This lesson belongs to the **JNDI and Resources** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, focused on learning Tomcat architecture and operations as a servlet container: from Connectors, Servlet lifecycle, classloaders, and WAR deployment to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting. The focus here is **declaring a DataSource in Context** properly, consuming it via standard APIs, choosing the right pool, securing login credentials, and investigating errors in real deployment environments.

## 1. Learning outcomes

After this lesson, the reader will be able to:

1. Distinguish `javax.sql.DataSource`, JDBC drivers, connection pools, JNDI, and Tomcat Context.
2. Explain how `<Resource>` in `<Context>` maps to a `java:comp/env/jdbc/...` name.
3. Create a DataSource configuration with Tomcat DBCP 2 in the right WAR Context.
4. Declare `<resource-ref>` in `WEB-INF/web.xml` and perform lookups using a Java/Jakarta Servlet.
5. Know when the JDBC driver belongs in `$CATALINA_BASE/lib` instead of `WEB-INF/lib`.
6. Distinguish Tomcat DBCP 2 from Tomcat JDBC Pool without mixing attributes between the two factories.
7. Explain Context resource scope and how it differs from `GlobalNamingResources` / `ResourceLink`.
8. Design reasonable pool sizing, timeouts, validation, and lifecycles.
9. Diagnose `NameNotFoundException`, driver errors, database authentication issues, and pool exhaustion.
10. Operate safely with credential management, TLS, logging, metrics, and readiness checks.

## 2. Five easily confused concepts

| Concept | Nature | Role when Tomcat accesses a database |
|---|---|---|
| **JDBC driver** | Library implementing JDBC for a specific database | For example `org.postgresql.Driver` speaks the PostgreSQL wire protocol |
| **Connection** | A session/link to the database | Used to run SQL, transactions, and fetch results |
| **DataSource** | Java API that supplies connections | Application calls `getConnection()` |
| **Connection pool** | Manager that reuses connections | Caps total connections, handles wait queues, validation, eviction |
| **JNDI** | Naming/directory API to locate objects by name | Application looks up `java:comp/env/jdbc/OrdersDB` |

Across Java SE/EE/Jakarta EE, the `DataSource` interface lives in the **`javax.sql.DataSource`** package. This package name stays `javax.sql` even when Servlets use `jakarta.servlet.*` on Tomcat 10/11. **Do not rename it to `jakarta.sql.DataSource`**, because that is not a standard JDBC API.

### 2.1. DataSource does not imply a pool

`javax.sql.DataSource` is only a contract for obtaining a `Connection`; it does not guarantee connection pooling by itself. An implementation might open a brand new connection each time, whereas a DBCP 2 `BasicDataSource` or a Tomcat JDBC Pool `DataSource` can reuse physical connections.

Tomcat usually pairs DataSource **with a pool** to avoid connection-opening overhead and control load on the database, yet that is a choice of **factory/implementation**.

### 2.2. JNDI is a logical name, not a database address

The name:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

contains no hostname, port, password, or database type. Those parameters live in the resource configuration Tomcat uses to construct the object. This allows the exact same WAR to run in dev, staging, and production with the same JNDI name while targeting different databases through **operational configuration**.

### 2.3. Context is the scope of a web application

In Tomcat, a `<Context>` corresponds to a web application, typically with a context path like `/orders`. A Resource declared under Context belongs to that application's naming environment; another WAR can have a resource with the same logical name and different configuration.

Do not confuse **Tomcat Context** with `javax.naming.Context`: both use the word "Context", yet they are different things. `<Context>` is Tomcat's web application configuration; `javax.naming.Context` is the Java API used to look up JNDI names.

## 3. Flow from Servlet to database

~~~mermaid
flowchart TD
    A[Client HTTP request] --> B[Tomcat Connector / Catalina]
    B --> C[Servlet / service in orders.war]
    C --> D[InitialContext lookup]
    D --> E[java:comp/env/jdbc/OrdersDB]
    E --> F[Context Resource factory]
    F --> G[Tomcat DBCP2 or Tomcat JDBC Pool]
    G --> H[JDBC driver]
    H --> I[(PostgreSQL / MySQL / database)]
    G -->|borrow| C
    C -->|Connection.close returns to pool| G
~~~

This is a logical diagram, not an exact method call stack. On lookup, Tomcat may instantiate the DataSource object via the JNDI object factory; the pool may open physical connections only when first requested or according to initialization parameters.

Request processing cycle:

1. Tomcat receives an HTTP request and invokes the Servlet.
2. The Servlet/service obtains the `DataSource` via JNDI or uses a previously initialized reference.
3. Code calls `dataSource.getConnection()` to **borrow** a connection from the pool.
4. Code executes SQL via `PreparedStatement` and reads the `ResultSet`.
5. `Connection.close()` is called inside `try-with-resources`, usually **returning the logical connection to the pool**, rather than necessarily closing the physical TCP connection to the database.
6. The pool can validate, reuse, discard, or open new physical connections as needed.

**Key point:** forgetting to call `close()` on a Connection is a form of pool connection leak. When borrowed connections reach the limit, subsequent requests may wait and time out even though the database is healthy.

### 3.1. Responsibility boundaries

| Component | Primary responsibility |
|---|---|
| Tomcat Context | Defines resource name and application scope |
| JNDI naming | Resolves names and returns the appropriate object |
| Resource factory | Creates DataSource from configured attributes |
| Pool implementation | Reuses, limits, validates, and closes physical connections |
| JDBC driver | Communicates with the database server |
| Application | Proper connection usage, transactions, SQL, data access rights |
| Database server | Database account auth, transactions, query execution, capacity |

Putting a DataSource into JNDI **does not automatically** protect SQL from injection, set transaction boundaries, or replace database schema/permission design.

## 4. Environment preparation and deployment layout

Suppose:

~~~text
Tomcat instance:
  CATALINA_BASE = /srv/tomcat/orders-base
  Connector    = http://127.0.0.1:8080
  Context path = /orders

Application:
  orders.war
    WEB-INF/web.xml
    WEB-INF/classes/com/example/orders/...

Database:
  PostgreSQL
  Host = db.internal.test
  Port = 5432
  Database = orders
  User = orders_app
~~~

`db.internal.test`, `orders_app`, and these paths are examples, not real credentials or environments. You need:

- Tomcat/JDK compatible with the WAR and JDBC driver.
- Running database instance with required schema prepared.
- Network path permitted from the Tomcat host to the database.
- Least-privilege database account suited to the application.
- Compatible PostgreSQL JDBC driver version placed in the right classloader.
- A Context descriptor read by the container for `/orders`.

### 4.1. Common paths

| Location | Contents | Notes |
|---|---|---|
| `$CATALINA_BASE/conf/context.xml` | Default Context config for multiple apps | Be careful placing a DataSource with shared credentials here |
| `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` | Dedicated external Context descriptor for orders | Usually suited for per-environment configuration |
| `orders.war/META-INF/context.xml` | Context descriptor packaged with the WAR | Subject to `deployXML`/`copyXML` and Host policy |
| `$CATALINA_BASE/lib` | JARs on the Common classloader, including JDBC driver if needed by container pool | Not a place to store passwords |
| `orders.war/WEB-INF/lib` | Web application libraries | Visible to the webapp classloader |
| `orders.war/WEB-INF/web.xml` | Servlet deployment descriptor, including `resource-ref` | Does not contain concrete Tomcat pool settings |

`CATALINA_HOME` can be separated from `CATALINA_BASE`; the Common loader is configured via `common.loader` in `catalina.properties`. Always verify the actual runtime layout, especially when one Tomcat binary serves multiple BASE instances.

### 4.2. Where is the Context descriptor placed?

Example external descriptor:

~~~text
/srv/tomcat/orders-base/conf/Catalina/localhost/orders.xml
~~~

The filename normally determines the `/orders` Context path in the default layout (Engine Catalina, Host localhost). If the Host has a different name or uses versioned parallel deployment, descriptor naming rules differ; consult the Context/Host docs for your exact Tomcat version.

Do not place both an embedded descriptor inside the WAR and an external descriptor expecting them to "merge" all settings automatically. How Tomcat selects/copies descriptors depends on Host deployment settings; establish **one authoritative configuration source** per environment.

## 5. Declaring DataSource inside `<Context>`

Example using **Tomcat DBCP 2** (the default factory commonly provided by Tomcat for `javax.sql.DataSource`) to connect to PostgreSQL. Place this XML in `/orders`'s Context descriptor:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        initialSize="3"
        minIdle="3"
        maxIdle="10"
        maxTotal="30"
        maxWaitMillis="10000"
        validationQuery="SELECT 1"
        validationQueryTimeout="3"
        testOnBorrow="true" />
</Context>
~~~

**This configuration is for lab use only and must not be committed with real credentials.** The `password` value is only a placeholder to replace via a protected configuration mechanism. In production, enforce secret management policies, database TLS, and least privilege; security details are covered in later sections.

### 5.1. Meaning of attributes

| Attribute | Meaning | Example |
|---|---|---|
| `name` | JNDI name relative to `java:comp/env/` | `jdbc/OrdersDB` |
| `auth` | Who is responsible for providing authentication info for the resource | `Container` |
| `type` | Expected JNDI return interface/class | `javax.sql.DataSource` |
| `factory` | Object factory creating the DataSource | Tomcat DBCP 2 `BasicDataSourceFactory` |
| `driverClassName` | JDBC Driver class name | `org.postgresql.Driver` |
| `url` | JDBC URL to the database | `jdbc:postgresql://...` |
| `username`, `password` | Database account credentials | Environment-supplied credentials |
| `initialSize` | Connections created initially when the pool starts | `3` |
| `minIdle` | Minimum idle connections the pool tries to maintain per policy | `3` |
| `maxIdle` | Cap on idle connections retained | `10` |
| `maxTotal` | Cap on total pool connections (active + idle) | `30` |
| `maxWaitMillis` | Max time to wait to borrow when no connection is ready | `10000` ms |
| `validationQuery` | Lightweight SQL to verify a connection | `SELECT 1` |
| `validationQueryTimeout` | Validation query timeout | `3` seconds, driver-dependent |
| `testOnBorrow` | Validate before handing a connection to the application | `true` |

**Mind the units:** `maxWaitMillis` uses **milliseconds**, whereas DBCP 2's `validationQueryTimeout` is configured in **seconds**. Do not enter identical numbers assuming they share the same unit.

### 5.2. auth="Container" is not a user login mechanism

`auth="Container"` states who supplies credentials for the JDBC **resource**. It **does not** make Tomcat authenticate HTTP requests against this database, create a Realm, configure OAuth2, or propagate the logged-in principal's identity to database privileges.

Usually the whole application uses a single privilege-restricted database service account. If per-user database identity is required, you must explicitly design identity propagation and database security rather than inferring it from `auth`.

### 5.3. Why use the name jdbc/OrdersDB?

`jdbc/OrdersDB` is a relative naming convention within the naming environment, not a JDBC URL. With this resource, code looks up:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Names are case-sensitive under the environment's JNDI naming semantics. `jdbc/ordersDB` or `jdbc/OrdersDb` is not automatically equivalent to `jdbc/OrdersDB`; keep names identical across Context, `web.xml`, and Java/framework configs.

### 5.4. How should pool size be chosen?

The values `initialSize=3`, `minIdle=3`, `maxTotal=30` are purely illustrative. Real pool sizing must reflect:

- Number of Tomcat JVM instances and number of Contexts per instance.
- Database `max_connections` / service connection limits.
- Connections reserved for admin, migrations, monitoring, and other services.
- Transaction duration and query latency.
- Worker concurrency and database responsiveness.
- Expected concurrency when a node is drained from the load balancer.

**Raising `maxTotal` does not automatically make the database run faster.** An overly large pool can increase lock contention, memory usage, transaction concurrency, and database overload.

## 6. JDBC drivers and classloaders in Tomcat

Configuring `driverClassName="org.postgresql.Driver"` accomplishes nothing if the JVM cannot load the driver class. With a DataSource instantiated by a **container-managed JNDI factory**, JAR placement is critical.

### 6.1. Why is the driver usually placed in CATALINA_BASE/lib?

In standalone Tomcat, resource factories like DBCP 2 are typically loaded by the **Common classloader**. The driver must also be visible from the appropriate loader so the factory can open connections. Tomcat documentation therefore instructs placing the JDBC driver JAR in the shared library directory for this setup, for example:

~~~text
$CATALINA_BASE/lib/postgresql-driver.jar
~~~

or a location explicitly defined in `common.loader`.

Example layout:

~~~text
CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── orders.xml
├── lib/
│   └── postgresql-driver.jar
└── webapps/
    └── orders.war
~~~

The filename `postgresql-driver.jar` is illustrative. In practice, filenames normally include the artifact version. Ensure the driver version is compatible with both the JDK and the database.

**Do not assume a driver in `WEB-INF/lib` is always enough** when the resource factory resides in the Common loader. Tomcat classloading depends on the resource factory, classloader, and setup, yet loading the driver from the Common loader is the most predictable choice for a container-managed JNDI DataSource.

### 6.2. Can a driver in WEB-INF/lib work?

If the application **creates its own DataSource and pool** (e.g., HikariCP inside the application), placing the driver in `WEB-INF/lib` makes total sense because the webapp classloader directly manages those libraries.

By contrast, with a JNDI Resource created by a Tomcat factory, putting the driver solely in the WAR can result in `ClassNotFoundException`, `No suitable driver`, or pool connection failures. This reflects **who owns the pool**:

| Model | Pool created by | Typical driver location |
|---|---|---|
| Tomcat DBCP 2 via `<Resource>` | Container JNDI factory | Common loader (`CATALINA_BASE/lib` or `common.loader`) |
| Tomcat JDBC Pool via `<Resource>` | Container JNDI factory | Typically Common loader |
| Pool created by Spring/app | Web application/framework | `WEB-INF/lib` or application classpath |

Never place multiple versions of the same driver in both Common and the WAR without a deliberate reason, as identically named classes in two loaders cause hard-to-diagnose behavior or memory leaks upon redeploy.

### 6.3. Drivers and javax/jakarta

Tomcat 10.1/11 uses `jakarta.servlet.*` for the Servlet API, yet JDBC drivers still implement Java SE's `java.sql.*` and `javax.sql.*` interfaces. Moving from Tomcat 9 to 10/11 does not mean searching for a different "Jakarta JDBC driver" simply because Servlet package names changed.

### 6.4. Do not drop a driver JAR into a running JVM and assume it is loaded

If you place a new driver in `$CATALINA_BASE/lib` while Tomcat is already running, the Common loader does not automatically rescan and load new JARs as expected. Apply changes through a controlled deployment workflow and restart Tomcat whenever modifying the Common classpath. Redeploying only the WAR does not recreate the Common loader.

## 7. Declaring resource-ref in web.xml

A Java web application should describe its JNDI dependencies in the Servlet deployment descriptor when portable discovery of its used resources is needed:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <resource-ref>
        <description>Orders application JDBC connection pool</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
        <res-sharing-scope>Shareable</res-sharing-scope>
    </resource-ref>
</web-app>
~~~

This example uses Jakarta Servlet 6.0. On Tomcat 9 (Servlet 4), the `web.xml` namespace/schema must match the Java EE/Servlet generation the application uses. **`res-type` remains `javax.sql.DataSource` on both.**

### 7.1. web.xml and Context XML do not replace each other

| File | Role |
|---|---|
| `WEB-INF/web.xml` | Application **declares its requirement** for name/resource type/auth scope per Servlet spec |
| Tomcat `<Context><Resource>` | Container **provides the actual implementation and config**: factory, driver, URL, credentials, pool size |

Adding `<resource-ref>` alone does not create a working pool if Tomcat has not provisioned the matching resource. Conversely, Tomcat can expose configured resources for lookup in certain setups even without it, yet declaring `resource-ref` remains the clearest and most portable way to express dependencies.

### 7.2. res-sharing-scope

`Shareable` is the standard choice: application components can share a resource within the Context's naming boundary. This does not mean every Context on Tomcat **uses the same DataSource object**; each Context still has its own naming environment.

Do not rely on a scope attribute in `web.xml` as a substitute for proper pool and isolation design in Tomcat configuration.

### 7.3. @Resource injection

In environments supporting Jakarta Annotations and container integration, a container-managed component can use injection:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrderRepository {
    @Resource(name = "jdbc/OrdersDB")
    private DataSource dataSource;
}
~~~

**Important limitation:** this snippet only illustrates syntax and **does not guarantee** injection happens if `OrderRepository` is instantiated via `new` in application code. Container injection is supported for eligible components and lifecycles, such as managed Servlets/Filters/Listeners or frameworks with JNDI integration.

For POJOs/services not managed by the container, prefer passing the DataSource via constructor from a configured/injected component instead of relying on the container to scan arbitrary field annotations.

## 8. Looking up the DataSource via JNDI in Java

### 8.1. Looking up the exact name

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class OrdersDataSourceLookup {
    private OrdersDataSourceLookup() {}

    public static DataSource lookup() throws NamingException {
        Context naming = new InitialContext();
        return (DataSource) naming.lookup(
                "java:comp/env/jdbc/OrdersDB");
    }
}
~~~

Alternatively, look up the environment root first:

~~~java
Context init = new InitialContext();
Context env = (Context) init.lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/OrdersDB");
~~~

Both approaches use resource names relative to `java:comp/env`. Inside a Servlet, `InitialContext` uses the naming environment Tomcat prepares for the application; outside Tomcat or in plain Java SE unit tests, the naming provider may not exist and lookups will fail.

### 8.2. Obtain the DataSource once, borrow a Connection per need

A Servlet can look up at initialization and use the thread-safe DataSource according to the pool's contract:

~~~java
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

@WebServlet("/orders/count")
public class OrderCountServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException exception) {
            throw new ServletException(
                    "Required JNDI DataSource is not configured",
                    exception);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        String sql = "SELECT COUNT(*) FROM orders";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement query = connection.prepareStatement(sql);
             ResultSet results = query.executeQuery()) {

            results.next();
            long count = results.getLong(1);
            response.setContentType("text/plain; charset=UTF-8");
            response.getWriter().println(count);
        } catch (SQLException exception) {
            getServletContext().log("Database operation failed", exception);
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE,
                    "Service temporarily unavailable");
        }
    }
}
~~~

This code compiles when the project has the corresponding Jakarta Servlet API and JDBC API, plus an `orders` table in the schema. It illustrates lookup in `init()` and closing resources with `try-with-resources`. Production requires adding authentication/authorization, service/repository layers, timeouts, caching where appropriate, and consistent error handling.

**Security note:** never return `SQLException.getMessage()` directly to an HTTP client; exceptions may expose JDBC URLs, schemas, table names, or sensitive details. Log internally with a request ID and redaction.

### 8.3. Never hold a Connection as a shared Servlet field

A Servlet instance normally handles many concurrent requests. The following code is **wrong**:

~~~java
public class UnsafeOrderServlet extends HttpServlet {
    private Connection sharedConnection; // Do not share like this.

    // Each thread/request uses the same Connection,
    // easily colliding on transactions and closes from other requests.
}
~~~

Share the `DataSource`, **never share an active `Connection` across request threads**. Borrow a connection when needed and return it immediately after DB work finishes.

### 8.4. PreparedStatement and query authorization

~~~java
String sql = "SELECT id, total FROM orders WHERE tenant_id = ? AND id = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, tenantId);
    statement.setLong(2, orderId);

    try (ResultSet result = statement.executeQuery()) {
        // Read record if present and tenantId is verified to belong to principal.
    }
}
~~~

`PreparedStatement` binds parameters and reduces SQL injection risk when used properly. However, **DataSource/connection pools do not perform authorization**: you must verify the user has rights to the tenant and order rather than trusting an unverified HTTP header for tenant ID.

### 8.5. Transactions: commit, rollback, and autoCommit

A JDBC `Connection` typically defaults to `autoCommit=true`; if a business operation involves multiple SQL statements requiring atomicity, the application or framework must define the transaction boundary:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // Execute SQL statements belonging to the same business operation.
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This is an illustrative skeleton; real applications must configure appropriate exception handling, isolation levels, transaction timeouts, and business semantics. Pools can reset certain connection states upon return, yet you should not rely on pool reset to mask sloppy transaction handling. With Spring or JTA integration, normally let the transaction manager control connections/transactions per the framework contract.

## 9. Lifecycle of a Context resource

~~~mermaid
sequenceDiagram
    participant T as Tomcat Context
    participant N as JNDI naming environment
    participant P as DataSource pool
    participant A as Servlet
    participant D as Database
    T->>N: Register jdbc/OrdersDB Resource definition
    A->>N: lookup java:comp/env/jdbc/OrdersDB
    N->>P: Resolve/create DataSource via factory
    P-->>A: DataSource reference
    A->>P: getConnection()
    P->>D: Open or reuse physical connection
    P-->>A: Logical Connection
    A->>D: SQL through connection
    A->>P: Connection.close()
    Note over P: Return connection to pool
    T->>P: Context stop/undeploy lifecycle
    P->>D: Close managed physical connections
~~~

Exact timing of physical connection creation and cleanup depends on the factory/pool implementation, Context lifecycle, and how objects are referenced. In the standard JNDI resource model, Tomcat manages factory/naming resources according to the matching lifecycle; the application **should never close the whole DataSource pool itself** when a Servlet finishes a request.

### 9.1. Context reload/redeploy

When redeploying a WAR, Tomcat may create a new webapp classloader and naming environment. Objects or background threads from the previous deployment holding onto a DataSource/Connection can cause:

- Connections not returned to the pool.
- Drivers or worker threads remaining alive after Context stop.
- The old pool keeping database connections open, driving up DB connection counts.
- Memory leaks due to references to the old webapp classloader.

Always close `Connection`, `Statement`, and `ResultSet` promptly; shut down executors and unregister application-created callbacks on stop. Tomcat provides leak-detection mechanisms, though they cannot replace disciplined resource management.

### 9.2. Do not run lengthy migrations on startup hooks across every node

If every Context `init()` runs schema migrations concurrently, multiple Tomcat instances can contend on the database. Run formal migrations/locking inside the deployment pipeline first, then start instances against the compatible schema version.

A health/readiness endpoint can report unready until critical setup completes, but **do not** turn every health probe into a migration operation.

### 9.3. Per-Context Resource vs. JVM-wide Resource

Two applications `/orders` and `/reports` can both look up `java:comp/env/jdbc/OrdersDB` yet receive two separate DataSources if each Context has its own `<Resource>`. Identical relative JNDI names **do not prove the underlying physical pool is shared**.

If you intentionally share a Global DataSource, use explicit GlobalNamingResources and ResourceLink configuration as shown next; review security and capacity impacts whenever multiple WARs share one pool.

## 10. GlobalNamingResources and ResourceLink

Tomcat supports declaring resources under `<GlobalNamingResources>` in `server.xml`, and then mapping a local name inside a Context via `<ResourceLink>`.

### 10.1. Declaring a global DataSource

Partial `server.xml` configuration example:

~~~xml
<GlobalNamingResources>
    <Resource
        name="jdbc/GlobalOrders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="10000" />
</GlobalNamingResources>
~~~

This is a **snippet**, not a replacement for all of `server.xml`, and duplicate `<GlobalNamingResources>` elements must not be created. Placeholder credentials must not be used in production. Actual configuration rules must adhere to your Tomcat version and operators.

### 10.2. ResourceLink in Context

~~~xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/GlobalOrders"
        type="javax.sql.DataSource" />
</Context>
~~~

The application still looks up:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

`name` is the **local** name visible to the WAR; `global` points to the resource name in `GlobalNamingResources`. Do not call `java:comp/env/jdbc/GlobalOrders` directly simply because the global resource exists, unless the Context defines a local link under that name.

### 10.3. Advantages and risks

| Option | Advantages | Trade-offs |
|---|---|---|
| Separate `<Resource>` per Context | Easy isolation of accounts, maxTotal, lifecycle, versions | More config files across many WARs |
| `GlobalNamingResources` + `ResourceLink` | Can share config/object/pool depending on implementation | Coupling across apps, shared roles/credentials, pool contention |

A global resource does not automatically expose access to every Context: each Context must declare a matching ResourceLink. Still, if multiple apps link to the same underlying pool, one app hogging connections impacts the others. For applications with distinct security/tenant boundaries, **prefer independent database principals and pools** unless there is a clear reason to share.

### 10.4. What scope requires restarting when configuration changes?

Editing `server.xml`/GlobalNamingResources normally involves the whole Tomcat lifecycle and may require an instance restart. Editing a Context descriptor can trigger reload/redeploy depending on Host policy. Do not expect live XML edits to always take effect immediately or update an already-initialized pool object. Pool configuration changes in production should follow a controlled procedure including health checks, draining, and rollback.

## 11. Comparing Tomcat DBCP 2 and Tomcat JDBC Pool

Tomcat offers two common choices when pooling through JNDI:

1. **Tomcat DBCP 2**, based on Apache Commons DBCP 2 repackaged by Tomcat.
2. **Tomcat JDBC Pool**, an independent implementation from the Tomcat project, typically distributed via `tomcat-jdbc`.

Both implementations can return a `javax.sql.DataSource`, yet **they do not use the exact same attribute names**.

### 11.1. DBCP 2 template

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          maxIdle="10"
          minIdle="3"
          maxWaitMillis="10000"
          testOnBorrow="true"
          validationQuery="SELECT 1" />
~~~

Here:

- `maxTotal` caps total connections in the pool.
- `maxWaitMillis` is the maximum wait time to borrow a connection.
- Eviction/abandoned-connection properties must use **DBCP 2** names.

### 11.2. Tomcat JDBC Pool template

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          initialSize="3"
          minIdle="3"
          maxIdle="10"
          maxActive="30"
          maxWait="10000"
          testOnBorrow="true"
          validationQuery="SELECT 1"
          validationInterval="30000" />
~~~

This is an **alternative** example to the DBCP 2 `Resource`, not a second resource to declare **under the same name in the same Context**. It assumes `org.apache.tomcat.jdbc.pool.DataSourceFactory` is present on a classpath visible to Tomcat's resource factory. Depending on distribution/version, you may need to supply the matching Tomcat JDBC Pool JAR.

### 11.3. Key differences

| Concept | DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Factory | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| Total connection limit | `maxTotal` | `maxActive` |
| Borrow wait time | `maxWaitMillis` | `maxWait` |
| Idle connection counts | `minIdle` / `maxIdle` | `minIdle` / `maxIdle` |
| Check on borrow | `testOnBorrow` / `validationQuery` | `testOnBorrow` / `validationQuery` |
| Pool-specific tuning/monitoring | DBCP 2 attributes | `validationInterval`, `jdbcInterceptors`, JMX options... |

Never carry `maxTotal` straight over to Tomcat JDBC Pool or `maxActive` to DBCP 2 without verifying whether the factory recognizes the attribute. **XML attributes unrecognized by the factory may be ignored or cause warnings/errors**, depending on implementation and version.

### 11.4. Which pool to choose?

If you are using standalone Tomcat with standard needs, DBCP 2 is straightforward and normally built in. Tomcat JDBC Pool can be helpful when you need specific features such as JDBC interceptors or specific validation policies. If the application already uses Spring Boot/HikariCP managed by the framework, consider using **one** authoritative pool source instead of accidentally creating two independent pools for the same database.

Choose a pool after:

- Checking the Tomcat version, availability of the factory JAR, and support policy.
- Benchmarking under realistic workload; never infer performance from library names alone.
- Reading documentation on timeouts, abandoned connections, state reset, and JMX.
- Clarifying who owns lifecycle, metrics, and secrets.

## 12. System-wide pool sizing

A common mistake is looking only at `maxTotal` on one Context, forgetting that multiple Tomcat instances and other apps also hit the database.

Suppose:

~~~text
Tomcat instances                       = 4
Max connections per OrdersDB pool      = 25
Potential OrdersDB connections         = 4 * 25 = 100
Connections reserved for other apps    = 25
Database/admin/migration reserve       = 10
Estimated peak budget                  = 135
~~~

This example assumes the database is configured to support more connections than this budget with reasonable headroom, though it does not imply "135 is optimal". Actual open connections depend on pool initialization, idle eviction, workload, and connection policies.

### 12.1. Why maxThreads is not maxTotal

A Tomcat Connector with `maxThreads=200` does not mean setting `maxTotal=200`. Many requests may not touch the database, and for other workloads, query duration, concurrent transactions, and database capacity dictate pool size.

If the DB pool only has 25 connections, the 26th request needing a connection may **wait** up to maxWaitMillis. That can act as sensible backpressure instead of letting hundreds of transactions overwhelm the DB simultaneously.

### 12.2. Metrics to measure before changing settings

| Metric | Question |
|---|---|
| Active connections | Does it frequently hit maxTotal? |
| Idle connections | Are many unused connections held too long? |
| Connection wait time | How long do requests wait on the pool? |
| Borrow timeout count | How many requests time out waiting on the pool? |
| Query latency p95/p99 | Is the DB slow, or is the pool actually too small? |
| Transaction duration | Is the application holding connections unusually long? |
| Connection creation failures | Are there driver/network/database auth problems? |
| Database max connections usage | Is the whole system exceeding budget? |

Never raise `maxTotal` to treat a connection leak. If borrowed connections are not returned, raising the ceiling only delays failure while expanding damage to the database.

### 12.3. Long transactions and connection starvation

A request that starts a transaction and then calls an external HTTP API while still holding the connection can occupy a pool slot for many seconds. When many requests do this, the pool exhausts rapidly even if SQL statements themselves are short.

Recommendations:

- Borrow connections only when DB work is needed.
- Keep transaction boundaries short, with appropriate timeouts.
- Avoid long network I/O inside transactions whenever possible.
- Isolate heavy batch/report jobs into separate pools when appropriate.
- Reason about concurrent transactions at the database, not just request counts.

### 12.4. Multi-node rollouts must account for overlap

During blue/green or rolling deployments, **both old and new pools** can exist simultaneously. For example, four old nodes still draining while four new nodes have initialized `initialSize`, causing total connections to spike suddenly. Capacity planning must include overlap, connection draining, and idle eviction, not just steady state.

## 13. Checking whether connections stay alive: validation and eviction

A connection in the pool can be severed by the database, firewall, or proxy when idle too long. When the application borrows it again, the first SQL statement can fail unless the pool validates or the driver detects the dead socket.

### 13.1. testOnBorrow and validationQuery

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          testOnBorrow="true"
          validationQuery="SELECT 1"
          validationQueryTimeout="3" />
~~~

With DBCP 2, `testOnBorrow=true` requests validation prior to handing out a connection. `validationQuery` should be a lightweight SQL query suitable for the DB, and `validationQueryTimeout` caps how long to wait on the statement if supported by the JDBC driver.

Validating on every borrow adds a round trip; in high-QPS systems, measure the overhead. Some implementations support validation intervals or fall back to JDBC `Connection.isValid()` when no query is configured; check the documentation of your pool.

### 13.2. Idle connection eviction

DBCP 2 example for environments needing idle connection checks:

~~~xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.test:5432/orders"
          username="orders_app"
          password="LAB_ONLY_REPLACE_WITH_SECRET"
          maxTotal="30"
          minIdle="3"
          maxIdle="10"
          timeBetweenEvictionRunsMillis="30000"
          minEvictableIdleTimeMillis="600000"
          testWhileIdle="true"
          validationQuery="SELECT 1" />
~~~

`timeBetweenEvictionRunsMillis` controls the idle resource check interval; `minEvictableIdleTimeMillis` sets the threshold after which a connection idle long enough becomes eligible for eviction per policy. `600000` equals 10 minutes as an example only. Pools may also have soft eviction policies, minIdle semantics, and other defaults — check the DBCP 2 docs before changing them.

### 13.3. Layered timeouts

| Timeout | Layer | What it limits |
|---|---|---|
| TCP/JDBC connect timeout | JDBC driver/network | How long establishing a new connection takes |
| Pool `maxWaitMillis` | DBCP 2 | Waiting to borrow a connection when the pool is busy |
| JDBC statement/query timeout | JDBC driver/statement | How long an SQL statement may run |
| Database statement/idle transaction timeout | Database server | Protects DB resources |
| HTTP request timeout | Connector/proxy | How long a request may wait |
| Transaction timeout | App/framework/transaction manager | Entire business operation/transaction |

**`maxWaitMillis` is not an SQL query timeout.** A request can obtain a connection immediately and then run a very slow query. To cap query duration, configure statement/transaction/database timeouts accordingly.

### 13.4. Leak detection and abandoned connections

DBCP 2 has abandoned connection detection/removal mechanisms, such as `removeAbandonedOnBorrow`, `removeAbandonedOnMaintenance`, `removeAbandonedTimeout`, and `logAbandoned` (depending on config/version). They help investigate unreturned connections, yet require caution:

- Valid long queries/reports can be misidentified as abandoned.
- Forcibly closing an active connection can break business operations.
- Stack-trace logging carries overhead and may contain internal details.
- Never use abandoned cleanup as a replacement for calling `close()`.

Enable forced reclamation only when you thoroughly understand the workload, timeouts, and implementation semantics. Combine logs, thread dumps, active pool counts, and code review to locate leak sources.

## 14. Securing the DataSource and credentials

A DataSource configuration can contain database usernames, passwords, and JDBC URLs. These values must be treated as **sensitive infrastructure information**.

### 14.1. Never store real passwords inside the WAR

So a single WAR can run across dev/staging/production, **never** package DB passwords or production URLs inside `WEB-INF/classes` or config files committed with source. With a Tomcat external Context descriptor, operations can manage changes and file permissions independently of the build artifact.

However, placing passwords into `conf/Catalina/localhost/orders.xml` still creates **a file holding secrets**. Never assume it is automatically safe just because it lives outside the WAR. You must:

- Restrict read permissions strictly to the Tomcat service user and authorized operators.
- Never put secrets into logs, tickets, debug scripts, screenshots, or unencrypted backups.
- Maintain a rotation/revocation process and protect the database service account.
- Consider secret managers, external configuration injection, or organization-supported vault plugins.
- Ensure the file cannot be served via the web root, Manager downloads, or static file mappings.

### 14.2. Tomcat property replacement does not automatically read every environment variable

A pattern often seen online:

~~~xml
password="SOME_PASSWORD_PLACEHOLDER"
~~~

Not every Tomcat/Context setup automatically substitutes placeholders with environment variables. Tomcat supports **property sources**/property replacement via startup configuration, yet reference syntax and environment source support depend on the version and registered property source.

**Never write a placeholder expression and assume the secret was loaded safely.** Verify which property source the Tomcat process actually uses, whether secrets appear in process args/JMX/logs, and how it behaves when a secret is missing. For production, prefer a configuration mechanism approved by operations and verified via readback/connection tests without revealing the password.

### 14.3. Use least-privilege database accounts

The `orders_app` account normally only needs:

- Connection to the right database/schema.
- SELECT/INSERT/UPDATE/DELETE operations on granted tables.
- Usage of required sequences or functions.
- No superuser, create/drop database, or security-policy modification rights.

Database migrations should run under a separate identity granted privileges through a change process, rather than leaving DDL privileges on the runtime application account. If the application is compromised, least-privilege DB rights limit the blast radius.

### 14.4. Protect transport from Tomcat to the database

HTTP client→Tomcat using HTTPS **does not mean** Tomcat→database is encrypted. JDBC URL/driver settings must configure TLS for the database and environment. For instance, PostgreSQL JDBC offers `sslmode`; hostname/CA verification modes like `verify-full` only work properly when trust material and the server certificate are configured properly.

Do not simply add an arbitrary "ssl=true" flag and assume hostname verification is enforced. Check:

- The database server presents TLS with a valid certificate.
- The JDBC client uses the right truststore/CA.
- Certificate hostname/SAN validation is enabled when policy requires it.
- TLS versions/ciphers comply with organizational standards.
- Service accounts/credentials do not traverse untrusted hops.

### 14.5. Watch out for resource descriptors bundled inside WARs

If WARs are permitted to declare `META-INF/context.xml` containing JNDI Resources with credentials, assess who has permissions to package and deploy WARs. Anyone able to modify the WAR and deploy to Tomcat could attempt to alter Resource configuration depending on Host policy. In production environments requiring separation between development and operations, Context descriptors and secret provisioning are typically owned by infrastructure with locked-down deployment workflows.

## 15. Integrating with Spring and applications that already have a pool

Applications using Spring Framework or Spring Boot can obtain a DataSource from JNDI instead of having Spring create its own pool from `spring.datasource.url`, `username`, and `password`.

### 15.1. Spring Boot WAR on external Tomcat

When a Spring Boot application is packaged as a WAR and deployed into standalone Tomcat, configuration can specify:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

The framework will attempt to resolve the JNDI DataSource given the appropriate auto-configuration and dependencies. In that setup, the Tomcat Context owns the driver, URL, credentials, and pool settings.

**Do not simultaneously** configure a separate set of `spring.datasource.url`/`username`/`password` assuming the framework will definitely pick the intended DataSource. Check the active bean, startup logs, and configuration precedence of your Spring Boot version.

### 15.2. Spring Framework Java configuration

When not relying on Spring Boot auto-configuration, a bean configuration can perform the JNDI lookup:

~~~java
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jndi.JndiObjectFactoryBean;

@Configuration
public class PersistenceConfiguration {
    @Bean
    public JndiObjectFactoryBean ordersDataSource() {
        JndiObjectFactoryBean bean = new JndiObjectFactoryBean();
        bean.setJndiName("java:comp/env/jdbc/OrdersDB");
        bean.setExpectedType(DataSource.class);
        return bean;
    }
}
~~~

This is a Spring Framework configuration example, not a standalone class runnable without Spring dependencies. `JndiObjectFactoryBean` manages the lookup within the bean lifecycle per configuration. With Spring, verify that the transaction manager and repositories all reference the exact same DataSource.

### 15.3. Embedded Tomcat does not read external descriptors by default

A Spring Boot app running embedded Tomcat usually **does not read** `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` from an external standalone Tomcat. The embedded container is constructed via application/framework configuration, and JNDI naming must be explicitly enabled and registered if needed.

If the deployment target is an embedded JAR, it is usually simpler to let the framework manage the DataSource/pool and secrets; use JNDI only when required (for instance, legacy infrastructure compatibility) and after testing the embedded runtime's naming lifecycle.

### 15.4. Avoid nested pools (pool inside pool)

Mistake to avoid:

~~~text
Tomcat DBCP2 DataSource (maxTotal=30)
     -> application wrapper incorrectly creates another pool
         -> JDBC connections borrowed from Tomcat DataSource
~~~

Some wrappers/pools can draw connections from another DataSource. Such configurations make metrics and timeouts hard to interpret, or trigger starvation in the inner layer while the outer layer continues queuing. If the app uses a JNDI DataSource, let repositories/transaction managers use the container pool reference directly (or a framework-supported transaction-aware wrapper), **never creating a second pool** without a verified design.

## 16. Readiness, startup, and connectivity checks

A Context can deploy cleanly and JNDI DataSource lookup can succeed without exception, yet database connections still fail on the first `getConnection()`. Therefore distinguish:

1. Resource **is declared** in the naming environment.
2. Factory **creates** the DataSource.
3. Pool **obtains** a real connection.
4. Connection **executes** a required query.
5. Application **is ready for traffic** under business criteria.

### 16.1. Bounded DB check example

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class DatabaseProbe {
    private final DataSource dataSource;

    public DatabaseProbe(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean canConnect() {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(2);
        } catch (SQLException exception) {
            return false;
        }
    }
}
~~~

`Connection.isValid(2)` asks the JDBC driver to validate the connection with a timeout in **seconds**, though exact enforcement depends on the driver. Importantly, `dataSource.getConnection()` can wait up to **pool maxWaitMillis** and network connect timeout before `isValid(2)` even runs. Hence this is only **part** of a bounded health check, not a guarantee the probe finishes in strictly 2 seconds.

### 16.2. Do not query the database on every liveness probe

During a transient database outage, restarting all Tomcat instances rarely helps and can cause a reconnection storm. Design guidance:

- **Liveness** checks whether the process/servlet container can still make progress.
- **Readiness** checks whether the node can accept traffic per business requirements, which may depend on mandatory databases.
- **Startup probe/initial delay** gives the app time to warm up and connect initially within a deadline.

A health loop with timeouts, very short status caching, and staleness thresholds reduces database load compared to running `SELECT 1` on every proxy request.

### 16.3. Health endpoints must not leak database info

Load balancers normally only need HTTP 200 or 503 with a minimal response such as:

~~~text
READY
~~~

or:

~~~text
NOT_READY
~~~

Never return JDBC URLs, usernames, driver versions, full exception stack traces, or network address lists to untrusted health checkers. Detailed failure analysis belongs in protected internal logs/metrics.

### 16.4. Connectivity does not mean schema correctness

A valid connection only proves the database protocol/connection works, not that schema migrations ran properly or that the user has rights to the required tables.

If the app has a schema version contract, readiness can evaluate a version signal checked at startup, **without running migrations or heavy queries** on every probe. Migration and rollback procedures must stay independent of pool health checks.

## 17. Observing DataSource and pools in production

Tomcat/JNDI DataSources are not just XML configs: you need metrics to diagnose pool exhaustion, connection creation failures, and database latency.

### 17.1. Valuable metrics

| Metric | Meaning | Signal requiring investigation |
|---|---|---|
| Active connections | Connections currently borrowed by the app | Sustained at `maxTotal`/`maxActive` |
| Idle connections | Connections available to borrow | Continuously 0 under high load |
| Borrow wait time | Time waiting for the pool to grant a connection | Sharp rise in p95/p99 |
| Borrow timeouts | Count exceeding `maxWaitMillis`/`maxWait` | Requests failing because the pool is full |
| Connection creation time | How long opening a physical connection takes | Slow DB/network/TLS handshake |
| Validation failures | Stale/broken connections detected | Database restart, idle timeout, or network issue |
| DB transaction duration | How long connections are held in transactions | Slow queries, locks, or code holding connections too long |
| Database connections used | Total DB connections across all sources | Approaching connection limit |
| Tomcat busy threads | Utilization of Servlet worker pool | Requests waiting on DB holding worker threads |
| GC pauses / heap | JVM health | Pool metrics can skew during long pauses |

### 17.2. JMX does not automatically expose identical MBeans across every pool

Tomcat exposes JMX for many components, and some pool implementations support instrumentation/MBeans. MBean names, attributes, and registration conditions vary across DBCP 2, Tomcat JDBC Pool, and Tomcat versions.

Never write monitoring rules against guessed attribute names. Enumerate JMX MBeans in a valid test environment, verify against version/factory, and confirm the metrics reflect **the actual pool serving the Context**.

If enabling remote JMX, secure the network path, authentication, TLS, and MBean permissions; never expose unauthenticated RMI/JMX publicly just to scrape a pool metric.

### 17.3. Connection leaks vs. slow database queries

Both situations can produce high active connection counts:

**Leak:** a method borrows a connection yet omits `close()` along an exception path. Active count climbs and does not drop even when traffic stops.

**Slow queries:** connections are returned properly, yet transactions/statements hold them for a long time, especially under lock/contention. Active count falls once queries complete or time out.

To tell them apart, combine borrow duration, query/DB wait times, thread dumps, access log request IDs, and code audits. Never fix the issue blindly by raising the pool ceiling.

### 17.4. Connection identity and sensitive data

Information safe to write in logs:

~~~text
timestamp=2026-11-28T10:00:00Z
application=orders
pool=jdbc/OrdersDB
event=POOL_BORROW_TIMEOUT
wait_ms=10000
max_total=30
active=30
idle=0
request_id=abc-472
~~~

Avoid logging:

- Full JDBC URLs if they contain passwords/query secrets.
- Usernames/passwords or database access tokens.
- SQL text containing unredacted PII or sensitive data.
- Request bodies, session cookies, or Authorization headers.

When analyzing performance, use SQL query fingerprints/statement identifiers if your monitoring supports them rather than logging all business parameters in plaintext.

## 18. Common errors and resolution paths

| Error/symptom | Common causes | Check |
|---|---|---|
| `javax.naming.NameNotFoundException` | `jdbc/OrdersDB` missing, wrong Context, or missing ResourceLink | Exact `java:comp/env`, name, active Context descriptor |
| `javax.naming.NamingException` | Factory failed to instantiate resource or naming env unavailable | Cause chain, factory class, Context startup logs |
| `ClassNotFoundException: org.postgresql.Driver` | JDBC driver invisible to factory loader | Driver JAR in Common loader, version, and startup |
| `No suitable driver` | Mismatched JDBC URL/driver/classloader | Driver artifact, URL prefix, classloading |
| `Cannot create PoolableConnectionFactory` | Failed to create physical DB connection | Nested SQLException, database auth/network/TLS |
| `FATAL: password authentication failed` | Wrong DB account/password or changed auth policy | Credential provisioning, DB auth logs, secret rotation |
| `Connection refused` / connect timeout | DB host/port/firewall/service unavailable | DNS, routing, DB listener, TCP/TLS |
| `Timeout waiting for idle object` | DBCP2 pool exhausted or connection leak/slow query | maxTotal, active/idle, borrow duration |
| `CannotGetJdbcConnectionException` (Spring) | Spring failed to obtain a connection | Root SQL/Naming exception, pool metrics |
| `Too many connections` at DB | Multiple Tomcat pools or apps exceed DB limit | Cluster total, deployment overlap, DB max_connections |
| Stale connection after idle | Firewall/DB idle timeout, missing validation | testOnBorrow, idle checks, network timeouts |
| Lookup works, table missing | Wrong schema/migration/database name | JDBC URL, schema/search_path, migrations |
| Access denied on query | Database account lacks grants | Least-privilege roles, schema permissions |
| Out of connections after redeploy | Old pool/threads hold references or multiple Context/versions running | Classloader leak, Context lifecycle, driver registration |
| `ClassCastException` on lookup | Resource is not expected DataSource, duplicate API/loader | type/factory and defining loader |
| Fails on one node only | Descriptor/driver/credentials differ across nodes | Config drift, WAR checksum, node-specific logs |

Note: exact exception text varies across PostgreSQL/MySQL/Oracle drivers, Tomcat releases, DBCP/JDBC Pool, and frameworks. When investigating, read the **causal chain** (root cause/SQLState) rather than relying solely on the outermost exception class.

### 18.1. NameNotFoundException: quick checklist

When encountering:

~~~text
javax.naming.NameNotFoundException:
Name [jdbc/OrdersDB] is not bound in this Context
~~~

Answer:

1. Does the code look up `java:comp/env/jdbc/OrdersDB` or mistakenly `jdbc/OrdersDB` at the global root?
2. Is the Resource declared in the Context of the **right WAR/Host**?
3. Is an external descriptor taking precedence over packaged `META-INF/context.xml`?
4. Is there a case mismatch in the Resource name?
5. If using a global Resource, does the Context have a `ResourceLink`?
6. If code runs in a background thread, is it still within the webapp's valid lifecycle/naming context?

Do not switch the lookup arbitrarily to a global name just to dodge the error. Fix the mapping to match the defined naming contract.

### 18.2. When do driver errors surface?

The driver class may be checked when the factory creates the DataSource or when the first physical connection opens. Thus, a successful Context deploy **does not prove the driver works** if the pool lazy-initializes and no request has borrowed a connection yet.

Startup/readiness checks should include a bounded test borrowing a connection in staging or under an appropriate production health policy. Never test connectivity using an SQL statement with side effects.

### 18.3. "Connection reset" after database maintenance

After a DB failover/restart, physical connections in the pool may point to the old server or closed sockets. The pool needs validation/eviction, and the application needs **bounded retries tailored to business idempotency**.

Never blindly retry a POST that creates an order if the backend might have committed before the connection dropped. Use transaction semantics/idempotency keys or explicitly designed recovery workflows.

### 18.4. Connection leak after canceled requests

If a request times out or the client disconnects, Servlet code may still be executing SQL or holding a transaction. For asynchronous tasks, ensure every success/error/timeout path closes connections and resources in `finally` or `try-with-resources`.

Never keep a `Connection` in a session, static cache, or Runnable that outlives Context redeploy.

## 19. Production runbook for DataSource changes

A small change to `<Resource>` can affect **every request needing the database**. Follow a structured process from preparation to verification:

### 19.1. Before making changes

1. Identify the **active** Context, Host, Tomcat instance, and Context descriptor file.
2. Record the resource name, factory, driver version, and JNDI lookup name, **without** copying secrets into tickets.
3. Verify the database/server account, network, TLS, and estimated cluster-wide connection limit.
4. Check pool metrics: active, idle, borrow wait, timeouts, and query latency.
5. Confirm WAR artifact compatibility with the schema/driver.
6. Prepare node-by-node rollout, readiness checks, rollback, and approvers.
7. Cross-check supported versions of Tomcat, JDK, DBCP/JDBC Pool, and driver.

### 19.2. Apply node by node

~~~mermaid
flowchart TD
    A[Review config and secret source] --> B[Choose one Tomcat node]
    B --> C[Drain node from load balancer]
    C --> D[Apply Context/driver config safely]
    D --> E[Restart/redeploy at correct scope]
    E --> F[Verify Context and JNDI lookup]
    F --> G{Can borrow and validate connection?}
    G -->|No| H[Keep unready, collect logs, rollback]
    G -->|Yes| I[Check schema, transactions and smoke tests]
    I --> J[Readiness passes]
    J --> K[Rejoin with warm-up and observe metrics]
    K --> L[Continue next node only after stable]
~~~

**Never change all nodes at once** when pool config is mission-critical. On systems managed by Kubernetes or another orchestrator, the same principle applies via readiness and rolling updates, though restart/Context descriptor mechanics differ from standalone Tomcat.

### 19.3. Post-deploy verification

In strict order:

1. No XML parsing, Resource factory, or driver classloader errors in Tomcat startup logs.
2. Context `/orders` deploys cleanly.
3. `java:comp/env/jdbc/OrdersDB` resolves via lookup.
4. Pool borrows a connection and validation/lightweight query passes.
5. Schema/database account has proper permissions; safe staging/smoke read and write paths work.
6. Readiness returns 200, and the load balancer re-admits the node.
7. Metrics show no unexpected connection growth, saturation, or leaks.
8. Few or no new 500/503/SQL errors during the observation window.

An HTTP 200 on a static page does not prove the DataSource works; run a real database smoke test without causing unwanted data mutations.

### 19.4. Rollback

Rollback should cover:

- Restoring the previously approved Context descriptor and driver version.
- Synchronizing secrets/credentials if rotated, without arbitrarily restoring revoked passwords.
- Ensuring the schema version remains compatible with the old WAR/driver.
- Restarting/redeploying at the right scope and verifying the new DataSource object.
- Monitoring database connection counts and ensuring the old pool closed.

Do not assume rolling back a WAR rolls back the database schema. Migrations may not be safely reversible and need a dedicated plan.

## 20. Verified hands-on exercises

Exercises should only be conducted in **lab/staging environments** with a test database, low-privilege account, and mock secret configurations. Never use production credentials or schemas in examples.

### Exercise 1: Declare a Context DataSource

Prepare Tomcat, PostgreSQL, and an `orders` WAR. Declare `<Resource>` in an external Context descriptor:

~~~text
conf/Catalina/localhost/orders.xml
~~~

Use DBCP2 with `name="jdbc/OrdersDB"`, `driverClassName="org.postgresql.Driver"`, `maxTotal="10"`, and `maxWaitMillis="3000"`. Inspect startup logs and a Servlet looking up `java:comp/env/jdbc/OrdersDB`. Explain why the JNDI name does not contain the database URL.

### Exercise 2: Wrong JNDI name

Keep the Context Resource as `jdbc/OrdersDB` but change the lookup to:

~~~text
java:comp/env/jdbc/OrdersDb
~~~

Inspect the exception chain, identify NameNotFoundException, and fix by matching names consistently. Do not add multiple resource aliases just to work around typos.

### Exercise 3: Missing driver

In an isolated lab, test a setup lacking the PostgreSQL JDBC driver in the Common loader. Observe the startup/connection error. Then provision the right driver artifact via the Common classpath and restart Tomcat properly. Distinguish:

- Tomcat cannot find the driver class.
- Driver is found, yet database refuses the connection.
- Connection succeeds, yet the query lacks permissions.

Each case has its own cause and remediation.

### Exercise 4: Small pool limit

Set `maxTotal="2"` and `maxWaitMillis="2000"` in staging. Use a test client to hold two connections for a controlled short interval, then attempt to borrow a third connection.

Measure:

- Wait duration.
- Exception/timeout raised if connections are not returned.
- When the third connection succeeds after one connection closes.

Never attempt to exhaust a pool in production. After the experiment, close connections and restore normal lab settings.

### Exercise 5: Test validation after database restart

Have the application borrow/return connections, then restart the **lab** database to create stale idle connections. Compare behavior with validation enabled vs. disabled in testing. Observe JDBC errors, connection acquisition latency, and how the pool replaces connections.

Explain why validation adds overhead yet reduces the chance of handing dead connections to business requests.

### Exercise 6: Compare DBCP 2 and Tomcat JDBC Pool

In a compatible lab environment, run two separate deploys with different pool configs (not under the same name simultaneously in one Context):

~~~text
DBCP2:
  maxTotal=10
  maxWaitMillis=3000

Tomcat JDBC Pool:
  maxActive=10
  maxWait=3000
~~~

Compare factory classes, declarations, metrics, and error messages. Do not mix `maxActive` with `maxTotal` in the same factory and rely on ambiguous results.

### Exercise 7: Global Resource and ResourceLink

Create a `GlobalNamingResources` entry in lab Tomcat, a ResourceLink in the orders Context, and keep the Java lookup `java:comp/env/jdbc/OrdersDB` unchanged. Test:

1. ResourceLink pointing to the valid global name.
2. ResourceLink pointing to an invalid global name.
3. Another Context without any ResourceLink declared.

Explain why a global declaration does not mean every WAR automatically sees the resource.

### Exercise 8: Health decisions when the database is slow

Temporarily disconnect the lab database and compare liveness vs. readiness. Explain why a DB failure can make readiness return 503 while liveness still passes to prevent a restart storm. Design bounded timeouts, health caching, and refresh criteria.

### Exercise 9: Multi-instance budget calculation

Assume 4 Tomcat instances, each Context pool using maxTotal=25, plus a reporting service pool of 20 and 10 connections reserved for admin/migrations. Determine the expected upper bound and compare it against the database connection budget. Then simulate a blue/green rollout adding 2 new nodes: assess connection spike risk caused by `initialSize` and warm-up.

## 21. Misconceptions to avoid

**"DataSource and connection pool are the same."** No. DataSource is an interface; pooling is a capability of an implementation.

**"A JNDI name is a JDBC URL."** No. `java:comp/env/jdbc/OrdersDB` is just a naming key; the JDBC URL lives in Resource configuration.

**"Tomcat 11 renamed javax.sql.DataSource to jakarta.sql.DataSource."** False. JDBC remains in Java SE `javax.sql`.

**"Having resource-ref in web.xml means the database is connected."** False. Resource declaration and pool/driver/database availability are separate requirements.

**"All applications with the same JNDI name share one pool."** False. Context resources are isolated unless you actively link to a global resource or share an implementation.

**"Putting the driver in WEB-INF/lib is always enough."** No. For a container-managed JNDI pool, the Common-level factory may not see a webapp driver.

**"A Spring Boot WAR in external Tomcat creates a JNDI DataSource from application.properties."** No. The JNDI name flag only triggers a lookup; the container must still provide the matching Resource/ResourceLink.

**"Setting maxTotal equal to maxThreads is optimal."** No. Database capacity and transaction duration govern sizing alongside worker counts.

**"maxWaitMillis limits SQL execution time."** False. It caps waiting to obtain a connection; statement/transaction timeouts are separate.

**"Calling Connection.close always closes the TCP connection to the database."** No. With pooled connections, it typically returns the logical connection to the pool.

**"Increasing maxTotal fixes a connection leak."** No. It can cause the database to run out of resources faster.

**"Changing the password in the XML file immediately updates every running pool."** Not guaranteed. Consider lifecycle, secret source, Context reload/restart, and already-initialized resource objects.

**"The application's HTTPS URL ensures JDBC is encrypted too."** No. Database TLS and certificate validation must be configured on the JDBC client/DB.

**"A GET /health 200 proves the database and schema are right."** No. It only proves what the health endpoint actually checks.

**"Enable abandoned cleanup as aggressively as possible."** No. Too short a threshold can kill legitimate long transactions and cause business errors.

## 22. Production checklist

- [ ] Verified exact Context, Host, CATALINA_BASE, and descriptor read by Tomcat.
- [ ] Resource `name`, JNDI lookup, and `resource-ref` share the exact logical name.
- [ ] DataSource `type="javax.sql.DataSource"` matches the JDBC API.
- [ ] Actual factory is DBCP2 or Tomcat JDBC Pool, without mixing properties.
- [ ] JDBC driver matches Tomcat/JDK/database version and is visible to the factory's classloader.
- [ ] No unintended conflicting duplicate driver versions in Common and WEB-INF/lib.
- [ ] JDBC URL, database/schema, role, and network path are verified.
- [ ] Database account follows least privilege; no superuser for the application.
- [ ] Credentials are not hardcoded in source/WAR; secret provisioning is protected.
- [ ] If using environment/property placeholders, verified Tomcat resolves them properly without leaking secrets.
- [ ] TLS from Tomcat to database is verified via hostname/CA as required.
- [ ] Pool size is calculated across **all instances and pools**, including rollout overlap.
- [ ] `maxWaitMillis` and query/transaction timeouts are designed independently.
- [ ] Validation/idle eviction aligns with database/server idle timeouts.
- [ ] Code uses try-with-resources and never shares Connections across Servlet threads.
- [ ] Transaction boundaries, rollbacks, and error handling are accurate.
- [ ] SQL injection is prevented and object/tenant authorization exists in business logic.
- [ ] Readiness reflects database health when needed, without liveness causing restart storms.
- [ ] Metrics for active/idle/borrow wait/errors and DB connection usage are monitored.
- [ ] Logs contain no passwords, access tokens, sensitive data, or JDBC URLs with secrets.
- [ ] Scope-appropriate restart plans exist when changing Common drivers or server.xml.
- [ ] Rolling deploys proceed node by node with drain/readiness/smoke tests and rollback.
- [ ] On undeploy, pools/threads/resources are cleaned up without pinning old classloaders.
- [ ] Pool/driver/Context schema documentation checked against the exact Tomcat version.

## 23. Key takeaways

In Tomcat, **`<Resource>` under `<Context>` defines a JNDI resource belonging to a web application**. For JDBC, the resource typically has `type="javax.sql.DataSource"` and a factory creating a DBCP 2 or Tomcat JDBC Pool. The application uses `InitialContext.lookup("java:comp/env/jdbc/OrdersDB")` or appropriate injection to get the DataSource, then **borrows a Connection and returns it to the pool via `close()`** when finished.

Key deployment points are **classloaders and lifecycles**: the JDBC driver for a container-managed pool must be visible to the factory (usually via the Common loader); Context resources are scoped per WAR, while global resources are brought into a Context via `ResourceLink`. `web.xml` declares dependencies, while actual pool/credential configuration is the responsibility of the Tomcat runtime.

Safe operations demand **cluster-wide pool sizing, distinct timeouts and validation, database least privilege, secret/TLS protection, and comprehensive monitoring**. When facing 500/503 responses or JNDI errors, proceed step by step through Context name, factory/driver, database connectivity, pool exhaustion, and transaction/query behavior—never raise maxTotal or restart all of Tomcat before identifying the root cause.

## References

- [Apache Tomcat – JNDI Resources HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): naming environment, resource references, DataSource, GlobalNamingResources, and ResourceLink.
- [Apache Tomcat – JNDI DataSource HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html): declaring JDBC pools and DataSource examples.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): `<Context>`, `Resource`, `ResourceLink`, and deployment descriptors.
- [Apache Tomcat – Global Resources Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html): configuring global naming resources.
- [Apache Tomcat – JDBC Connection Pool](https://tomcat.apache.org/tomcat-11.0-doc/jdbc-pool.html): dedicated factory, properties, validation, interceptors, and JMX.
- [Apache Commons DBCP 2 – Configuration](https://commons.apache.org/proper/commons-dbcp/configuration.html): `maxTotal`, `maxWaitMillis`, validation, and abandoned connection settings.
- [PostgreSQL JDBC Driver Documentation](https://jdbc.postgresql.org/documentation/): JDBC URLs, driver, TLS/SSL, and connection options.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): resource references, web.xml, component lifecycle, and injection in Servlet environments.

The XML, Java, and parameters in this article are examples for modern Tomcat/Java. When deploying on Tomcat 9, 10.1, or 11, verify **available factories, Servlet descriptor schemas, JDK/JDBC driver compatibility, and pool defaults**. Never use example passwords, addresses, or test thresholds verbatim in production.
