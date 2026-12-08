# UserDatabaseRealm, JDBCRealm, and DataSourceRealm

When a Java web application uses **container-managed security**, Apache Tomcat can handle verifying user identities and roles before a servlet is invoked. Tomcat uses a component called a **Realm** to look up user records, check credentials, and supply role sets for authorization. Three commonly cited data-source approaches are **UserDatabaseRealm**, **JDBCRealm**, and **DataSourceRealm**.

An essential compatibility point: **JDBCRealm is a legacy option, deprecated in Tomcat 9 and removed starting in Tomcat 10**. On Tomcat 10.1/11, when storing users in a relational database, use `DataSourceRealm` or another appropriate authentication solution. `UserDatabaseRealm` remains useful for small, internal, or test environments, though it is not an optimal design for systems with large numbers of accounts.

This lesson focuses on how the three Realms connect data sources to Tomcat's authentication/authorization mechanisms, alongside configuration examples, password storage, JNDI, version limits, and safe operational practices.

## Learning objectives

After this lesson, you will be able to:

- Explain the responsibilities of `Realm`, `Authenticator`, `Principal`, and roles in Catalina.
- Understand Realm scoping across Engine, Host, and Context and how to configure `web.xml` for container-managed security.
- Declare `UserDatabaseRealm` with a global JNDI `UserDatabase` and `tomcat-users.xml`.
- Recognize legacy `JDBCRealm`, its single-connection bottleneck, and how to migrate to `DataSourceRealm`.
- Configure `DataSourceRealm` using a JNDI DataSource with `users`/`user_roles` tables and a connection pool.
- Understand `CredentialHandler`, password hashing, when role changes take effect, and lockout mechanisms.
- Troubleshoot 401/403 errors, JNDI lookups, drivers, SQL, role mappings, and connection pools.
- Choose the appropriate Realm for Tomcat 9, 10.1/11, and production security requirements.

## 1. Where does a Realm fit in the authentication process?

Tomcat can process requests according to declarative application security: `web.xml` specifies which URLs/methods to protect and which roles are permitted; the Authenticator dictates how users prove identity (BASIC, FORM, CLIENT-CERT, or other supported mechanisms). The **Realm** provides credential verification and retrieves the roles attached to that identity.

```text
Client requests /catalog/admin
           |
           v
HTTP Connector / Coyote
           |
           v
Engine -> Host -> Context
           |
           v
Security constraints + Authenticator (Tomcat)
           |
           | Unauthenticated: challenge / login flow
           v
Realm.authenticate(credentials)
           |
           +---- failure -> no Principal -> deny/challenge
           |
           +---- success -> Principal + roles
                                     |
                                     v
                         Evaluate security-constraint
                                     |
                     +---------------+---------------+
                     |                               |
                 Lacks role                      Permitted
                     |                               |
                    403                     Filter chain -> Servlet
```

This diagram is a conceptual model: exact execution order also depends on authentication type, Valves, active login sessions, and Tomcat version. **A Realm does not process application URLs directly**, is not a servlet filter, and does not replace business logic. Servlet-level authorization protects only declared URLs/methods and roles; per-object permission checks (such as whether an order belongs to the right user) must still run in the application layer.

### 1.1. Authentication differs from authorization

| Concept | Question | Typical component |
|---|---|---|
| Authentication | Who sent the request? Are the credentials valid? | Authenticator + Realm/CredentialHandler |
| Principal | Identity accepted by the container | `java.security.Principal` via Servlet API |
| Role-based authorization | Does the user hold the role required for this URL/method? | `security-constraint`, Realm, Authenticator |
| Resource-level authorization | Is the user allowed to modify *order 42*? | Application service/business policy |

An authenticated Principal does not mean unrestricted permissions. Conversely, a user existing in the database may still fail login if the credential does not match the hashing algorithm or if the account is locked by another protective layer.

### 1.2. Realm configuration scope in Catalina

A Realm is attached to one of these containers: `Engine`, `Host`, or `Context`. A higher-level Realm is inherited by child containers unless they configure their own Realm. Each Engine/Host/Context normally has at most one direct Realm, though `CombinedRealm` or `LockOutRealm` can nest child Realms.

```text
Server
└── Service
    └── Engine [Realm A]
        ├── Host: example.test
        │   ├── Context: /catalog  -> inherits Realm A
        │   └── Context: /admin    -> Realm B (overrides)
        └── Host: internal.test     -> inherits Realm A
```

If a system has both Tomcat administrative accounts and business accounts, avoid sharing one account/role set just because two apps share a Host. Consider Context-scoped Realms or separate instances/identity sources when access isolation is needed.

## 2. Comparing the three implementations

| Criterion | UserDatabaseRealm | JDBCRealm (legacy) | DataSourceRealm |
|---|---|---|---|
| Class | `org.apache.catalina.realm.UserDatabaseRealm` | `org.apache.catalina.realm.JDBCRealm` | `org.apache.catalina.realm.DataSourceRealm` |
| Identity source | JNDI `UserDatabase`; typically XML | JDBC driver + direct connection | JNDI JDBC DataSource |
| Version support | Tomcat 9/10/11 | **Tomcat 9 and earlier; removed in 10** | Tomcat 9/10/11 |
| Initial data | Usually loaded from `tomcat-users.xml` | Queries user/role via SQL | Queries user/role via SQL |
| DB concurrency | No DB if XML-backed | Single connection; auth must synchronize | Pool handles concurrent authentications |
| Account updates | Via UserDatabase API/JMX, XML source, or compatible backend | Via DB administration system | Via DB administration system |
| Suitable scale | Small, infrequent changes | Maintaining legacy systems only | Better suited to relational identity stores |
| Main risks | Credential file, write/JMX permissions, scale | Bottleneck, deprecated/removed | Pool sizing, JNDI scope, DB availability, secret handling |

**Quick selection:** small environments or simple internal admin setups can use `UserDatabaseRealm`; legacy apps still on Tomcat 9 may use `JDBCRealm` but should plan migration; systems keeping accounts/roles in an RDBMS typically choose `DataSourceRealm`. If business needs include MFA, federation, OIDC/SSO, or complex account policies, a basic `users`/`roles` table Realm may be insufficient; consider a dedicated identity system.

## 3. Configuring `web.xml` so Tomcat actually uses the Realm

Declaring `<Realm>` in `server.xml` alone **does not automatically require login for every endpoint**. The application must declare protected areas and an authentication method, or use another suitable container security mechanism.

Example in `WEB-INF/web.xml` protecting `/admin/*` URLs for the `catalog-admin` role:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Catalog admin pages</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>catalog-admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Catalog Training</realm-name>
</login-config>

<security-role>
    <role-name>catalog-admin</role-name>
</security-role>
```

This is a **fragment** to place inside a valid `<web-app>` with element ordering matching the application's schema. Because **`<http-method>` is omitted**, the constraint protects all HTTP methods for `/admin/*`. Listing only `GET`/`POST` can leave other methods outside the constraint and create method-specific gaps; check `HEAD`, `PUT`, `DELETE`, and extension methods against the application contract.

Use `BASIC` only over verified HTTPS; BASIC credentials in the header are trivially decoded and are not protected by Base64 encoding. `CONFIDENTIAL` demands secure transport, yet Connectors and reverse proxies must still be configured accurately for HTTPS/scheme/redirects; declaring it in `web.xml` does not provision TLS certificates automatically.

### 3.1. What does a Java Servlet see after authentication?

```java
package com.example.catalog.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.security.Principal;

@WebServlet("/admin/whoami")
public final class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        Principal principal = request.getUserPrincipal();
        if (principal == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        boolean isAdmin = request.isUserInRole("catalog-admin");
        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
                "authenticated=" + principal.getName()
                + ", catalog-admin=" + isAdmin);
    }
}
```

This example displays identity in a lab environment; do not expose endpoints enumerating user details or roles to untrusted clients. For endpoints already covered by a security constraint, Tomcat normally blocks unauthenticated or under-privileged requests **before** entering the Servlet, though checking `getUserPrincipal()` helps illustrate the API.

**Distinguishing responses:** 401 is typically returned when unauthenticated or when credentials fail with a challenge; 403 when authenticated without sufficient permissions. With FORM authentication, users may be redirected to a login page before receiving a final status; do not expect identical status codes across every authenticator.

## 4. UserDatabaseRealm: authenticating via JNDI UserDatabase

`UserDatabaseRealm` does not read a user list directly from a Realm attribute. Instead, it looks up a resource implementing `org.apache.catalina.UserDatabase` via JNDI. The common backend for this resource is the XML file `$CATALINA_BASE/conf/tomcat-users.xml`.

```text
Container-managed authentication
             |
             v
UserDatabaseRealm
             |
             | resourceName="UserDatabase"
             v
Global JNDI: UserDatabase
             |
             v
MemoryUserDatabaseFactory
             |
             v
$CATALINA_BASE/conf/tomcat-users.xml
```

### 4.1. Declaring the global UserDatabase resource

In `$CATALINA_BASE/conf/server.xml`, under `Server`:

```xml
<GlobalNamingResources>
    <Resource
        name="UserDatabase"
        auth="Container"
        type="org.apache.catalina.UserDatabase"
        description="Catalog lab user database"
        factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
        pathname="conf/tomcat-users.xml"
        readonly="true" />
</GlobalNamingResources>
```

`pathname` is relative to `CATALINA_BASE`. `readonly="true"` helps prevent accidental overwrites via the `UserDatabase` API, though it does **not** replace OS file permissions. This resource lives in the global JNDI namespace; web applications cannot read it by default without an explicit `ResourceLink`. Realms configured at Engine/Host can reference global resources directly.

### 4.2. Realm referencing the resource

Example in `server.xml`, placed inside `Engine`:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="120000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

The nested `CredentialHandler` is an **illustrative** configuration to verify PBKDF2-stored credentials; iteration counts and costs must be benchmarked on your running Java/Tomcat version. Every credential in the user file must be generated with the **exact algorithm and format** this handler can verify. Never swap handlers on a live Realm serving users without a hash migration and rollback plan.

### 4.3. Structure of tomcat-users.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="catalog-viewer"/>
    <role rolename="catalog-admin"/>

    <user username="lab-reader"
          password="REPLACE_WITH_GENERATED_PBKDF2_HASH"
          roles="catalog-viewer"/>

    <user username="lab-admin"
          password="REPLACE_WITH_GENERATED_PBKDF2_HASH"
          roles="catalog-viewer,catalog-admin"/>
</tomcat-users>
```

The strings `REPLACE_WITH_GENERATED_PBKDF2_HASH` **are not valid hashes** and **cannot be used as login passwords**. Before running the lab, generate hashes using a tool compatible with `CredentialHandler`; never commit real passwords or real hashes to a repository. Tomcat Manager administrative accounts such as `manager-gui` should be separated from application roles like `catalog-admin` and granted only to personnel who truly require them.

### 4.4. How do user and role updates take effect?

`UserDatabaseRealm` typically loads the XML contents into the resource when Tomcat starts. Resource data can be edited via APIs/JMX and, depending on `watchSource` configuration or operational setup, the file may be monitored for reload on changes. **Do not assume every manual file edit takes effect instantly:** verify the behavior of `MemoryUserDatabaseFactory`, `watchSource`, write permissions, and your Tomcat version.

With `UserDatabaseRealm`, the default Principal may remain linked to `UserDatabase` so role updates are reflected during permission checks; setting `useStaticPrincipal="true"` switches to a more static Principal, which helps in some serialization scenarios while changing how role updates affect already logged-in sessions.

`UserDatabaseRealm` suits small, relatively static configurations; it is not meant to scale to millions of accounts, high-volume password resets, or intricate permission management.

## 5. JDBCRealm: understanding legacy configuration and limits

`JDBCRealm` once allowed Tomcat to open a direct JDBC connection and query users/roles. However:

- Tomcat 9 marked `JDBCRealm` **deprecated**.
- Tomcat 9 documentation explicitly states `JDBCRealm` was removed starting in **Tomcat 10**.
- `JDBCRealm` holds **a single DB connection** and synchronizes authentication calls to avoid concurrent use of that connection; high authentication load can create a severe bottleneck.
- **Do not use** `org.apache.catalina.realm.JDBCRealm` for new configurations on Tomcat 10.1 or 11.

### 5.1. Recognizing legacy configuration files

This is a **legacy example for reading/migrating on Tomcat 9**, not a recommended template to deploy:

```xml
<!-- LEGACY ONLY: Tomcat 9, do not use on Tomcat 10/11 -->
<Realm className="org.apache.catalina.realm.JDBCRealm"
       driverName="org.postgresql.Driver"
       connectionURL="jdbc:postgresql://db.internal.example:5432/identity"
       connectionName="realm_reader"
       connectionPassword="REPLACE_WITH_MANAGED_SECRET"
       userTable="users"
       userNameCol="user_name"
       userCredCol="password_hash"
       userRoleTable="user_roles"
       roleNameCol="role_name" />
```

This helps identify the attributes to migrate: `driverName`, `connectionURL`, `connectionName`, and `connectionPassword` move to the new DataSource; table/column mapping attributes remain on `DataSourceRealm`. Avoid storing plaintext DB passwords in `server.xml` and never commit secrets to source control.

### 5.2. Why is a single connection a problem?

Suppose an authentication DB query takes 30 ms and only one lookup can use the connection at a time. Queueing latency can spike sharply under concurrent authentication requests, even when the Connector has hundreds of worker threads. Increasing `maxThreads` **will not** remove the bottleneck inside `JDBCRealm`.

A single connection is also fragile against network/DB blips, potentially requiring reconnects while waiting authentication requests pile up. `DataSourceRealm` uses a DataSource/pool so queries can spread across multiple connections with proper timeouts, validation, and pool bounds.

## 6. DataSourceRealm: user/role source via JNDI JDBC DataSource

`DataSourceRealm` accepts the JNDI name of a Tomcat-managed `DataSource`. It does not manage business users or alter DB schemas; it uses configured tables/columns to verify credentials and retrieve roles.

```text
Authenticator
      |
      v
DataSourceRealm
      |
      | dataSourceName="jdbc/RealmDB"
      v
JNDI DataSource
      |
      v
Connection Pool
      |
      +---- JDBC connection A ---> identity database
      +---- JDBC connection B ---> users / user_roles
      +---- JDBC connection C ---> lookup credentials/roles
```

### 6.1. Minimal schema design

Conceptual schema example (adjust syntax for PostgreSQL/MySQL/your actual DB):

```sql
CREATE TABLE users (
    user_name VARCHAR(128) PRIMARY KEY,
    password_hash VARCHAR(512) NOT NULL
);

CREATE TABLE user_roles (
    user_name VARCHAR(128) NOT NULL,
    role_name VARCHAR(128) NOT NULL,
    PRIMARY KEY (user_name, role_name),
    FOREIGN KEY (user_name) REFERENCES users(user_name)
);
```

`password_hash` must store hashed/salted credentials formatted for `CredentialHandler`, never plaintext. Indexing `user_name` keeps user/role lookups fast. This example excludes account status, groups, tenants, or lockout timestamps; if the application requires those policies, build complementary mechanisms. Do not expect `DataSourceRealm` to interpret `disabled`, `expires_at`, or hierarchical role columns automatically without custom configuration/plugins.

### 6.2. Declaring the JDBC DataSource

For an Engine/Host-scoped Realm, use a Tomcat-level global DataSource. **Partial** `server.xml` example:

```xml
<GlobalNamingResources>
    <Resource name="jdbc/RealmDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/identity"
              username="realm_reader"
              password="INJECT_FROM_SECRET_STORE"
              maxTotal="20"
              maxIdle="5"
              minIdle="2"
              maxWaitMillis="10000"
              validationQuery="SELECT 1"
              testOnBorrow="true" />
</GlobalNamingResources>
```

This is an **illustrative example**, not copy-paste ready for production: you need the matching PostgreSQL driver, verify the pool factory for your Tomcat release, configure TLS/DB CA validation, inject secrets securely, and tune database limits. The type remains `javax.sql.DataSource` because it is part of the **JDK JDBC API**, not the `javax.servlet` namespace; it stays `javax.sql.DataSource` even when applications use `jakarta.servlet` on Tomcat 10/11.

If the Tomcat-level pool must load the driver, place the JDBC driver JAR on a classpath visible to the Common classloader such as `$CATALINA_BASE/lib`, rather than bundling it solely inside the WAR. The `realm_reader` account needs only `SELECT` privileges on the user/role tables. A separate administrative application handles creating/deleting accounts and granting roles; `DataSourceRealm` never mutates them.

### 6.3. Configuring the Realm to reference the DataSource

Place the Realm inside the appropriate `Engine` or `Host`:

```xml
<Realm className="org.apache.catalina.realm.DataSourceRealm"
       dataSourceName="jdbc/RealmDB"
       localDataSource="false"
       userTable="users"
       userNameCol="user_name"
       userCredCol="password_hash"
       userRoleTable="user_roles"
       roleNameCol="role_name">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="120000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

`dataSourceName` must match the global resource's JNDI name. `localDataSource="false"` selects a global DataSource and is also the default. The Realm queries only the configured columns; if database schema names change, update both the Realm configuration and DB migrations together.

### 6.4. DataSource placed at Context: `localDataSource=true`

If the Realm belongs to a single `Context`, you can declare the `Resource` inside that Context and set `localDataSource="true"`. The example below is a **standalone Context** separate from the global example above:

```xml
<Context>
    <Resource name="jdbc/LocalRealmDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/identity"
              username="realm_reader"
              password="INJECT_FROM_SECRET_STORE"
              maxTotal="10" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           localDataSource="true"
           dataSourceName="jdbc/LocalRealmDB"
           userTable="users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="120000"
            saltLength="16"
            keyLength="256" />
    </Realm>
</Context>
```

`CredentialHandler` in the Realm must match the PBKDF2 data stored in the DB; the numbers remain lab illustrations. A Realm on an Engine/Host should not point to a JNDI resource living exclusively inside a child Context's namespace; the parent cannot see that local resource automatically.

### 6.5. Notes on data lookup and role changes

When a fresh authentication is needed, the Realm can query current user/role records in the DB. However, **an authenticated Principal may be cached in the session/Authenticator** depending on the login method. With `DataSourceRealm`, updating a password or role in the DB **does not necessarily revoke permissions on all already logged-in sessions immediately**. Immediate revocation requires session revocation, reauthentication, or policies at the application/identity-service layer.

`DataSourceRealm` fits simple user/role schemas. It is not an ORM, does not create tables automatically, does not manage password resets or MFA, and does not enforce resource-level authorization beyond declared constraints/roles.

## 7. CredentialHandler: never store plaintext passwords

`CredentialHandler` is the Tomcat component that compares user-supplied credentials against records stored by the Realm. If no handler is declared, Tomcat defaults to `MessageDigestCredentialHandler`; **never rely on defaults for password policy**, because omitting an algorithm can fall back to plaintext comparison.

```text
User submits password
         |
         v
Authenticator
         |
         v
Realm fetches stored credential
         |
         v
CredentialHandler.matches(raw, stored)
         |
         +---- true  -> Principal/roles
         +---- false -> authentication fails
```

Tomcat supports `SecretKeyCredentialHandler` backed by JDK's `SecretKeyFactory`, such as PBKDF2. Stored credentials follow the Tomcat format:

```text
hexSalt$iterationCount$hexDerivedKey
```

Never use bare SHA-256, MD5, SHA-1, or plaintext for new password storage. When generating hashes, use a unique random salt per password, a work factor sufficient for your current threat model, algorithm/version tracking, and authentication latency testing. PBKDF2 fits Tomcat's standard handler; if an existing identity service already uses Argon2id/bcrypt, retain the identity service's hashing mechanism rather than arbitrarily changing formats.

### 7.1. Generating compatible hashes

`$CATALINA_HOME/bin/digest.sh` or `digest.bat` provides a utility to generate credentials for Tomcat's supported algorithms/handlers. Option syntax can vary by release; run `-help` or check documentation for your exact version and **never pass production passwords directly in shell history or command lines**. Use a dedicated provisioning tool to generate correctly formatted hashes and store them securely.

Never craft a custom `password_hash` using a library that happens to share an algorithm name and assume it matches `CredentialHandler`: encoding, salt, work factor, key length, and string serialization must match exactly. Test with a lab account before loading production databases.

### 7.2. Reusing credential hashes during migration

When migrating from Tomcat 9 `JDBCRealm` to `DataSourceRealm`, avoid bulk-changing password hashes unnecessarily. Keep `userCredCol`, choose a `CredentialHandler` capable of reading the current format, and plan hash upgrades upon successful authentication per policy. If a legacy system still stores plaintext, execute a controlled migration plan rather than simply changing the Realm class name.

Never log passwords, Authorization headers, session cookies, hashes, or connection strings containing secrets. Protect `tomcat-users.xml`, `server.xml`, and secret stores under least privilege.

## 8. Permissions and role mapping: common pitfalls

In `web.xml`, `catalog-admin` is a **logical role** requested by the application. The Realm must return roles matching the names/mappings applied by the container. Common errors include:

- Typing `catalog_admin` in the DB while `web.xml` expects `catalog-admin`.
- Assigning `manager-gui` to every user just to "reuse Tomcat accounts" in the app.
- Adding a security constraint for `GET` while omitting `POST`/`DELETE`.
- Writing an empty `<auth-constraint/>` thinking it allows all logged-in users; in Servlet security, an empty constraint can **forbid access**.
- Confusing `*` and `**` in role constraints, or relaxing `allRolesMode` without understanding the security impact.
- Treating a container-level role as sufficient to permit access to records belonging to another tenant.

Keep `allRolesMode="strict"` unless there is a specific, evaluated compatibility requirement. When using `security-role-ref` to alias servlet logical roles, verify how `isUserInRole` resolves them.

## 9. LockOutRealm and brute-force limits

Basic Realms do not include brute-force protection by default. Tomcat provides `LockOutRealm`, a wrapper Realm that nests another Realm to throttle repeated failed login attempts.

Illustrative example:

```xml
<Realm className="org.apache.catalina.realm.LockOutRealm"
       failureCount="5"
       lockOutTime="300">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Realm>
```

The snippet illustrates Realm nesting without a `CredentialHandler` for a hashed user file; configure a handler as shown in section 4.2 inside the child Realm for real use. Verify the exact meaning/units of `failureCount` and `lockOutTime` for your version; these values are not recommended production thresholds.

Local lockout inside one Tomcat instance **does not automatically provide distributed rate limiting** across multiple nodes. Combine proxy/identity-provider controls, brute-force monitoring, MFA where required, and defenses against account-lockout DoS. Never configure a fallback allowing authentication against a "weaker" Realm on DB errors without assessing the risk.

### 9.1. CombinedRealm and fallback risks

`CombinedRealm` tries child Realms in order; the first Realm that authenticates successfully determines the returned `Principal` and roles. It helps when multiple identity sources must coexist, yet it does not merge roles across all sources and does not guarantee fail-closed semantics in every configuration. If two sources share a username with different privileges, Realm order alters access rights. Design clear account namespaces and fallback policies.

## 10. Differences in role updates and Principal caching

When user/role updates take effect directly impacts account locking and privilege revocation.

| Source/Realm | When the source changes | For already-authenticated sessions |
|---|---|---|
| `UserDatabaseRealm` | Resource can be updated via API/JMX or XML reload per config | By default may reflect updated roles while Principal stays linked to UserDatabase; `useStaticPrincipal` alters this |
| `JDBCRealm` (Tomcat 9) | Queries DB on next authentication | Already-authenticated Principal/roles may persist until re-login |
| `DataSourceRealm` | Queries DB on next authentication | Already-authenticated Principal/roles may persist until re-login |

Actual behavior also depends on BASIC/FORM authentication, sessions, SSO, and plugins. If an admin revokes the "admin" role at 10:00, never assume a 10:01 request on an existing FORM session will be blocked merely because the DB changed. Test revocation flows, session/SSO cache invalidation, and service-layer permission checks whenever immediate revocation is required by policy.

## 11. Migrating JDBCRealm to DataSourceRealm

Safe migration steps for a legacy service on Tomcat 9:

1. **Snapshot current config:** record Realm scope, driver, URL, user/role schema, `CredentialHandler`, password hash format, and login config.
2. **Confirm target version:** Tomcat 10.1/11 no longer includes `JDBCRealm`; Java web applications must also migrate `javax.servlet` to `jakarta.servlet` when moving from Tomcat 9 to 10+.
3. **Create JNDI DataSource:** configure pool, JDBC driver in the right classloader scope, TLS to DB, read-only database account, and secret injection.
4. **Migrate mapping:** preserve `userTable`, `userNameCol`, `userCredCol`, `userRoleTable`, and `roleNameCol`, switching the Realm class to `DataSourceRealm` with `dataSourceName`.
5. **Preserve credential verification:** verify compatible hashes/handler; never fall back to plaintext.
6. **Verify logical roles:** `security-constraint` and `isUserInRole` must match roles returned from the DB.
7. **Functional testing:** valid/invalid logins, 401/403, single/multi-role users, disabled users, password changes, role changes, timeouts, and logout.
8. **Load testing:** concurrent logins, slow DB, exhausted pool, DB restart or timeouts.
9. **Staging/canary deploy:** inspect logs, pool/JMX metrics, and error rates; keep a rollback plan to previous artifacts/configs per release procedure.

### 11.1. Migration attribute mapping table

| Legacy JDBCRealm | New location | Notes |
|---|---|---|
| `driverName` | JNDI Resource `driverClassName` | Driver must sit on appropriate container classpath |
| `connectionURL` | JNDI Resource `url` | Configure TLS and network policy |
| `connectionName` | JNDI Resource `username` | Grant `SELECT` only on needed tables |
| `connectionPassword` | Secret injected into Resource | Never commit to version control |
| `userTable` / `userNameCol` | `DataSourceRealm` | Keep exact table and column names |
| `userCredCol` | `DataSourceRealm` | Preserve hash format; verify `CredentialHandler` |
| `userRoleTable` / `roleNameCol` | `DataSourceRealm` | Verify username/role join |
| Single JDBC connection | JNDI connection pool | Configure `maxTotal`/timeouts/validation for load |

Never declare migration complete just because Tomcat starts cleanly. A Realm may only throw JNDI/SQL errors when the first user attempts to log into a protected URL.

## 12. Testing with curl and the Servlet API

Suppose the app runs over HTTPS at `https://catalog.example.test/catalog/admin/whoami` with Basic authentication configured for the lab.

```bash
# No credentials supplied: typically returns 401 challenge.
curl -i https://catalog.example.test/catalog/admin/whoami

# curl prompts for password in terminal when only username is provided.
curl -i --basic --user lab-admin \
  https://catalog.example.test/catalog/admin/whoami

# Valid account lacking required role: expect 403.
curl -i --basic --user lab-reader \
  https://catalog.example.test/catalog/admin/whoami
```

Run in a lab environment with trusted certificates and accounts created with valid hashes. Never pass `-u user:password` containing real passwords into scripts, process arguments, or shell history. Never disable certificate validation to "fix" a realm error; separate TLS issues from 401/403.

Suggested test matrix:

| Condition | Outcome to verify |
|---|---|
| No credentials | 401 challenge or login redirect per auth method |
| Wrong password | No Principal; protected resource blocked |
| Valid password, missing `catalog-admin` | 403 |
| Valid password and `catalog-admin` | Servlet invoked, 200 when business logic succeeds |
| Role modified in DB | Takes effect on new logins; inspect existing cached sessions |
| DB disconnected | Fails closed safely with clean logging, no DB details leaked |
| Pool exhausted | Observe latency/timeouts and recovery as load drops |
| Context with dedicated Realm | Does not accidentally use users/roles from Engine-level Realm |

## 13. Diagnosing 401, 403, and JNDI/DB issues

| Symptom | Suspected cause | How to check |
|---|---|---|
| Every login returns 401 | Missing user, `CredentialHandler`/hash mismatch | Check Realm source, credential format, and error logs |
| Valid login yet 403 | DB/XML role mismatches `web.xml`, method constraint | Verify role names, `security-role`, URL/method mappings |
| App allows access without login despite Realm | Missing `security-constraint` or URL/method out of scope | Inspect actual `WEB-INF/web.xml` and servlet mappings |
| Tomcat errors finding `UserDatabase` | `resourceName` mismatch, missing `GlobalNamingResources` | Inspect global resource and Realm scope |
| `DataSourceRealm` cannot find JNDI DataSource | Wrong `dataSourceName` or wrong `localDataSource` | Distinguish global JNDI vs. Context-local JNDI |
| `ClassNotFoundException` for driver | JDBC driver missing from appropriate Common loader | Check JAR in `CATALINA_BASE/lib` and startup classpath |
| Slow logins under load on Tomcat 9 | `JDBCRealm` single connection or missing DB index | Measure auth timing; migrate to `DataSourceRealm`/pool |
| Pool exhaustion | Small `maxTotal`, connection leaks, slow DB | Inspect pool active/idle/waiting and query latency |
| Revoked account still has access | Principal/roles cached in session | Test relogin, session invalidation, and auth policy |
| XML user file edits ignored | `readonly`/`watchSource`/lifecycle or wrong file path | Check JNDI resource, logs, and mtime; never guess hot reload |
| Hash changed, all logins fail | Algorithm/iterations/salt/keyLength mismatch | Compare with handler settings used when generating hashes |

### 13.1. When startup looks normal yet login fails

Read Catalina/Host/Context logs at the moment of the **first login attempt**, not just at process startup. A DataSource may be created successfully without opening/validating a connection until the Realm looks up a user. If the DB is unreachable, the Realm must fail in an unauthenticated state; never introduce a "allow through when DB fails" path.

To validate configuration files:

```bash
# In an environment with CATALINA_HOME/BASE defined:
"$CATALINA_HOME/bin/catalina.sh" configtest
```

`configtest` catches certain configuration errors, yet it does not replace real JNDI lookup, SQL query, HTTPS login, and authorization tests.

### 13.2. Safe observability in production

Monitor login request rate and latency, authentication successes/failures, lockouts, pool active/idle/waiting counts, DB errors, and 401/403 responses. Avoid metric labels containing usernames or session IDs due to high cardinality and personal data exposure.

Temporarily raise logging for `org.apache.catalina.realm` or resource pools per your logging config when investigating, without logging passwords, raw `Authorization` headers, or JDBC connection strings containing passwords. Restore logging levels and check log retention afterward.

## 14. Production security and operations

**Least privilege:** `DataSourceRealm` DB privileges normally need only read access to the user and role tables. Never use a DB owner/schema admin or share an account with business-writing app code. When the identity database contains other sensitive data, restrict table/schema grants and apply network segmentation.

**Password hashing:** unique salt per credential, work-factor algorithms (PBKDF2 with standard handlers), tested hash migrations, and zero secret logging. Never use password hashes as access tokens.

**Transport:** all BASIC/FORM flows need HTTPS and appropriate cookie/session flags. DB connections also need verified TLS and credential rotation; do not protect only the browser → proxy segment.

**Brute force:** add `LockOutRealm` or equivalent controls, distributed rate limiting, and monitoring. Credential-stuffing defenses must fit the identity model and product flows; rigid lockouts can be abused to cause account denial of service.

**Authorization:** never rely on URL-level roles alone when a system has owners/tenants or dynamic permissions. Servlets/services must verify per-resource permissions and prevent IDOR.

**Lifecycles:** changing Realm classes or global DataSources typically requires restarting the affected instance. User DB updates apply to new logins, though permissions in existing FORM sessions may be cached. Test rollbacks and session revocation.

**File permissions:** restrict read permissions on `server.xml`, `tomcat-users.xml`, credential stores, and logs; allow edits only by trusted operational accounts. Do not let web applications read `GlobalNamingResources` unnecessarily.

## 15. Tomcat and Servlet/Jakarta version notes

| Tomcat branch | Servlet namespace | UserDatabaseRealm | JDBCRealm | DataSourceRealm |
|---|---|---|---|---|
| Tomcat 9 | `javax.servlet` | Available | Deprecated, legacy maintenance | Available, recommended migration target |
| Tomcat 10.0 | `jakarta.servlet` | Available | **Removed** | Available |
| Tomcat 10.1 | `jakarta.servlet` | Available | **Removed** | Available |
| Tomcat 11 | `jakarta.servlet` | Available | **Removed** | Available |

Upgrading from Tomcat 9 to 10+ involves more than changing the Realm class: WARs, frameworks, and `javax.servlet` imports generally must move to `jakarta.servlet`. `javax.sql.DataSource` remains unchanged because it belongs to JDBC/JDK.

Verify exact property names, factories, and `CredentialHandler` parameters against documentation for the **exact Tomcat version you run**. Never copy `JDBCRealm` from a Tomcat 9 tutorial onto Tomcat 10.1/11.

## 16. Hands-on lab: from UserDatabaseRealm to DataSourceRealm

Run in a lab without production accounts:

1. Create a `catalog` app with `/admin/whoami` and a `security-constraint` requiring `catalog-admin`; configure trusted HTTPS.
2. Declare a global `UserDatabase`, `UserDatabaseRealm`, and two lab accounts with hashes compatible with `CredentialHandler`.
3. Log in with the under-privileged account (verify 403) and the authorized account (verify 200).
4. Change an account's roles in the data source, comparing an existing logged-in session against a fresh login.
5. Prepare a lab DB with `users` and `user_roles` tables, hashed passwords, and a read-only `realm_reader` account.
6. Declare a pooled JNDI DataSource, configure `DataSourceRealm` with matching `dataSourceName` and column mappings.
7. Run 401/403/200 tests, plus offline DB, pool timeout, and login concurrency tests.
8. Record driver location, pool `maxTotal`, query latency, sanitized error logs, and recovery steps.
9. Inspect a legacy `JDBCRealm` config to build a migration mapping table without running `JDBCRealm` on Tomcat 10+.
10. Summarize findings: which identity source is easier to maintain, where bottlenecks lie, revocation policy, and how to pick a Realm for production.

## 17. Deployment checklist

- [ ] Identified Tomcat 9 vs. 10/11; no `JDBCRealm` on Tomcat 10+.
- [ ] Realm placed on the proper Engine/Host/Context without unintentionally inheriting admin accounts.
- [ ] `web.xml` declares protected URLs/methods, roles, and appropriate `auth-method`.
- [ ] Realm role names match security constraints; 401/403/200 verified.
- [ ] For `UserDatabaseRealm`: `GlobalNamingResources`, `resourceName`, file path, permissions, and watch/reload behavior verified.
- [ ] For `DataSourceRealm`: JNDI scope, `localDataSource`, pool name, and driver verified.
- [ ] JDBC connection TLS, credential injection, and `SELECT`-only account configured.
- [ ] `CredentialHandler` verifies the stored password hash format; no plaintext stored.
- [ ] Brute-force protection, rate limiting, and session revocation plan ready for user/role changes.
- [ ] Concurrent authentication performance, DB failure handling, and pool exhaustion tested.
- [ ] No passwords, raw auth headers, session cookies, or hashes logged.
- [ ] Version documentation, staging tests, rollback plan, and secret rotation procedures documented.

## 18. Summary

- A `Realm` bridges Tomcat container-managed authentication/authorization with user/role sources; `security-constraint` in `web.xml` decides which resources need protection.
- `UserDatabaseRealm` uses a JNDI `UserDatabase`, commonly backed by `tomcat-users.xml`, fitting small or relatively static setups.
- `JDBCRealm` uses a single JDBC connection, was deprecated in Tomcat 9, and was removed starting in Tomcat 10; understand it only for maintaining or migrating legacy systems.
- `DataSourceRealm` uses a pooled JNDI DataSource, making it far better suited when identities live in an RDBMS.
- Choose the right `CredentialHandler`, protect secrets, enforce TLS, defend against brute force, and check resource-level permissions beyond role-based URL constraints.
- Updating users/roles in the data source does not guarantee immediate revocation on authenticated sessions; design caching, lifecycle, and reauthentication explicitly.

## References

- [Apache Tomcat 11 — Realm Component](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — CredentialHandler Component](https://tomcat.apache.org/tomcat-11.0-doc/config/credentialhandler.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 9 — Realm Component (JDBCRealm legacy)](https://tomcat.apache.org/tomcat-9.0-doc/config/realm.html)
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html)
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html)

Understanding identity sources, Realm scoping, `CredentialHandler`, and session/role caching helps you upgrade Tomcat cleanly across versions, avoid accidentally leaving URLs unprotected or relying on removed authentication backends, and proactively troubleshoot authentication and authorization incidents in production.
