# Creating a Bucket, Scope, Collection, and Application User

## Lesson Objectives

A **Spring Data Couchbase** application cannot access data merely by declaring `spring-boot-starter-data-couchbase`. On the **Couchbase Server** side, there must also be a bucket, scope, collection, appropriate services, and an authorized identity. This is the foundation for learning document mapping, repositories, `CouchbaseTemplate`, SQL++, TTL, CAS, transactions, and reactive APIs in a controlled way.

This lesson in the **Environment** chapter guides you through creating the data hierarchy and access permissions for a sample order management application. After this lesson, you will be able to:

- Explain **bucket → scope → collection → document**, distinguishing administrative privileges from application privileges.
- Create the `training` bucket, `commerce` scope, and `orders` and `sessions` collections in the Web Console.
- Understand key choices when creating a bucket: RAM quota, storage backend, replicas, and TTL.
- Create an application user separate from `Administrator`, assigning roles by **edition** and by KV/SQL++ operations.
- Verify the resource manifest, role assignments, key-based reads/writes, and indexed queries.
- Configure Spring Boot to read secrets from the environment and map to the right scope/collection.
- Diagnose errors caused by missing resources, missing permissions, indexes, or topology instead of arbitrarily changing the SDK version.

> **Prerequisites:** Couchbase Server is running and the cluster is initialized with the **Data Service**; if practicing SQL++, **Query** and **Index Services** are also required. Learners have a lab admin account. Full scopes/collections require **Couchbase Server 7.0+** and a supporting SDK/Spring Data version. This lesson uses names consistent with the single-node Docker lab, though the principles apply to self-managed Server or Couchbase Capella where the corresponding features are available.

## 1. Data Organization and Responsibilities at Each Level

```mermaid
flowchart TD
  C["Couchbase Cluster"]
  B["Bucket: training"]
  D["Scope: _default"]
  S["Scope: commerce"]
  DC["Collection: _default"]
  O["Collection: orders"]
  T["Collection: sessions"]
  OD["Document: order::1001"]
  SD["Document: session::001"]
  C --> B
  B --> D --> DC
  B --> S
  S --> O --> OD
  S --> T --> SD
```

| Level | Function | Example | What to Decide |
| --- | --- | --- | --- |
| **Bucket** | Data container with storage configuration, RAM quota, replicas, and TTL. | `training` | Bucket type, capacity, backend, replica count, durability, and data lifecycle. |
| **Scope** | Group of collections helping organize domains and limit certain permissions. | `commerce` | Business domain or tenant boundary; who can create collections. |
| **Collection** | Set of documents on which SDK/repositories perform CRUD and queries. | `orders`, `sessions` | Data types, TTL rules, indexes, read/write permissions. |
| **Document** | JSON record with a **unique key within a collection**, CAS, and optional expiry. | `order::1001` | Entity structure, ID, version/CAS, TTL, and query rules. |
| **User / role** | Identity and permission set for accessing resources. | `training-app` | Which operations are allowed, on which scope, with which credentials. |

A new bucket contains a `_default` scope and `_default` collection. Do **not** assume Spring Data entities go into `commerce.orders` just because the bucket is named `training`: you must configure scope/collection explicitly. Modern versions also have a `_system` scope; do not store application documents there.

### Why Separate `orders` and `sessions`?

The `orders` collection holds long-lived orders, can use optimistic locking with CAS, and uses a secondary index to look up by `status`. The `sessions` collection holds short-lived session data, typically with a TTL. Splitting collections lets you tailor indexes and permissions per data type; however, **scopes/collections do not automatically create isolated physical clusters**. When you need resource isolation, durability, or distinct policies at the bucket/cluster level, design at that layer.

**Example of a fully qualified name in SQL++:**

```sql
SELECT META(o).id AS docId, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

Here `training` is the bucket, `commerce` is the scope, and `orders` is the collection. The backticks around names are SQL++ syntax; they are distinct from the document key string, such as `"order::1001"`.

## 2. Confirm Cluster State and Feature Availability

Before creating resources, log into the Web Console with the lab admin account and confirm:

1. **Version/edition:** Server 7.0+ for scopes/collections; note the patch version, edition (**Community** or **Enterprise**), or Capella deployment details.
2. **Services:** Data is running; Query + Index are needed for indexed SQL++. Without the Index Service, key-based CRUD can still work, while repository derived queries will likely fail.
3. **Topology:** A single-node lab can use replica = 0; do not infer real-world fault tolerance, majority durability, or distributed transactions from this lab setup.
4. **Operator permissions:** Creating buckets/scopes and managing users are **administrative** tasks, not routine operations for the runtime account.
5. **Environment:** Only create `training` resources in an authorized lab/staging environment; do not collide with existing data.

**Special note on edition:** According to current Couchbase Server documentation, **Community Edition** provides only a limited set of assignable RBAC roles such as `bucket_full_access`, `admin`, and `ro_admin`. Fine-grained `data_reader`/`data_writer`/`query_select` permissions by scope/collection in the examples below **require Enterprise Edition or an equivalently capable environment**. Do not require learners to pick roles that the Community Web Console does not allow. See Section 5 to choose the appropriate path.

Sources: [Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html), [Roles](https://docs.couchbase.com/server/current/learn/security/roles.html), [RBAC API and Community Edition Limitations](https://docs.couchbase.com/server/current/rest-api/rbac.html).

## 3. Creating the `training` Bucket

In **Couchbase Server Web Console → Buckets → Add Bucket**, enter:

| Property | Single-Node Lab Suggestion | Rationale |
| --- | --- | --- |
| Bucket name | `training` | Fixed name for Spring Boot configuration and SQL++. |
| Bucket type | **Couchbase** | Persists documents durably on disk; distinct from Ephemeral buckets. |
| Storage backend | **Couchstore** if supported by edition/version | Uses a backend suitable for small labs; do not assume every backend is in Community. |
| Memory quota | **256 MiB** if cluster quota allows | Practice value, not standard production sizing. |
| Replica copies | **0** for single-node lab | There is no second node to hold replicas. |
| Bucket Max TTL | Leave **disabled** / 0 | `orders` documents do not get a default expiry; TTL will be practiced separately. |
| Minimum durability level | Lab-appropriate default | Do not enforce majority/replica topology that a single-node cluster cannot satisfy. |

Click **Add Bucket** and wait for the bucket to become ready in the list. A bucket's RAM quota cannot exceed the remaining quota allocated to the Data Service; different backends have different minimum quotas. **256 MiB is just an example**, not mandatory if your version/UI requires another value.

The bucket is where settings affecting all contained collections are chosen. For example, setting `maxTTL` at the bucket level can affect inheriting collections; to manage `sessions` TTL separately from `orders`, understand the precedence between bucket, collection, and per-mutation expiry.

### Two Design Warnings

**Replica = 0 is a lab choice, not a production recommendation.** In real environments, choose node/replica counts and durability levels based on data availability requirements. Transactions and durable writes can fail when topology fails to meet requirements.

**Do not use Flush/Delete Bucket to fix query errors.** Those actions can destroy data; if a repository does not find documents, check the target collection, permissions, and indexes first.

Sources: [Create a Bucket](https://docs.couchbase.com/server/current/manage/manage-buckets/create-bucket.html), [Expiration](https://docs.couchbase.com/server/current/learn/data/expiration.html).

## 4. Creating the Scope and Collection

From the bucket list, open **`training` → Scopes & Collections**:

1. Verify the `_default` scope and `_default` collection exist. Do not delete them or reuse them instead of domain names purely for convenience.
2. Click **Add Scope**, enter `commerce`, and save.
3. Under the `commerce` scope, click **Add Collection**, enter `orders`. Keep collection Max TTL at **0** to inherit the bucket Max TTL (in this example, the bucket imposes no limit).
4. In the same `commerce` scope, create the `sessions` collection to practice TTL later; setting a 60-second expiry will be done per **document** at write time rather than forcing all sessions to expire identically.
5. Verify the resource tree:

```text
training (bucket)
├── _default (scope)
│   └── _default (collection)
└── commerce (scope)
    ├── orders (collection)
    └── sessions (collection)
```

**Note on TTL:** Collection Max TTL = 0 means **inherit from the bucket**; it does not automatically mean "documents never expire" if the bucket has a TTL policy. To understand exact behavior for setting `expiry` and `preserveExpiry` on updates, check your Server/SDK version and the expiration documentation.

### 4.1. Asynchronous Propagation and "Just Created But Not Visible Yet"

Bucket, scope, and collection creation can **complete asynchronously**. After the UI reports success, the cluster manifest and SDK may take a moment to sync. If you create a collection and immediately create an index or an SDK operation reports not found:

- verify the collection appears in the Web Console and the bucket is ready;
- re-read the manifest via the read-only REST endpoint in Section 4.2;
- retry in a controlled manner once the cluster syncs; do not immediately re-submit duplicate creation calls.

Do not pass non-existent scope/collection names expecting Spring Data to auto-create them. Schema/resource management should be an explicit deployment step.

### 4.2. Inspecting or Creating Scopes/Collections via REST API

The following commands are for a **self-managed local** environment with the Web Console at `http://127.0.0.1:8091`. `curl -u Administrator` prompts for the password when needed, avoiding placing secrets directly on the command line.

To **read only** the manifest:

```bash
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/pools/default/buckets/training/scopes
```

The JSON response should show `scopes` containing `commerce` and a `collections` array containing `orders` and `sessions`. You may also observe a manifest UID; there is no need to hardcode the UID because it changes when resources are updated.

**If `commerce` is not created yet** and you prefer the API over the UI, run sequentially (lab only):

```bash
curl --fail --show-error --user Administrator -X POST \
  http://127.0.0.1:8091/pools/default/buckets/training/scopes \
  --data-urlencode 'name=commerce'

# Only call after the commerce scope appears in the manifest.
curl --fail --show-error --user Administrator -X POST \
  http://127.0.0.1:8091/pools/default/buckets/training/scopes/commerce/collections \
  --data-urlencode 'name=orders'

curl --fail --show-error --user Administrator -X POST \
  http://127.0.0.1:8091/pools/default/buckets/training/scopes/commerce/collections \
  --data-urlencode 'name=sessions'
```

**Do not run these creation commands a second time if already created via the UI.** When the name already exists, the API can return a conflict error; that is not proof Couchbase is broken. In real provisioning scripts, check existing state and apply retry/idempotency logic rather than blindly repeating POSTs.

On Windows PowerShell 5.1, use `curl.exe` instead of the `curl` alias. In TLS environments, replace `http://...:8091` with `https://...:18091` and configure a trusted CA; do not skip certificate verification in deployments.

Source: [Manage Scopes and Collections — UI/CLI/REST](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).

## 5. Creating an Application User and Assigning Permissions

**Do not configure `Administrator` username/password in Spring Boot**: the administrative identity is for creating buckets, collections, users, and indexes, whereas the application only needs permissions required by business flows. Separating them limits blast radius if runtime credentials are exposed.

In the Web Console, open **Security → Users & Groups → Users → Add User**. Create a local user named `training-app` with its own strong password; select roles matching your edition and purpose below, then Save. The role UI can vary slightly between Server/Capella and versions.

### 5.1. Permissions by Operation

| Application Operation | Typical Role in Enterprise/Capella | What the Role Does **Not** Automatically Grant |
| --- | --- | --- |
| `get(id)`, `existsById(id)` over KV | **Data Reader** (`data_reader`) | Does not automatically allow SQL++ `SELECT`. |
| `insert`, `upsert`, `replace`, `remove` over KV | **Data Writer** (`data_writer`) | Does not automatically allow reading documents or SQL++ `INSERT/UPDATE/DELETE`. |
| Repository derived query `findByStatus`, SQL++ `SELECT` | **Query Select** (`query_select`) | Does not automatically allow KV writes or SQL++ mutations. |
| SQL++ `INSERT`, `UPDATE`, `DELETE` | Corresponding **Query Insert / Query Update / Query Delete** | Does not automatically allow all other statement types. |
| Create/alter indexes | Appropriate index management role | Typically **not** granted to production runtime accounts. |
| Create/drop scope or collection | **Manage Scopes** (`scope_admin`) or equivalent admin role | Does not automatically allow reading/writing documents. |
| Multi-document transactions | KV/Query permissions for **all involved collections**, including metadata collections when configured | Does not replace Server/SDK, replica, durability, and time-sync requirements. |

For an `orders` application performing only **KV CRUD + SQL++ SELECT** on a single collection, the baseline permission set to consider on **Enterprise/Capella** is:

```text
data_reader[training:commerce:orders]
data_writer[training:commerce:orders]
query_select[training:commerce:orders]
```

This is **Couchbase Server role-assignment notation**, not YAML or a literal command to execute. In the Web Console, select Bucket `training`, Scope `commerce`, Collection `orders` for **each role**. Note that selecting `*` can mean **all scopes/collections**; if you want to restrict strictly to `orders`, do not leave wildcards.

If the application also interacts with `sessions`, grant only the required operations on that collection, such as Data Reader/Writer if performing KV. **Reactive repositories** do not require a role named "Reactive"; permissions depend on the underlying KV/SQL++ operations actually executed.

**Distinguishing Query Workbench from the SQL++ API:** `query_select` allows executing `SELECT`, yet the roles documentation specifically notes that this role **does not grant access to Query Workbench**. To test the application user's query permissions, execute queries via the Java SDK or appropriate Query endpoint using `training-app` itself. Use a separate admin account for UI operations if needed.

### 5.2. If the Lab Uses Community Edition

Per the [current RBAC API docs](https://docs.couchbase.com/server/current/rest-api/rbac.html), **Community Edition** limits assignable roles to `bucket_full_access`, `admin`, and `ro_admin`. The legacy `bucket_full_access` role (also called Application Access) grants bucket-wide KV read/write and **does not grant SQL++ Query Select**. It is also documented as deprecated, so **do not treat this as a production security design**.

To practice **KV in an isolated Community lab**, you can create `training-app` and assign `bucket_full_access[training]` **only on the practice bucket** if the UI allows. This account has broad bucket scope without collection-level isolation. Therefore:

- Use `training-app` to test SDK `get/insert/upsert/remove` on `training.commerce.orders`.
- Use `Administrator` **only in the Web Console** to create indexes and run lab SQL++; do not put admin credentials into Spring Boot.
- To run **derived repository queries as the app user itself** and test least-privilege collection-scoped `Query Select`, use **Enterprise/Capella**, which supports that role.
- Do not grant `admin` to the application account just to make queries pass; that defeats role separation.

Inspect the list of roles actually allowed by the cluster before creating the user:

```bash
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/roles
```

The response includes role names and attributes, helping verify availability/edition. Do not assume from Enterprise examples that every role exists on Community. For **Couchbase Capella**, manage users and roles per the Capella Console/service documentation; self-managed Couchbase Server admin endpoints are not necessarily exposed identically.

Sources: [Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html), [Manage Users and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html).

### 5.3. Re-Reading User Permissions After Saving

With self-managed Server and an admin account, use the read-only endpoint:

```bash
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/users
```

In the output, locate `training-app` and check that roles have the expected `bucket_name`, `scope_name`, and `collection_name`. The API may show permissions inherited from groups as well as direct permissions; note both when evaluating effective access. If you see 401, verify credentials; if 403, verify admin/user-viewing permissions. **Never print passwords** in logs; the users/roles listing endpoint does not need to display passwords.

### 5.4. Separating Provisioning and Runtime Accounts

| Identity | Responsibility | Must Be Restricted From |
| --- | --- | --- |
| `Administrator` or provisioning user | Create buckets, scopes, collections, indexes, and grant roles. | Never appears in `application.yml` or runtime secrets. |
| `training-app` | Execute data operations required by business logic. | Cannot create/drop buckets, manage users, or drop indexes. |
| Dedicated migration/index account (if needed) | Run controlled schema/index changes. | Does not act permanently as a runtime role; managed via pipeline/approval. |
| Read-only inspection account (if needed) | Observe/query within required scope. | No unnecessary mutation permissions. |

In multi-service environments, each service can use its own user/role. Do not share one broad credential across all applications merely to save time creating users.

## 6. Creating an Index and Confirming SQL++ on the Right Collection

**Indexes are a data-administration step independent of runtime permissions.** Using admin in the lab **Query Workbench**, target the right collection:

```sql
-- Secondary index for querying by order status.
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);
```

After the index is online:

```sql
UPSERT INTO `training`.`commerce`.`orders` (KEY, VALUE)
VALUES ("order::1001", {"status":"NEW","total":125000,"type":"order"});

EXPLAIN
SELECT META(o).id AS docId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";

SELECT META(o).id AS docId, o.status, o.total
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

**Expected result:** one document with `docId = "order::1001"` and `status = "NEW"`. `EXPLAIN` shows whether the Query Planner uses the index. If an index with the same name already exists, do not recreate it; check **Indexes** first.

**Permissions differ by protocol:** a user with **Data Writer** can `upsert` via KV, yet is **not automatically** allowed to run the SQL++ `UPSERT` statement above; SQL++ mutations require corresponding Query roles. That is why the `UPSERT` and index-creation steps in this lab are performed by the **admin/provisioning user**, whereas application permission testing in Section 7 runs through the SDK with the application account.

In Spring Data Couchbase, repository derived queries typically use SQL++; beyond indexes on filter fields, they may also require an index/predicate on the entity type discriminator field (such as `_class` metadata). Inspect the **actual SQL++ generated by Spring Data** and run `EXPLAIN`; do not rely on a single index for all query shapes.

Sources: [SQL++ Query](https://docs.couchbase.com/server/current/n1ql/query.html), [CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html), [Spring Data Couchbase Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).

## 7. Configuring and Testing from Spring Boot

### 7.1. Declaring the Dependency and Connection Details

In a project with compatible Spring Boot BOM/dependency management, for synchronous access:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

If the project requires `ReactiveCouchbaseRepository` or `ReactiveCouchbaseTemplate`, consider the `spring-boot-starter-data-couchbase-reactive` starter; the same scope/collection and per-operation RBAC principles still apply.

`application.yml`:

```yaml
spring:
  couchbase:
    connection-string: couchbase://127.0.0.1
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: training
```

**Never commit real passwords** into Git, READMEs, logs, shell history, or Docker images. Pass `CB_USERNAME=training-app` and `CB_PASSWORD` via your IDE environment or secret manager. Use `couchbase://` only for the loopback lab; for Capella and remote servers, use `couchbases://`, TLS/CA, and network configuration matching your environment's documentation.

The bucket is selected via `spring.data.couchbase.bucket-name`. **Scope/collection are not inferred from the bucket name**; the mapping in Section 7.2 explicitly binds `commerce.orders`.

### 7.2. Mapping an Entity to the Created Collection

Spring Data Couchbase supports `@Scope` and `@Collection` on entities/repositories. Minimal entity example, placed in `Order.java`:

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;

    @Field
    private String status;

    public Order() {}

    public Order(String id, String status) {
        this.id = id;
        this.status = status;
    }

    public String getId() { return id; }
    public String getStatus() { return status; }
}
```

Repository in `OrderRepository.java`:

```java
package com.example.orders;

import org.springframework.data.couchbase.repository.CouchbaseRepository;
import java.util.List;

public interface OrderRepository extends CouchbaseRepository<Order, String> {
    List<Order> findByStatus(String status);
}
```

**Behavior explanation:**

- `save(new Order("order::repo-1001", "NEW"))` targets `training.commerce.orders` once configuration picks up the annotations.
- `findById("order::repo-1001")` accesses by key; requires appropriate KV permissions.
- `findByStatus("NEW")` can generate SQL++ and requires **Query Select + Index Service + an index matching the query**. This is not verified by `findById` alone.
- Documents saved by Spring Data may include type-discriminator metadata such as `_class`. Sample documents inserted manually via SQL++ may not satisfy the type predicate generated by the repository; test with documents saved through the repository itself.

Precedence rules across `@Scope`/`@Collection`, default scope configuration, repository mapping, and fluent template APIs are explained in [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html). Before running in production, check the API of the exact Spring Data version managed by Boot.

### 7.3. Permission Smoke Test with the Java SDK

The Java SDK sits underneath Spring Data. The snippet below is an **example body for a `CommandLineRunner` in a Spring Boot app with an auto-configured `Cluster`**, touching only the test collection:

```java
var bucket = cluster.bucket("training");
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));

var orders = bucket.scope("commerce").collection("orders");
var key = "smoke::" + java.util.UUID.randomUUID();

boolean inserted = false;
try {
    orders.insert(
        key,
        com.couchbase.client.java.json.JsonObject.create()
            .put("status", "NEW")
            .put("type", "smoke"),
        com.couchbase.client.java.kv.InsertOptions.insertOptions()
            .expiry(java.time.Duration.ofMinutes(5))
    );
    inserted = true;

    var readBack = orders.get(key);
    System.out.println("KV OK: " + readBack.contentAsObject());
} finally {
    // Avoid triggering an extra write-permission error if insert was denied.
    // The 5-minute TTL limits lifetime if cleanup fails.
    if (inserted) {
        orders.remove(key);
    }
}
```

The `cluster` variable is injected by Spring Boot (for example as a parameter to `@Bean CommandLineRunner`); this is not a complete Java file. If using an account with **only Data Reader**, the `insert` step must be rejected; this checks the permission boundary. In a Community lab, `bucket_full_access[training]` allows KV across the bucket, so **do not use** it to prove per-collection isolation.

To test SQL++ with an **account having Query Select** in Enterprise/Capella, you can run via the SDK:

```java
var result = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "WHERE o.status = $status",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("status", "NEW")
        )
);

System.out.println(result.rowsAsObject());
```

This `SELECT` statement **does not write** data. The query string fixes the bucket/scope/collection names; the filter value uses the `$status` parameter to avoid concatenating user input into SQL++. If a user has only KV roles, the query must be rejected; if the user has Query Select but lacks an index, the error will usually relate to indexes/services.

### 7.4. Acceptance Test Suite

| Check | Identity | Expected Outcome |
| --- | --- | --- |
| Read manifest and verify bucket/scope/collection | Admin/provisioning | `training.commerce.orders` and `sessions` exist. |
| KV insert/get/remove a `smoke::...` key | `training-app` | **PASS** if roles grant sufficient KV permissions. |
| Indexed SQL++ `SELECT` on `status` | Enterprise/Capella user with Query Select | **PASS** if Query/Index and RBAC are configured properly. |
| Attempt to read an unauthorized collection | Enterprise/Capella user restricted to `orders` | **DENIED** per RBAC policy. |
| Attempt to create/drop a collection as runtime account | `training-app` | **DENIED** if lacking admin permissions. |
| Attempt SQL++ as user with only Data Reader/Writer | KV-only user | **DENIED**, because KV roles do not include Query Select. |

Do not use `Administrator` as the positive-test account for **application permissions**: admin succeeding does not prove `training-app`'s roles are right.

## 8. Common Errors

| Symptom | Check First | How to Resolve |
| --- | --- | --- |
| Add Bucket / Add Scope menu missing | User lacks admin permissions or wrong bucket selected. | Use a provisioning identity with proper roles; never grant admin to runtime apps. |
| Cannot create bucket | Insufficient RAM quota, unsupported backend, or bucket name exists. | Read UI message, check quota/edition, choose a different name if data exists. |
| `ScopeNotFoundException` / `CollectionNotFoundException` | Wrong `commerce.orders`, newly created manifest not synced, or unsupported Server/SDK. | Check manifest, wait for sync, and perform bounded retries. |
| KV read works, KV write returns access denied | Has Data Reader without Data Writer, or role applied to wrong bucket/collection. | Check role assignments and matching operation. |
| KV CRUD works, `findByStatus` fails with access denied | User lacks Query Select; KV roles do not grant SQL++ permissions. | Grant appropriate Query Select role if supported by edition. |
| `No index available` / query ignores index | Index not created, not online, Query/Index Service missing, or index doesn't match predicate. | Check Indexes, `EXPLAIN`, and the actual query generated by the repository. |
| Query Workbench inaccessible with `query_select` | SQL++ SELECT role does not grant Workbench access. | Test SQL++ via SDK/query endpoint; use a separate admin account for provisioning. |
| Cannot select collection-level Data Reader/Writer in Community | Edition has a limited role set. | Inspect `/settings/rbac/roles`; test KV with bucket-scoped user in isolated lab, switch to Enterprise/Capella for fine-grained RBAC. |
| Repository query returns empty even though manual SQL++ returns rows | Sample doc may lack `_class`, different filter, wrong scope, or index consistency. | Save a document via the repository, inspect the generated query, and verify consistency/indexes. |
| 401 on connect | Wrong username/password or authentication domain. | Check runtime secrets, whether user exists, and whether password changed. |
| 403 / insufficient privileges | User authenticates, but lacks RBAC for the operation. | Check actual roles and target collection. |
| Timeout after login | Data/Query ports, Docker NAT, advertised addresses, or cluster resources. | Inspect network/services/logs before changing dependencies. |
| Transactions or durable writes fail in single-node lab | Topology/replicas/durability level unmet. | Use a multi-node/multi-replica cluster to test distributed transactions; verify metadata collection permissions. |

**Diagnostic flow:** identify the operation type (KV, SQL++, admin) → verify the target resource → verify user/roles/edition → verify indexes/services → check SDK/Server versions and logs. Do not treat a single successful login as proof of permissions on all collections.

## 9. Practice Exercises

### Exercise 1 — Designing Permissions

An orders application needs `findById`, `save`, `deleteById`, and `findByStatus` on `training.commerce.orders`, without managing indexes. Propose roles for Enterprise/Capella and state whether collection-creation permission is needed.

**Suggested answer:** Data Reader + Data Writer for KV, Query Select for derived SELECT, scoped specifically to the `orders` collection. Indexes are created during provisioning; do **not** grant Manage Scopes or Manage Index to runtime. If the library also executes SQL++ mutations or transactions, review the specific required permissions before granting extra roles.

### Exercise 2 — Community Lab and SQL++ Requirements

You use Community Edition in the Docker lab, see only limited roles, and cannot create a `training-app` user with collection-level `query_select` only. Should you grant `admin` to the application?

**Suggested answer:** No. On Community, use a `bucket_full_access[training]` user **only for KV testing in an isolated lab**, and use admin in Query Workbench to practice SQL++. To test repository queries with an app user and fine-grained RBAC, switch to a supporting environment like Enterprise/Capella; do not treat legacy `bucket_full_access` as a production security configuration.

### Exercise 3 — No Data Found After Saving

The `Order` entity uses `@Scope("commerce")`, `@Collection("orders")`, yet the learner queries `training._default._default` and gets 0 rows. Where is the mistake?

**Suggested answer:** Wrong collection. The document is mapped to `training.commerce.orders`. Query the exact three-part path; if still empty, check the document ID, type metadata, and index.

### Exercise 4 — Permissions and TTL

Sessions live in `training.commerce.sessions` with each document having a 60-second expiry; orders in `orders` must not expire automatically. What do you need to configure?

**Suggested answer:** Keep the collections separate as designed, check bucket/collection Max TTL, and pass expiry when writing sessions; do not set a bucket-wide TTL that affects orders. Grant Data Reader/Writer on `sessions` only to services that need session access.

### Exercise 5 — User Has SELECT Permission But No Index Found

An Enterprise application already has `query_select[training:commerce:orders]`; `findByStatus` reports no index available. Should you grant Query Manage Index to runtime?

**Suggested answer:** Not necessarily. Use a provisioning account to create the appropriate secondary index; wait until it is online, then re-test with the Query Select-only user. This is a provisioning/index issue, not a reason to grant admin permissions to runtime.

## 10. Environment Finalization Checklist

- [ ] Server/Capella version and edition verified; cluster is not in a mixed-version state affecting features.
- [ ] Data Service is active; Query + Index Services are present if the app uses SQL++.
- [ ] Bucket `training` created with quota/replicas/TTL suited to the lab goal.
- [ ] Scope `commerce` and collections `orders`, `sessions` exist in the manifest.
- [ ] Understood `_default` and `_system`; entities/repositories point to the right collection.
- [ ] User `training-app` is separate from `Administrator`; credentials are managed via environment variables/secret manager.
- [ ] Roles applied to the right bucket/scope/collection per edition; Community Edition limitations noted.
- [ ] Indexes for SQL++ created by admin/provisioning and online.
- [ ] Tested KV using the **application account itself** and tested SQL++ with a Query Select user when supported.
- [ ] Tested at least one **DENIED** case to verify permission boundaries on Enterprise/Capella.
- [ ] Recorded logs/evidence of resource names, role assignments, versions, and test results; no passwords stored.

### Official Documentation Sources

1. [Couchbase Server — Buckets, Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html).
2. [Couchbase Server — Create a Bucket](https://docs.couchbase.com/server/current/manage/manage-buckets/create-bucket.html).
3. [Couchbase Server — Manage Scopes and Collections (UI/CLI/REST)](https://docs.couchbase.com/server/current/manage/manage-scopes-and-collections/manage-scopes-and-collections.html).
4. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html).
5. [Couchbase Server — Manage Users, Groups and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html).
6. [Couchbase Server — RBAC REST API and Edition Limitations](https://docs.couchbase.com/server/current/rest-api/rbac.html).
7. [Couchbase Server — SQL++ Query](https://docs.couchbase.com/server/current/n1ql/query.html).
8. [Spring Boot — Couchbase Auto-Configuration](https://docs.spring.io/spring-boot/reference/data/nosql.html).
9. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
10. [Couchbase Java SDK — Connection Management](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

**Target outcome:** learners have a clear `training.commerce.orders`/`sessions` structure, use a dedicated application account, understand how KV permissions differ from SQL++ permissions, and verify everything via the SDK. On that foundation, you can continue learning mapping, repositories, `CouchbaseTemplate`, SQL++, TTL/CAS, transactions, and reactive APIs with an appropriate security setup.
