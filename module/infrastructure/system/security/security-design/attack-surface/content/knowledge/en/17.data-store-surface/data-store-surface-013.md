# Database driver

## Lesson Objectives

After this lesson, you will be able to explain the role of database drivers in the connection path from applications to database management systems; identify trust boundaries across applications, ORMs, drivers, native libraries, and database servers; assess risks from connection strings, TLS, credentials, query construction, connection pools, and plugins; and design secure driver management and connection configuration. You will also know how to inventory driver versions and provenance, inspect runtime behavior, monitor connection failures, and test within an approved scope.

## 1. What is a database driver?

A **database driver** is a library or software component enabling an application to communicate with a database via a specific protocol or API. Drivers typically handle network connections, authentication, encryption, serialization/deserialization, sending statements, receiving results, and managing portions of session state.

Drivers come in many forms:

- JDBC drivers for Java applications.
- ODBC drivers for applications using Open Database Connectivity.
- Native drivers or client libraries published by database vendors.
- Pure-language drivers such as Python DB-API drivers, Node.js drivers, Go `database/sql` drivers, or .NET providers.
- Adapters used by ORMs or frameworks to connect to specific engines.
- Connectors for data warehouses, distributed SQL, cloud databases, or wire-compatible services.

Drivers belong to the attack surface because they parse network data and usually execute with the application's privileges. A parser flaw, certificate verification bug, unsafe connection string handling, or compromised dependency can impact every application using that driver.

## 2. Where drivers sit in the database access flow

A typical flow includes the application, ORM/query builder, driver, TLS/network layer, and database server.

```mermaid
flowchart LR
    A[Application] --> B[ORM / query builder]
    B --> C[Database driver]
    C --> D[Connection pool]
    D --> E[TLS / network protocol]
    E --> F[Database server]
    F --> G[Result / error response]
    G --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

Each layer holds distinct responsibilities:

- **Application:** determines business logic, user identity, tenant, and authorized data.
- **ORM/query builder:** maps objects and builds SQL or queries via APIs.
- **Driver:** implements the database wire protocol, transmits statements, handles data types, and surfaces errors.
- **Connection pool:** reuses connections and manages counts, wait times, and session lifecycles.
- **TLS/network:** protects transport and verifies endpoints per configuration.
- **Database server:** authenticates principals, enforces authorization, and executes queries.

Never assume an ORM makes all queries safe automatically. ORMs provide parameter binding, yet applications can still use raw SQL or string concatenation. Likewise, driver TLS support does not mean TLS verification is properly enabled.

## 3. Database driver inventory

The inventory must track which drivers are used, where, which versions, who owns them, and which databases they reach.

| Field | Details to Record |
|---|---|
| Driver ID | Stable identifier of the driver/dependency |
| Driver name | Package, provider, or native client name |
| Database engine | PostgreSQL, MySQL, SQL Server, Oracle, MongoDB, or other engine |
| Runtime/framework | Java/JDBC, Python, Node.js, Go, .NET, PHP, Ruby, or other runtime |
| Version | Deployed version and supported range |
| Source | Registry, repository, vendor, or package mirror |
| Artifact identity | Package coordinates, checksum, signature, or image digest |
| Dependency path | Direct, transitive, ORM, plugin, or native library |
| Connection target | Database endpoint, cluster, region, and environment |
| Authentication | Password, IAM/workload identity, certificate, or plugin |
| TLS configuration | Mode, CA bundle, hostname verification, and client certificate |
| Privilege | Database principal and effective permissions |
| Owner | Accountable application/platform team |
| Lifecycle | Update date, support status, CVEs, and replacement plan |

Discovery sources include package manifests, lockfiles, SBOMs, build artifacts, container images, application configs, runtime process inventories, dependency scanners, and vendor docs. Inventory native libraries that drivers depend on as well; reading package manifests alone may miss libraries loaded at runtime.

## 4. Trust boundaries and driver risks

Drivers accept data from both applications and database servers, and may load additional code or configs. Evaluate these boundaries:

- Applications pass SQL, parameters, and connection options to the driver.
- Drivers read hostnames, ports, certificates, credentials, and plugin options from configs.
- Drivers resolve DNS and open sockets to database endpoints.
- The TLS layer verifies server certificates and optionally presents client certificates.
- Drivers parse packets, metadata, data types, and error responses from the server.
- Drivers may load native libraries, authentication plugins, or custom socket factories.
- Connection pools reuse sessions and state across requests.

Typical risks:

- Outdated drivers with parser, authentication bypass, or denial-of-service vulnerabilities.
- TLS verification disabled or configured with untrusted CA bundles.
- Connection strings tampered with to switch hosts, toggle dangerous options, or load unexpected plugins.
- Credentials leaked via configs, logs, exceptions, or process arguments.
- Concatenated queries causing SQL injection.
- Connection pools retaining session state or tenant context from prior requests.
- Drivers receiving malformed responses and exhausting memory/CPU.
- Driver dependencies or artifacts swapped during build.

## 5. Connection strings and connection options

Connection strings or DSNs typically contain hostname, port, database name, username, authentication mode, TLS options, timeouts, failover settings, and driver-specific options.

General structure example:

```text
database://db.internal.example:5432/orders?sslmode=verify-full&connect_timeout=5
```

This example illustrates representation only; syntax and option names vary by driver. Never put passwords, tokens, or private keys directly in examples, URLs, or logs.

### 5.1. Specifying Endpoints Safely

Treat connection targets as high-trust configuration:

- Permit only approved hostnames, ports, and databases/services.
- Prevent end users from supplying arbitrary connection strings to backends with internal network access.
- Govern DNS, failover hosts, and endpoint discovery per policy.
- Separate production, staging, and development using distinct configs and credentials.
- Disallow options choosing arbitrary files, sockets, plugins, or classes unless required.
- Bound redirects/failover and verify new endpoint identities.

A "test database connection" or "import from database URL" feature can become an SSRF vector if users control host/port. Enforce destination allowlists and egress policies at connection time, not merely string validation when saving.

### 5.2. Options and Parsers

Drivers support varying aliases and options by platform. When parsing DSNs, use the driver's standard API rather than concatenating strings. Define handling for special characters, encoding, duplicate options, and precedence among DSNs, environment variables, config files, and code.

Never let clients control options governing TLS verification, authentication plugins, file paths, socket factories, or trust stores without explicit review. Unknown options may be ignored silently; fail explicitly when critical security options are unsupported.

### 5.3. Configuration and Secret Management

Separate connection metadata from secrets. Hostnames, ports, and database names can reside in managed configs; passwords, tokens, client private keys, and other secrets must come from a secret manager or workload identity.

Never store secrets in:

- Source code, repositories, or committed `.env` files.
- Container images, build artifacts, or packages.
- URLs/connection strings printed to logs or telemetry.
- Command lines or process arguments visible in process listings.
- Error messages, support bundles, or crash dumps.
- Unprotected notebooks, sample configs, or internal docs.

Secrets need owners, scopes, rotation, and revocation procedures. Upon credential rotation, ensure pools and workers stop using old credentials within allowed timeframes.

## 6. TLS and database server verification

Drivers must protect data in transit and verify they are talking to the intended database endpoint. Enabling encryption without checking server identity can still allow connections to an impersonating endpoint.

Items to verify:

- TLS enabled for production connections.
- Driver verifies the certificate chain against a managed CA/trust store.
- Hostname verification enabled and matches the connected hostname.
- CA bundles cannot be replaced via files or paths controlled by untrusted users.
- Client certificates/private keys protected when using mTLS.
- Protocols and ciphers comply with organizational baselines.
- Certificate rotation and CA rollovers create no verification gaps.
- No silent fallback to plaintext when TLS handshakes fail.

### 6.1. TLS Modes

Drivers expose varied modes—from unencrypted, to encrypted without hostname verification, to full CA and hostname verification. Option names differ across drivers; read documentation for the exact version in use and verify effective configuration.

Never assume options named `require`, `ssl=true`, or similar enforce full certificate validation. Some drivers separate encryption from certificate verification. Choose full chain-and-hostname verification modes for production, or the vendor's equivalent.

### 6.2. CA Bundles and Trust Stores

Trust stores need trusted sources, owners, and update procedures. Avoid disabling verification to bypass certificate errors or dumping every available CA into the trust store. When using private CAs, scope trust anchors by database environment and restrict permissions to modify bundles.

### 6.3. Client Certificates and mTLS

If the database requires client certificates, drivers must access private keys securely. Never copy keys into source trees or images. Map client certificates to database principals and verify privileges on the server; a successful TLS handshake alone does not authorize data access.

## 7. Authentication and credential handling

Drivers may support passwords, certificates, cloud IAM tokens, Kerberos, OAuth, or authentication plugins. Each mechanism has distinct lifecycles and trust scopes.

Principles:

- Prefer workload identities or short-lived credentials where supported.
- Issue distinct principals per service, job, and environment.
- Scope database grants to required schemas, tables, and operations.
- Never use database superuser accounts for normal applications.
- Never share a credential across applications lacking a shared owner.
- Refresh tokens promptly and handle expiration safely.
- Rotate and revoke credentials upon suspected leakage.
- Audit authentication successes/failures and mapped principals.

### 7.1. Authentication Plugins

Some drivers dynamically load plugins to handle authentication. Plugins can be native code or runtime modules executing inside the application process. Allow plugins strictly from trusted sources, pin versions, check signatures/checksums, and limit secret access.

Never let untrusted connection strings specify arbitrary plugin paths, class names, or native libraries. This creates an arbitrary code execution path inside a process holding database and OS privileges.

## 8. SQL parameterization and query construction

Drivers provide prepared statements or parameter binding to separate SQL structure from data values. This is a primary defense against SQL injection.

Safe example using a common placeholder style:

```python
cursor.execute(
    "SELECT id, status FROM orders WHERE customer_id = %s AND order_id = %s",
    (customer_id, order_id),
)
```

Placeholders and binding syntax depend on the driver. Use the library's official API rather than custom escaping via quote replacement or string concatenation.

### 8.1. Parameters Are for Values Only

Parameter binding applies to literals/values, not table names, column names, schemas, sort directions, or SQL keywords. When identifiers must be dynamic, use predefined allowlists and driver/database identifier quoting APIs.

Example selecting a sort column:

```python
allowed_sort_columns = {"created_at", "total_amount", "status"}
sort_column = requested_sort if requested_sort in allowed_sort_columns else "created_at"
query = f"SELECT id, status FROM orders ORDER BY {quote_identifier(sort_column)}"
cursor.execute(query)
```

Here `quote_identifier` represents the database/driver's proper identifier quoting helper; never build one by concatenating quotes manually. The allowlist remains the primary control.

### 8.2. Raw SQL and ORM Escape Hatches

ORMs support parameterized queries, yet raw SQL APIs, dynamic query builders, and stored procedure calls still require review. Search for string concatenation, SQL templates, `executeRaw`, `queryRaw`, string interpolation, and dynamic identifier construction.

Stored procedures are not automatically immune to SQL injection if they assemble unsafe dynamic SQL internally. Inspect both application code and database routines.

### 8.3. Multi-Tenant Query Context

Parameterization stops data from turning into SQL syntax; it does not ensure users read only their own tenant's data. Verify tenant IDs and row-level access from authenticated identity. Never trust client-supplied tenant IDs without checking membership and rights.

## 9. Connection pools and session state

Connection pools keep open database connections for reuse, cutting handshake and auth overhead. However, connections reused across requests can retain state from prior requests unless properly reset.

Session-scoped state can include:

- Uncommitted or unrolled-back transactions.
- Session variables, current schema/search path, or current role.
- Temporary tables, prepared statements, and cursors.
- Isolation levels, timezones, or query settings.
- Tenant contexts or row-level security settings.
- Advisory locks or session locks.

Risks:

- Tenant A's request leaves a session variable behind, and Tenant B's request receives that connection.
- Failed transactions remain unrolled-back, holding locks or uncommitted state.
- Pools reuse connections closed or expired by the database.
- Credential rotation does not update pooled connections.
- Oversized pools exhaust database connections; undersized pools cause queuing and timeouts.

### 9.1. Resetting Session State

Pool designs must reset connections upon return or before lending to a new request. Reset mechanisms vary by driver and database and may involve rolling back transactions, resetting roles/session settings, dropping temporary state, and validating connection health.

Do not assume calling `close()` closes the socket when the API actually returns the connection to a pool. Read pool/driver documentation and verify behavior. If the app sets tenant context in session state, ensure context is reset on every checkout and never skipped on exceptions.

### 9.2. Pool Sizing and Timeouts

Size pools relative to instance counts, worker counts, and the database's connection budget. Set proper connection timeouts, acquisition timeouts, idle timeouts, max lifetimes, and statement timeouts. Avoid infinite retries when databases are overloaded, as this amplifies incidents.

Pool metrics should track active/idle connections, waiters, acquisition latency, timeouts, validation failures, connection churn, and reconnect counts.

## 10. Driver protocol parsing and data handling

Drivers parse packets, rows, column metadata, binary/text values, and server error responses. While the database server is usually a trusted component, drivers must still handle responses from configured endpoints, proxies, replicas, or misbehaving/misconfigured servers safely.

Risks can include:

- Parser bugs or memory corruption in native clients.
- Oversized responses exhausting memory.
- Invalid types or encodings causing errors or misinterpretation.
- Error packets containing sensitive payloads logged verbatim.
- Compression or protocol extensions imposing heavy CPU/memory costs.
- Deserialization of custom types or plugins executing unsafe logic.

Mitigations:

- Use supported drivers and native clients with current security patches.
- Bound response sizes, query times, and memory in the app/database where possible.
- Disable custom deserializers or extensions from untrusted sources.
- Validate encodings, timezones, and data types at application boundaries.
- Handle exceptions safely without exposing stack traces or connection secrets to end users.
- Run workloads processing untrusted data with sandboxing/least privilege.

## 11. Failover, replicas, and endpoint discovery

Drivers or frameworks may support multi-host lists, read replicas, failover, load balancing, or service discovery. When connections move to another endpoint, applications must confirm the new target lies inside the approved trust boundary.

Check:

- Are host/cluster lists managed from trusted sources?
- How are DNS SRV or discovery records authenticated and monitored?
- Does failover preserve proper TLS hostname verification?
- Do read replicas share equivalent data classification and policies?
- Are credentials sent to every host in the list?
- Does the driver retry write operations after dropped connections?
- Can the application distinguish failures before versus after transaction commit?

Retrying a write when commit outcome is unknown can duplicate side effects or corrupt consistency. Use idempotency keys, transaction strategies, and business-appropriate handling of indeterminate commit states.

## 12. Driver dependencies and software supply chain

Database drivers are direct or transitive dependencies. One ORM can pull in drivers, native bindings, TLS libraries, compression libraries, and authentication modules. A flaw in any transitive dependency can affect many applications.

Supply-chain controls:

- Pull packages from approved registries/repositories.
- Pin versions and lock dependency graphs for reproducible builds.
- Verify checksums/signatures or provenance where supported by the ecosystem.
- Scan CVEs and monitor vendor/maintainer advisories.
- Review licenses, maintainer health, and release histories.
- Prefer supported versions receiving security patches.
- Separate package publishing rights from dependency approval rights.
- Never download driver binaries from arbitrary URLs at application runtime.
- Generate SBOMs linking driver versions to released artifacts/container images.

### 12.1. Native Libraries and Platform-Specific Artifacts

A driver package may pull different binaries depending on OS, CPU architecture, or runtime. Verify the exact artifacts deployed in production, not solely package versions in lockfiles. For native clients, verify binary provenance, checksums, signatures, and update workflows.

### 12.2. Version Support and CVEs

Look beyond raw CVE counts. Check whether the driver remains maintainer-supported, matches the database engine version, and whether patches change runtime behavior. If unable to upgrade immediately, document exposure, vendor workarounds, owners, and exception expiration dates.

## 13. Driver configuration and secret rotation

Driver configurations often span layers: code, environment variables, files, secret managers, ORM settings, pool configs, and runtime flags. When multiple sources exist, define clear precedence.

Principles:

- Maintain one canonical configuration source per environment.
- Validate hostnames, ports, TLS modes, timeouts, and authentication modes at startup.
- Fail startup if required security settings are missing or downgraded out of policy.
- Prevent uncontrolled environment overrides from disabling TLS or redirecting database hosts.
- Keep secrets separate from non-secret configs.
- Rotation must update secret sources, connection pools, and running workers.
- Plan old/new credential overlap if supported by the database.
- Audit config changes and secret reads.

Never log full DSNs for debugging. When observability is required, log allowlisted fields such as driver name/version, normalized host, logical database name, TLS mode, and error codes; omit usernames unless needed and always mask passwords/tokens/private keys.

## 14. Timeouts, retries, and resource limits

Drivers and pools expose several distinct timeouts:

- DNS resolution timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Authentication timeout.
- Connection acquisition timeout.
- Query/statement timeout.
- Socket read/write timeout.
- Idle timeout and max connection lifetime.

Never confuse connect timeout with query timeout. A successfully connected query can still run indefinitely and exhaust resources. Coordinate timeouts across application, driver, proxy, and database so requests canceled at one layer do not keep running at another.

Retries require caps, backoff, and jitter. Never retry authentication or syntax errors as transient network faults. For writes, check idempotency and commit state before retrying.

## 15. Driver logging and observability

Telemetry tracks driver versions, connection health, and protocol errors without leaking data.

Useful fields:

- Driver name/version and runtime version.
- Logical database/service ID and environment.
- Connection attempts/successes/failures, TLS mode, and authentication method.
- Error codes/SQLSTATE, timeout categories, and retry counts.
- Pool active/idle/waiter metrics and connection latency.
- Query duration, affected rows, or query fingerprints per policy.
- Reconnect, failover, and endpoint change events.
- Certificate/hostname validation failures.
- Dependency advisories and artifact identities.

Never log query literals, result sets, passwords, tokens, private keys, or full connection strings without an explicit need and separate controls. Driver error messages may include hostnames, usernames, SQL text, or internal paths; redact before sending to clients, logs, or external monitoring.

## 16. Common misconceptions

- **"Using an ORM prevents SQL injection."** Raw queries and dynamic identifiers can still be vulnerable.
- **"Enabling TLS means the server is verified."** Chain and hostname verification are required, not encryption alone.
- **"Connection strings are ordinary configuration."** They can contain endpoints, credentials, and options loading code/plugins.
- **"Drivers are minor dependencies with low risk."** Drivers parse network protocols and may execute native code with application privileges.
- **"Connection pools only boost performance."** Pools can retain session state, transactions, and tenant context across requests.
- **"Parameter binding works for table/column names."** Parameters bind values; identifiers need allowlists and proper quoting.
- **"The latest driver is always best."** Use supported versions verified for compatibility with your runtime and database.
- **"Retrying all connection errors is safe."** Retrying writes can duplicate side effects when commit outcomes are unknown.
- **"Closing a connection closes the socket."** With pools, `close` often returns the connection to the pool.
- **"Scanning package manifests is enough."** Native libraries and runtime artifacts can be missed.

## 17. Controlled testing of database drivers

Testing must specify applications, database engines, driver/runtime versions, environments, test accounts, network paths, and permitted behaviors. Never exploit parsers in production or use real credentials/data out of scope.

Reference procedure:

1. **Confirm scope:** document applications, databases, clusters, drivers, runtimes, and environments.
2. **Inventory dependencies:** read manifests/lockfiles/SBOMs and verify deployed native artifacts.
3. **Review connection configs:** check endpoints, ports, precedence, secret sources, plugins, and sensitive options.
4. **Verify TLS:** inspect encryption, CA chains, hostname verification, and invalid certificate behavior in staging.
5. **Review authentication:** verify principals, token lifetimes, database grants, and rotation behavior.
6. **Review query construction:** search for raw SQL, dynamic identifiers, interpolation, and parameter binding.
7. **Test pools:** verify transaction/session resets, tenant context, credential refreshes, and pool limits.
8. **Test failover:** use test endpoints to verify hostnames, trust chains, and retry behavior.
9. **Test timeouts/resources:** run bounded test queries with mock data to confirm timeouts, cancellation, and backpressure.
10. **Review logging:** trigger harmless test errors and verify secrets/SQL literals are not logged.
11. **Review supply chain:** check advisories, provenance, checksums, support status, and upgrade paths.
12. **Retest:** confirm configurations and runtime behavior after remediation.

Prefer code review, dependency metadata, and staging environments. To test TLS hostname checks, use mismatched test certificates in an isolated environment; never disable verification in production. To verify query parameterization, use non-destructive fixtures and test cases. You do not need to read sensitive data or break a database to prove a configuration issue.

## 18. Recording findings and prioritizing remediation

Driver findings should document the application, driver/runtime version, database engine, connection target, TLS/auth mode, relevant query path or pool behavior, evidence, and owner. Redact connection strings, secrets, SQL literals, and personal data.

| Finding | Potential Impact | Remediation |
|---|---|---|
| Unsupported driver or critical CVE | RCE, DoS, or data leakage depending on flaw | Upgrade to vendor-supported version and test compatibility |
| TLS verification disabled | Connecting to spoofed databases | Enable CA and hostname verification |
| Passwords in DSNs/logs | Credential exposure | Secret manager, redaction, and rotation |
| User-controlled connection strings | SSRF or connecting to out-of-scope hosts | Destination allowlists and egress restrictions |
| Raw SQL concatenating input | SQL injection | Prepared statements and identifier allowlists |
| Pool fails to reset sessions | Tenant context or transaction leakage | Reset/validate connections prior to reuse |
| Unverified plugins/auth modules | Code execution or credential theft | Allowlist, pin, and verify artifacts |
| Non-idempotent write retries | Duplicate operations | Idempotency and commit-outcome handling |
| Logs containing queries/secrets | Data and credential leakage | Redaction, query fingerprints, and access control |

Prioritize by database principal privileges, data sensitivity, endpoint reachability, driver exposure, and how many applications share the dependency. A flaw in a widely shared driver carries a larger blast radius than an isolated local setting.

## 19. Example: driver in a multi-tenant SaaS service

A backend API uses an ORM and PostgreSQL driver to access its production database. The application shares a connection pool across requests and stores tenant context in a session setting for row-level security.

Review observations:

| Component | Observation | Verification Action |
|---|---|---|
| Driver dependency | Version declared via ORM | Reconcile runtime artifacts against advisories |
| Connection string | Host and TLS mode read from environment | Validate endpoints and block unauthorized overrides |
| Credentials | Password fetched from secret manager | Verify rotation and pool refresh |
| TLS | Connections encrypted | Verify CA chain and hostname verification |
| Queries | Raw SQL used for reports | Inspect parameter binding and identifier allowlists |
| Connection pool | Reuses sessions | Reset transactions and tenant context on return |
| Logging | Driver errors logged | Redact DSNs, SQL literals, and tokens |

The team created two test tenants and synthetic request fixtures. They confirmed connections lent to Tenant B never retain Tenant A's session settings, TLS rejects certificates with mismatched hostnames, query parameters bind cleanly, and secrets never appear in logs. They then tested rotation in staging, verified pools purge old connections, and matched driver versions against release SBOMs.

## 20. Monitoring database driver changes

The driver surface shifts when upgrading runtimes, ORMs, packages, native clients, authentication plugins, database engines, or connection configs. Track:

- New drivers or native libraries entering dependency graphs.
- Driver versions hitting end-of-support or receiving security advisories.
- Changes to package sources, registries, checksums, or build provenance.
- Changes to connection strings, endpoints, TLS modes, or authentication options.
- Changes to CA bundles, client certificates, or authentication plugins.
- Changes to pool sizes, timeouts, retries, and failover policies.
- New raw SQL or ORM escape hatches appearing.
- Changes to session resets, tenant context, or transaction behavior.
- Log formats or telemetry adding sensitive fields.
- Runtime driver artifacts diverging from lockfiles or SBOMs.

Integrate dependency scanning, SBOM diffs, lockfile reviews, static query-construction analysis, and connection tests into CI/CD. Changes to TLS verification, endpoints, or plugins warrant extra review. When upgrading drivers, test protocol compatibility, authentication, type mapping, pooling, failover, and performance before broad rollout.

Useful metrics:

- Percentage of applications with driver inventories and owners.
- Percentage of drivers on supported versions.
- Open advisories by severity and age.
- Percentage of production connections enforcing TLS and hostname verification.
- Count of connection strings containing secrets or unapproved options.
- Percentage of query paths using parameter binding.
- Count of pool/session reset failures and tenant-context incidents.
- Percentage of runtime artifacts matching SBOMs/lockfiles.
- Count of unusual TLS, authentication, and failover errors.

## 21. Database driver review checklist

- [ ] Inventoried direct, transitive, ORM adapter, and native client drivers?
- [ ] Versions, sources, checksums/provenance, support status, and owners documented?
- [ ] Runtime artifacts match lockfiles/SBOMs and dependency policies?
- [ ] Connection strings parsed with standard APIs and validated against allowlists?
- [ ] Hosts/ports, DNS, failover targets, and egress paths within approved scope?
- [ ] Secrets separated from configs and sourced from secret managers/workload identities?
- [ ] TLS encryption, CA validation, and hostname verification enabled?
- [ ] No plaintext fallback or options disabling certificate validation?
- [ ] Authentication plugins, socket factories, and native libraries from trusted sources?
- [ ] Queries use prepared statements/parameter binding for values?
- [ ] Dynamic table/column/order identifiers use allowlists and proper quoting?
- [ ] Raw SQL and ORM bypass APIs reviewed?
- [ ] Database principals enforce least privilege and independent tenant authorization?
- [ ] Connection pools reset transactions, session variables, roles, and tenant context before reuse?
- [ ] Pool sizes, timeouts, retries, cancellations, and failover bounded?
- [ ] Driver errors/logs never leak passwords, tokens, DSNs, or sensitive SQL literals?
- [ ] Dependency advisories, patches, and upgrade paths assigned to owners?
- [ ] Testing conducted in staging with test accounts, mock data, and approved endpoints?
- [ ] Post-upgrade retesting verified TLS, auth, queries, pooling, failover, and telemetry?

## Conclusion

Database drivers form the connectivity layer holding access to an organization's networks, credentials, and data. By inventorying drivers alongside native dependencies, securing connection strings and secrets, enforcing full TLS verification, parameterizing queries, resetting connection pools, bounding retries/resources, and monitoring the software supply chain, teams mitigate SQL injection, endpoint spoofing, credential leaks, cross-tenant state bleed, and driver vulnerabilities.
