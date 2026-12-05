# Managing Connection Secrets and Database Account Privileges

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between authentication and authorization when Spring Data Neo4j (SDN) connects to Neo4j.
- Design dedicated application accounts and avoid using administrative accounts at runtime.
- Grant permissions according to the principle of least privilege using roles and graph privileges.
- Configure username, password, and URI for Spring Boot without placing secrets in source code.
- Store secrets using environment variables, a secret manager, or mounted files with Spring Boot config trees.
- Enable TLS encryption for Bolt connections and choose the appropriate URI scheme.
- Rotate credentials, revoke privileges, and inspect effective permissions.
- Diagnose authentication errors, authorization errors, and secret leakage in logs.

## 1. What Layers Make Up Neo4j Connection Security?

A Spring Data Neo4j application needs to do more than just connect to the database. It must prove its identity, hold the proper permissions on the graph, and protect data in transit over the network.

Security can be divided into the following layers:

| Layer | Question to Answer | Primary Mechanism |
| --- | --- | --- |
| Network | Can the application reach the right endpoint? | Firewall, private network, allowlist, restricting the Bolt port |
| Transport | Is data encrypted in transit? | TLS for Bolt |
| Authentication | Which identity is the connection using? | Username/password, auth provider, or token |
| Authorization | What is that identity allowed to do on the database/graph? | Roles and privileges |
| Secret lifecycle | How are credentials stored, distributed, and rotated? | Secret manager, rotation, revocation |
| Observability | Can failed logins and anomalous privileges be detected? | Security logs, auditing, monitoring |

SDN uses the Neo4j Java Driver to communicate with the DBMS over Bolt. Repositories, `Neo4jClient`, and `Neo4jTemplate` all execute under the identity authenticated by the Driver. Calling through a repository does not automatically grant extra permissions, nor does it bypass Neo4j's authorization.

## 2. Distinguishing Authentication and Authorization

**Authentication** verifies who the user or application is. For example, Neo4j verifies the username and password of the `app_service` account.

**Authorization** determines which actions that account is permitted to perform. For example, the account may read `Person` nodes but cannot delete nodes or create indexes.

These two steps are independent:

- A successful login does not mean the account can read every database.
- Having database read permission does not mean the account can manage users or schemas.
- An encrypted TLS connection does not replace authentication or authorization.
- A query executed via SDN will still be rejected by Neo4j if a privilege is missing.

When diagnosing errors, distinguish between:

| Symptom | Likely Cause |
| --- | --- |
| Authentication failure / unauthorized | Incorrect username, password, auth provider, or account status |
| Database access denied | The account lacks permission to access the database |
| Read/write operation not allowed | The role lacks the corresponding graph privilege |
| Connection refused / timeout | Network, DNS, firewall, endpoint, or Neo4j server |
| Certificate validation error | Mismatched TLS URI, trust chain, or certificate hostname |
| Query rejected after successful connection | Cypher requires a privilege not yet granted to the current account |

## 3. Creating Dedicated Accounts for Each Application

You should not use the default administrative account `neo4j` as your Spring Boot application's credential. Administrative accounts typically have permissions to manage databases, users, roles, and schemas. If that credential is exposed, the blast radius is much larger than that of a runtime account.

Identities should be separated by purpose:

| Account | Purpose | Typically Required Privileges |
| --- | --- | --- |
| `app_runtime` | Running Spring Boot application | Read/write business graph as required |
| `app_reader` | Reporting or read-only API | Database access and graph read |
| `app_migrator` | Schema migration deployment | Only schema privileges needed for migration |
| DBA account | Neo4j administration | Managing users, roles, databases, and operations |
| Developer account | Development access | Privileges suited for dev environments, not shared with production |

Each production application or workload should have its own identity. Do not share the same account across APIs, batch jobs, admin tools, and developers. When you need to revoke access for one workload, having separate accounts allows targeted action without disrupting other applications.

Separating the migration account is also very helpful. The runtime application usually does not need permissions to create new indexes, constraints, labels, or relationship types. Grant those permissions to the schema deployment account and use it only during the release phase.

## 4. Roles and Privileges in Neo4j

Neo4j uses role-based access control (RBAC): privileges are assigned to roles, and roles are then assigned to users. This helps manage permissions by function rather than granting individual privileges directly to each account.

A role can represent a specific responsibility:

- `app_readonly`: reads only the required data.
- `app_runtime`: reads and writes the business graph.
- `app_schema_migrator`: performs schema changes during deployment.

Common built-in roles:

| Role | Typical Scope |
| --- | --- |
| `reader` | Reads the graph across permitted databases |
| `editor` | Reads and writes data, without extended schema management |
| `publisher` | Includes permissions to extend schema such as labels and relationship types |
| `architect` | Includes permissions to manage indexes and constraints |
| `admin` | Administers DBMS, databases, users, roles, and privileges |
| `PUBLIC` | Default role assigned to every user |

Exact permissions depend on the Neo4j version and edition. RBAC with custom roles and fine-grained graph privileges has edition limitations; check the documentation for your deployed version. Community Edition supports native authentication and basic user management, but lacks the full RBAC/privilege capabilities of Enterprise Edition or supported Aura tiers.

Do not choose `admin`, `architect`, or `publisher` for an application merely because they make queries work. Identify the actual actions the application needs and grant the exact scope.

### 4.1. The PUBLIC Role Also Affects Effective Permissions

Every user holds the `PUBLIC` role. This role has several default privileges, such as accessing the home database and executing functions/procedures according to the default configuration.

Therefore, a user's effective permissions do not come only from directly assigned roles. When auditing security, inspect privileges inherited from `PUBLIC` and other roles as well.

Do not arbitrarily revoke default `PUBLIC` privileges in production without evaluating the impact on applications, procedures, and functions in use.

## 5. Creating Users and Roles for the Application

Commands to administer users, roles, and privileges are executed against the `system` database. When connecting to the DBMS over Bolt, administrative commands are typically routed to `system`. The user running the commands must hold the appropriate administrative privileges.

The example below illustrates how to create a dedicated user. The password is passed as a parameter so the secret is not written directly in the script:

```cypher
CREATE USER app_service
SET PASSWORD $appPassword
CHANGE NOT REQUIRED;
```

The parameter `$appPassword` is supplied by the administration tool or secret deployment workflow. Do not put real values into migrations committed to Git.

In Neo4j, passwords must satisfy the password policy of the server version; current documentation requires a minimum of 8 characters. For application accounts, use a high-entropy random secret rather than a password guessable from the service name or environment.

### 5.1. Creating a Custom Role for a Read/Write Application

On editions that support RBAC and graph privileges, you can create a role dedicated to the business database:

```cypher
CREATE ROLE app_runtime IF NOT EXISTS;

GRANT ACCESS ON DATABASE appdb TO app_runtime;

GRANT MATCH {*} ON GRAPH appdb NODE *
TO app_runtime;

GRANT MATCH {*} ON GRAPH appdb RELATIONSHIP *
TO app_runtime;

GRANT WRITE ON GRAPH appdb TO app_runtime;

GRANT ROLE app_runtime TO app_service;
```

Meaning:

- `ACCESS` allows connecting to the `appdb` database.
- `MATCH` on nodes and relationships allows traversing the graph and reading properties.
- `WRITE` allows the required graph write operations.
- `GRANT ROLE` attaches the role to the application user.

This example allows reading and writing the entire graph in the `appdb` database. If the application only needs certain labels or relationship types, narrow the privileges by graph element and property instead of granting `*` across the entire graph.

If the application is read-only, omit the `WRITE` privilege and grant only the required `MATCH` permissions. Do not grant user, role, database, index, or constraint management privileges to a runtime role if the application does not perform those tasks.

### 5.2. Using the Built-in Reader When Appropriate

If the requirement is simply reading the graph and your edition provides the corresponding built-in role, you can assign `reader`:

```cypher
GRANT ROLE reader TO reporting_service;
```

The built-in `reader` role has a broad scope across the databases it is permitted to access. If reporting should only read a single database or a subset of the graph, use a custom role with appropriately restricted privileges instead of relying on broad permissions.

### 5.3. Separating Runtime and Migration Privileges

Runtime applications typically need to read/write data, while migrations may need to create indexes, constraints, or modify schemas.

You can organize roles as follows:

| Role | Privileges |
| --- | --- |
| `app_runtime` | Access + MATCH + WRITE on the business graph |
| `app_readonly` | Access + MATCH on the graph to be read |
| `app_schema_migrator` | Index, constraint, or token management privileges needed for migration |
| `admin` | Reserved solely for DBMS administration |

Do not grant `ALL DBMS PRIVILEGES` to `app_schema_migrator`. Check which privileges the migration actually needs and grant only those. The migration account should only be used by the deployment pipeline and must not share secrets with the running application.

## 6. Inspecting Granted Roles and Privileges

After creating users and roles, verify the configuration from an administrative account:

```cypher
SHOW USERS;
SHOW ROLES WITH USERS;
SHOW ROLE app_runtime PRIVILEGES;
SHOW USER app_service PRIVILEGES;
```

These commands help verify:

- The user exists and is active.
- The role has been created.
- The user has been assigned the right role.
- The role holds the right privileges on the database/graph.
- Whether the user also inherits permissions from other roles or `PUBLIC`.

You can check the identity of the current connection:

```cypher
SHOW CURRENT USER;
SHOW USER PRIVILEGES;
```

Check both granted and denied privileges. In Neo4j, `DENY` does not delete an existing `GRANT`; both rules coexist and the deny can block access. Use `REVOKE` when you want to remove a configured grant or deny.

A good verification process tests both allowed and forbidden actions. For instance, a read-only account should be able to read the required data but be rejected when attempting to write a node.

## 7. Configuring Credentials in Spring Boot

Spring Boot configures Neo4j through the `spring.neo4j.*` namespace. Commonly used connection properties:

- `spring.neo4j.uri`
- `spring.neo4j.authentication.username`
- `spring.neo4j.authentication.password`

Do not write production usernames/passwords directly into committed `application.yml` files. Instead, use placeholders pointing to external configuration sources:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI}
    authentication:
      username: ${NEO4J_USERNAME}
      password: ${NEO4J_PASSWORD}
```

At runtime, the environment provides the variables:

```text
NEO4J_URI=neo4j+s://graph.example.com
NEO4J_USERNAME=app_service
NEO4J_PASSWORD=<injected-secret>
```

Spring Boot also supports relaxed binding for environment variables by property name, for example:

```text
SPRING_NEO4J_URI=neo4j+s://graph.example.com
SPRING_NEO4J_AUTHENTICATION_USERNAME=app_service
SPRING_NEO4J_AUTHENTICATION_PASSWORD=<injected-secret>
```

The examples above only show variable names. Real secrets must be injected by the deployment platform, secret manager, or your organization's credential provisioning mechanism.

### 7.1. Using a Secret Manager or Mounted Secret Files

Environment variables are one way to externalize configuration, but in production environments a secret manager or mounted secret files with restricted access permissions may be preferred.

Spring Boot supports config trees. For example, a container receives files in `/run/secrets/`:

```text
/run/secrets/
├── spring.neo4j.authentication.username
└── spring.neo4j.authentication.password
```

Declare the import:

```yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  neo4j:
    uri: ${NEO4J_URI}
```

File names are mapped to property names. Thus, the file `spring.neo4j.authentication.password` supplies the `spring.neo4j.authentication.password` property without writing the value in YAML.

Config trees can be used for secrets mounted from Docker secrets, Kubernetes Secret volumes, or similar deployment platforms. Ensure the files are readable only by the required OS user and process.

If your organization uses AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or Vault, use the platform's appropriate integration or config import mechanism. Do not write custom secret-fetching code inside every repository method.

### 7.2. Keeping Secrets Out of Git and Artifacts

Avoid the following practices:

- Committing real passwords into `application.yml`, `application.properties`, or `.env` files.
- Packaging secrets inside Docker images or JARs.
- Passing passwords via command-line arguments if better secret injection options exist.
- Including credentials in logs, exception messages, screenshots, or tickets.
- Storing passwords in source code, test fixtures, or shared sample files.
- Copying production secrets to dev/test environments.

If a secret has been committed or accidentally logged, deleting the file in a later commit is not enough. Treat the credential as compromised, rotate it, and inspect repository history, CI logs, artifacts, caches, and any destination that received the secret.

## 8. Securing Bolt Connections with TLS

The Neo4j Java Driver supports the following URI schemes for Bolt connections:

| URI Scheme | Encryption | Certificate Verification |
| --- | --- | --- |
| `neo4j://` | No | No |
| `neo4j+s://` | TLS enabled | Accepts only certificates signed by a trusted CA |
| `neo4j+ssc://` | TLS enabled | Accepts self-signed certificates as well |
| `bolt://` | No | No |
| `bolt+s://` | TLS enabled | Verifies CA certificate |
| `bolt+ssc://` | TLS enabled | Accepts self-signed certificates as well |

In production, prefer URI schemes with full certificate verification such as `neo4j+s://` or `bolt+s://`, depending on server configuration and routing needs.

Example:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI}
    authentication:
      username: ${NEO4J_USERNAME}
      password: ${NEO4J_PASSWORD}
```

The `NEO4J_URI` value in production can be `neo4j+s://...` if the endpoint supports TLS with a valid CA certificate.

Do not treat `neo4j+ssc://` as a default production choice. This scheme still encrypts data but skips CA chain certificate verification, making it better suited for controlled testing environments with self-signed certificates. If self-signed certificates are used in internal environments, deliberately manage certificate trust and lifecycle.

`neo4j+s` supports cluster routing; `bolt+s` connects directly to a specific server. Choose the scheme based on topology and DBA guidance rather than changing the URI string just to bypass certificate errors.

### 8.1. TLS Does Not Replace Authentication

TLS protects the transport channel and helps verify the server certificate. It does not replace user/password or token authentication.

A valid connection requires all of the following simultaneously:

1. Correct endpoint and database.
2. TLS configured according to policy.
3. Verified certificate.
4. Valid credentials.
5. Appropriate user privileges.

Mutual TLS (mTLS) can use a client certificate as an additional authentication factor in some Neo4j Java Driver/DBMS configurations. It does not automatically replace standard authentication; both client and server sides must be configured in sync, and the private key must be managed as a secret.

## 9. Managing Permissions with Least Privilege

Least privilege means each user holds only the minimum permissions necessary to accomplish their work.

With SDN, start from the repository operations and Cypher queries the service actually uses:

| Application Operation | Privileges to Consider |
| --- | --- |
| `findById`, `findAll`, custom read queries | Appropriate ACCESS + MATCH/TRAVERSE/READ |
| `save`, `saveAll`, entity updates | Necessary graph write privileges |
| `deleteById`, `deleteAll` | Graph delete privileges; grant only if business logic requires |
| Custom procedure/function | EXECUTE on the exact procedure/function needed |
| Creating indexes or constraints | Index/constraint management privileges for migration |
| Creating databases, users, roles | DBMS admin privileges, not for runtime |

Key considerations:

- Restrict privileges per database instead of `GRAPH *` or `DATABASE *` whenever possible.
- Restrict by label, relationship type, and property when your edition supports fine-grained graph privileges.
- Do not grant write permissions to a read-only service.
- Do not grant schema permissions to the runtime application if schema is deployed via migrations.
- Do not grant `admin` merely to work around `Forbidden` errors.
- Review default permissions from `PUBLIC` and indirectly assigned roles.

### 9.1. Do Not Grant Overly Broad Permissions Just to Make Queries Run

A common mistake is hitting a missing-privilege error and assigning the `admin` role to the service. This masks the root cause and introduces excessive permissions.

Instead:

1. Identify the rejected Cypher query or repository operation.
2. Identify the database, label, relationship type, property, or procedure required by the operation.
3. Inspect the user's effective privileges.
4. Add the minimal required privilege to the dedicated role.
5. Re-run read/write tests and verify that out-of-scope operations remain denied.

If a query needs to read one node type while permissions only allow another, adjust the privilege for that graph element. Do not open up the entire graph unless the workload genuinely requires it.

## 10. Rotating Credentials Without Disrupting the Application

Credentials must be rotated according to security policy and immediately when compromise is suspected. For multi-instance applications, changing the password directly on the same user may prevent instances that have not yet received the new secret from creating new connections.

A low-disruption rollout approach uses two temporary service users:

1. Create a new user, e.g., `app_service_v2`.
2. Assign the same required runtime roles to the new user.
3. Generate a new password and store it in the secret manager.
4. Update the deployment configuration so the application uses the new user.
5. Perform a rolling restart or redeploy the instances.
6. Confirm that new connections succeed and no instances remain on the old credentials.
7. Revoke roles or suspend/drop the old user after the transition window closes.

Example of changing the password of an existing user:

```cypher
ALTER USER app_service
SET PASSWORD $newPassword
CHANGE NOT REQUIRED;
```

This statement illustrates the administrative operation; the `$newPassword` parameter must be passed through a secure channel. When changing the password of the same user, new connections must use the new secret. Coordinate the secret update with recreating the application's connection pool.

For zero-downtime workflows, two-step user replacement is usually easier to control because you can verify that the new credentials work before revoking the old ones.

### 10.1. Revoking Accounts or Privileges

When a service is decommissioned or a credential is compromised, you can:

- Revoke roles from the user.
- Suspend the user if your edition supports this status.
- Change the password or drop the user.
- Rotate the secret in the secret manager.
- Inspect security logs and remaining active connections.

Example of revoking a role:

```cypher
REVOKE ROLE app_runtime FROM app_service;
```

Drop a user only after confirming no legitimate workload still uses it. In a security incident, prioritize rapid isolation and privilege revocation first, then investigate the impact.

## 11. Handling Credentials in Spring Data Neo4j

Spring Boot auto-configures the Neo4j Driver from the `spring.neo4j.*` properties. SDN repositories, clients, and templates use that configured Driver.

Repository example:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {
}
```

The repository does not need to know the password or create a Driver itself. Credentials are supplied at the application configuration layer.

Avoid writing code like this:

```java
// Do not do this inside a service or repository
Driver driver = GraphDatabase.driver(
    "bolt://localhost:7687",
    AuthTokens.basic("neo4j", "password123")
);
```

This snippet hard-codes credentials, creates connections outside Spring's infrastructure, and can spawn extra Driver/pool instances without proper lifecycle management.

If a custom `Driver` bean is needed, inject credentials from externalized configuration or a secret provider and let Spring manage the lifecycle. Do not create a new Driver per request or per repository method.

## 12. Logs and Diagnostics Must Not Leak Secrets

When diagnosing connection errors, logs should provide sufficient technical detail without recording credentials.

Safe to log:

- Sanitized host/URI with sensitive information stripped.
- Database name.
- Username or service identity if permitted by policy.
- Timestamp and error type.
- Correlation ID or request ID.
- Neo4j server/driver version.
- Connectivity check results.

Never log:

- Passwords or authentication tokens.
- Private keys or secret file contents.
- Full connection strings if the URI contains credentials.
- Request payloads containing unnecessary personal data.
- Cypher parameters containing sensitive information.

If you enable Actuator `env` or `configprops` to inspect configuration, secure the endpoints and verify the masking behavior of your Spring Boot version. Do not expose configuration endpoints to the public internet or to users without operational privileges.

Neo4j provides security logs to track authentication-related events. Configure log collection, alerts for repeated failed logins, and log retention according to your organization's policy.

## 13. Pre-Production Security Checklist

A baseline checklist for an SDN service:

| Item | What to Verify |
| --- | --- |
| User | Each workload has a dedicated service account |
| Admin | The application does not use a DBA/admin account |
| Password | Random secret, not present in Git or images |
| Secret injection | Credentials are injected from environment/secret manager |
| TLS | Bolt is encrypted and certificates are verified |
| Database scope | User only accesses the required database |
| Graph scope | Role only reads/writes necessary labels, relationships, and properties |
| Schema | Migration privileges are separated from runtime |
| PUBLIC | Inherited privileges have been reviewed |
| Rotation | A credential rotation and rollout verification process exists |
| Revocation | A process exists to revoke user/role when a service stops or a secret leaks |
| Logging | Passwords, tokens, or private keys are not logged |
| Monitoring | Alerts exist for authentication failures and anomalous access |
| Testing | Tests verify both allowed actions and denied actions |

## 14. Connection and Privilege Troubleshooting Workflow

When the application cannot access Neo4j, troubleshoot in this order:

1. **Check the endpoint:** URI, DNS, Bolt port, firewall, and network route.
2. **Check TLS:** `neo4j+s`/`bolt+s` scheme, certificate chain, hostname, and certificate expiration.
3. **Check credentials:** username, secret version, auth provider, and user status.
4. **Check database:** correct database name and user holds `ACCESS`.
5. **Check graph privileges:** which MATCH, WRITE, or specific privileges does the query require?
6. **Check role inheritance:** which roles does the user hold, including `PUBLIC`?
7. **Check runtime config:** have instances received the new secret, and was the connection pool recreated?
8. **Check logs:** distinguish between authentication failure, authorization failure, and network/TLS errors.
9. **Test under the same identity:** run a minimal query using the exact application user and database.
10. **Do not grant admin as a quick fix:** identify the missing privilege and grant the exact role/privilege.

Useful administrative commands:

```cypher
SHOW CURRENT USER;
SHOW USER app_service PRIVILEGES;
SHOW ROLE app_runtime PRIVILEGES;
SHOW USERS;
SHOW ROLES WITH USERS;
```

Commands that display users/privileges may require corresponding administrative privileges. Run them with an authorized operations account without expanding the runtime application's permissions.

## 15. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Using the `neo4j` account for the application | Runtime holds overly broad admin privileges | Create a dedicated service account and role |
| Putting passwords in `application.yml` | Secrets reside in source control or artifacts | Use environment variables / secret manager / config tree |
| Sharing the same user across multiple services | Hard to trace access sources and revoke individually | Separate identities by workload |
| Assigning the `admin` role to fix permission errors | Hides missing privileges and over-provisions access | Inspect the query and grant minimal privileges |
| Using `neo4j://` over production networks | Bolt connection is unencrypted | Use a TLS URI and verify certificates |
| Using `+ssc` by default in production | Does not verify CA certificates | Use trusted CA certificates or proper trust configuration |
| Creating a user but forgetting to assign a role | Authentication succeeds but lacks permissions | Assign the role and verify privileges |
| Checking only direct roles | Overlooks inherited privileges from `PUBLIC` or other roles | Inspect the user's effective privileges |
| Runtime having index/constraint creation rights | Mixing migration privileges with operational privileges | Use a separate migration identity |
| Changing password while instances keep using old secret | Deployment or connection pool has not picked up new config | Perform a rolling restart and verify each instance |
| Deleting secret from file after it was committed | Git history and artifacts may still contain the secret | Rotate credentials and audit history |
| Logs printing full URI or auth token | Diagnostics fail to mask sensitive data | Redact logs and rotate exposed secrets |
| Exposing Actuator diagnostics publicly | External parties can view configuration | Restrict endpoints, authentication, and network access |
| Ignoring edition differences | RBAC commands unsupported on current edition | Verify features against your version/edition |

## 16. Self-Check Questions

1. How does authentication differ from authorization?
2. Why should an SDN application not use a Neo4j administrative account?
3. How do roles and privileges relate to each other?
4. How does the `PUBLIC` role affect a user's effective permissions?
5. When should you use the built-in `reader` role, and when should you create a custom role?
6. Why should runtime and migration accounts be separated?
7. How does `GRANT ACCESS ON DATABASE` differ from `MATCH` and `WRITE`?
8. Why is it necessary to inspect both node and relationship privileges?
9. From which properties does Spring Boot read the Neo4j username and password?
10. How does a config tree supply secrets from mounted files?
11. How do `neo4j+s` and `neo4j+ssc` differ in certificate verification?
12. Why does TLS not replace authentication?
13. What are the benefits of rotating credentials using two service users?
14. When should you use `REVOKE ROLE` or suspend a user?
15. How do you distinguish an authentication failure from an authorization failure?
16. Why should you not grant `admin` to resolve missing-privilege errors?

## References

- [Spring Boot – Working with NoSQL Technologies: Neo4j connection properties](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Neo4j Operations Manual – Authentication and authorization](https://neo4j.com/docs/operations-manual/current/authentication-authorization/)
- [Neo4j Operations Manual – Manage users](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-users/)
- [Neo4j Operations Manual – Manage roles](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-roles/)
- [Neo4j Operations Manual – Role-based access control and privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/)
- [Neo4j Java Driver Manual – Advanced connection information and TLS](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Operations Manual – SSL framework](https://neo4j.com/docs/operations-manual/current/security/ssl-framework/)

## Conclusion

Securing SDN starts with isolating application identities, keeping credentials out of source code, and granting only the required privileges on the exact database and graph. Runtime accounts should hold read/write permissions tailored to their workload; user, database, index, and constraint administration privileges should be separated into operational or migration accounts.

Spring Boot provides Neo4j configuration via `spring.neo4j.*`, allowing secrets to be loaded from environment variables, secret managers, or config trees. Production Bolt connections require TLS and certificate verification. When rotating credentials, update the secret, roll out instances, verify new connections, and then revoke the old account. Combining RBAC, least privilege, secret lifecycle management, and leak-free diagnostics helps keep Spring Data Neo4j applications secure in operation.
