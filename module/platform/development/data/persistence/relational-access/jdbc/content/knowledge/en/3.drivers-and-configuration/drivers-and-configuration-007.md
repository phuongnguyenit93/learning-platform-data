# Configuring Authentication, Transport Encryption, and Certificate Validation in JDBC

**JDBC (Java Database Connectivity)** is the Java API for accessing relational databases. When an application opens a connection via `DriverManager` or `DataSource`, the JDBC driver must know where to connect, which account identity to use, and how to protect network traffic. In real environments, this configuration determines whether credentials can leak, whether data can be eavesdropped on, and whether the application verifies the genuine database server.

This lesson belongs to the **Drivers and Configuration** chapter and focuses on three layers that must be clearly distinguished: **account authentication**, **transport encryption with TLS**, and **server certificate validation**. Examples use JDBC with PostgreSQL, MySQL, and Microsoft SQL Server, along with methods for verifying configuration behavior and diagnosing errors.

## 1. Three Distinct Security Responsibilities

```text
    Java Application                       Database Server
           |                                      |
           |--------- Network connection -------->|
           |<---------- TLS negotiation --------->|
           |<-------- Server certificate ---------|
           |--- Verify CA and hostname ---------->|
           |<======== Secure TLS channel ========>|
           |--- Credentials / auth mechanism ---->|
           |<------ Session & permissions --------|
           |<========= SQL and results ==========>|
```

The diagram shows logical steps; exact message ordering depends on the database protocol. The three responsibilities have distinct purposes:

- **Authentication** answers “who is connecting?”. The database verifies username/password, tokens, or another login mechanism; authorization then determines which SQL statements the account may run.
- **Transport encryption** answers “can a network eavesdropper read the traffic?”. TLS encrypts and protects integrity across the connection between the client and the TLS termination point.
- **Server certificate validation** answers “is the server at the other end truly the expected database?”. The client validates the trusted CA chain and the hostname on the certificate.

Valid login credentials **do not guarantee** TLS is active. Having TLS **does not guarantee** server identity was verified. Conversely, successful server verification does not mean the DB account has appropriate SQL permissions.

| Layer | Primary Protection | What It Does Not Solve Automatically |
|---|---|---|
| DB account & permissions | Only authorized users execute allowed queries | Encrypting network packets |
| TLS | Protects traffic between both ends of the TLS session | Verifying server identity if the client accepts any certificate |
| CA + hostname verification | Prevents server spoofing and man-in-the-middle attacks | SQL read/write authorization |
| Encryption at rest | Protects data on disk/backups via separate mechanisms | Securing JDBC traffic over the network |

## 2. JDBC Account Authentication

### 2.1. Username and Password

`DriverManager.getConnection(String url, Properties info)` supports passing username and password via properties. Keeping secrets out of the URL reduces the chance of exposing them in logs, shell history, or error messages containing connection strings.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class JdbcLoginExample {
    private static String requireEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment variable: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws SQLException {
        String jdbcUrl = requireEnv("DB_JDBC_URL");

        Properties properties = new Properties();
        properties.setProperty("user", requireEnv("DB_USERNAME"));
        properties.setProperty("password", requireEnv("DB_PASSWORD"));

        try (Connection connection =
                     DriverManager.getConnection(jdbcUrl, properties)) {
            System.out.println("Connection active: " + connection.isValid(5));
        }
    }
}
```

This is solely an **account authentication** example. The TLS policy is not explicitly specified here and depends on the URL, driver, or environment configuration. Furthermore, `Connection.isValid(5)` checks whether the connection is still usable—it is **not a verification of certificates, hostnames, or TLS**.

Some DBMSs support Kerberos, token-based auth, cloud IAM accounts, or client certificate authentication. Those options are driver- and server-specific: standard JDBC does not define a common advanced authentication property set across all databases.

### 2.2. Secret Management and Least-Privilege Principles

- Provision a dedicated DB identity for each service with only the `SELECT`, `INSERT`, `UPDATE`, and `DELETE` privileges actually needed. Avoid administrative accounts.
- Supply passwords/tokens via a secret manager or protected configuration mechanism. Environment variables in examples are illustrative only; they still must be protected from unauthorized reads, dumps, or accidental logging.
- Never hard-code secrets in source code, committed files, loggable URLs, or command-line arguments. Never print secret values when connection errors occur.
- Plan for credential rotation. When changing passwords, pooled connections may need refreshing so new physical connections use the updated secret.
- Enable TLS even with strong password mechanisms: queries, returned data, session attributes, and metadata can all be sensitive.

### 2.3. Client Certificates Differ from Server Certificates

In **one-way TLS**, the client verifies the server using the server certificate, then authenticates using the appropriate DB login mechanism. With **mutual TLS (mTLS)**, the server also requires the client to present a certificate to verify client identity. A client certificate typically requires a *private key* in a keystore; mapping the certificate to a DB user and SQL permissions depends on the database.

Server certificates and server private keys must never be copied into the application's truststore. A truststore holds trust anchors/CAs that the client intentionally trusts, whereas a client identity keystore holds the **client's** identity material and private key, used only when mTLS is needed.

## 3. Why Validate Certificates When Already Encrypting with TLS?

TLS establishes an encrypted channel between two endpoints. If a client enables encryption yet **accepts any certificate**, an attacker able to intercept traffic can still complete a TLS handshake with the client. Traffic stays encrypted on the wire, yet the attacker terminates one end of the connection and reads the data. That is why verifying server identity is required.

Two core checks:

1. **Certificate-chain validation:** the server certificate is within its validity period, has appropriate key usage, and is signed by a certificate chain leading to a CA/trust anchor trusted by the client.
2. **Hostname verification:** the hostname in the JDBC URL, such as `db.prod.example.com`, matches a name declared in the certificate's `Subject Alternative Name (SAN)`. If the URL uses an IP address, the certificate must support IP matching under the verification policy.

A certificate signed by a trusted CA yet issued for **another host** is not valid verification of the target server. A certificate with the right name yet signed by an untrusted CA must also be rejected. Hostname, SAN, and CA must all check out **simultaneously**.

### 3.1. TLS Modes Can Have Different Meanings

| Requirement Level | Traffic Encryption | CA Verification | Hostname Verification |
|---|---:|---:|---:|
| TLS disabled | No | No | No |
| Require TLS, skip certificate validation | Yes | No | No |
| Verify CA | Yes | Yes | Not necessarily |
| Verify CA and hostname | Yes | Yes | Yes |

Depending on the driver, modes are named `require`, `verify-ca`, `verify-full`, `VERIFY_IDENTITY`, etc., and settings cannot be copied verbatim from one driver to another. For production applications, require **TLS with CA and hostname verification**, unless security architecture provides an explicitly reviewed and managed equivalent.

### 3.2. What Is a Truststore?

A truststore is a certificate store used by the client to determine which CAs/trust anchors are trusted. Java can use the runtime's default truststore, while some JDBC drivers also support CA PEM file paths or PKCS#12/JKS truststores directly.

You can prepare a PKCS#12 truststore with `keytool`:

```bash
keytool -importcert \
  -alias company-db-ca \
  -file db-ca.crt \
  -keystore db-truststore.p12 \
  -storetype PKCS12

keytool -list \
  -keystore db-truststore.p12 \
  -storetype PKCS12
```

The command may prompt for a password to protect the store. **Before importing, verify the issuing source and CA fingerprint via an independent trusted channel**. Automatically trusting a certificate fetched straight from an unverified endpoint could legitimize an attacker's spoofed server.

Never import a server's private key into a truststore. If mTLS is required, the client identity keystore is a separate configuration with strict read permissions on the private key.

## 4. PostgreSQL JDBC: Configuring `sslmode=verify-full`

The PostgreSQL driver (*pgJDBC*) provides the `sslmode` property with common levels:

| `sslmode` | Meaning |
|---|---|
| `disable` | Do not use TLS. |
| `allow` / `prefer` | Allow fallback; does not guarantee TLS is always used. |
| `require` | Require TLS, without the full CA and hostname verification of `verify-full`. |
| `verify-ca` | Require TLS and verify the certificate against a trusted CA. |
| `verify-full` | Require TLS, verifying both CA **and** hostname. |

Example using `Properties` to keep the password out of the JDBC URL:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class SecurePostgres {
    public static Connection open(String username, String password)
            throws SQLException {
        Properties p = new Properties();
        p.setProperty("user", username);
        p.setProperty("password", password);
        p.setProperty("sslmode", "verify-full");
        p.setProperty("sslrootcert", "/etc/app/certs/postgres-ca.crt");

        return DriverManager.getConnection(
                "jdbc:postgresql://db.prod.example.com:5432/orders", p);
    }
}
```

This assumes `/etc/app/certs/postgres-ca.crt` is a CA file provisioned and verified by operations in a format supported by pgJDBC. `db.prod.example.com` must match a DNS identity on the server certificate. Account credentials come from the application's secure configuration.

Equivalently, you can pass `jdbc:postgresql://db.prod.example.com:5432/orders?sslmode=verify-full&sslrootcert=/etc/app/certs/postgres-ca.crt` in the URL; if the file path contains special characters, URL-encode it properly. When paths differ across environments, parameterize per environment while **keeping the identity verification requirement unchanged**.

If a certificate is replaced with one from an untrusted CA, expires, or has a mismatched SAN, the application must reject the connection. Do not downgrade to `sslmode=require` as a long-term workaround for truststore errors.

**Checking the session on the PostgreSQL server side:**

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
```

`ssl = true` indicates the session is using TLS as observed by the server. `version` and `cipher` reveal the active protocol and cipher suite. That query **cannot prove** the client verified the CA and hostname: combine it with driver configuration review and negative testing that rejects invalid certificates.

## 5. MySQL Connector/J: Configuring `sslMode=VERIFY_IDENTITY`

MySQL Connector/J uses the `sslMode` property. Naming differs from PostgreSQL:

| `sslMode` | Meaning |
|---|---|
| `DISABLED` | Do not use TLS. |
| `PREFERRED` | Prefer TLS, though it may connect without TLS if conditions allow. |
| `REQUIRED` | Require TLS, without verifying server identity like stricter modes. |
| `VERIFY_CA` | Require TLS and validate the CA chain. |
| `VERIFY_IDENTITY` | Require TLS, validating both CA and hostname. |

This example uses a prepared PKCS#12 truststore:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class SecureMySql {
    public static Connection open(
            String username, String password, String truststorePassword)
            throws SQLException {

        Properties p = new Properties();
        p.setProperty("user", username);
        p.setProperty("password", password);
        p.setProperty("sslMode", "VERIFY_IDENTITY");
        p.setProperty("trustCertificateKeyStoreUrl",
                "file:/etc/app/certs/mysql-truststore.p12");
        p.setProperty("trustCertificateKeyStoreType", "PKCS12");
        p.setProperty("trustCertificateKeyStorePassword", truststorePassword);

        return DriverManager.getConnection(
                "jdbc:mysql://mysql.prod.example.com:3306/orders", p);
    }
}
```

Secret parameters must be supplied through secure configuration. The truststore must contain the appropriate CA to verify the server, and the server certificate must include `mysql.prod.example.com` in its SAN. Supported properties may change across driver versions, so always verify against the documentation for the Connector/J version used in your project.

MySQL can report TLS session state via:

```sql
SHOW SESSION STATUS LIKE 'Ssl_version';
SHOW SESSION STATUS LIKE 'Ssl_cipher';
```

Having a TLS version/cipher confirms TLS on the session; it does not prove the client used `VERIFY_IDENTITY`. To verify identity enforcement, configure properly and test an invalid certificate in a test environment.

## 6. Microsoft SQL Server JDBC: `encrypt` and `trustServerCertificate`

Microsoft SQL Server JDBC Driver has properties such as `encrypt` and `trustServerCertificate`. A baseline configuration requiring TLS without bypassing certificate validation:

```text
jdbc:sqlserver://sql.prod.example.com:1433;
databaseName=orders;
encrypt=true;
trustServerCertificate=false;
```

Line breaks are for readability; a deployment URL joins the segments according to SQL Server connection syntax. Properties can also be moved into `Properties`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class SecureSqlServer {
    public static Connection open(String username, String password)
            throws SQLException {
        Properties p = new Properties();
        p.setProperty("user", username);
        p.setProperty("password", password);
        p.setProperty("encrypt", "true");
        p.setProperty("trustServerCertificate", "false");

        return DriverManager.getConnection(
                "jdbc:sqlserver://sql.prod.example.com:1433;databaseName=orders",
                p);
    }
}
```

This configuration assumes the Java/driver environment has a CA truststore matching the server certificate. If the CA is not yet trusted, configure the truststore per driver documentation rather than setting `trustServerCertificate=true` to bypass certificate errors.

When SQL Server uses a proxy or DNS alias, you may need to configure the expected certificate name per driver support, such as `hostNameInCertificate` in certain environments. Determine the exact identity name and control any overrides carefully; never use this option to skip verification. Newer driver versions may also support additional encryption levels; do not assume defaults never change.

## 7. There Are No Universal SSL Properties Across All JDBC Drivers

| Requirement | PostgreSQL JDBC | MySQL Connector/J | Microsoft SQL Server JDBC |
|---|---|---|---|
| Require TLS and verify hostname | `sslmode=verify-full` | `sslMode=VERIFY_IDENTITY` | `encrypt=true` with `trustServerCertificate=false` and proper trust |
| Trusted CA source | `sslrootcert` or driver-supported SSL mechanisms | Driver-supported truststore/CA | Driver-supported truststore/trust config |
| Inspect TLS session | `pg_stat_ssl` | `Ssl_version`/`Ssl_cipher` | SQL Server/driver inspection tools |
| Avoid in production | Downgrading to `require` to ignore cert errors | Treating `PREFERRED` as mandatory TLS | Enabling `trustServerCertificate=true` without control |

For Oracle Database, TLS typically involves **TCPS**, wallets/truststores, and Oracle driver hostname verification rules. Do not pass PostgreSQL `sslmode` or MySQL `sslMode` to Oracle. **Property names and defaults can change across driver versions**, so recheck documentation and run connection tests during driver upgrades.

## 8. How to Verify a Connection Is Truly Secure

A successful connection only shows the application and database communicated; it is not enough to conclude the TLS policy is enforced. Verify in order:

1. **Inspect URL, driver, and version:** hostname, TLS mode, CA/hostname verification properties, truststore path. Avoid settings capable of plaintext fallback.
2. **Inspect the server certificate:** CA, intermediate chain, SAN, expiration date, key usage, and certificates on every endpoint behind a load balancer.
3. **Observe the TLS session:** use database views/status or driver tooling to confirm the physical connection actually uses TLS with an appropriate version/cipher.
4. **Negative-test an untrusted CA:** in a test environment, swap in an untrusted CA and verify JDBC rejects the connection **before running SQL**.
5. **Negative-test a mismatched hostname:** connect to an endpoint whose certificate does not match the hostname and confirm failure. Never alter or create production certificates for testing.
6. **Verify login and permissions:** bad passwords fail; valid accounts cannot run SQL beyond granted privileges.
7. **Check connection pools and rotation:** every new physical connection must apply the TLS policy; changes to CAs, tokens, credentials, or certificates may require refreshing existing connections.

**Note on network tools:** some database protocols perform custom TLS negotiation, so `openssl s_client -connect host:port` is not a complete test for every JDBC port. Actual behavior should be verified using the target driver/database together with client-side certificate checks.

If the application connects through a proxy or load balancer, know **where TLS terminates**. A secure connection from Java to a proxy does not prove the hop from proxy to database is also encrypted; that is a separate architectural boundary to configure and verify.

## 9. Diagnosing Common Errors

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| `PKIX path building failed` / `unable to find valid certification path` | CA or certificate chain not trusted by truststore | Check root/intermediate CAs, truststore path, and whether the driver actually uses that store |
| `No subject alternative names` / hostname mismatch | DNS or IP in URL does not match SAN | Check connection hostname and the certificate actually presented by the server |
| Certificate expired/not yet valid | Certificate expired, not active yet, or clock skew | Check certificate validity dates and clock synchronization |
| SSL/TLS handshake failure | Mismatched TLS version/cipher, CA, protocol, or client/server settings | Inspect JDK, driver, security policies, and logs on both sides |
| Connection succeeds despite wrong CA | Driver is not validating, or uses a different truststore than expected | Inspect effective options and run a negative test |
| `Access denied` / password authentication failed | Wrong password, account, or authentication policy | Verify credentials and auth method; never log secrets |
| Connection timeout / unreachable | DNS, firewall, network, port, server unavailable | Check network path and server status; do not jump to blaming TLS |
| Intermittent `PKIX` failures after CA change | Pool holds old connections, or DB/proxy nodes serve different certificates | Inspect each endpoint and pool rollout/refresh plan |

Certificate errors should be solved by **restoring the proper trust chain or hostname**, not by turning off TLS. Continuously retrying connections also will not resolve deterministic identity validation errors; classify errors and restrict retries to truly recoverable failures.

## 10. Design and Operational Review Criteria

When reviewing a JDBC configuration, verify:

- **Endpoint:** which exact hostname does the app connect to? Is that name in the server certificate's SAN?
- **TLS:** does the driver mandate encryption and **verify both CA and hostname**? Is unencrypted fallback possible?
- **Truststore:** was the CA source verified independently and distributed securely? Is there a CA rotation plan before expiration?
- **Credentials:** does the DB account have least-privilege SQL permissions, with no hard-coded or logged secrets?
- **Pool:** do all physical connections use the same security settings? Are new settings picked up when credentials or CAs change?
- **Observability:** is there proof that sessions use TLS, plus negative test evidence rejecting invalid certificates in staging/testing?
- **Multi-hop paths:** if proxies or gateways exist, do backend hops enforce appropriate encryption and identity verification?

Settings may differ between development, staging, and production, yet security policies should be explicitly documented and validated by tests. Never treat `SELECT 1`, `Connection.isValid()`, or a successful login as complete security verification.

## 11. Applied Scenarios

**Scenario 1.** A PostgreSQL app uses `sslmode=require` and connects successfully. The team claims it is secure because traffic is encrypted. Explain what remains unproven and recommend an appropriate setting when server verification is required.

*Hint:* Compare encryption against CA/hostname verification, and review `verify-full`.

**Scenario 2.** The JDBC URL uses `db-old.example.com`, while the new certificate only lists SAN `db-new.example.com`. Connections are rejected. How would you align DNS, certificate SANs, and certificate rollout?

*Hint:* Align endpoint and certificate identity rather than disabling hostname verification.

**Scenario 3.** MySQL reports a value for `Ssl_cipher`, while the client uses `sslMode=REQUIRED`. What does this prove and what does it leave unproven?

*Hint:* Active TLS does not imply the server certificate was verified.

**Scenario 4.** During a CA change, some pooled connections keep working while new connections fail with `PKIX`. What must be checked?

*Hint:* Driver truststore, new CA chain, individual endpoints, and pool refresh strategy.

**Scenario 5.** An application properly encrypts and verifies the server, yet uses a database administrator account for all queries. What risk remains?

*Hint:* TLS protects transport, whereas **SQL privileges** must follow least-privilege principles.

**Key takeaway:** In JDBC, **account authentication**, **transport encryption**, and **certificate validation** are complementary yet distinct responsibilities. A trustworthy configuration protects secrets, mandates TLS, verifies CA + hostname, restricts SQL privileges, and is validated against the deployed driver and database.
