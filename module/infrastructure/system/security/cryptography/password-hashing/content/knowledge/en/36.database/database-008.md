# Auditing Authentication Table Access

An application stores password verifiers in `auth.password_credentials`. An operations engineer discovers a service account ran tens of thousands of `SELECT` queries against this table overnight. Administrators check the application login logs and see nothing unusual: no mass failed logins, no password reset spikes. The problem is that **application login logs do not necessarily observe direct SQL access**, especially when queries arrive via DB admin accounts, backup tools, a compromised service, or replication paths.

**Auditing authentication table access** is the practice of recording, protecting, monitoring, and reviewing **reads, creations, modifications, deletions, exports, and permission changes** touching authentication data. Its goal is answering *who accessed it, under what privileges, when, via which path, for what purpose, across which data scope, and whether it complied with policy*—while **never turning the audit log into another copy of passwords, password hashes, reset tokens, or MFA secrets**.

The article **"Auditing Authentication Table Access"** belongs to the **Database** chapter of the `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` module. The module teaches how to store and verify passwords safely against offline guessing, distinguish password hashing from standard encryption, compare Argon2id, bcrypt, scrypt, and PBKDF2, and implement salts, work factors, hash upgrades, and login flow protections. This article bridges those principles to **verifier access auditing, DB permissions, credential mutation tracking, bulk-read detection, and protecting the audit trail itself** in real application systems.

## 1. Audit Scope: Which Data Counts as "Authentication Tables"?

Do not audit only a single table named `users`. An application often spreads authentication data across several places:

| Data Group | Example Fields or Tables | Why Is It Sensitive? |
| --- | --- | --- |
| **Password verifiers** | `password_verifier` holding Argon2id PHC strings, bcrypt hashes, or salted PBKDF2/scrypt derived keys | Copying enables **offline guessing** |
| **Credential policy/versions** | `algorithm`, `input_policy`, `credential_version`, `password_changed_at` | Tampering can break verification, downgrade KDFs, or overwrite credentials |
| **Account states** | `disabled`, `password_change_required`, `security_event_version` | Tampering can unblock accounts or clear security flags |
| **MFA / authenticator bindings** | WebAuthn credential metadata/public keys, protected TOTP seeds | Altering bindings opens unauthorized login paths; TOTP seeds are secrets |
| **Recovery and resets** | Token digests, token grants, expirations, `used_at`, recovery code verifiers | May be replayed, hijacked, or scope-altered |
| **Sessions / refresh tokens** | Opaque session ID digests, `auth_epoch`, revocation states | Unblocking old sessions preserves access post-reset |
| **Audits / approvals / policies** | Records of who changed credentials, reasons, break-glass approvals | Can be deleted/altered to cover tracks |
| **Indirect copies** | Backups, snapshots, read replicas, CDC streams, Redis verifier caches, data exports | Hold identical data even outside the primary table |

**Salt usually does not require secrecy**, yet when stored alongside a derived hash inside a verifier, the whole record remains a sensitive asset. **Pepper**, if used, must stay outside the database per evaluated design; auditing secret-manager/HSM access is a **complementary** control, never a reason to log pepper into audit trails.

### Why Does Reading Password Hashes Warrant Monitoring?

An attacker does not need plaintext passwords immediately. Stealing Argon2id, bcrypt, scrypt, or PBKDF2 hashes across many accounts lets them test candidates on **their own hardware**; login API rate limits no longer apply. Distinct salts and proper work factors raise guessing costs, yet **cannot prevent record copying**.

Auditing therefore supports **anomaly detection and leak investigation**, paired with preventive layers: least privilege, network segmentation, backup/export controls, and DB admin governance.

## 2. Distinguishing Application, DB, and Infrastructure Audits

Three log tiers answer different questions:

| Layer | What Can It Observe? | What Does It Miss? |
| --- | --- | --- |
| **Application authentication audit** | Login success/failure, password verify, change/reset, MFA, business actor, purpose, and request ID | Direct SQL by DBAs, ETL, backups, out-of-band data copies |
| **Database-native audit** | Session/DB principal, SQL `SELECT/INSERT/UPDATE/DELETE`, DDL, privilege changes, depending on tooling | True end user behind a pooled DB account; exact **returned rows** per query are not always determinable |
| **Infrastructure/control-plane audit** | Snapshot creation, backup exports, network ACL openings, cloud IAM grants, secret access, replication/CDC configs | Normal individual password verifications inside application logic |

**Never equate "we logged user logins" with "we audited the `password_credentials` table."** Zero logins might occur while a DBA runs `COPY` or a `SELECT`-privileged service account exfiltrates all verifiers.

Conversely, a DB audit may capture `SELECT` from role `auth_app` yet **cannot identify which end user triggered it** if thousands of users share one connection pool. **Correlate multiple sources** rather than treating self-reported app metadata as absolute DB-native proof.

## 3. Threat Model: Who Can Touch Credentials?

| Actor / Access Path | Scenario | Required Audit Signals |
| --- | --- | --- |
| **Legitimate application** | Login reads one credential by account ID | Service principal, route/purpose, account ref, query outcome, trace |
| **Compromised service** | Auth worker bulk-reads/exports verifiers | Volume, rate, anomalous access by service and tenant |
| **Insider / developer** | Uses broad-privilege SQL console for `SELECT *` | Human principal, ticket/approval, timestamp, query class |
| **Privileged DBA / SRE** | Grants broad rights or disables auditing before exporting | Privilege/DDL/config changes, break-glass events |
| **Backup / restore tooling** | Credential database snapshot leaves cloud account | Control-plane audit, requester, destination, download rights |
| **Replication / CDC** | Connector streams credential table to analytics | Subscription/publication changes, sinks, data volume |
| **Other internal apps** | Reporting service accidentally receives verifier read grants | GRANT/ACL drift, off-purpose queries |
| **Token thief** | Abuses valid service credentials to query | Anomalies in IP, workload identity, timing/volume |
| **Data tamperer** | Alters verifiers, algorithms/costs, or `auth_epoch` | UPDATE/DELETE, versions, actor, reason, affected row count |

A top-level DB administrator can hold simultaneous rights to **read data and interfere with logging**. Storing audits inside the same DB where superusers hold `DELETE` rights **provides no independent tamper-evident proof**. Ship events to a log system with separated administrative permissions, retention, and integrity controls.

## 4. Audit Objectives and Investigation Questions

To be actionable, audits must answer:

1. **Who:** DB principal, workload identity, authenticated human, break-glass session, privilege source.
2. **What:** reading verifiers, changing password hashes, altering account state, creating/deleting backups, modifying `GRANT/ROLE`, disabling auditing.
3. **Which data:** system/tenant/table/field group and **impact scope**, without copying raw hashes into logs.
4. **When:** server/DB timestamps, start/end times if relevant, event ID.
5. **From where:** service/host/region/connection identity, never trusting client-asserted IPs.
6. **Why:** business route, purpose code, verified ticket/approval, whether change was authorized.
7. **Outcome:** succeeded, denied, rolled back, affected row counts or scope estimates.
8. **Anomalies:** bulk queries, off-hours access, privilege escalation, failed-attempt bursts, data routed to unauthorized sinks.
9. **Evidence completeness:** did audit events reach a trusted sink, or were messages dropped, clock-skewed, or tampered with?

**Not every query reveals the exact list of returned rows.** For example, DB-native statement audits log `SELECT ... FROM auth.password_credentials WHERE ...` without automatically proving which app user received data or every row returned to clients. Never claim "row-level SELECT auditing" simply for turning on a SQL statement logging plugin.

## 5. Minimum Events Worth Auditing

An illustrative taxonomy distinguishes:

| Internal Event Code (Example) | Business or Infrastructure Trigger | Severity |
| --- | --- | --- |
| `CREDENTIAL_READ` | App reads verifier to check password or authorized operation | Normal when scoped; watch patterns |
| `CREDENTIAL_BULK_READ` | Query/export returns or attempts reading many verifiers | High alert |
| `CREDENTIAL_CREATED` | Creates password verifier upon signup/enrollment | Change audit |
| `CREDENTIAL_REHASHED` | Lazy rehash after match to raise Argon2id cost | Storage audit; **not a user password change** |
| `PASSWORD_CHANGED` | User changes password after valid reauthentication | Security event impacting sessions |
| `PASSWORD_RESET` | Reset after valid recovery token/proof | High-severity security event |
| `CREDENTIAL_DELETED` | Removes credential or account per policy | Requires authorization proof |
| `ACCOUNT_SECURITY_STATE_CHANGED` | Changes `disabled`, forced-change, epoch | Alert per state class |
| `AUTHENTICATOR_BOUND/REMOVED` | Adds/removes TOTP, passkeys, recovery methods | Governs verification steps and sessions |
| `DB_PRIVILEGE_CHANGED` | `GRANT`, `REVOKE`, role membership edits | High alert |
| `DB_AUDIT_CONFIG_CHANGED` | Disables/edits audit config, retention, exports | Critical alert |
| `BACKUP_EXPORTED` | Snapshots/exports/downloads credential-bearing backups | High alert |
| `CDC_CONFIG_CHANGED` | Modifies publications/subscriptions/consumers | Long-term replication risk |
| `BREAK_GLASS_ACCESS` | Time-bound emergency access | Approval + dedicated review |

**Wrong-password events** are useful authentication signals, yet **not equivalent** to SQL reads of verifiers. One login can emit both `CREDENTIAL_READ` and `PASSWORD_VERIFY_FAILED`; avoid uncontrolled duplicate logging, correlating via trace ID instead of logging passwords or hashes.

## 6. Multi-Layered Audit Collection Architecture

```mermaid
flowchart TD
    U[User / Client] --> API[Auth API over TLS]
    API --> ORCH[Authentication orchestration]
    ORCH --> KDF[Password KDF: Argon2id / legacy]
    ORCH --> DB[(Primary credential DB)]
    ORCH --> APP[App audit: purpose, account ref, outcome]
    DBA[DBA / SQL console / other services] --> DB
    DB --> DBLOG[DB-native SQL/privilege audit]
    DB --> OUTBOX[Transactional outbox for credential changes]
    CLOUD[Backup / Snapshot / IAM / CDC] --> INFRA[Control-plane audit]
    APP --> PIPE[Redaction + bounded log pipeline]
    DBLOG --> PIPE
    OUTBOX --> PIPE
    INFRA --> PIPE
    PIPE --> SINK[(Restricted immutable / append-only audit sink)]
    SINK --> DETECT[Detection, alerting, investigation]
```

Audit pipelines must separate **event emission** from **history modification/deletion**. Normal applications emit events yet **must never delete events after an incident**. Hosting the audit sink in the same DB under the same admin permissions aids debugging yet offers no reliable anti-deletion barrier.

**Never route password data into audits.** Log pipelines must filter metadata, allowlist fields, and reject payloads like `password`, `password_verifier`, `otp`, `reset_token`, and `pepper`.

## 7. Key Limitation: SQL Triggers Cannot Audit `SELECT`

In PostgreSQL, **row-level DML triggers** such as `AFTER UPDATE` observe `OLD` and `NEW` rows on mutations, yet **never fire for normal `SELECT` queries**.

```text
SELECT password_verifier FROM auth.password_credentials WHERE account_id=...;
    -> Row-level INSERT/UPDATE/DELETE trigger: DOES NOT RUN

UPDATE auth.password_credentials SET verifier=... WHERE account_id=...;
    -> AFTER UPDATE trigger: CAN RUN

DELETE FROM auth.password_credentials WHERE account_id=...;
    -> AFTER DELETE trigger: CAN RUN
```

Therefore:

- To audit **direct SQL reads**, use supported DB logging/auditing features (e.g., **pgAudit** on PostgreSQL where permitted), DB access proxies/gateways, or approved cloud provider mechanisms.
- To know **which application user requested a read** in legitimate flows, emit application audits at orchestration with verified identity/purpose.
- To audit **data mutations**, use sanitized-payload triggers or transactional outboxes in business transactions.
- To audit **backups/snapshots/replication**, collect control-plane and admin privilege logs; table triggers miss these read paths entirely.

**Never claim "triggers audit all access" when triggers fire only on UPDATE/DELETE.** Knowing coverage gaps matters more than log volume.

## 8. Identity in Audits: DB Roles Differ from End Users

Web apps commonly pool connections under a shared DB role:

```text
End user 123 -> HTTPS -> auth-service Pod A -> DB role auth_runtime
End user 456 -> HTTPS -> auth-service Pod B -> DB role auth_runtime
DB audit log: principal auth_runtime for both.
```

DB-native auditing identifies the **DB principal**, connection/session, and host/application name depending on config. It **cannot prove** whether end user 123 or 456 triggered it. Conversely, application audits record resolved user IDs and request purposes, though compromised apps can forge metadata.

**Multi-source evidence model:**

| Attribute | Corresponding Trusted Source | Limitation |
| --- | --- | --- |
| `db_principal` | DB server / IAM database authentication | Shared across pooled users |
| `workload_identity` | Service mesh / identity provider / DB connection policy | Stolen identities can still be abused |
| `actor_user_id` | Verified authentication/session layer | Absent prior to login authentication |
| `attempted_identifier_ref` | Privacy-bounded lookup logic | Does not prove caller owns the account |
| `request_id` / `trace_id` | Trusted gateway/service generation | Spoofable if arbitrary client headers are accepted |
| `purpose` | Server-side endpoint/flow policy | Mere claim unless real authorization is checked |
| `approval_id` | Access management / approval ticketing system | Must verify approval status, not blindly accept strings |
| `db_session_id` / connection metadata | DB audit and connection telemetry | Pooling, reuse, and transaction boundaries apply |

PostgreSQL accepts `application_name` or session parameters to help correlation, yet **values declared by connecting clients can be altered**. Never treat `application_name='trusted-auth'` alone as a cryptographic signature or end-user proof.

## 9. Least Privilege Comes Before Auditing

Auditing **detects and supports investigations**; it does not stop authorized principals from reading data. Before cranking up logs, minimize who can read/export verifiers:

1. **Separate credential tables from profile data**; reporting, search, and analytics need no verifier columns.
2. **Split roles by function**: login readers read only verification data; credential writers hold controlled `UPDATE`; admin/backup accounts stay distinct.
3. Never run application runtimes as DB superuser or table owner.
4. Grant **schema/table/column** access strictly as needed; inspect `SECURITY DEFINER` functions/procedures and view paths.
5. Govern role memberships, temporary elevation, and TTL/approved break-glass access.
6. Restrict network paths, DB proxies, hosts, and secret rotations; forbid default `SELECT *` console access in production.
7. Apply RLS/tenant isolation where appropriate, accounting for owners/superusers/`BYPASSRLS` and service-layer bypasses.
8. Review permission drift post-migration and periodically; alert on out-of-window `GRANT`/`ALTER ROLE`.

### PostgreSQL: Least-Privilege Illustration

```sql
-- Illustrative SQL. DBAs must design real roles/schemas and test in LAB.
CREATE SCHEMA IF NOT EXISTS auth;

CREATE TABLE auth.password_credentials (
    account_id BIGINT PRIMARY KEY,
    password_verifier TEXT NOT NULL,
    input_policy TEXT NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1,
    password_changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Prevent PUBLIC from automatically reading sensitive schemas/tables.
REVOKE ALL ON SCHEMA auth FROM PUBLIC;
REVOKE ALL ON TABLE auth.password_credentials FROM PUBLIC;

-- NOLOGIN roles acting as permission groups in this example.
CREATE ROLE auth_credential_reader NOLOGIN;
CREATE ROLE auth_credential_writer NOLOGIN;

GRANT USAGE ON SCHEMA auth TO auth_credential_reader;
GRANT USAGE ON SCHEMA auth TO auth_credential_writer;

-- Reader only needs select columns to verify credentials.
GRANT SELECT (
    account_id, password_verifier, input_policy, credential_version
) ON auth.password_credentials TO auth_credential_reader;

-- Writer may need to read version/hash and update permitted columns.
GRANT SELECT (
    account_id, password_verifier, input_policy, credential_version
) ON auth.password_credentials TO auth_credential_writer;
GRANT UPDATE (
    password_verifier, input_policy, credential_version,
    password_changed_at
) ON auth.password_credentials TO auth_credential_writer;

-- DO NOT GRANT these roles to reporting/analytics/helpdesk by default.
-- INSERT/DELETE for onboarding/cleanup requires dedicated roles or stored
-- procedures with verified authorization and auditing.
```

This SQL only illustrates grants and is **insufficient for production**: accounts holding permissions via owners or role memberships must still be checked; schema/table privileges depend on migration ownership; never assume `REVOKE ... FROM PUBLIC` strips individually granted privileges. Production designs must inventory real grants, backup/replication roles, views/functions, RLS, and application enforcement.

**Column-only permissions do not guarantee tenant isolation.** If a reader can `SELECT password_verifier` across all accounts, a compromised app can bulk-read every row. Add query-shape guards, authorization, DB monitoring, or tenant-isolation architectures when required by the threat model.

## 10. PostgreSQL DB-Native Auditing: Right Tools and Limitations

For PostgreSQL, **pgAudit** is a popular extension for session/object auditing across SQL classes. Support, installation, and tunable parameters vary across managed cloud databases. Always consult exact PostgreSQL/pgAudit documentation and obtain DBA/security approval.

**Illustrative** configuration example—do not apply blindly to production:

```text
# Some pgAudit settings are server-level or require preload/restart.
# Toggling must go through change control and permission checks.

shared_preload_libraries = 'pgaudit'
pgaudit.log = 'read, write, ddl, role'
pgaudit.log_parameter = off

# Statement/parameter logging limits must be tested on the exact version.
# "read" can generate huge log volume under heavy workloads.
```

**Key distinctions:**

- pgAudit records **statements and involved objects** per configuration, helping spot direct `SELECT` queries outside the app.
- Never assume pgAudit automatically lists **every exact row returned**. Knowing which record an app read requires application/query auditing; direct DB console reads require investigating statements and access logs.
- Carefully evaluate `pgaudit.log_parameter` and bind-value logging; plaintext passwords, reset tokens, or new password verifiers can appear inside **SQL parameters for INSERT/UPDATE/login** if logged unchecked.
- Logging `SELECT *` can expose **table names, query structures, WHERE clauses, and occasionally sensitive literals**. SQL audit logs themselves require tight access controls.
- Auditing cannot detect every physical disk/snapshot/replication read. Combine DB logs with infrastructure controls and access governance.

### `log_statement` Does Not Replace an Audit Plan

PostgreSQL offers SQL statement and slow-query logging options. Useful for operations, yet **never enable unconditionally cluster-wide**: they can log passwords/reset tokens sent as literals or binds, produce massive logs, and widen verifier exposure. `pg_stat_statements` aggregates query shapes and performance, **not per-user, per-record access logs**.

**Required actions:** design object coverage, redaction rules, retention, investigation workflows, log-sink permissions, and test against SQL containing secrets **before deploying audit logging**.

## 11. UPDATE/DELETE Triggers: Audit Changes, Never Copy Hashes

Row triggers provide strong evidence when a password verifier changes, is deleted, or updates versions. Designs must **record change metadata**, never copying `OLD.password_verifier` or `NEW.password_verifier` into audit tables. An audit table holding old and new hashes becomes an **offline guessing treasure trove**, often retaining revoked hashes far longer than the live table.

### Illustrative PostgreSQL SQL

```sql
-- Educational code. Do not run verbatim in production without reviewing
-- role ownership, search_path, trigger privileges, and retention.

CREATE SCHEMA IF NOT EXISTS audit;

CREATE TABLE audit.credential_mutations (
    id BIGSERIAL PRIMARY KEY,
    event_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    table_name TEXT NOT NULL,
    operation TEXT NOT NULL,
    account_id BIGINT NOT NULL,
    db_session_principal TEXT NOT NULL,
    credential_version_before BIGINT,
    credential_version_after BIGINT,
    verifier_changed BOOLEAN NOT NULL,
    input_policy_changed BOOLEAN NOT NULL,
    transaction_id BIGINT NOT NULL
);

-- Function created by a restricted role writing only to the audit schema
-- without dynamic SQL. The audit schema must have tight ACLs.
CREATE OR REPLACE FUNCTION audit.log_credential_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, audit
AS $function$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        INSERT INTO audit.credential_mutations (
            table_name, operation, account_id, db_session_principal,
            credential_version_before, credential_version_after,
            verifier_changed, input_policy_changed, transaction_id
        ) VALUES (
            TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
            TG_OP,
            NEW.account_id,
            session_user,
            OLD.credential_version,
            NEW.credential_version,
            OLD.password_verifier IS DISTINCT FROM NEW.password_verifier,
            OLD.input_policy IS DISTINCT FROM NEW.input_policy,
            txid_current()
        );
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO audit.credential_mutations (
            table_name, operation, account_id, db_session_principal,
            credential_version_before, credential_version_after,
            verifier_changed, input_policy_changed, transaction_id
        ) VALUES (
            TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
            TG_OP,
            OLD.account_id,
            session_user,
            OLD.credential_version,
            NULL,
            TRUE,
            FALSE,
            txid_current()
        );
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'Unsupported operation for credential audit trigger';
END;
$function$;

CREATE TRIGGER audit_credential_update_delete
AFTER UPDATE OR DELETE ON auth.password_credentials
FOR EACH ROW EXECUTE FUNCTION audit.log_credential_mutation();
```

**Narrow scope notes:**

- Trigger covers **UPDATE/DELETE**, **never** `SELECT`, and does not yet audit `INSERT`. In production, cover credential creation (via app/outbox or separate INSERT trigger), DDL, GRANTs, and backup actions.
- `SECURITY DEFINER` runs under the function owner's privileges—a sensitive feature requiring tight control of **owner, EXECUTE grants, `search_path`, the audit schema, and all dependencies**, preventing untrusted roles from altering functions/schemas and forbidding dynamic SQL from input.
- `session_user` is the DB session principal, **not automatically the end user**. Under connection pooling, it usually shows only the application role.
- `txid_current()` supplies a correlation transaction ID, **not a substitute for immutable transaction audit logs**.
- **Trigger logs share the same transaction.** If UPDATE rolls back, the INSERT into `audit.credential_mutations` rolls back too. Investigating **failed write attempts** requires DB-native statement/transaction logging or an independent channel.
- Triggers never need `OLD.password_verifier`/`NEW.password_verifier` to detect changes. Boolean `verifier_changed` plus before/after versions answer most forensic questions.
- **Never log full SQL UPDATEs with bind parameters** elsewhere if they contain plaintext passwords, new verifiers, or reset tokens. A safe trigger does not make surrounding loggers safe.

### Why Avoid Storing "Old Hashes for Forensics"?

Replaced old password hashes **are no longer needed for login**, yet remain crackable; many users reuse passwords across services. Retaining every historical PHC string inside audit tables multiplies offline targets if the audit DB/backup is breached. Where forensic evidence is strictly mandated, enforce **explicit legal/policy justification, encryption and strict access, minimal retention, and security review**—never store full old hashes as a default audit habit.

## 12. Auditing `SELECT` at the Application Tier: Actor, Purpose, and Scope

Reading a verifier to check a password is expected at login, yet the app must tie reads to **authorized request purposes**, spotting anomalous reads or support/analytics paths reusing repositories improperly.

**API-mocked** Python example; `repo`, `audit_sink`, and `authorization` are hypothetical interfaces:

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class CredentialReadPurpose(str, Enum):
    LOGIN_VERIFY = "login_verify"
    PASSWORD_CHANGE_VERIFY = "password_change_verify"
    PASSWORD_REHASH = "password_rehash"
    RECOVERY_FINALIZE = "recovery_finalize"


@dataclass(frozen=True)
class CredentialReadContext:
    tenant_id: str
    target_account_id: str
    workload_identity: str
    request_id: str
    purpose: CredentialReadPurpose
    # Must never hold candidate passwords, tokens, OTPs, or verifiers.


@dataclass(frozen=True)
class CredentialAuditEvent:
    event_type: str
    request_id: str
    tenant_id: str
    target_account_id: str
    workload_identity: str
    purpose: str
    outcome: str
    record_version: int | None


class CredentialAuditSink(Protocol):
    def emit(self, event: CredentialAuditEvent) -> None: ...


def read_verifier_for_authorized_purpose(
    context: CredentialReadContext,
    *,
    authorization,
    repo,
    audit_sink: CredentialAuditSink,
):
    # Authorization checked server-side from workload/purpose,
    # NEVER trusting a purpose field self-declared by an HTTP client.
    if not authorization.allows_credential_read(context):
        audit_sink.emit(CredentialAuditEvent(
            event_type="CREDENTIAL_READ",
            request_id=context.request_id,
            tenant_id=context.tenant_id,
            target_account_id=context.target_account_id,
            workload_identity=context.workload_identity,
            purpose=context.purpose.value,
            outcome="DENIED",
            record_version=None,
        ))
        raise PermissionError("credential read denied")

    try:
        # Repository fetches only the credential for authorized tenant/account.
        # Returned value holds sensitive verifier: NEVER dump into logs.
        record = repo.read_credential(
            context.tenant_id, context.target_account_id
        )
    except Exception:
        audit_sink.emit(CredentialAuditEvent(
            event_type="CREDENTIAL_READ",
            request_id=context.request_id,
            tenant_id=context.tenant_id,
            target_account_id=context.target_account_id,
            workload_identity=context.workload_identity,
            purpose=context.purpose.value,
            outcome="ERROR",
            record_version=None,
        ))
        raise

    audit_sink.emit(CredentialAuditEvent(
        event_type="CREDENTIAL_READ",
        request_id=context.request_id,
        tenant_id=context.tenant_id,
        target_account_id=context.target_account_id,
        workload_identity=context.workload_identity,
        purpose=context.purpose.value,
        outcome="FOUND" if record is not None else "NOT_FOUND",
        record_version=(
            record.credential_version if record is not None else None
        ),
    ))
    return record
```

**Limitations of this example:**

1. Educational wrapper, **not a complete login endpoint**. Authorization, rate limiting, KDF concurrency, MFA, and sessions live in other layers.
2. Audit events **carry metadata only**—zero passwords, PHC verifiers, salts, reset tokens, pepper, TOTP seeds, or secret keys.
3. Uses `FOUND/NOT_FOUND` in **internal audits**; unauthenticated public responses must never disclose account existence.
4. `purpose` must be set by authorized routes/orchestration, **never accepting arbitrary client strings** as authorization.
5. `request_id` is generated/validated by trusted infrastructure, never blindly adopting raw client headers as tamper-proof evidence.
6. If `audit_sink.emit()` fails, behavior depends on implementation. Production needs an explicit **audit availability policy**: privileged/bulk reads may require failing closed, while routine logins need bounded queues, alerting, and loss tracking per requirements. Never assume events persisted just because `emit()` returned.
7. Direct DB queries **bypass the wrapper**, which is why DB-native auditing and access controls remain essential.
8. Driver exceptions can embed sensitive data. Never log raw `str(exc)` or SQL bind parameters externally without redaction.

### Should Every Login Emit an Individual Audit Event?

Depends on traffic scale and regulatory/operational mandates. High-volume systems may aggregate metrics for ordinary password verifications while sampling or logging risk events, yet **never substitute sampling for mandatory evidence** on privileged access, bulk reads, or credential mutations. Clearly distinguish **mandatory lossless** events from aggregatable ones, with explicit log-loss monitoring.

## 13. Designing Audit Event Schemas: Just Enough to Investigate

A logical schema might look like:

```json
{
  "schema_version": 1,
  "event_id": "random-opaque-event-id",
  "occurred_at": "2026-11-29T10:00:00Z",
  "received_at": "2026-11-29T10:00:01Z",
  "event_type": "CREDENTIAL_READ",
  "outcome": "AUTHORIZED",
  "actor_type": "SERVICE",
  "workload_identity": "auth-service",
  "db_principal": "auth_runtime",
  "tenant_ref": "opaque-tenant-ref",
  "target_account_ref": "opaque-account-ref",
  "request_id": "trusted-generated-request-id",
  "purpose": "LOGIN_VERIFY",
  "table": "auth.password_credentials",
  "operation": "SELECT",
  "record_count": 1,
  "credential_version": 12,
  "approval_ref": null
}
```

This is a **synthetic metadata example**, not a real event or mandatory standard. Many systems represent `target_account_ref` using pseudonymous/HMAC identifiers with separately managed keys, enabling investigators to correlate without leaking emails/usernames across broad log consumers.

### Fields to Include

| Field | Meaning | Security Note |
| --- | --- | --- |
| `event_id` | Event identifier for dedup/idempotency | Generate opaquely; never hash passwords/hashes as IDs |
| `occurred_at`, `received_at` | Source and ingestion timestamps | Skew across clocks/networks; never use timestamp alone for ordering |
| `actor_type`/`workload_identity` | Distinguishes user, service, DBA, backup job | Must come from trusted identity |
| `db_principal` | DB connection role | May be a shared pool role |
| `purpose`, `request_id` | Links business flow and trace | Accept only server-determined purposes |
| `target_account_ref`/`tenant_ref` | Access scope | Pseudonymize/restrict; avoid raw emails unless needed |
| `table`/`operation` | Query or mutation type | Never include raw SQL literals holding secrets |
| `record_count` | Estimated/actual accessed row count | Distinguish estimated vs. actual; avoid over-claiming |
| `credential_version` | Tracks CAS/stale reads | No need for full verifier |
| `approval_ref` | Break-glass ticket/session | Verify approval status externally beyond the event |
| `outcome`/`error_code` | Authorized, denied, failed, committed, rolled back | Never log sensitive exception bodies |

### Fields That Must Never Enter Audit Payloads

**Never store**:

- Plaintext passwords at any stage, even post-`NFC` or Base64-encoded.
- Full Argon2id PHC hashes, bcrypt hashes, PBKDF2/scrypt derived keys, or backups holding them.
- Pepper/HSM keys, secret JWT signing keys, TOTP secrets, WebAuthn private keys.
- Active raw reset tokens, recovery codes, or opaque session/refresh tokens.
- SQL strings with password literals or bind parameters holding secrets.
- Request bodies, Authorization headers, Cookie headers, or stack traces with sensitive payloads.

**Salt is not secret**, yet usually has no place in audit logs. Together with the derived hash it forms an offline-crackable verifier, so **never use salt's public nature as an excuse to log the whole verifier**.

## 14. Outboxes, Transactions, and "Attempted" vs. "Committed"

Replacing a password verifier with a new Argon2id hash must be an authorized transactional action. If an audit event claims "password changed" prior to DB commit and the transaction rolls back, logs **falsely assert a change that never happened**.

Pattern:

```text
1. Validate grant/proof and password policy.
2. Hash new password via appropriate Argon2id/scrypt/bcrypt/PBKDF2
   with fresh salt; DO NOT hold long DB transactions across KDF work if avoidable.
3. BEGIN TRANSACTION:
     - verify account/credential_version/grant remain valid
     - UPDATE verifier + input_policy + credential_version
     - consume single-use reset grant, update state/epoch per policy
     - INSERT audit/outbox metadata, zero passwords/hashes
   COMMIT
4. Worker ships outbox events to audit sink with retries and dedup.
5. Never emit committed PASSWORD_CHANGED if the transaction failed.
```

```mermaid
sequenceDiagram
    participant C as Client/Auth flow
    participant K as Password KDF
    participant DB as Credential DB
    participant O as Outbox publisher
    participant S as Protected audit sink
    C->>K: Hash new password (never log plaintext)
    K-->>C: New verifier, salt/params inside PHC
    C->>DB: BEGIN + CAS verifier/version + consume grant
    C->>DB: INSERT outbox event (metadata only)
    DB-->>C: COMMIT success
    C-->>C: Mark operation committed
    O->>DB: Read unpublished outbox rows
    O->>S: Publish event_id (idempotent)
    S-->>O: Acknowledged
    O->>DB: Mark published
```

**Outboxes provide retryable delivery**, yet do not make the audit sink part of the DB transaction. Handle **duplicates** (`event_id`), **out-of-order** arrival (versions), **lag**, and **publisher outages**; monitor unpublished event age. An event in the outbox not yet acked by the sink is **pending**, not yet independently tamper-protected.

### How to Audit Denied or Rolled-Back Attempts

Same-transaction triggers and outboxes roll back on failed mutations. To audit "DBA tried updating a verifier and was denied" or "invalid reset grant," use **DB-native audits or a separate app security event pipeline** rather than relying solely on in-transaction triggers. Distinguish:

| Event | Meaning |
| --- | --- |
| `CREDENTIAL_UPDATE_ATTEMPTED` | Attempt observed, **not necessarily committed** |
| `CREDENTIAL_UPDATE_DENIED` | Blocked by policy/authorization |
| `CREDENTIAL_UPDATE_FAILED` | DB/transaction or dependency error |
| `CREDENTIAL_REHASH_COMMITTED` | Storage verifier updated via CAS |
| `PASSWORD_CHANGE_COMMITTED` | User genuinely changed secret via authorized flow |

Never build dashboards counting every attempt as a successful password change. A lazy rehash of the same old password to raise memory cost **is not a user password change event**.

## 15. CAS, Rehashing, and Auditing Credential Versions

When raising work factors or moving from bcrypt/PBKDF2 to Argon2id, services create new verifiers after valid logins. Ensure **audits stay accurate** and rehashes never overwrite concurrent password changes.

```text
T0: DB verifier H0, credential_version=7.
T1: Login reads H0/v7, verifies password -> MATCH.
T2: User resets password via valid recovery -> H2/v8 COMMIT.
T3: Login finishes lazy rehash H1 (for old password).

WRONG:
    UPDATE verifier=H1 WHERE account_id=A;
    -> Overwrites H2 and revives old password.

RIGHT:
    UPDATE verifier=H1 WHERE account_id=A
      AND credential_version=7 AND verifier=H0;
    -> 0 rows, H1 not committed.
```

Illustrative SQL:

```sql
UPDATE auth.password_credentials
SET password_verifier = :new_phc,
    input_policy = :new_input_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :expected_version
  AND password_verifier = :old_phc
RETURNING credential_version;
```

**In audits:**

- CAS succeeds → `CREDENTIAL_REHASH_COMMITTED`, logging algorithm family/`cost_policy_id` if needed and before/after `credential_version`, **never H0/H1**.
- CAS 0 rows → `CREDENTIAL_REHASH_CONFLICT` (internal metric/event), never claiming password changed.
- Password reset H2 succeeds → `PASSWORD_RESET_COMMITTED`; may increment `auth_epoch` and notify per policy.
- **Never alter `password_changed_at` for a lazy rehash**, clear forced-change flags, or email "your password changed" merely for upgrading storage.

Query logging note: SQL with `:new_phc` placeholders is safe on paper, yet **DB drivers can log bind parameters** when debug logging is misconfigured—leaking the new verifier straight into logs. Test logging with synthetic data and redact/disable parameter logging on sensitive credential paths.

## 16. Protecting Integrity: Audits Must Not Be Deletable by Audited Principals

An `audit_log` table owned by the same DBA holding `DELETE` helps reporting yet **cannot prove integrity** if a DBA tries erasing tracks. Tamper resistance requires separated control:

| Protective Layer | Purpose | Limitation |
| --- | --- | --- |
| **Append-only / WORM storage** | Prevents edits/deletions within retention | Retention/privilege changes must be audited separately |
| **Separate cloud account/project** | DB admins cannot delete the audit sink | IAM and trust chains can still be compromised |
| **Digital signatures/HMAC per event or batch** | Detects tampering post-signing | Signing/verification keys require protection and rotation |
| **Hash-chained batches** | Detects mid-chain edits given a trusted anchor | Cannot alone block tail truncation without an external anchor |
| **Sequence, event ID, count reconciliation** | Detects drops, duplicates, and reordering | Requires monitoring gaps against source of truth |
| **Audit pipeline monitoring** | Alerts on publisher/sink outages or backlogs | Cannot recover events never emitted |
| **Separation of duties** | Production admins cannot self-approve log deletion | Requires periodic reviews and break-glass controls |

**Hash chains do not make logs magically immutable.** If attackers control both log edits and signing keys—or delete unanchored tails—evidence can still vanish. Pair external anchors/reconciliation with tight permissions and response workflows.

### Log Read Access Also Needs Protection

Audit events can include actors, account refs, IPs, timestamps, tickets, and sensitive paths. Even without password hashes, logs carry **personal data and reconnaissance metadata**. Only authorized SOC/DB-security/auditor roles should view needed fields; reads of **audit logs themselves** should be audited.

## 17. Anomaly Detection: Behavioral Analysis Over Passive Storage

Logging without review creates dead storage. Detection rules should align with risk levels:

| Signal | Example | Investigation Step |
| --- | --- | --- |
| **Bulk SELECT / export** | Service reads far more credentials than baseline | Check deployments, export approvals, queries, and scope |
| **Off-purpose service** | Reporting role tries reading password verifiers | Check ACL drift and access origin |
| **Off-hours changes** | DBA reads credential table outside maintenance window | Verify break-glass, tickets, and DBA authentication |
| **Escalate then read** | `GRANT SELECT` followed by credential table queries | Alert on action sequences; review identity |
| **Auditing disabled** | Reduced pgAudit scope or rerouted log sink | Emergency alert and evidence preservation |
| **Mass verifier UPDATEs** | Many credentials change in a short window | Approved migration or account takeover? |
| **Verifier rollback/downgrade** | Argon2id replaced with fast SHA-256 or unexplained low cost | Halt flow; investigate releases/insiders |
| **Reset/forced-change cleared** | Security event flags cleared outside policy | Inspect grants/proofs and credential versions |
| **Anomalous snapshot/export** | Backups downloaded by new accounts or out-of-policy regions | Cloud IAM/control-plane investigation |
| **New CDC sink** | Auth table streamed to analytics project | Check leaked data and revoke connector |
| **Audit pipeline dropping events** | Rising outbox lag, broken sink, event ID gaps | Infrastructure alert, reconciliation, recovery |

Authorized bulk queries (backups, migrations, incident response) **still require approvals and trails**—never exempt them from auditing just because an SRE runs them. Conversely, do not treat every large query as confirmed attack without checking baselines, maintenance windows, tickets, and actual accessed data.

### Do Not Count SQL Statements Alone

```text
SELECT password_verifier FROM auth.password_credentials
WHERE account_id = :id;
-- 1 query typically reading 1 credential.

SELECT password_verifier FROM auth.password_credentials;
-- 1 query potentially dumping the entire table.
```

Both have statement count = 1, yet wildly different blast radii. Evaluate **query shapes, measurable row counts, bytes exported, roles, purposes, sources, timing, tenants, and historical baselines**. DB audits often do not know exact returned rows, so never automatically record `record_count=1` for statements simply because normal lookups query by ID.

## 18. Leak Paths Outside Direct `SELECT` Statements

A system can audit every primary `SELECT` and still leak verifiers through:

- **Backups and PITR archives:** copies holding full password verifiers, downloadable from object storage or restored to lax staging.
- **Snapshots/cloned databases:** control-plane permissions creating copies without running SQL queries in production.
- **Read replicas:** services reading verifiers from replicas under different DB roles missed by primary-only audits.
- **Logical replication/CDC:** connectors emitting every INSERT/UPDATE with full PHC strings into streams.
- **ETL/analytics/materialized views:** pipelines accidentally pulling verifier fields into data lakes or dashboards.
- **Redis/local caches:** login credential caches retaining revoked hashes, snapshotted, or replicated elsewhere.
- **Debug and exception logs:** full query-result objects serialized automatically.
- **ORM lazy loading / `SELECT *`:** code loading entire user records and accidentally carrying `password_verifier` to unrelated services.
- **Support tools/internal APIs:** admin endpoints returning raw user objects including hashes due to missing serializer allowlists.

Comprehensive auditing combines **data inventory, access controls, and data lineage**. A routine `SELECT *` in an ordinary service can leak hashes downstream into logs/analytics; design **repositories selecting only required columns** and serializers explicitly stripping credentials.

### Backups Holding Hashes: Audit Creation, Access, and Restores

Backups typically need full records to restore, so you cannot simply omit hash columns and expect identical recovery. Enforce encryption, restricted permissions, account isolation, retention policies, and audit:

1. Who schedules backups and approves exports?
2. Who downloads or copies snapshots to other projects/regions?
3. Are copies moved into development or vendor environments?
4. Who restores data, and which DB roles can read verifiers post-restore?
5. Are old copies purged according to retention?

**Never seed development environments with production password verifiers** when synthetic data works. Where migration testing genuinely needs representative data, use datasets processed under approved security procedures—never replicate PHC strings into broad-access environments.

## 19. Privacy, Retention, and Log Utility

Auditing does not mean hoarding everything forever. Minimize collected data:

| Question | Handling Guidance |
| --- | --- |
| Need plaintext emails? | Often use opaque/pseudonymous account IDs; unmask only under investigation rights |
| Need full client IPs? | Evaluate security utility, access controls, and retention |
| Need raw SQL statements? | Prefer query class/object/event fields; lock down SQL literal logging |
| Need full password verifiers? | **No** for ordinary auditing |
| How long to retain? | Per policy, event class, and applicable legal mandates—never infinitely by default |
| Who can search audits? | SOC/auditors on need-to-know, with audited access |
| Delete everything post-investigation? | Follow retention, legal holds, and obligations; never arbitrarily destroy preserved evidence |
| Multi-region audit data? | Address transfers, residency, and access controls |

Retention rules vary by jurisdiction, sector, event class, and organizational policy. **Never treat an illustrative number of days as a universal legal standard.** Classify noisy failed-login logs, privileged SQL reads, committed password resets, and incident evidence to assign matching retention and permissions.

**Test redaction at the ingestion point of the log pipeline**, not merely by hiding columns in dashboards: once plaintext or password hashes enter queues, brokers, or backups, the data persists even when UIs mask it.

## 20. Password Hashing Services and Auditing Verification Outcomes

A password hashing service may return internal outcomes like:

```text
MATCH
MISMATCH
INVALID_VERIFIER
UNSUPPORTED_ALGORITHM
COST_REJECTED
DEPENDENCY_ERROR
NEEDS_REHASH
```

Applications may audit **status codes** appropriately while **never logging candidate passwords or hashes**. Distinguish:

| Event | Visible in Audits? | Notes |
| --- | --- | --- |
| Password verified, proceeding to MFA | Emit password-step event if policy requires | **Never** treat as full login success |
| Wrong password | Bounded metric/risk event | Prevent account enumeration in responses |
| Malformed PHC verifier | Internal technical alert | Never fall back to SHA-256 or skip password |
| Huge Argon2id `m` triggers `COST_REJECTED` | Security/operational alert | Never log full PHC; check for tampering |
| Lazy rehash succeeded | `CREDENTIAL_REHASHED`, version and policy | Not a password change |
| Password reset committed | `PASSWORD_RESET_COMMITTED` | Single-use grant/proof, bump auth epoch per policy |
| MFA completed | Separate authenticator event | Never log OTPs, TOTP seeds, or secret WebAuthn challenges |
| Session issued and later revoked | Session audit/epoch event | Never log full session tokens |

**Auditing does not replace rate limiting.** If DB verifiers are copied, attackers guess offline without touching APIs. If attackers spam online logins, enforce pre-Argon2id/scrypt admission control, memory/CPU budgets, MFA, and credential-stuffing defenses. Auditing warns you, yet does not throttle requests in real time.

## 21. Audit Availability: What When the Log Pipeline Fails?

Security systems face real failures: full audit collectors, rejecting brokers, unresponsive log sinks, outbox backlogs, or misconfigured DB logging. Not every access path warrants the same fail mode.

| Business Path | Considerations When Auditing Is Unavailable |
| --- | --- |
| **Routine logins** | Bounded local buffering/transport retries may apply per policy, with gap/loss alerts; never drop password/MFA checks |
| **Bulk verifier reads for migration** | Usually **block or defer** if mandatory approvals and auditing cannot be proven |
| **DBA break-glass access** | Requires approval channel, independent auditing, and emergency recording; fail mode per approved procedure |
| **Password change/reset** | Atomic credential + outbox metadata commit; never report success if DB transaction fails |
| **Revoking suspected compromised credentials** | Never keep exposed verifiers active merely due to sink hiccups; prioritize containment while preserving events per design |
| **Verifier-bearing exports/backups** | Usually require strict auditing and approvals; never proceed unchecked |

### Never Mask Lost Logs

Governance measures:

1. Classify **must-record** events (privilege changes, credential exports, break-glass, verifier edits, audit config edits) separately from events aggregatable per policy.
2. Enforce **bounded retries/backpressure** instead of piling infinite requests/secrets in RAM or queues.
3. Emit independent pipeline `healthy/degraded/unavailable` status alerts to security teams.
4. Reconcile source/outbox counts against sinks, checking sequence gaps and publish delays.
5. For privileged operations, require **audit ingestion acknowledgment** or temporarily deny per policy rather than fire-and-forget.
6. Define playbooks for log gaps: preserve DB/control-plane evidence, restrict impacted accounts, and assess evidence loss.

**Never embed plaintext passwords in `audit_event` just to "avoid losing information."** Data minimization still applies during outages.

## 22. Distributed Systems: Correlation, Clock Skew, and Event Ordering

A password change touches gateways, auth services, KDF workers, DB primaries, outbox publishers, Redis invalidation workers, and session services. Component logs have **skewed clocks** and can reach sinks **out of chronological order**.

```mermaid
flowchart LR
    A[Gateway: request_id] --> B[Auth service: actor, purpose]
    B --> C[DB transaction: credential_version]
    C --> D[Outbox: event_id / committed change]
    D --> E[Audit sink / dedup / indexing]
    C --> F[Cache invalidation / session epoch]
    F --> E
    B --> E
    E --> G[Investigation by event_id, version, request_id]
```

Key principles:

- `occurred_at` aids timelines and `received_at` measures log lag; **never rely on timestamps alone for strict ordering** under clock skew.
- Monotonic `credential_version` and DB commits prove change order for **one credential** far more reliably than millisecond clocks.
- `event_id` supports deduplication when outbox publishers retry after timeouts; expect **at-least-once delivery**, never assuming global exactly-once.
- `request_id` correlates APIs and DB sessions in tracing, yet may be missing on direct DBA queries or backup jobs.
- When cache invalidations arrive late, **session/token epochs must maintain freshness**; logging "published invalidation" does not prove all nodes dropped caches.
- When incident response combines multi-source logs, record **confidence levels** per event: DB committed, statement attempted, app claim, cloud action.

### Example: Out-of-Order Event Arrival

```text
Credential version=20: PASSWORD_RESET_COMMITTED
Credential version=21: CREDENTIAL_REHASHED / other UPDATE

Due to network delays:
  sink receives v21 event first, then v20 event later.

Investigation:
  DO NOT conclude v20 happened after v21 solely from sink insertion order.
  Use DB version + commit evidence and occurred/received timestamps.
```

**Never use delayed audit events to "undo" password verifiers.** Audits are evidence; credential truth stays with the DB authority and transactions, not the last message hitting a dashboard.

## 23. Runbook for Anomalous Authentication Table Reads

When detecting a DB principal bulk-reading verifiers, stop ongoing leaks while preserving evidence.

### Phase 1 — Confirm and Restrict Access

1. Identify **DB principal, workload identity, timestamps, connection origins, and SQL scope** from trusted logs.
2. Inspect **role memberships/`GRANT`s**, elevation events, approval tickets, deployments, and related backup/CDC paths.
3. If active abuse is suspected, execute **containment**: revoke/rotate service credentials, restrict networks/roles, pause exports/connectors per incident response policy.
4. **Do not delete logs, audit tables, or crash dumps** before preserving needed evidence. Never paste verifiers into broad incident tickets.
5. Cross-check IAM/control-plane logs for snapshots or direct object-store downloads invisible to DB `SELECT` audits.

### Phase 2 — Assess Scope and Offline Cracking Risk

1. Distinguish whether attackers **saw only column names/SQL statements** or actually **copied password verifiers**.
2. Identify algorithms and costs from aggregate metadata: Argon2id `m,t,p`, scrypt `N,r,p`, bcrypt cost, PBKDF2 PRF/iterations—**never posting raw PHC strings in incident channels**.
3. Estimate affected account populations and read timestamps, including privileged accounts.
4. Evaluate whether weak or blocklisted passwords are exposed; inspect MFA and recovery protections.
5. Decide on resets/step-up/revocations and notifications based on risk, obligations, and evidence—not merely salt exposure.

**A copied verifier DB poses an offline guessing threat:** attackers bypass live APIs entirely. Rate limits and CAPTCHAs cannot reach stolen copies; strong KDFs, per-hash salts, appropriate work factors, MFA, and post-compromise password changes are the relevant defenses.

### Phase 3 — Recover and Harden

1. Close unauthorized paths, narrow role grants, fix queries/exports, and rotate service secrets or pepper separately if impacted.
2. Verify backups, replicas, CDC, and caches retain no out-of-scope verifier copy paths.
3. Monitor post-containment access; reconcile the audit pipeline for unexplained gaps.
4. Where password changes are required, enforce **verified reset flows**—never emailing new plaintext passwords or auto-disabling MFA.
5. Distinguish **storage rehashes** from **real password changes**; rehashing an exposed password does not end a compromise.
6. Update permission reviews, retention, alert thresholds, concurrency tests, and runbooks, then validate via tabletop/simulation drills.

## 24. Technical Testing: Coverage, Integrity, and Privacy

Tests should use synthetic data in environments with pgAudit/auditing features genuinely enabled when verifying DB-native logs. **Never test by exporting production password verifiers.**

### 40-Scenario Test Suite

```text
01. Valid login reads credential -> app audit records right account/purpose.
02. Wrong password login -> no plaintext candidate logged, safe error code.
03. Non-existent account -> API leaks nothing via message/status.
04. Reader role SELECTs granted table/columns -> DB audit observes it.
05. Reporting role SELECTs password_verifier -> permission DENIED.
06. Helpdesk role blocked from SELECTing hashes -> denied.
07. Direct DBA SELECT bypassing API -> DB-native audit records it.
08. UPDATE trigger does not log SELECT -> coverage test confirms.
09. UPDATE verifier -> trigger logs metadata, NEVER old/new PHC.
10. DELETE credential -> before/after metadata audited per policy.
11. INSERT credential -> app/outbox or separate INSERT trigger logs event.
12. DML transaction ROLLBACK -> trigger audit rolls back with transaction.
13. Denied UPDATE -> independent DB/app attempt audit still captures it.
14. SQL bind holds new verifier -> DB logging omits full parameter.
15. SQL literal holds password -> scanner/redaction or coding policy blocks it.
16. Grant SELECT to new role -> DB role audit + alert fires.
17. Revoke/grant role membership -> privilege change and approval audited.
18. DBA disables/narrows audit scope -> config alert from independent source.
19. App shares DB role across end users -> correlation respects limits.
20. Spoofed application_name/request_id -> never trusted as identity authority.
21. Single-statement bulk SELECT -> alerts on scope/query pattern.
22. New backup snapshot -> cloud control-plane event correlated.
23. Production backup restored to staging -> approvals/ACLs/audits enforced.
24. Direct read-replica SELECT -> DB audit coverage spans replicas.
25. New CDC connector includes credentials -> alert and sink controls trigger.
26. Redis verifier cache snapshotted -> protection/retention reviewed.
27. Auth outbox commits -> event ships to sink with event_id.
28. Outbox publisher sends duplicate -> sink deduplicates idempotently.
29. Event v12 arrives after v13 -> investigation keeps true change order.
30. Outbox backlog/loss -> alerts and reconciles event counts.
31. Bug causes trigger to log PHC -> privacy test fails, blocks deploy.
32. Lazy rehash succeeds -> emits REHASH, not CHANGE.
33. Rehash CAS hits 0 rows -> never claims password changed.
34. Concurrent change/reset -> CAS avoids overwriting newer verifier.
35. MFA bind/remove -> audited separately without logging TOTP secrets.
36. Pepper/HSM audit -> metadata access only, zero keys logged.
37. Audit sink unavailable -> fail mode and alerts follow policy.
38. DB superuser alters audit table -> independent sink/reconciliation detects it.
39. Audit retention expiry -> purges per policy without breaking legal holds.
40. Incident drill -> identifies actor/scope/source and responds leak-free.
```

### Illustrative Unit Test: Audit Payloads Contain Zero Secrets

```python
from dataclasses import asdict


FORBIDDEN_KEYS = {
    "password",
    "plaintext_password",
    "password_verifier",
    "phc",
    "derived_key",
    "reset_token",
    "recovery_code",
    "otp",
    "totp_secret",
    "pepper",
    "authorization_header",
}


def test_credential_read_event_is_metadata_only():
    event = CredentialAuditEvent(
        event_type="CREDENTIAL_READ",
        request_id="synthetic-request-id",
        tenant_id="test-tenant",
        target_account_id="test-account",
        workload_identity="auth-service-test",
        purpose="login_verify",
        outcome="FOUND",
        record_version=7,
    )
    payload = asdict(event)
    assert FORBIDDEN_KEYS.isdisjoint(payload.keys())
    assert "test-account" in payload.values()


def test_audit_does_not_include_verifier_bytes():
    fake_verifier = "$argon2id$v=19$m=65536,t=3,p=1$FAKE$FAKE"
    event_text = str(asdict(CredentialAuditEvent(
        event_type="CREDENTIAL_REHASHED",
        request_id="synthetic-request-id-2",
        tenant_id="test-tenant",
        target_account_id="test-account",
        workload_identity="auth-service-test",
        purpose="password_rehash",
        outcome="COMMITTED",
        record_version=8,
    )))
    assert fake_verifier not in event_text
```

**Limitations of the unit test:** asserting field names **does not prove every logging layer is safe**. A logger elsewhere can dump whole request bodies, SQL bind values, or raw exceptions. Run real integration tests covering HTTP tracing, DB server logs, message brokers, crash/error reporters, and sinks/backups—verifying that *even on failed requests*, zero plaintext or full verifiers leak.

## 25. Real-World Scenarios

### Scenario A — Only Login Logs, No DB `SELECT` Auditing

An app logs every login success and failure, yet developers hold direct `SELECT` access on `auth.password_credentials` via SQL consoles.

**Analysis:** application audits miss out-of-band SQL. Revoke standing direct access, add DB-native auditing and control-plane logs, and require approvals for temporary grants.

### Scenario B — Trigger Copies `OLD.password_verifier` into Audits

Whenever users change passwords, a trigger copies both old and new verifiers. Audit DBs retain data 5 years across multiple teams.

**Analysis:** builds a historical password-hash archive ripe for offline guessing. Replace with `verifier_changed` metadata, `credential_version`, and event types; sanitize and expire existing hash copies per policy.

### Scenario C — pgAudit Logs SQL Yet Misses End Users

DB logs show `auth_runtime` read credentials at 10:00, unable to tell whether user 123 or 456 initiated the request.

**Analysis:** pooled accounts share one DB principal. Pair with application audits holding identity/purpose and trace correlation; never treat client-supplied `application_name` or parameters as end-user proof.

### Scenario D — Enabling Full SQL Parameter Logging to Audit

An organization logs every bind parameter, inadvertently recording password reset tokens and full Argon2id PHC strings in the log collector.

**Analysis:** the audit pipeline became a leak path. Enforce parameter redaction/logging scopes per exact driver/DB version, forbid password literals in SQL, and test real logs with synthetic data pre-rollout.

### Scenario E — One `SELECT` Exports Millions of Verifiers

A reporting account meant for KPI aggregation suddenly executes an unbounded `SELECT password_verifier FROM auth.password_credentials`.

**Analysis:** statement count is 1, yet blast radius is huge. Enforce least privilege, shape/scope-based bulk-read detection, and direct-query auditing; counting logins alone misses this completely.

### Scenario F — DBA Disables Auditing Before Reading

A DBA holds permissions to disable audit extensions/logging and truncate audit tables in the same system.

**Analysis:** lacks separation of duties. Audit config/privilege changes via the control plane and ship logs to an isolated sink with retention/integrity checks, gap monitoring, and break-glass governance.

### Scenario G — Backup Leaves Cloud Account While DB `SELECT` Logs Are Empty

A DB snapshot is created and downloaded externally. Zero credential `SELECT` statements appear in primary audits.

**Analysis:** snapshots copy bytes outside SQL execution, not a pgAudit failure. Audit cloud control planes, object storage access, and backups/restores; trace where clones were restored.

### Scenario H — Rehashing Triggers Mass Password-Change Alerts

After raising Argon2id memory cost, hundreds of thousands of users trigger lazy rehashes. Dashboards see `PASSWORD_CHANGED` and fire mass alert emails.

**Analysis:** confuses storage upgrades with password changes. Emit `CREDENTIAL_REHASHED` with version/algorithm metadata, leaving `password_changed_at` and compromise flags intact.

### Scenario I — App Audit Logs "Password Changed" Before Transaction Rolls Back

The app emits success before the CAS credential update. DB reports a conflict; the old password remains, yet audits claim it changed.

**Analysis:** distinguish attempted from committed; publish from an outbox post-commit, never treating pre-commit logs as DB state proof.

### Scenario J — Wrong Password Logged as Sensitive Read Success

During login, the app reads a verifier, runs Argon2id, and gets a mismatch. Logs emit `PASSWORD_LOGIN_SUCCESS` solely because `SELECT` returned a row.

**Analysis:** reading a verifier ≠ matching a password ≠ completing MFA. Event taxonomies must separate `CREDENTIAL_READ`, `PASSWORD_VERIFY_MATCH/MISMATCH`, and `AUTH_SESSION_ISSUED`.

### Scenario K — Audit Sink Fails, So Admin Access Opens Temporarily

When the log sink stops responding, an internal tool skips approval and auditing so DBAs "are not blocked."

**Analysis:** failing open destroys visibility exactly when forensics matter most. For privileged access, provide approved emergency channels, independent logging, and bounded limits rather than dropping authorization checks.

### Scenario L — Cross-Region Events Arrive Out of Order

`PASSWORD_RESET_COMMITTED` (v8) hits the audit sink after `CREDENTIAL_REHASHED` (v9) due to network lag. Dashboards assume the reset happened after the rehash.

**Analysis:** ingestion order is not commit order. Use credential versions, DB evidence, and `occurred_at/received_at` timestamps; never let late events overwrite current state.

### Scenario M — Support Staff Allowed to Read Password Verifiers

A support "password check" screen returns full PHC hashes to helpdesk staff, who never need hashes to verify accounts.

**Analysis:** violates least privilege. Replace with recovery/identity-proofing workflows hiding verifiers, strip sensitive fields from APIs, and purge stored client/log copies.

## 26. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Auditing only app logins | Misses SQL consoles, backups, CDC | Add DB-native and control-plane audits |
| Claiming row triggers audit `SELECT` | Read accesses go unrecorded | Use pgAudit/DB audits plus app read audits |
| Storing full PHC/hashes in audit tables | Creates secondary offline-cracking target | Store metadata/versions/outcomes only |
| Logging all SQL parameters | Leaks passwords, verifiers, reset tokens | Guard/redact parameter logging |
| Sharing one admin DB role across services | No least privilege, blurry attribution | Separate workload identities/roles and permissions |
| Trusting client-supplied `actor_id`/`purpose` | Spoofable audit attribution | Server-verified identity/purpose only |
| Relying on `application_name` as strong identity | Session parameters are client-settable | Correlate workload IAM and DB logs |
| Not auditing backups/snapshots | Misses wholesale DB copying | Audit control-plane and object-store access |
| Counting `SELECT` statements only | Underestimates bulk queries | Monitor query shape/bytes/rows/baselines |
| Keeping old hashes forever "for forensics" | Expands offline cracking stock | Use metadata and minimal retention |
| Same DB admin controls data and logs | Can erase evidence | Isolated-permission sink, retention/integrity |
| Treating rolled-back trigger logs as committed | Misrepresents DB state | Separate attempted vs. committed events |
| Claiming outbox inserts mean immutable logs | Prematurely assumes off-DB safety | Monitor backlogs/acks and sink delivery |
| Duplicate/out-of-order events trigger double actions | Skewed metrics or broken state | Event IDs, deduplication, versioning |
| Logging rehashes as password changes | False audits, alerts, and policy triggers | Dedicated `CREDENTIAL_REHASHED` event |
| Only raising work factor after plaintext leak | Password remains known | Change real password, review MFA and sessions |
| Disabling auditing for performance | Blind to breaches and forensics | Tune scope, storage/volume planning |
| Bypassing auth checks when audit pipeline fails | Severe fail-open flaw | Controlled degraded mode, never bypass |
| Neglecting restore permission tests | Cloned production becomes readable | Enforce ACLs and audits on copies too |
| Leaving audit logs unguarded | Personal data abused for recon | Restrict/retain/audit log viewers |

## 27. Pre-Production Checklist

| Question | Passing Criterion |
| --- | --- |
| Inventoried credential tables, columns, and copies? | Covers DB/replicas/backups/CDC/caches/secrets |
| Distinguished password verifiers from plaintext? | Zero plaintext logs; PHC never treated as harmless |
| Separated app audits from DB-native `SELECT` audits? | Never relies on triggers for `SELECT` |
| Controlled DB roles and direct SQL access? | Least privilege, zero runtime superusers |
| Governed DBA/break-glass access? | Approvals, TTLs, independent auditing |
| Scoped access by tenant/role/column where fitting? | Reporting cannot read verifiers |
| Audited `GRANT/REVOKE/DDL/audit` config edits? | Permission/audit tampering triggers alerts |
| Audited backups/snapshots/downloads/restores? | Control-plane access leaves trails |
| Audited replication/CDC sinks? | No unauthorized PHC copies downstream |
| Prevented PHC/hash/pepper/token leaks in SQL/app/tracing? | End-to-end redaction tests pass |
| Logged trustworthy actor/purpose/outcome context? | Sourced from verified auth/workload identity |
| Separated `FOUND` from password `MATCH` and MFA success? | Explicit event taxonomy |
| Separated attempted, denied, rolled back, committed? | Dashboards accurately reflect DB state |
| Used metadata outbox inside credential-change transactions? | Consistent CAS + events |
| Handled dedup, ordering, and outbox lag alerts? | Delayed messages never misread as lost |
| Used CAS/versions for lazy rehashes? | Concurrent resets/changes never overwritten |
| Isolated audit sink permissions from DB admins? | DBAs cannot wipe full trail |
| Enforced retention/WORM/integrity per threat model? | Tamper-resistant and policy-compliant |
| Restricted viewer privacy/access on audit logs? | Pseudonymization and need-to-know |
| Configured alerts on bulk reads, privilege shifts, audit disables? | Clear runbooks and responders |
| Documented fail modes when sinks/DB fail? | Never fails open or drops MFA |
| Tested clone/backup/replica access paths? | Coverage beyond primary query logs |
| Rehearsed verifier-exposure incidents? | Distinguishes offline cracking from online abuse |
| Tested concurrency, rollbacks, and log gaps? | Separates attempted from committed |

## 28. Key Takeaways

- **Auditing authentication table access goes beyond login logs.** Combine application audits, DB-native audits, and control-plane audits to observe direct SQL, verifier mutations, permission changes, backups, and CDC.
- **Password verifiers are sensitive data**: proper Argon2id, bcrypt, scrypt, and PBKDF2 with salts/work factors raise guessing costs yet cannot stop hash copying. **Never store full hashes in audit logs.**
- **DML triggers do not audit `SELECT`.** UPDATE/DELETE triggers should record metadata/versions only, while direct reads need DB-native auditing correlated with app context; statement auditing alone does not enumerate returned rows.
- **Minimize privileges first, audit second.** Separate DB roles, workload identities, DBA/backup privileges, and tenants; govern reporting, views, replicas, exports, and secret managers.
- **Audit events must be semantically exact**: credential read ≠ password MATCH ≠ MFA completion ≠ session issuance; lazy rehash ≠ user password change; attempted ≠ committed.
- **Protect evidence from source-data admins** via permission-isolated sinks, retention/integrity controls, outbox reconciliation, and alerts on logging changes—without overstating guarantees of hash chains or pub/sub.
- **In-transaction outboxes prove committed changes**, while failed/denied attempts require independent sources; asynchronous pipelines can lag or duplicate.
- **Upon suspected verifier exposure**, scope affected populations, algorithms/costs, backups/CDC, permissions, and audit gaps; evaluate password resets and MFA/session revocations per evidence. Rehashing an already-exposed password does not make it secret again.

### References

- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): designing security events, data to exclude from logs, time sync, integrity protection, monitoring.
- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): salts, pepper, Argon2id/scrypt/bcrypt/PBKDF2, work factors, and exposed verifier risks.
- [OWASP — Database Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Database_Security_Cheat_Sheet.html): DB permissions, connections, protecting DB credentials, and access controls.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): password verification, MFA, account enumeration, reauthentication, and login protection.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting pepper/keys and secret lifecycles.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): password verifiers, authentication lifecycles, and authenticator management.
- [PostgreSQL — CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html): DML triggers and event scopes in PostgreSQL.
- [PostgreSQL — PL/pgSQL Trigger Functions](https://www.postgresql.org/docs/current/plpgsql-trigger.html): `NEW`, `OLD`, `TG_OP`, and trigger semantics.
- [PostgreSQL — Database Roles](https://www.postgresql.org/docs/current/user-manag.html): roles, permissions, and principal management.
- [PostgreSQL — GRANT](https://www.postgresql.org/docs/current/sql-grant.html): schema/table/column and role access grants.
- [PostgreSQL — Function Security](https://www.postgresql.org/docs/current/sql-createfunction.html): `SECURITY DEFINER` and function hardening notes.
- [pgAudit — PostgreSQL Audit Extension](https://github.com/pgaudit/pgaudit): session/object auditing, statement classes, and configuration.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transactions, snapshots, isolation, and concurrency considerations.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): Argon2id and memory/time cost parameters.
- [RFC 7914 — scrypt](https://www.rfc-editor.org/rfc/rfc7914): memory-hard scrypt, salts, and `N,r,p` parameters.
