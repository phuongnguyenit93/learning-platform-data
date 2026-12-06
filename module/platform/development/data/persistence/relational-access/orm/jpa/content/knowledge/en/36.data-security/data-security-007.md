# Protecting Credentials and Data Source Configuration in JPA

A Java application using **Jakarta Persistence (JPA)** needs to connect to a relational database. To connect, the system typically uses a JDBC URL, database account, password, or another authentication mechanism. These details sit at a highly sensitive point: **anyone who obtains the credentials and has network access to the database can perform operations up to that account's privileges**, even if the application has login, authorization, and protected APIs.

Dangerous configuration example:

```properties
# DO NOT use in configuration committed to Git.
jakarta.persistence.jdbc.url=jdbc:postgresql://db.example.internal:5432/shop
jakarta.persistence.jdbc.user=shop_admin
jakarta.persistence.jdbc.password=real-password-written-here
```

This snippet not only risks leaking the password via Git. It also uses an account named `shop_admin`, increasing damage if the secret leaks. An application server can be compromised, a CI pipeline can print environment variables to logs, configuration files can be baked into an image, or connection details can be attached to exceptions.

Good design must address multiple layers:

1. **Never hard-code secrets** in Java source, `persistence.xml`, `application.properties`, container images, or repositories.
2. **Supply secrets at runtime** from a controlled source, such as a secret manager, cloud workload identity, or an appropriate secret injection system.
3. **Least privilege** for the runtime database user; separate migration/administration from runtime.
4. **Protect the connection channel** using TLS with server identity verification, plus network isolation.
5. **Limit where secrets appear**: process arguments, URLs, environment, filesystem, logs, monitoring, crash dumps, and backups.
6. **Have rotation, revocation, and incident response processes** when credentials expire or leak.
7. **Test practically** that the application holds only required privileges, fails safely on bad TLS/authentication, and leaks no secrets into logs.

This lesson belongs to **Data Persistence Relational Access ORM JPA**, chapter **Data Security**, with the direct heading **“Protecting Credentials and Data Source Configuration”**.

**Core principle:** *Connection details represent real access authority to the database, not merely a configuration string. Protecting secrets, bounding identity privileges, verifying endpoints, controlling deployment paths, and designing credential lifecycles are all part of the same security system.*

---

## 1. Distinguishing JPA, DataSource, JDBC driver, and database

JPA is the layer managing persistence entities. Normally the JPA provider does not invent its own password security system; it uses connections supplied via JDBC or a `DataSource`.

```text
REST API / background job
           |
           v
Business service
           |
           v
EntityManager / Spring Data Repository
           |
           v
JPA provider (Hibernate, EclipseLink, ...)
           |
           v
DataSource / JDBC connection pool
           |
           v
JDBC driver + authentication + TLS
           |
           v
Database endpoint / DB role / permissions
```

In practice:

- **`EntityManager`** manages the persistence context and entity lifecycle.
- **`EntityManagerFactory`** creates or coordinates `EntityManager`s.
- **`DataSource`** supplies JDBC connections.
- **Connection pool** reuses connections to avoid connection-opening overhead.
- **JDBC driver** establishes connections per driver protocol, authentication, and TLS config.
- **Database role/user** determines actual SQL privileges.

Each component has distinct responsibilities. Hiding `DB_PASSWORD` from Java source is insufficient if the connection uses a superuser or accepts untrusted server certificates.

### 1.1. Types of information to protect

| Component | Always a secret? | Why protect it |
| --- | --- | --- |
| Database password | Yes | Authenticates as the DB identity |
| Cloud DB access token | Yes | Grants connection access while valid |
| Client private key | Yes | Proves client identity for mTLS |
| JDBC URL | Not always a secret, yet sensitive | May reveal topology, username, query options, or contain password |
| Database username | Usually not a secret alone | Useful info for attackers; avoid exposing arbitrarily |
| Server CA certificate | Usually public trust material | Correctness and integrity of trust configuration matter |
| Truststore password | Depends on purpose/truststore | May protect integrity/private material per store type |
| Database hostname/port | Not a credential | Reveals network location/architecture |
| Migration user password | Yes, often more sensitive than runtime | May hold DDL and schema-wide privileges |
| Connection pool parameters | Not a password | Affects availability and resource exhaustion |
| Application encryption key | Yes | Decrypts data, does not replace DB credentials |

Even a config set without passwords containing production endpoints, schema names, and network info should be managed according to its sensitivity.

---

## 2. Threat model: where can secrets leak?

Consider the path of a password:

```text
Secret manager
      |
      v
Deployment runtime
      |
      v
Application configuration
      |
      v
DataSource / pool
      |
      v
JDBC driver
      |
      v
Database authentication
```

There are multiple leak points along the way.

### 2.1. Repositories and Git history

Wrong:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(
    "jdbc:postgresql://db.internal:5432/shop"
);
config.setUsername("shop_runtime");
config.setPassword("hard-coded-real-password");
```

The password can persist in:

- Git commits.
- Repository forks/clones.
- Pull request diffs.
- Code review comments.
- CI caches.
- Built packages/binaries.
- Screenshots or terminal recordings.
- Developer machine backups.

**Deleting a password in a new commit does not erase history exposure.** Once a real credential is committed, treat it as compromised and rotate/revoke it.

### 2.2. Images and build artifacts

Wrong:

```dockerfile
# DO NOT do this:
ENV DB_PASSWORD=real-production-secret
```

An image can be copied, pushed to registries, scanned, or cached. Build `ARG`s should also not be treated as safe secret channels because they can leak via build metadata/layers/logs depending on the workflow.

Inject secrets at **runtime** via the environment's secret management mechanism instead of baking them into images.

### 2.3. CI/CD logs and process arguments

Wrong:

```text
java -Dspring.datasource.password=real-password -jar app.jar
```

Command-line arguments can appear in process listings, diagnostics, and pipeline logs depending on OS/permissions.

A shell script running `echo $DB_PASSWORD` or `set -x` while handling secrets can also leak them directly.

### 2.4. Environment variables

Environment variables are usually more convenient than hard-coding, yet **are not a complete secret manager**:

- Privileged processes can read another process's environment.
- Crash dumps and diagnostics may include them.
- Some debug/monitoring tools collect environment data.
- Values may be printed during deployment or troubleshooting.
- Rotation may require restarting processes because environment values were read at startup.

Use environment variables **with proper controls** when the platform fits; do not treat them as automatically foolproof.

### 2.5. Exceptions, logs, metrics, and tracing

If configuration or the JDBC URL holds username/password, logging entire config objects or connection properties can expose secrets to wide audiences.

Similarly, SQL bind parameter `TRACE` logging can expose sensitive business data even if the DB password stays hidden.

---

## 3. Defining security objectives

Designs should protect all three goals:

| Objective | Example |
| --- | --- |
| Confidentiality | Never expose DB password, access token, private key |
| Integrity | Prevent tampering with endpoint, truststore, DB role, or migration settings to redirect or corrupt writes |
| Availability | Secret rotation, expired tokens, connection pools, and TLS must not cause unplanned outages |

Having an “encrypted password in a file” with the decryption key right next to it only moves the problem without solving secret ownership.

### 3.1. Ask who can access the secret

- Which developers are permitted to view production credentials?
- Which CI workflows have access to fetch secrets?
- Which service accounts may read secrets per environment?
- Who can modify secret values or JDBC URLs?
- Who can view pod environments, logs, and backups?
- Who can trigger credential rotation/revocation?
- Is there an audit trail for secret reads/changes?

The right solution depends on the threat model, not just config syntax choice.

---

# Part I — Secure DataSource configuration

## 4. Comparing insecure and secure configurations

**Never commit:**

```properties
spring.datasource.url=jdbc:postgresql://prod-db:5432/shop
spring.datasource.username=postgres
spring.datasource.password=production-password
```

**Runtime configuration pattern:**

```properties
spring.datasource.url=${DB_JDBC_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
```

This is standard Spring Boot placeholder syntax. Actual values are supplied at runtime via controlled configuration sources.

### 4.1. Placeholders do not supply secrets by themselves

The config above only tells the framework **to read values from environment/property sources**. It does not decide:

- Who may supply the value?
- Where the credential is stored?
- Is encryption at rest enabled?
- How is the secret rotated?
- Are logs redacted?
- Should the app restart when the secret changes?

The secret manager and deployment process must answer those questions.

### 4.2. Never leave real fallback passwords

Wrong:

```properties
spring.datasource.password=${DB_PASSWORD:secret123}
```

When an environment omits the variable, the app falls back to a default password that sometimes exists in test or even production DBs.

For production, **a missing credential should fail configuration or readiness explicitly**, never pick a weak default password.

### 4.3. Do not log all resolved properties

Wrong:

```java
log.info("Database config = {}", environment);
```

or:

```java
log.info(
    "Datasource password={}",
    environment.getProperty(
        "spring.datasource.password"
    )
);
```

If you need to confirm configuration, log only approved non-secret metadata such as environment label and DB type—never passwords, tokens, or private keys.

---

## 5. Spring Boot with environment-configured DataSource

Minimal config:

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 15
      minimum-idle: 3
      connection-timeout: 30000
  jpa:
    open-in-view: false
```

Connection pool numbers here are illustrative examples, **not universal recommendations for every workload**.

### 5.1. Role of each property

| Property | Meaning |
| --- | --- |
| `spring.datasource.url` | JDBC endpoint/database/driver options |
| `spring.datasource.username` | DB principal |
| `spring.datasource.password` | Injected credential |
| `maximum-pool-size` | Maximum connections in pool |
| `minimum-idle` | Target idle pool size, per Hikari version/config |
| `connection-timeout` | Wait time for acquiring a connection, in milliseconds per Hikari semantics |
| `open-in-view` | Persistence context lifecycle during web requests; not a secret-keeping control |

### 5.2. Do not confuse hidden container secrets with a secure application

Anyone able to execute code under the application's identity can use its `DataSource` to query data under the DB role even without reading the plaintext password.

Hence security is not only “nobody sees the password”; it also includes:

- Least-privilege runtime roles.
- Network policies.
- Application-level authorization.
- Database auditing.
- Host/container hardening.
- Secret access auditing.

### 5.3. Never embed passwords in JDBC URLs

Avoid configs like:

```text
jdbc:postgresql://db.internal:5432/shop?user=shop_runtime&password=...
```

URLs often appear in debug logs, metrics, or exception diagnostics. Keep passwords separate from URLs to reduce accidental leaks.

Even if a password comes from a secret manager, concatenating it into a URL that gets logged still leaks it.

### 5.4. Separate profiles by environment

Environment isolation:

```text
local -> dedicated dev database
test  -> ephemeral/isolated test database
staging -> dedicated staging DB/role
prod -> dedicated production DB/role
```

Never use production credentials on developer laptops, unit tests, or pull-request CI.

---

## 6. Plain Jakarta Persistence and `persistence.xml`

With application-managed `RESOURCE_LOCAL` JPA, you may see:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopPU"
                      transaction-type="RESOURCE_LOCAL">

        <class>com.example.shop.domain.Product</class>

        <properties>
            <property
                name="jakarta.persistence.jdbc.driver"
                value="org.postgresql.Driver"/>
            <property
                name="jakarta.persistence.jdbc.url"
                value="jdbc:postgresql://db.internal:5432/shop"/>
            <property
                name="jakarta.persistence.jdbc.user"
                value="shop_runtime"/>
        </properties>
    </persistence-unit>
</persistence>
```

The example intentionally **contains no password**. Nor is it a complete production config: the JDBC URL/identity should be managed per environment and connections need appropriate TLS.

### 6.1. Supplying runtime properties when creating the factory

One approach for application-managed JPA:

```java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.jdbc.url",
    config.jdbcUrl()
);
properties.put(
    "jakarta.persistence.jdbc.user",
    config.username()
);
properties.put(
    "jakarta.persistence.jdbc.password",
    config.secretPassword()
);

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "shopPU",
        properties
    );
```

`config` is an application-provided abstraction backed by a trusted configuration source. Required imports:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;
import java.util.HashMap;
import java.util.Map;
```

### 6.2. Benefits and limitations

This avoids committing passwords in `persistence.xml`, yet the password still resides in process memory and the properties map passed to the provider.

Therefore:

- Never call `toString()` on the `properties` map.
- Never dump the map to debug logs.
- Never log the `config` object if it holds secrets.
- Restrict heap dumps and diagnostics.
- Plan factory/pool lifecycles when credentials rotate.

### 6.3. Container-managed JPA has other options

If running inside a Jakarta EE container, usually configure the `DataSource`/JNDI through the application server instead of embedding JDBC credentials in the persistence unit.

That belongs to deployment and container resource management.

---

## 7. JTA and DataSource via JNDI

A JTA persistence unit can reference a container-managed DataSource:

```xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="shopPU"
                      transaction-type="JTA">

        <jta-data-source>
            java:app/jdbc/ShopDataSource
        </jta-data-source>

        <class>com.example.shop.domain.Product</class>
    </persistence-unit>
</persistence>
```

Here:

- `persistence.xml` references the resource name.
- The container defines connection pool, driver, URL, TLS, and identity.
- Secrets can be retrieved by the container from secret-management integrations.
- The JPA provider uses the container's DataSource.
- The transaction manager coordinates JTA transactions.

### 7.1. JNDI names are not secrets

`java:app/jdbc/ShopDataSource` is not a database password. **Never mistake hiding a JNDI name for primary credential protection.**

Secure the resource configuration at the container/deployment layer.

### 7.2. Do not duplicate passwords in two places

If the container manages DataSource credentials, do not copy the password into `persistence.xml` or Java annotations.

### 7.3. JTA DataSource vs. non-JTA DataSource

JPA can reference `jta-data-source` or `non-jta-data-source` depending on environment and transaction model. Choose the type matching your transaction management, not just to “get a connection working”.

Using the wrong transaction type causes transaction-participation, flush/commit, or resource-enlistment bugs.

---

## 8. Initializing DataSource in Java must not leak secrets

Illustrative example when controlled pool setup is needed:

```java
HikariConfig hikari = new HikariConfig();

hikari.setJdbcUrl(config.jdbcUrl());
hikari.setUsername(config.username());
hikari.setPassword(config.password());
hikari.setMaximumPoolSize(15);

HikariDataSource dataSource =
    new HikariDataSource(hikari);
```

In Spring Boot you usually do not construct `HikariDataSource` manually if auto-configuration fits. When creating it manually, manage lifecycle/`close()` and avoid creating unnecessary pools.

### 8.1. Do not use `toString()` to debug HikariConfig

Some libraries mask passwords in specific places, yet **never assume every custom serializer/log exporter masks every secret field**.

Log selectively chosen metadata:

```java
log.info(
    "DataSource initialized for environment={}",
    deploymentEnvironment
);
```

Never log `config.password()`.

### 8.2. Do not pass config objects with secrets into exception messages

Wrong:

```java
throw new IllegalStateException(
    "Could not connect using config " + config
);
```

If `config.toString()` includes the password, the exception could reach log aggregators or clients.

### 8.3. Never attach secrets to metrics labels

Metric tags are widely stored, indexed, and displayed. Never use JDBC URLs with user/password, tokens, or raw exception diagnostics as metric labels.

---

# Part II — Secret management

## 9. A secret manager orchestrates credential lifecycles

A secret manager typically provides one or more capabilities:

- Protected secret storage.
- Access control by workload identity.
- Dynamic credential or token issuance.
- Auditing who read/changed secrets.
- Versioning.
- Rotation/revocation.
- Deployment/runtime integration.
- Separation of production/staging/dev access.

Options include cloud secret services, Vault, or internal secret-management stacks depending on your organization.

### 9.1. Two ways to deliver secrets to applications

**Approach A — Inject via environment variable or mounted file:**

```text
Secret manager
    |
    v
Deployment agent / platform
    |
    v
DB_PASSWORD environment variable
or mounted secret file
    |
    v
Spring/JPA config
```

**Approach B — Application fetches secrets via controlled identity:**

```text
Application workload identity
    |
    v
Secret manager API
    |
    v
Short-lived credential/token
    |
    v
DataSource/DB authentication
```

Neither is universally best. Evaluate platform support, rotation, startup availability, auditing, and secret read permissions.

### 9.2. Watch secret lifecycles in memory

Secrets fetched into Java `String`s or JDBC driver properties usually stay on the heap and can appear in dumps. Java `String` contents cannot be reliably wiped after use.

Do not promise that “using `char[]` completely erases passwords from memory” if the driver ultimately requires `String`/copies.

### 9.3. Do not cache secrets forever

With short-lived credentials, the application must handle token expiration and the pool's ability to open new connections after expiration.

If the `DataSource` holds an old credential in static config, secret manager rotation will not automatically make the pool use the new credential.

### 9.4. Secret availability and startup

When secrets cannot be fetched:

- Fail startup/readiness safely rather than serving unconfigured.
- Never fall back to a default password.
- Log the error category/secret reference ID safely.
- Never log the secret value.
- Raise appropriate alerts and retry secret retrieval with backoff if supported by the platform.

---

## 10. Container and Kubernetes environments

Illustrative Kubernetes manifest referencing secrets:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-api
  template:
    metadata:
      labels:
        app: shop-api
    spec:
      containers:
        - name: shop-api
          image: example/shop-api:1.0.0
          env:
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: shop-db-credentials
                  key: password
```

The manifest references only the secret name/key; it holds no real values.

### 10.1. Kubernetes Secrets are not automatically an “absolute vault”

Kubernetes Secrets carry risks if RBAC, etcd encryption, admission policies, and node isolation are weak.

Values under `data` are normally base64-encoded in YAML. **Base64 is not security encryption.**

Control:

- RBAC on who can `get/list/watch` Secrets.
- Namespace isolation.
- Proper encryption at rest.
- API auditing.
- Pod/service account privileges.
- Secret mounting and file permissions.
- Node access.
- GitOps workflows never committing real secret values.

### 10.2. Environment variables do not auto-refresh inside a running process

When the backing secret changes, environment variables injected at process launch **do not refresh automatically** inside the process. Rotation may require a rollout/restart or a dedicated secret refresh integration.

Even with dynamically updated mounted files, the application and connection pool must re-read values on time; a file changing on disk does not automatically update credentials already held by the pool.

### 10.3. Avoid debugging by printing the entire environment

Running `env`, `printenv`, or environment dumps inside a production container can expose all injected secrets. Inspect only the non-sensitive properties needed.

---

## 11. Secrets in local development and tests

Development needs dedicated, low-privilege databases containing zero real customer data.

A local setup might use:

```properties
spring.datasource.url=${LOCAL_DB_JDBC_URL}
spring.datasource.username=${LOCAL_DB_USERNAME}
spring.datasource.password=${LOCAL_DB_PASSWORD}
```

Variables come from a local secret store, protected IDE run configurations, or an uncommitted local file per organizational policy.

### 11.1. `.gitignore` is only a fallback layer

`.gitignore` helps prevent accidentally adding untracked files, yet:

- Does not protect already-tracked files.
- Does not remove secrets from Git history.
- Does not stop screenshots, logs, or backup leaks.
- Does not replace secret scanning and code review.

### 11.2. `.env` files carry risks

A `.env` file is convenient locally, yet must have restricted file permissions, never be committed, never be copied into container images, and never be shared casually via chat/email.

You may commit a template file:

```text
DB_JDBC_URL=<set-in-local-environment>
DB_USERNAME=<set-in-local-environment>
DB_PASSWORD=<set-in-local-environment>
```

Placeholders are illustrative only, **not usable credentials**.

### 11.3. CI must never use production credentials

Pull-request tests can run on ephemeral databases or isolated test instances. If CI needs credentials, issue separately scoped least-privilege test secrets with access controls; untrusted contributor workflows must never read production secrets.

### 11.4. Testcontainers does not replace security policies

Ephemeral databases for integration tests reproduce schema/driver behavior cleanly, yet test credentials must never be reused in production.

---

# Part III — Least privilege and responsibility boundaries

## 12. Never use a database superuser for application runtime

A typical CRUD application never needs privileges to:

- Create/drop databases.
- Create roles/superusers.
- Change server configuration.
- Read schemas of other tenants.
- Install extensions.
- Create or drop tables during production runtime.
- Modify permissions of other roles.

If the runtime user is a superuser, a credential leak leads to far greater damage than CRUD privileges on a specific schema.

### 12.1. Separate two identities

**Migration identity:**

- Holds required DDL privileges.
- Used only during deployment/migration jobs.
- Strictly audited and controlled.
- Never used for HTTP application requests.

**Runtime identity:**

- Holds only required DML/EXECUTE privileges.
- Clearly scoped to schema/tables.
- Cannot create/drop objects unnecessarily.
- Secret managed separately.

### 12.2. PostgreSQL privilege example

Illustrative pattern (depends on schema ownership and version):

```sql
-- Run by DBA or authorized administrative role.
CREATE ROLE shop_runtime LOGIN;

GRANT CONNECT ON DATABASE shop TO shop_runtime;
GRANT USAGE ON SCHEMA app TO shop_runtime;

GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA app
TO shop_runtime;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA app
TO shop_runtime;
```

This is a starting example, not a complete least-privilege setup:

- You may want to grant on **specific tables only**, not the whole schema.
- Read-only apps should not receive `INSERT`/`UPDATE`/`DELETE`.
- Specific sequence grants may be needed.
- Default privileges for future objects need explicit setup if allowed by policy.
- Schema ownership and migration identity must be managed clearly.
- Roles with `LOGIN` must receive credentials/auth methods via secure channels (e.g., never embed passwords here).

### 12.3. Do not broaden privileges blindly upon seeing error 42501

PostgreSQL returns SQLSTATE `42501` for `insufficient_privilege`. When encountering it, check what operation the application truly needs and whether migrations were applied accurately.

Never fix it mechanically with:

```sql
GRANT ALL PRIVILEGES ON DATABASE shop TO shop_runtime;
```

### 12.4. Privileges matching actual queries

For example, an application that only runs:

```sql
SELECT ...
INSERT INTO orders ...
UPDATE orders SET status ...
```

may need narrower privileges than full CRUD across every table.

Narrower privileges reduce the blast radius if the service is compromised.

---

## 13. Database roles do not replace application authorization

If a database user can `SELECT` table `orders` for all tenants, the application must still enforce object-level/tenant access.

JPA example:

```java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.tenantId = :tenantId
    """,
    PurchaseOrder.class
)
.setParameter("tenantId", authenticatedTenantId)
.getResultList();
```

`authenticatedTenantId` must come from a verified security context, never arbitrarily from the client.

### 13.1. RLS as an additional layer

PostgreSQL Row-Level Security (RLS) can enforce tenant-level policies inside the database. When used, design:

- Session/transaction-scoped tenant identity.
- Connection pooling and session-state cleanup.
- Role capabilities and bypass permissions.
- Cross-tenant read/write tests.
- Behavior when tenant identity is unset.

RLS does not replace parameterized JPQL, does not replace authorization, and does not work automatically just because a table has `tenant_id`.

### 13.2. Pool reuse can leak session state

If the application sets tenant/session variables on a JDBC connection, returning that connection to the pool and reusing it for another request can retain unintended state unless reset properly.

Define clearly the lifecycle of session-local settings, transaction-local settings, and pool reset behavior on your real DB/provider.

---

## 14. Separating runtime accounts and schema migrations

In many Spring Boot projects, one datasource serves both the app and Flyway/Liquibase. That is convenient, yet often forces the runtime role to hold DDL privileges.

Tighter design:

```text
Deployment/migration job
  -> migration identity
  -> planned CREATE/ALTER/DROP

Running application
  -> runtime identity
  -> needed SELECT/INSERT/UPDATE/DELETE
```

### 14.1. Run migrations under control

- Use an appropriately privileged job or deployment step.
- Never embed the migration password in the application artifact.
- Follow an approval/rollback workflow.
- Track schema versions.
- Do not let multiple app instances race running schema migrations without a locking strategy.
- After migration, the runtime application never needs DDL credentials.

### 14.2. Hibernate schema generation in production

Never rely on ORM auto-DDL in place of controlled migrations, especially since it demands DDL privileges for the runtime DB user.

Spring Boot configuration example:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

`validate` catches certain mapping/schema mismatches, yet **does not fully verify privileges or all constraints**, and does not replace migration testing.

### 14.3. Runtime apps must never hold migration credentials as a fallback

If the migration role secret is accidentally given to a runtime pod, the impact of a compromised service grows dramatically.

Separate both **identities** and **secret delivery paths**.

---

# Part IV — Protecting connection channels and endpoints

## 15. JDBC TLS: encryption is insufficient without server verification

Database connections traverse networks between app hosts/pods and DB services. Never assume an internal network is automatically trusted.

TLS protects data in transit, yet configuration must specify:

- Is encryption enabled?
- Is the server certificate verified against a trusted anchor?
- Is **hostname/server identity** verified?
- Are untrusted certificates accepted just to work around connection errors?
- Are TLS versions/ciphers suitable for the environment?

### 15.1. PostgreSQL JDBC illustration

A pgJDBC URL can configure:

```text
jdbc:postgresql://db.example.internal:5432/shop?sslmode=verify-full
```

`verify-full` requires TLS and verifies both the certificate chain and hostname per pgJDBC semantics. Supply valid trust material and connect using a hostname matching the certificate.

A URL with only `sslmode=require` does not equate to full hostname verification across pgJDBC configurations.

### 15.2. MySQL Connector/J illustration

With a supporting driver/version, use a mode such as:

```text
jdbc:mysql://db.example.internal:3306/shop?sslMode=VERIFY_IDENTITY
```

Property names and semantics depend on the MySQL Connector/J version. `VERIFY_IDENTITY` enforces server identity verification, not merely transport encryption.

### 15.3. SQL Server JDBC illustration

A common connection string:

```text
jdbc:sqlserver://db.example.internal:1433;databaseName=shop;encrypt=true;trustServerCertificate=false
```

TLS/certificate store configuration must match the actual Microsoft JDBC driver version. Never make `trustServerCertificate=true` the production default just to silence certificate errors.

### 15.4. URLs are examples, not portable across DBs

No single TLS parameter pair applies to every JDBC driver. For PostgreSQL, MySQL, SQL Server, Oracle, or others, read the driver documentation and test certificate/hostname verification in your target environment.

---

## 16. CA trust, hostname verification, and certificate rotation

A connection can be encrypted yet **fail to verify the real endpoint** if the client accepts any server certificate.

### 16.1. Why does hostname verification matter?

Suppose DNS or routing changes:

```text
Application
   |
   v
db.example.internal  -> machine that is not the expected database
```

Without certificate/hostname verification, the application can connect to a spoofed endpoint unknowingly.

### 16.2. Trust material must be managed

- Update CA bundles per policy.
- Restrict write permissions on truststores.
- Plan ahead for CA/certificate expiration.
- Verify SAN/hostname matching.
- Connect using the exact hostname the server cert was issued for.
- Never disable validation during an incident.

### 16.3. Certificate rotation requires a multi-step rollout

Example plan:

1. Generate new certificate and valid chain.
2. Deploy trust material so clients trust both old and new during transition.
3. Update the server certificate as planned.
4. Establish new connections to verify handshakes.
5. Monitor handshake/authentication failures.
6. Remove old trust material once safe.

Never swap certificates and truststores simultaneously without overlap if zero-downtime is required.

### 16.4. mTLS as an extra authentication layer

Some environments support client certificate authentication. The client private key is an especially sensitive secret needing proper storage, permissions, and rotation.

mTLS does not replace SQL authorization of the database role.

---

## 17. Protect not only the password, protect the destination

The JDBC URL could be changed from:

```text
jdbc:postgresql://prod-db.internal:5432/shop
```

to another endpoint if an attacker controls deployment configuration.

Therefore:

- Restrict configuration write access.
- Keep TLS hostname verification active.
- Control DNS/routing/network policies.
- Audit deployment artifacts and config changes.
- Never let client requests choose arbitrary JDBC URLs.
- Prevent production from accidentally pointing at staging/test DBs.

### 17.1. Never take DB hosts from HTTP requests

Very dangerous:

```java
String url =
    "jdbc:postgresql://" + request.getParameter("host")
    + ":5432/shop";
```

Database connections must be determined by trusted deployment config, never user input. Depending on context, arbitrary hosts also introduce SSRF, credential exfiltration, or internal network probing risks.

### 17.2. Connection validation does not verify endpoint identity

A pool health check only proves a server answers SQL, not that it is the legitimate production database if TLS/certificate checks are disabled.

---

## 18. Network isolation and firewall policies

Even with strong passwords and proper TLS, the database should not be exposed more broadly than needed.

Common architecture:

```text
Public Internet
       |
       v
API gateway / load balancer
       |
       v
Application private network
       |
       | allowed egress to DB
       v
Database private subnet / private endpoint
```

Measures:

- Never expose DB ports publicly unless strictly required.
- Allow connections only from application subnets/service identities.
- Separate staging and production networks.
- Block lateral movement.
- Restrict admin access via VPN/bastion or audited mechanisms.
- Monitor connection attempts from unexpected sources.
- Manage DNS and route changes under strict control.

### 18.1. Network isolation does not replace authentication

A host inside the same VPC is not automatically trusted. The database must still authenticate identities and enforce privileges.

### 18.2. Authentication also does not replace network isolation

A strong password is no reason to expose a database endpoint to the public Internet when the architecture does not require it.

---

# Part V — Connection pools and authentication lifecycles

## 19. Pools hold connections across many requests

HikariCP or an equivalent pool keeps multiple authenticated JDBC connections open.

```text
API request 1  ─┐
API request 2  ─┼─> Connection pool ─> DB
API request 3  ─┘
```

When a password changes, two sets of connections behave differently:

- **Open connections** may continue working for a while per database/session policy.
- **New connections** may require the new credential.
- A pool initialized with the old password will keep trying to open new connections with that old password.

### 19.1. Rotation is not just editing an environment variable

Operational procedure:

1. Create/provision the new credential.
2. Ensure the DB accepts the new credential.
3. Update secret manager/version.
4. Roll out application/pools using the new credential.
5. Verify **new connections** succeed.
6. Revoke the old credential after a suitable transition window.

Not every DB auth method allows two concurrent passwords on the same account. When overlap is required, use **two DB users/roles with equivalent privileges** or a system-supported rotation scheme.

### 19.2. Do not assume changing the secret manager updates the pool automatically

A running process holding an old `HikariConfig.password` does not refresh automatically when the secret manager updates its version. Verify pool/framework reload support or perform controlled rollouts.

### 19.3. Active connections and revoked credentials

Changing a password or revoking a secret does not always kill active DB sessions immediately. Review DB mechanisms to terminate sessions or shorten lifetimes if incidents demand rapid revocation.

### 19.4. Connection lifetimes affect rotation

Pool settings such as `maxLifetime`, `idleTimeout`, and `minimumIdle` control when new connections open, yet **are not a complete rotation mechanism**. A pool will still open those new connections using the old credential unless updated.

### 19.5. Test acquiring new connections after rotation

Testing a query on an existing open connection does not prove the pool can open a fresh connection with the new credential. Test after old connections close/evict and new connections are established.

---

## 20. Short-lived auth and cloud workload identity

Some environments support IAM/database tokens or federated/workload identities instead of long-lived static passwords.

Potential benefits:

- No long-lived passwords stored in app config.
- Short TTLs.
- Token issuance tied to workload identity.
- Better auditing.
- Revocation via IAM policies/session controls.

Yet it brings specific requirements:

- Token expiry and refresh.
- Database/JDBC driver compatibility.
- New connections must always receive a valid token.
- Pool integration.
- Clock skew and auth service availability.
- Recovery if the token issuer is temporarily unavailable.

### 20.1. Short-lived tokens are still secrets

A leaked token remains usable while valid. Never log tokens or place them in metrics labels.

### 20.2. Open connections and expired tokens

Many systems validate tokens **when establishing a connection**, not on every SQL statement; behavior depends on DB/provider. When a token expires, an already-open connection may keep running while new connections need a fresh token.

Never assume a “15-minute token” automatically terminates all DB sessions after 15 minutes in every environment.

### 20.3. Do not embed static cloud keys when workload identity exists

If the platform supports identity bound to the deployment workload, avoid creating static cloud access keys committed or stored long-term in containers.

---

## 21. Pool sizing is also availability security

An application can accidentally exhaust the database with too many connections.

Example:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
```

With 20 app instances, theoretical limits can reach around:

```text
20 instances × 20 connections = 400 connections
```

excluding jobs/admin tools and other pools.

### 21.1. Do not blindly set huge pools

Excessive connections increase contention, memory consumption, or exceed DB `max_connections`, causing outages.

Account for:

- Max replica count.
- Total pools per replica.
- DB max connections.
- Actual concurrency.
- Query/transaction durations.
- Connection acquisition latency.
- Backpressure/retry behavior.

### 21.2. Connection leaks degrade availability

If application-managed JDBC connections are not closed properly or transactions hold connections too long, pools exhaust. With Spring/JPA framework-managed contexts, follow the transaction manager lifecycle carefully.

### 21.3. Reckless retries after authentication failures

If the password is wrong, retrying connection creation hundreds of times per second rarely helps and can trigger account lockouts or load spikes.

Distinguish **configuration/credential errors** from transient network/database outages.

---

# Part VI — Logging, monitoring, and investigation

## 22. Hibernate SQL logs differ from database credential logs

Hibernate can log SQL text and bind values during debugging:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Bind `TRACE` typically concerns **query data** such as emails, addresses, tokens, or customer info—not necessarily the DB password.

However, libraries can also log JDBC URLs, connection properties, or authentication diagnostics at debug level. Manage both leak categories.

### 22.1. Do not print Config or DataSource objects arbitrarily

```java
log.info("DataSource config {}", config);
```

can be unsafe if `toString`/serializers expose secrets.

### 22.2. Never return raw exceptions to clients

Wrong:

```java
return ResponseEntity.status(500)
    .body(exception.toString());
```

Exceptions can contain endpoint, username, SQL, and driver details. Return a safe error code:

```json
{
  "code": "DATABASE_UNAVAILABLE",
  "message": "Service is temporarily unavailable"
}
```

Technical diagnostics belong in access-controlled, redacted internal logs.

### 22.3. Never put DB passwords into structured context

MDC, tracing baggage, metric tags, and audit events are often shipped to external systems. Never attach secrets to them.

### 22.4. Secrets can leak via screenshots and support bundles

When gathering diagnostics, ensure secret redaction applies to:

- Config dumps.
- Environment snapshots.
- Support archives.
- Thread/heap dumps.
- IDE debugging snapshots.
- Kubernetes `pod describe`/logs.
- Pipeline execution reports.

---

## 23. Actuator and diagnostic endpoints

Spring Boot applications often use Actuator for health and metrics. Endpoints such as `env`/`configprops` can hold sensitive metadata or show masked values depending on version/settings.

**Never expose config/diagnostic endpoints to public Internet users** just because the framework masks some keys by default.

Ensure:

- Expose only necessary endpoints.
- Enforce authentication/authorization.
- Enforce network restrictions.
- Mask/redact secrets.
- Check behavior per Spring Boot version.
- Never attach passwords, tokens, or JDBC URLs with secrets to metrics.

### 23.1. Health checks should disclose minimal info

A public health endpoint can return simply:

```json
{"status":"UP"}
```

When the database is unavailable, internal endpoints can report orchestration status without exposing username, password, or hostname topology to every caller.

### 23.2. Readiness vs. liveness

If DB credentials expire or the DB is unreachable, readiness should fail to stop receiving traffic. Liveness should not restart pods infinitely over a temporary DB outage if doing so worsens recovery.

Policies must match deployment architecture rather than applying one generic rule to every service.

---

## 24. Classifying authentication and TLS errors

Common failures:

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Authentication failed | Wrong password/token, revoked user | Secret version, DB role |
| Connection refused | Host/port/network/service down | Network, firewall, listener |
| Unknown host | DNS/config error | Endpoint, resolver |
| Certificate verify failed | Mismatched CA/cert/hostname | Truststore, SAN, hostname |
| Connection timeout | Network block, overloaded DB | Route, firewall, DB health |
| Pool exhausted | Leaked/slow transactions, undersized pool | Pool metrics/transactions |
| Permission denied | Runtime role missing SQL privilege | Grants, role, schema |
| Migration errors | Runtime role used for migrations | Separate identities |
| Auth failures after rotation | Pool holds stale secret | Pool lifecycle/restart |
| Error during commit | Dropped network or DB failure | Transaction outcome, idempotency |

### 24.1. PostgreSQL SQLSTATE reference

Common codes:

- `28P01`: `invalid_password`.
- `28000`: `invalid_authorization_specification`.
- SQLSTATE class `08`: connection exceptions.
- `42501`: `insufficient_privilege`.
- `3D000`: `invalid_catalog_name` (e.g., database does not exist).

These codes are **PostgreSQL-specific**, not a universal contract across all JDBC drivers.

### 24.2. Authentication failures are rarely transient query errors

If a credential is revoked, retrying the same password won't help. Investigate secret rotation/config; limit retries to avoid lockouts and alert fatigue.

### 24.3. Never switch to insecure mode upon TLS verification failure

Wrong reaction:

> “Certificate doesn't match, turn off hostname verification to get the app back up.”

Fix DNS, trust chain, SAN, or certificate lifecycle instead. Weakening to `trustServerCertificate=true`/insecure `sslmode` opens a new MITM path.

---

## 25. Monitoring without leaking data

Measure:

- Pool active/idle/pending connections.
- Connection acquisition time.
- Connection timeouts.
- Authentication failures by category.
- TLS handshake failures.
- DB unavailable events.
- Secret rotation age/success status.
- Unauthorized secret access attempts.
- Migration permission failures.
- DB query latency and error rates.
- Session counts exceeding thresholds.
- Readiness failure duration.

Safer labels:

```text
service=shop-api
environment=prod
database_role=runtime
failure_type=authentication
```

Avoid:

```text
database_password=...
full_jdbc_url_with_password=...
access_token=...
```

### 25.1. Omit usernames from metric labels when unnecessary

In some organizations, even DB usernames are sensitive internal metadata. Using role categories (`runtime`, `migration`, `readonly`) often suffices for observability.

### 25.2. Metric cardinality

Never use request IDs, raw JDBC URLs, or exception messages as high-cardinality labels. That both leaks information and inflates metric storage costs.

---

# Part VII — Rotation, revocation, and incident response

## 26. Planned credential rotation

The goal is changing secrets without leaving applications stuck on old secrets or suffering unplanned downtime.

### 26.1. General sequence

1. Inventory services/jobs using the credential.
2. Check current DB role/privileges.
3. Prepare new credential (password/token/identity) per policy.
4. Ensure database accepts the new credential.
5. Update secret manager/version.
6. Roll out/reconfigure applications and pools.
7. Verify **new connections** succeed.
8. Monitor authentication failures/latency.
9. Revoke the old credential.
10. Confirm no service still relies on the old secret.
11. Update audit/change records.

Exact ordering depends on auth method: some DBs allow only one password per user, while others allow overlapping passwords/dual roles/tokens.

### 26.2. Dual-identity rotation

An option when the DB does not support two concurrent passwords on one identity:

```text
shop_runtime_a (currently active)
shop_runtime_b (new credential, equivalent required privileges)
```

Flow:

```text
Provision role B
  -> grant same least privileges as A
  -> roll out apps using B
  -> verify new connections/workload
  -> revoke/drop role A once safe
```

Verify object ownership, grants, RLS policies, default privileges, and auditing; never assume simply renaming the username suffices.

### 26.3. Rollback capability

If a rollout fails, have a controlled rollback plan. However, never restore a credential **confirmed compromised** solely for a fast rollback.

Security incidents prioritize deploying a fresh safe credential and restoring service properly.

### 26.4. Forgotten service accounts and batch jobs

One credential may be shared across:

- API services.
- Background workers.
- Schedulers.
- Migration jobs.
- Reporting jobs.
- DBA automation.
- Disaster recovery jobs.

Rotation breaks if consumers are missing from the inventory.

---

## 27. When a secret leak is suspected

Do not merely delete the secret line and close the issue.

Response procedure:

1. **Triage severity**: which secret, which environment, which privileges, who could access it.
2. **Contain exposure**: close the leak or disable distribution paths.
3. **Revoke/rotate credential** according to urgency.
4. **Inspect active sessions**, terminating them if the threat model requires.
5. **Audit DB access/queries** during the suspected window.
6. **Assess data potentially read/modified/deleted** within DB privileges.
7. **Clean up Git history/artifacts/logs** per organizational process.
8. **Update secrets** across all consumers.
9. **Notify and document the incident** per organizational/regulatory policy.
10. **Prevent recurrence** with secret scanning, least privilege, and access controls.

### 27.1. Git history propagates

Force-pushing to erase commits does not guarantee every clone, fork, artifact, or review cache lost its copy. Rotation/revocation is the essential response when a real credential leaks.

### 27.2. Never paste secrets into AI chats or support tickets

When asking for debugging help, substitute placeholders or redacted URLs:

```text
jdbc:postgresql://<host>:5432/<database>
username=<redacted>
password=<redacted>
```

Share only error types, driver/provider versions, sanitized config, and details needed to investigate.

---

## 28. Backups, restores, and disaster recovery

Credentials and secret management are also part of recovery planning:

- Database backups are protected separately.
- Backup encryption keys are managed properly.
- Restored environments never use production secrets mistakenly.
- Backup access is audited.
- Test restores under appropriate identities and network policies.
- When restoring into another environment, prevent replaying unintended jobs/emails/batch side effects.
- Never let secrets persist forever inside backups without a rotation strategy.

### 28.1. DB backups are not harmless data

Backups may hold all customer data, token tables, or hashed app credentials. Protect backups independently of the DB password.

### 28.2. Restores must not carry excessive privileges

A restore dump can include roles, grants, schema ownership, or security settings depending on export flags. Verify privileges and endpoints after restoring.

---

# Part VIII — Configuration testing and practice

## 29. Testing that no secrets are hard-coded

A pipeline can combine:

- Pre-merge secret scanning.
- Repository history scanning when risk exists.
- Configuration linting.
- Artifact/image inspection.
- Env/secret policy checks.
- Reviews of changes to `application.yml`, `persistence.xml`, and CI workflows.

### 29.1. Do not assume simple regexes suffice

Scanners produce false positives and false negatives. Maintain patterns, allowlists for test placeholders, and triage workflows for findings.

### 29.2. Tests must not print secrets

When checking Spring Environment or DataSource:

```java
assertNotNull(
    environment.getProperty(
        "spring.datasource.password"
    )
);
```

This only confirms the property is populated—**it does not prove the secret is protected**. Never include property values in assertion messages.

Better are integration tests proving connections succeed with isolated test credentials and verifying secrets never appear in captured logs.

### 29.3. Never run tests with production passwords

Even if CI has access to production secrets, never use them in tests for convenience. Provision isolated test databases.

---

## 30. Integration testing runtime role privileges

Suppose the runtime app only needs `SELECT`/`INSERT`/`UPDATE` on the app schema.

Tests can verify:

- Valid `SELECT` works.
- Valid `INSERT` works.
- Valid `UPDATE` works.
- Cannot `CREATE`/`DROP TABLE` when ungranted.
- Cannot read other sensitive schemas.
- Cannot alter DB user permissions.
- Cannot bypass tenant policies if RLS is active.
- Application runs without the migration user present at runtime.

### 30.1. Isolate test environments

Never test `DROP TABLE` against production to prove the runtime role lacks permission. Test in an isolated database built from real migrations and grants.

### 30.2. Test using the real role

If integration tests run as a superuser, they do not prove the runtime role is least-privileged. Run tests under the **exact DB role type** used by the production service.

### 30.3. Verify clean failure on missing privileges

When an app fails for lack of required privilege, it should emit sufficient internal logs to diagnose without recommending `GRANT ALL` as a fix.

---

## 31. Integration testing TLS and endpoint identity

A test suite can verify:

1. Connecting to a valid DB server with trusted CA and matching hostname → succeeds.
2. Untrusted server certificate → connection rejected.
3. Certificate hostname mismatch → connection rejected in identity-verifying mode.
4. TLS disabled on server/client against policy → connection rejected.
5. Certificate rotation with trust overlap → new connections continue succeeding.
6. After removing old trust/cert → old endpoint/cert is no longer accepted.

### 31.1. Test the exact JDBC driver

Do not assume MySQL Connector/J or SQL Server JDBC drivers configure identically to pgJDBC.

### 31.2. Do not “fix tests” by disabling validation

If a hostname-mismatch test fails because the connection still succeeded, investigate the trust policy instead of weakening `verify-full` to `require` or `trustServerCertificate=true`.

---

## 32. Testing rotation with connection pools

Rotation procedure test:

```text
A. App pool uses credential A
B. Verify query succeeds
C. Provision credential B/role B
D. Update secret source
E. Refresh/redeploy pool using B
F. Force creation of new JDBC connections
G. Verify queries succeed using B
H. Revoke A
I. Verify new connections no longer use A
J. Observe error/pool counters
```

If zero-downtime is required, send continuous requests during the rolling deployment.

### 32.1. Test active connections after revocation

The DB may let older connections continue running. If policy requires instant revocation upon compromise, add session termination or account disabling steps.

### 32.2. Test retry policies

Authentication failures from wrong passwords should not trigger infinite retries. Database unavailability can use bounded retries, backoff, and proper readiness checks.

### 32.3. Test logs after failures

Capture logs during intentionally invalid password/TLS errors and verify **zero secret values appear**, while error categories and correlation IDs still support operations.

---

## 33. Testing data-source config drift

A production incident can stem from connecting to the wrong database:

```text
app=shop-api-prod
JDBC URL=staging-db
```

Not strictly a credential leak, yet it violates isolation and corrupts data.

Mitigations include:

- Environment identity labeling.
- Database connection tags/application names.
- Migration/version checks.
- Trusted endpoint allowlists.
- Deployment policy constraints.
- TLS hostname verification.
- Startup assertions on **non-secret database identity metadata** where appropriate.

**Never** implement startup assertions by logging the full JDBC URL or password.

---

# Part IX — Common mistakes

## 34. “Putting passwords in `application.properties` is fine because the repo is private”

False. Private repositories still have clones, pipelines, reviewers, build artifacts, backups, and history exposure risks.

## 35. “Environment variables are absolute secrets”

False. Privileged processes, diagnostics, or logs can read them; host/pod security and lifecycle controls remain required.

## 36. “Kubernetes Secret base64 means encrypted”

False. Base64 is encoding, not encryption. Proper RBAC and encryption at rest are required.

## 37. “Updating the password in the secret manager automatically updates the pool”

Not guaranteed. Pools can retain stale config and open connections; test refresh/rollout.

## 38. “Revoking a DB password automatically closes all active sessions”

Not by default. Active sessions may require explicit termination depending on DB/auth method.

## 39. “Enabling TLS is enough; hostname verification isn't needed”

False. Encrypted connections to an attacker's server remain dangerous. Verify server identity.

## 40. “Inside a private VPC, TLS isn't needed”

Do not assume that. Network isolation lowers risk, yet does not replace transport authentication/encryption when policy requires it.

## 41. “The runtime app should share Flyway's user for easier deployment”

Not recommended by default. It gives runtime services DDL privileges; separate the migration identity when architecture permits.

## 42. “When seeing permission denied, `GRANT ALL` fixes it”

Wrong approach. Grant only required privileges on exact objects to the right role.

## 43. “If the password isn't logged, everything is safe”

Insufficient. Pool, endpoint, TLS, DB role, authorization, and session state all need protection.

## 44. “Hiding the database name from logs is the main security measure”

False. Endpoint metadata can be sensitive, yet identity/auth, TLS, network isolation, and least privilege are the primary barriers.

## 45. “Encrypting passwords in YAML with the key also in YAML is secure”

Solves nothing fundamental if an attacker reads both ciphertext and key. You need an independent trust boundary and key management.

## 46. “Simply deleting the secret from the latest commit suffices”

Insufficient. Real secrets committed to history likely require revocation/rotation, auditing, and artifact/cache cleanup.

## 47. “Health endpoints can return the full JDBC URL for easy debugging”

Risks exposing topology, parameters, and even credentials if embedded in the URL. Health responses should be minimal.

## 48. “Short-lived tokens don't need protection”

False. Valid tokens remain live credentials; limit distribution and never log them.

## 49. “Every SQL authentication error should retry many times”

False. Wrong passwords or disabled users will not heal with retries; detect config/rotation incidents instead.

---

# Part X — Scenario exercises with solutions

## 50. Scenarios

### Exercise 1. Password sits in `persistence.xml` committed to Git

**Solution:** Do not just move the password to env/secret manager; if it was a real credential, assess exposure and rotate/revoke it.

### Exercise 2. Spring Boot uses `${DB_PASSWORD}`

**Solution:** That merely reads from a configuration source; it does not solve privileges, rotation, or logging. Secure the secret delivery pipeline.

### Exercise 3. Fallback `${DB_PASSWORD:changeme}`

**Solution:** Remove default credentials; missing production secrets must fail configuration explicitly.

### Exercise 4. JDBC URL contains `password=...`

**Solution:** Move the password into dedicated secret binding. URLs frequently surface in logs and diagnostics.

### Exercise 5. Runtime database role is superuser

**Solution:** Create a least-privilege runtime role, audit required DML, separate the migration role, and roll out proper migrations/grants.

### Exercise 6. Flyway shares the API's account

**Solution:** Consider separating migration and runtime identities so the app holds no DDL privileges.

### Exercise 7. SQLSTATE 42501

**Solution:** Investigate the specific missing object-level privilege for the query instead of granting blanket privileges.

### Exercise 8. Environment holds secrets and a debug script runs `printenv`

**Solution:** Never dump the full environment; restrict diagnostics and scrub/redact outputs.

### Exercise 9. Secret placed in Dockerfile `ENV`

**Solution:** Gets baked into image metadata/layers. Inject at runtime through platform secret mechanisms.

### Exercise 10. Git history contained a password, later removed from HEAD

**Solution:** The credential may already be exposed; rotate/revoke it and check history/artifacts per policy.

### Exercise 11. Kubernetes Secret has base64 `data` fields

**Solution:** Base64 is not encryption; enforce RBAC, etcd encryption, and access controls.

### Exercise 12. JPA JTA persistence unit uses `<jta-data-source>`

**Solution:** Configure credentials on the container-managed DataSource, not in source/`persistence.xml`.

### Exercise 13. Application calls `emf.createEntityManager()` with `RESOURCE_LOCAL`

**Solution:** Pass JDBC properties when building the factory, never log that map, and manage EMF/EM lifecycles properly.

### Exercise 14. TLS enabled with `trustServerCertificate=true`

**Solution:** Can disable server identity checks. Fix certificates/truststore and enable verification per driver.

### Exercise 15. pgJDBC `sslmode=require` assumed equivalent to `verify-full`

**Solution:** Not equivalent by default. Use the mode verifying both certificate and hostname (e.g., `verify-full`) and test it.

### Exercise 16. Database hostname does not match certificate SAN

**Solution:** Fix DNS/certificate and trust config. Never disable hostname verification just to “get it running”.

### Exercise 17. Secret manager rotated, yet HikariCP still opens connections with old password

**Solution:** The pool holds stale config/credentials. Trigger refresh/redeployment or use a verified integration mechanism.

### Exercise 18. After changing password, app still queries over existing connections

**Solution:** Active DB sessions can remain alive. For immediate revocation, terminate active sessions explicitly.

### Exercise 19. Short-lived cloud DB token expires

**Solution:** New connections must acquire a fresh token; test the refresh path/pool behavior and expiry handling.

### Exercise 20. App runs 20 replicas, each pool max 30

**Solution:** Up to ~600 DB connections from the app alone; budget across replicas, DB limits, jobs, and pool sizing.

### Exercise 21. Authentication failures retried continuously

**Solution:** Never retry wrong passwords indefinitely. Distinguish config/revocation errors from transient network issues.

### Exercise 22. Metrics label contains full JDBC URL with password

**Solution:** Treat as secret exposure. Redact/delete/rotate per severity; never place secrets in metric tags.

### Exercise 23. Actuator `env` endpoint is public

**Solution:** Restrict exposure/authentication and verify redaction per framework version instead of relying blindly on default masking.

### Exercise 24. Staging and production share a DB user

**Solution:** Separate credentials/roles, networks, and DB resources to prevent cross-environment access and improve auditing.

### Exercise 25. Development laptop uses production password

**Solution:** Stop sharing immediately; provision separate dev/test credentials and rotate the exposed production secret.

### Exercise 26. Testing DB privileges as superuser

**Solution:** Does not prove the runtime role is least-privileged. Test using the actual runtime role.

### Exercise 27. App lacks table-creation rights on startup

**Solution:** Likely running ORM schema generation/migrations under the runtime identity. Separate the migration flow rather than granting DDL blindly.

### Exercise 28. TLS certificate nearing expiration

**Solution:** Prepare trust overlap/certificate rotation, test new connections, and monitor handshake failures.

### Exercise 29. Logs print the entire `HikariConfig` object

**Solution:** Do not assume serializers always mask passwords. Log only non-secret metadata.

### Exercise 30. Runtime app can read all tenants

**Solution:** Even a least-privilege DB role may read broadly at the row level; enforce application authorization/tenant scoping and consider RLS.

### Exercise 31. RLS tenant setting sticks on pooled connections

**Solution:** Session-state leakage across pools is critical. Use transaction-local semantics/proper resets and test sequential cross-tenant requests.

### Exercise 32. Password rotation without consumer inventory

**Solution:** Batch jobs, reporting, and admin automation can break; inventory every consumer first.

### Exercise 33. Commit response lost near DB token expiry

**Solution:** Do not assume the transaction rolled back. Reconcile via idempotency/outcome tracking, separating transaction ambiguity from auth renewal.

### Exercise 34. Secret pasted in a support ticket

**Solution:** Limit exposure, redact, rotate as needed, and fix support/debugging procedures.

### Exercise 35. External contributor PR CI job can read production secrets

**Solution:** Broken trust boundary. Restrict secret access to trusted jobs/branches/approvals; use separate test credentials.

---

## 51. Checklist for secure data-source implementation

### Credentials and configuration

1. Are DB passwords/tokens/private keys absent from Java source, `persistence.xml`, committed YAML, and container images?
2. Is the JDBC URL separated from the password and managed per environment?
3. Is there a trusted secret source with an explicit access policy?
4. Do missing production secrets fail safely instead of falling back to weak defaults?
5. Are Git history and build artifacts guarded against leaks?
6. Are local/test/prod credentials isolated?
7. Are untrusted CI workflows blocked from reading production secrets?
8. Is redaction applied across configs, exceptions, metrics, and support bundles?
9. Is access to diagnostics/heap dumps containing secrets restricted?
10. Are secret accesses and changes audited?

### Database privileges and network

11. Does the runtime role have least privilege (no superuser)?
12. Is the migration identity separated from the runtime identity?
13. Does the runtime account avoid unnecessary DDL/admin privileges?
14. Is the database endpoint in an isolated private network?
15. Are firewall/allowlist rules limited to authorized workloads?
16. Is TLS enabled per security policy?
17. Does TLS verify server CA and hostname?
18. Is there a certificate/truststore rotation plan?
19. Are insecure driver switches disabled in production?
20. Are configuration changes to JDBC URLs and DNS controlled?

### Pool and operations

21. Is pool sizing budgeted across all replicas and DB connection limits?
2. Does the pool use sensible retry/backoff when the DB is temporarily unavailable?
23. Are authentication failures handled differently from transient network failures?
24. Does rotation cause new connections to use the new credential?
25. Does revocation account for existing active sessions?
26. Do short-lived tokens have refresh and expiry handling?
27. Do readiness/liveness probes avoid unnecessary restart loops?
28. Are auth/TLS/pool failures monitored without leaking secrets?
29. Is there an incident response process for exposed secrets?
30. Are rotation and rollback deployments tested?

### Application/JPA correctness

31. Does the JPA provider use the right DataSource for each environment?
32. Does JTA/`RESOURCE_LOCAL` match the transaction model?
33. Is manual closing of container-managed `EntityManager`s avoided?
34. Do native SQL/JPQL queries bind values to prevent injection?
35. Does the application enforce tenant/ownership policies?
36. If using DB RLS, is pooled connection session state managed cleanly?
37. Do migrations and ORM mappings stay consistent?
38. Are there integration tests on the target DB/driver/TLS setup?
39. Are role privileges tested under the real runtime account?
40. Are auth/TLS failures tested not to leak secrets?

---

## 52. Recommended architecture diagram

```text
               Trusted deployment pipeline
                          |
                 Workload identity
                          |
                          v
                Secret manager / IAM
                          |
                  scoped credential
                          |
                          v
   +----------------------------------------------+
   | Application runtime                          |
   |                                              |
   |  Spring/Jakarta configuration                |
   |       |                                      |
   |       v                                      |
   |  JPA EntityManager -> DataSource pool         |
   |                            |                 |
   +----------------------------|-----------------+
                                |
                     TLS + server identity check
                                |
                                v
                     Private DB endpoint
                                |
                                v
                       Runtime DB role
                    (minimum required DML)
                                |
                                v
                    Application database

   Separate migration pipeline
         |
         v
   Migration identity -> controlled DDL
```

Guardrails distributed by responsibility:

- **Secret manager/IAM** issues and manages credentials.
- **Runtime configuration** delivers secrets to the right workload without committing to source.
- **DataSource/JDBC** sets up connections and TLS.
- **Database role** bounds SQL privileges.
- **Network isolation** restricts where connections may originate.
- **JPA/application authorization** determines which actions and records are permitted.
- **Monitoring/auditing** detects misconfigurations, leaks, auth failures, and anomalies.
- **Rotation/incident response** revokes access when credentials expire or leak.

---

## 53. Summary

Protecting credentials and data source configuration in JPA goes far beyond removing a single `password=...` line from a config file.

Key points to remember:

1. **JPA operates through DataSource/JDBC; security must cover the provider, pool, driver, network, and DB identity.**
2. **Never hard-code passwords/tokens/private keys** in source, artifacts, Git history, or container images.
3. **Environment variables are a convenient config channel, not an absolute secret vault.**
4. **Secret managers and workload identities** limit exposure, provide auditing, and support rotation.
5. **Runtime DB roles need least privilege**, separating migration/admin credentials where appropriate.
6. **TLS must verify server identity**, not just encrypt traffic while ignoring certificate/hostname checks.
7. **Private networking and firewall policies** complement authentication, never replace it.
8. **Connection pools can retain old secrets and sessions**, so rotation must test new connections, rollouts, and revocations.
9. **Expired/invalid credentials cannot be fixed with infinite retries**; distinguish authentication, network, and TLS failures.
10. **Never leak secrets via logs, metrics, diagnostics, support bundles, or health endpoints.**
11. **Never use production credentials in local dev, PR CI, or integration tests.**
12. **Secure configuration does not replace authorization**: applications must still check tenant/ownership and bind query data.
13. **Committed or leaked secrets must be treated as a security exposure**, not fixed merely by deleting the line.
14. **Test security configuration using the real runtime identity, driver, database, and TLS setup**, not only checking that YAML has placeholders.

**A secure database connection requires the right identity, right privileges, right endpoint, and right lifecycle. Only when credentials are managed separately, connections are authenticated with TLS, DB privileges are minimized, and rotation is tested does a JPA application reduce the impact of both misconfigurations and real-world intrusions.**
