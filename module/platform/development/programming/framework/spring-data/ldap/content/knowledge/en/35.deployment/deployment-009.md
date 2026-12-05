# Recovery Verification, Data Reconciliation, and Incident Response Procedures

Deploying an application using **Spring Data LDAP** does not end when the service boots and connects to the directory. In operations, an LDAP server can lose a node, suffer database corruption, receive an unintended schema change, have entries deleted accidentally, expire TLS certificates, or experience replication interruptions. After restoring service, the application may still encounter missing data, incorrect group memberships, or incomplete provisioning workflows.

A reliable deployment plan must answer three questions:

1. **To what point in time can service and data be recovered?** This is the scope of backups, restores, and RPO/RTO targets.
2. **How do you prove data is accurate after recovery?** This is the scope of recovery verification and reconciliation.
3. **Who does what when an incident occurs?** This is the scope of incident runbooks, authorization, coordination, and operational evidence.

This lesson guides you through building a recovery workflow for Spring Data LDAP in production. It covers setting recovery targets, protecting directory data and configuration, distinguishing OpenLDAP vs. Active Directory recovery, post-restore verification, reconciliation with authoritative data sources, safe endpoint cutover, and end-to-end incident handling from detection through incident closure.

## 1. Learning Objectives

After this lesson, you will be able to:

- Define RPO, RTO, data scope, and dependencies that must be protected.
- Design backups covering LDAP data, schemas, configuration, certificates, and operational state.
- Distinguish database-level consistent backups from consistent states of a business workflow.
- Establish separate backup/restore procedures for OpenLDAP and Active Directory.
- Distinguish authoritative restore, nonauthoritative restore, and rebuilding a new domain controller.
- Restore in an isolated environment before returning a node to production.
- Verify Root DSE, naming contexts, binds, ACLs, TLS, schemas, entries, and replication.
- Reconcile LDAP against HR, identity providers, or authoritative data sources.
- Design cutovers/failovers that avoid split-brain and concurrent writes to two writers.
- Integrate Spring Data LDAP with recovered endpoints, health checks, and connection lifecycles.
- Execute an incident runbook, capture audit trails, and preserve recovery evidence.

## 2. Defining Recovery Scope

Before picking backup tools, identify every component in the system that needs recovery. A production LDAP service typically has many dependencies beyond database files.

### 2.1. Component Inventory

| Component | What Must Be Protected | Consequence If Missing |
| --- | --- | --- |
| Directory data | Entries, attributes, DNs, group memberships, operational attributes | Users, groups, or directory relationships are lost. |
| Schema | Attribute types, object classes, OIDs, syntaxes, matching rules | Entries cannot be read/written properly or the server fails to start. |
| Server configuration | Database suffixes, backends, modules, overlays, ACLs, limits, replication | Directory behaves incorrectly or rejects valid requests. |
| TLS material | Server certificates, private keys, CA chains, truststores | Clients cannot authenticate endpoints or TLS handshakes fail. |
| Service credentials | Bind accounts, secrets, password policies, credential rotation state | Applications fail to bind or run with wrong permissions. |
| DNS and networking | LDAP/LDAPS hostnames, SRV records, firewalls, load balancers | Clients connect to the wrong node or cannot find endpoints. |
| Replication metadata | Sync cookies, context CSNs, server-specific invocation/USN metadata | Replicas fail to converge or require reinitialization. |
| Application configuration | Base DNs, URLs, timeouts, pools, secret references | Spring Data LDAP cannot connect or queries the wrong scope. |
| Workflow state | Operation IDs, checkpoints, outbox/inbox, provisioning states | Directory is restored yet completed business steps are unknown. |
| Audit and monitoring | Access/audit logs, backup logs, incident timelines | Hard to pinpoint divergence time and prove recovery outcomes. |

Not every component lives in the same backup. Maintain a manifest specifying source, owner, backup schedule, restore procedure, and storage location.

### 2.2. RPO and RTO

- **RPO (Recovery Point Objective):** the maximum acceptable data loss measured in time. A 15-minute RPO means recovered data should be no older than 15 minutes prior to the incident per agreed targets.
- **RTO (Recovery Time Objective):** the maximum allowed time to restore service to the defined operational level.

Examples:

| Component | Target RPO | Target RTO | How to Achieve |
| --- | --- | --- | --- |
| LDAP authentication | 5 minutes | 30 minutes | Multi-node replication, scheduled backups, endpoint failover. |
| Directory profiles | 15 minutes | 2 hours | Consistent backups, restore rehearsals, and reconciliation. |
| Audit logs | 1 hour | 4 hours | Export logs to an independent archive store. |
| Provisioning workflows | 1 minute | 30 minutes | Database backups, transaction logs, and durable outboxes. |

These are examples only; RPO/RTO must be approved by system and business owners. Replication reduces node-switch time, yet never replaces backups because accidental deletions and corrupted data also replicate.

### 2.3. Classifying Incident Severity

| Scope | Example | Remediation Direction |
| --- | --- | --- |
| Single app cannot bind | Wrong secret, stale DNS cache, expired certificate | Troubleshoot from app to endpoint; do not immediately restore the directory. |
| One LDAP node down, replicas healthy | Disk failure, service crash | Fence failed node; fail over or provision a new node and resync. |
| One naming context corrupted | Accidental entry deletion, wrong group memberships | Selective data restore or reconcile from source of truth. |
| Entire directory lost | Storage failure, ransomware, site outage | Trigger disaster recovery plan and restore from clean backups. |
| Broken config/schema | `slapd` fails to start, bad schema OID | Restore compatible config/schema before loading data. |
| Compromised identity | Bind credentials or admin rights leaked | Isolate, investigate, restore from trusted sources, and rotate credentials. |

Never jump into a full directory restore simply because one app reports LDAP errors. Separate client, network, server, data, and replication failures first.

## 3. Designing Consistent Backups

A backup is only valuable when it can be restored and proven accurate afterward. Generating an LDIF file cleanly does not prove the backup covers the full directory or reflects a consistent business state.

### 3.1. Directory Backups vs. Application Consistency

Suppose a user-creation workflow executes multiple operations:

1. Create entry `uid=alice`.
2. Add Alice to group `cn=engineering`.
3. Update provisioning status.

If a backup runs after step 1 and before step 2, the backup is valid at the LDAP level yet reflects an incomplete workflow state. After restore, Alice exists without group membership.

This is the difference between:

- **Database-consistent backup:** the backend restores to a valid directory data state.
- **Application-consistent recovery point:** the state aligns with a coordinated business boundary or includes sufficient journals/checkpoints to resume cleanly.

To reduce risk:

- Place provisioning into a maintenance/read-only window during critical backups if appropriate.
- Or use workflow journals/outboxes and checkpoints to track which operations completed.
- Record timestamps, server/node, suffixes, and replication state in the backup manifest.
- After restore, run reconciliation to finish or fix incomplete workflows.

Never assume a filesystem snapshot automatically aligns with external systems' states.

### 3.2. Backup Schedule

Sample schedule:

| Backup Type | Illustrative Frequency | Purpose |
| --- | --- | --- |
| Full data backup | Daily | Restore the directory database. |
| Incremental/log backups if supported by backend | Aligned to RPO | Reduce data loss between full backups. |
| Config and schema backups | After every change, plus periodic backups | Restore matching, compatible configuration. |
| Audit/access log export | Continuous or short batches | Investigate and identify mutations. |
| Certificate/secret metadata backup | Upon rotation and per policy | Restore TLS/bind integration. |
| Restore rehearsal | Periodic schedule and after major changes | Prove the recovery process actually works. |

Tune frequencies to RPO, data size, churn rate, and restore speed. Never keep only the latest backup; retain enough history to roll back prior to when corruption or compromise occurred.

### 3.3. Protecting Backups

- Encrypt in transit and at rest.
- Store copies outside the LDAP server's failure domain.
- Use immutable/object-lock retention where aligned with anti-ransomware policies.
- Separate backup read/write permissions from LDAP administrative rights.
- Record checksums and a manifest per artifact.
- Monitor backup size, age, duration, and job outcomes.
- Never place plaintext private keys, bind passwords, or secrets in unprotected backup directories.
- Test restoring with appropriately scoped accounts rather than merely checking that files exist.

Backups require production-grade protection because LDIFs can hold personal details, group memberships, and authentication attributes.

## 4. OpenLDAP Backup and Restore

OpenLDAP supports different backends, such as MDB. Backup methods must match your backend and version. For OpenLDAP, protect both the **directory database** and the **configuration database `cn=config`** separately.

### 4.1. Backing Up with `slapcat`

`slapcat` exports a database to LDIF. With `back-mdb`, OpenLDAP documentation allows running `slapcat` while `slapd` is running. Still, if applications perform multi-operation workflows, an online export can catch a mid-workflow state that is business-inconsistent.

Example exporting `cn=config`:

~~~bash
slapcat -F /etc/ldap/slapd.d -n 0 -l backup-cn-config.ldif
~~~

Exporting a database by suffix:

~~~bash
slapcat -F /etc/ldap/slapd.d \
  -b "dc=example,dc=org" \
  -l backup-directory.ldif
~~~

`-n 0` selects the configuration database in `cn=config` OpenLDAP setups. `-b` selects a database by suffix. Verify database numbers and suffixes on the target host before running; never assume database 0 or 1 is always user data.

If application-consistent backups are required, quiesce write workflows or switch the database to read-only during the backup window per tested procedure. The OpenLDAP Admin Guide notes that online `slapcat` can yield application-inconsistent states during multi-step operations.

### 4.2. Backing Up the MDB Backend

OpenLDAP documents two primary approaches:

- Copying the LMDB database using `mdb_copy`, which can run live per backend documentation.
- Exporting LDIF using `slapcat`.

Never copy active database files with an ordinary filesystem copy command and treat that as a valid backup. If using storage snapshots, follow consistency guidelines for your backend, filesystem, and storage platform.

### 4.3. Manifest for OpenLDAP

Each backup should record:

- OpenLDAP and OS versions.
- Backend type and database paths.
- Suffix of each database.
- `cn=config` export file.
- Standard schemas and custom schemas/OIDs.
- Modules, overlays, and dependencies.
- ACLs, limits, replication directives, and server ID.
- TLS certificates, CA chain, and private key location (never put plaintext private keys in the manifest).
- Backup start/end timestamps.
- Read-only/quiesce status.
- Checksums, file sizes, and LDIF validation results.

Never back up only user data. Missing `cn=config` or custom schemas can prevent the server from starting or understanding stored attributes.

### 4.4. Restoring OpenLDAP in an Isolated Environment

General procedure:

1. Provision an isolated recovery host, blocking production app connections and preventing old replicas from writing to it.
2. Install an OpenLDAP version compatible with the backup and backend.
3. Restore `cn=config`, schemas, modules, and backend configuration.
4. Stop `slapd` before loading offline data.
5. Load the LDIF with `slapadd` into the database matching the suffix/backend.
6. Fix database file ownership/group and permissions for the service account.
7. Validate configuration, rebuild/check indexes if needed, and then start `slapd`.
8. Verify Root DSE, naming contexts, binds, searches, ACLs, and data.
9. Verify replication before rejoining the topology.

Example offline LDIF data import:

~~~bash
systemctl stop slapd

slapadd -F /etc/ldap/slapd.d \
  -b "dc=example,dc=org" \
  -l backup-directory.ldif

chown -R openldap:openldap /var/lib/ldap
~~~

This illustrates one specific Linux/OpenLDAP layout. Service names, users/groups, config paths, database paths, and database selectors depend on distribution and setup. Use the exact paths recorded in your manifest.

When restoring `cn=config` via `slapadd`, specify the exact config directory and database `0` per your version's documentation. Load config only into a clean/prepared restore config directory—never overwrite an active live config database. Never load data before the corresponding schemas and backends are in place.

### 4.5. Post-`slapadd` Checks

- Verify `slapd` starts with zero schema/backend errors.
- Verify ownership/group on database and config directories.
- Verify custom object classes and attributes appear in the schema.
- Run `slapindex` if restore/migration requires rebuilding indexes.
- Verify `contextCSN`/`entryCSN` and server ID if the node will participate in replication.
- Never rejoin a multi-provider topology with duplicate server IDs or invalid replication metadata.

Especially with `syncrepl`/multi-provider setups, follow documentation for `contextCSN`, `entryCSN`, `serverID`, and matching `slapadd` flags. Never strip replication metadata just to force the server to start.

## 5. Active Directory Backup and Restore

Active Directory Domain Services (AD DS) uses its own backup/restore mechanisms tied to domain controllers, System State, SYSVOL, Directory Services Restore Mode (DSRM), and replication topology. Never use OpenLDAP `slapcat`/`slapadd` procedures on Active Directory.

### 5.1. Backing Up Domain Controllers

For on-premises domain controllers, backups typically include **System State** per Microsoft guidance. For VM/cloud-hosted domain controllers, follow supported platform backup/restore procedures and virtualized domain controller safeguards.

The backup plan must record:

- Domain, forest, and site.
- Which domain controllers are backed up.
- Backup timestamps and age.
- System State/full server backup type.
- DSRM recovery credentials stored in a secret vault.
- DNS/SYSVOL dependencies.
- FSMO role holders and Global Catalog topology.
- Forest recovery and metadata cleanup procedures.

### 5.2. Nonauthoritative vs. Authoritative Restore

These two modes solve different problems:

| Mode | Behavior | Common Scenario |
| --- | --- | --- |
| Nonauthoritative restore | Restored domain controller pulls subsequent updates from healthy domain controllers via replication. | Rebuilding one DC in a domain with surviving healthy DCs. |
| Authoritative restore | Selected data/objects are marked authoritative and replicate outward to other DCs. | Recovering accidentally deleted objects or restoring data domain/forest-wide. |

When one DC is lost in a domain with healthy surviving DCs, Microsoft generally recommends promoting a new DC and letting replication sync rather than restoring an old backup without special cause. When restoring, choose the right mode and follow the forest recovery guide.

### 5.3. DSRM and System State

Restoring AD DS on a domain controller normally requires booting into Directory Services Restore Mode (DSRM). DSRM uses a dedicated DC recovery admin credential.

Never treat copying NTDS database files or taking an arbitrary VM snapshot as a supported restore method. Follow Microsoft's guidance for your exact Windows Server version and backup type.

### 5.4. Tombstone Lifetime

AD backups must be newer than the forest/domain tombstone lifetime. An overly old backup can cause deleted objects whose tombstones expired to reappear on the restored node, causing replication inconsistencies.

Never hardcode a default day count in runbooks. Read the domain's actual `tombstoneLifetime` and configure backup retention and alerts accordingly.

### 5.5. Forest Recovery

If no healthy domain controllers remain or the entire forest must be rebuilt, execute a formal forest recovery procedure. It may include:

- Choosing a trusted backup and the first domain controller to restore.
- Isolating unrecovered DCs to prevent unwanted replication.
- Restoring AD DS and SYSVOL in the proper order.
- Verifying DNS, Global Catalog, FSMO roles, and replication.
- Performing metadata cleanup for retired DCs.
- Rotating critical secrets per the forest recovery plan, including KRBTGT per Microsoft guidance when warranted.
- Rebuilding remaining DCs in the approved sequence.

Never improvise forest recovery during an incident. Runbooks must link directly to Microsoft instructions matching your Windows Server version and topology.

## 6. Recovery Is Not the Same as Failover

Two commonly confused actions:

- **Failover:** shifting traffic to a healthy node/replica that already holds sufficiently recent data and authority.
- **Restore:** reloading data from backups or rebuilding a node from saved state.

If a healthy, up-to-date replica with write authority exists, failover meets RTO faster. If data was deleted accidentally and the deletion replicated, failing over to another replica simply moves the app to the same broken state. That requires data restore or authoritative recovery.

### 6.1. Decision Table

| Scenario | Preferred Action |
| --- | --- |
| One node dies; replicas are healthy and converged | Fence dead node; fail over to healthy replica. |
| One node dies; replicas lag behind | Assess data loss; restore or resync from provider. |
| Accidental deletion replicated topology-wide | Recover object from backup/Recycle Bin or authoritative restore per server. |
| Corrupted schema/config across all nodes | Restore compatible schema/config first, then verify data. |
| Ransomware/compromise spread to replicas | Isolate topology, identify clean backups, and execute recovery plan. |
| One DC lost while healthy DCs remain in domain | Consider building a new DC and replicating instead of restoring an old backup. |

## 7. Verifying Backups Before an Incident Happens

A passing backup job only proves the tool finished as it defines completion. It does not prove the backup is complete, uncorrupted, schema-compatible, bootable, ACL/TLS-functional, or workflow-consistent.

### 7.1. Integrity Checks

For every backup:

1. Compute artifact checksums.
2. Record size, timestamp, and server identity.
3. Verify LDIF files parse cleanly.
4. Confirm backups include expected suffixes and `cn=config`/System State.
5. Confirm copies replicated to independent storage.
6. Compare the backup manifest against expected schema/config inventories.
7. Emit job outcomes to monitoring.

Checksums only prove a file did not change after checksum generation; they do not prove valid contents. Restore rehearsals remain mandatory.

### 7.2. Restore Rehearsal

Periodically pick a backup and restore it into an isolated environment:

- Block production applications from writing to the test environment.
- Use isolated hostnames/DNS.
- Use test credentials or least-privilege verification accounts.
- Verify configuration, schema, data, and TLS.
- Run representative queries.
- Run integration smoke tests from an application instance.
- Measure real restore duration against RTO.

Restore rehearsals must use the same server/backend version or explicitly note differences. Before upgrading OpenLDAP/Windows Server in production, rehearse restoring onto the exact target version first.

## 8. Post-Restore Directory Verification

Do not cut over merely because the service process is running. Run a multi-layer verification suite.

### 8.1. Server and Root DSE Checks

Verify:

- TCP/LDAPS ports are reachable from application subnets.
- TLS handshakes and certificate chains validate.
- Root DSE returns `namingContexts`, `supportedLDAPVersion`, `supportedControl`, and needed capabilities.
- Expected naming contexts are present.
- Server identity/endpoint matches the recovered node.
- No critical schema/backend warnings appear in logs.

You can query Root DSE with `ldapsearch` to check naming contexts and capabilities:

~~~bash
ldapsearch -x -H ldaps://ldap-vip.example.org:636 \
  -b "" -s base namingContexts supportedLDAPVersion supportedControl
~~~

This is a Root DSE read query; use your environment's endpoint and CA trust. Never put bind passwords on the command line or into shell history.

### 8.2. Bind and ACL Checks

Bind using each real service account tier:

- Read-only accounts can read required attributes.
- Provisioning accounts can create/update inside authorized OUs.
- Accounts cannot write outside permitted scopes.
- Password policies and bind mechanisms behave accurately.
- TLS certificates are trusted by clients.

Never test solely with `cn=admin` or root DNs. Administrative privileges mask ACL errors that production apps will hit.

### 8.3. Representative Data Checks

Sample representative entries:

- Active users.
- Disabled users.
- Groups with small and large member lists.
- Entries using custom object classes.
- Entries with binary attributes if used by the app.
- Entries whose DNs/attributes require escaping.
- Entries under OUs/base DNs queried by repositories.

Comparing entry counts alone is only a sanity check. Two directories with identical counts can still differ in attributes or memberships.

### 8.4. Spring Data LDAP Application Checks

Verify the application layer:

- `LdapContextSource` connects to the right URL/base DN.
- Bind DN/secret injected properly.
- `LdapTemplate` looks up test entries.
- Repository queries return expected counts and attributes under filters and bases.
- ODM mappings (`@Entry`, `@Id`, `@Attribute`) trigger no converter/schema errors.
- Connection pools hold no stale contexts or expired credentials.
- Timeouts and retry policies do not turn outages into unbounded retry loads.

Run smoke tests with production-like config and permissions against test/read-only data whenever possible.

## 9. Verifying Replication After Recovery

A restored node may run smoothly yet still be out of sync with the topology.

### 9.1. OpenLDAP `syncrepl`

OpenLDAP `syncrepl` implements LDAP Content Synchronization replication. Consumers track sync state and exchange synchronization cookies with providers. When loading a consumer from an LDIF backup, `syncrepl` can pull newer updates from the provider.

Verify:

- Provider URL and search base are accurate.
- Replication account bind identity remains valid.
- Consumer connects and reads required data.
- `contextCSN` and sync status advance properly.
- No schema or ACL errors prevent specific entries from replicating.
- Server IDs/replication IDs are valid for the topology, especially multi-provider.

Never delete cookies/`contextCSN` or reuse server IDs casually; doing so can force full refreshes or create conflicts.

### 9.2. Active Directory Replication

After restoring/rebuilding a DC, inspect:

- Replication partners and naming contexts.
- DNS/SRV records and site topology.
- `SYSVOL`/`NETLOGON` shares.
- Global Catalog if the DC hosts that role.
- FSMO roles if changed.
- Replication errors and last successful replication timestamp.
- Metadata cleanup for retired DCs.

Use Microsoft tools/commands matching your Windows Server version and forest recovery plan. Do not check only one passing command; verify actual naming contexts and partners.

### 9.3. Never Serve Traffic Before Gates Pass

Only add a node to the load balancer once:

- Required data is present.
- Replication state meets acceptable thresholds.
- TLS, binds, and ACLs validate.
- Zero risk of split-brain or unintended dual writers exists.
- Health checks pass from application subnets.

If a node is only allowed to serve reads during catch-up, configure it read-only or hold write routing until approved.

## 10. Reconciling Data with Authoritative Sources

After a restore, LDAP data may lag behind the HR database, identity provider, or workflow database. Reconciliation compares expected vs. actual state and classifies drifts before repairing anything.

### 10.1. Identify Sources of Truth

Examples:

| Attribute | Authoritative Source | Role of LDAP |
| --- | --- | --- |
| `employeeId` | HR | Stores linking key. |
| `department` | HR | Copy supporting search/access policies. |
| `mail` | HR or mail service per policy | Copy for directory lookups. |
| `member`/`uniqueMember` | Identity governance or group owners | Synchronized membership relations. |
| Password/hash | Designated authentication system | Stored only if architecture and policy require. |
| `appProvisioningState` | Workflow service | Integration state; never overrides HR state. |

Never rely on LDAP `modifyTimestamp` to decide which source is right if timestamps do not reflect data ownership. An admin may edit LDAP after HR already published an authoritative update.

### 10.2. Use Stable Identity Keys

DNs can change when entries are renamed/moved. Reconcile using immutable identity keys such as `employeeId` or an external identity ID, then resolve the current DN for operations.

If using `entryUUID` or `objectGUID`, verify the attribute exists on your target server. Never assume all LDAP vendors share identical attributes or semantics.

### 10.3. Classifying Drifts

| Drift Type | Example | Initial Action |
| --- | --- | --- |
| Missing entry | HR shows active employee missing in LDAP | Check OU/search scope and restore point, then recreate if valid. |
| Orphan entry | LDAP has an employee ID no longer in HR | Check termination status, retention, and ownership before disabling. |
| Attribute drift | `department`/`mail` differs from source of truth | Generate repair plan from source of truth. |
| Membership drift | Group misses or retains extra members | Inspect managed groups and entitlement sources. |
| Duplicate identity | Two DNs share one employee ID | Halt auto-repair; resolve conflict manually. |
| Stale replica | Writer has entry while replica does not | Wait for convergence or read authoritative endpoint. |
| Permission gap | Search misses entries due to ACLs | Fix permissions/read paths; do not assume entries are lost. |
| Schema mismatch | Entry holds attributes unrecognized by restored schema | Restore compatible schema/config before repairing data. |

### 10.4. Safe Reconciliation Workflow

1. Run **audit-only** mode to produce a mismatch report.
2. Cross-check sources of truth, endpoints, search bases, ACLs, and replication state.
3. Classify every mismatch and its blast radius.
4. Generate a bounded-batch repair plan with operation IDs.
5. Require approval for deletions, mass disables, or permission changes.
6. Execute idempotent repairs for unambiguous cases.
7. Read back entries and confirm outcomes.
8. Record audit logs, success/failure counts, and items escalated to manual review.

Never auto-delete an entry solely because one search missed it. The search base could be wrong, referrals unfollowed, ACLs insufficient, or a replica lagging.

## 11. Employee-ID Reconciliation Example

A service can pull active employees from HR, look up LDAP entries by `employeeId`, and compare HR-owned attributes.

Pseudocode:

~~~java
for (EmployeeRecord expected : hrClient.findActiveEmployees(batchCursor)) {
    List<Person> matches = personRepository.findByEmployeeId(
            expected.employeeId());

    if (matches.isEmpty()) {
        report.missing(expected.employeeId());
        continue;
    }

    if (matches.size() > 1) {
        report.duplicate(expected.employeeId(), matches.size());
        continue;
    }

    Person actual = matches.get(0);
    if (!normalize(actual.getDepartment())
            .equals(normalize(expected.department()))) {
        report.attributeDrift(
                expected.employeeId(),
                "department",
                actual.getDepartment(),
                expected.department());
    }
}
~~~

This is illustrative pseudocode; `PersonRepository`, `EmployeeRecord`, the HR client, and report models belong to your application. Normalize values per matching/business rules before comparing. Never compare DNs or multi-valued attributes by server return order.

### 11.1. Conditional Repair

After audit-only checks, if HR genuinely owns `department`, repair can update that attribute. If an LDAP admin edited `department` under an approved process, resolve ownership first.

For group memberships:

- Only auto-repair groups owned by the provisioning service.
- Never wipe manual memberships or grants from other systems.
- Add/remove individual values deliberately instead of replacing the entire set unless you own the whole collection.
- Persist operation IDs for retries and audits.

## 12. Incident Runbook

Runbooks keep responders executing in an auditable order. Incidents should designate an Incident Commander (IC), technical coordinator, and business/data owner.

### 12.1. Phase 1 — Detection and Triage

Record:

- Start time and detection time.
- Affected applications/services.
- Active LDAP endpoints and nodes/sites.
- Whether errors occur in bind, search, modify, or TLS.
- Affected users/OUs/naming contexts.
- Recent schema, ACL, certificate, or network changes.
- Any signs of compromise or unexpected deletions/modifications.

Triage before choosing failover or restore. If only one app cannot connect, check DNS, secrets, truststore, and networking from that exact runtime before declaring the LDAP server down.

### 12.2. Phase 2 — Containment and Evidence Preservation

- Appoint an IC and decision-makers for restore/cutover.
- Preserve logs, audit records, backup manifests, and change timestamps.
- If compromise is suspected, isolate affected nodes/credentials per your security incident plan.
- Block compromised/failing nodes from accepting further writes if corruption is possible.
- Avoid deleting logs or changing multiple configs simultaneously before collecting evidence.
- Never promote a potentially compromised replica to writer just because it is online.

### 12.3. Phase 3 — Selecting the Recovery Path

Decide among:

- Failover to a healthy replica.
- Build a new node and sync from a provider.
- Full database/config restore.
- Selective object or naming-context restore as supported by the server.
- AD forest recovery.
- Reconciliation from HR/identity governance.

Document why the recovery point was chosen, potential data loss, and approver. If accidental deletions may have replicated, never fail over to another replica without checking data state first.

### 12.4. Phase 4 — Isolated Recovery

- Use a checksum-verified backup.
- Restore matching server version, backend, and schema.
- Keep the node isolated from production traffic.
- Verify data, ACLs, TLS, binds, and representative queries.
- Inspect replication metadata and catch-up capability.
- Record actual elapsed duration per step.

### 12.5. Phase 5 — Controlled Cutover

Before cutover:

1. Confirm a single authoritative writer or controlled multi-writer topology.
2. Fence old nodes if dual-writer risk exists.
3. Update DNS/load balancers/endpoint configs per change plan.
4. Close or refresh stale connection pools/contexts in applications per deployment design.
5. Run readiness checks from production subnets using real service accounts.
6. Gradually enable write traffic by app group or canary.

Never leave an old node accepting writes after the recovered node becomes writer unless topology/replication is safely configured for it.

### 12.6. Phase 6 — Reconciliation and Heightened Monitoring

- Run audit-only reconciliation.
- Compare counts, key sets, and critical attributes.
- Inspect pending provisioning workflows.
- Verify group memberships and access rights.
- Monitor bind/search/modify error rates, latency, and replication lag.
- Execute approved repair batches.
- Close the incident only once recovery criteria are satisfied.

## 13. Integrating Spring Data LDAP in Recovery Environments

Applications must configure endpoints, base DNs, bind credentials, and TLS per environment. Secrets must be injected from a secret manager or secure configuration mechanism.

### 13.1. Endpoint Configuration

Spring Boot configuration example:

~~~yaml
spring:
  ldap:
    urls: ldaps://ldap-vip.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Placeholders must be injected from a secret manager or deployment environment. Never commit bind passwords in config files.

The example uses a virtual IP/load balancer for a stable endpoint. When configuring multiple LDAP URLs directly, verify actual failover behavior across your JNDI provider, Spring LDAP version, and connection pool; never assume listing multiple URLs automatically provides health-aware failover or read/write consistency.

On Spring Boot versions supporting SSL bundles, configure trust material with `spring.ldap.ssl.bundle` pointing to a declared bundle. On older versions, manage truststores via JVM properties or custom `ContextSource` SSL setup. Auto-configuration SSL bundles do not automatically apply to custom `ContextSource` beans. This setting is for LDAPS; StartTLS requires configuring an appropriate `DirContextAuthenticationStrategy`.

### 13.2. Connection Pools and Stale Contexts

After failover or credential rotation:

- Open contexts may still point to an old endpoint.
- Connection pools may retain dead connections or contexts bound with old credentials.
- DNS caches may hold stale addresses.
- TLS truststores/certificates may not yet have reloaded in the JVM.

Runbooks must specify how to refresh/restart app instances or recreate `ContextSource`/pools. Avoid draining pools or restarting the entire fleet simultaneously when rolling restarts by group are possible.

### 13.3. Readiness and Liveness

Distinguish:

- **Liveness:** application process is alive; avoid restarting continuously just because LDAP is temporarily unavailable.
- **Readiness:** whether the app can accept LDAP-dependent traffic; may reflect required dependencies per policy.

Health checks should:

- Use an appropriate service account.
- Perform a bind and a tiny lookup/search under the required base DN.
- Enforce short timeouts with zero write side effects.
- Never expose bind DNs, passwords, full exceptions, or sensitive topology on public endpoints.
- Report degraded status if LDAP-dependent features are limited while directory-independent parts keep serving.

## 14. Readiness Checking in Spring

A health indicator can look up a stable entry or dedicated health base. Conceptual example:

The example requires Spring Boot Actuator on the classpath. Expose health endpoints strictly per your deployment security policy.

~~~java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Component;

@Component
public class DirectoryHealthIndicator implements HealthIndicator {
    private final LdapTemplate ldapTemplate;

    public DirectoryHealthIndicator(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    @Override
    public Health health() {
        try {
            ldapTemplate.lookup("ou=people", ctx -> Boolean.TRUE);
            return Health.up().build();
        } catch (Exception ex) {
            return Health.down()
                    .withDetail("dependency", "ldap")
                    .withDetail("reason", "directory lookup failed")
                    .build();
        }
    }
}
~~~

This example assumes `LdapContextSource` has base DN `dc=example,dc=org` and `ou=people` exists and is readable by the service account. In production apps, use a dedicated health entry and proper timeouts; never include exception messages or credentials in the response.

This indicator verifies only a single lookup at check time. It does not prove every repository query, every replica, or write permissions work. Deeper checks belong in dedicated deployment verification/synthetic tests.

## 15. Post-Cutover Verification

After shifting traffic, execute checks ordered from lowest risk to highest impact:

| Step | Check | Passing Criteria |
| --- | --- | --- |
| 1 | DNS/TLS/connectivity | Clients reach the right endpoint and certificates validate. |
| 2 | Read-only bind | Service account reads the required base DN. |
| 3 | Sample lookup | Stable entry is found. |
| 4 | Repository searches | Real queries return expected counts and attributes. |
| 5 | ACL boundaries | No reads or writes exceed expected permissions. |
| 6 | Replication | Nodes reach topology convergence targets. |
| 7 | Synthetic write on dedicated fixture | Add/modify/delete on test entry succeeds if permitted. |
| 8 | Reconciliation audit | Zero unexplained critical mismatches. |
| 9 | Canary application traffic | Error rates and latencies stay within thresholds. |
| 10 | Full traffic open | Approved by IC and business owner. |

Never run synthetic writes against real user entries. Use a protected test OU/entry and clean up carefully.

## 16. Incident Scenarios and Remediation

| Scenario | Symptom | Remediation |
| --- | --- | --- |
| LDAP service down | Connection refused/timeout across clients | Check node/network; fail over if healthy replica exists. |
| TLS certificate expired | Handshake/certificate validation failures | Check chain, rotate cert, reload truststore/context. |
| Bind account expired/disabled | Invalid credentials or locked account | Check secret/identity policy; rotate per procedure. |
| Search returns incomplete data | Missing entries or attributes | Check ACLs, base DN, scope, referrals, and replicas. |
| Schema mismatch after deploy | `objectClassViolation`/`undefinedAttributeType` | Restore compatible schema/config or roll back schema migration. |
| Accidental entry deletion | Entry missing across replicas | Choose object recovery/authoritative restore; reconcile. |
| OpenLDAP restore permission error | `slapd` cannot read database | Fix owner/group/mode for service account; check paths. |
| AD restore replication failure | DC fails to converge or SYSVOL broken | Follow forest recovery guide, DSRM, and replication validation. |
| Replica lag | Writer sees update, reader does not | Wait for convergence; read authoritative node; avoid premature repairs. |
| Credential compromise | Anomalous binds or privilege abuse | Isolate, preserve evidence, rotate secrets/certs, clean restore if needed. |
| Incomplete workflow | Entry exists in LDAP while external group/account missing | Inspect workflow journal; run retry/compensation/reconciliation. |

## 17. Data and Workflows After Recovery

Restoring the directory does not automatically restore HR databases, identity providers, or message brokers. Afterward, reconnect systems using workflow state and authoritative sources.

### 17.1. Classifying Workflows by Checkpoint

| Pre-Incident State | Post-Restore Action |
| --- | --- |
| LDAP operation not yet sent | Resume from LDAP step after checking source of truth. |
| LDAP written, workflow state not updated | Look up by business key/operation ID before retrying. |
| LDAP written, identity provider incomplete | Resume provisioning or compensate per policy. |
| Outbox event unpublished | Publisher resends; consumers must deduplicate. |
| Event published, consumer unprocessed | Broker redelivery or replay by event ID. |
| Compensation incomplete | Verify actual side effects before resuming compensation. |

Never blindly replay all messages or workflows. Every step must be idempotent or verify current state first.

### 17.2. Distinguishing Backed-Up Data from Regenerated Data

Some data can be regenerated from authoritative sources:

- `department`, `title`, `mail` from HR or mail systems.
- Group memberships computed by identity governance.
- Caches and projections can be rebuilt.

Some data must be restored accurately:

- Identity keys and operational attributes.
- Custom schemas/configs.
- Security ACLs and password policies.
- Audit history per retention requirements.

Never regenerate passwords/hashes or credentials by copying arbitrarily across systems. Follow authentication and rotation policies.

## 18. Security During Recovery

Recovery environments typically wield higher privileges than normal runtime. Enforce controls:

- Use dedicated restore accounts granted only for the recovery window.
- Separate backup operator, LDAP administrator, and application service accounts.
- Protect DSRM credentials, root DN secrets, replication credentials, and private keys.
- Keep LDAP admin endpoints closed to application networks during restore.
- Encrypt backups and restrict download access.
- Revoke temporary privileges once recovery ends.
- Rotate credentials if compromise is suspected or secrets were exposed during the incident.
- Log who approved the restore, who executed it, and timestamps for every step.

If compromise is suspected, never bring unverified backups or affected replicas back into production merely to meet RTO.

## 19. Monitoring and Operational Evidence

Track these metrics:

| Metric | Purpose |
| --- | --- |
| Backup age | Detect backups older than RPO. |
| Backup duration/size | Detect abnormal backups or missing data. |
| Restore rehearsal duration | Measure against RTO. |
| Checksum/restore validation outcomes | Verify integrity and recoverability. |
| LDAP bind/search/modify error rates | Spot service errors after cutover. |
| TLS certificate expiry | Alert before certificates expire. |
| Replication lag/state | Track convergence across nodes. |
| Entry count/key reconciliation | Detect missing or duplicate data. |
| Workflow pending age | Spot stalled provisioning workflows. |
| Outbox backlog | Spot unpublished events. |

Preserve recovery evidence:

- Backup ID, checksums, and manifest.
- Selected recovery point and rationale.
- Restored server/version/backend details.
- Start/end timestamps of each step.
- Root DSE, TLS, bind, ACL, and sample query results.
- Pre-/post-cutover replication status.
- Mismatch reports and repair operation IDs.
- Approver and executor identities.
- Which criteria passed or remained open at incident closure.

## 20. Common Recovery Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating replication as backup | Accidental deletions or corruption replicate | Maintain independent backups and restore rehearsals. |
| Backing up only user data | Missing schema/config prevents reading entries | Back up `cn=config`, schemas, modules, ACLs, and TLS material. |
| Directly copying live database files | Backup may be inconsistent/corrupted | Use backend-supported tools or documented exports. |
| Running online `slapcat` during multi-step writes | Valid LDAP snapshot yet business-inconsistent | Quiesce writes/read-only or reconcile via workflow journal. |
| Restoring AD like an ordinary LDAP server | Corrupts replication/USN/SYSVOL/forest state | Use System State, DSRM, and Microsoft forest recovery guidance. |
| Restoring an overly old DC backup | Tombstone/replication inconsistencies | Check configured `tombstoneLifetime` and backup age. |
| Placing a restored node behind LB immediately | Clients read unconverged data | Verify data, ACLs, TLS, and replication before cutover. |
| Letting old and restored nodes both accept writes | Split-brain or data conflicts | Fence old nodes and confirm writer/topology. |
| Checking only whether the process is running | App can still fail binds/searches | Run smoke tests with service accounts and real queries. |
| Auto-deleting entries absent from HR | Accidental deletions from ACL, scope, or replica lag | Use audit-only mode, ownership checks, and manual review. |
| Replaying all workflows post-restore | Duplicate accounts/memberships or wrong deletes | Use checkpoints, operation IDs, and idempotency. |

## 21. Practice Exercises

**Exercise 1.** An OpenLDAP backup contains only user data LDIF without `cn=config` and custom schemas. What is the risk?

**Answer:** The server may lack required backends, suffixes, modules, ACLs, or schemas to read/write entries. Always back up and restore compatible config/schemas alongside data.

**Exercise 2.** Can `slapcat` run while `slapd` is active?

**Answer:** With `back-mdb`, OpenLDAP permits online `slapcat`. However, if provisioning workflows issue multiple LDAP operations, the snapshot may land mid-workflow and be business-inconsistent. Quiesce writes or reconcile afterward.

**Exercise 3.** A domain controller is lost while healthy DCs remain in the domain. Must you restore System State?

**Answer:** No. You can promote a new domain controller and let replication sync per Microsoft guidance; restore only when the recovery scenario requires it.

**Exercise 4.** When is an authoritative restore used in Active Directory?

**Answer:** When restored objects/data must be marked authoritative—such as recovering accidentally deleted objects so the restoration replicates outward. Nonauthoritative restore is typical when rebuilding a DC in a healthy domain.

**Exercise 5.** What can an AD backup older than the tombstone lifetime cause?

**Answer:** Deleted objects whose tombstones expired can reappear on the restored DC and cause replication inconsistencies. Always check the domain's actual `tombstoneLifetime`.

**Exercise 6.** Why should you avoid failing over to another replica when an accidental deletion is detected?

**Answer:** The deletion may have already replicated to all replicas. Inspect data state across the topology and choose appropriate object recovery or authoritative restore.

**Exercise 7.** After a restore, an admin service account binds cleanly while the application fails to read `mail`. What should you check?

**Answer:** ACLs, attribute read permissions, search base/scope, referrals, endpoint/replica, and application mappings using the exact production bind account.

**Exercise 8.** Reconciliation detects missing LDAP entries while a read replica lags. Should missing entries be recreated immediately?

**Answer:** No. Check the writer, ACLs, search scope, and replication lag first; repair only after confirming entries are genuinely missing.

## 22. Deployment and Recovery Checklists

### Before Going Live in Production

- [ ] RPO/RTO approved by the business.
- [ ] Backups include data, schemas, config, TLS, replication, and required workflow state.
- [ ] Backups encrypted, checksummed, and stored outside the failure domain.
- [ ] Manifest and retention policy defined.
- [ ] Vendor/version-specific OpenLDAP or AD runbooks in place.
- [ ] Restore rehearsals executed with measured timings.
- [ ] Authoritative data sources and reconciliation rules defined.
- [ ] Incident owners and escalation paths documented.

### During Recovery

- [ ] Classify as failover, rebuild, object restore, or disaster recovery.
- [ ] Isolate failed nodes and preserve evidence.
- [ ] Verify backup/recovery point.
- [ ] Restore in an isolated environment.
- [ ] Verify schema, config, TLS, binds, ACLs, and data.
- [ ] Check replication and confirm the authoritative writer.
- [ ] Fence old nodes before cutover where needed.
- [ ] Run canary and readiness checks.
- [ ] Run audit-only reconciliation before any auto-repair.
- [ ] Verify pending workflows, outboxes, and consumer states.
- [ ] Record recovery evidence and communicate completion.

### After Closing the Incident

- [ ] Revoke temporary restore privileges.
- [ ] Rotate credentials/certificates if needed.
- [ ] Verify fresh backups post-recovery.
- [ ] Update manifests and runbooks with actual changes.
- [ ] Document post-incident review, root cause, and action items.
- [ ] Schedule the next restore rehearsal.

## 23. Key Takeaways

- RPO defines acceptable data loss; RTO defines acceptable service recovery time.
- Replication supports availability yet never replaces independent backups.
- Backups must protect directory data, schemas, `cn=config`, ACLs, TLS, replication, and workflow state.
- For OpenLDAP, separate `cn=config` and suffix data exports; online `slapcat` can be inconsistent across multi-operation workflows.
- For Active Directory, use System State/DSRM and pick authoritative vs. nonauthoritative restore per recovery scenario.
- Check actual `tombstoneLifetime` when evaluating AD backup age.
- Never route traffic to a restored node before verifying TLS, binds, ACLs, data, and replication.
- Reconciliation must rely on sources of truth, stable identity keys, ownership rules, and audit trails.
- Spring Data LDAP must refresh endpoints/contexts/pools after failover per tested behavior.
- Close incidents only once recovery criteria, reconciliation, and operational evidence are complete.

## References

- [OpenLDAP Software 2.5 Administrator's Guide — Maintenance and Directory Backups](https://www.openldap.org/doc/admin25/OpenLDAP-Admin-Guide.pdf): `slapcat`, `mdb_copy`, LDIF backups, consistency, and maintenance.
- [OpenLDAP Administrator's Guide — Replication](https://www.openldap.org/doc/admin25/OpenLDAP-Admin-Guide.pdf): replication, `syncrepl`, provider/consumer, synchronization cookies, and initializing replicas from backup.
- [OpenLDAP Administrator's Guide — Recovering from a broken configuration](https://www.openldap.org/doc/admin25/OpenLDAP-Admin-Guide.pdf): exporting/restoring `cn=config`, `slapadd`, and `slaptest`.
- [Microsoft Learn — Back up and restore Active Directory domain controllers](https://learn.microsoft.com/en-us/azure/backup/active-directory-backup-restore): System State, authoritative/nonauthoritative restore, DSRM, and tombstone lifetime.
- [Microsoft Learn — Active Directory Forest Recovery procedures](https://learn.microsoft.com/en-us/windows-server/identity/ad-ds/manage/forest-recovery-guide/ad-forest-recovery-procedures): forest recovery, SYSVOL, FSMO, DNS, metadata cleanup, and replication verification.
- [Microsoft Learn — Restoring an Active Directory server](https://learn.microsoft.com/en-us/windows/win32/ad/restoring-an-active-directory-server): restoring AD DS in DSRM.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): `LdapContextSource`, `LdapTemplate`, repositories, and connection configuration.
- [Spring Boot — LDAP](https://docs.spring.io/spring-boot/reference/data/nosql.html): configuring LDAP in Spring Boot applications.
