# Concurrent Reads and Writes During Transitions

In the **Evolution and Migration** chapter of the **SPRING_DATA_COUCHBASE** module, data evolution goes beyond writing a converter or running a backfill job. A live user-facing application often has to **read and write while multiple document generations, multiple application versions, and active migration processes coexist**. That introduces subtle risks: APIs still return `200 OK`, yet an old writer silently strips new fields, a new reader serves a lagging copy, or a late event resurrects a deleted document.

For example, a system uses Spring Data Couchbase to read `appdata.crm.customers`. The new version wants to add `profile.displayName`, move data to `appdata.identity.profiles`, and ensure users experience **zero downtime** throughout. For several hours, both schemas and both storage locations may coexist. A request from the old app edits an email, a backfill worker reads that document, a new API writes a profile, and a consumer redelivers an old event—all nearly simultaneously.

This lesson directly answers: **when do we read which store, when do we write which store, what guards prevent lost updates, and how do we know it is safe to hand over data ownership?**

The material combines **document mapping**, `CouchbaseRepository`, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, `@Version`/CAS, TTL, Couchbase transactions, reactive access, operational practices, and concurrency testing. SDK and transaction examples are version-contextualized; syntax or annotations alone never replace verifying real API behavior via integration tests.

> **Core idea:** Concurrent reads do not automatically produce consistency; concurrent writes do not automatically produce atomicity. A safe transition needs **one source of truth at any moment**, an **ownership handoff protocol**, **idempotency/revision guards**, **explicit read routing**, and **reconciliation evidence before and after cutover**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **coexisting schemas** from **coexisting keyspaces** during transitions.
2. Design the sequence **expand → compatibility → backfill → catch-up → canary → cutover → contract** to minimize downtime.
3. Choose among **dual-read, fallback-read, shadow-read, dual-field write, or dual-write** based on invariants and acceptable lag.
4. Explain when a v1 writer can strip v2 fields even while enforcing optimistic locking.
5. Use `@Version`/CAS to prevent stale writes and understand CAS's limits when syncing two copies.
6. Design conditional **read-repair** without overwriting newer sources.
7. Recognize read-your-writes, monotonic reads, and stale reads when routing between two collections.
8. Establish a **single write owner** and transfer ownership while in-flight requests are running.
9. Distinguish **two independent dual-write operations** from a **local Couchbase transaction + outbox**.
10. Use command IDs, event IDs, `aggregateRevision`, and tombstones to prevent duplicates, reordering, and resurrection.
11. Define policies for TTL, delete propagation, index consistency, type discriminators, and access control.
12. Understand the boundaries of `@Transactional`, SDK transaction `ctx`, `CouchbaseTransactionalOperator`, and reactive `Mono.when`.
13. Implement feature flags, canaries, shadow comparisons, and monitored rollback windows.
14. Write tests for race conditions across old/new writers, backfills, consumers, deletes, and cutovers.
15. Determine when an application rollback is safe vs. when forward-fix or reverse-sync is required.

## 2. Running Problem: One Customer, Two Models

Source v1:

```text
Cluster: couchbase-prod
Bucket: appdata
Scope: crm
Collection: customers
Key: customer::tenant-a::C001
```

Document:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "customerId": "C001",
  "name": "Lê Thu Trang",
  "email": "trang@example.test",
  "loyaltyPoints": 200,
  "status": "ACTIVE",
  "aggregateRevision": 17
}
```

Target v2:

```text
Cluster: couchbase-prod
Bucket: appdata
Scope: identity
Collection: profiles
Key: profile::tenant-a::C001
```

Document:

```json
{
  "docType": "profile",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "customerId": "C001",
  "profile": {
    "displayName": "Lê Thu Trang"
  },
  "contact": {
    "emailRaw": "trang@example.test"
  },
  "status": "ACTIVE",
  "aggregateRevision": 17
}
```

`loyaltyPoints` **does not validly vanish** when splitting profiles: the architecture must decide whether it stays in `crm.customers` or moves to a dedicated `loyalty.accounts` aggregate. If the plan intends to delete the source, dropping this field without an alternative source of truth is **business data loss**, even if v2 profiles are structurally valid.

This lesson distinguishes:

- **Scenario A — single collection:** expand v1 JSON so both legacy and v2 fields coexist inside one document.
- **Scenario B — two collections:** copy profiles to `identity.profiles` and synchronize changes before transferring read/write ownership.
- **Scenario C — two clusters or multiple datastores:** no single shared commit is guaranteed by Spring `@Transactional` alone; requires reconciliation, streams/outboxes, and recovery plans.

## 3. Why Allow Concurrent Reads and Writes?

An offline migration pauses all writers, copies, verifies, and reopens. That is easier to reason about, yet not every product tolerates downtime. Online migrations keep serving live traffic, at the cost of handling:

- API pods running **two releases** simultaneously during rolling deployments.
- Batch workers and consumers not yet upgraded.
- v1 and v2 documents sharing one collection or spanning two collections.
- Users editing profiles while backfill copies older snapshots.
- Deletes/TTLs occurring after the source was copied but before the target is deleted.
- SQL++ queries hitting secondary indexes that lag slightly behind mutations.
- Pre-cutover requests completing **after** a flag flips.
- Client retries on timeouts delivering older commands a second time.
- Rollback expectations where the source turns stale once the target takes writes.

The goal is not “every replica always has identical bytes,” but **a consistency level defined by business contracts** with verifiable proof.

### 3.1. Data Freshness Is a Business Requirement

For a personal profile page, an app might tolerate a shadow target lagging a few seconds—yet must never display the old email right after a user updated it and saw a success banner.

For account balances or access permissions, **stale reads** of even a few seconds may be unacceptable. Freshness tolerances must drive architectural choices upfront, not be discovered post-deploy.

## 4. Two Compatibility Directions: Backward and Forward

| Reader/Writer | Document v1 | Document v2 |
| --- | --- | --- |
| **App v1 reader** | Reads normally | Reads only if legacy fields/type contracts remain compatible |
| **App v2 reader** | Needs compatibility adapter | Reads natively as v2 |
| **App v1 writer** | Writes as before | Can strip new fields on full-document saves |
| **App v2 writer** | Must preserve legacy fields or upgrade in place | Writes under v2 policy |
| **Backfill** | Idempotent transform, CAS | No-op / verify |
| **CDC consumer** | Must understand revisions/versions | Must never downgrade |
| **Rollback build** | Must be tested on mixed data | Never assume compatibility without testing |

**Backward compatibility** generally means new readers understand old data. **Forward compatibility during rollout** means older readers and writers remain safe around data produced by newer releases—which can be harder.

### 4.1. App v1 Reading v2 Does Not Prove App v1 Can Write v2

If the v1 Java class declares only `name` and `email`, a `repository.save(entityV1)` against a document holding `profile`/`contact` can overwrite the entire JSON and wipe out the new fields. A matching CAS only confirms nobody modified the document since it was read; **CAS does not know new fields ought to be preserved**.

## 5. Designing Transitions Around Explicit Phases

```mermaid
flowchart TD
    A["PREPARE: inventory, backup, target/index"] --> B["EXPAND: compatible readers & writers"]
    B --> C["BACKFILL: transform/copy with CAS"]
    C --> D["CATCH_UP: tail create/update/delete"]
    D --> E["SHADOW + CANARY: compare reads"]
    E --> F{"Go / No-go"}
    F -->|"NO-GO"| G["Pause, fix & continue verifying"]
    F -->|"GO"| H["WRITE CUTOVER: switch write owner"]
    H --> I["READ CUTOVER + STABILIZE"]
    I --> J["CONTRACT: drop legacy after rollback window"]
```

| Phase | Write source | Read source | Gate to advance |
| --- | --- | --- | --- |
| `PREPARE` | Source | Source | Backup/restore rehearsal, inventory, target capacity |
| `EXPAND` | Source | Source + compatibility | New app reads v1/v2; old app does not break v2 |
| `BACKFILL` | Source | Source | Idempotent copy without overwriting live updates |
| `CATCH_UP` | Source | Source | Delta backlog draining; deletes/expiries handled |
| `SHADOW_READ` | Source | Source served to clients; target compared silently | Parity and latency within SLOs |
| `CANARY_READ` | Source | Target for eligible cohorts | Freshness / read-your-writes meets contract |
| `WRITE_CUTOVER` | Switches Source → Target | Coordinated by route version | In-flight writes / barrier / offset settled |
| `STABILIZE` | Target | Target | Zero legacy writes; errors and drift stable |
| `CONTRACT` | Target | Target | Rollback window elapsed; archive/clean per policy |

The ordering between canary reads and write cutover can adapt to contract needs. **Never route canary reads to the target before the target is fresh enough**, just to follow a generic diagram.

## 6. Source-of-Truth State Must Be Declared Explicitly

A clear policy looks like:

```text
Phase 1..5:
  writeOwner = SOURCE
  target = derived copy, may lag

Phase WRITE_CUTOVER:
  barrier stops new source writes
  drain in-flight source writes
  catch up confirmed deltas
  switch writeOwner = TARGET

Phase STABILIZE:
  writeOwner = TARGET
  source = stale rollback candidate unless reverse-synced
```

**Never allow two stores to independently decide the same business attribute without a conflict policy.** If a team calls both source and target “the source of truth,” define ownership explicitly **per field or per aggregate**, rather than falling back to last-write-wins.

### 6.1. When Different Fields Have Different Owners

Profile name/email might be owned by Identity Service while `loyaltyPoints` is owned by Loyalty Service. In that case, migration should **split ownership deliberately** rather than treating JSON differences across the two collections as bugs.

Build a **canonical projection** comparing only fields expected to stay equivalent across both sides.

## 7. Strategy 1: Dual-Read, Single-Write

During transition, a v2 application can:

- **Write solely to the source.**
- Read the source as the authoritative truth.
- Optionally read the target for shadow comparisons or policy-governed fallbacks.
- Have backfill/catch-up update the target asynchronously outside request paths.

This is generally far easier to coordinate than letting both stores accept direct writes.

```mermaid
flowchart LR
    C["API v2"] --> W["Write router"]
    W --> S["Source: crm.customers"]
    C --> R["Read router"]
    R --> S
    R -.-> T["Target: identity.profiles"]
    S --> D["Backfill + delta worker"]
    D --> T
```

### 7.1. Fallbacks Are Not Always Safe

If target `get` returns not found while the source still has the document, falling back to the source works—unless target not found happened because **the customer was legitimately deleted after write cutover**, in which case falling back to a stale source **resurrects deleted data**.

Fallbacks are safe only when you know:

- The exact routing phase and current owner.
- Source and target map to the same tenant and key.
- No newer tombstone, deletion, or revision exists on the new owner unknown to the fallback store.
- Client consistency contracts permit it.
- Errors like `403`/RBAC, timeouts, and invalid mappings **are never swallowed as `404`**.

## 8. Strategy 2: Dual-Field Inside the Same Document

Retain legacy fields while adding v2 fields:

```json
{
  "docType": "customer",
  "schemaVersion": 2,
  "name": "Lê Thu Trang",
  "email": "trang@example.test",
  "profile": {
    "displayName": "Lê Thu Trang"
  },
  "contact": {
    "emailRaw": "trang@example.test"
  }
}
```

**Benefit:** Both representations live in **one document**, so a single appropriate mutation updates both atomically **at the document level**, eliminating cross-keyspace dual-writes.

**Risk:** A v1 writer might update only `name` without updating `profile.displayName`, producing **two conflicting values** inside the same JSON; or a v1 full save might strip the nested fields entirely.

### 8.1. Consistency Policy for Dual-Field Documents

Define:

```text
Invariant while document is shared by v1 and v2:

profile.displayName == name
contact.emailRaw == email

If a discrepancy occurs:
  do not pick one side at random;
  use write owner / revision / audit policy
  to determine which value is authoritative.
```

During the expand phase, either upgrade **every writer** to update both fields **in the same mutation** or keep older writers away from fields owned by the new schema.

### 8.2. Never Rush to Delete Old Fields

Dropping `name`/`email` while even one v1 pod or background job remains active will break it. Contraction timing depends on actual rollout state, not just the percentage of v2 readers.

## 9. Writing One Document With CAS While Preserving JSON

When updating legacy and v2 fields together, an SDK KV pattern looks like:

```java
package com.example.crm;

import java.util.Objects;

import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.ReplaceOptions.replaceOptions;

public final class CompatibleProfileWriter {

    private final Collection customers;

    public CompatibleProfileWriter(Collection customers) {
        this.customers = customers;
    }

    public void changeName(
            String key,
            String authorizedTenant,
            String newName) {

        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }

        GetResult read = customers.get(key);
        JsonObject original = read.contentAsObject();

        if (!Objects.equals(
                authorizedTenant,
                original.getString("tenantId"))) {
            throw new SecurityException("Wrong tenant");
        }

        JsonObject updated =
                JsonObject.fromJson(original.toString());

        JsonObject profile = updated.getObject("profile");
        if (profile == null) {
            profile = JsonObject.create();
        }

        profile.put("displayName", newName);
        updated.put("profile", profile);
        updated.put("name", newName);
        updated.put("schemaVersion", 2);

        customers.replace(
                key,
                updated,
                replaceOptions()
                        .cas(read.cas())
                        .preserveExpiry(true));
    }
}
```

**This example focuses on a single write attempt** without bounded retries. On a CAS mismatch:

1. **Re-read** the current document.
2. Re-check status, tenant, and business policies.
3. Recompute both representations from the original command and fresh state.
4. Retry within bounds with backoff, or return a conflict.
5. Never reuse stale CAS tokens or stale JSON snapshots.

### 9.1. Why Clone Raw JSON?

A v1 Java entity may not map new nested fields, risking data loss on full-document `save`. Cloning raw JSON preserves unknown fields within this example's scope. **You still must test with nested JSON, numeric types, custom serialization, and malformed inputs.**

### 9.2. `preserveExpiry(true)` Is a Version-Sensitive Contract

Verify expiry preservation on `replace` against your exact SDK/Server combination. Never omit the option assuming TTL stays intact, and never treat this snippet as proof for all TTL-bearing datasets without testing.

### 9.3. CAS Does Not Solve Read Policies

Preventing lost updates on writes is not enough if new readers still hit a stale target shadow copy. **Write correctness** and **read freshness** are distinct goals.

## 10. Distinguishing schemaVersion From CAS and Revisions

| Value | Meaning | Used for event ordering? |
| --- | --- | --- |
| `schemaVersion` | JSON generation, e.g. 1/2 | No |
| Spring Data `@Version Long` | Optimistic locking / CAS metadata | No |
| SDK `GetResult.cas()` | Current document version token | Never compare numerically for order |
| `aggregateRevision` | Business sequence managed per aggregate | **Yes**, if policy guarantees monotonicity |
| `commandId` | Intent identifier, stable across retries | Used for deduplication |
| `eventId` | Logical event identifier, stable across republishes | Used for deduplication |
| `attemptId` | Technical attempt identifier | Never replaces command/event IDs |
| `routeEpoch` | Write-owner generation | Used for fencing/ownership |
| `backfillRunId` | Single job execution | Never replaces business versions |

CAS detects modifications since read; **it is not a global clock**. To guard against out-of-order deltas, manage `aggregateRevision` or an `eventSequence` explicitly at the application layer.

## 11. Why Can an Old Writer Corrupt the New Schema Even With a Valid CAS?

Timeline:

```text
T0: Document C001 holds name + profile.displayName.
T1: App v1 reads latest C001, CAS = B.
T2: App v1 builds CustomerEntity with only name/email.
T3: App v1 saves the whole entity with CAS = B.
T4: C001 gets CAS = C, yet JSON now lacks profile.
```

No stale write occurred; CAS B was valid at T3. The bug happened because **writer serialization failed to preserve newer fields**.

### 11.1. Defenses

- Deploy compatible writers before backfilling.
- Avoid v1 full-document saves on expanded fields/collections.
- Use sub-document mutations or field-preserving mappings where supported.
- Test the **actual v1 binary** reading, modifying, and saving v2 documents.
- Monitor for schema regressions: v2 → v1, missing nested fields, or dual-field mismatches.
- If an old writer cannot be upgraded, use a maintenance barrier or routing to block those writes.

**“v2 readers can read v1” alone is insufficient for zero-downtime migrations.**

## 12. Spring Data Mapping and Repositories While Two Versions Coexist

Sample entity:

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
    private Integer schemaVersion;
    private String name;
    private String email;
    private Profile profile;
    private Contact contact;
    private String status;

    @Version
    private Long version;

    public CustomerDocument() {}
    // Constructors, getters/setters, and validation.
}
```

Repository:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<CustomerDocument, String> {
}
```

### 12.1. `@Version` and Legacy Data Mapping

In Spring Data Couchbase, `@Version` typically binds to CAS to catch stale entity saves. Never treat `@Version` as the JSON `schemaVersion`. Legacy documents may omit nested objects, so **compatibility adapters** must handle missing fields and invalid shapes rather than unconditionally calling `getProfile().getDisplayName()`.

### 12.2. Type Discriminators

Spring Data may write and filter by metadata such as `_class`/type aliases depending on configuration. Documents copied raw across collections or converted from `CustomerDocument` to `ProfileDocument` can carry mismatched type metadata.

Test **actual Repositories and Templates** reading and executing derived queries on the target, not just raw SDK `collection.get`.

### 12.3. A Repository Is Not an Automatic Read Router

Changing `@Collection("profiles")` on a v2 entity changes which keyspace Spring Data targets, yet **does not automatically fall back to `crm.customers`** when a document is missing in the target. When dual-read is required, build an **application-level router/adapter** orchestrating two data paths with explicit error policies.

## 13. Reading v1/v2 Data: Compatibility Adapters and Classified Outcomes

An adapter should return structured outcomes instead of returning an object full of `null`s:

```text
readCustomer(source or target):
  FOUND_VALID_V1
  FOUND_VALID_V2
  NOT_FOUND
  DELETED_TOMBSTONE
  INCOMPATIBLE_SCHEMA
  DATA_CONFLICT
  TEMPORARILY_UNAVAILABLE
  ACCESS_DENIED
```

These distinct cases **must never be collapsed** into `Optional.empty()`.

### 13.1. Dual-Read Does Not Mean Reading Both on Every Request

Reading both stores on every request doubles latency/cost and risks inconsistent responses if a write lands between the two reads. Options include:

- Primary from source, sampled shadow reads from target.
- Primary from target with conditional fallback.
- Routing driven by ownership epoch/revision.
- Canaries scoped to verified tenant/user cohorts.
- Offline/background diagnostics comparing canonical projections.

### 13.2. Missing Data Differs From Corrupt Data

If the v2 target exists yet `profile.displayName` is mistyped, falling back to the source must not turn a mapping bug into a silent “everything looks normal” response without logs or alerts; diagnose and repair it.

## 14. Read Fallback: Use Only When Proven Safe

Suggested decision flow:

```mermaid
flowchart TD
    A["Read request with tenant + ID"] --> B{"Current read owner"}
    B -->|"SOURCE"| C["Read source + compat parse"]
    B -->|"TARGET"| D["Read target"]
    D --> E{"Target outcome"}
    E -->|"Valid & fresh"| F["Return target"]
    E -->|"Known missing before migration"| G["Allowed fallback?"]
    E -->|"Tombstone / deleted"| H["Return deleted; NO fallback"]
    E -->|"RBAC / invalid schema"| I["Error + alert; NO silent fallback"]
    E -->|"Timeout/unknown"| J["Apply availability policy, not automatic 404"]
    G -->|"Yes under policy"| C
    G -->|"No"| K["Retry/reconcile/known error"]
```

### 14.1. When Is Fallback Permitted?

Some applications allow fallback **before cutover**, while the source is authoritative and the target lacks uncopied records. Once the target accepts exclusive writes, the source may turn stale; fallbacks afterward are safe only with verified **reverse-sync or freshness guarantees** satisfying the contract.

### 14.2. Never Fall Back Across Tenants

`profile::tenant-a::C001` must never fall back to `customer::tenant-b::C001` merely because `customerId` matches. Derive tenant from authenticated context and ensure key mapping is injective across the migrated scope.

## 15. Read-Repair: Is Fixing Missing Targets During Reads Safe?

**Read-repair** means triggering a target update from the source of truth when a read notices the target is missing or stale. A naive yet risky pattern:

```java
if (targetNotFound) {
    var legacy = source.get(key).contentAsObject();
    target.upsert(targetKey, convert(legacy));
}
```

Risks:

- The source may have been deleted right after the read.
- Another new writer may have created the target right after `targetNotFound`.
- The held payload may already be stale.
- Concurrent read requests race with one another.
- TTL/expiry gets reset.
- Read requests slow down and trigger write amplification.
- If the target is already the owner, copying from the source **downgrades data**.

### 15.1. Designing Conditional Read-Repair

A safer protocol:

1. Check the **current write owner** and `routeEpoch`.
2. Repair only while the source remains authoritative.
3. Read the source with required metadata; verify tenant/key, deletion state, and schema.
4. Transform deterministically while preserving the original source revision.
5. Use **target insert-only** if the target is absent—never `upsert` stale payloads.
6. If the target exists, compare revisions/payloads; update conditionally or enqueue reconciliation.
7. Never treat a read timeout as reason to delete or resurrect a document.
8. Emit metrics, enforce rate/budget limits, and add a circuit breaker.
9. Never let repair alter out-of-policy business fields.
10. Offload complex keys to a background worker rather than blocking API threads.

**Read-repair can help convergence**, yet never replaces change capture or a final cutover barrier when tight freshness is required.

## 16. Shadow Reads: Verifying the Target Without Impacting Users

In `SHADOW_READ`, the application returns the source response to clients while reading the target **for internal comparison**:

```text
Client request -> Source KV / Repository -> Response

                    \--> Target KV / Repository
                         -> canonical compare
                         -> metrics + sampled diagnostics
```

### 16.1. What to Compare?

| Field/Aspect | How to verify |
| --- | --- |
| Key mapping | Source key maps to expected target key |
| Tenant | Key, body, and caller tenants align |
| Name/email | Normalize into identical canonical business views |
| Status | Effective status matches without staleness |
| Revision | Target has applied at least the source's confirmed revision |
| Deletes/TTLs | Zero “ghost” documents lingering in target |
| Shape/type | Valid Spring Data v2 entity mapping |
| Latency | Target p50/p95/p99 per cohort |
| Errors | Timeouts, RBAC errors, missing indexes, invalid data |
| Privacy | Never log raw sensitive payloads |

### 16.2. Shadow Reads Have Their Own Races

If the source is read at T1, the target at T2, and a write occurs in between, the two values may **legitimately differ**. Do not flag every difference as corruption without a shared revision/snapshot contract.

Use `aggregateRevision`/event watermarks and sampling rules to separate **expected lag** from **unexplained drift**.

### 16.3. Avoid Ad-Hoc Shadow Writes as Side Effects

Some systems try “shadow writing” to the target on request completion. Without outboxes, retries, and reconciliation, that becomes an unguarded **dual-write** prone to partial failures. Shadow reading is much safer than shadow writing; never conflate them.

## 17. Read-Your-Writes Across Two Sources

Suppose a user updates their email, gets `200 OK` from the source, and the profile page hits a lagging target copy:

```text
T0 user updates email -> source revision 18 (COMMITTED)
T1 HTTP 200 returned
T2 user GET profile routed to target revision 17
T3 user sees old email
```

That violates **read-your-writes** if the API promises users immediately see confirmed updates.

### 17.1. Protections

- **Keep read routing on the source** while the source remains write owner.
- Return `aggregateRevision=18` or a read token; target readers serve only once target revision ≥ 18.
- Apply bounded **sticky reads** to the authoritative source per session or tenant based on data and policy.
- Fall back/retry against the source when the target hasn't reached the required revision **only while the source is authoritative**.
- Wait for target delta convergence within a tight deadline, surfacing a pending state if exceeded.
- After write cutover, read from the target as owner—never silently revert to a stale source.

### 17.2. Monotonic Reads Across Requests

If a user already observed revision 18, subsequent requests must not drop back to revision 17 even if load balancers shift cohorts. Tracking a `minimumSeenRevision`/`routeEpoch` per session or API contract prevents “time travel.”

Never treat such tokens as security controls; verify tenant and access permissions independently.

## 18. Stale Reads Do Not Come Only From the Target Collection

Stale or wrong reads can also arise from:

- Uninvalidated in-memory or Redis caches.
- SQL++ secondary indexes lagging behind recent writes.
- Read-replica or replication lag.
- An app pod holding a stale routing flag.
- Clients caching routes to an old bucket/source.
- A v1 worker rewriting the legacy schema.
- CDC consumers replaying delayed events.
- Spring Data derived queries with mismatched discriminators or indexes.
- TTL/deletions handled on only one side.

When investigating read mismatches, trace **keyspace → KV/SQL++ read path → cache → route epoch → revision → write owner**, rather than merely comparing JSON in two collections.

## 19. Write Paths: Pick One Owner Before Choosing Dual-Write

**Single write owner** is the simplest architecture to prove correct when business invariants matter.

While the source owns writes:

```text
HTTP command
  -> validate/auth
  -> source local write (commit)
  -> outbox / change capture
  -> delta consumer updates target
  -> target becomes eventually consistent
```

**Never assume the target is already synced merely because the source write succeeded.** APIs can return a source receipt with revision plus a `TARGET_SYNC_PENDING` indicator if UI workflows need visibility.

### 19.1. Dual-Write Is an Optimization, Not Free Atomicity

If one request writes both source and target, ask:

- Do both truly run inside the **same supported Couchbase transaction context**?
- If not, what happens when the first write succeeds and the second fails?
- If the command retries, will it apply the business effect twice?
- Which version/epoch does each side carry?
- On delete, are both deleted in the right order?
- Once the target becomes the primary write destination post-cutover, when do source writes stop?

## 20. Dual-Writing With Two KV Calls Has Failure Windows

Pattern:

```java
source.replace(sourceKey, newSourceBody);
target.upsert(targetKey, newTargetBody);
```

Failure cases:

| Failure point | Source | Target | Consequence |
| --- | --- | --- | --- |
| Before both writes | Unchanged | Unchanged | Command can retry safely |
| After source write, before target write | Updated | Old | Target goes stale |
| After target write, before source write (if reversed) | Old | Updated | Target reflects uncommitted state |
| After target commit, before ACK | Updated/pending | Ambiguous outcome | Retries risk overwriting target |
| After both writes, HTTP response lost | Updated | Updated | Client retries command |
| Two interleaved requests | Newer rev lands second | Older rev lands last | Regression |

**Reordering the two calls does not make two independent writes atomic.**

### 20.1. `@Transactional` Does Not Automatically Span Two Keyspaces

```java
@Transactional(transactionManager = "couchbaseTransactionManager")
public void saveBoth() {
    sourceRepository.save(customer);
    targetRepository.save(profile);
}
```

Claim atomicity only if your **exact Spring Data version, transaction manager, proxy interception, buckets/keyspaces, and operations** participate in the same transaction. If repositories belong to different managers or clusters, a single manager annotation cannot coordinate both.

### 20.2. Never Call HTTP or Message Brokers Inside Transaction Callbacks

SDK transaction callbacks can retry; external HTTP calls, emails, Kafka/RabbitMQ publishes, and PostgreSQL writes do not roll back when Couchbase aborts. Use outboxes, idempotency, and reconciliation instead.

## 21. SDK Transactions Within the Same Couchbase Deployment: Scope to Test

When both collections reside within the transaction scope supported by Couchbase Server and the Java SDK, you can structure:

```java
cluster.transactions().run(ctx -> {
    // Read source via ctx.get(...)
    // Validate tenant, status, commandId/revision.
    // ctx.replace(sourceResult, updatedSource);
    // ctx.insert(targetCollection, targetKey, updatedTarget);
    // Or ctx.replace(targetResult, updatedTarget) with guards.
});
```

This is **transaction-boundary pseudocode**. Safe execution requires:

- Using transaction-aware `ctx.get`/`ctx.insert`/`ctx.replace`—never mix plain `collection.upsert` outside the context.
- Handling existing target documents and idempotency.
- Re-reading and recomputing on **every attempt**, since callbacks can retry.
- Enforcing per-document ownership/revision and TTL policies.
- Proper ATR/metadata config, RBAC, version compatibility, and durability.
- Forced-abort tests after the first mutation proving partial commits never persist.

If the target sits on a **different cluster**, standard SDK Couchbase transactions cannot commit across two independent clusters.

### 21.1. Never Run a “Campaign-Wide Transaction”

One transaction per small aggregate can be practical; never open a multi-hour transaction for an entire backfill. The broader job still needs checkpoints, resumption, catch-up, verification, and backups.

## 22. Outbox: Keep Source Mutations and Sync Intent in One Commit

A solid pattern uses a **local Couchbase transaction** to update the source and insert an outbox event:

```mermaid
flowchart LR
    A["ChangeCustomer command"] --> T["Source Couchbase transaction"]
    T --> S["Update source revision"]
    T --> O["Insert outbox CustomerChanged"]
    O --> R["At-least-once relay"]
    R --> C["Target sync consumer"]
    C --> D["Target keyspace + inbox/revision guard"]
```

**Strength:** Once the source mutation commits, the sync intent is durably persisted in Couchbase; the relay can resume after crashes.

**Limitation:** Applying the event to the target is **not in the same atomic commit** as the source transaction when handled asynchronously; events may still arrive duplicated, delayed, or out of order.

### 22.1. Identifiers to Keep Distinct

```text
commandId: cmd::tenant-a::C001::change-email::REQ9001
eventId:   evt::tenant-a::C001::rev18
aggregateId: customer::tenant-a::C001
aggregateRevision: 18
routeEpoch: source-owned-v1
attemptId: delivery-7
```

`eventId` and `commandId` stay **stable across retries**. `attemptId` can change per delivery attempt. Never generate random event IDs inside retryable transaction callbacks.

## 23. SDK Example: Atomically Updating Source and Recording Intent

The example below assumes the source document carries an application-managed `aggregateRevision` and an incoming unique `commandId` for the email change.

```java
package com.example.migration;

import java.util.Objects;

import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.transactions.TransactionGetResult;

public final class SourceWriteWithOutbox {

    private final Cluster cluster;
    private final Collection customers;
    private final Collection outbox;

    public SourceWriteWithOutbox(
            Cluster cluster,
            Collection customers,
            Collection outbox) {
        this.cluster = cluster;
        this.customers = customers;
        this.outbox = outbox;
    }

    public void changeEmailNewCommand(
            String customerKey,
            String authorizedTenant,
            String commandId,
            String newEmail) {

        if (commandId == null || commandId.isBlank()
                || newEmail == null || newEmail.isBlank()) {
            throw new IllegalArgumentException(
                    "Command is missing required information");
        }

        // Stable ID supplied by request, not created inside callback.
        String eventKey = "outbox::"
                + authorizedTenant + "::" + commandId;

        cluster.transactions().run(ctx -> {
            TransactionGetResult result =
                    ctx.get(customers, customerKey);

            JsonObject body = result.contentAsObject();

            if (!Objects.equals(
                    authorizedTenant,
                    body.getString("tenantId"))) {
                throw new SecurityException(
                        "Not permitted to update another tenant's customer");
            }

            Long oldRevision =
                    body.getLong("aggregateRevision");
            if (oldRevision == null || oldRevision < 0) {
                throw new IllegalStateException(
                        "Missing valid revision");
            }

            long nextRevision =
                    Math.addExact(oldRevision, 1L);

            JsonObject next =
                    JsonObject.fromJson(body.toString());

            JsonObject contact =
                    next.getObject("contact");

            if (contact == null) {
                contact = JsonObject.create();
            }

            // Dual-field update within the same source JSON.
            next.put("email", newEmail);
            next.put("contact",
                    contact.put("emailRaw", newEmail));
            next.put("schemaVersion", 2);
            next.put("aggregateRevision", nextRevision);

            JsonObject event = JsonObject.create()
                    .put("eventId", commandId)
                    .put("eventType", "CustomerChanged")
                    .put("aggregateId", customerKey)
                    .put("tenantId", authorizedTenant)
                    .put("revision", nextRevision)
                    .put("commandId", commandId)
                    .put("deliveryStatus", "PENDING");

            ctx.replace(result, next);
            ctx.insert(outbox, eventKey, event);
        });
    }
}
```

**This example demonstrates only the path for a new command**, not full idempotent API responses. When retrying the same `commandId`, `ctx.insert` colliding on the outbox key must trigger **command marker/payload reconciliation returning the prior outcome**, rather than rotating `commandId` to bypass deduplication. If the same key arrives with a different payload, report a conflict.

### 23.1. Choosing Event Payloads

Events can carry a canonical snapshot, the source revision, or just a reference. If consumers always re-read the live source, they may observe a revision **newer** than the event. That works for **latest-state projections**, yet fails if consumers must apply every state transition in order.

Explicitly contract **snapshot-of-event** vs. **refresh-to-latest**—never mix them implicitly.

### 23.2. Outboxes Do Not Solve Everything

An outbox guarantees source mutation + sync intent; it does not confirm target delivery. You still need relay tracking, consumer retries, inbox/revision guards, lag metrics, and reconciliation. If a v1 app still mutates the source directly **without writing to the outbox**, the target misses those changes; upgrade/block that writer or use a change-capture mechanism that covers it.

## 24. Target Consumer: Revision Guards and Idempotency

An event:

```json
{
  "eventId": "evt::tenant-a::C001::rev18",
  "aggregateId": "customer::tenant-a::C001",
  "tenantId": "tenant-a",
  "revision": 18,
  "eventType": "CustomerChanged"
}
```

When the target is at revision 17, the consumer applies revision 18. Handle all cases:

| Target state | Event | Action for latest-state projection |
| --- | --- | --- |
| Absent | 18 | Create target if source/payload valid and no newer tombstone exists |
| Rev 17 | 18 | Conditional update after validation |
| Rev 18 | 18 | Duplicate / no-op after verifying event/payload |
| Rev 19 | 18 | Stale event / no-op; never downgrade to 18 |
| Deleted rev 19 | Update 18 | Never resurrect |
| Rev 17 | Event 20 skipping 18–19 | If **delta**, hold/replay gap; if latest-state snapshot per contract, refresh latest and verify |

### 24.1. Revisions Must Update Atomically With the Source

If two source writers concurrently read revision 17 and both write revision 18 across separate steps, sequence numbers collide. For each aggregate, revision increments must be protected by **CAS or transaction-aware conflict detection** on the same guard document or an appropriate sequence allocator.

### 24.2. Never Use Per-Process Wall Clocks as Global Order

Clock skew, retries, and network reordering mean `updatedAt` timestamps from different pods do not form a reliable total order. Timestamps help audits and monitoring, whereas `aggregateRevision` or contracted event sequences prevent regressions.

## 25. Never Synchronize by Unconditionally Upserting Every Incoming Event

Wrong:

```java
void onCustomerChanged(Event event) {
    JsonObject projected = event.payload();
    target.upsert(event.targetKey(), projected);
}
```

If rev 18 arrives **after** rev 19 due to retries, the target gets downgraded. It can also resurrect deleted documents.

### 25.1. Conditional Target Application

Pattern:

```text
read target with CAS
read event revision + expected payload
if target revision >= event revision:
    verify duplicate/stale; skip write
else if newer tombstone revision exists:
    ignore stale event
else if delta requires missing intermediate revisions:
    park/reconcile
else:
    transform/validate
    replace target with CAS, or insert-only if absent
    on CAS conflict: re-read and re-evaluate
```

If the consumer also records an inbox deduplication marker, and inbox + target lie within a supported Couchbase transaction boundary, commit marker and target mutation atomically. Otherwise, marker and target writes have their own partial-failure window, making **revision/key-based idempotency directly on the target** essential.

### 25.2. Never ACK Ambiguous Outcomes

If a target mutation times out or has an ambiguous commit outcome, the consumer must not assume success or failure. Re-read the revision/marker once infrastructure allows; ACK only when the outcome is clear enough for safe duplicate handling.

## 26. Deletes and Expiries: Guard Against Document Resurrection

Deleting a source document is not merely “the source stops returning JSON.”

Timeline:

```text
T1: Source C001 revision 18 copied to target.
T2: User deletes C001 via delete operation revision 19.
T3: Target receives tombstone/delete rev 19.
T4: Delayed retry of update rev 18 arrives.
T5: A blind upsert resurrects C001 in target.
```

### 26.1. What Does a Tombstone Hold?

A delete marker might contain:

```json
{
  "aggregateId": "customer::tenant-a::C001",
  "tenantId": "tenant-a",
  "eventType": "CustomerDeleted",
  "aggregateRevision": 19,
  "deleted": true,
  "deleteCommandId": "DEL9001"
}
```

Tombstones must be retained long enough to outlast **late events, stream replays, retries, and rollbacks** per retention policy. Purging tombstones too early erases knowledge of “deleted at which revision.”

### 26.2. TTL Differs From Explicit Deletes

When a source document expires via TTL, it can vanish without the application issuing a `CustomerDeleted` command. For TTL-governed data, sync must implement **expiry propagation** via metadata, supported change streams, or reconciliation—never assume all expirations travel through the application outbox.

If approved policy gives the target a different retention duration from the source, parity does not mean “identical existence/expiry”—document the exception explicitly.

## 27. TTL During Dual-Field and Dual-Store Phases

TTLs can drift due to:

- A `replace` omitting expiry preservation.
- A target insert omitting source expiration metadata.
- Target bucket/collection `maxTTL` or defaults differing.
- Source documents expiring between scan and copy.
- Read-repair accidentally resurrecting expired records.
- Rollback copying target back to source with a fresh relative TTL instead of preserving absolute expiry.

### 27.1. Verify Preserve-Expiry on Your Exact Version

In Java SDK 3.x, `ReplaceOptions.preserveExpiry(true)` is an option on supporting versions; check your actual SDK/Server dependencies and test pre/post expirations. Never assume every overload of `save`/`upsert`/Template preserves TTL identically.

### 27.2. TTL vs. Business Deadlines

For example, inventory holds carry `reservationExpiresAt`; TTL-expiring one document does not automatically update related stock documents. Whenever migrations alter TTLs, check **cross-document invariants**, not just single-document lifetime.

## 28. CAS, `@Version`, and Lost Updates per Keyspace

Scenario:

```text
T1 Backfill reads source C001 rev 17, CAS=A.
T2 Source API updates email, source rev 18, CAS=B.
T3 Backfill tries replacing source with CAS=A.
→ CAS mismatch prevents overwrite.
```

If backfill **copies to the target** instead of replacing the source:

```text
T1 Copy source rev 17 to target.
T2 Source API writes rev 18.
T3 No delta catch-up runs.
→ Target stays at rev 17; source CAS does not fix target.
```

**CAS protects conditional writes only within its own document/keyspace.** It does not synchronize two collections. Across keyspaces, rely on **revision policies and catch-up**, never copying source CAS into target `@Version`.

## 29. SQL++ Read Consistency and Single-Query Limits

Source query:

```sql
SELECT META(c).id AS documentKey,
       c.tenantId,
       c.customerId,
       c.name,
       c.email
FROM `appdata`.`crm`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = "ACTIVE";
```

Target query:

```sql
SELECT META(p).id AS documentKey,
       p.tenantId,
       p.customerId,
       p.profile.displayName,
       p.contact.emailRaw
FROM `appdata`.`identity`.`profiles` AS p
WHERE p.tenantId = $tenantId
  AND p.status = "ACTIVE";
```

If those two queries execute at slightly different instants, results can diverge legitimately due to intervening writes.

### 29.1. What Does `REQUEST_PLUS` Solve?

Scan consistency controls how caught-up indexes must be before executing a query; `REQUEST_PLUS` provides request-time index visibility per Couchbase contract. However, it:

- Does not merge two separate queries into one atomic snapshot.
- Does not synchronize source and target collections.
- Does not create a Couchbase transaction.
- Does not replace KV/CAS conditional updates.
- Adds wait latency and index pressure that must be benchmarked on a real cluster.

### 29.2. Target Query Readiness

When target KV `get` succeeds yet Repository derived queries fail, check missing indexes, wrong keyspaces, or type discriminators. Test **both KV and SQL++ paths** before canary reads.

## 30. Dual-Collection Spring Data Config: Never Confuse Beans and Keyspaces

Source entity:

```java
@Document
@Scope("crm")
@Collection("customers")
public class LegacyCustomerDocument {

    @Id
    private String id;

    private String tenantId;
    private String name;
    private String email;

    @Version
    private Long version;

    // Constructors/getters/setters.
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
    private Profile profile;
    private Contact contact;
    private Long aggregateRevision;

    @Version
    private Long version;
}
```

Repositories are named by **role and entity type**, never relying on one repository to “guess” which store to read:

```java
public interface LegacyCustomerRepository
        extends CouchbaseRepository<LegacyCustomerDocument, String> {
}

public interface ProfileRepository
        extends CouchbaseRepository<ProfileDocument, String> {
}
```

These fragments assume imports for `org.springframework.data.couchbase.core.mapping.*`, `org.springframework.data.annotation.Id`/`Version`, and required getters/constructors. **This only illustrates mapping** and is not a complete dependency/bean wiring setup.

### 30.1. Changing Buckets Differs From Changing Scopes

`@Scope`/`@Collection` route within the bucket bound to the template/repository infrastructure. If the target lives in another bucket, wire the proper template, client, and repository beans explicitly; swapping annotations alone does not switch buckets. Across clusters, cluster A's transaction manager never manages writes on cluster B.

### 30.2. Versioning Routing Flags

Feature flags should carry a **`routeEpoch`/`configVersion`** so stale pods still running old configs are detectable. Never just toggle `useV2=true` assuming every instance switches simultaneously.

## 31. Read Routing as an Explicit Service

An interface separates routing decisions from CRUD:

```java
public enum DataOwner {
    SOURCE,
    TARGET
}

public record ReadContext(
        String tenantId,
        String customerId,
        long minimumRevision) {
}

public interface CustomerReadRouter {
    CustomerView read(ReadContext context);
}
```

**This is an illustrative application contract**, where `CustomerView` is a shared domain DTO. Implementations should:

1. Authenticate tenant and customer authorization.
2. Read `routeEpoch`/owner from consistent config per policy.
3. Dispatch to source or target KV/Repository.
4. Parse schemas with strict validation.
5. Enforce minimum revision/freshness.
6. Apply fallback **only when permitted**.
7. Emit diagnostic outcomes and trace context.
8. Never leak raw source or target persistence entities out of the API.

### 31.1. Why Use a Canonical `CustomerView`?

Avoid returning `LegacyCustomerDocument` for v1 APIs and `ProfileDocument` for v2 APIs with divergent field sets. A canonical view explicitly defines `customerId`, `tenantId`, `displayName`, `emailRaw`, `status`, `aggregateRevision`, and which fields **do not belong** to the profile.

## 32. Shadow Comparison: Compare Equivalent Projections

Source document:

```json
{
  "name": "Lê Thu Trang",
  "email": "trang@example.test",
  "loyaltyPoints": 200,
  "aggregateRevision": 18
}
```

Target document:

```json
{
  "profile": {
    "displayName": "Lê Thu Trang"
  },
  "contact": {
    "emailRaw": "trang@example.test"
  },
  "aggregateRevision": 18
}
```

If the target holds only profiles, **do not compare raw JSON bytes**; compare canonical projections:

```text
CanonicalProfile {
    tenantId,
    customerId,
    displayName,
    emailRaw,
    status,
    aggregateRevision
}
```

Do not forget `loyaltyPoints`: run a **separate reconciliation** proving it continues living under valid ownership elsewhere.

### 32.1. Comparison Keys Must Enforce Tenant Isolation

Two accounts sharing `customerId` across two tenants must never map onto a single target profile. Key mappers must embed tenant or enforce a proven uniqueness constraint.

### 32.2. Revision Mismatches May Be Temporarily Expected

Source rev 19 vs. target rev 18: during a lag-permitting phase before watermark catch-up, emit `EXPECTED_DELTA_LAG`. At the cutover barrier, if the target remains at rev 18, classify as `UNEXPLAINED_DRIFT` and fail **NO-GO**.

## 33. Route Flags, Write Barriers, and In-Flight Requests

Cutovers fail if you merely flip a feature flag:

```text
T1 Pod A accepts a source write under config epoch 1.
T2 Operator toggles useTarget epoch 2.
T3 Pod B accepts a target write under epoch 2.
T4 Pod A finishes committing its source write post-cutover.
T5 Final delta offset closed at T2, dropping T4's write.
```

A safe protocol requires:

1. Rejecting or rerouting **new source writes** ahead of the barrier.
2. Draining **in-flight source writes** until outcomes settle.
3. Capturing and replaying all confirmed source commits.
4. Freezing a meaningful **delta watermark/offset**.
5. Verifying the target caught up to every source revision and deletion.
6. Enabling target write ownership under the new `routeEpoch`.
7. Detecting and blocking stale-epoch writers, including batch jobs and consumers.
8. Retaining audit records to recover any unexpected late writes.

### 33.1. Does the Entire System Need to Stop?

Long downtime is not always necessary. You can use **per-tenant or per-aggregate cutovers**, brief drains, write queues, or epoch-based fencing protocols. Still, the more writers and stores involved, the more you need a **tested state machine**, not a single boolean flag.

### 33.2. Never Rely on Wall-Clock Time as the Sole Write Barrier

Processes suffer clock skew. “All writes before 10:00” fails to account for requests received at 09:59:59 that commit at 10:00:02. Rely on **explicit ACKs, route epochs, transaction outcomes, and stream positions**.

## 34. Canary Rollouts: Cohort Selection and Monitoring

Example progression:

```text
0% Target reads  -> all from source
1% Shadow-read   -> target measured silently
5% Canary reads  -> verified tenants/cohorts
25% Canary reads -> monitor caches/latency/lag
100% Reads       -> once data satisfies consistency contract
Write cutover    -> per approved ownership protocol
```

These percentages are **illustrative**, not universal defaults.

Assign canaries by **stable cohorts** (tenant or customer hash) so one user never bounces back and forth between source and target and suffers monotonic-read regressions. Watch for sample bias: small quiet tenants do not prove safety on giant tenants or hot keys.

### 34.1. SLOs and Stop Criteria

- Target p95/p99 read latency breaches baseline/SLO.
- Rising source fallback rates.
- Target mapping, index, or RBAC errors.
- Revision lag exceeds latency budget.
- Business-field mismatches, wrong-tenant reads, or resurrection of deleted docs.
- Legacy writers still mutating past the barrier.
- Data Service or Query Service overloaded by shadow reads.
- No rehearsed backup/rollback path ready.

Any **data corruption or cross-tenant exposure** is an immediate hard blocker—never waive it because the percentage looks small.

## 35. Reactive Access: Publishers Do Not Create Cross-Store Consistency

In WebFlux, you might write:

```java
Mono<CustomerView> fromSource = readSource(customerId);
Mono<CustomerView> fromTarget = readTarget(customerId);

return Mono.zip(fromSource, fromTarget)
        .map(pair -> compareAndSelect(
                pair.getT1(), pair.getT2()));
```

This is **read-logic pseudocode only**: `compareAndSelect` must factor in source of truth, revisions, and phase. `Mono.zip` does not snapshot both stores at the exact same instant.

### 35.1. `Mono.when` Is Not Atomic Dual-Write

```java
return Mono.when(
        saveSource(command),
        saveTarget(command)
);
```

Both Publishers execute concurrently; one can succeed while the other fails or cancels. Wrapping two calls in `Mono.when` never creates a Couchbase multi-document transaction.

### 35.2. `CouchbaseTransactionalOperator` Has a Specific Scope

Reactive Spring Data Couchbase integrates transactions for supporting operations and versions. The transaction operator protects **only Publishers participating within that transaction context**—it does not coordinate external HTTP calls, Kafka, PostgreSQL, or two separate Couchbase clusters.

### 35.3. Never Call `subscribe()` in a Side Branch

```java
return readSource(customerId)
        .doOnNext(source -> {
            writeTarget(source).subscribe(); // Unsafe.
        });
```

Fire-and-forget `subscribe()` detaches work from the request lifecycle, error handling, and reactive context, allowing shadow writes to fail silently. For durable intent, use a contracted outbox/queue; for reactive read/compare flows, chain Publishers properly via `flatMap`/`zip`.

### 35.4. Cancellation Does Not Mean Rollback

`timeout(Duration.ofSeconds(3))` can cancel a Publisher before the caller sees an ACK while Couchbase already committed the mutation. Retrying the workflow with `retryWhen` demands **idempotency keys, readback, and outcome classification** so commands never execute twice.

## 36. Using TTLs and Caches Can Mask Stale Data Issues

If target reads return stale data while source KV holds fresh data, inspect:

- Target revision/offset lag.
- Whether cache keys include `routeEpoch`/keyspace.
- Cache invalidation upon ownership handoff.
- Target bucket/collection default and max TTLs.
- Whether document TTLs copied cleanly.
- Whether delete/expiry events are consumed.
- SQL++ index scan consistency and query plans.
- Whether app pods run mismatched config flags.

### 36.1. Cache Keys Must Identify the Source

A cache key containing only `customerId=C001` without tenant or `routeEpoch` can serve source-phase entries into target-phase reads or leak across tenants. Include tenant + entity + route epoch (or enforce equivalent invalidation policies).

### 36.2. Never Use Cache/Document TTL as a Conflict-Resolution Mechanism

Waiting for stale caches or target documents to expire merely hides routing bugs temporarily; it is never a convergence strategy when users expect accurate reads.

## 37. Test 1: v2 Reader Handles Legacy Documents

Fixture:

```json
{
  "docType": "customer",
  "schemaVersion": 1,
  "tenantId": "tenant-a",
  "name": "Lê Thu Trang",
  "email": "trang@example.test"
}
```

Assertions:

- v2 reader returns `CustomerView.displayName="Lê Thu Trang"`.
- No NPE when `profile` is MISSING.
- No fabricated email when `email=null`.
- `tenantId` matches the authorized tenant.
- Future `schemaVersion` values are never downgraded.
- Unknown fields survive if subsequent writes occur.

### 37.1. Unit Test Fragment

```java
@Test
void v2ReaderUsesLegacyNameWhenProfileMissing() {
    JsonObject legacy = JsonObject.create()
            .put("schemaVersion", 1)
            .put("name", "Lê Thu Trang")
            .put("email", "trang@example.test");

    CustomerView result =
            compatibilityAdapter.toView(legacy);

    assertEquals("Lê Thu Trang", result.displayName());
}
```

This fragment assumes `compatibilityAdapter` and `CustomerView` exist. It verifies mapping logic—**it does not verify CAS, query indexes, or live read routing**.

## 38. Test 2: Old Writers Must Never Strip New Fields

A decisive integration test:

1. Seed a v2 document holding `name`, `email`, `profile`, and `contact`.
2. Run the **actual v1 application build** or v1 serializer reading that document.
3. Update `name`/`email` through a v1 request.
4. Fetch raw JSON via the SDK and verify `profile`/`contact` remain intact and consistent.
5. If v1 strips new fields, **the compatibility contract fails**.
6. Do not widen rollout while such v1 writers remain live unless a policy/barrier blocks them.

### 38.1. A Successful CAS Write Is Not a Passing Test

If `@Version` lets the v1 save succeed while raw JSON drops nested fields, the test must fail. Asserting only HTTP `200` or CAS success misses the worst bug.

## 39. Test 3: Two Writers Modifying the Same Document With CAS

Fixture:

```text
name = "Trang"
email = "old@example.test"
CAS = A
```

Two-thread scenario:

- Writer A updates `name`.
- Writer B updates `email`.
- Both read `CAS=A`.
- One succeeds; the other hits a conflict or follows transactional/conditional policy.
- The losing writer re-reads the fresh CAS, recomputes **only its own command's field change**, and preserves the winner's update.
- Once both commands complete, both the new `name` and new `email` exist in the document.

If B retries using the **old snapshot** and performs a full replace, it erases A's new `name`. Integration tests must catch that lost-update bug.

## 40. Test 4: Partial Failure in Dual-Write

Simulate faults:

| Source write | Target write | Expected orchestration |
| --- | --- | --- |
| Succeeds | Succeeds | Verify revision and parity |
| Succeeds | Fails deterministically | Delta retry or repair; never claim atomic commit |
| Succeeds | Timeout/ambiguous | Re-read target; never blindly upsert |
| Fails deterministically | Succeeds | Flag orphan target and reconcile |
| Fails deterministically | Fails | Retry or return error per policy |
| Succeeds | Succeeds, HTTP response lost | Client retries with the **same commandId** |
| Two out-of-order revisions | Newer rev applied | Older event does not downgrade |

Tests must assert **post-failure database state**, not just exceptions. If the design uses a Couchbase transaction spanning two collections, include a forced-abort test proving both mutations roll back together.

## 41. Test 5: Shadow Reads and Read-Your-Writes

Seed source rev 18 and target rev 17:

1. Source GET returns rev 18.
2. Shadow target GET sees 17 and logs **expected lag**, never returning 17 to the user.
3. User updates email; API returns 200 with minimum revision 18.
4. A subsequent GET hits the canary target.
5. While target is below rev 18, the router follows the consistency policy: bounded wait, source read while source is owner, or pending state.
6. Once target reaches rev 18, GET is served by target.
7. Never let the session later regress to rev 17.

Tests must explicitly verify **availability vs. consistency trade-offs**—never treat source fallback as unconditionally valid post-cutover.

## 42. Test 6: Source Deletes and Late Stale Updates

Test timeline:

```text
E18: update C001 email to new@example.test
E19: delete C001
E18: late redelivery
```

Assertions:

- Tombstone/revision 19 is retained per policy.
- Replayed update rev 18 never recreates the target document.
- Read router never falls back to a stale source after an effective delete.
- Duplicate deletes produce no extra side effects.
- If tombstone retention expires sooner than stream replay windows, the test flags the resurrection risk.
- For privacy/compliance deletes, omit unnecessary PII from tombstones and logs.

## 43. Test 7: Cutover With In-Flight Requests

Scenario:

1. Writer A starts updating source under `routeEpoch=1` and pauses at a test barrier.
2. Operator initiates cutover to `epoch=2`.
3. The system must not declare target ownership complete until A's write is **committed, aborted, or resolved per runbook**.
4. A's delta applies or its durable event catches up to the watermark.
5. Writer B under `epoch=2` writes to the target.
6. A cannot sneak an untracked source write in after cutover closes.
7. Client GETs observe both A's and B's effects in proper revision order.
8. Test read/write rollback only when reverse-sync or forward-fix plans satisfy freshness guarantees.

**Never assume pod A halts instantaneously when config changes.** Route epochs and write barriers must handle stale workers and in-flight operations.

## 44. Test 8: SQL++ Indexes, Repositories, and TTL

Fixture:

- Customer v1 with `_class`/type metadata per config.
- Profile v2 in the target collection.
- Target index `(tenantId, status)` created and online.
- One document with a short TTL and one without TTL.
- One customer missing a type discriminator.
- One customer deleted while the index updates.

Assertions:

1. SDK KV `get` reads target accurately.
2. `ProfileRepository.findById` materializes the entity properly.
3. Derived queries / `@Query` over SQL++ return expected rows per index and type filters.
4. `REQUEST_PLUS` consistency is used when tests require immediate index visibility—without assuming a cross-store snapshot between source and target.
5. TTLs are preserved or transformed per policy; expired documents are never resurrected by read-repair.
6. Missing RBAC throws permission errors rather than masquerading as not-found.
7. Spring Data `@Version` reflects target CAS rather than reusing source CAS.

## 45. Test 9: Reactive Cancellation and Idempotency

Design a WebFlux test:

1. Client sends a profile update with a stable `commandId`.
2. The reactive pipeline starts the Couchbase mutation.
3. Client cancels/times out before receiving a response.
4. Inspect the actual document and command/outbox markers.
5. Resend the **exact same `commandId`**.
6. Final state reflects **exactly one business mutation**, without double-incrementing counters.
7. Zero mutations detached via `subscribe()`.
8. Target delta consumer can receive the event again without applying it twice.

Never rely solely on `StepVerifier.expectError` to claim a transaction rolled back; inspect the database/markers directly once outcomes settle or are reported unknown.

## 46. Test 10: Rollback After Target-Exclusive Writes

Suppose:

```text
T0 Source owner, profile email=A.
T1 Cutover to Target owner.
T2 User updates Target email=B.
T3 Target index bug prompts team to consider rolling routes back to source.
T4 Source still holds email=A.
```

Simply flipping `useSource=true` shows users **A**, losing their confirmed update B.

Roll back write ownership to the source only when:

- Reverse synchronization brings the source at least up to revision B.
- Source deletes, TTLs, and other commands are reconciled.
- In-flight target writes are drained or tracked.
- No two conflicting write owners remain active simultaneously.
- Canaries, read-your-writes, and invariants pass.

Otherwise, **forward fixing on the target** is safer than rolling back binaries or routes.

## 47. Observability and Alerting While Two Generations Coexist

| Metric | Meaning |
| --- | --- |
| `migration_source_reads_total` | Reads served by source |
| `migration_target_reads_total` | Reads served by target |
| `migration_shadow_reads_total` | Silent shadow comparisons |
| `migration_fallback_total` | Fallback requests broken down by reason |
| `migration_read_regressions_total` | Reads returning revision lower than `minimumSeen` |
| `migration_shadow_parity_mismatch_total` | Canonical value mismatches |
| `migration_expected_revision_lag` | Expected catch-up differences |
| `migration_unexplained_drift_total` | Discrepancies past watermark |
| `migration_dual_field_mismatch_total` | `name` vs. `profile.displayName` drift |
| `migration_legacy_schema_writes_total` | v1 writers still producing old schemas |
| `migration_delta_lag_seconds` | Source → target sync lag |
| `migration_outbox_pending_oldest_age` | Oldest unapplied outbox intent |
| `migration_duplicate_events_total` | Deduplicated events |
| `migration_stale_event_rejected_total` | Out-of-order stale events rejected |
| `migration_tombstone_resurrection_total` | Deleted-document resurrection faults |
| `migration_cas_conflicts_total` | Contention across readers, writers, and backfills |
| `migration_write_owner_epoch` | Active owner epoch |
| `migration_stale_writer_attempts_total` | Stale-epoch write attempts past barrier |
| `migration_target_query_errors_total` | Index, type, and RBAC errors |
| `migration_ttl_mismatches_total` | Expiry deviations from policy |
| `migration_commit_unknown_total` | Ambiguous mutation outcomes |
| `migration_rollback_readiness` | Rollback drill status |
| `migration_backup_age` | Age of latest backup/restore drill |

### 47.1. Never Log Raw Profiles or PII

Logs and traces need `correlationId`, `commandId`, `eventId`, `routeEpoch`, and keyspace, while handling tenant/customer IDs per policy and never emitting access tokens, full emails, secrets, or sensitive raw JSON to shared telemetry.

## 48. Troubleshooting Matrix

| Symptom | Possible cause | Action |
| --- | --- | --- |
| App v2 NPE reading v1 | Missing compatibility adapter | Parse `schemaVersion`/shape and validate |
| App v1 save drops `profile` | Old full-document serialization | Upgrade/block writer; test rollback binary |
| Source/target email mismatch | Delta lag or missing event | Inspect `eventId`, offset, and revision |
| Target reverts to old email | Unguarded upsert of stale event | Add revision guard, CAS, replay |
| Deleted doc reappears | Fallback, read-repair, or late update | Tombstones, route policies, ordering |
| Continuous CAS mismatches | Hot key with unbounded retries | Backoff, recompute, or quarantine |
| Write succeeds yet GET returns old value | Stale target, cache, or stale flag | Read-your-writes, `minRevision`, sticky routing |
| High shadow diff volume | Comparing two different instants | Revision-aware comparisons |
| Source=target counts yet wrong keys | Key collisions or offset missing/extra docs | Key mapping manifest, canonical diff |
| Target KV exists yet query misses | Index lag, missing index, or type filter | `EXPLAIN`, targeted `REQUEST_PLUS`, metadata |
| Infinite fallback requests | Target permission error treated as 404 | Classify errors and alert |
| Target TTL reset | Copy/upsert omitted expiry policy | Test and fix expiration metadata |
| Outbox backlog stalls | Relay/consumer down or poison event | Retry/DLQ/alert without deleting intent |
| Source mutates after cutover | In-flight pod or legacy worker | Fencing, barrier, `routeEpoch` |
| Rollback loses profile edits | Source stale after target writes | Reverse-sync or forward fix |
| `@Transactional` commits one side | Operations lack shared manager/context | Verify APIs and forced-abort tests |
| Reactive timeout duplicates command | Non-idempotent resubscription | Stable `commandId`, markers, readback |

## 49. Pre-Cutover Production Checklist

### 49.1. Data and Compatibility

- [ ] Source/target keyspaces, key mappings, and per-field ownership clearly defined.
- [ ] v2 readers handle v1/v2 and distinguish missing, null, invalid, and deleted.
- [ ] v1 writers do not strip v2 fields or are safely blocked.
- [ ] Dual-field `name`/`profile` and `email`/`contact` invariants tested.
- [ ] CAS/`@Version` never confused with `schemaVersion`/revisions.
- [ ] Zero target key collisions or cross-tenant mappings.
- [ ] TTL/expiration and deletes/tombstones handled accurately.

### 49.2. Read Path

- [ ] Read routing driven cleanly by owner and `routeEpoch`.
- [ ] Fallbacks permitted only within valid phases and freshness contracts.
- [ ] Shadow reads use canonical projections and revision-aware comparisons.
- [ ] Read-your-writes and monotonic reads meet SLAs.
- [ ] Cache invalidation and keys incorporate tenant and `routeEpoch`.
- [ ] Target Repositories/Templates, type metadata, and SQL++ indexes ready.

### 49.3. Write Path

- [ ] Single owner per aggregate or proven conflict-resolution policy.
- [ ] Command and event IDs remain stable across retries.
- [ ] Target revision guards reject stale or out-of-order events.
- [ ] Outbox/CDC covers creates, updates, deletes, and expiries per contract.
- [ ] Dual-writes have a documented failure matrix and recovery paths.
- [ ] Transactional operations use verified SDK `ctx`/managers/proxies/versions.
- [ ] No non-idempotent external side effects inside retryable callbacks.
- [ ] Handling defined for timeouts and commit-ambiguous outcomes.

### 49.4. Cutover, Rollback, and Operations

- [ ] Initial copy, catch-up, and final verification passed.
- [ ] In-flight source writers and late commits gated by barrier/drain.
- [ ] Delta watermarks and revisions caught up.
- [ ] Source writers fenced/blocked under the new `routeEpoch`.
- [ ] Canary monitoring and stop criteria active.
- [ ] Backup/restore rehearsal documented; RPO/RTO accepted.
- [ ] Reverse-sync or forward-fix procedures rehearsed for target-exclusive writes.
- [ ] Source and legacy fields kept intact throughout the rollback window.
- [ ] Owners assigned for mismatches, quarantine, escalation, and incident rollback.

## 50. Hands-On Labs

Use a test Couchbase setup with `appdata.crm.customers` and `appdata.identity.profiles`, synthetic data only, isolated from production.

**Lab 1 — Inventory.** Create v1/v2, MISSING/null/wrong-type documents, write schema-counting queries, and show how `WHERE docType` skips untyped records.

**Lab 2 — Compatibility adapter.** Build a reader returning canonical `CustomerView` from v1 or v2, distinguishing invalid from deleted.

**Lab 3 — Dual-field.** Expand source JSON with both `name` and `profile.displayName`; assert a single update keeps both identical.

**Lab 4 — Old writer.** Run the real v1 entity/serializer against a v2 doc; observe nested-field loss.

**Lab 5 — CAS concurrent writes.** Have two clients edit `name` and `email` concurrently; retry with re-reads so both edits survive.

**Lab 6 — TTL.** Test `replace` with `preserveExpiry`, measure pre/post TTLs, and check bucket `maxTTL`.

**Lab 7 — Dual-read.** Source primary, target shadow; missing target logs metrics without breaking responses.

**Lab 8 — Read fallback.** Permit fallback while source owns writes; reject fallback once the target holds a newer tombstone.

**Lab 9 — Read-repair.** Target missing while source owns writes; insert-only and refuse to overwrite a target created concurrently by another writer.

**Lab 10 — Shadow parity.** Compare canonical profiles for source rev 17 and target rev 17; flag field mismatches.

**Lab 11 — Revision lag.** Target rev 17, source rev 18; classify as expected lag instead of immediate corruption.

**Lab 12 — Read-your-writes.** User changes email to rev 18; canary GET must not return rev 17.

**Lab 13 — Caching.** Run two route epochs and prove cached entries from source never leak into target reads.

**Lab 14 — Dual-write failure.** Source commits while target fails; design retry/reconciliation instead of claiming atomicity.

**Lab 15 — Outbox transaction.** Use SDK `ctx.replace` on source and `ctx.insert` on outbox event; forced abort must never commit only one side.

**Lab 16 — Consumer deduplication.** Deliver the same event twice; target applies the effect only once.

**Lab 17 — Out-of-order.** Deliver rev 19 before rev 18; verify stale events never downgrade the target.

**Lab 18 — Tombstones.** Delete rev 20 then replay update rev 19; verify target stays deleted.

**Lab 19 — SQL++.** Create target indexes, compare KV `get` against Repository derived queries, and test `REQUEST_PLUS`.

**Lab 20 — Reactive.** Implement `zip`/`flatMap` dual-reads, simulate cancellation, and avoid detached `subscribe()`.

**Lab 21 — Route flags.** Canary one tenant via `routeEpoch`, ensuring sessions never jump backward in revision.

**Lab 22 — Cutover race.** Hold a source write in flight, switch owner, close the delta watermark, and verify zero lost writes.

**Lab 23 — Rollback.** Target receives `email=B` post-cutover while source holds `A`; demonstrate why reverse-sync or forward fix is required.

**Lab 24 — Incident drill.** Upon detecting a target tenant collision or resurrection, pause rollout and reconcile per runbook.

Never inject network faults, delete metadata, shut down clusters, or trigger real payments in production. Run crash and cutover exercises strictly in resettable environments.

## 51. Self-Check Questions

1. Why is a clear write owner still necessary even when both source and target hold the document?
2. How does dual-read differ from dual-write?
3. Why does “App v2 can read v1” not prove rolling deployments are safe?
4. How can a v1 full-document `save` strip v2 fields even when CAS is valid?
5. What advantage does dual-field within one document have over dual-writing across two collections?
6. If `name` differs from `profile.displayName`, can you randomly pick one?
7. How does `schemaVersion` differ from CAS and `aggregateRevision`?
8. Why shouldn't you use numeric CAS ordering as an event sequence?
9. Do `@Scope` and `@Collection` automatically create a cross-keyspace read router?
10. When the target is in another bucket, are entity annotations sufficient?
11. Can source `@Version` be copied straight over to the target?
12. During which phases is falling back from target to source safe?
13. Why must you never fall back after a target tombstone/delete?
14. What are the risks of read-repair calling `upsert` from an old snapshot?
15. Why can shadow reads report differences even with zero data corruption?
16. What does a canonical projection help verify?
17. How can read-your-writes break when routing between two collections?
18. What does a `minimumSeenRevision` token help guarantee?
19. How do monotonic reads differ from read-your-writes?
20. Why doesn't `Mono.zip` snapshot source and target at the same instant?
21. Does `Mono.when` turn two writes into one transaction?
22. When can SDK `ctx` atomically update two collections?
23. Why can't one transaction manager automatically coordinate two independent clusters?
24. What does an outbox record alongside a source mutation?
25. Does a committed outbox entry prove the target already updated?
26. Why must consumers still deduplicate and revision-guard even when relays ACK?
27. If a consumer receives rev 20 before rev 19, how does handling differ for deltas vs. snapshots?
28. Why don't timestamps across multiple pods establish reliable global ordering?
29. Which late-event bug do tombstones prevent?
30. Does TTL expiration automatically emit an application delete command?
31. How can read fallbacks resurrect deleted data?
32. Does `REQUEST_PLUS` synchronize data between two collections?
33. Why can target indexes be missing even when source indexes work fine?
34. Which test catches `_class`/type-alias bugs after copying?
35. How must CAS mismatches be retried to avoid lost updates?
36. Why don't timeouts or cancellations prove a Couchbase mutation aborted?
37. What is the difference among `commandId`, `eventId`, and `attemptId`?
38. Which in-flight requests must a write barrier drain?
39. Why can relying solely on wall-clock time for cutover lose writes?
40. What role does `routeEpoch` play when app pods hold different flags?
41. Should canary cohorts be sticky or randomized per request?
42. Which metrics distinguish expected lag from unexplained drift?
43. Why can rolling reads back to source after target-exclusive writes lose data?
44. Which deltas beyond updates must reverse synchronization handle?
45. When is a forward fix safer than a rollback?
46. Why aren't full backups a lossless undo button?
47. What does a forced-abort test prove that a happy-path test misses?
48. Why are equal source/target counts insufficient to certify cutover?
49. When can legacy fields and the source collection be safely removed?
50. What evidence is required before declaring concurrent read/write transition safely finished?

## 52. Takeaways

**Concurrent reads and writes during transitions are a consistency problem, not merely a routing problem.** To avoid downtime, applications must understand v1/v2 data, stop legacy writers from stripping new fields, and know the exact **source of truth for every field and aggregate**. CAS/`@Version` stops stale writes on a single document, yet neither syncs two copies nor stops an old serializer from wiping new fields using a fresh CAS.

**A single write owner with delta orchestration is far easier to prove correct than blind dual-writes.** Outboxes/CDC, `commandId`/`eventId`, `aggregateRevision`, tombstones, and consumer idempotency let the target catch up on creates, updates, and deletes—while still requiring checkpoints, retries, and reconciliation. `@Transactional`, SDK `ctx`, `Mono.zip`, `Mono.when`, and `CouchbaseTransactionalOperator` hold guarantees only within their **supported operations, managers, and cluster boundaries**.

**Read paths need contracts too.** Fallbacks, shadow reads, read-repair, and canaries are safe only when honoring ownership, revisions, delete state, TTL, and read-your-writes. During write-owner handoffs, drain in-flight requests and close a delta watermark; flipping a flag while requests remain mid-flight is not a complete cutover.

Finally, **rolling back an application does not roll back data**. Once the target takes exclusive writes, the source turns stale, requiring rehearsed reverse-sync or forward fixes. Contract or delete legacy data only after **real integration tests, parity metrics, recovery plans, and an elapsed rollback window**. A safe transition system **never drops valid updates, never resurrects deleted data, and never serves stale data violating contracts—even while multiple versions operate concurrently**.
