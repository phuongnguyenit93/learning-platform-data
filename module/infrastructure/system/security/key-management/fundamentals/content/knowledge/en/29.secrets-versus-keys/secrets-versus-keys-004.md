# Database Passwords

A database password is an authentication secret used alongside an account name or service identity to prove authorization to connect to a database management system (DBMS). Applications typically retrieve this credential from a controlled secret source and use it when creating JDBC connections or configuring a connection pool.

Within the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, a database password is a classic example of a secret that must be generated, distributed, stored, used, rotated, and revoked. It may be encrypted at rest in a secret manager, but the password itself is an authentication credential, not an encryption key. Distinguishing the two properly helps design appropriate access controls, lifecycles, and protection mechanisms.

## 1. What Is a Database Password?

A database password is part of a database account's authentication credentials. When an application opens a connection, the DBMS verifies the identity and authenticates the credential according to the configured DBMS mechanism or authentication plugin.

For example, an orders service may connect to a database using the `orders_app` account. The application needs:

- The address and name of the database to connect to.
- The account name or service identity.
- The password or an equivalent authentication mechanism.
- Network access permissions and appropriate TLS configuration.
- Required SQL privileges on schemas, tables, views, or stored procedures.

The password only proves that the presented credential matches the account. It does not automatically grant access to every table; actual permissions depend on roles, grants, policies, and DBMS configuration.

## 2. Distinguishing Database Passwords, Secrets, and Encryption Keys

These concepts are related but not identical:

| Component | Role | Examples |
|---|---|---|
| Database password | Credential for authenticating a DB account | Password for `orders_app` |
| Secret | General term for sensitive data requiring access control | Database password, API token, private key |
| Encryption key | Cryptographic material used to encrypt/decrypt or perform cryptographic operations | AES data key, KEK, signing private key |
| Password verifier | Value stored by the DBMS to verify a password per its authentication mechanism | Salted/algorithm-specific DBMS verifier |
| TLS certificate | Certificate binding a public key to a server identity | TLS certificate of the database endpoint |

Database passwords are typically kept confidential and may be stored in a secret manager. The secret manager may use an encryption key protected by a KMS/HSM to encrypt secrets at rest. In that architecture, the password remains authentication data; the encryption key protects the secret data at the storage layer.

Never use a database password as an AES key merely because it is a secret string. Human-chosen passwords typically have low entropy and lack the length and format required for cryptographic keys. If an encryption key must be derived from a passphrase, a dedicated KDF must be used under a specific design.

## 3. How Database Passwords Are Used in the Connection Flow

Common connection flow:

~~~mermaid
sequenceDiagram
    participant App as Application
    participant SM as Secret manager
    participant DB as Database
    App->>SM: Authenticate workload identity and request secret
    SM-->>App: Database credential
    App->>DB: Open connection over TLS
    DB->>DB: Authenticate credential and check privileges
    DB-->>App: Accept or reject connection
    App->>DB: Execute statements within granted scope
~~~

The secret manager should verify the workload identity before returning the secret. The application should receive only the database credentials it needs. The DB connection must verify the server certificate and hostname via TLS to avoid sending credentials to a spoofed endpoint.

If the platform supports authentication via workload identity, IAM, or short-lived tokens, consider that mechanism to reduce static password management. Whether using passwords or tokens, credentials still require authorization controls, monitoring, expiration, and revocation.

## 4. Generating High-Entropy Database Passwords

For service accounts, passwords should be randomly generated using a cryptographically secure random number generator, rather than chosen from application names, environments, dates, or predictable patterns. Service passwords generally do not need human memorization, so they can be long and unique.

Best practices:

- Generate passwords using the cryptographic randomness source of a secret manager or trusted platform.
- Create separate credentials for each application, environment, and purpose.
- Do not reuse passwords across development, staging, and production.
- Use a length and character set supported by the DBMS, driver, and deployment pipeline.
- Confirm that the DBMS does not truncate or normalize passwords in incompatible ways.
- Store the password immediately in the secret manager upon creation; distribute only to authorized workloads.

Never put passwords in account names, hostnames, logged JDBC URLs, or potentially public configuration details. Never use a single shared default password across installations.

## 5. Storing and Distributing Passwords via a Secret Manager

Database passwords should be managed centrally or via a platform-appropriate secrets mechanism. A secret manager typically provides:

- Encryption of secrets at rest, usually backed by a KMS/HSM or platform protection key.
- Workload authentication and per-secret authorization.
- Secret versioning, change history, and revocation capability.
- Audit logs for read, create, update, and delete operations.
- Mechanisms to provision or refresh secrets for applications.

Key controls:

1. Grant secret read permissions per workload identity, not via a single credential shared across a whole team.
2. Scope secrets by environment and application.
3. Do not grant secret manager administrative rights to a process that only needs to read a DB password.
4. Never write passwords into logs, exception messages, metric labels, traces, or crash reports.
5. Avoid storing secrets in configuration files, source code, image/container layers, and version control systems.
6. Protect audit logs so someone with secret read access cannot silently erase their tracks.

Encrypting secrets at rest is necessary but not sufficient. If a workload is compromised and has permission to read the password, an attacker can use that permission to obtain the credential. Therefore, secret read access must be restricted and monitored.

## 6. Using Database Passwords in Java JDBC

Do not hardcode passwords in source code or commit configuration files containing credentials. Applications should fetch passwords from an abstraction connected to a secret manager or the environment's workload identity mechanism.

The example below illustrates loading a password through an interface and passing credentials to JDBC via `Properties`:

~~~java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class DatabaseConnections {
    public interface SecretProvider {
        String readSecret(String secretId);
    }

    private DatabaseConnections() {
    }

    public static Connection open(
            String jdbcUrl,
            String username,
            SecretProvider secretProvider) throws SQLException {

        Properties credentials = new Properties();
        credentials.setProperty("user", username);
        credentials.setProperty(
                "password",
                secretProvider.readSecret("prod/orders/database-password"));

        try {
            return DriverManager.getConnection(jdbcUrl, credentials);
        } finally {
            credentials.remove("password");
        }
    }
}
~~~

`SecretProvider` is an abstraction implemented by the application using a secret manager SDK or platform credential provisioning mechanism. The example omits secret manager endpoints or administrative tokens. JDBC drivers typically accept passwords as `String`; removing the property from `Properties` clears the reference in that object but does not guarantee every copy in the JVM or driver has been wiped from memory.

In production applications, use a `DataSource` and connection pool configured from the secret manager. Connection pools may retain credentials to open new connections; when a password changes, update the pool configuration and recreate or refresh connections according to the library's mechanism. Never log `Properties`, JDBC URLs containing credentials, or pool configuration objects.

## 7. Secure JDBC URL and TLS Configuration

The JDBC URL should contain routing information and non-secret connection options. Putting username/password directly in the URL can cause credentials to appear in logs, metrics, exceptions, thread dumps, or admin pages.

Prefer passing credentials through dedicated driver or `DataSource` APIs:

~~~java
String jdbcUrl = "jdbc:postgresql://db.internal.example:5432/orders";
Properties properties = new Properties();
properties.setProperty("user", databaseUsername);
properties.setProperty("password", databasePassword);
~~~

TLS options depend on the DBMS and JDBC driver. Configure TLS to encrypt traffic in transit, verify the server certificate, and check the hostname. Enabling encryption alone while skipping server identity verification can leave the application vulnerable to connecting to a spoofed endpoint.

Never disable certificate validation or hostname verification to work around connection errors. Install the proper trust anchor, verify the chain, SAN, and validity period, and configure the driver according to the DBMS documentation.

## 8. Database Privileges Bound to Service Accounts

A strong password cannot compensate for an overly privileged account. Each application should have its own identity and receive only the SQL privileges required for its function.

Example separation:

| Account/Role | Typical Privileges | Purpose |
|---|---|---|
| `orders_app` | Read/write required order tables | Runtime for the orders service |
| `orders_readonly` | Read-only on permitted views or tables | Reporting or analytical queries |
| `orders_migrator` | Required DDL privileges during deployment | Controlled schema migrations |
| `db_admin` | Broad administrative privileges | Reserved for DBAs or break-glass procedures |

Never use `root`, `sa`, `postgres`, or equivalent administrative accounts in normal runtime configurations. Migration accounts should be separate from application accounts and granted privileges only while migrations run.

If multiple services share one database, avoid sharing a single username/password. Separating accounts allows revoking one service without disrupting others and enables audits to identify the source of access.

## 9. How Databases Store Passwords

The application or JDBC driver needs the original password to execute the authentication mechanism with the DBMS. Depending on the protocol, the password may be sent over a protected channel or used to compute a challenge response; do not assume every DBMS transmits passwords the same way. A DBMS should not store user passwords in plaintext. Depending on the engine and authentication mechanism, the DBMS stores a password verifier or uses an appropriate challenge-response mechanism.

A password verifier can be generated from the password using a salted, computationally costly algorithm, or according to the DBMS's native authentication protocol. When a user connects, the DBMS checks via the verifier or challenge without storing plaintext to read back.

Do not pre-hash a password before sending it to the DBMS unless the DBMS authentication protocol explicitly specifies that exact operation. If an application sends a static hash in place of a password, that hash can become password-equivalent: anyone obtaining it can reuse it to authenticate if the protocol accepts it.

Do not maintain a custom password table to replace DBMS-supported authentication mechanisms. Use modern authentication plugins/mechanisms maintained by the DBMS, configure password policies, and apply vendor-recommended version updates.

## 10. Rotating Database Passwords

Rotation replaces an old credential with a new one on a schedule or upon a security event. For database passwords, rotation must coordinate across the DBMS, the secret manager, and all applications using the account.

A safe workflow typically includes:

1. Identify the account, secret ID, applications, and dependent connection pools.
2. Generate a new random password and store it as a new version in the secret manager.
3. Update the DBMS to accept the new credential. If the DBMS does not support two simultaneous passwords for the same account, an alternate account with equivalent privileges can be used during the transition period.
4. Update applications or connection pools to retrieve the new secret.
5. Open new connections and verify queries under the expected privileges.
6. Gracefully drain or close old connections according to plan; note that already-open sessions may persist after a password change.
7. Revoke or disable the old credential once confirmed no dependent clients remain.
8. Inspect authentication logs and record the rotation outcome.

No single update sequence fits every DBMS. Know whether the engine supports multiple concurrent credentials, how the connection pool refreshes connections, and how already-authenticated sessions behave. Test the procedure in staging before applying it to production.

### Scheduled vs. Event-Driven Rotation

Scheduled rotation reduces credential lifetime, but does not replace least privilege or monitoring. Emergency rotation must be performed when a password is exposed, personnel or workloads lose authorization, or anomalous usage is detected.

If a DB account with a static password is shared across many applications, rotation becomes complex. Separating credentials by service and using a secret manager narrows the update scope.

## 11. Revoking and Responding to Password Exposure

When database password exposure is suspected:

- Identify the account, DB instance, secret version, and potentially affected applications.
- Disable or change the credential based on urgency; if needed, pause workloads or restrict network access.
- Terminate active sessions or connections as supported by the DBMS; changing a password does not necessarily disconnect already-authenticated sessions.
- Review audit logs, login history, source IPs, executed statements, and accessed data.
- Check the secret manager, CI/CD, logs, dumps, tickets, and repositories for copies of the credential.
- Create a new credential, update applications, and verify least-privilege permissions.
- If there are signs of unauthorized access, assess what data was read, modified, or deleted and trigger the corresponding incident response procedure.

Deleting a password from the secret manager or configuration files does not remove copies captured earlier. An exposed credential must be changed or revoked in the DBMS. Changing a database password also does not automatically re-encrypt data stored in the database; those are two separate concerns.

## 12. Database Passwords and Alternative Authentication Mechanisms

Static passwords are not the only option. Depending on the DBMS and platform, you can use:

- **IAM/workload identity authentication:** the workload proves its identity to the platform and receives connection authorization or a short-lived token.
- **Kerberos or centralized authentication mechanisms:** suited for enterprise environments with existing identity infrastructure.
- **Client certificates/mTLS:** proves client identity using managed certificates and private keys.
- **Short-lived tokens:** automatically issued credentials with short lifetimes.

These mechanisms reduce static password distribution needs, but still require protecting private keys, tokens, or workload identities. Evaluate DBMS, driver, connection pool, and operational environment support before migrating.

If using client certificates, the private key is key material requiring a dedicated key management process; certificates and passwords remain different credential types. Do not assume switching from passwords to certificates eliminates the need for secret management.

## 13. Common Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Hardcoding passwords in source code | Credentials can leak via repositories, forks, or artifacts | Fetch from secret manager/workload identity and purge secret from source history per procedure |
| Using a DB admin account in applications | A compromised app gains broad destructive privileges | Create dedicated roles with least privilege |
| Sharing passwords across multiple services | Hard to isolate and revoke during an incident | Separate credentials per application and environment |
| Putting passwords in JDBC URLs | Can leak through logs, telemetry, or exceptions | Pass via dedicated credential APIs and filter logs |
| Disabling TLS or certificate verification | Credentials can be eavesdropped on or sent to spoofed endpoints | Enable TLS and verify chain/hostname |
| Storing plaintext passwords in DB or config files | Anyone reading the file can immediately use the credential | Use a secret manager; DBMS stores verifiers per authentication mechanism |
| Updating only the secret manager and forgetting the DBMS | New secret fails to log in or app continues using old credential | Synchronize DBMS, secret, and connection pool updates |
| Changing passwords without handling old sessions | Authenticated sessions may continue operating | Inspect and terminate sessions per policy |
| Failing to monitor secret access | Hard to detect anomalous reads or usage | Enable audit logs and alerts by identity/source |
| Using passwords as encryption keys | Weak key or wrong format, mixing two purposes | Use random keys or an appropriate KDF for encryption |

## 14. Operational Checklist for Database Passwords

- [ ] Each application and environment has its own credential.
- [ ] Service passwords are randomly generated, sufficiently long, and never reused.
- [ ] Secrets are stored in a secret manager or equivalent mechanism with authorization and auditing.
- [ ] Workloads only have permission to read the exact secrets they require.
- [ ] Passwords are never hardcoded, committed, logged, or placed in JDBC URLs.
- [ ] TLS is enabled and database endpoint certificates/hostnames are verified.
- [ ] Runtime accounts have minimum SQL privileges; migration and admin rights are separated.
- [ ] Connection pools have a tested procedure to reload credentials and drain connections during rotation.
- [ ] Scheduled and emergency password rotation procedures are tested.
- [ ] Capability exists to disable credentials and terminate sessions upon exposure.
- [ ] Secret access, DB logins, and anomalous SQL activity are monitored.
- [ ] IAM, workload identity, or short-lived tokens are evaluated where supported by the DBMS.

A database password is a credential that can open access to critical data, so it must be managed as a secret with clear access controls and a full lifecycle. Effective protection requires combining high-entropy passwords, a secret manager, TLS, dedicated least-privilege accounts, controlled rotation, and rapid revocation during incidents.
