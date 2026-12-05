# RBAC Authorization by Bucket, Scope, Collection, and Service

## Lesson Objectives

An application using **Spring Data Couchbase** may authenticate successfully yet still fail to read a document, fail to write via `CouchbaseTemplate`, or be rejected when `CouchbaseRepository` generates a **SQL++** query. This is usually the result of **Couchbase checking permissions by operation type and resource**, rather than a connection error. Granting cluster-wide administrative privileges as a "quick fix" for those errors can turn a compromised application account into full control over all data.

This lesson in the **Security** chapter presents how to design **Role-Based Access Control (RBAC)** by **bucket → scope → collection** and by service (Data/KV, Query/SQL++, Index, Search, Analytics, administration). The running example is the order management application in the `SPRING_DATA_COUCHBASE` module, where we also learn document mapping, repositories, `CouchbaseTemplate`, indexes, TTL, CAS, transactions, and reactive APIs.

After this lesson, you will be able to:

- Distinguish **authentication** (verifying identity) from **authorization** (checking permissions) when using Couchbase.
- Interpret the meaning of roles assigned at the **bucket**, **scope**, or **collection** level, and the impact of permissions inherited through **groups**.
- Choose the right roles for **KV get/insert/replace/remove**, **SQL++ SELECT/INSERT/UPDATE/DELETE**, **indexes**, **scope/collection provisioning**, and other services.
- Create separate accounts for **application**, **migration/provisioning**, **observation**, and **administration**; avoid `Administrator` at runtime.
- Distinguish **Community Edition** limitations from **Enterprise Edition** and **Capella Basic/Advanced Access Credentials**.
- Verify **allow/deny** via the Web Console, REST API, and Java SDK using the exact granted user.
- Design the permission lifecycle: documenting, reviewing, rotating secrets, revoking, monitoring, and incident response.

> **Technical Context:** Examples use Couchbase Server supporting scopes/collections (7.0+), bucket `training`, scope `commerce` with collections `orders` and `sessions`. The role list and menu names depend on **Server version/edition or Capella plan**. Collection-specific roles in this lesson should only be applied on **Enterprise/Capella when the environment supports them**; do not assume they are always available on Community Edition.

## 1. What Problem Does RBAC Solve?

**Authentication** answers: "Who is calling Couchbase?" For example, user `orders-api` with a password stored in a secret manager.

**Authorization/RBAC** answers: "What operations is that identity allowed to perform, on which resources?" For example, `orders-api` has read/write permissions via KV on `training.commerce.orders`, can run `SELECT` via SQL++ on the same collection, but **cannot** delete the bucket, modify indexes, access `sessions`, or modify other users.

```mermaid
flowchart TD
    APP["Spring Boot / Java SDK Application"]
    AUTH["Authentication: user + secret / supported mechanism"]
    ROLES["Direct role assignments + via groups"]
    CHECK{"Does privilege match operation and resource?"}
    ALLOW["ALLOW: execute"]
    DENY["DENY: authorization error"]
    TARGET["training / commerce / orders"]
    APP --> AUTH --> ROLES --> CHECK
    CHECK -->|"Yes"| ALLOW --> TARGET
    CHECK -->|"No"| DENY
```

Two important points:

1. **A role is not a service name.** For example, having the Query Service enabled only makes the SQL++ endpoint exist; to run `SELECT` on `orders`, the user must still have the corresponding query permission. Conversely, granting `Query Select` does not automatically start the Query Service or build a secondary index.
2. **Roles are additive sets of granted permissions, not "deny"-precedence rules.** If a user has a broad role from a group, adding a narrow direct role **does not revoke** that broad permission. You must inspect the **effective combined permissions** from direct assignments and groups.

### 1.1. From Cluster to Document

```text
Cluster (unit of administration and authentication)
└── Bucket: training
    ├── Scope: _default
    │   └── Collection: _default
    └── Scope: commerce
        ├── Collection: orders
        │   ├── order::1001
        │   └── order::1002
        └── Collection: sessions
            └── session::abc
```

Data/query RBAC is assigned at one of the supported levels: bucket, scope, or collection. **Document key** (`order::1001`) is not a standard role-assignment level equivalent to a collection. Collection-level RBAC also **does not automatically** control individual JSON fields or individual rows within the same collection.

If authorization by **tenant, order owner, or record status** is needed within a shared collection, the application/API must still authenticate the caller, check tenant/ownership, and enforce query filter conditions; partitioning into separate collections/buckets can provide additional isolation but does not replace business-level checks.

Source: [Couchbase Server — Authorization](https://docs.couchbase.com/server/current/learn/security/authorization.html), [Roles](https://docs.couchbase.com/server/current/learn/security/roles.html), [Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html).

## 2. Understanding Permission Scopes

Take a `data_reader` (KV read) role as an example. In Couchbase Server Enterprise, the role syntax can be expressed as follows:

```text
data_reader[training]                    # All scopes/collections in bucket training
data_reader[training:commerce]           # Collections in scope commerce
data_reader[training:commerce:orders]    # Only collection orders
```

In the REST API, the part inside square brackets consists of **bucket:scope:collection**, separated by `:`. Components may be omitted depending on the role type and the resource levels it supports. **Not every scope pattern applies to every role**: for instance, `scope_admin` is granted at the bucket level; some administrative roles are cluster-wide.

### 2.1. Broader Scope Means More Access

| Scope | When Appropriate | Security Implications |
| --- | --- | --- |
| Cluster-wide | Administrative roles that truly need cluster-wide privileges | Large blast radius; do not grant to application APIs. |
| Bucket `training` | Service is allowed to use **all** data in the bucket | Can read/write other scopes/collections in the bucket as well. |
| Scope `training:commerce` | Service owns all collections in the commerce domain | Permissions may cover new collections added to the scope; review when expanding schema. |
| Collection `training:commerce:orders` | Service only needs to handle orders | Fits **least privilege** for functionally separated services. |

Selecting "All Buckets", "All Scopes", or "All Collections" in the UI can make the scope broader than intended, including for future resources created later. If you specify `orders`, double-check after saving that no wildcard or group-inherited permission grants access to `sessions`.

### 2.2. Avoid Confusing `_default` with `commerce`

A Spring Data entity annotated with `@Scope("commerce")` and `@Collection("orders")` cannot read a document at `training._default._default` just because `data_reader[training:commerce:orders]` was granted. Conversely, if a repository accidentally points to `_default`, you will see a permission error or missing data even though the roles on `commerce.orders` are completely valid.

**Distinguish three questions:** Does the target resource exist yet? Which resource is the SDK/repository targeting? Does the user have permission for that exact resource and operation?

## 3. Role Matrix by Protocol: KV vs. SQL++

This is the most critical point with Spring Data Couchbase: **Data Reader/Writer are permissions for the Key-Value protocol**, whereas **SQL++** statements check the corresponding Query permissions. Do not assume from the name `read/write` that it covers every access path.

| Operation | Example | Role Typically Needed in Enterprise | Notes |
| --- | --- | --- | --- |
| KV read by key | `collection.get(id)`, `exists(id)`, `findById(id)` | **Data Reader** (`data_reader`) | Scoped to the exact collection; does not imply `SELECT`. |
| KV write by key | `insert`, `upsert`, `replace`, `remove`, `save` | **Data Writer** (`data_writer`) | Does not imply read permission or SQL++ mutation. |
| KV read + write | Order CRUD service | `data_reader` **and** `data_writer` | Two complementary roles; `data_writer` does **not** include KV read. |
| SQL++ query | `SELECT`, derived query `findByStatus`, read `@Query` | **Query Select** (`query_select`) | Granted on **each collection read**; does not imply KV read. |
| SQL++ insert | `INSERT INTO ...` | **Query Insert** (`query_insert`) | Does not replace `data_writer` when the SDK calls KV. |
| SQL++ update | `UPDATE ...` | **Query Update** (`query_update`) | Statements may require extra permissions depending on content, such as accessing secondary collections. |
| SQL++ delete | `DELETE FROM ...` | **Query Delete** (`query_delete`) | Different from KV `collection.remove`. |
| SQL++ upsert | `UPSERT INTO ...` | Combination of **Query Insert + Query Update** as required by the statement | Verify actual permissions against the Server/statement used. |
| SQL++ multi-collection read | `JOIN`, subquery, CTE accessing multiple keyspaces | `query_select` on **each collection** queried | Not just on the outermost `FROM` source collection. |
| Create/drop index | `CREATE INDEX`, `DROP INDEX` | **Query Manage Index** (`query_manage_index`) | Intended for migration/provisioning, not the API account. |
| List indexes/catalog | `system:indexes` or index stats | **Query System Catalog** (`query_system_catalog`) / **Query List Index** (`query_list_index`) depending on API | Catalog/stats permissions do not grant creating indexes or reading data. |
| Create/drop scope/collection | Schema provisioning | **Manage Scopes** (`scope_admin`) on bucket | Does not allow reading/writing documents; not needed for normal API runtime. |
| Modify bucket | Quota, settings, delete bucket | **Bucket Admin** (`bucket_admin`) or appropriate admin role | Bucket-wide impact; keep separate from application. |
| Manage users/roles | Create and modify user permissions | Appropriate user/security admin role | Only for authorized operators/automation; never grant to `orders-api`. |

**Clear distinction example:** An account with only `data_reader[training:commerce:orders]` can read a document via `collection.get("order::1001")`, yet the SQL++ query `SELECT * FROM training.commerce.orders` is still denied due to missing `query_select`. An account with only `query_select` can run `SELECT`, yet SDK `collection.get` is **not implicitly** allowed.

### 3.1. Query Service and Index Service Have Different Roles

A common sequence of operations looks like:

```sql
-- Using a provisioning account with index DDL permissions.
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);

-- Using an application account with Query Select on orders.
SELECT META(o).id AS docId, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

The account running `SELECT` **does not need** `query_manage_index` just because the query uses an index. The indexer/provisioning account does not need cluster-wide privileges if index management roles suffice. An online index **does not** substitute for Query Select; a user with Query Select **does not** automatically have permission to create indexes.

Starting in **Couchbase Server 7.6+**, some SQL++ queries can use a **sequential scan** when no suitable index exists. This requires the **Query Use Sequential Scans** (`query_use_sequential_scans`) role in addition to the corresponding query permissions, unless covered by broader administrative roles. Do not treat sequential scans as a substitute for indexes on large workloads; nor should you grant this role "just in case" in production without a real use case and cost controls.

### 3.2. Query Workbench Is Not the Yardstick for SDK SQL++ Permissions

Role documentation states that `query_select` allows executing `SELECT` statements, yet **does not grant access to Query Workbench** in the Web Console. The fact that an app user cannot open Query Workbench **does not prove** that SDK `cluster.query(...)` lacks Query Select permission. Testing the query using that exact user **via the SDK or Query endpoint** is the appropriate method.

Conversely, an admin opening Query Workbench and running `SELECT` successfully **does not prove** the permissions of the `orders-api` account. The two identities have different roles.

Source: [Couchbase Server — Data Roles, Query & Index Roles](https://docs.couchbase.com/server/current/learn/security/roles.html).

## 4. Other Services Also Have Their Own RBAC

Couchbase is not just KV and SQL++. When a system adds services, the permission matrix must be extended **according to the exact APIs used**:

| Service/Feature | Typical Role or Permission Group | Grant by Default for Spring Data CRUD? |
| --- | --- | --- |
| **Data (KV)** | `data_reader`, `data_writer` | Grant only the operations actually needed. |
| **Query (SQL++)** | `query_select`, `query_insert`, `query_update`, `query_delete` | Only when querying/mutating via SQL++. |
| **Index** | `query_manage_index`, `query_list_index` | Normally **do not grant index management** to runtime. |
| **Search Service** | Searcher/index roles such as `fts_searcher` depending on edition | Only if the app executes Search APIs. |
| **Analytics Service** | Appropriate Analytics Reader/Manager roles | Not needed for regular KV/SQL++ repositories. |
| **Eventing Service** | Eventing roles to deploy/operate functions | For function operators, not default for APIs. |
| **DCP/stream** | `data_dcp_reader` | Only for programs that need to read data change streams. |
| **Backup/restore** | Appropriate backup/restore roles | Assign to ops tooling, not transactional apps. |
| **XDCR** | Replication management/operations roles | Only when operating cross-cluster replication. |
| **Server Administration** | `admin`, `cluster_admin`, `bucket_admin`, user/security roles | Do not grant indiscriminately; enforce separation of duties. |

The roles in the table are **example permission groups**; exact names and scopes may vary by version/edition/Capella. Always check the **actual role list of the cluster** before deciding.

### 4.1. Be Careful with Roles That Expand the Attack Surface

The **Query CURL Access** (`query_external_access`) role allows SQL++ statements to invoke the `CURL` function to make HTTP requests to networks reachable by the Query Service. This is a powerful privilege that can interact with internal systems over the cluster's network. **Do not grant it to `orders-api` just to run an ordinary `SELECT`**; require a threat model and network allowlist if there is a genuine need.

Roles like `admin`, `cluster_admin`, `bucket_admin`, `scope_admin`, and `query_manage_index` also have broad blast radii or schema-altering powers. Do not bundle "every role that looks related" into a single account.

## 5. Designing Least Privilege for an Order System

Suppose an Enterprise cluster has:

```text
training
└── commerce
    ├── orders
    └── sessions
```

The application has four components:

- **`orders-api`:** CRUD via KV on `orders` and `findByStatus` queries via SQL++.
- **`session-api`:** manages sessions via KV only on `sessions`, using TTL on writes.
- **`orders-readonly`:** runs `SELECT` reports on `orders` without write access.
- **`orders-migrator`:** provisions scopes/collections/indexes via a pipeline.

Suggested role matrix in **Couchbase Server Enterprise**:

| Identity | Minimum Initial Roles | Not Needed |
| --- | --- | --- |
| `orders-api` | `data_reader[training:commerce:orders]`, `data_writer[training:commerce:orders]`, `query_select[training:commerce:orders]` | `admin`, `bucket_admin`, `scope_admin`, `query_manage_index`. |
| `session-api` | `data_reader[training:commerce:sessions]`, `data_writer[training:commerce:sessions]` | SQL++ if KV-only; any roles on `orders`. |
| `orders-readonly` | `query_select[training:commerce:orders]` | KV write, SQL++ mutation, index DDL. |
| `orders-migrator` | `scope_admin[training]` when managing collections; `query_manage_index[training:commerce:orders]` to manage GSI | Usually does not need Full Admin or permission to read all data. |

**Adjust based on actual operations:** If `orders-api` only uses `save`/`findById` with no queries, drop `query_select`. If SQL++ `UPDATE` or `DELETE` is run from a template or migration, the corresponding Query mutation role is required; **Data Writer is not enough**. If `orders-readonly` also calls `collection.get`, add Data Reader. For a SQL++ JOIN to `customers`, grant Query Select on the joined collection as needed.

### 5.1. Why Separating Identities Matters More Than Separating Java Classes

Two `@Repository` interfaces in the same process sharing **the same `Cluster` and the same user** have identical data permissions, even if they live in different Java packages. `@Scope` and `@Collection` annotations determine the **access target**, not a security boundary between beans. To truly separate permissions, you must **separate credentials/clients/service runtimes** architecturally, or accept that a single process holds the union of permissions of all repositories sharing that credential.

### 5.2. Direct and Group Permissions Are Additive

If `orders-api` directly holds three roles restricted to `orders` while simultaneously belonging to the `commerce-writers` group with `data_writer[training:commerce]`, the user can effectively write to `sessions`. **Negative tests must catch this scenario.**

```text
orders-api
  ├── direct: data_reader[training:commerce:orders]
  ├── direct: data_writer[training:commerce:orders]
  ├── direct: query_select[training:commerce:orders]
  └── group: commerce-writers
         └── data_writer[training:commerce]   <-- PRIVILEGE EXPANSION
```

Good practice is to review **roles, groups, external_groups, and origins** together. Do not read only the direct roles table and conclude that a user only has access to `orders`.

Source: [Manage Users, Groups, and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html), [Understanding Authentication and Authorization](https://docs.couchbase.com/server/current/learn/security/authentication-overview.html).

## 6. Couchbase Server Enterprise: Creating a User via Web Console

This section applies to **Couchbase Server Enterprise Edition** supporting collection-level roles. Prepare a lab/staging cluster with bucket `training`, scope `commerce`, and collections `orders`, `sessions`. You need user management permissions to perform provisioning; the runtime user does not exist prior to this step.

### 6.1. Configuration Procedure

1. Log into the Web Console of an **authorized cluster** using an admin/provisioning account, not the `orders-api` app account.
2. Open **Security → Users & Groups → Users → Add User** (button labels may vary by version).
3. Select **Local user** if using internal authentication, enter `orders-api` and a strong password generated from a secret manager. For systems using an external domain/LDAP, follow the corresponding workflow instead of setting a local password.
4. Under **Data**, select **Data Reader**. Set **Bucket = training**, **Scope = commerce**, **Collection = orders**. Repeat for **Data Writer** with the same scope.
5. Under **Query & Index**, select **Query Select** on **exact `training.commerce.orders`**. Do not add query mutation or index management permissions if the API does not use them.
6. Inspect the selected roles carefully: ensure there are no **All Buckets**, **All Scopes**, **All Collections**, or other roles expanding the scope.
7. Check the **Groups** tab; ensure no group with `bucket_admin`, `data_writer[training]`, or `admin` is accidentally inherited.
8. Click Save/Add User. Keep username and secret out of source code and inject them into runtime configuration exclusively for `orders-api`.
9. **Authenticate/connect as `orders-api` itself** from the Java SDK to verify real operations; do not use the Web Console admin to verify on behalf of the app user.

**PASS criteria:** The runtime user can perform KV read/write and SQL++ SELECT on `orders`, **cannot** read/write `sessions`, and **cannot** create/drop indexes or manage users.

### 6.2. Inspecting Existing Roles via REST API

On a **local lab self-managed Couchbase Server** whose admin port is published on loopback `127.0.0.1:8091`, you can use **read-only** commands:

```bash
# View the list of roles reported as supported by the exact Server/edition.
# curl --user Administrator will prompt for a password.
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/roles

# View users and effective roles (requires appropriate admin permissions).
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/users

# If needed, view groups and roles assigned to groups.
curl --fail --show-error --user Administrator \
  http://127.0.0.1:8091/settings/rbac/groups
```

**On Windows PowerShell 5.1**, use `curl.exe` to avoid the `curl` alias pointing to `Invoke-WebRequest`. In TLS/remote environments, use **HTTPS/18091** with a valid CA; never send admin REST traffic over public HTTP or use `-k` to bypass certificate verification.

The `/settings/rbac/users` response may contain fields similar to:

```json
{
  "id": "orders-api",
  "domain": "local",
  "roles": [
    {
      "role": "data_reader",
      "bucket_name": "training",
      "scope_name": "commerce",
      "collection_name": "orders",
      "origins": [{"type": "user"}]
    },
    {
      "role": "data_writer",
      "bucket_name": "training",
      "scope_name": "commerce",
      "collection_name": "orders",
      "origins": [{"type": "user"}]
    },
    {
      "role": "query_select",
      "bucket_name": "training",
      "scope_name": "commerce",
      "collection_name": "orders",
      "origins": [{"type": "user"}]
    }
  ],
  "groups": [],
  "external_groups": []
}
```

This is an **illustrative JSON snippet**, not output read from a live cluster. When analyzing it, check `bucket_name`/`scope_name`/`collection_name` and `origins`. An origin from a group indicates an inherited permission, which requires tracing back to that group to evaluate the effective scope. `GET /settings/rbac/roles` helps confirm which roles the edition allows assigning; a role missing from the list or unavailable in the UI is a signal to check compatibility, not a reason to "turn on admin mode for everything".

### 6.3. Should Users Be Created via REST?

Couchbase Server supports creating/updating users via:

```text
PUT /settings/rbac/users/local/<username>
Content-Type: application/x-www-form-urlencoded

roles=data_reader[training:commerce:orders],data_writer[training:commerce:orders],query_select[training:commerce:orders]
password=<secret>
```

This is a **request structure template**, not a ready-to-run command. Avoid typing passwords into `curl -d "password=..."` on shared terminals: secrets can be saved in shell history, command-line/process listings, or CI logs. For provisioning automation, use a secret store and a secure secret-passing mechanism appropriate to the environment (such as a short-lived protected config/secret file), use TLS, and verify the exact endpoint.

**Especially when UPDATING a user:** the `PUT` API can **overwrite** roles/groups you omit from the payload, causing the user to lose permissions or receive unintended ones. Read the current state, review the full payload, and verify after updating. Never replay a sample `orders-api` user onto a non-lab cluster.

When you only need to **rotate a password while keeping roles intact**, Couchbase Server 7.1.1+ supports `PATCH` on the appropriate user endpoint; still verify policies and the running Server version. Password changes must be coordinated with runtime secret updates and zero-downtime rollouts.

Source: [Couchbase Server — Manage Users, Groups and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html), [RBAC REST API](https://docs.couchbase.com/server/current/rest-api/rbac.html), [Authorization API](https://docs.couchbase.com/server/current/rest-api/rest-authorization.html).

## 7. Community Edition Limitations: Do Not Copy the Enterprise Matrix

Current Couchbase Server RBAC documentation explicitly states: **Community Edition only allows assigning** three roles:

```text
admin
ro_admin
bucket_full_access
```

This is an important limitation for Docker Community labs. You **cannot** use CE to demonstrate **collection-level least privilege** using `data_reader`, `data_writer`, and `query_select` like Enterprise, even though the `bucket/scope/collection` hierarchy exists. CE also limits the number of local users (currently **20** per official documentation).

The `bucket_full_access` role (the UI may call it **Application Access**) allows KV read/write within the granted **bucket**; it **does not** allow SQL++ `SELECT`. This role is **deprecated**, and documentation recommends using data/query roles instead in environments that support them.

### 7.1. Appropriate Learning Approach on a Community Lab

| Learning Objective | Safe Approach | What Not to Misinterpret |
| --- | --- | --- |
| KV `get`/`insert`/`remove` in `training` | One local user `kv-lab` granted `bucket_full_access[training]` on a **single lab bucket** | Do not treat this as collection-level RBAC or a production setup. |
| Testing `data_reader`/`data_writer` on `orders` vs `sessions` | Switch to Enterprise or Capella supporting granular roles | Cannot be simulated by splitting repositories under the same `bucket_full_access`. |
| SQL++ Query Workbench lab | Use an admin account **strictly for UI lab exercises** | Never embed `Administrator` into Spring Boot runtime. |
| SQL++ SELECT with dedicated user, testing `query_select` role | Use an Enterprise/Capella environment with the appropriate plan/roles | `bucket_full_access` does not implicitly grant SQL++. |

**Do not grant `admin` to the app** just so derived repository queries run in CE. For granular permission test suites, record the result as `NOT SUPPORTED BY EDITION` or `NOT RUN` and execute the suite on a supported environment. This is an environment limitation, not a failed permission assertion.

## 8. Capella: Basic/Advanced Cluster Access Differs from Console Account Roles

On **Couchbase Capella Operational**, organization/project login accounts (organization/project roles) manage services, while applications access data using **Cluster Access Credentials**. These two permission systems serve different purposes.

From the Capella Console, open the target environment's cluster → **Settings → Access Control** or **Cluster Access** depending on the UI version → **Create Access**:

1. Create a dedicated credential name and strong password for `orders-api`; do not use a Capella administrator's login.
2. Choose the credential type as needed:
   - **Basic Access Credentials**: uses predefined **Read**, **Write**, or **Read/Write** levels, selecting bucket → scope → collection, supported on Capella plans per current documentation.
   - **Advanced Access Credentials**: selects granular roles/privileges or creates custom roles to restrict specific operations like Query Select, available on **paid plans** per current documentation.
3. Avoid selecting **All Buckets / All Scopes / All Collections** when the API only uses `orders`.
4. If you need strict separation between KV and SQL++, or separate index management permissions, use **Advanced** if the plan allows; verify the actual privileges available and test SDK queries after saving.
5. Store credentials in a secret manager and provision them to the right application runtime; do not share staging credentials with production.
6. Run **allow and deny** tests using the newly created user; Basic Read/Write in the UI should not be mechanically equated to every SQL++/index role of self-managed Server.

**Basic does grant resource-scoped permissions**, but as **predefined permission sets**; Advanced is designed for finer-grained least privilege and reusable roles. Availability of Advanced depends on the subscription plan. Do not copy **self-managed Server** `/settings/rbac/users/local/...` REST syntax to the Capella Management API: Capella has its own credential management endpoints and mechanisms.

### 8.1. RBAC Does Not Replace IP Allowlist/TLS

Even when credentials have the right roles, a Capella public endpoint still requires:

- The **connection string** provided under **Connect → SDK**, typically starting with `couchbases://`.
- **Allowed IP Addresses** for the **public egress/NAT IP** of the application host; wait for the rule to become active.
- Valid **DNS SRV**, routing, outbound network/ports, and **TLS trust chain**.
- Separate credentials and network policies for staging and production.

If TCP/TLS cannot reach the cluster, that is a **connection** error, not a 403 from RBAC. Never leave `0.0.0.0/0` open long-term or disable certificate verification just to "test roles".

Source: [Capella — Cluster Access and Roles](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html), [Manage Cluster Access Credentials](https://docs.couchbase.com/cloud/clusters/manage-database-users.html), [Capella — Connect](https://docs.couchbase.com/cloud/get-started/connect.html), [Allowed IP Addresses](https://docs.couchbase.com/cloud/clusters/allow-ip-address.html).

## 9. Applying RBAC in Spring Boot and Spring Data Couchbase

### 9.1. Never Put Admin Accounts in Application Configuration

With a compatible Spring Boot BOM:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
```

In `application.yml`:

```yaml
spring:
  couchbase:
    connection-string: ${CB_CONNECTION_STRING}
    username: ${CB_USERNAME}
    password: ${CB_PASSWORD}
  data:
    couchbase:
      bucket-name: ${CB_BUCKET_NAME:training}
```

For example, a **local Enterprise** environment can set `CB_USERNAME=orders-api`, `CB_BUCKET_NAME=training`, and `CB_CONNECTION_STRING=couchbase://127.0.0.1`. **Never put `CB_PASSWORD` in Git, container images, or logs**; staging/prod should use a secret manager and `couchbases://` when connecting over TLS such as Capella.

`spring.data.couchbase.bucket-name` specifies the bucket; it **does not grant permissions** to that user and does not select a scope/collection by itself. Server-side permission checks are based on the actual operation target.

### 9.2. Illustrative Entity and Repository

```java
package com.example.orders;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("commerce")
@Collection("orders")
public class Order {
    @Id
    private String id;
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

Dedicated repository:

```java
package com.example.orders;

import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface OrderRepository
        extends CouchbaseRepository<Order, String> {
    List<Order> findByStatus(String status);
}
```

| Application Method | Typical Protocol | Roles to Check |
| --- | --- | --- |
| `repository.findById("order::1001")` | KV by key | `data_reader[training:commerce:orders]` |
| `repository.save(new Order(...))` | KV mutation | `data_writer[training:commerce:orders]` and relevant read permissions if the underlying method needs them |
| `repository.deleteById(id)` | KV mutation | `data_writer[training:commerce:orders]` |
| `repository.findByStatus("NEW")` | SQL++ SELECT | `query_select[training:commerce:orders]` + Query Service/index |
| `CouchbaseTemplate` and `ReactiveCouchbaseTemplate` | Depends on whether KV or SQL++ API is called | Based on the actual operation, not the class name |

**Spring Data metadata note:** derived repository queries may add entity type filters (such as `_class`). If a query returns empty results without an authorization denied error, check mapping, indexes, scan consistency, and whether documents were created via the repository; do not escalate to admin privileges to fix a metadata issue.

### 9.3. Queries Allowed, Index Administration Denied

`orders-api` granted `query_select` on `orders` can run:

```sql
SELECT META(o).id AS documentId, o.status
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW";
```

But cannot run:

```sql
CREATE INDEX idx_unapproved
ON `training`.`commerce`.`orders`(status);
```

This DDL statement is solely to **illustrate an operation that must be denied**; **do not run `CREATE INDEX` or `DROP INDEX`** on a shared practice cluster just to test roles. On a runtime account without `query_manage_index`, the system must deny the permission. If the DDL succeeds in an isolated lab, mark it as a **security FAIL** and hunt down overly broad direct or group-inherited roles instead of treating it as a convenience.

### 9.4. Reactive Does Not Change Security Boundaries

`ReactiveCouchbaseRepository`, reactive `CouchbaseTemplate`, and the Java SDK reactive API do not introduce a new set of roles called "Reactive". If a reactive pipeline calls KV `get`, it needs Data Reader; if it calls `SELECT`, it needs Query Select. `Mono`/`Flux` are merely client-side asynchronous stream abstractions.

Do not confuse "a query runs asynchronously" with being authorized to access another service's data. Permission sets must be tested even when requests run concurrently, time out, retry, or execute queries across multiple keyspaces.

## 10. RBAC in TTL, CAS, and Transactions

Several advanced features still rely on permissions for the **underlying data operation type**, while introducing additional resources or conditions to account for.

### 10.1. TTL and CAS Do Not Require a "TTL Role" or "CAS Role"

- **Document TTL:** an application calling KV insert/upsert/replace with an expiry option needs KV write permission on the target collection. Configuring the **Max TTL policy of a bucket/collection** is a resource administration operation, outside the privileges of a user with only `data_writer`.
- **CAS:** reading a document/metadata to obtain CAS requires the corresponding read permission; replace/remove with CAS is a mutation requiring write permission. CAS detects optimistic concurrency conflicts; it **does not replace RBAC**.
- **`@Version` in Spring Data:** mapping may use CAS for optimistic locking, yet roles still depend on the KV/SQL++ operations the framework actually executes.

Therefore, an `orders-api` user with only KV permissions on `orders` can still use document-level TTL/CAS properly **without** needing `bucket_admin`. If a service must alter bucket/collection TTL policies, do so through a migration/provisioning account.

### 10.2. Transactions: Permissions Across All Involved Collections

A Couchbase transaction can touch multiple documents, collections, scopes, and buckets. For **KV operations in a transaction**, the user needs appropriate Data roles on the collections read/written; for **Query statements in a transaction**, the corresponding Query roles are required.

**An easily missed subtlety:** once a transaction executes a SQL++ query and switches into **query mode**, **subsequent** KV operations in that transaction execute under **query permissions**. Mismatched Data and Query permissions can cause failures that only appear in mixed KV + SQL++ transactions.

Transactions also use **Active Transaction Records (ATR)** and metadata in a collection. By default, metadata is stored in `_default._default` of the bucket containing the first mutated document; the SDK can configure a **custom metadata collection**. If a team locks down collection-level roles, you must verify **permissions on the actual metadata collection** and configure transaction/cleanup accordingly. Do not grant broad `data_writer[training]` to every user just to avoid finding the root cause.

```mermaid
flowchart TD
    TX["orders-api Transaction"]
    O["KV/SQL++ on commerce.orders"]
    P["KV/SQL++ on commerce.payments"]
    M["ATR / metadata collection"]
    TX --> O
    TX --> P
    TX --> M
    R["RBAC must hold for each operation, each collection"]
    R --> O
    R --> P
    R --> M
```

### 10.3. Gates Beyond RBAC

**Having sufficient permissions does not guarantee a transaction will succeed.** You still need Server/SDK support, viable topology/replica/durability, NTP/time sync, adequate resources, and acceptable latency. A single-node / replica-0 lab does not represent HA. When a transaction fails, separate authorization errors from `DurabilityImpossibleException`, timeouts, or CAS conflicts.

Source: [Couchbase Server — Transactions and Permissions](https://docs.couchbase.com/server/current/learn/data/transactions.html), [Couchbase Java SDK — Transactions](https://docs.couchbase.com/java-sdk/current/concept-docs/transactions.html).

## 11. Verifying Permissions with Allow/Deny Tests

After assigning roles, do not stop at reading the role list or checking the connection string. Use **`orders-api` itself** and contrast operations that should be allowed against operations that **must be denied**. Run negative tests on an **isolated staging/lab** with known seed data.

### 11.1. Test Fixture Dataset

A provisioner/admin creates several fixture documents:

```text
training.commerce.orders:
    key: order::rbac-1001
    JSON: {"type":"order","status":"NEW","total":150000}

training.commerce.sessions:
    key: session::rbac-1001
    JSON: {"type":"session","state":"ACTIVE"}
```

To test attribute queries, the provisioning account creates the secondary index `idx_orders_status` on `orders` and waits for it to come online. Do not let `orders-api` auto-create indexes at application startup.

### 11.2. Explicit Expectation Matrix

| # | Test with `orders-api` | Expected | Evidence |
| --- | --- | --- | --- |
| T1 | KV `get("order::rbac-1001")` on `orders` | **ALLOW** | Returns JSON body and CAS. |
| T2 | KV insert a random test key on `orders`, read back, and clean up | **ALLOW** | Insert/get/remove succeed; no other keys touched. |
| T3 | SQL++ `SELECT` on `orders` | **ALLOW** | Returns one row with matching ID when Query Service/RBAC/index align. |
| T4 | KV `get("session::rbac-1001")` on `sessions` | **DENY** | Authorization error, **not** `DocumentNotFound`. |
| T5 | SQL++ `SELECT` on `sessions` | **DENY** | Query denied by collection permissions. |
| T6 | SQL++ `UPDATE/DELETE` on `orders` (runtime only has Query Select) | **DENY** | No mutation performed; test on dedicated fixture. |
| T7 | `CREATE INDEX` or schema modification | **DENY** | Runtime is not granted DDL. |
| T8 | Call user/role admin REST API | **DENY** | Runtime has no security management privileges. |

**Evaluating a negative test:** If T4 receives `DocumentNotFoundException`, the test **has not proved** RBAC denied access; the key may be missing or the collection wrong. If T5 returns **0 rows** instead of authorization denied, that also does not prove missing permissions: the query filter might simply match nothing. Prepare fixtures via admin, verify they exist, run with the target credentials, and assert the **exception/error type**.

**Safety constraint:** T6/T7/T8 can be destructive statements if accidentally executed as admin or an overly privileged user. In this lesson, they are **design test cases**; never run `DROP INDEX`/`DROP COLLECTION` or `DELETE` against a shared cluster. Automated negative tests must use isolated resources, reversible operations, and verify identity beforehand.

### 11.3. Java SDK: Key-Based Read Smoke Test (Read-Only)

The snippet below assumes the application already has a Spring Boot-managed `com.couchbase.client.java.Cluster cluster`. Use **`CB_USERNAME=orders-api`** in an appropriate Enterprise/Capella environment:

```java
var bucket = cluster.bucket("training");
bucket.waitUntilReady(java.time.Duration.ofSeconds(30));

var orders = bucket.scope("commerce").collection("orders");
var result = orders.get("order::rbac-1001");

System.out.println("KV ALLOW: status=" +
    result.contentAsObject().getString("status"));
```

If the document does not exist yet, that is a fixture error, not an authorization error. When testing RBAC, use exact IDs and pre-seed under a provisioning account. **Do not log full bodies** if real documents contain PII or secrets.

### 11.4. Java SDK: `SELECT` Using the Runtime User

This snippet is **independent of the previous block**, placed inside a method that already has `cluster`:

```java
var result = cluster.query(
    "SELECT META(o).id AS docId, o.status " +
    "FROM `training`.`commerce`.`orders` AS o " +
    "USE KEYS $id",
    com.couchbase.client.java.query.QueryOptions.queryOptions()
        .parameters(
            com.couchbase.client.java.json.JsonObject.create()
                .put("id", "order::rbac-1001")
        )
);

var rows = result.rowsAsObject();
if (rows.size() != 1) {
    throw new IllegalStateException("SQL++ role/fixture smoke failed");
}
System.out.println("SQL++ ALLOW: " + rows.get(0).getString("docId"));
```

`USE KEYS` helps test **Query Service + Query Select** without depending on a secondary index. Once it passes, separately test `WHERE o.status = "NEW"`, indexes, and query plans for derived repository queries. **Do not confuse a query succeeding as admin with a query succeeding as `orders-api`.**

### 11.5. Verifying Restricted Permissions on Another Collection

Use only the pre-seeded fixture `session::rbac-1001`, executed from the `orders-api` account:

```java
var sessions = bucket.scope("commerce").collection("sessions");

// EXPECTED: authorization failure, not returning data.
// Only run in an isolated integration test using orders-api.
sessions.get("session::rbac-1001");
```

Because the code above is **expected to throw an exception**, do not place it as a production application startup hook. In JUnit, assertions must distinguish **authorization** errors from timeouts, network failures, wrong keyspaces, or missing documents; any wrong error type must make the test **FAIL/INCONCLUSIVE**, never treating every exception as "properly DENIED".

### 11.6. Permission-Check API and Its Limitations

For self-managed Server, REST provides `POST /pools/default/checkPermissions` to test a **permission specification** for the **currently authenticated user**. It is useful when you know the exact permission syntax to inspect, but should not replace Java SDK tests across all use cases. A `true` permission result at a given resource/level does not prove that a Spring Data method, index, or transaction will succeed.

On Capella, use Capella's credential/role verification APIs and tools; do not assume every Server admin REST endpoint is exposed identically.

## 12. Distinguishing RBAC Errors from Non-Permission Errors

| Symptom | Possible Cause | Investigation Step |
| --- | --- | --- |
| SDK reports authentication failure | Wrong username/password, locked user, wrong authentication domain/stale secret | Verify identity and secret; do not grant extra roles before authentication succeeds. |
| SDK KV `get` gets access denied | Missing `data_reader` on collection, or app targets wrong scope/collection | Check target keyspace, direct/group roles, and `get` with the app user. |
| KV `get` PASSES but `save` FAILS permission | Has Data Reader but lacks Data Writer | Add write role **only on the required collection**. |
| KV read/write PASSES but `findByStatus` gets 403 | Missing `query_select` or query touches another collection | Inspect framework-generated SQL++ and Query Select roles across all keyspaces. |
| `SELECT` PASSES but SQL++ `UPSERT` FAILS | Query Select is not equivalent to Query Insert/Update | Grant Query mutation roles if SQL++ UPSERT is genuinely used. |
| Runtime index creation fails | Lacks `query_manage_index` | This may be **by design**; indexes are managed by provisioning jobs. |
| `system:indexes` returns 403 | Missing catalog/stats role; does not mean indexes are broken | Use a monitoring/provisioning user or Indexes UI with dedicated permissions. |
| Query Workbench denied while SDK SELECT works | `query_select` does not grant Workbench access | This is not necessarily a query permission error. |
| SDK `get` returns `DocumentNotFound` | Key missing, expired, or mapped to wrong collection | Check ID/TTL/collection first; do not assume 403. |
| Query reports missing index/no plan | Query/Index Service, GSI not online, version/scan policy | Check Indexes and `EXPLAIN`; do not solve with an admin role. |
| Connection times out before 403 | DNS, firewall, TLS, alternate addresses, service down or overloaded | Check network/service; permissions are only evaluated once the request arrives. |
| Transaction KV PASSES then fails after SQL++ | Switched to query mode, missing Query roles, insufficient permissions on metadata collection | Audit every operation/collection, ATR config, and SDK version. |
| Negative test on `sessions` unexpectedly ALLOWS | Broad group/bucket-wide role or accidentally using admin credential | Inspect `origins`/groups, verify exact identity/cluster, **revoke excess roles**. |
| Community cannot select `query_select` | Edition limitation, not a role typo | Check `/settings/rbac/roles`; test on an appropriate Enterprise/Capella environment. |

Standard diagnostic workflow:

1. **Who?** Identify the running username/credential, cluster/endpoint, and auth domain.
2. **Touching what?** Read the actual bucket/scope/collection, query plan, or statement.
3. **Doing what?** Distinguish KV, SQL++ DML, index DDL, Search, Analytics, or administration.
4. **What permissions exist?** List direct roles, inherited groups, and wildcards; check edition/plan.
5. **Right test?** Test allow/deny on dedicated fixtures; separate authorization from network/index/fixture errors.
6. **Minimal fix:** Add only the required role and scope, then re-run both positive and negative tests.

## 13. Account and Permission Operational Lifecycle

### 13.1. Aligning Identities with Responsibilities

| Account | Lifecycle | Roles to Avoid |
| --- | --- | --- |
| `orders-api-prod` | Persistent at runtime, dedicated production secret | Admin, user/index/schema management, unnecessary bucket-wide reads. |
| `orders-api-staging` | Staging runtime | Production access; sharing credentials with prod. |
| `orders-migrator` | Active only during deploy/migration windows | Becoming a service API runtime credential. |
| `security-provisioner` | Authorized user/role management tooling | Sharing keys with business applications. |
| `observer` | Monitoring/operations within required scope | Data Writer, Query mutation, Admin if only stats are needed. |

**Separation of duties:** Whoever manages indexes does not need permission to alter users; whoever manages users does not necessarily need to read data. Automation must leave an audit trail and hold only enough permissions for its assigned tasks.

### 13.2. Using Groups for Repeated Permissions Without Permission Creep

Groups are useful when multiple services/users share the same role assignment. However:

- Review group membership before adding a new account.
- Document **effective** permissions, not just direct permissions.
- Avoid an "all-developers-admin" group in any environment.
- With external users and LDAP group mapping, assess the impact of group changes coming from external identity systems.
- When offboarding or changing duties, revoke both **membership** and direct roles, not just one grant path.

### 13.3. Secrets, TLS, and Rotation

RBAC governs permissions **after authentication**. It does not protect against leaked passwords, missing TLS, or overly open networks:

- Generate **strong, per-environment and per-service passwords**; store them in a secret manager, never hardcoded in Java/YAML/CI logs.
- Use TLS when connecting across untrusted networks; Capella uses `couchbases://` with a valid trust chain.
- If a secret is suspected compromised, **rotate the credential**, update affected workloads, and monitor login errors and audit events; do not merely edit a Git file and assume the old secret is invalidated.
- Never embed username/password in connection URIs, send passwords over chat/logs, or dump full Docker Compose configs into broadly readable logs.
- When changing permissions or revoking a user, account for **already-open SDK connections**, re-authentication caches/cycles, and rollout procedures. Verify actual behavior with tests; do not assume every session terminates instantaneously.

### 13.4. Auditing and Production Permissions

In environments supporting auditing:

1. Enable/configure appropriate security events per organizational policy and edition.
2. Record **who changed a user/role**, when, from which source, and the ticket/approval reason.
3. Monitor spikes in 403s, authentication failures, role updates, or unexpected admin grants.
4. Periodically review user/service account permissions, especially broad scope/bucket roles or DDL privileges.
5. When adding a new collection/tenant, review whether wildcard roles from a bucket/scope accidentally cover the new resource.

Never log raw documents containing private data just to investigate RBAC. Use request IDs, timestamps, service identities, keyspaces, and redacted error codes; retain logs per data security policy.

## 14. Scenario Exercises and Solutions

### Exercise 1 — Designing Permissions for a CRUD Repository

`orders-api` executes `findById`, `save`, `deleteById`, and `findByStatus` on `training.commerce.orders`. The service uses no SQL++ DML, creates no indexes, and does not access `sessions`. Choose the roles for an Enterprise environment.

**Suggested solution:** Grant `data_reader[training:commerce:orders]`, `data_writer[training:commerce:orders]`, and `query_select[training:commerce:orders]`. Do not grant `query_insert`/`query_update`/`query_delete` because current writes are KV; do not grant `query_manage_index` because indexes are provisioned by another role. Verify whether the actual queries Spring Data generates access only `orders`.

### Exercise 2 — Why Is Data Writer Not Enough?

A user has `data_writer[training:commerce:orders]`, succeeds with `collection.upsert`, yet SQL++ `UPSERT INTO` is denied. Is this a Couchbase bug?

**Suggested solution:** No. KV Data Writer is not equivalent to SQL++ mutation permissions. If the app genuinely requires SQL++ UPSERT, verify Query Insert/Update and any extra privileges required by the statement. If not needed, keep KV writes and avoid expanding privileges just to make a demo statement work.

### Exercise 3 — Scope-Level Permissions Leaking Access

`orders-api` has direct roles at the `orders` level yet occasionally still reads/writes `sessions`. REST shows the user belongs to the `commerce-writers` group. What could be happening?

**Suggested solution:** The group may grant a broader role, such as `data_writer[training:commerce]` or `data_reader[training]`. Couchbase adds direct and group permissions together; adding a narrow direct role **does not cancel** a broad permission. Inspect `origins`, `groups`, and group roles; remove unnecessary grants and re-run both positive and negative tests.

### Exercise 4 — Community Edition Role Limitations

In Docker Community, the Web Console lacks `query_select[training:commerce:orders]`. A learner plans to assign `admin` to the Spring Boot account so `findByStatus` runs. Evaluate this choice.

**Suggested solution:** Do not grant admin to runtime. Per current documentation, Community only assigns `admin`, `ro_admin`, and `bucket_full_access`; the last one is legacy/deprecated, granting bucket-level KV access but not SQL++ SELECT. Only use CE for KV labs with a `bucket_full_access[training]` account when appropriate; switch to an Enterprise/Capella environment with suitable roles to test collection-level least privilege and derived repository queries.

### Exercise 5 — Index Is Online Yet `SELECT` Gets 403

An administrator created `idx_orders_status` and the index status is online, yet `orders-api` cannot run `findByStatus("NEW")`. Should `query_manage_index` be added?

**Suggested solution:** No. `query_manage_index` grants DDL management; an application running read queries needs **Query Select** on the exact keyspace. Check `query_select` on `orders`, the generated SQL++ statement, any other collections touched, and the environment/credentials. An online index does not grant permission to read data.

### Exercise 6 — Transaction Fails After SQL++

A transaction reads/writes KV on `orders` successfully in its first step, then after a SQL++ `SELECT`, a subsequent KV mutation fails authorization. Why?

**Suggested solution:** Once a transaction enters **query mode**, subsequent operations are checked against query permissions. Audit both Data and Query permissions for every collection in the transaction, the ATR metadata collection configuration, and the actual statements; then check topology/durability if the error is not a permission issue. Do not broaden roles cluster-wide indiscriminately.

### Exercise 7 — Capella Basic or Advanced?

A service needs **SQL++ SELECT only** on `orders`, with no KV read and no write permissions. An administrator picks Capella Basic Read/Write on the entire bucket because it is easy to configure. What design is more appropriate?

**Suggested solution:** If the plan supports it, choose **Advanced Access Credentials** and a Query Select role/privilege set scoped to `orders`. Basic offers predefined Read/Write/Read-Write permission sets that do not necessarily express "Query SELECT only, deny KV". On Capella, test behavior via the SDK and do not confuse Organization/Project roles with cluster credentials.

### Exercise 8 — Negative Test Marked as False PASS

A test using `orders-api` calls `get("session::not-exist")` and receives `DocumentNotFoundException`. The test author marks it as confirming the account cannot read `sessions`. What is wrong?

**Suggested solution:** Not finding a document is **not equivalent** to access being denied. Seed an existing key via a provisioning account, verify the fixture exists, then call with the restricted user and assert the specific **authorization failure**. Timeouts, wrong keyspaces, or missing documents must fail or mark the test inconclusive, never count as a successful DENY.

### Exercise 9 — One Process, Two Repositories

An application has `OrdersRepository` and `SessionsRepository` sharing the same `Cluster` with user `orders-api`. The team believes placing the two repositories in two separate packages ensures the orders repository cannot read sessions. Is that true?

**Suggested solution:** No. Java packages/classes are not RBAC boundaries. If the shared user and `Cluster` hold permissions on both collections, code anywhere in the process can exercise those permissions. Separate identities/services/clients or enforce appropriate application-level authorization; then test the effective permissions of each credential.

## 15. Pre-Deployment Security Review Checklist

### Resource and Role Checks

- [ ] Documented Server version, edition/Capella plan, and the set of roles actually supported.
- [ ] Application bucket, scope, and collection are clearly defined; no accidental fallback paths to `_default`.
- [ ] Every operation is classified as **KV**, **SQL++**, **index DDL**, **schema provisioning**, or another service.
- [ ] Data Reader/Writer roles are not treated as SQL++ Query permissions; Query Select is not treated as KV Reader.
- [ ] Users have collection-scoped roles wherever possible; All/Wildcard selections have been reviewed.
- [ ] Checked **direct**, **group-inherited**, and external group roles.
- [ ] Bucket/scope/index/user management privileges are separated from runtime accounts.
- [ ] The `orders-api` account has no `admin`/`bucket_admin`/`query_manage_index`/`scope_admin` unless genuinely required.
- [ ] Search/Analytics/DCP/Query CURL Access permissions are not granted by default to CRUD apps.
- [ ] If transactions are used, verified Query mode and RBAC across all collections, including the actual ATR metadata collection.

### Account and Environment Checks

- [ ] **Local**, **staging**, and **production** use distinct credentials, with secrets managed outside Git.
- [ ] Community labs are not used as evidence of Enterprise collection-level authorization.
- [ ] Capella uses Cluster Access Credentials; Basic/Advanced is chosen per requirements and plan.
- [ ] Capella or remote connections use valid TLS, DNS, and IP allowlist/network policies.
- [ ] Runtime accounts never use `Administrator` or Capella Console login accounts.
- [ ] Credential rotation, user locking/revocation, and connection-pool impact are defined and tested.
- [ ] Necessary monitoring/auditing is enabled for role changes and permission denial events.

### Capability and Boundary Testing

- [ ] **Positive tests:** KV GET/write and SQL++ SELECT on allowed collections succeed.
- [ ] **Negative tests:** reading/writing forbidden collections, Query DML, index DDL, and user management outside role scope fail.
- [ ] Negative tests assert the exact **authorization failure**, not mistaking missing documents or timeouts for denials.
- [ ] Appropriate indexes are online for attribute queries; runtime needs no permission to create/drop indexes.
- [ ] Permission test results are recorded by identity, timestamp, cluster, and resource **without containing passwords or sensitive data**.

**Acceptance criteria:** The team can state **which collection each account can access, via which API, and for what purpose**, and prove which operations are **disallowed** through tests. A single successful `SELECT` run under an admin account does not complete the RBAC task.

### Official References

1. [Couchbase Server — Roles and Privileges](https://docs.couchbase.com/server/current/learn/security/roles.html).
2. [Couchbase Server — Authentication Overview](https://docs.couchbase.com/server/current/learn/security/authentication-overview.html).
3. [Couchbase Server — Authorization](https://docs.couchbase.com/server/current/learn/security/authorization.html).
4. [Couchbase Server — Scopes and Collections](https://docs.couchbase.com/server/current/learn/data/scopes-and-collections.html).
5. [Couchbase Server — Manage Users, Groups and Roles](https://docs.couchbase.com/server/current/manage/manage-security/manage-users-and-roles.html).
6. [Couchbase Server — RBAC REST API](https://docs.couchbase.com/server/current/rest-api/rbac.html).
7. [Couchbase Server — Authorization API](https://docs.couchbase.com/server/current/rest-api/rest-authorization.html).
8. [Couchbase Server — Transactions: Permissions and Custom Metadata Collections](https://docs.couchbase.com/server/current/learn/data/transactions.html).
9. [Couchbase Capella — Cluster Access](https://docs.couchbase.com/cloud/clusters/cluster-rbac.html).
10. [Couchbase Capella — Manage Cluster Access Credentials](https://docs.couchbase.com/cloud/clusters/manage-database-users.html).
11. [Couchbase Capella — Connect to Your Cluster](https://docs.couchbase.com/cloud/get-started/connect.html).
12. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
13. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).
14. [Couchbase Java SDK — Managing Connections](https://docs.couchbase.com/java-sdk/current/howtos/managing-connections.html).

**Conclusion:** RBAC in Couchbase must be designed around **account + operation type + specific resource**. In Spring Data Couchbase, distinguishing **KV**, **SQL++**, and **Index/Schema** permissions is essential to applying least privilege effectively. Choosing the right roles for your Server edition/Capella plan, separating application accounts from provisioning accounts, and testing both **ALLOW/DENY** protects document mapping, repositories, `CouchbaseTemplate`, TTL/CAS, transactions, and reactive APIs without trading security for convenience.
