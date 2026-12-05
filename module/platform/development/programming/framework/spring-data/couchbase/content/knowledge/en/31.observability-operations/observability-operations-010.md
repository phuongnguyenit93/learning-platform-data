# Backup, Restore, and Verifying Application Data Readability

A Couchbase backup with status **SUCCESS** does not prove a Spring Data Couchbase application can resume after an incident. A backup may hold KV data while the target restore environment lacks the right bucket/scope/collection, GSIs, RBAC permissions, decryption keys, or compatible converter versions. A document may exist yet `repository.findById(...)` throws an error or fails to hydrate the entity; an order and an outbox event may not sit at the exact same point in time; an expired session may vanish when users try to read it.

This lesson belongs to the **Observability and Operations** chapter of the **SPRING_DATA_COUCHBASE** module: building the Couchbase data access layer with document mapping, Repositories, `CouchbaseTemplate`, and SQL++; designing buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs to guarantee performance, consistency, and operability.

> **Core message:** **Backup succeeded ≠ restore succeeded ≠ app reads data accurately ≠ business recovered.** An availability plan must define **RPO/RTO**, scope the data and configuration to protect, test-restore into an isolated environment, run **readback tests against Spring Data/SDK/SQL++ contracts**, and reconcile business state before opening traffic.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish RPO, RTO, backup, restore, replication/XDCR, high availability, and business reconciliation.
2. Inventory backups by **bucket/scope/collection**, document body/metadata, indexes, and configuration outside Couchbase.
3. Understand `cbbackupmgr`, archives/repositories, initial full backups, and incrementals, and distinguish capabilities/limits of Capella managed backups.
4. Choose backup schedules, retention, off-site storage, encryption, integrity checks, and test-restore strategies.
5. Avoid mistaking backups for a single-point-in-time ACID snapshot across all documents.
6. Restore into an isolated cluster/bucket, handle data mapping, `--start`/`--end` options, and target data conflicts.
7. Explain the impact of document expiration, `maxExpiry`, CAS, and Spring `@Version` after restore.
8. Verify entity mapping (`@Field`, `_class`, custom conversions) and application schema versions.
9. Verify **both KV and SQL++ reads**; rebuild/`BUILD` indexes and handle Search/Analytics/Eventing as supported.
10. Verify sensitive data, decryption keys, secrets, credentials, and RBAC permissions in the restored environment.
11. Design **canary/sentinel** checks, checksums, invariants, counts, business reconciliation, and fail-closed acceptance.
12. Handle outbox/inbox, broker replay, payment providers, and idempotency after rolling data back to an earlier point.
13. Author runbooks, fault-injection drills, SLOs, and operational handoff checklists.

## 2. Running Case: A Spring Data Couchbase Store

Suppose the application manages:

~~~text
Couchbase Server/Capella cluster
└── Bucket: shop
    ├── Scope: catalog
    │   ├── Collection: products
    │   └── Collection: categories
    ├── Scope: sales
    │   ├── Collection: orders
    │   ├── Collection: outbox_events
    │   └── Collection: inbox_events
    └── Scope: auth
        └── Collection: sessions
~~~

- `products`: uses `@Field`, `@Version`, custom conversions, and a Search index.
- `orders`: orders, monetary amounts in minor units, status, and business version.
- `outbox_events`: durable events to publish at least once on Order changes.
- `inbox_events`: receipts used to deduplicate message processing.
- `sessions`: documents with short expiry/TTL that must not be resurrected against policy.
- Query/GSI: serves Order lookups by tenant, date, and status.
- Search/Analytics: may hold derived data/indexes built from KV.

A backup holding only `orders` bodies while missing indexes, decryption keys, or inbox receipts can look “complete” at the file level yet **fail application recovery criteria**.

## 3. Backup, Replication, and Recoverability Are Three Different Things

| Mechanism | Solves | Does Not Automatically Solve |
| --- | --- | --- |
| Intra-cluster data replicas | Node failover, internal high availability | Accidental deletes or replicated data corruption |
| XDCR/cross-cluster replication | DR, near-real-time by design | Rolling back to before a bad change |
| Full/incremental backups | Recovery copies at saved checkpoints | Automatic traffic cutover or app readability |
| Restore | Restores supported data/config to target | Automatically rebuilding all indexes, secrets, and external state |
| Spring Data readback tests | Verifies mapping and query recovery | Proving all business invariants if test coverage is thin |
| Reconciliation | Compares DB state with event logs/payments/ledgers | Replacing the original ACID transaction |

Replication propagates accidental deletes and corruption too. Backups need retention and checkpoints old enough to recover. DR needs **live drills**, not just an architecture diagram.

## 4. RPO and RTO Are Not Two Names for the Same Duration

**RPO — Recovery Point Objective**: the maximum age of recent data loss a business tolerates, measured from incident time back to the recoverable checkpoint.

**RTO — Recovery Time Objective**: the maximum acceptable elapsed time to restore the service to its defined operating level after an incident.

Example:

~~~text
09:00  Backup succeeds
09:15  Incremental backup
09:30  Incremental backup
09:42  Cluster fails
10:10  Restore and application readback finish
10:20  Traffic reopens after reconciliation
~~~

If you can restore up to around 09:30, **potential data loss is 12 minutes**. If the outage hit at 09:42 and traffic resumed at 10:20, **operational recovery time is 38 minutes**. This is an example; actual backup checkpoints, transaction/connector consistency, and readiness times must be verified.

**Never claim “15-minute RPO” just because cron runs every 15 minutes**: if backups fail or the archive is unreachable, actual RPO can be much larger. **Never claim “30-minute RTO” based solely on data copy speed**: you must include cluster provisioning, index builds, app deployment, tests, and cutover.

## 5. Defining Application-Level Recovery Completion Criteria

A recovery acceptance contract for the store might require:

1. The cluster and mandatory buckets/scopes/collections exist.
2. KV data in critical collections is readable by document key.
3. Spring Repositories read/deserialize entities; field mapping, enums, dates, and money are accurate.
4. Critical SQL++ queries return the expected shape with indexes in serving state.
5. Index/Search/Analytics/derived states have rebuild/freshness schedules meeting use cases.
6. `tenantId`/keyspace authorization prevents cross-tenant data leaks.
7. Invoices/payment outcomes are reconciled with providers; older snapshots never overwrite newer real payments.
8. Outbox/inbox replays never cause double charges, duplicate invoices, or lost events.
9. TTLs for sessions, tokens, and caches match policy; expired data is not resurrected unlawfully.
10. Secrets/keys/RBAC/TLS are restored under dedicated procedures with auditing enabled.
11. Errors/timeouts sit below agreed thresholds, and readback/smoke tests pass.
12. SRE/owners sign off on traffic cutover with a rollback/cutover plan ready.

This is **business recovery** completion, not just the backup CLI exit code.

## 6. Backup Scope: Do Not Think Only About Documents

| Component | Example | Recovery Note |
| --- | --- | --- |
| KV data | JSON bodies and document metadata | TTL/expiry, deletions/tombstones, and schemas |
| Bucket/scope/collection | `shop.sales.orders` | Names, IDs, collection `maxTTL`/settings |
| GSI definitions | `tenant+status+createdAt` index | May need `BUILD INDEX` after restore |
| Search definitions | FTS indexes, aliases | Must verify build/catch-up |
| Analytics metadata | Datasets/indexes/links per tool support | Do not assume all analytics derived data is included |
| Eventing definitions | Functions, settings per backup config | Verify deploy/binding state and side effects |
| Query metadata | Functions/synonyms/contexts depending on version | Separate from KV data |
| RBAC/users | Accounts and roles if backup/restore supported | Do not assume full Admin/Secrets coverage |
| External secrets | DB passwords, TLS private keys, KMS/crypto keys | Live outside standard Couchbase backups |
| Application versions | JAR images, Spring Data converters, migrations | Pin schema-compatible deployments |
| Brokers/ledgers | Kafka offsets, payment captures, external invoices | Must be backed up/reconciled separately |
| Infrastructure | DNS, networking, certs, IAM, cluster topology | Not recreated automatically by bucket restore |

**Note:** Which metadata groups `cbbackupmgr` supports depends on Server/tool version, edition, and backup repository configuration. Even when index definitions are backed up, **index build/ready state is not automatically copied intact**.

## 7. Two Backup Operating Models: Self-Managed and Capella

### Self-Managed Couchbase Server

You can use `cbbackupmgr` (matching Server version) to manage archives/repositories and run full/incremental backups. Current Server docs note the tool is available for **Community and Enterprise Edition**, while **certain options** like scope/collection-level filtering or native cloud integration are restricted by edition/version. Never assume every flag applies in every environment.

### Couchbase Capella

Capella offers **managed on-demand/scheduled bucket backups** and cluster backup options depending on product/tier. Capella docs note that bucket backups **are not cluster-wide point-in-time consistent snapshots**: each item is backed up consistently, without promising all items share an identical instant. Cluster networking/configuration also falls outside a bucket backup.

| Criterion | Server `cbbackupmgr` | Capella Managed Backup |
| --- | --- | --- |
| Triggering | CLI/custom automation | Supported Capella UI/API/workflows |
| Full/incremental | First backup full, subsequent usually incremental | Scheduled/cyclic full + incremental |
| Scope selection | Repository config/flags per edition | Scoped via UI and backup type |
| Admin access | RBAC/backup credentials | Capella roles/cluster access |
| Storage control | Local archive/object store if supported | Managed by Capella per retention/billing |
| Test restore | Isolated target cluster/bucket prepared by team | Restore/clone mechanisms supported by Capella |
| Application testing | **Mandatory** | **Mandatory** |

Never apply a self-managed `cbbackupmgr` command verbatim to Capella: Capella restores have `--capella`/service restrictions and corresponding credentials.

## 8. Characteristics of `cbbackupmgr`

Concept:

~~~text
Backup archive /data/couchbase-backups
  ├── repository shop-prod
  │   ├── configuration
  │   ├── first full backup (base)
  │   ├── incremental backup 1
  │   ├── incremental backup 2
  │   └── ...
  └── repository another-cluster
~~~

Per documentation:

- Before running `backup`, create a **repository** using `config`.
- The first backup saves full data per repository configuration.
- Subsequent backups are normally incremental relative to the previous backup.
- Archives/repositories must be managed strictly via **`cbbackupmgr`**; never manually edit or delete internal files.
- **Never run multiple clients concurrently on the same archive**, as it risks corrupting the archive.
- Backups can be partial/fail; `--resume`/`--purge` have specific backup semantics.
- Running backups during cluster rebalance works yet adds resource pressure.
- Tool versions must be compatible with Server versions and backup formats.

A repository configured with too narrow a scope produces “successful” backups that still **omit critical business collections**.

## 9. Initializing a Repository with Explicit Scope

In an **authorized** admin environment with prepared archive storage:

~~~bash
cbbackupmgr config \
  --archive /data/couchbase-backups \
  --repo shop-prod
~~~

This example uses default backup configuration; **it is not a copy-paste production command from a lesson**. Before running, verify:

1. The archive directory is valid and free of unrelated tool files.
2. Filesystem/storage permissions suffice and backup storage has quota.
3. Source cluster and backup repository strategy are correct.
4. Plans protect the archive from deletion/ransomware, with an off-site copy.
5. Compatible tool/Server versions are pinned.
6. Backup credentials and secret management are secure.
7. Inventory is documented: which buckets/scopes/collections are included?
8. Repository encryption is configured per tool/version/edition with proper key management.

If filtering data with `--include-data`, verify scope/collection support on your edition/version and avoid dropping critical collections.

## 10. Running Monitored Incremental Backups

Syntax example:

~~~bash
cbbackupmgr backup \
  --archive /data/couchbase-backups \
  --repo shop-prod \
  --cluster couchbase://cb-node-a.internal \
  --username backup_operator
~~~

Do not pass literal passwords on the command line in examples; the CLI can prompt per auth mode. In CI, use secure secret injection and never log args/environment variables holding credentials.

While running:

- Monitor exit status, progress, bucket list, and **partial backup flags**.
- Track throughput/data transfer, elapsed time, storage growth, and retries/failures.
- Never run concurrent jobs against the same archive/repository when unsupported.
- Alert when the latest complete backup exceeds RPO age—not only when the latest job “ran”.
- Align full/incremental schedules and retention so dependency chains are never broken.
- Monitor node rebalance, failover, and backup client/network load.
- Never delete or merge incremental chains via manual filesystem operations.
- After jobs finish, run `cbbackupmgr info` to confirm the backup appears in the repository.

`cbbackupmgr` is an **operational CLI**, not a Java API called inside Spring HTTP requests.

## 11. Inspecting Archive Inventory with `cbbackupmgr info`

~~~bash
cbbackupmgr info \
  --archive /data/couchbase-backups \
  --repo shop-prod
~~~

Record for every recovery point:

| Field Checked | Why It Matters |
| --- | --- |
| Backup identifier/time | Which restore point exists and how old is it? |
| Result complete/partial | Partial backups may miss documents |
| Included buckets/collections | Was the intended scope protected? |
| Backup chain dependency | Are full + incrementals intact for restore? |
| Stored size/data volume | Did size suddenly drop anomalously? |
| Encryption/key access | Can DR decrypt the archive? |
| Tool version/Server version | Are they restore-compatible? |
| Storage object/version/checksum | Detects corrupted bytes in transit/at rest |
| Retention/deletion date | Will it be purged before legal/SLO needs? |

`info` confirms archive metadata structure; **it is not an integration test guaranteeing Spring Data can read every document**.

## 12. Full and Incremental Backups Affect RPO/RTO Differently

| Option | Pros | Trade-offs |
| --- | --- | --- |
| Frequent full backups | Fewer chain dependencies on restore | High CPU/network/storage cost |
| Full + short incrementals | Better RPO and storage efficiency | Restore must apply chains; requires retention care |
| Off-site / object-store archives | Protects against losing both primary and backup | Transfer latency/egress/access setup |
| Infrastructure storage snapshots | Fast in certain setups | Must verify distributed service consistency |
| XDCR + backups | Near-real-time DR plus rollback points | Higher cost/complexity; needs reconciliation |

RTO must be **measured from real drills on production-scale data**, not linearly extrapolated from 1,000 test documents.

## 13. A Backup Is Not an Application-Wide Transaction Snapshot

While a backup runs, an Order and an outbox event can be captured at different instants if the tool does not provide a multi-document consistent snapshot.

Example:

~~~text
T0  Backup reads Order in state PENDING
T1  Business transaction updates Order=PAID, creates outbox OrderPaid
T2  Backup reads outbox OrderPaid
T3  Backup finishes
~~~

The restored dataset **can hold `Order=PENDING` alongside `outbox OrderPaid`** due to non-atomic per-document scan timing — even though the T1 transaction on the live cluster was atomic. Do not conclude the backup broke transactions; that is **the consistency boundary of the backup process**.

Mitigations:

1. Read the consistency guarantees of your specific tool/plan.
2. Where cross-document snapshots are required, consider quiescing/freezing writes or supported recovery mechanisms.
3. Use business events/sequences/checkpoints and post-restore reconciliation.
4. Never replay external side effects before verifying state/inbox records.
5. For critical ledgers, maintain an independent external source of truth / audit trail.
6. Build restore/cutover gates that check **cross-document invariants**.

**Even a successful backup can still require business reconciliation.**

## 14. Defining Sources of Truth and Acceptable Consistency

Classify data:

- **Orders/payments:** usually require verification against payment providers, invoice ledgers, or audit trails.
- **Products/catalog:** may tolerate slightly older snapshots within RPO; alert on price/inventory changes.
- **Sessions/tokens:** security may forbid restoring revoked tokens; consider wiping all sessions on DR or revoking per policy.
- **Outbox/inbox:** preserve event identities and replay boundaries so side effects are not applied twice.
- **Caches:** can be wiped and rebuilt if another source is authoritative.
- **Search/Analytics:** can be rebuilt after restore, though rebuild time/cost and freshness SLAs must be known.

A blanket “restore everything and open traffic” policy is too coarse. Define the **business source of truth** per collection.

## 15. Backup Encryption, Access Control, and Storage Isolation

Backups of `orders`/`products` can hold customer data, cost prices, tokens, or internal records. Anyone able to read the archive can inspect contents even when production apps enforce strict RBAC.

Checklist:

1. Encrypt archives/storage via supported mechanisms (`cbbackupmgr`/object-store encryption) and manage keys separately.
2. Enforce TLS between cluster/client/object store; verify certificates and avoid `--no-ssl-verify`.
3. Give backup service accounts least privilege; separate backup, restore, and delete/retention permissions.
4. Never store passwords, object-store secrets, passphrases, or KMS keys in scripts/repos.
5. Keep backup storage off-site/isolated with immutable/WORM/object-lock policies where required.
6. Align retention and deletion rights with legal and personal-data policies.
7. Keep full JSON/PII and secrets out of logs and reports.
8. Audit KMS key rotation/access; test archive decryption **during drills**.
9. Ensure backups respect tenant boundaries; never treat production snapshots as open dev fixtures.
10. Restrict egress/copying archives onto laptops.

**Couchbase Server encryption-at-rest does not mean encryption-at-rest configuration itself is automatically backed up and restored.** `cbbackupmgr` docs note certain security settings are excluded from backup configs.

## 16. Backups Are Assets Requiring Integrity Testing

Basic verification chain:

~~~text
Backup job complete
  -> cbbackupmgr info
  -> Archive object/file inventory
  -> Checksum/signature if available
  -> Off-site replica verification
  -> Test restore
  -> Spring app readback + business reconciliation
~~~

- A SHA-256 checksum proves **bytes match a reference**, not that business schemas are valid.
- If an archive lacks an incremental base, every present object can pass checksums while failing to restore the target point.
- If encryption keys are lost, the archive stays intact yet **undecryptable**.
- If a backup is corrupt, never allow `--continue-on-cs-failure` as a default “skip it”.
- When downloading Capella backups, if the UI supplies a checksum, verify it with `sha256sum`/`Get-FileHash` in a proper environment.
- Periodically **restore into an isolated environment**; this is far stronger evidence than reading metadata alone.

Never treat a backup scheduler reporting “success” as the sole indicator of DR readiness.

## 17. Never Test-Restore Directly onto Production

A restore can:

- Overwrite live collections with older documents.
- Resurrect deleted or expired documents depending on options.
- Alter bucket/collection settings or index definitions per restore config.
- Conflict with newer writes on the target.
- Trigger Eventing/CDC/search updates and downstream side effects.
- Spike KV/index/Query load and hurt p99.
- Expose production data in environments lacking production-grade security.

**Proper recovery drills run in an isolated environment**: a separate target cluster/bucket from production, separate credentials/tokens, isolated network rules, and outbound integrations blocked or mocked.

~~~text
Production Couchbase ----> Backup archive / immutable storage
                                 |
                                 v
                   Isolated DR test Couchbase
                                 |
                      Read-only verification
                                 |
                       Spring readback tests
                                 |
                      Business reconciliation
                                 |
                          Approval report
~~~

Never let DR tests send real emails, webhooks, payment captures, Kafka events, or Eventing functions into live systems. When testing cutover mechanics, run only in tabletop/staging or under approved change control.

## 18. Planning a Restore: Who, Where, and to What Point?

Before restoring, draft a **restore manifest**:

~~~yaml
recovery:
  incidentId: "DR-2026-11"
  archive: "/data/couchbase-backups"
  repository: "shop-prod"
  sourceBucket: "shop"
  targetBucket: "shop_dr"
  targetCluster: "cb-dr-a.internal"
  recoveryPoint: "backup-name-selected-from-info"
  applicationImage: "spring-shop:version-locked"
  businessReadback: "required"
  externalEventsEnabled: false
~~~

This is an **illustrative sample file**, not something to commit in a learning repo or use directly as production credentials/config.

Decision checklist:

1. Does the selected backup point meet actual RPO?
2. Are the full incremental chain and decryption keys intact?
3. Is the target version compatible with the backup tool and source Server?
4. Is the target bucket/scope/collection empty or clearly mapped?
5. Are side effects from Eventing, Kafka connectors, and Spring jobs blocked?
6. Are restore permissions, approvals, and resource dry-runs verified?
7. Who owns acceptance sign-off and rollback?
8. Is capacity sufficient to restore + rebuild indexes within RTO?

## 19. Restoring with `cbbackupmgr` into an Isolated Target

CLI example strictly for a **drill environment**:

~~~bash
cbbackupmgr restore \
  --archive /data/couchbase-backups \
  --repo shop-prod \
  --cluster couchbase://cb-dr-a.internal \
  --username restore_operator \
  --map-data shop=shop_dr
~~~

Preconditions:

- Source backup contains bucket `shop`; target `shop_dr` is prepared or created via the appropriate workflow option.
- When remapping buckets, check **scopes/collections/IDs/settings** and metadata restrictions for your Server/tool version.
- By default the tool can restore multiple data/metadata types depending on repo config and flags; do not blindly enable everything during drills.
- Never hardcode passwords. Use proper authentication (prompt, mTLS, secret manager).
- When using TLS, supply the CA certificate and verify server identity; **never disable SSL verification**.
- When an archive holds multiple backups and no start/end is given, `cbbackupmgr` restores a **range** from first to latest per tool behavior. Specify the recovery point explicitly when a particular point is needed.
- On checksum failures or partial backups, investigate before skipping.
- Post-restore, always verify data, indexes, and application readback.

Never run this command on production or targets holding live data without authorization, a target backup/snapshot, and a change plan.

## 20. Selecting `--start` and `--end` with Real Backup IDs

Run:

~~~bash
cbbackupmgr info \
  --archive /data/couchbase-backups \
  --repo shop-prod
~~~

to inspect actual backup identifiers.

To restore a specific recovery point, specify the `--start`/`--end` range per `cbbackupmgr restore` documentation. **Never invent backup IDs** or copy timestamps from documentation examples blindly.

Notes:

- An incremental backup depends on prior history; restoring **a single incremental backup alone** does not always “carry the whole base dataset”.
- Restore docs explain how failovers between backups affect which data in a range gets replayed; understand command semantics and test on a DR cluster.
- Pick a point **before the accidental delete/corruption** for logical incidents.
- Pick the **latest verified** point when prioritizing RPO.
- The gap between backup and incident requires business reconciliation—never pretend no writes happened.
- When restoring only a subset of keys/collections, check cross-collection dependencies and consistency for application reads.

## 21. `--force-updates` and Conflict Resolution: Strong Warning

Per Couchbase documentation, normal restores use conflict resolution, avoiding overwriting newer target documents with older backup documents in many cases.

The option:

~~~text
--force-updates
~~~

can **overwrite newer documents on the target**, causing data loss if misused.

**Never use `--force-updates` as a quick fix for “restore skipped docs” without knowing why they were skipped.** Possible reasons include newer keys already existing, tombstones/expired records, mismatched scope IDs, backup range semantics, or source corruption.

Prefer a **fresh, isolated target bucket/cluster** to avoid conflicts. If an in-place restore is unavoidable, require formal approval, freeze writes, back up the target first, write a dry-run/manifest, and prepare a reverse-recovery plan.

## 22. Never Guess Bucket/Scope/Collection Mappings

A Spring app has:

~~~java
@Document
@Scope("catalog")
@Collection("products")
public class ProductEntity {
    @Id
    private String id;
    // Fields...
}
~~~

It queries `shop.catalog.products` per bucket configuration.

If restored into `shop_dr.catalog.products`, the test app must **switch its bucket config to `shop_dr`** rather than pointing at production.

`cbbackupmgr --map-data` rules have limits:

- Buckets can map to buckets.
- Scopes/collections generally map within the **same bucket** and matching hierarchy level depending on version.
- Certain `_default._default` → custom collection conversions have metadata limitations.
- Never assume cross-bucket collection-level mapping is valid by default.
- Scopes/collections with identical names but different internal IDs may need explicit mapping.
- `--auto-resolve-conflicts` maps by name; use it only when certain both keyspaces serve the exact same purpose.
- `--preserve-collection-settings` keeps target settings instead of overwriting from backup, though TTL/`maxExpiry` policies must be reviewed.

**Matching collection names alone do not prove documents belong to the same logical tenant or schema.**

## 23. TTL and Expiry on Restore: Do Not Accidentally Resurrect Sessions

Couchbase documents carry **expiry metadata** outside the JSON body. Example:

~~~text
session::tenant-01::s-123
createdAt: 2026-11-25T01:00:00Z
expiryAt:  2026-11-25T01:30:00Z
restoreAt: 2026-11-25T09:00:00Z
~~~

If original expiry is preserved, this session is already expired at restore time and must not become active again. Depending on restore flags, Server `maxTTL`, and expiration behavior, records may be skipped, expire immediately, or receive altered TTLs.

Relevant `cbbackupmgr restore` options:

| Option | Meaning | Risk |
| --- | --- | --- |
| `--exclude-expired` | Skips already-expired items | Fits many session cases, yet may omit forensic data |
| `--replace-ttl all` + `--replace-ttl-with ...` | Replaces expiry on all selected items | Can extend session/token lifetimes illegally |
| `--replace-ttl expired` | Replaces expiry on expired items | Can resurrect data previously purged by TTL |
| `--replace-ttl-with 0` | Requests removing document expiry | Server `maxExpiry` may still enforce defaults/upper bounds |

**Never pass `--replace-ttl all --replace-ttl-with 0` on production backups just “to read everything”.** For sessions/tokens, enforce strict security policies; often the right choice is **not restoring the sessions collection** or revoking all sessions on DR.

## 24. Target `maxExpiry` Can Alter Results

Post-restore TTL/expiry also obeys bucket/collection `maxExpiry` rules. If target settings differ from source:

- Non-expiring source documents may gain an expiry on the target.
- Long-TTL documents may be capped by target limits.
- Already-expired documents may be unreadable even if restore logs show them received.
- `--preserve-collection-settings` preserves target configuration, which may intentionally differ from source.
- Spring Data `@Expiry`/`@Document(expiry=...)` only governs post-restore writes per config; **it does not automatically rewrite backed-up expiry metadata**.

In readback tests, use:

~~~java
import static com.couchbase.client.java.kv.GetOptions.getOptions;

GetResult result = sessions.get(
        sessionId,
        getOptions().withExpiry(true));

long casAfterRestore = result.cas();
Optional<Instant> expiryAfterRestore = result.expiryTime();
~~~

Assert expiry only on documents expected to retain TTL, using **reasonable tolerance**. Never treat `Instant.now()` as an exact clock without accounting for skew between Server and `cbbackupmgr` clients.

## 25. Post-Restore CAS Must Not Be Treated as an Immutable Version

CAS is a per-document optimistic locking token for concurrency. Spring Data:

~~~java
@Version
private Long version;
~~~

and the Java SDK:

~~~java
GetResult result = products.get(id);
long currentCas = result.cas();
~~~

both operate on **current CAS at the target cluster**.

Never assume:

- Post-restore CAS equals source/backup-time CAS.
- CAS can act as a timestamp or globally monotonic business version.
- Stale CAS values cached in HTTP ETags or offline clients remain valid after DR.
- You can replay `replaceOptions().cas(oldSourceCas)` without re-reading from the target.
- `@Version` automatically “restores” external transaction state.

**After restore, writers must re-read entities/documents to obtain current versions**, and uncertain write commands need reconciliation. Manage business `schemaVersion`/`aggregateVersion` independently of CAS.

## 26. Metadata and Index Definitions Do Not Mean Indexes Are Ready

Backup/recovery can restore **GSI index definitions** without restoring live index data. `cbbackupmgr restore` docs warn that some indexes are created **unbuilt**, especially when target index nodes differ from source.

After restore:

1. List indexes and states via Query Service/Index Service for your version.
2. Check for `deferred`, `building`, or mapping/partition errors.
3. Run `BUILD INDEX` properly (exact names/keyspace per runbook), never running ad-hoc DDL on every pod startup.
4. Wait for the Index Service to recover and index builds/catch-up to complete.
5. Run `EXPLAIN` for critical queries.
6. Execute real queries with filters/`ORDER BY`/pagination; verify shape, counts, and latency.
7. Check Search index/alias builds and Search freshness if UI relies on them.
8. Verify whether Analytics datasets/links/ingestion need recreation/refresh per backup capability.

**Passing KV readback does NOT mean SQL++ derived queries are ready to serve.**

## 27. Example DDL/Index for Readback Queries

An index used in this lesson:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON `shop_dr`.`sales`.`orders`(
  tenantId,
  status,
  createdAt,
  META().id
);
~~~

This illustrates structure; do not run if the index already exists or policy requires `defer_build`. For SQL++ in Couchbase, keyspace names/`META()`/index syntax and optimizer behavior must be tested on your Server version.

Readback query:

~~~sql
SELECT META(o).id AS id,
       o.orderId AS orderId,
       o.status AS status,
       o.totalMinorUnits AS totalMinorUnits
FROM `shop_dr`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC, META(o).id DESC
LIMIT $limit;
~~~

When indexes are unbuilt, queries fail or fall back to unintended scan paths. When querying immediately after restore/build, consider `REQUEST_PLUS` in **budgeted tests**, knowing it does not create a cross-document snapshot or fix bad mapping.

## 28. Document Existence Does Not Guarantee Spring Data Mapping Works

Example source entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
@Scope("catalog")
@Collection("products")
public class ProductEntity {

    @Id
    private String id;

    @Version
    private Long version;

    @Field("product_name")
    private String name;

    private String tenantId;
    private Long priceMinorUnits;
    private String currency;

    // Constructor, getters/setters required for Spring Data mapping.
}
~~~

JSON document:

~~~json
{
  "_class": "com.example.catalog.ProductEntity",
  "tenantId": "tenant-01",
  "product_name": "Medium roast coffee",
  "priceMinorUnits": 145000,
  "currency": "VND"
}
~~~

Using the SDK alone:

~~~java
GetResult kv = products.get(productId);
JsonObject raw = kv.contentAsObject();
String name = raw.getString("product_name");
~~~

Using a Repository, Spring mapping resolves `@Field("product_name")`. If restored V1 data lacks a field or `_class` changed, raw KV reads succeed while Repository/DTO conversion breaks.

**Tests must check both paths**: raw KV shape and Spring entity model.

## 29. Reading Back with `CouchbaseRepository`

~~~java
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProductRepository
        extends CouchbaseRepository<ProductEntity, String> {
}
~~~

Illustrative smoke test:

~~~java
@Test
void restoredProductCanBeMappedByRepository() {
    Optional<ProductEntity> found =
            productRepository.findById(
                    "product::tenant-01::sku-1001");

    assertTrue(found.isPresent());

    ProductEntity entity = found.orElseThrow();

    assertEquals("tenant-01", entity.getTenantId());
    assertEquals("Medium roast coffee", entity.getName());
    assertEquals(145000L,
            entity.getPriceMinorUnits().longValue());
    assertEquals("VND", entity.getCurrency());
    assertNotNull(entity.getVersion());
}
~~~

This is a **JUnit skeleton**: getters, beans, dependencies, and test fixtures must be set up in your test app. Never store real hardcoded PII/token fixtures in lessons.

Notes:

- `findById` by keyspace/ID proves only **one document**.
- Spring converters also depend on type hints, custom conversions, auditing/mapping, and app version.
- Tests should cover **multiple schema versions, tenants, nullable fields, enums, `Instant`, and monetary types**.
- Avoid calling `repository.save(entity)` in read-only smoke tests unless intentionally testing the write path in a writable environment.
- Avoid `repository.findAll()` “to test the whole backup”: it is expensive, may require GSIs, and does not scale.

## 30. SDK KV Readback to Separate Data Errors from Converter Errors

~~~java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

public record KvEvidence(
        String documentId,
        long cas,
        String storedName,
        String tenantId) {}

public KvEvidence readRaw(
        Collection products, String documentId) {

    GetResult r = products.get(documentId);
    JsonObject raw = r.contentAsObject();

    return new KvEvidence(
            documentId,
            r.cas(),
            raw.getString("product_name"),
            raw.getString("tenantId"));
}
~~~

If the raw KV body is valid while Repository mapping fails, check:

1. Did Spring `@Field` aliases change?
2. Does the Spring type discriminator `_class`/type key match the class/alias?
3. Are custom converters / Jackson / Java time modules configured?
4. Do stored JSON numbers/strings match the current schema?
5. Is the deployed Java entity version compatible?
6. Is the document key in the expected collection?
7. Do Spring credentials have different RBAC from the restore account?
8. Did the document expire after restore?

If **SDK KV GET also returns not-found**, check keyspace, TTL, restore filters/mappings, and actual stored keys instead of immediately changing converters.

## 31. SQL++ Readback Must Check Aliases, Indexes, and Tenant Isolation

Java example:

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

JsonObject params = JsonObject.create()
        .put("tenantId", "tenant-01")
        .put("status", "PAID")
        .put("limit", 50);

QueryResult result = cluster.query(
        """
        SELECT META(o).id AS id,
               o.orderId AS orderId,
               o.status AS status,
               o.totalMinorUnits AS totalMinorUnits
        FROM `shop_dr`.`sales`.`orders` AS o
        WHERE o.tenantId = $tenantId
          AND o.status = $status
        ORDER BY o.createdAt DESC, META(o).id DESC
        LIMIT $limit
        """,
        queryOptions()
                .parameters(params)
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
                .readonly(true));

List<JsonObject> rows = result.rowsAsObject();
~~~

Verify:

- Returned rows use expected aliases (never infer from source field names).
- Queries do not cross tenants; tenant ID comes from trusted test identity.
- GSI is built and the query plan does not fall back to unintended full scans.
- `REQUEST_PLUS` gives Query Service index freshness at test time; **it does not substitute for transaction snapshots or application-level consistency**.
- If 0 rows return, distinguish genuinely having zero `PAID` Orders from bad filter/cutoff data.
- Data Service KV by key and Query Service by index have distinct failure modes.

Never run `COUNT(*)` alone and claim all fields and metadata mapped cleanly.

## 32. Bounded Document Counting and Sampling

A count query:

~~~sql
SELECT COUNT(1) AS total
FROM `shop_dr`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId;
~~~

Compare against an **expected manifest** per tenant, keeping in mind:

- Index/query counts depend on accurate predicates and index state.
- Backup/restore windows naturally create count differences relative to live clusters.
- TTL, deletes, rebalance, and backup consistency mean “exact count match” is not a universal pass criterion.
- Counts cannot detect wrong monetary types, swapped tenant IDs, or corrupted fields.
- Several canary documents must be read **by key** with specific field assertions.
- For large datasets, use controlled sampling—never `findAll()` that blows heap.

A report combining **counts + sentinel keys + domain invariants + index tests** is far stronger than any single metric.

## 33. Checking CAS, TTL, and Security Metadata After Restore

For the canary set:

| Component | Reasonable Expectation |
| --- | --- |
| Document key | Right collection and ID |
| Body fields | Right schema aliases/types and business values |
| CAS | Non-zero current CAS for optimistic locking; **never require matching source CAS** |
| Expiry | Matches target retention/security policy |
| `_class`/type alias | Present for converters/repository queries per config |
| `SchemaVersion` | Supported by current application image |
| Encryption envelope | Decryptable using authorized keys |
| Tenant authorization | Cross-tenant reads blocked per app policy |
| Collection `maxExpiry` | Does not truncate or extend lifespan unintentionally |
| Document type/flags | JSON objects recognized properly; raw binaries not treated as JSON |

**Never rewrite/touch every document just to mint fresh CAS values.** Only execute mutations under an approved migration/repair plan with idempotency and a pre-change target backup.

## 34. Verifying Repository Queries and Type Discriminators

A test calling only `findById(id)` can pass while generated Repository queries return empty if:

- The Spring type hint `_class`/type alias changed or source docs lacked it.
- `@Field("product_name")` was renamed while legacy queries still target the old alias.
- V1 entity subtypes/enums/`Instant` formats are incompatible with the new class.
- GSIs are unbuilt or Query Service lacks permissions.
- Target keyspace mapping was wrong after `--map-data`.
- Derived queries/DTO projections lack metadata needed by converters.

If the app declares:

~~~java
public interface ProductRepository
        extends CouchbaseRepository<ProductEntity, String> {
    List<ProductEntity> findByTenantId(String tenantId);
}
~~~

tests must invoke both `findById` and `findByTenantId` with a verified tenant, checking shape, ordering if applicable, and that no IDs belong to other tenants.

**KV body existence does not prove all Spring Data derived queries or projections work.**

## 35. Configuring Spring Boot to Read Only the DR Target

Illustrative DR-only profile:

~~~yaml
spring:
  couchbase:
    connection-string: "${DR_COUCHBASE_CONNECTION_STRING}"
    username: "${DR_COUCHBASE_USERNAME}"
    password: "${DR_COUCHBASE_PASSWORD}"
  data:
    couchbase:
      bucket-name: "shop_dr"

app:
  outbound:
    kafka-enabled: false
    webhook-enabled: false
    payment-capture-enabled: false
  scheduled-jobs-enabled: false
~~~

`app.*` are **application-defined properties** requiring real code guarding those jobs/clients. YAML alone does not automatically disable Eventing functions, Kafka connectors, or external HTTP calls at Server/runtime level.

Before testing:

1. Verify connection string and bucket point strictly to DR; ideally enforce network isolation blocking production.
2. Give the DR service account read RBAC on needed collections—not Full Admin.
3. Block all outbound payments, webhooks, emails, and broker consumers; mock integrations.
4. Prevent scheduled jobs from auto-running or mutating data on context start.
5. Deploy an app image/schema converter compatible with the backup or supporting V1/V2 readers.
6. Never write raw documents or PII into logs/test output.
7. Make test runners fail closed on wrong keyspace, credentials, or tenant.

## 36. Schema Evolution Can Leave an “Intact” Backup Unreadable by the App

A backup may contain:

~~~json
{
  "schemaVersion": 1,
  "product_name": "Coffee",
  "priceCents": 145000
}
~~~

while the new app only understands:

~~~json
{
  "schemaVersion": 2,
  "name": "Coffee",
  "priceMinorUnits": 145000,
  "currency": "VND"
}
~~~

When restoring:

- Inventory schema versions via sampling/manifests.
- Identify which app image/converter can read each version.
- If migration is required, run a **versioned, idempotent, checkpointed** migration in an isolated target.
- Never silently reinterpret `priceCents`/`priceMinorUnits`, currency exponents, or date timezones via implicit casts.
- Run readback tests before and after migration to separate restore bugs from upgrade bugs.
- Preserve `@Version`/CAS, TTL, and field mappings when rewriting.
- Never roll out a new app version before backward-compatible readers or migration plans exist.
- Test derived queries and `_class` type discriminators—not just JSON parsing.

## 37. Bounded Reactive Readback for Multiple Sentinel Keys

Test helper (add Reactor/SDK imports per project):

~~~java
public record ReadbackOutcome(
        String id, boolean success, String reason) {}

public Flux<ReadbackOutcome> checkSentinels(
        com.couchbase.client.java.Collection products,
        List<String> ids,
        String expectedTenant) {

    return Flux.fromIterable(ids)
            .flatMapSequential(id ->
                    products.reactive().get(id)
                            .map(result -> {
                                JsonObject body =
                                        result.contentAsObject();
                                boolean valid =
                                        expectedTenant.equals(
                                                body.getString("tenantId"))
                                        && result.cas() != 0L;

                                return new ReadbackOutcome(
                                        id,
                                        valid,
                                        valid ? "OK" : "INVALID_SCHEMA");
                            })
                            .onErrorResume(error ->
                                    Mono.just(new ReadbackOutcome(
                                            id,
                                            false,
                                            error.getClass().getSimpleName()))),
                    8);
}
~~~

This is a **read-only KV** example and does not check every domain field. The test runner must fail overall if any outcome has `success=false`. Never swallow exceptions into “success” items or `Mono.empty()`. `flatMapSequential(..., 8)` bounds concurrent GETs within one subscription—it is not a system-wide concurrency cap. Use only on small canary sets, never `collectList()` over millions of IDs.

CAS differing from source after restore is valid; a `!= 0` check alone is not proof of domain consistency. Avoid logging sensitive document IDs and raw JSON PII.

## 38. Search, Analytics, Eventing, and CDC Require Separate Verification

| System | Possible Post-Restore State | What to Test |
| --- | --- | --- |
| KV | Documents present | Keys, schemas, CAS, expiry |
| SQL++/GSI | Index definitions present yet unbuilt | `EXPLAIN`, index states, critical queries |
| Search/FTS | Definitions/aliases present, index data not ingested | Search hits, tenant filters, live KV hydrate |
| Analytics | Datasets/links/ingestion not ready | Aggregates + freshness SLO |
| Eventing | Functions restored/active unexpectedly | Disable side effects in DR |
| XDCR | Replication direction/targets differ from primary | Prevent accidental reverse replication into prod |
| Kafka/DCP | Broker offsets/checkpoints sit outside bucket backup | Keep consumers paused until reconciliation |
| Caches/projections | Can rebuild from authoritative data | Invalidation/recomputation procedure |

A Search hit does not prove current document price or access rights; hydrate via KV and authorize when needed. Analytics has ingestion lag; do not demand instant synchronous consistency with Query Service if the design does not support it.

## 39. Outbox, Inbox, and External Systems Do Not Roll Back with Backups

Timeline:

~~~text
09:00  Backup: Order=PENDING, no outbox OrderPaid yet
09:20  Payment CAPTURED, Order=PAID, outbox OrderPaid committed
09:25  Kafka consumer creates Invoice outside source Couchbase
09:40  Cluster fails; restored to 09:00 snapshot
~~~

The restored database does not know payment/invoicing occurred after 09:00. You must:

1. Block outbox relays, Kafka consumers, Eventing, and payment jobs during restore.
2. Reconcile payment provider/ledger/broker evidence against Orders/receipts/outboxes.
3. If an event was already sent while outbox shows `PENDING`, replay only with **the exact same `eventId`** into idempotent consumers.
4. If inbox receipts were lost, pull evidence from consumer ledgers before reapplying.
5. Never assign a new `eventId` to the same logical business command.
6. Quarantine unclear outcomes instead of blindly refunding or recharging.
7. If backup rollback skewed many documents, run a peer-reviewed reconciliation script/service.
8. Require explicit sign-off for mass replays carrying external side effects.

**Restoring Couchbase does not undo a captured payment or an already-sent email.**

## 40. Business Reconciliation Must Use Independent Sources

| Invariant | Source of Truth | When Skewed |
| --- | --- | --- |
| `PAID` order has confirmed payment | Payment provider/ledger | Reconcile / manual review |
| One payment never spawns 2 invoices | Invoice ledger | Deduplicate / compensate per policy |
| Stock reservations valid | Inventory ledger | Recalculate / manual check |
| `OrderPaid` preserves event identity | Event archive / Kafka metadata | Re-publish exact event ID if safe |
| Inbox receipt reflects side effect | Consumer database/ledger | Rebuild receipt or quarantine |
| Revoked sessions stay inactive | Auth/revocation source | Rotate/revoke sessions |
| Product prices/currencies valid | Catalog audit | Versioned correction |

Example report:

~~~json
{
  "orderId": "1001",
  "backupStatus": "PENDING",
  "paymentStatus": "CAPTURED",
  "invoiceStatus": "ISSUED",
  "risk": "RESTORE_BEHIND_EXTERNAL_EFFECT",
  "recommendation": "RECONCILE_BEFORE_REPLAY"
}
~~~

`recommendation` is an **advisory field**, not a command that auto-calls external APIs.

## 41. Capella Cluster Snapshots Have Specific Limits and Risks

Capella offers **Cloud Snapshot cluster backups** alongside bucket backups:

- Cluster snapshots capture the whole cluster/buckets via cloud provider services; each backup is an independent logical recovery unit.
- Unlike bucket backup full/incremental cycles, cluster snapshots **cannot be downloaded** for use with `cbbackupmgr`.
- Cluster snapshots can restore indexes too and cut RTO, yet still require Spring Data readback and authorization tests.
- Memory Only bucket data is excluded from cluster snapshots.
- Cross-cluster restores, cross-region copies, and version compatibility depend on deployment/cloud/Server version.
- CMEK/KMS key IDs must be retained; deleting a key renders backups undecryptable.

**Warning from Capella docs:** when restoring a cluster snapshot, **existing data on the target cluster is destroyed** and the cluster is unavailable during restore. Cluster access credentials and allowlisted IPs may be wiped—keep a secure inventory and recreate them before bringing apps back. Never run an in-place cluster snapshot restore as a “harmless test”.

## 42. Four Tiers of Recovery Acceptance

~~~text
Tier A: Valid Archive
  |
  +-- Backup COMPLETE
  +-- Full/incremental chain intact
  +-- Archive readable; checksum/keys valid
  |
Tier B: Valid Couchbase KV
  |
  +-- Right bucket/scope/collection
  +-- Sentinel GET, schema, expiry, CAS
  +-- Per-tenant counts/samples within expectations
  |
Tier C: Application Readable
  |
  +-- Spring Repository/Template mapping
  +-- SQL++ indexes/queries
  +-- Search/Analytics if critical
  +-- RBAC, encryption keys
  |
Tier D: Business & Cutover
  |
  +-- Payment/invoice/outbox/inbox reconciliation
  +-- Zero unapproved side-effect replays
  +-- SLOs/readiness met
  +-- Owner/SRE/Business sign-off
~~~

Never open traffic automatically just because `cbbackupmgr restore` exited 0. If any tier fails, report **partial recovery** and block at-risk features or switch to a pre-designed degraded plan.

## 43. Integration and Fault-Injection Tests

| Test Case | Expected Behavior |
| --- | --- |
| Complete full+incremental chain | Restores exact checkpoint and collections |
| Missing incremental base | Never reports recovery PASS |
| Partial backup | Blocks/promotes per policy, flags missing data |
| Checksum corruption | Fails closed; never bypass with `--continue-on-cs-failure` |
| Wrong decryption key | Fails safely and alerts |
| Target wrong bucket `--map-data` | Canaries not found; traffic stays closed |
| Same scope/collection name, different IDs | Controlled mapping, never silent overwrites |
| Source TTL differs from target `maxExpiry` | Readback catches altered lifespan |
| Expired sessions/tokens | Never resurrected as active |
| Source CAS differs from target | App uses current CAS rather than stale tokens |
| Missing `_class` / bad converter | KV passes while Repository test fails |
| GSI definitions not `BUILD` yet | SQL++ smoke test fails acceptance |
| FTS not ingested yet | Search not considered ready |
| New Spring image cannot read V1 schema | Tested migration/fallback handles it |
| Outbox already sent yet restored as `PENDING` | Replay exact `eventId`, zero duplicate business effects |
| External payment newer than backup | Reconciled, never double-captured |
| DR user RBAC missing permissions | Caught via app credentials, not just admin |
| Wrong restore credentials/network | Halts without leaking secrets |
| In-place cluster snapshot over live target data | Blocked by approvals and target isolation |
| Restore under near-production load | RTO/SLO/heap/Index build measured |

Run destructive tests only on **disposable test/DR clusters**, never on production without change control.

## 44. Step-by-Step Recovery Runbook

**Phase A — Triage and Evidence Preservation**

1. Classify incident type: node failover, logical deletion, ransomware, cluster loss, data corruption, or bad schema rollout.
2. Pause writers/relays that could worsen damage if business permits.
3. Preserve logs, backup inventory, transaction IDs, and broker/payment evidence.
4. Assign incident commander and coordination channels.
5. Determine recoverable RPO point and remaining RTO.

**Phase B — Preparation**

1. Select archive/repository/recovery point from `cbbackupmgr info` or Capella UI.
2. Verify complete backup chain, storage integrity, encryption keys, and tool/Server versions.
3. Provision an isolated target cluster/bucket with capacity and network/TLS setup.
4. Block external side effects and unintended reverse replication.
5. Prepare expected collections manifest, sentinel keys, query/index definitions, and compatible app image.
6. Obtain target restore approval and rollback plan.

**Phase C — Technical Restore**

1. Run restore using the proper CLI command or Capella workflow.
2. Verify output: received, errors, skipped, partial, warnings.
3. Verify bucket/scope/collection, `maxTTL`, and RBAC/security settings.
4. Rebuild/initialize required indexes and Search/Analytics/Query metadata.
5. Run schema/conversion migration if needed, with checkpoints.

**Phase D — Readback and Reconciliation**

1. Run SDK KV sentinel GETs + CAS/expiry/JSON field checks.
2. Run Spring Repository/Template tests using DR app credentials.
3. Run critical SQL++ queries and verify index readiness and latency.
4. Verify Search/Analytics if part of critical workflows.
5. Compare counts, source manifest, business invariants, and tenant authorization.
6. Reconcile Orders/payments/invoices/outbox/inbox against external evidence.
7. Quarantine workflows with uncertain outcomes.

**Phase E — Controlled Cutover**

1. Confirm achieved RPO, elapsed RTO, and accepted data loss.
2. Obtain SRE/DBA/application owner/business owner sign-off.
3. Update routing/secrets/credentials/TLS per change plan.
4. Ramp traffic gradually with readiness, circuit breakers, and rate limiters.
5. Re-enable background jobs/consumers/relays after reconciliation.
6. Monitor p95/p99, CAS conflicts, Query failures, duplicate events, and backlogs.
7. Keep a rollback/forward-fix plan ready if app errors surface.

## 45. Observability for Backup and Restore

The metrics below are **application/operations recommendations**, not claims that the SDK emits them automatically:

| Metric | Meaning |
| --- | --- |
| `backup_last_success_age_seconds` | Age of the most recent recoverable point |
| `backup_job_failures_total` | Count of failed backup jobs |
| `backup_partial_count` | Incomplete backups missing data |
| `backup_bytes_total` | Bytes backed up |
| `backup_repository_size_bytes` | Capacity/quota/retention consumption |
| `backup_integrity_check_success` | Checksum/manifest verification status |
| `restore_elapsed_seconds` | Restore duration |
| `restore_items_skipped_total` | Items skipped due to conflicts/expiry/filters |
| `restore_index_build_seconds` | Time spent rebuilding GSI/Search |
| `restore_application_readback_failures` | DTO/entity/query readback errors |
| `restore_business_reconciliation_gaps` | Unmatched business invariants |
| `rpo_achieved_seconds` | Measured RPO at recovery point |
| `rto_achieved_seconds` | Elapsed time until acceptance/cutover |
| `dr_drill_success` | End-to-end drill outcome |

Do not alert solely when backup jobs exit non-zero: alert when **the newest usable backup age** exceeds RPO, when backups are partial, when archives near capacity, or when the last restore/readback drill is overdue.

Never put document IDs, user emails, `paymentId`, or secrets into high-cardinality metric labels. Keep per-key details only in access-controlled, redacted audit reports.

## 46. Cutover and “Write Locking” Must Be Explicit Policies

Switching from a failed cluster to a DR target requires an explicit owner-decided cutover point:

~~~text
Old primary unavailable / quiesced
         |
Choose restore/recovery point
         |
Restore DR target
         |
Readback + reconciliation + sign-off
         |
Switch application config/routing
         |
Gradually enable traffic
         |
Enable workers, brokers, relays safely
         |
Monitor; prevent split-brain writers
~~~

Risks:

- Old primary comes back and **also accepts writes**: split-brain.
- Old-environment broker consumers keep writing to the new target with wrong versions.
- Stale caches hold pre-restore prices or session states.
- XDCR pushes older documents backward after role reversal.
- Pre-incident JWTs/sessions are accepted because revocation records were lost.
- Writers send stale source CAS values when the target holds new CAS tokens.
- GSI/Search/Analytics have not caught up while full traffic opens.

Enforce a **single-writer** policy, fencing/leases/credential/network isolation, cache invalidation, version/ETag refreshes, and controlled job re-enablement. Never claim a DNS flip alone solves all of these.

## 47. Measuring Real RPO and RTO via DR Drills

Example drill report:

~~~text
Incident simulation at:       13:40
Latest usable recovery point: 13:30
Restore target ready:         14:04
Spring Data readback pass:    14:12
Business reconciliation pass: 14:25
Traffic cutover pass:         14:32

Observed data recovery gap:   10 minutes
Observed end-to-end downtime: 52 minutes
~~~

This illustrates how to record timings; never pass fabricated measurements as real production numbers.

If the target is `RPO <= 15 minutes` and `RTO <= 45 minutes`, this example meets RPO yet **misses RTO**, even though `cbbackupmgr restore` finished by 14:04. Optimize the measured bottleneck: data transfer, GSI rebuilds, RBAC, app schema compatibility, or reconciliation.

Drills should cover:

- Full backups and long incremental chains.
- Archives in remote storage/regions (if required by DR design).
- Production-like cluster/bucket sizes.
- Restoring backups using rotated KMS keys.
- Coexisting V1/V2 schemas.
- Index rebuilds and Query p99.
- Outbox/inbox events, TTL/CAS, and tenant security.
- Unexpected skipped/conflicted docs.
- App/worker restarts, readiness, and traffic cutover.
- Formal business-recovery sign-off.

## 48. Checklist Before Claiming “We Have Backups”

### Archive and Security

- [ ] Business-approved RPO/RTO targets exist.
- [ ] Backup schedule and retention satisfy those targets.
- [ ] Complete backup chains with no unknown partials.
- [ ] Archives protected off-site/immutably per policy.
- [ ] Checksums, encryption keys, truststores, and permissions verified.
- [ ] Tool/Server versions compatible; edition/options checked.
- [ ] Manifest lists all buckets/scopes/collections/indexes to protect.
- [ ] Separate documentation for secrets/IAM/cluster configs excluded from backups.

### Restore and Application

- [ ] Isolated DR target verified not to emit external side effects.
- [ ] Restore commands, recovery-point selection, and `--map-data` reviewed.
- [ ] No reckless `--force-updates` or blanket TTL overrides.
- [ ] `maxExpiry`/TTL and expired sessions comply with policy.
- [ ] CAS/`@Version` use post-restore current state.
- [ ] GSI/FTS/Analytics/Eventing readiness verified per workload.
- [ ] Spring Repository/Template and SDK KV readback tests both PASS.
- [ ] SQL++ queries, DTOs, `schemaVersion`, and custom converters read cleanly.
- [ ] Tenant isolation, RBAC, encryption, and PII protection verified.
- [ ] Sentinel canaries, aggregate counts, and domain invariants evidenced.

### Business and Operations

- [ ] Outbox/inbox/broker/payment reconciliation completed or exceptions quarantined.
- [ ] No split-brain writers or unintended XDCR/CDC replays.
- [ ] Clear sign-off, cutover, and rollback criteria exist.
- [ ] RPO/RTO measured via live drills, not just estimated.
- [ ] Alerts configured for backup age, partials, integrity, and readback failures.
- [ ] Clear ownership, on-call rotation, runbook, and next drill date scheduled.

## 49. Hands-On Exercises and Self-Check

### Exercise A — Inventory-Backed Backup

1. On a test Couchbase cluster, create `shop.catalog.products` and `shop.sales.orders`.
2. Create at least 20 documents with varied schema versions/`@Field`/TTLs.
3. Create GSIs for queries by tenant and status.
4. Use `cbbackupmgr config` to initialize a repository in an **isolated** archive.
5. Run a backup, update several records, and run an incremental backup.
6. Use `cbbackupmgr info` to record backups, full/incremental types, and completeness.
7. Write a manifest listing sentinel keys, expected schemas, and the selected recovery point.
8. Measure backup duration, storage size, and backup age.

### Exercise B — Restore and Readback

1. Create DR target bucket `shop_dr` on a separate test cluster.
2. Restore the manifest's exact recovery point using proper mapping.
3. Verify live vs. expired TTL documents against source/target `maxExpiry`.
4. Use SDK GET to read at least 5 sentinel keys; verify CAS/expiry/JSON.
5. Run `ProductRepository.findById` with Spring bucket config pointing to `shop_dr`.
6. Test derived queries by `@Field` and tenant filters.
7. Inspect GSI index states; rebuild if needed; run `EXPLAIN`.
8. Compare counts, types, nullable fields, and currency/date conversions against the manifest.
9. Record a PASS/FAIL report—not just “command succeeded”.

### Exercise C — Failures and Reconciliation

1. Test restoring with a missing incremental base (test env only).
2. Use a wrong KMS/secret to verify the backup cannot be decrypted.
3. Test `schemaVersion` V1 data when the reader only supports V2.
4. Demonstrate the difference between source CAS and current target CAS.
5. Simulate a session revoked/expired before the incident.
6. Simulate payment capture and invoicing occurring **after the backup timestamp**.
7. Produce a reconciliation report without auto-recharging.
8. Test outbox/inbox replay with the exact `eventId` and idempotent consumers.
9. If you have a Capella test workspace, compare bucket backups vs. cluster snapshots and target restore rules.
10. Measure full end-to-end RPO/RTO until the application reads data accurately.

### Self-Check Questions

1. What does a successful backup job prove, and what does it not prove?
2. How do RPO and RTO differ in start and end boundaries?
3. Why does replication not replace backups?
4. How do `cbbackupmgr` archives, repositories, full backups, and incrementals differ?
5. Why must two backup clients never touch the same archive concurrently?
6. Why can a backup be consistent per item yet inconsistent between Order and outbox?
7. Does `cbbackupmgr info` prove Spring entity mapping works?
8. Why is the `--force-updates` restore option dangerous?
9. Why must `--map-data` across buckets/scopes/collections be controlled?
10. How can TTL/`maxExpiry` cause restored sessions to vanish or resurrect?
11. Must post-restore CAS match source CAS?
12. When do `@Version`/`_class`/`@Field` cause readback failures?
13. If KV GET works while SQL++ returns 0 rows, what are the possible causes?
14. Does restoring index definitions prove indexes are `BUILD`ed?
15. How do Search/Analytics readbacks differ from KV readbacks?
16. Why must decryption keys and credentials be backed up outside the data backup?
17. How do Capella cluster snapshots differ from bucket backups in scope and restore semantics?
18. Why does a Capella cluster snapshot restore require special approval?
19. If a payment already captured after the backup point, should it be captured again?
20. What roles do inbox receipts and outbox events play after restore?
21. How do sentinel canaries and business reconciliation complement `COUNT`?
22. When should traffic stay blocked even after the restore CLI succeeds?
23. Which metrics confirm actual RPO/RTO achievement?
24. How do split-brain writers occur during cutover?
25. Why must DR drills include Spring Data Repository queries?
26. Which sign-offs are needed before re-enabling consumers and relays?

## 50. Official Documentation and Version Constraints

- [Couchbase Server — cbbackupmgr](https://docs.couchbase.com/server/current/backup-restore/enterprise-backup-restore.html): scope, incremental strategy, and compatibility.
- [Couchbase Server — cbbackupmgr config](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-config.html): archive/repository config, scope, and flags.
- [Couchbase Server — cbbackupmgr backup](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-backup.html): backup jobs, partial/resume/purge, and constraints.
- [Couchbase Server — cbbackupmgr restore](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-restore.html): restore ranges, `--map-data`, `--force-updates`, TTL, GSI rebuilds, and conflict resolution.
- [Couchbase Server — cbbackupmgr info](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-info.html): archive inventory and backup metadata.
- [Couchbase Server — cbbackupmgr tutorial](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-tutorial.html): full/incremental examples and reading `info`.
- [Couchbase Server — backup strategies](https://docs.couchbase.com/server/current/backup-restore/cbbackupmgr-strategies.html): periodic merges and retention patterns.
- [Couchbase Capella — Bucket backups](https://docs.couchbase.com/cloud/clusters/backup-restore.html): scheduled/on-demand backups, incremental cycles, consistency limitations, and download checksums.
- [Couchbase Capella — Cluster backups](https://docs.couchbase.com/cloud/clusters/cloud-snapshots.html): Cloud Snapshots, CMEK, destructive restores, and access configuration.
- [Couchbase Capella — CLI backup/restore](https://docs.couchbase.com/cloud/clusters/cli-backup-restore.html): restrictions when using `cbbackupmgr` with Capella.
- [Couchbase Java SDK — KV Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): `GetResult`, CAS, and expiry metadata.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): Query Service, scan consistency, and query metadata.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Field`, `@Version`, converters, and type metadata.
- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): `findById`/derived queries and entity mapping.
- [Spring Data Couchbase — Template](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): low-level data access with converters.
- [Spring Boot — Couchbase configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html): app connection, bucket, and auto-configuration.

**Version and deployment dependencies:** Backup/restore tools, Capella tier, edition, encryption, Server version, and `cbbackupmgr` flags must be verified against your exact environment before running. Java SDK/Spring Data converter behavior, source type keys, `@Expiry`, Query index builds, and Eventing/Analytics recovery steps also depend on actual configuration. Snippets are **learning materials**, not production-executed commands. Compiling examples, verifying domain invariants, and full Content QA belong to the subsequent technical review step.

> **Remember:** **Having a backup does not equal recoverability.** Pick the right recovery point per RPO, restore safely into an isolated target, verify integrity and bucket/scope/collection structure, read back with **SDK KV + Spring Repository/Template + SQL++**, verify TTL/CAS/schemas/indexes, reconcile all external side effects, and only then open traffic. Success means **data reads accurately and the business continues safely**, not a log line saying “Restore completed successfully”.
