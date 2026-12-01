# Connection, Authentication, JDBC, and Insufficient Privilege Errors

Liquibase can parse a changelog completely and still fail to deploy because it cannot open a database connection, cannot authenticate the account, cannot load the JDBC driver, or lacks privileges on the target schema. These errors typically appear during application startup, when running CLI commands, or right after Liquibase connects successfully and begins creating the history table or executing a changeset.

The key is identifying **which layer the error occurs at**. DNS/firewall errors require network troubleshooting; login failures require checking credentials and authentication policies; JDBC errors require verifying the driver and URL; permission errors require checking database, schema, object, and Liquibase metadata table privileges. Changing privileges or configuration at the wrong layer can mask the root cause and grant unnecessarily broad access.

This lesson belongs to the **Troubleshooting** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson presents a layered diagnostic workflow, common JDBC errors, how to verify authentication and privileges for Liquibase, and how to validate after fixing.

## 1. Viewing Errors by Layer

A Liquibase run can pass through the following layers:

~~~text
Liquibase CLI / Spring Boot
          |
          v
  Connection Configuration
  URL, user, secret, schema
          |
          v
  JDBC driver
  classpath, version, URL parser
          |
          v
  Network and TLS
  DNS, TCP, firewall, certificate
          |
          v
  Database Authentication
  password, account, host policy
          |
          v
  Database and Schema Privileges
  CONNECT, USAGE, CREATE, ALTER...
          |
          v
  Liquibase metadata
  DATABASECHANGELOG / DATABASECHANGELOGLOCK
          |
          v
  Changeset Execution
  DDL, DML, sequence, view, routine...
~~~

Not every error follows this exact order. For example, a driver error can appear before opening a socket; an already-opened connection can fail when Liquibase reads metadata; or a changeset might only lack privileges on one specific object.

### 1.1. Classification by Symptom

| Symptom or Message | Typical Layer Involved | First Thing to Check |
|---|---|---|
| **UnknownHostException** | DNS/hostname | Hostname, DNS resolver, network namespace. |
| **Connection refused** | TCP/listener | Host, port, database listener, firewall. |
| **Connection timed out** | Network or endpoint | Route, security group, network policy, firewall, port. |
| **SSLHandshakeException** | TLS/certificate | CA, hostname, protocol, and truststore. |
| **No suitable driver** | JDBC driver/URL | Whether the driver is on the classpath and the URL format is valid. |
| **ClassNotFoundException** with driver name | JDBC classpath | Dependency and classloader. |
| **password authentication failed** | Authentication | User, password, auth policy, and target database. |
| **Access denied / Login failed** | Authentication or connect privilege | Account, allowed host, database, and login state. |
| **permission denied for schema** | Schema privilege | USAGE, CREATE, owner, and role membership. |
| **must be owner of table** | Object ownership | Object owner and roles permitted to alter it. |
| **CREATE command denied** | DDL privilege | Grants on the database/schema and target object. |
| Cannot create/write Liquibase history tables | Metadata permission | Metadata schema, table creation privilege, and DML on history/lock. |

The message is only a clue. Read the entire exception chain, SQLState, vendor error code, and database-side logs if available.

## 2. Concise Diagnostic Workflow

When an environment reports that Liquibase cannot connect or deploy, follow this order:

1. Identify the exact environment, host, port, database, schema, and timing of the error.
2. Determine whether Liquibase is running from the CLI, Spring Boot startup, or a pipeline; identify the actual DataSource selected.
3. Check the URL and driver before checking the password.
4. Check DNS and TCP from the exact machine/container/pod running Liquibase.
5. Verify TLS and authentication using the same host, port, database, user, and secret.
6. If the connection succeeds, check the current database, current user, current schema, and privileges.
7. Check privileges to create/read/write DATABASECHANGELOG and DATABASECHANGELOGLOCK.
8. Identify the specific changeset lacking privileges; grant only the privileges required for that object.
9. Re-run validate, status, and SQL preview before executing update.
10. After fixing, verify history, schema, runtime privileges, and application connectivity.

~~~mermaid
flowchart TD
    A[Liquibase reports an error] --> B{Driver and URL valid?}
    B -->|No| C[Fix dependency or JDBC URL]
    B -->|Yes| D{DNS/TCP/TLS reachable?}
    D -->|No| E[Fix DNS, network, listener, or certificate]
    D -->|Yes| F{Login succeeds?}
    F -->|No| G[Check user, secret, and auth policy]
    F -->|Yes| H{Correct database/schema?}
    H -->|No| I[Fix URL, profile, or default schema]
    H -->|Yes| J{Sufficient metadata and changeset privileges?}
    J -->|No| K[Grant scoped object privileges]
    J -->|Yes| L[Check SQL, preconditions, and schema state]
    C --> M[Re-verify from the same runtime]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

Do not move to the next step just because a test with another tool succeeded. Ensure the test uses the same network environment, driver, credentials, and configuration as the actual Liquibase run.

## 3. Checking the JDBC URL

The JDBC URL determines which driver to use and how to connect to the database. A small mistake in the port, database name, service name, or TLS parameters can prevent Liquibase from connecting.

### 3.1. Common Formats

| DBMS | Example URL Format | Points to Verify |
|---|---|---|
| PostgreSQL | jdbc:postgresql://db.internal:5432/customer_db | Host, port, database, and SSL parameters. |
| MySQL | jdbc:mysql://db.internal:3306/customer_db | Connector/J, database name, and sslMode. |
| MariaDB | jdbc:mariadb://db.internal:3306/customer_db | MariaDB driver and jdbc:mariadb scheme. |
| Oracle | jdbc:oracle:thin:@//db.internal:1521/customer_service | Service name, listener, and SID/service syntax. |
| SQL Server | jdbc:sqlserver://db.internal:1433;databaseName=customer_db | Instance, database, encryption, and trust certificate. |

Do not use a URL meant for one driver with another driver. For example, jdbc:mysql: and jdbc:mariadb: may require different drivers even though they belong to the same database family.

### 3.2. Separating Host, Port, Database, and Schema

These concepts are not synonymous:

- **Host:** the database server or endpoint.
- **Port:** the TCP listener port.
- **Database/catalog:** the database the connection opens into.
- **Schema:** the namespace containing tables, views, and objects.
- **Default schema:** the default schema based on the user or connection configuration.

A connection can succeed to the right host but the wrong database; or into the right database, yet Liquibase creates objects in a different schema. Therefore, after connecting, verify the database and schema identity using a query appropriate for the DBMS.

### 3.3. Examples of TLS Parameters

PostgreSQL can use certificate and hostname verification mode:

~~~text
jdbc:postgresql://db.internal:5432/customer_db?sslmode=verify-full&sslrootcert=/etc/db-certs/ca.pem
~~~

MySQL Connector/J has a server identity verification mode:

~~~text
jdbc:mysql://db.internal:3306/customer_db?sslMode=VERIFY_IDENTITY
~~~

SQL Server can enable encryption without blindly trusting certificates:

~~~text
jdbc:sqlserver://db.internal:1433;databaseName=customer_db;encrypt=true;trustServerCertificate=false
~~~

These are examples; how certificates/truststores are specified depends on the driver and version. Do not disable certificate verification as a long-term fix. Enabling TLS without verifying the server identity may still leave the connection unprotected against spoofed endpoints.

### 3.4. Do Not Embed Passwords in the URL

Avoid concatenating username/password directly into the JDBC URL. Characters like @, :, /, ?, #, % have special meaning in URLs and may require encoding; logs or exceptions might also accidentally expose the URL.

Prefer separate configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/customer_db
    username: customer_runtime
    password: <secret injected securely>
  liquibase:
    url: jdbc:postgresql://db.internal:5432/customer_db
    user: customer_migrator
    password: <migration secret injected securely>
~~~

In this example, both connections point to the same database but use two different accounts. Secrets must be supplied from a secret manager or deployment environment; never commit real values into the repository.

## 4. Checking the JDBC Driver and Classpath

Liquibase requires a JDBC driver compatible with the target DBMS. A Spring Boot application and the Liquibase CLI can have different classpaths: a driver present in the application is not guaranteed to exist in the CLI environment, migration container, or pipeline.

### 4.1. Signs of a Missing or Incompatible Driver

- **ClassNotFoundException:** the configured driver class is not on the classpath or is invisible to the classloader.
- **No suitable driver:** no registered driver matches the URL; an invalid URL or an unloaded driver can also cause this.
- **NoSuchMethodError / LinkageError:** there may be a version conflict between the driver or its dependencies.
- Connection failure after upgrading the DBMS: an older driver may not support the new protocol, authentication, or TLS version.

### 4.2. Commonly Used Driver Names

| DBMS | Common Driver Class |
|---|---|
| PostgreSQL | org.postgresql.Driver |
| MySQL Connector/J | com.mysql.cj.jdbc.Driver |
| MariaDB | org.mariadb.jdbc.Driver |
| Oracle JDBC | oracle.jdbc.OracleDriver |
| Microsoft SQL Server | com.microsoft.sqlserver.jdbc.SQLServerDriver |

JDBC 4 usually auto-registers drivers via service providers, so specifying driver-class-name is not always necessary. If configured manually, the class name must match the installed driver exactly.

### 4.3. Dependency Must Be on the Runtime Classpath

Maven example:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Gradle Kotlin DSL example for reference:

~~~kotlin
runtimeOnly("org.postgresql:postgresql")
~~~

The version can be managed by Spring Boot dependency management or explicitly pinned per project policy. With the Liquibase CLI, install the driver into the classpath used by the CLI according to that version's deployment method. Do not assume a driver packaged in the application artifact will automatically appear in the CLI container.

### 4.4. Checking for Version Conflicts

When multiple versions of the same driver or multiple JDBC libraries exist on the classpath:

1. Identify which driver class is actually loaded.
2. Check the actual artifact version inside the runtime image.
3. Cross-check against the DBMS server version and TLS/authentication requirements.
4. Remove duplicate dependencies or pin a compatible version.
5. Test using the exact image/artifact to be deployed.

Do not upgrade a production driver arbitrarily just to test. Changing the driver can affect URL parsing, data types, transactions, TLS, and authentication.

## 5. Distinguishing DNS, TCP, Timeout, and TLS Errors

Database connectivity does not depend solely on application configuration. The network from a container or pod to the database may differ from the developer's machine.

### 5.1. DNS and Hostname

Signs:

- UnknownHostException.
- Hostname resolves to an incorrect IP.
- Connection succeeds on a laptop but fails inside a container.

Check from the exact environment running Liquibase:

~~~bash
nslookup db.internal
~~~

On Windows you can use Resolve-DnsName db.internal; on Linux you can use getent hosts db.internal if available. Check search domains, DNS resolvers, private zones, and service discovery configuration.

Do not replace a hostname with an IP as a long-term fix if the TLS certificate validates against the hostname or if the database IP changes on failover.

### 5.2. TCP and Port

Signs:

- Connection refused: usually the endpoint is not listening on that port or a network device is actively rejecting the connection.
- Connection timed out: packets cannot reach the target or responses do not return within the deadline.
- No route to host: routing/network policy issues or the host is unreachable.

Check the port from the same machine/container:

~~~powershell
Test-NetConnection db.internal -Port 5432
~~~

~~~bash
nc -vz db.internal 5432
~~~

Use only the port appropriate for the DBMS. If TCP does not connect, check the listener, firewall, security group, network ACL, Kubernetes NetworkPolicy, VPN, routes, and source IP allowlist. Do not open broad firewall rules without identifying the source and destination flows.

### 5.3. Multiple Types of Timeouts

Do not confuse the following timeouts:

| Timeout | Meaning | Where to Check |
|---|---|---|
| DNS timeout | Failed to resolve hostname in time. | DNS resolver and network. |
| TCP connect timeout | Failed to establish socket. | Route, firewall, endpoint. |
| Login timeout | Failed to complete connection/authentication within allowed time. | DBMS load, network, authentication service. |
| Socket/read timeout | Connected, but waited too long for a response. | DBMS load, query, network, driver properties. |
| Pool connection timeout | Failed to acquire a connection from the pool within wait time. | Pool size, connection leak, busy connections. |
| Liquibase lock wait timeout | Waiting on Liquibase lock or DBMS lock. | Another migration, DBMS lock, changeset duration. |

Increasing every timeout to a large value does not fix the root cause. First determine whether it is waiting on DNS, TCP, login, pool, Liquibase lock, or SQL.

### 5.4. TLS and Certificates

Signs:

- SSLHandshakeException.
- PKIX path building failed.
- Certificate expired, unknown CA, or hostname mismatch.
- Server requires a TLS version/cipher unsupported by the client.

Check:

- Server certificate is valid (not expired) and matches the hostname.
- CA chain is present in the truststore or driver trust configuration.
- System/container clock is accurate.
- JDBC driver supports the server's TLS version and cipher suite.
- Endpoint behind a proxy/load balancer presents the appropriate certificate.

Do not disable TLS or enable trust-all-certificates mode to bypass the error. Install the proper CA, configure the hostname, and verify server identity.

## 6. Authentication and Database Account Errors

When TCP/TLS succeeds but the database rejects the login, focus on the user, secret, and authentication policy.

### 6.1. Common Causes

- Wrong username/password or a secret from a different environment.
- Password expired, account locked, or disabled.
- Account is only allowed to connect from a specific host/IP.
- Database requires an authentication method unsupported by the driver/client.
- Password contains special characters that were truncated or mis-encoded when passed via URL/config.
- Secret was rotated, but the pod/container still holds the old value.
- Liquibase is using a different DataSource or credentials than the application.
- Wrong database/catalog/service name causing authentication against a different endpoint.

Do not assume a failed login means a wrong password. Inspect the vendor error code and database logs to distinguish between account issues, host policies, auth methods, and database access.

### 6.2. PostgreSQL

Common errors:

- password authentication failed for user: check user, password, secret source, and auth method.
- no pg_hba.conf entry: host/database/user does not match an access rule in pg_hba.conf.
- role does not exist: wrong role name or connected to a different cluster.
- database does not exist: wrong database name or not yet created.

Useful SQLStates:

| SQLState | Common Meaning |
|---|---|
| 28P01 | Invalid password. |
| 28000 | Invalid authorization specification. |
| 08001 | SQL client unable to establish SQL connection. |
| 42501 | Insufficient privilege. |

SQLState and the specific message should be read alongside server logs; do not infer every cause from a single code alone.

### 6.3. MySQL/MariaDB

Messages may include:

- Error 1045: access denied on login; check user, password, host part of the account, and authentication plugin.
- Error 1044: account is not allowed to access the specified database.
- Error 1130: host is not allowed to connect.
- Error 1142: specific command denied due to missing privilege.

In MySQL, accounts typically consist of a user and host, such as liquibase_migrator at host pattern 10.%. Grants for a localhost account do not necessarily apply to connections from a pod or another server. Use SHOW GRANTS to inspect the exact account selected by the database.

### 6.4. SQL Server and Oracle

For SQL Server, distinguish between a server-level login and a database user. A successful login does not guarantee the user has access to the target database. Check the default database, database user mapping, authentication mode, and login status.

For Oracle, check the service name/SID, account status, password expiry/lock, listener, and schema privileges. The connecting user is not necessarily the owner of the schema containing the objects; verify the current schema and grants.

### 6.5. Checking Secrets Without Exposing Them

- Confirm the secret reference points to the right environment and version.
- Check rotation timing versus when the workload picked up the secret.
- Do not print passwords to terminals, logs, or tickets.
- Do not pass passwords as command-line arguments if there is a risk of exposure via process lists/history.
- Use a secret manager, mounted secrets, or platform-supported secure mechanisms.
- If manual login testing is needed, use a secure client from the same host/network path as Liquibase.

## 7. Checking Which DataSource Liquibase Actually Uses

An application can have a runtime DataSource, a read-only DataSource, and a migration DataSource. A successful connection via JdbcTemplate does not prove Liquibase uses the same connection.

### 7.1. Spring Boot

Common properties:

| Property | Role |
|---|---|
| spring.datasource.url | URL of the application DataSource. |
| spring.datasource.username | User of the application DataSource. |
| spring.liquibase.url | Dedicated Liquibase URL if configured. |
| spring.liquibase.user | Dedicated Liquibase user. |
| spring.liquibase.password | Dedicated Liquibase secret. |
| spring.liquibase.driver-class-name | Dedicated driver class when needed. |
| spring.liquibase.default-schema | Default schema for changesets per supported configuration. |
| spring.liquibase.liquibase-schema | Schema holding Liquibase metadata per supported configuration. |

If no separate connection is configured, Liquibase usually uses the primary DataSource provided by Spring Boot. If a @LiquibaseDataSource bean exists, that bean may be selected for Liquibase. Precedence details depend on the Spring Boot version and bean configuration.

Check the active profiles, environment variable overrides, and auto-configuration report. Do not rely solely on YAML files in the repository: runtime configuration can be overridden by profiles, environment variables, command-line arguments, secret mounts, or the deployment platform.

### 7.2. Liquibase CLI

The CLI can load configuration from command options, properties files, environment variables, or deployment mechanisms. Check:

- --url points to the right DBMS/database.
- --username is the right migration account.
- Password secret is provided securely.
- Driver is on the CLI classpath.
- Changelog file and schema options are correct.
- Liquibase version in the pipeline matches the tested version.

Example command without passing the password on the command line:

~~~bash
liquibase \
  --url="jdbc:postgresql://db.internal:5432/customer_db" \
  --username="customer_migrator" \
  --changelog-file="db/changelog/master.yaml" \
  status --verbose
~~~

The password is supplied via the pipeline's secure secret/config mechanism supported by the CLI version in use. Avoid enabling debug or printing the entire resolved configuration if it could expose credentials.

### 7.3. Verifying Connection Identity

After connecting successfully, run a read-only query appropriate for the DBMS:

~~~sql
-- PostgreSQL
SELECT current_database(), current_user, current_schema();
~~~

~~~sql
-- MySQL / MariaDB
SELECT DATABASE(), CURRENT_USER(), USER();
~~~

~~~sql
-- SQL Server
SELECT DB_NAME(), SUSER_SNAME(), USER_NAME();
~~~

The results help verify the actual database, user, and schema. If Liquibase uses a dedicated connection, run the check using the Liquibase connection itself or a client with the exact same credentials and endpoint.

## 8. Distinguishing Connection, Schema, and Object Privileges

A successful login only proves the database accepted the session. Liquibase still needs to read/write metadata and execute changesets.

| Privilege Layer | Example | Possible Errors |
|---|---|---|
| Instance/login | Login allowed into the DBMS. | Login failed, account locked. |
| Database | CONNECT or database access privilege. | Database access denied. |
| Schema | USAGE, CREATE, owner/schema privileges. | Permission denied for schema. |
| Object | ALTER table, CREATE index, DROP constraint, SELECT/UPDATE rows. | Must be owner, command denied. |
| Sequence/routine | Sequence usage, execute function, create/alter routine. | Permission denied for sequence/function. |
| Liquibase metadata | Create or read/write history and lock tables. | Cannot create/read/update DATABASECHANGELOG. |

Privilege grants must match the actual change types in the changelog. A changeset creating a table may require schema privileges; a changeset creating a sequence, trigger, view, procedure, or index may require different privileges.

## 9. Liquibase Metadata Privileges

Liquibase typically requires two management tables:

- **DATABASECHANGELOG:** stores processed changesets, timestamps, execution types, and checksums.
- **DATABASECHANGELOGLOCK:** coordinates so only one Liquibase process updates the history at a time.

When these tables do not exist yet, Liquibase needs privilege to create them in the metadata schema. When they already exist, Liquibase needs privileges to read and update history, and read/write the lock; exact privileges also depend on the version and administrative operations.

### 9.1. Common Errors

- The user has privileges to create business tables, but lacks privileges to create metadata tables in a separate schema.
- The DBA pre-created the metadata tables, but has not granted DML to the migration user.
- liquibase-schema points to a different schema than the one where privileges were granted.
- The lock table has a different owner and the migration user cannot update it.
- Default schema differs between the CLI and Spring Boot.
- A pipeline uses a different user or metadata schema and therefore sees a separate history.

### 9.2. Verification Workflow

1. Identify the actual schema containing DATABASECHANGELOG and DATABASECHANGELOGLOCK.
2. Verify both tables exist and the migration user can read them.
3. Verify the migration user can update the lock row.
4. If the tables do not exist yet, verify object creation privileges in the metadata schema.
5. If the DBA pre-manages the metadata tables, confirm the owner and DML grants are appropriate.
6. Check that all environments share the intended metadata schema.

Do not drop the history or lock table to fix a permission error. If a lock is currently held, identify the process and session holding the lock before handling it per your runbook.

## 10. DDL and DML Privileges for Changesets

### 10.1. PostgreSQL

A migration role typically needs:

- CONNECT on the database.
- USAGE on the schema to access objects.
- CREATE on the schema if creating new objects.
- Ownership or appropriate privileges to modify existing objects.
- DML privileges if changesets backfill/seed data.
- Privileges on sequences, routines, or specific objects if used by changesets.
- Read/write privileges on Liquibase metadata.

Basic grant example for a DBA-managed schema:

~~~sql
GRANT CONNECT ON DATABASE customer_db TO customer_migrator;
GRANT USAGE, CREATE ON SCHEMA customer TO customer_migrator;
~~~

This is not a complete privilege set for every migration. PostgreSQL requires ownership or appropriate role membership for many ALTER/DROP operations on existing objects; GRANT CREATE on a schema does not automatically grant privileges to alter tables owned by other users. DBAs must align ownership/role membership and object-level privileges.

If a changeset uses a sequence, check sequence privileges separately. If the runtime role needs to use sequences created by migrations, appropriate grants must be added; table privileges do not automatically include all sequence privileges.

### 10.2. MySQL/MariaDB

Privileges are granted per account and database/object. A migration may require CREATE, ALTER, DROP, INDEX, REFERENCES, CREATE VIEW, TRIGGER, or routine privileges depending on the change type.

Verification example:

~~~sql
SHOW GRANTS FOR CURRENT_USER();
SELECT CURRENT_USER(), DATABASE();
~~~

Do not grant server-wide privileges if changes are only needed in one database. Grant scoped to the specific database and host; verify the exact account host pattern selected by the server on login.

### 10.3. SQL Server and Oracle

SQL Server separates logins, database users, schema owners, and roles. Privileges to create schemas/objects or alter objects should be granted at the proper scope; db_owner membership is broad and should not be the default.

Oracle typically ties schemas to users. Privileges for CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE, tablespace quotas, and object privileges are distinct. Granted roles may not behave as expected in certain PL/SQL or dynamic SQL contexts; verify direct privileges and execution rights.

Specific grant statements must be confirmed by a DBA according to the DBMS/version and security policy.

## 11. Identifying Which Privileges a Changeset Needs

Do not grant broad DDL privileges before knowing which statement failed. Match the changeset against the SQL generated by Liquibase:

| Change type | Possible Privileges Needed |
|---|---|
| createTable | CREATE on schema/database, object creation privilege, and related metadata. |
| addColumn / modifyDataType | ALTER object; often requires owner or DBMS-equivalent privilege. |
| createIndex | Index creation privilege on table/schema; some DBMSs require owner. |
| addForeignKeyConstraint | ALTER table and appropriate reference privileges. |
| insert / update / delete | DML on the table and read privileges on source tables if any. |
| createView | CREATE VIEW and read privileges on source tables. |
| createSequence | Sequence creation privilege; sequence usage for runtime may be separate. |
| sql / stored procedure / trigger | Depends on native statements and specific DBMS privileges. |

SQL preview is an essential tool to see what Liquibase actually intends to run. If a changeset uses native SQL, do not infer required privileges solely from the changeset name.

## 12. Separating Liquibase Privileges from Runtime Privileges

When sharing a single DataSource, the account can both execute DDL and serve application queries. This approach is simple but increases runtime privileges. For environments requiring least privilege, you can separate them:

| Account | Recommended Privileges |
|---|---|
| customer_runtime | SELECT/INSERT/UPDATE/DELETE on required business objects; necessary sequences/routines. |
| customer_migrator | DDL in owned schemas, DML only when changesets require it, history/lock privileges. |
| customer_reader | SELECT on permitted views/tables. |
| DBA/platform | Database administration, user management, backups, and task-specific configuration. |

Do not leave the runtime application with ALTER, DROP, or broad owner privileges just because Liquibase startup shares credentials. If migrations run in a pipeline, the runtime can start after migration using a more restricted role.

### 12.1. Privileges for Future Objects

A migration role creating a new table does not automatically give the runtime role read/write access to that table. You must design grants/default privileges for new objects, or include appropriate grant changesets.

For example, PostgreSQL can use default privileges per owner/schema to grant access to future objects. Syntax and scope depend on the role creating the objects; sequences and routines must be checked separately. Do not assume grants on existing tables automatically apply to tables created in the future.

## 13. Diagnosing with Logs, SQLState, and DBMS Sessions

### 13.1. Enabling Just Enough Logging

During investigation, you can temporarily raise Liquibase logging to info or debug depending on the version. The goal is to identify:

- Selected driver and URL (with sensitive details redacted).
- When the connection opens and when it fails.
- Database/schema/user if logs can safely provide them.
- Currently running changeset and associated SQL.
- Root exception, SQLState, and vendor code.

Do not leave debug logging enabled long-term in production if logs can contain sensitive SQL, URLs, or credentials. Never post unredacted logs containing secrets to public channels.

### 13.2. SQLState Helps Narrow Down the Issue

| SQLState Class | General Meaning |
|---|---|
| 08 | Connection exception. |
| 28 | Invalid authorization specification. |
| 42 | Syntax error or access rule violation depending on specific code. |
| 40 | Transaction rollback. |

SQLState is a general classification standard; vendor codes and server logs usually provide more detail. For example, a class 42 error can be a syntax error or an access violation, so read the full code.

### 13.3. Checking Database Sessions

If permitted to view sessions, a DBA can confirm:

- Which IP/host the session originates from.
- Which user/login is connecting.
- Current database and schema.
- Whether the session is waiting on a lock or hitting a connection limit.
- What reason the server log recorded for rejecting a login or statement.

Session information helps distinguish between Liquibase failing to reach the DBMS versus connecting and being rejected at the SQL layer.

## 14. Real-World Scenarios and How to Handle Them

### Scenario A — No suitable driver

**Possible causes:** driver is not on the CLI classpath, wrong URL scheme, dependency excluded from the runtime image, or classloader failed to load the service provider.

**How to handle:**

1. Read the URL and identify the required DBMS/driver.
2. Confirm the driver artifact exists in the exact runtime image or Liquibase CLI classpath.
3. Verify the driver class name if explicitly configured.
4. Check driver versions and dependency conflicts.
5. Test the connection using the exact artifact/pipeline, not just inside an IDE.

### Scenario B — Connection refused or timeout

**Possible causes:** wrong host/port, listener not running, firewall, network policy, routing, or endpoint unavailable.

**How to handle:**

1. Confirm the hostname and port from the runtime configuration.
2. Check DNS and TCP from the same container/pod/host.
3. Confirm the database listener is listening on the expected interface/port.
4. Check source IP allowlists and network rules.
5. If using a proxy/load balancer, check health and routing.

### Scenario C — Login succeeds with a client but fails in Liquibase

**Possible causes:** client uses a different host, profile, credentials, driver, or authentication plugin.

**How to handle:**

1. Compare URL, database, user, and endpoint; redact passwords.
2. Confirm which DataSource Liquibase is using.
3. Confirm which secret version the process actually receives.
4. Check driver/JDBC authentication support.
5. Cross-check DBMS server logs and source host.

### Scenario D — Login succeeds but cannot create DATABASECHANGELOG

**Possible causes:** missing CREATE on the metadata schema, schema does not exist, wrong liquibase-schema, or user lacks object creation privileges.

**How to handle:**

1. Verify the metadata schema.
2. Check table creation privileges in that schema.
3. If the DBA pre-created the metadata tables, check owner and DML grants.
4. Check the default schema and profile.
5. Re-run status after privileges are granted and verify metadata is written in the right place.

### Scenario E — History is written but changeset reports permission denied

**Possible causes:** migration role has metadata privileges but lacks privileges on business objects, or the changeset needs specific DDL/DML privileges.

**How to handle:**

1. Identify the failing changeset and SQL statement.
2. Identify the denied object/schema.
3. Check owner, grants, and role membership.
4. Grant the exact required privilege for the right object and account.
5. Check whether the schema was partially altered before retrying.

### Scenario F — Migration succeeds but application reports permission denied

**Possible causes:** runtime role lacks privileges on newly created objects or sequences/views/routines.

**How to handle:**

1. Check the actual runtime user.
2. Identify the denied object and operation.
3. Grant necessary runtime privileges or add grants/default privileges to the migration workflow.
4. Re-test both SELECT and DML/sequence operations.
5. Do not grant DDL to runtime to fix a DML error.

## 15. Errors After Fixing Connectivity or Privileges

Once connectivity is restored, do not assume you can run update immediately. A previous run may have partially created objects or committed DDL before failing.

Before retrying:

- Check which changesets are already recorded in DATABASECHANGELOG.
- Inspect the actual schema for partially created objects.
- Determine whether the DBMS supports transactional DDL for those statements.
- Check DATABASECHANGELOGLOCK status.
- Run status --verbose and validate.
- Generate SQL preview for pending changesets.
- If the schema diverges from history, make a remediation plan; do not arbitrarily delete history rows or use changelogSync.

If a changeset ran some SQL statements without being recorded, assess object and data state before deciding on forward fixes, verified manual rollback, or restore. Do not retry blindly.

## 16. Verified Hands-On Lab

**Context:** a Spring Boot application using PostgreSQL, Liquibase running with the customer_migrator account, and the runtime application using customer_runtime.

### Phase A — Verify Driver and URL

1. Confirm the PostgreSQL driver is on the application's runtime classpath.
2. Verify URL, host, port, and database.
3. Run DNS/TCP checks from the same runtime environment.
4. Verify TLS/certificates if required by the database.
5. Record the SQLState/vendor code during connection tests.

### Phase B — Verify Authentication

1. Supply the migration secret via a secret manager or safe test mechanism.
2. Confirm the account exists, is not locked/expired, and is allowed from the source host.
3. Log in using the exact endpoint/user from the same environment.
4. Run queries verifying the current database/user/schema.
5. Test an invalid secret on a lab database to recognize the auth error message; do not repeat failed attempts against production.

### Phase C — Verify Metadata and Changeset Privileges

1. Create a business schema and a metadata schema in the lab database.
2. Grant minimal privileges to the migration role.
3. Run Liquibase to create history/lock and apply changesets creating tables, indexes, sequences, or views.
4. Intentionally revoke a required privilege in the lab, observe the error, and identify the denied object.
5. Re-grant the specific privilege, and check schema/history before re-running.

### Phase D — Verify Runtime Role

1. Connect using customer_runtime.
2. Test SELECT/INSERT/UPDATE on required business objects.
3. Verify runtime cannot ALTER/DROP the schema if policy requires.
4. Check privileges on sequences, views, and newly created objects.
5. Record results and any missing privileges.

**Pass criteria:** able to distinguish driver, network, TLS, authentication, and permission errors; prove Liquibase uses the intended URL/user; history is created in the expected schema; migration role has required privileges; runtime role has business privileges without holding broad DDL.

## 17. Connection and Privilege Troubleshooting Checklist

- [ ] Identify the exact environment and where Liquibase executes.
- [ ] Check JDBC URL, host, port, database/service name, and schema.
- [ ] Confirm the driver matches the DBMS, is on the right classpath, and is compatible.
- [ ] Check DNS/TCP from the same container/pod/host.
- [ ] Verify TLS, CA, hostname, and certificate expiration.
- [ ] Confirm the active profile and actual DataSource used by Liquibase.
- [ ] Verify secret version, user, host policy, and account state.
- [ ] Do not write passwords or URLs containing secrets into logs.
- [ ] Verify the actual database, schema, and user after login.
- [ ] Distinguish database, schema, object, sequence/routine, and metadata privileges.
- [ ] Confirm create/read/write privileges on DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- [ ] Identify which specific changeset/SQL needs which privilege.
- [ ] Do not grant superuser or db_owner just to bypass errors.
- [ ] Check schema/history/lock state before retrying.
- [ ] Run validate, status, and SQL preview before update.
- [ ] Verify the runtime role after migration completes.

## 18. Self-Check Questions

1. Why is Connection refused different from Connection timed out?
2. What possibilities does No suitable driver usually indicate?
3. Why might a driver present in a Spring Boot application be missing in the Liquibase CLI?
4. How do PostgreSQL and MySQL JDBC URLs differ?
5. Why should passwords not be embedded directly into the JDBC URL?
6. At which layer should UnknownHostException be investigated?
7. What are the possible causes of a TLS handshake failure?
8. In PostgreSQL, how does pg_hba.conf affect authentication?
9. Why does a MySQL account require considering both user and host?
10. Does a successful login prove the migration user has table creation privileges?
11. Which metadata tables does Liquibase need to access, and why?
12. How do USAGE/CREATE on a PostgreSQL schema differ from table ownership?
13. Why can a migration role run DDL while the runtime role still cannot read the newly created table?
14. When a changeset fails partway through, why should you not retry immediately?
15. How do you verify that Liquibase and the application are pointing to the same database?

## Conclusion

Connection, authentication, JDBC, and privilege errors must be handled at the right layer: **URL/driver, DNS/TCP/TLS, account authentication, database/schema/object privileges, and Liquibase metadata**. Once connected, verify the actual database, user, and schema; when a changeset fails, inspect the specific SQL and required privileges rather than granting broad administrative rights. Before retrying, reconcile the actual schema against DATABASECHANGELOG and locks to avoid re-running on a partial state. Evidence-based diagnostics and separating runtime/migration roles make **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** deployments more reliable across Spring Boot, CLI, and CI/CD.
