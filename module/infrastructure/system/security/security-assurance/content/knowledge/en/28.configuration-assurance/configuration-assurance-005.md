# Database Configuration in Configuration Assurance

## 1. Why is database configuration a security assurance subject?

Databases typically store account information, transactions, personal data, business configurations, and operational evidence data. A database management system (DBMS) can run reliably yet still harbor configurations that expose data or permit unauthorized modifications: overly broad administrative ports, over-privileged application accounts, unverified TLS certificates, unprotected backups, or logs insufficient for investigation.

Within the **SECURITY_SECURITY_ASSURANCE** module, the purpose of **configuration assurance** is to **produce trustworthy evidence that actual database configurations satisfy approved security requirements**, while detecting, evaluating, and remediating drift as the system changes. Checking one parameter and reporting "secure" is insufficient; you must know which instance the parameter applies to, at what timestamp, against which baseline version, and whether another mechanism overrides it.

Three familiar security objectives generate distinct requirements:

| Objective | Misconfiguration risk | Evidence to look for |
| --- | --- | --- |
| **Confidentiality** | External actors reach the database via public network; accounts read sensitive tables | Actual network paths, TLS, access privileges, encryption configs, and backup controls |
| **Integrity** | Application accounts alter schemas, tamper with transaction tables, or disable auditing | DDL/DML privileges, separation of duties, change logs, configuration approvals |
| **Availability** | Connection exhaustion, lost backups, unrecoverable replicas, admin actions causing outages | Pool/timeout settings, backups, restore results, replication/HA, and alerting |

**Secure configuration does not equate to a secure application.** SQL injection, business access-control flaws, or malicious input still require evaluation at other layers. Database configuration can reduce the blast radius of such flaws, yet it does not replace secure coding, application testing, and vulnerability management.

## 2. Defining scope before assessment

A system may contain multiple database engines, instances, clusters, schemas, accounts, replicas, and backups. To avoid missing items, build an asset inventory covering at least:

- **Asset identity:** instance/cluster ID, database name, environment, owner, data classification label, and criticality.
- **Technology:** PostgreSQL, MySQL, Microsoft SQL Server, or managed database service; engine version, OS, and deployment model.
- **Access paths:** addresses/endpoints, network segments, listening ports, application clients, administrative systems, and replication/backup paths.
- **Identities and privileges:** application accounts, human accounts, administrative roles, machine accounts, and authentication methods.
- **Data and copies:** primary data, replicas, snapshots, backups, data exports, log archives, and analytics systems consuming replicated data.
- **Configuration sources:** files, command-line args, parameter groups, cloud APIs, Infrastructure as Code (IaC), startup flags, or runtime settings.

Distinguish **self-managed DBMS** from **managed database services**. With self-managed deployments, the organization generally controls DBMS configuration, OS, firewalls, and backups. With managed databases, the provider controls part of the platform; the organization remains responsible for configurable settings such as network exposure, roles, parameter groups, encryption, logging, and retention. You cannot verify a provider-managed setting by assuming it is always right; rely on shared-responsibility documentation, APIs, and appropriate service attestations.

### Minimal threat model

Ask questions along each attack vector:

1. **Network:** who can connect to the DBMS port? Is there a path from the Internet, admin laptops, CI runners, or staging to production?
2. **Identity:** if an application password leaks, what can that account read, modify, or delete? Can it create users or execute dangerous commands?
3. **Transport:** do clients enforce TLS and verify the right server? Do replication, ETL, and backups traverse protected channels?
4. **Data at rest:** do disks, snapshots, backups, exports, and logs receive the same level of protection as the primary database?
5. **Operations:** who has permission to change configs, disable auditing, restore snapshots, and grant emergency access?

These answers guide risk-based control selection rather than copying one checklist onto every database.

## 3. Configuration domains to include in a security baseline

A **configuration baseline** is an approved set of rules and values for an asset scope. The table below describes common control domains; specific settings depend on DBMS, version, data, and business requirements.

| Control domain | Typical requirement | Evidence form |
| --- | --- | --- |
| Network exposure | Only authorized subnets/identities reach the DB endpoint; avoid unnecessary public access | Security groups/firewalls, routes, DB listeners, reachability tests |
| Transport security | Enforce appropriate TLS and server certificate verification from clients | Server TLS policy, client configs, connection observations, certificates |
| Authentication | Individual identities, managed secrets, supported auth methods, weak mechanisms disabled | User/role lists, auth methods, secret references, login logs |
| Authorization | Least privilege; separate owner, app runtime, migration, DBA, and audit roles | Grants, role memberships, ownership, and access tests |
| Data at rest | Encrypt disks/tablespaces/snapshots/backups per approved design | Storage/KMS config, key policies, backup inventory |
| Audit & logging | Record critical events and preserve traceability | DB logs/audit configs, log pipelines, sample event checks |
| Availability controls | Resource/connection limits, appropriate timeouts, viable backups and recovery | DB parameters, monitoring, backup schedules, restore reports |
| Hardening | Disable unused features, govern extensions/plugins, restrict task execution rights | Config inventory, extension lists, approved changes |
| Change management | Versioned configs, reviewed changes, rollback capability | Git/CI approvals, change tickets, audit trails |

### 3.1. Network exposure and segmentation

A DBMS should have the **smallest access surface** compatible with actual data flows. For example, a production database accepts traffic only from application subnets and authorized admin systems; direct Internet administrative access to a database port warrants strict scrutiny.

Inspect the entire path: DBMS listen addresses, host firewalls, security groups, routes, public IPs, load balancers/proxies, VPN/zero-trust access, peering, and inter-network rules. A restrictive security group still creates unintended access paths if the database is assigned a public endpoint via another service.

**Never rely on `listen_addresses` or bind addresses alone to conclude network safety**; verify all network control layers and actual reachability from authorized and unauthorized sources.

### 3.2. TLS and endpoint authentication

TLS protects data in transit between applications, database proxies, the DBMS, and intermediaries. Distinguish:

- **Server supports TLS:** may still permit unencrypted client connections unless policy enforces TLS.
- **Connection currently uses TLS:** shows the session is encrypted, yet does not guarantee the client verified the hostname/certificate.
- **Client verifies server:** requires valid trust chain and hostname verification, such as PostgreSQL `sslmode=verify-full` or equivalent.
- **Client authentication:** may use passwords, certificates, or system tokens/identities; not automatically enabled simply by turning on TLS.

Explicitly define minimum TLS versions, certificate types, private key storage locations, expiration/rotation schedules, certificate monitoring, and failure behavior. Internal links such as replication, backup, and ETL are also in scope.

### 3.3. Authentication and secret management

Separate application, migration tool, human operator, and monitoring accounts. Prefer short-lived identities or platform-supported secret management; if using passwords, enforce creation, storage, rotation, and revocation policies.

Do not store passwords in repositories, audit documents, logged connection strings, or config snapshots. Configs should contain only **secret references**, access policies, and how applications obtain values at runtime. When changing auth methods, review driver compatibility and reconnection behavior to prevent outages.

### 3.4. Least privilege and separation of duties

Runtime business applications typically need permissions on specific tables, views, or stored procedures; they do not need superuser, user creation, configuration change, or full DDL privileges. Migration accounts may need DDL during deployment yet should remain separate from runtime accounts. Audit accounts need only read access to inspect relevant metadata/logs.

Inspect **effective privileges**, not only direct grants: memberships, role inheritance, ownership, default privileges, database/schema/table/column privileges, and permissions granted via other roles. In multi-tenant databases, row-level security or tenant-scoped controls must be evaluated alongside application identity.

Sensitive features such as OS command execution, file import/export, untrusted extensions, or external network access from the database must be restricted per the DBMS security model.

### 3.5. Encryption at rest, copies, and backups

Encryption at rest may live at the disk, volume, cloud service, or application layer depending on the DBMS and deployment model. Enabling TLS alone does not encrypt data on disk. Encrypting primary storage alone does not prove **snapshots, replicas, backups, and exports** are protected.

Baselines must document encryption mechanisms, protection scope, key access permissions, rotation schedules, and recovery procedures if keys become unavailable. Evidence includes actual encryption configs at the right layers, key policies, backup inventories, and controlled restore test results.

### 3.6. Auditing, logging, and monitoring

Define requirements by events needing investigation: failed/successful logins as appropriate, user/role/grant changes, schema changes, privileged access, critical parameter modifications, replication failures, and backup/restore operations. Depending on the DBMS, events span DB logs, audit extensions, OS logs, cloud control planes, and CI/CD.

Avoid mechanically logging all SQL statements/parameters: logs can capture secrets, tokens, or personal data and impose severe cost/latency. Design minimal logs adequate for investigation, read access controls, tamper resistance, time synchronization, retention, and live tests proving events reach their destination.

### 3.7. Resource limits and recoverability

Connection limits, statement timeouts, idle timeouts, memory, disk growth, replication lag, and backups directly affect availability. Overly short timeouts abort valid transactions; overly long ones hold locks or exhaust resources. Settings must align with load profiles, SLOs, and test results.

Never treat scheduled backup execution as sufficient proof of recoverability. Observe job completion, backup protection, defined RPO/RTO, and representative restore rehearsals.

## 4. Designing a measurable baseline

Each rule should have a stable ID, scope, expected value, impact severity, verification method, evidence source, and exception handling. The baseline example below is an **illustrative policy profile**, not standard syntax for a specific scanner:

```yaml
baseline:
  id: DB-PROD-POSTGRES
  version: "1.0.0"
  status: approved
  scope:
    engine: PostgreSQL
    majorVersion: 16
    environment: production
    dataClass: restricted
  owner: Database Platform
  approver: Security Architecture
  sourceRevision: "<approved-git-revision>"

checks:
  - id: DB-NET-01
    requirement: No unintended public database endpoint
    severity: critical
    verifyFrom: [network-inventory, firewall-config, connectivity-test]
  - id: DB-TLS-01
    requirement: Enforce TLS for application connections
    severity: high
    verifyFrom: [server-policy, client-config, live-connection]
  - id: DB-IAM-01
    requirement: Runtime role has no administrative privileges
    severity: critical
    verifyFrom: [role-membership, effective-grants]
  - id: DB-AUD-01
    requirement: Security events reach protected central logs
    severity: high
    verifyFrom: [audit-configuration, event-test, log-destination]
  - id: DB-REC-01
    requirement: Backups are protected and restoration is tested
    severity: high
    verifyFrom: [backup-inventory, key-policy, restore-report]
```

Policies may require **multiple evidence types for a single rule**. For instance, DB-TLS-01 cannot pass solely on `ssl = on`: effective connection policies and client configurations must be verified.

### Traceability matrix: objective → control → evidence

| Security objective | Rule | Verification method | Acceptance criteria |
| --- | --- | --- | --- |
| No DB access from out-of-scope sources | DB-NET-01 | Read network configs and test connectivity from representative sources | Only approved paths succeed |
| No application data transmitted over unprotected channels | DB-TLS-01 | Inspect policies, active sessions, and client configs | Flows require TLS; clients verify hostname/cert |
| Compromised app credentials do not yield admin rights | DB-IAM-01 | Inspect effective privileges and test prohibited actions | Runtime account cannot perform admin or out-of-scope DDL |
| Detect unauthorized privilege changes | DB-AUD-01 | Trigger controlled test event, locate in central logs | Event includes timestamp, actor, asset, and outcome |
| Recoverable after an incident | DB-REC-01 | Check encrypted backups and conduct restore rehearsal | Restore succeeds within approved RPO/RTO |

## 5. Technical example with self-managed PostgreSQL 16

This section illustrates translating security requirements into configurations and evidence. **Do not apply samples verbatim in production**: addresses, certificate paths, permissions, log settings, and restart/reload procedures must be tailored, tested, and approved for the real system. On managed PostgreSQL, equivalent settings live in service parameter groups or provider APIs rather than directly accessible files.

### 5.1. Server settings

Example parameters in `postgresql.conf` or equivalent configuration management:

```ini
# Listen only on the internal interface within the DB subnet
listen_addresses = '10.20.0.10'

# Enable TLS for connections configured to use TLS
ssl = on
ssl_cert_file = '/etc/postgresql/tls/server.crt'
ssl_key_file = '/etc/postgresql/tls/server.key'
ssl_min_protocol_version = 'TLSv1.2'

# Newly set passwords use SCRAM format
password_encryption = 'scram-sha-256'

# Log connections, but check volume and privacy before rollout
log_connections = on
log_disconnections = on
```

Commonly misunderstood points:

- `listen_addresses` controls only which interfaces the DBMS binds to; firewall/network policies are still required.
- `ssl = on` enables TLS; **it does not automatically force all clients to use TLS**.
- `password_encryption = 'scram-sha-256'` governs how **subsequently set** passwords are stored; it does not automatically rehash old passwords.
- `ssl_min_protocol_version = 'TLSv1.2'` is a compatibility example; actual minimums depend on regulations and client support.
- Settings may require a **reload or restart**. Pending-restart changes not yet in effect must be reported separately.
- Certificates, private keys, and file permissions must be securely managed; the paths above are illustrative only.

### 5.2. Connection authentication rules

Example **excerpt** of `pg_hba.conf` for application access from an approved subnet:

```conf
# Rule allowing application access over TLS, preceding broad reject rules
hostssl appdb app_runtime 10.20.5.0/24 scram-sha-256

# Reject other TCP/IP connections unless matched by an approved rule above
host all all 0.0.0.0/0 reject
host all all ::0/0 reject
```

In PostgreSQL, `pg_hba.conf` is evaluated **top-down, matching the first matching line**. The example omits administrative, monitoring, backup, or replication paths; those must be designed and approved separately. Placing an overly broad allow line above renders the reject lines below ineffective for those connections. Unix-domain sockets also have separate `local` rules.

On PostgreSQL clients, settings equivalent to `sslmode=verify-full` with a trusted CA and matching hostname enforce server certificate verification. Client configuration must be checked alongside actual connection strings and driver libraries; some tools have differing defaults.

### 5.3. Role separation and least privilege

Illustrative SQL for database `appdb` containing schema `billing` and table `billing.orders`. Schema/table grants must execute inside the **exact `appdb` database**:

```sql
-- Runtime role with no administrative privileges.
-- Credentials are provisioned via a separate secrets workflow, never hardcoded here.
CREATE ROLE app_runtime
  LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;

GRANT CONNECT ON DATABASE appdb TO app_runtime;
GRANT USAGE ON SCHEMA billing TO app_runtime;
GRANT SELECT, INSERT ON TABLE billing.orders TO app_runtime;
```

This illustrates **granted** permissions, not proof of full **effective privileges**: check role membership, default privileges from `PUBLIC`, object ownership, other schema permissions, and new permissions introduced by migrations. If the application needs UPDATE, DELETE, or sequence permissions, add them selectively after functional analysis. Avoid superuser rights or `GRANT ALL` as a quick fix for connection errors.

### 5.4. Reading actual state with read-only SQL

These observational queries require an appropriately privileged monitoring account:

```sql
-- Effective parameters; pending_restart=true flags changes awaiting restart.
SELECT name, setting, source, pending_restart
FROM pg_settings
WHERE name IN (
  'listen_addresses',
  'ssl',
  'ssl_min_protocol_version',
  'password_encryption',
  'log_connections',
  'log_disconnections'
)
ORDER BY name;

-- Application role attributes: does not replace membership/grant checks.
SELECT rolname, rolsuper, rolcreatedb, rolcreaterole, rolreplication
FROM pg_roles
WHERE rolname = 'app_runtime';

-- Are active sessions using TLS?
SELECT a.usename, a.datname, a.client_addr, s.ssl, s.version, s.cipher
FROM pg_stat_activity AS a
JOIN pg_stat_ssl AS s USING (pid)
WHERE a.usename = 'app_runtime';

-- Detect pg_hba.conf lines with parse errors in the current file.
SELECT line_number, type, auth_method, error
FROM pg_hba_file_rules
WHERE error IS NOT NULL;
```

These queries carry important limitations:

- `pg_stat_ssl` describes TLS on **currently observed sessions**; it proves neither that clients verify hostnames nor that closed past sessions avoided unencrypted connections.
- `pg_hba_file_rules` reflects the parsed file on disk; an edited file may not have been **reloaded successfully**. Supplement with reload logs, connectivity checks, and effective configuration evidence.
- Role attribute lists do not cover permissions inherited via role memberships, schemas/tables/columns, or object ownership.
- Some data may be restricted by monitoring privileges; insufficient privileges must record **UNKNOWN**, never inferred as PASS.

### 5.5. Controls outside PostgreSQL configuration files

Self-managed PostgreSQL does not fulfill all encryption-at-rest, snapshot, and backup requirements through those parameters alone. Verify disk/cloud encryption, backup read permissions, backup encryption, retention, restore capability, firewalls, and OS/infrastructure change logging. For managed databases, also verify provider options: public accessibility, parameter groups, IAM, KMS keys, backup retention, multi-zone/replicas, and control-plane audit logs.

## 6. Distinguishing configuration checks from compliance proof

An assurance program should verify these layers in sequence:

```mermaid
flowchart TD
    A["Risks, security requirements"] --> B["Approved database baseline"]
    B --> C["Expected config in Git/IaC/parameter group"]
    C --> D["Approved deployment"]
    D --> E["Observe actual database and infrastructure state"]
    E --> F{"Compare against effective baseline"}
    F -->|PASS| G["Store evidence and monitor continuously"]
    F -->|FAIL| H["Record finding, assess risk, remediate"]
    F -->|UNKNOWN| I["Add permissions, inventory, or observation data"]
    H --> E
    I --> E
```

| Method | Can conclude | Cannot conclude yet |
| --- | --- | --- |
| File/IaC review | Desired content in the reviewed version | That the running instance applied it properly |
| DBMS/runtime query | Effective values at query time | That all past connections were secure |
| Role/grant review | Observable privilege grant paths | That no access paths exist via app or OS |
| Reachability test | Whether connections succeed/fail from specific test points | That every Internet/internal source is blocked |
| Log test | Test event reached destination with right fields and timestamp | That all historical events remain intact |
| Restore rehearsal | Selected backup can recover under the test scenario | That every backup always restores cleanly |

For each check, clearly define **PASS**, **FAIL**, **UNKNOWN**, and **EXCEPTION**:

- `PASS`: applicability conditions and evidence are sufficient, and actual values satisfy the baseline.
- `FAIL`: a baseline-violating condition is observed.
- `UNKNOWN`: reliable data unavailable, scan failed, insufficient permissions, or scope undetermined.
- `EXCEPTION`: discrepancy exists yet risk acceptance is approved for a specific scope and time period; still reported separately, never counted as PASS.

An asset unscanned due to missing permissions must remain in the total assets to assess. Dropping it from the denominator makes dashboards look clean while hiding unprotected areas.

## 7. Evidence for a database check result

A minimal evidence record should answer: **what was checked, on which asset, when, against which standard version, what was observed, and who handles it**.

```json
{
  "assetId": "prod/db-cluster-01/appdb",
  "engine": "PostgreSQL",
  "engineMajorVersion": 16,
  "baselineId": "DB-PROD-POSTGRES",
  "baselineVersion": "1.0.0",
  "ruleId": "DB-TLS-01",
  "observedAt": "2026-11-28T03:10:00Z",
  "source": "runtime-session-and-client-config",
  "result": "FAIL",
  "findingId": "CFG-DB-024",
  "evidenceRef": "evidence://db/prod/CFG-DB-024"
}
```

*This is a hypothetical record to illustrate structure, not evidence from a real system.*

For TLS rules, the record must link to server policy checks, observed TLS sessions, client certificate validation configuration, and tests from relevant application flows. A single `ssl=on` line is insufficient basis to evaluate all of DB-TLS-01.

For audit or investigation use, add collector identifier, evaluator version, raw data hash/checksum, executing user or service account, timezone-aware timestamp, result expiration time, access-controlled path to evidence, and decision change history. Retain what is needed for verification while **excluding passwords, tokens, private keys, table data, and unnecessary sensitive info**.

## 8. Detecting configuration drift and handling changes

**Configuration drift** occurs when actual configuration no longer matches the applicable baseline or approved desired configuration. Typical causes include:

1. A DBA modifies a parameter directly during an incident and forgets to update the change request.
2. Cloud console edits change public accessibility, security groups, or backup retention.
3. Migration scripts grant overly broad permissions or create roles absent from the baseline.
4. Engine upgrades alter default settings or auth compatibility.
5. Config rollout fails; files updated yet server never reloaded/restarted, leaving old effective values.
6. Restoring a snapshot from another environment brings over inappropriate configs or roles.

Drift does not automatically equal a security incident; confirm impact, change source, and approval validity.

### Finding handling workflow

1. **Confirm:** compare actual against the exact effective baseline/version; rule out parser bugs, stale data, or out-of-scope assets.
2. **Prioritize:** weigh broadened privileges, data sensitivity, exploitability, customer scope, and exposure duration.
3. **Assign accountability:** set owner, ticket, risk-based SLA deadline, and initial evidence.
4. **Remediate:** fix through approved configuration management, migrations, or parameter groups; test in a representative environment and prepare rollback.
5. **Retest:** re-verify **effective** configuration, access paths, and audit logs; record post-remediation evidence.
6. **Prevent recurrence:** adjust CI/CD guardrails, cloud console permissions, policies, or alerts.

**Never "resolve" a FAIL simply by editing the baseline to match a misconfigured system.** If a change request is genuinely valid, the new baseline version must undergo risk assessment, testing, and approval first.

### Exception management

Configuration exceptions—such as a legacy app unable to support a new authentication method—must specify exempted rule, asset list, justification, residual risk, compensating controls, approver, expiration date, and sunset plan. An expired exception must automatically return to the remediation queue and appear in assurance reports.

## 9. Scenario: TLS configuration for a payment database

A payment system has `payment-api` connecting to PostgreSQL inside a private subnet. Config docs state `ssl=on`; an initial automated report marks DB-TLS-01 as PASS. During review, security discovers an ETL client using loose certificate validation and legacy connections capable of matching a rule permitting non-TLS connections.

**Re-evaluating evidence:**

1. **Define scope:** API, ETL, reporting, backups, replication, and service accounts connecting to the instance.
2. **Observe policy:** read connection authentication rules in order, TLS parameters, proxy configs, and provider-enforced TLS settings if any.
3. **Observe runtime:** inspect active sessions, client sources, and transport methods; map to each application. Also check client trust stores and hostname verification configs.
4. **Conclude:** DB-TLS-01 = FAIL if in-scope flows can connect unprotected or fail to verify the server properly; update the finding with evidence. Unobserved flows must be marked UNKNOWN with follow-up tests.
5. **Remediate:** tighten server policy, update drivers/clients, issue appropriate certificates, test compatibility, roll out as planned, and verify legacy connections are replaced.
6. **Close finding:** only upon collecting fresh evidence for server policy, client behavior, and live testing; preserve prior FAIL history for auditing.

The lesson here is that **one component's setting is merely an input**. Assurance conclusions must rest on the actual connection chain and full system scope.

## 10. Integrating checks into the development and operations lifecycle

| Stage | Activities | Artifacts to retain |
| --- | --- | --- |
| Design | Data classification, threat model, define baseline and owners | Approved baseline, risk/control mapping |
| Pull request | Review IaC, DB migrations, role grants, parameter changes, secret references | Diffs and policy check results, approvals |
| Pre-deploy | Test configs, driver compatibility, backup impact, and rollback | Test reports and deployment plans |
| Post-deploy | Query runtime values, inspect permissions, TLS, network paths, and sample logs | Evidence snapshots and release versions |
| Continuous operations | Drift scans, new privilege detection, change logs, backup checks | Findings, coverage dashboards, remediation history |
| Periodic / post-incident | Review exceptions, restore tests, update baseline for engine versions/risks | Review minutes and approval decisions |

In CI/CD, gates can block critical violations such as granting superuser to runtime roles or opening public endpoints; other controls require runtime evaluation post-deploy. Gates must distinguish FAIL from data collection errors and provide logged emergency bypasses to minimize both security gaps and operational disruptions.

## 11. Measuring configuration assurance quality

| Metric | Interpretation and caveats |
| --- | --- |
| **Asset coverage** | Database assets with valid check evidence / total in-scope database assets; disclose inventory source |
| **Rule coverage** | Evaluated applicable asset–rule pairs / total mandatory asset–rule pairs; include non-automatable rules |
| **Compliance rate** | Passing asset–rule pairs / validly evaluated pairs per reporting rules; always disclose FAIL/UNKNOWN/EXCEPTION separately |
| **Mean time to remediate** | Time from detection to passing retest; segment by severity and asset class |
| **Configuration drift recurrence** | Findings recurring after remediation, reflecting effectiveness of preventive controls |
| **Overdue exceptions** | Exceptions past expiration or lacking updated risk reviews |
| **Recovery assurance** | Share of successful restore rehearsals within required scope and cadence; report actual RPO/RTO |

Never optimize PASS rates by shrinking scan scope. A sound assurance program makes clear **which assets could not be checked**, which controls have expired evidence, and which risks were temporarily accepted.

## 12. Common implementation mistakes

- **Treating Git configs as sole evidence:** misses edits via DBA console, cloud APIs, and runtime.
- **Concluding TLS security from `ssl=on` alone:** fails to check TLS-enforcing rules and client certificate verification.
- **Checking only `superuser=false`:** ignores role inheritance, grants, ownership, and object-level permissions.
- **Assuming backups are encrypted because primary DB uses encryption:** misses exports, snapshots, storage replicas, or key access.
- **Logging all SQL statements:** risks exposing personal data/secrets and exhausting log storage.
- **Permitting untracked direct config changes:** loses visibility into active baseline versions and approvers.
- **Equating scan errors with PASS:** hides databases lacking collection permissions or missing from inventory.
- **Skipping restore tests:** relying on "backup job successful" without verifying usability of copies.
- **Applying benchmarks mechanically:** ignoring DB engine/version, business features, and operational impact testing.

## 13. Self-assessment exercises

1. A PostgreSQL instance in a private subnet has `ssl=on`, yet `pg_hba.conf` retains a `host ... scram-sha-256` rule for the application subnet. Is there sufficient evidence to conclude application connections enforce TLS? What else must be checked?
2. The `order-api` account lacks the superuser attribute yet inherits a role with `CREATE` privileges in a sensitive schema. How should the least-privilege rule evaluate this?
3. A cloud parameter group sets audit logging properly, yet zero events arrive in centralized logs. What should the audit rule outcome be, and what evidence should be collected next?
4. Database A passes 20 rules; in-scope database B cannot be scanned due to missing permissions. How should the dashboard present coverage and compliance to avoid misleading readers?
5. An incident forces a DBA to change connection limits via the console. Describe the emergency approval workflow, baseline reconciliation, post-implementation review, rollback, and evidence to retain.

**Guidance for learners:** each answer should explicitly identify the security requirement, in-scope assets/flows, effective configuration, evidence sources, evaluation outcome, and post-evaluation actions.

## 14. References

- **NIST SP 800-128 – Guide for Security-Focused Configuration Management of Information Systems:** establishing, tracking, and managing security-oriented configurations.
- **NIST SP 800-53 – Configuration Management (CM), Access Control (AC), Identification and Authentication (IA), Audit and Accountability (AU):** control families for tracing requirements, configurations, and evidence.
- **CIS Benchmarks** for respective DBMSs and versions: hardening reference sources; evaluate applicability, exceptions, and impact.
- **PostgreSQL Documentation** on *Server Configuration*, *Client Authentication*, *SSL Support*, *Database Roles*, *Privileges*, *Monitoring Database Activity*, and *Backup and Restore*: reference for verifying exact syntax and semantics of the deployed version.
- **Managed database provider security documentation:** specific references for network access, parameter configuration, encryption, IAM, backups, and auditing under the shared responsibility model.

Database configuration achieves **security assurance** only when an organization can link each risk to a baseline rule, measure running state, store verifiable evidence, and prove drift remediation. This turns isolated configuration values into a continuous security assurance program across development and operations.
