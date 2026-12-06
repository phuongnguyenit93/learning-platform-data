# Separating Backup Location and Access Permissions

A PostgreSQL system can run reliably for years and still lose its data in a surprisingly simple failure: the entire database and its backups sit on the same volume, or an account compromised in production also has permission to delete the entire backup history. In both situations, nightly automated backups **do not create independent recoverability**. When the host fails, the volume corrupts, credentials leak, or ransomware encrypts/deletes data, backups can vanish together with the primary data source.

**Location separation** means placing copies outside the blast radius of incidents that could simultaneously impact the primary data source. **Access separation** means principals with operational or write permissions in the live system **do not automatically hold permissions to modify, overwrite, shorten retention on, or delete** the copies needed for recovery. These two layers complement each other without substituting for one another: cross-region backups sharing the same admin rights can be wiped together; tightly locked backups sitting on the same disk still fail under hardware loss.

This lesson belongs to the **Backup and Recovery** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers data models, schemas, queries, indexes, transactions, isolation, concurrency control, Java persistence boundaries, connection error handling, schema evolution, security, backups, and performance. The focus here is designing **backup storage architecture, authorization, and verifiable recoverability** rather than merely memorizing a backup command.

Examples reference PostgreSQL and object storage environments. Tool names, privileges, immutability guarantees, and cross-region/cross-account capabilities vary across products; verify actual contracts, legal requirements, and drill outcomes before deploying to production.

## 1. Backups, replicas, and recoverability are three distinct concepts

| Mechanism | Primary role | Critical limitations |
|---|---|---|
| **Replica** | Replicates changes for reads, high availability, and failover | Can replicate `DELETE` commands, bad writes, or encrypted ransomware data; copies can lag |
| **Versioned historical backups** | Preserves data at earlier points to recover from logic errors, data loss, or major incidents | Useful only if still accessible, complete, untampered, and restorable |
| **PITR (point-in-time recovery)** | Restores to an appropriate timestamp/LSN from a base backup and required WAL chain | Needs unbroken WAL chain, compatible timeline/software, and verified backups |
| **Disaster recovery plan** | Workflow to rebuild service including infra, permissions, encryption keys, routing, data, and business checks | Having backups does not automatically achieve RTO/RPO or bring the system back |

A replica can serve as a **backup source** to offload the primary depending on DBMS capabilities, yet taking backups from a replica **does not turn the replica into an independent backup repository**. Backups must maintain separate history, retention policies, and access controls. If the source holds business mistakes, replicas typically receive those mistakes; you need recovery points **before** errors spread.

## 2. Start from a threat model and failure domains

A **failure domain** is the boundary within which a single incident can knock out multiple components at once. Verify whether backups truly escape every critical scope:

| Incident or threat actor | If backups are not isolated | Appropriate separation measure |
|---|---|---|
| DB disk/volume failure | Same-volume backups die with it | Separate volume/storage; prefer independent appliance or service |
| Host compromise or ransomware | Malware wipes or encrypts both DB and backup directory | Off-host repository, scoped credentials, immutable/offline copies |
| Availability zone / datacenter loss | Replicas and backups in the same facility become unreachable | Copy in another failure domain meeting RPO/RTO |
| Entire region or regional network loss | Same-region backups cannot serve recovery elsewhere | Offsite cross-region copy plus DR network/key/compute startup plan |
| Cloud account / tenant compromise | Attacker with admin rights deletes both production and backups in same account | Separate backup account/tenant, separated governance, immutable retention |
| Encryption key / KMS loss or disablement | Backup bytes intact yet undecryptable | Legal key escrow/DR key workflow, independent key permissions and lifecycle |
| Operator accidental deletion | One over-privileged command purges multiple backup generations | Split upload/restore/delete roles, approvals, and non-reducible retention |
| Application or migration logic bug | Bad data written to DB and replicated | Retain multiple recovery points, reconcile, and select clean restore point |

You cannot claim "separated" merely because paths differ like `/var/lib/postgresql` and `/var/backups`. If they share the same filesystem, host, administrator, or deletable credential, the **actual blast radius still overlaps**.

### 2.1. Physical, logical, and administrative separation

Evaluate three separation dimensions independently:

1. **Physical/infrastructure:** backups must not reside on the same device, node, AZ, or region treated as a single failure domain under RPO/RTO goals.
2. **Logical and network:** storage endpoints, connectivity, recovery environments, and DNS/routing must work when the primary source is gone; restrict access paths into the repository.
3. **Administrative and identity:** identities authorized to alter DBs, deploy code, or delete production resources **must not inherently hold** permissions to strip retention, delete repositories, or destroy keys used to decrypt backups.

Separating across regions **within the same cloud account under omnipotent admin privileges** withstands regional power/data outages yet remains vulnerable to account takeover. Conversely, backups in an independent account within the same datacenter share physical infrastructure risk. Good architectures layer defenses according to real threats and acceptable cost.

## 3. The 3-2-1-1-0 rule as a self-check

The **3-2-1** rule is commonly summarized as: keep **3 copies of data** (including live data), on **2 different media/storage systems**, with **at least 1 offsite**. A variant, **3-2-1-1-0**, adds **1 offline or immutable copy** and **0 unverified backup/restore errors**.

This is a **design heuristic**, not automatic proof of safety or a rigid compliance checkbox for every workload:

- Two buckets in the same account using the same key may still form **one administrative failure domain**.
- Two copies on the same storage appliance are not necessarily **two independent storage platforms** despite different folder names.
- A backup under Object Lock whose decryption key was destroyed can still be **unrecoverable**.
- A months-old offline copy may miss RPO despite resisting network attacks well.
- The **0 errors** figure must rest on integrity checks **and actual restore drills**; checksums alone do not prove the application boots.

For rarely changing datasets, periodic offline copies may fit well. For high-transaction systems with minute-level RPO, combine **base backups, appropriate WAL archiving/replication, and immutable recovery points**, since copying the entire DB weekly cannot meet that RPO.

## 4. Reference architecture separating source, repository, and restore zone

```mermaid
flowchart TD
    A[PostgreSQL primary / production] -->|Restricted backup connection| B[Backup agent on separate host]
    B -->|TLS + upload credentials| C[Independent backup repository / account]
    C -->|Cross-region copy per policy| D[Offsite immutable repository]
    C -->|Read-only role + controlled network| E[Isolated restore environment]
    D -->|DR read + recovery keys| E
    F[Production admins] -.->|No permission to delete backups| C
    G[Security / backup custodians] -->|Approve retention and break-glass| D
    E --> H[Verify PostgreSQL + Java application]
```

This diagram illustrates **permission and location boundaries**. Arrows require concrete configuration of identities, private networking, encryption, backup versioning, and replication policies. If repositories A and B rely on the same KMS system or the same admin capable of destroying both, document that **shared dependency** in the DR design.

A practical deployment layout can include:

- **Production zone:** PostgreSQL and Java apps; apps hold only needed SQL grants and **zero credentials to manage backup vaults**.
- **Backup execution zone:** dedicated agent or job connecting to the DB via a least-privilege backup identity, creating/streaming backups, and uploading to the repository.
- **Primary backup repository:** off-host storage in a separate failure domain per policy; backup writers cannot arbitrarily read/delete history.
- **Offsite/immutable repository:** secondary copy in a separate account/region with immutable or offline retention rules.
- **Restore sandbox:** environment spun up for drills or incidents; only the restore role can read backups and access decryption keys under separate controls.

**Never assume enabling object-storage versioning alone fully protects against deletion.** Versioning preserves history when configured properly, yet an account permitted to delete object versions or rewrite policies can wipe all history. Immutability/WORM and separated retention governance are distinct controls to evaluate.

## 5. Role-based permissions, not production root privileges

A common mistake is letting backup jobs and DB administrators share a cloud account with `List/Get/Put/Delete` across all objects. When that credential leaks, an attacker can destroy live data and backups in one sweep. Separate **create, read, restore, delete, and retention-management permissions** into distinct roles:

| Role | Should be permitted | Should be blocked or require approval |
|---|---|---|
| **Database backup source** | Read/stream needed data per backup protocol, plus metadata/WAL | Mutating business DB, creating new superusers, managing vault from DB |
| **Backup uploader/agent** | Write **new backups** into an assigned prefix, receive completion ACK | Deleting, overwriting finalized copies, shortening retention, reading unneeded backups |
| **Verifier** | Read manifests/checksums and test copies for validation | Deleting/editing backups, weakening retention |
| **Restore operator** | List, read approved copies, initiate restores into target environment | Deleting original backups, disabling audits, or escalating own permissions |
| **Retention/security custodian** | Manage retention policies under two-person/approval workflows, inspect audits | Accessing unneeded business data or performing unauthorized restores |
| **Production application** | Least-privilege SQL per business needs | Backup credentials, bucket/key admin rights, deleting backup generations |
| **Break-glass DR team** | Controlled emergency access when control plane fails | Standing permanent privileges, unlogged usage, non-expiring grants, skipping post-use review |

Crucially, **backup uploaders can create new copies without being able to destroy old ones**. Some storage APIs require uploaders to read or write metadata to verify uploads; inspect exact API actions and permissions. A "write-only" role also does not stop `PUT` to the same object key from overwriting unless storage enforces **create-only, versioning + immutability, or retention**. IAM policies only hold when storage policies, bucket policies, ownership, and key policies align.

### 5.1. Database-side privileges must also be constrained

In PostgreSQL, physical streaming backups use a role with the **`REPLICATION`** attribute or configured equivalent, governed by `pg_hba.conf`, TLS, and drivers. This is a specialized privilege—**an ordinary read-only SQL account cannot necessarily create all base backup types**. Logical tools (`pg_dump`) instead use read permissions on target objects/schemas with their own requirements. Never grant superuser or replication privileges to Java applications merely for backup convenience.

In production, backup sources should connect via a dedicated identity with rotated credentials, network-restricted to the backup agent, and periodically audited. If a backup tool requires elevated privileges to read WAL, manage slots, or inspect catalogs, document **exactly which permissions are required** and watch for changes across tool upgrades. Never bake credentials into container images, source repositories, or command lines exposed in process listings/logs.

## 6. Immutability, offline copies, and resistance to mass deletion

An **immutable backup** is a copy that cannot be modified or deleted during a configured protection window, enforced by the storage system's contract. An **offline/air-gapped backup** is disconnected thoroughly enough that production credentials and networks cannot reach it directly while offline. Both measures complement each other with distinct assumptions and costs.

| Control | Defends against | Still requires checking |
|---|---|---|
| Bucket versioning | Overwriting/accidental delete of current version while old versions stay | Principals able to delete old versions, lifecycle rules, decryption keys |
| Object Lock / WORM retention | Modifying/deleting object versions during retention per mode/contract | Applied immediately at write, duration, policy-edit rights, vendor semantics |
| Legal hold | Blocks deletion of held copies per workflow | Who can place/lift holds, interaction with retention and legal rules |
| Offline tape or air-gapped storage | Network-borne intrusion from production while offline | Slow restore, loss/media decay, media inventory, readability, decryption |
| Cross-account copy | Limits blast radius of production account takeover | Can cross-account permissions delete or rewrite policies in target account? |
| Cross-region copy | Reduces regional failure exposure | Do shared account, admin, KMS, or network remain a single point of failure? |

For example, an object store supporting **WORM/Object Lock** may distinguish governance modes where privileged admins can bypass retention under conditions from compliance modes blocking even top-level admins while retention is active. **Never assume all providers share identical modes or guarantees.** Test directly against intended policies: can the backup writer delete/overwrite, can production admins shorten retention, can root/org admins change bucket policies or keys, and do lifecycle rules respect locked objects?

### 6.1. Immutability must apply right during the write workflow

Copies uploaded **before** retention rules attach may lack protection compared to finalized copies. Define a **finalize/commit backup** step: write all required objects, manifests, and WAL; verify checksums and storage status; lock retention/immutability per contract; and only then mark the recovery point "usable." For tools setting retention at object creation time, verify there is no unprotected gap window.

Never let the uploader freely choose shorter-than-standard retention periods. If an uploader is compromised, an attacker could write bogus or incomplete "backups" to mask valid ones; retention enforcement, verification, and metadata updates must be protected from the uploader itself.

### 6.2. You cannot rely on deleting old copies at will to free disk

Retention carries cost. While WORM locks remain active, retained copies **cannot be deleted even when storage nears capacity**. Forecast lifecycles, version growth, WAL volume, cross-region transfer fees, and copy counts before enabling hard retention. Too-short retention loses recovery windows; overly long retention spikes cost and can conflict with personal-data rules. When retention needs collide with deletion obligations, establish clear legal and security procedures.

## 7. Separate decryption permissions and key lifecycles from backup deletion

A copy kept in a separate account with WORM **is still useless if it cannot be decrypted**. Conversely, an unencrypted repository exposes bulk sensitive data if a restore credential leaks.

Principles to enforce:

1. **Encryption in transit:** use secured channels from PostgreSQL/backup host to the repository and from the repository to restore environments. Validate certificates/endpoints; avoid sending backups over unprotected public networks.
2. **Encryption at rest:** use managed-key encryption specifying **who may decrypt** and from which environment. Downloading an object must not inherently imply plaintext access.
3. **Key separation:** upload roles must not inherently decrypt all backups or destroy keys; restore roles receive time-bounded, scoped decrypt rights upon approval.
4. **Availability during disasters:** recovery keys/secrets **must not exist solely on the failing DB host or control plane**; maintain a lawful DR key-retrieval workflow.
5. **Rotation and retention:** retain older key versions needed to decrypt backups still within retention; never destroy keys while dependent copies remain valid.
6. **Auditing:** log decrypt calls, key policy edits, key disable/delete events, and break-glass usage; store audit logs in a separate failure domain.

### 7.1. Simultaneous key loss and source loss

```text
Backup objects: intact, complete WAL, in offsite repository
KMS key: managed only through the locked/lost production account
                       |
                       v
           Cannot decrypt => cannot restore
```

Therefore, a proper drill must test **restoring while the production account is unavailable**. If key management resides in another account, verify policies allow the DR team to use the exact key even when the production account loses access—without making decrypt public or granting standing permanent access to every engineer.

Access separation does not mean one human can never hold emergency participation: **time-bounded break-glass** workflows with strong auth, dual approval, and auditing balance rapid rescue with least privilege. Verify privilege revocation after every drill.

## 8. PostgreSQL: base backups, WAL, and real storage locations

For PostgreSQL, point-in-time recovery typically combines a **physical base backup** with a complete, readable chain of **WAL (write-ahead log)** segments. A base backup alone recovers only to the state covered by its own data/WAL; it cannot reach arbitrary subsequent timestamps if intermediate WAL is missing.

```mermaid
flowchart LR
    DB[PostgreSQL source] -->|Base backup stream| Agent[Backup agent]
    DB -->|WAL archive stream| Wal[WAL archiving pipeline]
    Agent --> Repo[Independent backup repository]
    Wal --> Repo
    Repo -->|Retained copies| Offsite[Offsite immutable repository]
    Offsite -->|Authorized restore| Recover[Recovery PostgreSQL instance]
```

### 8.1. Example taking a base backup via streaming protocol

Suppose the backup agent runs on a **separate host** over a secured link using a PostgreSQL role with required replication privileges. The following command **only illustrates creating a physical copy in the backup host's staging area**:

```bash
# Run on a dedicated backup host, never casually on production.
# Credentials supplied off-command-line via environment security mechanisms.
pg_basebackup \
  -h db-primary.internal \
  -U backup_agent \
  -D /secure/staging/base_2026_11_22 \
  -Fp -X stream -P

# Verify manifest/consistency of the base backup per supported version.
pg_verifybackup /secure/staging/base_2026_11_22
```

`-X stream` streams the WAL needed during base-backup creation—**it does not automatically archive WAL for subsequent days for PITR**. Staging paths must be access-protected, adequately sized, and cleaned up once upload confirmation completes. When using tools like pgBackRest or Barman, follow that tool's own manifest, checksum, WAL archiving, and retention procedures.

**Never treat `pg_verifybackup` passing as proof DR works**: it primarily validates base backup contents/manifests per tool version capabilities; it does not test offsite decryption permissions, WAL archive completeness to a desired target, database boot, Java app compatibility, or actual restore speed.

### 8.2. WAL must travel to an independent repository

A PITR strategy generally needs an **unbroken WAL chain** from the base backup point through the recovery target. If archives sit solely on the PostgreSQL host, losing the host destroys the very WAL needed for recovery. If the archiver stalls, WAL piles up, risking disk exhaustion in production.

Pipeline design principles:

- Never report **archive success** before confirming WAL persisted durably at the destination per contract. Returning success prematurely can let PostgreSQL recycle segments before a remote copy exists safely.
- Implement **retry/backoff, backpressure, and alerts** when the archiver lags; track last successful archive, failure counts, WAL backlog, and free space.
- Ship to a **repository outside the failure domain** using scoped upload rights, checksums/manifests, and aligned retention.
- Preserve **timeline history** and backup history files across promotions/failovers; never assume WALs across timelines self-assemble.
- Distinguish chain continuity from per-segment durability; delayed offsite shipping degrades RPO beyond the base-backup schedule.

If using a standby as a backup source, track whether it holds required data, version compatibility, and failover behavior. Never tie recoverability to **one single replica** and call it independent storage.

### 8.3. Logical backups have a place without replacing all PITR needs

`pg_dump` produces **logical backups** of requested objects/data, useful for migrations, selective restores, and schema/table tasks. However, a dump file **is not equivalent** to a physical base backup with WAL archives for arbitrary PITR. Logical restores can spend considerable time recreating tables, indexes, constraints, and loading rows, while requiring explicit management of roles, extensions, and global objects. Real-world strategies often pair **physical/PITR and selective logical exports** under distinct goals and privileges.

## 9. RPO, RTO, and offsite replication lag

**RPO (Recovery Point Objective)** is the maximum acceptable data loss, usually expressed as time from failure back to the newest usable recovery point. **RTO (Recovery Time Objective)** is the target duration to restore defined functionality. Both are **business objectives**, not automatic properties of enabling backups.

| Factor | Relation to RPO | Relation to RTO |
|---|---|---|
| Base backup schedule | Without WAL, freshness may stop at backup time | Large backups can require lengthy download and restore |
| WAL archiving/offsite lag | Determines whether enough WAL reached offsite for target point | Time to locate, download, and replay WAL |
| Copy location | Latest copy can be lost alongside primary region/account | Network latency, bandwidth, storage provisioning, access grants |
| Encryption/key access | Usable only if decryptable during incident | Waiting on approvals/decrypt or KMS key recovery adds delay |
| Backup integrity | Corrupt latest copy forces falling back to older copy | Testing multiple recovery points, checking data and DB consistency |
| IaC/restore automation | Does not create newer recovery points directly | Shortens host setup, DB config, app startup, and routing |

### 9.1. A 5-minute RPO example

Suppose an application has a **maximum 5-minute RPO**. The system runs nightly base backups and ships WAL archives to an out-of-region repository; the newest WAL segments may not yet have arrived offsite when the primary region drops. If the latest commit available offsite is **11:52** and the incident occurs at **12:00**, the usable recovery point is 8 minutes old—**violating RPO** even though base backups exist and archiving was enabled.

```text
11:50  Earlier base backup already offsite
11:52  Last complete WAL present offsite
11:55  RPO=5 min begins breaching without newer WAL
12:00  Primary region lost
        -> newest offsite recovery point at 11:52
        -> up to 8 minutes of valid changes at risk in this scenario
```

These timestamps illustrate time relationships; a WAL segment finishing at 11:52 does not guarantee restoring precisely to 11:52:00. Reachable points also depend on **continuous WAL sequences, timelines, and verified recovery targets**. Measure the real *last restorable point*, not merely when an agent last ran.

### 9.2. RTO must include data transfer and application recovery

Suppose a base backup is **1 TiB** and sustained download throughput is **250 MiB/s**. Theoretical transfer time alone is roughly:

\[
\frac{1\times 1024\times 1024\ \mathrm{MiB}}{250\ \mathrm{MiB/s}}
\approx 4194\ \mathrm{s}\approx 70\ \mathrm{minutes}
\]

This excludes identity/key auth, decryption, volume writes, WAL replay, PostgreSQL startup, service rebuilds, cache warm-up, data reconciliation, and DNS/routing updates. If target RTO is 45 minutes, an approach requiring a 1 TiB download over that link **fails** before any other step runs. You may need warm standbys, fast-mountable snapshots, pre-provisioned recovery infra, or higher bandwidth—evaluating security and cost trade-offs.

When measuring RTO, agree precisely on the **start point** (service outage vs. detection) and **completion point** (DB port open vs. critical business flows working). A database accepting connections without restored privileges, schemas, event processing, or payment endpoints has not necessarily met **business RTO**.

## 10. Readability alone is insufficient: isolated restore drills

A repository should be verified across layers, from files up to business functions:

```mermaid
flowchart TD
    A[Backup manifest + checksums] --> B[Accessible from offsite account]
    B --> C[Read and decrypt with DR role]
    C --> D[Restored PostgreSQL + WAL replay]
    D --> E[Consistency / schema checks]
    E --> F[Boot Java application]
    F --> G[Business + access control tests]
    G --> H[Measure RPO/RTO and retain evidence]
```

### 10.1. Steps in a drill

1. **Select recovery points** from the offsite repository—ideally both recent and historical copies to verify retention. Record IDs, timestamps, checksums/manifests, and required WAL.
2. **Simulate production loss:** operate from an environment independent of the live DB host or production account; verify who can invoke DR and decrypt.
3. **Provision isolated environment:** create networks, volumes, PostgreSQL versions/extensions, TLS configs, and service accounts per runbook; never point secretly to production.
4. **Read from offsite**, decrypt, and apply base backup + WAL to target; confirm zero missing WAL segments, timeline mismatches, or bad recovery flags.
5. **Start PostgreSQL** and confirm DB opens at target, schemas/data exist, required roles work; inspect recovery logs.
6. **Verify meaningful data:** key table counts, constraints, FKs, ledger/balance checks, dataset checksums, and records near the recovery point.
7. **Run Java smoke/integration tests:** execute authorized test read/write flows with properly configured app settings, verifying migrations and granted secrets.
8. **Measure real timings:** from DR trigger until critical flows meet minimum SLOs; measure unrecoverable data against the incident point.
9. **Revoke access and clean up:** scrub test data per policy, revoke break-glass roles, archive audits, and update runbooks.

**Never restore a production copy containing sensitive data into an unauthorized test environment.** DR sandboxes need matching protections: network isolation, encryption, access limits, logging, and post-drill destruction workflows.

### 10.2. Database checks and business checks do not replace each other

A backup can pass checksums while missing **application secrets, extensions, roles, timezone settings, schema migrations, or event offsets**. Conversely, a `200` endpoint post-restore does not prove every critical transaction recovered to the committed recovery point.

For Java apps using JPA, verify entity mappings/driver compatibility with the restored schema; run migrations only when authorized by the workflow, preventing Spring/Hibernate from auto-modifying schemas or mutating data before capturing recovery evidence. With message brokers, enforce **replay, deduplication/idempotency, and reconciliation** policies: rolling a DB backward while brokers keep newer events can cause duplicate external effects unless controlled.

## 11. Testing permissions with allowed and denied actions

Authorization should not live solely on diagrams. Run tests validating **effective permissions** per role in a test environment containing no real user data:

| Tested role | Action expected to succeed | Action required to be denied |
|---|---|---|
| Production application | Business SQL | Reading backup buckets, deleting recovery points, managing keys |
| Backup uploader | Creating new objects in approved prefix | Deleting old objects, overwriting protected copies, shortening retention |
| Restore operator | Reading approved copies, restoring to sandbox | Deleting source objects, altering policies, granting persistent privileges |
| Production administrator | DB maintenance per privileges | Altering/disabling backup retention policies in separate account |
| Security custodian | Approving policy edits via workflow | Exporting business rows without read/decrypt grants |
| Break-glass team | Receiving temporary audited recovery grants | Keeping access past expiration or disabling independent audits |

Execute tests using **the role's actual credentials** rather than an admin account inspecting JSON policies; use a dedicated test bucket/object with short lawful retention and never test deletions against live production backups. With multi-layered IAM, effective permissions equal the intersection of principal, resource, organization, key, and session policies. Explicitly test **delete object, delete version, change retention, change lifecycle, disable key, and change bucket policy** APIs per product; one denied API does not prove bypass paths are closed.

### 11.1. Auditing independent of the production account

Backup event logs must reside **where a compromised production account cannot delete or modify them**. Monitor at minimum:

- Backup creation, WAL archiving, cross-region copies, verifications, restores, authorized deletes, and retention expirations.
- Changes to policies, IAM permissions, KMS keys, object retention, lifecycles, and legal holds.
- Anomalous backup reads, bulk downloads, or decryptions outside DR windows.
- Repeated failed deletes/edits, invalid credentials, or requests from unauthorized networks/locations.
- Break-glass activations, dual approvals, expiration windows, and revocation confirmations.

Logs must carry timestamps, identities, target object/backup IDs, and outcomes while protecting sensitive contents. Never write plaintext backup payloads, secrets, or PII into logs for convenience. Audits are most effective when backed by **alerts and drills**, not passively stored unread.

## 12. Runbook when production is no longer trustworthy

Suppose an administrator detects abnormal deletions in production or a compromised cloud account. Recovery must avoid **reusing compromised credentials or infrastructure** and avoid overwriting forensic evidence.

### 12.1. Safe-order recovery procedure

1. **Trigger incident response:** confirm blast radius, isolate suspected compromised accounts/hosts per security runbook, record detection time and evidence to preserve. Never hastily wipe logs or evidence.
2. **Halt unsafe write paths:** isolate the old primary and fence any actor capable of writing; ensure two primaries never co-serve writes during failover. Enable maintenance errors/pause writes at the application layer if needed.
3. **Protect repositories:** verify intact immutable recovery points, ensure compromised production permissions are revoked/disabled, and confirm offsite vaults sit outside the compromised zone.
4. **Select recovery point:** base choice on earliest verified impact, WAL continuity, RPO targets, and valid copies; never assume the newest backup is clean if bugs or malware predated detection.
5. **Provision clean infrastructure:** spin up PostgreSQL/volumes/secrets/networks in an independent DR environment with only needed recovery privileges.
6. **Restore and reconcile:** fetch copies, decrypt, apply WAL to target, inspect logs/constraints, and validate business data. Never connect automated jobs or external-effect consumers before explicit approval.
7. **Restore Java services:** boot with compatible config and schema, rotate any exposed credentials, verify read/write paths, permissions, and idempotency; assess out-of-DB tasks separately.
8. **Controlled traffic cutover:** verify fencing of old source, routing, DNS, pools, and transaction accuracy; throttle initial load for observation.
9. **Reconcile gaps:** commits confirmed after the recovery point may be absent in the restored DB; resolve from authoritative logs/ledgers/events rather than blindly replaying all requests.
10. **Controlled incident closure:** measure actual RTO/RPO, archive recovery evidence, revoke emergency access, perform root-cause analysis, and harden backups/permissions.

### 12.2. Decisions requiring authorized owners

| Decision | If done wrong | Safeguard |
|---|---|---|
| Pick recovery point before vs. after bad data | Restores corrupted/deleted data or drops valid transactions | DBA, data owner, and incident commander approve based on evidence |
| Shift traffic to new DB immediately? | Dual-writing primaries or apps starting with wrong schema/credentials | Fencing, smoke tests, and routing verification before cutover |
| Replay events / HTTP requests? | Duplicate charges or notifications | Idempotency keys, operation IDs, external side-effect reconciliation |
| Restore full DB over live environment? | Destroys evidence and post-point commits | Prefer isolated restore; reconcile before replacing |
| Grant broad backup read rights to responders? | Increases data leak risk during active compromise | Scoped temporary grants, bounded backup sets, approvals, audits |

**Access separation also protects against human error during emergencies.** Responders need fast restore capability, yet should never hold a single switch able to wipe all recovery points inside the very account under investigation.

## 13. Integrated case study: ransomware compromises production account

A team runs a Spring Boot application with PostgreSQL on the cloud. Initially, a nightly cron job writes `pg_dump` to `/var/backups` on the same VM. Another script uploads dumps to a bucket in the **same account** using the VM's credential holding both upload and delete rights. Production admins can also disable the bucket's KMS key.

When the VM credential leaks, attackers wipe the DB, delete local dumps, delete object versions, or drop retention if permitted. Operations saw "backup job succeeded daily," yet zero usable recovery points remain. The bug wasn't `pg_dump` syntax: **location, permissions, and key lifecycle shared one compromised boundary**.

### 13.1. Redesigned architecture with separation

```text
Production account                       Independent backup account
------------------                       --------------------------
Java services                              Immutable backup vault
  | - SQL credentials                       | - base backups + WAL
PostgreSQL + WAL --TLS--> Backup agent ---->| - versioned manifests
  |                           |              | - restricted retention
  |                           | Upload only  |
  |                        no delete        |
  |                                         v
  +-- production IAM cannot delete --> (DENIED)

Separate DR identity + decryption approval
  -> isolated recovery environment -> PostgreSQL -> Java smoke tests
```

Key changes:

- Copies no longer depend on a single production VM volume.
- Production accounts cannot delete or weaken retention in the offsite vault; agent upload permissions are tightly scoped and verified.
- The backup vault enforces versioning and immutable retention per contract; bogus/corrupt new uploads cannot destroy prior clean copies.
- Read/decrypt permissions are granted only to recovery principals under audit, with keys accessible even if the production account locks.
- Base backups + verified WAL chains replace nightly-only dumps where minute-scale RPO is required.
- Isolated restore drills verify RTO/RPO and Java application compatibility.

### 13.2. Simulated attack testing in a controlled environment

Never attempt to delete real production backups. Create dedicated test objects and use real roles to test effective permissions:

1. With the **production role**, attempt to list/read/delete test objects in the backup vault: every unauthorized action must be denied.
2. With the **backup uploader**, create a valid new object, then attempt to overwrite/delete protected objects and shorten retention: must be denied per policy.
3. With the **restore role**, read the intended test copy while confirming it cannot delete, reduce retention, or escalate into permanent grants.
4. With the **DR role while production account access is simulated disabled**, access the offsite vault, retrieve appropriate keys, and restore into the sandbox: prove independence.
5. With **security auditing**, confirm every unauthorized attempt and break-glass action appears in logs undeletable by the production account.

Preserve test results as **design evidence**, not just "PASS." Record role identifiers, policy versions, object types, tested APIs, expected vs. actual outcomes, timestamps, and approvers. Re-verify these invariants whenever IAM policies, lifecycles, storage tiers, or key systems change.

## 14. Retention, cost, and data-protection obligations

The more isolated and immutable a vault is, the harder accidental deletion becomes—yet **costs, recovery duration, and compliance obligations** also require care. Retention policies should match business rationale and be verified on real data:

| Illustrative backup tier | Purpose | Example retention | Further assessment |
|---|---|---|---|
| Recent recovery points | Operator errors hours/days ago | Several days, with matching WAL | RPO, WAL retention, chain continuity |
| Weekly/monthly history | Late-detected logic bugs | Several weeks/months | Storage volume, version limits, access controls |
| Offsite immutable copies | Region loss, ransomware, admin takeover | Per approved recovery/compliance window | WORM mode, lock duration, decryption capability |
| Long-term offline archives | Wide-scale destruction or archival mandates | Per specific requirement | Media readability, inventory, periodic restore tests |

**Retention periods in the table are illustrative, not default recommendations.** Balance bug-detection windows (sometimes weeks), RPO, RTO, budget, applicable laws/regulations, and contained data. A 30-day retention misses a bug discovered after 90 days, while keeping personal data forever can violate erasure or retention-limit rules.

### 14.1. Handling data-deletion and privacy requests

An immutable backup may still hold user records after live records were lawfully deleted. Design lawful policies covering copy lifespans, restricted access, handling deletion requests, and **re-applying erasures when restoring older backups**. Never restore a historical backup into production and inadvertently resurrect deleted user profiles.

Where data faces national/regional residency rules, cross-region/cross-cloud replication must be pre-approved; offsite designs do not authorize moving sensitive data out of lawful jurisdictions. Backup staging, logs, and restore sandboxes must be treated as **environments requiring equivalent data protection**, not casual debugging spaces.

### 14.2. WAL and manifest retention must align

Keeping base backups for 30 days while retaining WAL for only 3 days breaks PITR across most of that window; keeping WAL forever without valid base backups likewise fails recovery. Automated pruning must **understand dependencies across recovery points, base backups, timelines, and WAL archives**. Backup tools typically manage retention; verify they never prune active chain dependencies, especially after failed backups or incomplete offsite copies.

Once immutable retention is locked, editing policy tomorrow may not shorten locks on already-written objects. Test on a small scope first, estimating **storage growth, transfer fees, cold-tier retrieval delays**, and restore permissions from cold tiers. A backup stored cheaply in deep archive that takes hours to rehydrate may fail a 30-minute RTO.

## 15. Monitoring and misconceptions to avoid

A backup pipeline can run for weeks without producing a usable recovery copy. A dashboard showing scheduler status `SUCCESS` **does not answer** whether the repository holds complete artifacts, readable/decryptable copies, or unbroken WAL.

| Metric/alert | Meaning | Action on anomaly |
|---|---|---|
| **Age of latest restorable backup** | Most recent backup passing verification with all dependencies | Inspect agent, manifests, uploads, and retention rules |
| **Latest verified PITR point** | Gap between present time and usable recovery point | Inspect WAL archive lag, timelines, and WAL chains |
| **Backup job failure / duration** | Detects failing or abnormally slow jobs | Check disk, I/O, network, timeouts, permissions, DB load |
| **WAL archive failures/backlog** | Risk of widening RPO, disk exhaustion, or broken WAL chain | Recover archiver, check network, credentials, storage quotas |
| **Replication lag** | Supports replica/failover assessment | Never substitute for offsite backup health |
| **Retention/immutability coverage** | Unprotected copies or prematurely expiring locks | Halt contract/cleanup jobs if recoverability is threatened |
| **KMS key health** | Ability to decrypt if primary source vanishes | Verify key status, policies, rotation, and DR roles |
| **Restore drill age and actual RTO** | Last proof of usable data and recovery speed | Schedule drill, update runbook, inspect recent changes |
| **Unauthorized delete/policy changes** | Potential privilege abuse or compromise | Trigger security alert, isolate credentials, preserve evidence |
| **Object count/bytes by storage tier** | Capacity and retention spend | Verify lifecycles keep all PITR dependencies intact |

### 15.1. Example checking WAL archiver in PostgreSQL

PostgreSQL provides `pg_stat_archiver` to observe archiving stats (depending on version/config and privileges):

```sql
SELECT archived_count, last_archived_wal, last_archived_time,
       failed_count, last_failed_wal, last_failed_time,
       stats_reset
FROM pg_stat_archiver;
```

`archived_count` and `failed_count` are **cumulative counters**; compute rates across two samples while watching `stats_reset`. `last_archived_time` records when the archiver reported completion per configured semantics—it **does not independently prove** the file sits safely in an offsite immutable vault or that WAL is complete for PITR. Reconcile against manifest/repository inventories and run restore tests. If archiving drops segments or reports false success, increasing backup frequency will not fix the root cause.

### 15.2. Common misconceptions

- **"Same machine, different folder counts as offsite."** False: shared host, disk, root privileges, or location retain a shared failure domain.
- **"Cross-region stops all ransomware."** False if production privileges can delete copies or disable keys in the other region.
- **"Versioning equals WORM."** False: sufficient permissions can delete versions or edit lifecycles without immutability locks.
- **"Read replicas are historical backups."** False: logic errors or accidental deletes replicate, and replicas lack arbitrary historical retention.
- **"Upload succeeded means restore succeeds."** False: backups may miss WAL, fail decryption, or mismatch schema/DB versions.
- **"Good checksums prove RTO."** False: checksums do not measure transfer speed, WAL replay, app startup, or traffic cutover.
- **"Give the backup writer delete rights for easy cleanup."** Risky: compromised credentials can wipe all recovery points; separate retention/cleanup roles and use approved lifecycles.
- **"KMS in the production account is fine since backups live elsewhere."** Test when the production account is unavailable; without keys, copies are unusable.
- **"5-minute RPO because archive jobs run every 5 minutes."** Insufficient: prove WAL reaches independent storage continuously and restores cleanly.
- **"Immutable backups mean erased user data can stay forever."** Not automatically: retention and restores must satisfy applicable legal and privacy rules.
- **"One successful restore lasts forever."** False: schemas, extensions, encryption, key policies, storage tiers, and runbooks keep changing.

## 16. Pre-production checklist for location and access separation

1. **Have target failure domains been mapped?** Were host, disk, AZ, region, cloud account, identity, and KMS evaluated separately?
2. **Do backups exist off the primary DB host?** Does the repository avoid sharing devices or admin controls with the source?
3. **Is there at least one offsite/immutable or offline copy?** Is retention applied immediately on write and protected against arbitrary shortening?
4. **Have effective permissions been tested?** Are production admins, app roles, and uploaders genuinely blocked from deleting, overwriting, or disabling copies?
5. **Are restore permissions separated from delete/retention permissions?** Do break-glass grants require approvals, time bounds, and audits?
6. **Are encryption keys independent and usable in disasters?** Can the DR role legally decrypt if the production account/control plane fails?
7. **Do physical backups and WAL archives satisfy RPO?** Are manifests, timelines, unbroken WAL chains, and verified copies maintained?
8. **Has RTO been measured from outage to working business flows?** Does it include provisioning, download, decryption, replay, Java startup, and cutover?
9. **Have isolated restore drills run?** Were DB startup, constraints, apps, credentials, and boundary records near the target tested?
10. **Are recovery point age and WAL archive lag monitored?** Do alerts reflect offsite status rather than just cron/replica health?
11. **Were denied operations actively tested?** Were delete version, change policy, change retention, and disable key verified against test objects?
12. **Is a compromised-account runbook ready?** Does it cover fencing the old primary, DR identities, networking, and post-restore reconciliation?
13. **Are retention and privacy governed?** Are storage tiers, costs, residency, deletion requests, and avoiding resurrecting erased records addressed?
14. **Are owners and periodic verification records maintained?** Have RPO/RTO, restore results, policy versions, permissions, and alerts been reviewed post-change?

**Conclusion:** A dependable backup must **survive primary destruction, resist deletion by the same compromised identity, and actually decrypt and restore**. Therefore, separate **physical location, administrative failure domains, create–read–delete permissions, and key management**; pair immutable or offline retention with historical backups and WAL/PITR, then drill restores from the independent vault. For Java applications backed by PostgreSQL, recoverability is never measured by a backup job reporting success, but by **evidence the system can return to serving accurate data and business workflows within committed RPO/RTO**.
