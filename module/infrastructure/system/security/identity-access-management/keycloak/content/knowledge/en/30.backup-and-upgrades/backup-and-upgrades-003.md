# RPO, RTO, and Recovery Testing

In a centralized identity management platform, losing data can mean losing newly created accounts, reverting to old passwords, losing MFA enrollments, or bringing back a previously revoked permission. Service downtime can block login across many applications simultaneously. Therefore, a Keycloak backup strategy must be evaluated against two concrete questions: **how much identity change can we afford to lose at most**, and **how long until essential authentication and authorization flows operate again**.

This lesson focuses on setting RPO and RTO and proving recoverability through drills. The scope includes realms, clients, users, roles, groups, MFA, OIDC/SAML federations, multi-tenancy, and operational dependencies—independent of the programming technology of applications using Keycloak.

## 1. Distinguishing Objectives from Measured Results

### 1.1. RPO: Maximum Acceptable Data Loss

**Recovery Point Objective — RPO** is the maximum data loss window an organization accepts when recovering from an incident. A 15-minute RPO means that within the agreed incident scope, the organization requires the ability to recover to a point no more than 15 minutes before the incident occurred.

RPO is a business objective. Actual data loss can only be determined after selecting and verifying the recovery point:

```text
Actual data loss
    = incident time − timestamp of the latest consistently recovered data
```

This formula works well for infrastructure failures at a clear point in time. When dealing with logical corruption or an intrusion, you must select a **clean recovery point**, which may be much earlier than the time of detection. Never choose the newest backup solely to hit an RPO number if that backup already contains malicious changes.

Example: an incident occurs at 10:00; recovered data is confirmed to contain valid transactions up to 09:52. Actual data loss is 8 minutes. The 15-minute RPO objective is met, yet you must still identify changes made during those 8 minutes and assess their security impact.

In Keycloak, changes to review include:

- Creating, locking, or deleting users; modifying emails and profile data.
- Changing passwords; registering or removing MFA methods.
- Granting or revoking roles, groups, and administrative permissions.
- Changing client secrets, redirect URIs, and identity provider link settings.
- Modifying login, session, and realm policies, as well as related cryptographic material.

Even a small RPO can pose major risk if the lost change was locking a compromised account. Consequently, you must evaluate both the **duration of data loss** and the **type of data lost**.

### 1.2. RTO: Maximum Acceptable Downtime

**Recovery Time Objective — RTO** is the maximum interruption duration an organization targets for a specific service or functional group.

Clock start and stop rules must be stated explicitly. A practical definition is:

```text
Actual recovery time
    = time service passes acceptance criteria
      − time service stops meeting committed service level
```

If internal procedures measure from disaster declaration, record that interval separately. Do not use that calculation to hide detection and decision delays during which users already suffered an outage.

RTO must span the entire path back to a usable state:

```text
Detection → assessment → decision → infrastructure prep
→ data and config restore → startup
→ functional and security verification → traffic switch
→ confirmation service meets criteria
```

A restored database does not mean Keycloak is ready to serve. A process reporting healthy also does not prove users can log in with MFA, applications can verify tokens, and administrators can still revoke permissions.

### 1.3. Four Commonly Confused Concepts

| Concept | Question Answered | What It Does Not Prove |
|---|---|---|
| RPO | How much data loss is acceptable? | Whether actual backups are recoverable |
| RTO | How long an outage is acceptable? | Whether the system meets that target in drills |
| Backup | Is there an independent copy to revert to a prior state? | Whether the copy is recent enough, clean, decryptable, and complete |
| High Availability | Can service continue when a component fails? | Whether you can roll back accidental deletion, logic corruption, or intrusion |

Multiple Keycloak nodes and standby databases reduce downtime for certain faults. They do not replace backups: an accidental realm deletion or misassigned permission can replicate to standbys.

## 2. Setting Objectives by Business Impact and Incident Scope

Do not start with "how often does the system currently back up?" Start from the impact of login failure, lost identity changes, and data regenerability.

An illustrative target table:

| Functional Group | Target RPO | Target RTO | Primary Completion Criteria |
|---|---:|---:|---|
| Login for business-critical operations | 5 minutes | 30 minutes | OIDC, MFA, and representative apps operate at defined minimum load |
| Standard customer portal | 15 minutes | 60 minutes | Login, logout, refresh, and account recovery operate |
| Internal test environment | 24 hours | 1 business day | Required test realms and clients recover |

These numbers are examples only. Real targets must be agreed upon by business owners, operations, and security based on impact and cost.

Also document the scenarios to which targets apply:

1. Failure of a single application node.
2. Unavailability of the primary database or storage zone.
3. Loss of an entire deployment region.
4. Accidental deletion or misconfiguration by an administrator.
5. Attacker modification of accounts, permissions, or cryptographic material.
6. Failed upgrade requiring reversion to pre-upgrade state.

A solution might achieve a 10-minute RTO when one node fails yet require hours when recovering data in another region. Do not collapse these results into a single claim that "Keycloak RTO is 10 minutes."

In multi-tenant models, identify which tenants share a database, which realms share clients or identity providers, and which components can be recovered independently. Do not assume each realm is an independent recovery unit simply because it is a configuration boundary in the admin console.

## 3. Identifying Datasets That Must Recover Together

A database backup is essential, but the recovery plan must encompass everything that makes that data usable.

| Component | What to Prepare | How to Verify in Drills |
|---|---|---|
| Keycloak database | Consistent backup, transaction log chain if using PITR, supported restore procedure | Restore to a separate database; check data markers |
| Deployment configuration | Deployment version, hostname, proxy, TLS, DB connections, and feature settings | Start the exact build with documented configuration |
| Secrets and backup decryption keys | Secret store access, encryption keys, reissuance procedure if primary region is lost | Recovery operator accesses them via approved procedure |
| Identity cryptographic material | Key provider config, external keystore or HSM if used, recovery or rotation plan | Tokens, signatures, and verification work per chosen scenario |
| UI and extensions | Themes, providers, and custom artifacts at exact versions | Relevant login flows execute properly |
| External dependencies | LDAP, OIDC/SAML providers, DNS, SMTP, certificates, load balancers, time sync | Verify each dependency, including failure states and fallback paths |
| Audit logs | Independent storage, retention, access rights, and reconciliation capability | Locate critical changes around the recovery point |

Realm exports can be useful for migration or recreating partial configs depending on version capabilities and export method. Do not assume they hold all operational data, all session types, all external secrets, and a consistent snapshot of the whole system. To rely on them for a specific recovery target, prove it directly via drills.

Similarly, do not assume all login sessions are ephemeral or all sessions live in the database. Session storage depends on version, features, and topology. Runbooks must document which state is restored, which is recreated, and when users are forced to log in again.

### 3.1. Consistency Matters More Than a Pretty Timestamp

A "latest" backup can be unusable if the data and dependencies belong to incompatible states. Examples:

- Data contains a new client secret while application deployments still hold the old secret.
- Configuration references an external keystore unreachable from the standby region.
- The database schema was upgraded while the recovery artifact is an older Keycloak version.
- Admin accounts are restored in the database without the MFA methods or access rights needed to use them.

A **recovery set** should carry a manifest identifying: which backup, which recovery point, which deployment version, which configuration, which secret dependencies, and integrity test evidence. The manifest must not directly contain passwords, client secrets, or private keys.

## 4. From RPO Targets to Data Protection Mechanisms

### 4.1. Scheduled Periodic Backups

If only one backup is taken per day, the gap between backups can already exceed a 15-minute RPO. Beyond job schedules, account for backup creation duration, transfer time to the recovery location, and failure-detection latency.

Thus, "running a job every 15 minutes" does not prove a 15-minute RPO. What must be measured is **the age of the newest recoverable data point at the recovery site**.

### 4.2. Point-in-Time Recovery (PITR)

When the database and backup mechanism support PITR, you typically need a base backup plus an unbroken transaction log chain up to the target timestamp. A single missing link can destroy the ability to recover to the desired point.

Drills must verify:

- Required data chains are present at the recovery site.
- Decryption keys remain accessible even when the primary region is down.
- Stop timestamps are chosen and interpreted accurately per DBMS semantics.
- Transactions just before the stop point exist, and transactions after it do not appear unexpectedly.
- Post-restore data satisfies Keycloak functional checks.

### 4.3. Data Replication and Near-Zero RPO

Replication can reduce data loss during infrastructure failures, but guarantees depend on sync mode, write acknowledgment, topology, and failover procedures. Never promise zero RPO simply because a replica exists.

Even when an architecture protects every committed transaction before an infrastructure outage, it will still replicate accidental deletions or malicious changes. Historical recovery points and the ability to choose a clean point remain necessary.

### 4.4. Retaining Backups Longer Than Error Detection Time

An authorization mistake might not be discovered for days. If every pre-error backup has already expired, historical recovery can no longer help. Retention policies must weigh detection latency, data retention obligations, personal data erasure capabilities, and cost.

Identity backup data is usually sensitive. Encrypt it, restrict access, monitor usage, and protect backups from unintended modification or deletion. Primary system administrator accounts should not implicitly hold permission to destroy all recovery points.

## 5. From RTO Targets to a Time Budget

Breaking RTO into phases reveals bottlenecks. Example for a 60-minute RTO:

| Step | Illustrative Budget | Completion Evidence |
|---|---:|---|
| Detection and assessment | 8 minutes | Alert confirmed, failure scope defined |
| Declare recovery and pick data point | 7 minutes | Target point and decision-maker recorded |
| Prepare infrastructure and access | 10 minutes | Target database, network, and secrets ready |
| Data restore | 15 minutes | Data successfully restored to chosen point |
| Startup and testing | 12 minutes | Mandatory acceptance tests pass |
| Traffic switch and confirmation | 5 minutes | Requests succeed over live access path |
| Contingency buffer | 3 minutes | Buffer not exhausted |

This is a planning budget. If some steps run in parallel, total duration is measured along the critical path rather than mechanically summing overlapping durations.

Factors prone to inflating RTO during real incidents:

- Emergency access belongs to one person not on call.
- Large backups must be downloaded over constrained links.
- Decryption keys reside inside the very region that failed.
- DNS, certificates, or proxies were not prepared for the standby region.
- External identity providers do not yet allow the recovery environment's source addresses.
- Testing covers only one admin account, missing real users and service clients.
- Database restores quickly, yet post-restore performance fails to handle minimum load.

Measure data volume and restore speed at realistic scale. Results from a test realm with a handful of users do not prove RTO for an environment with millions of identities.

## 6. Designing Safe, Repeatable Drills

### 6.1. Define Clear Scope and Hypothesis

Every drill should answer a testable hypothesis, such as:

> Upon losing the primary region, the on-call team can restore the specified login services in the standby region within 60 minutes, with data loss not exceeding 15 minutes, using currently maintained backups and access rights.

Document simulated conditions, dependencies kept running, what was pre-provisioned, and what ran inside the RTO clock. Drills run on pre-built infrastructure must not be reported as evidence for a cold-rebuild scenario.

### 6.2. Isolate the Recovery Environment

Restoring a production backup into a test environment brings along personal data, admin accounts, client secrets, and live connection configs. Before starting the restored service, control network and access paths:

- Restrict who can enter the environment and protect restored data.
- Block real emails, SMS, or webhooks; use test sinks when testing notifications.
- Control outbound connections to LDAP, identity providers, and external systems; avoid unintended writes or syncs.
- Prevent the test environment from accidentally registering into production load balancers or clusters.
- Ensure real users or applications cannot accidentally hit the test recovery instance.

Any adjustments to hostnames, secrets, or federation configs for testing must be documented. Changing these values can cause test behavior to diverge from real recovery operations. When verifying unmodified hostnames and issuers, use an isolated environment with controlled name resolution and routing—never casually expose a second instance publicly under the same service identity.

### 6.3. Create Data Markers to Measure RPO

Comparing backup file timestamps alone is not enough. In a drill environment or via approved synthetic accounts, generate a series of clearly identified and timestamped data markers:

```text
09:40  Create synthetic user A
09:45  Assign test group to A
09:50  Modify marker attribute on A
09:55  Revoke a test role from A
10:00  Simulate incident
```

After recovery, reconcile each marker's state against source data and audit logs. Synthetic markers demonstrate an observable recovery window; to conclude precisely down to the last transaction, combine them with evidence from the database recovery mechanism.

Use explicit timezones, preferring UTC in reports, and ensure participating systems stay time-synchronized. Clock skew of even a few minutes can invalidate RPO conclusions.

## 7. Sample Recovery Runbook

The runbook below outlines operational sequence rather than runnable commands. Exact commands must fit the Keycloak version, database, and deployment platform in use.

### Step 1: Confirm Incident and Block Competing Changes

Determine whether the issue is infrastructure failure, logic corruption, or a security incident. If failing over to a standby region, fence off the old side per design to prevent split-brain writes. Preserve logs and necessary evidence; do not overwrite data sources still needed for investigation.

### Step 2: Select Recovery Point

Select the target point based on integrity, cleanliness, and business requirements. Document the expected window of lost changes, the approver, and security actions that must be reapplied post-restore.

For intrusion incidents, never put suspected compromised cryptographic material or credentials back into use merely because they appear in a valid backup. Recovery decisions and secret rotation decisions must be coordinated.

### Step 3: Prepare Compatible Deployment Bundle

Prepare the exact artifacts, configuration, themes, providers, and secret store permissions per the manifest. When recovering from a failed upgrade, use a deployment version and database state verified together. Never assume running an older version against an upgraded schema is a valid rollback.

### Step 4: Restore Data to a Controlled Target

Execute the standardized database restore procedure; verify the base backup and required logs were applied. Check for restore errors and consistency before allowing Keycloak to connect.

### Step 5: Controlled Startup

Start only the components necessary for verification. Verify database connectivity, secret stores, certificates, system clocks, and external dependencies. Emergency administrative actions must be audited and conclude with revoking or adjusting temporary privileges.

### Step 6: Run Acceptance Tests

Execute the agreed verification matrix. If restored data predates the incident, reconcile and reapply critical security changes from trusted sources. Do not blindly replay the entire change history during an intrusion response.

### Step 7: Switch Traffic

Switch via designed DNS, proxy, or load balancer procedures. Confirm the path used by real users and applications, including issuer, TLS, and reachability of required endpoints. Monitor load, errors, latency, and signs of writes hitting the old side.

### Step 8: Record Recovery Time and Continue Monitoring

Stop the clock only when all acceptance criteria are satisfied. Secondary tasks such as restoring non-critical features or root-cause investigation may continue afterward, provided they were classified beforehand—never drop criteria from scope after seeing a failure.

## 8. Post-Recovery Verification Matrix

Not every combination must run in every drill. Maintain a mandatory core suite covering critical flows, and rotate broader coverage by risk.

| Test Group | Representative Scenario | What to Confirm |
|---|---|---|
| Realms and config | Representative realm, password policy, login config | Data matches recovery point with no unexpected config drift |
| OIDC | Login via test client, authorization code exchange, refresh if used | Redirect URIs, issuer, audience, and token verification match |
| SAML | Login via a representative service provider | Metadata, certificates, attribute mappings, and signatures work |
| MFA | Test account with active method | Authentication succeeds; no unintended MFA bypass paths exist |
| Authorization | Authorized user and restricted user | Both allow and deny flows work properly |
| Roles and groups | User in multiple groups, composite roles if used | Effective permissions match recovery point and security reconciliation |
| Federated identities | Login via representative LDAP or external IdP | Identity linking and external dependencies work per policy |
| Sessions | Old sessions, fresh login, refresh, and logout | Behavior matches session storage design and recovery policy |
| Service clients | Client obtaining tokens via permitted grant | Secret or key works; scopes and least privileges are accurate |
| Multi-tenancy | Two tenants with distinct data and permissions | No identity, config, or permission leakage across tenant boundaries |
| Administration | Operational admin and restricted admin accounts | Admin functions work without unintended privilege escalation |
| Performance | Committed minimum login and refresh load | Latency and error rates stay within acceptable thresholds |
| Observability | Alerts, logs, and recovery events | On-call sees errors, has evidence, and logs leak no secrets |

### 8.1. Tokens Surviving After the Incident

Restoring Keycloak does not automatically invalidate every token issued before the incident. Some applications verify signed tokens locally and may keep accepting them until expiry per their policies.

If the scenario requires emergency access revocation, drill the full revocation chain: session policies, token lifetimes, application verification checks, and key/secret rotation where warranted. Never treat "deleted server sessions" as proof that all applications now reject all old tokens.

### 8.2. Negative Access Testing

A system that recovers yet lets a locked account log in or allows a regular user into admin functions is still a failure. Negative cases should cover disabled accounts, missing roles, wrong tenants, and missing MFA per policy.

## 9. Example Drill Measurement and Evaluation

Suppose approved targets are a 15-minute RPO and 60-minute RTO for core login flows.

```text
10:00  Primary service outage begins
10:04  Alert confirmed
10:10  Decision made to recover in standby region
10:18  Target infrastructure and access rights ready
10:34  Database restore completes
10:39  Keycloak starts and basic checks pass
10:49  OIDC, SAML, MFA, authorization, and negative checks pass
10:54  Traffic switched and live access path verified
```

Database evidence and marker checks confirm the recovered data point is 09:52. Thus:

```text
Actual data loss     = 10:00 − 09:52 = 8 minutes
Actual recovery time = 10:54 − 10:00 = 54 minutes
```

Both targets pass under these drill conditions. However, the report must still state limitations—for instance, standby infrastructure was pre-provisioned, load testing only hit the defined minimum, and one external identity provider was out of scope.

Stopping the clock at 10:39 yields 39 minutes, omitting the 15 minutes needed to prove usability and shift traffic onto the live path. That is a measurement distortion, even though the database restore itself succeeded.

Next, reconcile the 09:52–10:00 window. If an account lock applied at 09:56 was lost, operations must reapply the lock from a trusted source before opening service per security criteria. Time spent doing so must sit inside the clock if it is a prerequisite for safe operation.

## 10. Drill Record Template

The template below is custom organizational drill metadata, not a Keycloak configuration:

```yaml
exercise:
  id: iam-dr-2026-01
  scenario: loss-of-primary-region
  scope:
    realms: [customer, workforce]
    capabilities: [oidc-login, saml-login, mfa, authorization]
  objectives:
    rpo_minutes: 15
    rto_minutes: 60
  measurement:
    clock_start: service-impact-start
    clock_end: all-required-acceptance-checks-pass-after-traffic-switch
  recovery_set:
    backup_reference: backup-catalog-reference
    database_recovery_point_utc: "2026-01-20T02:52:00Z"
    deployment_manifest_reference: approved-manifest-reference
    secrets_reference: recovery-secret-access-procedure
  results:
    observed_data_loss_minutes: 8
    observed_recovery_minutes: 54
    required_checks_passed: true
    security_reconciliation_completed: true
  limitations:
    - standby-infrastructure-preprovisioned
    - external-provider-outage-not-simulated
  evidence:
    - restore-job-log-reference
    - transaction-marker-report-reference
    - acceptance-report-reference
  follow_up:
    owner: iam-operations
    action: reduce-manual-secret-access-delay
    due_date: "2026-02-15"
```

Actual records should also log start/end timestamps per step, operators, runbook deviations, errors encountered, mitigations, and evidence. Never record passwords, tokens, MFA recovery codes, or private keys in drill reports.

## 11. Cadence and Triggers for Re-Drilling

Appropriate cadence depends on service criticality and organizational requirements. Frequent automated checks can be paired with periodic operator-led drills. A sensible schedule ensures recovery defects are caught before the system actually needs its backups.

Beyond regular cadence, consider re-drilling when:

- Upgrading Keycloak or changing features affecting storage and sessions.
- Changing database versions, backup mechanisms, or retention policies.
- Changing topology, deployment regions, secret stores, HSMs, or certificate management.
- Modifying hostnames, proxies, identity providers, or critical login paths.
- Data grows significantly, invalidating download and restore duration assumptions.
- A drill fails or a real incident exposes missing steps in the runbook.

After an upgrade, verify recoverability in the new state as well as the supported, pre-tested rollback path. A backup taken cleanly before an upgrade has value only if matching artifacts, configs, and procedures remain intact to use it.

## 12. Misleading Conclusions to Avoid

| Misleading Conclusion | Proper Assessment |
|---|---|
| "Backup job is green so DR is ready" | Prove you can restore, decrypt, and pass acceptance flows |
| "Backups run every 15 minutes so RPO is 15 minutes" | Measure the newest consistent data point actually recoverable at the target |
| "We have a replica so no data can ever be lost" | Verify replication mode, covered failure modes, and historical recovery needs |
| "Keycloak is healthy so RTO is done" | Complete committed business, security, and live-traffic checks |
| "Restoring the whole DB brings back every dependency" | Verify configs, secrets, keys, artifacts, and external services |
| "RPO was met so no need to check lost permissions" | Reconcile account locks, MFA, secrets, and authorization changes |
| "Logging in again succeeded so we are good" | Test access denials, sessions, multi-tenancy, and service clients too |
| "Last drill passed so it will always pass" | Re-verify after changes and at current data scale |

## 13. Completion Criteria for a Recovery Strategy

A Keycloak recovery strategy is operationally ready when concrete conditions are met:

- Every critical functional group has a clear RPO, RTO, incident scope, and owner.
- The recovery set includes data, deployment versions, configs, and access paths for needed secrets.
- Recovery works from independent backups under conditions matching committed scenarios.
- Evidence exists measuring both recovered data point and total outage duration.
- Login, authorization, MFA, federation, session, and negative access checks pass within scope.
- Procedures exist to handle lost security changes and suspected compromised secrets.
- Drill limitations are disclosed transparently, and failed items have assigned owners for remediation.

The value of RPO and RTO lies in enabling decisions: where to invest, what data loss is acceptable, when to fail over to a standby region, and what evidence justifies reopening the service. Recovery testing turns those targets into observable, repeatable operational capability.
