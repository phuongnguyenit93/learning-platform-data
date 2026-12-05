# Moving Data to a New Scope, Collection, or Bucket

In the **Evolution and Migration** chapter of **SPRING_DATA_COUCHBASE**, not every data change is just modifying a few JSON fields. As a system grows, teams may want to split business domains, tighten access control, change TTL policies, adjust resource isolation, or reorganize queries by moving documents from an **existing bucket, scope, or collection into a new keyspace**.

For example, customer data currently lives in `appdata.crm.customers`; the new architecture wants profile information in `appdata.identity.profiles`. Such a move affects **document identity, Repository/Template mapping, SQL++ indexes, RBAC permissions, TTLs, active writers, rollback options, and verification methods**. Copying thousands of JSON documents to a new collection does not by itself mean the application can safely switch reads and writes over.

This is a practical lesson on **planning and executing keyspace migrations** in Couchbase, combining Spring Data Couchbase knowledge across document mapping, Repositories, `CouchbaseTemplate`, SQL++, CAS, TTL, transactions, and reactive APIs. It distinguishes:

- **Initial copy/backfill:** creating corresponding documents in the target.
- **Catch-up/synchronization:** handling creates, updates, and deletes occurring during the copy.
- **Cutover:** transferring read/write ownership to the target and verifying results.
- **Rollback or forward recovery:** reverting or fixing issues without losing valid post-cutover writes.
- **Contract/decommission:** removing the source only once rollback is no longer needed and full evidence exists.

**Core principle:** the same `@Id` string in two different collections **is not the same document**. Two independent write calls to source and target **do not automatically form an atomic transaction**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **bucket, scope, collection**, and true document identity by keyspace.
2. Analyze reasons for moving data: authorization, domain boundaries, TTLs, indexes, retention, workload isolation, and operations.
3. Choose among **same-bucket migration**, **cross-bucket migration**, **same-cluster**, or **cross-cluster migration**.
4. Inventory data and metadata beforehand, including `_class`/type aliases, CAS, expiration, indexes, and RBAC.
5. Prepare the target keyspace and Spring Data mappings so Repository/Template/SDK code never writes to the wrong place.
6. Distinguish **safe frozen-write copies** from **online migrations** with concurrent updates.
7. Implement **insert-only** KV copies and handle idempotency and key collisions intentionally.
8. Protect payloads and invariants when changing key patterns or JSON shapes.
9. Explain why **source CAS cannot be used as target CAS**, and what to do when the source changes during copying.
10. Design inventory, manifests, checkpoints, retry queues, and unique-key progress tracking.
11. Handle **creates/updates/deletes/expiries** during catch-up, avoiding “ghost” documents in the target.
12. Understand conditions and limitations of dual-writes, same-cluster transactions, XDCR/change streams, and outboxes.
13. Build **read routing, write ownership, canaries, and feature flags** for controlled cutovers.
14. Test Spring Data mapping, SQL++ indexes, TTL, tenant isolation, consistency, and concurrency.
15. Design pre- and post-cutover rollbacks, backup/restore rehearsals, RPO/RTO, and source cleanup procedures.

## 2. Running Example: Moving Customers to Identity Profiles

The legacy system stores:

```text
Cluster: couchbase-prod
Bucket:  appdata
Scope:   crm
Collection: customers

Document key: customer::tenant-a::C001
```

Sample document:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "customerId": "C001",
  "displayName": "Nguyễn Thu Hà",
  "email": "ha@example.test",
  "status": "ACTIVE",
  "loyaltyPoints": 120,
  "customAttributes": {
    "preferredLanguage": "vi"
  }
}
```

The new design wants:

```text
Cluster: couchbase-prod
Bucket:  appdata
Scope:   identity
Collection: profiles

Document key: profile::tenant-a::C001
```

Target document in the new version:

```json
{
  "docType": "profile",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "customerId": "C001",
  "displayName": "Nguyễn Thu Hà",
  "contact": {
    "emailRaw": "ha@example.test"
  },
  "status": "ACTIVE",
  "customAttributes": {
    "preferredLanguage": "vi"
  }
}
```

**This is a keyspace move combined with a projection change.** `loyaltyPoints` is no longer present in the target profile; if the business still uses loyalty points, you must identify **another source of truth** or maintain that field in a separate aggregate. Never silently drop a field and claim all data was migrated successfully.

To make verification clear, this lesson uses two modes:

- **Option A — copy with identical key and identical JSON:** illustrates safe collection migration on static data.
- **Option B — change key and shape:** models domain refactoring; requires mapping, canonical comparisons, and an explicit ownership plan.

## 3. What Do Bucket, Scope, and Collection Mean?

Couchbase organizes data hierarchically:

```text
Cluster
  Bucket
    Scope
      Collection
        Document key -> JSON / binary value + metadata
```

| Component | High-level role | Migration impact |
| --- | --- | --- |
| **Bucket** | Data space with bucket-level storage/resource/policy settings | Can change topology, quotas, durability/expiry defaults, replication, and ops plans |
| **Scope** | Groups collections by business domain and RBAC boundary | Requires updating mappings, RBAC, and query targets |
| **Collection** | Independent keyspace holding documents | Requires keyspace changes and checking indexes/TTLs/metadata |
| **Document key** | Unique ID within a collection | Not unique across collections |
| **CAS** | Version token for a single document revision | Not a stable ID to carry over to the target |
| **Expiration** | Metadata defining when a document expires | Can be lost or altered on copy unless handled explicitly |

The true identity of a record is:

\[
(\text{bucket},\ \text{scope},\ \text{collection},\ \text{documentKey}).
\]

Therefore:

```text
appdata.crm.customers / customer::tenant-a::C001
appdata.identity.profiles / customer::tenant-a::C001
```

are **two distinct documents** even though their key strings are identical.

### 3.1. Do Not Confuse Moving Collections With Changing Schemas

- **In-place schema change:** document keeps the same keyspace, JSON changes.
- **Keyspace move:** different target collection/bucket; JSON may stay identical.
- **Key + schema change:** changes both identity and content.
- **Split aggregate:** one source document becomes multiple target documents.
- **Merge aggregate:** multiple sources combine into one target.

Complexity rises sharply from a 1:1 copy to splits/merges; never use the same simplistic script for all of them.

## 4. Reasons to Move Data and Success Criteria

Never migrate merely because “a new scope looks cleaner.” Require concrete goals:

| Goal | Example | Proof of success |
| --- | --- | --- |
| Domain separation | CRM and identity have distinct lifecycles | Each service mutates only its owned aggregates |
| Tighter RBAC | Customer API needs no access to payment data | Permissions verified with negative tests |
| Retention policies | Profiles persist long-term; sessions have TTLs | Post-copy expiry/retention matches policy |
| Dedicated indexes | Profiles queried by `displayName` | New indexes serve the expected query plans |
| Workload isolation | A new bucket has separate quotas | Latency, memory, disk, backpressure within SLOs |
| Key pattern change | Short IDs to tenant-prefixed keys | Zero collisions, zero cross-tenant leakage |
| Model normalization | `profile` separated from loyalty | Every field has a clear source of truth |
| Service replacement prep | Read/write cutover to new module | Canaries + reconciliation pass, rollback plan verified |

**Define “done” by data integrity and application behavior**, not by how many rows were inserted into the target.

## 5. Keyspace Migration Patterns

| Migration type | Example | Key considerations |
| --- | --- | --- |
| **Collection → collection (same scope)** | `crm.customers` → `crm.customers_v2` | Mappings, indexes, RBAC, TTL, read routing |
| **Scope → scope (same bucket)** | `crm.customers` → `identity.profiles` | Domain boundaries, type discriminators, permissions, ownership |
| **Bucket → bucket (same cluster)** | `appdata` → `identitydata` | Resources, quotas, expiry defaults, durability, transaction support per version |
| **Bucket/collection → another cluster** | Cluster A → Cluster B | Networking, replication/capture, consistency, cutover, disaster recovery |
| **One collection → many collections** | Customer → profile + preferences | Multi-document invariants, duplicates, partial copies |
| **Many collections → one collection** | Profile + contact → person | Collisions, precedence, data lineage |

An important distinction: **being on the same cluster does not automatically mean every Spring Data API supports a single transaction spanning arbitrary keyspaces**. Verify exact capabilities across your Couchbase Server, SDK, and Spring Data versions, bucket/scope/collection setup, and operation types.

## 6. Offline or Online?

### 6.1. Offline / Maintenance Window

Stop all relevant writers, take a backup, copy source → target, verify, and cut over.

**Pros:** fewer races, simpler consistency reasoning, simpler rollback before opening new writes.

**Limitations:** downtime or queued backlogs; TTLs continue ticking; you must verify **all** writers truly stopped, including background jobs, message consumers, and admin scripts.

### 6.2. Online Migration

Applications keep serving reads/writes during the copy. Requires:

- Source/target-compatible readers.
- Checkpointed initial copy.
- Catch-up for **creates, updates, deletes, and expirations**.
- Guards preventing writers from hitting the wrong source or target at cutover.
- A **write barrier, brief quiesce, or change-stream position** sufficient for final verification.
- Longer reconciliation and monitoring than a one-shot copy.

### 6.3. Choosing Based on Requirements

For high-value business data of manageable size where downtime is acceptable, **offline is usually safer** than an unproven complex online setup. When online is mandatory, proceed only with **a defined source of truth, delta sync, and rehearsed rollback logic**.

## 7. Pre-Migration Inventory: Data and Metadata

Your inventory should capture at least:

1. **Source locator:** exact cluster, bucket, scope, collection.
2. **Target locator:** keyspace name, version, capacity, expected TTL.
3. **Key patterns:** prefixes, tenants, lengths, special characters, collision risks.
4. **Document types:** `docType`, Spring Data `_class` or type aliases if used.
5. **Schema versions:** missing fields, nulls, wrong types, future versions, nested JSON.
6. **Non-JSON payloads:** binary/string/serialized entries where `contentAsObject()` cannot be assumed.
7. **CAS and expiration:** source metadata and target retention policy per data class.
8. **Indexes:** primary/secondary indexes, queries, FTS, or analytics tied to the keyspace.
9. **Access control:** RBAC, service accounts, multi-tenant boundaries.
10. **Workload:** read/write QPS, hot keys, batch/concurrency limits, p95/p99 latency.
11. **Domain relations:** cross-collection references, linked IDs, counters/ledgers.
12. **Replication/backup:** backup repos, XDCR/streaming if present, restore drills.
13. **Other writers:** API pods, scheduled jobs, stream consumers, import tools.
14. **Retention/compliance:** archives, deletion requests, PII handling in lab environments.

An often-missed inventory item is **documents with colliding IDs across multiple types** in an old collection. If the target key mapper uses only `customerId`, they can collide on the same target key.

## 8. Inventory Queries on the Source Keyspace

Example counting documents by `docType` and `schemaVersion`:

```sql
SELECT IFMISSINGORNULL(c.docType, "MISSING") AS typeLabel,
       IFMISSINGORNULL(c.schemaVersion, "MISSING") AS versionLabel,
       COUNT(1) AS n
FROM `appdata`.`crm`.`customers` AS c
GROUP BY IFMISSINGORNULL(c.docType, "MISSING"),
         IFMISSINGORNULL(c.schemaVersion, "MISSING");
```

Query fetching a batch of candidates:

```sql
SELECT RAW META(c).id
FROM `appdata`.`crm`.`customers` AS c
WHERE c.docType = "customer"
ORDER BY META(c).id
LIMIT $batchSize;
```

**Do not assume** a suitable index already exists. Run `EXPLAIN` and build approved indexes—such as an index on `docType` to support filtering.

### 8.1. Caveats on Counting Queries

- Queries filtering `docType="customer"` miss documents lacking the discriminator.
- Secondary indexes can lag; scan consistency is a **per-query property**, not an immutable cross-query snapshot.
- Seeing `n=100000` does not prove all 100,000 keys still exist when copying runs.
- SQL++ with `REQUEST_PLUS` does not create a transaction or global write barrier.
- Never use inconsistent `COUNT(*)` checks taken at different times as proof of 1-to-1 parity while live writes continue.

## 9. Preparing the Target: More Than Creating an Empty Collection

Before copying:

| Item | Questions to answer |
| --- | --- |
| Bucket | Are RAM/disk quotas, replicas, durability, and maxTTL compatible? |
| Scope/collection | Created with exact name/case and proper scope RBAC? |
| Default/max TTL | Which expiries stay preserved vs. changed by policy? |
| Indexes | Which indexes and plans serve v2 queries? |
| Type metadata | Are Spring Data `_class`/type aliases compatible between source and target? |
| Security | Does app v2 have least privilege; are app v1 writes blocked on target? |
| Network | How does the SDK connect to target cluster/bucket topology/DNS/TLS? |
| Capacity | Can the target handle copy traffic + live traffic + index builds? |
| Backups | Is the new target enrolled in backup/restore policies? |
| Monitoring | Are p95/p99, error rate, and disk/replica health baselines ready? |

Never allow migration workers to **auto-create buckets or collections** on misconfiguration. Infrastructure creation requires review, naming standards, least privilege, and reversibility.

### 9.1. Scope/Collection Management Example

On Couchbase Server/SQL++ versions supporting collection DDL, administrative syntax may look like:

```sql
-- Illustrative DDL syntax; execute with admin privileges
-- and verify your Couchbase Server version before running.
CREATE SCOPE `appdata`.`identity`;

CREATE COLLECTION `appdata`.`identity`.`profiles`;
```

If the scope/collection already exists, do not blindly re-run creation DDL without checks. **Creating a new bucket** and configuring RAM, replicas, and TTL is a separate administrative task—never treat it as part of a data-mutation SQL++ transaction.

### 9.2. Target Indexes Differ From Source Indexes

For example, v2 readers look up profiles by tenant and status:

```sql
CREATE INDEX ix_profiles_tenant_status
ON `appdata`.`identity`.`profiles` (
    tenantId,
    status
);
```

Confirm the index is online/built and check query plans before cutover. An index on `crm.customers` **does not apply** to `identity.profiles`.

## 10. Spring Data Couchbase: Mappings Must Change Deliberately

Old entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class CustomerDocument {

    @Id
    private String id;

    private String tenantId;
    private String customerId;
    private String displayName;
    private String email;
    private String status;

    @Version
    private Long version;

    // Constructors, getters, setters per domain.
}
```

Target entity:

```java
@Document
@Scope("identity")
@Collection("profiles")
public class ProfileDocument {

    @Id
    private String id;

    private String tenantId;
    private String customerId;
    private String displayName;
    private Contact contact;
    private String status;

    @Version
    private Long version;
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface ProfileRepository
        extends CouchbaseRepository<ProfileDocument, String> {
}
```

**Note:** entity-routing annotations must be verified against your Spring Data version and bucket configuration. `@Scope` and `@Collection` annotations on an entity **do not automatically provision** target infrastructure, indexes, RBAC, or backup policies.

### 10.1. Changing Buckets Is Harder Than Changing Collections

A Spring Data configuration typically binds a default bucket to `CouchbaseTemplate`/repository infrastructure. Do not merely swap `@Scope` and `@Collection` and assume a repository switches to another bucket.

When the target lives in a new bucket, explicitly configure which `CouchbaseTemplate`/repository beans manage which bucket, how bean names are separated, and how accidental cross-bucket access is prevented. Across **multiple clusters**, transaction scope and client lifecycles add even more complexity.

### 10.2. `_class` / Type Alias Metadata

Spring Data Couchbase may use type-discriminator metadata for entity mapping and certain queries. A raw KV copy from `CustomerDocument` into a target intended for `ProfileDocument` can carry **stale type metadata**.

Therefore:

- Inspect actual documents for `_class`/type aliases per configuration.
- Test v2 Repositories reading from the target after copying, not just `SDK collection.get`.
- When transforming to a new entity class, define an explicit metadata policy instead of copying blindly.
- Derived queries and `@Query` methods may inject type filters; test on real data.
- Never treat a raw copied JSON document as proof that Spring Data v2 mapping works.

## 11. SDK Locators: Opening the Right Source and Target Collections

When source and target are in the same bucket:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;

Collection source = cluster.bucket("appdata")
        .scope("crm")
        .collection("customers");

Collection target = cluster.bucket("appdata")
        .scope("identity")
        .collection("profiles");
```

When the target is in a different bucket:

```java
Collection target = cluster.bucket("identitydata")
        .scope("identity")
        .collection("profiles");
```

When the target is on a **different cluster**, use independent client connections, credentials, TLS settings, and lifecycle management; never pass a `Collection` from the source cluster into calls meant for the target cluster.

### 11.1. Never Rely on Key Names Alone

The same `customer::tenant-a::C001` can exist in both source and target. Logging only the key without its keyspace can mislead operators into thinking data moved while the app still reads the source.

Log both the keyspace identifier and a policy-compliant anonymized key or correlation ID.

## 12. Identity Strategy: Keep the Key or Change the Key?

### 12.1. Keeping the Same Key

```text
Source:
  appdata.crm.customers / customer::tenant-a::C001

Target:
  appdata.identity.profiles / customer::tenant-a::C001
```

Pros: no key references need rewriting; straightforward 1:1 comparisons. Cons: key prefixes may still reflect the legacy domain.

### 12.2. Changing the Key for Domain Clarity

```text
customer::tenant-a::C001
    ->
profile::tenant-a::C001
```

When renaming keys, the mapping rule must be **injective across the migrated scope**: two distinct source keys must never map to the same target key unless performing an **intentional merge**.

### 12.3. Collision Example

```text
Source:
  customer::tenant-a::C001
  customer::tenant-b::C001

Wrong target key:
  profile::C001
```

Two tenants overwrite each other if the tenant segment is omitted from the target key. Never treat “last writer wins” as a migration strategy.

### 12.4. Persist Mappings When Supporting Links or Rollback

For complex ID transformations, maintain a durable mapping table:

```json
{
  "migrationId": "customer-to-profile",
  "sourceKeyspace": "appdata.crm.customers",
  "sourceKey": "customer::tenant-a::C001",
  "targetKeyspace": "appdata.identity.profiles",
  "targetKey": "profile::tenant-a::C001",
  "mappingVersion": 1
}
```

Do not treat the mapping table as the sole source of truth without audits and backups. Guard mappings against collisions and enforce uniqueness via keys or constraints per model.

## 13. Same-Key/Same-JSON Copy When All Writers Are Stopped

This is the **simplest** scenario to prove copy correctness:

```text
Preconditions:
  - Source writers are quiesced.
  - Source/target keyspaces are verified.
  - Copying JSON-only documents with no expiration.
  - No shape changes, no key changes.
  - Target is empty or existing payloads match identically.
```

Illustrative SDK code:

```java
package com.example.migration;

import com.couchbase.client.core.error.DocumentExistsException;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

public final class FrozenCollectionCopier {

    public enum CopyOutcome {
        INSERTED,
        ALREADY_MATCHING
    }

    private final Collection source;
    private final Collection target;

    public FrozenCollectionCopier(
            Collection source,
            Collection target) {
        this.source = source;
        this.target = target;
    }

    public CopyOutcome copyOne(String key) {
        GetResult read = source.get(key);

        // Use only for JSON within this exercise's scope;
        // source writes are paused and documents carry no TTL.
        JsonObject body = JsonObject.fromJson(
                read.contentAsObject().toString());

        try {
            target.insert(key, body);
            return CopyOutcome.INSERTED;
        } catch (DocumentExistsException duplicate) {
            JsonObject existing =
                    target.get(key).contentAsObject();

            if (!existing.equals(body)) {
                throw new IllegalStateException(
                        "Target key exists with different payload: " + key);
            }

            return CopyOutcome.ALREADY_MATCHING;
        }
    }
}
```

**Mandatory caveats:**

- This pattern is **safe only for TTL-free JSON, frozen source writes, and 1:1 copies**.
- `insert` is insert-only; it never overwrites differing target data.
- `JsonObject.equals` illustrates exact same-type comparison; when transforming schemas or using different serializers, implement a domain-accurate **canonical comparison**.
- If `target.insert` times out or loses acknowledgment, never assume the write did not apply. Look up and compare payload/ID before retrying.
- Source `read.cas()` **must never be passed to the target as CAS**.
- Copying JSON **does not copy all metadata** such as TTL, CAS, durability history, or index definitions.
- Non-JSON payloads need dedicated handling; never call `contentAsObject()`.
- This snippet demonstrates a single-key operation—it lacks inventory, checkpoints, retries, backups, read routing, and rollback.

### 13.1. Why Not Use Unconditional Upsert?

```java
target.upsert(key, body);
```

If a newer writer already updated the target, a stale copy can **overwrite valid data**. That is why initial copy paths typically use **insert-only**; existing differences are classified and routed to reconciliation under revision/conflict rules.

## 14. Key + Schema Transformations Require a Dedicated Converter

When the target is `profile` instead of `customer`, build a pure converter:

```text
Input:
  sourceKey + source JSON + source schema version

Output:
  targetKey + target JSON + mapping policy version
```

Pseudocode sketch:

```java
public record CopyPlan(
        String sourceKey,
        String targetKey,
        JsonObject targetDocument,
        String mappingVersion) {
}

CopyPlan transformCustomer(String sourceKey, JsonObject source) {
    // Pseudocode:
    // 1. Validate docType, tenantId, schema, customerId.
    // 2. targetKey = profile::<tenantId>::<customerId>.
    // 3. Map displayName/contact per approved rules.
    // 4. Adjust type discriminator for target Spring Data mapping.
    // 5. Never silently drop data lacking a new owner.
    // 6. Return deterministic CopyPlan with no DB/HTTP calls.
    throw new UnsupportedOperationException(
            "Implement verified mapping");
}
```

### 14.1. Not Every Field Moves Automatically

If the source contains `loyaltyPoints` while the target serves only identity, decide explicitly:

- Do points stay in `crm.customers`? If the source will be deleted, that is invalid.
- Do points move to `loyalty.accounts` via a separate migration?
- Are points a ledger projection that should be rebuilt?
- During transition, where does the application read points from?

A migration that only copies profiles may succeed for **profiles**, yet cannot authorize deleting the source until `loyaltyPoints` has a valid home.

### 14.2. Idempotent and Deterministic Converters

Given the same valid source snapshot, re-running conversion must yield the **exact same target key and payload**. Never generate random UUIDs or wall-clock timestamps inside the converter. If `migratedAt` is desired, isolate it as run/job metadata with clear semantics rather than changing payload hashes on every retry.

## 15. Source CAS vs. Target CAS: Never Carry Over the Token

CAS is a version token managed by Couchbase per document and keyspace. When `target.insert` creates a new document, the target receives a **brand-new CAS**.

| Purpose | Which token to use? |
| --- | --- |
| Update source doc if unmodified by others | `sourceGetResult.cas()` on **source keyspace** |
| Update target doc if unmodified by target writers | `targetGetResult.cas()` on **target keyspace** |
| Record which source snapshot was copied | Store source CAS as **opaque evidence/metadata**, never as target CAS |
| Order business events | Use **business-defined revisions/sequences**, never sort CAS |
| Prevent stale copy overwrites | Insert-only or target CAS + source version/order policy |
| Detect source changes mid-copy | Re-read source, compare CAS/shape per policy, schedule catch-up |

**Never copy source CAS into the target entity's `@Version` field** expecting optimistic locking to work. When migration creates target entities, Spring Data version mapping must initialize per target operation semantics.

## 16. TTL and Expiration Across Keyspace Moves

A document carrying a TTL in `crm.customers` may need to keep its original expiration time in `identity.profiles`, or adopt a new retention policy under an **approved decision**.

Copying JSON alone is not enough: TTL lives in **document metadata**, not necessarily inside a JSON field.

### 16.1. Three Policies to Distinguish

| Policy | Meaning |
| --- | --- |
| **Preserve absolute expiry** | Target expires around the same wall-clock time as source (per version support and resolution) |
| **Recalculate relative TTL** | Target receives a fresh duration starting from copy/cutover |
| **No expiry** | Target persists until explicitly deleted by another workflow |

This is a **retention-contract change**, not a harmless technical toggle.

### 16.2. Flow for Copying a Document With Expiry

```text
source KV get(key, request expiry metadata)
  -> read payload + expiry per API/version
  -> if source expired/deleted: apply delete policy
  -> transform payload
  -> target insert with appropriate expiration if supported by API
  -> readback target expiry + payload
  -> record VERIFIED status
```

In the Java SDK, fetching expiry metadata (e.g., via `GetOptions` requesting expiry) and setting expiry as a `Duration` or absolute instant depend on your exact SDK version. **Never copy only `JsonObject` and assume TTL was preserved.**

### 16.3. Bucket/Collection Expiry Defaults May Differ

When moving to a new bucket, `maxTTL` or default expiry settings can cause the target to:

- Expire earlier than the source.
- Never expire even though the source had a TTL.
- Be clamped by target bucket/collection TTL limits.
- Violate legal retention or security deletion policies.

Test actual expirations against your deployed version and configuration, rather than checking only an `expiresAt` field inside JSON.

### 16.4. Expiration During Migration

A source document can expire after discovery but before copy. If the target is still inserted from a stale snapshot, you can **resurrect expired data**. Establish explicit rules for expired documents, delete propagation, and timestamp checks.

## 17. Initial Copy: Inventory First, Mutate Second

A typical workflow:

```mermaid
flowchart TD
    A["Preflight source/target/backup"] --> B["Create manifest of candidate keys"]
    B --> C["Read source KV by key"]
    C --> D{"Exists and valid?"}
    D -->|"No"| E["NOT_FOUND / quarantine per policy"]
    D -->|"Yes"| F["Map key and JSON"]
    F --> G["Target insert-only"]
    G --> H{"Outcome"}
    H -->|"Inserted"| I["Readback/verify"]
    H -->|"Exists"| J["Compare payload or report collision"]
    H -->|"Timeout"| K["Re-read target; classify UNKNOWN"]
    I --> L["Persist per-key task result"]
    J --> L
    K --> L
    L --> M["Advance safe checkpoint"]
```

### 17.1. Scanning Early Does Not Freeze Data

If you build the manifest at 09:00 and copy at 10:00, the source can change in between. The manifest provides only a **candidate list**; it does not guarantee 09:00 values remain current or that keys created after 09:00 are included.

### 17.2. Readback Verification Is Required

`target.insert` returning successfully confirms the KV operation committed, yet you still must verify target mappings, schemas, and invariants before declaring completion. Especially after schema transforms, application code may fail even when raw SDK KV reads succeed.

## 18. Re-Runnable Worklists, Checkpoints, and Progress

Each source key maps to a stable task identity:

```json
{
  "migrationId": "customer-to-profile",
  "runId": "run-20261125-a",
  "sourceKeyspace": "appdata.crm.customers",
  "sourceKey": "customer::tenant-a::C001",
  "targetKeyspace": "appdata.identity.profiles",
  "targetKey": "profile::tenant-a::C001",
  "mappingVersion": "r3",
  "state": "PENDING",
  "attempts": 0,
  "sourceSnapshotCas": null,
  "lastError": null
}
```

Task states:

| State | Meaning |
| --- | --- |
| `PENDING` | Not yet processed |
| `CLAIMED` | Held by a worker with a lease |
| `COPIED` | Target mutation confirmed |
| `MATCHED_EXISTING` | Target already holds matching payload and policy permits |
| `RETRY_LATER` | Conflict/timeout/infra issue requiring retry |
| `SOURCE_GONE` | Source deleted/expired; needs delete policy |
| `COLLISION` | Incompatible existing target key/payload |
| `QUARANTINED` | Source data cannot be safely migrated |
| `VERIFIED` | Target/mapping/invariants verified |
| `FAILED_PERMANENT` | Stop/investigate per go/no-go policy |

**Never treat `COPIED` as `VERIFIED`.** And when a source vanishes, distinguish legitimate deletion from reading the wrong keyspace.

### 18.1. Crash After Insert Before Task ACK

```text
T1  Source read -> valid
T2  Target insert -> success
T3  Process crash
T4  Task remains PENDING
T5  Restart -> target exists
T6  Compare target against expected mapping
T7  If matching: VERIFIED, do not re-insert/upsert
```

This follows **at-least-once processing + idempotency**, just like in-collection backfills.

### 18.2. Never Advance Checkpoints Past Lost Tasks

If C101 succeeds, C102 hits a transient failure, and C103 succeeds, before advancing the cursor past C103 you must **persist C102 to the retry queue**. Advancing the cursor before persisting the retry task risks skipping C102 permanently.

## 19. Progress: Separate Copy, Verification, and Delta Lag

A transparent progress report includes:

```text
Run: customer-to-profile / run-20261125-a
Phase: INITIAL_COPY
Manifest candidates: 150000 unique source keys
Scanned: 124000
Copied confirmed: 120200
Matched existing: 1800
Verified: 118700
Retry pending: 950
Collision: 12
Quarantined: 28
Source-gone: 1010 (delete policy pending)
Delta lag: UNKNOWN
Cutover eligibility: NOT READY
```

These numbers are **illustrative only**; never add overlapping buckets into an ill-defined total. In real reports, state clearly whether each metric reflects **current task-state snapshots** or **cumulative event counters**, and avoid double-counting task replays.

### 19.1. “100% Copied” Is Not Enough

Even if the entire manifest is copied, if:

- The source received 20,000 additional updates.
- Delete events have not propagated.
- Target indexes are not ready.
- App v2 mapping fails due to `_class`.
- Legacy writers still write to the source.
- Rollback targets are unviable.

then the migration is **not eligible for cutover**.

## 20. Online Migration: Establish the Source of Truth

Ownership flow:

```mermaid
flowchart LR
    A["Application writers"] --> S["Source: crm.customers"]
    S --> C["Initial copy + change catch-up"]
    C --> T["Target: identity.profiles"]
    R["Read router"] --> S
    R -.-> T
```

During the copy phase, **the source is usually the source of truth**, meaning:

- Application writes commit primarily to the source under the existing contract.
- The target may temporarily lag.
- Use the target only for controlled shadow reads or canaries.
- Discrepancies are never “fixed” by letting the target overwrite the source without a conflict policy.
- Cutover requires an **explicit ownership handoff point**.

If both source and target accept independent writes without a synchronization protocol, you have created **two competing sources of truth**.

## 21. Online Catch-Up Must Include Creates, Updates, and Deletes

Many naive scripts only do:

```text
SELECT keys WHERE schemaVersion=1
COPY documents
```

That misses:

- **Creates:** new documents written after manifest creation.
- **Updates:** already-copied documents modified in the source.
- **Deletes:** documents deleted from the source yet still lingering in the target.
- **Expiries:** source expired while target stayed alive.
- **Key renames/moves:** old source key retired, new target key needed.
- **Merge/split changes:** transformed aggregates requiring target recomputation.
- **Event ordering:** older updates arriving after newer updates.

### 21.1. Ghost Document Example

```text
09:00 Copy C001 source -> target.
09:10 User deletes C001 in source.
09:20 Target still holds C001.
09:30 Reads cut over to target.
=> User sees data that should have been deleted.
```

Equal document counts recorded before 09:10 prove nothing about safety at 09:30.

### 21.2. Tombstones and Delete Intent

With change streams or outboxes, deletes require an event or tombstone carrying enough ID/sequence metadata for the target to know **which key to delete**. A “source get not found” during scanning could also stem from TTL, network issues, permissions, or wrong keyspace—never blindly map every missing read to a target delete.

### 21.3. Deletes Can Arrive Late or Out of Order

```text
E1: update C001 to revision 12
E2: delete C001 revision 13
E3: retry update revision 12 (late)
```

Applying E3 after E2 without a revision guard can **resurrect** C001 in the target. Use **business revisions/sequences** and tombstone/retention policies rather than sorting CAS tokens.

## 22. Choosing a Delta Synchronization Mechanism

| Mechanism | When useful | Key limitations |
| --- | --- | --- |
| **Quiesce writers + final KV scan** | Short downtime acceptable | Requires stopping all writers; can take time |
| **Application dual-write** | All writers under your control | Two independent KV calls can partially commit |
| **Supported transactional dual-write** | Both docs fit one supported Couchbase transaction | Depends on version/API/keyspaces; not for whole campaigns |
| **Transactional outbox + worker** | Record update intent atomically, propagate async | At-least-once; requires idempotent consumers and ordering |
| **DCP/change stream/CDC tooling** | High mutation rates requiring delta streaming | Requires right connector/version, checkpoints, delete/expiry handling |
| **XDCR/replication** | Cross-cluster/bucket sync where supported | Verify scope/collection mapping, filtering, conflicts, topology |
| **Shadow read + reconcile** | Testing target prior to shifting traffic | Does not synchronize writes itself |

Never claim **XDCR maps every collection on every version** or that **CDC delivers every event exactly once**. Verify feature scope, checkpointing, ordering, delete/expiry semantics, RBAC, and failover behavior for your exact versions.

### 22.1. Is Transactional Dual-Write the Default Solution?

No. Even when your SDK version supports transactions across the relevant buckets/collections in the **same Couchbase deployment**, you still must:

- Verify both operations actually execute through the same `ctx`.
- Assess document counts, contention, TTLs, and transaction expiration.
- Account for legacy apps unaware of the target.
- Safeguard rollback and read ownership.
- Design backfill and verification outside single-request transactions.

Never assume Spring Data `@Transactional` automatically picks a manager spanning arbitrary templates, buckets, or clusters.

## 23. Why `save(source)` Followed by `save(target)` Is Not Atomic

```java
sourceRepository.save(customer);
targetRepository.save(profile);
```

With two independent calls:

1. Source commits, target fails → target goes stale.
2. Target commits, source fails → target reflects an uncommitted state.
3. App crashes in between → delta lost.
4. Both succeed, HTTP response drops → client retries.
5. Two concurrent writers land in reverse order → target regresses.

Even inside a `@Transactional` method, claim atomicity only if your **transaction manager and actual operations** truly join the same transaction context across both keyspaces and you verified it with forced-abort integration tests.

### 23.1. SDK Transaction Callbacks Do Not Auto-Enroll Plain Operations

```java
cluster.transactions().run(ctx -> {
    // Transaction-aware operations via ctx...
    target.upsert(targetKey, payload); // Plain KV outside ctx.
});
```

`target.upsert` above **does not join the transaction** merely by sitting inside the lambda.

## 24. Outbox-Based Delta Sync: Easier to Reconcile

While the source remains the source of truth, the application can write:

```text
Couchbase source transaction:
  UPDATE customer C001
  INSERT outbox event CustomerChanged(C001, revision=12)
COMMIT
```

A relay delivers events to the migration consumer. The consumer:

1. Receives a stable event ID and revision.
2. Reads the source of truth or payload snapshot per contract.
3. Transforms into the target model.
4. Checks the target's current revision.
5. Applies the update only if the event is newer than the applied state.
6. Persists durable inbox/checkpoint state and ACKs as designed.
7. On redelivery, skips re-applying the business change.

**Recording intent in the source transaction via an outbox** prevents losing post-commit notifications, yet **consumer → target is a separate boundary**: it still needs idempotency/revision guards and exhibits eventual consistency.

### 24.1. Never Treat CAS Tokens as Monotonic Revisions

CAS changes on every mutation, yet never numerically compare CAS tokens as timestamps or business revisions to order updates. To reject stale events, maintain an application-managed `aggregateRevision`/`eventSequence` or an equivalent explicitly contracted ordering mechanism.

### 24.2. Consumer Crash After Target Write Before ACK

The event may be redelivered. The consumer path must inspect the target's revision or marker so it neither regresses state nor emits external side effects twice.

## 25. Concurrent Copy: Source Snapshots Can Turn Stale Immediately

Timeline:

```text
T1 Migration reads source C001: points=120, CAS=A
T2 API updates source C001: points=200, CAS=B
T3 Migration inserts target C001: points=120
T4 No catch-up runs
T5 Cutover
=> Target loses a valid update.
```

### 25.1. Checking After Initial Copy

You can re-read the source and compare against the copied snapshot to detect drift, queuing diffs for catch-up. However, a **race still exists between the final re-read and cutover**, so online migrations need a **write barrier or a final checkpointed delta stream**.

### 25.2. Never Overwrite a Newer Target With an Old Snapshot

If a target writer already applied a newer revision, an initial-copy retry must never `upsert` an old payload. Use insert-only during initial copy and **conditional delta application** governed by revision/ownership rules.

### 25.3. Never Hold Source CAS as a “State Lock”

CAS is a write guard, **not a mutex freezing the source document** until the target copy finishes. When tighter snapshot consistency is required, use write quiescing, aggregate-scoped transactions where supported, or change capture plus reconciliation.

## 26. Splitting One Document Into Multiple Documents

From:

```json
{
  "customerId": "C001",
  "displayName": "Nguyễn Thu Hà",
  "preferences": {
    "notifications": true
  }
}
```

to:

```text
identity.profiles:
  profile::tenant-a::C001

identity.preferences:
  preference::tenant-a::C001
```

If the API requires both documents to exist together for a valid customer, each work item must uphold the invariant:

\[
\text{profileExists}(C001)
\Longleftrightarrow
\text{preferenceExists}(C001)
\]

across all verified migration/cutover states, unless policy permits partial states.

### 26.1. Per-Aggregate Transactions

Where server, SDK, and keyspaces support it, use **one transaction per customer** to insert profile + preference + marker. Never put 150,000 customers into one transaction.

### 26.2. Without Suitable Transactions

Design `MIGRATING`/`READY` state markers, idempotent writes, workflow recovery, read filtering, and reconciliation. Never expose an aggregate as ready to new readers when only half its documents exist.

### 26.3. Merges Also Need Collision Policies

When two sources feed one target, define precedence, consistency rules, stale-update guards, and missing-source behavior. **Never default to last-writer-wins** on data carrying business invariants.

## 27. Read Routing: When to Read Source vs. Target

A clear progression:

| Phase | Write owner | Read owner | Target activity |
| --- | --- | --- | --- |
| `PREPARE` | Source | Source | Provision infra/indexes |
| `INITIAL_COPY` | Source | Source | Receive copies, shadow verification |
| `CATCH_UP` | Source | Source | Tail/replay deltas |
| `SHADOW_READ` | Source | Source (target compared silently) | Measure parity/mapping |
| `CANARY_READ` | Source | Selective target for canary | Measure errors/latency, test read rollback |
| `WRITE_CUTOVER` | Target behind gate | Target | Becomes source of truth |
| `STABILIZE` | Target | Target | Monitor drift/rollback readiness |
| `CONTRACT` | Target | Target | Archive/clean source when approved |

Order depends on migration specifics. For instance, **reading from the target before write cutover** is safe only if target freshness meets product SLAs; never enable canary reads while delta lag is unmeasured.

### 27.1. Never Let Clients Pick the Data Store

Routing feature flags must evaluate server-controlled tenant/user cohorts or request policies—never trust a client-supplied header that could bypass tenant isolation or read unverified data.

### 27.2. Read Fallbacks Can Mask Missing Data

A pattern where `target.get()` falls back to `source.get()` helps availability yet **hides missing target records**. If used during transition, monitor fallback rates closely and never declare the target complete while fallbacks still fire.

## 28. Write Cutover: Require a Verifiable Ownership Handoff

Cutover is more than swapping a repository bean:

```text
Step 1: Block new source writers from entering (barrier/lease/routing policy).
Step 2: Drain in-flight source writes to clear outcomes.
Step 3: Apply all confirmed deltas to the target.
Step 4: Verify parity, invariants, key mappings, and index readiness.
Step 5: Switch write ownership to target for the approved cohort.
Step 6: Monitor for and block unauthorized legacy writes.
Step 7: Shift read ownership per policy.
```

### 28.1. Write Sources Commonly Forgotten

- Old HTTP API pods still running during rollout.
- Scheduled jobs and batch imports.
- Kafka/RabbitMQ consumers.
- Admin dashboards and scripts.
- Webhook processors.
- Retry queues replaying older commands.
- Write-through caches with un-updated routes.
- Event replay or outbox dispatchers.
- Neighboring services calling the SDK directly instead of via Repositories.

If even one legacy writer keeps mutating the source, the target can drift immediately after cutover.

### 28.2. Enforce Write Ownership Mechanically

A shared document agreement alone is fragile. Use versioned config/feature flags, tighten RBAC so old writers lose write permissions on source, or enforce gateway routing plus monitoring. When revoking RBAC abruptly, account for in-flight failures and retries.

## 29. Cutover Across Two Buckets or Two Clusters Is Harder

Moving collections within the same bucket usually reuses existing client and cluster connections. Moving to a new bucket or cluster adds:

- Different bucket quotas, replicas, TTLs, and durability settings.
- Explicit reconfiguration of Spring Data default buckets and template/repository beans.
- Separate network/TLS, credentials, timeouts, and topology validation.
- Distinct RBAC, scope/collection roles, and index permissions.
- No default cross-cluster ACID; **there is no standard Couchbase transaction spanning two independent clusters** to commit both atomically.
- XDCR/replication or change streams introduce distinct lag and conflict semantics.
- Cutover routing may require DNS updates, connection pools, and warm-up time.
- Target backup/DR policies must be active before retiring the source.

Never extrapolate “the SDK supports multi-document transactions” into “the SDK gives ACID across multiple clusters.”

## 30. Payload Verification: Check Contracts, Not Just Counts

Two collections can share identical `COUNT(*)` values while holding different records:

```text
Source keys: C001, C002, C003
Target keys: C001, C002, C999
Count: 3 on both sides
=> C003 is missing, C999 is extra.
```

Verification layers:

1. **Key coverage:** sourceKey → targetKey mapping complete with zero collisions.
2. **Type/schema:** valid target `docType`, version, and type metadata.
3. **Business fields:** tenant, status, displayName, email, and references match.
4. **Field lineage:** every old field has an explicit destination or retention/removal policy.
5. **TTL/retention:** expirations follow contract.
6. **Delete parity:** deleted source keys are not resurrected in the target.
7. **Live deltas:** latest source revisions reached the target.
8. **Spring Data integration:** new app Repositories and Templates read and query accurately.
9. **Indexes:** reasonable query plans and latency, with scan consistency understood.
10. **Security:** tenant boundaries and RBAC enforced.

### 30.1. Base Hashes on a Canonical Projection

When source and target have different JSON shapes, comparing raw bytes or `JsonObject.toString()` is meaningless. Define a canonical projection:

```text
CanonicalCustomerView {
  tenantId,
  customerId,
  displayName,
  emailRaw,
  status
}
```

Project both source v1 and target v2 into this view, serialize under **deterministic key ordering, numeric formatting, Unicode, and null rules**, then compare digests or values. Deep field-by-field comparison helps diagnose mismatches.

**Never omit critical business fields from the projection just to make parity checks pass.**

## 31. Target SQL++ Verification Requires Dedicated Indexes

Query:

```sql
SELECT META(p).id AS documentKey,
       p.tenantId,
       p.customerId,
       p.displayName
FROM `appdata`.`identity`.`profiles` AS p
WHERE p.tenantId = $tenantId
  AND p.status = "ACTIVE";
```

Suggested index:

```sql
CREATE INDEX ix_profiles_tenant_status_name
ON `appdata`.`identity`.`profiles` (
    tenantId,
    status,
    displayName
);
```

In a different collection, source indexes are not reused automatically. If target indexes are missing, SDK KV `get` still works while Repository derived queries and `@Query` methods fail or scan slowly.

### 31.1. Spring Data Queries May Filter by Discriminator

If the target still holds `_class` from the old entity, Spring Data generated queries may emit mismatched type predicates. Test queries through **actual Repositories**, rather than running hand-written SQL++ and calling it done.

### 31.2. Do Not Rely on Indexes to Detect Immediate Deletions

Index lag can leave a deleted key visible or hide a newly inserted key depending on scan consistency. For specific `documentKey` checks, use KV reads and proper reconciliation.

## 32. Security and Tenant Isolation When Changing Keyspaces

Tighter RBAC is often a primary motivation for changing scopes, yet migration workers may need elevated access on both sides.

Verify:

- Migration service accounts hold least-privilege access for source, target, and tracking metadata.
- Post-cutover v2 readers do not retain unnecessary privileges on the source.
- Identical `customerId` values across two tenants never map to the same `targetKey`.
- Payload `tenantId` matches the key pattern.
- `WHERE tenantId = ...` never replaces authorization; enforce tenant separation by contract.
- Backups, manifests, and quarantine stores contain PII—apply proper encryption, RBAC, and retention.
- Logs record only policy-approved keys/correlation IDs, never dumping emails or full JSON.
- If moving data to buckets/clusters in another region, verify data-residency compliance.

### 32.1. Quarantine Key/Body Tenant Mismatches

```text
Key:  customer::tenant-a::C001
Body: tenantId = tenant-b
```

Never assume “trust the key's tenant” and copy into the target. Treat this as data corruption or a security incident; quarantine and inspect the source of truth.

## 33. Copy Speed: Never Trade Away Production SLOs

Most migrations rely on key-based KV reads/writes. High-volume copies can still cause:

- Increased Data Service latency.
- Index build or Query Service saturation.
- CAS conflicts with live writers.
- Rising disk utilization and compaction load.
- Increased network bandwidth/egress across clusters.
- Target memory/cache pressure.
- Timeout-induced retry storms.
- Backup/replication backlogs.

### 33.1. Bound Concurrency

Never `collectList()` millions of keys or launch unbounded `CompletableFuture` tasks per key. Use measured batch sizes, concurrency limits, and backpressure.

### 33.2. What to Monitor

| Metric | Meaning |
| --- | --- |
| `migration_candidate_keys` | Unique keys in manifest |
| `migration_copied_unique` | Keys with confirmed target writes |
| `migration_verified_unique` | Keys passing parity/invariants |
| `migration_collision_total` | Target keys existing with mismatched payloads |
| `migration_source_gone_total` | Sources lost to deletes/TTLs |
| `migration_delta_lag` | Unapplied change lag |
| `migration_duplicate_tasks_total` | Replayed work items |
| `migration_kv_timeouts_total` | Load/network timeouts |
| `migration_target_error_rate` | Target-side error rate |
| `migration_cas_conflicts_total` | Writer contention |
| `migration_index_ready` | Target query readiness |
| `migration_parity_mismatches` | Data mismatches |
| `migration_legacy_writes_detected` | Old writers active past barrier |
| `migration_backup_age` | Age of latest backup |
| `migration_rollback_readiness` | Whether rollback path is tested |

**Counting attempts differs from counting unique migrated keys.** Retrying one key 5 times is not 5 migrated profiles.

## 34. Reactive API: Streaming With Controlled Concurrency

Reactive apps can stream candidate keys through a bounded-concurrency `flatMap`:

```java
Flux<String> keys = discoverSourceKeys(); // Controlled pagination.

int concurrency = 8;

return keys.flatMap(
        key -> copyOneReactive(key)
                .onErrorResume(ex ->
                        persistRetryOrQuarantine(key, ex)
                                .thenReturn(CopyOutcome.RETRY_LATER)),
        concurrency);
```

**This is structural pseudocode**; helpers must be implemented properly and `CopyOutcome` is an application type.

- `flatMap` drives concurrent mutations—measure pressure on both source and target.
- Use `concatMap` when strict ordering by key/task is required.
- `retryWhen` can resubscribe the entire Publisher; copies must be idempotent.
- Timeouts/cancellations do not prove target insert did not occur.
- Never call `subscribe()` inside sub-branches and detach lifecycle/error tracking.
- Never `collectList()` all documents into RAM.
- `Mono.when(copyA, copyB)` **does not create an atomic transaction** across collections.

### 34.1. Transaction Operators vs. Streaming Copies

`CouchbaseTransactionalOperator` wraps reactive operations **supported by Spring Data transaction integration within the same scope**; it does not turn a multi-hour copy into one giant transaction. Use short transactions for **small aggregates** when atomicity is needed, while the overall campaign still relies on checkpoints, retries, verification, and backups.

## 35. Test 1: Same-Key/Same-Payload Copy in Offline Mode

Fixture:

```text
Source appdata.crm.customers:
  customer::tenant-a::C001 (JSON without TTL)

Target appdata.identity.profiles:
  empty

No concurrent writers.
```

Illustrative JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.couchbase.client.java.json.JsonObject;
import org.junit.jupiter.api.Test;

@Test
void copyFrozenDocumentIsRepeatable() {
    String key = "customer::tenant-a::C001";

    assertEquals(
            FrozenCollectionCopier.CopyOutcome.INSERTED,
            copier.copyOne(key));

    assertEquals(
            FrozenCollectionCopier.CopyOutcome.ALREADY_MATCHING,
            copier.copyOne(key));

    JsonObject original = source.get(key).contentAsObject();
    JsonObject copied = target.get(key).contentAsObject();

    assertEquals(original, copied);
}
```

This test proves only **repeatability of a 1:1 copy** on this fixture. It does not prove online migration, TTL handling, Spring Data mapping, or key transformation correctness.

## 36. Test 2: Target Key Collisions

Fixture:

```text
Source:
  customer::tenant-a::C001 -> name=A

Target:
  customer::tenant-a::C001 -> name=B
```

Expectations:

- `target.insert` fails because the key already exists.
- Code inspects the payload and **reports a collision**.
- Never `upsert` to force `name=B` into `A` or vice versa.
- Work item transitions to `COLLISION`/`QUARANTINED` for investigation.
- If two tenants collided on the same key, raise a security/data error.

### 36.1. Key Renames Can Collide Even When Source Keys Differ

`customer::tenant-a::C001` and `customer::tenant-b::C001` must never map to `profile::C001`. Test canonical key mappers directly with unit and property-based tests.

## 37. Test 3: Source Mutates After Copy

Simulation:

1. Source `C001` has `displayName=A`.
2. Initial copy writes `A` to target.
3. App updates source to `displayName=B`.
4. Run delta catch-up.
5. Target must reflect `B` per mapping and revision rules.
6. Replaying an older event `A` after `B` applied must never revert target to `A`.
7. Check parity and verify reads via the v2 Spring Data Repository.

**A single initial-copy pass cannot pass this test.**

## 38. Test 4: Deletes and TTLs Never Resurrect Documents

Case A — delete:

```text
C001 copied -> source deletes C001 -> delta deletes target.
```

Case B — expiry:

```text
Source C002 has short remaining TTL -> target follows
approved expiration policy -> source expires -> target
must not surface C002 in violation of contract.
```

Additional tests:

- Delete arriving ahead of a stale update.
- Redelivered delete event.
- Distinguishing “source get not found” caused by wrong keyspace/permissions from a real deletion.
- Copy running concurrently as the source expires.
- Target retention differing from source per approved policy; verify intentional behavior.

**Note:** Without a delete stream or a stable write quiesce, **a single query cannot prove zero ghost documents exist**.

## 39. Test 5: Crash After Target Insert Before Checkpoint

```text
Input: C001..C100, empty target.
Worker inserted C037.
Process crashes before marking task C037 = VERIFIED.
Restart with the same runId.
```

Expectations:

- C037 is reprocessed via the `target exists` path.
- Payload matches → mark terminal/verified without overwriting.
- C038..C100 continue processing.
- No extra business side effects or duplicate target keys created.
- Unique verified count equals 100 when all keys are valid, not 101 due to replaying C037.
- If `target.insert` timed out with ambiguous outcome, read back and compare before retrying.

### 39.1. Checkpointing Before Writing Is a Different Bug

If the cursor advances past C037 before inserting, a crash can skip C037 forever. Advance the cursor only once every preceding key is **terminal or backed by a durable retry record**.

## 40. Test 6: Spring Data Mapping and Queries

After raw copy/mapping:

```java
@Test
void profileRepositoryCanReadMigratedDocument() {
    String key = "profile::tenant-a::C001";

    ProfileDocument profile =
            profileRepository.findById(key).orElseThrow();

    assertEquals("tenant-a", profile.getTenantId());
    assertEquals("C001", profile.getCustomerId());
}
```

This is a **test fragment**: `ProfileDocument` needs getters/setters and the fixture must be transformed by the corresponding v2 converter.

Also test:

- `@Scope`/`@Collection` route to the exact target.
- Actual Repository beans connect to the intended bucket.
- Type metadata/`_class`/aliases are compatible.
- Derived queries and `@Query` work on target indexes.
- Source Repositories do not accidentally read the target merely due to matching key strings.
- Target `@Version` reflects target CAS per mapping.
- Reactive Repositories/Templates if using WebFlux.
- Rollback candidate apps reading/writing target or source per verified contract.

## 41. Test 7: Cross-Bucket/Cluster Cutover

On an isolated lab cluster:

1. Create target bucket/scope/collection matching test config.
2. Verify RBAC and SDK connectivity for both source and target.
3. Copy initial data with rate limits.
4. Issue live updates and deletes mid-copy; replay deltas.
5. Execute a simulated write barrier and ownership switch.
6. Exercise v2 Repositories/Templates post-cutover.
7. Inject network failures against the **test target** and inspect outcomes; never assume failed HTTP = failed KV.
8. Verify retries on the same key create no duplicates.
9. Test read rollback prior to target-exclusive writes.
10. After target-exclusive writes occur, permit rollback only with verified **reverse sync/reconciliation or an accepted policy**.

Never bring down a production cluster to rehearse rollbacks or failovers.

## 42. Pre-Cutover Rollback: Simpler, Yet Still Needs Verification

Before switching write ownership, the source still receives every write and remains the source of truth. If target shadow copies are flawed:

- Stop migration workers and relays.
- Keep applications reading and writing the source.
- Inspect the target without deleting the source.
- Fix converters, key mappings, or indexes and rebuild the target if necessary.
- Re-run copy and catch-up.
- Re-verify before advancing.

**Never delete the source** before cutover or during the rollback window. The source is your safety net while the target has not received exclusive writes.

## 43. Post-Cutover Rollback: Source May Already Be Stale

Timeline:

```text
09:00 Source is write owner.
09:30 Cutover to target.
09:40 Target receives valid update C001 -> B.
09:50 Profile query bug detected; team considers rolling reads/writes back to source.
```

If the source still holds `C001=A`, flipping traffic back to the source causes users to **lose update B**.

Options:

1. **Forward fix:** fix the target query, index, or mapper while keeping target as write owner.
2. **Read-only rollback:** only when fallback data satisfies freshness guarantees; writes stay on target.
3. **Reverse synchronization:** stream deltas target → source while reconciling ordering, deletes, and TTLs.
4. **Maintenance window + reconciliation:** pause target writes, copy reverse deltas, verify, then restore ownership to source.
5. **Selective restore:** for localized corruption, avoid overwriting valid writes.

Rollback is not “flip a config flag” once the target holds new exclusive writes.

### 43.1. Avoid Unowned Bidirectional Sync

If both source and target accept independent writes simultaneously, you need domain-specific conflict resolution, revision lineage, and proper delete events. Never enable bidirectional dual-writes merely to “make rollback easy” without proving consistency.

## 44. Backup/Restore and RPO/RTO Before Switching

Before migration:

- Have a source backup with clear timestamp, scope, tool/version, and manifest.
- Target backup policy is configured.
- Restore rehearsed in an isolated lab.
- Real RTO measured, covering provisioning, restore, index builds, app smoke tests, and cutover.
- RPO defined for how many recent writes could be lost in a worst-case restore.
- Plan documented for handling writes occurring after backup time.
- Verified whether scopes, collections, indexes, RBAC, and TTLs restore automatically via your tool/version or must be recreated separately.
- Never treat JSON exports or XDCR replicas as complete point-in-time backups without proof.

### 44.1. Why Can Restoring From Backup Lose Valid Data?

Backup taken at 09:00, user updates profile at 10:00, migration corrupts data at 10:15. A full restore to 09:00 can wipe out the 10:00 update. **Selective repair, forward fixes, or replaying from a trusted journal** may be preferable depending on corruption scope and RPO/RTO targets.

### 44.2. Never Carry Old CAS Tokens Over a Restore

CAS after a restore or copy belongs to the recreated document. Updaters must **read current CAS** rather than reusing tokens saved prior to restore or from another collection.

## 45. Signals to Stop Migration

Exact thresholds depend on your baseline and SLOs, yet STOP/PAUSE immediately when:

- Unexplained target key collisions occur.
- Documents land in the wrong tenant or keyspace.
- Critical fields like status, money, permissions, or balances disappear.
- Source deletions fail to propagate within policy windows.
- CAS or revision conflicts spike uncontrollably.
- Target expirations diverge from the retention contract.
- App v2 mapping fails or source fallbacks climb.
- Target indexes or RBAC are not ready.
- Legacy source writes continue after the write barrier.
- Outbox/change-stream checkpoints stall or delta lag grows.
- Backup/restore drills fail to pass.
- Target capacity or production p99 latency degrades severely.
- No tested rollback plan exists once target-exclusive writes start.

Never “keep retrying until errors go away” when errors stem from **data or configuration mismatches** rather than transient network blips.

## 46. Incident and Action Matrix

| Observation | Likely cause | Appropriate response |
| --- | --- | --- |
| `target.insert` reports duplicate | Target already holds key | Compare canonical payload; do not overwrite |
| Target has stale data after source update | Missing catch-up/revision guard | Sync deltas, verify ordering |
| Target retains deleted document | Missing tombstone/delete propagation | Reconcile and delete safely |
| Source get not found | Delete/TTL or wrong keyspace | Classify by evidence; never auto-upsert |
| Target TTL lost | JSON copy omitted expiration metadata | Check policy and fix in test first |
| Target query returns 0 while KV exists | Index/scan consistency/type metadata | Inspect EXPLAIN, RBAC, `_class`, query |
| App v2 reads source by mistake | Wrong bucket/scope bean or annotation | Check DI and template mapping |
| Repository v2 fails to parse docs | Mismatched shape or type alias | Converter + mapping tests |
| Copy finishes with lower target count | Quarantines/NULL/TTL/deletes/index lag | Reconcile manifest unique keys + outcomes |
| Two tenants share target key | Key mapper dropped tenant | Stop immediately; data-security review |
| App writes source post-cutover | Legacy writer not blocked | Enforce ownership / catch-up |
| Timeout during insert | Acknowledgment lost | Read back target and compare expected |
| Checkpoint skipped failed key | Retry task not persisted | Fix cursor logic and rescan |
| Rollback loses updates | Source stale post-cutover | Reverse sync or forward fix |
| Multi-bucket transaction fails | Unsupported API/version/manager | Check contract; pick another workflow |
| XDCR maps unexpectedly | Version/filter/namespace mismatch | Verify tool behavior and lab data |
| Data Service latency spikes | Excessive copy concurrency | Rate-limit or pause |
| Restore lacks indexes/RBAC | Tool/metadata scope incomplete | Recreate via runbook and verify |

## 47. Pre-Production Checklist

### 47.1. Data and Architecture

- [ ] Source/target cluster, bucket, scope, collection, and key patterns explicitly chosen.
- [ ] Classified as 1:1 copy vs. transform/split/merge.
- [ ] Every business field has an owner in the new architecture.
- [ ] Key mapper proven collision-free with strict tenant isolation.
- [ ] Inventory covers document types, missing/invalid schemas, TTLs, and custom fields.
- [ ] `_class`/type alias/`@Version` metadata tested.
- [ ] Target capacity, RBAC, indexes, TTLs, and backup policies ready.

### 47.2. Copy and Catch-Up

- [ ] Initial copy uses insert-only/conditional writes; never upserts stale payloads.
- [ ] Worklist, checkpoints, and retry queue are durable and idempotent.
- [ ] Progress separates copied, verified, retries, collisions, and delta lag.
- [ ] Strategy handles creates, updates, deletes, and expiries during online migration.
- [ ] Ordering/revision guards block late events.
- [ ] Target readback and parity/invariant checks implemented.
- [ ] If using transactions, support, context, and boundaries are tested.
- [ ] Rate limits, kill switches, and stop criteria configured.

### 47.3. Cutover and Rollback

- [ ] v2 readers tested against target via canary/shadow reads.
- [ ] Write ownership and in-flight requests controlled.
- [ ] Delta lag within threshold before gate.
- [ ] Proof that legacy writers are blocked or upgraded.
- [ ] Rollback tested both **before** and **after** target-exclusive writes.
- [ ] Restore RPO/RTO and post-backup write preservation plan defined.
- [ ] Source preserved throughout the rollback window.
- [ ] Incident owner, verification evidence, and go/no-go approval recorded.

## 48. Hands-On Labs

Prepare two **test** Couchbase collections without production personal data:

```text
source = appdata.crm.customers
target = appdata.identity.profiles
```

**Lab 1 — Keyspace identity.** Create the same key in both collections; prove they are two independent documents.

**Lab 2 — Inventory.** Write SQL++ queries counting document types/versions, including MISSING fields.

**Lab 3 — Target setup.** Create the target scope/collection and indexes; test RBAC with a least-privilege account.

**Lab 4 — Spring mapping.** Build `CustomerRepository` and `ProfileRepository`; verify each reads its actual collection.

**Lab 5 — Offline copy.** Stop writers, copy a batch of TTL-free JSON docs via `insert`, read back, and compare payloads.

**Lab 6 — Replay.** Run the copy a second time; keys with matching payloads must report MATCHED without overwriting.

**Lab 7 — Collision.** Populate target with the same key and a different payload; job stops on that key and quarantines it.

**Lab 8 — Key rename.** Transform `customer::<tenant>::<id>` to `profile::<tenant>::<id>`; test zero collisions across tenants.

**Lab 9 — Type metadata.** Copy raw JSON from the old class and read with v2 Repository; handle `_class`/aliases cleanly per converter.

**Lab 10 — TTL.** Copy documents with expirations; check pre/post expirations and target `maxTTL` policies.

**Lab 11 — Source update.** After copying, edit the source; run catch-up so the target reaches the new revision.

**Lab 12 — Delete.** Delete from source after copy and apply tombstones; verify no ghosts remain in target.

**Lab 13 — Out-of-order.** Deliver delete revision 13 followed by update revision 12; ensure the document is not resurrected.

**Lab 14 — Worklist.** Create tasks/manifest, simulate a crash after target insert before checkpointing, and resume safely.

**Lab 15 — Online writes.** Keep a source writer active during copy; measure delta lag and sync strategy.

**Lab 16 — Read canary.** Route a cohort to read the target; compare responses/hashes with the source via canonical projection.

**Lab 17 — Indexes.** Build target indexes, inspect `EXPLAIN`, and query through the Repository.

**Lab 18 — Reactive copy.** Use bounded-concurrency `flatMap`; handle retries without calling `subscribe()` in mutation branches.

**Lab 19 — Split aggregate.** Split customer into profile and preference documents; establish transaction boundaries or marker/state machines.

**Lab 20 — Cross-bucket.** Move into another bucket in the lab; test separate Template/Repository/RBAC configurations.

**Lab 21 — Write barrier.** Simulate switching write ownership from source to target; confirm legacy writers stop hitting the source.

**Lab 22 — Rollback.** After target receives new writes, attempt rolling back to source and show which updates would be lost without reverse sync.

**Lab 23 — Backup.** Restore a backup into the lab and reconcile collections plus post-backup data.

**Lab 24 — Incident drill.** Simulate a key collision or TTL mismatch; pause migration, reconcile, and make a repair/cutover call.

Run fault injections, network drops, RBAC swaps, or collection drops strictly in **resettable test environments**.

## 49. Self-Check Questions

1. Why do identical document keys in two collections not represent the same document?
2. Which bucket, scope, and collection configuration/operational properties must be reviewed before moving?
3. How does copying JSON differ from migrating CAS, TTL, and indexes?
4. Does changing `@Collection` automatically create the new collection?
5. Is changing `@Scope`/`@Collection` enough when moving across **buckets**?
6. How can Spring Data type discriminators/`_class` affect target read paths?
7. Why does a successful KV read not prove target Repository queries succeed?
8. When should you keep old keys vs. change the key pattern?
9. How can two different source keys collide after transformation?
10. Why should target initial copy use insert-only instead of unconditional upsert?
11. Can source CAS be used as target CAS?
12. Is using source CAS tokens to order delta events valid?
13. How do you preserve or adjust TTL per policy during copying?
14. Can a source document expiring after scanning create a ghost in the target?
15. Why is an inventory manifest not a value snapshot of the whole database?
16. Should checkpoints be saved before or after an operation reaches a clear outcome?
17. If a worker crashes after insert before task ACK, what should a retry do?
18. How does `COPIED` differ from `VERIFIED`?
19. Why is 100% copied progress insufficient for cutover?
20. Which delta types must an online migration handle?
21. If you sync updates without syncing deletes, what happens?
22. Why can a stale update arriving after a delete resurrect a document?
23. What kind of revision/sequence is required to enforce ordering?
24. Do XDCR or DCP/CDC automatically support every scope/collection mapping?
25. Is dual-writing with two independent KV calls atomic?
26. Does `@Transactional` on a service method automatically span two buckets or clusters?
27. Does `collection.upsert` inside an SDK transaction callback automatically join the transaction?
28. What does a transactional outbox solve, and what does it not solve?
29. When must the “source of truth” shift during cutover?
30. Which writers are commonly forgotten during write-ownership handoff?
31. Which bugs can read fallbacks from target to source hide?
32. Does SQL++ `REQUEST_PLUS` create a consistent snapshot across all migration steps?
33. Do source indexes apply to a target in a different collection?
34. How do you verify tenant isolation in the target?
35. Why do equal counts not prove key coverage?
36. What role does a canonical projection play when source and target JSON shapes differ?
37. Does CAS stop a v1 writer from dropping v2 fields when saving full JSON with a fresh CAS?
38. Why do new buckets or clusters require capacity, RBAC, and TLS verification?
39. How do reactive `flatMap` and `retryWhen` impact migration behavior?
40. When should a multi-document transaction be used for an aggregate?
41. Why should you never open one transaction for an entire multi-hour campaign?
42. How does pre-cutover rollback differ from post-write-cutover rollback?
43. Why is a binary rollback insufficient if the source has gone stale?
44. Do backups automatically capture writes occurring after backup time?
45. Which stop criteria must block production cutover?
46. When is it safe to delete the source collection or revoke source writer permissions?
47. Which tests prove the target never resurrects deleted or expired documents?
48. What evidence must be archived before approving a GO cutover decision?

## 50. Takeaways

**Moving data to a new scope, collection, or bucket changes storage boundaries and data ownership**, not just JSON files. A document is defined by **bucket + scope + collection + key**; CAS, TTL, type metadata, indexes, and access controls must each be handled explicitly when the target changes.

**Initial copying is not enough for online migrations.** You need crash-safe checkpoint/replay, collision-free source-to-target key mappings, insert-only/conditional write policies, synchronized creates–updates–deletes–expiries, revision guards against late events, and final verification. Identical `@Id` strings or matching document counts never prove source and target equivalence.

**Cutover is the point where the source of truth transfers.** Before cutover, the source remains authoritative and rollback is simpler; once the target takes exclusive writes, the source turns stale, meaning rollback requires reverse synchronization or a verified forward fix. Never delete the source inside the rollback window, and never assume `@Transactional`, XDCR, or Reactive APIs provide atomicity across unsupported boundaries.

Finally, declare migration complete only after **integration tests on real Couchbase**: target collisions, Spring Data mapping, TTL preservation, readback parity, live updates, deletes/tombstones, crashes between insert and checkpoint, write barriers, post-cutover rollbacks, and backup/restore rehearsals. A safe migration is one that **never drops valid updates, never leaks data across tenants, is re-runnable, and has a tested recovery path when disruptions occur**.
