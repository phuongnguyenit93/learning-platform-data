# Protecting Passwords, Connection Strings, and Certificates

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, **Security** chapter, Liquibase needs to connect to the database to read changeset history, verify checksums, and execute DDL/DML. The Spring Boot application also needs to connect to read and write data. These connections may use different accounts, permissions, and certificates. If passwords are written directly into source code, connection strings are exposed in logs, or TLS certificates are not verified, attackers can access the database or intercept traffic in transit.

This lesson focuses on **protecting passwords, connection strings, and certificates** in Liquibase workflows. Secrets must be managed across their lifecycle: creation, provisioning, usage, rotation, revocation, and auditing. Connection strings must specify the exact server, database, schema, and encryption mode. Certificates must be verified for trust chain, hostname, expiration, and private key usage rights.

The goal of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module is to master managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Protecting connection details and certificates is essential for these workflows to operate securely across development, staging, and production.

## 1. Assets That Must Be Protected

A database connection involves more than just a password. All information that could aid access or expose infrastructure must be identified:

| Asset | Example | Risk If Exposed or Modified |
|---|---|---|
| **Database password** | Application account, migration account | Unauthorized access, data theft or tampering |
| **Username** | `app_runtime`, `liquibase_migrator` | Assists account enumeration and privilege analysis |
| **JDBC URL** | Host, port, database, schema, and TLS parameters | Exposes internal topology; URLs containing credentials leak secrets directly |
| **CA certificate** | Root/intermediate CA | If mis-trusted, clients may trust a rogue server |
| **Server certificate** | Database endpoint certificate | Server spoofing or connecting to an unintended endpoint |
| **Private key** | Private key for client certificate or TLS endpoint | Client/server impersonation or unauthorized signing |
| **Truststore/keystore password** | Password protecting PKCS12/JKS files | Unauthorized access to or use of keys/certificates |
| **Pipeline token/secret** | Secret used to fetch credentials from a vault | Hijacking migration execution or accessing environments |
| **Backups and dumps** | Backup files containing data and metadata | Exposure of data, schema structure, and potentially secrets |
| **Logs and deployment reports** | JDBC URL, command line, connection errors | Accidental logging of credentials or infrastructure details |

Not every component in a JDBC URL is a secret. Hostnames, database names, and schemas are typically configuration metadata, though they can still be sensitive in internal environments. **Passwords, tokens, and private keys must always be treated as secrets.** Never embed them in URLs, changelogs, or logs.

## 2. Secret Management Principles

A sound secret management process requires the following principles:

1. **No hardcoding**: never write passwords, tokens, private keys, or secret content directly into source code, changelogs, or committed configuration files.
2. **Least privilege**: each account holds only the permissions needed for its task and corresponding schema.
3. **Environment separation**: development, staging, and production use separate secrets; never reuse production passwords on personal machines.
4. **Role separation**: the application runtime account and the migration account have distinct permissions.
5. **Runtime injection**: fetch secrets at execution time from a secret manager, credential system, or organization-approved provisioning mechanism.
6. **Never log secrets**: mask or redact sensitive data in commands, exceptions, telemetry, and reports.
7. **Planned rotation**: rotate credentials and certificates before expiration or whenever compromise is suspected.
8. **Timely revocation**: accounts, tokens, and certificates no longer needed must be disabled.
9. **Auditability**: know which workload retrieved a secret, when it was used, and for what purpose.
10. **Test secure configuration**: verify that TLS is actually enabled and certificates are validated, rather than just seeing parameters in a file.

A secret manager can be a cloud secrets service, Vault, a container platform's secrets mechanism, or an internal solution. Choose the tool suited to your organization's infrastructure; what matters is controlling access, auditing, rotation, and how workloads receive secrets.

## 3. Do Not Store Passwords in the Repository

An insecure configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-prod.internal:5432/orders
    username: app_admin
    password: PlainTextPassword123
~~~

Once committed, the password can persist indefinitely in Git history, pull requests, clones, CI caches, and repository backups. Removing the password line in a subsequent commit **does not make the old secret safe again**.

A safer configuration separates the secret from the file:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/appdb
    username: app_runtime
  liquibase:
    url: jdbc:postgresql://db-host:5432/appdb
    user: liquibase_migrator
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

Spring Boot can receive passwords from environment variables such as **SPRING_DATASOURCE_PASSWORD** and **SPRING_LIQUIBASE_PASSWORD**, or from a configured secret manager/config provider. These values are supplied to the process at runtime, not committed into YAML.

Separating secrets from configuration files does not encrypt passwords on its own. If environment values are printed to logs, process dumps, or shared over insecure channels, secrets can still leak.

### 3.1. If a Secret Has Already Been Committed

When a password or private key is discovered in a repository:

1. Treat the secret as compromised, even in a private repository.
2. Immediately revoke or rotate the credential/certificate per incident response procedures.
3. Inspect relevant access logs, database audit logs, and CI activity.
4. Update the secret manager and active workloads.
5. Remove the secret from current source files; if Git history cleanup is required, follow repository governance procedures.
6. Notify people/teams holding clones or artifacts containing the old secret so they stop using it.
7. Document the incident and verify the old secret is no longer valid.

**Deleting a file in a new commit does not replace rotation.** The first priority is invalidating the exposed secret.

## 4. Protecting JDBC URLs and Connection Parameters

A JDBC URL specifies the driver, host, port, database, and connection parameters. PostgreSQL example:

~~~text
jdbc:postgresql://db.internal.example:5432/orders
~~~

Authentication details should be passed via separate username/password configuration. Avoid URL formats containing embedded usernames/passwords or secret query parameters. Avoid placing tokens, passwords, or paths to broadly accessible private keys inside URLs that get logged.

Important parameters may include:

- **Host and port**: intended database endpoint.
- **Database/catalog**: the database the application needs to connect to.
- **Schema**: default namespace for objects.
- **TLS mode**: whether encryption and server certificate verification are enabled.
- **Timeouts**: connection and socket timeouts.
- **Application name**: identifies the workload in audits/monitoring.
- **Connection properties**: DBMS-appropriate driver options.

### 4.1. Verifying the Exact Endpoint

A syntactically valid JDBC URL can still point to the wrong database. Verify that the hostname belongs to the intended environment; port and database name are correct; DNS is not pointing to a spoofed endpoint; the account has permissions on the right database/schema; TLS verifies the endpoint's hostname; and the application and Liquibase are not accidentally targeting two different databases.

You should log a non-sensitive environment identifier such as service name, environment name, and approved database identifier; never log passwords or full connection configurations containing secrets.

### 4.2. Never Use Dev Configurations in Production

Profiles or environment variables must clearly separate endpoints. Prevent `application-prod.yml` from accidentally inheriting a local host, development user, or weak TLS mode. In pipelines, enforce host/domain allowlists and require production secrets to be issued only to jobs running in a protected production environment.

## 5. Separating Application and Liquibase Accounts

A Spring Boot application typically only needs to read/write business data. Liquibase needs additional DDL privileges to create or alter tables, columns, constraints, indexes, and potentially manage history tables. If one full-privilege account is shared, a SQL injection flaw in the application or a leaked runtime credential could allow an attacker to modify the schema.

A minimal model:

| Account | Purpose | Typical Permissions |
|---|---|---|
| **app_runtime** | Application connections | `SELECT`/`INSERT`/`UPDATE`/`DELETE` on required objects; no DDL privileges unless needed |
| **liquibase_migrator** | Running migrations | Create/alter/drop objects in the managed schema and permissions needed for `DATABASECHANGELOG`/`LOCK` |
| **report_reader** | Read-only reporting | `SELECT` on approved views/tables |
| **backup_operator** | Backup/restore | Tool-specific backup/restore privileges, separate from the application account |

Exact privileges depend on the DBMS and schema management design. Liquibase may need permission to create history tables, update `DATABASECHANGELOG`, manage locks, and execute changesets. Grant permissions based on the actual operation list rather than assuming global superuser/DBA rights.

### 5.1. Configuring a Separate Datasource for Liquibase in Spring Boot

Spring Boot can use separate configuration for Liquibase:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/appdb
    username: app_runtime
  liquibase:
    url: jdbc:postgresql://db-host:5432/appdb
    user: liquibase_migrator
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Passwords for the application datasource and Liquibase are supplied separately via **SPRING_DATASOURCE_PASSWORD** and **SPRING_LIQUIBASE_PASSWORD**. Spring Boot provides dedicated Liquibase properties such as URL, user, password, and change-log; verify exact property names and auto-configuration behavior for your project's version.

If Java configuration creates a separate datasource, you can annotate the Liquibase datasource with **@LiquibaseDataSource** when supported by your Spring Boot version. Crucially, verify that both Liquibase and JPA connect to the expected database/schema. If Liquibase updates database A while Hibernate uses database B, migrations may succeed while the application still fails mapping validation.

### 5.2. Permissions on Schemas and History Tables

The migration account needs appropriate permissions for:

- Creating and updating `DATABASECHANGELOG`.
- Creating and updating `DATABASECHANGELOGLOCK`.
- Reading metadata/schema to evaluate preconditions or snapshots when needed.
- Executing approved changesets in the application schema.
- Performing rollbacks or DDL actions per release procedures.

Do not grant permission to drop the entire database if migrations only manage one schema. If the DBMS allows scoping grants by schema, object, or role, restrict scope there. The runtime account should not be used to run migrations merely because configuration seems simpler.

## 6. Passing Secrets to Liquibase CLI and CI/CD

Liquibase CLI needs connection details to run `validate`, `update-sql`, `update`, or `rollback`. Avoid passing passwords directly on the command line:

~~~bash
liquibase --url=jdbc:postgresql://db.internal:5432/appdb --username=liquibase_migrator --password=PlainTextSecret update
~~~

Doing so can expose secrets in shell history, process arguments, logs, or command-auditing systems. Use pipeline secret injection, protected environment variables, or a defaults file stored in a location readable only by the workload.

An example defaults file without a password:

~~~properties
url=jdbc:postgresql://db.internal:5432/appdb
username=liquibase_migrator
changeLogFile=db/changelog/db.changelog-master.yaml
~~~

The CI job injects the password from the secret store via environment variables supported by the Liquibase version. With Liquibase CLI, configuration environment variables such as **LIQUIBASE_COMMAND_URL**, **LIQUIBASE_COMMAND_USERNAME**, and **LIQUIBASE_COMMAND_PASSWORD** may be used according to version conventions. Verify against your exact documentation/runtime before standardizing variable names. Never print variable values to logs for debugging.

If a defaults file must contain a secret, it must be created temporarily in a path readable only by the job, with restricted file permissions, outside any published workspace, and deleted after the job finishes. Never commit a real secret file to the repository or bundle it in an artifact.

### 6.1. CI Secrets and Issuance Scope

A secure pipeline should:

- Issue production secrets only to protected workflows/releases.
- Restrict which branches/tags are allowed to run production jobs.
- Use approval gates and environment protection rules where supported by the platform.
- Never expose production secrets to pull requests from forks or untrusted code.
- Use workload identity/federation where supported to minimize static secrets.
- Never pass secrets into build arguments or image layers.
- Mask secret values in logs and inspect command output.
- Revoke runner tokens/credentials once the job or workload lifecycle ends.

A build artifact should contain changelogs and application code, not passwords or private keys. The same artifact can be deployed across multiple environments by injecting separate configuration and secrets.

## 7. Protecting Passwords in the OS and Runtime Environment

Even when a secret is absent from Git, it can still leak through where it is stored or how a process receives it.

Controls to enforce:

- **File permissions**: only the required user/service account may read secret files, truststores, and keystores.
- **Directory permissions**: do not leave secret directories world-readable.
- **Process environment**: environment variables can be read by processes or users with appropriate administrative privileges; do not treat them as an impenetrable vault.
- **Shell history**: never type passwords directly into commands that get saved in history.
- **Crash dumps**: may contain application memory and configuration; control access, retention, and sharing.
- **Container images**: never `COPY` secrets into images or write secrets in build layers.
- **Volume mounts**: mount secrets only into containers that need them, read-only where appropriate.
- **Backups**: protect copies of secrets, truststores, keystores, and config files containing sensitive details.
- **Debug/actuator endpoints**: never expose configuration or environment endpoints showing secret values to unauthorized users.

On Kubernetes or container platforms, use Secrets, CSI drivers, external secret integrations, or organization-approved solutions; configure RBAC and encryption at rest for the secret store. Base64 is only encoding, **not encryption**.

## 8. TLS: Transport Encryption and Server Verification

Passwords protected in configuration can still be stolen if transmitted over an unencrypted database connection or sent to a spoofed server. TLS protects data in transit and lets clients verify server identity when properly configured.

~~~text
Spring Boot / Liquibase client
          |
          | 1. Send ClientHello and negotiate TLS
          v
Database server
          |
          | 2. Send server certificate + certificate chain
          v
Client verifies:
  - Is the CA trusted?
  - Is the certificate within validity dates?
  - Does SAN/hostname match the endpoint?
  - Is the chain valid per trust policy?
          |
          v
Establish session keys and encrypt traffic
~~~

Enabling encryption while skipping certificate verification can still allow connections to a rogue server. Options that trust any server certificate without checking identity or disable hostname verification encrypt traffic without confirming the true endpoint identity.

Core rules:

- Use TLS according to DBMS and organizational policy.
- Verify the certificate chain back to a trusted CA.
- Verify hostname against an appropriate SAN.
- Check validity dates and intermediate chains.
- Never disable certificate validation as a "quick fix" for connection errors.
- Restrict TLS versions and cipher suites per platform policy.
- Monitor expiration dates and prepare rotation ahead of expiry.

## 9. Truststores, Keystores, and Private Keys

Two common concepts:

- **Truststore**: contains CAs or certificates that the client trusts to verify servers.
- **Keystore**: contains a party's certificate and private key, typically used when a client must prove its identity via mutual TLS or an application serves a TLS endpoint.

In Java, keystores/truststores can use PKCS12 or JKS formats depending on the runtime and system. PKCS12 is a widely interoperable standard format, though tool and driver compatibility should be verified.

General JVM configuration example:

~~~text
-Djavax.net.ssl.trustStore=/run/secrets/db-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
-Djavax.net.ssl.trustStorePassword=<provided-at-runtime>
~~~

This is a sample JVM argument pattern. Never place real passwords in scripts or stored command lines. If the driver supports per-connection truststore settings, prefer that mechanism and verify it is not logged.

**Private keys must be protected far more strictly than public certificates.** Server/CA certificates can usually be distributed within a trusted scope; private keys must never be committed, sent via chat, or baked into images. Read permissions on a private key belong solely to the process using it. If a key is compromised, revoke/replace the associated certificate per CA procedures.

## 10. TLS Verification Across JDBC Drivers

TLS parameter names vary by DBMS and JDBC driver. There is no single universal JDBC URL across all database engines.

### 10.1. PostgreSQL JDBC

PostgreSQL JDBC supports multiple SSL modes. In production, configure an appropriate server verification mode; **verify-full** requires validating both the certificate chain and hostname.

Illustrative example:

~~~text
jdbc:postgresql://db.example.internal:5432/appdb?sslmode=verify-full&sslrootcert=/run/secrets/root-ca.crt
~~~

The certificate path must exist in the runtime environment and the file must have appropriate read permissions. The hostname in the URL must match a SAN on the certificate. If the URL uses an IP address while the certificate only has a DNS SAN, hostname verification may fail; use a DNS endpoint issued an appropriate certificate.

Exact options and client certificate support depend on the pgJDBC version. Check the documentation for the bundled driver.

### 10.2. MySQL Connector/J

MySQL Connector/J provides the **sslMode** property with multiple modes. **VERIFY_IDENTITY** verifies both the server certificate and hostname identity; merely requiring TLS without identity verification is insufficient against server spoofing.

Conceptual configuration example:

~~~text
jdbc:mysql://db.example.internal:3306/appdb?sslMode=VERIFY_IDENTITY
~~~

Truststore/CA, client certificate, and private key configuration depends on Connector/J version and deployment setup. Confirm that the driver genuinely loads the intended CA and does not fall back to unverified behavior when a truststore is missing.

### 10.3. Microsoft SQL Server JDBC

The Microsoft JDBC Driver supports TLS properties such as **encrypt** and **trustServerCertificate**. In production environments, enable encryption and let the driver validate the certificate against the trust chain and hostname rather than enabling `trustServerCertificate` to bypass verification.

Illustrative example:

~~~text
jdbc:sqlserver://db.example.internal:1433;databaseName=appdb;encrypt=true;trustServerCertificate=false
~~~

The server certificate must be issued by a CA trusted by the client and the server name must match. Truststore settings and other driver options must align with the exact JDBC driver version.

**The examples above are driver-specific and not interchangeable.** Before releasing, run connection tests from the actual runtime image/host and verify handshake, hostname, CA, and expiration. Do not test solely with a different client tool than the driver the application actually uses.

## 11. Mutual TLS and Client Certificates

In some architectures, the database requires a client certificate in addition to a username/password. This is **mutual TLS (mTLS)**: the server presents a certificate for the client to verify, and the client also presents a certificate for the server to verify.

High-level flow:

1. Client connects to the database endpoint.
2. Server sends its certificate and chain.
3. Client verifies the server.
4. Server requests a client certificate when mTLS is configured.
5. Client presents its certificate and proves possession of the matching private key.
6. Server verifies the client certificate against its trust policy.
7. Both sides establish an encrypted TLS session.

mTLS does not replace database authorization. The certificate establishes identity at the transport layer; the DBMS still needs to map that identity or require a username/role and enforce appropriate privileges.

When using mTLS:

- Issue distinct certificates per workload or policy-aligned workload group.
- Never share a single private key across all applications.
- Restrict SAN/subject and validity lifetime per policy.
- Protect private keys in keystores or secret mounts.
- Monitor CA chains and revocation status.
- Maintain procedures for re-issuance, rotation, and revocation.
- Verify driver support for the required certificate format and handshake.

## 12. Zero-Downtime Password Rotation

Password rotation is a planned operational change, not merely updating a string in a secret store. Applications use connection pools; existing connections may continue using old credentials until closed. Liquibase migration jobs may also run at different times than the application.

A safe rotation workflow when the DBMS supports concurrent credentials:

1. Create a new credential with equivalent permissions and the exact required scope.
2. Update the secret store for a canary/test workload.
3. Open new connections and verify read/write or DDL permissions according to the role.
4. Roll out the new secret across workloads; restart or refresh connection pools as planned.
5. Confirm no new connections are still using the old credential.
6. Revoke the old credential.
7. Monitor authentication errors and audit logs after rotation.

If the DBMS allows only one password per user, you can create a replacement user/role, switch workloads to the new user, and then revoke the old user. Grants, ownership, default privileges, and connection pools must be evaluated beforehand.

### 12.1. Rotation for Liquibase Accounts

The migration account normally runs only during deployment jobs. You can issue a secret right before the job, run the migration, and then revoke the temporary token or let the secret expire per policy. For static credentials, rotate them periodically and update the pipeline before running a release.

Do not change passwords mid-execution during an active migration if doing so could disrupt the session or retries. If compromise is suspected, prioritize containment/revocation per incident response procedures; afterward inspect partially executed migrations and `DATABASECHANGELOG` history before re-running.

## 13. Certificate Rotation and Lifecycle Management

Certificates have validity periods and trust chains. Rotating a server certificate or CA requires coordinating both the database server and clients.

A CA rotation can usually be performed in two phases:

~~~text
Phase 1:
  Client truststore trusts old CA + new CA
              |
              v
  Server still uses certificate issued by old CA

Phase 2:
  Server switches to certificate issued by new CA
              |
              v
  Client verifies successfully using new CA
              |
              v
  Remove old CA from truststore once all endpoints have switched
~~~

Do not remove the old CA from the truststore before endpoints still serving the old certificate have transitioned, or connections will fail. Conversely, do not leave old CAs in the truststore indefinitely once trust is no longer required.

Certificate checklist:

- Subject Alternative Name includes the exact hostname the client uses.
- Certificate chain is complete and signed by a trusted CA.
- Not Before/Not After bounds match current time.
- System clocks are synchronized.
- Key usage/extended key usage matches server/client role.
- Private key matches the public key in the certificate.
- Driver/Java runtime supports the algorithm and format.
- Revocation procedures exist for old certificates if compromised.
- Alerts fire ahead of expiration dates.

Distinguish certificate expiration errors from trust chain or hostname mismatch errors. Never solve any of them by disabling certificate verification.

## 14. Preventing Secrets from Appearing in Logs and Telemetry

Connection details can leak through:

- Spring Boot startup logs.
- Exceptions thrown by the JDBC driver or connection pool.
- Liquibase command logs and SQL output.
- Datasource/driver debug logs.
- CI job output, shell traces, and artifacts.
- APM/tracing tags, metric labels, and support bundles.
- Actuator/configuration endpoints.
- Crash dumps or heap dumps.

Recommended practices:

1. Never log full datasource configuration objects.
2. Never log commands containing passwords or secret arguments.
3. Redact password, token, private key, and authentication fields from exceptions/reports.
4. Enable JDBC/SSL debug logging only during controlled investigations; inspect contents before sharing.
5. Restrict who can read production logs.
6. Set retention limits and secure deletion per policy.
7. Never include full JDBC URLs in metric labels if they could contain sensitive data.
8. Review logs before attaching them to issues or sending them to vendors.

Not every driver masks passwords automatically in all logs. Test on the actual runtime with a dummy credential in a test environment and verify outputs contain no sensitive values.

## 15. Changelogs Are Also a Security Surface

A changelog is database deployment source code. Never put secrets inside SQL literals containing passwords/tokens, changeset comments or descriptions, `loadData` CSVs with credentials, included SQL files, default values of sensitive columns, test fixtures with real data, or command/precondition messages printing credentials.

Example of what not to do:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "SEC-001-create-integration-user"
      author: "platform"
      changes:
        - sql:
            sql: |
              CREATE USER integration_user
              IDENTIFIED BY 'RealProductionPassword';
~~~

If database roles/users must be created via migrations, design around DBMS capabilities and a separate identity/secret management process. Never place real passwords inside immutable changelogs in Git. You can create roles and grant permissions via changesets while provisioning credentials through secret management or an appropriate IAM/database authentication system.

**Liquibase checksums do not encrypt secrets.** If a password is inside a changeset, the checksum is merely change-detection metadata; it does not protect the secret from anyone reading the repository, `DATABASECHANGELOG`, or SQL logs.

### 15.1. Do Not Confuse Seed Data with Secrets

Reference data such as country codes or business statuses can be managed via changesets/`loadData`. However, API tokens, default passwords, private keys, recovery codes, and real personal data are not seed data. Use dummy values for tests; fetch runtime secrets from a secret store.

## 16. Encrypting Data at Rest and Backups

TLS protects data in transit. It does not protect database files, snapshots, or backups copied without authorization. Evaluate encryption at rest across layers:

- Database volumes/disks.
- Backup and snapshot storage.
- Dump/export files.
- Log files containing data.
- Temporary files or caches.
- Truststores/keystores and secret bundles.
- CI artifacts containing test data.

Encryption keys should be managed separately from the encrypted data, with proper access control and rotation. When using KMS/HSM, workloads receive only permissions to use the required keys; never embed master encryption keys in source code or images.

Backups must be restore-tested. An encrypted backup missing its key or KMS permissions cannot be restored. Conversely, overly broad key permissions can let storage-level users decrypt out-of-scope data.

Liquibase manages schemas and migrations; it does not replace backup, encryption-at-rest, retention, or disaster recovery strategies.

## 17. Network Security and Restricting Database Connections

Connection security also depends on networking:

- Allow only necessary workloads to reach the database host/port.
- Use private networks or private endpoints when supported by the architecture.
- Open firewalls/security groups only from permitted subnets or identities.
- Never expose public database endpoints without an approved requirement.
- Separate migration connectivity paths from user traffic paths if appropriate.
- Limit connection counts and timeouts to mitigate retry storms.
- Monitor anomalous connection sources and authentication failures.

TLS does not replace network segmentation; network segmentation does not replace TLS. Together, both layers reduce eavesdropping, spoofing, and out-of-scope access.

## 18. Diagnosing Password, URL, and Certificate Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Authentication failed | Wrong password, stale secret, locked user, or missing role | Check secret version, user status, and DB audit |
| Connection refused/timeout | Wrong host/port, firewall, DNS, or DB not ready | Verify endpoint and network route |
| Unknown host | Incorrect DNS or unresolvable endpoint name | Check DNS inside the actual runtime/container |
| Database/schema not found | Wrong JDBC URL or default schema | Verify database, schema, and permissions |
| PKIX path building failed | Client does not trust CA chain or intermediate is missing | Inspect truststore and certificate chain |
| Hostname verification failed | JDBC hostname does not match certificate SAN | Use proper endpoint or issue certificate with matching SAN |
| Certificate expired/not yet valid | Expired cert or clock skew | Check time, rotation status, and NTP |
| Keystore password incorrect | Wrong password or wrong keystore file | Check secret version, format, and file mount |
| Client certificate rejected | Server does not trust client CA or wrong cert usage | Check client chain, identity mapping, and policy |
| Liquibase connects, app fails | Two different datasources/credentials/TLS configs | Compare redacted configs and per-role permissions |
| App runs, migration fails | Runtime account lacks DDL or migration secret expired | Use separate migration account and verify grants |
| Error occurs only in container | Truststore/certificate path not mounted or wrong file permissions | Inspect container filesystem and runtime driver |

### 18.1. Safe Investigation Sequence

1. Identify the failing workload and environment.
2. Verify host, port, database, and schema; do not print passwords.
3. Confirm secret version and rotation timestamp.
4. Verify the account is active and holds the expected permissions.
5. Verify TLS mode, CA chain, SAN, validity dates, and truststore.
6. Check read permissions on certificates/keystores in runtime.
7. Read redacted logs and DB audit records.
8. Inspect Liquibase `DATABASECHANGELOG` to check whether a migration partially ran.
9. Restore a known-good configuration or issue new secrets/certificates per procedure.
10. After reconnecting, verify schema and application health before resuming releases.

Never disable TLS or switch to trust-all to triage production errors. If comparison is needed, use a test environment with mock certificates and verified configuration.

## 19. Environment-Specific Security Practices

### Development

- Use a dedicated database or local container.
- Use test credentials that are never reused in production.
- Use separate test CAs/certificates if TLS is required.
- Never commit secrets; use git-ignored local files or secret injection.
- Keep test data synthetic; do not copy production data unless properly protected per policy.

### Staging

- Use secrets and certificates separate from production.
- Keep TLS verification equivalent to production.
- Test rotation and account permissions.
- Run Liquibase with a separate migration identity.
- Inspect logs and audits to confirm no secrets leak.

### Production

- Fetch secrets from a vault/secret manager or workload identity.
- Restrict permissions by role and schema.
- Use TLS with CA/hostname verification.
- Issue secrets only to approved workloads/releases.
- Enforce approvals, auditing, rotation, and revocation.
- Do not leave debug logging enabled long-term.
- Verify backups, encryption at rest, and log access controls.

Never reuse the same password or private key across all three environments. If staging is compromised, production secrets must never be present in staging.

## 20. Pre-Deployment Security Checklist for Liquibase

Before a release:

- Does the JDBC URL point to the exact host, port, database, and schema?
- Is the URL free of usernames/passwords/tokens or secret parameters?
- Are secrets stored outside the repository and injected at runtime?
- Are passwords absent from shell history, command arguments, logs, and artifacts?
- Are production secrets issued only to protected workflows/jobs?
- Are the application account and Liquibase account separated?
- Does the migration account hold strictly sufficient permissions in the managed schema?
- Does the runtime account lack unnecessary DDL privileges?
- Do Liquibase and Hibernate target the exact same database?
- Is TLS enabled with certificate chain verification?
- Does the hostname match the certificate's SAN?
- Do truststores/keystores have the right file, format, read permissions, and secret password?
- Are private keys absent from Git, images, and published workspaces?
- Are certificates valid with a rotation plan in place?
- Are expiration alerts and secret-access audits active?
- Does CI/CD redact secrets in output and deny production credentials to untrusted code?
- Are changelogs/SQL/seed data free of passwords, tokens, or real sensitive data?
- Are backups, dumps, logs, and truststores protected per policy?
- Do rotation/revocation procedures and post-rotation connection tests exist?
- Are TLS errors resolved by fixing trust/hostname/certificates rather than disabling verification?

## 21. Lab Exercise: Configuring Liquibase and Spring Boot with Separate Secrets

**Scenario:** An application uses PostgreSQL. Spring Boot reads/writes business data using `app_runtime`; Liquibase runs migrations using `liquibase_migrator`. The database requires TLS and the server certificate is signed by an internal CA.

### Step 1 — Create Database Roles

The DBA creates two roles/users per DBMS policy:

- **app_runtime**: required DML permissions on tables/views.
- **liquibase_migrator**: permissions to create/alter objects in the application schema and update Liquibase history tables.

Do not place real passwords in changelogs. Credentials are provided via a secret manager.

### Step 2 — Configure Connections

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/appdb?sslmode=verify-full&sslrootcert=/run/secrets/db-root-ca.crt
    username: app_runtime
  liquibase:
    url: jdbc:postgresql://db.example.internal:5432/appdb?sslmode=verify-full&sslrootcert=/run/secrets/db-root-ca.crt
    user: liquibase_migrator
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

Passwords for the application datasource and Liquibase are supplied separately via **SPRING_DATASOURCE_PASSWORD** and **SPRING_LIQUIBASE_PASSWORD**. The secret manager provides the values to the process. The CA certificate is mounted read-only at the exact path; no private key or password is placed inside the image.

### Step 3 — Verify TLS

- Use a hostname matching a SAN on the certificate.
- Verify root/intermediate CAs are trusted.
- Confirm the certificate is within its validity window.
- Connect from the exact application container/host.
- Confirm the driver does not skip hostname verification.
- Never use `sslmode=disable` or trust-all to work around errors.

### Step 4 — Run the Migration

- The pipeline retrieves the migration secret per approved permissions.
- Run Liquibase `validate` and SQL preview.
- Run `update` on a test database.
- Inspect `DATABASECHANGELOG` and the schema.
- Revoke or end the credential session per policy.

### Step 5 — Run the Application

- Provide the `app_runtime` secret to the workload.
- Initialize the connection pool.
- Let Hibernate validate mappings.
- Run read/write smoke tests.
- Inspect database audits to confirm the application user executes no unintended DDL.

### Step 6 — Test Rotation

- Create a new credential or replacement user.
- Update the secret for a test instance.
- Open new connections and verify.
- Roll out the new credential to remaining instances.
- Confirm connection pools have replaced old connections.
- Revoke the old credential and monitor for authentication errors.

### Step 7 — Test Certificate Rotation

- Add the new CA to the trust bundle before the server switches certificates.
- Issue a new server certificate with the correct SAN.
- Switch the endpoint and verify clients.
- Once all workloads verify successfully, remove the old CA as planned.
- Record the timestamp, certificate serial/fingerprint, and test results.

## 22. Responding to a Compromised Secret or Certificate

When a secret exposure is detected, prioritize invalidating its usability and containing impact:

1. Identify the secret type, environment, workload, and permission scope.
2. Revoke tokens, change passwords, or revoke certificates per procedure.
3. Issue replacement secrets/certificates through a secure channel.
4. Update workloads and verify connectivity.
5. Inspect DB audits, CI logs, repository access, and network logs.
6. Determine whether unauthorized schema/data changes occurred.
7. Inspect `DATABASECHANGELOG` and actual database state; never assume migration logs are clean just because credentials changed.
8. Delete/rotate leaked copies of the secret in secret stores, files, artifacts, or runners.
9. Clean source/history per policy and notify anyone holding clones.
10. Document the incident, root cause, and preventive measures.

If a server certificate's private key is compromised, revoke/replace the certificate and evaluate the CA chain. If a client private key is compromised, identify all endpoints/roles trusting that identity and revoke corresponding rights. If a migration password is compromised, inspect audits for anomalous DDL/DML, since this account often holds higher privileges than the application account.

**Never simply delete a secret from logs or Git and declare the incident resolved.** The old secret must be invalidated, workloads must use the new secret, and access scopes must be verified.

**Conclusion:** Protecting Liquibase and Spring Boot connections requires managing **passwords, JDBC URLs, database permissions, TLS, truststores/keystores, and private keys** together. Keep secrets out of source code, provision separate least-privilege accounts, verify certificate chains and hostnames, rotate credentials/certificates in a controlled way, redact logs, and harden CI/CD. Liquibase continues managing schemas with changesets and history; the secret manager, DBMS, CA infrastructure, and operations platform are responsible for protecting identities and transport channels. Only when all of these layers are verified together can migrations run against the right database without exposing access credentials.
