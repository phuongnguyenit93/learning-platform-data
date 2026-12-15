# Verifying Encrypted Coverage

## 1. Goal: Proving Data Is Encrypted Everywhere It Belongs

**Encrypted coverage** measures the extent to which **assets and data flows requiring encryption are actually protected by appropriate cryptographic mechanisms**, backed by reliable configurations, key permissions, and verification evidence. The goal goes beyond asking "is encryption turned on?", verifying **which data, which copies, where, when, across which trust boundaries, under which keys and permissions**, alongside unresolved gaps.

A bucket with default encryption enabled yet holding legacy exports created before the policy, a database running TDE while the app logs full payloads, or an API using HTTPS yet sending data to the wrong partner all demand examining **coverage** carefully. Encrypting one layer does not mean **the entire pipeline and all copies** are protected.

The lesson **"Verifying encrypted coverage"** belongs to the **Encryption** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides classification and minimization policies from inventories and sensitivity labels to processing purposes and sharing scopes; applying masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data across the lifecycle. This lesson places encryption in that holistic system: **if a copy isn't needed, avoid creating it; when retention or transit is needed, pick fitting controls and prove they work**.

**Opening scenario:** a company reports "100% of customer data is encrypted" because the production database enables encryption at rest. Upon inventorying, Security uncovers CSV exports on employee laptops, DLQs holding full messages, AI prompts logged to APM, legacy snapshots with unknown key owners, internal endpoints skipping mandatory TLS, and a vector index in a test environment. The 100% claim may hold **within the production database**, yet **fails for customer data overall**.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **encryption enabled, encryption applied, encryption verified, coverage, and control effectiveness**.
2. Define **inventory denominators** by record class, sensitive data, environment, processing zone, storage point, and transit flow.
3. Connect **classification labels, categories, purposes, data minimization, and encryption requirements** without deriving retention durations directly from labels.
4. Gather evidence from **configurations, inventories, KMS/IAM, storage/object versions, network/runtimes, and tests**.
5. Compute **qualified coverage** across assets, flows, copies, and risk tiers; honestly report `UNKNOWN`, `EXCEPTION`, and `NOT_APPLICABLE`.
6. Assess databases, objects, backups, caches, queues, logs, AI/RAG, file exports, client/offline stores, and partners.
7. Build policy-as-code, scanner pseudocode, negative test matrices, gap remediation plans, and audit evidence.
8. Avoid false claims like "TLS is end-to-end," "at-rest encryption prevents leaks," or "key rotation re-encrypts all old copies."

## 2. Nature of Coverage: Scope, Requirements, and Evidence

Coverage is a **scoped conclusion**, not a global boolean. Separate:

| Term | Meaning | Why Insufficient Alone? |
| --- | --- | --- |
| **Declared encryption** | Docs/owners claim encryption is used | May miss implementation, wrong assets, or misconfigurations |
| **Configured encryption** | Platform sets encryption flags/policies | May apply only to new objects or single storage tiers |
| **Applied encryption** | Specific assets are actually encrypted | Leaves keys, decrypt rights, or copies unverified |
| **Verified encryption** | Evidence confirms algorithm/storage/transit meets requirements | Alternate plaintext leak paths may persist |
| **Protected data flow** | Sources, channels, endpoints, identities, and purposes align | Recipients post-decryption may misuse data |
| **Effective confidentiality** | Unauthorized access is bounded under threat models | Never proven by a bare `encrypted=true` statement |

### 2.1. Coverage Does Not Equal Effectiveness

An encrypted disk resists offline drive theft yet **does not stop running applications** from serving plaintext to unauthorized API callers. An object with server-side encryption can still be downloaded via leaked signed URLs. Therefore, encrypted coverage reports must sit alongside **authorization, key separation, minimization, and data lifecycles**.

### 2.2. Units of Analysis

Do not measure merely "how many systems have encryption on." Evaluate:
- **Asset/record class:** data types with purposes, labels, owners, and retention.
- **Storage instance/copy:** DBs, objects, files, caches, logs, replicas, snapshots, indexes.
- **Flow/edge:** specific transit hop between two principals/endpoints, protocol, termination point.
- **Field/content:** sensitive fields inside records or mixed-content documents.
- **Key domain:** asset set protected by actual keys/permissions.
- **Time window:** when policies and configurations held true.

A report stating "80/100 databases" can overlook 2,000 buckets, 30 queues, and temp exports. Denominators must match the **declared scope**, noting missing gaps.

## 3. Data Classification Sets Requirements; It Does Not Enable Encryption

An illustrative taxonomy uses `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED`. Tags like `personal_contact`, `identity_document`, `financial_record`, `authentication_secret`, `health_context`, and `derived_sensitive` add category-specific needs. No universal standard dictates "label X equals exact bit counts or exact retention years."

| Label/Category | Illustrative Audit Check | Mistakes to Avoid |
| --- | --- | --- |
| **Published PUBLIC** | Integrity, provenance, protection of originals/drafts; infra encryption per policy | Assuming all source/draft copies are public |
| **INTERNAL** | Environment-fitting storage and channel encryption, IAM | External TLS only while running internal HTTP |
| **CONFIDENTIAL / personal_contact** | At-rest/in-transit, purpose-scoped decrypt, copy inventory | Assuming DB TDE protects exported CSVs |
| **CONFIDENTIAL / financial_record** | Keys/domains, integrity, auditing, export/backup controls | Reading all transactions merely because service holds keys |
| **RESTRICTED / identity_document** | Verify key custody, isolation, plaintext spots, OCR/preview derivatives | Encrypting raw photos while logging transcripts |
| **RESTRICTED / authentication_secret** | Secret manager/credential controls; keep out of logs, AI, routine events | Encrypting hardcoded secrets decryptable by every workload |
| **UNKNOWN/REVIEW_REQUIRED** | Cautious provisional protection; avoid broad grants | Treating unverified labels as INTERNAL/PUBLIC |

**Same-labeled assets can differ** by tenant, purpose, external sharing, retention, and system threats. A `CONFIDENTIAL` label flag on a file proves neither encryption nor proper recipient decryption controls.

### 3.1. Retention Is an Independent Decision

A transient RESTRICTED object and an obligated CONFIDENTIAL record follow distinct retention timelines. Encrypted coverage evaluates **protection status during storage/transit**; retention decides **whether to keep holding data**. Never retain data indefinitely "because it's encrypted," and never delete obligated records merely to inflate coverage ratios.

### 3.2. Data Minimization Shrinks the Verification Surface

If an event needs only delivery status, omit phone numbers from payloads. Dropping excess data **cuts copies needing encryption, decrypt rights, and exposure surface**. Copy deletion must be justified and verified; never **hide surviving assets** from inventories to inflate coverage scores.

## 4. Inventorying Sources and Copies Before Calculating Ratios

An encrypted coverage audit begins with a **data map** and asset inventory—capturing locations rarely drawn on primary DB diagrams.

| Category | Locations Potentially Holding Data | Checks Needed |
| --- | --- | --- |
| **Source data** | Relational DBs, NoSQL, file shares, object stores | Encryption per resource/table/object/volume, key owners |
| **Synchronous copies** | Replicas, CDC, read models, ETL staging | Transit and destination storage encryption |
| **Asynchronous copies** | Brokers, retries, DLQs, outboxes, stream state | Broker/consumer encryption, payloads/headers/keys |
| **Query accelerators** | Redis, CDNs, browser caches, search indexes | Post-decrypt plaintext, tenant scoping, TTLs |
| **Observability** | HTTP logs, traces, APMs, error trackers, session replay | Raw payload/token capture? Log stores and agents |
| **Derived documents** | Thumbnails, OCR, transcripts, previews, redacted files | Actual labels and per-copy encryption |
| **AI/RAG** | Prompts, responses, embeddings, vector indexes, memory, feedback | Raw PII presence, retention, providers, retrieval rights |
| **Analytics** | Warehouses, BI extracts, query result caches, notebooks | Data movement, export files, key domains |
| **Communications** | Email attachments, downloads, shared links, SFTP | Destinations, plaintext downloadability, rights/expiry |
| **Recovery** | Snapshots, backups, archives, tapes, cross-region replicas | Key versions, vaults/regions, restore permissions |
| **Testing** | Dev/staging, CI artifacts, test fixtures, debug bundles | Cloned production PII vs. synthetic data |
| **Endpoints** | Mobile/offline apps, laptops, local SQLite, downloaded PDFs | Device at-rest, permissions, revocability |
| **Third parties** | SaaS, payment/carrier vendors, AI providers, external analytics | Fields sent, processing locations, contracts, evidence, limits |

### 4.1. Do Not Just Ask Owners "Is Encryption On?"

Combine discovery sources:
1. **Inventories/catalogs** from data owners/stewards with purposes/labels.
2. **Cloud/infra discovery** across all accounts, subscriptions, regions, and environments in scope.
3. **IaC/configurations** for DBs, buckets, brokers, CDNs, backups, KMS.
4. **Data flows** across APIs/events/SDKs, service dependencies, connectors, pipelines.
5. **Controlled DLP/scanning/sampling** spotting sensitive data in overlooked stores.
6. **Runtime telemetry** and policy enforcement logs with minimized payloads.
7. **Partner reviews** and evidence for external copies.

Never scan raw sensitive data into an unprotected central scanner; discovery tools carry their own purposes, permissions, and retention.

### 4.2. Report Incomplete Inventories Honestly

If a SaaS app, legacy archive, or offline device remains unscanned, mark **`UNKNOWN` / `NOT_ASSESSED`**—never **`ENCRYPTED`**. Record owners, missing spots, review deadlines, risks, and evidence plans. Uninventoried data is still data.

## 5. Defining Coverage Requirements per Asset and Flow

Before measuring, define **control requirements**. You cannot measure coverage without specifying which assets **must** enforce at-rest, transit, application-level, or key-isolation encryption.

A control record needs:
- **Control ID/version:** e.g., `REST-ENC`, `TRANSIT-TLS`, `RESTRICTED-KEY-ISOLATION`, `BACKUP-RECOVERY-KEY`.
- **Applicability:** asset class, label/category, purpose, environment, trust boundary.
- **Expected configuration:** crypto profiles/managed keys, endpoint TLS policies, key domains/grants.
- **Evidence requirements:** types, freshness, sources, test conditions.
- **Owners:** accountable asset owner and technical implementer.
- **Severity/SLA:** risk-justified remediation priority.
- **Approved exception process:** scope, expiration, compensating controls, approvers.

### 5.1. Meaningful Conclusion States

| Status | Meaning |
| --- | --- |
| **VERIFIED_ENCRYPTED** | Valid evidence confirms compliance with rules and scope at inspection time |
| **CONFIGURED_UNVERIFIED** | Configuration looks right, yet instances/data flows remain unverified |
| **NOT_ENCRYPTED** | Evidence shows required encryption is missing |
| **MISCONFIGURED** | Encryption active yet wrong profile, key, scope, or conditions |
| **UNKNOWN** | Insufficient observation or expired evidence |
| **NOT_APPLICABLE** | Justified reason why the control does not apply to this asset/flow |
| **EXCEPTION_ACTIVE** | Unresolved gap covered by time-bound approved exception |
| **REMEDIATION_PENDING** | Gap identified with active fix planned, not yet compliant |

**`EXCEPTION_ACTIVE`** must never count as `VERIFIED`. **`CONFIGURED_UNVERIFIED`** must never inflate to `VERIFIED` from a green dashboard icon. **`NOT_APPLICABLE`** needs documented justification and an owner, never serving as an escape hatch for hard controls.

### 5.2. Example Purpose-Based Rule

Asset **`shipment.contact`** (`CONFIDENTIAL` / `personal_contact`): encrypted at rest in source store, encrypted at rest in caches if raw contact caches remain needed, encrypted in transit to delivery service, tenant-restricted keys/decrypt rights, zero raw copies in logs, and excluded from BI. A rule may mandate **zero raw contact caching**; if verified absent, it needs no "cache encrypted" check, yet requires evidence proving no cache is created.

## 6. Evidence: Moving from Claims to Runtime Verification

Different evidence carries different assurance levels.

| Evidence Type | Example | Value and Limitations |
| --- | --- | --- |
| **Owner attestation** | Owner confirms encrypted storage | Helpful yet not independent |
| **Design/IaC review** | Templates specify encryption | Misses runtime drift or pre-existing resources |
| **Control plane inventory** | API states of buckets/DBs/volumes | Stronger; still verify scopes/versions and permissions |
| **Object/record sampling** | Live object/version metadata | Catches old unencrypted versions; sampling isn't exhaustive |
| **KMS/IAM policy evidence** | Grants, key states, versions, access logs | Does not replace app-level authorization |
| **Network config/tests** | TLS policies, cert checks, handshakes | Proves only tested paths/endpoints |
| **Runtime negative tests** | Reject plaintext ports, wrong contexts, missing perms | Strong for tested paths; may miss alternate routes |
| **Backup restore drills** | Recover valid copies under right keys/ACLs | Vital for availability and key custody |
| **Independent reviews/audits** | Permission, data map, deployment audits | Point-in-time and scoped; not blanket certification |
| **Continuous monitoring** | Drift alerts, last-run test status | Can miss shadow assets |

### 6.1. Evidence Freshness

Last year's evidence grows stale when buckets, tenants, providers, or keys change. Every evidence record needs **`collected_at`, validity/freshness rules, source, target ID, environment/region, control version, and verification outcome**. Never claim a cloud vendor's general compliance certificate proves **customer configurations and downstream data flows** are compliant.

### 6.2. Keep Scanners from Becoming Leak Points

Scanners need **minimal read-only metadata/configuration permissions**. Where content scanning is needed for classification, isolate it inside **narrowly scoped workflows, minimal logging, sample limits, deletion, and audits**. Audit evidence needs only **resource refs, classifications, rule IDs, observed configs, timestamps, and outcomes**—never raw records.

## 7. Threat Models Determine Coverage Depth

Match encryption coverage to **attacker capabilities** and trust boundaries. TDE blocks stolen volumes yet allows admin-credential SQL queries. TLS guards wires yet not compromised endpoints. Client-side encryption shields storage operators yet complicates search and key recovery.

| Threat | Coverage Checkpoints |
| --- | --- |
| Unauthorized snapshot/volume copies | Encryption at rest, key separation, and backup IAM |
| Public/anonymous object exposure | Object authorization, key access, GET/caching paths |
| Compromised service identity | KMS least privilege, per-domain grants, app policies |
| Network MITM | TLS peer checks, hostnames, versions/ciphers, trust chains |
| Internal plaintext hops | Mesh/gateway termination and subsequent internal hops |
| Tenant confusion | Key/context binding, per-tenant IAM, record authorization |
| Lost or wrongly destroyed keys | Dependency maps, rotation, backups, restore testing |
| Logs recording raw tokens/PII | Zero raw logging, log store encryption/retention |
| AI providers receiving excess input | Minimization, recipient reviews, data use/retention |
| Misclassification | Verified effective labels, conflict checks, fail-safes |
| Key material leakage | Keep DEKs out of logs, KMS/HSM custody, incident runbooks |
| Deleted data resurrecting | Restore ledgers and backup/index checks |

### 7.1. Encryption Does Not Eliminate Integrity Checks

Encryption at rest may protect media confidentiality only; integrity and authenticity rely on modes, tags, checksums, signatures, access controls, and architecture. For AEAD, verify auth tags/AAD. For transactions, events, or AI outputs, **business accuracy** requires independent validation.

## 8. Defining the Denominator: Avoiding Fake "100%" Scores

Coverage ratios are meaningful only with clear definitions:
1. **Population:** all in-scope assets/flows?
2. **Control:** encryption at rest, in transit, or a narrower control?
3. **Unit:** resources, object versions, record classes, bytes, paths/connections, or copies?
4. **Eligibility:** which items actually require the control?
5. **Evidence:** what proves `VERIFIED`?
6. **Time:** point-in-time or interval?
7. **Exclusions:** how are `NOT_APPLICABLE`/`UNKNOWN`/`EXCEPTION` reported?

### 8.1. Basic Coverage Formula

Given the asset set **R** actually in scope for a specific control:

**Verified coverage = units at `VERIFIED_ENCRYPTED` / units requiring the control in scope.**

Exclude `NOT_APPLICABLE` from the denominator **only with documented basis proving the control does not apply**. Keep `UNKNOWN`, `NOT_ENCRYPTED`, `MISCONFIGURED`, and `EXCEPTION_ACTIVE` inside the required denominator and gap reports; never quietly drop them to inflate KPIs.

### 8.2. Asset-Count vs. Byte-Volume Denominators Yield Different Stories

Suppose 9,900 small objects are encrypted and 100 huge objects are unencrypted. **Asset coverage = 9,900/10,000 = 99%**, yet if those 100 objects carry 80% of raw PII, **exposure risk is severe**. Conversely, byte coverage can be skewed by massive insensitive videos hiding thousands of unencrypted small ID files. Track **asset counts, byte exposure, data categories, and severities** together.

### 8.3. Prevent Double Counting and Denominator Drift

One file copied into backups, previews, and CDNs creates **four distinct copy units to govern**; if KPIs count **logical source assets**, report derived-copy coverage separately. Define populations cleanly per report, deduplicate, and never drop deleting assets until deletion confirms. Expanding denominators when discovering new environments reflects better inventorying, not declining security.

## 9. Coverage Calculation Example and Accurate Reporting

Suppose a defined scope holds 1,000 storage/copy units **all requiring encryption at rest**. Results:

| Outcome | Units |
| --- | ---: |
| VERIFIED_ENCRYPTED | 840 |
| CONFIGURED_UNVERIFIED | 60 |
| NOT_ENCRYPTED | 40 |
| MISCONFIGURED | 20 |
| UNKNOWN | 25 |
| EXCEPTION_ACTIVE | 15 |
| **Total** | **1,000** |

**Verified coverage = 840 / 1,000 = 84%.** Never report 90% by folding in the 60 unverified configs. Never report 87% by removing 15 exceptions or 25 unknowns from the denominator. Report **40 unencrypted, 20 misconfigured, 25 unknown, and 15 active exceptions** individually alongside owners, impact, and next steps.

### 9.1. Should Risk-Weighted Scores Be Used?

Weighted scores—giving RESTRICTED or high-subject-count units higher weight—can aid prioritization, provided weights are **approved, transparent, consistent, and never hide raw gap counts**. One unencrypted RESTRICTED asset cannot be excused because 999 INTERNAL assets passed. Always display **critical exceptions and raw counts** next to composite scores.

### 9.2. Combining Multiple Control Types

Never average 95% at-rest, 90% transit, and 85% key-scope into "90% overall." Define mandatory control sets **per asset/flow**, measuring **whether all pass** or reporting each axis independently. A record passing storage encryption and TLS yet allowing BI to decrypt RESTRICTED keys remains a **key-authorization gap**.

## 10. Checking Encryption at Rest for Databases

Distinguish **disk/volume encryption, transparent database encryption (TDE), application/field encryption, and backup encryption**.

| Control | What to Verify | Limitations |
| --- | --- | --- |
| **Volume encryption** | Live volumes/replicas/snapshots, keys/domains, states | DB queries still return plaintext |
| **TDE** | Active engines/databases, datafiles, temp space, snapshots | DB operators/apps can still query data |
| **Column/application encryption** | Fields genuinely encrypted pre-storage; envelopes/algorithms | Impacts search/indexes; decryption points remain risky |
| **Encrypted replication** | At-rest on replicas; transit between primary/replicas | Keys/certs and rights at target regions may differ |
| **Encrypted exports/dumps** | SQL/CSV/backup dumps, storage locations, recipients | Source TDE never protects exported files |
| **Encrypted temporary data** | Temp tables, spills, swap, query caches, scratch disks | Frequently missed in ETL/batch jobs |
| **Database logs** | WAL/binlogs, audits, query logs, and their storage | Queries may log PII even on encrypted tables |

### 10.1. Resource Verification Checklist

- Read **live encryption state from control planes/engines**, not IaC alone.
- Inspect **every instance, replica, shard, read replica, snapshot, environment, and region**.
- Check key refs, owners, KMS policies, and **service identities holding decrypt rights**.
- Check whether **resources created before enabling default encryption** need migration or separate checks.
- Verify exports/CDC/logs/backups do not keep plaintext.
- Check **row/field/tenant** permissions in the application layer.
- Ensure legacy key versions preserve readability for retained data without premature destruction.

### 10.2. Frequent Vulnerability Example

A DB runs TDE while a BI job dumps the **entire customer table** into an unencrypted temp CSV directory. The DB control passes, yet the **derived-export control FAILS** and the analytics flow likely breaches minimization/purpose. Fix the data flow rather than masking the gap behind a green TDE dashboard.

## 11. Object Storage, Files, Previews, and Versions

Object storage offers default encryption, service/customer-managed keys, and per-object metadata. Coverage audits must inspect **actual objects and versions**, not just bucket-level flags.

| Checkpoint | Question |
| --- | --- |
| **Default bucket encryption** | Applied to new objects under current settings? |
| **Existing objects** | Are objects uploaded prior to policy updates covered? |
| **Noncurrent versions** | Do legacy versions hold older keys/encryption or raw content? |
| **Replicas/cross-region** | How are target encryption, key regions, and restore permissions configured? |
| **Multipart/upload staging** | Are temp parts and ingress endpoints secured? |
| **Previews/thumbnails/OCR** | Are derived files classified and encrypted individually? |
| **Presigned URLs/CDNs** | Can out-of-scope users download/cache data? |
| **Object metadata** | Do filenames, tags, key aliases, or EXIF leak PII outside ciphertext? |
| **Archive/lifecycle** | Do tier transitions preserve fitting keys/retention? |
| **Delete markers** | Do old versions, copies, or valid backups linger? |

### 11.1. Default Encryption Does Not Re-Encrypt History

Never claim existing objects switched to new key policies just because a bucket default changed. Behavior varies by platform; verify via **live object/version APIs and evidence**, or execute approved migrations. If an object upgrades to RESTRICTED under a broad legacy KEK, evaluate rewrapping/re-encrypting alongside legacy permissions.

### 11.2. Files Hold More Than Visible Pixels

PDFs carry text layers, attachments, metadata, and revision history; DOCX holds comments/tracked changes; XLSX hides sheets; images keep EXIF/GPS. A "redacted" file still holding hidden plaintext layers **still requires full controls**. Encryption coverage checks never replace **content scanning and redaction verification**.

## 12. Message Brokers, Events, Queues, Retries, and DLQs

A queue with broker encryption at rest can still expose sensitive **message bodies, headers, routing keys, and trace metadata**. Across multiple consumers, broker encryption never replaces **consumer authorization** or data-flow minimization.

Verify:
1. Broker/topic/queue/stream at-rest encryption per resource, region, and config.
2. TLS or suitable secure transport across producer–broker–consumer.
3. Publish/subscribe ACLs and **per-consumer service identities**.
4. Minimal purpose-bound payloads rather than full `CustomerEntity` dumps.
5. Matching protection and **separate retention** for DLQs/retries/outboxes/state stores.
6. Replays revalidating consumer permissions when stale messages return.
7. Broker export/debug UIs, admin APIs, monitoring, and logs free of plaintext leaks.
8. Stream compaction/tombstones don't erase physical bytes immediately.
9. Consumers storing copies elsewhere maintain dedicated controls and evidence.
10. Test/dev consumers barred from raw production streams.

### 12.1. If Consumers Do Not Need Raw Fields, Do Not Broadcast Them Encrypted

If a shipping system only needs **order transitioned to `DELIVERED`**, broadcasting encrypted phone, address, and purchase history still violates **minimization** if consumers can decrypt. Narrow event contracts to **`shipment_ref` + `status` + `version`** instead of adding more keys.

## 13. Caches, CDNs, Search, Vector Indexes, and Query Results

Caches often slip past audits because teams label them "temporary." **Temporary** never exempts data from classification, encryption, permissions, or TTLs.

| Component | Analysis Required |
| --- | --- |
| **Redis/Memcached caches** | Live at-rest encryption, client TLS, memory eviction, snapshots, read ACLs |
| **CDN edge caches** | What gets cached, edge locations, TTLs, tokens/links, purging |
| **Browser caches/service workers** | Local plaintext, `private`/`no-store` headers, offline retention |
| **Search indexes** | Full text/snippets holding PII, encryption, ACLs, derived labels |
| **Vector databases** | Embeddings, chunk metadata, index replication, tenant isolation |
| **BI query caches** | Cached raw records/small groups, storage locations, TTLs |
| **Distributed session stores** | Tokens/session secrets, encryption, cookie security, revocation |
| **ML feature stores** | Linkable features, purposes, and lifecycles |

### 13.1. Encryption at Rest Does Not Stop Cross-Tenant Cache Leaks

A cache serving User A's decrypted response to User B remains an **authorization/cache-key flaw** even when cache volumes are encrypted. Sensitive cache keys and policies must include **principal, tenant, action, and label/purpose/version**, or skip shared caching completely.

### 13.2. Search and Vector Indexes Are Derived Assets

Source RESTRICTED docs may pass encryption, yet plaintext chunks and metadata entering an INTERNAL search index fail **derived-copy coverage**. When sources are deleted or re-labeled, **sync labels, permissions, key domains, and retention** to indexes; never declare vectors "anonymous" just because raw prose isn't directly legible.

## 14. Logs, Traces, APMs, and Observability Data

A system can encrypt DBs, objects, and brokers yet dump plaintext into **stack traces, HTTP access logs, DB query logs, APM spans, session replays, debug dumps, and SDK logs**. Coverage audits must ask **"do logs even need this data?"**, not just **"is log storage encrypted?"**

| Log Source | Risk | Priority Control |
| --- | --- | --- |
| Access logs | URLs/queries holding tokens or PII | Log route patterns, safe IDs, redaction |
| Exceptions | Serialized raw requests/responses or entities | Strip raw bodies; use reason codes/trace refs |
| DB query logs | Queries embedding sensitive values or joins | Tight log configs, narrow permissions, parameterization |
| APM/tracing | Headers, baggage, model prompts, tool outputs | Attribute allowlists, source scrubbing |
| Session replay | Forms exposing PII/identity documents | Mask/disable capture on sensitive zones; question necessity |
| AI observability | Raw prompts, responses, embedding refs | Outcome/latency metrics; bounded exception logging |
| KMS audits | Key aliases, encryption contexts, actors | Opaque refs; zero key material/PII |
| Deletion/migration jobs | Old/new field values or raw DEKs | Metadata-only evidence |
| Error-tracking SaaS | Payloads leaving organizational boundaries | Recipient/purpose reviews and data minimization |

### 14.1. Proving Logs Stay Clean

Run **negative tests** passing synthetic sensitive fixtures in authorized environments, deliberately trigger errors, and scan logs/APMs/DLQs for markers. Never inject real production secrets or PII into test suites. Log stores carrying in-scope data still require at-rest/transit encryption, access controls, and retention even after minimizing payloads.

### 14.2. Scanner Audits Need Minimization Too

Logging "bucket X is unencrypted" leaks infrastructure posture; logging "person name, address, ID document contains PII" creates worse leaks. Store only **safe resource refs, rules, severities, timestamps, owners, and statuses**, restricting viewers and audit retention.

## 15. Backups, Snapshots, Archives, and Restore Encryption

Backups often retain **raw copies, legacy versions, credentials, and records deleted from production**, sometimes in other regions. Production encryption **does not guarantee backup encryption**.

Inspect:
- Backup resources, snapshot chains, replicas/regions, retention schedules, and owners.
- Live at-rest encryption across each backup set, keys/versions, and access rights.
- Backup/replication transit paths, temp restore targets, and staging zones.
- Exported backups/DB dumps downloaded to admin workstations.
- Restore roles holding strictly scoped key permissions.
- KMS key versions surviving across full valid restore retention windows.
- Whether disabling/destroying old keys breaks restores.
- Post-restore reapplication of **current ACLs, labels, corrections, and deletion/retention ledgers**.
- Disposal of expired backups and key dependencies.
- Whether encrypted storage vaults also protect **snapshot catalogs/indexes/metadata**.

### 15.1. Restore Drills Provide Coverage Evidence Beyond Config Flags

An "encrypted" snapshot flag does not prove **DR teams can actually decrypt, validate integrity, and restore within scope** using authorized identities. Drills must confirm both sides: **retained data recovers cleanly** and **deleted/revoked data stays suppressed**.

### 15.2. Do Not Confuse Key Destruction with Erasing All Copies

Crypto-erasure works only after verifying **key dependencies and all key/plaintext copies**; destroying a shared-domain key destroys unrelated valid data. Disabling keys, removing aliases, revoking grants, or deleting single wrapped DEKs **never proves all ciphertexts and key backups are undecryptable**. Disposition follows policy and evidence, never cosmetic coverage inflation.

## 16. Encryption in Transit: Map Every Hop, Not Just Public HTTPS

External HTTPS never guarantees **internal hops behind load balancers** are encrypted. Trace **client → edge → ingress → application → DB/broker/storage → partners**, covering sync links, health/admin endpoints, batches, metrics, and backups.

~~~mermaid
flowchart LR
    U[User client] -->|TLS?| EDGE[CDN/Edge]
    EDGE -->|TLS or internal hop?| LB[Load balancer/Ingress]
    LB -->|TLS/mTLS?| API[Application]
    API -->|TLS?| DB[(Database)]
    API -->|TLS?| MQ[(Broker)]
    API -->|TLS?| STORE[(Object storage)]
    API -->|TLS + recipient review?| THIRD[Partner/AI provider]
    API -->|Telemetry transport?| APM[APM/Logs]
    DB -->|Replication encryption?| DR[(DR Replica)]
~~~

### 16.1. Properties to Inspect per Transit Path

| Property | Purpose |
| --- | --- |
| Source/destination identity | Confirms true endpoints and trust boundaries |
| Protocol/version/cipher | Verifies compliant cryptographic configurations |
| Certificate chain/hostname validation | Blocks endpoint impersonation |
| Authentication mode | Distinguishes server-auth TLS, mutual TLS, and token auth |
| TLS termination points | Pinpoints where plaintext appears behind proxies |
| Fallbacks/downgrades | Blocks silent HTTP fallbacks or weak ciphers on failure |
| Endpoint redirects | Ensures redirects never leak tokens/PII over insecure URLs |
| Admin/debug endpoints | Confirms no "internal-only" plaintext ports remain open |
| Retry/queue paths | Error-handling paths stay protected |
| Measurement evidence | Configs, handshake tests, timestamps, and live endpoints |

**mTLS** authenticates service pairs at transport yet **never replaces authorization by user, ticket, tenant, or purpose**. TLS to an AI provider never proves the provider enforces proper retention/training limits.

### 16.2. Why "Encrypted on the Wire" Can Mislead

If a reverse proxy terminates TLS and speaks plaintext HTTP to backends over a network where policy mandates encryption: external scans PASS, yet end-to-end flow FAILS. If clients disable cert verification: wire bytes are encrypted yet vulnerable to impersonation, so peer validation FAILS. If services fall back to HTTP on TLS errors: test failure paths, not just happy paths.

## 17. Third-Party and SaaS Connections

Flows to delivery partners, payment processors, analytics, AI APIs, or support SaaS demand **transport encryption, recipient scoping, and usage governance**.

An assessment record needs:
1. Exact **service/recipient identity, data types, processing regions, and purposes**.
2. Actual fields/files sent, avoiding full objects.
3. Live TLS/mTLS/channels, certificate checks, and upload/API behavior.
4. **Storage encryption controls** described/evidenced by recipients, noting direct verification limits.
5. Provider staff permissions, subprocessors, logging/retention, and AI training clauses.
6. Downloads/exports and temporary staging locations at recipients.
7. Deletion/correction/stop-processing capabilities, backups, and contractual evidence.
8. Who can re-export or transfer onward to sub-recipients.
9. Policy versions/contract effective dates and review triggers.
10. Clear **`VERIFIED` vs. `THIRD_PARTY_ATTESTED`/`UNKNOWN`** tags separating evidence quality.

**Provider attestations do not equal per-object runtime verification.** Where direct inspection is absent, state evidence grade and residual risk rather than claiming "100% verified."

## 18. Application, Field-Level, and Envelope Encryption

Storage encryption can suit certain threat models yet fall short when limiting readability from **operators, shared services, other tenants, or downstream stores**. Application/field-level encryption fits when decryption points and key policies are properly engineered.

### 18.1. Layers to Verify

| Layer | Evidence |
| --- | --- |
| **DEK/key generation** | KMS APIs or approved CSPRNG libraries; key scopes |
| **KEK/key custody** | Managed KMS/HSM/secret managers, key owners, and grants |
| **Authenticated encryption** | Approved AES-GCM/AEAD profiles, nonce/tag verification |
| **Envelope metadata** | Wrapped DEKs, key versions, nonces/tags, contexts, object scopes |
| **Encryption context/AAD** | Trusted-metadata binding without raw PII |
| **Pre-decrypt access checks** | User–resource–purpose/tenant/field checks |
| **Plaintext lifecycle** | Memory, decrypted caches, logs, exceptions, downstream |
| **Rotation/rekey** | Key versions mapped to object versions; migration verification |
| **Error behavior** | Wrong keys/contexts/tags fail safely; zero plaintext fallbacks |
| **Backup dependencies** | Confirm legacy keys remain for valid copies and DR |

### 18.2. AES-GCM and Nonces

In modes like AES-GCM, **nonces must never be reused under the same key**; implementations require vetted libraries and designs. "We used AES" proves nothing if nonces, tags, modes, or random sources fail. Coverage audits must separate **profile-compliant encryption** from **misconfigured encryption**.

### 18.3. Key Policies Cannot Capture All Application Context

KMS knows a workload may unwrap a key, not whether a support agent owns a ticket. Pair **encrypted coverage and key least-privilege checks** with **application authorization audits**, particularly where tenants share key domains.

## 19. Clients, Devices, and Offline Export Files

Coverage does not end at servers. Downloaded data lands in **local SQLite, browser caches, service workers, Downloads folders, email attachments, device disks, or external shares**. Full-disk encryption protects locked/powered-off devices without stopping live apps from leaking data.

| Endpoint | Evidence Needed | Residual Risks |
| --- | --- | --- |
| Mobile apps | Secure local storage, key management, offline TTLs, sync tests | Screenshots or backups to other apps |
| Desktop apps | OS-protected credential stores, local data encryption | Privileged users/processes still read plaintext |
| Browsers | Cache policies, cookies, local/session storage, logout cleanup | Extensions, shared machines, screenshots |
| CSV/PDF exports | File protection where needed, recipients, access, retention | Recipients can duplicate post-decryption |
| Email/SFTP transfers | Per-hop and destination encryption, recipient verification | Mailboxes or file servers retain copies |
| Vendor copies | Agreements/attestations, data use, deletion mechanisms | Lacks direct visibility into all copies |
| USB/removable media | Device encryption, ownership, recovery workflows | Lost devices, uncontrolled key recovery |

### 19.1. Never Mark `VERIFIED` Without Evidence

Paper policies never prove employee or partner devices are actually encrypted. Restrict downloads, emit redacted copies, use remote previews, or require managed devices—yet **never promise you can recall delivered bytes**. Unverifiable segments require explicit states, owners, and reporting caveats.

## 20. AI, RAG, OCR, and Derived Data

AI pipelines spawn abundant copies: OCR images, transcripts, text chunks, embeddings, vector indexes, prompts, responses, tool outputs, feedback, conversation memory, caches, and training/eval datasets. An **encrypted source DB** never proves these derived assets hold coverage.

~~~mermaid
flowchart TD
    SOURCE[Source asset with verified label] --> SELECT[Authorize and pick needed fields]
    SELECT --> EXTRACT[OCR, chunks, features]
    EXTRACT --> INDEX[(Index or vector store)]
    INDEX --> RETRIEVE[Pre-model ACL retrieval]
    RETRIEVE --> PROMPT[Minimal prompt/context]
    PROMPT --> MODEL[AI provider or model service]
    MODEL --> OUTPUT[Principal-scoped output policy]
    OUTPUT --> CACHE[(Summary/cache)]
    PROMPT --> TRACE[(Traces if permitted by policy)]
    SOURCE --> LINEAGE[Lineage & retention/delete events]
    LINEAGE --> INDEX
    LINEAGE --> CACHE
    LINEAGE --> TRACE
    MODEL --> PROVIDER[Provider retention/data use review]
~~~

### 20.1. Location-by-Location Checks

1. **OCR/file processing:** where images/transcripts live, temp-file encryption, applicable labels?
2. **Chunks/embeddings:** storage encryption, access controls, tenant isolation, key domains, lineage.
3. **Prompts/tool outputs:** authorized and minimized pre-egress? Raw logs/debug disabled?
4. **Model endpoints:** TLS/peer validation; recipients, processing locations, data-use/retention terms.
5. **Memory/feedback/evals:** created for dedicated purposes with clear retention?
6. **Output summaries:** may echo PII or sensitive inferences; never PUBLIC by default.
7. **Deletions/corrections:** how source changes propagate to indexes, caches, outputs, and providers?
8. **Agent tools:** service identities and user delegations constrain decrypt/record/field scope?

**TLS to an AI provider protects bytes only on that wire hop**, not preventing providers from reading plaintext or storing requests. Whenever full records aren't required, send **precomputed results or strictly needed fields** rather than copying and encrypting excess.

## 21. Key-Management Coverage: Is Decryption Actually Bounded?

Encrypted objects accessible by a shared service account decrypting all tenants still carry a **massive blast radius**. Enforce separate controls for **KMS/HSM key policies, grants, workload identities, key domains, and app authorization**.

| Check | Scope |
| --- | --- |
| Key references | Which keys or envelopes guard each object/version |
| Key custody | Who governs keys, in which regions/systems |
| Encrypt/decrypt principals | Which services hold rights; broader than use cases? |
| Separation of duties | Can key admins self-grant decryption? |
| Tenant/domain boundaries | Can principals decrypt cross-domain data? |
| Encryption context/AAD | Built from trusted sources, zero raw PII/tokens |
| Key versions | Which legacy keys objects/backups still need and since when |
| Rotation/re-encryption | Verifying which objects actually switched domains |
| Recovery | Restores using exact key versions without widening access |
| Auditing | Metadata covering operations, grant edits, denials, anomalies |

### 21.1. KMS Grants Do Not Replace Object Permissions

KMS verifies workload unwrap rights, not Support ticket assignments. Key-policy checks must test both **KMS permissions** and **app-layer object/tenant/purpose authorization**. Never mark user decryption PASS solely from service grants.

### 21.2. Rotation Does Not Mean All Ciphertexts Changed

- **Rotation:** creates new key material/versions per scheme.
- **Rewrap:** re-wraps the same DEK under a different KEK without touching payloads.
- **Re-encryption/rekey:** re-encrypts payloads under new keys/domains per plan.
- **Revoke grant/disable:** blocks operations per platform semantics without erasing prior plaintext.
- **Destroy key:** renders datasets undecryptable; requires dependency reviews.

An ACTIVE new key never means legacy objects, backups, or encrypted dumps stopped needing **legacy keys**. Never destroy keys early losing obligated records—nor keep old keys forever without owners.

### 21.3. Limits of Crypto-Erasure

Destroying DEKs/key material aids disposal only when keys are **narrowly isolated** and key/plaintext copies are governed. It never deletes plaintext logs, downloads, provider-held AI prompts, or out-of-scope backups. Verify erasure via **data maps, key dependencies, and evidence**, never a single key-delete API response.

## 22. Cryptographic Correctness: Beyond Boolean Flags

For application-level encryption, inspect **crypto profiles and runtime behavior**:

- Approved libraries/profiles; zero custom primitives or modes.
- For AEAD like AES-GCM, **nonces/IVs never reused under the same key** per mode constraints.
- Auth tags verified; tampered ciphertexts/tags must fail decryption.
- AAD/encryption contexts bind objects/contexts from **trusted metadata**, never spoofable client inputs.
- Keys generated from secure randomness; never hardcoded or derived from emails, timestamps, or weak passwords.
- Zero key material, plaintext DEKs, or decrypted payloads in logs/exceptions.
- Ciphertext metadata suffices for policy-compliant versioned decryption.
- For TLS, check peers, certificate chains, hostnames, protocols/ciphers, and allowed fallbacks.
- Never equate Base64, hashing, or tokenization with encrypted data at rest.
- Application authorization and data accuracy remain independent controls.

### 22.1. Tamper Tests and Scope

Using synthetic fixtures, mutate ciphertext, tags, and contexts. Expect: **zero plaintext emitted** when verification fails. Test controls at real call sites (APIs, batches, tools, restores), not crypto-library unit tests alone.

### 22.2. Never Derive Bit Counts from Labels

Taxonomy labels do not dictate exact key bit counts. Authorities approve specific profiles and standards per system, algorithm, and version. Label distinctions typically govern **isolation, key custody, decrypt grants, permitted plaintext locations, and verification**.

## 23. Automated Coverage Evaluation Architecture

A reliable workflow follows **discover → normalize → match required controls → gather evidence → evaluate → report → remediate → verify**.

~~~mermaid
flowchart TD
    CATALOG[Inventory owner label category purpose] --> NORMAL[Normalize asset/flow/copy IDs]
    DISCOVERY[Cloud resource discovery] --> NORMAL
    LINEAGE[Lineage and derived copies] --> NORMAL
    NORMAL --> REQUIRE[Match policy controls/version]
    POLICY[Approved encryption requirements] --> REQUIRE
    REQUIRE --> EVIDENCE[Collect metadata, configs, runtime tests]
    STORAGE[Storage object/version checks] --> EVIDENCE
    NETWORK[TLS/peer validation tests] --> EVIDENCE
    KMS[KMS grants and key versions] --> EVIDENCE
    BACKUP[Restore drill evidence] --> EVIDENCE
    EVIDENCE --> STATUS{Sufficient and compliant?}
    STATUS -->|Yes| PASS[VERIFIED_ENCRYPTED]
    STATUS -->|No/missing| GAP[FAIL/UNKNOWN/EXCEPTION]
    GAP --> OWNER[Owner severity remediation]
    OWNER --> RETEST[Recheck runtime and copies]
    RETEST --> STATUS
    PASS --> DASH[Dashboard scope numerator denominator]
    GAP --> DASH
    DASH --> AUDIT[Audit metadata with retention]
~~~

### 23.1. Collectors Should Use Metadata-Only Permissions Whenever Possible

Scanners need not decrypt production datasets to check **bucket encryption states, DB configs, TLS, or grants**. When content inspection is necessary for classification, use **narrow, authorized workflows, minimal logging, and sample deletion**—never building a raw-PII shadow data lake just for audit reporting.

### 23.2. Mind the Timing Gap

IaC evidence proves **desired state** only; live systems drift. Deployment checks inspect **one instant**; resources change afterward. Combine **PR reviews, provisioning checks, periodic scans, event-driven rechecks on label/key/provider shifts, and post-fix verification**.

### 23.3. Audit Data Needs Protection Too

Bucket names, key aliases, encryption failures, and topology maps disclose sensitive security posture. Dashboards need IAM/need-to-know access, audit logs, and dedicated retention; never emit tokens or raw encryption contexts in scan outputs.

## 24. Policy-as-Code: Encrypted Coverage Requirements

The **illustrative internal YAML** below is not native syntax for any cloud/KMS vendor. `approved`/`reviewed` names are placeholder references requiring live approvals and runtime adapters.

~~~yaml
policy_id: classification-encryption-coverage-v2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
version: 2
state: APPROVED_POLICY
owner: security-control-owner
inventory_ref: trusted-data-inventory
label_registry_ref: verified-classification-registry
purpose_registry_ref: approved-processing-purpose-registry
crypto_profile_ref: reviewed-organization-crypto-profile
effective_at: "2026-11-30T00:00:00Z"

scope:
  environments:
    - production
    - disaster-recovery
    - approved-processing
  include:
    - databases_and_replicas
    - objects_versions_and_derived_files
    - queues_dlq_and_streams
    - caches_search_and_vector_index
    - logs_tracing_and_apm
    - network_hops_and_partner_flows
    - ai_prompts_tools_and_outputs
    - exports_and_offline_copies
    - backups_snapshots_and_archives
  unknown_resource_state: UNKNOWN
  unknown_classification: REVIEW_REQUIRED

controls:
  - id: REST-ENC
    required_labels:
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: stored_assets_and_copies
    evidence_methods:
      - actual_resource_encryption_status
      - actual_object_or_version_sampling
      - key_reference_review
    require_runtime_verification: true

  - id: TRANSIT-ENC
    required_labels:
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: every_required_network_hop
    evidence_methods:
      - endpoint_transport_configuration
      - certificate_and_peer_validation_test
      - sampled_runtime_handshake
  - id: RESTRICTED-KEY-SCOPE
    required_labels:
      - RESTRICTED
    applies_to: restricted_key_domains
    evidence_methods:
      - actual_kms_grants
      - approved_domain_mapping
      - negative_cross_domain_decrypt_test

  - id: SENSITIVE-LOG-MINIMIZATION
    required_categories:
      - personal_contact
      - identity_document
      - authentication_secret
      - financial_record
    applies_to: log_and_telemetry_flows
    expected: NO_RAW_SENSITIVE_PAYLOAD
    evidence_methods:
      - synthetic_negative_log_scan
      - scrub_config_validation

  - id: BACKUP-RECOVERY-KEY
    required_labels:
      - CONFIDENTIAL
      - RESTRICTED
    applies_to: backup_and_dr
    evidence_methods:
      - backup_encryption_metadata
      - key_version_dependency_review
      - authorized_restore_drill

reporting:
  pass_state: VERIFIED_ENCRYPTED
  other_states:
    - CONFIGURED_UNVERIFIED
    - NOT_ENCRYPTED
    - MISCONFIGURED
    - UNKNOWN
    - NOT_APPLICABLE
    - EXCEPTION_ACTIVE
    - REMEDIATION_PENDING
  exceptions_count_as_pass: false
  unknown_count_as_pass: false
  configured_count_as_pass: false
  not_applicable_requires_approved_reason: true
  evidence_freshness_rule_ref: approved-evidence-window

scanner:
  identity_scope: read_only_control_metadata
  production_plaintext_dump: prohibited
  synthetic_crypto_tests: approved_test_environment

exceptions:
  require:
    - scoped_asset_flow_and_control
    - risk_owner_and_approval
    - compensating_controls
    - remediation_plan
    - review_and_expiry_date

evidence:
  allowed_fields:
    - safe_asset_or_flow_ref
    - control_id_and_version
    - label_version
    - observed_status
    - key_domain_safe_ref
    - collector_ref_and_time
    - verification_method
  prohibited:
    - plaintext_dek
    - raw_customer_data
    - access_token
    - raw_ai_prompt

review_triggers:
  - changed_label_category_or_purpose
  - new_resource_copy_provider_or_region
  - new_tls_endpoint_or_kms_grant
  - new_ai_or_export_pipeline
  - backup_restore_or_retention_change
  - expired_evidence_or_security_incident
~~~

### 24.1. Policy Registries Differ from Cloud Runtime Configs

Cloud services define `encrypted=true` differently—default for new objects, cluster/volume encryption, or snapshot encryption. Collectors must map **exact API/version semantics and resource IDs**, never guessing by attribute names. Policies specify **what to check**; adapters and runtime tests produce evidence.

### 24.2. Unknown Classification Never Passes Encryption Automatically

An asset lacking a verified label can hold **strict provisional protection** while its classification remains `REVIEW_REQUIRED`; encryption verification sits on an orthogonal axis. Separate **label validity** from **encryption evidence** without masking missing inputs behind one label.

## 25. Evidence Records: Conclusions with Concrete Limits

Illustrative JSON for a single inspection:

~~~json
{
  "assessment_ref": "enc-assessment-204",
  "asset_safe_ref": "shipment-contact-store/partition-204",
  "asset_class": "shipment.delivery_contact",
  "environment": "production",
  "label": "CONFIDENTIAL",
  "label_version": "v14",
  "control_id": "REST-ENC",
  "control_version": 2,
  "required": true,
  "observed": {
    "encryption_state": "enabled",
    "resource_version": "resource-v42",
    "key_domain_ref": "delivery-contact-key-domain",
    "copy_kind": "source-partition"
  },
  "evidence": {
    "method": "actual-resource-metadata-and-key-review",
    "collected_at": "2026-11-30T07:00:00Z",
    "collector_ref": "approved-control-scanner"
  },
  "result": "VERIFIED_ENCRYPTED",
  "limitations": [
    "does_not_cover_partner_export",
    "does_not_prove_application_object_authorization"
  ]
}
~~~

This evidence covers **one source partition only**, saying nothing about backups, AI, logs, or exports. If key grants for an out-of-scope principal stay broad, `REST-ENC` may PASS while **`KEY-SCOPE` FAILS**. Never let scanners copy addresses or contacts into reports.

### 25.1. Evidence Freshness and Third-Party Findings

Evidence needs collection timestamps, sources, resource/config versions, verification methods, and reuse TTLs. Where providers offer attestations only, mark **`THIRD_PARTY_ATTESTED`** or clarify evidence grade—never masquerading as runtime verified.

## 26. Pseudocode for Per-Control Coverage Evaluation

This Python-like pseudocode **does not touch or run against production**; it shows how to evaluate conclusions from registries and authorized metadata.

~~~python
PASS = "VERIFIED_ENCRYPTED"
GAP_STATES = {
    "CONFIGURED_UNVERIFIED",
    "NOT_ENCRYPTED",
    "MISCONFIGURED",
    "UNKNOWN",
    "EXCEPTION_ACTIVE",
    "REMEDIATION_PENDING",
}

def evaluate_coverage(snapshot_id, services):
    inventory = services.inventory.snapshot(snapshot_id)
    policy = services.policy.active_encryption_requirements(snapshot_id)
    findings = []

    for asset in inventory.assets_and_copies:
        label = services.catalog.verified_effective_label(asset)

        for control in policy.controls:
            required = services.policy.is_required(
                control, asset=asset, label=label,
                purpose=asset.registered_purpose
            )
            if required == "NOT_APPLICABLE_WITH_REASON":
                findings.append(services.result.not_applicable(
                    asset, control, reason_ref=control.exclusion_ref
                ))
                continue
            if label is None or required != "REQUIRED":
                findings.append(services.result.unknown(
                    asset, control, reason="scope_or_label_unverified"
                ))
                continue

            evidence = services.collector.metadata_only(
                control=control, asset=asset,
                methods=control.approved_evidence_methods
            )
            if not services.evidence.fresh_and_target_matching(
                evidence, asset, control, snapshot_id
            ):
                status = "UNKNOWN"
            elif services.rules.meets_requirement(
                asset, control, evidence
            ):
                status = PASS
            elif services.rules.detected_unencrypted(evidence):
                status = "NOT_ENCRYPTED"
            else:
                status = "MISCONFIGURED"

            if status != PASS and services.exceptions.active_for(
                asset, control, snapshot_id
            ):
                status = "EXCEPTION_ACTIVE"  # Not a PASS.

            findings.append(services.result.record_safe_metadata(
                asset_ref=asset.safe_ref,
                control_id=control.id,
                policy_version=policy.version,
                status=status,
                evidence_ref=evidence.safe_ref_if_any,
            ))

    return services.reporting.by_control_and_scope(
        findings,
        pass_state=PASS,
        gap_states=GAP_STATES,
        keep_unknown_in_required_denominator=True,
    )
~~~

### 26.1. Limitations of the Pseudocode

- When labels are `UNKNOWN` yet provisional rules mandate encryption, apply **appropriate provisional protection** rather than dropping assets from denominators.
- **`NOT_APPLICABLE`** cannot be inferred simply because a collector returned no data.
- Network flows need **per-hop** evaluation; single assets often require multiple controls.
- Stale evidence, collector failures, or missing API permissions yield **`UNKNOWN`**, never `NOT_ENCRYPTED` or `PASS`.
- Key/grant/label changes expire old evidence when policy dictates.
- **Exception** records preserve gap status rather than overwriting reports as complete.
- Deduplicate by **assessment unit, target version, snapshot, and control** to avoid double counting copies.
- Evidence storage and reporting APIs also require authorization.

## 27. Aggregation Query with Transparent Denominators

Assuming the assessment DB filtered justified `N/A` items and holds **one row per asset-or-flow × required control × snapshot**:

~~~sql
-- Illustrative SQL, not a production schema.
SELECT control_id,
       environment,
       COUNT(*) AS required_units,
       SUM(CASE WHEN status = 'VERIFIED_ENCRYPTED'
                THEN 1 ELSE 0 END) AS verified_units,
       SUM(CASE WHEN status = 'UNKNOWN'
                THEN 1 ELSE 0 END) AS unknown_units,
       SUM(CASE WHEN status = 'EXCEPTION_ACTIVE'
                THEN 1 ELSE 0 END) AS exception_units,
       SUM(CASE WHEN status IN ('NOT_ENCRYPTED', 'MISCONFIGURED')
                THEN 1 ELSE 0 END) AS failed_units
FROM encryption_assessments
WHERE snapshot_id = 'approved-snapshot'
  AND control_required = TRUE
GROUP BY control_id, environment;
~~~

Never run this query if assessments store multiple un-deduplicated versions per asset/control/snapshot. Reports must state **controls, methods, scope, timestamps, numerators/denominators, gaps, evidence freshness, and limitations**.

### 27.1. Why Not Merge All Encryption Types into One KPI?

95% at-rest coverage and 90% TLS coverage do not average to "92.5% overall encryption" when denominators measure distinct units. You can define **composite compliance** once mandatory controls per asset are mapped and all must pass, yet still report each dimension individually to spotlight gaps.

## 28. CI/CD, Runtime Drift, and Continuous Improvement Loops

| Stage | Verification Check | Required Output |
| --- | --- | --- |
| **Design review** | Data maps, labels, key boundaries, control applicability | Owner-assigned requirements |
| **Schema/API change** | New fields, categories, export/AI paths | Updated inventories and policies |
| **PR/IaC** | Encryption configs, key grants, TLS, storage policies | Block non-compliant configs |
| **Provisioning** | Live resources match encryption defaults and key domains? | Runtime evidence |
| **Deployment** | TLS handshakes, service identities, failure behavior | Zero out-of-policy sensitive disclosure |
| **Periodic scans** | Resources/versions/replicas/drift | Prioritized findings |
| **Event-driven** | Labels, grants, providers, or regions shift | Reassessment |
| **Restore drills** | Key versions, backups, ACLs/labels/deletions | Proven safe recoverability |
| **Decommissioning** | Purge assets/copies/keys per retention | Verified disposition |

### 28.1. Actual State Differs from Desired State

IaC may declare encryption while legacy resources stay unencrypted; runtime may run encrypted while templates omit defaults for future deploys. Check **both desired and actual states**; prior evidence works within approved freshness windows, never indefinitely.

### 28.2. Scanner Outages Must Not Turn Dashboards Green

When APIs/KMS/collectors fail, display **`UNKNOWN` or stale evidence per policy** and alert owners. Never carry forward `PASS` because "last run passed." Nor mark resources `NOT_ENCRYPTED` merely because scanner permissions failed—distinguish collector errors from control failures.

## 29. Remediating Findings: Cut Copies First, Encrypt in the Right Place

When finding a gap:
1. Identify the exact **asset/copy/hop, tenant, label/category, owner, and timestamp**.
2. Assess **real exposure** and access conditions, checking for incident indicators.
3. Stop creating new plaintext copies or widening access where possible.
4. Apply **data minimization**: can excess fields be dropped or unneeded exports halted rather than encrypting unnecessary copies?
5. Remediate via encryption config, legacy object/version migration, TLS/mTLS, key domains, log curbs, or updated event contracts.
6. Build a **migration plan** with batching/idempotency, versioning, recovery, and key-dependency checks.
7. Execute change reviews and controlled rollouts.
8. Re-read live configs and test **actual assets, replicas, derived copies, and negative paths**.
9. Record closure evidence, verifiers, and any items still `PENDING` at external recipients.
10. Keep drift detection running so gaps do not return.

### 29.1. Prioritize by Impact

High-impact gaps include: plaintext RESTRICTED objects, DB TDE passing while PII dumps sit on public shares, cross-tenant wildcard KMS decrypt rights, TLS skipping peer checks, APM storing raw secrets, unencrypted backups, or out-of-scope RAG transfers. Priority and legal reporting timelines depend on risk and applicable laws, not a universal fixed hour count.

### 29.2. Encryption Does Not Legitimize Retention

Raw files past retention generally require **disposition**, not adding encryption to hold them longer. Obligated records must stay properly protected and never be deleted solely to raise coverage scores.

## 30. Exceptions, Compensating Controls, and Obligations

An exception is an **owned, scoped, time-bound gap**, not an encrypted `PASS`.

| Exception Attribute | Question |
| --- | --- |
| Asset/flow/control ID | Which exact target? |
| Label/category/purpose | Which data and impact? |
| Reason/risk | Why can the control not yet be met? |
| Risk owner/approver | Who holds decision authority? |
| Compensating controls | E.g., network segmentation, data minimization, tight access limits |
| Expiry/review | When must it be revisited? |
| Remediation plan | Who fixes it, and when is re-testing due? |
| Evidence/status | Proof of compensating controls and gap tracking? |
| Review triggers | Label upgrades, provider changes, or incidents? |

An isolated plaintext network segment may qualify as a **temporary compensating control** per policy, yet **`TRANSIT-ENC` still cannot be marked `VERIFIED`** when policy demands TLS. Internal approvals never waive statutory obligations.

## 31. Handling Encryption and Key-Exposure Incidents

If sensitive data is found unencrypted or a key is suspected exposed:

1. Restrict **access and new copy generation** without carelessly wiping evidence.
2. Inventory **all affected assets, plaintext appearances, and timeframes**.
3. Distinguish finding a **misconfiguration** from evidence of **actual access/exfiltration**.
4. Inspect key operations, IAM, access logs, exports, AI/providers, and backups under proper authority.
5. On key compromise, assess old ciphertexts, cached DEKs, grants, rewrap/re-encryption, and plaintext copies.
6. Never mint a new key version alone and declare the compromise fixed.
7. Coordinate with Security/Privacy/Legal/Records on evidence and applicable notifications.
8. Fix root causes in policies, IaC, code, transit, and data flows.
9. Re-verify runtimes and downstream systems, noting unverified parts.
10. Update data maps, control mappings, and regression tests.

**Zero logged accesses never proves nobody read the data.** Assess exposure against actual observability blind spots and threat models.

## 32. End-to-End Negative Tests

| Test | Expectation |
| --- | --- |
| New uncatalogued bucket | Discovery detects it or flags an inventory gap |
| Legacy object versions predating default encryption | Never marked verified without evidence |
| Database TDE yet plaintext CSV export | DB PASS, export control FAIL |
| Replica/snapshot lacking matching key | Gap or DR test FAIL |
| DLQ raw messages on unencrypted file server | Detects new copy and failing controls |
| Broker TLS yet one HTTP consumer | Per-hop transit FAIL |
| Client disables certificate hostname validation | TLS peer validation FAIL |
| Edge HTTPS yet policy-violating internal HTTP hop | Never reports end-to-end PASS |
| Client self-declares `label=PUBLIC` | Trusted catalog wins; controls preserved |
| Wrong-tenant service unwraps key | DENY and audit metadata |
| Wildcard KMS grant expanding past purpose | Key-scope MISCONFIGURED |
| Tampered AEAD ciphertext/tag | Decryption FAILS without emitting plaintext |
| Nonce reuse in crypto test fixture | Caught by profile review |
| KMS error triggers plaintext fallback | Test FAILS; fail-safe required |
| DEK/plaintext appears in exception | Log scan catches leak |
| Redis cache returns User A's raw data to B | Authorization/cache test FAILS |
| Cross-tenant RAG chunk enters model context | Blocked prior to provider |
| Vector index lacks encryption evidence | `UNKNOWN`; never assumed anonymous |
| Unencrypted OCR preview despite source file PASS | Derived copy FAIL |
| Raw prompt in APM | Negative logging test FAILS |
| Unassessed new AI provider | `UNKNOWN/REVIEW`, not PASS |
| Unencrypted mobile offline cache violating policy | Device copy gap |
| Partner supplies generic attestation only | Separates attested from runtime verified |
| KMS key rotates yet old objects unmigrated | Migration not yet VERIFIED |
| Destroy key while backups depend on it | Blocked by dependency checks |
| Restore resurrects deleted items/old labels | Reapplies deletions/ACLs/labels |
| Scanner permission error | `UNKNOWN`; never falsely marks `NOT_ENCRYPTED` |
| Evidence past freshness window | Stale/`UNKNOWN`; alerts owner |
| Expired exception | Alerts and remains counted as a gap |
| Policy changes yet old objects unchecked | Re-evaluates population/versions |
| KPI drops `UNKNOWN` from denominator | Formula validation test FAILS |
| Test data clones raw prod unapproved | Blocked/isolated; synthetic default |
| Scanner writes raw PII into report | Privacy test FAILS |

### 32.1. Positive Tests

Verify legitimate flows keep running: accurate encrypt/decrypt for valid tenants/records; rotation/migration preserving retained copies; authorized restores succeeding; valid users downloading matching files; bounded KMS outage handling without opening permissions; acceptable latency and uptime for business needs. A system denying everything is not well-built simply because tests show zero leaks.

## 33. Auditable Metrics and Dashboards

| Metric | Denominator/Scope | Notes |
| --- | --- | --- |
| **At-rest verified coverage** | Required storage/copy units | Slice by environment/region |
| **Transit verified coverage** | Required network hops | Beyond a single edge URL |
| **Key-grant conformance** | Key domains/grants needing review | KMS and app authz are distinct layers |
| **Derived-copy coverage** | Search/log/cache/export copies | Shadow-asset inventories may still miss items |
| **Backup-key recovery coverage** | Restore drills by dataset/period | Encrypted backups aren't automatically restorable |
| **Evidence freshness** | Required controls holding valid fresh evidence | Stale evidence cannot stay PASS |
| **Sensitive plaintext footprint** | Assets/bytes outside encryption policy | Read alongside labels/categories |
| **Unknown backlog** | Findings lacking sufficient evidence | Track age and owners |
| **Exception aging** | Exceptions by scope and expiry | Never counted as encrypted |
| **Encryption drift** | Actual vs. approved configurations | Includes grants/regions/providers |
| **Migration completeness** | Verified copies / copies needing transition | Rotating keys alone is insufficient |
| **Plaintext log incidents** | Findings across scanned scope | False negatives may still exist |
| **Authorized task completion** | Valid user workflows | Never lock down systems just to polish KPIs |

### 33.1. Do Not Over-Summarize Results

Out of 1,000 assets, 995 verified equals **99.5%**. Yet if those 5 failing assets hold **RESTRICTED identity photos or credentials**, the risk is severe. Reports must highlight **severities and exposure points**, not percentages alone.

### 33.2. Never Let KPIs Incentivize Collecting Extra Data

Never create extra copies just for "verification" or force every dataset under one easy-to-scan key domain. The strongest control for unneeded data remains **never collecting or retaining it**.

## 34. Governance and Re-Assessment Triggers

| Role | Responsibility |
| --- | --- |
| Business/Data owner | Purposes, asset classes, impact of missing encryption |
| Data steward | Inventories, verified labels/categories, and lineage |
| Security/Crypto architect | Threat models and control requirements |
| KMS/HSM owner | Key policies, grants, key lifecycles, recovery |
| Application/API team | Field minimization, authorization, and decryption boundaries |
| Cloud/Infrastructure | Runtime encryption of DBs/objects/volumes/backups |
| Network/Platform | TLS, certificates, and service-to-service hops |
| Data/AI team | Warehouses, RAG, indexes, AI inference, and derived copies |
| SRE/Operations | Drift detection, incidents, backup/restore drills |
| Privacy/Legal/Records | Processing conditions, retention, holds, and statutory rules |
| Partner/processor owner | SaaS/vendor evidence and recipient lifecycles |
| Control assessor | Scopes/methods/evidence, reporting audit caveats |

Re-assess upon adding PII fields, upgrading/downgrading labels, adding providers/regions/tenants, creating exports, modifying KMS grants, TLS termination, storage tiers, log SDKs, AI tools, backups/restores, or when evidence expires.

### 34.1. Real Audits Need Concrete Scopes and Timestamps

Written documentation status never proves production enforces controls. Real inspections require **scopes, source data, runtime evidence, policy versions, limitations, and approvers**—never interpreting educational lessons as compliance certificates.

## 35. Case Study: A "100% Encrypted" System Still Holding Plaintext

**Context:** A delivery platform runs OrderService, ShipmentService, Support, Broker, Object Storage, OCR, Data Warehouse, AI/RAG, APM, and Backups. DBAs report 100% encrypted because the primary DB runs TDE; the data owner uncovers:

- Source RESTRICTED photos are encrypted, yet thumbnails/OCR sit in an unchecked bucket.
- DLQs hold full `CustomerEntity` payloads, exported to an unverified file server.
- APM logs raw prompts and tool outputs carrying customer phones.
- Edge uses HTTPS yet internal proxy → worker runs HTTP against controls.
- A BI service identity holds KMS decrypt grants covering RESTRICTED evidence.
- CSV exports sit on shared storage with expired links, yet the files remain.
- Staging holds production clones to reproduce bugs with no retention.
- Old backup snapshots hold key versions untested for restores.
- An AI provider supplied only a generic attestation lacking retention/processing details.
- Delivery vendors receive fields exceeding contact purposes.

### 35.1. Scoped Assessment

| Asset/Flow | Preliminary Conclusion | Action Needed |
| --- | --- | --- |
| Source database | Configured TDE; verifiable per instance | Check replicas, temp/dumps, keys |
| Source objects | Some versions carry encryption metadata | Inspect all versions and derivatives |
| OCR/thumbnails | `UNKNOWN` until evidenced | Discover and inspect objects |
| DLQ/exports | Copy/minimization gaps; crypto unverified | Containment, schemas, TTLs, encryption |
| APM/AI | Improper raw data handling | Stop excess logging, purge lingering copies |
| HTTP hop | `TRANSIT-ENC FAIL` per assumed policy | Switch to TLS and verify runtime |
| KMS BI grant | `KEY-SCOPE MISCONFIGURED` | Separate grants, run cross-domain tests |
| Backups | Recovery `UNKNOWN` | Key inventory and restore drills |
| Vendors/SaaS | Third-party evidence needs review | Contracts, scopes, and attestations |
| Staging | Unapproved shadow sensitive copies | Purge or swap to synthetic data |

**Insufficient basis for a single percentage.** You can confirm DB TDE while reporting all remaining gaps. Beyond encryption, these expose **authorization, purpose, retention, and data minimization** failures.

### 35.2. Remediation Plan

1. Discover all sources/copies/network hops and assign owners.
2. Verify effective classifications and category tags.
3. Stop improper raw leaks and execute incident response where needed.
4. Trim DLQ, AI, and vendor payloads; avoid creating unneeded copies.
5. Fix encryption across object derivatives, exports, backups, and transit hops.
6. Restrict key grants by purpose/tenant and verify app authorization.
7. Test restores with legacy key versions and reapply current deletions/ACLs/labels.
8. Collect runtime evidence matching exact resources and policy versions.
9. Report `UNKNOWN`/`EXCEPTION` transparently; close findings only after re-testing.
10. Monitor drift when adding providers, queues, regions, or AI tools.

**Accurate conclusion:** "The database is verified TDE-enabled within defined scope; copies, transit hops, and key grants still require independent verification/remediation." Never state "all data is safe" without complete evidence.

## 36. Practical Exercise with Guided Solutions

### 36.1. Prompt

An enterprise runs:
- **A:** Production PostgreSQL with storage encryption, replicas, and periodic DB dumps.
- **B:** RESTRICTED ID photos in object storage with object versions and thumbnails.
- **C:** TLS-enabled message broker yet DLQ exported to a file server.
- **D:** Support AI calling a provider over HTTPS, backed by a vector index and prompt logs.
- **E:** Mobile app storing local SQLite caches for offline mode.
- **F:** Legacy backup snapshots from before a KMS key rotation.
- **G:** Shipping partner needing only order status yet receiving full `CustomerEntity`.

Each team self-reports `encrypted=true`, lacking runtime evidence or key-grant reviews.

Tasks:
1. Map data and list every copy, network hop, and key domain.
2. Assign appropriate labels/categories/purposes per asset.
3. Define **required controls** and minimal evidence.
4. Build coverage matrices and denominators across at-rest, transit, key-scope, and derived copies.
5. Write at least 12 negative tests covering old object versions, DLQs, AI, TLS, backups, and mobile.
6. Design scanning without **dumping production PII**.
7. Explain why rotation never implies old backups were re-encrypted.
8. Solve G using minimization instead of merely encrypting profiles.
9. Write an exception workflow for a legacy system temporarily lacking TLS support.
10. Define finding-closure criteria with evidence and accountable owners.

### 36.2. Guided Solutions

**A–B:** Inspect instances/replicas/dumps; check objects/versions/thumbnails and grants independently rather than trusting default bucket settings. **C:** Verify broker and transit independently from DLQ exports. **D:** HTTPS to an AI provider never substitutes for vector/prompt/cache encryption, logging limits, and retention; enforce pre-model RAG ACLs. **E:** Inspect local storage, device keys/TTLs, logout/offline scoping; mark `UNKNOWN` lacking evidence. **F:** Legacy backups may rely on old keys; run restore drills prior to destruction. **G:** Send `shipment_ref` and approved statuses instead of full profiles.

**Methodology:** read-only metadata discovery, IaC/runtime diffs, key-grant inventories, handshake tests, synthetic tamper/log tests, controlled restores, and scoped provider evidence. Exceptions stay `EXCEPTION_ACTIVE` with approvers, risks, owners, review/expiry dates, compensating controls, and remediation—never counted as `PASS`.

**KPIs:** verified numerators/required denominators per control, `UNKNOWN`, exception aging, critical gaps, evidence freshness, plaintext-copy footprint, grant drift, migration backlogs, and authorized task completion. Close findings only when **runtime tests PASS on exact resources/versions** and needed downstream paths are verified.

## 37. Common Misconceptions

| Misconception | Why Wrong | Fix |
| --- | --- | --- |
| "DB has TDE so the whole system is encrypted." | Dumps/logs/CSVs/indexes remain distinct | Copy-level data maps |
| "Default encryption covers all old objects." | Depends on platform semantics and versions | Live object evidence |
| "Public HTTPS URL covers all hops." | Internal hops behind proxies may be plaintext | Test every hop |
| "TLS needs no hostname validation." | Impostor endpoint risk | Peer validation |
| "KMS ALLOW means the user is authorized." | KMS knows neither records nor purposes | Backend authorization |
| "Strong AES guarantees a safe implementation." | Modes/nonces/tags/keys may be flawed | Crypto profiles and tamper tests |
| "Rotating keys re-encrypts everything." | Legacy ciphertexts may retain old keys | Version/dependency scans |
| "Deleting a key erases all plaintext." | Caches/exports/providers keep copies | Deletion lineage |
| "Missing from inventory means non-existent." | Incomplete inventory | `UNKNOWN`/discovery |
| "`UNKNOWN` and exceptions leave the denominator." | Inflates fake coverage | Report all gaps fully |
| "Provider certification passes all copies." | Scopes/configs/data flows differ | Use-case reviews |
| "Encrypted logs justify hoarding raw PII." | Purpose/minimization/retention still apply | Metadata-only logs |
| "Embeddings are automatically anonymous." | Vectors/metadata remain sensitive | Classify derived data |
| "Encrypting exports grants sharing rights." | Encryption never replaces authorization | Recipient/field scopes |
| "Encrypted backups guarantee restores." | Keys/versions/ACLs may mismatch | Restore drills |
| "Admin-privileged scanners raise coverage." | Creates centralized leak points | Read-only metadata |
| "Passing once finishes the job." | Configs/resources/providers change | Continuous evidence |
| "High coverage implies low risk." | One RESTRICTED gap can be catastrophic | Severities and critical findings |

## 38. Encrypted Coverage Verification Checklist

- [ ] Inventoried sources, copies, stores, and network hops across environments/regions/tenants.
- [ ] Every asset tracks owners, verified labels/categories, purposes, and lineage.
- [ ] Covered capture points, DBs, objects, replicas, queues, DLQs, caches, logs, search, AI, exports, backups, and tests.
- [ ] Control requirements by label/category/purpose approved and versioned.
- [ ] Each control defines applicability, scope, expected evidence, and owners.
- [ ] Denominators clearly scoped by resource, flow, copy, or field without double counting.
- [ ] `VERIFIED`, `CONFIGURED`, `UNKNOWN`, `FAIL`, `N/A`, and `EXCEPTION` states kept distinct.
- [ ] `UNKNOWN` and exceptions never counted as encrypted `PASS`.
- [ ] `N/A` requires documented rationale rather than hiding tough gaps.
- [ ] Evidence binds timestamps, resource versions, policy versions, and freshness.
- [ ] Live object versions checked beyond default bucket flags.
- [ ] Database TDE never assumed to cover dumps, logs, replicas, and ETL.
- [ ] Source files, thumbnails, OCR, previews, and embedded content checked along lineage.
- [ ] Brokers and DLQs enforce dedicated encryption, TLS, consumer ACLs, and retention.
- [ ] Caches/CDNs/mobile/offline stores maintain protection, TTLs, and leak-free scoping.
- [ ] Search/vectors/AI prompts/memory/feedback enforce proper classification, encryption, and ACLs.
- [ ] AI providers assessed on real data use, recipients, retention, and deletion capabilities.
- [ ] Logs/APMs strip raw PII/secrets out of purpose; error paths tested.
- [ ] TLS assessed per hop, checking peer validation and fallbacks.
- [ ] KMS grants and key domains match tenants/compartments without broad wildcards.
- [ ] Application PEPs verify subject/action/resource/purpose before decryption and delivery.
- [ ] Encryption contexts/AAD never trust unverified client claims or hold raw PII.
- [ ] AEAD, nonces, tags, and crypto profiles verified against implementations where applicable.
- [ ] Clearly separated rotation, rewrap, re-encryption, disable, revoke, and destroy.
- [ ] Legacy key dependencies/backups reviewed before retirement.
- [ ] Backup encryption includes key recovery and restore drills, reapplying current ACLs/labels/deletions.
- [ ] Scanners use read-only metadata privileges, avoiding cloning production plaintext.
- [ ] CI/CD gates, runtime drift checks, and event-driven rechecks active.
- [ ] Findings track owners, severities, remediation plans, deadlines, and post-fix evidence.
- [ ] Exceptions record scopes, risk approvers, compensating controls, expirations, and reviews.
- [ ] Negative tests cover cross-tenant, KMS outages, logs, object versions, TLS, AI, and restores.
- [ ] Positive tests prove legitimate flows operate within acceptable latency.
- [ ] Dashboards report numerators/denominators, `UNKNOWN`, exceptions, and labels/severities.
- [ ] Never claim "100% encrypted" while uninventoried scopes or weak evidence remain.
- [ ] Data minimization and retention shrink copy counts rather than merely encrypting excess data.

**Key takeaway:** **Verifying encrypted coverage is not counting "Encryption: enabled" toggles.** It is the discipline of **inventorying data and all copies, setting requirements by label/category/purpose, inspecting every store and transit hop, verifying key permissions, gathering live evidence, and reporting honest denominators**. Encrypted databases still spawn plaintext in logs, DLQs, export files, AI prompts, caches, and recipient devices. Report **`VERIFIED_ENCRYPTED` strictly within proven scopes**, surface `UNKNOWN`/`EXCEPTION` transparently, and pair encryption with **least privilege, minimization, retention, deletion, and backup/restore governance**.
