# Deleting by Key, Deleting by Condition, and Affected Data Scope

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, deletion can be straightforward when the application already knows the exact **document key**, such as `customer::tenant-a::C102`. However, when the requirement is "delete all INACTIVE customers of tenant A", the application needs to **filter by data** and must clearly define which documents actually fall inside the deletion scope.

Spring Data Couchbase provides repository operations such as `deleteById`, `delete(entity)`, `deleteAllById`, and `deleteAll`. For conditional deletion on JSON fields, the application can choose a **SQL++ DELETE** query, or query to collect keys and then delete those keys. These options differ in execution path, index requirements, concurrency characteristics, cost, and error handling. **A delete command affecting multiple documents is not implicitly an atomic transaction.**

This lesson connects document mapping, bucket/scope/collection, repositories, `CouchbaseTemplate`, and SQL++, while explaining the impact of TTL, CAS, transactions, and reactive APIs on consistency and operations.

## 1. Objectives

After this lesson, you can:

- Distinguish deleting **a single document by key** from deleting **multiple documents selected by SQL++ predicates**.
- Know the impact scope of `deleteById`, `deleteAllById`, `delete(entity)`, and `deleteAll()`.
- Design controlled deletion criteria: right bucket/scope/collection, right tenant, right entity type, and right status.
- Write parameterized SQL++ `DELETE ... WHERE ... RETURNING`, while checking predicates with `SELECT`/`EXPLAIN` before running operationally.
- Explain limits of the "select keys then delete" workflow, including **TOCTOU**, stale indexes, and partial deletion success.
- Distinguish hard delete, soft delete, and TTL expiration; understand when audit trails must be kept.
- Use CAS/optimistic locking or appropriate transactions when business conditions require them.
- Design error handling, retries, and post-delete verification, including with reactive APIs.

## 2. The Document Key Determines the KV Delete Target

Suppose the data resides in:

```text
Bucket:      appdata
Scope:       sales
Collection:  customers

Document key: customer::tenant-a::C102
```

JSON content:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "INACTIVE"
}
```

Couchbase manages the **document key** separately from the JSON value. In Spring Data Couchbase, the `@Id` property maps to the key; the `customerCode` field is merely business data unless the application enforces a fixed mapping rule from that code to the key.

For `deleteById("customer::tenant-a::C102")`, the delete target is **one exact key** in the collection mapped by the repository. There is no "delete all documents starting with a prefix" operation merely because the key contains `tenant-a`.

Two collections can hold the same key string:

```text
appdata.sales.customers:
    customer::tenant-a::C102

appdata.sales.archived:
    customer::tenant-a::C102
```

These are **two independent documents**. Deleting in `customers` does not automatically delete the copy in `archived`.

## 3. Deletion Mechanisms: Quick Comparison

| Deletion approach | Input | Expected scope | Execution path / requirements |
| --- | --- | --- | --- |
| `repository.deleteById(id)` | One document key | One document by key | KV; no SQL++ index needed to locate key |
| `repository.delete(entity)` | Entity, usually with ID | Document identified by the entity | Mapping-based delete; version-check behavior depends on write path |
| `repository.deleteAllById(ids)` | Multiple exact keys | Documents whose keys are in the list | Multiple delete operations; **not implicitly all-or-nothing** |
| `repository.deleteAll(entities)` | Multiple entities | Documents identified by those entities | Not implicitly all-or-nothing |
| `repository.deleteAll()` | No predicate passed | Data scope managed by the repository per implementation | Very broad; inspect implementation and real scope |
| SQL++ `DELETE ... WHERE` | JSON or metadata predicates | Documents matching predicates in the keyspace | Query Service, indexes, and scan consistency |
| `SELECT` keys then `deleteAllById` | Predicates to find keys, then key list | Selected keys, even if data changes after SELECT | Two-phase, has a concurrency window |
| Soft delete via `status = "DELETED"` | Key or condition | Document still exists, business status updated | Write/update, not physical removal |

Repository delete methods are invoked via Java APIs, yet method names **do not automatically guarantee** "unchanged since read", "belongs to authenticated tenant", or "roll back together on failure". Those conditions must be enforced at the application layer and/or storage operation.

## 4. Illustrative Entity and Repository Declaration

Assume the application has configured a connection to bucket `appdata`, and scope `sales` and collection `customers` exist.

### 4.1. Entity

```java
package com.example.customer;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("customers")
public class Customer {

    @Id
    private String id;

    @Field
    private String tenantId;

    @Field
    private String customerCode;

    @Field
    private String displayName;

    @Field
    private String status;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(
            String id, String tenantId, String customerCode,
            String displayName, String status) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) {
        this.tenantId = tenantId;
    }

    public String getCustomerCode() { return customerCode; }
    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

`@Id` marks the document key. `@Version` supports CAS-based optimistic locking for applicable write operations; it **does not make every delete style check CAS automatically**, especially when an API accepts only a key. When version-conditioned deletion is needed, pick a path with explicit CAS support.

### 4.2. Repository

```java
package com.example.customer;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    List<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

The repository's `String` type must match `@Id String id`. `findByTenantIdAndStatus` is a derived query on JSON fields, normally executed via SQL++. Key-based deletion comes from the inherited CRUD methods.

## 5. Deleting a Single Document by Key

### 5.1. `deleteById`

```java
String id = "customer::tenant-a::C102";
repository.deleteById(id);
```

This is the natural choice when:

- The application already knows the complete key.
- You want to delete **exactly one document** in the entity's collection.
- No additional check on status or JSON fields is needed at delete time.
- Caller authorization has already been verified at the service layer.

`deleteById("C102")` is not equivalent to `deleteById("customer::tenant-a::C102")`. If the key rule includes tenant and entity type, all CRUD paths must use the same key-builder function.

### 5.2. Service Constraining Keys to the Authenticated Tenant

```java
package com.example.customer;

import org.springframework.stereotype.Service;

@Service
public class CustomerDeletionService {

    private final CustomerRepository repository;

    public CustomerDeletionService(CustomerRepository repository) {
        this.repository = repository;
    }

    public void deleteCustomer(
            String authorizedTenantId,
            String customerCode) {

        // authorizedTenantId must come from a verified authentication/
        // authorization context, never trust a query param directly.
        String id = keyOf(authorizedTenantId, customerCode);
        repository.deleteById(id);
    }

    private static String keyOf(
            String tenantId, String customerCode) {
        if (tenantId == null || tenantId.isBlank()
                || customerCode == null || customerCode.isBlank()) {
            throw new IllegalArgumentException(
                    "Tenant and customer code must have a value");
        }
        if (tenantId.contains("::") || customerCode.contains("::")) {
            throw new IllegalArgumentException(
                    "Key component contains invalid delimiter");
        }
        return "customer::" + tenantId + "::" + customerCode;
    }
}
```

Using a tenant prefix in keys separates identifiers, yet **does not enforce authorization on its own**. For admin APIs, still verify that the caller is permitted to act on that tenant. If customers can change tenants or keys do not reflect the current tenant, checking only the prefix is insufficient; apply corresponding data verification and access policies.

### 5.3. Missing Documents and Repeated Deletes

A delete operation may encounter:

- The key exists and deletion succeeds.
- The key was already deleted by another request or expired via TTL prior to deletion.
- A timeout or connection failure leaves the application **uncertain** whether the operation completed.
- Permission, mapping, or write-condition errors.

Do not rely on a fixed assumption that every Spring Data Couchbase version of `deleteById` throws the same exception or ignores missing keys identically. Check the actual behavior of the version in use, then define your API policy: return `204 No Content` for repeated deletes, or return `404 Not Found` if business rules require distinguishing them.

HTTP DELETE is designed around idempotent semantics at the resource-state level; that does not mean every call must return the exact same HTTP status code. Likewise, emitting events or external side effects must prevent duplicate emission on retries.

## 6. Deleting by Entity and Version Field

```java
Customer current = repository.findById(
        "customer::tenant-a::C102").orElseThrow();

repository.delete(current);
```

Reading then deleting by entity allows the service to **inspect business fields before requesting deletion**, such as status, ownership, or related references. However, there is a time window between read and delete:

```text
T1: read customer with status = INACTIVE
T2: another request transitions status = ACTIVE
T3: service calls delete(current)
```

If business logic requires "delete only if the document is still the INACTIVE version just inspected", the delete operation must **enforce the condition at mutation time**. Do not assume every delete method checks `@Version` identically just because the entity declares it. Depending on API and Spring Data version, verify CAS support or use conditional KV remove.

### 6.1. CAS-Conditioned Deletion with the Couchbase Java SDK

Example of the principle "read a version, delete only if that version has not changed":

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public void deleteIfUnchanged(Collection collection, String key) {
    GetResult current = collection.get(key);

    // You can inspect JSON/business conditions from current.contentAsObject().
    // Must perform checks before calling remove.

    collection.remove(
            key,
            removeOptions().cas(current.cas()));
}
```

If the document changed after `get`, the old CAS no longer matches and `remove` is rejected. If the document was already deleted, the operation also cannot delete the version the client read. Catch and classify CAS mismatch / not-found exceptions per the SDK in use.

**CAS protects one document.** It does not automatically turn deleting document A and updating document B into a single atomic action; that requirement needs a transaction or an appropriate consistency workflow.

## 7. Deleting Multiple Keys: `deleteAllById` and `deleteAll(entities)`

### 7.1. Deleting a Known List of Keys

```java
List<String> ids = List.of(
        "customer::tenant-a::C201",
        "customer::tenant-a::C202",
        "customer::tenant-a::C203");

repository.deleteAllById(ids);
```

This fits when the system already has the full list of keys and each document can be deleted independently. Important notes:

1. **Do not assume all-or-nothing:** some documents may already be deleted when an error hits the remaining ones.
2. **Do not assume order:** implementations may optimize, parallelize, or run sequentially depending on version.
3. **Do not infer detailed outcomes from `void`:** if the API returns `void`, knowing which keys remain requires reconciling according to an appropriate policy.
4. **Non-existent keys:** check the error rules of your repository version.
5. **Avoid oversized lists:** bound batch sizes and concurrency for easier monitoring and recovery.
6. **Does not auto-delete references:** references to keys in other documents remain the application's responsibility.

`deleteAll(entities)` takes entities instead of a key list. For tasks requiring version protection or entity inspection, verify whether the delete path enforces the intended conditions; do not guess from method names.

### 7.2. Batch Deletion Does Not Mean Transaction

```mermaid
flowchart TD
    A["deleteAllById: C201, C202, C203"] --> B["Request deletion of keys"]
    B --> C{"Did every mutation succeed?"}
    C -->|"All"| D["Keys are deleted"]
    C -->|"Error partway through"| E["Partial deletion success may occur"]
    E --> F["Reconcile each key and reprocess cleanly"]
```

The diagram only illustrates **the possibility of partial success**. It does not assert a fixed execution order or when each mutation finishes.

If deleting a group of documents is an "either delete all or keep all" business rule, a standard repository batch is **not enough** to enforce that invariant. You need a transaction in the proper context and supported API.

## 8. `deleteAll()`: Broad Scope, Use Extreme Caution

`repository.deleteAll()` accepts no caller-supplied condition. It is a very broad method, especially if the collection stores multi-tenant data.

```java
// Do not run in production without controlling scope:
repository.deleteAll();
```

Never assume it automatically equals "delete only customers of the current tenant". With Spring Data repositories, the affected document set can depend on entity mapping, type discriminators, and how the implementation iterates data. Therefore, before choosing this API in operational tasks, understand fully:

- Which bucket, scope, and collection the repository targets.
- Whether the collection holds one entity type or multiple types.
- How many tenants or data groups share the collection.
- Whether the method translates into a broad SQL++ command or scans/deletes document by document.
- How to measure actual scope and handle rollback/recovery if the wrong data is deleted.

For normal business operations, prefer **specific keys** or **conditions with a verified tenant** and use APIs that express scope explicitly.

## 9. Conditional Deletion with SQL++

Problem: "Delete customers with `tenantId = "tenant-a"` and `status = "INACTIVE"` in collection `sales.customers`."

This cannot be done with `deleteById("tenant-a")` or `deleteById("customer::tenant-a::")`, because `deleteById` requires **one complete key**, not a prefix or SQL++ predicate.

### 9.1. First Preview the Affected Dataset

```sql
SELECT
    META(c).id AS documentKey,
    c.tenantId,
    c.customerCode,
    c.status
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status
ORDER BY META(c).id
LIMIT 100;
```

`SELECT` with `LIMIT 100` only shows **a sample of the first 100 records**; it does not prove the total count is only 100. If you need a scope estimate, also run `COUNT(*)` with the matching condition, noting that count results can be affected by scan consistency and concurrent writes.

### 9.2. Conditional SQL++ `DELETE`

```sql
DELETE FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status
RETURNING META(c).id AS documentKey;
```

The statement acts on **documents matching WHERE in the specified collection**. `RETURNING` returns metadata of documents processed by the mutation, letting you observe deleted keys under your version's SQL++ semantics.

Both `tenantId` and `status` predicates are **mandatory constraints**. Omitting WHERE or keeping only `status = "INACTIVE"` can impact other tenants. Thus, the predicate and keyspace matter more than merely seeing the DELETE keyword.

A single SQL++ DELETE can affect **multiple documents**; by itself that does not implicitly provide cross-set atomicity, nor does it turn other operations in the service into a transaction.

### 9.3. Executing with Parameterized Couchbase Java SDK

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// cluster is configured and lifecycle-managed by the application.
QueryResult result = cluster.query(
        "DELETE FROM `appdata`.`sales`.`customers` AS c " +
        "WHERE c.tenantId = $tenantId " +
        "AND c.status = $status " +
        "RETURNING META(c).id AS documentKey",
        queryOptions().parameters(
                JsonObject.create()
                        .put("tenantId", "tenant-a")
                        .put("status", "INACTIVE")));

result.rowsAsObject().forEach(row ->
        System.out.println(row.getString("documentKey")));
```

This is a **SQL++ SDK query** example inside an application that also uses Spring Data Couchbase. The DELETE goes through the Query Service, not `repository.deleteById`. Encapsulate it inside a custom service/repository with controlled permissions and parameters rather than building SQL++ directly from HTTP requests.

- **Bind values** like `tenantId` and `status` as parameters; never concatenate user input into WHERE.
- **Keep keyspace fixed or allowlisted**; bucket/scope/collection names generally cannot be bound as data values.
- **Avoid printing sensitive IDs in unguarded logs**; log operation ID, authorized tenant, counts, and processing status.
- **Watch load and `RETURNING` result size**; for very large sets, returning every key to the client also consumes resources.

The SDK's query API can configure scan consistency, timeouts, and other options. Test behavior on your deployed Couchbase/SDK version, especially if the delete query relies on recently updated secondary indexes.

### 9.4. Indexes for the WHERE Condition

Conditional deletes on JSON fields typically need an access path accepted by the optimizer. Example:

```sql
CREATE INDEX ix_customers_tenant_status
ON `appdata`.`sales`.`customers` (
    tenantId,
    status
);
```

Before running large deletes, inspect the plan:

```sql
EXPLAIN
DELETE FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a"
  AND c.status = "INACTIVE";
```

Check which index is chosen, how many entries are scanned, whether fetch is required, and Query Service load. Do not treat an illustrative `CREATE INDEX` as optimal for every workload; verify against real data, type discriminators, and predicates.

### 9.5. Conditional Delete Does Not Automatically Check All Business Rules

SQL++ DELETE WHERE enforces only the predicates written in the statement. If business rules also require "customer has no open orders", "not locked by another transaction", or "caller is authorized", express and enforce those rules appropriately.

If the same collection stores multiple entity types, restrict document types with the exact mapping discriminator predicate. Hand-written SQL++ may **not automatically inherit** the type filter Spring Data adds to entity queries; limiting by tenant/status alone may not be enough.

## 10. Selecting Keys via SQL++ Then Deleting via Repository

Another option is using SQL++ to find **candidate keys**, then deleting via KV. This is useful when batch control or per-item checks are needed.

### 10.1. Querying Candidate Keys

```sql
SELECT RAW META(c).id
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status
ORDER BY META(c).id
LIMIT 100;
```

The result is key strings. The application can pass them to `repository.deleteAllById(ids)`.

Java-level example once a verified key list is received:

```java
List<String> candidateKeys = List.of(
        "customer::tenant-a::C301",
        "customer::tenant-a::C302");

repository.deleteAllById(candidateKeys);
```

### 10.2. The TOCTOU Gap

The two-step workflow can experience races:

```text
T1: SELECT observes C301 with status = INACTIVE
T2: another request changes C301 to ACTIVE
T3: deleteAllById deletes C301 by key
```

At T3, key-based deletion **does not automatically re-check** the status predicate from T1. If deletion must proceed only when the previously observed status still holds, enforce the condition at **mutation time**: e.g., remove with CAS after reading and verifying the current state, or a transaction containing the required steps.

Additionally, SQL++ indexes can lag behind new mutations; the initial candidate set is not implicitly a complete snapshot of every qualifying document by the end of the batch.

### 10.3. Do Not Delete by Offset While the Result Set Is Shrinking

Suppose you loop:

```text
Page 1: OFFSET 0 LIMIT 100   → deletes 100 rows
Page 2: OFFSET 100 LIMIT 100 → deletes next
```

After deleting the first page, remaining rows shift toward the front of the result set. Increasing OFFSET over a shrinking set risks **skipping** documents. When processing large volumes:

- Use a keyset/cursor strategy with stable ordering and checkpoints.
- Or repeatedly fetch a leading batch with suitable consistency, delete, and reconcile, with loop limits and handling for changing documents.
- Record operation IDs and processed keys for safe retries.
- Throttle speed and batch size according to cluster load.

No single pagination technique guarantees a snapshot across ongoing mutations. If the affected set must be **fixed at a point in time**, establish clear business boundaries and consistency strategies.

## 11. Physical Delete, Soft Delete, and TTL

These three approaches all make data "disappear from user views" yet differ in storage behavior:

| Approach | Does the document still exist by key? | Recoverability and risks |
| --- | --- | --- |
| **Hard delete** via KV/SQL++ DELETE | Once effective: no | Requires separate backup/audit/recovery source to restore |
| **Soft delete** updating `status = "DELETED"` | Yes | Status can be restored, but must be filtered on all business read paths |
| **TTL/expiration** | May vanish upon expiration | Timing depends on expiration; never use TTL as an audit log |

### 11.1. Soft Delete Is a Write Operation

```java
Customer customer = repository.findById(id)
        .orElseThrow();

customer.setStatus("DELETED");
repository.save(customer);
```

The entity retains its document key; hence `repository.existsById(id)` can still return `true` after a soft delete. Business queries must exclude `DELETED` if those documents should not appear.

With `@Version`, updating soft-delete status can use optimistic locking to catch stale reads, yet it does not automatically resolve references or summary counters depending on the customer.

### 11.2. TTL Is Expiration, Not an Audit Policy

TTL can make a document inaccessible after expiration without calling `deleteById`. However, if you need to explain **who deleted it, why, and when**, relying solely on the document's disappearance is insufficient. Maintain events/audit records or retention workflows per business requirements.

When updating soft deletes or moving to an archive, check the expiration policy of the write API. Never assume every `save` call preserves the previous TTL.

### 11.3. Archiving Before Deletion

The workflow:

```text
1. Write archive document to another collection
2. Delete original document from customers
```

consists of at least **two mutations** and can complete partially. If business rules forbid losing or duplicating data in committed state, use an appropriate transaction or an idempotent, reconciled, compensating design.

## 12. Atomicity, CAS, and Transactions in Deletion

### 12.1. One Document Differs from a Group of Documents

KV `remove(key)` mutates a single document. CAS can guard that document's version condition. However:

```java
repository.deleteById(keyA);
repository.deleteById(keyB);
```

does not carry the contract "both A and B are deleted, or both remain". If deleting A succeeds and deleting B fails, A does not automatically come back.

SQL++ `DELETE WHERE` is also not implicitly a multi-document transaction merely because it is sent as **one statement**. When affecting multiple documents, understand the guarantees and limits of your SQL++/server version, and consider transactions when an all-or-nothing invariant exists.

### 12.2. When Are Couchbase Transactions Needed?

Examples:

- Deleting an order and updating reserved stock in an inventory document as one atomic unit.
- Deleting a customer together with a self-managed business lookup index document when divergence is unacceptable.
- Moving a document between `customers` and `archived` when neither loss nor duplication is allowed in committed state.
- Deleting multiple items where the business contract requires **all succeed or all fail**.

Couchbase provides a transaction API for supported operations inside the proper transaction context. With Spring, verify the transaction manager, API scope, and version. **Adding `@Transactional` on a service alone is not enough** if the Couchbase calls do not execute via the configured transaction mechanism.

Never place external side effects (sending emails, charging cards, emitting non-idempotent events) directly inside a callback that transactions may retry. Across multiple systems, consider outbox/saga or compensating workflows.

### 12.3. CAS Guards Change Conditions; Transactions Guard Group Invariants

| Need | Mechanism |
| --- | --- |
| Delete C102 only if unmodified since read | Remove with matching CAS |
| Delete C101 and C102 as one atomic unit | Supported multi-document transaction |
| Delete all customers with `status = "INACTIVE"` | SQL++ DELETE with explicit filters; add design if cross-document atomicity is needed |
| Archive a customer then delete original without loss | Transaction or idempotent/recovery workflow |
| Delete millions of independent documents, partial success acceptable | Batch with checkpoints, throttling, reconciliation, and safe retries |

## 13. Impact Checks Before and After Deletion

For conditional deletions, follow a clear operational verification procedure.

### 13.1. Before Deleting

1. **Lock scope:** confirm bucket, scope, collection, verified tenant, entity type, status, and time criteria.
2. **Run a sample SELECT:** inspect keys and attributes of candidate documents using the exact planned WHERE clause.
3. **Count candidates:** run `COUNT(*)` with the same WHERE to estimate volume, recording timestamp and scan consistency. This is a **point-in-time estimate**, not a promise of exact deletes.
4. **Check plan:** run `EXPLAIN` to confirm the DELETE does not trigger an unexpectedly broad scan.
5. **Plan recovery:** backup/archival/audit, acceptable risk, transaction vs. independent batches.
6. **Guard scope:** ensure mandatory tenant/filter constraints cannot be bypassed in automation or jobs.

### 13.2. During Deletion

- Use parameter binding; never concatenate user input into SQL++.
- Log operation ID, scope, and confirmed counts.
- Throttle large deletions to avoid saturating Query Service or KV.
- Classify errors: missing permissions, CAS conflicts, timeouts, missing keys, and index errors.
- Do not assume unconfirmed documents were definitely not deleted.

### 13.3. After Deleting

You can read known keys via KV to reconcile, or run a verification query with an appropriate scan consistency. However:

- `COUNT before − COUNT after` does not always equal the exact number of deleted documents if **concurrent writes, deletes, updates, or TTL expirations** occur.
- Verification SQL++ queries may lag behind mutations depending on index progress and scan consistency.
- `RETURNING` and query metadata help observability, yet if responses are lost on timeout, the application must **reconcile state** instead of assuming nothing succeeded.
- If data has references, verify related business invariants: remaining orders, updated lookup indexes, and recalculated reports.

For critical operational jobs, save a report with operation ID, scope, start/end timestamps, confirmed outcomes, and keys needing reconciliation. Never dump sensitive JSON payloads into unrestricted logs.

## 14. Error Handling and Safe Retries

| Status | What is known | Handling |
| --- | --- | --- |
| KV delete confirmed successful | Key was removed by that call | Record outcome |
| Key absent or expired before deletion | Document no longer present at check/write time | Apply idempotent policy or report `404` |
| CAS mismatch | Document changed since observed version | Do not force delete; re-read and re-evaluate conditions |
| SQL++ reports missing index | Query lacks a runnable index plan | Design index on the right collection |
| Missing permissions | Identity lacks access/delete permission | Report authorization error; do not turn into `0 deleted` |
| Timeout / lost response | Outcome uncertain | Reconcile by key; record `UNKNOWN` state |
| Batch fails mid-way | Partial deletion may have succeeded | Inspect per key and continue per policy |

### 14.1. Bounded Idempotent Retries

Re-running a delete on the same exact key still aims toward the final state "key does not exist". Still, HTTP statuses, exceptions, and **side effects** can differ. Above all, never retry a **dynamic conditional** delete without re-checking scope: between runs, new documents may begin matching the condition and also get deleted.

For jobs required to delete only the **approved candidate set at approval time**, capture an approved key list/snapshot per policy and apply CAS or transactions where needed. Retrying a broad WHERE clause can shift which documents are removed.

### 14.2. Never Catch All Errors as "Not Found"

Pattern to avoid:

```java
try {
    repository.deleteById(key);
} catch (RuntimeException exception) {
    // Wrong: timeout/CAS/permission errors are hidden.
    return;
}
```

A failure because Couchbase is unavailable is different from an already-deleted key. The service must classify errors so clients know how to respond and monitoring detects real failures.

## 15. Reactive: Multiple Deletes Do Not Automatically Form a Transaction

With `ReactiveCouchbaseRepository`, key-based deletion can participate in a reactive pipeline:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {
}
```

```java
import reactor.core.publisher.Mono;

// reactiveRepository is injected from Spring configuration.
Mono<Void> deletion = reactiveRepository.deleteById(
        "customer::tenant-a::C102");
```

A completing `Mono<Void>` emits no entity; errors from deletion propagate through the `onError` signal. Multi-item delete APIs and their signatures depend on the interfaces and library version in use.

Reactive only changes asynchronous coordination; it does **not**:

- Automatically verify tenant or status before deleting.
- Automatically create SQL++ indexes.
- Turn a sequence of mutations into a transaction.
- Guarantee retries cause no duplicate side effects.
- Replace CAS when version protection is required.

Never call `block()` arbitrarily inside a WebFlux flow; if transactions are needed, pick a version-supported reactive transaction API and ensure all operations run inside that context.

## 16. Practice Exercise

In a test Couchbase instance, prepare collection `appdata.sales.customers` with this data:

| Document key | tenantId | customerCode | status |
| --- | --- | --- | --- |
| `customer::tenant-a::C101` | tenant-a | C101 | ACTIVE |
| `customer::tenant-a::C102` | tenant-a | C102 | INACTIVE |
| `customer::tenant-a::C103` | tenant-a | C103 | INACTIVE |
| `customer::tenant-b::C102` | tenant-b | C102 | INACTIVE |
| `customer::tenant-a::C104` | tenant-a | C104 | DELETED |

Execute in order:

1. **Delete by key:** call `deleteById("customer::tenant-a::C101")`, then verify with `findById`. Observe behavior when calling again with the same key in your repository version.
2. **Tenant boundary:** write a service taking the tenant from an authorized context; verify operations on tenant A cannot delete tenant B's key just for sharing `customerCode`.
3. **Preview scope:** `SELECT` `tenant-a` customers with `status = "INACTIVE"`; confirm expected keys are C102 and C103.
4. **Verify index:** create an appropriate index on `tenantId`/`status` in the test environment and inspect the plan with `EXPLAIN DELETE`.
5. **SQL++ DELETE:** run `DELETE ... WHERE tenantId = "tenant-a" AND status = "INACTIVE" RETURNING META(c).id`; verify C102/C103 are deleted while `tenant-b::C102` is untouched.
6. **Test TOCTOU:** select C102's key while INACTIVE, then change its status to ACTIVE before the key deletion step; explain why `deleteById` can delete contrary to the original condition.
7. **Test CAS:** read C102 to capture its CAS, modify the document via another request, then attempt remove with the stale CAS; observe the conflict error.
8. **Test soft delete:** update `status = "DELETED"` and verify `existsById` can still return true.
9. **Delete multiple keys:** call `deleteAllById` on a test key group, and check per-key outcomes when one operation fails in a controlled way.
10. **Archive/transaction:** design a workflow moving a document between two collections while preserving invariants. Use the appropriate SDK/Spring Data transaction if supported; test an error before commit.
11. **Reactive:** call `deleteById` via reactive repository, observe `onComplete` and `onError`; do not treat Mono completion as proof that related documents were also deleted.

Operate only on reproducible test data. Never run illustrative DELETE statements against live operational collections without full scope control and recovery plans.

## 17. Self-Check Questions

1. Why does `deleteById("customer::tenant-a::")` not delete all customers of tenant A?
2. How can the impact scope of `deleteAll()` differ from `deleteAllById(ids)`?
3. What extra predicate must SQL++ `DELETE WHERE tenantId = ...` guard against if a collection contains multiple entity types?
4. Why can `SELECT` keys followed by `deleteAllById` delete a document that no longer matches the original condition?
5. Why should `deleteAllById` or a multi-document SQL++ DELETE statement not be assumed all-or-nothing?
6. When is CAS sufficient to guard deletion, and when is a multi-document transaction needed?
7. If you counted 100 documents before deletion and see the count drop by 95 afterward, can you conclude exactly 95 keys were deleted?
8. How do soft delete, hard delete, and TTL differ when calling `existsById`?
9. Why can retrying a status-based delete after a timeout affect additional new documents?
10. When deleting by tenant, why can a key prefix never replace authorization checks?

## 18. Key Takeaways

**Deleting by key** locates an exact document in a collection; **conditional deletion** identifies qualifying documents via SQL++, indexes, and business predicates. `deleteById`, `deleteAllById`, `delete(entity)`, and `deleteAll()` have different scopes. Never use them interchangeably without knowing which documents can be affected.

When deleting data in Spring Data Couchbase, always verify **bucket/scope/collection, tenant, entity type, conditions, and recoverability**. Use CAS when verifying a document has not changed; use transactions when preserving cross-document invariants. Checking errors, scan consistency, TTL, and partial outcomes keeps deletions explicit, consistent, and safe to operate across repositories, `CouchbaseTemplate`, SQL++, and reactive APIs.
