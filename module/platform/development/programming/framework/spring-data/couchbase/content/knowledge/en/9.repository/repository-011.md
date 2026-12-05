# Limitations of Repository and When to Move to Template

In the **Repository** chapter of **SPRING_DATA_COUCHBASE**, `CouchbaseRepository` is a convenient choice for building a domain-oriented data access layer: declare an interface, inherit CRUD, add query methods by name, and let Spring Data handle most boilerplate. However, when business rules require fine-grained control over **insert-only, CAS, TTL, dynamic SQL++, keyspaces, or how an operation executes**, simply declaring repository methods may no longer be the clearest expression.

Spring Data Couchbase also provides **`CouchbaseTemplate`** and **`ReactiveCouchbaseTemplate`**. Template is a lower-level data access API than Repository, while **retaining Spring Data's entity mapping capabilities**. When specialized KV or SQL++ features outside the Template abstraction in use are needed, the application can consider the **Couchbase Java SDK**.

The core point of this lesson is not "Repository is weak, Template is strong", but rather **choosing the right level of abstraction for a specific requirement**, keeping business logic testable, and avoiding misunderstandings about atomicity, indexes, consistency, or document storage.

## 1. Learning Objectives

After this lesson, you can:

- Identify **which requirements Repository already solves well**, including derived queries, `@Query`, pagination, and repository fragments.
- Recognize scenarios calling for a more explicit API such as **insert-only, upsert, CAS-guarded replace, TTL, dynamic SQL++ queries, or flexible scope/collection routing**.
- Understand where `CouchbaseTemplate` sits between **Repository** and the **Couchbase Java SDK** in terms of abstraction.
- Use Template to perform a non-overwriting create operation and fetch documents via entity mapping.
- Structure a **custom repository fragment** to combine Repository convenience with Template-based access logic.
- Distinguish switching APIs from other guarantees such as **transactions**, **optimistic locking**, **scan consistency**, and **idempotency**.
- Evaluate operational costs: key access, SQL++ indexes, query plans, batching, timeouts, and reactive execution.

## 2. Three Common Levels of Abstraction

```mermaid
flowchart TB
    A["Service / business logic"] --> B["CouchbaseRepository"]
    A --> C["CouchbaseTemplate"]
    A --> D["Couchbase Java SDK"]
    B --> E["Spring Data entity mapping"]
    C --> E
    E --> F["Couchbase KV / Query Service"]
    D --> F
    B -. "Custom fragment" .-> C
```

| Criterion | Repository | CouchbaseTemplate | Couchbase Java SDK |
| --- | --- | --- | --- |
| Programming model | Declarative interface and methods | Operations / fluent API calls | Direct SDK calls |
| Spring entity mapping | Built in by default | Integrated | Does not automatically use Spring mapping |
| CRUD by ID | Very well suited | Yes | Yes |
| Derived queries | Yes | Not a derived interface model | No |
| `@Query` | Yes | Uses dedicated query API | `cluster.query`/`scope.query` |
| Write-mode control | May need another API to express explicitly | Operations such as insert/upsert/replace | `insert`, `upsert`, `replace`, and SDK options |
| TTL/CAS control | Possible via mapping and suitable APIs, though not always convenient | More flexible in supported operations | Granular KV options |
| Dynamic conditional queries | Custom fragment, custom query | Entity-mapped query API | Manually build SQL++/parameters |
| Sub-document/lookup-in/mutate-in | Not a primary goal of repositories | Varies by API/version | SDK is usually the direct choice |
| Multi-document transactions | Only when operations participate in transaction properly | Only when operations participate in transaction properly | Context-explicit transaction API |
| Reactive | Reactive repository | Reactive template | Reactive SDK |

**There is no rule that "Template is always faster than Repository".** Both APIs may execute the same underlying Couchbase operation. The difference lies primarily in **control and clarity of intent**; real performance depends on KV vs. SQL++, indexes, network round trips, payloads, consistency, and system load.

## 3. An End-to-End Scenario

Suppose the application has bucket `appdata`, scope `sales`, and collection `customers`. Each customer is assigned a document key:

```text
customer::<tenantId>::<customerCode>

Example:
customer::tenant-a::C102
```

Document content:

```json
{
  "tenantId": "tenant-a",
  "customerCode": "C102",
  "displayName": "Lan Anh",
  "status": "ACTIVE",
  "rewardPoints": 120
}
```

Use cases:

1. Fetch a customer by key, rename, and save.
2. List ACTIVE customers by tenant.
3. Create a new customer while **strictly forbidding overwriting** if the key collides.
4. Search across multiple optional filters or sorts dictated by business requirements.
5. Delete a document only if the version the user viewed is still valid.
6. Save documents with specific TTL durations or durations varying by document type.
7. Transfer points between two customers under an all-or-nothing invariant.

Use cases 1 and 2 are usually clear enough with Repository. The remaining cases may benefit from Template or SDK, while case 7 additionally requires a **transaction**, which cannot be solved merely by switching API names.

## 4. Baseline Entity and Repository

### 4.1. Document Mapping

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

    @Field
    private long rewardPoints;

    @Version
    private Long version;

    public Customer() {
    }

    public Customer(
            String id,
            String tenantId,
            String customerCode,
            String displayName,
            String status,
            long rewardPoints) {
        this.id = id;
        this.tenantId = tenantId;
        this.customerCode = customerCode;
        this.displayName = displayName;
        this.status = status;
        this.rewardPoints = rewardPoints;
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

    public long getRewardPoints() { return rewardPoints; }
    public void setRewardPoints(long rewardPoints) {
        this.rewardPoints = rewardPoints;
    }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }
}
```

- `@Id` is the **document key**, not the JSON `customerCode` field.
- `@Scope`/`@Collection` select the entity's keyspace; they do not create the scope and collection on the server automatically.
- `@Version Long` integrates CAS-based optimistic locking when Spring Data performs supported write operations. Do not treat version as a business sequence counter incrementing by 1 each time.
- Bucket `appdata` is configured in the application. The same key string can exist independently in two different collections.

### 4.2. Repository for Common Operations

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

Usage:

```java
Customer customer = repository.findById(
        "customer::tenant-a::C102").orElseThrow();

customer.setDisplayName("Lan Anh Nguyen");
Customer stored = repository.save(customer);

List<Customer> active =
        repository.findByTenantIdAndStatus(
                "tenant-a", "ACTIVE");
```

- `findById` by **complete key** normally goes through KV.
- `save` uses entity mapping and save rules, which can involve entity state/`@Version`.
- `findByTenantIdAndStatus` is a derived query over JSON fields, typically executed via **SQL++**, requiring a suitable index.

For these use cases, Repository provides a concise and expressive API. **There is no need to move to Template merely because there is more than one WHERE condition.**

## 5. Repository Is More Than Just CRUD

Many cases are mistakenly treated as "Repository limitations" when repository-layer options actually exist.

| Need | How can you keep Repository? |
| --- | --- |
| Search by two or three fixed JSON fields | Derived query such as `findByTenantIdAndStatus` |
| Search by a stable SQL++ expression | Parameterized `@Query` |
| Multi-document results | `List<T>`, `Iterable<T>`, or suitable supported type |
| Pagination and sorting | `Pageable`, `Sort`, and return types supported by the module/version |
| Existence check by key | `existsById` |
| Conditional count | `countBy...` if supported by the module |
| A specialized group of use cases | Custom repository fragment calling Template internally |
| Asynchronous API | `ReactiveCouchbaseRepository` |

Moving every query immediately to Template or SDK can forfeit repository interface benefits: minimal boilerplate, consistent mapping rules, easy service-level interface mocking, and readable method intent.

### 5.1. `@Query` for Stable SQL++ Queries

When derived method names grow long or predicates are awkward to express via method names, `@Query` can be used:

```java
import java.util.List;
import org.springframework.data.couchbase.repository.Query;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    @Query(
        "#{#n1ql.selectEntity} " +
        "WHERE #{#n1ql.filter} " +
        "AND tenantId = $1 " +
        "AND status = $2"
    )
    List<Customer> findByTenantAndStatusQuery(
            String tenantId, String status);
}
```

The example uses Spring Data Couchbase macros `#{#n1ql.selectEntity}` and `#{#n1ql.filter}` to retain entity mapping and type-filtering clauses in the syntax supported by your version. `$1` and `$2` are positionally bound parameters, avoiding string concatenation of user input into SQL++.

**You do not need Template just to run a fixed SQL++ statement.** If a query is complex yet stable, `@Query` is often clear enough. Still, verify macros, placeholders, and return-type mapping against your Spring Data Couchbase version.

### 5.2. When Repository Begins to Feel Unnatural

Signals to consider Template:

- Combinatorial explosion of filters: dozens of `findBy...` methods differing only in a few optional predicates.
- A workflow needing explicit choice among **insert-only, replace-only, upsert**.
- Per-operation options such as expiration/TTL or CAS conditions.
- Operations requiring entity mapping without wanting to bloat repository interfaces with variant methods.
- Queries with many dynamic branches, projections, limits, or system-controlled sorts.
- Need for a lower-level adapter beneath Repository to centralize specialized read–write logic and integration testing.

**Invalid reason to switch:** "Repository doesn't support any queries beyond keys" — that claim is false. Repository supports derived queries and `@Query`.

## 6. Decision Rules: Keep Repository, Use Template, or Use SDK?

| Question | Preferred choice | Reason |
| --- | --- | --- |
| Read an entity by ID | `repository.findById` | Expresses KV lookup clearly, returns `Optional` |
| Fetch a list by fixed filters | Derived query | Minimal code, easy to read |
| Complex but stable SQL++ query | `@Query` | Keeps repository interface, parameterized |
| Search with many optional filters | Template/query object or custom fragment | Builds dynamic predicates cleanly |
| Create new only, must reject duplicate keys | Template insert-only or SDK `insert` | Clear semantics at write time |
| Update a previously read entity with CAS | Repository `save` + `@Version` if suitable | Leverages optimistic locking and mapping |
| Key-based write with custom CAS/expiration | Template if API supports; SDK if deeper options needed | Controls preconditions and options |
| Sub-document mutations, binary documents, SDK-specific features | Couchbase Java SDK | Avoids forcing an ill-fitting abstraction |
| Process multiple documents as one transaction | Supported transaction API | Neither Template nor Repository alone creates all-or-nothing |
| Need the same repository contract with one special method | Repository fragment + Template/SDK inside | Keeps service boundaries stable |
| Reactive pipeline | Reactive repository or reactive template | Non-blocking threads, though indexes/CAS/transactions still apply |

This is an architectural decision guide, not an absolute performance guarantee matrix. Start from **the behavior you need** before picking the API.

## 7. Example Moving to Template: Non-Overwriting Create

### 7.1. Why Does `save` Not Express Enough Intent?

Example:

```java
Customer newCustomer = new Customer(
        "customer::tenant-a::C205",
        "tenant-a",
        "C205",
        "Hà",
        "ACTIVE",
        0
);

repository.save(newCustomer);
```

`save` is a general-purpose entity save method. Its exact write path can depend on new/existing state, `@Version`, and the Spring Data version; do not treat it as a business API meaning "insert exactly once and never overwrite".

When business rules demand **never overwriting an existing document key**, choose insert-only.

### 7.2. `CouchbaseTemplate.insertById`

```java
package com.example.customer;

import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerCreationService {

    private final CouchbaseTemplate template;

    public CustomerCreationService(CouchbaseTemplate template) {
        this.template = template;
    }

    public Customer createOnly(Customer customer) {
        return template.insertById(Customer.class)
                .one(customer);
    }
}
```

`insertById(Customer.class).one(customer)` expresses the intent **create only if the key does not exist** within `Customer`'s mapped collection. When two requests create the same key concurrently, Couchbase's insert-only operation checks the condition at write time rather than relying on a separate `existsById`.

This is valuable for customers, orders, or business documents with unique key identifiers. On duplicate-key failures, the service layer should map to a clear business error, such as HTTP `409 Conflict`, instead of silently calling upsert to "fix the error".

### 7.3. Why Does an Existence Pre-Check Not Replace Insert-Only?

```java
// Not sufficient to guarantee create-only under concurrent requests.
if (!repository.existsById(customer.getId())) {
    repository.save(customer);
}
```

Two requests can both observe the key does not exist and then both write. This bug is **TOCTOU (time-of-check to time-of-use)**. Using Template does not magically eliminate all race conditions, yet **choosing the right insert-only operation** enforces the existence check atomically inside the document mutation.

## 8. Template Still Uses Spring Data Mapping

`CouchbaseTemplate` is not a way to "bypass repositories and send raw JSON". It works with domain classes and Spring Data mapping.

Example loading one document by key:

```java
import org.springframework.data.couchbase.core.CouchbaseTemplate;

public Customer loadCustomer(
        CouchbaseTemplate template,
        String key) {
    return template.findById(Customer.class)
            .one(key);
}
```

The fluent API in Spring Data Couchbase versions supporting this syntax reads into `Customer` using mapping rules. **Verify the return contract when not found**: do not assume Template's method returns `Optional<Customer>` identically to `repository.findById`; the service layer should define how "not found" maps into `Optional` or a business exception.

Mapping benefits preserved:

- `@Id` still defines the document key.
- `@Scope`/`@Collection` still control the keyspace for entity-mapped access.
- Spring Data converters handle Java/JSON property mapping.
- Version/type-mapping annotations remain meaningful according to the operation used.

Do not mix an entity mapped to collection A with a direct SDK call on collection B and assume Spring Data fixes the namespace for you.

## 9. Dynamic Queries with Template and the Query API

### 9.1. Searching with Many Optional Filters

Suppose an API allows filtering customers by:

- `tenantId`: **mandatory** from the authorized context.
- `status`: optional.
- `displayName`: optional, possibly prefix-matched.
- `limit`: capped to avoid returning excessive data.

Writing separate derived queries for every combination can bloat the repository interface. Template lets you build predicates with the query/criteria API supported by your Spring Data version.

Illustrative query when tenant and status are supplied:

```java
import java.util.List;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Criteria;
import org.springframework.data.couchbase.core.query.Query;

public List<Customer> findActiveCustomers(
        CouchbaseTemplate template,
        String tenantId) {

    Criteria criteria = Criteria.where("tenantId")
            .is(tenantId)
            .and("status")
            .is("ACTIVE");

    Query query = Query.query(criteria);

    return template.findByQuery(Customer.class)
            .matching(query)
            .all();
}
```

This snippet illustrates the **fluent query API**; verify `Query`/`Criteria` signatures and overloads on your Spring Data Couchbase version. In real projects, add filters, sorting, and limits using the corresponding query APIs. Crucially, **the tenant filter must always be present**, even when all other filters are optional.

When only a simple, fixed query like the example is needed, derived method `findByTenantIdAndStatus` can remain clearer. The reason to move to Template emerges when **query dynamism** grows enough that declaring many methods/`@Query` annotations becomes hard to maintain.

### 9.2. Never Build SQL++ by Concatenating User Input

Avoid:

```java
// Wrong: risk of altering query syntax/semantics.
String sql = "SELECT c.* FROM customers c WHERE c.tenantId = '" +
        tenantFromRequest + "'";
```

When direct SQL++ is needed, bind **values** via parameters and keep **keyspaces** fixed via trusted configuration. Example using the Couchbase Java SDK for a query that does not need entity mapping:

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;

import static com.couchbase.client.java.query.QueryOptions.queryOptions;

// cluster is already configured and lifecycle-managed.
QueryResult result = cluster.query(
        "SELECT META(c).id AS documentKey, c.displayName " +
        "FROM `appdata`.`sales`.`customers` AS c " +
        "WHERE c.tenantId = $tenantId AND c.status = $status",
        queryOptions().parameters(
                JsonObject.create()
                        .put("tenantId", "tenant-a")
                        .put("status", "ACTIVE")));
```

This is how the SDK is used when controlling a direct SQL++ query; it **does not automatically map results to `Customer` via Spring Data**. When Spring-layer domain mapping is desired, prefer Template/query APIs or custom repository methods.

Bucket/scope/collection names generally cannot be bound as value parameters. If the application supports dynamic keyspace selection, enforce it via a trusted allowlist/configuration rather than interpolating raw input into SQL++.

## 10. Keeping the Repository Interface with a Custom Fragment

When only a few operations require Template, you do not have to migrate **the entire** customer service from Repository to Template. You can create a **repository fragment** to add custom behavior.

### 10.1. Fragment Interface

```java
package com.example.customer;

import java.util.List;

public interface CustomerSearchFragment {

    List<Customer> searchActive(String tenantId);
}
```

### 10.2. Implementation Calling Template

```java
package com.example.customer;

import java.util.List;
import org.springframework.data.couchbase.core.CouchbaseTemplate;
import org.springframework.data.couchbase.core.query.Criteria;
import org.springframework.data.couchbase.core.query.Query;

public class CustomerSearchFragmentImpl
        implements CustomerSearchFragment {

    private final CouchbaseTemplate template;

    public CustomerSearchFragmentImpl(CouchbaseTemplate template) {
        this.template = template;
    }

    @Override
    public List<Customer> searchActive(String tenantId) {
        Query query = Query.query(
                Criteria.where("tenantId").is(tenantId)
                        .and("status").is("ACTIVE"));

        return template.findByQuery(Customer.class)
                .matching(query)
                .all();
    }
}
```

The Spring Data repository fragment convention normally resolves an implementation named after the fragment interface with an `Impl` suffix (depending on configuration): `CustomerSearchFragmentImpl` for `CustomerSearchFragment`.

### 10.3. Repository Composing the Fragment

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String>,
                CustomerSearchFragment {
}
```

The service layer can call the unified interface:

```java
Customer stored = repository.findById(key)
        .orElseThrow();

List<Customer> active =
        repository.searchActive("tenant-a");
```

In this example, `searchActive` is still simple enough to be written as a derived query. The goal is to illustrate **how to structure it**; real applications should use fragments for logic complex enough that reuse, testing, and maintenance benefit.

In projects that customize the postfix or define multiple fragment implementations, verify scan and bean-naming settings for your Spring Data version to prevent competing implementations.

## 11. CAS and Conditional Updates: Template Does Not Eliminate Race Conditions

### 11.1. Optimistic Locking via Repository

If the entity has `@Version Long`:

```java
Customer current = repository.findById(key)
        .orElseThrow();

current.setDisplayName("New name");
Customer updated = repository.save(current);
```

Spring Data Couchbase can use the entity's CAS/version to detect conflicts on save, depending on supported operations. When concurrent requests edit the same document, handle optimistic locking failures and **never retry blindly with the stale version**.

### 11.2. When Very Specific CAS Conditions Are Needed

Example business rule: "delete the customer only if the document is still the version just read and has not changed since review". The Couchbase SDK lets you pass CAS explicitly:

```java
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.kv.GetResult;

import static com.couchbase.client.java.kv.RemoveOptions.removeOptions;

public void removeIfUnchanged(
        Collection collection, String id) {

    GetResult current = collection.get(id);

    // Check status or business conditions from current.
    // If preconditions are not met, do not call remove.

    collection.remove(
            id,
            removeOptions().cas(current.cas()));
}
```

If the document changes after `get`, `remove` with the stale CAS is rejected. This is a write condition **on a single document**; it does not guarantee all-or-nothing when deleting or updating other documents too.

When Template supports the needed conditional/CAS operation, you can use Template. If Template's API does not expose the option you require, use the SDK directly **inside a dedicated adapter** rather than hacking around it with `existsById` followed by an unconditional operation.

### 11.3. Pre-Checking Before Writing Is Not a Transaction

```java
if (repository.existsById(id)) {
    // Another request can still delete/modify id in this window.
    repository.save(changedCustomer);
}
```

Even if the read uses Repository and the write uses Template, they remain **two independent operations** unless coordinated via an appropriate transaction or write precondition.

## 12. TTL: Choosing the API Path When Expiration Is a Per-Request Decision

Some document types need a fixed TTL in mapping, while other scenarios vary expiration per request: short-lived sessions, verification codes, or temporary data.

Example saving JSON via the SDK with a 30-minute TTL:

```java
import java.time.Duration;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;

import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

public void putTemporaryDocument(
        Collection collection,
        String id,
        JsonObject body) {

    collection.upsert(
            id,
            body,
            upsertOptions().expiry(Duration.ofMinutes(30)));
}
```

The SDK in this example expresses mutation expiration directly. In Spring Data Couchbase, expiry annotations or Template options may be available depending on version. Choose an API path capable of expressing the **actual TTL policy** instead of assuming every `repository.save` call automatically preserves the previous expiration.

Distinguish clearly:

- **Insert**: new key, TTL policy applied upon creation.
- **Update/replace/upsert**: expiration may change depending on API/options and configuration; verify whether TTL is preserved or reset.
- **Delete/expiration**: document becomes inaccessible, yet expiration does not substitute for an audit log.
- **Direct SDK mutation**: does not automatically run all Spring Data converters or mapping annotations.

If you need both Spring Data mapping and flexible TTLs, check your Template version's fluent operations before dropping down to the SDK.

## 13. Dynamic Scope and Collection: Not Just Swapping a String

An entity is typically mapped to a keyspace via `@Scope`/`@Collection`, such as `sales.customers` in bucket `appdata`. Standard repositories work best when documents of a given type have a well-defined access target.

If a system uses multiple scopes/collections per tenant or per data category, determine:

1. **Keyspace selection policy**: who is authorized to access which scope/collection?
2. **Document key rules**: keys are unique only within a collection, not across all collections.
3. **Operations/template/repository configuration**: which APIs support contextual overrides or mapping in your Spring Data version?
4. **Query indexes**: each collection requires indexes suited to its workload.
5. **Transactions**: operations spanning multiple collections may require transactions and the right context.
6. **Observability and operations**: timeouts, error rates, TTLs, and permissions may differ per namespace.

**Never take a collection name from a query parameter and interpolate it directly into SQL++.** If Template does not natively support contextual routing as needed, select operations beans or SDK collections through a trusted registry/allowlist.

Replacing all repositories with Template will not automatically solve every multi-tenant problem. Sometimes a better design is **keeping one collection and using `tenantId` in keys/predicates**, or splitting collections deliberately based on operational requirements.

## 14. SQL++ and Indexes: Switching APIs Does Not Remove Query Costs

`findById` by key is typically a KV lookup and **requires no SQL++ secondary index**. In contrast:

```java
List<Customer> result =
        repository.findByTenantIdAndStatus(
                "tenant-a", "ACTIVE");
```

and an equivalent query via Template/SDK can both use the **SQL++ Query Service** and both require an index.

Example index for tenant + status queries:

```sql
CREATE INDEX ix_customers_tenant_status
ON `appdata`.`sales`.`customers`(
    tenantId,
    status
);
```

Illustrative SQL++ statement:

```sql
SELECT
    META(c).id AS documentKey,
    c.customerCode,
    c.displayName
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = $tenantId
  AND c.status = $status;
```

Inspect the plan:

```sql
EXPLAIN
SELECT META(c).id, c.displayName
FROM `appdata`.`sales`.`customers` AS c
WHERE c.tenantId = "tenant-a"
  AND c.status = "ACTIVE";
```

Questions to examine:

- Which index does the query use? Is the scan range overly broad?
- Is there a `Fetch` step reading full documents when only a few fields are needed?
- Is index covering or an optimized index scan taking effect?
- Can ORDER BY/LIMIT leverage the index or must it perform a large sort?
- Does the request require stronger scan consistency than the default?

**Moving from Repository to Template does not create indexes or turn SQL++ into KV.** Measure on real workloads rather than judging by API appearance.

### 14.1. Read-Your-Own-Writes and Scan Consistency

Couchbase secondary indexes can update asynchronously relative to KV mutations. Right after `save` succeeds, `findById` by key can see the document, while a SQL++ query by `status` at `NOT_BOUNDED` may not see it immediately.

When queries must reflect recent mutations, choose an appropriate scan consistency such as `REQUEST_PLUS` or mutation-state consistency in supporting APIs/versions. This is a **query-level decision**, not a default reason to rewrite all data access into Template. If Repository supports the required consistency setting, you can keep Repository.

## 15. Reading/Writing Multiple Documents: Template Does Not Add Atomicity

Suppose you need to award points to two customers:

```java
Customer a = repository.findById(keyA).orElseThrow();
Customer b = repository.findById(keyB).orElseThrow();

a.setRewardPoints(a.getRewardPoints() + 10);
b.setRewardPoints(b.getRewardPoints() + 10);

repository.saveAll(List.of(a, b));
```

If one mutation succeeds and another fails, do not assume `saveAll` rolls back automatically. Calling two corresponding operations via Template **also does not create a transaction**.

| Requirement | Approach |
| --- | --- |
| Multiple independent documents, partial success acceptable | Batch/loop with per-item outcomes, retries, and idempotency |
| Updating two documents must commit together | Supported Couchbase transaction API |
| Deleting multiple keys, may fail mid-way | Batch with checkpoints and reconciliation |
| Searching multiple documents by criteria | SQL++ with appropriate indexes, pagination, and consistency |
| Operations with external side effects outside Couchbase | Outbox/saga or orchestration workflow; do not expect Couchbase transactions to cover external systems |

**The limit here is a workflow and datastore guarantee, not a limitation specific to Repository.** Transactions require the right transaction manager/context and every operation must run within that context. Merely adding `@Transactional` or using Template does not prove all calls share one transaction.

## 16. Choosing Reactive Repository or Reactive Template

When an application uses Spring WebFlux or an asynchronous pipeline, you can choose `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`.

Reactive repository example:

```java
package com.example.customer;

import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Flux<Customer> findByTenantIdAndStatus(
            String tenantId, String status);
}
```

Example create-only operation via Reactive Template:

```java
import org.springframework.data.couchbase.core.ReactiveCouchbaseTemplate;
import reactor.core.publisher.Mono;

public Mono<Customer> createOnlyReactive(
        ReactiveCouchbaseTemplate template,
        Customer customer) {

    return template.insertById(Customer.class)
            .one(customer);
}
```

Each method returns a publisher; execution follows Reactor subscription semantics. A successful `Mono<Customer>` can emit one entity; duplicate keys, CAS errors, or connection failures propagate through the error signal. Never conflate `Mono.empty()` with `onError`.

Reactive Template is convenient for composing flexible queries/operations in a pipeline, yet:

- It does not eliminate SQL++ and index costs.
- It does not create multi-document transactions without a supporting context.
- It does not make retrying a non-idempotent mutation safe.
- You must never call `block()` arbitrarily on an event loop.
- It is not inherently faster for a single KV read; benefits typically come from resource scheduling and throughput characteristics.

When an application mixes imperative and reactive repositories, clearly separate beans, execution threads, and transaction APIs to avoid accidentally blocking threads.

## 17. Combined Architecture: Repository as Facade, Template in Adapter

A clean architecture keeps domain APIs clear instead of letting every service call Template or SDK directly:

```text
CustomerController
       |
       v
CustomerService (business rules)
       |
       +------------------+
       |                  |
       v                  v
CustomerRepository   CustomerCustomWriter
(CRUD + query)       (Template / SDK)
       |                  |
       +---------+--------+
                 |
                 v
         Couchbase cluster
```

Example service separating use cases:

```java
@Service
public class CustomerApplicationService {

    private final CustomerRepository repository;
    private final CustomerCreationService creation;

    public CustomerApplicationService(
            CustomerRepository repository,
            CustomerCreationService creation) {
        this.repository = repository;
        this.creation = creation;
    }

    public Customer get(String id) {
        return repository.findById(id).orElseThrow();
    }

    public Customer create(Customer customer) {
        return creation.createOnly(customer);
    }

    public List<Customer> findActive(String tenantId) {
        return repository.findByTenantIdAndStatus(
                tenantId, "ACTIVE");
    }
}
```

To compile the full example, add imports for `java.util.List` and `org.springframework.stereotype.Service`. Note that the service does not automatically verify caller access to the tenant; authorization checks are mandatory at the application layer.

Benefits:

- Each method reflects **business intent**, shielding services from every Couchbase option.
- Standard queries stay concise in Repository.
- Specialized operations live in an adapter that can be integration-tested cleanly.
- If implementation changes from Template to SDK, service contracts remain largely unaffected.
- Sensitive operations are easy to monitor: insert-only, CAS, TTL, conditional deletes, and expensive queries.

## 18. Common Misconceptions

| Misconception | Reality to understand |
| --- | --- |
| "Repository only does CRUD; any WHERE needs Template" | Derived queries and `@Query` handle many filter conditions |
| "Template is always faster than Repository" | Depends on operation, indexes, consistency, network, and payload |
| "Template uses raw JSON so it skips all mapping" | `CouchbaseTemplate` still integrates Spring Data mapping |
| "`save` is definitely insert-only" | Write semantics depend on entity state/`@Version`/implementation |
| "`existsById` then `save` prevents duplicate writes" | Two steps suffer from TOCTOU; use insert-only when overwrites are forbidden |
| "Switching to Template removes index requirements for queries" | SQL++ still requires suitable index paths |
| "Template automatically handles atomic batches" | No; use transactions when business rules require all-or-nothing |
| "`@Version` creates a multi-document transaction" | CAS only guards write preconditions on individual documents |
| "SDK automatically applies `@Document`/`@Collection`" | SDK does not automatically apply Spring Data entity converters/mapping |
| "Reactive Template prevents query timeouts" | Timeouts, load, consistency, and retry issues still apply |
| "One collection per tenant is always better" | Evaluate isolation, permissions, collection/index counts, and operations |
| "Simply switching APIs fixes lost updates" | Choose CAS/transactions/idempotency matching requirements |

## 19. Testing When Moving an Operation to Template

### 19.1. Verify Exact Write Semantics

For create-only operations:

1. Create a `Customer` with a non-existent key and call `template.insertById(...).one(...)`.
2. Verify the document exists in the right scope/collection with mapped data.
3. Call insert-only again with the same key but a different name.
4. Verify the second request **is rejected due to duplicate key**, and the original document is not overwritten.
5. Compare with `repository.save` behavior on new/existing entities and with managed versioning.

Do not treat "the method threw no exception" as sole proof. Re-read the document and inspect final persisted data.

### 19.2. Test Dynamic Queries

- Enforce tenant from the authorized context, never relying solely on query params.
- Test filter combinations with/without status, name, and creation date.
- Ensure queries never broaden across tenants when an optional filter is left blank.
- Run `EXPLAIN` on actual generated SQL++ against representative data.
- Verify indexes, pagination, ORDER BY, projections, and result limits.
- Observe scan consistency right after writing a document via KV.

### 19.3. Test CAS, TTL, and Errors

- Two requests read the same version; request A writes first; request B writing with the stale CAS must follow conflict policy.
- Create a document with a short TTL in a test environment and observe when it becomes inaccessible.
- Simulate timeouts or connection drops after mutations: never assume the write definitely failed.
- Ensure duplicate key, CAS mismatch, missing index, and permission denied are classified properly rather than returning `Optional.empty()` or a fake `0`.
- For reactive flows, verify `onNext`/`onComplete`/`onError` signals and avoid accidentally executing mutations twice upon resubscribe/retry.

### 19.4. Test Consistency When Combining Multiple Operations

If a workflow creates document A, updates B, and publishes an event externally, inject failures at each step. Moving one operation to Template **does not** make the entire workflow roll back. Verify transaction scope, idempotency keys, outbox, or reconciliation mechanisms.

## 20. Practice Exercise

Prepare a test Spring Boot app with bucket `appdata`, scope `sales`, and collection `customers`.

| Exercise | Requirement | API choice to justify |
| --- | --- | --- |
| 1 | Read `customer::tenant-a::C102` by key | Repository `findById` |
| 2 | Find ACTIVE customers of tenant A | Derived query |
| 3 | Find ACTIVE customers with optional name filter | Template query or custom fragment when sufficiently complex |
| 4 | Create new C205, must reject duplicate keys | Template `insertById` |
| 5 | Update customer name with lost-update detection | `@Version` with Repository `save` or suitable CAS operation |
| 6 | Create a temporary document expiring in 30 minutes | Template option or SDK expiry per supported API |
| 7 | Delete only while CAS still matches | Template if suitable option exists, or SDK `remove` with CAS |
| 8 | Search by JSON immediately after KV write | Verify SQL++ index/scan consistency |
| 9 | Transfer points between two customers as one transaction | Supported transaction API |
| 10 | Implement a specialized search method while keeping Repository interface | Custom fragment + Template |

After each exercise, answer:

1. Why is the chosen abstraction level appropriate?
2. If you swap APIs, **do the business guarantees change**?
3. Is bucket/scope/collection scope constrained properly?
4. Does SQL++ have a suitable index?
5. Is there a race condition between read and write?
6. If a timeout occurs, how can final state be verified?
7. What happens when two requests run concurrently?
8. Which test proves the operation does not overwrite or delete mistakenly?

Perform exercises only on reproducible test data. Never run broad delete commands or alter TTL settings on real operational data just to observe behavior.

## 21. Self-Check Questions

1. Why does `findByTenantIdAndStatus` not necessarily need to be rewritten with `CouchbaseTemplate`?
2. What is the difference between `@Query` on a Repository and dynamically built SQL++ in code?
3. When does `insertById` carry different business semantics from `save`?
4. Why does `existsById` before `save` not guarantee create-exactly-once?
5. Does `CouchbaseTemplate` still use `@Id`, `@Scope`, and `@Collection`?
6. If a SQL++ query lacks an index, will switching from Repository to Template make it succeed?
7. When CAS is needed to delete a document, why is reading first and calling `deleteById` insufficient?
8. How do Template and SDK differ in Spring Data mapping and KV options?
9. What does a custom repository fragment help avoid when only a few use cases need Template?
10. How can TTL be affected when choosing insert/upsert/replace?
11. Why do two writes inside the same method not become a transaction just by sharing Template?
12. When should you use `ReactiveCouchbaseTemplate` instead of `ReactiveCouchbaseRepository`?
13. If a system has multiple scopes/collections, can you interpolate collection names from requests directly into SQL++?
14. Should a service know all Couchbase SDK options and indexes, or encapsulate them in an adapter?

## 22. Key Takeaways

**Repository is a strong default for CRUD and declarative queries; Template fits when you need to express finer-grained storage operations; SDK fits when you need lower-level capabilities Template does not expose.** Do not abandon Repository just for one complex query: evaluate `@Query`, derived queries, or custom fragments first.

When moving from `CouchbaseRepository` to `CouchbaseTemplate`, explicitly verify the **actual operation**, document key, bucket/scope/collection, CAS rules, TTL, and error handling. Switching APIs **does not automatically alter** multi-document atomicity, scan consistency, SQL++ index requirements, or safe retryability. A well-designed data access layer picks the right tool per use case, preserves clear contracts, and is verified by integration tests in a representative Couchbase environment.
