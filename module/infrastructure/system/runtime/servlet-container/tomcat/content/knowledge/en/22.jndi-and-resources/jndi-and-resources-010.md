# Decoupling Connection Details from the Application Package

## 1. The problem: one WAR must run across multiple environments

A Java web application on Apache Tomcat may require PostgreSQL, MySQL, an email server, an authentication service, or other external resources. Connection addresses, usernames, passwords, pool limits, and trust certificates normally differ across local, staging, and production.

If all of these values live inside Java source code or config files bundled inside the WAR, every database change forces editing, rebuilding, and redeploying the artifact. That tightly couples business code to infrastructure and increases the risk of exposing connection credentials.

Anti-pattern example:

~~~java
// DO NOT use in production: hardcoded environment configuration.
Connection connection = DriverManager.getConnection(
    "jdbc:postgresql://db-prod.internal:5432/orders",
    "orders_admin",
    "plain-text-password");
~~~

Consequences:

- Credentials can end up in Git, WARs, container images, artifact repositories, or backups.
- A staging WAR might accidentally carry production URLs or accounts.
- Password rotation turns into an application code release.
- Ownership of pools, timeouts, and database permissions becomes unclear.
- Code might open a fresh connection on every request, overloading the database.
- It becomes hard to prove that the exact artifact tested is the one running in production.

**Goal:** code knows only a **logical resource name**, while Tomcat and the runtime environment own connection configuration. For a JDBC datasource, the contract is typically `java:comp/env/jdbc/Orders` and standard interface `javax.sql.DataSource`.

This is one piece of Tomcat operational architecture: JNDI, Context, classloaders, Connectors, WAR lifecycle, and security policies must work together so applications run with the right configuration without touching code.

## 2. Separate three responsibilities instead of just moving passwords into XML

~~~text
              Application source / orders.war
               - SQL and business logic
               - JNDI name jdbc/Orders
                            |
                            | lookup
                            v
               Tomcat Context Resource
               - DataSource factory
               - Driver, URL, pool settings
                            |
                            | resolved configuration
                            v
             Runtime configuration + secret
               - dev / staging / prod
               - user, password, TLS trust
                            |
                            v
                  Database endpoint
~~~

| Component | Contents | Owner |
|---|---|---|
| Immutable WAR | Logic, interfaces, JNDI names, resource-ref | Development team |
| Tomcat Context | Resource definition, factory, JDBC URL, pool policy | Platform/Operations team |
| Secret source | Credentials, certificates, secret references | Platform/IAM/Security |
| Database | Access rights, schemas, connection limits, TLS | DBA/Data team |

Moving a password out of Java into `conf/Catalina/localhost/orders.xml` and committing that XML with the password to Git **does not satisfy security requirements**. Deployment separation must pair with least privilege, controlled secret distribution, auditing, and secure storage policies.

## 3. What does JNDI do in Tomcat?

**Java Naming and Directory Interface (JNDI)** is an API for naming and looking up resources. Tomcat supplies a **naming context** per web application so code can look up configured resources without knowing how they are constructed.

Example name:

~~~text
java:comp/env/jdbc/Orders
|-------------| |---------|
  component      logical name
  namespace
~~~

- `java:comp/env` is the component's environment namespace.
- `jdbc/Orders` is the logical name agreed upon by the application and operations.
- The returned object can be a Tomcat-managed `javax.sql.DataSource`.
- Each web application gets an isolated naming context and lifecycle per container rules.

This is normally a **local lookup inside Tomcat/JVM**. It does not mean contacting an external LDAP/RMI JNDI server. If an application intentionally uses remote JNDI or directory services, that introduces a distinct boundary and threat model.

Example:

~~~text
Tomcat Host
├── /orders
│    └── java:comp/env/jdbc/Orders -> PostgreSQL orders
└── /reports
     └── java:comp/env/jdbc/Reports -> Read-only reporting DB
~~~

Applications should never let clients supply arbitrary JNDI names to look up. Resource names must be constants or come from trusted configuration so user input can never drive arbitrary resource lookups.

## 4. A stable contract between the WAR and environments

The exact same WAR can use `jdbc/Orders` everywhere:

| Environment | Name in code | Real resource |
|---|---|---|
| Local | `jdbc/Orders` | Local mock/test database |
| CI | `jdbc/Orders` | Ephemeral test DB in pipeline |
| Staging | `jdbc/Orders` | Staging database, separate credentials |
| Production | `jdbc/Orders` | Internal production database, least-privilege credentials |

The application only needs to know:

~~~text
Name: java:comp/env/jdbc/Orders
Type: javax.sql.DataSource
Contract: connection to orders database with appropriate privileges
Failure policy: missing resource => fail startup / NOT_READY
~~~

Never "fall back to the production DB" when local lacks a Resource, or fall back to a hardcoded URL when JNDI fails. Doing so risks test runs writing straight into real data.

An **immutable artifact** means the WAR is built once and promoted with the exact same digest/checksum across environments while runtime configuration changes through an approved process.

## 5. Where do Resource configurations live?

Important Tomcat locations:

| Config location | Scope | Impact |
|---|---|---|
| `META-INF/context.xml` inside WAR | Packaged Context config | Must not contain production secrets |
| `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` | Context `/orders` on Host `localhost` | Usually ideal for decoupling from the WAR |
| `$CATALINA_BASE/conf/context.xml` | Default config applied across Contexts | Watch out for leaking unnecessary Resources |
| `server.xml` / `GlobalNamingResources` | Server-scoped resources | Requires ResourceLink in Context for webapp access |
| `server.xml` / inline Context | Static Context config | Harder to manage flexible redeploys |

The Engine/Host names in `conf/Catalina/localhost` are examples. If the real Host is named `shop.example.com` or Engine is not Catalina, the configBase path changes accordingly.

A single host can also run multiple Tomcat instances: `CATALINA_HOME` is the shared installation, while `CATALINA_BASE` holds an instance's configs, logs, webapps, and work directory. When changing a datasource URL, edit **the exact CATALINA_BASE of the running process**.

## 6. Layout: one WAR, two instances with different configs

~~~text
Artifact repository:
  orders-1.6.0.war       # Tested, checksum recorded

Staging CATALINA_BASE:
  conf/Catalina/localhost/orders.xml
  webapps/orders.war     # Exact bytes of orders-1.6.0.war
  lib/postgresql-xx.jar

Production CATALINA_BASE:
  conf/Catalina/localhost/orders.xml
  webapps/orders.war     # Same artifact checksum
  lib/postgresql-xx.jar

Inside orders.war:
  WEB-INF/web.xml        # Only resource-ref
  WEB-INF/classes/
  WEB-INF/lib/          # No production passwords
~~~

External descriptor `orders.xml` describes Context `/orders` under Host naming conventions. A matching `orders.war` and `orders.xml` are parts of the same Context, not necessarily two separate deployments.

However, if a descriptor points to a differently named WAR while the WAR sits inside `appBase` and gets scanned by Host auto-deployment as another Context, double deployment can occur. Align `docBase` and keep one authoritative deployment source.

## 7. Declaring a JNDI DataSource in Context XML

Example `$CATALINA_BASE/conf/Catalina/localhost/orders.xml` using Tomcat DBCP 2:

~~~xml
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db-orders.internal.example:5432/orders"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        initialSize="2"
        maxTotal="30"
        maxIdle="10"
        minIdle="2"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        validationQueryTimeout="3" />
</Context>
~~~

**Note:** `${ORDERS_DB_USER}` and `${ORDERS_DB_PASSWORD}` are placeholders. They resolve to real values only when Tomcat has an appropriate property source / configuration integration enabled. Without that mechanism, the factory receives the literal placeholder strings and connections fail.

Explanation:

- `name`: application lookup name under `java:comp/env`.
- `auth="Container"`: container supplies resource authentication details.
- `type`: Java SE `javax.sql.DataSource` interface.
- `factory`: Tomcat DBCP 2 BasicDataSourceFactory.
- `driverClassName`: PostgreSQL JDBC driver.
- `url`, `username`, `password`: environment-specific connection details.
- `maxTotal`, `maxIdle`, `minIdle`: pool limit and sizing policies.
- `maxWaitMillis`: wait limit to borrow a connection.
- `validationQuery`/`testOnBorrow`: checks whether connections remain usable, at a measurable overhead.

This is a **template for the DBCP 2 factory**, not a universal configuration for every JDBC pool. If using Tomcat JDBC Pool, HikariCP, or another factory, match the exact properties, factory, classloader, and compatible version.

## 8. Declaring the resource-ref contract in web.xml

The WAR can declare required Resources without embedding environment details:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <resource-ref>
        <description>Orders application datasource</description>
        <res-ref-name>jdbc/Orders</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
~~~

This example uses Jakarta Servlet 6.0 suited to modern Tomcat branches such as Tomcat 10.1. For Tomcat 9, select the `web.xml` schema and Servlet API namespace of that generation.

**Common pitfall:** Migrating from Tomcat 9 to Tomcat 10+ moves the Servlet API from `javax.servlet.*` to `jakarta.servlet.*`, yet JDBC DataSource remains `javax.sql.DataSource` because `javax.sql` belongs to **Java SE**, not the Jakarta Servlet API. Do not rename it to `jakarta.sql.DataSource`.

`resource-ref` is the WAR's contract; Tomcat still must provide the real Resource/ResourceLink. Adding only this declaration in the WAR without container configuration causes `InitialContext.lookup()` to throw `NameNotFoundException`.

## 9. Looking up DataSource with InitialContext

Example helper holding only the JNDI name:

~~~java
package com.example.orders;

import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class DataSources {
    private DataSources() {}

    public static DataSource orders() throws NamingException {
        Context naming = new InitialContext();
        return (DataSource) naming.lookup("java:comp/env/jdbc/Orders");
    }
}
~~~

No DB URL, username, or password appears in Java. The exact same code runs across staging and production once the runtime provides the matching resource.

Many applications look up once when a component initializes and hold the `DataSource` reference rather than repeating lookups on every SQL call. `DataSource` is an abstraction shareable for **borrowing connections** across requests; never store a `Connection` shared across threads.

A common mistake is looking up `jdbc/Orders` from the JNDI root instead of `java:comp/env/jdbc/Orders`. In Tomcat's webapp naming context, the full name is the clearest choice.

## 10. @Resource injection can replace manual lookup

In container-supported injection components such as a Servlet:

~~~java
package com.example.orders.web;

import jakarta.annotation.Resource;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import javax.sql.DataSource;

@WebServlet("/orders")
public class OrdersServlet extends HttpServlet {

    @Resource(name = "jdbc/Orders")
    private DataSource ordersDataSource;

    @Override
    public void init() throws ServletException {
        if (ordersDataSource == null) {
            throw new ServletException("Missing jdbc/Orders");
        }
    }
}
~~~

`jakarta.servlet.*`/`jakarta.annotation.*` imports must match your Tomcat/Jakarta generation; `javax.sql.DataSource` stays unchanged. Annotation scanning/injection must be enabled by deployment configuration.

Injection **does not occur automatically on objects instantiated with `new`** in business code. If a framework manages services/repositories, pass the DataSource via framework dependency injection or constructor arguments.

When a DataSource is mandatory, failing startup or reporting readiness NOT_READY is much safer than silently falling back to an unintended database.

## 11. Borrowing and returning connections properly

Once you have the DataSource, borrow connections inside a bounded unit of work:

~~~java
package com.example.orders;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderQueries {
    private final DataSource dataSource;

    public OrderQueries(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws SQLException {
        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                return result.next();
            }
        }
    }
}
~~~

`try-with-resources` ensures `ResultSet`, `PreparedStatement`, and `Connection` close on scope exit. In a pool, `Connection.close()` usually **returns the logical connection to the pool** instead of closing the underlying TCP socket immediately.

Never stash a `Connection` in `HttpSession`, shared static fields, WebSocket Sessions, or JVM-long-lived fields lacking explicit lifecycle management. Each request/transaction should borrow and return within clear boundaries.

For manual transactions, explicitly commit/rollback and handle exceptions. When using a framework transaction manager, let the framework own connection scope per its contract; never manually close a framework-owned connection.

## 12. Connection pools are finite resources

Opening a fresh JDBC connection requires network setup, authentication, and potentially a TLS handshake. A pool reuses connections and bounds concurrency:

~~~text
Tomcat HTTP threads
  request A ----+
  request B ----+----> DataSource Pool (maxTotal = 30)
  request C ----+             |
  request D ----+             +--> Existing DB connections
                              |
                       Other requests wait
                       up to maxWaitMillis
~~~

| DBCP 2 property | General meaning | Risk if misconfigured |
|---|---|---|
| `maxTotal` | Total active connections allowed in the pool | Too high overloads DB; too low increases queuing |
| `initialSize` | Initial connections opened on startup | Too high slows startup and spikes DB load |
| `minIdle` | Minimum idle connections kept per policy | Consumes unneeded resources |
| `maxIdle` | Maximum idle connections kept per policy | Ties up DB resources during low traffic |
| `maxWaitMillis` | Max wait to borrow a connection | If unlimited, requests hang indefinitely |
| `testOnBorrow` | Validate connection before checkout | Adds overhead on every borrow |
| `validationQuery` | SQL validating connection | Unsuitable query causes failures or slowdowns |

A pool does not give a database infinite capacity. Adding HTTP threads without expanding DB capacity or fixing slow queries merely enlarges the borrow wait queue.

## 13. Pool limits must be calculated cluster-wide

Suppose you run 6 Tomcat nodes, each with `maxTotal=30`:

~~~text
6 instances × 30 connections = 180 potential connections
~~~

If rolling updates bring up a new node before an old node shuts down:

~~~text
7 concurrent instances × 30 = 210 potential connections
~~~

Before even counting other Context pools, background workers, migrations, jobs, admin/backups, and other services.

Compare total theoretical maxima against the database's `max_connections` or equivalent cap, plus headroom. Approximate formula:

~~~text
Maximum potential DB connections
  = SUM(pool maxTotal across all active app instances)
    + background/job pools
    + other services
    + admin and maintenance headroom
~~~

Do not size `maxTotal` solely from HTTP thread counts. Many requests skip the database, while certain background tasks hold connections long. Measure active/idle/borrow wait, query latency, lock contention, and DB capacity when sizing.

## 14. Timeouts and validation: controlling saturation

Timeouts do not replace one another:

| Type | What step it protects |
|---|---|
| JDBC connect timeout | Opening socket/establishing connection to DB |
| JDBC socket/read timeout | Reading bytes or waiting for DB response |
| DBCP `maxWaitMillis` | Borrowing from the pool when full |
| Query/statement timeout | Bounding runaway SQL statements |
| Validation timeout | Preventing endless connection checks |
| HTTP proxy/request timeout | Bounding response time at the web tier |

`testOnBorrow=true` catches stale connections yet adds validation cost. Depending on workload, pair idle checks with appropriate eviction policies. Never blindly turn off validation if databases/networks regularly sever idle connections.

Exact driver and pool parameters vary. Never copy DBCP 2's `maxWaitMillis` into an unsupported factory or misread time units.

When a pool saturates, measure the root cause: slow SQL, long transactions, network faults, connection leaks, or a truly undersized `maxTotal`. Raising pool size endlessly usually just shifts the bottleneck onto the database.

## 15. JDBC drivers and Tomcat classloaders

A Tomcat-created JNDI Resource may use a factory living in the **common/container classloader**. The JDBC driver must be visible to whichever classloader executes that factory.

Common layout:

~~~text
$CATALINA_BASE/
├── conf/Catalina/localhost/orders.xml
├── lib/
│   └── postgresql-xx.y.z.jar
├── webapps/
│   └── orders.war
└── logs/
~~~

In many Tomcat DBCP setups, putting the JDBC driver in `$CATALINA_BASE/lib` or Tomcat's configured common lib location is appropriate. Leaving the driver solely in `WEB-INF/lib` **does not guarantee** the common-loader pool factory can load it.

However, placing drivers in common lib affects all Contexts:

- Driver upgrades affect every app sharing the loader.
- Some apps may demand different driver versions.
- Restarts may be needed for the classloader to pick up new versions.
- Drivers can register with `DriverManager` and require lifecycle cleanup.

Pick driver placement according to actual factory/classloader ownership. Avoid casually duplicating driver versions across common lib and WARs.

## 16. Tomcat DBCP 2 and Tomcat JDBC Pool are not identical

| Aspect | Tomcat DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Example factory | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `org.apache.tomcat.jdbc.pool.DataSourceFactory` |
| App interface | `javax.sql.DataSource` | `javax.sql.DataSource` |
| Typical pool limit | `maxTotal` | `maxActive` |
| Borrow wait | `maxWaitMillis` | `maxWait` |
| Validation/eviction policies | Per DBCP 2 | Per Tomcat JDBC Pool |

Exact attribute names and behaviors depend on pool version; this table prevents confusing common names. Never swap only `factory` in XML while leaving old attributes unchanged assuming they still take effect.

If using HikariCP via a framework, you can manage the pool inside the framework instead of container JNDI. That is a valid architectural choice—just avoid creating **nested/duplicate pools** without understanding lifecycles and connection budgets.

## 17. Configuration is not encrypted secrets

Example **unsuitable for Git**:

~~~xml
<Resource name="jdbc/Orders"
          auth="Container"
          type="javax.sql.DataSource"
          username="orders_admin"
          password="production-password-in-git" />
~~~

Even though the resource sits outside the WAR, credentials still leak if the XML gets committed, pasted into tickets, logged, or stored in unprotected backups.

Sound design requires:

1. Code and WAR contain zero secrets.
2. Context files in version control contain zero plaintext secrets.
3. Runtime resolves references to vetted secrets securely.
4. The Tomcat service account reads only the secrets it strictly needs.
5. Logs and diagnostics never print passwords or full environments.
6. Rotation and old-credential revocation workflows exist.
7. Backups, artifacts, and crash dumps are protected according to sensitivity.

**JNDI provides resource abstraction, not password encryption.** Secret stores and least privilege are a separate security layer.

## 18. Property replacement in Context XML

Tomcat supports XML property replacement depending on enabled property sources. Some Tomcat versions provide `org.apache.tomcat.util.digester.EnvironmentPropertySource` to read environment variables when configured via system property `org.apache.tomcat.util.digester.PROPERTY_SOURCE`.

Example Resource using placeholders:

~~~xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="${ORDERS_DB_URL}"
              username="${ORDERS_DB_USER}"
              password="${ORDERS_DB_PASSWORD}"
              maxTotal="30" />
</Context>
~~~

In a setup supporting EnvironmentPropertySource, JVM startup options might include:

~~~text
-Dorg.apache.tomcat.util.digester.PROPERTY_SOURCE=org.apache.tomcat.util.digester.EnvironmentPropertySource
~~~

**Condition:** verify the property source class, syntax, and lookup precedence on your exact Tomcat version. Simply setting an `ORDERS_DB_PASSWORD` environment variable does not ensure Tomcat expands placeholders unless that mechanism is enabled.

Every secret-passing method carries risks:

- Passing passwords directly via `-Dorders.db.password=...` can expose them in command-line process listings.
- Environment variables can be read via process permissions or diagnostic dumps.
- Secret files can leak through bad file permissions, mounts, or backups.
- Secret managers still demand authentication, authorization, and auditing.

Treat no single delivery method as absolute security. For strict environments, rely on a security-reviewed secret manager / property source integration.

## 19. What does mounting a secret file mean?

Another pattern mounts secret files:

~~~text
Secret manager / platform
           |
           v
/run/secrets/orders-db-password
           |
           v
Approved property-source integration
           |
           v
Tomcat Resource -> DataSource -> Database
~~~

Important note: configuring `password="/run/secrets/orders-db-password"` in standard Tomcat DBCP XML treats the path string as the **literal password**, rather than reading file contents automatically. You need an integration that actually reads secret files or a platform-controlled bootstrap step.

Secret files must have minimal read permissions, live outside the document root, and never enter logs or built images. Updating a secret file on disk does not automatically update an existing pool's credentials; verify config and factory lifecycles.

Never use `chmod 777` to "fix" permission errors. Never copy secrets into web application directories servable over HTTP.

## 20. GlobalNamingResources and ResourceLink

If there is a valid reason to share one datasource across multiple Contexts, Tomcat allows declaring it in `GlobalNamingResources` and linking it into each app's naming context.

Example in `server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource
        name="jdbc/OrdersShared"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="${ORDERS_DB_URL}"
        username="${ORDERS_DB_USER}"
        password="${ORDERS_DB_PASSWORD}"
        maxTotal="30" />
</GlobalNamingResources>
~~~

Authorized Context links it:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/Orders"
        global="jdbc/OrdersShared"
        type="javax.sql.DataSource" />
</Context>
~~~

The application still looks up `java:comp/env/jdbc/Orders`, unaware of the global name. This reduces repeated XML, yet increases coupling:

- Multiple Contexts share one pool and one set of DB privileges.
- Changing the resource impacts multiple apps.
- Query bugs or pool exhaustion in one app impact the others.
- Sharing credentials can violate least privilege.

Never share a global resource purely for convenience. When apps have different trust levels, separate pools, DB accounts, or Tomcat instances accordingly.

## 21. Local Context Resource vs. Global Resource

~~~text
Tomcat Server
  GlobalNamingResources
    jdbc/Shared -> global pool
          |
          +-- ResourceLink in /orders
          +-- ResourceLink in /reports

  Context /billing
    jdbc/Billing -> dedicated pool

  Context /admin
    jdbc/Admin -> separate privileges
~~~

Choose resource scope by workload requirements:

| Scenario | Suitable model |
|---|---|
| Single app needing dedicated DB privileges | Per-Context Resource |
| Multiple apps legitimately sharing privileges and capacity | Controlled Global Resource + ResourceLink |
| Mutually untrusted apps | Separate Contexts/pools/credentials; potentially separate JVMs/Pods |
| Shared environment layout with distinct secrets | Config templates and separate secret references |

JNDI Resources do not create an airtight sandbox. Multiple webapps inside one JVM share infrastructure layers and face blast-radius risks if one app is compromised at the process level. Never use ResourceLink as a substitute for isolating sensitive workloads.

## 22. META-INF/context.xml vs. external descriptors

A WAR may contain `META-INF/context.xml` while Tomcat holds a separate descriptor at `conf/Catalina/localhost/orders.xml`:

~~~text
webapps/orders.war
  META-INF/context.xml

conf/Catalina/localhost/orders.xml
~~~

Tomcat applies Host policies such as `deployXML`, `copyXML`, and descriptor precedence rules. In some setups, an external descriptor copied from an earlier WAR remains active even after dropping in a newer WAR.

When an app keeps connecting to an old URL:

1. Confirm the exact instance and `CATALINA_BASE`.
2. Inspect the external Context descriptor.
3. Read `META-INF/context.xml` inside the active WAR if applicable.
4. Check `deployXML`/`copyXML` and Host deployment logs.
5. Verify the effective active Resource, not just source files.
6. Plan Context and lifecycle updates cleanly instead of deleting XML arbitrarily.

Never bundle production secrets into `META-INF/context.xml`, since anyone who can read the artifact can read them. When an external descriptor specifies `docBase`, avoid leaving the WAR where Host autoDeploy deploys a second copy unintentionally.

## 23. Changing configuration does not automatically rewire running connections

Decoupling URLs/passwords from the WAR eliminates **rebuilding** code on config changes. Still, an already-initialized pool does not automatically reload every secret/URL change.

| Change | Rebuild WAR? | Lifecycle action to assess |
|---|---|---|
| Password rotated in secret manager | No | Reload config / recreate pool or restart appropriately |
| Resource JDBC URL changed | No | Context reload/redeploy or restart per policy |
| maxTotal changed | No | Depends on whether pool permits live updates |
| JDBC driver JAR upgraded | Not necessarily | Usually classloader reload / restart depending on lib location |
| JNDI name changed in Java | Yes | Must update both WAR contract and Resource |
| Switched from local to global ResourceLink | No if logical name unchanged | Apply container config and verify |
| Database schema upgraded | Not necessarily | Requires separate migration and compatibility checks |

With `autoDeploy=true`, editing files in configBase can trigger redeployment. For apps holding active sessions or WebSockets, that disrupts live requests. In production, use rolling updates/draining where appropriate and verify health/readiness before re-admitting nodes.

Never edit an XML file on disk and declare a secret rotated while the running pool/JVM still uses old credentials.

## 24. Rotating credentials in the right order

A safe rotation workflow:

1. Inventory nodes, pools, database accounts, and privileges.
2. Prepare the new credential via DBA/IAM-supported tooling.
3. If supported by the platform, run a dual-credential overlap period with matching permissions.
4. Update the secret reference on a canary node.
5. Recreate the pool / redeploy or restart at the proper lifecycle scope.
6. Test borrowing connections, running real queries, and checking for auth errors.
7. Mark canary READY and roll through remaining nodes one by one.
8. Monitor connection counts and watch for connections still using old credentials.
9. Revoke old credentials once sure no service relies on them.
10. Record audit logs and retain a rollback plan.

Never revoke the old password before every node updates; existing open connections might not re-authenticate immediately, yet any new connection opened on un-updated nodes will fail.

If the DB does not support two active passwords for one account, plan an alternate cutover strategy and account for downtime. Never promise zero-downtime rotation merely because JNDI is used.

## 25. TLS between Tomcat and the database

JNDI does not encrypt the JDBC channel. Configure transport security per driver and database:

~~~text
Tomcat -> JDBC driver -> TLS connection -> Database
                               |
                          verify CA/SAN
                          verify hostname
~~~

Example PostgreSQL URL when supported by the driver:

~~~text
jdbc:postgresql://db-orders.internal.example:5432/orders?sslmode=verify-full
~~~

This is not a complete setup by itself; you must supply valid trust material and ensure the database certificate matches the hostname. Other drivers have their own TLS options.

Never fix CA/hostname errors in production by disabling certificate verification. Inspect truststores/CA bundles, SANs, certificate expiration, and DNS endpoints.

Backend networks also need firewalls/security groups restricting Tomcat access strictly to approved databases, plus least-privilege SQL permissions on the DB account. TLS, network ACLs, and DB authorization enforce distinct security boundaries.

## 26. Docker/Kubernetes: same image, separate runtime config

Typical layout:

~~~text
Approved image: Tomcat + orders.war + JDBC driver
           |
           +--- dev deployment + dev Config/Secret
           |
           +--- staging deployment + staging Config/Secret
           +--- prod deployment + prod Config/Secret
~~~

Principles:

- Image/WAR contains zero production passwords.
- Context descriptors can be mounted into the exact `CATALINA_BASE/conf/...` path.
- Secrets are delivered through approved platform mechanisms.
- Property sources/entrypoints resolve secrets for the Resource.
- Readiness reports READY only when essential DataSources work.
- Secret updates trigger appropriate lifecycle restarts rather than assuming live reload.

Illustrative Kubernetes mount fragment:

~~~yaml
volumeMounts:
  - name: orders-context
    mountPath: /usr/local/tomcat/conf/Catalina/localhost/orders.xml
    subPath: orders.xml
    readOnly: true
  - name: orders-secret
    mountPath: /run/secrets/orders
    readOnly: true
~~~

This is not a full Pod/Deployment manifest. Volumes, secret sources, ServiceAccounts, security contexts, and property lookup mechanics must all be designed. `/usr/local/tomcat` is just an example path for images matching that CATALINA_BASE layout; do not apply blindly to all images.

Mounting a Secret does not make Tomcat open the file to read passwords automatically. You must configure and test integration, and verify how Kubernetes updates volumes/subPaths and triggers restarts on config changes.

## 27. Observability: what should you monitor?

| Signal | Purpose |
|---|---|
| Active/idle connections | Does the pool have enough capacity? |
| Waiters and borrow wait time | Are requests stalling for connections? |
| Connection creation/auth errors | Credential rotation faults or DB unavailability? |
| Validation failures | Stale connections or network timeouts? |
| Query latency/timeouts | Is the bottleneck in SQL or the pool? |
| Database max connections/locks | Is the DB overloaded or deadlocked? |
| Resource creation errors | Factory, driver, property, or Context bugs |
| Context redeploy/restart events | Do errors coincide with config updates? |
| Secret access/rotation events | Unplanned credential changes? |

Tomcat/JDBC pools expose MBeans/JMX depending on factory and config; place exporters on secured admin/metrics channels. Never expose JMX publicly solely to scrape pool metrics.

Never log passwords, tokens, raw JDBC URLs containing secrets, session cookies, or full environments. Log logical resource names, error categories, timestamps, nodes, and approved correlation IDs.

Separate permanent configuration errors (missing Resource, nonexistent driver class) from transient DB outages: both can flip readiness to NOT_READY, yet require completely different runbooks.

## 28. JNDI/Resource troubleshooting table

| Symptom | Possible cause | Check |
|---|---|---|
| `NameNotFoundException` | Wrong name, missing Resource/ResourceLink, or wrong Context | `java:comp/env/jdbc/Orders` and active descriptor |
| `ClassCastException` | Wrong Resource type/factory or classloader conflict | `javax.sql.DataSource` and pool factory |
| `ClassNotFoundException: org.postgresql.Driver` | Driver invisible to factory's classloader | `$CATALINA_BASE/lib` and JDBC version |
| Pool fails to open connections | Bad URL, DNS, firewall, credentials, or DB down | JDBC errors, network, DB auth |
| XML still holds literal `${...}` | Property source disabled or wrong variable name | Startup config and property integration |
| `too many connections` | Combined pools across nodes too high | Cluster-wide maxTotal sum and headroom |
| Borrow timeout | Pool exhaustion, long transactions, or connection leaks | Waiters, active/idle, query latency |
| Query `permission denied` | DB account lacks grants | Verify GRANTs per schema |
| DB TLS handshake error | Wrong trust CA/SAN/hostname | Driver TLS policy and certificate |
| Staging OK, production FAIL | ConfigBase, secret, driver, or network differs | Compare manifests without exposing secrets |
| Secret rotated yet old password persists | Pool has not reloaded config | Inspect lifecycle and rotation steps |
| New WAR still hits old URL | External descriptor or copyXML in effect | ConfigBase, HostConfig logs |
| Connection leak | Missing close or long-held transactions | try-with-resources, pool monitoring |
| Driver fails after Tomcat upgrade | Driver/JDK/classloader incompatibility | Driver support matrix |
| Resource exposed to unrelated Context | Overly broad global config or wrong ResourceLink | Audit scopes and permissions |

Investigation order: **instance → Context → JNDI name → Resource/factory → driver classpath → secret resolution → network/TLS → database auth → pool/SQL**. Never hardcode credentials into source code as a "quick fix" for a lookup failure.

## 29. Lab exercise: one WAR, two configurations

**Goal:** build `orders.war` once and run it on two Tomcat instances against two separate test databases.

Setup:

1. Stand up local and staging Tomcats with independent `CATALINA_BASE` directories.
2. Deploy the exact same WAR and verify matching checksums.
3. Place the JDBC driver in the proper location for the pool factory.
4. Define separate `conf/Catalina/localhost/orders.xml` files on each instance.
5. Keep the same `jdbc/Orders` name while varying URLs/credentials per environment.
6. Enable property replacement / secret source properly.
7. Include an internal endpoint testing the DataSource without returning sensitive data.

Illustrative endpoint check:

~~~bash
curl -i --connect-timeout 3 \
  http://127.0.0.1:8080/orders/internal/health/ready
~~~

Verify:

- Source code contains no DB URLs or passwords.
- Each instance reaches only its own database.
- With an intentionally wrong JNDI name, the app fails clearly on config without falling back.
- With a missing driver, logs pinpoint the classpath issue rather than blaming DB downtime.
- When the DB goes down, borrow/connect timeouts stay bounded.
- Scaling replicas stays within the total DB pool budget.
- When credentials change, only reloaded nodes pick up the new secret.
- Across redeploys, committed business state in the DB remains accurate.

Never use real customer data or real credentials in labs. Never expose detailed readiness endpoints publicly.

## 30. Migrating from hardcoded DriverManager to DataSource

Migration roadmap:

1. Inventory every connection creation site, JDBC URL, account, and artifact containing secrets.
2. Define the `jdbc/Orders` contract and required DB privileges.
3. Configure Resources/drivers/secrets on local and staging.
4. Refactor `DriverManager.getConnection(...)` into `DataSource.getConnection()` behind an abstraction.
5. Enforce `try-with-resources`, timeouts, and transaction boundaries.
6. Run integration tests using Tomcat's exact factory and driver.
7. Verify pool metrics and business queries.
8. Deploy configurations first, then roll out the new WAR via canary/rolling update.
9. Revoke any credentials that were ever hardcoded—do not merely delete lines in code.
10. Audit old artifacts, repository history, and logs for leaked secrets.

Deleting a password in a new commit **does not erase Git history or previously published WAR copies**. Any committed secret must be rotated and mitigated under organizational security policy.

A clean migration lets development ship new application versions without needing production DB secrets, while operations can tune pool policies without touching business code.

## 31. Release manifests and configuration rollbacks

Decoupling configuration creates two lifecycles: application artifacts and runtime resources. Track versions of both:

~~~text
Deployment manifest:
  Application artifact: orders-1.6.0.war
  Artifact checksum: sha256:...
  Tomcat/Java version: approved build
  JDBC driver version: approved build
  Context config version: orders-jndi-config-v12
  Secret reference: orders-db-credential-current
  Target environment: production
~~~

Release workflow:

- Validate XML, resource-ref, and attribute names prior to deploy.
- Confirm factory/driver availability on target instances.
- Verify secret references are accessible to the service identity.
- Canary one node, checking health/readiness and smoke queries.
- Monitor pool and DB connection counts throughout rolling updates.
- Admit traffic only when Context is truly READY.
- Keep rollback ready for **WAR, Context config, and secret references**, not just the WAR.
- Audit who changed URLs, pool sizes, or passwords, and when.

Never tweak nodes manually in ways that leave persistent configuration drift. For multiple pools, plan capacity against peak node counts during rollouts.

## 32. Misconceptions to avoid

**"Using JNDI encrypts the password."** False. JNDI is a naming and lookup mechanism, not a secret vault.

**"Putting passwords in environment variables is always completely safe."** False. Environment variables, secret mounts, and property sources all need tight permissions, protection from diagnostic leaks, and rotation.

**"Editing Context XML makes the pool automatically pick up new settings."** Not guaranteed. Verify Context and factory lifecycles.

**"Tomcat 10 renamed `javax.sql.DataSource` to `jakarta.sql.DataSource`."** False; JDBC belongs to Java SE.

**"Putting the driver in the WAR is always enough for JNDI pools."** Uncertain because factories in the common classloader often cannot see webapp-classloader drivers.

**"A pool with maxTotal=30 across six nodes uses at most 30 connections."** False; the cap applies per pool instance, reaching at least 180 before accounting for other consumers.

**"GlobalNamingResources creates a separate pool per app."** Not necessarily; ResourceLinks can point to the exact same shared resource.

**"Using a DataSource handles every DB outage automatically."** No. Timeouts, validation, retries, circuit breakers, and readiness must be engineered separately.

**"An identical WAR guarantees identical behavior in every environment."** No. Networks, DB permissions, configs, JDKs, drivers, secrets, and schemas still differ.

## 33. Production checklist

**Application and Tomcat**

- WAR references only stable JNDI names and the standard `DataSource` interface.
- `Resource`, `ResourceLink`, and `resource-ref` configurations match precisely.
- Verified exact CATALINA_BASE, Host/Context, external descriptors, and deployXML/copyXML rules.
- JDBC driver sits in a classloader visible to the factory.
- Zero hardcoded connections/credentials in source code or WAR.
- Do not share global resources across differently privileged apps without explicit justification.

**Security**

- Secrets pulled from controlled runtime sources; property source integration tested.
- Zero secrets in Git, command lines, logs, or unprotected backups.
- Least-privilege DB accounts with auditing and rotation.
- Network access to DB restricted; TLS and hostname verification follow policy.
- No endpoints allowing users to look up arbitrary JNDI names.

**Performance and operations**

- Pool sizing accounts for the whole cluster, peak rollout overlap, and DB limits.
- Appropriate borrow/connect/query/validation timeouts configured.
- Connections always returned via try-with-resources or framework mechanisms.
- Active/idle/waiters and connection/auth errors monitored.
- Readiness reflects critical dependencies without heavy queries per probe.
- Plans exist for config/secret updates, draining, canary rollouts, and rollbacks.
- Manifests link artifact digest, config version, and secret reference.

## 34. Conclusion

**Decoupling connection details from the application package** in Tomcat means putting resource configuration into Context/Resource and using a secure runtime mechanism to inject secrets, while the WAR simply looks up JNDI names against standard interfaces like `javax.sql.DataSource`. The exact same WAR runs across environments, and operators can adjust database URLs, pool policies, or credentials without modifying application code.

Still, production readiness does not stop at `<Resource>` and `InitialContext.lookup()`. It demands proper driver/classloader placement, clear Resource scopes, cluster-wide pool budgeting, proper connection lifecycle code, TLS and least-privilege DB accounts, and tested rotation/redeploy workflows. **JNDI establishes the configuration boundary; secret management, least privilege, observability, and release discipline are what keep that boundary safe in real operations.**
