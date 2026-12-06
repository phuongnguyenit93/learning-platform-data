# Protecting Transport and Verifying the Database Server

## 1. Is a JDBC Connection Safe Just Because It Uses a Password?

Java applications use **JDBC** to connect to relational databases through a driver, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. During CRUD, transactions, or batching, applications may exchange sensitive data over network connections: usernames, DB authentication passwords, parameterized SQL statements, customer data, and query results.

If the connection is unprotected, anyone able to observe or intercept the path can read or alter traffic. Even with encryption enabled, a configuration that **accepts any certificate** can allow the application to establish a TLS connection to an **imposter server** instead of the intended DB server.

Therefore, the problem consists of three distinct requirements:

1. **Transport security:** use TLS to protect the confidentiality and integrity of data exchanged over the connection.
2. **Server authentication:** verify that the server certificate is issued by a trusted authority and matches the hostname the application intends to connect to.
3. **Authorization and application authentication:** use protected DB accounts/secrets, least privilege, and business-level permission checks. TLS does not replace these controls.

> **Core principle:** "Encrypted connection" is not enough; the application must verify it is encrypting to the **right server**.

After this lesson, you will know how to read TLS requirements in JDBC configuration, distinguish CA checking from hostname checking, configure common server verification modes, use connections safely via `DataSource`, handle proxies/replicas and certificate lifecycles, test failure cases that must reject connections, and analyze the limits of TLS with respect to SQL and transactions.

## 2. Threat Model: What Can Happen on the Network

Consider the system:

```text
Java application --[internal or cloud network]--> Database
      |                                              |
  DataSource                                     SQL Server
  PreparedStatement                           data & privileges
  ResultSet
```

The path may traverse many layers: container/Kubernetes networks, VPC networks, load-balancing proxies, VPNs, service meshes, or links across infrastructure zones. "Internal network" does not automatically mean "every node is trustworthy."

| Threat | Without proper protection | How does TLS with server verification help? |
|---|---|---|
| Eavesdropping on transit data | Observers can see communication contents if protocol is unencrypted | Encrypts data over the TLS hop |
| Packet content tampering | Unprotected communication can be altered | TLS checks integrity of transmitted records |
| DNS or routing pointing to fake endpoint | Application may connect to wrong destination | Verifies certificate for expected hostname |
| Rogue server presents self-signed certificate | Trust-all configured app may accept it | Checks trust chain, rejects untrusted certificates |
| Server has valid cert for a different name | Risk of connecting to unintended endpoint | Checks Subject Alternative Name (SAN) matches hostname |
| Password leaked from logs, secret store, or source | Attacker can obtain credentials out-of-band | **Not solved by TLS**; secrets must be protected separately |
| DB account has overly broad privileges | Impact on unrelated tables | **Not solved by TLS**; apply least privilege |
| SQL injection via concatenated SQL | Unauthorized SQL sent over a valid connection | **Not solved by TLS**; use `PreparedStatement` and input control |

### Server Verification Model

```mermaid
flowchart TD
    A["JDBC driver opens connection to db.internal.example"] --> B["Establish TLS"]
    B --> C{"Is certificate chain trusted?"}
    C -->|No| Reject["REJECT connection"]
    C -->|Yes| D{"Does cert SAN match expected hostname?"}
    D -->|No| Reject
    D -->|Yes| E["Server-authenticated TLS connection"]
    E --> F["Perform DB account auth and privilege checks"]
    F --> G["Send parameterized SQL over authenticated connection"]
```

The sequence illustrates the two core conditions of **server authentication**. Checking signing algorithms, certificate validity periods, CA constraints, and related policies is handled by the TLS stack/driver/trust manager. Do not reimplement certificate verification using ad-hoc string comparisons.

## 3. Distinguishing Connection Protection Levels

A JDBC configuration may fall into one of these levels:

| Level | Encrypted? | CA cert check? | Hostname check? | Assessment |
|---|---|---|---|---|
| No TLS | No | No | No | Unsuitable for sensitive traffic over untrusted networks |
| TLS without certificate verification | Possibly | No | No | Vulnerable to imposter server when attacker can intercept/reroute traffic |
| TLS, CA chain check | Yes | Yes | Not necessarily | May still accept valid certificate belonging to another hostname |
| TLS, CA and hostname identity check | Yes | Yes | Yes | Typical target for application-to-DB JDBC connections |
| Mutual TLS (mTLS) | Yes | Yes for server | Yes for server | Adds **client** authentication via certificate, per DB policy |

**Hostname identity verification** means the hostname the application actually intends to connect to must match an allowed identity in the server certificate, typically located in **Subject Alternative Name (SAN)**. Do not assume Common Name (`CN`) always substitutes for SAN; behavior depends on the TLS stack/driver and current certificate policies.

If the application connects to `db.prod.internal.example` while the certificate is only for `db-staging.internal.example`, the connection must **fail**, even if the certificate is signed by a trusted CA.

### TLS Does Not Mean mTLS

Server-authenticated TLS helps the application know which DB it is talking to. **mTLS** requires the client side to also present a certificate verified by the server. It is an additional authentication layer and does not necessarily replace SQL login credentials or DB authorization mechanisms.

Choosing mTLS depends on security policy and driver/server capabilities. A connection with only a server certificate, username, and password can still have proper TLS protection; not every application requires client certificates.

## 4. Where Is TLS Established in the JDBC Flow?

Typical flow:

```mermaid
sequenceDiagram
    participant App as Java application
    participant Driver as JDBC driver / TLS stack
    participant DB as Database endpoint
    App->>Driver: DataSource.getConnection()
    Driver->>DB: Request connection and negotiate TLS
    DB-->>Driver: Server certificate
    Driver->>Driver: Verify CA chain, hostname, TLS policy
    alt Verification fails
        Driver-->>App: SQLException / connection error
    else Verification succeeds
        Driver->>DB: Authenticate DB account over protected channel
        DB-->>Driver: DB session accepted
        Driver-->>App: Connection
        App->>Driver: PreparedStatement.executeQuery()
        Driver->>DB: SQL and parameters over connection
        DB-->>Driver: ResultSet / update count
    end
```

TLS is typically established on the **physical connection**, not on each `executeQuery()` call. With a connection pool, a borrowed logical `Connection` may reuse an already-open physical connection. Therefore, TLS policies must be enforced **where physical connections are created**: driver, `DataSource`/pool, connection properties, and trust material.

You cannot "enable TLS for a single PreparedStatement" after an insecure connection is already open. `PreparedStatement` protects binding data into SQL and helps prevent injection when used properly, but **does not replace TLS**.

## 5. Trust Mechanisms: Trust Store, CA, Hostname, and SAN

### 5.1. Certificate Chain and Trust Anchor

Typically, the database presents its server certificate and part of the intermediate certificate chain. The driver/TLS stack checks:

- The certificate is unexpired and within its validity window.
- The certificate chain is valid under current verification policies.
- The chain leads to a **CA or trust anchor** the application is configured to trust.
- The endpoint identity presented in SAN matches the expected hostname.

Trust anchors may come from the JVM trust store or a custom CA set configured for the driver. For internal DBs using an enterprise CA, distribute trusted CAs through controlled configuration/secret/certificate management—never "fix errors" by trusting all certificates.

### 5.2. Trust Store and Key Store Are Not the Same Thing

| Component | Purpose | Should it go in source code? |
|---|---|---|
| Trust store / CA bundle | Contains CAs/certs trusted to verify the **server** | Configuration and public cert contents can be managed, with change control |
| Client key store | Contains client private key and certificate for mTLS | **Never** commit private keys; requires secret store, encryption, restricted permissions |
| JDBC username/password | Authenticate DB account | **Never** hard-code or log |
| DB hostname | Specifies endpoint to connect to and name to verify | Must be configuration-managed, never arbitrarily routed by clients |
| Signed/issued certificate | Proof identifying endpoint | Cert may be public, but trust and lifecycle must be checked |

The JVM has global trust store mechanisms, yet **JDBC drivers may have their own SSL properties**; do not assume every driver uses the same trust store file or the same hostname verification algorithm. Read the documentation for the exact driver version and `DataSource`/pool configuration in use.

### 5.3. Never Use Trust-All or Disable Hostname Verification

Dangerous ways to "bypass certificate errors":

```text
NEVER use in real environments:
  - A custom TrustManager that accepts all certificates.
  - sslmode=require / encryption-only when hostname verification is required.
  - trustServerCertificate=true when DB identity checking is required.
  - Properties that skip hostname verification.
  - Falling back to plaintext because a certificate expired.
```

An invalid certificate signals that **the endpoint/certificate/trust configuration needs fixing**, not a reason to skip verification. Safe policy must **fail closed**: the connection is rejected and business operations do not proceed over an unverified connection.

## 6. Configuring PostgreSQL JDBC: `sslmode=verify-full`

With the PostgreSQL JDBC driver (pgJDBC), full verification typically uses:

```text
jdbc:postgresql://db.internal.example:5432/orders
  sslmode = verify-full
  sslrootcert = /etc/myapp/certs/db-ca.pem
```

These values can be passed via connection properties or URL per driver syntax. `verify-full` requires TLS, verifies the certificate chain against the CA, and verifies the server's hostname.

| `sslmode` | Protection level in common PostgreSQL/pgJDBC usage |
|---|---|
| `disable` | Does not use SSL/TLS. |
| `allow` | May use non-TLS connection depending on negotiation. |
| `prefer` | Prefers TLS but may fall back to non-TLS; unsuitable when encryption and server verification are mandatory. |
| `require` | Requires TLS; **should not be treated as full hostname verification**. |
| `verify-ca` | Requires TLS and verifies CA chain, yet is not as complete as hostname verification. |
| `verify-full` | Requires TLS, verifies CA and hostname identity. |

Do not rely on driver defaults when security requirements are mandatory. **Set the full verification mode explicitly** so driver/config changes cannot silently weaken protection.

### 6.1. Java Example Using Properties, Keeping Passwords Out of the URL

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Properties;

public final class SecurePostgresConnection {
    private SecurePostgresConnection() {}

    public static Connection open(
            String hostname,
            String databaseName,
            String dbUsername,
            String dbPassword,
            String trustedRootCertPath) throws SQLException {

        Objects.requireNonNull(hostname);
        Objects.requireNonNull(databaseName);
        Objects.requireNonNull(dbUsername);
        Objects.requireNonNull(dbPassword);
        Objects.requireNonNull(trustedRootCertPath);

        // hostname/databaseName must come from trusted configuration,
        // NEVER directly from user parameters or unverified URLs.
        String url = "jdbc:postgresql://" + hostname + ":5432/"
                + databaseName;

        Properties properties = new Properties();
        properties.setProperty("user", dbUsername);
        properties.setProperty("password", dbPassword);
        properties.setProperty("sslmode", "verify-full");
        properties.setProperty("sslrootcert", trustedRootCertPath);

        // Connection must be closed by caller via try-with-resources.
        return DriverManager.getConnection(url, properties);
    }
}
```

This is a **connection-configuration illustration**, using `DriverManager` to show driver properties. In real multi-request applications, place **those same TLS requirements** into the `DataSource` or connection pool configuration rather than opening physical connections via `DriverManager` per SQL statement.

`dbPassword` must be loaded from a secret manager or trusted secret config mechanism, never hard-coded and never written to logs via `Properties` or URLs. Even when absent from the URL, the password still resides in Java memory per the JDBC contract; process and runtime access must be protected.

### 6.2. Certificate Matching Hostname

If the URL is:

```text
jdbc:postgresql://db.internal.example:5432/orders
```

the server certificate must be valid for `db.internal.example` under verification policy. Changing the URL to an IP address or another alias may cause SAN matching to fail. The right fix is to **issue a certificate with the proper SAN or connect via a covered hostname**, never downgrading from `verify-full` to `require` just to bypass the error.

## 7. Configuring MySQL Connector/J: `sslMode=VERIFY_IDENTITY`

In modern MySQL Connector/J, the `sslMode` property governs TLS usage and verification. To require server identity verification, use `VERIFY_IDENTITY`.

| `sslMode` | Primary meaning |
|---|---|
| `DISABLED` | Do not use TLS. |
| `PREFERRED` | Prefer TLS but may use non-TLS connection depending on driver/server. |
| `REQUIRED` | Require TLS but do not fully verify server identity. |
| `VERIFY_CA` | Require TLS and verify certificate against trusted CA. |
| `VERIFY_IDENTITY` | Require TLS, verify CA and server hostname. |

Example configuration:

```text
jdbc:mysql://db.internal.example:3306/orders

sslMode=VERIFY_IDENTITY
trustCertificateKeyStoreUrl=file:/etc/myapp/certs/mysql-truststore.p12
trustCertificateKeyStoreType=PKCS12
```

This property example applies to Connector/J versions supporting `sslMode`; property names and behavior may vary by driver version. The trust store holds trusted CAs; if the trust store is password-protected, supply it via a **secret mechanism** in the configuration layer rather than putting passwords in examples or logs.

Java example with `Properties`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

public final class SecureMySqlConnection {
    private SecureMySqlConnection() {}

    public static Connection open(
            String username, String password,
            String trustStoreUrl, String trustStorePassword)
            throws SQLException {

        String url = "jdbc:mysql://db.internal.example:3306/orders";
        Properties props = new Properties();
        props.setProperty("user", username);
        props.setProperty("password", password);
        props.setProperty("sslMode", "VERIFY_IDENTITY");
        props.setProperty("trustCertificateKeyStoreUrl", trustStoreUrl);
        props.setProperty("trustCertificateKeyStoreType", "PKCS12");
        props.setProperty(
                "trustCertificateKeyStorePassword", trustStorePassword);

        // Use an appropriate Connector/J JDBC version and provisioned trust store.
        return DriverManager.getConnection(url, props);
    }
}
```

This illustrates a Java **helper class**, assuming `username`, `password`, and trust store come from managed configuration. Callers must close `Connection` properly. Do not treat `useSSL=true` alone as proof that both CA and hostname are verified. When upgrading Connector/J, audit deprecated SSL/TLS properties and retest invalid-certificate scenarios.

## 8. Microsoft SQL Server JDBC and Notable Options

With the Microsoft JDBC Driver for SQL Server, a connection URL example may use:

```text
jdbc:sqlserver://db.internal.example:1433;
  databaseName=orders;
  encrypt=true;
  trustServerCertificate=false;
```

`encrypt=true` requires encryption per driver version and SQL Server policy; `trustServerCertificate=false` instructs the driver **not to skip server certificate verification**. The application needs an appropriate CA/trust store and a hostname covered by the certificate.

Different driver versions have differing security options or encryption defaults. Check the documentation for the **exact driver version** rather than relying on defaults or copying legacy parameters verbatim.

When connecting via a valid alias or VIP name, the `hostNameInCertificate` option can be used per driver contract to specify the hostname to match. **Do not supply an arbitrary value merely to make a certificate "pass"**; the hostname must genuinely represent the organization-verified endpoint.

Specifically avoid:

```text
encrypt=true;trustServerCertificate=true;
```

This configuration can encrypt traffic yet allows bypassing certificate identity verification, failing full server authentication requirements.

### Comparing Configuration Across DBMSs

| DB / driver | Target option | Avoid confusing with |
|---|---|---|
| PostgreSQL / pgJDBC | `sslmode=verify-full` | `sslmode=require` which only requires TLS |
| MySQL / Connector/J | `sslMode=VERIFY_IDENTITY` | `REQUIRED` or `VERIFY_CA` lacking full hostname verification |
| SQL Server / Microsoft JDBC Driver | `encrypt=true` and `trustServerCertificate=false` with proper hostname/trust | `trustServerCertificate=true` skipping certificate checks |

These examples are **configuration patterns to verify on real DBs/drivers**, not a universal abstraction understood by every JDBC URL. Oracle, DB2, and other DBMSs have their own TLS/TCPS properties and certificate stores; configure equivalents per the driver in use.

## 9. Using DataSource and PreparedStatement After Configuring TLS

Once the driver/connection pool is configured for TLS and server verification, business JDBC code continues working through familiar APIs:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class SecureOrderRepository {
    private final DataSource dataSource;

    // DataSource must be created from connection config enforcing
    // mandatory TLS + CA + hostname verification.
    public SecureOrderRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record OrderSummary(long id, String status) {}

    public List<OrderSummary> findByTenant(long tenantId)
            throws SQLException {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenantId");
        }

        String sql = """
                SELECT id, status
                FROM orders
                WHERE tenant_id = ?
                ORDER BY id
                """;

        List<OrderSummary> results = new ArrayList<>();
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, tenantId);
            ps.setQueryTimeout(10);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    results.add(new OrderSummary(
                            rs.getLong("id"),
                            rs.getString("status")
                    ));
                }
            }
        }
        return List.copyOf(results);
    }
}
```

**Boundary note:** the repository only knows that `DataSource` supplies connections; it **does not re-verify certificates on every SELECT call**. The infrastructure config layer must ensure physical connections are created in full verification mode, with no fallback to plaintext or trust-all.

Do not use a test SQL query like `SELECT 1` to conclude hostname verification is enabled: the query may succeed over an encrypted connection while trusting the wrong certificate. **Verification configuration + negative tests rejecting bad certificates** are what prove the security requirement.

### Transport Encryption Does Not Prevent SQL Injection

Values still must be bound:

```java
ps.setLong(1, tenantId);
```

Never concatenate `tenantId` or other user values directly into SQL. TLS protects data **in transit**, while parameterized SQL controls how data is interpreted by the DB. The application must also verify permission to access `tenant_id` from a trusted context; having a TLS connection does not prove the end user is authorized to read rows.

## 10. Distinguishing Hop-by-Hop Encryption Across Proxies or Service Meshes

A real deployment might not connect directly to the DB:

```mermaid
flowchart LR
    App["Java application"] -->|"TLS hop A"| Proxy["DB proxy / gateway"]
    Proxy -->|"TLS hop B"| DB["Database server"]
```

**TLS to the proxy does not automatically protect the proxy → DB hop.** Answer clearly:

- Is the application verifying the certificate of the **proxy** or the **DB**?
- Does the proxy **terminate TLS** and open a new TLS session, or forward end-to-end TLS bytes?
- Is the proxy → DB hop independently configured to require encryption and server verification?
- Can the proxy read SQL and data after decryption? Does it log/record parameters?
- Do the proxy's access policies and audits meet the data's sensitivity level?

If the proxy terminates TLS, the application is effectively authenticating the proxy and must trust the proxy's controls on the next hop. To achieve **end-to-end DB verification** from the application, the architecture must preserve the TLS session to the target endpoint or implement an explicitly designed and verified equivalent; never infer end-to-end encryption from a padlock icon on a dashboard.

### DNS, IP, Load Balancers, and Read Replicas

In HA setups, a connection hostname may resolve to multiple physical machines. The certificate identity must still be valid for the **hostname requested by the client**:

- When using `db.cluster.internal.example`, endpoints serving that name must present matching certificates or use trusted TLS termination.
- When switching to `replica-2.internal.example`, the new name must be verified with a certificate valid for it.
- When using an IP address instead of a hostname, an IP-type SAN or driver-supported valid identity configuration is required; never disable hostname verification.
- On failover, test primary, replica, proxy, and recovery paths—not just initial connection success.

A configuration that works in development may fail in production if SANs or CAs differ. Treat that as a deployment defect to fix, not a reason to downgrade security modes.

## 11. Passwords, Client Certificates, and Least Privilege

TLS protects only the **transport channel**. Protecting overall DB access requires adding:

1. **Secret management:** fetch usernames/passwords or tokens from a secret manager; control who can read them, maintain rotation, and never commit credentials to repositories.
2. **Least-privilege DB permissions:** read-only accounts need no `INSERT`/`UPDATE`/DDL rights; separate migration accounts from application accounts.
3. **Restricted network paths:** firewalls, network policies, service allowlists, and environment isolation; TLS does not replace segmentation.
4. **Client certificates in mTLS:** protect private keys, restrict read permissions, rotate before expiration. If the driver accepts client certificate/key files, follow its format and secret-provisioning rules.
5. **Auditing and log security:** never log raw JDBC URLs containing credentials, `Properties`, secrets, `ResultSet` contents, or SQL with sensitive values.
6. **Hardening the application host:** if an attacker controls a process authorized to read the DB, TLS does not prevent reading data from memory or exfiltrating via APIs.

### Never Pass Credentials in Public Connection Examples

Form to avoid:

```text
jdbc:postgresql://db.internal.example:5432/orders?user=app&password=secret
```

URLs containing secrets can be printed into startup logs, error messages, tracing, or config inspection tools. Instead, configure the connection pool with secrets injected via a secure mechanism, restrict configuration visibility, and avoid logging raw configuration.

## 12. Testing TLS Configuration Under Fail-Closed Principles

One successful `getConnection()` call is **not enough** to prove the driver is verifying the server. Beyond "happy path" tests, perform **negative tests** that the system must actively reject.

| Test case | Test condition | Expected result with full verification |
|---|---|---|
| 1. Valid certificate | Endpoint has trusted CA, SAN matches hostname, cert valid | Connects if DB auth/ACL is valid |
| 2. Untrusted CA | Server presents cert signed by CA not in trust store | **Reject connection** |
| 3. Hostname mismatch | Cert valid for a name different from connected hostname | **Reject connection** |
| 4. Expired certificate | Cert past validity window | **Reject connection** |
| 5. Missing intermediate or broken chain | Chain cannot build to an allowed trust anchor | **Reject connection** |
| 6. Server lacks TLS support | Accepts only unencrypted connections | **No fallback to plaintext** |
| 7. Cert changed after failover | New replica/proxy presents cert for another name | Reject until endpoint/cert is corrected |
| 8. Unreadable trust store | CA file or trust store has wrong path/permissions | Connection fails with config error |
| 9. Wrong credential with valid TLS | Right server, wrong password/DB user | TLS may complete, but **DB account authentication fails** |

Run these tests in environments **containing no real data** against authorized test endpoints. Do not attempt attacks against production servers.

### 12.1. Example JDBC Connection Probe

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DbConnectivityProbe {
    private DbConnectivityProbe() {}

    public static boolean canConnect(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return connection.isValid(5);
        }
    }
}
```

`Connection.isValid(5)` helps check whether a connection is still usable per the driver, but **does not prove** the driver enabled hostname verification. Combine it with inspecting configuration properties and negative tests with invalid certificates.

### 12.2. Confirming Encryption on the Database Side

Some DBMSs provide visibility into whether a DB session uses TLS. For instance, in PostgreSQL you can check:

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
```

When permitted and supported, `ssl = true` proves the current session uses SSL/TLS on the PostgreSQL side. However:

- This is **PostgreSQL-specific**, not standard SQL across all DBs.
- It **does not prove the client verified the hostname**: a client using TLS with trust-all can still report `ssl = true`.
- If connecting via a TLS-terminating proxy or pool/proxy, understand **which hop** `pg_stat_ssl` observes.
- For environments with different session inspection facilities, check the corresponding mechanism for that DBMS.

Therefore, thorough security verification must combine **client policy, server configuration, and fail-closed testing**; never rely solely on an `"SSL = true"` query.

## 13. Certificate Operations: Expiration, CA Rotation, and Connection Pools

Certificates have lifecycles. If an application is only tested on initial deployment day, an expiration or rotation event can break new physical connections:

```text
T0:  Pool holds valid previously opened connections
T1:  Server rotates certificate or CA
T2:  Old connections may keep serving if still session-valid
T3:  Pool opens a new connection -> starts TLS handshake
T4:  CA/SAN mismatch -> new connection is rejected
T5:  Application must switch to matching trust config/cert
```

This can create a situation where **some requests succeed while others fail** during transition if the pool has both old connections and new connection attempts. You need to:

- Track expiration dates of server certs, intermediate CAs, and client certs if using mTLS.
- Maintain a rotation procedure with an adequate trust-anchor transition window; avoid blocking all new connections simultaneously.
- Update trust stores/configurations via management systems and restart or recreate physical connections as needed, rather than assuming every pool hot-reloads certificates.
- Verify SANs for every endpoint after failover and per environment.
- Never downgrade `verify-full`/`VERIFY_IDENTITY` when rotation hits errors.
- Monitor connection-creation failure counts and pool wait times; set appropriate timeouts so verification failures do not hang requests indefinitely.

**Note on CA rotation:** if old and new CAs coexist during a transition window, the trust store may temporarily trust both under an approved plan. After migration, remove the retired CA to narrow the trust scope. Do not grow trust stores indefinitely for operational convenience.

## 14. Lost Connection Mid-Transaction: TLS Does Not Guarantee Atomicity

When a TLS link drops, JDBC typically throws `SQLException`. If the statement was a `SELECT`, the application can close the failed connection and consider re-reading. With data-modifying statements, especially during `commit()`, the state can be **indeterminate**.

```text
Application              Database
  |  UPDATE orders ...     |
  |----------------------->|
  |  COMMIT                |
  |----------------------->|
  |               DB may have committed
  X  TLS/Network dropped before receiving response
  |
Application cannot conclude with certainty it rolled back.
```

Do not blindly retry operations like creating orders, debiting balances, or granting permissions just because the driver reported a connection error. Depending on the business logic, use **idempotency keys**, unique constraints, business transaction logs, and post-recovery reconciliation.

If the driver reports a broken connection mid-transaction, do not return that connection to the pool as healthy. The pool/transaction manager must discard or reset it properly; attempting `rollback()` may fail once the channel is lost.

Specifically, TLS does not prevent deadlocks, lost updates, incorrect isolation levels, or SQL injection. It protects the **transport channel to a verified endpoint**, not a business transaction-guarantee protocol.

## 15. Configuration Errors and Safe Diagnostics

| Symptom | Causes to check | Remediation |
|---|---|---|
| `PKIX path building failed` or trust chain error | Trust store missing CA, intermediate, or wrong trust store | Add right CA through provisioning flow, verify chain; never enable trust-all |
| Hostname mismatch / certificate name error | URL uses alias/IP outside certificate SAN | Fix hostname or issue cert covering valid name |
| Cert expired / not yet valid | Certificate expired or system clock skewed | Renew cert, check system time |
| TLS fails only in production | CA, SAN, proxy, ciphers, or driver version differs from test | Compare configs/versions and test production endpoint in an authorized way |
| Some pooled connections succeed, others fail | Cert/trust store rotation or inconsistent HA endpoints | Inspect individual physical connections and rotation rollout |
| Valid TLS config but login fails | Username/password, DB privileges, or auth policy | Fix authentication/authorization, leave TLS intact |
| TLS handshake succeeds yet `SELECT` rejected | Missing table/schema privilege | Adjust least privilege or query, never disable cert checks |
| Timeout after security config change | Handshake, DNS, firewall, or pool wait | Break down timeout by phase and monitor connections |
| Configured `trustServerCertificate=true` "to make it work" | Skipping server cert verification | Switch to valid cert/CA/hostname and remove bypass |

### Log Enough to Debug Without Logging Secrets

A diagnostic event might record:

```text
jdbc.connection.failure
    operation=orders.read-list
    tlsPolicy=SERVER_IDENTITY_REQUIRED
    driverFamily=postgresql
    phase=CONNECT_OR_TLS_HANDSHAKE
    sqlState=UNAVAILABLE
    vendorCode=0
    outcome=CONNECTION_REJECTED
```

These values are **illustrative** and must come from controlled operational metadata. `SQLState`, vendor error code, exception type, and TLS policy status aid investigation. Never log:

- Passwords, tokens, private keys, or trust store/key store contents.
- JDBC URLs containing credentials or raw `Properties` values.
- SQL with interpolated parameters, customer records, or `ResultSet` data.
- Verbatim `SQLException.getMessage()` if it may contain URLs, internal names, parameters, or sensitive info.

Driver/TLS stack logging can be restricted in production environments. Handshake debug mode or overly verbose tracing can expose connection metadata, add load, and should require separate authorization if enabled during testing.

## 16. Practice Labs and Completion Criteria

### Lab A — Configuring JDBC with Server Verification

1. Prepare a test DB, a server certificate with a SAN matching the hostname, and a CA trusted by the driver.
2. For PostgreSQL, configure `sslmode=verify-full` and an appropriate `sslrootcert`; or for MySQL, use `sslMode=VERIFY_IDENTITY` and a trust store.
3. Open a connection via driver/`DataSource`, execute a simple `SELECT` using `PreparedStatement`, and read results with `ResultSet`.
4. Verify no credentials appear in source code, URLs, logs, or publicly visible configuration.
5. If the DB exposes TLS session status, inspect the encrypted session; distinguish that result from client-side hostname verification.

### Lab B — Tests That Must Fail

1. Have the test DB present a certificate signed by a CA **not in the trust store**. Expect connection rejection.
2. Connect using a hostname not in the SAN while the CA remains valid. Expect rejection.
3. Test an expired certificate or invalid chain in the test environment. Expect rejection.
4. Test an endpoint without TLS support. In TLS-required mode, it must not silently fall back to plaintext.
5. If any test above still succeeds, check whether the driver is using `require`/`REQUIRED`/trust-all or `trustServerCertificate=true`.

### Lab C — Proxy, Failover, and Operations

1. Diagram every hop from the JVM to the proxy and from the proxy to the DB. Document hostnames, where TLS terminates, and who verifies certificates on each hop.
2. Simulate failover to a replica with a different SAN certificate; connection must succeed **only when** hostname/trust policy is valid.
3. Replace the trust store in the test environment and observe the connection pool: how do existing vs. new connections behave?
4. Simulate a connection drop during a non-critical transaction; verify the service layer does not assume `SQLException` means rollback completed.
5. Inspect driver/pool/APM logs to ensure no passwords, keys, credential-bearing URLs, or query contents are exposed.

### Self-Assessment Questions

- Why is a TLS connection that encrypts traffic yet **skips** certificate checks still exposed to imposter servers?
- How does CA checking differ from hostname/SAN checking?
- In pgJDBC, when DB identity verification is mandatory, why is `verify-full` preferred over `require`?
- Under what condition does MySQL's `sslMode=VERIFY_CA` differ from `VERIFY_IDENTITY`?
- Does SQL Server's `encrypt=true;trustServerCertificate=true` satisfy full server verification requirements?
- With a TLS-terminating proxy, is the application connection already protected end-to-end to the DB?
- Why are `SELECT 1` and `Connection.isValid()` insufficient to prove hostname verification?
- When a server certificate expires, should it be fixed by disabling hostname verification?
- If the connection drops right during `commit()`, why can't you automatically conclude it rolled back?

### Key Takeaway

**Securing JDBC network access requires both TLS and verifying the right server.** Never confuse encryption with authentication: the client must trust the right CA, verify hostname/SAN, and reject any invalid certificate or endpoint. Across popular drivers, the starting point is `sslmode=verify-full` (PostgreSQL), `sslMode=VERIFY_IDENTITY` (MySQL), or `encrypt=true` with `trustServerCertificate=false` (SQL Server) per the appropriate driver version. Enforce the policy where physical connections are created (`DataSource`/pool), test fail-closed behavior, protect credentials and proxy/replica hops, manage certificate lifecycles, and continue using `PreparedStatement`, least privilege, and proper transactions. TLS secures the **transport channel to a verified endpoint**; it does not replace SQL safety or guarantee commit outcomes.
