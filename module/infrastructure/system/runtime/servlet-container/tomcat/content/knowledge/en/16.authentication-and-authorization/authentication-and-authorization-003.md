# Realm and User Identity Sources

In Apache Tomcat, an HTTP request may be permitted to access a public resource, or it may have to prove its identity and permissions before entering a Servlet/JSP. The component that connects **login credentials** with **users and roles** in container-managed security is called a **Realm**. Realms allow Tomcat to use multiple identity sources: local user files, relational databases, LDAP/Active Directory, or systems integrated via the Java Authentication and Authorization Service.

Understanding Realms is especially important when configuring `BASIC`, `FORM`, `CLIENT-CERT`, or `SPNEGO`, when securing Tomcat Manager/Host Manager, or when an application calls `request.getUserPrincipal()` and `request.isUserInRole()`. However, a Realm **does not automatically make every API protected**, does not replace per-object data permission checks, and is not a complete identity provider.

This lesson introduces the architecture, identity sources, configuration scopes, practical examples, and production considerations for Tomcat 11.0.x. The examples use synthetic identities and placeholder secrets; never insert real passwords into configuration files, shell commands, or documentation.

## 1. Distinguishing Authentication, Authorization, and Realm

### 1.1. Authentication verifies identity

**Authentication** answers the question: *who is sending the request and how did they prove it?*

For example, a client sends a username and password via HTTP Basic Authentication; Tomcat checks the credential pair in the Realm. If valid, the container creates or resolves a `Principal` representing the user.

Authentication mechanisms can vary:

- HTTP BASIC uses credentials sent with the request per the HTTP standard.
- FORM uses a login page and form provided by the application.
- CLIENT-CERT uses an identity associated with the client's certificate in TLS.
- SPNEGO uses a Kerberos/GSS-based authentication mechanism.
- Applications integrating OIDC/OAuth2/JWT themselves usually perform authentication in a framework or gateway, **not automatically through a Realm just because Tomcat is running**.

The Realm itself provides/verifies identity and roles through the Catalina interface, while Tomcat's **Authenticator** orchestrates how the client supplies proof of authentication.

### 1.2. Authorization checks permissions

**Authorization** answers: *what is the authenticated party allowed to do?*

For example:

- `alice` holds the `orders-reader` role: allowed to view the order list.
- `bob` holds the `orders-admin` role: allowed to access administrative features.
- A user with the `orders-reader` role is still not automatically allowed to view another user's orders.

Tomcat can check roles via `<security-constraint>` or `request.isUserInRole()`. That is **role-based authorization**. Record ownership, tenants, transaction amounts, and business conditions must be checked separately by the application.

### 1.3. A Realm is not the same as the user storage itself

Tomcat describes a Realm as a *read-only facade* used to authenticate users and resolve roles from an underlying data source. A Realm can query data from an XML file, a JNDI DataSource, or LDAP. It does not necessarily store all accounts directly in its own memory and is not an account administration system.

Example:

| Concept | Responsibility |
|---|---|
| Client/Browser | Sends requests and login proof |
| Authenticator | Applies BASIC, FORM, CLIENT-CERT, SPNEGO, etc. |
| Realm | Verifies credentials or identity and looks up roles from the configured source |
| Identity store | Stores/looks up accounts and roles, such as LDAP or a database |
| Principal | Represents the authenticated user inside the container |
| Security Constraint | Defines URLs/methods/roles permitted for access |
| Servlet/Business Service | Checks permissions to access specific data or business operations |

### 1.4. Authentication and authorization flow of a request

```mermaid
sequenceDiagram
    participant C as Browser / Client
    participant T as Tomcat Authenticator
    participant R as Catalina Realm
    participant I as Identity source
    participant A as Servlet / Business service

    C->>T: GET /orders/admin
    T->>T: Read security constraint / login-config
    alt Unauthenticated
        T-->>C: BASIC challenge or redirect to FORM login
        C->>T: Submit credentials per auth method
        T->>R: authenticate(...)
        R->>I: Look up user, credentials, roles
        I-->>R: Result from identity store
        R-->>T: Principal + roles, or failure
    end
    T->>T: Check role against constraint
    alt Insufficient permissions
        T-->>C: Deny access
    else Container-level access granted
        T->>A: Dispatch request + Principal
        A->>A: Check business/object ownership permissions
        A-->>C: Response if valid
    end
```

The diagram simplifies authentication. Actual HTTP status codes, redirects, sessions, and identity caching depend on BASIC/FORM/CLIENT-CERT/SPNEGO as well as Tomcat version and application design.

## 2. Where does a Realm sit in Tomcat's container tree?

### 2.1. Engine, Host, and Context

A Realm can be attached to one of three Catalina layers:

- **Engine:** serves as the default authentication source for Hosts and applications underneath.
- **Host:** serves as the default source for Contexts of that virtual host.
- **Context:** applies to a single web application only.

A Realm placed on a child layer **overrides the inherited Realm** from its parent for its own scope. An Engine/Host/Context contains at most one direct Realm; Realms such as `CombinedRealm` or `LockOutRealm` can nest child Realms.

```mermaid
flowchart TD
    E[Engine: shared Realm] --> H1[Host example.test]
    E --> H2[Host admin.example.test: dedicated Realm]
    H1 --> C1[Context /orders: uses Engine Realm]
    H1 --> C2[Context /billing: dedicated Realm]
    H2 --> C3[Context /manager: uses Host Realm]
```

Where the Realm is placed determines which applications share the same username/password/role source. It does not automatically create Single Sign-On or share `HttpSession` across applications.

### 2.2. Syntax example in `server.xml`

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Realm className="org.apache.catalina.realm.LockOutRealm">
        <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
               resourceName="UserDatabase" />
    </Realm>

    <Host name="localhost" appBase="webapps">
        <!-- Contexts without their own Realm will inherit. -->
    </Host>
</Engine>
```

This is a partial `server.xml` example assuming `UserDatabase` is declared in `GlobalNamingResources`. It resembles how Tomcat defaults to wrapping `UserDatabaseRealm` in `LockOutRealm`, though real configurations may vary.

### 2.3. Dedicated Realm for a single application

Example Context descriptor `$CATALINA_BASE/conf/Catalina/localhost/orders.xml`:

```xml
<Context>
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />
</Context>
```

When a dedicated Realm is present, `/orders` uses that configuration instead of the inherited Realm. In the example, the dedicated Realm still points to the same global `UserDatabase`, though it could choose a different source or policy.

**Note:** do not accidentally place two sibling Realms directly under the same Context/Host/Engine. If multiple sources must be checked in sequence, use `CombinedRealm` or `LockOutRealm` with nested Realms.

### 2.4. What if no Realm is configured?

According to the Tomcat 11 Realm Configuration Reference, when no Realm is configured on the Engine, Tomcat creates a `NullRealm` for the Engine. `NullRealm` never authenticates any username/password successfully; this does not mean all URLs are automatically blocked.

URLs **without a security constraint** can still be public per application configuration. Never expect omitting a Realm to act as a firewall protecting all endpoints. Each application must explicitly specify which URLs require authentication/authorization.

## 3. What identity sources can a Realm use?

### 3.1. Comparison table of standard Realms

| Realm | Identity source | Use case |
|---|---|---|
| `UserDatabaseRealm` | `UserDatabase` JNDI resource, typically backed by `conf/tomcat-users.xml` | Tomcat Manager, small scale, or static identities |
| `MemoryRealm` | XML file loaded into memory at startup | Demos/tests, small environments; not recommended for production |
| `DataSourceRealm` | Database user/role tables via JNDI `DataSource` | Application accounts stored in a relational DB |
| `JNDIRealm` | LDAP/Active Directory via JNDI directory API | Centralized organizational accounts |
| `JAASRealm` | JAAS LoginModule | Legacy integrations; check version and migration plans |
| `CombinedRealm` | Multiple child Realms | Supports multiple authentication sources in order |
| `LockOutRealm` | Child Realms plus in-memory failed-login tracking | Adds failed-login lockout |
| `NullRealm` | Never authenticates successfully | Default when no Realm is configured |
| `AuthenticatedUserRealm` | Trusts identities already verified by an appropriate Authenticator | Specialized CLIENT-CERT/SPNEGO cases; must be configured very carefully |

Realms differ in live data updates, connection pooling, performance, and principal caching. Choose based on where your organization actually manages identities, not merely because a class name looks familiar.

### 3.2. When is a Realm the right choice?

A Realm is appropriate if the application uses **container-managed security**—declaring `<login-config>` and security constraints, or using container Servlet APIs with Tomcat-managed identities.

If the application uses a framework that manages logins itself, such as Spring Security with OIDC or JWT bearer tokens, the framework can validate identities/roles independently of the Tomcat Realm. In that case, clearly define which system creates the security context and whether `getUserPrincipal()` is bridged.

Never configure two conflicting authentication mechanisms simultaneously without defining which side is the source of truth.

## 4. UserDatabaseRealm and `tomcat-users.xml`

### 4.1. How does UserDatabaseRealm work?

`UserDatabaseRealm` reads accounts and roles from a `UserDatabase` resource. In typical Tomcat installations, the resource is backed by `$CATALINA_BASE/conf/tomcat-users.xml`.

Example global resource declaration in `server.xml`:

```xml
<GlobalNamingResources>
    <Resource name="UserDatabase"
              auth="Container"
              type="org.apache.catalina.UserDatabase"
              description="User database for demonstration"
              factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
              pathname="conf/tomcat-users.xml" />
</GlobalNamingResources>
```

Then declare the Realm (for example, under Engine):

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase" />
```

`resourceName` must match the `UserDatabase` resource name the Realm needs to look up.

### 4.2. What does `tomcat-users.xml` contain?

XML format example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<tomcat-users>
    <role rolename="orders-reader"/>
    <role rolename="orders-admin"/>

    <user username="lab-reader"
          password="REPLACE_WITH_SUPPORTED_STORED_HASH"
          roles="orders-reader"/>

    <user username="lab-admin"
          password="REPLACE_WITH_SUPPORTED_STORED_HASH"
          roles="orders-reader,orders-admin"/>
</tomcat-users>
```

This is an **illustrative template** and cannot be used to log in until stored passwords matching the configured `CredentialHandler` are generated. Never replace placeholders with guessable passwords, and never use demo accounts in production.

Holding the `orders-admin` role does not grant Tomcat Manager permissions. Manager has separate roles such as `manager-gui` and `manager-script`, which must be granted separately and restricted on administrative networks.

### 4.3. File changes vs. live UserDatabase changes

An often-misunderstood detail:

- When `UserDatabase` reads the file at startup, **manually editing the XML file on disk** is not automatically applied as an identity hot reload.
- `UserDatabase` can be modified via appropriate APIs/JMX; these changes are reflected in the running resource and can be persisted.
- With `UserDatabaseRealm` defaults, the `Principal` can stay linked to `UserDatabase` data so role checks reflect updates in the resource; the `useStaticPrincipal` attribute changes that behavior.

These characteristics differ from `MemoryRealm`. Therefore, when revoking permissions or changing passwords, check whether logged-in users require logout, reauthentication, or session invalidation.

### 4.4. When should it be used?

Suitable for:

- Small numbers of Tomcat administrative accounts protected by network policy.
- Labs, demos, and test environments.
- Small systems with rarely changing accounts and no need for centralized IAM.

Do not use it as a large identity backend for thousands of users or enterprise applications needing dynamic user management, centralized password/audit policies, and high availability.

## 5. MemoryRealm: easy to learn, limited for production

### 5.1. Configuration

`MemoryRealm` loads users and roles from an XML file into memory when Tomcat starts. Example:

```xml
<Realm className="org.apache.catalina.realm.MemoryRealm"
       pathname="conf/tomcat-users.xml" />
```

If `pathname` is omitted, Tomcat uses the Realm class's default file. When the file changes on disk, `MemoryRealm` **does not reload it automatically**; Tomcat must be restarted to apply changes.

### 5.2. Why avoid it in production?

- Account data typically sits in a configuration file, easily exposed via copies/backups.
- Direct file edits do not take effect immediately.
- No enterprise identity lifecycle workflows such as approvals, MFA, or HR lifecycle events.
- Hard to synchronize across multiple Tomcat nodes; permission drift across instances occurs easily.
- With a weak or missing `CredentialHandler`, stored passwords may not be properly protected.

Apache Tomcat security documentation states `MemoryRealm` is not intended for production. Even in labs, keep the file outside the public webroot, restrict read permissions, and use proper password hashing.

## 6. DataSourceRealm: identity source in a relational database

### 6.1. Table design

`DataSourceRealm` authenticates users and fetches roles from a database via a JNDI `DataSource`. At minimum, it needs:

- A user table containing username and stored credential.
- A user-role table storing username/role relationships; each user may have multiple roles.

Simple PostgreSQL schema example:

```sql
CREATE TABLE auth_users (
    user_name VARCHAR(128) PRIMARY KEY,
    password_hash VARCHAR(512) NOT NULL
);

CREATE TABLE auth_user_roles (
    user_name VARCHAR(128) NOT NULL
        REFERENCES auth_users(user_name),
    role_name VARCHAR(128) NOT NULL,
    PRIMARY KEY (user_name, role_name)
);
```

The `password_hash` column must contain values generated with the algorithm, salt, iterations, and format understood by `CredentialHandler`. Never store plaintext passwords.

In real systems, a user database may also contain lock status, expiration dates, and metadata, but standard `DataSourceRealm` only authenticates against the configured columns; do not assume it automatically understands business policies from other columns. If custom logic is needed, consider dedicated auth integration or a custom Realm.

### 6.2. Example DataSource and Realm in a Context

This is an illustrative XML configuration for a single-application Context. For a local Realm, set `localDataSource="true"`:

```xml
<Context>
    <Resource
        name="jdbc/IdentityDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/identity"
        username="identity_reader"
        password="${IDENTITY_DB_PASSWORD}"
        maxTotal="20" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           localDataSource="true"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256"
            iterations="210000"
            saltLength="16"
            keyLength="256" />
    </Realm>
</Context>
```

These values are intentional examples, not an Apache-recommended profile for every machine. Benchmark hashing cost, comply with security policy, and verify attributes/algorithms on your running JDK/Tomcat version. Credentials from the database must be formatted as `salt$iterationCount$encodedCredential` expected by the configured handler.

**Important configuration notes:**

- `javax.sql.DataSource` belongs to Java SE, so it remains `javax.sql.DataSource` in Tomcat 10/11; do not change it to `jakarta.sql.DataSource`.
- `IDENTITY_DB_PASSWORD` is a placeholder name, not a password. If using environment variables, configure an appropriate property source; Tomcat does not automatically substitute arbitrary environment variables.
- The JDBC driver must be on a classpath visible to the resource factory/DataSource; check how drivers are shared with Tomcat.
- The `identity_reader` account only needs `SELECT` permission on the identity/role tables.
- These user/role tables are the **identity source**, not the business orders database.
- This example assumes a resource factory compatible with the `maxTotal` pool syntax in your Tomcat configuration.

### 6.3. Global DataSource vs. Local DataSource

If the Realm is placed on the Engine/Host and the DataSource is declared in `GlobalNamingResources`, the Realm looks up the global source (`localDataSource=false`, the default). For a Realm inside a Context using that Context's local resource, set `localDataSource=true`.

Do not copy `dataSourceName="jdbc/IdentityDB"` and move the Realm from Context to Engine without adjusting the DataSource configuration; the Realm may fail to locate the source or pick the wrong one.

### 6.4. Runtime behavior and caching

Per Tomcat documentation:

- When initial authentication is required, the Realm queries the database for users/roles.
- Updating passwords/roles in the database can affect subsequent authentications.
- However, authenticated `Principal` and role information may be cached during the login session; users logged in via FORM may retain old roles until reauthentication or session expiration.

Therefore, "immediate permission revocation" must also handle active sessions, not just `UPDATE` rows in the role table.

### 6.5. Performance and dependency failures

Because login relies on a database:

- The connection pool can be exhausted under many concurrent logins.
- SQL lookups can slow down without indexes on username/role.
- Database downtime breaks authentication for new users.
- Connection pool, JDBC driver, and query timeouts must be configured and observed.
- Computing strong password hashes consumes CPU, requiring capacity planning and brute-force protection.

Do not set pool sizes or timeouts to infinity to mask failures. Use metrics, rate limits, and authentication latency alerts.

### 6.6. Note on legacy JDBCRealm

Older guides demonstrate `org.apache.catalina.realm.JDBCRealm`, which uses a single JDBC connection for queries. Modern Tomcat documentation emphasizes `DataSourceRealm` for pooling and better concurrent authentication. Do not lift `JDBCRealm` configurations from older Tomcat branch tutorials directly into Tomcat 11; verify whether the class is still supported on your target version and prefer `DataSourceRealm`.

## 7. JNDIRealm: LDAP and Active Directory

### 7.1. Two different meanings of JNDI

In Tomcat, two concepts are easily confused:

1. **JNDI DataSource:** a JDBC resource looked up by Tomcat/applications via JNDI, used by `DataSourceRealm`.
2. **JNDIRealm:** a Realm using the JNDI **directory provider** to look up accounts/roles in LDAP/Active Directory.

Both use Java SE's JNDI technology, but their data sources and authentication mechanics differ.

### 7.2. Two steps: find the user, then authenticate

LDAP organizes users/groups using Directory Entries, DNs, and attributes. `JNDIRealm` can locate users via:

- `userPattern`: derives the DN from the username, e.g., `uid={0},ou=people,dc=example,dc=internal`.
- `userBase`, `userSearch`, `userSubtree`: searches entries using a filter when DNs do not follow a fixed pattern.

After locating the user, `JNDIRealm` typically authenticates by **binding** to LDAP with the user's DN and supplied password. In bind mode, the LDAP server verifies the password; Tomcat does not need to read the user's raw stored password from LDAP.

### 7.3. JNDIRealm example with LDAPS

```xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://directory.internal:636"
       connectionTimeout="5000"
       readTimeout="5000"
       userPattern="uid={0},ou=people,dc=example,dc=internal"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn" />
```

This example assumes the directory permits the corresponding group lookup and users follow a fixed DN pattern. `roleSearch` uses `{0}` for the user DN per `JNDIRealm` syntax; `roleName="cn"` reads roles from the group's attribute.

For environments requiring a lookup account:

```xml
<Realm className="org.apache.catalina.realm.JNDIRealm"
       connectionURL="ldaps://directory.internal:636"
       connectionName="uid=tomcat-reader,ou=services,dc=example,dc=internal"
       connectionPassword="${LDAP_BIND_PASSWORD}"
       userBase="ou=people,dc=example,dc=internal"
       userSubtree="true"
       userSearch="(uid={0})"
       roleBase="ou=groups,dc=example,dc=internal"
       roleSearch="(uniqueMember={0})"
       roleName="cn"
       connectionTimeout="5000"
       readTimeout="5000" />
```

Use placeholders only. If supplying passwords from a secret manager/environment, ensure Tomcat reads the proper property source. The bind account needs search permissions only on essential entries/attributes.

### 7.4. LDAP bind vs. password comparison

`JNDIRealm` has two primary approaches:

| Approach | How it works | Notes |
|---|---|---|
| **Bind mode** | Tomcat attempts an LDAP bind with user DN/password | Usually preferred; requires no permission to read user password hashes |
| **Comparison mode** | Realm reads `userPassword` or equivalent attribute and compares | Requires permission to read hashes/credentials, may be disallowed by the directory, and must handle algorithms/formats |

Do not configure `userPassword` merely because the attribute exists in the directory. Bind mode typically reduces the lookup account's privileges and delegates password checking to the directory server.

### 7.5. Role mapping from LDAP groups

LDAP groups do not automatically become Tomcat roles with identical names in every organization. You must declare the mapping logic:

- `roleBase`: location of group entries.
- `roleSearch`: filter identifying which groups belong to the user.
- `roleName`: attribute containing the role name.
- `userRoleName`: if roles are stored directly on the user entry.
- `roleNested`: handles nested roles/groups if supported by the directory and policy.

For example, `cn=orders-admin,ou=groups,...` can map to the `orders-admin` role, but only when the Realm configuration finds the right group, attribute, and value.

Some directories return group DNs rather than simple role names; in that case, `isUserInRole("orders-admin")` will not return true unless the mapping yields the exact role string. Role names, casing, and group representations must be standardized and tested.

### 7.6. LDAP must protect transport and timeouts

Production measures:

- Use `ldaps://` or StartTLS (`useStartTls=true`) per supported design; never transmit passwords over plaintext LDAP connections.
- Validate the LDAP server's CA, certificate chain, and hostname.
- Never disable TLS verification just to get a connection working.
- Set `connectionTimeout`/`readTimeout` and appropriate search bounds.
- Restrict the bind account to minimum read permissions and manage secrets via a secret manager.
- Plan HA/failover, DNS, and connection pooling per version documentation.
- Monitor latency, timeouts, referrals, group search errors, and account lockouts.
- Never log user passwords or bind account passwords.

In Tomcat 11, the Realm Configuration Reference lists a default `JNDIRealm` connection/read timeout of 5,000 ms; in live deployments, still verify configuration and JVM network behavior.

### 7.7. Do LDAP role changes take effect immediately?

When a user newly authenticates, the Realm fetches current roles from LDAP. However, principals/roles cached in an active login session may not update immediately after an admin edits group membership.

To guarantee permission revocation, establish a strategy for invalidating sessions, forcing reauthentication, or checking per-request policies where supported. Never treat removing a user from LDAP as sufficient to strip active sessions immediately.

## 8. CredentialHandler and protecting stored passwords

### 8.1. What does CredentialHandler do?

`CredentialHandler` is a component nested inside a Realm used to compare a user-supplied credential against the stored credential in the identity source. Some handlers can also generate stored credentials when adding users or changing passwords.

Example:

```xml
<Realm className="org.apache.catalina.realm.UserDatabaseRealm"
       resourceName="UserDatabase">
    <CredentialHandler
        className="org.apache.catalina.realm.SecretKeyCredentialHandler"
        algorithm="PBKDF2WithHmacSHA256"
        iterations="210000"
        saltLength="16"
        keyLength="256" />
</Realm>
```

If no `CredentialHandler` is declared, Tomcat uses a default handler based on `MessageDigestCredentialHandler`; with no algorithm specified, stored passwords may be interpreted as plaintext. Therefore, explicitly configure credential policies per security requirements.

### 8.2. Hashing passwords vs. encrypting passwords

User passwords should be stored as **one-way salted password hashes** with appropriate computational cost, rather than reversible symmetric encryption or fast unsalted hashes.

- Never store `alice:password123` in plaintext.
- Never use single-round MD5/SHA-1 for new password storage.
- Use an organization-approved password hashing/KDF algorithm; for instance, Tomcat's `SecretKeyCredentialHandler` supports JDK `SecretKeyFactory` algorithms such as PBKDF2.
- Generate a unique random salt per credential.
- Choose iterations/cost based on benchmarks, threat model, and JDK version; increase over time per policy.
- Distinguish stored password hashes from API keys, database passwords, and application secrets.

`CredentialHandler` **does not** encrypt DataSource passwords, LDAP bind passwords, or keystore passwords. Secrets used to connect to services must be protected by secret stores, runtime permissions, and separate rotation mechanisms.

### 8.3. Stored credential format must match the handler

Tomcat's `SecretKeyCredentialHandler` uses a storage format like:

```text
hexSalt$iterationCount$hexEncodedCredential
```

Algorithm, key length, and stored credential format must match. If a source already contains password hashes created with a different algorithm, changing the XML handler without migrating stored credentials will lock users out.

Do not generate hashes with arbitrary custom code and expect Tomcat to understand them without verifying the format. Use Tomcat-provided tooling or tools with a verified hash contract.

### 8.4. The `digest.sh` / `digest.bat` utility

Tomcat includes a utility to generate stored credentials at `$CATALINA_HOME/bin/digest.sh` or `digest.bat`. Relevant options include:

- `-h`: CredentialHandler class.
- `-a`: algorithm.
- `-i`: iteration count.
- `-s`: salt length.
- `-k`: key length.
- `-f`: path to a file containing credentials to process.

Example **illustrating parameters only** for an offline lab environment:

```bash
"$CATALINA_HOME/bin/digest.sh" \
  -h org.apache.catalina.realm.SecretKeyCredentialHandler \
  -a PBKDF2WithHmacSHA256 \
  -i 210000 -s 16 -k 256 \
  -f /secure-lab/input-passwords.txt
```

`/secure-lab/input-passwords.txt` holds raw credentials: it must have minimal read permissions, reside in a secure environment, never be committed or logged, and be securely deleted per procedure after use. The utility may print the input credential alongside the hash, so **never capture stdout in CI logs or support tickets**.

Never pass real passwords on the command line where they can leak via process inspection or shell history. Run it only when you understand the exact output format and the information printed.

### 8.5. NestedCredentialHandler and password migration

When an organization is migrating stored passwords from an older algorithm to a newer one, Tomcat provides `NestedCredentialHandler` to check multiple handlers in sequence. Use this only as a controlled transition phase, not as an excuse to keep weak hashes indefinitely.

To actually upgrade hashes, the application/identity provider must **rehash upon successful user authentication** and update the stored credential in the identity source. Read-only Realms typically do not update hashes automatically. Set a deadline to retire the legacy handler and monitor logs, metrics, and rollback readiness.

### 8.6. HTTP DIGEST authentication differs from password digest storage

HTTP DIGEST Authentication is a **protocol for exchanging credentials over HTTP**, whereas a password digest/hash is a **format for storing passwords**. The two concepts are not equivalent.

DIGEST carries historical requirements on credential format and algorithms that can conflict with modern PBKDF2 password storage. Do not choose DIGEST simply to make "passwords safer on the wire." For new applications, use HTTPS and modern mechanisms; read Tomcat documentation and security policy carefully if legacy DIGEST must be maintained.

## 9. CombinedRealm and LockOutRealm

### 9.1. CombinedRealm for multiple identity sources

`CombinedRealm` attempts authentication against child Realms **in the declared order**. Succeeding in any child Realm is sufficient.

Example with two sources:

```xml
<Realm className="org.apache.catalina.realm.CombinedRealm">
    <Realm className="org.apache.catalina.realm.UserDatabaseRealm"
           resourceName="UserDatabase" />

    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256" />
    </Realm>
</Realm>
```

This example assumes the global JNDI DataSource exists, the resource name is correct, and stored credentials match the handler. If database hashes were generated with specific parameters, configure/generate matching hashes accordingly.

**Risk:** if username `alice` exists in both sources with different passwords/roles, Realm order can determine which identity and roles are returned. Never allow overlapping usernames across sources unintentionally; maintain clear policies on name collisions, admin accounts, and authoritative identity sources.

`CombinedRealm` does not automatically provide MFA, does not aggregate all roles across every source, and is not a load balancer for authentication services. It is strictly a sequential chain of child Realms.

### 9.2. LockOutRealm for failed logins

`LockOutRealm` extends `CombinedRealm` to track failed authentication attempts per username and enforce lockouts according to configured attributes. It also tracks failed attempts for nonexistent usernames in its failure counter, bounded to prevent unbounded cache growth.

Example:

```xml
<Realm className="org.apache.catalina.realm.LockOutRealm">
    <Realm className="org.apache.catalina.realm.DataSourceRealm"
           dataSourceName="jdbc/IdentityDB"
           userTable="auth_users"
           userNameCol="user_name"
           userCredCol="password_hash"
           userRoleTable="auth_user_roles"
           roleNameCol="role_name">
        <CredentialHandler
            className="org.apache.catalina.realm.SecretKeyCredentialHandler"
            algorithm="PBKDF2WithHmacSHA256" />
    </Realm>
</Realm>
```

Lockout duration, failure thresholds, and cache sizing should be checked in the Realm Configuration Reference for your exact version.

### 9.3. LockOutRealm is not enough against credential stuffing

`LockOutRealm` runs in-JVM and does not automatically synchronize counters across multiple Tomcat nodes. Attackers can distribute requests across IPs/instances. Conversely, attackers can intentionally submit bad passwords to lock out victim accounts (account lockout DoS).

Production systems also require:

- Rate limiting at the edge/gateway and by identity/risk profile.
- MFA, especially for privileged accounts.
- Monitoring for brute force, password spraying, and credential stuffing.
- Safe unlock procedures that avoid user enumeration.
- Strong passwords and at-rest credential protection.
- Distinct policies for end-user accounts vs. administrative accounts.

Never place bootstrap/recovery accounts inside a weak fallback `CombinedRealm` exposed to unlimited attempts from the public Internet.

## 10. JAASRealm, NullRealm, and AuthenticatedUserRealm

### 10.1. JAASRealm for legacy integrations

`JAASRealm` uses Java SE JAAS `LoginModule` and `Principal` classes to integrate authentication sources. Configuration requires a `LoginModule`, JAAS configuration, and mapping user/role Principals.

Tomcat 11.0.29 documentation marks `JAASRealm` as **deprecated** and scheduled for removal in Tomcat 12. Do not choose it by default for new applications when a standard Realm or modern identity solution meets requirements. For legacy applications, plan a migration before major version upgrades.

### 10.2. NullRealm rejects usernames/passwords

`NullRealm` never authenticates usernames/passwords successfully. It is used when the Engine has no configured Realm.

Do not misread "no Realm means no login needed": if the application defines security constraints, users will be unable to log in. Conversely, unprotected endpoints remain publicly accessible. Check both security constraints and Realm configuration.

### 10.3. AuthenticatedUserRealm is only for appropriate Authenticators

`AuthenticatedUserRealm` is designed for Authenticators that have **already verified identity themselves**, such as certain `SSLAuthenticator` or `SpnegoAuthenticator` configurations. That Realm can construct a `Principal` from a username without checking a password again.

Therefore, **never use it with BASIC/FORM or any mechanism that passes a username without proving credentials**. That is a critical authentication flaw: if the Authenticator does not actually verify the user, anyone could claim a valid username.

## 11. Connecting a Realm to container-managed security in a WAR

### 11.1. A Realm is only invoked when the application requires container authentication

If a WAR declares no security constraints/`login-config` and calls no related APIs, placing a Realm on the Engine does not automatically force every request through login. You must define which resources are protected.

Example in `WEB-INF/web.xml` (fragment of a valid Servlet descriptor):

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Orders administration</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
    </web-resource-collection>
    <auth-constraint>
        <role-name>orders-admin</role-name>
    </auth-constraint>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>

<login-config>
    <auth-method>BASIC</auth-method>
    <realm-name>Orders administration</realm-name>
</login-config>

<security-role>
    <role-name>orders-admin</role-name>
</security-role>
```

The snippet above is not a complete `web.xml`; it must be placed inside `<web-app>` matching the Servlet spec and application version. Verify transport guarantees if TLS terminates at a reverse proxy: requests reaching Tomcat must have their scheme/secure status interpreted accurately per proxy configuration.

### 11.2. BASIC, FORM, CLIENT-CERT, DIGEST, SPNEGO

| Method | Mechanism | Notes |
|---|---|---|
| BASIC | Browser/client sends HTTP `Authorization` header | Use over HTTPS only; suited to controlled APIs/admin labs |
| FORM | Container handles login via an application-provided form page | Suited to traditional session-based web applications |
| CLIENT-CERT | Client certificate in TLS is verified | Requires PKI and identity mapping; protect private keys |
| DIGEST | HTTP Digest Authentication | Legacy, algorithm/credential limitations; not preferred for new designs |
| SPNEGO | Kerberos/GSS/SPNEGO in compatible environments | Requires identity/AD/Kerberos setup, clock sync, and service principals |

The realm name in `<realm-name>` of BASIC is the protection space name displayed/exchanged in the HTTP challenge; it is not the `JNDIRealm` or `DataSourceRealm` class name and does not automatically select the identity source.

### 11.3. FORM Authentication example

```xml
<login-config>
    <auth-method>FORM</auth-method>
    <realm-name>Orders site</realm-name>
    <form-login-config>
        <form-login-page>/login.jsp</form-login-page>
        <form-error-page>/login-error.jsp</form-error-page>
    </form-login-config>
</login-config>
```

Traditional container-managed form login uses fields `j_username` and `j_password`, submitted to `j_security_check`:

```html
<form method="post" action="j_security_check">
    <label>User <input name="j_username" autocomplete="username"></label>
    <label>Password
        <input type="password" name="j_password"
               autocomplete="current-password">
    </label>
    <button type="submit">Sign in</button>
</form>
```

This is a foundational example. Production requires CSRF/session fixation protections, serving the login page over HTTPS, `Secure`/`HttpOnly`/`SameSite` cookies per policy, security headers, proper UX, brute-force protection, and session management.

Do not mistakenly assume that sending user passwords over HTTPS makes it safe to store them in plaintext in `tomcat-users.xml`. Protection in transit and protection at rest are two distinct responsibilities.

### 11.4. What does a Servlet receive after authentication?

Servlet example using the Jakarta Servlet API (Tomcat 10/11):

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.security.Principal;

@WebServlet("/whoami")
public class WhoAmIServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        Principal user = request.getUserPrincipal();

        if (user == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        boolean canRead = request.isUserInRole("orders-reader");
        boolean canAdmin = request.isUserInRole("orders-admin");

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(
                "authenticated=" + (user != null)
                + ", canRead=" + canRead
                + ", canAdmin=" + canAdmin);
    }
}
```

In real environments, diagnostic endpoints should be protected or not exposed publicly. Avoid logging full usernames/emails or user security attributes unnecessarily.

On Tomcat 9, Servlet API imports use `javax.servlet.*`; on Tomcat 10+/11, they use `jakarta.servlet.*`. Java SE APIs such as `java.security.Principal` and `javax.sql.DataSource` keep their standard Java package names.

### 11.5. `isUserInRole()` and per-object permissions

Example:

```java
if (!request.isUserInRole("orders-reader")) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}

// Still need to verify the order belongs to an authorized tenant/user.
Order order = orderService.findById(orderId);
if (order == null || !orderAccess.canRead(userId, order)) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
```

This is a shortened example; `orderAccess`, `userId`, and `orderService` belong to the application. Never treat holding the `orders-reader` role as proof that a user may read **all** orders.

### 11.6. `security-role-ref` and role aliases

A Servlet can declare `<security-role-ref>` to map an internal Servlet role name to an application-declared role. When role aliases exist, `request.isUserInRole("name")` must be interpreted via the Servlet's mapping.

Therefore, when investigating why `isUserInRole("admin")` returns false despite the Realm having another role, inspect `<security-role>`, `<security-role-ref>`, and the roles returned by the Realm.

## 12. Authentication caching, sessions, and permission revocation

### 12.1. Successful login can create a cached principal

Upon successful authentication, Tomcat associates the identity/roles with the request or login session per the Authenticator. With FORM, this information typically lives alongside the session. With BASIC, authentication/caching behaves differently because clients typically keep sending the header.

Do not assume Tomcat calls LDAP or the database on every request to re-verify passwords and roles. The Realm Configuration How-To states that principals/roles from `DataSourceRealm` and `JNDIRealm` are typically retained for the duration of the user's logged-in session.

### 12.2. Why do role changes sometimes not take effect immediately?

Scenario:

1. User logs in at 09:00; Realm returns `orders-admin`.
2. At 09:10, an admin removes the `orders-admin` role in LDAP/database.
3. User continues using the already logged-in FORM session.
4. The application may still see the old role until the user reauthenticates or the session expires, depending on the Realm and principal type.

Do not rely solely on updating a role table to immediately invalidate active sessions. For sensitive actions, consider checking permissions per request in the business service or invalidating affected sessions.

### 12.3. Logout and session invalidation

The Servlet API provides `request.logout()` to log out of container-managed authentication. The application may also need to invalidate `HttpSession` if session-bound state must be cleared:

```java
try {
    request.logout();
} finally {
    HttpSession session = request.getSession(false);
    if (session != null) {
        session.invalidate();
    }
}
```

Depending on the auth method and browser, logout does not necessarily clear Basic credentials cached by the browser or external identity provider sessions. With OIDC/SSO, design local logout and IdP logout separately according to the protocol.

### 12.4. SSO does not arise automatically from sharing a Realm

Two web applications under the same Host can point to the same Realm while maintaining independent login sessions. Tomcat provides `SingleSignOn` Valve for sharing authentication state per Host, but it must be explicitly configured and risk-assessed.

Sharing a Realm means **sharing an identity source**, not automatically **sharing sessions**, **sharing SSO cookies**, or automatic synchronized logout.

### 12.5. Session replication does not solve everything

In a cluster, principals and sessions can be replicated/serialized per configuration. Different principal types exhibit dynamic vs. static behavior upon serialization—for example, `UserDatabaseRealm` and `useStaticPrincipal`. When deploying HA, verify:

- Whether the principal type is serializable.
- Whether source role changes are reflected after failover.
- Session fixation/ID rotation and cookie security.
- Session lifetime when a user is locked/disabled.
- Whether all cluster nodes share identical Realm configuration and truststores.

## 13. Protecting Tomcat Manager and administrative accounts

### 13.1. Manager/Host Manager also use Realms and roles

Tomcat's administrative applications use specific roles, such as:

- `manager-gui`: Manager HTML interface.
- `manager-script`: Text API used for automation.
- `manager-jmx`: Manager JMX proxy.
- `manager-status`: status permissions per Manager configuration.
- `admin-gui` and `admin-script`: Host Manager.

These roles **are not** business roles of the `orders` application. Never assign them to end users, and avoid merging automation accounts with interactive UI admin accounts unless clearly required.

### 13.2. Never create dangerous demo passwords

`tomcat-users.xml` normally does not grant Manager roles to anyone by default. Never add:

```xml
<!-- DO NOT USE IN PRODUCTION -->
<user username="admin" password="admin" roles="manager-gui"/>
```

This example only illustrates an anti-pattern. In real environments, use distinct usernames, strong stored password hashes, minimal roles, MFA or network controls protecting access, credential rotation, and auditing.

### 13.3. Isolating administrative surfaces

- Do not expose `/manager` and `/host-manager` to the Internet unnecessarily.
- Restrict via firewalls, IP allowlists, and administrative network access.
- Use HTTPS or controlled TLS at the proxy.
- Never pass passwords in URL parameters or logs.
- Use dedicated least-privilege service accounts for deployment pipelines.
- Never grant `manager-script` accounts to business applications.
- Review default apps and roles after every Tomcat upgrade.

## 14. Realms and modern identity providers

### 14.1. Does a Realm replace OAuth2/OIDC?

No. OIDC/OAuth2 address concerns at the level of identity providers, authorization servers, tokens, consent, federation, or delegated access. Tomcat Realms are primarily an interface for container-managed authentication and role lookup.

If an application uses OIDC:

1. The browser is redirected to the IdP.
2. The IdP performs authentication (potentially with MFA).
3. The application/framework verifies the token/authorization code per protocol.
4. The framework builds the application's security context.
5. Business services check scopes, roles, and object permissions.

Those steps **do not happen automatically** just by configuring `JNDIRealm` or `UserDatabaseRealm`. Configure an OIDC-capable framework/plugin or an identity gateway properly.

### 14.2. Is trusting headers from a reverse proxy safe?

Some proxy setups authenticate upstream and pass the username in an `X-Authenticated-User` header. If the backend is public or clients can supply the same header themselves, attackers can spoof identities.

When using trusted-header authentication:

- Accept connections only from trusted proxies.
- The proxy must strip/overwrite any client-sent identity headers.
- Protect the proxy–Tomcat channel with network policies/mTLS if needed.
- Use an Authenticator/framework specifically designed for this pattern.
- Never blindly treat a header as an admin-privileged `Principal`.

### 14.3. Choosing the source of truth for identity

A single application might involve:

- User accounts managed in an IdP.
- Roles/grants in LDAP groups.
- Business permissions in the application database.
- `UserDatabase` for Tomcat Manager.

Define clearly which source is authoritative for what. For instance, an LDAP group might map to the `orders-admin` role, while permission to approve transactions for a specific tenant remains determined by the application database/service.

## 15. Performance and availability of identity sources

### 15.1. Bottlenecks during login

A request may block on operations such as:

```text
Client login
   │
   ▼
Tomcat Authenticator
   │
   ▼
Realm.authenticate()
   ├─ User lookup in database/LDAP
   ├─ Password validation/bind
   ├─ Role/group query
   └─ Principal creation
   │
   ▼
HTTP response or FORM session
```

Login latency can rise due to connection pool exhaustion, LDAP bind timeouts, deeply nested group queries, CPU-intensive password hashing, or high concurrent login traffic.

### 15.2. What to monitor?

- Successful/failed login counts over time.
- Authentication latency p50/p95/p99.
- LDAP connect/read times, referrals, and connection pools.
- Database pool usage, query latency, and timeouts.
- Lockout and unlock rates.
- Role lookup errors or missing-group counts.
- Users denied due to roles, distinguished from bad passwords.
- Impact of restarts/redeploys on authentication.
- Metrics broken down by Tomcat node in a cluster.

Do not put full usernames/passwords in metric labels, which inflates cardinality and risks leaking data. Use appropriate categories/realm names and correlation IDs instead.

### 15.3. Timeouts and failing closed

If an LDAP/database identity source becomes unresponsive:

- Never silently fall back to a weak default Realm.
- Never bypass permission checks just because a lookup failed.
- Use bounded timeouts so threads do not hang indefinitely.
- Return appropriate errors at the auth/application layer without exposing connection string details to clients.
- Track the incident and maintain an identity-source recovery plan.

If an emergency account is necessary, govern it with strict policy, auditing, minimal privileges, protected credentials, and usage criteria—never turn it into a public shortcut.

## 16. Diagnosing Realm errors

### 16.1. Distinguishing symptoms

| Symptom | Possible causes | What to check |
|---|---|---|
| BASIC always returns 401 | Realm cannot find user, hash mismatch, wrong auth method | `login-config`, realm scope, credential format |
| User logs in yet gets 403 on admin | Principal lacks role or role mapping is wrong | `security-role`, `roleName`/LDAP group, `isUserInRole` |
| FORM loops back to login | Wrong form action/fields, session/cookie/proxy issue | `j_security_check`, `j_username`, HTTPS, and session |
| Login works on one node but fails on another | Config/data divergence, session routing | Realm config, LDAP/DB reachability, sticky sessions |
| Changed file password yet old login still works | `MemoryRealm`/`UserDatabase` does not directly reload file | Restart/UserDatabase update procedure, session cache |
| Removed role yet user stays admin | Principal/role cached in login session | Force logout, invalidate session, per-request policy |
| LDAP finds user but grants no roles | Search base/filter or schema differs from expectation | `roleBase`, `roleSearch`, `roleName`, `roleNested` |
| DBRealm reports DataSource not found | Global/local lookup mismatch or missing JNDI resource | `dataSourceName`, `localDataSource`, `Resource` |
| Login slows under load | Pool, LDAP timeout, password hash CPU, or lockout | Timings, thread dumps, pool metrics |
| Manager returns 403 | Account lacks `manager-*` role or IP restriction | Manager roles, `RemoteAddrValve`, auth config |
| Startup reports Realm class error | Misconfigured class/location, unsupported version | `className`, dependencies, `server.xml` |
| Enabled `AuthenticatedUserRealm` and BASIC acts strangely | Realm mismatches Authenticator | Remove dangerous config; use a Realm validating credentials |

### 16.2. Checking configuration in order

1. Confirm the exact `CATALINA_BASE` and Tomcat version.
2. Identify the Engine/Host/Context handling the URL.
3. Check which layer attaches the Realm and whether it is overridden.
4. Check `web.xml`/annotations for URL, method, and required role protection.
5. Identify the BASIC/FORM/CERT/SPNEGO Authenticator and credential transport.
6. Inspect the identity store: user existence, account status, credential format.
7. Check role mapping and `isUserInRole` on valid requests.
8. Check session/principal caching and whether the user reauthenticated.
9. Check network/TLS/timeouts to the database or LDAP.
10. Inspect Context/Host/Engine logs and identity source metrics.

Never enable debug logging containing passwords or paste secrets into tickets just to troubleshoot a Realm.

### 16.3. Testing with synthetic accounts

Create two accounts in the lab:

| Account | Roles | Expected |
|---|---|---|
| `lab-reader` | `orders-reader` | Reads reader resources, blocked from admin |
| `lab-admin` | `orders-reader,orders-admin` | Accesses admin after valid login |
| Anonymous | Unauthenticated | Challenged/redirected on protected resources |

Avoid using production accounts when testing lockout configurations because repeated bad logins can lock real accounts.

### 16.4. `curl` testing BASIC on staging

Internal URL example:

```bash
# Never pass real passwords directly in URLs/commands.
curl --fail-with-body --user lab-reader \
  --verbose "https://staging.example.test/orders/admin/health"
```

`curl --user lab-reader` can prompt for the password interactively in the terminal; avoid recording passwords in shell history. Use verified TLS, never `-k` to skip certificate validation in production.

Test both reader and admin endpoints, observing 401/403/200 differences. When debugging behind a proxy, verify it preserves/forwards the `Authorization` header as designed and does not bypass backend security constraints.

### 16.5. Interpreting HTTP codes

- **401 Unauthorized:** typically means the client has not provided credentials or they were not accepted under the auth method (especially BASIC).
- **403 Forbidden:** reached permission checking but failed to satisfy requirements (role, constraint, or policy).
- **302 Redirect:** may appear with FORM login when the container sends the user to the login page.
- **500/503 or other errors:** may occur when the identity store, XML configuration, or application errors out; not every LDAP/DB failure maps to a single status code.

Never conclude "wrong password" solely from a 401 when traffic traverses multiple proxy/SSO layers. Inspect logs, Authenticator, Realm, and identity source.

## 17. Practice: building a Realm for the `orders` application

### 17.1. Lab objective

The application exposes three endpoints:

- `/orders/public`: callable by anyone.
- `/orders/reports`: `orders-reader` role only.
- `/orders/admin`: `orders-admin` role only.

First use `UserDatabaseRealm` with hashed passwords; then switch to `DataSourceRealm` or `JNDIRealm` to observe differences across identity sources.

### 17.2. Step 1 — Choose Realm scope

If `orders` is a standalone application, place the Realm on the Context. If multiple applications should share one identity store, consider Host or Engine.

Document the rationale, since an overly broad Engine configuration can inadvertently share administrative accounts across unrelated apps.

### 17.3. Step 2 — Create lab accounts and roles

Create a `UserDatabase` with `lab-reader`, `lab-admin`, and both roles. Generate stored credentials using an explicitly configured `CredentialHandler` in a secure environment. Keep files outside the webroot with restricted ACLs, and never commit sensitive passwords/hashes to public repositories.

### 17.4. Step 3 — Protect URLs

In `web.xml`, create security constraints for `/reports/*` and `/admin/*`; use `BASIC` on staging over HTTPS only, or `FORM` if the lab focuses on observing session behavior.

Ensure role names in the descriptor **match exactly** the roles returned by the Realm.

### 17.5. Step 4 — Positive and negative testing

1. Anonymous calls `/public`: succeeds.
2. Anonymous calls `/admin`: receives challenge/redirect.
3. Reader with valid credentials accesses `/reports`: succeeds.
4. Reader with valid credentials accesses `/admin`: denied.
5. Admin accesses `/admin`: succeeds.
6. User enters wrong password: login fails.
7. User holding `orders-reader` attempts to read another user's order: business service still denies.

### 17.6. Step 5 — Replace UserDatabase with DataSourceRealm

Create the two user/role tables, load stored credentials formatted for `CredentialHandler`, and create a DB account with `SELECT` privileges only.

Create a local JNDI DataSource and configure `localDataSource=true` in the Context. Verify:

- Login works when the database is available.
- The business pool is not reused as an administrative DB account.
- Password/role updates in the DB take effect on new logins.
- Existing sessions may require logout/re-auth to reflect new roles.
- A slow/down DB does not allow logins to "pass through."

### 17.7. Step 6 — Replace DataSource with JNDIRealm

Use a staging LDAP server; configure `userPattern` or `userSearch`, `roleSearch`, TLS, and timeouts. Test:

- Existing and nonexistent users.
- Valid and invalid passwords.
- Direct and nested groups if supported.
- Bind account lacking role-lookup permissions.
- LDAP timeout or connection error.
- Group membership changing while a user holds an active session.

### 17.8. Step 7 — Record findings

Log test results **without passwords** using fields such as:

```text
timestamp | realm_type | auth_method | endpoint | expected_status |
actual_status | principal_present | has_required_role | remarks
```

When errors occur, pinpoint whether they happened in authentication, role mapping, session caching, or object-level authorization. Do not modify multiple layers simultaneously before identifying the root cause.

## 18. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Omitting security constraints and expecting Realm to block all URLs | APIs remain public | Configure security constraints/filters/frameworks |
| Assuming an LDAP role automatically makes `isUserInRole=true` | Mapping mismatch, persistent 403 | Configure `roleSearch`/`roleName` and test |
| Using `MemoryRealm` for enterprise users | Hard to update accounts, lacks HA | Move to LDAP/DB/IdP |
| Editing `tomcat-users.xml` and waiting for `MemoryRealm` hot reload | No change applied | Follow proper restart/update procedures |
| Putting plaintext passwords in XML | Credentials leaked via files/backups | Use `CredentialHandler` and secret management |
| Using `CredentialHandler` for JDBC passwords | Hashes cannot log into a DB | Use a secret manager for DataSource passwords |
| Using single-round MD5 for new passwords | Vulnerable to offline brute force | Use appropriate password hashing/KDF |
| Running BASIC/FORM without HTTPS | Credentials exposed on the network | Enforce TLS end-to-end or at proper hops |
| Giving DBRealm an account with DDL/ADMIN rights | Amplifies impact if credentials leak | Restrict to `SELECT`-only account |
| Configuring `JNDIRealm` with plaintext `ldap://` | Passwords exposed over LDAP | Use LDAPS/StartTLS with certificate validation |
| Treating a Group DN as a role string | Role mismatch | Map role names explicitly |
| Ignoring principal/session caching during revocation | Old privileges persist in session | Force reauth/invalidate or check per-request policies |
| `CombinedRealm` with duplicate usernames across sources | Unexpected auth or role resolution | Isolate namespaces/authority and test ordering |
| Relying solely on `LockOutRealm` against brute force | Fails across nodes, risks lockout DoS | Combine rate limits, MFA, and monitoring |
| Using `AuthenticatedUserRealm` with BASIC | May trust unverified usernames | Use only with Authenticators that verify identity |
| Treating Realm as an OIDC/JWT verifier | Tokens are not validated automatically | Use a security framework/IdP integration |
| Granting `manager-script` to regular users | Allows deploying/undeploying apps | Least privilege and network isolation |
| Allowing `orders-reader` to read every order | Insecure Direct Object Reference | Check permissions on each specific object |
| Skipping login tests after Tomcat upgrades | Realm classes/attributes/handlers change | Read migration guides and test in staging |

## 19. Secure Realm deployment checklist

### Identity design

- [ ] Decided whether the app uses container-managed security or its own framework auth.
- [ ] Authoritative identity source is clearly documented.
- [ ] Realm sits at the right Engine/Host/Context without accidental overrides.
- [ ] Usernames, Principals, groups, and role mappings are standardized.
- [ ] Policies exist for account creation, locking, revocation, password changes, and deletion.
- [ ] Session invalidation/reauth strategy exists for permission changes.

### Configuration

- [ ] `<login-config>` uses BASIC/FORM/CLIENT-CERT/SPNEGO as required.
- [ ] `<security-constraint>` protects the right URLs/methods, not just HTML pages.
- [ ] Roles in `web.xml` match values returned by the Realm.
- [ ] `CredentialHandler` matches existing stored credentials.
- [ ] User passwords are never stored in plaintext or weak hashes.
- [ ] DataSource uses a read-only account for auth tables.
- [ ] LDAP uses LDAPS/StartTLS with certificate validation.
- [ ] Secrets are absent from command lines, images, and logs.
- [ ] `CombinedRealm`/`LockOutRealm` ordering and policies are tested.

### Production operations

- [ ] Manager/Host Manager accessible only from administrative networks.
- [ ] `manager-gui` and `manager-script` accounts provisioned separately per policy.
- [ ] Rate limiting, lockout monitoring, and MFA configured where required.
- [ ] Timeouts set for LDAP/DB and adequate pool capacity provisioned.
- [ ] Login and admin actions audited without logging passwords.
- [ ] High availability configured for the identity backend per SLO.
- [ ] Staging tested for failover, role changes, password changes, sessions, and logout.
- [ ] Endpoints verify permissions on individual business objects.
- [ ] Realm/CredentialHandler docs reviewed for the exact Tomcat/JDK version.

## 20. Key takeaways

- A **Realm** connects Tomcat container-managed security with identity and role sources; the **Authenticator** defines how credentials are collected from clients.
- **Authentication** proves identity; **authorization** decides which actions that identity may perform.
- Realms can sit at Engine, Host, or Context; child layers override inherited Realm configurations.
- `UserDatabaseRealm` uses a `UserDatabase` resource, typically backed by `tomcat-users.xml`; `MemoryRealm` is simple but unsuitable for production.
- `DataSourceRealm` queries accounts/roles in a database via a JNDI DataSource; distinguish global vs. local resources with `localDataSource`.
- `JNDIRealm` looks up users/groups via LDAP; prefer bind authentication, TLS, and minimal search privileges.
- `CredentialHandler` verifies stored password hashes; it does not encrypt DataSource, LDAP bind, or keystore passwords.
- `CombinedRealm` tries multiple Realms in order; `LockOutRealm` adds failed-login limits, though it does not replace MFA/rate limiting.
- `JAASRealm` is deprecated in Tomcat 11.0.29 and scheduled for removal in Tomcat 12; avoid choosing it for new systems.
- `AuthenticatedUserRealm` fits only when the Authenticator has already verified identity; misuse can lead to authentication bypass.
- Realms do not protect URLs by themselves: `security-constraint`, role mapping, and per-object business authorization are still needed.
- Changing passwords/roles in the identity store does not guarantee already-logged-in principals update immediately; manage caching, sessions, and re-authentication.
- Sharing a Realm does not mean sharing an SSO session; OIDC/JWT and identity federation require dedicated integration mechanisms.
- Restrict Manager privileges, manage secrets, monitor logins, and test both success and failure scenarios.

## References

Content is based on official sources for **Apache Tomcat 11.0.29 (2026-11-09)** and Jakarta Servlet; reviewed **2026-11-28**. When operating Tomcat 9/10 or other patch releases, verify the documentation for your exact branch because classes, attributes, and algorithms may differ.

- [Apache Tomcat 11 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/realm-howto.html)
- [Apache Tomcat 11 — Realm Component Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/realm.html)
- [Apache Tomcat 11 — CredentialHandler Component](https://tomcat.apache.org/tomcat-11.0-doc/config/credentialhandler.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat 11 — UserDatabase Resource](https://tomcat.apache.org/tomcat-11.0-doc/config/globalresources.html)
- [Apache Tomcat 11 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Manager Application How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html)
- [Apache Tomcat 11 — SSL/TLS Configuration How-To](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/)
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
