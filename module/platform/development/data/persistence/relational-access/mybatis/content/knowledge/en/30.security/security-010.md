# Managing Connection Credentials and Transport Encryption

MyBatis uses JDBC connections supplied by a `DataSource`. Therefore, usernames, passwords, database addresses, and TLS configuration must be managed at the connection creation boundary rather than scattered across mappers or SQL.

A secured connection must answer two questions simultaneously: where does the application obtain credentials, and how does it verify it is talking to the right server over a protected transport channel? Keeping passwords out of source code alone, or enabling a single flag named `ssl`, is not enough to conclude both requirements are satisfied.

## 1. Identify where responsibility lies

```text
Secret source and deployment config
                |
                v
      DataSource / connection pool
                |
                v
            JDBC driver
                |
                | TLS and database authentication
                v
          Database or proxy
                ^
                |
        Connection used by MyBatis
```

In Spring Boot applications, the datasource is typically configured at the application layer and handed to MyBatis. Do not create a second pool inside MyBatis config just to repeat the same connection details.

In standalone MyBatis, `Environment` and the datasource are the relevant place. Mapper XML should contain only SQL logic and mappings; never embed passwords, private keys, or connection credentials.

## 2. Classify connection information

| Information | How to treat it |
|---|---|
| Database password | Authentication secret |
| Short-lived access token | Secret with expiration and refresh lifecycle |
| Client private key | Secret requiring strict read and usage controls |
| Trust bundle or CA certificate | Usually does not require secrecy like a private key, but integrity must be protected |
| JDBC URL | May reveal topology, database names, and even secrets if misconfigured |
| Username | Can be sensitive operational info; do not publish freely |
| Hostname, schema | Not a password itself, yet can disclose system structure |

Never treat an entire URL as safe to log. Some setups place usernames, passwords, tokens, or security parameters in the URL query string. An error message seemingly containing only a "connection address" could then leak secrets.

## 3. Never store real passwords in source code

Example to avoid:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.example.internal:5432/app
    username: app_runtime
    password: REAL_PASSWORD_HERE
```

The placeholder string is not a real password, yet organizing config this way easily leads to committing credentials, baking them into images/artifacts, or sharing them in config snapshots.

Secret sources can include:

- Deployment platform secret manager.
- A mounted file with restricted read permissions.
- Workload identity or database-provider token mechanisms.
- Environment variables injected by the deployment platform within appropriate scope.

Choice depends on the environment. Environment variables are a mechanism for passing secrets into a process, not an encryption mechanism; they can still appear in admin tools, dumps, or diagnostic scripts if uncontrolled.

Likewise, encoding a password in Base64 or an "encrypted" string with the decryption key sitting right next to the config does not establish a trustworthy security boundary.

## 4. Missing secret configuration should fail clearly

Never fall back to a default password like:

```text
If APP_DB_PASSWORD is missing, use a default password.
```

That easily causes new environments to silently connect with an unintended account or secret. For applications requiring a database, missing mandatory config should cause datasource initialization to fail diagnosably without printing secret values.

Safer details to record include:

```text
component=database
reason=missing_required_credential
configurationKey=APP_DB_PASSWORD
```

Never log the key's value, dump the full environment, or print the entire datasource config object when startup fails.

## 5. TLS must protect both transport and server identity

Core requirements include:

1. Data is encrypted across the network leg needing protection.
2. The server certificate is verified against a configured trust source.
3. The connected hostname matches the identity in the certificate.
4. When any requirement fails, the connection is rejected per policy rather than silently downgrading to an unprotected connection.

Encrypting without verifying server identity can allow the application to establish an encrypted channel to an unintended endpoint. Therefore, verify the driver's exact verification mode.

Option names such as `ssl`, `sslmode`, `sslMode`, `encrypt`, or trust properties do not carry identical meanings across every JDBC driver. Always check the exact driver and version in use instead of copying parameters from another database.

## 6. Spring Boot example with PostgreSQL JDBC

The following example illustrates a datasource using PostgreSQL JDBC, requiring `verify-full` mode and supplying a CA certificate via a deployment-provided path:

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://${APP_DB_HOST}:${APP_DB_PORT:5432}/${APP_DB_NAME}"
    username: ${APP_DB_USERNAME}
    password: ${APP_DB_PASSWORD}
    hikari:
      data-source-properties:
        sslmode: verify-full
        sslrootcert: ${APP_DB_CA_CERT_PATH}
```

The placeholders here belong to Spring configuration resolution, not MyBatis SQL text substitution `${...}`.

Assumptions to verify when applying:

- The application actually uses Hikari and configures the datasource from these properties.
- The PostgreSQL JDBC driver receives `sslmode` and `sslrootcert` as expected.
- The CA file exists in the runtime environment, has proper read permissions, and cannot be tampered with.
- The host in the URL matches the identity issued in the certificate.
- The database or proxy supports TLS under system policy.

Do not simultaneously place the same TLS option in the URL and in another driver properties block with conflicting values. Precedence rules depend on driver/config behavior and easily confuse readers about the actual mode. Keep one clear config source while ensuring URLs contain no parameters weakening security requirements.

This example is specific to PostgreSQL JDBC. Never swap the URL prefix to another database while keeping the same properties and assuming identical behavior.

## 7. Never use verification-disabling options to fix certificate errors

When TLS connections fail, common causes to check include:

- The needed CA is not yet in the trust source.
- The server certificate chain is incomplete.
- The certificate is expired or not yet valid.
- The hostname does not match the certificate.
- The application is connecting to the wrong endpoint or proxy.
- The driver uses a different trust source than the one the administrator updated.

Fix the underlying cause. Never switch to accepting all certificates or skipping hostname verification merely to make the connection succeed.

With PostgreSQL JDBC, distinguish a mode that merely requires TLS transport from a mode performing full verification such as `verify-full`; never treat them as equivalent contracts. For other drivers, find the corresponding identity-verification mode in their documentation.

Also never assume installing a CA into the Java truststore works for every driver configuration. A driver or TLS mode may use a separate CA file or custom truststore. Identify the real trust source explicitly.

## 8. Hostnames, IPs, and endpoints must align

If a certificate is issued for a DNS name, switching the URL to an IP address "for convenience" can cause identity verification to fail unless the certificate also lists that IP identity.

In environments with load balancers or proxies:

```text
Application -- TLS leg 1 --> Proxy -- TLS leg 2 --> Database
```

Identify which party terminates TLS and what each leg requires. TLS from application to proxy does not prove the leg from proxy to database is also encrypted and verified under the same policy.

Private networks, VPNs, or colocation in the same datacenter may be additional defense layers, yet do not replace explicitly verifying the TLS state of the database connection the application actually uses.

## 9. Client certificate authentication when required

Some environments use client certificates or mTLS instead of, or combined with, passwords. Additional items to manage include:

- Client certificate and its expiration.
- Corresponding private key.
- File access permissions or key-usage mechanism.
- Mapping certificate identity to the database account.
- Revocation and renewal when needed.

Private keys must never be placed in repositories or logs. If keys are mounted into containers or hosts, restrict who can read or copy them.

Property names, key formats, and key password requirements depend on the driver. Never treat mTLS config as a single generic line applicable to every datasource.

## 10. Application accounts should not be administrative accounts

Well-protected credentials can still cause severe impact if the account holds privileges beyond its needs.

Separate roles where appropriate:

| Role | Typical scope |
|---|---|
| Runtime application | Read/write data per application needs |
| Migration | Schema change privileges granted per deployment workflow |
| Read-only reporting | Access to required tables/views |
| Generator or dev tools | Metadata privileges and matching schema scope |

Never share an administrative account across the web application, migrations, and code generators merely to minimize configuration entries.

A transaction marked `readOnly` in Spring does not turn a database account into a read-only account. When a database-level privilege boundary is required, configure appropriate roles and permissions.

## 11. Connection pools change how rotation works

Pools keep physical connections open for reuse. Passwords or tokens are typically used when establishing a new connection, not on every mapper invocation.

Therefore, when rotating secrets:

- Existing open connections may keep running depending on database behavior.
- New connections may fail if the application still holds the old secret.
- Updating an external environment variable alone does not ensure a running datasource re-reads it.
- Replacing a certificate file does not ensure existing open connections re-handshake.

Use refresh mechanisms genuinely supported by the datasource/platform, or replace datasources / perform planned rolling restarts. Never assume a setter, file mount update, or config refresh event switches the entire pool cleanly at the same moment.

## 12. A credential rotation sequence

A workflow might include:

1. Provision the new credential or identity via supported database mechanisms.
2. Grant proper privileges and verify connectivity using the new config.
3. Update the application's secret source.
4. Gradually refresh instances or datasources via tested mechanisms.
5. Verify new connections and core business flows succeed.
6. Confirm background jobs, operational tools, and related consumers switched over.
7. Revoke the old credential per schedule.

Depending on the database, dual accounts or grace-period mechanisms allow transitioning secrets without halting the entire system. Never assume changing a password automatically terminates old sessions or automatically provides a safe overlap window.

When using short-lived tokens, understand when the driver/pool requests a new token and how it refreshes before opening connections. Never put a token into static config and treat it as a long-lived password.

## 13. Rotating CAs or certificates needs a compatibility phase

Replacing the server certificate can break all new connections if the application does not yet trust the new CA.

A transition usually requires:

```text
Application trusts CA bundle covering transition phase
                    |
                    v
Server or proxy switches to new certificate
                    |
                    v
Verify all clients connect cleanly with new config
                    |
                    v
Remove old trust anchor per schedule
```

Details must follow your PKI and platform policies. Never disable certificate checks during rotation to "avoid temporary errors".

Inventory infrequent clients too: scheduled jobs, helper services, migration tools, and disaster-recovery environments. A web app switching cleanly does not prove the entire ecosystem is ready to drop the old CA.

## 14. Verify TLS on real connections

Checking config files is necessary but insufficient. Verify a connection obtained from the exact datasource the application uses.

On PostgreSQL with appropriate permissions, you can inspect TLS info for the current session with a query like:

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid()
```

The query must run on the exact connection being observed. An admin tool connecting over TLS does not prove the application's datasource also uses TLS.

The result shows transport state and details for that session; it does not prove the client checked hostname or used the right trust source. To verify verification policies, add intentional negative tests in a controlled test environment.

If your database or managed service provides another observation mechanism, use it and distinguish clearly between what it proves and what remains unobserved on the client side.

## 15. Connection testing must include rejected cases

A meaningful config test suite includes:

| Scenario | Expected |
|---|---|
| Valid certificate, matching host and CA | Connection succeeds |
| Untrusted CA | Connection rejected |
| Hostname mismatch against certificate | Connection rejected |
| Expired certificate per verification policy | Connection rejected |
| Endpoint fails required TLS | Connection rejected |
| Wrong credential | Connection fails; output does not leak credential |
| Missing secret source | Initialization fails per contract |
| Post-rotation | New connections and mapper operations succeed |

Invalid-certificate tests must run in controlled test environments. Never alter a production endpoint to simulate a fault.

Never treat "can connect" as sufficient testing. A configuration disabling all verification also passes the happy path while completely failing server authentication.

## 16. Logs, exceptions, and diagnostics are also secret paths

Places prone to accidentally exposing info include:

- Verbose datasource or pool startup logs.
- Exceptions containing JDBC URLs or driver properties.
- Endpoints exposing configuration or environment info.
- Heap dumps, support bundles, or process snapshots.
- Deployment scripts printing all environment variables.
- Build pipelines logging commands carrying credentials.

Select output using an allowlist of safe fields, such as driver type, fixed datasource label, and classified error code. Never serialize the entire config and mask only a property named `password`; tokens or secrets may sit elsewhere.

Client responses must never return raw stack traces, URLs, usernames, or internal certificate info. Operational systems may retain necessary diagnostics within proper access bounds, while still avoiding storing secrets.

## 17. TLS does not replace data and query policies

A protected transport channel does not automatically do any of the following:

- Prevent SQL injection if the application concatenates data into `${...}`.
- Check whether the caller has permission to read a record.
- Mask sensitive parameters in MyBatis or JDBC logs.
- Encrypt copies of data on disk, in backups, or in export files.
- Restrict overly broad privileges on the database account.

Each layer must be designed for the application's requirements. With MyBatis, continue binding values, keeping query scopes explicit, and logging only needed metadata.

## 18. Do not confuse timeouts with transport security settings

When connections fail, distinguish:

| Timeout type | Typical scope |
|---|---|
| Pool wait timeout | Pool could not supply a connection within the allotted time |
| Driver connect timeout | Establishing network connection and driver-related steps |
| Socket/read timeout | Waiting for data on an established connection |
| Query/statement timeout | Limiting statement execution or wait duration per mechanism |

Increasing timeouts will not fix an untrusted CA or hostname mismatch. Disabling TLS verification to turn health checks green also does not properly fix a certificate configuration error.

When diagnosing, classify connection, TLS, auth, pool, and SQL errors first, then fix the right layer. Never log passwords just to prove they were loaded.

## 19. Checklist for a MyBatis application

- Datasource has one clear configuration source used consistently by MyBatis.
- Secrets never reside in source code, artifacts, or logged URLs.
- Missing required config never falls back to default credentials.
- Driver is configured to require TLS and verify server identity per policy.
- Trust sources, certificates, and hostnames are managed intentionally.
- Certificate checks are never disabled when deployment errors occur.
- Runtime account holds privileges matching application functionality.
- Rotation accounts for secrets, certificates, connection pools, and all related clients.
- Tests cover both happy paths and cases that must be rejected.
- Connection observability never creates credential copies in logs or support tools.

Securing MyBatis connections starts at datasource and driver configuration and continues across the full deployment lifecycle. When secret sources, server identity, and connection refresh mechanics are clearly defined, the application can use JDBC consistently without embedding connection-security logic inside individual mappers.