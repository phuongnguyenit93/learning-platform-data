# Database access (Secure credential-based database access)

> **Chapter:** Credential storage  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS — exploring identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Learners learn to model trust boundaries, prevent phishing, replay, and login abuse, and design secure authentication flows.
>
> **Focus:** Designing how applications and workloads authenticate to databases; provisioning, storing, retrieving, using, rotating, and revoking DB credentials; prioritizing workload identities or short-lived credentials when supported by the platform; scoping privileges by role; protecting connections with TLS; and operating safely with secret managers, JDBC, connection pools, migrations, backups, and secret-exposure incident response.

## Learning objectives

After this lesson, learners can:

1. Distinguish database access credentials from end-user passwords stored by the application.
2. Identify the different principals connecting to a database: runtime applications, migrations, reporting, backups, DBAs, and workloads.
3. Model trust boundaries among workloads, secret managers, databases, networks, CI/CD, and operators.
4. Select appropriate authentication methods: managed identity, IAM database authentication, certificates, Kerberos, or password credentials.
5. Store and distribute DB secrets via a secret manager or equivalent protection without hardcoding into source/images.
6. Design database roles using least privilege, separating runtime from migration and administrative access.
7. Secure connections with TLS and server identity verification; understand the difference between transport encryption and client authentication.
8. Implement runtime credential retrieval in Java/Spring/JDBC without logging secrets.
9. Handle rotation, dynamic credentials, connection pools, token expiration, and revocation.
10. Test credential lifecycles, database permissions, backup/restore, auditing, and incident response.

## 1. What is database access?

**Database access** is the process by which an application, service, worker, or operator proves its identity to a database management system (DBMS) to open a connection and execute authorized operations.

Examples:

- The Learning API connects to PostgreSQL to read and update learning records.
- The Enrollment Service records course enrollments.
- A Reporting Worker reads data to generate reports.
- A Migration Job alters schemas during version releases.
- A Backup Agent creates scheduled backups.
- A DBA performs controlled maintenance.

Each component has a distinct purpose and privilege level. If every workload shares a single database account with owner or administrator privileges, a flaw in any service can compromise all data.

### What is a DB access credential?

Credentials can be:

- A database role username and password.
- A certificate and private key for client certificate authentication.
- A Kerberos ticket or service principal.
- A short-lived token issued by cloud IAM or a database authentication service.
- A managed workload identity verified by the DB provider.
- A DBMS-specific secret/key mechanism.

A credential proves the caller is authorized to assume a database principal. After authentication, the DBMS must still check roles, schemas, tables, views, procedures, and statement permissions.

### Authentication vs. authorization

- **Authentication:** the DBMS verifies which principal is connecting.
- **Authorization:** the DBMS determines which operations that principal may perform.
- **Network control:** restricts which sources can reach the DB endpoint.
- **Transport security:** protects data in transit and authenticates the server.
- **Application authorization:** validates users, tenants, and business logic before the app issues statements.

Never treat requests arriving from an internal subnet as proof of database identity.

## 2. Distinguishing DB credentials from end-user passwords

Both credential types often coexist within an application but require completely different storage mechanisms.

| Data type | Purpose | Storage |
| --- | --- | --- |
| **DB access credential** | Lets applications/workloads connect to the DB. | Secret manager, managed identity, certificate store, or short-lived credential issuer. |
| **End-user password** | Lets end users log into the application. | Dedicated password hashing with unique salts; never plaintext or reversible encryption. |
| **API access token** | Lets clients access resource APIs. | Short-lived tokens with restricted audience/scope; protected when stored/cached. |
| **DB encryption key** | Encrypts database data or backups. | KMS/HSM or key management service, separate from DB credentials. |
| **DB signing/TLS private key** | Authenticates servers or clients under PKI. | Key store/HSM/secret provider with restricted access. |

A student's password is not a DB password. Never share one value for both purposes, and never store user passwords with reversible encryption simply because the application needs to verify logins.

### Example

When a student logs into the Learning Platform:

1. The application verifies the student's password against a stored password hash.
2. The application process connects to PostgreSQL using the Learning API's dedicated DB identity.
3. Queries read the student's records scoped to the verified subject and tenant.
4. The Learning API's database role needs no permissions to manage users or create database roles.

The database does not need to know students' login passwords. Nor should the application use DB administrator credentials for routine queries.

## 3. Separating principals

A production system typically has several distinct database principals:

| Principal | Purpose | Recommended privileges |
| --- | --- | --- |
| Application runtime | Serves application requests. | Only required CRUD/procedure grants on specific schemas. |
| Background worker | Processes jobs or events. | Privileges scoped to business tables/queues needed by the worker. |
| Migration principal | Creates/alters schemas. | DDL during deployments; granted only while migrations run. |
| Reporting principal | Runs analytical queries. | Read-only access on permitted views/schemas. |
| Backup principal | Reads data for backups. | Specialized backup privileges, never the runtime account. |
| Monitoring principal | Collects metrics/health. | Limited observability privileges, no business data reads. |
| DBA/operator | Maintenance and incident troubleshooting. | Named personal accounts, MFA/privileged access workflows, full auditing. |

### Why not share a single account?

- Impossible to attribute which service ran a query during an incident.
- Cannot revoke access for a single compromised workload independently.
- Account permissions must equal the highest-privileged workload.
- Rotation disrupts multiple services at once.
- Audits cannot distinguish runtime, migration, and operator actions.
- A SQL injection flaw in one service can exploit broader permissions than it needs.

Separating principals limits blast radius and aids forensic investigation.

## 4. Threat model for database credentials

DB credentials are high-value targets because they grant direct access to data, schemas, and sometimes administrative control.

### Assets and exposure points

- Secret managers and policies governing secret reads.
- Source code, Git history, CI/CD variables, and build logs.
- Container images, VM images, and configuration files.
- Environment variables, process arguments, and crash dumps.
- Application logs, traces, metrics, and error reports.
- JDBC URLs, connection pools, and heap dumps.
- Backups, snapshots, and exported configurations.
- Operator laptops/sessions or automation runners.
- DB network endpoints and authentication configurations.

### Common threats

| Threat | Consequence | Core controls |
| --- | --- | --- |
| Hardcoded credential | Secret persists in source/images and copies. | Secret manager, repo scanning, rotate upon exposure. |
| Shared DB account | Compromising one workload impacts many services. | Separate principals per service and environment. |
| Overprivileged role | Unauthorized reads/writes/deletes outside duties. | Least privilege, schema/table grants. |
| Secret manager overreach | Workload can read secrets of other services. | Workload identity and secret-level ACLs. |
| Network interception | Credentials/data exposed in transit. | TLS, server verification, and network segmentation. |
| Stale credential | Old secrets continue working after rotation. | Disable/revoke, time-bounded overlap, and auditing. |
| Backup leakage | Secrets or DB data exposed via backup copies. | Encryption, access controls, and retention. |
| SQL injection | Queries execute with the application's DB privileges. | Parameterized queries, validation, and narrow DB roles. |
| Runtime memory exposure | Secrets leaked via dumps/debugging. | Restrict dumps, process access, and secret lifetimes. |

### Trust boundary analysis

~~~mermaid
flowchart LR
    W["Application workload"] -->|"Workload identity"| SM["Secret manager / IAM"]
    SM -->|"Short-lived credential"| W
    W -->|"TLS + DB authentication"| DB["Database"]
    CI["CI/CD migration job"] -->|"Deployment identity"| SM
    CI -->|"Migration principal"| DB
    OP["DBA / operator"] -->|"Privileged access workflow"| DB
    DB --> AU["Audit / monitoring"]
    SM --> SA["Secret access audit"]
~~~

Every arrow represents a boundary requiring control. In particular, workloads should only read secrets they need; CI/CD should never automatically hold access to all production DB passwords.

## 5. Selecting a database authentication method

No single method suits all DBMS platforms and environments. Prefer mechanisms supporting workload identities and short-lived credentials when available.

| Method | Proof | Advantages | Operational considerations |
| --- | --- | --- | --- |
| Username/password | Secret bound to a DB role. | Widely supported, easy to integrate. | Secret storage, rotation, password policies, and leak response. |
| Managed identity / cloud IAM | Workload identity verified by cloud/platform. | Eliminates static passwords and issues short-lived tokens. | Trust policies, role mapping, token expiry, and provider config. |
| IAM database authentication | Temporary token or provider-signed request. | Short-TTL credentials tied to IAM principals. | Clock sync, token refresh, DB grants, and connection lifetimes. |
| Client certificate | Certificate and proof of private key. | Binds workload identity to PKI. | CA, SAN, EKU, key protection, rotation, and revocation. |
| Kerberos/GSSAPI | Tickets from KDC/identity domain. | Directory integration and configurable mutual authentication. | SPNs, realms, keytabs or credential caches, clocks, and ticket lifecycles. |
| Dynamic database secret | Dedicated leased secret. | Reduces shared/long-lived credentials, supports lease revocation. | Secret broker, lease renewal, role templates, and cleanup. |

### Choosing by environment

- Managed cloud databases: consider IAM/managed identity if supported by provider and driver.
- Kubernetes: workload identity federation or secret agents/CSI can deliver short-lived credentials.
- On-premises: PKI, Kerberos, or an internal secret manager may fit well.
- Legacy databases: passwords may be required, but enforce dedicated accounts, narrow privileges, rotation, and monitoring.

Never assume a driver supports every authentication mode. Verify exact DBMS version, JDBC driver, cloud provider, and runtime compatibility.

## 6. Storing DB secrets securely

### Secret manager

A secret manager centralizes secret governance with access policies, encryption, versioning, auditing, and rotation workflows.

Capabilities to evaluate:

- Encryption at rest via KMS/HSM or equivalent key management.
- TLS when workloads retrieve secrets.
- IAM/ACLs scoped by workload identity and secret path.
- Versioning and rotation.
- Auditing who/which app read secrets, when, and from where.
- Secret expiry, leases, and revocation.
- Replication/availability and disaster recovery.
- Separation between secret administration and secret consumption privileges.

Not all secret managers offer identical guarantees. Understand backups, recovery, caching, audit retention, and outage behavior.

### Never store secrets in source or artifacts

Never place DB passwords in:

- Source code or Git commits.
- Dockerfiles or container image layers.
- Helm chart values committed to repositories.
- Shared production configuration files.
- JDBC URLs containing passwords.
- Command-line arguments.
- Logs, exceptions, traces, or metric labels.
- Onboarding documentation or support tickets.

If a secret ever appeared in Git, deleting the line in a later commit does not remove old copies from history/forks/caches. Treat the secret as exposed, revoke/rotate it, and remediate repository history per organizational policy.

### Are environment variables a secret manager?

Environment variables are convenient for injection, not a complete secret vault. Values can leak through process inspection, crash dumps, diagnostic bundles, or high-privilege operational tools. If using environment variables:

- Inject only into processes that require them.
- Never print the full environment to logs.
- Restrict process and host read permissions.
- Avoid passing secrets on command lines.
- Use secret file mounts or direct secret-provider integration when appropriate.
- Establish a clear rotation/reload strategy.

## 7. Retrieving secrets at runtime

Workloads must authenticate to the secret manager before reading DB credentials. Never bake a bootstrap secret with vault-wide read access into an image.

### Reference workflow

1. Workload starts with a platform-issued workload identity.
2. Secret manager verifies identity, namespace, service account, or attestation.
3. Policy permits the workload to read the exact secret/lease.
4. Secret manager returns the credential and version/expiry.
5. Application creates a `DataSource` or updates the pool.
6. Application does not write the secret to logs or telemetry.
7. When the secret nears expiration/rotation, the workload retrieves the new version and shifts connections.
8. Old secret is revoked after overlap completes.

### Direct retrieval vs. agents

- **Direct SDK:** application calls the secret provider directly; easy to integrate, though the app handles caching, retries, and rotation.
- **Sidecar/agent:** agent fetches and refreshes secrets, delivering them via file/socket; requires securing local channels and file permissions.
- **CSI/secret volume:** platform mounts secrets; verify whether the app reloads refreshed file contents.
- **Environment injection:** simple, but usually requires restarting pods/processes on updates.

Select a model where the runtime can genuinely reload or restart safely when credentials change.

## 8. Least privilege inside the database

Well-protected secrets paired with overly permissive roles still pose major risks. Runtime roles should hold only privileges needed for normal operations.

### Privilege separation example

~~~sql
CREATE ROLE learning_api_runtime LOGIN;
GRANT CONNECT ON DATABASE learning TO learning_api_runtime;
GRANT USAGE ON SCHEMA app TO learning_api_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE app.enrollments TO learning_api_runtime;
GRANT SELECT ON TABLE app.courses TO learning_api_runtime;

CREATE ROLE learning_reporting LOGIN;
GRANT CONNECT ON DATABASE learning TO learning_reporting;
GRANT USAGE ON SCHEMA reporting TO learning_reporting;
GRANT SELECT ON ALL TABLES IN SCHEMA reporting TO learning_reporting;
~~~

This PostgreSQL example is illustrative; syntax, sequence grants, default privileges, and actual schemas must be adapted. Never grant `CREATE DATABASE`, `SUPERUSER`, or object ownership to application runtimes without explicit approved justification.

### Privileges to scope

- `CONNECT` to the exact database.
- `USAGE` on necessary schemas.
- `SELECT`/`INSERT`/`UPDATE`/`DELETE` per table.
- `EXECUTE` on specific stored procedures.
- Sequence usage where inserts require sequences.
- View/materialized view privileges.
- Temporary privileges for migrations.
- Separate, controlled administrative privileges.

### Do not substitute DB privileges for business authorization

A database role may permit `SELECT` on `enrollments`, yet the application must still filter by tenant and subject. Row-level security (RLS) can complement this if supported by the DBMS and architecture; ensure session contexts used by RLS cannot be spoofed by callers.

## 9. Separating runtime, migration, and DBA

A common anti-pattern is running applications as database owners so they can auto-create tables at startup. This elevates privileges for every request executed inside the process.

### Runtime principal

- No DDL unless strictly required.
- No permission to create roles or users.
- No permission to read secrets of other services.
- Access only to necessary schemas and business operations.
- Regular privilege reviews.

### Migration principal

- Used exclusively inside deployment jobs or migration windows.
- Holds DDL privileges required for schema changes.
- Credentials never supplied to runtime applications.
- Backed by approvals, audits, and rollback plans.
- After migration, credentials can be revoked or leases expired.

### DBA/operator

- Individual named accounts, never shared.
- Privileged access management, MFA, and just-in-time elevation where available.
- Never embed DBA accounts in application configurations.
- Audit all administrative operations.
- Break-glass accounts controlled, monitored, and reviewed after use.

### Example

Learning API runtime has only `SELECT`/`INSERT`/`UPDATE` on schema `app`. The release pipeline obtains short-lived migration credentials to execute DDL. DBAs use personal accounts through a privileged access workflow. These three principals never share passwords and are never stored in the same configuration file.

## 10. Securing connections with TLS

TLS protects data in transit and lets clients authenticate the database server. Without server certificate validation, a client may encrypt traffic to a rogue endpoint or an active man-in-the-middle attacker.

### Requirements

- Enforce TLS per policy.
- Verify the certificate chain against a trusted CA.
- Verify the DB endpoint hostname/SAN.
- Never use trust-all certificate managers.
- Never disable hostname verification to work around configuration errors.
- Use protocol versions and cipher suites matching current policy.
- Update trust bundles before old CAs expire.
- Consider client certificate authentication if supported by the DBMS and PKI lifecycle.

### PostgreSQL JDBC example

~~~text
jdbc:postgresql://db.internal.example:5432/learning?sslmode=verify-full
~~~

The hostname must match the certificate; CA certificates must be configured in trust material appropriate for the driver/runtime. Never use encryption-only modes that skip server verification when production policy mandates endpoint authentication.

### TLS is not synonymous with mTLS

TLS server authentication proves the database server's identity to the client. If the DBMS is configured to require and verify client certificates, connections can use mutual TLS/client certificate authentication. However, client-certificate TLS does not automatically provision DB roles or grants; the DBMS must map the certificate identity to a principal and authorization policy.

## 11. JDBC and Java: never hardcode credentials

Java applications typically create a `DataSource` or connection pool to manage connections. Credentials must come from a runtime secret provider or workload identity, never source code.

### Example with a secret provider

~~~java
import javax.sql.DataSource;
import java.util.Arrays;

public final class DatabaseDataSourceFactory {

    private DatabaseDataSourceFactory() {
    }

    public static DataSource create(
            SecretProvider secrets,
            DataSourceBuilder builder
    ) {
        String username = secrets.readString("learning-api/db/username");
        char[] password = secrets.readSecret("learning-api/db/password");

        try {
            return builder
                    .url("jdbc:postgresql://db.internal.example:5432/learning?sslmode=verify-full")
                    .username(username)
                    .password(new String(password))
                    .build();
        } finally {
            Arrays.fill(password, '\0');
        }
    }
}
~~~

`SecretProvider` and `DataSourceBuilder` in this example are illustrative abstractions, not built-in JDK classes. Many JDBC drivers and pools require passwords as `String` or retain internal copies; zeroing the `char` array does not guarantee all copies vanish. Prefer short-lived credentials, minimize memory lifetimes, restrict heap dumps, and protect the process.

### Never log DataSource properties

Never print full `DataSource` configurations, JDBC URLs containing secret query parameters, or exception objects carrying credentials. Logs should record DB host/service alias, non-sensitive principal identifiers, connection outcome, and correlation ID—never passwords/tokens.

### Spring Boot

Spring configurations can pull values from the environment or secret provider integrations. Placeholders like `DB_USERNAME` and `DB_PASSWORD` are merely configuration references; the deployment system must inject them from a secret manager or workload identity flow, never committing real values into YAML.

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/learning?sslmode=verify-full
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 20
      connection-timeout: 3000
      max-lifetime: 1500000
~~~

This configuration illustrates parameter structure. In real deployments, configure property sources/secret integrations so username/password resolve from the secret provider rather than becoming literal placeholder strings. Tune pool size, timeouts, and lifetimes to match DB capacity, latency, and rotation policies.

## 12. Connection pools and credential lifecycles

Connection pools maintain pre-authenticated connections to avoid handshake overhead. This creates a crucial nuance: changing a DB password does not automatically update credentials on already-open connections.

### Implications

- Old connections may keep working even after the old password is disabled, depending on the DBMS.
- New connections may fail if the pool still holds old credentials.
- The secret manager is updated, but the application fails to reload its `DataSource`.
- Connection pools may retain stale session/transaction contexts.
- Rotation without overlap can drop requests.

### Safe rotation

1. Provision a new credential or role.
2. Allow the new credential to work during an overlap window.
3. Update the secret provider/runtime.
4. Create new pools or connections using the new credential.
5. Run health checks verifying connectivity and permissions.
6. Drain the old pool, closing old connections and associated sessions per policy.
7. Revoke the old credential.
8. Monitor authentication errors and connection churn.

If a DBMS allows only one active password per role, consider alternating between two roles or using managed auth/token mechanisms instead of rotating in place and hoping every instance reloads simultaneously.

### HikariCP and lifetimes

Pool `max-lifetime` must align with credential TTLs and DB/network timeouts. With short-lived IAM tokens, drivers/credential providers must support fetching fresh tokens when opening new connections; token expiration does not necessarily invalidate already-authenticated connections immediately. Verify exact DBMS and driver behavior instead of assuming tokens refresh on open connections.

## 13. Dynamic database credentials and leases

Dynamic credentials are provisioned per request, typically tied to a lease or TTL. A secret broker can create a database role/password, return it to the workload, and revoke it when the lease expires.

### Benefits

- Reduces credential sharing across workloads.
- Each lease can be traced and revoked individually.
- Time-bounded credentials limit exposure windows after leaks.
- Role templates can bind directly to service identities.
- Audits track exactly who requested credentials.

### Reference flow

~~~mermaid
sequenceDiagram
    autonumber
    participant W as Workload
    participant SM as Secret manager
    participant DB as Database
    W->>SM: Authenticate workload identity
    W->>SM: Request credential for role template
    SM->>DB: Create scoped DB principal
    DB-->>SM: Principal created
    SM-->>W: Credential + lease expiry
    W->>DB: TLS connection + DB authentication
    DB-->>W: Session with scoped privileges
    SM->>DB: Revoke principal when lease ends
~~~

### Operational considerations

- Role templates must grant only necessary privileges.
- Lease TTLs should suffice for the task without being excessive.
- Renewals and expirations must be handled before new connections are needed.
- Role revocation must handle active open sessions per policy.
- Failed cleanups require retries and reconciliation.
- Avoid creating unbounded roles if the secret broker malfunctions.
- Cap concurrent leases and audit issuance.

Dynamic credentials do not replace authorization. If a role template is overly broad, short-lived credentials can still inflict major damage while their lease is active.

## 14. Rotation and revocation with static passwords

If long-lived usernames/passwords are unavoidable, enforce strict lifecycle processes.

### Rotation

- Assign an owner to every secret.
- Set expiry/rotation intervals aligned with risk and operational maturity.
- Support overlap windows wherever possible.
- Update the secret manager ahead of or synchronized with rollout.
- Verify all replicas have loaded the new credential.
- Close old connections when necessary.
- Revoke the old password after transition completes.
- Monitor authentication failures post-rotation.

Do not rotate passwords mechanically on a rigid schedule if the process causes outages or pushes teams to store passwords in temporary documents. Prefer short-lived credentials and verifiable automation.

### Revocation

When a secret is compromised:

- Disable the role or rotate the password.
- Revoke active sessions/connections if supported by the DBMS.
- Inspect active connections and running transactions.
- Identify workloads/hosts that used the credential.
- Review query/audit logs across the exposure window.
- Update secret providers and caches.
- Verify the old credential can no longer open new connections.
- Check backups, images, and repositories for lingering secret copies.

Deleting a secret from one location does not revoke copies already duplicated elsewhere.

## 15. Migrations, CI/CD, and build environments

Deployment pipelines often need database access to run migrations. This is a special trust boundary because CI runners may hold broad privileges and operate outside production runtimes.

### Controls

- CI/CD uses workload identity or short-lived deployment credentials.
- Secrets are scoped strictly to specific jobs and environments.
- Never supply production DB passwords to build steps that do not need DB access.
- Separate build artifacts from deploy/migration credentials.
- Require approvals for destructive schema migrations.
- Keep migration accounts separate from runtime accounts.
- Never store secrets in artifacts, test reports, or pipeline logs.
- Restrict runner network access to production DBs.
- Revoke credentials upon job completion when using dynamic leases.

### Migration testing

Test pipeline failures before fetching secrets, failures after credential issuance, mid-migration timeouts, and lease cleanup. Migration locks may be needed so two deployments do not execute concurrent DDL.

## 16. Backups, restores, and replication

Backups can contain all data and sensitive metadata. Credentials used for backups must be separated from runtime applications.

### Backup identity

- Dedicated role holding only backup-required privileges.
- Short-lived credentials or managed identities where available.
- Never use DBA superusers unless strictly required by the DBMS and tightly controlled.
- Backup encryption keys managed separately from DB login credentials.
- Destination storage governed by separate access policies.
- Audit backup creation, exports, restores, and downloads.

### Restores

Restores typically demand higher privileges than backups. Use dedicated job identities, approvals, and isolated environments. Never grant permanent restore credentials to regular applications.

### Replication

Replication accounts should be permitted only necessary protocols/operations. Restrict network sources, enforce TLS, scope replication slots/roles, and monitor activity. If a replication credential leaks, attackers can stream far more data than a single app typically accesses.

## 17. Network, TLS, and database endpoints

Strong DB credentials can still be abused if the DB endpoint is broadly exposed or connections lack protection.

### Network controls

- Expose DB ports only to required workloads/segments.
- Use private endpoints/VPCs/private networks where applicable.
- Enforce security groups/network policies by service identity or managed subnet.
- Never expose databases directly to the Internet without approved justification and safeguards.
- Manage DNS and endpoints so clients authenticate the intended server.
- Restrict port-forwarding/tunnels and audit privileged access.

### Networking does not replace authentication

IP allowlists narrow the connection surface, but do not prove which process is calling. A compromised workload inside an allowed subnet can still reach the DB. Combine network segmentation, DB authentication, least privilege, and monitoring.

## 18. Monitoring, auditing, and abuse detection

Database auditing must capture enough context to identify principals and actions without exposing secrets.

### Useful events

- Authentication successes/failures.
- Principal, database, source host/address, and application name.
- Privilege/role/ownership changes.
- DDL and sensitive operations.
- Query anomalies, large exports, or off-baseline access.
- Connection counts and session lifetimes.
- Secret retrievals and lease issues/renewals/revocations.
- Rotation and deprovisioning events.
- Backup/restore and replication activity.

### Never record

- DB passwords or IAM tokens.
- JDBC URLs containing credentials.
- Private key/certificate key material.
- Full connection strings if they contain secrets.
- Unnecessary sensitive parameter values.
- Unprotected heap dumps or environment dumps.

### Recommended alerts

- Runtime principals executing unscheduled DDL.
- Reporting accounts writing data.
- Services querying schemas outside their allowlist.
- Spikes in authentication failures.
- Credentials used from new workloads/hosts.
- Connection counts exceeding baseline.
- Old credentials still in use after rotation.
- DBA accounts logging in outside privileged access workflows.
- Anomalous secret manager read events.
- Large unscheduled backups/exports.

## 19. Incident response when DB credentials are exposed

Address the secret, open sessions, accessed data, and any duplicated credential copies.

### Procedure

1. **Triage:** identify the DB principal, credential version, secret path, workload, environment, and suspected exposure window.
2. **Contain:** disable/revoke the credential or role per severity; restrict network sources if needed.
3. **Session control:** identify open connections and terminate per policy; inspect running transactions.
4. **Rotate:** issue new credentials via trusted provisioning sources.
5. **Deploy:** update workloads, pools, and secret caches; confirm all replicas switched.
6. **Audit:** review queries, DDL, exports, role changes, and cross-tenant access.
7. **Scope:** check whether the secret appears in Git, images, CI logs, dumps, backups, or tickets.
8. **Recover:** restore data/permissions if modified; verify integrity.
9. **Prevent:** tighten roles, fix secret policies, and add alerts/tests.
10. **Close:** document the incident record and verify the old credential is no longer accepted.

Never simply rotate a password and close an incident. The credential may already have been used to create backdoor users, grant privileges, or exfiltrate data.

## 20. Common implementation mistakes

| Mistake | Why it is dangerous | Remediation |
| --- | --- | --- |
| DB passwords in Git | Commit history and forks retain secrets. | Revoke/rotate, scan history, and use a secret manager. |
| One account for all services | Loses attribution, widens blast radius. | Dedicated principals per workload and environment. |
| Runtime is DB owner | SQL injection or app bugs inherit DDL/admin power. | Minimal runtime role; separate migration principal. |
| Secrets in JDBC URLs | Easily leaks in logs, process lists, or exceptions. | Separate credentials from URLs and redact configs. |
| Trust-all TLS | Clients may connect to wrong/attacker endpoints. | Verify chains and hostnames. |
| Relying solely on IP allowlists | Compromised internal workloads can still access DB. | Independent DB authentication and authorization. |
| Environment dumps in logs | Injected secrets exposed. | Redact and restrict diagnostics. |
| Rotation without draining pools | Old connections keep working or pools break. | Reload DataSource, drain, and verify. |
| Uncleaned dynamic secret roles | Orphaned principals accumulate. | Leases, revoke retries, and reconciliation. |
| Migrations using runtime role | Runtime must keep permanent DDL rights. | Dedicated, short-lived migration identity. |
| Backups using DBA account | Backup credentials hold excessive privilege. | Dedicated backup role. |
| Shared admin passwords | Cannot establish individual accountability. | Named accounts and privileged access management. |
| Query logs containing secrets | Secrets in SQL literals or connection data recorded. | Parameterization, redaction, and audit policies. |
| Failing open on secret manager errors | App uses stale credentials or bypasses checks. | Define availability policies, TTLs, and safe startup behavior. |

## 21. Real-world example: Learning Platform

The Learning Platform runs PostgreSQL serving the Learning API, Enrollment Service, Reporting Worker, and migration pipeline.

### Principal design

- **learning_api_runtime:** reads/writes profile and enrollment data in schema `app`.
- **enrollment_runtime:** updates enrollments and reads required catalogs only.
- **reporting_readonly:** read-only access to reporting views.
- **schema_migrator:** DDL privileges within deployment jobs.
- **backup_agent:** dedicated backup privileges.
- **dba_personal:** individual accounts accessed via privileged access workflows.

Each principal has its own secret/identity scoped per environment. No production password is shared across services.

### Runtime flow

1. Learning API obtains a workload identity from the platform.
2. Workload authenticates with the secret manager or database IAM provider.
3. Provider issues short-lived credentials or returns the path-scoped secret.
4. Application creates a `DataSource` with TLS server verification.
5. PostgreSQL authenticates the principal and role.
6. Application validates subject/tenant and executes parameterized queries.
7. Connection pool reuses connections within configured lifetime bounds.
8. Audits record principal, database, application name, and monitored actions.

### Rotation

When the Learning API's credential approaches expiration:

1. Secret manager issues a new version.
2. Workload fetches the credential and opens new connections.
3. Health checks confirm read-only queries and required update permissions work.
4. Old pool drains.
5. Old credential is revoked.
6. Monitoring confirms no new connections use the old principal/version.

### Incident

If the Reporting Worker's secret appears in CI logs:

- Revoke the credential immediately per incident policy.
- Issue a new read-only role credential.
- Inspect CI logs, artifacts, build caches, and access history.
- Audit queries/exports during the exposure window.
- Confirm the Reporting Worker lacks write access or reads outside `reporting`.
- Add secret masking and pipeline regression tests.

## 22. Testing database credential lifecycles

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Valid credential | Connect with proper runtime principal. | Connection succeeds with expected role. |
| Invalid password | Submit invalid test password. | DB rejects; no secret logged. |
| Disabled principal | Disable role and attempt new connection. | New connection rejected. |
| Secret manager access denied | Another workload reads Learning API's secret. | Provider denies access. |
| Secret manager outage | Cut provider access in staging. | Startup/refresh obeys policy; auth never bypassed. |
| Hardcoded secret scan | Scan source, image metadata, and configs. | Zero production secrets present. |
| TLS hostname mismatch | Connect to endpoint mismatching certificate. | Client aborts handshake. |
| Untrusted CA | Present certificate from CA outside trust bundle. | Client rejects connection. |
| Plaintext DB connection | Attempt non-TLS connection where TLS is required. | DB/network policy rejects. |
| Least privilege | Runtime attempts `CREATE ROLE` or `DROP TABLE` outside scope. | DB denies. |
| Reporting read-only | Reporting principal attempts `INSERT`/`UPDATE`. | DB denies. |
| Migration separation | Runtime principal attempts DDL. | DB denies; migration principal permitted in job. |
| Cross-schema access | Runtime reads ungranted schema. | DB denies. |
| SQL injection impact | Use test fixture simulating injection privilege scope. | Parameterization blocks injection; DB role limits blast radius. |
| Credential rotation | Switch to new secret version. | New connections succeed; old pool drains. |
| Old credential revoked | Open new connection with old credential. | DB rejects. |
| Active session post-revoke | Inspect open connections after revocation. | Terminated/continued per defined policy. |
| Dynamic lease expiry | Let lease expire in lab. | New credentials rejected; cleanup executed. |
| Pool reload | Refresh secret on live application. | DataSource/pool switches cleanly without misusing credentials. |
| Concurrent rotation | Multiple instances rotate simultaneously. | No split state or downtime beyond SLA. |
| Migration failure | Fail job mid-run. | Credentials cleaned up/revoked; schema state investigated. |
| Backup identity | Backup role attempts unnecessary business queries. | Privileges restricted; backups succeed. |
| Restore identity | Runtime user attempts database restore. | DB denies. |
| DBA auditing | Operator uses named account. | Audit identifies individual and session actions. |
| Secret log review | Scan app, proxy, CI, and DB logs. | Zero passwords/tokens/private keys. |
| Credential source attribution | Connect from non-allowlisted workload. | Network/IAM/DB policy blocks or alerts. |
| Decommission | Delete workload and revoke principal. | Credential/role completely unusable. |

## 23. Implementation checklist

- [ ] Distinguished DB access credentials from end-user passwords and encryption keys.
- [ ] Separate principals created for runtime, workers, migrations, reporting, backups, and DBAs.
- [ ] Workloads read only required secrets from the secret manager.
- [ ] Managed identities or dynamic/short-lived credentials prioritized where supported.
- [ ] Zero hardcoded secrets in source, images, URLs, CI artifacts, or logs.
- [ ] Environment variables and secret files have access controls, masking, and clear lifecycles.
- [ ] Database roles enforce least privilege per schema/table/action.
- [ ] Runtime does not use DB owner/superuser or migration credentials.
- [ ] TLS enforced and clients verify CA chains and hostnames.
- [ ] Zero trust-all certificate managers or plaintext fallbacks.
- [ ] JDBC/DataSource never logs passwords or connection secrets.
- [ ] Connection pools have strategies for credential expiry, reload, drain, and rotation.
- [ ] Dynamic leases enforce TTLs, renewals, revocations, and cleanup.
- [ ] Migration/CI jobs have dedicated identities, approvals, and cleanup.
- [ ] Backups/restores/replication use dedicated principals and key management.
- [ ] Secret rotation verified across all replicas and connection pools.
- [ ] Revocation handles new credentials and open sessions/connections per policy.
- [ ] Auditing monitors authentication, role changes, secret retrievals, and sensitive queries.
- [ ] Incident runbook ready for DB credential or secret manager compromises.
- [ ] Tests cover least privilege, TLS, rotation, revocation, outages, pools, and backups.

## 24. Self-check

**Q1.** How do DB access credentials differ from end-user passwords?

**Answer:** DB credentials authenticate workloads or operators to the DBMS; end-user passwords authenticate users to the application and must be stored using dedicated password hashing. The two must never be shared.

**Q2.** Why should each service have its own DB principal?

**Answer:** To scope permissions, revoke independently, audit accurately, and contain blast radius if one workload is compromised.

**Q3.** What problems does a secret manager solve?

**Answer:** Centralized secret management, encryption, access policies, versioning, auditing, rotation, and distribution to verified workloads.

**Q4.** Are environment variables automatically safer than hardcoding?

**Answer:** No. They reduce secrets in source code, but remain vulnerable to process inspection, dumps, or diagnostics. Access controls and lifecycles are needed; secret agents/files or managed identities can be used.

**Q5.** Why shouldn't the runtime role be the database owner?

**Answer:** Because any bug or SQL injection in the app could inherit DDL/admin privileges. Runtime needs only minimal business privileges; migrations use a separate principal.

**Q6.** How does TLS server verification differ from mTLS?

**Answer:** TLS server verification lets the client authenticate the database server. mTLS/client certificate authentication additionally requires the DB to verify the client certificate per configuration; both still require DB authorization.

**Q7.** Does changing a DB password automatically close all open connections?

**Answer:** Not necessarily. Already-authenticated connections may continue working depending on the DBMS. You must drain pools, terminate sessions per policy, and verify the old credential cannot open new connections.

**Q8.** Do dynamic credentials eliminate the need for least privilege?

**Answer:** No. Short-lived credentials tied to overly broad role templates can still cause severe damage while their leases remain valid.

**Q9.** Should migrations and runtime share the same credential?

**Answer:** No. Migrations require broader DDL privileges that should only be granted during deployment jobs; runtimes should not hold them permanently.

**Q10.** When a DB credential is exposed, is deleting the secret from the repository enough?

**Answer:** No. You must revoke/rotate the credential, handle open sessions, inspect Git history, images, CI logs, backups, and DB audits to determine impact scope.

## Takeaway

**Database access** requires a distinct identity for each workload and purpose. DB credentials must be provisioned, stored, and retrieved via a secret manager, managed identity, or equivalent protection; database roles must enforce least privilege. Separate runtime from migrations, reporting, backups, and DBAs to minimize blast radius and support auditing.

Protect transport with TLS and server certificate verification; never hardcode secrets or write credentials to logs. Rotation must coordinate secret providers, all application replicas, and connection pools; revocation must account for open connections. Dynamic credentials shorten secret lifetimes, but do not replace authorization. **A DB connection should only be opened with a purpose-specific identity, over a verified channel, and with the minimum privileges required for the task.**
