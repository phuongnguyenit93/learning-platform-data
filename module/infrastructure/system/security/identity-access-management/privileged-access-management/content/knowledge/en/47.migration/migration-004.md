# Migrate Database Credential

## 1. Objectives and Scope

Migrating database credentials means moving how database authentication credentials are managed and used into a controlled model while maintaining service availability and traceability. In a Privileged Access Management (PAM) program, this typically starts from shared passwords in configuration files, environment variables, or deployment tools, and progresses toward vaults, workload identities, least privilege, and evidenced rotation workflows.

Putting the current password into a vault completes only part of the job. If applications still keep old copies, accounts still retain excessive administrative privileges, or changing passwords breaks connections after every restart, the system has not met migration objectives.

After this lesson, learners can:

- Distinguish moving secret storage, changing accounts, and changing authentication methods.
- Map accounts, privileges, applications, batch jobs, and connection pools before making changes.
- Select a transition strategy suited to database and application capabilities.
- Design cutover, rollback, and revocation of old credentials.
- Build a test suite proving applications operate with the right privileges.
- Preserve operational evidence without putting passwords or tokens into reports.

This lesson focuses on application credential migration and related administrative accounts. Data migration, changing database engines, or redesigning full schemas are separate projects, even if they occur within the same program.

## 2. Identify Precisely What Is Being Migrated

A credential does not exist in isolation. It belongs to a chain consisting of the using principal, authentication method, effective privileges, connection path, and provisioning mechanism.

| Component | Legacy State Example | Selectable Target State |
|---|---|---|
| Identity | Multiple applications share one database login | Dedicated identity per workload and environment |
| Authentication method | Long-lived static password | PAM-managed password or supported short-lived credential |
| Storage | Config files, pipeline variables, operational scripts | Vault or approved credential delivery mechanism |
| Privileges | Runtime account allowed to alter schema | Runtime has only required business privileges |
| Provisioning | Operators copy passwords manually | Workload authenticates to secret provider via controlled identity |
| Rotation | Changed on ad-hoc personal request, no dependency checks | Has owner, synchronization workflow, verification, and alerts |
| Attribution | Only a shared username known | Links workload, credential version, changes, and database events |

Three distinct types of change must be separated.

**Moving storage:** Keep the original database login and password, but change the source the application reads from a file to a secret provider. This reduces initial change scope, yet passwords that existed in multiple places still must be changed and revoked.

**Changing accounts:** Create or use a new login for the workload, grant appropriate privileges, and move applications to that login. This supports identity separation and group-by-group consumer transition, but inherited privileges, ownership, and account-name constraints must be addressed.

**Changing authentication methods:** From passwords to certificates, tokens, or federated identity mechanisms actually supported by the database, driver, and infrastructure. This is a larger change because credential lifecycle, lifetime, and reconnect behavior may differ.

The project can be phased into waves: switch secret sources first, separate accounts next, then apply short-lived credentials. Each wave must have its own completion criteria; do not lump all states under a single "in PAM" label.

## 3. Distinguish Administrative Credentials from Runtime Credentials

Database administrative accounts serve configuration changes, account management, incident handling, and privileged tasks. Runtime accounts serve applications executing defined business logic. Putting both into the same vault does not give them the same policy.

| Identity Type | Usage Pattern | Controls to Watch |
|---|---|---|
| Individual DBA | Human logging in for administration | Individual identity, approval when needed, JIT/JEA if appropriate, session monitoring |
| Application runtime | Service connecting continuously or under load | Automated delivery, least privilege, controlled refresh and pools |
| Schema migration job | Runs schema migrations in deployment windows | Dedicated identity, task-scoped privileges, time limits, and evidence retention |
| Backup or replication | Background task with specialized privileges | Independent inventory, engine-specific privileges, do not default to runtime account |
| Break-glass | Recovery when normal access flows break | Dedicated emergency policy, periodic testing, post-use investigation |

Do not force production applications to wait for human approval on every connection just because a checkout mechanism was applied to DBA accounts. Conversely, do not grant runtime accounts administrative privileges just to make cutover "pass easily."

Workloads need a way to authenticate to the vault. If a database password in a file is replaced by a permanent vault token sitting in that very same file, the project has merely relocated bootstrap risk. Machine identity, workload identity, or protected bootstrap mechanisms—along with their revocation and recovery—must be clearly defined.

## 4. Inventory by Consumer and Connection Path

A useful inventory unit is a relationship: **which consumer uses which identity to access which target, with what privileges, and at what times**.

One account may be used by APIs, reports, queue workers, cron jobs, BI tools, and scripts run by DBAs. Searching for the username only in the main application's repository may leave remaining consumers undiscovered until the old password is disabled.

Minimum inventory should include:

| Field | Meaning |
|---|---|
| Consumer ID | Stable identifier of the service, batch job, or tool |
| Owner | Team accountable for operations and business confirmation |
| Environment | Dev, test, staging, or production |
| Database target | Cluster, database, endpoint, and primary/replica role if applicable |
| Principal | Actual login used for authentication, including shared accounts |
| Effective privileges | Direct privileges, inherited roles, and privileges received via other mechanisms |
| Credential source | File, secret store, deployment config, or other method |
| Loading behavior | At startup, by TTL, event-driven, or per connection creation |
| Usage cycle | Continuous, daily, month-end, on failover, or on recovery |
| Connection pool | Size, connection lifetime, pool replacement mechanism |
| Retry policy | Distinguishing authentication, authorization, and network errors |
| Special dependencies | Proxies, JDBC drivers, schedulers, backups, external integrations |
| Validation tests | Business operations to prove after cutover |

This table uses secret paths or reference IDs, not secret values.

Use multiple evidence sources to complete the inventory: authorized configuration inspections, deployment manifests, database audit logs, scheduler calendars, and owner confirmations. When searching configurations, prevent search tools or terminal recordings from leaking passwords into a new logging system.

Do not treat "no access seen in one day" as proof a consumer is dead. A month-end report, disaster recovery task, or event-triggered job may still require that credential.

## 5. Draw Dependency Graphs Before Selecting a Strategy

A simple example:

~~~mermaid
flowchart LR
    P[Workload identity] --> V[Secret provider]
    V --> A[API pool]
    V --> W[Worker pool]
    V --> B[Batch scheduler]
    A --> X[Database endpoint]
    W --> X
    B --> X
    O[Operator via PAM] --> D[Admin identity]
    D --> X
~~~

The diagram must clarify two distinct paths:

1. Consumer retrieves credential from the secret provider.
2. Consumer uses that credential to open connections to the right database.

The two paths can fail independently. Reading a secret successfully does not prove the database accepts the password. The database accepting the password does not prove the login has sufficient business privileges.

If a database proxy exists, identify the principal visible at the proxy and at the backend. A proxy model may collapse multiple consumers onto a single backend account, altering accountability and how migration is observed. Do not assume application-side workload names will appear intact in database audits.

Also check whether the secret provider depends on the very database whose credential is being changed. If a circular dependency exists, a verified recovery and bootstrap plan is mandatory before cutover.

## 6. Design Target Identities and Privileges

Target privilege goals are based on required operations, not copying all privileges of the legacy account.

For example, an order system can separate:

- API runtime: read and update permitted business data.
- Reporting worker: read-only on approved datasets.
- Schema migration job: structural change privileges during deployment windows.
- DBA: administrative privileges via privileged workflow.
- Backup service: specialized privileges per backup architecture.

In practice, effective privileges also come from inherited roles, default privileges, ownership, views, stored procedures, and execution under another principal's context. A new login with the same directly listed privilege set may not behave identically.

Items to reconcile include:

- Connect privileges and namespace/schema usage rights.
- Read, insert, update, delete, and routine execution rights needed.
- Rights on sequences or key-generation objects.
- Default privileges on objects created in the future.
- Row-level security and conditions depending on current user.
- Object ownership and owner-only operations.
- Search path, default schema, or session context.
- Network-source restrictions and authentication conditions.
- Cases using replication, backup, or failover accounts.

Do not grant higher privileges just to silence test failures. Identify which operation lacks privileges, whether it belongs to the consumer's role, then grant exact privileges or adjust task assignment.

If the old account is both schema owner and runtime, a separate ownership-separation wave may be required. Changing the application username does not automatically transfer ownership or update policies tied to the old principal.

## 7. Choose a Transition Strategy

| Strategy | Suitable Conditions | Advantages | Risks to Manage |
|---|---|---|---|
| Keep login, switch secret source then change password | Consumers can read new source; engine uses managed passwords | Minimal principal changes | Cannot easily move consumers piecemeal if password changes immediately for all |
| Use new login, move consumers by group | Can grant sufficient privileges while separating identities and preserving business functions | Clearer canary and group rollback | Differences in ownership, RLS, quotas, mappings, or session behavior |
| Two valid credentials for same principal | Database or authentication layer explicitly supports this mechanism | Controlled overlap window | Engine limits, overlap expiration, and old credential revocation |
| Short-lived credentials | Database, provider, driver, and architecture support it | Reduces credential lifetime | TTL, renewal, pooling, revocation, and identity-count limits |
| Cutover in maintenance window | Applications hard to reload or no suitable overlap | Simpler sequence | Downtime, draining, and recovery must be verified |

Do not assume a database permits two simultaneous passwords for one login. Also do not assume two secret versions in a vault equal two credentials currently valid at the database. Secret version is storage state; database acceptance of a credential is authentication-system state.

If the engine only accepts one password at a time, changing a shared login's password impacts all consumers when they open new connections. Already-open sessions may continue or be affected differently depending on engine and enforcement mechanisms. Specific behavior must be verified in a test environment.

With a new login, consumers can be migrated one group at a time without immediately changing the old login's password. However, the coexistence window must have an owner, deadline, and closure condition to avoid turning "temporary" into two permanent access paths.

## 8. Design the Secret Contract and Versioning

Applications need a way to fetch a consistent credential set. Components such as username, password, endpoint, or database name must not inadvertently come from different versions.

The example below is a conceptual contract for discussion between application and PAM teams, not a specific product's schema:

~~~yaml
consumer: order-api
environment: production
databaseTarget: orders-primary
credentialReference: pam/database/orders/order-api
credentialMode: managed-static
credentialVersionPolicy: explicitly-promoted
deliveryMode: workload-authenticated-fetch
refreshTrigger: pool-generation-change
rollbackReference: approved-previous-generation
~~~

A reference ID is not a credential, yet it can still reveal internal architecture; publish only within appropriate scope.

Important principles:

- Distinguish the latest version in the provider from the version promoted to the application.
- Update interdependent fields as one consistent dataset.
- Promote only after verifying the credential corresponds to the database target.
- Do not use write order into the vault as proof the database changed successfully.
- Record intermediate states if database and provider do not support a shared transaction.
- Designate a single controller or owner coordinating rotation; avoid multiple systems changing passwords independently.
- Maintain separate privileges for reading secrets, changing secrets, and changing credentials on the database.
- Do not let a workload list or read another service's credentials simply because they share a provider.

For dynamic credentials, also manage leases or issuance IDs, expiration times, renewals, and revocation behavior. Do not take a static-password workflow and merely relabel it "dynamic."

## 9. Prepare Applications and Connection Pools

Connection pools are the most commonly misunderstood aspect of migration. Changing secret configuration does not necessarily change the credential a pool uses to create connections. Likewise, a pool full of active connections can mask authentication failures until scale-out or restart.

Explicitly answer:

- When does the application fetch the secret?
- Where does the pool store its copy of the credential?
- Does changing the secret alter pool configuration?
- Until when are old connections kept?
- Is an in-flight transaction cut off when swapping pools?
- Can a new pool be created and verified before taking traffic?
- Which version will newly started replicas use?
- When the provider is temporarily unavailable, what approved policy does the application follow?

One transition pattern is creating a next-generation pool, verifying it, then routing new transaction creation to it. The old pool drains within a defined time limit. Feasibility depends on frameworks and libraries; do not assume every pool supports swapping username/password live.

~~~text
prepare(newCredentialVersion):
    authenticate workload to secret provider
    fetch consistent credential set for specified version
    create candidate pool to exact database target
    verify authentication and permitted operations
    if check fails: close candidate pool, keep serving configuration

promote(candidate):
    route new transactions to new pool
    stop issuing new connections from old pool
    allow in-flight transactions to finish within approved timeout
    close and verify old pool after drain
    emit pool generation metric and cutover result, do not emit secrets
~~~

This is pseudocode describing sequence, not an API of a specific JDBC pool.

Do not swap pools mid-flight within a single transaction. For long transactions, choose clearly: wait for completion, stop accepting new work, move to a maintenance window, or handle via application-supported mechanisms. Forcibly closing connections can roll back transactions or leave clients uncertain whether a submitted write succeeded.

When retrying after connection errors, consider business idempotency. A client-side error does not mean a write operation failed to commit. Do not turn a credential error into an infinite retry loop for payments or order creation.

## 10. State-Driven Migration Runbook

A good runbook describes entry conditions, actions, evidence, and exit conditions for each state.

~~~mermaid
flowchart TD
    I[Inventory and owner confirmed] --> T[Prepare target identity and secret]
    T --> V[Test in representative environment]
    V --> C[Canary one consumer group]
    C --> E[Expand cutover]
    E --> O[Observe sufficient cycles]
    O --> R[Revoke old credentials and access paths]
    R --> F[Test rotation and close migration]
    C -->|Failed| B[Approved rollback]
    E -->|Failed| B
~~~

### Phase A — Lock Baseline

Record consumers, deployment versions, effective privileges, access flows, and current metrics. Identify who makes go/no-go decisions and who has authority to operate on the database, provider, and deployment platform.

Set failure criteria before execution. For example: authentication failures at the candidate pool, missing privileges for critical transactions, or p95 latency exceeding the service threshold within the chosen evaluation window. Thresholds must match the system's baseline, rather than picking one generic number for every application.

### Phase B — Prepare Target

Create or configure the target principal, grant least privilege, and set secret read policies for the exact workload. Check networking, TLS, server identity verification, and driver authentication.

If using passwords, generation and placement must pass through approved administrative channels. Do not paste values into tickets, command-line arguments, terminal histories, or committed scripts.

Ensure operations knows which system is the credential management authority and who is responsible for reconciliation when database and provider states diverge.

### Phase C — Pre-Production Testing

Use a representative environment to verify delivery paths and principal dependencies. The test environment must be sufficiently similar in engine, authentication mechanism, drivers, pools, and policies to be valid, without copying production credentials into it.

Test restarts, scale-out, connection lifetime expiration, and provider unavailability under authorized scenarios. A test using only old connections does not confirm the new credential.

### Phase D — Canary

Select an observable and recoverable consumer or replica group. Switch to the target credential, force new connection creation in a controlled manner, and run business tests.

Monitor application errors, secret issuance events, and database authentications simultaneously. When the same username is retained and logs do not record password versions, do not infer version solely from username; include deployment evidence, pool generation, and fresh connection tests.

### Phase E — Expand

Gradually transition remaining consumers, including batches and integration tools. Record each transitioned consumer, version or generation used, verification timestamp, and accountable person.

Do not rotate the old password or close the old login simply because APIs look stable if an important batch has not been tested. If waiting for the natural schedule is not possible, the owner must define a representative test and residual risk.

### Phase F — Revoke and Close

After meeting observation conditions, disable the old credential using the action suited to the chosen strategy. Handle old sessions per policy; blocking new connections does not always mean closing every existing session.

Verify transitioned consumers still operate after the old credential can no longer open connections. Perform one controlled rotation under the target model. Only when both cutover and the new lifecycle work does the migration have completion evidence.

## 11. Test Suite Must Cover Both Allow and Deny

Running a single health-check query does not prove business privileges.

| Test Group | Check Example | Outcome to Confirm |
|---|---|---|
| Identity | Open fresh connection and read session identity | Right principal, right environment, and right database |
| Business reads | Query representative data | Expected data privileges and behavior |
| Business writes | Test transaction on permitted data | Read/write/commit or rollback per design |
| Auxiliary objects | Required sequences, routines, views | No missing privileges appearing only on rare branches |
| Privilege denial | Attempt an out-of-role operation in authorized environment | Denied without unintended changes |
| Pooling | Open connections after generation swap | Does not continue relying on old credential |
| Startup | Controlled restart or new replica launch | Fetches target credential automatically and reaches readiness |
| Rotation | Change credential via new workflow | New connections succeed with new credential |
| Revocation | Old credential attempts new connection via controlled path | Denied per revocation goal |
| Background dependencies | In-scope scheduled jobs, backups, or reports | Complete on schedule with right privileges |
| Provider failure | Approved provider disconnection scenario | Behaves per policy, no uncontrolled access |

For example, with PostgreSQL, the following query can assist verifying session identity in an authorized test environment:

~~~sql
SELECT
    session_user AS authenticated_identity,
    current_user AS effective_identity,
    current_database() AS database_name;
~~~

The result is evidence of the session's identity and database. It does not by itself prove business write privileges, password origin, secret version, or that all replicas have switched.

Do not run dangerous negative tests against real data to prove "no delete privilege." Use pre-designed test objects or a dedicated environment. Tests must have an owner and explicit expected results.

For write systems, prefer identifiable test transactions and test data along with appropriate cleanup mechanisms. Do not assume rollback reverses all side effects outside the database.

## 12. Example: Moving an Order System Off a Shared Login

Suppose a system has:

- 12 API replicas, 4 queue workers, and 2 reporting jobs.
- All use legacy login `order_shared`.
- Password is distributed via deployment configuration.
- APIs and workers can swap pools by generation; reporting jobs read secrets at startup.
- Runtime currently holds excessive schema-modification privileges.

The target architecture selects three workload-specific identities: `order_api_runtime`, `order_worker_runtime`, and `order_report_reader`. The schema-migration identity is separated from runtime. These are illustrative names, not fixed naming recommendations for every organization.

Possible execution sequence:

1. Inventory actual operations of each consumer and resolve privileges bound to `order_shared`.
2. Prepare three target logins and workload-specific secret policies.
3. Run the test suite in staging, especially write operations using sequences or routines.
4. Switch one API replica, verify new connections and representative transactions.
5. Expand APIs, then transition workers at a safe job-processing pace.
6. Test the two reporting jobs with target credentials in an owner-approved manner.
7. Confirm no known consumers still use the old login; check live sessions and infrequent usage cycles.
8. Close new authentication via the old login per runbook; handle remaining sessions under control.
9. Re-verify all consumers and test rotation for each target credential.
10. Remove old privileges, configs, and secret copies within defined scope; store evidence.

Replica counts in the example only aid planning. Do not count "18/18 processes deployed" as "18/18 consumers switched" if one process holds multiple pools or a job still reads another configuration source.

During overlap, track progress with observable attributes:

| Consumer | Expected Generation | Fresh Connection | Business Logic | Status |
|---|---|---|---|---|
| API canary | api-g2 | Succeeds with target principal | Pass | Ready to expand |
| Worker group A | worker-g2 | Succeeds | Pass | Draining old group |
| End-of-day report | report-g2 | Succeeds | Pass | Verified |
| Month-end report | report-g2 | Not yet tested | Unconfirmed | Not ready to close |

Generation here is a system-defined deployment or pool label. It is only meaningful when linked to the credential reference and actual connection establishment.

## 13. Rollback Must Preserve Both Availability and Access Control

Rollback is a prepared branch of the runbook, not a decision to revert all old configurations whenever an error occurs.

Distinguish root causes:

| Situation | Handling Approach |
|---|---|
| Candidate pool fails to authenticate | Do not promote; check database/provider mapping and secret read rights |
| New login lacks valid business privilege | Halt expansion, reconcile privileges; roll back consumer if needed |
| Provider outage | Apply existing policy for cached credentials and live connections |
| Old password changed on same login | Returning requires approved state-synchronization operation |
| Old credential suspected compromised | Do not restore use of compromised secret; use safe recovery path |
| Data modified incorrectly | Trigger data remediation workflow; changing credentials does not fix data |

With a new-login strategy, rolling consumers back to the old login may be feasible within the overlap window if the old login remains valid and is not considered compromised. A strict expiration must be set for this window.

With a same-login and single-valid-password strategy, selecting an old secret version in the vault is insufficient. The database may already have changed to the new password. The runbook must describe coordination actions, re-verification, and limit who may execute them.

If a leaked password triggered an emergency migration, recovering with that credential reopens access to unauthorized parties. A different new credential, isolating faulty consumers, or a controlled break-glass mechanism may be needed.

Do not design applications to sequentially try the new password, old password, and then a DBA account until connected. That mechanism hinders revocation, can cause lockouts, and masks configuration bugs.

## 14. Observability and Evidence

Useful metrics include connection-creation authentication errors, authorization errors, new connection counts, pool generation status, business error rates, and processing latency. Choose labels so passwords, tokens, connection strings containing secrets, or sensitive business data do not enter metrics.

Audits and logs should help answer:

- Which workload requested the credential?
- Which policy allowed or denied the request?
- Which credential reference or version was issued, if safely logged by the provider?
- Which change on the database made the target credential effective?
- Which consumers created fresh connections and passed tests?
- When was old credential usability revoked?
- Who confirmed go/no-go and closed the migration?

An evidence package may include:

~~~text
migration_id: DB-CRED-CHANGE-EXAMPLE
scope: orders / production / runtime consumers
strategy: replacement-principals
inventory_revision: approved-revision
target_policy_revision: approved-policy
deployment_generation: approved-generation
fresh_connection_checks: passed-for-recorded-consumers
business_checks: passed-for-recorded-scenarios
old_credential_revocation: verified
post_cutover_rotation: verified
exceptions: explicitly-recorded
~~~

This is a report content template, not a mandatory file to generate. Do not put credential values, password checksums, or secret dumps into evidence. Version IDs, event IDs, and verification results are usually more useful than trying to invent a "password fingerprint."

If logs do not record password versions, do not fabricate version conclusions from missing data. Where the same login is retained, stronger evidence must combine rotation events, application generations, fresh connection creation, and properly designed revocation tests.

The absence of logs using the old login is meaningful only within known log sources, completeness, and observation windows. It does not prove every copy of the old password has vanished.

## 15. Troubleshooting Common Failures

### Secret Provider and Database Out of Sync

Symptom: application reads secret normally, but creating new connections is rejected.

Check exact database target, exact principal, promoted credential version, and database credential-change result. Do not assume a network failure simply because application error messages lack detail.

When mid-flight failures occur, keep change state explicit and use approved reconciliation. Do not let two operators set different passwords independently in two systems.

### Fails Only After Restart or Scale-Out

Cause: old processes still hold authenticated connections while new replicas use the wrong secret, lack provider read permissions, or load a different configuration.

Test cold-start and fresh-connection flows. This test is mandatory before declaring a canary successful.

### New Login Connects, but One Business Operation Fails

Usually caused by auxiliary object privileges, RLS, ownership, or session context. Capture the failed operation within authorized bounds and reconcile effective privileges with business requirements.

Do not grant global administrative rights to quick-fix an error needing privileges on one specific object.

### Scheduled Job Still Uses Old Password

Check schedulers, image-baked configs, scripts outside the main pipeline, and deployments not managed uniformly.

Add the consumer to the inventory, assign an owner, and re-confirm overlap closure timing. If the old credential is already revoked, provision the policy-compliant target flow instead of sending replacement passwords over chat.

### Rotation Causes Retry Storms

Multiple replicas may simultaneously lose connection capability and retry continuously. Design bounded backoff with jitter and separate handling for authentication errors. Also consider refresh pacing so all processes do not query the provider at the exact same instant.

Retrying alone will not fix a wrong credential. Alerts and broken-state handling are required to avoid overloading the database or provider.

### Login Revoked, Yet Old Sessions Remain

Depending on the engine, blocking new authentication and terminating current sessions are two distinct operations. Verify exact revocation behavior and which sessions require handling.

Do not terminate all sessions of a shared username without knowing which workloads use it. Migration must address this attribution risk before or during identity separation.

## 16. Cleaning Up Old Credentials and Copies

Revocation at the database is the decisive barrier against authentication with the old credential. Copies still must be addressed afterward to reduce information disclosure and prevent old configurations from returning.

Places typically needing review within assigned scope include:

- Legacy secret stores and versions retained per policy.
- Pipeline variables, scheduler configs, and deployment systems.
- Configuration files on hosts or in images.
- Operational scripts and integration tools.
- Standby configs used during failover or disaster recovery.
- Internal documentation, tickets, or chat channels that once held secrets.
- Configuration backups, artifacts, or repository history if credentials were ever present.

If a secret was ever committed, deleting it from the current file does not remove it from history. First invalidate that credential; handle history and copies per incident procedures, permissions, and organizational retention policies.

Do not delete backups or audit evidence out of scope simply to achieve a "no secrets left" label. For copies that must be retained per policy, control access and ensure credentials inside them can no longer authenticate.

Also verify whether restoring from backups reintroduces old configurations into service. A restore runbook must fetch current credentials from the target source rather than blindly reusing values from the backup.

## 17. Migration Completion Conditions

A migration can be closed when appropriate evidence exists for the following:

1. In-scope consumers have owners and are inventoried across usage cycles.
2. Target identities hold required business privileges, while out-of-role privileges are addressed.
3. Workloads automatically fetch credentials via an approved mechanism.
4. Fresh connections, restarts, scale-out, and critical batches are verified.
5. Old sessions and old pools are handled per runbook.
6. Old credentials can no longer open connections per revocation goal.
7. Old copies and configurations are removed or controlled per policy.
8. At least one rotation or target credential lifecycle cycle is verified per selected model.
9. Post-closure rollback or recovery paths are clearly defined.
10. Logs, metrics, and evidence suffice for ongoing operations without storing secrets.

Every exception must have an owner, reason, scope, expiration, and remediation plan. An unmigrated consumer must not disappear from reports just so total percentages hit 100%.

## 18. Scenario Exercise

An application with 8 replicas shares a login with a weekend job. The application reads secrets at startup. The database in this scenario accepts only one password at a time for that login. The operations team updates the password in the database and then in the vault, without restarting the application. The system continues serving for 20 minutes, then begins failing when opening new connections.

Determine:

- Why does 20 minutes of operation not prove migration success?
- If all replicas are restarted immediately, what risks does the system face?
- How can you confirm the username/password set and database target are synchronized?
- How must the weekend job be handled before closing migration?
- Without hot-reload support, which cutover strategies can be chosen?
- If the old password was leaked, what are the limits of rollback?

Analysis hints:

Existing connections can mask failures at new-connection creation time. Restarting all replicas simultaneously forces all of them to re-authenticate at once, turning a partial failure into a widespread outage. Test a candidate consumer through the real delivery path, create fresh connections, and confirm business logic before expanding.

Because this scenario allows only one valid password per login, two secret versions in the vault do not create a two-password window on the database. The team must coordinate database and provider state, or prepare a new-login strategy if suitable. The weekend job is a real consumer requiring representative testing and owner confirmation. When the old secret is compromised, recovery must use a secure credential instead of restoring that secret.

Successfully migrating database credentials means transitioning the entire access lifecycle: from identifying consumers, granting privileges, and provisioning secrets to establishing connections, rotating, revoking, and recovering. The vault is one part of this lifecycle; application stability and new control evidence demonstrate the transition is complete.
