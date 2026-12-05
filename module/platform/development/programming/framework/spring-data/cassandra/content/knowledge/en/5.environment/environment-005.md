# Creating Tables and Seeding Test Data with cqlsh

**cqlsh (Cassandra Query Language Shell)** is the command-line tool for connecting to Apache Cassandra, executing CQL statements, inspecting schemas, and verifying data. Before building an application with **Spring Data Cassandra**, you should create a keyspace, define tables, write a small dataset, and run the exact queries the application will issue. Doing so surfaces mistakes in **partition keys**, **clustering columns**, data types, and query scope early.

In this hands-on guide, we create a table storing orders **by customer and month**, seed data using `INSERT` or `COPY FROM`, verify with `SELECT`, and then connect those concepts to `CassandraRepository` and `CassandraTemplate`. The exercises only require a single Cassandra node for a learning environment; all single-node configurations are clearly noted to avoid accidentally applying them in production.

## 1. Goals and Expected Outcomes

After this lesson, you will be able to:

1. Open `cqlsh` and verify you are connected to the intended Cassandra instance.
2. Create a **keyspace** for a test environment with replication suitable for a single node.
3. Create a table with a **composite partition key** and **clustering columns** driven by expected queries.
4. Load data with CQL `INSERT`; know when to use `COPY FROM` with CSV.
5. Verify loaded data, intra-partition ordering, and CQL constraints.
6. Save creation/seeding statements as a `.cql` script for controlled re-execution.
7. Confirm that a table created with cqlsh can be accessed by a Spring Data Cassandra application.

Sample data: two customers, each having orders across one or more months. The primary read requirement is **"fetch the latest orders for a customer in a given month"**. Because Cassandra models tables around queries, we select the right keys from the start.

## 2. Preparing Cassandra and cqlsh

### 2.1. Prerequisites

- A running Cassandra node or cluster with native transport/CQL enabled on the standard port **9042**.
- A `cqlsh` tool compatible with the target Cassandra version. When using official Cassandra images, `cqlsh` is already included inside the container.
- Permissions to create keyspaces/tables in the learning environment. If authentication is enabled on the cluster, you need an appropriately authorized account.
- Ability to run terminal commands; if using Docker, you need Docker Engine and sufficient resources for Cassandra.

**Remember:** `cqlsh` is a *client*, whereas Cassandra is a *database server*. Opening a cqlsh prompt does not mean you are connected to the intended node or keyspace; always check the endpoint and schema.

### 2.2. Option A — Local Cassandra with Docker

This example uses the Cassandra **5.0** image chosen for the lab (without implying it is the latest version for every system):

```bash
docker run -d --name cassandra-lab \
  -p 127.0.0.1:9042:9042 \
  cassandra:5.0
```

The `\` character continues a line in Bash-style shells. If running the command in **PowerShell**, you can write it on one line:

```powershell
docker run -d --name cassandra-lab -p 127.0.0.1:9042:9042 cassandra:5.0
```

The host port only listens on `127.0.0.1` in this example for a personal-machine learning environment. Cassandra usually takes time to initialize, so check node status before creating tables:

```bash
docker exec cassandra-lab nodetool status
```

In the output, status **`UN` (Up/Normal)** indicates the node is operating normally in the ring. If the command reports Cassandra is not ready yet, check startup logs:

```bash
docker logs cassandra-lab
```

Once the node is ready, open cqlsh from **inside the container**:

```bash
docker exec -it cassandra-lab cqlsh
```

You will see a prompt similar to `cqlsh>`. To exit:

```sql
EXIT;
```

If a container named `cassandra-lab` already exists from a previous session, you can restart it with `docker start cassandra-lab`, then re-check its status. You do not need to create a new container each time you open cqlsh.

### 2.3. Option B — Connecting to an Existing Cassandra Instance

If `cqlsh` is already installed on your machine and the server allows TCP connections:

```bash
cqlsh 127.0.0.1 9042
```

Change the host and port if your environment uses a different endpoint. If the cluster requires authentication/TLS, use the matching cqlsh configuration for your environment; **do not put passwords in documentation, repositories, or shell history**. For multi-datacenter clusters, confirm connection policies and permissions before creating schemas.

You can inspect basic information:

```sql
SHOW VERSION;
DESCRIBE KEYSPACES;
SELECT cluster_name, data_center, release_version FROM system.local;
```

- `SHOW VERSION` and `DESCRIBE` are **cqlsh commands** that help explore and describe schemas.
- `SELECT ... FROM system.local` is **CQL**, querying metadata of the node the client is connected to.
- The `;` character terminates CQL statements; do not paste terminal commands like `docker exec` into the `cqlsh>` prompt.

> All subsequent commands assume you are inside the `cqlsh>` prompt, unless labeled **Terminal** or otherwise noted.

## 3. Creating a Keyspace for the Lab

A keyspace is a namespace for tables and also holds **replication** configuration. For a **single node strictly for practice**, create the keyspace as follows:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

USE sdc_lab;
```

`SimpleStrategy` with `replication_factor: 1` fits a single-node exercise. **Do not carry this configuration verbatim to multi-datacenter production**: production typically requires `NetworkTopologyStrategy` and a replication factor chosen according to actual architecture, consistency requirements, and fault-tolerance targets.

Inspect the keyspace:

```sql
DESCRIBE KEYSPACE sdc_lab;
```

The output should include `CREATE KEYSPACE sdc_lab ...`. Running `USE sdc_lab;` sets the default keyspace for the current session. It does **not** change the default keyspace of a Spring Data Cassandra connection elsewhere.

If you receive a permission error when creating the keyspace, ask an administrator to grant appropriate permissions to your learning account; do not attempt to create another keyspace on a shared cluster without authorization.

## 4. From Read Requirements to Table Design

Sample requirement:

> The application needs to fetch **the 20 latest orders of a customer in a selected month**, and occasionally view orders from a time range within that month.

Because every query knows the customer and the month, choose `(customer_id, order_month)` as the **partition key**. Within a partition, sort orders in descending creation time; use `order_id` to distinguish orders sharing the exact same timestamp.

| Column | CQL Type | Role | Why Is It in the Table? |
|---|---|---|---|
| `customer_id` | `uuid` | Partition key, part 1 | Identifies the customer |
| `order_month` | `text` | Partition key, part 2 | Buckets data by month |
| `ordered_at` | `timestamp` | Clustering column, part 1 | Fetches most recent orders first |
| `order_id` | `uuid` | Clustering column, part 2 | Ensures uniqueness for orders with identical timestamps |
| `status` | `text` | Regular column | Order status |
| `amount` | `decimal` | Regular column | Order monetary amount |

**Full primary key:** `((customer_id, order_month), ordered_at, order_id)`.

Syntax notes:

- `PRIMARY KEY ((customer_id, order_month), ordered_at, order_id)`: the first two columns form a **composite partition key**; the remaining two are **clustering columns**.
- `PRIMARY KEY (customer_id, order_month, ordered_at, order_id)`: only `customer_id` is the partition key; the other three columns become clustering columns. That is a **different design** and cannot be substituted arbitrarily.
- Rows sharing `customer_id` and `order_month` belong to the same **logical partition**, while differing in `ordered_at` and `order_id`.

### 4.1. Creating the Table with cqlsh

```sql
CREATE TABLE IF NOT EXISTS sdc_lab.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    ordered_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY (
        (customer_id, order_month),
        ordered_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (ordered_at DESC, order_id ASC);
```

Here:

- `WITH CLUSTERING ORDER BY` sorts rows **within each partition**, not globally across the cluster.
- `ordered_at DESC` retrieves newer records first without having to sort all results in the application.
- `order_id ASC` defines a deterministic order among rows sharing the same `ordered_at`.
- `IF NOT EXISTS` allows re-running the script without errors if the table already exists; it **does not verify** whether the existing table matches the current CQL structure. Therefore, always inspect the schema if you recently changed your design.

Inspect the actual schema:

```sql
DESCRIBE TABLE sdc_lab.orders_by_customer_month;
```

Verify the table has the right composite partition key, the two clustering columns, and the `DESC/ASC` ordering. A minor parenthesis error in `PRIMARY KEY` can partition data completely differently than intended.

## 5. Seeding Sample Data with INSERT

### 5.1. CQL Literal Rules

| Type | Example in CQL | Notes |
|---|---|---|
| `uuid` | `d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001` | Valid UUID format, no single quotes needed as a literal |
| `text` | `'2026-11'`, `'PAID'` | Single-quoted; single quotes inside values are escaped by doubling them |
| `timestamp` | `'2026-11-25T03:30:00Z'` | Includes `Z` timezone to avoid timezone ambiguity |
| `decimal` | `199000.00` | Decimal number, no thousands separators |
| `null` | `null` | Cannot be used for primary key columns |

`timestamp` represents an instant in time; the `order_month` string here is purely a **read-model bucket** that must be computed consistently by the application from the order timestamp in an agreed timezone. In this demo, timestamps use UTC for reproducibility.

### 5.2. Writing Six Orders

Run the following statements in cqlsh. Each `INSERT` is an independent mutation; running multiple consecutive statements **does not automatically form a multi-row transaction**.

```sql
INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-11',
    '2026-11-25T03:30:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0001,
    'PAID',
    199000.00
);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-11',
    '2026-11-24T09:10:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0002,
    'CREATED',
    85000.50
);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-11',
    '2026-11-10T18:00:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0003,
    'SHIPPED',
    450000.00
);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-10',
    '2026-10-29T08:45:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0004,
    'PAID',
    120000.00
);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600002,
    '2026-11',
    '2026-11-25T11:45:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0005,
    'CREATED',
    99000.00
);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600002,
    '2026-11',
    '2026-11-21T06:20:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0006,
    'PAID',
    55000.00
);
```

The seeded data spans three partitions:

| Logical Partition Key | Row Count | Expected `ordered_at`, Newest to Oldest |
|---|---:|---|
| Customer `...0001`, month `2026-11` | 3 | 25/11 → 24/11 → 10/11 |
| Customer `...0001`, month `2026-10` | 1 | 29/10 |
| Customer `...0002`, month `2026-11` | 2 | 25/11 → 21/11 |

These IDs and amounts are for learning purposes only; they do not represent real customer data.

### 5.3. Understanding INSERT in Cassandra

Cassandra performs an **upsert**: writing again with the exact same **full primary key** updates the existing row according to timestamp/reconciliation rules rather than creating a duplicate row. Example:

```sql
INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-11',
    '2026-11-24T09:10:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0002,
    'PAID',
    85000.50
);
```

After this statement, order `...0002` for customer `...0001` is updated to `PAID` (assuming no competing write with a newer timestamp). Re-running the entire seed script also will not automatically create six additional rows because the keys remain unchanged.

Do not treat modifying a primary key column like updating a regular column. If the order timestamp or bucket changes, consider writing a row under the new key and handling the row under the old key, along with any related read models.

## 6. Verifying Data with SELECT

### 6.1. Reading Exactly One Partition

```sql
SELECT customer_id, order_month, ordered_at, order_id, status, amount
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001
  AND order_month = '2026-11'
LIMIT 20;
```

Expected: **3 rows** for the first customer in November, ordered by `ordered_at` descending, with order `...0002` showing status `PAID` if you ran the update example above. No `ORDER BY` is needed when the desired order matches the declared clustering order.

This query specifies both **components of the partition key**. The coordinator identifies the replicas responsible for the partition; SSTables/caches on the replicas are used along the actual read path.

### 6.2. Restricting by the First Clustering Column

```sql
SELECT ordered_at, order_id, status, amount
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001
  AND order_month = '2026-11'
  AND ordered_at >= '2026-11-20T00:00:00Z'
  AND ordered_at <  '2026-11-26T00:00:00Z';
```

Expected: **2 rows** on Nov 24 and Nov 25. `ordered_at` is the first clustering column, so bounding a time range within the partition fits the designed key.

Note: Cassandra's `ORDER BY` only supports orderings compatible with clustering columns and partition key constraints. It does not behave like arbitrary `ORDER BY` in relational SQL.

### 6.3. Comparing Three Partitions

You can run separate queries to observe partition boundaries:

```sql
SELECT ordered_at, order_id, status
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001
  AND order_month = '2026-10';

SELECT ordered_at, order_id, status
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600002
  AND order_month = '2026-11';
```

Expected: **1 row** and **2 rows**, respectively. A single customer spanning multiple months corresponds to multiple partitions; the second customer's data does not mix into the first customer's partition.

If you need summary counts on a small dataset, you can run:

```sql
SELECT COUNT(*)
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001
  AND order_month = '2026-11';
```

Expected: `3` rows. However, `COUNT(*)` still has to process data within the query scope; **do not treat it as an O(1) count** for large partitions or rely on it for statistics in production APIs.

### 6.4. Invalid Query Examples and Why They Fail

```sql
-- Missing the order_month component of the composite partition key
SELECT * FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001;

-- order_id is a clustering column, not a partition key
SELECT * FROM sdc_lab.orders_by_customer_month
WHERE order_id = 0e9ac839-6ec8-43a4-88b4-a1960b0f0001;

-- status is a regular column, not a clustering column
SELECT * FROM sdc_lab.orders_by_customer_month
WHERE customer_id = d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001
  AND order_month = '2026-11'
ORDER BY status;
```

With the current schema, the statements above **have no valid standard CQL access path** and will be rejected (exact error messages vary by version). Do not blindly tack on `ALLOW FILTERING` for queries missing keys: doing so can increase the amount of data scanned and introduce unpredictable latency.

If business logic needs to look up orders independently by `order_id`, consider a dedicated read table `orders_by_id` or an indexing mechanism appropriate for your requirements and deployed Cassandra version.

## 7. Second Way to Load Data: COPY FROM CSV

`INSERT` works well for short, readable sample datasets. When test data contains many rows, `cqlsh` supports **`COPY FROM`** to import CSV files.

### 7.1. Preparing the CSV File

Create a UTF-8 text file named `orders.csv` with the following sample content. This is an **alternative** to seeding with `INSERT`: if you already ran the statements above, importing the exact same keys performs an upsert rather than creating extra rows for the same primary keys.

```csv
customer_id,order_month,ordered_at,order_id,status,amount
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,2026-11,2026-11-25T03:30:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0001,PAID,199000.00
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,2026-11,2026-11-24T09:10:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0002,PAID,85000.50
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,2026-11,2026-11-10T18:00:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0003,SHIPPED,450000.00
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,2026-10,2026-10-29T08:45:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0004,PAID,120000.00
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600002,2026-11,2026-11-25T11:45:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0005,CREATED,99000.00
d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600002,2026-11,2026-11-21T06:20:00Z,0e9ac839-6ec8-43a4-88b4-a1960b0f0006,PAID,55000.00
```

If cqlsh is running **inside a container**, `COPY` reads paths inside the **container**, not files on the host. Copy the file into the container from a host terminal:

```bash
docker cp orders.csv cassandra-lab:/tmp/orders.csv
```

Then, at the `cqlsh>` prompt inside the container:

```sql
COPY sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
FROM '/tmp/orders.csv'
WITH HEADER = TRUE;
```

If cqlsh runs on the host, adjust the path to the CSV file visible to the **host cqlsh process**. `HEADER = TRUE` specifies that the first line contains column names. The column list in `COPY` must match the field order in the CSV.

### 7.2. Verifying After Import

When `COPY FROM` reports completion, **do not rely solely on the reported row count sent**. Re-run the queries from section 6 to confirm:

- The first customer's November partition has **3 rows**.
- The `status`, `amount`, and `ordered_at` columns are properly formatted.
- Ordering by `ordered_at DESC` matches the design.
- If CSV parse errors occur, check delimiters, quoting, headers, and UUID, decimal, and timestamp formats.

For very large datasets or continuous imports, `COPY FROM` is not a default high-throughput distributed ingestion solution. Evaluate ingestion tools/pipelines suited to your volume and Cassandra version, as well as cluster write load limits.

## 8. Re-Running the Exercise from a .cql File

Once interactive testing succeeds, save the schema and seed statements to a file so the whole team can reuse them. For example, create a `seed.cql` file containing:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_lab
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

CREATE TABLE IF NOT EXISTS sdc_lab.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    ordered_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((customer_id, order_month), ordered_at, order_id)
) WITH CLUSTERING ORDER BY (ordered_at DESC, order_id ASC);

INSERT INTO sdc_lab.orders_by_customer_month
(customer_id, order_month, ordered_at, order_id, status, amount)
VALUES (
    d9f0c9a7-33e8-4b0e-a8ad-7fc7b2600001,
    '2026-11',
    '2026-11-25T03:30:00Z',
    0e9ac839-6ec8-43a4-88b4-a1960b0f0001,
    'PAID',
    199000.00
);

-- Add the remaining INSERT statements from section 5.2 if you need to load all six rows.
```

On a machine with `cqlsh`:

```bash
cqlsh 127.0.0.1 9042 -f seed.cql
```

If using only `cqlsh` inside Docker, copy the file into the container and run:

```bash
docker cp seed.cql cassandra-lab:/tmp/seed.cql
docker exec cassandra-lab cqlsh -f /tmp/seed.cql
```

**Important limitation:** this example `seed.cql` contains only one `INSERT` to demonstrate file execution. To load all six rows, add the remaining `INSERT` statements or use `COPY FROM` from section 7. `CREATE TABLE IF NOT EXISTS` makes re-runs idempotent when the schema hasn't changed, but **it is not a migration mechanism** for primary key or table schema changes. After running the script, always check displayed errors and read back the data.

In a team setting, you can split `schema.cql` and `seed.cql` for easier management, while Spring Data applications should not drop/recreate production tables automatically on startup.

## 9. Verifying from Spring Data Cassandra

After creating the table with cqlsh, a Spring Boot application using Spring Data Cassandra can connect to the same keyspace. For Spring Boot environments supporting the `spring.cassandra` property group (such as Spring Boot 3.x), an example `application.yml`:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    keyspace-name: sdc_lab
    local-datacenter: datacenter1
```

The actual datacenter name must match the output of:

```sql
SELECT data_center FROM system.local;
```

If the result differs from `datacenter1`, set `local-datacenter` to match your environment. When the application runs inside **another container**, `127.0.0.1` is the application container itself; use the DNS/address of Cassandra reachable over their shared network.

For this table, Java key classes need to represent all of:

- Partition columns: `customer_id`, `order_month`.
- Clustering columns: `ordered_at`, `order_id`.
- Regular columns: `status`, `amount`.

In Spring Data Cassandra, you can use `@PrimaryKeyClass` and `@PrimaryKeyColumn(type = PARTITIONED/CLUSTERED)` to map the composite key, then define the entity with `@PrimaryKey` and its corresponding repository. When reading via `CassandraTemplate` or a repository, **server-side CQL still enforces the exact same partition/clustering constraints** you tested in cqlsh.

An example target query for a repository method is:

```sql
SELECT *
FROM sdc_lab.orders_by_customer_month
WHERE customer_id = ?
  AND order_month = ?
LIMIT 20;
```

The `?` placeholders represent **driver prepared-statement bind markers**, not a complete query you can copy straight into cqlsh for results. Inside cqlsh, you substituted real UUID and month values in section 6.

If a query runs fine in cqlsh yet fails in the application, check in order: endpoint, keyspace, datacenter, credentials/TLS, field/primary-key mapping, `timestamp` serialization, and the generated query. Do not assume the database server is at fault.

## 10. Common Errors During Practice

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `Connection refused` / `Unable to connect` | Cassandra not running, not ready yet, wrong host/port, or connection blocked | Check `docker logs`, `nodetool status`, port 9042, and endpoint |
| `Unauthorized` or `AuthenticationFailed` | Incorrect credentials or account lacks privileges | Use provisioned account/auth mechanism; check keyspace permissions |
| `Keyspace ... does not exist` | Keyspace not created yet, typo in name, or connected to wrong cluster | Run `DESCRIBE KEYSPACES;` and `DESCRIBE KEYSPACE sdc_lab;` |
| `Unconfigured table` | Table not created yet, wrong keyspace/table | Run `DESCRIBE TABLE sdc_lab.orders_by_customer_month;` |
| `SyntaxException` when creating table | Missing comma, parenthesis, or `;` | Check `PRIMARY KEY ((...), ..., ...)` syntax and column order |
| `InvalidRequest` due to missing partition key | `WHERE` omits either `customer_id` or `order_month` | Include both conditions or design a query-appropriate table |
| `InvalidRequest` on `ORDER BY status` | Sorting by a regular column | Sort by a valid clustering column or create another read model |
| `Invalid literal` / CSV parse error | Wrong UUID, timestamp, decimal, or CSV column count | Check each value, header, and UTC format |
| `COPY FROM` cannot find file | CSV file is not on the machine/container running **cqlsh** | Place the file in the right location and use an absolute path readable by cqlsh |
| `CREATE TABLE IF NOT EXISTS` runs but schema does not change | Table already exists with an older structure | Run `DESCRIBE TABLE`; apply schema updates via deliberate migrations |

### 10.1. Avoid Hard-to-Control Habits

- Do not use `ALLOW FILTERING` to mask missing partition key errors; it can drastically increase scanned data.
- Do not run `SELECT *` across large tables in production just to "peek at data." In the lab, stick to `SELECT` by partition key.
- Do not treat `TRUNCATE` or `DROP KEYSPACE` as harmless cleanup steps: they delete data at large scale. In the lab keyspace, only run them when certain the environment and data are yours to wipe.
- Do not assume an `INSERT` succeeded as intended just because cqlsh printed nothing: read the partition back and compare keys/values.
- Do not copy a `SimpleStrategy` and RF=1 schema from the lab onto a multi-node cluster without designing replication, consistency, and access controls.

## 11. Reinforcement Exercises

**Exercise 1 — Modifying Data:** add a seventh order for customer `...0002` in November. Use a timestamp in November and a non-existent `order_id`. Re-run the query for that partition and verify it now contains an additional row in proper chronological order.

**Exercise 2 — Distinguishing Keys:** create an order with the **same `customer_id + order_month + ordered_at`** as an existing order, but a new `order_id`. Question: is this a new row or an upsert? Then write again with the exact old `order_id` to compare. *Hint:* a row is identified by its entire primary key.

**Exercise 3 — Partition Boundaries:** try querying by `customer_id` alone and explain why `order_month` is missing. Propose changes to the **query pattern** or read model if the application needs a customer's history across multiple months.

**Exercise 4 — CSV:** create an `orders.csv` file with at least two new rows, run `COPY FROM`, check import output, and verify with a `SELECT` containing the full partition key.

**Exercise 5 — Spring Data:** sketch an entity with a composite key and a repository query to fetch orders in a month. Verify that mapped fields match CQL column names; explain why a simple `findByStatus` method is insufficient for this table.

### Self-Check Questions

1. **Why must you create a keyspace before creating a table?** Because tables belong to a keyspace; the keyspace defines the namespace and data replication strategy.
2. **How many partition key components does `PRIMARY KEY ((customer_id, order_month), ordered_at, order_id)` have?** Two: `customer_id` and `order_month`. The remaining two columns are clustering columns.
3. **Why don't orders from the same customer in two different months land in the same partition?** Because `order_month` is part of the partition key.
4. **Does re-running an `INSERT` with the exact same full primary key create a second row?** No; it is an upsert on the same row.
5. **Why does `COPY FROM '/tmp/orders.csv'` inside a container report file not found even though the file exists on the host?** Because paths are resolved against the filesystem where the **cqlsh client** is executing.
6. **If a query works in cqlsh yet fails in the repository, what should you check first?** Check connection settings, keyspace, datacenter, primary key/data-type mapping, and the actual CQL emitted by the application.

## References

- [Apache Cassandra — Getting Started](https://cassandra.apache.org/doc/stable/cassandra/getting-started/index.html): starting Cassandra and basic tools.
- [Apache Cassandra — cqlsh](https://cassandra.apache.org/doc/stable/cassandra/managing/tools/cqlsh.html): connecting, shell commands, `COPY`, and running scripts.
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): `CREATE KEYSPACE`, `CREATE TABLE`, and `PRIMARY KEY`.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): `INSERT`, `SELECT`, `WHERE`, `ORDER BY`, and `LIMIT`.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven table design and controlling partition size.
- [Spring Data for Apache Cassandra — Reference Documentation](https://docs.spring.io/spring-data/cassandra/reference/): entity mapping, repositories, and templates.
