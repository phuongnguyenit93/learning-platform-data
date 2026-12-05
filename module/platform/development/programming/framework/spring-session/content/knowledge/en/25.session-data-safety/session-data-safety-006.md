# Redis Access Permissions, Database Privileges, and Service Account Scope

## Lesson Objectives

Spring Session stores session state in a shared data store such as Redis or JDBC. This data store can contain the Session ID, session expiration, application attributes, and even authentication details stored by Spring Security in the SecurityContext. Consequently, an application connection account with permissions to read or modify sessions can also affect the identity and privileges of logged-in users.

Access permission design must strictly limit the resources, operations, and environments each account is permitted to use. The runtime application needs permissions to read, create, update, and delete sessions during normal operation. It typically does not need permissions to administer Redis, create schemas, alter tables, or access another application's data. Migration, administrative, and operational accounts must have separate scopes.

After this lesson, you will be able to:

- Explain why session read/write permissions directly impact authentication security.
- Design Redis ACLs by application account, key namespace, and required channels.
- Grant least-privilege SQL permissions for Spring Session tables.
- Separate runtime, migration, backup, and break-glass accounts.
- Distinguish an application's service account from end-user identities.
- Scope permissions by environment, application, and tenant.
- Manage credentials, TLS, rotation, and auditing.
- Test both allowed operations and operations that must be denied.
- Avoid relying on namespaces or logical databases as the sole security boundary.

## 1. Why Is the Session Store a Sensitive Resource?

A session can contain many kinds of data:

- The session identifier sent by the client via cookie or header.
- Creation time, last access time, and expiration deadline.
- Application attributes such as shopping cart, locale, or workflow state.
- Principal or SecurityContext information stored by Spring Security.
- Custom attributes placed into the session by the application.

If an unauthorized account reads session data, it can harvest sensitive information or still-valid Session IDs. If that account can modify sessions, it can tamper with attributes, corrupt authentication state, or cause errors for users. If it deletes sessions, it can force users to log in again or disrupt service.

Access permissions to the session store are therefore close to access permissions over part of the application's security state. Redis or JDBC session tables should never be treated as a harmless cache.

### Three Primary Impacts of Overly Broad Permissions

| Overly Broad Permission | Potential Impact |
|---|---|
| Reading all keys or all session rows | Exposure of Session IDs, attributes, and authentication data |
| Writing or modifying sessions out of scope | State tampering, session corruption, or impacting other users |
| Bulk deletion or store administration | Widespread logouts, outages, or data destruction |

The application needs sufficient read/write permissions to operate, yet permission scope must be bounded strictly to the session store owned by that application.

## 2. Distinguishing Service Accounts and User Accounts

A service account is the technical identity an application process uses to connect to Redis or a database. It represents the Spring Session workload, not an end user currently logged in.

Examples:

- **spring-session-prod-runtime**: the production application's runtime account.
- **spring-session-migration**: the account used when deploying schemas or migrations.
- **platform-backup**: the backup system account governed by its own policy.
- **operator-breakglass**: an emergency account granted controlled privileges.

End users such as Alice or Bob are authenticated at the Spring Security layer. They do not need and must never receive Redis or database credentials.

### Two Distinct Control Layers

| Layer | Question Answered | Mechanism |
|---|---|---|
| Data infrastructure | Which process may connect and operate on which keys/tables? | Redis ACLs, SQL grants, network policies, TLS |
| Application | Which user may view or modify which business data? | Authentication, authorization, tenant checks, service logic |

Redis ACLs do not replace authorization in Spring Security. Conversely, Spring Security checking user permissions does not make a Redis account allowed to access every key safe.

If all user requests run through a single service account, the database sees only that application account. Scoping data per user or tenant must still be enforced at the application layer or via an appropriate dedicated database design.

## 3. Principle of Least Privilege

Least privilege means each identity holds only the permissions needed to accomplish its assigned task, within the required time and scope.

Applied to Spring Session:

1. Use a separate service account for each application or workload requiring an independent access boundary.
2. Separate accounts across dev, test, staging, and production environments.
3. Grant runtime access only to the application's key namespace or schema.
4. Grant only the Redis commands and SQL privileges genuinely required.
5. Never grant server administration rights to the web process.
6. Use separate accounts for schema migrations and backups.
7. Establish expiration, rotation, and credential revocation procedures.
8. Log and review permission changes.
9. Test that out-of-scope access is denied.
10. Periodically remove privileges that are no longer used.

Never grant **ALL PRIVILEGES**, Redis **+@all**, or database owner privileges to a runtime account merely to avoid permission errors during deployment.

### Identity and Permission Matrix

| Identity | Appropriate Permissions | Should Not Be Granted by Default |
|---|---|---|
| Spring Session Runtime | Read/write/delete sessions within application scope | Redis CONFIG, FLUSHALL, ACL SETUSER, DROP DATABASE |
| Schema migration | Create/alter schemas and indexes within deployment windows | Routine runtime usage |
| Backup | Read data or snapshots per backup tool requirements | Writing business sessions or altering schemas |
| Monitoring | Read metrics and health within scope | Reading full session payloads |
| Break-glass operator | Approved, time-bound, audited emergency access | Shared, indefinite credentials |

Exact permissions depend on Redis version, Spring Session repository, driver, database engine, and application features. Measure and test actual operations before finalizing ACLs/grants.

## 4. Separating Environments and Application Scopes

Do not share the same credential across dev, staging, and production. If a test environment credential leaks, it must never open a path into the production session store.

Example separation:

~~~text
Redis production
  user: shop-session-prod
  keys: shop:prod:spring-session:*

Redis staging
  user: shop-session-staging
  keys: shop:staging:spring-session:*

Database production
  role: shop_session_runtime
  schema: shop_session

Database staging
  role: shop_session_staging
  schema: shop_session_staging
~~~

Names are illustrative only. Every environment needs independent credentials, secrets, endpoints, and permissions.

If multiple applications share one Redis cluster, grant a distinct ACL key pattern to each application. If a stronger boundary is required or applications have differing sensitivity levels, use separate Redis deployments or databases/schemas rather than relying solely on key naming conventions.

### Namespaces Do Not Create a Security Boundary on Their Own

Spring Session Redis can use a namespace to add a prefix to keys. Namespaces help prevent key collisions across applications and environments. However, a namespace is merely a naming convention if ACLs do not restrict keys accordingly.

If a service account has **~*** permission, configuring the application namespace **shop:prod:spring-session** does not stop that credential from reading another application's keys.

Combine namespaces with Redis ACL key patterns or isolate infrastructure when stronger isolation is required.

### Redis Logical Databases Are Not a Security Boundary

Redis logical databases (for example DB 0, DB 1) are primarily a way to partition the keyspace within the same server. They do not replace ACL key patterns, dedicated users, or dedicated instances. A client with broad permissions can still switch databases or access other resources depending on configuration.

In Redis Cluster, logical databases other than 0 are not supported as in standalone mode. Therefore, never design production isolation around database numbers.

## 5. Restricting Redis Permissions with ACLs

Redis ACLs allow creating users with enabled/disabled state, passwords, key patterns, channel patterns, and allowed command sets.

A Spring Session application should use its own user instead of sharing the **default** user across all workloads. The runtime user must only access the key prefix owned by the application.

Conceptual example:

~~~text
ACL SETUSER shop-session-prod reset on >LONG_RANDOM_SECRET ~shop:prod:spring-session:*
~~~

The command above illustrates enabling a user, setting a password, and restricting the key pattern. It does not yet grant command permissions, so it is not enough for the application to function. You must add the exact commands used by the repository and enabled features.

Redis ACLs support key patterns. In Redis versions supporting separate read/write key patterns, read and write permissions can be distinguished using the corresponding ACL syntax. Check the documentation for your exact Redis version before applying.

### Why Avoid Granting +@all?

**+@all** allows every command recognized by Redis for that user. For a runtime account, this can expand privileges to administrative operations, data deletion, or unnecessary configuration changes.

Similarly, granting **~*** allows accessing keys outside the application's namespace.

A session runtime account should never be allowed to:

- Modify other ACL users.
- Change server configuration.
- Shut down or restart the server.
- Flush the entire keyspace or database.
- Access another application's keys.
- Run dangerous commands unnecessary for the session repository.

### Command Permissions Must Be Based on the Real Repository

Spring Session Redis may operate on hashes, strings, sorted sets, sets, expirations, and pub/sub depending on the repository, version, and enabled features. Commands can include groups such as GET, SET, DEL, EXISTS, EXPIRE/PEXPIRE, PTTL, HGETALL, HSET, HDEL, SADD, SREM, ZADD, ZREM, ZRANGE, or PUBLISH/SUBSCRIBE.

This list illustrates common operation groups only; it is not a complete ACL to copy blindly for every version. Implementations may use additional commands or change storage layouts.

Proper workflow:

1. Pin the exact Spring Session and Spring Data Redis versions.
2. Use the same repository, save/flush mode, and expiration settings as production.
3. Run integration tests with a restricted Redis ACL user.
4. Capture denied commands and corresponding key patterns in the test environment.
5. Add each required command/key/channel incrementally.
6. Repeat the full flow of creating, reading, updating, expiring, and deleting sessions.
7. Confirm administrative commands and out-of-namespace keys remain denied.

Do not broadly grant entire command categories merely to make tests pass.

## 6. Key Namespaces and Redis ACL Patterns

Spring Session Redis can create multiple keys per session: session data, expiration tracking, principal indexes, or cleanup metadata. Key names and structures depend on the repository, namespace, and version.

If the namespace is **shop:prod:spring-session**, the ACL key pattern may start with:

~~~text
~shop:prod:spring-session:*
~~~

Before finalizing the pattern, however, inspect every key the repository actually creates. Some auxiliary structures may use different prefixes or patterns depending on configuration.

### Avoid Overly Broad Patterns

The following example provides no useful restriction:

~~~text
~*
~~~

It lets the user access all keys matching the pattern. When Redis is shared by multiple applications, cross-impact risk rises sharply.

Use dedicated prefixes scoped by:

- Application name.
- Environment.
- Data type.
- Tenant or data zone if architecture requires.

Examples:

~~~text
shop:prod:spring-session:...
billing:prod:spring-session:...
shop:staging:spring-session:...
~~~

Key prefixes organize scope, but must still be paired with ACLs so the server enforces the boundaries.

### Key Patterns Do Not Replace User Authorization

A service account may be allowed to read all sessions of the shop application in the production namespace. That does not mean user Alice is allowed to view Bob's session.

The application must keep Session IDs in cookies/headers and never expose an API letting arbitrary users supply another Session ID. Session administration endpoints must verify roles, tenants, purpose, and auditing.

If strict per-tenant isolation is required, consider separate stores/schemas or a data design that enforces tenant boundaries at the storage layer. Do not assume per-tenant prefixes are sufficient if the runtime account holds privileges across all prefixes.

## 7. Redis Pub/Sub and Keyspace Notifications

Spring Session Redis can use keyspace notifications to detect session expiration and publish lifecycle events. This depends on the repository, configuration, and enabled features.

Redis must be configured to emit the appropriate events. In some deployments, the server setting **notify-keyspace-events** must enable expiration events. That is a server configuration setting; never grant **CONFIG SET** permission to the application's runtime account.

### Separating Administrative and Subscription Permissions

- The Redis administrator configures keyspace notifications per infrastructure policy.
- The runtime session user is permitted to subscribe only to the exact required channels if the application enables listeners.
- Runtime never needs permission to alter Redis configuration.
- ACL channel patterns must restrict subscriptions strictly to the channels required by the actual Redis configuration.

Redis ACLs can restrict channels via channel patterns. Pub/sub syntax and permission requirements depend on the Redis version. Test the real listener to confirm only the required channels are allowed.

Do not grant subscription permission to all channels if only expiration events are needed. Other channels may carry operational traffic from unrelated applications.

### Events Do Not Replace State Checks

Keyspace notifications are asynchronous signals. Events can arrive late or be lost under certain operational conditions. Never treat a single event as absolute proof that a session is definitely still valid or already destroyed.

When handling requests, the repository must still verify session state in the data store according to its semantics. Events primarily assist cleanup, listeners, and lifecycle notifications.

## 8. Configuring a Dedicated SQL Account for Spring Session JDBC

With Spring Session JDBC, session data is typically stored in tables such as **SPRING_SESSION** and **SPRING_SESSION_ATTRIBUTES** following the schema provided by the Spring Session version.

The runtime application needs appropriate data manipulation privileges:

- SELECT to read sessions.
- INSERT to create sessions and attributes.
- UPDATE to update access timestamps, expiration, or attributes.
- DELETE to invalidate and clean up expired sessions.

Exact privileges must be verified against the schema script and SQL statements issued by the repository in the version in use.

### Separating Runtime and Migration Accounts

The runtime account typically does not need:

- CREATE TABLE.
- ALTER TABLE.
- DROP TABLE.
- CREATE SCHEMA.
- DROP SCHEMA.
- Database owner rights.
- Permission to grant privileges to other users.

The migration user needs DDL privileges inside controlled deployment windows. After migration, runtime continues using minimal DML credentials.

Illustrative PostgreSQL example:

~~~sql
CREATE ROLE shop_session_runtime
    LOGIN
    PASSWORD 'INJECT_FROM_SECRET_MANAGER';

GRANT CONNECT ON DATABASE shopdb TO shop_session_runtime;
GRANT USAGE ON SCHEMA shop_session TO shop_session_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE shop_session.spring_session
TO shop_session_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE shop_session.spring_session_attributes
TO shop_session_runtime;
~~~

Table names, schema names, and casing must match your project's migrations exactly. PostgreSQL distinguishes quoted and unquoted identifiers; verify actual object names before applying.

This SQL snippet illustrates the principle, not a verbatim script for every database. Check sequence permissions as well if your schema or custom SQL uses sequences. Default session tables typically rely on application-generated IDs, but do not assume that for every custom schema.

Never use an owner or superuser role for the runtime datasource.

### Cleanup and DELETE Privileges

Spring Session JDBC can remove expired sessions via cleanup mechanisms. If the runtime or an application scheduler runs cleanup, that account needs DELETE privilege on the relevant tables.

If you want to isolate cleanup into a separate operational job, you can assign a dedicated job identity with restricted permissions. However, ensure expired sessions are still cleaned up properly without granting broader permissions to the web application.

## 9. Separate Schemas, Separate Tables, and Tenant Permissions

A single database can hold data for multiple applications. Using separate schemas lets you scope grants by object:

~~~text
shopdb
  schema shop_session
    SPRING_SESSION
    SPRING_SESSION_ATTRIBUTES

  schema billing_session
    SPRING_SESSION
    SPRING_SESSION_ATTRIBUTES
~~~

The shop runtime account receives USAGE only on schema shop_session and DML only on shop's session tables. The billing runtime account has a parallel scope in its own schema.

For tenants, several approaches exist:

- Separate databases or schemas per tenant when strong isolation is required and tenant count is manageable.
- Table designs with a tenant key and database row-level security if the repository/schema supports that model.
- Keeping tenant context and authorization at the application layer when sharing a repository.
- Using distinct namespaces for Redis keys combined with ACLs if limiting service accounts by prefix.

Spring Session's default JDBC schema does not automatically deliver full tenant isolation simply by adding an arbitrary column. If modifying the schema/repository to include a tenant key, ensure every load, save, cleanup, and index query enforces the tenant constraint. Never add a tenant column while still querying globally by Session ID alone.

### One Service Account Is Not One Account per User

Applications normally use one runtime service account to manage sessions for many users. The database does not automatically know whether a request belongs to Alice or Bob unless the application passes that context via an explicitly designed mechanism.

Never place database credentials in the browser or create a database user per end user just to isolate sessions. Use Spring Security authorization and tenant-aware service logic; use database row-level security only if context is propagated safely and every transaction sets the right context reliably.

## 10. Migration Accounts and DDL Privileges

Spring Session JDBC requires tables and indexes compatible with the active version. Creating or updating schemas should live inside a migration pipeline such as Flyway or Liquibase.

A privilege-separated workflow:

1. The migration job retrieves DDL credentials from the secret store.
2. The job executes reviewed, versioned migrations.
3. The migration verifies schema/index compatibility.
4. Runtime deployment uses separate DML credentials.
5. Migration credentials are never mounted into web containers.
6. Auditing records the migration identity, timestamp, and applied version.

Do not let the runtime application automatically initialize or alter production schemas unless there is a clear operational requirement. DDL privileges carry a far larger blast radius than ordinary session operations.

If using Spring Session's schema initialization in dev/test environments, use a dedicated credential with appropriate rights. Production should have clear policies on who manages schemas and when migrations run.

## 11. Separating Backup, Restore, and Monitoring Permissions

Backups need to read session data in a manner suited to the Redis/database tooling, but do not need to share the runtime credential.

Backup accounts may need snapshot, replication, or backup-artifact read privileges depending on the platform. Restrict their ability to write live sessions and avoid granting unnecessary access to the application.

Restores are typically riskier than backups because they can overwrite current data. Require approval, verify the target environment, verify the snapshot timestamp, and have a rollback plan.

Monitoring only needs metrics such as:

- Connection successes/failures.
- Session counts or store size as aggregate metrics.
- Redis/JDBC command latencies.
- Connection pool usage.
- Timeout and permission-denied error rates.
- Cleanup or session expiration rates.

Do not grant monitoring systems permission to read session payloads when aggregate metrics suffice. Never log Session IDs, SecurityContexts, cookies, or sensitive session attributes.

## 12. Credential Management and Rotation

Redis and database credentials are operational secrets. Never commit them to Git, public configuration files, Docker images, or logs.

Credential sources should be:

- The platform's secret manager.
- Kubernetes Secrets with appropriate encryption and RBAC.
- Vault or an equivalent secrets management service.
- Infrastructure-protected environment injection.

Never write passwords directly in a committed application.properties file.

### Zero-Downtime Session Rotation

A rotation process must account for connection pools and open connections:

1. Create a new credential with the exact same least-privilege scope.
2. Allow both old and new credentials to coexist during a transition window.
3. Update the workload's secret.
4. Reinitialize or refresh connections via a supported mechanism.
5. Verify every instance connects using the new credential.
6. Revoke the old credential.
7. Check authentication-failure and session read/write metrics.

Do not delete the old user before all instances have switched over, unless an emergency requires immediate revocation. When running multiple replicas, perform rotation in an orderly, rollback-capable manner.

### Strong Passwords and ACL Users

Use sufficiently strong random secrets and never share them across environments. When Redis supports ACL users/passwords, do not rely on a shared default user across all applications.

Database roles should use dedicated credentials. Restrict privileges to create users/roles or alter grants at runtime.

## 13. TLS and Network Restrictions

ACLs govern what a client may do after connecting. Network policies govern which clients can reach the endpoint. TLS protects data in transit and authenticates the server per configuration.

Combine:

- Hosting Redis/databases inside private networks only.
- Firewalls/security groups permitting connections solely from required workloads.
- Enabling TLS when traversing networks susceptible to eavesdropping.
- Client verification of server certificates.
- Never disabling hostname verification to work around certificate errors.
- Never exposing Redis or database ports to the Internet.
- Restricting container egress where supported by the platform.

TLS does not replace ACLs. ACLs do not replace network isolation. Layered controls are needed because credentials can leak or a single workload can be compromised.

## 14. Access Permissions in Multi-Instance Deployments

In multi-node deployments, each instance typically uses the same kind of runtime service account, yet every connection is authenticated independently against Redis/the database.

Instances require:

- The same endpoint and environment.
- The same namespace or schema.
- Credentials with equivalent privileges.
- The same compatible serializer and repository setup.
- Necessary session read/write privileges.
- No unnecessary administrative privileges.

If instance A uses an overly privileged credential while instance B uses a restricted credential, failures may appear only when the load balancer routes requests to B. Therefore, verify permission configurations across every replica and every profile.

### Separating Identities by Workload

If an application comprises multiple workloads—such as web runtime, cleanup scheduler, and migration job—consider dedicated accounts:

- Web runtime: normal session operations.
- Cleanup job: deleting expired sessions when separated.
- Migration job: DDL/schema changes.
- Backup job: snapshot/backup privileges.

Do not proliferate accounts unnecessarily without real task boundaries; the goal is shrinking blast radius and keeping permissions auditable.

## 15. Testing Redis Permissions

Do not merely test that a user can connect. Verify that legitimate operations succeed and out-of-scope operations are denied.

A test suite:

1. Connect as the runtime user.
2. Create a session via the Spring Session application.
3. Read the session on a subsequent request.
4. Update attributes and verify persistence succeeds.
5. Log out and verify the session is deleted/invalidated.
6. Attempt to access a key outside the namespace and verify denial.
7. Attempt administrative commands like CONFIG or ACL SETUSER and verify denial.
8. If an expiration listener is present, verify only the required channels can be subscribed.
9. Confirm the application still works with real ACLs enforced.

Example of probing an out-of-scope key with redis-cli or a controlled test client:

~~~text
GET billing:prod:spring-session:sample
~~~

The shop user must not be able to read billing keys. Tests must verify permission-denied responses per Redis policy.

You can use ACL dry-run or ACL check commands supported by your Redis version to evaluate whether a command is permitted. However, full integration tests through the application are required to prove the exact command set the repository actually needs.

Never turn on public Redis MONITOR or log full commands potentially containing sensitive data in production just to discover commands. Use test environments, protected instrumentation, or filtered permission-denied logs.

## 16. Testing JDBC Permissions

For databases, run integration tests using the actual runtime role rather than the owner account commonly used in tests.

Verify:

- The runtime role can connect to the database.
- It can SELECT sessions.
- It can INSERT new sessions.
- It can UPDATE sessions and attributes.
- It can DELETE sessions during logout/cleanup.
- It cannot CREATE, ALTER, or DROP tables.
- It cannot read schemas/tables belonging to other applications.
- It cannot grant permissions to other roles.
- The migration job uses its separate credential and can execute required DDL.

A critical test is exercising the Spring Session repository end-to-end under the runtime role. A test that only runs SELECT 1 does not prove the permissions required for the session lifecycle.

### Testing Permissions Across Environments

Run the same test suite against:

- Local Redis/JDBC tests.
- Staging credentials.
- Production-equivalent ACLs/grants in a protected test environment.

Never put production credentials in unit tests or print credentials in CI logs. CI should fetch secrets from a secret store and mask output.

## 17. Access Control for Session Administration

Some systems provide administrative features to inspect active sessions, revoke sessions, or remotely log out users. These are sensitive APIs.

Protect them with:

- A dedicated administrative role.
- Authorization scoped by tenant or user boundary.
- Auditing of actor, purpose, and timestamp.
- CSRF protection when invoked via cookies/browser.
- Rate limits and extra confirmation for bulk operations.
- Never returning Session IDs or sensitive payloads to the UI or logs.
- Displaying only the minimum data needed for support.

Do not let support staff use direct Redis accounts to search and edit session keys. Provide application-layer admin tools equipped with authorization, auditing, and revocation workflows.

If direct store access is required during an incident, use an approved, time-limited, logged, and tightly scoped break-glass account.

## 18. Handling Permission Denied Errors in Operations

When the application reports Redis or JDBC permission errors, never fix them by immediately granting **+@all**, **~***, or database owner privileges.

Investigation workflow:

1. Identify the workload and service account making the connection.
2. Identify the denied operation and target key/table/channel.
3. Verify the application is pointing at the right environment and endpoint.
4. Cross-reference the operation with the repository version and enabled features.
5. Determine the minimal missing permission.
6. Apply the ACL/grant change through a reviewed process.
7. Run integration tests using the exact account.
8. Monitor permission-denied errors after rollout.

An error may stem from accidentally using staging credentials in production, a namespace change, or an expiration listener requiring a new channel permission. Never assume broader administrative permissions are the answer.

### Distinguishing Connection Errors from Permission Errors

| Symptom | Where to Check |
|---|---|
| Connection refused | Network, port, service endpoint |
| TLS handshake failure | Certificates, truststore, hostname |
| Authentication failed | Username/password, secret rotation |
| Permission denied | ACL command/key/channel or SQL grants |
| Table not found | Migrations, schema, search path |
| Serialization error | Serializer, class versions, legacy data |
| Timeout | Latency, connection pool, backend load |

Never write passwords, full connection URIs containing secrets, or Session IDs into logs while investigating.

## 19. Production Deployment Checklist

Before releasing Spring Session Redis/JDBC, verify:

- Every application and environment has its own service account.
- Runtime credentials have no unnecessary admin or DDL privileges.
- Redis ACLs restrict key patterns to the application namespace.
- Redis channel permissions are granted only if listeners genuinely require them.
- Command permissions are verified against the actual repository version.
- Runtime never uses **+@all**, **~***, or **FLUSHALL**.
- The JDBC runtime role has DML only on the required session tables.
- Migration credentials are separated from web workloads.
- Backup and monitoring use dedicated task-specific identities.
- Database/Redis endpoints live inside private networks.
- TLS and certificate validation are enabled per infrastructure requirements.
- Secrets come from a secret manager with an active rotation plan.
- All replicas share identical permission configurations and endpoints.
- Both valid operations and out-of-scope operations are tested.
- Session administration privileges are access-controlled and audited.
- Session IDs, cookies, SecurityContexts, or credentials are never logged.

## 20. Self-Check Questions

1. Why can Redis session read permissions affect login security?
2. How does a service account differ from an end-user account?
3. What does least privilege mean for Spring Session runtime?
4. Why does a Redis namespace not create a security boundary on its own?
5. Do Redis logical databases replace ACL key patterns?
6. Why should **+@all** not be granted to runtime?
7. What should command permissions be determined from?
8. Why does a runtime JDBC user typically not need CREATE/ALTER/DROP?
9. Why separate the migration user from the runtime user?
10. What permissions might keyspace notifications require, and who should configure the server setting?
11. Why does a shared service account not automatically provide tenant isolation?
12. What must credential rotation account for when running multiple replicas?
13. How do you prove an ACL permits access only to the application's namespace?
14. How do you prove a JDBC role lacks DDL privileges?
15. Why should monitoring not read session payloads?
16. When encountering permission denied, why should you avoid immediately granting broad permissions?

### Suggested Answers

1. Sessions can contain Session IDs and SecurityContexts; reading or altering them can expose or tamper with authentication state.
2. A service account represents the application process connecting to the data store; end users are authenticated and authorized inside the application.
3. Granting only the privileges needed to create, read, update, and delete sessions within the workload's namespace or tables.
4. A namespace is only a prefix; if ACLs allow all keys, the user can still access data outside that prefix.
5. No. Logical DBs are not a strong security boundary; ACL key patterns or separate infrastructure are required.
6. Because runtime could execute administrative commands or destroy data unrelated to sessions.
7. Repository implementation, version, save/flush mode, expiration/listener features, and actual commands observed in integration tests.
8. Runtime only manipulates data; DDL has a wide blast radius and belongs to migrations.
9. So a compromised web application cannot alter or destroy the schema.
10. Subscribing to the exact keyevent expiration channel may be needed; administrators configure notifications, while runtime only subscribes to required channels.
11. The database sees one shared service account; tenant authorization must be enforced in the application or via properly designed schemas/RLS.
12. Create the new credential, roll all replicas onto it, verify new connections, and only then revoke the old credential.
13. Test reading/writing keys inside the allowed namespace and verify keys outside the namespace are denied.
14. Use the exact runtime role to verify DML succeeds while CREATE/ALTER/DROP are denied.
15. Aggregate metrics normally suffice; payloads can contain PII, Session IDs, and SecurityContexts.
16. Because the error may stem from a wrong endpoint, secret, channel, or migration; identify the specific operation first and grant the exact minimal privilege.

## Conclusion

Spring Session's Redis or JDBC store holds session state that can directly impact authentication and access control. Runtime service accounts must therefore be scoped by application, environment, key namespace or schema, and the exact set of needed operations. Redis ACLs must restrict keys, commands, and channels; JDBC grants must restrict tables and DML privileges. Namespaces and logical databases help organize data, yet do not replace data-store authorization mechanisms.

Separate runtime, migration, backup, monitoring, and break-glass identities to shrink blast radius. Manage credentials with a secret manager, enable TLS and network isolation, audit privilege changes, and test both allowed and denied operations. Above all, never grant administrative or DDL privileges to web processes merely as a quick fix for permission errors. A secure configuration must demonstrate that the application completes its full session lifecycle within its scope while remaining unable to access resources outside that scope.
