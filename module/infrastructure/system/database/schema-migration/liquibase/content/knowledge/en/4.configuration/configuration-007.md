# Configuring Secure Connections and Referencing Secrets

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history is only safe when Liquibase connects to the right database using the appropriate identity. Connection configuration is therefore part of migration design: you must specify the target accurately, protect data in transit over the network, manage credentials as secrets, restrict account privileges, and provision secrets per deployment environment.

Liquibase needs the URL, driver, and credentials to open a JDBC connection. These values typically vary between developer workstations, test environments, staging, and production. The changelog should describe database changes; environment configuration supplies the connection target and secrets at runtime. Passwords, tokens, or private keys should never be placed in changelogs or stored directly in source control.

## 1. Secure Connection Configuration Architecture

A migration connection typically flows through the following components:

1. A CI/CD pipeline or Spring Boot process launches Liquibase.
2. Environment-specific configuration defines the JDBC URL, driver, and connection options.
3. A secret management system provisions credentials to the process based on an authorized identity.
4. Liquibase uses the JDBC driver to establish the connection and send queries or migration statements.
5. The DBMS authenticates the identity, enforces permissions, executes changes, and returns results.

```mermaid
flowchart TD
    A["CI/CD Pipeline or Spring Boot"] --> B["Environment configuration"]
    B --> C["JDBC URL, driver, TLS"]
    A --> D["Secret manager / workload identity"]
    D --> E["Credentials provisioned at runtime"]
    C --> F["Liquibase"]
    E --> F
    F --> G["JDBC driver"]
    G --> H["DBMS"]
    H --> I["Schema, data, and Liquibase history"]
```

Connection configuration can be divided into four groups:

| Group | Examples | Purpose |
|---|---|---|
| Target identification | JDBC URL, host, port, database, catalog, schema | Identifies where migrations will apply |
| Communication | JDBC driver, timeout, TLS, trust certificate | Establishes the connection and protects transport |
| Identity | username, password, token, client certificate | Authenticates the migration process |
| Permissions and scope | default schema, history schema, grants | Restricts allowed objects and operations |

Each group must be verified separately. A valid URL paired with an account lacking permissions still causes migrations to fail; a valid account paired with a URL pointing to production by mistake can cause unintended impact. A successful connection only proves the process authenticated and established a session—not that the target database or permissions match deployment intent.

## 2. Configuring JDBC URL and Driver

The JDBC URL tells the driver which DBMS type and address to connect to. The exact structure depends on the driver; there is no single URL syntax across all management systems.

PostgreSQL example:

```properties
changeLogFile: db/changelog/db.changelog-master.yaml
driver: org.postgresql.Driver
url: jdbc:postgresql://db.example.internal:5432/orders
defaultSchemaName: app
liquibaseSchemaName: liquibase
```

In this example:

- `changeLogFile` points to the root changelog.
- `driver` specifies the PostgreSQL JDBC driver compatible with your Java and DBMS versions.
- `url` specifies the target host, port, and database.
- `defaultSchemaName` sets the default schema for changes when a changeset omits an explicit schema.
- `liquibaseSchemaName` sets the schema holding Liquibase's history and lock management tables if the team chooses to separate them from the application schema.

Schema properties must align with how permissions are granted in the DBMS. If business tables live in the `app` schema and Liquibase history tables live in the `liquibase` schema, the migration account needs privileges across both scopes for the exact operations Liquibase performs. Configuring a schema name does not automatically grant access permissions.

Do not embed username and password in the URL, such as via query parameters or connection-string extensions. Some drivers permit that syntax, but URLs can end up in logs, error messages, telemetry, or command history. Keep the URL separate from credentials.

### 2.1. Choosing a Compatible Driver

The JDBC driver must be compatible with the DBMS, Java version, and deployment environment. When upgrading a driver, verify:

- The actual driver class and dependency are packaged or present on the classpath.
- The driver version supports the target DBMS version.
- TLS, authentication, data type, and metadata mechanisms used by Liquibase.
- Driver differences in DDL, transaction, and error handling.
- Security patch policy and dependency distribution source.

A driver does not make SQL written for one DBMS automatically compatible with another DBMS. Liquibase can generate SQL tailored to the detected database type, but hand-written SQL and vendor-specific features still need testing against the exact driver and DBMS.

### 2.2. Separating Configuration by Environment

Each environment requires its own target configuration, while the same version-controlled changelog can move across compatible environments.

Examples of non-secret values:

| Environment | Sample JDBC URL | Application Schema |
|---|---|---|
| Local | `jdbc:postgresql://localhost:5432/orders_dev` | `app` |
| Test | `jdbc:postgresql://db-test.internal:5432/orders` | `app` |
| Staging | `jdbc:postgresql://db-staging.internal:5432/orders` | `app` |
| Production | `jdbc:postgresql://db-prod.internal:5432/orders` | `app` |

These addresses are illustrative only. In real systems, production URLs must come from approved configuration, DNS, and appropriate private networking. Avoid editing the changelog just to swap host, password, or schema for an environment. Connection values belong to deployment configuration; changeset content belongs to database change history.

## 3. Protecting Transport with TLS

TLS protects data exchanged between the Liquibase process and the DBMS over the network. Relying solely on username/password authentication without transport encryption risks exposing credentials or query data in transit on untrusted networks.

A proper TLS configuration addresses both encryption and server identity verification:

- **Transport encryption:** data in transit is protected from direct network eavesdropping.
- **Server certificate verification:** the client verifies that the server certificate has a valid trust chain.
- **Hostname verification:** the hostname in the JDBC URL must match the identity issued in the certificate.
- **CA management:** CA certificates or truststores must be distributed, updated, and revoked under security procedures.
- **Protocol compatibility:** the driver and DBMS must support TLS versions and cipher suites permitted by system policy.

### 3.1. TLS Example with PostgreSQL

With the PostgreSQL JDBC driver, the URL can be configured for full verification mode:

```properties
url: jdbc:postgresql://db.example.internal:5432/orders?sslmode=verify-full&sslrootcert=/run/secrets/db-root-ca.crt
```

`sslmode=verify-full` requires a TLS connection and verifies both the server certificate and hostname via the PostgreSQL JDBC driver mechanism. The CA file must come from a trusted source, have restricted read permissions, and be updated when certificate infrastructure changes.

Do not downgrade to encryption-only mode without server identity verification to bypass certificate errors in production. If verification fails, inspect the hostname, certificate expiration, CA chain, system clock, and driver settings. Disabling verification can allow a client to connect to an imposter server even though traffic is encrypted.

TLS parameters are driver-specific. PostgreSQL, MySQL, Oracle, SQL Server, and other DBMSs may use different parameter names, truststore formats, or authentication flows. Refer to the documentation for the exact JDBC driver and test the configuration on the deployed version.

### 3.2. Truststores and Client Certificates

A truststore holds the CAs or certificates that Java/the driver trusts when verifying a server. A keystore typically holds the client's cryptographic identity, such as a private key and client certificate, when the system uses mutual TLS. These two stores serve different purposes:

- Truststore answers: which servers does the client trust?
- Keystore answers: which key and certificate does the client use to prove its own identity?

Not every JDBC connection requires mutual TLS. If the DBMS requires a client certificate, configure the exact key format, certificate, store password, and driver-specific parameters. Never place private keys in Git, changelogs, shared images, or logs. Public certificates and CA files also require version and provenance management to prevent unauthorized replacement.

## 4. Referencing and Provisioning Secrets

A secret is sensitive data that an unauthorized party could use to access resources or impersonate an identity. In Liquibase connections, secrets commonly include passwords, access tokens, private keys, truststore/keystore passwords, or temporary credentials.

### 4.1. Never Store Secrets in Source Control

Never write plaintext passwords inside:

- XML, YAML, JSON, or SQL changelogs.
- Committed `liquibase.properties` files.
- Committed `application.yml` or Spring Boot configuration files.
- Dockerfiles, image layers, build scripts, or example files containing real values.
- Shell commands, process arguments, CI/CD logs, error reports, or screenshots.

Example of a dangerous configuration:

```properties
# DO NOT USE: secret stored alongside source code
url: jdbc:postgresql://db.internal:5432/orders
username: migration_admin
password: RealPassword123!
```

Once a secret enters Git history, deleting the line in a new commit does not remove it from prior commits, forks, caches, or released artifacts. You must revoke or rotate exposed secrets, audit access scope, and scrub history per organizational incident procedures if needed.

### 4.2. Reading Secrets from the Runtime Environment

A common deployment pattern is having a secret management system inject values into the process at runtime. For example, CI/CD retrieves the password from a secret store and passes it via environment variables to the Liquibase CLI:

```bash
export LIQUIBASE_COMMAND_URL="jdbc:postgresql://db.example.internal:5432/orders"
export LIQUIBASE_COMMAND_USERNAME="$DB_MIGRATION_USER"
export LIQUIBASE_COMMAND_PASSWORD="$DB_MIGRATION_PASSWORD"

liquibase --changelog-file=db/changelog/db.changelog-master.yaml update
```

`LIQUIBASE_COMMAND_URL`, `LIQUIBASE_COMMAND_USERNAME`, and `LIQUIBASE_COMMAND_PASSWORD` configure Liquibase CLI command parameters via the environment. `DB_MIGRATION_USER` and `DB_MIGRATION_PASSWORD` in this example are variables supplied by the pipeline or secret manager. Those source variable names are defined by the project.

A non-secret config file can hold the changelog, driver, and stable options, while the URL and credentials are supplied at runtime. This avoids writing passwords into committed config files and avoids passing passwords directly via CLI flags such as `--password=...`.

Environment variables remain sensitive data. Processes at the same privilege level, debugging tools, or misconfigured logging can expose them. Therefore, scope secrets strictly to jobs that need them, restrict environment read permissions, never print the full environment, expire secret scope after the job finishes, and use isolated runners whenever possible. If the platform supports mounting secret files with restricted permissions, you can use that mechanism when the connection tooling supports reading from files.

### 4.3. Using a Secret Manager or Workload Identity

In enterprise environments, secrets should be centrally managed by an appropriate service such as HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or Google Secret Manager. Service names are examples only; actual selection depends on infrastructure and organizational policy.

A typical workflow:

1. The pipeline or workload authenticates to the secret manager using an authorized machine identity.
2. The secret manager verifies identity and access policies.
3. The secret manager returns credentials or issues short-lived credentials if supported by the DBMS and integration.
4. The Liquibase process uses the credentials for the duration of the migration.
5. Secrets expire, are revoked, or are discarded once the job completes.

Prefer workload identity, OIDC, or authentication mechanisms that avoid storing long-lived access keys in repositories when supported by the platform. If static passwords must be used, limit validity periods, read permissions, and usage scope, and establish a controlled rotation process. Do not assume simply writing `vault://...` or `secret://...` in a JDBC URL causes the driver to query a secret manager automatically. You need an actual integration, plugin, wrapper, or secret-injection step supported in that environment.

### 4.4. Liquibase Property References vs. Runtime Secrets

Liquibase supports property substitution in changelogs, such as `${schemaName}` or `${tablePrefix}`, to reuse a configuration value across multiple places. Properties can be declared in the changelog or supplied via configuration/arguments using Liquibase mechanisms. This is a value-substitution mechanism during changelog processing.

Distinguish two kinds of references:

- **Liquibase properties** are substituted by Liquibase when reading the changelog and suit intentional deployment parameters such as schema names, tablespace names, or non-secret values.
- **Connection secrets** are supplied to the process via the runtime environment, secret manager, secret file, or authentication integration. Secrets should not be injected into changelogs as ordinary properties.

Do not treat `${...}` placeholders as a secret manager. A placeholder only works if a value source is configured and Liquibase or the relevant framework can resolve it. Writing a reference does not create access permissions to a secret store. For sensitive values, use dedicated secret-provisioning mechanisms and ensure resolved values never appear in logs.

## 5. Separating Migration Identity from Application Identity

Liquibase typically needs privileges to create, alter, or drop database objects. A running application typically only needs privileges to read and write business data. Sharing one high-privilege account for both activities expands the blast radius if the application is compromised or credentials leak.

Consider at least two distinct identities:

| Identity | Typical Need | Recommended Privilege Boundaries |
|---|---|---|
| Migration user | Create/alter schemas, constraints, indexes, and update Liquibase history tables | Only the schemas and operations needed for migrations |
| Application user | Read/write data while serving requests | Required DML only; no DDL unless explicitly justified |

The migration account may need privileges to read metadata, create history tables, write to `DATABASECHANGELOG`, lock/unlock `DATABASECHANGELOGLOCK`, and execute DDL/DML required by changesets. Exact privileges depend on the DBMS, schemas, and actual change types. Never grant full database-wide admin privileges just to bypass permission errors.

If a Spring Boot application runs Liquibase at startup, clearly identify which credentials are used for migrations and which are used for the business DataSource. A separate Liquibase connection can be configured if supported by your Spring Boot version and application setup. When migrations run in a pipeline before application deployment, the application user may need zero DDL privileges.

Also evaluate object ownership and cross-schema access rights. A changeset creating a table under the migration user may create an object owned by that user; the application user must then be granted access. Successful table creation does not automatically mean the application has permission to use the table.

## 6. Integrating Secure Configuration with Spring Boot

Spring Boot provides the `spring.liquibase` namespace to configure Liquibase at application startup. Without a separate connection configuration, Liquibase typically uses the DataSource provided by Spring Boot. That simple setup fits when migrations and the application share the same database identity; for systems requiring privilege separation, configure dedicated Liquibase connection settings.

Example `application.yml` using placeholders so Spring resolves values from environment variables or external configuration sources:

```yaml
spring:
  datasource:
    url: ${APP_DB_URL}
    username: ${APP_DB_USER}
    password: ${APP_DB_PASSWORD}

  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    url: ${DB_MIGRATION_URL}
    user: ${DB_MIGRATION_USER}
    password: ${DB_MIGRATION_PASSWORD}
    default-schema: app
    liquibase-schema: liquibase
```

In this example, `APP_DB_*` is the identity serving the application; `DB_MIGRATION_*` is the identity used by Liquibase. Spring Boot resolves placeholders when building configuration. Real values must be supplied from a secret manager or protected runtime configuration. Never put real values in YAML files.

Key items to check:

- The Spring Boot property name is `spring.liquibase.user`, whereas DataSource configuration uses `spring.datasource.username`.
- When setting separate URL, user, and password for Liquibase, verify Liquibase actually uses the dedicated connection rather than accidentally inheriting the application DataSource.
- Set `change-log`, `default-schema`, and `liquibase-schema` appropriately for the database structure.
- Avoid letting multiple application replicas simultaneously run migrations at startup in production unless the deployment architecture requires it. Liquibase has locking, but a dedicated migration pipeline usually gives better control over ordering and permissions.
- Check deployment ordering: the schema must remain compatible with the deployed application versions, especially when multiple application versions run concurrently during rolling deployments.

For applications that do not need automatic startup migrations, disable Liquibase auto-run in Spring Boot configuration and let a dedicated pipeline run migrations. This decision must align with the release workflow to prevent both a migration pipeline and multiple application instances from trying to update the database at once.

## 7. Integrating Secrets in CI/CD

A migration pipeline is a workload with privileges to modify databases, so it must be secured as a privileged deployment component.

A pipeline can be structured in this sequence:

1. Check out source code and identify the exact commit/artifact to release.
2. Verify changelogs and configurations contain no static secrets.
3. Authenticate the workload to the secret manager using an environment-specific identity.
4. Retrieve migration credentials and configure connection details for the target database.
5. Verify URL, DBMS, schema, permissions, and lock status before running.
6. Generate or preview SQL through an approved review workflow.
7. Run `liquibase update` with the right changelog and credentials.
8. Collect redacted logs, verify changesets, and check application health.
9. Finish the job, revoke temporary credentials, or let short-lived credentials expire.

Never expose production secrets to pull requests from untrusted branches or external code. In multi-environment pipelines, each environment should have its own secret scope, workload identity, and approval gates. Staging secrets must not be reused for production simply because the changelog is the same.

Some platforms allow injecting secrets only after a job is approved or after a workflow meets specific conditions. Leverage those controls to minimize how long secrets live on runners. Never store secrets in artifacts, caches, output parameters, or log files to pass between jobs; if cross-job sharing is needed, use restricted-access references to the secret store.

## 8. Protecting Logs, Config Files, and Execution Environments

Even when secrets are kept out of Git, they can still leak during execution.

### 8.1. Logs and Error Messages

Do not enable overly verbose logging in production without evaluating the risk of leaking connection details. Avoid printing full configurations, environment variables, JDBC URLs containing credentials, or configuration objects after placeholder resolution. For diagnostics, log the environment identifier, DBMS, changeset, SQLState, and necessary error codes; mask passwords, tokens, private keys, and sensitive data.

Inspect logs across Liquibase, Spring Boot, JDBC drivers, pipeline runners, secret managers, and centralized observability systems. One layer may mask a secret in its logs while another layer prints the raw value.

### 8.2. Secret Files and Filesystem Permissions

If an environment requires a configuration file containing secrets:

- Place the file outside the repository and outside the released artifact directory.
- Grant read access only to the designated service account.
- Do not share volumes or temporary directories across untrusted jobs.
- Do not copy secret files into container images or build caches.
- Use short-lived temporary files and delete them securely after completion.
- Verify backups, snapshots, and log collectors do not inadvertently retain copies.

Adding a file to `.gitignore` only prevents some accidental commits; it does not encrypt the file or control host-level access permissions. Secret-bearing files must still be protected at the OS and operational process levels.

### 8.3. Networking and Deployment Zones

The DBMS should accept connections only from authorized workloads via private networks, firewalls, or equivalent access controls. Restrict runner outbound traffic and database inbound traffic to approved sources. Never expose a database to the public Internet merely for pipeline convenience.

When using DNS, proxies, VPNs, or private endpoints, ensure the hostname verified by the driver for TLS matches the certificate. Changing network routes or endpoints can break a previously working connection; never work around it by disabling TLS verification.

## 9. Rotating and Revoking Secrets

Passwords and tokens can leak, expire, or require periodic policy rotation. Rotation procedures should allow switching credentials without interrupting ongoing migrations.

A safe workflow typically includes:

1. Create a new credential with the exact required privilege scope.
2. Update the secret manager or runtime configuration to provision the new credential.
3. Test a connection and verify target database, schema, TLS, and permissions.
4. Switch the pipeline or workload to the new credential.
5. Monitor live runs and confirm no workload still relies on the old credential.
6. Revoke the old credential and inspect access logs for anomalous usage.

If the DBMS does not allow two active passwords for a single user, you may need to create a second migration user, switch the pipeline, and then drop/revoke the old user. The exact sequence depends on the DBMS and authentication mechanism. Never rotate credentials by editing changelogs or committing new passwords.

For a secret-exposure incident, revoke credentials immediately based on blast radius, identify which databases and environments could have been accessed, inspect login/change history, and assess whether data or schema recovery is needed. Deleting a secret from a current file does not invalidate the old credential.

## 10. Pre-Migration Configuration Checks

Before running migrations in an environment, use the following checklist:

| Item | Verification Question |
|---|---|
| Connection target | Does the JDBC URL point to the intended host, port, database, and schema? |
| Driver | Is the driver right for the DBMS and compatible with Java and server versions? |
| TLS | Is the connection encrypted with certificate/hostname verification per policy? |
| Secret | Are credentials provisioned from a trusted source at runtime and absent from source/artifacts/logs? |
| Identity | Is the migration user properly scoped without unnecessary shared admin privileges? |
| History | Can Liquibase read/write `DATABASECHANGELOG` and use `DATABASECHANGELOGLOCK`? |
| Schema | Do default schema and Liquibase schema match ownership and access grants? |
| Pipeline | Do only approved jobs receive production secrets? |
| Recoverability | Are backups, rollback plans, and clear ownership ready if migration fails? |

You can run inspection commands like `liquibase status` or preview SQL with `liquibase updateSQL` before running `update`, depending on team permissions and workflow. These commands still require a connection and may query metadata, so they are not always strictly zero-impact. Confirm the exact command, changelog, environment, and permissions before executing.

Never print passwords to verify that a secret was loaded. Instead, check whether the variable or reference is populated, validate connectivity with an approved tool, and log only non-sensitive results. Never insert secrets into debug statements just to "check if it's right."

## 11. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Connection refused or timeout | Wrong host/port, firewall, DNS, or DBMS not ready | Check URL, network route, endpoint, and server status |
| Authentication failed | Wrong/expired secret, locked user, or mismatched auth mechanism | Check secret source, expiration, user, and auth policy; never log passwords |
| SSL handshake or certificate error | Untrusted CA, expired certificate, hostname mismatch, or incompatible driver | Check trust chain, hostname, system clock, and TLS config for the right driver |
| Permission denied running changeset | Migration user lacks privileges on schema or object | Grant least-privilege permissions and retest with the exact user |
| Cannot create/write Liquibase history tables | Wrong Liquibase schema or missing grants | Check `liquibaseSchemaName`, owner, and grants for history/lock tables |
| Works locally but fails in CI | Differences in secret scope, network, driver, or environment variables | Compare non-secret configs, workload identity, network, and dependencies |
| App runs fine but Liquibase fails | DataSource and Liquibase connection use different user/URL | Check `spring.datasource.*` and `spring.liquibase.*` |
| Secret exposed in logs or artifacts | Printing environment, overly verbose debug logging, or saving config files | Revoke/rotate secret, restrict logging, inspect artifacts and access controls |

When troubleshooting, categorize failures by connectivity, TLS, authentication, DBMS privileges, schema config, or the changeset itself. Never fix certificate verification errors by disabling TLS verification; never fix permission errors by granting database-wide admin rights; never fix expired secrets by writing a new password into source code.

## 12. Operational Principles

- Keep changelogs in version control, but keep secrets in a secret manager or protected runtime config source.
- Separate URL, identity, permissions, and TLS configuration so each can be verified independently.
- Use TLS with certificate and hostname verification according to environment policy.
- Use a dedicated migration user, least privilege, and clearly governed history schemas.
- Prefer workload identity and short-lived credentials when supported by the DBMS and platform.
- Never pass secrets via command-line arguments, logs, artifacts, or caches.
- Provision production secrets conditionally with strict time and job scope limits.
- Rotate, revoke, and audit credential usage systematically.
- Test configuration on the same DBMS type, driver, and deployment mode as the target environment.
- Verify the target database before every update, especially in pipelines holding production privileges.

Secure connection configuration is part of migration reliability. Liquibase coordinates changelogs and changesets; the JDBC driver handles communication; the DBMS authenticates identity and enforces privileges. When URLs, TLS, secrets, identities, and permissions are managed independently, teams can deploy the same migration history across multiple environments while controlling where changes apply, who is authorized to change them, and which secrets are used in every run.
