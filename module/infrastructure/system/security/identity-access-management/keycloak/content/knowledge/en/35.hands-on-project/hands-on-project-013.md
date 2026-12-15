# Rehearsing Backup Restoration and Upgrade Verification in a Test Environment

## Lab Objectives

A backup holds recovery value only when it can be restored and operated. Likewise, a Keycloak upgrade is ready for rollout only after verifying data, logins, authorization, integrations, and rollback procedures against the exact target release.

This lab combines two rehearsals in an isolated environment:

1. Restore a backup set using the matching Keycloak release and verify restored state.
2. Upgrade the restored instance to the target release, verify behavior, and rehearse rollback using the pre-upgrade application and database.

Database command examples use PostgreSQL. When deploying another database engine, preserve the exact verification gates while using vendor-supported backup/restore tools. Keycloak checks cover OIDC, SAML, MFA, roles, groups, external IdPs, and multi-tenant systems, independent of Java or Spring Security.

## 1. Defining What Must Be Proven

Establish at least three independent conclusions:

| Conclusion | Required Evidence |
| --- | --- |
| Backup set is restorable | Database rebuilt, required configs/secrets intact, old release operates |
| New release is compatible | Migration completes and critical functional/security behaviors pass |
| Rollback is viable | Old release and pre-upgrade database rebuild within measured time |

A restore command exiting with code 0 does not prove users can log in. A rendering login page does not prove roles, groups, or tenant policies survived intact. Keeping an old image in a registry does not prove it can run against a database schema altered by a newer release.

Per the [Keycloak upgrading guide](https://www.keycloak.org/docs/latest/upgrading/), a migrated database must never be assumed safe to reuse with an older server version. When rolling back after schema changes, restore the older software/config alongside an appropriate pre-upgrade database backup.

## 2. Pinning Versions and Change Scope

Use two symbols throughout the lab:

```text
V0 = current Keycloak version that produced source data
V1 = target Keycloak version planned for upgrade
```

Before running, substitute exact versions and image digests or installer checksums. Never use mutable `latest` tags in rehearsals, as results would no longer tie to concrete artifacts.

Document:

- Keycloak versions, image digests, and enabled/disabled features.
- Database version, dump/restore tools, and supported JDBC drivers.
- Custom providers, themes, and artifact checksums.
- Build options, runtime flags, hostnames, proxies, caches, and clustering settings.
- Required secrets, keystores, trust stores, vault paths, or HSM references.
- Expected configuration and behavioral changes moving from V0 to V1.

Read migration notes across the entire version span traversed, not merely V1's highlight page. Verify database support matrices for both releases. The newest database version on the market is not automatically Keycloak-supported; check the [Keycloak database guide](https://www.keycloak.org/server/db) for each release.

The baseline lab keeps the database major version constant and changes only Keycloak. Changing database major versions, OS, proxies, and multiple providers simultaneously obscures root causes on failure. Separate unrelated changes into phases or record them in a change matrix.

## 3. Building an Isolated Rehearsal Environment

### 3.1. Data Branches

Prepare separate test databases:

```mermaid
flowchart TD
    S[Lab source running V0] --> B0[Backup B0]
    B0 --> R[Database R: restore V0]
    R --> D[Reapply required security changes]
    D --> B1[Pre-upgrade Backup B1]
    B1 --> U[Database U: test upgrade V1]
    B1 --> RB[Database RB: rollback drill V0]
```

Example names:

| Branch | Database | Server Using Data |
| --- | --- | --- |
| Lab source | `kc_lab_source` | V0 |
| Restore | `kc_rehearsal_restore` | V0 |
| Upgrade | `kc_rehearsal_upgrade` | V1 post-migration |
| Rollback | `kc_rehearsal_rollback` | V0 from B1 |

Never point old and new versions arbitrarily at the same database. Branches need isolated database permissions, cluster discovery settings, and caches so nodes never accidentally join the same cluster.

### 3.2. Isolating Before Booting Clones

A Keycloak clone can hold client secrets, signing keys, MFA secrets, LDAP/SMTP/IdP credentials, and integration hooks. Even if labeled "test," it can still mint tokens or send requests to live systems if left unisolated.

Before initial boot:

- Use isolated networks, namespaces, and databases accessible only to testers.
- Block egress to production databases, SMTP, LDAP, IdPs, webhooks, client logout URLs, and out-of-scope systems.
- Use SMTP sinks, test IdPs, and test federated data for integration checks.
- Isolate cache/discovery, storage, and secret identities from production.
- Confirm no node or auto-restart daemon points inadvertently at target databases.
- Protect backup archives and decryption keys commensurately with contained data.

By default, the lab uses synthetic data from a lab source. When rehearsing against production copies, obtain authorization, apply PII controls, and enforce secret sanitization. Renaming an environment does not reduce data sensitivity.

### 3.3. URLs and Issuers in Rehearsals

You may use a stable test hostname, such as `https://sso-rehearsal.lab.example`, across sequential phases. Register test clients with the rehearsal environment's redirect URIs.

The issuer will differ from production if the hostname differs. Reflect that in test expectations. Never disable issuer checks in applications just to accept clone tokens.

Keep a clear list of mandatory isolation overrides (hostname, SMTP, test IdP, logout URLs). Maintain identical overrides when comparing V0 and V1 so environmental differences are never mistaken for upgrade regressions.

## 4. Defining a Complete Recoverable Backup Set

Manage a backup as an atomic bundle sharing a single recovery point:

| Component | Why Needed |
|---|---|
| Database backup | Stores realms, clients, users, and persistent database state |
| V0 image/package | Reproduces exact pre-upgrade runtime |
| Build/runtime config | Reproduces hostnames, database settings, features, proxies, and ops flags |
| Providers and themes | Avoids booting cleanly while missing critical flows, mappers, or UI |
| Secret/keystore/vault references | Enables decrypting, authenticating, and signing per restored state |
| Infrastructure config | Reproduces TLS, routing, DNS, DB permissions, and clustering |
| Manifest and checksums | Binds artifacts together and verifies integrity |
| Recovery point and change log | Clarifies captured state and deltas needing reapplication |

If keys reside outside the database, a database dump does not back up those keys. If users live in LDAP, a Keycloak dump does not restore LDAP. If audit logs ship externally, know which system holds that evidence.

Realm exports are helpful for config migration or selective imports, yet are not automatically complete backups. The [Keycloak import/export guide](https://www.keycloak.org/server/importExport) notes consistency limits and unexported runtime data like certain sessions and events. This lab uses database backups paired with operational artifacts to test restoration.

Never copy a live running database data directory as if it were a consistent snapshot. Use supported database backup methods and ensure storage snapshots respect vendor consistency guarantees.

## 5. Creating Baseline Data and Recovery Point B0

### 5.1. Minimum Dataset

In the V0 lab source, prepare:

| Data | Post-Restore Check |
|---|---|
| One test realm | Name, login settings, and session lifespans |
| Public OIDC client | Authorization Code + PKCE, redirects, and scopes |
| Test API client | Audience and enforced permissions |
| Confidential client / service account | Test credentials and least-privilege access |
| Standard user | Login, attributes, and groups intact |
| User with test business roles | Permitted actions succeed; forbidden actions denied |
| User Disabled prior to backup | Cannot create new sessions |
| MFA-enrolled user | Authenticates with enrolled factor |
| Test IdP/SAML/LDAP if present | Mappings, trust, and sessions per integration model |

Capture the baseline via UI or authorized Admin REST API. Favor stable object IDs, approved configs, and transaction outcomes over raw user/client counts.

Also create user `revoked-after-backup`, initially Enabled. This user exercises RPO awareness and reapplying security deltas.

### 5.2. Write Freeze for Lab Consistency

For a clean rehearsal:

1. Finish active test transactions.
2. Stop all V0 lab source nodes and admin tools capable of writing.
3. Record the recovery point timestamp and matching V0 artifacts.
4. Execute the database backup.

PostgreSQL `pg_dump` can snapshot a live database consistently; halting writes in the lab simplifies aligning database state with config artifacts and baselines. Production backups may use physical backups and WAL/PITR; test the exact method your organization relies on during incidents.

### 5.3. `pg_dump` Example

Prepare PostgreSQL connection service `kc_lab_source` and secure credential delivery. Never pass plaintext passwords directly on command lines or in shared scripts.

PowerShell example:

```powershell
$archivePath = 'D:\restore-drill\B0-keycloak.dump'
pg_dump --dbname='service=kc_lab_source' --format=custom --file=$archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Creating backup B0 failed.'
}
Get-FileHash -LiteralPath $archivePath -Algorithm SHA256
```

Ensure the destination directory exists with proper permissions beforehand. Record checksums, timestamps, tool versions, database versions, and exit codes in the backup manifest. Checksums detect artifact tampering; they do not guarantee restorability or source trustworthiness.

`pg_dump` backs up a single database; global objects like roles/tablespaces and extension packages require separate planning. Use tools compatible with the source database, e.g. matching major versions in the lab. See [pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html) and [connection service files](https://www.postgresql.org/docs/current/libpq-pgservice.html).

### 5.4. Creating Post-Backup Changes

Restart V0 lab source, disable `revoked-after-backup`, and log the event in a security delta list. You may also revoke a permission or rotate a lab-only client secret.

This creates an explicit distinction:

```text
At B0:    revoked-after-backup was Enabled
After B0: account was Disabled
```

Do not modify B0 to hide this difference. You want to observe the exact security consequence of rolling back to an older point in time.

## 6. Restoring B0 into Database R

### 6.1. Preparing an Empty Target

Have the database operator create an empty `kc_rehearsal_restore` database on the test server with an appropriate owner role. Ensure connection service `kc_rehearsal_restore` points strictly there.

Before restoring, verify database name, server address, and connected user. TLS certificates or server auth must validate; a service name in a config file alone does not prove you are not pointing at the wrong environment.

Read-only verification query:

```powershell
$targetService = 'kc_rehearsal_restore'
psql --dbname="service=$targetService" --no-psqlrc --command="SELECT current_database(), inet_server_addr(), current_user;"
if ($LASTEXITCODE -ne 0) {
    throw 'Could not verify target database.'
}
```

Match output against the approved target before running write commands. Confirm the target holds no data needing preservation and no Keycloak instances are running against it.

### 6.2. Inspecting Archive Contents and Restoring

```powershell
$archivePath = 'D:\restore-drill\B0-keycloak.dump'
pg_restore --list $archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Could not read archive B0.'
}

pg_restore --dbname='service=kc_rehearsal_restore' --no-owner --no-acl --role=keycloak_rehearsal --exit-on-error --single-transaction $archivePath
if ($LASTEXITCODE -ne 0) {
    throw 'Restoring B0 failed; do not start Keycloak.'
}
```

In this example, `keycloak_rehearsal` is a dedicated rehearsal role; the restoring user must be allowed to switch to it. `--no-owner` and `--no-acl` avoid carrying source database roles/ACLs verbatim into the lab; they do not strip business roles and permissions inside Keycloak's tables.

`--clean` and `--create` are omitted because the target database was prepared separately. If restore errors occur, investigate root causes; never drop `--exit-on-error` to manufacture a superficial pass.

`--single-transaction` fits the lab and prevents partial commits on failure. For large databases, design transaction boundaries, memory, and parallel restore (`--jobs`) carefully per database docs; never combine `--jobs` arbitrarily with incompatible flags. See [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html).

Listing the archive is only a preliminary check. A clean restore followed by real Keycloak transactions provides proof of recovery.

## 7. Starting V0 and Verifying B0 State

Use the exact restored V0 image/package and matching config. Change only parameters listed in your isolation overrides.

Conceptual runtime configuration example:

```text
KC_DB=postgres
KC_DB_URL=jdbc:postgresql://db-rehearsal.lab.example:5432/kc_rehearsal_restore
KC_DB_USERNAME=keycloak_rehearsal
KC_HOSTNAME=https://sso-rehearsal.lab.example
```

Supply the database password via your environment's secret mechanism. If using an optimized image, build options, providers, and health/metrics must be built properly prior to startup. Never take a mismatched image and expect runtime flags to compensate for build-time differences.

On a properly prepared distribution, startup may look like:

```text
bin/kc.sh start --optimized
```

On Windows, use `kc.bat`; in containers, use the image entrypoint. Actual execution must match the artifact you deploy in practice—never substitute `start-dev` into a production rehearsal.

### 7.1. Initial Verification Gates

Verify in order:

1. Boot logs show zero schema, provider, key, truststore, or database connection errors.
2. Startup/readiness/health checks pass per operational config.
3. Discovery returns issuer and endpoints using the test hostname.
4. Admin Console opens for authorized lab admin accounts.
5. Key realms, clients, users, groups, and roles match the B0 baseline.
6. Real login and API transactions succeed.

Never edit Keycloak internal tables with SQL to force a server to boot. Schema or migration failures must follow release- and database-supported procedures.

### 7.2. Functional and Security Matrix

| ID | Test Case on Restored V0 | Expectation |
| --- | --- | --- |
| R01 | OIDC Code + PKCE login | Right user, right issuer/audience per test config |
| R02 | Unregistered Redirect URI | Rejected |
| R03 | MFA user fresh login | Completes factor per policy |
| R04 | User Disabled prior to B0 | Cannot establish new session |
| R05 | Standard user attempts privileged action | Denied |
| R06 | Authorized user invokes permitted action | Succeeds within scope |
| R07 | Tenant A user accesses Tenant B object | Denied; zero data leakage |
| R08 | Test service account | Obtains token with exact least privilege |
| R09 | Logout then refresh terminated session | Matches locked-down session contract |
| R10 | Test IdP/SAML/LDAP if in scope | Mappings, trust, and user states accurate |

If an integration does not exist in your deployment, mark Not Applicable with a clear reason. If an integration exists yet the lab lacked dependencies to test it, mark Untested rather than converting it to PASS.

### 7.3. Sessions and Keys Post-Restore

Never assume all sessions survive or all sessions vanish. Outcomes depend on backed-up tables, release version, session storage config, caches, and external dependencies.

For sessions expected to persist, use safely managed test artifacts to check refresh or re-authentication per policy. For sessions expected to reset on restore, verify users can log back in without misattributed permissions.

Verify signing keys, client secrets, MFA credentials, and vaults/keystores via real transactions. Matching row counts alone do not prove encrypted credentials can still be decrypted or used.

## 8. Critical Case: Restoration Can Revive Stale Security State

On R restored from B0, inspect `revoked-after-backup`. It may revert to Enabled because at B0 the account had not yet been disabled.

This is not necessarily a restore bug. It proves the backup faithfully reverted state to an earlier timestamp, while proving the restored instance is not yet fit to serve traffic under current security policy.

Separate two distinct outcomes:

```text
Restored B0 state:              May PASS
Fit to serve current traffic:   FAILS until revocations are reapplied
```

Execute:

1. Cross-check change logs recorded after the backup timestamp.
2. Reapply Disabled status to the test user.
3. Reapply simulated permission revocations, credential rotations, or key retirements within scope.
4. Confirm old accounts/credentials can no longer mint unauthorized sessions or tokens.
5. Record timestamps and evidence of reapplied security deltas.

In a real incident, these deltas may include locking compromised accounts, stripping roles, revoking secrets, or retiring leaked keys. Never open production traffic solely because the server booted while a restore resurrected a previously blocked access path.

Do not treat reapplying deltas as automatically revoking all previously issued JWTs. Where existing tokens matter, verify revocation at the relevant enforcement points.

## 9. Creating B1 and Preparing for Upgrade

Once R is verified and security deltas are reapplied:

1. Stop all V0 nodes attached to branch R.
2. Create backup B1 of database R using the verified procedure.
3. Archive the matching V0 image, configs, and providers alongside B1.
4. Restore B1 into empty database U; do not upgrade database R directly.
5. Confirm no V0 process or daemon still points at U.
6. Prepare pinned V1 image/configs and compatible providers/themes.

B1 serves as the pre-upgrade checkpoint for subsequent phases. Manifests must distinguish B0 and B1; never overwrite a single `backup.dump` file across phases.

### 9.1. Choosing Recreate vs. Rolling Upgrade

The baseline lab uses a recreate strategy: old-version nodes in the target branch stop before new-version nodes start. This avoids falsely assuming every V0/V1 pair can run concurrently.

If production requires rolling updates, run a dedicated rehearsal matching that exact release pair, features, configs, and providers. Releases supporting `update-compatibility` can run it per release notes to evaluate rolling feasibility.

Documented command form:

```text
bin/kc.sh update-compatibility metadata --file=/rehearsal/old-metadata.json
bin/kc.sh update-compatibility check --file=/rehearsal/old-metadata.json
```

The first command runs under V0 with old config; the second runs under V1 with new config. Execute inside isolated test artifacts/environments passing complete configuration flags; never run arbitrarily against live serving installations as certain commands can affect optimized builds.

Never parse raw metadata JSON manually instead of relying on the tool output and migration notes. The tool is not present in every version, and a compatibility pass does not replace behavioral testing. See [Keycloak update compatibility](https://www.keycloak.org/server/update-compatibility).

## 10. Starting V1 on U and Monitoring Migration

Start a single V1 node following the migration plan for the release. Monitor logs and database status using supported operational tooling. Wait until migration completes and the node reaches readiness before starting additional test nodes or verification traffic.

Never start V0 against U after V1 has altered the schema just to "see if it boots." On failure:

- Stop opening traffic or additional nodes.
- Capture logs, timestamps, configs, and exact artifact references.
- Determine how far migration altered the database using supported procedures.
- Either rebuild U cleanly from B1 to retry or proceed to the rollback drill; never hand-patch internal tables.

If a release requires manual SQL migrations or carries large-dataset caveats, follow that exact release's instructions. Never copy a migration flag from another version assuming it is universally valid.

## 11. Comparing Behavior Before and After Upgrade

Re-run the exact R01–R10 matrix on V1 with identical test identities, clients, and target data. Adjust expected results only where migration notes document intentional changes reviewed and approved within lab scope.

Additional comparison areas:

| Area | What to Compare |
|---|---|
| Authentication flows | MFA, required actions, conditions, and error branches |
| Authorization | Effective permissions via roles/groups/composites and object policies |
| Protocols | Claims, audience, issuer, redirects, discovery, refresh, and logout |
| Identity brokering | Linking existing users, new external users, mappers, anti-hijack protections |
| Federation | User lookups, login, disabled status, and sync within test scope |
| Credentials/keys | Client secrets, signing keys, JWKS, and consumer trust |
| User interfaces | Login/themes, Account Console, and Admin Console for real tasks |
| Observability | Logs, event listeners, metrics, health, and active alerts |
| Clustering | Node startup, failover, drain, and cache behavior per test topology |
| Performance | Latency, error rates, DB connections, and resource usage under representative load |

For custom providers and themes, "boots without errors" is only a starting gate. Exercise every custom execution, mapper, and UI page to confirm it still functions.

A new claim or altered attribute normalization can change how downstream apps behave. Verify through real lab apps and APIs rather than eyeballing payloads and skipping enforcement points.

### 11.1. Testing Sessions Across Restarts/Upgrades

If session preservation is required, add a dedicated test case:

1. Establish test sessions on V0 before the corresponding backup/upgrade step.
2. Document session types and expectations per V0/V1 documentation.
3. Execute the rehearsal with matching session stores.
4. Test refreshes or interactive requests post-upgrade.
5. Verify logout and revocation continue functioning.

If the configuration or upgrade path does not preserve that session type, requiring users to re-authenticate may be expected behavior. Judge against the accepted contract rather than calling every re-login a bug or every surviving session a security win.

### 11.2. Meaningful Load Comparisons

Use identical transaction mixes, concurrency, and warm-up periods for V0 and V1. Record test environment resources and differences relative to production.

A single manual login does not prove production capacity. Conversely, do not claim full-scale benchmarking if the session only tested restoration and functional compatibility. State clearly which performance aspects were actually verified.

## 12. Rehearsing Rollback Using Database RB

After testing V1, create a post-upgrade marker, such as test user `created-after-upgrade`. Record the timestamp; never use this account for real business operations.

Then rehearse:

1. Stop all V1 nodes pointing at U and disable auto-restart.
2. Prepare empty database RB on test infrastructure.
3. Restore B1 into RB using the verified procedure.
4. Restore the matching V0 image/package, configs, providers, and secrets from B1.
5. Point the rollback branch config strictly at RB, never migrated U.
6. Start V0 and wait for operational readiness gates.
7. Re-run the critical functional and security matrix.

Passing criteria:

- V0 operates cleanly on pre-upgrade data.
- Security deltas captured in B1 remain effective.
- `created-after-upgrade` is absent because it was created after recovery point B1.
- Timings are measured across restore, configuration, boot, and verification.
- Zero V1 processes accidentally connect and re-migrate RB.

Losing a user created after B1 is an inherent consequence of point-in-time recovery, not a random restore defect. When planning production cutovers, specify how post-cutover changes and newly issued security revocations will be reconciled. Never promise rollback retains every new-system mutation.

Preserve U in isolation if post-mortem analysis is needed. Never use a database overwritten by multiple test versions as proof that rollback is reproducible.

## 13. Measuring RPO, RTO, and Upgrade Duration

Distinguish these timestamps:

```text
T_point    = data point recoverable by the backup
T_incident = simulated incident or restore request start time
T_start    = start of restoration execution
T_ready    = time required functionality and security policy become serviceable
```

Compute:

```text
Observed RPO       = T_incident - T_point
Observed RTO       = T_ready - T_incident
Execution duration = T_ready - T_start
```

Never mechanically equate the dump file's finish time with the recovery point. For snapshots, dumps, or PITR, determine exact data-point semantics from your backup method.

RTO encompasses fetching artifacts, decryption, restoration, dependency configuration, migrations if any, server boot, and required verification. Reporting only `pg_restore` runtime omits major portions of recovery.

When comparing against targets, record dataset size, backup transfer bandwidth, I/O, node counts, and load. A tiny lab database cannot substantiate SLA commitments for a large production database.

## 14. Evidence and Acceptance Criteria

Sample report manifest:

```yaml
drillId: KC-RESTORE-UPGRADE-LAB
sourceVersion: <actual-V0>
targetVersion: <actual-V1>
sourceArtifactDigest: <pinned-digest>
targetArtifactDigest: <pinned-digest>
backupB0: <backup-set-identifier>
backupB1: <pre-upgrade-identifier>
backupIntegrity: PASS
restoreV0: PASS
securityDeltaReapplied: PASS
upgradeV1: PASS
rollbackV0FromB1: PASS
productionPublished: false
```

Values are illustrative; mark PASS only after gathering evidence. Never store passwords, private keys, OTP seeds, or tokens in manifests.

Decision matrix:

| Result | Permitted Conclusion |
| --- | --- |
| Archive readable but not restored | Preliminary artifact check only |
| Restore succeeds, no transactions run | Database rebuilt; serviceability unproven |
| V0 runs but revocation deltas unapplied | Old point restored; unfit for current security state |
| V1 boots but business/security tests fail | Upgrade verification failed |
| V1 passes, rollback untested | Upgrade evidenced; rollback remains unproven |
| Restore, upgrade, and rollback pass within defined scope | Rehearsal evidenced for scope; evaluate production gaps before rollout |

Deliverables should include sanitized logs, measured timings, integration checklists, config diffs, digests/checksums, and untested boundaries. Do not store full token payloads or user data dumps in test reports.

## 15. Common Pitfalls and Resolutions

| Symptom | What to Check |
| --- | --- |
| Restore lacks owners/roles/extensions | Database backup scope, global objects, external archive dependencies |
| Boot fails decryption/credentials/keystore | External secrets or keys not restored alongside DB |
| Wrong issuer; clients reject tokens | Hostname/proxy settings and test client expectations out of sync |
| Login works but permissions wrong | Roles/groups/composites, mappers, default roles, and recovery-point data |
| IdP/LDAP fails | Intentional egress isolation or missing test dependencies? |
| Provider/theme errors only when exercised | Artifact compatibility and untested code paths |
| Database re-migrated unintentionally | Auto-restarting node/operator or mispointed connection string |
| V0 fails after V1 | Accidentally reused U instead of restoring B1 |
| Revoked account works again | Old backup resurrected pre-revocation state; apply security deltas |
| Fast drill yet production expected slow | Differences in dataset size, I/O, network, or traffic |

When a phase fails, log the failure and revert to a known checkpoint. Never delete logs, ignore restore warnings, or patch internal tables manually just to produce a green PASS table.

## 16. Concluding the Drill

After gathering evidence, shut down rehearsal instances, revoke rehearsal credentials, and dispose of test databases and backups per permitted retention policies. If keeping data to debug upgrade failures, continue protecting it as sensitive secret- and PII-bearing material.

Restore any temporary lab source adjustments, confirm post-B0 security changes remain intact, and update runbooks using strictly verified steps. Drill results must specify the exact V0/V1 pair, backup set, topology, and test scope; a drill pass is not automatically production deployment approval.