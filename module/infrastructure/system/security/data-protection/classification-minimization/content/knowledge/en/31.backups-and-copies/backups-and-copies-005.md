# Replica classification: Classifying data copies by source, content, and lifecycle

> **Chapter:** Backups and copies  
> **Topic:** Replica classification  
> **Module context:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Designing classification and data minimization policies from inventory and sensitivity labeling to defining purpose of use and sharing scope. Learners apply masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle.

## Learning objectives

After this lesson, learners can:

1. Distinguish **replicas, backups, snapshots, standbys, mirrors, CDC copies, materialized views, caches, search projections, exports, and derived data**, along with each type's impact on classification.
2. Design an **inventory and replica lineage graph** linking source data to every copy, including tenant, fields/categories, sensitivity level, purpose, owner, storage zone, recipients, policy version, and lifecycle.
3. Explain when a copy must **inherit source classification**, when it **must be re-evaluated due to transformation/joining**, and why labels must never be lowered merely because data is encrypted, compressed, tokenized, or placed on standby.
4. Separate **data category, sensitivity label, access purpose, environment, region, retention, encryption/key scope, and disposal state** into distinct attributes rather than replacing all of them with a single Confidential flag.
5. Assess risks of **sync/async replication, CDC, read replicas, failover, restore, cross-region replication, object versioning, managed backups, external providers, and test copies**.
6. Embed labels and permission decisions into **replication contracts, pipelines, policy engines, and destination enforcement**, handling missing/conflicting labels, stale updates, races, and deletion/retention exceptions.
7. Design **policy-as-code, JSON contracts, SQL inventories, Java/Spring Boot models**, test tables, metrics, and application scenarios with per-replica evidence.
8. Accurately distinguish **replica created**, **label propagated**, **policy applied**, **copy verified**, and **deletion/revocation verified**.

## 1. What is replica classification?

**Replica classification** is the process of **identifying, attaching, propagating, and verifying data classification information** across copies created from one or more sources. The goal is ensuring **no copy is processed, served, or retained at a protection level lower than its actual content and context require**, while never implicitly expanding data usage merely because a copy exists.

For example, a logistics database has an orders table holding **recipientPhone** and **deliveryAddress**. The system creates a read replica in another region for search. If the source is labeled Confidential yet the replica is identified only as "database performance", BI accounts can query sensitive data directly because the pipeline failed to propagate classification or purpose-based access rules.

Replica classification asks:

- **Where and at which version** was the data copied from?
- Does the copy hold **exact source data**, a subset, or a derivative?
- Which **fields/categories and subjects/tenants** does it contain?
- Which classification **applies to the actual data**, not just the system name?
- Is the replica's purpose **HA/DR, query scaling, analytics, backup, testing**, or a new purpose?
- Who can **read, export, restore, decrypt, or forward** from the replica?
- Which retention, holds, deletions, or corrections must be **propagated/reconciled**?
- What evidence confirms **labels and enforcement are effective at the destination**?

**Copying data does not grant additional usage permissions.** A replica may exist for disaster recovery without allowing every service in the recovery region to access raw customer records.

### 1.1. Quick example

~~~text
Primary orders DB:
  field categories: contact + location + operational note
  label: Confidential / selected fields Restricted
  purpose: order fulfillment, authorized support

Read replica A:
  logical full copy -> retains corresponding classification
  purpose: read scaling, authorized principals only
  location: approved region

Analytics replica B:
  projection: regionCode + approved aggregates
  classification: must be re-evaluated based on actual output
  purpose: approved operations reporting

Backup snapshot C:
  contains ciphertext decryptable via KMS
  classification: does not become Public automatically
  purpose: disaster recovery and separate retention

Test fixture D:
  verified synthetic data
  classification: per fixture content and context
  never infer production snapshot = synthetic
~~~

No simplistic rule like "every replica matches the source identically" works for **differently transformed aggregates**. Yet full raw copies must never be **auto-downgraded** merely due to a new format, region, or environment.

## 2. Distinguishing replicas from other copy types

| Type | Common mechanism | Potential contents | Classification considerations |
| --- | --- | --- | --- |
| **Synchronous replica** | Near-transaction writes/sync with source | Same records or near-equivalent state | Permissions/labels on every node, consistency, and promotion |
| **Asynchronous read replica** | Delayed log/update application | Raw dataset with lag | Lag across data, labels, revocations, and deletions |
| **Standby/DR replica** | Receives data for failover | Full/partial copy | Dormant permissions, keys, regions, promotion |
| **Database snapshot** | Point-in-time capture | Records, indexes, schema, possibly backup key metadata | Retention, restore, scope, and permissions |
| **Incremental backup** | Deltas between checkpoints | Full backup set can reconstruct data | Dependency chains and old versions |
| **Object replication** | Copies objects/versions across buckets/regions | Files, metadata, historical versions | Object tags, ACLs, lifecycle, versioning |
| **CDC / event mirror** | Change events sent to consumers | Before/after values and metadata | Excess payloads, DLQs, replays, schemas |
| **Materialized view** | Precomputed projection/query | Field subsets or aggregates | Content, joins, and inference |
| **Search index** | Indexed terms, stored fields, suggestions | May hold raw text/OCR and embeddings | Derived labels, user queries, and cleanup |
| **Vector store** | Chunks, vectors, metadata | Derived text, identifiers, embeddings | Personal linkability, scope, and deletion |
| **Cache/session copy** | Temporary storage of results/objects | Raw responses/fields | Principal isolation, TTL, revocation |
| **File export** | CSV, XLSX, PDF, ZIP | Raw or redacted copies | Recipients, scope, metadata, and permanence |
| **Nonprod copy** | DB clones or fixtures | Raw production if uncontrolled | Test purpose and developer access |
| **External processor copy** | SaaS/partner receiving datasets | Per contract; may spawn onward copies | Recipient/purpose, attestation, deletion |

In this lesson, **replica** is used broadly for a **source–destination** copy relationship, yet when assessing consistency or deletion, specify the **exact type**. For instance, never describe backup snapshot staleness the same way as read replica lag.

## 3. Threat model: what goes wrong when classification does not follow copies?

| Deviation | Scenario | Impact |
| --- | --- | --- |
| Source label dropped on replication | Replica DB lacks Confidential metadata | BI/admins read raw data outside duties |
| Labeled Public due to environment | Staging clone holds production PII | Test users access real data |
| Unreviewed cross-region | DR copy placed outside approved scope | Expands processing locations |
| Broad access on standby | Operator account can dump raw DB | Enlarges blast radius |
| Encryption mistaken for anonymization | Encrypted backup labeled Public | Improper key/access governance |
| Label lag | Data upgraded to Restricted while replica stays Internal | Old permissions remain active |
| Deletion/correction lag | Source deletes/edits while copy serves old values | Leakage or flawed decisions |
| Alias/failover shifts readers | DR promotion uses broad default ACLs | Permissions widen on failover |
| Mixed data underestimated | Materialized view joins multiple sensitive sources | Re-identification/side channels |
| Derived data lacks lineage | OCR text/search chunks lack categories | Bypasses retention/masking |
| Backup loses owner | Old snapshot lingers post-decommission | Nobody accountable for deletion/restore |
| Raw fields sent via events | CDC before/after holds contacts unneeded by consumer | Over-sharing and DLQ copies |
| Scanner misses | Detector fails to spot sensitive fields in images | False confidence |
| Restore brings back old labels/roles | Snapshot precedes corrections/revocations | Policy regression |

### 3.1. Assets requiring protection

Not only raw data. **Replica inventories, object paths, subject refs, tenant refs, replication credentials, encryption key aliases, and access logs** can expose information or aid unauthorized access. Classify metadata by its own risk; never dump everything onto public dashboards.

### 3.2. Absolute guarantees are unattainable

An incomplete inventory can miss off-company copies, laptops, email files, or provider logs. A `VERIFIED` status applies only within the **verified scope, time, evidence, and topology**; it does not prove no undiscovered copies exist.

## 4. Taxonomy: what to classify on a replica?

Separate at least **six dimensions** rather than stuffing everything into one label string:

| Dimension | Example | Decisions affected |
| --- | --- | --- |
| **Data category** | contact, identity, location, health note, credential | Data types and handling rules |
| **Sensitivity level** | Public, Internal, Confidential, Restricted (internal example) | Protection baseline, permissions, and controls |
| **Purpose/process** | active_delivery, DR_restore, analytics | Whether consumer actually needs the data |
| **Recipient/environment** | service, tenant, partner, prod, staging | Who may process, which boundary |
| **Location/region** | Approved-region-1, Secondary-region-2 | Processing locations, contracts, and geo-policies |
| **Lifecycle/disposition** | active, archived, held, deletion_pending | Whether to continue serving, hold, or delete |
| **Protection state** | encrypted, masked, tokenized, raw, synthetic_verified | Copy characteristics and key access |
| **Lineage/quality** | sourceRef, transformationRef, version, conflict | Inheritance vs. reassessment evidence |

**Sensitivity** and **location** cannot be merged: a copy remains Confidential even when stored inside an approved region. **Encrypted** is a protection state, not proof contents are anonymous.

### 4.1. Asset-level labels vs. field-level labels

A database can hold diverse fields. Apply an asset-level label to establish a **protection baseline commensurate with existing sensitive data**, while retaining **field/category labels** for **consumer-specific projection and minimization**. Never use an asset-level label as justification to hand the entire raw asset to everyone meeting that clearance.

### 4.2. The highest label is a guardrail, not a substitute for content analysis

When storing multiple categories in one physical backup, the backup's protection baseline must be **strong enough for its actual contents**. Yet do not convert every field into the same PII type or apply identical retention across all purposes; granular metadata enables accurate disposition and access control.

## 5. Principle of inheriting source classification

A useful default rule is:

**A replica retaining sensitive source content must maintain equivalent or stronger protection, unless a verified transformation and reassessment demonstrate otherwise.**

This implies:

1. **Full-fidelity logical replica:** keeps effective source categories/labels; inspect both metadata and enforcement.
2. **Encrypted at rest:** does not downgrade classification; plaintext remains readable to principals with key/database access.
3. **Compressed/archive format:** does not downgrade labels; decompression recovers full data.
4. **Read-only standby:** read-only does not mean less sensitive.
5. **Raw event mirror:** before/after payloads, metadata, and DLQs can be as sensitive as the source.
6. **Partial/field-filtered replica:** assess by **actual content and linkability**, not just dropped column count.
7. **Aggregated/anonymized derivative:** consider different classification only after reviewing **inference risk, small groups, linkage, provenance, and purpose**.
8. **Synthetic dataset:** classify by the data actually generated and verified; never treat a `"synthetic"` filename as proof.

### 5.1. Why "hashed" is not enough to downgrade labels

For low-entropy fields like emails or phone numbers, **unsalted/plain hashes** can be brute-forced or matched against small lists. Tokenization backed by a mapping/vault remains linkable. Assess **re-identification/inference risk** and access to mappings rather than marking Public merely because raw strings are hidden.

### 5.2. Why "last 4 digits only" can still be sensitive

Last-four digits can aid verification or link individuals when combined with names, addresses, orders, or public data. Partial masking requires purpose and field review; it is not anonymized by default.

## 6. Classifying transformed copies: when is a new review needed?

A post-transformation copy does not necessarily retain the same overall classification if **actual content and risk change**. Yet changes require justification.

| Transformation | What it can achieve | What to check before changing labels |
| --- | --- | --- |
| Remove fields | Drops raw phone/address from replica | Free text, keys, logs, retained history still hold PII? |
| Coarse location | Replaces address with zone | Small groups, timestamp combinations, delivery schedules |
| Aggregate | Order counts by region | Differencing, repeated queries, uniqueness |
| Mask values | Partial placeholder replacement | Length/last4/domain leakage, original copy |
| Tokenize | Replaces ID with scoped reference | Mappings, stability, joinability |
| Hash identifiers | Generates hashes for joins | Entropy, salts/keys, lookup oracles |
| Encrypt | Converts plaintext to ciphertext | Who holds decrypt keys, remaining metadata |
| OCR/extract | Turns images into searchable text | Can **increase** content exposure scope |
| Join datasets | Produces enriched tables | Can **increase** re-identification capability |
| Embedding | Text to vectors | Chunk payloads, metadata, membership inference |
| Generate synthetic | Creates artificial data | Memorization/copying from training inputs? |

### 6.1. Declassification is an authorized workflow

Never let ETL automatically attach **Public** right after running a mask function. A label change should include:

- Owner/reviewer verification;
- Transformation version and input/output scope;
- Appropriate sample/synthetic testing;
- Assessment of re-linkage risk across other sources;
- Conclusion by category and purpose;
- Timestamp/policy version/evidence;
- Expiration/re-review triggers when code, data, or recipients change.

### 6.2. When joining multiple sources

An output joining **delivery zone, time, and customer code** can reveal addresses even if each input seemed less sensitive. Classification must evaluate **combined contents and new inference capability**; never apply mechanical rules like "take `min(label)`" or "masking one field suffices".

## 7. Data lineage graph: mapping sources and copies

To classify properly, know **where replicas originate and whom they serve**.

~~~mermaid
flowchart TD
    A[(Orders primary)] --> B[(Read replica)]
    A --> C[(DR standby)]
    A --> D[CDC topic]
    A --> E[(Backup snapshots)]
    D --> F[(Warehouse view)]
    D --> G[(Search index)]
    H[(Proof-of-delivery PDFs)] --> I[OCR extraction]
    I --> G
    G --> J[(Vector collection)]
    F --> K[Approved analytics export]
    B --> L[Support API]
    C --> M[Failover serving API]
    N[Classification and lineage registry] --> A
    N --> B
    N --> C
    N --> D
    N --> E
    N --> F
    N --> G
    N --> I
    N --> J
    O[Policy engine and audits] --> L
    O --> M
    O --> K
~~~

### 7.1. Nodes and edges require distinct metadata

**Replica node:** `assetRef`, `copyRef`, `replicaType`, tenant scope, fields/categories, sensitivity, location, owner, lifecycle, key scope.

**Replication edge:** `sourceRef`, `destinationRef`, `transformationRef`, trigger, sync mode, watermark/version, `policyRef`, `credentialRef`, error/retry/lag state.

Do not store passwords/keys inside the graph; store only **safe keyRef/credentialRef and owners**, with strict access limits on sensitive metadata.

### 7.2. Lineage does not mean duplicating raw contents

Store **schemas, field IDs, data categories, and appropriate fingerprints**, never exporting entire customer rows into the registry just to prove a replica exists. Metadata and samples also carry dedicated permissions and retention.

## 8. Metadata contract attached to each replica

An illustrative JSON contract:

~~~json
{
  "replicaRef": "REPLICA-DEMO-017",
  "sourceAssetRef": "ORDERS-PRIMARY-DEMO",
  "sourceVersionRef": "SOURCE-SCHEMA-V7",
  "replicaType": "ASYNC_READ_REPLICA",
  "tenantScopeRef": "TENANT-GROUP-DEMO",
  "dataCategories": [
    "personal.contact",
    "personal.location",
    "operational.note"
  ],
  "sensitivity": "Confidential",
  "fieldLabelVersion": "CLASSIFICATION-V6",
  "purposeRefs": ["approved_read_scaling"],
  "regionRef": "APPROVED-SECONDARY-REGION",
  "recipientRefs": ["ORDER-QUERY-SERVICE"],
  "protection": {
    "encryptionAtRest": true,
    "keyScopeRef": "KMS-REPLICA-DEMO",
    "rawReadRestricted": true
  },
  "replication": {
    "mode": "ASYNC",
    "lastAppliedSourceVersion": "EVENT-V234",
    "classificationWatermark": "CLASSIFICATION-V6"
  },
  "retentionPolicyRef": "READ-REPLICA-LIFECYCLE-V4",
  "holdRefs": [],
  "ownerRef": "DATA-OWNER-DEMO",
  "policyVersion": "REPLICA-POLICY-V5",
  "verificationState": "PENDING_TARGET_POLICY_CHECK"
}
~~~

This contract is an **educational schema**, not a vendor standard. Fields like `encryptionAtRest=true` and `sensitivity=Confidential` are **claims needing verification**, insufficient to prove keys/IAM, ACLs, or networking are safe.

### 8.1. Metadata states should be separated

- **LABEL_PROPOSED** — suggested label.
- **LABEL_APPROVED** — reviewed by authorized owner.
- **LABEL_PROPAGATED** — metadata sent to destination.
- **LABEL_APPLIED** — destination recorded/can read label.
- **POLICY_ENFORCED** — permission PEP and limits actually active.
- **VERIFIED** — evidence of testing access paths and copy within scope.

An API acknowledging a tag does not prove **POLICY_ENFORCED**.

## 9. A single copy spanning multiple classification dimensions

Suppose a backup holds an orders table with contacts alongside a billing table with more sensitive evidence. Instead of collapsing everything into one vague label, metadata can store:

~~~yaml
replicaRef: DR-SNAPSHOT-DEMO-021
replicaType: DATABASE_SNAPSHOT
baselineProtectionRef: restricted_backup_controls
includedAssets:
  - sourceRef: orders
    categories: [personal.contact, personal.location]
    sensitivity: Confidential
  - sourceRef: billing_evidence
    categories: [financial.document]
    sensitivity: Restricted
scope:
  purpose: approved_disaster_recovery
  recipientRef: recovery_team
  locationRef: approved_recovery_location
  accessRef: time_bounded_restore_role
retentionPolicyRef: approved_backup_policy
classificationState: REVIEWED
~~~

Backup policies can apply a **protection baseline sufficient for the most sensitive portion** of the snapshot without assuming both assets share identical purposes or deletion lifecycles. Granular metadata remains valuable when designing scoped restores, extractions, or dispositions.

### 9.1. Classify the replica's own metadata

Object paths like `tenant-a/users/identity-documents/` reveal tenant and data types even when objects are encrypted. Classify **names, identifiers, catalogs, restore manifests, and access logs** appropriately to avoid leaking metadata on public dashboards.

## 10. Source of truth for classification

Do not let every replica owner pick labels independently without reconciliation. Typically required:

- **Source data owner:** accountable for original categories, sensitivity, purpose.
- **Classification catalog:** stores approved labels, provenance, and versions.
- **Lineage registry:** tracks source–destination and transformations.
- **Replica owner:** confirms actual data/usage paths at the destination.
- **Policy decision service:** resolves missing, conflicting, or escalated labels.
- **Destination PEP:** enforces permissions, encryption, output minimization, sharing/export.
- **Review/evidence ledger:** proves labels and policies were applied.

### 10.1. Versions and trusted sources

A client may send `label=Public` or `purpose=test`. Never accept such fields as authoritative when creating a replica. Registries/destinations must verify **source identity, assetRef, labelVersion, and approvals**, rather than trusting event payloads blindly.

### 10.2. Source labels are not immutable forever

When a data owner reclassifies from Internal to Restricted, active replicas must be located and reviewed. This is rarely just changing a tag; it can require **revoking rights, blocking egress, changing KMS access, handling copies in newly disallowed regions, or halting queries**.

## 11. Classification propagation in replication pipelines

A solid pipeline carries **data + classification context + policy version**, or ensures the destination reliably queries current classification before serving.

~~~mermaid
flowchart TD
    A[Source data + approved classification] --> B[Replication/CDC adapter]
    B --> C[Auth + schema/version validation]
    C --> D[Destination replica writer]
    D --> E[Apply asset/field labels and controls]
    E --> F{Policy and label verified?}
    F -->|No| G[Quarantine/restrict serving + owner review]
    F -->|Yes| H[(Replica storage)]
    H --> I[Destination PEP: actor/action/purpose]
    I --> J[Allowed scoped output]
    K[Classification changes/retention/revokes] --> B
    K --> I
    L[Verification evidence] --> F
~~~

### 11.1. Do not rely solely on propagating tags through one channel

Some systems lack row/field tags, or native replication copies only data pages/logs. Pair **catalog references with schema/role/PEP enforcement and periodic reconciliation**, never assuming tags magically appear on every database page.

### 11.2. Source and destination decisions must be compatible

A destination may use a different taxonomy/mapping. Maintain **versioned mappings and semantic checks**; never collapse Restricted into Internal just because a target only has three levels. When unrepresentable, **restrict/quarantine or elevate protection baselines and review**, never silently downgrade.

## 12. Synchronous and asynchronous: data lag differs from label lag

**Replication lag** is not merely seconds of data delay. Separate:

| Lag type | Example | Risk |
| --- | --- | --- |
| Data lag | Source has new order, replica does not yet | Report inaccuracy |
| Classification lag | Source raises label, replica keeps old label | Raw exposure under stale policy |
| Access revoke lag | Role/assignment ended yet replica PEP still ALLOWs | Stale permission |
| Retention/deletion lag | Source deletes data yet replica retains it | Serving expired data |
| Correction lag | Source fixes misattributed customer, replica returns old value | Data quality harm |
| Key/policy lag | KMS grant/policy un-updated | Broad decrypt or inability to recover |
| Location/recipient drift | Replica routed to out-of-scope target | Copy lands in unapproved location |

A few seconds of data lag may be fine for reporting, whereas **stale authorization** on sensitive data can be unacceptable even over short intervals. Implement risk-based controls and **serving gates** separate from time-measured lag.

### 12.1. Never assume labels sync atomically with bytes

Native DB replication can ship data without synchronizing an external catalog in the same transaction. Use **version watermarks, reconciliation, and fail-safes for missing labels** to avoid serving new snapshots under old policies.

### 12.2. Sync replicas still carry risks

Even with near-simultaneous data writes, **IAM grants, key policies, audit configs, and backup lifecycles** can still diverge. "Synchronous" describes data/commit mechanics, not proof of identical security state.

## 13. Object storage replication and metadata/tag drift

Object replication copies contents, metadata, tags, ACLs, or versions according to provider- and config-specific rules. **Do not assume** all attributes replicate identically or subsequent edits/deletes automatically propagate.

Questions to test on the exact service/version:

- Which object versions replicate? Are **delete markers** or older versions included?
- Which encryption mode and **KMS key** apply at the destination?
- Are custom tags/classifications copied, transformed, or dropped?
- Are destination ACLs/bucket policies broader than the source?
- Does the destination enforce equivalent **public access blocks** and logging?
- Do retention/holds/object locks behave as intended?
- Are **metadata-only updates** propagated?
- Does cross-region replication fall within approved purpose/location scope?
- Is data restored from older versions reclassified before serving?

### 13.1. Object tags do not equal tight ACLs

A `Restricted` object tag protects data only if **buckets/IAM/policies/PEPs** actually enforce that tag or another baseline. A correctly tagged object can still be publicly exposed by a bad ACL.

### 13.2. Never trust bucket names

A bucket named `secure-backup` proves nothing about public policies, cross-account access, weak key grants, or out-of-scope replication. Classification requires inventorying and verifying effective permissions.

## 14. Database read replicas, standbys, and failover

Read replicas/standbys can contain **full raw data** and activate to serve during failover.

| State | What to inspect |
| --- | --- |
| Primary serving | Row/field authorization, masking, encrypted fields |
| Read-only replica | Who holds `SELECT`, `EXPORT`, or direct query rights? |
| Dormant standby | Operator permissions, KMS decrypt, replication credentials |
| Promotion/failover | IAM/role grants, schema policies, routing, audits |
| Failback | Does the old replica carry stale data/policies? |
| Replica decommission | Snapshots, retention, access tokens, DNS/connection refs |

### 14.1. Failover can unexpectedly widen permissions

An API may hit primary through a service PEP yet connect to standby in DR using a **read-only user with broad SELECT**. Upon promotion, apps or BI clients gain raw access through the new path. DR tests must verify **data classification and effective authorization**, not just RTO and row counts.

### 14.2. Never let DR bypass purpose

DR/HA justifies why a copy exists; it **does not grant a new processing purpose** to all staff. **Restoring service** differs from **analytics experiments** or **debugging with raw production copies**.

## 15. Cross-region, cross-account, and data processors

A replica in another region or cloud account can alter:

- Who administers resources, networks, and keys;
- Where data is stored/processed;
- Who can access remotely or through managed services;
- Providers/subprocessors and contracts;
- Scope of logs/snapshots/backups;
- Requirements upon vendor exit or region failover;
- Ability to delete or obtain per-target attestations.

Never declare cross-region replication **always** permitted or **always** forbidden. Verify **internal policies, processing basis, contracts, and applicable obligations in specific context**.

### 15.1. "Approved region" does not mean "approved recipient"

Even inside an approved region, **cross-account IAM roles or provider support identities** can exceed scope. Conversely, separate tenants/business processes sharing one cloud account still need distinct permissions.

### 15.2. Region mapping requires precise information

Never infer single-country residency from friendly names like "Asia" or "global". Rely on **approved region/locationRefs, residency controls, replication topology, and provider-specific evidence**.

## 16. Encryption and KMS across replicas

Source and destination encryption can differ:

| Design | What it supports | Does not guarantee |
| --- | --- | --- |
| Storage encryption | Protects stored bytes on disk/object per config | Does not block authorized users/services from reading |
| Application-level field encryption | Can limit plaintext at storage layer | Service decrypt/key grants still need control |
| Replica-specific KMS key | Isolates blast radius and key lifecycle | Does not replace purpose/tenant authorization |
| Envelope encryption | Scoped DEK/KEK and key wrapping | Does not prove data minimization |
| TLS in transit | Protects replication channel per config | Wrong destination remains wrong destination |
| Tokenization/masking | Reduces raw output where properly applied | Mappings/last4 can remain sensitive |
| Key rotation/re-wrapping | Improves key lifecycle per method | Does not erase old plaintext/backups |

### 16.1. Classification of ciphertext

An encrypted replica still needs classification metadata matching its decryptable content, especially when principals hold **KMS Decrypt** or services return plaintext. Never downgrade labels just because bytes on disk look random.

### 16.2. Crypto-erasure must trace the key graph

Before destroying keys to remove data, verify **how many replicas/assets share that key**, plus any key copies/backups, plaintext caches, or recipient downloads. Destroying a DEK shared across documents can destroy obligated data; decisions require authority, preservation holds, and recoverability review.

### 16.3. KMS grants differ from classification tags

A `Restricted` label does not alter IAM/KMS policies automatically. Reviews must check **principals, key scopes, service roles, cross-account grants, audits, rotations, and revocations** at the destination.

## 17. Destination classification and access control

Labeling copies without controlling read paths is insufficient.

### 17.1. Paths to inspect

- APIs hitting replicas for read scaling or failover.
- SQL/DBA/BI accounts directly querying replicas.
- ETL jobs, analytics, notebooks, or data warehouse connectors.
- Exports via service accounts or snapshot restores.
- Object/download URLs and public access.
- Caches/search indexes and autocomplete.
- Support/vendor/admin break-glass.
- KMS decrypt and key admins.
- Backup restores and DR operations.

### 17.2. Rules by actor–action–purpose–data

A Support actor with Confidential clearance **cannot automatically** view all orders. Permissions must evaluate **tenant, record/case assignment, field, purpose, and lifecycle**. A snapshot holding Restricted data restorable only by authorized recovery identities does not mean all IT staff can export files.

### 17.3. When labels are unavailable

For sensitive replicas, if the catalog/label service is unreachable, never default to Public or open raw queries. Apply **risk-appropriate fallback policies**—restricting serving, exposing minimal status, or routing to review—alongside recovery procedures for approved essential tasks.

## 18. Classifying test data and non-production copies

A frequent mistake is cloning a production snapshot to staging and labeling it "Internal" because the environment is for testing. In reality, the snapshot still holds user data and often weaker keys/access paths.

### 18.1. Mandatory questions

- Can tests use **synthetic fixtures**?
- If real data is needed, what are the purpose, owner, approval, and timebox?
- Has data been **minimized/masked/redacted or transformed with verification** prior to copying?
- Is re-identification possible via email, phone, postcode, notes, or joins?
- Do developers, CI/CD, or contractors get raw access?
- Are copies left in screenshots, logs, crash dumps, build artifacts, or AI prompts?
- Does the environment have separate KMS keys and proper outbound network policies?
- When testing finishes, under what retention are replicas/snapshots/temp indexes disposed?

### 18.2. Verified synthetic vs. renamed production

A file named `synthetic-users.csv` may contain production rows. Renaming files/labels does not make data synthetic. Require **generator provenance, validation, protection against copying raw identifiers, and test artifact cleanup**.

### 18.3. Avoid copying prod privileges into nonprod

When cloning database snapshots, never restore production users, keys, or tokens and let developers log right in. Post-restore, **recreate/restrict IAM, scrub/rotate credentials, check field classifications, and block outbound sharing** per approved policy.

## 19. CDC, event mirrors, and payload labels

**Change Data Capture (CDC)** streams source mutations to brokers, warehouses, search, or replicas. Events carry **before/after values**, transaction metadata, and record keys, potentially exposing more than consumers need.

| Propagation approach | Advantage | Control needed |
| --- | --- | --- |
| Attach category/label in envelope | Consumer sees protection baseline | Never trust tags from unauthenticated sources |
| Consumer looks up catalog by asset/field | Gets latest effective labels | Caching, versioning, timeouts |
| Build recipient-specific projections | Minimizes data right at producer | Contracts and schema evolution |
| Maintain separate label registry | Centralized metadata authority | Must reconcile with real data |

If Notification Service needs only `orderRef + status`, **avoid publishing raw contacts on the broker** rather than emitting full entities and hoping consumers mask them.

### 19.1. Labels and data can arrive out of order

~~~text
T1: contact labeled Confidential, revision=12
T2: classification raised to Restricted, revision=13
T3: new data event reaches consumer
T4: label-change event arrives late
T5: replica still lets user under Confidential policy read raw
~~~

Require **label revisions, source watermarks, reconciliation, and serving gates**. Never blindly compare timestamps or revisions from two independent sources. For high-risk fields, PEPs can query current classification from a trusted source before releasing raw values.

### 19.2. Dead-letter queues and replay

DLQ/retry topics are **copies containing data** with their own lifecycles. Old events must not re-insert disposed records on replay; enforce the **current deletion/restriction ledger** before indexing/upserting. Never label an entire topic Public simply because payloads are JSON.

## 20. Reclassification: when source labels change

A classification update does not stop at the catalog; every related replica must be reconciled.

~~~mermaid
flowchart TD
    A[Source classification change] --> B[Trusted owner approval and revision]
    B --> C[Find replica descendants in lineage]
    C --> D[Assess contents, transformations, purposes]
    D --> E{Destination controls adequate?}
    E -->|No| F[Restrict serving or sharing]
    E -->|Yes| G[Update tags and policy]
    F --> G
    G --> H[Recheck IAM, KMS, region, retention]
    H --> I[Verify effective destination policy]
    I --> J[Evidence per replica and pending list]
~~~

### 20.1. When sensitivity increases

- Restrict raw exports at destinations not meeting requirements.
- Propagate label revisions, update catalogs and tag mappings.
- Inspect **SQL roles, object ACLs, KMS, caches, user/session grants**.
- Review newly disqualified **external recipients/cross-region targets**.
- Reconcile snapshots and legacy versions holding raw data.
- Record `VERIFIED` per target rather than inheriting from source.

### 20.2. When sensitivity decreases

Destinations may hold **history, joined datasets, or OCR text** differing from the current source. Do not auto-downgrade all descendants; review **actual content, source transformations, linkage/re-identification risk, and approvals**.

### 20.3. Conflict resolution

| Conflict | Example | Handling |
| --- | --- | --- |
| Catalog vs. scanner | Public yet ID detected | Restrict/review |
| Source vs. target | Restricted yet replica Internal | Block raw until reconciled |
| Field vs. asset | Field Restricted, backup asset Internal | Raise baseline and metadata |
| Multi-source join | Aggregate table re-identifies | Assess combined output |
| Legacy taxonomy | Old 2-tier vs. new 4-tier | Versioned/owned mapping |
| Unverified anonymization | Producer claims synthetic yet keeps source IDs | Review provenance |
| Missing lineage | Replica origin unknown | Needs owner + restrict |
| Owner disagreement | Security and product disagree | Record CONFLICTED, escalate |

`CONFLICTED` can be an honest review result; never force labels to match just to report completion.

## 21. Retention and preservation holds on replicas

Replication does not extend **business purpose**. Backups may have separate retention policies without authorizing unlimited raw serving of fields inside.

| Replica | Retention concern | Must not assume |
| --- | --- | --- |
| Read replica | Follows read-scaling purpose and source lifecycle | Remaining online means raw permission continues |
| DR standby | Serves valid recovery | May be kept and used for arbitrary purposes |
| Backup chain | Dependent snapshots/incrementals | Unsearchable means classification unneeded |
| CDC/DLQ | Replay windows and payload retention | Not a data copy |
| Analytics projection | Reporting purpose and file exports | Masked/aggregated is automatically anonymous |
| Staging clone | Project/test timebox | Nonprod lacks retention |
| Partner copy | Recipient purpose and contract | ACK means verified deletion |

### 21.1. Holds bound to exact asset, version, and scope

A hold on **evidence PDF V3** does not apply to the whole tenant, all debug logs, and temporary indexes. Yet held evidence must not be deleted either. Record **authority, asset/version scope, review due, release criteria, and access restrictions**.

### 21.2. Retain differs from allow use

Evidence retained in backups does not allow Support/Couriers to read raw data after a case closes. **Preservation** and **permission to process/share** are separate decisions.

### 21.3. Never invent generic retention periods

Retention depends on **policies, purposes, data types, and applicable obligations**; never assert one day count across all regions/industries.

## 22. Deletion, correction, and replica propagation

Source deletion does not automatically delete copies. Distinguish **source deletion, halting serving rights, derived copy cleanup, backup lifecycles, and recipient copies**.

~~~text
REQUESTED
 -> SOURCE_IDENTITY_AND_SCOPE_VALIDATED
 -> RETENTION_AND_HOLDS_EVALUATED
 -> DECISION_APPROVED
 -> READ_RESTRICTION_ENFORCED
 -> REPLICA_TARGETS_DISCOVERED
 -> DELETE_OR_CORRECT_DISPATCHED
 -> TARGETS_VERIFIED
 -> RESTORE_GATE_RECONCILED
 -> CLOSED_WITH_EVIDENCE
~~~

A target may remain `PENDING` because an immutable snapshot sits under valid retention; apply **narrow permissions, expiration plans, and restore gates** rather than falsely marking deleted.

### 22.1. Tombstones and ordering

~~~text
sourceVersion=21: phone updated
sourceVersion=22: delete approved

Consumer receives:
  version 22 -> version 21

Required:
  keep authoritative deletion decision
  reject stale upsert
  verify copies and serving paths
~~~

Tombstones must be kept/reconciled long enough to block replay/reindexing from old snapshots. Never rely on client timestamps. If source data versions and decision versions stem from independent sources, use **ledgers and precedence logic** rather than comparing incomparable numbers.

### 22.2. Correcting inaccurate data

If A's address was misattached to record B, even with right classification, copies require **rectification/retraction** in warehouses, search, events, and APIs. Data accuracy shares the same lifecycle.

### 22.3. Soft deletes and access revocation differ from physical disposition

Flipping a deleted flag or revoking a role only blocks some read paths. Raw rows, snapshots, local exports, vector chunks, and remote recipients may persist; reviews must log **which specific targets were handled**.

## 23. Backup restores and "resurrected" data

Snapshots may hold **stale labels, stale grants, uncorrected contacts, deleted data, or old key policies**. Restores must never automatically become the source of current permissions.

### 23.1. Recovery runbook

~~~text
1. Restore into isolated environment
2. Verify snapshot identity, region, category, KMS/key access
3. Load current approved classification and lineage policy
4. Load deletion, correction and revocation ledgers
5. Reapply policy decisions newer than snapshot
6. Evaluate retention/holds and allowed purposes
7. Rebuild or scrub search, CDC, cache, OCR and materialized views
8. Validate IAM, tenant/field policies, audit and export controls
9. Run negative tests for stale grants and wrong-tenant reads
10. Open serving only after policy and evidence gates pass
~~~

### 23.2. RPO/RTO do not replace classification reviews

**RPO** is the maximum acceptable data-loss target and **RTO** is the target recovery time; neither measures labels, permissions, retention, or post-restore data minimization. DR rehearsals need **security/privacy acceptance criteria**.

### 23.3. Restore environments are new replicas

Recovery sandboxes and forensic exports are copies requiring **purpose, owner, label, encryption, retention, key scope, and cleanup**. Never let test restores create raw data in unapproved cloud accounts.

## 24. Failover/promotion and standby permissions

When a standby is promoted, its role flips from **recovery copy** to **production serving**. The risk is that data remains sensitive while IAM, query scopes, and monitoring differ from primary.

### 24.1. Before promotion

- Which labels/categories and classification watermark does standby hold?
- Have recent label upgrades, revocations, and deletions been applied?
- Do SQL users/roles allow broader raw `SELECT`/`EXPORT` than primary?
- Do APIs still enforce tenant, purpose, case, record, field checks?
- Are KMS grants, DR roles, and replication credentials separated?
- Do DR logs/telemetry capture raw responses?
- Are region, processor, and backup policies within approved scope?
- Are DLP/read fences, audits, and rate limits active?
- Which negative tests must pass before switching traffic?

### 24.2. Post-promotion and failback

Check **effective permissions, API outputs, classification versions, correction/deletion state, logs, and new replica topology**. Failback is also a migration requiring reconciliation, not just a DNS flip.

### 24.3. Never implicitly open a new purpose

DR explains why a copy exists; it **does not grant a new analytics/debugging purpose** to all staff. A DR administrator does not inherently hold rights to download all customer profiles.

## 25. Derived data: logs, OCR, BI, AI, and caches

| Derivative | Data that may persist | Review focus |
| --- | --- | --- |
| App logs / SQL logs | Raw parameters, tokens, identifiers | Log minimization, ACLs, retention |
| APM traces | Headers, bodies, exceptions | Exclude PII from tags |
| OCR | Text from PDFs/images | Label by source and actual content |
| Search/suggest | Tokens, stored fields, highlights | Query authorization, cleanup |
| Vector/AI | Chunks, embeddings, prompt contexts | Recipient/provider, linkability, deletion |
| Materialized view | Aggregations/joins | Group sizes, differencing inference |
| BI export | CSV/XLSX/PDF | Field/row/recipient-specific scope |
| Crash dump | Memory with plaintext/key material | Debug privileges, TTL |
| Browser/mobile cache | Raw JSON responses/offline copies | Principal isolation, revocation |
| Partner logs | Payloads and event metadata | Contracts, onward sharing |

### 25.1. OCR and search expand discoverability

A PDF sitting in a vault may be OCR'd and pushed into global search. Though content stays the same, **discoverability and accessible actors multiply**. Classification must evaluate the new access surface and purpose.

### 25.2. AI providers are recipients

Sending raw snapshots to an LLM to guess labels creates another copy at the provider. Prefer **schemas, metadata, synthetic samples, or authorized pipelines**; raw inputs need separate approvals, scope, and retention/provider reviews. Never rely on model prompts instead of system authorization.

## 26. Policy-as-code for replica classification

Pseudo YAML is an educational specification, **not directly runnable vendor configuration**:

~~~yaml
policy_id: replica_classification_governance
version: 5
taxonomy_ref: approved_sensitivity_taxonomy_v3

defaults:
  missing_source_owner: restrict_and_escalate
  unknown_tenant_scope: deny_replication
  unknown_field_category: require_review
  source_label_missing: do_not_assume_public
  destination_location_unapproved: deny
  recipient_purpose_unapproved: deny
  unverified_declassification: preserve_source_protection
  stale_label_at_sensitive_serving: restrict
  raw_payload_in_inventory_or_audit: forbidden

replica_contract:
  required:
    - sourceAssetRef
    - replicaRef
    - replicaType
    - tenantScopeRef
    - dataCategoryRefs
    - sensitivityRef
    - classificationVersion
    - transformationRef
    - purposeRefs
    - destinationRegionRef
    - approvedRecipientRefs
    - retentionPolicyRef
    - ownerRef
    - sourceVersionWatermark

rules:
  - id: FULL_COPY_INHERITS_CLASSIFICATION
    when: { transformation: full_fidelity }
    decision: preserve_source_sensitivity_and_categories

  - id: TRANSFORMED_COPY_REQUIRES_REVIEW
    when:
      transformation_any: [mask, tokenize, aggregate, anonymize, join]
    require:
      - approved_transformation_version
      - output_content_assessment
      - reidentification_risk_review
      - purpose_and_recipient_review
    otherwise: preserve_or_restrict_source_classification

  - id: CROSS_REGION_REPLICA
    when: { destination_different_region: true }
    require:
      - approved_location_policy
      - approved_processor_or_account
      - key_and_access_review
      - retention_and_delete_plan
    otherwise: deny

  - id: RECLASSIFICATION_PROPAGATION
    when: { source_classification_changes: true }
    actions:
      - identify_replica_targets
      - restrict_unverified_sensitive_egress
      - apply_destination_labels_and_access
      - verify_target_policy

  - id: RESTORE_POLICY_GATE
    when: { event: restore_or_failover }
    require:
      - current_catalog_and_deletion_ledger
      - revocation_and_correction_reconciled
      - tenant_purpose_access_policy_current
      - verification_before_serving

governance:
  destructive_actions_require_scoped_approval: true
  distinguish_acknowledged_applied_verified: true
  audit_metadata_only: true
  verify_effective_permissions_not_tags_alone: true
~~~

### 26.1. Mapping to enforcement

Policies must wire into **IaC, replication adapters, catalogs/PDPs, DB/IAM/object PEPs, KMS, export services, and restores**. Metadata tags are not permissions. Verify which targets actually enforce rules.

### 26.2. When destinations have coarser taxonomies

Never map Restricted down to Internal because a destination has fewer label tiers. Use a **higher baseline or deny serving**, storing detailed classification metadata externally with owner review.

## 27. Java/Spring Boot: replica decision model

The template below is **illustrative architecture** with domain interfaces requiring implementation and testing; it is not a standalone compilable app.

~~~java
import java.util.List;

public enum ReplicaKind {
    SYNC_READ, ASYNC_READ, DR_STANDBY,
    BACKUP_SNAPSHOT, OBJECT_COPY,
    CDC_MIRROR, DERIVED_PROJECTION, TEST_COPY
}

public enum ReplicaClassificationState {
    NEEDS_REVIEW, APPROVED, PROPAGATED,
    POLICY_ENFORCED, VERIFIED, CONFLICTED
}

public record ReplicaIntent(
    String sourceAssetRef,
    ReplicaKind kind,
    String destinationRef,
    String purposeRef,
    String transformationRef
) {}

public record ApprovedReplicaScope(
    String replicaRef,
    String sourceAssetRef,
    String tenantScopeRef,
    List<String> categoryRefs,
    String sensitivity,
    String approvedRegionRef,
    String policyVersion
) {}

public interface ReplicaClassificationPolicy {
    ApprovedReplicaScope requireApproval(
        AuthenticatedActor actor, ReplicaIntent intent);
}

public interface ReplicaProvisioningGateway {
    void createWithApprovedControls(ApprovedReplicaScope scope);
}

public final class ReplicaCreationService {
    private final ReplicaClassificationPolicy policy;
    private final ReplicaProvisioningGateway provisioner;

    public ReplicaCreationService(
            ReplicaClassificationPolicy policy,
            ReplicaProvisioningGateway provisioner) {
        this.policy = policy;
        this.provisioner = provisioner;
    }

    public String requestReplica(
            AuthenticatedActor actor, ReplicaIntent intent) {

        // Resolve tenant/owner/labels/retention from trusted sources.
        ApprovedReplicaScope approved =
                policy.requireApproval(actor, intent);

        // Provision replica under approved controls.
        provisioner.createWithApprovedControls(approved);

        // Create API success does not mean VERIFIED.
        return approved.replicaRef();
    }
}
~~~

### 27.1. Production requirements

Implement **authorization, catalog/lineage approvals, idempotency and outbox, retries/version checks, field transformations, IAM/KMS policies, audits, per-target verification, label/correction/deletion propagation, and restore gates**. Never accept client-supplied physical destinations or classifications to provision production access.

### 27.2. Never copy raw data into orchestration requests

`ReplicaIntent` carries refs only; data-plane workers handle payloads inside authorized boundaries. Never log raw documents or encryption keys in exceptions/metrics.

## 28. SQL inventory and classification drift detection

A relational registry may store:

~~~text
data_assets(
  asset_ref, source_system_ref, owner_ref,
  taxonomy_version, label_revision,
  sensitivity_ref, category_refs, purpose_refs
)

replica_assets(
  replica_ref, source_asset_ref, replica_kind,
  tenant_scope_ref, destination_ref, region_ref,
  label_revision, effective_label_ref,
  lifecycle_state, policy_version
)

replica_lineage_edges(
  edge_ref, source_ref, destination_ref,
  transformation_ref, source_version_watermark
)

replica_policy_verification(
  evidence_ref, replica_ref, target_ref,
  checked_policy_version, observed_state,
  method_ref, checked_at
)

replica_review_actions(
  action_ref, replica_ref, action_type,
  owner_ref, decision_ref, state, evidence_ref
)
~~~

Tables hold **refs and metadata only**, never raw phones, addresses, documents, or KMS keys.

### 28.1. Querying replicas needing review

~~~sql
-- Illustrative example assuming monotonically increasing revisions
-- within the same classification system.
SELECT
    r.replica_ref,
    r.source_asset_ref,
    r.destination_ref,
    r.label_revision
FROM replica_assets r
JOIN data_assets s
  ON s.asset_ref = r.source_asset_ref
WHERE r.label_revision < s.label_revision
   OR r.effective_label_ref IS NULL
   OR r.lifecycle_state = 'NEEDS_REVIEW';
~~~

If revisions are semver/hash strings or come from independent catalogs, **never compare with `<`** as shown. Use purpose-built mappings/revisions. Moreover, matching revisions **do not suffice** to prove destination ACLs/KMS/retention are right.

### 28.2. Per-target verification via approved states

~~~sql
-- Pseudo SQL; never let clients submit pass flags.
UPDATE replica_review_actions
SET state = 'VERIFIED',
    evidence_ref = :trusted_evidence_ref
WHERE action_ref = :trusted_action_ref
  AND replica_ref = :trusted_replica_ref
  AND state = 'APPLIED'
  AND :server_verified_control_checks = TRUE;
~~~

Production requires **actor/tenant authorization, optimistic locking, transactions/audits, and precondition checks**. Server-side verifiers generate independent evidence rather than trusting a user request saying "checked".

## 29. Automation: synchronizing labels and checking drift

An orchestrator can handle **source classification changed**, **replica created**, **failover**, **retention changed**, or **restore** events:

~~~text
function reconcileReplicaClassification(event):
    verifyTrustedSourceAndSchema(event)
    source = catalog.resolveApprovedSource(event.sourceAssetRef)
    targets = lineage.listDescendants(source.assetRef)

    for target in targets:
        current = registry.loadTargetState(target)

        if target.owner missing or tenantScope invalid:
            restrictSensitiveServing(target)
            createOwnerReview(target)
            continue

        effective = evaluateContentsAndTransformation(
            source, target, approvedCategoryEvidence
        )

        if effective.unknown or effective.conflicted:
            restrictSensitiveServing(target)
            scheduleClassificationReview(target)
            continue

        decision = policy.evaluate(
            source, target, effective,
            approvedPurposeAndRecipient(target),
            currentRetentionAndHoldState(target)
        )

        if not decision.authorized:
            restrictOrContainTarget(target)
            createScopedRemediation(target)
            continue

        if target.classificationRevision behind decision.revision:
            applyLabelsAndControlsIdempotently(target, decision)

        verification = verifyDestinationEffectivePolicy(target)
        recordEvidencePerTarget(
            target.ref, verification.method, verification.outcome
        )

        if verification.outcome not VERIFIED:
            markPendingWithOwnerAndRetry(target)

    recordUnknownCopyLocations(source.assetRef)
~~~

### 29.1. Do not create extra copies on retries

Connector timeouts after replica creation yet before ACK can cause retries that spawn 10 snapshots. Use **idempotency keys, targetRef/version, and provider reconciliation**, never treating `UNKNOWN` as not executed.

### 29.2. Block exposure before finishing tag updates

For high-risk replicas with broken ACLs, **restricting exports/serving** may need to happen before tags finish updating. Ensure authorized critical workflows remain operational instead of blindly breaking the entire system.

### 29.3. Rollbacks must not resurrect broad permissions

Rolling back a policy update must never restore old IAM grants, deletion states, or data labels. Rollbacks must evaluate **current purposes, revoked actors, and classification revisions**.

## 30. Per-replica review workflow and evidence

A practical workflow:

1. **Scope:** Source, `replicaRef`, asset/field/category, tenant, purpose, location, and snapshot/version.
2. **Discover:** Replicas, versions, derivatives, consumers, external copies, and unknowns.
3. **Classify:** Actual contents, source labels, transformations, joins, and re-identification risk.
4. **Compare:** Source classification against target metadata **and effective controls**.
5. **Decide:** INHERIT, RECLASSIFY, RESTRICT, TRANSFORM, MIGRATE, DISPOSE, ESCALATE.
6. **Approve:** Authorized approver for sensitive, destructive, or cross-region changes.
7. **Apply:** Labels, ACL/IAM, KMS grants, field policies, networks, retention, DLP.
8. **Verify:** Effective read/export access, label propagation, and cleanup/restore.
9. **Close:** Per-target evidence; record PENDING/UNKNOWN and next triggers.
10. **Reopen:** When schemas, purposes, processors, keys, regions, failovers, or classifications change.

### 30.1. Evidence record

~~~json
{
  "reviewRef": "REPLICA-REVIEW-DEMO-041",
  "sourceAssetRef": "ORDERS-PRIMARY-DEMO",
  "sourceLabelVersion": "CLASSIFICATION-V6",
  "targets": [
    {
      "replicaRef": "READ-REPLICA-DEMO",
      "classificationState": "VERIFIED",
      "verificationMethod": "effective_read_permission_probe",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "replicaRef": "BACKUP-SNAPSHOT-DEMO",
      "classificationState": "POLICY_ENFORCED",
      "restoreGateState": "PENDING",
      "evidenceRef": "EVIDENCE-DEMO-102"
    },
    {
      "replicaRef": "EXTERNAL-PROCESSOR-DEMO",
      "classificationState": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Never include raw values, documents, tokens, or keys in evidence. AssetRefs and target metadata remain sensitive and need dedicated permissions/retention.

### 30.2. Do not conflate states

| State | Meaning |
| --- | --- |
| REQUESTED | Label propagation or policy change requested |
| ACKNOWLEDGED | Connector received request |
| APPLIED | Destination wrote new metadata/config |
| POLICY_ENFORCED | PEP and permissions recorded active |
| VERIFIED | Verifier tested exact target/scope/version |
| PARTIAL | Some targets passed, others did not |
| UNKNOWN | Lacks evidence |
| CONFLICTED | Labels/owners/policies disagree |

**A right tag does not prove right effective access**, and a provider ACK does not prove all of their copies were handled.

## 31. Monitoring and replica classification program metrics

| Metric | Question | Limitation |
| --- | --- | --- |
| Inventory coverage | How many replicas have owners/lineage? | Inventory may miss shadow copies |
| Unclassified replicas | How many copies lack authoritative labels? | Zero does not guarantee safety |
| Label propagation lag | How long until label upgrades reach targets? | Differs from access revocation lag |
| Policy enforcement lag | How fast do ACL/KMS/PEP update? | Tag applied is insufficient |
| Conflicts awaiting review | How many label mismatches exist? | Separate false positives |
| Cross-region high-sensitivity copies | Where do sensitive replicas reside? | Location alone does not determine validity |
| Cross-account raw grants | Who holds decrypt/export rights? | Encryption does not stop authorized principals |
| Replicas without retention owner | Which snapshots are unowned? | Never blindly delete under holds |
| Correction/deletion drift | Are source changes missing at targets? | Source updated is insufficient |
| Nonprod raw production copies | How many unaddressed test clones exist? | "Test" filename does not prove synthetic |
| Restore classification gate failures | Did DR restores have wrong labels/grants? | RPO/RTO do not measure permissions |
| Unverified external copies | Which recipients lack evidence? | ACK differs from VERIFIED |
| Raw values in logs/caches | Are there unintended derivatives? | Detectors can miss items |
| Time to restrict after reclassify | Was raw serving blocked fast enough? | One SLA does not fit every category |
| Field minimization by purpose | Did BI/notifications drop unneeded raw data? | High labels do not replace data reduction |

### 31.1. "100% tagged" is not enough

A system with every replica tagged Restricted where every developer still holds raw SQL `SELECT` is insecure. Measure **lineage, classification accuracy, effective permissions, copy reduction, drift, and verified remediation** together.

### 31.2. Metrics must also be minimized

Never use raw emails/phones/customerRefs as high-cardinality metric labels. Use appropriate **asset classes, categories, policy versions, destination groups, states, and count bands**, with access control on observability.

## 32. End-to-end test suite

| Scenario | Expected outcome |
| --- | --- |
| Full read replica of Confidential data | Retains label and baseline protection |
| Encrypted copy | Never auto-downgraded to Public |
| ZIP/compressed snapshot | Classified by content |
| CDC before/after raw contact | Events/DLQs appropriately protected |
| Regional aggregate | Group size and inference risk reviewed |
| Guessable email hash | Never treated as anonymous |
| Tokenized ID with mapping | Mapping/linkability controlled |
| OCR text from PDF | Labels/source lineage recorded |
| Vector chunks containing subjectRef | Derived privacy review |
| Mixed backup containing Restricted | Storage baseline sufficiently strong |
| Source upgraded Internal → Restricted | Raw restricted before target policy passes |
| Source downgraded Restricted → Internal | Derivatives not downgraded without review |
| Catalog and scanner conflict | RESTRICT/REVIEW, never default Public |
| Data event arrives before label event | Never open raw using stale policy |
| Sync replica with broad SQL role | Effective access test catches |
| Async replica slow on revocation | Serving gate/deny per scope |
| Unapproved cross-region | Provisioning/share blocked |
| Object tag right yet ACL public | Verification fails |
| New object version keeps old tag | Version reconciliation |
| DR standby promoted | Labels, keys, IAM, and API gates pass |
| Failback from old primary | Reapply revocations/deletions/corrections |
| Old snapshot restore | Ledger reconciliation before serving |
| Record under hold | Preserved strictly in hold scope |
| Other records not under hold | Not all kept due to one hold |
| Production DB cloned to staging | Never treated as synthetic test data |
| Staging uses production KMS key | Separation test fails |
| Source deleted, stale CDC update arrives | Data does not resurrect |
| Source fixes identity mismatch | Derived copies corrected/retracted |
| Partner only ACKs tag change | PENDING verification |
| Cache shares raw data across users | Isolation/deny test |
| Tagged Confidential yet broad direct SQL | Policy verification fails |
| Client sends `label=Public` | Untrusted |
| Catalog timeout | Risk-appropriate fail-safe |
| Retry replica creation after lost ACK | No duplicates |
| Copy lacks owner | Escalated, not auto-approved |
| Retention expired yet hold active | Preserved within scope |
| Shared key across many backups | No blind crypto-erasure |
| DR sandbox cleanup | Evidence and lifecycle |
| SIEM log holds raw sample | Test detects out-of-scope copy |

### 32.1. Given–When–Then

~~~text
Given:
  - Orders primary has Confidential contact
  - read replica receives full copy in approved region
When:
  - replica is created or promoted
Then:
  - labels and baseline policies match source
  - direct SQL/raw export grants are inspected
  - no downgrade for being read-only

Given:
  - source upgrades evidence document to Restricted
  - warehouse still runs Internal policy
When:
  - label propagation and reconciliation run
Then:
  - restrict raw serving while pending
  - assign owner/action and label revision
  - mark VERIFIED only after effective PEP test

Given:
  - source deleted per approved decision
  - old backup snapshot is restored
When:
  - recovery prepares to open traffic
Then:
  - reapply current deletion/correction/revocation state
  - reconcile labels, KMS, and IAM
  - never serve disposed raw data

Given:
  - analytics output has only region and counts
  - one region has exactly one subject
When:
  - label downgrade is proposed
Then:
  - review inference/differencing risk
  - do not treat aggregate as anonymous automatically
  - decision carries evidence and version
~~~

## 33. Case study: classifying copies in a logistics platform

The system stores:

~~~text
orders_primary(
  order_ref, tenant_ref, customer_ref,
  recipient_phone, delivery_address,
  delivery_note, status, completed_at
)

shipment_evidence(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classification, version
)

replica_registry(
  replica_ref, source_asset_ref, replica_kind,
  destination_ref, region_ref, label_version,
  purpose_ref, retention_ref, owner_ref
)

classification_decisions(
  decision_ref, scope_ref, label_ref,
  source_version, approved_by_ref
)
~~~

### 33.1. Topology and findings

1. **Primary** stores contacts, addresses, free-text notes, and evidence docs.
2. **Read replica A** syncs asynchronously for Support, with a broad SQL role.
3. **DR standby B** in another region has a KMS key yet lacks a catalog owner.
4. **Warehouse C** receives full `OrderEntity` via CDC even though reports need only region/status.
5. **Object replica D** replicates documents; some object tags carry old versions.
6. **OCR/search E** builds searchable text and autocomplete.
7. **Vector store F** holds embeddings/chunks for RAG.
8. **Backup G** holds snapshot/incremental chains with separate retention.
9. **Staging H** clones production snapshots for debugging, open to developers.
10. Some trips finished yet couriers retain old tokens.
11. Data owner upgrades evidence documents from Confidential to Restricted.
12. A data disposition requires deleting raw contacts from search/warehouse; evidence under hold must stay strictly scoped.

### 33.2. Review matrix

| Replica | Content/function | Conclusion/required actions |
| --- | --- | --- |
| A | Full read copy | Inherit label; audit SQL grants, stale policy |
| B | DR full copy | Inherit label; owner/region/KMS, restore test |
| C | Raw CDC warehouse | Classify per content; minimize producer/ETL projection |
| D | Image objects/versions | Label per documents; inspect tags, ACLs, EXIF |
| E | OCR/suggest | Sensitive and discoverable; restrict queries + deletions |
| F | Embeddings/chunks | Review data linkage, purpose, and lifecycle |
| G | Backup | Baseline per content; retention/hold + restore gates |
| H | Nonprod raw clone | Not synthetic; replace with fixtures or exceptions |

### 33.3. Implementation plan

1. Inventory primary and A–H, recording **replica kind, source lineage, owner, tenant, region, transformation**.
2. Capture classification policies/revisions and field categories without copying raw data into the registry.
3. Check purposes/recipients across Support, DR, BI, OCR, RAG, and tests.
4. For A/B/G, preserve source baselines and audit **SQL/IAM/KMS/DR permissions**.
5. For C, minimize CDC payloads/reports to status + region; handle historical data.
6. For D/E/F, apply labels per source and actual content; restrict API/search access.
7. For H, stop raw cloning; generate synthetic data and clean up excess copies per policy.
8. Propagate the new Restricted label, restricting egress where target policies lag.
9. Test retention/holds on specific evidence documents without blanket deletion.
10. Verify source correction/deletion events cannot be resurrected via replay.
11. Drill restoring B/G with current labels and revocation/deletion ledgers.
12. Record VERIFIED/PENDING per target with owners and evidence methods.
13. Run negative tests across direct SQL, API, BI, search, OCR, vector, exports, and staging.
14. Close the review once in-scope targets are verified; leave unfinished items `PARTIAL`.

### 33.4. Sample evidence

~~~json
{
  "reviewRef": "REPLICA-REVIEW-DEMO-041",
  "sourceRef": "ORDERS-PRIMARY-DEMO",
  "decisionVersion": "CLASSIFICATION-V6",
  "targets": [
    {
      "replicaRef": "READ-A",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-A"
    },
    {
      "replicaRef": "DR-B",
      "result": "POLICY_APPLIED_RESTORE_TEST_PENDING",
      "evidenceRef": "EVIDENCE-B"
    },
    {
      "replicaRef": "WAREHOUSE-C",
      "result": "PARTIAL_REMEDIATION",
      "evidenceRef": "EVIDENCE-C"
    },
    {
      "replicaRef": "STAGING-H",
      "result": "PENDING_DISPOSITION",
      "evidenceRef": null
    }
  ],
  "overallResult": "PARTIAL"
}
~~~

Never report global `VERIFIED` while H retains raw production clones or C holds historical contacts. **Right labels, right permissions, minimized data, and disposed copies** are distinct verification levels.

### 33.5. Self-check questions

1. How does a full replica differ from an aggregate derivative when selecting classification?
2. Does an encrypted backup automatically become Public? Why or why not?
3. What if a warehouse holds regional aggregates alongside `subjectRef`?
4. If a label is upgraded while the destination has not received it, what happens to raw serving?
5. What should be tested beyond RPO/RTO during failover?
6. Why does a `Restricted` object tag fail to prove ACL safety?
7. Do CDC before/after payloads need separate retention?
8. Where can OCR and embeddings of PDFs be sensitive?
9. Which ledgers must be reapplied on restore?
10. Is an external provider's ACK enough to close a review?
11. Distinguish label lag from revocation lag.
12. Why does a mixed-data backup need separate field/category metadata?
13. When is declassification justified?
14. Why is a staging clone not synthetic data?
15. When `active_delivery` purpose ends, should all DR backups be deleted immediately?

## 34. Common mistakes

**Mistake 1 — "The copy is only for performance scaling, so it needs no label."** Full replicas still hold raw data and distinct read paths.

**Mistake 2 — "Encryption is enough to downgrade to Public."** Ciphertext, key grants, and metadata remain sensitive.

**Mistake 3 — "Primary tags are right, so replicas are protected."** Verify propagation and effective controls.

**Mistake 4 — "Synchronous replication syncs IAM too."** Data and policies can drift.

**Mistake 5 — "Masking one field makes data anonymous."** Joins, free text, low entropy, and small groups retain risk.

**Mistake 6 — "Backups aren't searchable, so they're less sensitive."** Restores/dumps recover raw records.

**Mistake 7 — "Staging is exempt from classification."** Production snapshots remain real data.

**Mistake 8 — "Right tag equals right permissions."** ACLs/KMS/DB/API enforce independently.

**Mistake 9 — "A high label replaces purpose."** Field/recipient/action/retention specifics are still needed.

**Mistake 10 — "Source deleted means all copies cleaned."** CDC backlogs, snapshots, and external copies remain.

**Mistake 11 — "Failover only changes IPs."** Promotion alters serving boundaries and permissions.

**Mistake 12 — "Provider ACK means processed."** ACK differs from APPLIED/VERIFIED.

**Mistake 13 — "Scanner finds no matches means no sensitive data."** False negatives always happen.

**Mistake 14 — "Source downgraded so downgrade all derivatives."** History/joins can differ from current source.

**Mistake 15 — "100% tagged means compliant."** Purpose, permissions, and runtime evidence remain necessary.

## 35. Replica classification implementation checklist

- **Inventory:** `source/replicaRef`, owner, tenant, categories, copy graph captured.
- **Type:** Read/standby/backup/object/CDC/derived/test/provider copies clearly separated.
- **Lineage:** Edges, transformations, schemas/revisions, watermarks, recipients.
- **Content:** Assessed by real data, never bucket names/filenames alone.
- **Taxonomy:** Category, sensitivity, purpose, location, lifecycle separated.
- **Inheritance:** Full raw copies retain source baseline.
- **Transformation:** Downgrades happen only after review proving risk reduction.
- **Mixed data:** Storage baseline sufficient for most sensitive content.
- **Provenance:** Labels have owners, evidence, and resolved conflicts.
- **Propagation:** Mechanisms/lag/versions exist for labels and policies.
- **Serving gate:** Missing/stale labels never auto-open raw permissions.
- **Effective access:** DB, IAM, API, objects, and direct exports tested.
- **Location:** Regions/accounts/providers within approved scope.
- **Encryption:** Key scopes and plaintext paths, KMS/IAM grants clear.
- **CDC:** Before/after, retry/DLQ/replay, and lifecycles handled.
- **Derived:** OCR, search, embeddings, BI, caches, logs, and files covered.
- **Nonprod:** Synthetic prioritized; production clones require exceptions.
- **Retention:** Purpose/owner/expiry/holds per copy.
- **Deletion:** Tombstones/ledgers and per-target verification.
- **Restore:** Reapply current classifications, corrections, revocations.
- **Failover:** DR serves under accurate permissions and data lifecycles.
- **External:** ACK/APPLIED/VERIFIED clearly separated.
- **Evidence:** No raw PII/keys in audits; methods/scope recorded.
- **Monitoring:** Drift, stale grants, unknown owners, and overdue reviews tracked.
- **Tests:** Wrong tenant, recipient, label, restore, keys, and replay covered.
- **Closure:** Never self-mark `VERIFIED` while targets remain `PENDING`.
- **Next review:** Schema, owner, vendor, region, or retention changes trigger re-review.

## 36. Summary

**Replica classification** means determining and preserving **accurate classification, purpose, and effective protection levels across every data copy**, including transformed derivatives. Full replicas do not lose sensitivity simply by being encrypted, compressed, read-only, or saved for DR; aggregated/derived data may carry a different classification only after a grounded review of contents and linkability.

The operational practice chain runs: **source/replica and lineage inventory → analyze actual content/transformation → inherit or review labels → verify region/recipient/IAM/KMS/PEP → propagate revisions and resolve drift → govern retention, holds, and deletions/corrections → test failover/restore → record per-target evidence**.

Outcomes succeed when **source labels are never lost, derived copies never open backdoors to raw data, classification updates propagate promptly, and restores never resurrect data or permissions already marked for removal or revocation**. Reporting must honestly distinguish **metadata propagated, policies enforced, effective controls tested, and copies still unverified**, rather than collapsing every state into "completed."
