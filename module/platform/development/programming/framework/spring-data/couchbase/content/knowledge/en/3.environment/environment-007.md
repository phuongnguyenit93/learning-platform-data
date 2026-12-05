# Loading Sample Data and Inspecting via the Admin Console

## Lesson Objectives

After setting up **Couchbase Server**, creating the bucket/scope/collection, and enabling the **Data, Query, and Index** services, we need a small dataset with exact expected outcomes to validate the environment before writing **Spring Data Couchbase** code. This matters because errors when calling repositories, `CouchbaseTemplate`, or SQL++ queries sometimes stem from **missing data**, **wrong collection**, **missing indexes**, or **missing permissions** rather than a wrong library version.

This lesson in the **Environment** chapter walks through loading mock order data and verifying it via the **Couchbase Web Console**. On top of that dataset, learners can proceed to practice document mapping, repositories, SQL++, indexes, TTL, CAS, transactions, and reactive APIs.

After this lesson, you will be able to:

- Create JSON data with **stable document IDs**, a consistent schema, and verifiable values.
- Load one document via **Documents Workbench**, multiple documents via **Documents → Import**, or via **SQL++ UPSERT**.
- Select the exact `training.commerce.orders` keyspace and distinguish the document key from the `id` field inside JSON.
- Inspect data and metadata (CAS, expiry) in the admin console.
- Create and observe a **secondary index**, and run `SELECT`, `COUNT`, and `EXPLAIN` in Query Workbench.
- Distinguish **KV** permissions from **SQL++** permissions, asynchronous query results, and data issues.
- Record evidence that an environment is ready to connect from Spring Data Couchbase.

> **Safety scope:** All examples use **mock** data and keys prefixed with `order::demo-` in a learning bucket. Repeated `UPSERT` statements or imports can **overwrite** documents with matching IDs. Run only in an authorized lab/staging environment; never test in a collection holding real user data.

## 1. Preparing the Cluster and Identifying the Exact Keyspace

Environment used throughout this lesson:

| Component | Example Configuration | Purpose |
| --- | --- | --- |
| Couchbase Server | Server supporting scopes/collections (7.0+), initialized cluster | Stores JSON documents. |
| Data Service | Enabled | Documents Workbench and key-based SDK access. |
| Query Service | Enabled | Runs SQL++ and UI multi-document import. |
| Index Service | Enabled | Creates and serves secondary indexes. |
| Bucket | `training` | Holds learning data. |
| Scope | `commerce` | Groups collections for the domain. |
| Primary collection | `orders` | Where the four sample orders are imported and queried. |
| Optional collection | `sessions` | Reserved for upcoming TTL lessons. |
| Web Console | e.g., `http://127.0.0.1:8091` | Applies when Couchbase runs locally; remote environments use different URLs. |
| Account | **Lab-only** admin account | Permitted to create documents, run SQL++, and create indexes. |

Before loading data:

1. Log into the Web Console, open **Buckets**, and locate the `training` bucket.
2. In the **Scopes & Collections** tree, confirm that scope `commerce` and collection `orders` already exist.
3. Open **Servers** to confirm Data, Query, and Index are active; if newly initialized, wait for services to stabilize.
4. Record the Server version, edition, and target keyspace. Couchbase Capella has its own UI and permission model; the steps below primarily describe the **self-managed Couchbase Server Web Console**.
5. Verify that `orders` does not already contain keys `order::demo-1001` through `order::demo-1004`. If they exist, use a different prefix or back up lab data before importing.

```mermaid
flowchart TD
  U["Learner / Web Console"]
  D["Documents Workbench + Import"]
  Q["Query Workbench (SQL++)"]
  I["Indexes"]
  C["training.commerce.orders"]
  U --> D -->|"add & view JSON by key"| C
  U --> Q -->|"UPSERT, SELECT, COUNT, EXPLAIN"| C
  U --> I -->|"manage indexes"| C
  Q -->|"index scan"| I
```

**Three screens have distinct roles:** **Documents** is for viewing/editing individual documents and importing files; **Query** is for executing SQL++; **Indexes** is for checking defined indexes and their states. Opening one screen does not prove the remaining services are healthy.

## 2. Designing a Sample Dataset with Expected Results

We use four orders across different statuses without any real personal identifiable data. In each document:

- **Document ID** is the Couchbase key, such as `order::demo-1001`.
- The JSON field `id` in the example **matches the key value** for convenience when importing with **Value of Field**; Couchbase itself still tracks the document key in metadata rather than inferring the key from this JSON field automatically.
- `type` describes the domain entity; `status` supports filtering and indexing; `total` is a **number** in VND; `items` is a nested array.
- `createdAt` is stored as an ISO 8601 string with a `Z` suffix; the application must convert/verify types when mapping to `Instant` or equivalent.
- Do not add a JSON field named `cas` to mimic CAS. **CAS is metadata** generated by Couchbase Server and updated on mutations.

### 2.1. JSON File to Import

On your **learning machine**, create a **UTF-8** file named `orders-sample.json` and paste the exact content below:

```json
[
  {
    "id": "order::demo-1001",
    "type": "order",
    "status": "NEW",
    "customerId": "customer::demo-01",
    "total": 125000,
    "currency": "VND",
    "createdAt": "2026-11-01T08:00:00Z",
    "items": [
      {"sku": "BOOK-01", "quantity": 1, "unitPrice": 125000}
    ]
  },
  {
    "id": "order::demo-1002",
    "type": "order",
    "status": "PAID",
    "customerId": "customer::demo-02",
    "total": 250000,
    "currency": "VND",
    "createdAt": "2026-11-01T09:00:00Z",
    "items": [
      {"sku": "BOOK-02", "quantity": 2, "unitPrice": 125000}
    ]
  },
  {
    "id": "order::demo-1003",
    "type": "order",
    "status": "NEW",
    "customerId": "customer::demo-03",
    "total": 99000,
    "currency": "VND",
    "createdAt": "2026-11-02T08:00:00Z",
    "items": [
      {"sku": "PEN-01", "quantity": 3, "unitPrice": 33000}
    ]
  },
  {
    "id": "order::demo-1004",
    "type": "order",
    "status": "CANCELLED",
    "customerId": "customer::demo-04",
    "total": 45000,
    "currency": "VND",
    "createdAt": "2026-11-02T10:00:00Z",
    "items": [
      {"sku": "NOTE-01", "quantity": 1, "unitPrice": 45000}
    ]
  }
]
```

These dates are **fixed test fixtures**, not system timestamps. Do not replace them with the current date when re-running the lesson, as sorting results could then vary across runs.

### 2.2. Pre-Import Expectations Table

| ID | `status` | `total` (VND) | Item Count (`items` entries) |
| --- | --- | ---: | ---: |
| `order::demo-1001` | `NEW` | 125,000 | 1 |
| `order::demo-1002` | `PAID` | 250,000 | 1 |
| `order::demo-1003` | `NEW` | 99,000 | 1 |
| `order::demo-1004` | `CANCELLED` | 45,000 | 1 |

In total there are **4 documents**, **2 NEW orders**, **1 PAID**, and **1 CANCELLED**. The sum of `total` across all four orders is **519,000 VND**; for the two NEW orders alone it is **224,000 VND**. Use these numbers to catch missing records during import, duplicate keys, wrong data types, or queries filtering the wrong collection.

**Note:** `quantity` is the product quantity inside one `items` line, not the document count. In the sample set, there are four item lines, yet total `quantity` is 7 (1 + 2 + 3 + 1). Distinguishing document count, line-item count, and total quantity helps validate aggregate queries later.

## 3. Approach A — Creating One Document in Documents Workbench

This is a good way to verify the **Data Service** before importing a whole file.

1. In the Web Console, open **Documents → Workbench**. You can also open **Buckets** and click the **Documents** link for the corresponding bucket/scope/collection.
2. In the **Keyspace** area, select all three dropdowns accurately: **Bucket = training**, **Scope = commerce**, **Collection = orders**. Do not leave the default `_default._default`.
3. Click **Add Document**. Enter **Document ID**: `order::demo-1001`.
4. In the JSON editor, paste the **single object** below (without the `[ ... ]` of a JSON array):

```json
{
  "id": "order::demo-1001",
  "type": "order",
  "status": "NEW",
  "customerId": "customer::demo-01",
  "total": 125000,
  "currency": "VND",
  "createdAt": "2026-11-01T08:00:00Z",
  "items": [
    {"sku": "BOOK-01", "quantity": 1, "unitPrice": 125000}
  ]
}
```

5. Click **Save**. Return to Documents Workbench, enter the created **Document ID**, and click **Retrieve Docs** if needed to refresh. Click the key to open the document and examine both **Data** and **Metadata**.
6. Confirm `status = NEW`, `total` is a number, and `items` is an array. Verify metadata shows a Couchbase-generated **CAS** and expiry details per your version's UI.

**Metadata differs from the JSON body.** When saving a document, you do not need to add a `cas` field to JSON for Couchbase to generate CAS. CAS detects conflicts when two writers edit the same document; every successful mutation produces a new CAS. The `createdAt` field in JSON is a business value you supply, not an automatically accuracy-guaranteed system timestamp.

> If you already created `order::demo-1001` this way, do not re-import a record with the same ID if you want to keep your edits. Pick **one** loading method or accept that import/UPSERT may update documents with matching keys.

Source: [Couchbase — Manage Documents in the Web Console](https://docs.couchbase.com/server/current/manage/manage-documents/manage-documents.html).

## 4. Approach B — Importing Four JSON Documents via the UI

This is the **primary approach** for this lesson when starting with an empty collection. Couchbase's Import UI supports **JSON List**, **JSON Lines**, **CSV**, and **TSV**; for this lesson, use JSON List to preserve numeric types and the `items` array.

### 4.1. Import Steps

1. Open **Documents → Import** in the Web Console.
2. Click **Select File to Import** and open the `orders-sample.json` file saved in Section 2.
3. Ensure **Parse File As = JSON List**. The UI should detect **4 records**; use **File Contents / Parsed JSON / Parsed Table** to inspect the structure.
4. Under **Keyspace**, choose **training → commerce → orders**. This step is mandatory: importing into `_default._default` will cause subsequent checks not to find data in `commerce.orders`.
5. Under **Import With Document ID**, choose **Value of Field** and select the `id` field. If you pick **UUID**, Couchbase generates random keys and you will **not be able to use** `get("order::demo-1001")` to verify.
6. Double-check the record count, target collection name, and ID option one more time. Only when everything matches should you click **Import Data**.
7. Once the UI reports success, open **Documents → Workbench**, select `training.commerce.orders`, look up a sample key, and verify the JSON.

**Note:** official documentation notes that **importing via the Web Console requires the Query Service**. If Documents Workbench lets you read documents by key while the Import tab does not work, check the Query Service, account permissions, and Query port before suspecting the Data Service. For very large datasets, Couchbase recommends the `cbimport` tool instead of Web Console import, especially for data **larger than 100 MB**.

Source: [Couchbase — Import Documents with the Web Console](https://docs.couchbase.com/server/current/manage/import-documents/import-documents.html).

### 4.2. What Happens If You Import Duplicate IDs?

With **Value of Field = id**, the value in `id` becomes the **document key**. Importing a new dataset containing an already-existing key can **update/overwrite** the stored document. This is not a safe production migration mechanism.

To keep the exercise verifiable:

- Run the import **once** on the dedicated lab `orders` collection.
- To retry without affecting other data, create a separate test collection as an admin or change the sample key prefix.
- Do not default IDs to UUID when examples and expected results rely on fixed keys.
- Do not re-run the entire import just because the Documents screen has not refreshed; click **Retrieve Docs**, select the right keyspace, and fetch a specific key.

### 4.3. CSV/JSON Lines Options

If a real dataset comes from CSV, the Import tab can parse headers and build JSON documents. However, you must check the **data type** of columns like `total` (number vs. string), Vietnamese/Unicode characters, delimiters, and document ID extraction. With JSON Lines, each line is **one JSON object**, unlike JSON List which is an array. Either way, verify both the record count and target collection.

For nested structures such as `items`, **JSON List** preserves shape far more reliably than CSV. Do not treat seeing four rows in the preview as sufficient proof if IDs or field types were converted incorrectly.

## 5. Approach C — Loading via SQL++ in Query Workbench

When you need a repeatable exercise via **a single query snippet**, replace file import with `UPSERT` in Query Workbench. This is an **alternative** to Approach B; if you already imported all four documents, do not run the snippet below again.

Open **Query → Query Workbench** using a lab account permitted to execute SQL++ mutations on the collection. `UPSERT` may require **Query Insert + Query Update**; having only KV **Data Writer** does not automatically grant permission to run SQL++ UPSERT.

```sql
UPSERT INTO `training`.`commerce`.`orders` (KEY, VALUE)
VALUES
  ("order::demo-1001",
   {"id":"order::demo-1001","type":"order","status":"NEW",
    "customerId":"customer::demo-01","total":125000,"currency":"VND",
    "createdAt":"2026-11-01T08:00:00Z",
    "items":[{"sku":"BOOK-01","quantity":1,"unitPrice":125000}]}),
  ("order::demo-1002",
   {"id":"order::demo-1002","type":"order","status":"PAID",
    "customerId":"customer::demo-02","total":250000,"currency":"VND",
    "createdAt":"2026-11-01T09:00:00Z",
    "items":[{"sku":"BOOK-02","quantity":2,"unitPrice":125000}]}),
  ("order::demo-1003",
   {"id":"order::demo-1003","type":"order","status":"NEW",
    "customerId":"customer::demo-03","total":99000,"currency":"VND",
    "createdAt":"2026-11-02T08:00:00Z",
    "items":[{"sku":"PEN-01","quantity":3,"unitPrice":33000}]}),
  ("order::demo-1004",
   {"id":"order::demo-1004","type":"order","status":"CANCELLED",
    "customerId":"customer::demo-04","total":45000,"currency":"VND",
    "createdAt":"2026-11-02T10:00:00Z",
    "items":[{"sku":"NOTE-01","quantity":1,"unitPrice":45000}]});
```

**Watch the screen:** Query Workbench displays the statement status and **Mutation Count**. A successful status only means the statement ran; still read back the actual document keys and verify fields after writing.

`UPSERT` is an insert-**or**-update operation. Here, repeated sample data uses the same keys for easy verification, yet you should never use `UPSERT` as a non-destructive check on arbitrary data. Source: [SQL++ UPSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/upsert.html).

## 6. Reading Back Each Document in Documents Workbench

After **one** of the three loading approaches above:

1. Open **Documents → Workbench**.
2. Select **training**, **commerce**, **orders** in the three Keyspace dropdowns.
3. Set **Document ID** = `order::demo-1001` and click **Retrieve Docs**.
4. Open the document and inspect **Data**: `id`, `status`, `total`, `createdAt`, `items[0].sku`.
5. Switch to **Metadata** to view the key/CAS and expiry info if displayed by the UI.
6. Repeat for `order::demo-1002`, `order::demo-1003`, and `order::demo-1004`.

| Check | Expected | Meaning |
| --- | --- | --- |
| `order::demo-1001` | `NEW`, `total = 125000` | Key and data types are correct. |
| `order::demo-1002` | `PAID`, `total = 250000` | Sample includes a status other than NEW. |
| `order::demo-1003` | `NEW`, `total = 99000` | More than one NEW order exists to test WHERE/COUNT. |
| `order::demo-1004` | `CANCELLED`, `total = 45000` | All three status groups exist to test GROUP BY. |
| Metadata | Server-provided CAS | Ready to test optimistic locking in the CAS lesson. |
| Expiration | No TTL attached in the sample set | Do not infer TTL from `createdAt` or `status`. |

**Reading by ID** is ideal for verifying data and the keyspace address before creating indexes. Documents Workbench also offers `Limit`/`Offset` and **N1QL WHERE** filters; attribute filters may require Query Service, SQL++ permissions, and indexes depending on how they execute. When starting out, prefer entering a specific ID to separate data issues from query issues.

### 6.1. Trying a Document Edit in the UI

In your isolated lab, open `order::demo-1001`, change `status` from `NEW` to `PROCESSING`, click **Save**, then reopen the document.

You should observe:

- The JSON body reflects `PROCESSING`.
- Metadata **CAS** changes after a successful mutation.
- The grouped aggregation query in the next section reflects the updated status.

After testing, **change status back to `NEW` and Save** so expected results for the rest of the lesson stay intact. If someone else is also editing the same document, do not treat manual UI editing as a complete concurrency test; use dedicated test documents only.

**Do not confuse TTL:** adding a JSON field like `"expiry": 60` **does not set Couchbase TTL**. Real expiration must be configured via the mutation/collection/bucket option in the appropriate API and is reflected in metadata, not a custom JSON property.

## 7. Creating a Secondary Index and Inspecting in Indexes

To query `WHERE status = "NEW"`, create a purposeful secondary index rather than opening a primary index for all queries.

### 7.1. Creating the Index from Query Workbench

First open **Indexes**, select the matching bucket/scope, and check whether `idx_orders_status` already exists. If not, run **once** with an account holding index management permissions:

```sql
CREATE INDEX idx_orders_status
ON `training`.`commerce`.`orders`(status);
```

Wait for index building to finish. On the **Indexes** screen, select bucket `training` and scope `commerce` and locate `idx_orders_status`. Depending on the version, the UI may display **ready/warmup/n mutations remaining**, while SQL++ metadata has a `state` field with value `online`.

Verify further in Query Workbench:

```sql
SELECT name, state, bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE name = "idx_orders_status"
  AND bucket_id = "training"
  AND scope_id = "commerce"
  AND keyspace_id = "orders";
```

**Expected:** one row with `state = "online"`. If the index is building/deferred/offline, the environment cannot yet be marked ready for query lessons. Index names can repeat in other keyspaces; filtering by bucket/scope/collection avoids ambiguity.

### 7.2. Why Inspect Indexes Instead of Just Running SELECT?

A small query might run with a suboptimal plan or, on some newer Server releases, via a **sequential scan** without using the secondary index. That does not prove the system is ready for high-performance derived repository queries. Make sure to:

1. Verify the index exists and is **online**.
2. Run `EXPLAIN` to inspect the actual operator/index chosen by the Query Service.
3. Monitor index statistics and data size as exercises scale up.

Sources: [Manage Indexes](https://docs.couchbase.com/server/current/manage/manage-indexes/manage-indexes.html), [CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html).

## 8. Verifying with SQL++ in Query Workbench

Open **Query → Query Workbench**, execute the queries below one by one, and inspect **Results** (JSON/Table), result count, and **Plan/Explain**. To avoid relying on session Query Context, all examples use the **fully qualified three-part name** `bucket.scope.collection`.

### 8.1. Finding Exactly the NEW Orders

```sql
SELECT META(o).id AS documentId,
       o.status,
       o.total,
       o.createdAt
FROM `training`.`commerce`.`orders` AS o
WHERE o.status = "NEW"
  AND META(o).id LIKE "order::demo-%"
ORDER BY o.createdAt
LIMIT 10;
```

**Expected result:** two IDs, `order::demo-1001` and `order::demo-1003`, in ascending `createdAt` order. If the collection holds other data, the `order::demo-%` prefix filter isolates the sample set, though if extra keys share that prefix beyond the four listed, more rows may appear.

In Results, verify **status = success** and the returned row count; select **Explain** or **Plan** to observe the index scan. If the plan does not use `idx_orders_status` as expected, check that the index is online, check the predicate, and inspect current index/statistics info. Getting the right rows **is not enough** to prove an optimal plan.

### 8.2. Counting Exactly the Four Sample Documents by ID

To exclude any other documents in the collection, use `USE KEYS` with the exact list:

```sql
SELECT COUNT(1) AS sampleCount,
       SUM(o.total) AS totalVnd
FROM `training`.`commerce`.`orders` AS o
USE KEYS [
  "order::demo-1001",
  "order::demo-1002",
  "order::demo-1003",
  "order::demo-1004"
];
```

**Expected result:** `sampleCount = 4`, `totalVnd = 519000`. Key-based querying isolates missing-document issues from secondary-index issues. If the count is less than four, return to Documents Workbench to check each ID.

### 8.3. Counting and Summing Totals by Status

```sql
SELECT o.status,
       COUNT(1) AS orderCount,
       SUM(o.total) AS totalVnd
FROM `training`.`commerce`.`orders` AS o
USE KEYS [
  "order::demo-1001",
  "order::demo-1002",
  "order::demo-1003",
  "order::demo-1004"
]
GROUP BY o.status
ORDER BY o.status;
```

| `status` | `orderCount` | `totalVnd` |
| --- | ---: | ---: |
| `CANCELLED` | 1 | 45000 |
| `NEW` | 2 | 224000 |
| `PAID` | 1 | 250000 |

This is a stronger quantitative verification than visually inspecting four documents. If `total` was imported as a **string** or a document is missing a field, `SUM` may not produce the expected numbers. Check JSON types in Documents Workbench before changing the query.

### 8.4. Querying a Nested Array

```sql
SELECT META(o).id AS documentId,
       i.sku,
       i.quantity,
       i.unitPrice
FROM `training`.`commerce`.`orders` AS o
UNNEST o.items AS i
WHERE META(o).id = "order::demo-1002";
```

**Expected:** one row with `sku = BOOK-02`, `quantity = 2`, `unitPrice = 125000`. This demonstrates querying a nested field with `UNNEST`, helping learners see why document mapping commonly includes nested objects/arrays rather than flat columns alone.

### 8.5. Post-Mutation Synchronization: Why Might You See Stale Results?

A KV/SQL++ mutation returning success **does not always** mean the secondary index reflects the change by the time the next query begins. For small exercises, wait for the index/cluster to settle and re-query. If business logic requires "read your own write," inspect **scan consistency** options such as `REQUEST_PLUS` (waits for the index to catch up to mutations prior to the query) or `AT_PLUS` using mutation tokens from the SDK; each option carries latency cost.

**Do not use fixed `Thread.sleep` calls as a consistency solution in production applications.** Design consistency semantics using Spring Data/Java SDK APIs and business requirements. Later lessons explore trade-offs among consistency, performance, and indexing.

Sources: [Query Workbench](https://docs.couchbase.com/server/current/tools/query-workbench.html), [Java SDK — Query](https://docs.couchbase.com/java-sdk/current/concept-docs/n1ql-query.html).

## 9. Connecting Sample Data to Spring Data Couchbase

Once the data is verified in the UI, you can configure Spring Boot (with BOM-managed starter versions) to point to:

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

Here `CB_USERNAME`/`CB_PASSWORD` are environment variables; **never** put real passwords into Git. Use `couchbase://` only for the non-TLS loopback lab; Couchbase Capella and remote environments typically need `couchbases://`, certificates, and matching network settings.

Entities/repositories can use `@Scope("commerce")` and `@Collection("orders")` (matching your Spring Data Couchbase version) to select the collection. Keep these distinctions in mind:

| Spring Data / Java SDK Call | Execution Path | Prerequisites |
| --- | --- | --- |
| `collection.get("order::demo-1001")` | KV by key | Data Service, account with read permission. |
| `repository.findById(id)` | Typically KV by ID | Proper ID/collection mapping, KV permissions. |
| `repository.save(entity)` | Writes document by ID | Write permission; Spring Data may add type metadata. |
| `repository.findByStatus("NEW")` | Derived SQL++ query | Query Service, Query Select, suitable index, and mapping metadata. |
| `CouchbaseTemplate` / `ReactiveCouchbaseTemplate` | KV or SQL++ depending on method | Check the exact API and corresponding services. |

**Manually created documents are not automatically identical to documents written by Spring Data.** Spring Data Couchbase may add type metadata such as `_class` so repository queries filter for the right entity class. This lesson's sample JSON **does not add `_class` automatically** because Java class names vary across projects. If `findById` reads a key while `findByStatus` returns empty, save one test document **through the repository itself**, inspect the stored JSON and generated SQL++, and check indexes/consistency; do not rush to hardcode an assumed class name into the sample JSON.

In particular, **Community Edition** can restrict assignable roles; KV permissions do not imply Query Select permission. In environments requiring collection-level RBAC and derived queries run by a dedicated user, use an edition/tier that supports it; do not put `Administrator` in runtime config just to make queries succeed.

## 10. Two Other Sample Options and When to Use Them

### 10.1. Using the Official `travel-sample` Sample Bucket

In the Web Console, open **Settings → Sample Buckets**, select `travel-sample`, and click **Load Sample Data**. The official sample contains multiple scopes/collections such as `inventory.airline` and `inventory.airport`, along with pre-defined sample indexes. Use it when learning varied JOINs/queries without authoring data yourself.

```sql
SELECT META(a).id AS documentId, a.name
FROM `travel-sample`.`inventory`.`airline` AS a
LIMIT 5;
```

**Do not import `travel-sample` into `training.commerce.orders`.** Installing the sample creates a **separate bucket**, consumes RAM/disk, and creates its own indexes. If a single-node lab lacks quota, stick with the four-order dataset in Section 2; do not overload the cluster and make it unstable.

Source: [Couchbase — Install Sample Buckets](https://docs.couchbase.com/server/current/manage/manage-settings/install-sample-buckets.html).

### 10.2. Using `cbimport` for Large Datasets or Pipelines

The Web Console works well for previewing and importing a few documents; large datasets, CI/CD pipelines, or imports requiring controlled retries/throughput should use `cbimport` or the SDK with proper secrets and network configuration. Import tools can overwrite existing keys depending on mode, so plan for idempotency, backups, and logging.

This lesson focuses on **verifying via the admin UI**; there is no need to build automated import pipelines or production accounts here. When studying schema evolution, migrations, and performance tuning, evaluate batch size, indexing, consistency, and full observability.

## 11. Common Errors and How to Diagnose Them

| Symptom | Check First | How to Resolve |
| --- | --- | --- |
| Documents Workbench is empty after import | Is `_default._default` selected instead of `commerce.orders`? Do Limit/ID filters still hold old values? | Re-select the three-part keyspace, clear filters, enter a sample key, and click **Retrieve Docs**. |
| Import shows 4 records, but keys are unexpected | Selected **UUID** instead of **Value of Field = id**. | Check actual document keys; in an isolated lab, re-import into an empty collection with the proper ID setting. |
| Import fails to run while reading by ID works | Query Service not running, insufficient RBAC, parser/file error, or network. | Check Query Service, permissions, **Parsed JSON**, and import logs. |
| JSON parser reports syntax error | Trailing comma, JSON Lines file parsed as JSON List, or wrong encoding. | Verify the UTF-8 file is a valid JSON array or switch Parse File As to the matching format. |
| `total` has values, yet `SUM` is wrong | CSV import turned numbers into strings; missing fields or edited data. | Open the document in **Data**, fix types/schema at the source, and re-import cleanly. |
| Query `WHERE status = "NEW"` gives index error | `idx_orders_status` not created, not online, or Index Service unavailable. | Check **Indexes**, `system:indexes`, and `EXPLAIN`. |
| Key-based `SELECT` returns data, but attribute query returns zero rows | Index has not caught up, wrong predicate, ID prefix filter, or missing Query permission. | Check actual keys, type field, scan consistency, index, and RBAC. |
| `UPSERT` fails with 403 even though SDK KV write works | Missing SQL++ Query Insert/Update roles; KV Data Writer is not SQL++ mutation permission. | Use a properly authorized lab/provisioning account; keep runtime roles separate. |
| Sample JSON missing in Spring Data `findByStatus` | Entity `_class` metadata may not match; repository SQL++ includes an extra condition. | Save a test entity via the repository and inspect the actual query/mapping. |
| `CAS` not visible inside JSON body | CAS is metadata, not a user-added JSON field. | Open the document's **Metadata** tab. |
| `createdAt` is set, yet document expires unexpectedly or never expires | Expiration is not driven by `createdAt`; bucket/collection/document TTL is configured separately. | Inspect metadata expiry, Max TTL, and write options. |
| A document disappears after cleanup | Deleted key or collection/bucket, or re-imported with overlapping keys. | Only delete lab `order::demo-*` keys and keep a source copy before testing. |

**Diagnostic order:** verify exact bucket/scope/collection → read individual document IDs → inspect JSON and metadata → check Query/Index Services and RBAC → inspect index/`EXPLAIN` → check consistency and Spring Data mapping. This separates data issues from configuration or API issues.

## 12. Self-Practice Exercises

### Exercise 1 — Verifying Import

You imported `orders-sample.json` and saw four records in the preview, yet `GET` for `order::demo-1001` fails. List three things to check.

**Suggested answer:** (1) whether `Value of Field = id` or UUID was selected; (2) whether the target keyspace is actually `training.commerce.orders`; (3) whether the import actually completed rather than only previewing the file. Then verify read permissions and Data Service health.

### Exercise 2 — Checking Totals

Read the exact four sample IDs with `USE KEYS` and compute `COUNT` and `SUM(total)`. Which numbers confirm valid data? Can a collection-wide `COUNT` safely replace this?

**Suggested answer:** `4 documents` and `519000 VND`. Do not rely solely on a collection-wide count if earlier exercises added other documents; use the sample ID list or a dedicated collection.

### Exercise 3 — Data Before and After Editing

Change `order::demo-1001.status` from `NEW` to `PROCESSING` in Documents Workbench. Predict the NEW order count before re-running the query and what changes in metadata.

**Suggested answer:** the NEW count drops from **2 to 1**, and the document's CAS changes. After testing, restore status to `NEW` so subsequent expected query outputs remain valid.

### Exercise 4 — Querying by Status

`SELECT` returns the exact two NEW orders, yet `EXPLAIN` shows it did not use `idx_orders_status`. Can you mark index verification complete?

**Suggested answer:** Not yet. Verify the index exists/is online and inspect the query plan. Correct output on four documents does not prove performance at larger data volumes.

### Exercise 5 — From SQL++ to Spring Data

SQL++ in Query Workbench finds `order::demo-1001` and SDK `get(id)` reads it, yet `CouchbaseRepository.findByStatus("NEW")` returns empty. List the key checks.

**Suggested answer:** check `@Scope`/`@Collection` on the entity, the SQL++ generated by Spring Data, `_class` metadata, index status, query consistency, and Query Select permission. Save a test document through the repository to compare.

## 13. Sample Data Environment Sign-Off Checklist

- [ ] Bucket `training`, scope `commerce`, and collection `orders` exist.
- [ ] Data/Query/Index Services are running; operating account has matching permissions.
- [ ] Created a valid `orders-sample.json` file with four mock documents.
- [ ] **Chose one** loading method and verified the exact target keyspace.
- [ ] If using Import, selected **JSON List** and **Value of Field = id**; preview showed 4 records.
- [ ] Documents Workbench finds all four sample keys with properly typed JSON data.
- [ ] Inspected CAS/expiry metadata and distinguished them from JSON fields.
- [ ] Secondary index `idx_orders_status` created and online.
- [ ] `SELECT` with `status = "NEW"` returns the two sample documents; `EXPLAIN` reviewed.
- [ ] `USE KEYS` query returns `COUNT = 4` and `SUM(total) = 519000`.
- [ ] If `status` was edited for testing, restored the data to its initial state.
- [ ] Noted the gap between manual JSON fixtures and Spring Data entity mapping/metadata.
- [ ] Admin accounts are not used as runtime credentials, and no real data was loaded into the lab.

### Official References

1. [Couchbase Server — Manage Documents in the Web Console](https://docs.couchbase.com/server/current/manage/manage-documents/manage-documents.html).
2. [Couchbase Server — Import Documents with the Web Console](https://docs.couchbase.com/server/current/manage/import-documents/import-documents.html).
3. [Couchbase Server — Query Workbench](https://docs.couchbase.com/server/current/tools/query-workbench.html).
4. [Couchbase Server — Manage Indexes](https://docs.couchbase.com/server/current/manage/manage-indexes/manage-indexes.html).
5. [Couchbase Server — SQL++ UPSERT](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/upsert.html).
6. [Couchbase Server — CREATE INDEX](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/createindex.html).
7. [Couchbase Server — Sample Buckets](https://docs.couchbase.com/server/current/manage/manage-settings/install-sample-buckets.html).
8. [Couchbase Server — Roles](https://docs.couchbase.com/server/current/learn/security/roles.html).
9. [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
10. [Spring Data Couchbase — Collection Support](https://docs.spring.io/spring-data/couchbase/reference/couchbase/collections.html).

**Target outcome:** a set of documents with **stable keys and clear expected data** loaded into the right collection; learners verify them via Documents Workbench, inspect the secondary index in Indexes, and explain `SELECT`/`COUNT`/`EXPLAIN` results in Query Workbench. This provides the baseline dataset for testing document mapping, repositories, `CouchbaseTemplate`, SQL++, CAS/TTL, and reactive APIs in upcoming lessons.
