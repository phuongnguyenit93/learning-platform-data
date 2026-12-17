# Operational Databases, Data Warehouses, and Data Lakes: Overview of Roles

A retail system must perform several jobs simultaneously: receive orders and deduct inventory the moment a customer buys; answer "is monthly revenue rising or falling?"; and retain view events, search queries, and application logs for later behavioral analysis. These jobs differ in **purpose**, **access patterns**, **acceptable latency**, and **data management**. Consequently, not all data should be handled by the same storage system and query style.

Within the **Database Architecture** chapter of the **DATABASE_FUNDAMENTALS** module, three core concepts are:

- **Operational database:** serves day-to-day application operations.
- **Data warehouse:** organizes data for reporting, analysis, and multi-dimensional comparison.
- **Data lake:** stores diverse data, often including raw data, so it can be processed and explored for varied future needs.

This lesson focuses on overall roles, how the three components work together, and selection criteria. Topics such as tables, keys, constraints, SQL, transactions, concurrent access, indexing, and operations map onto each corresponding workload.

## 1. Why Distinguish Different Data Stores?

Consider three requests from the same company:

| Request | Key Characteristics | Where Typically Handled |
| --- | --- | --- |
| "Customer 42 just placed order 101. Confirm the order, update status, and check sellable quantity." | Per-record reads/writes, many concurrent requests, data must be immediately accurate inside the transactional workflow. | Operational database and related transactional services. |
| "What was the total value of paid orders by day, sales channel, and customer segment over 12 months?" | Scanning, grouping, and joining large datasets; historical analysis tolerating defined sync latency. | Data warehouse or equivalent analytical platform. |
| "Store search events, logs, partner CSV files, and product images for later analysis." | Diverse formats, high volume, future uses not yet fully defined. | Data lake with appropriate processing and governance tools. |

A single database **can** serve multiple needs at once, especially while a system is small. Splitting into specialized components is an **architecture decision driven by needs**, not a mandatory rule for every application.

## 2. Operational Database: Keeping the Application Running Correctly

An **operational database** is where an application reads and writes data to handle ongoing business workflows: sign-ins, ordering, payments, account management, inventory, or appointments. Typical work consists of small operations requiring fast responses across many concurrent users or processes.

This workload is commonly called **OLTP (Online Transaction Processing)**. "Transaction" here emphasizes processing business tasks with consistency requirements; it does not mean every operation must be a multi-statement SQL transaction.

### 2.1. Characteristics of Operational Workloads

- **Frequent reads/writes:** creating orders, editing addresses, changing statuses, adjusting inventory.
- **Lookup by identifier:** knowing `order_id` or `customer_id` to retrieve a few related records.
- **Fast response:** applications must respond fast enough for user interactions; exact latency targets depend on system requirements.
- **Integrity:** primary keys, foreign keys, type checks, constraints, and business rules limit invalid states.
- **Concurrency and transactions:** multiple requests may update the same data; the DBMS and application design must coordinate to avoid lost updates or partial writes.

For example, a simple relational design might use two tables:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Operational statements typically target a specific order:

```sql
SELECT order_id, customer_id, status, total_amount
FROM orders
WHERE order_id = 101;
```

This is illustrative SQL, not a complete retail schema. Real deployments must also design order line items, payments, refunds, status validation, and change auditing. Updating multiple related tables may require a **transaction**; calling an external payment service requires separate coordination because one DBMS transaction does not span external systems automatically.

### 2.2. Must an Operational Database Use SQL?

**No.** PostgreSQL, MySQL, and many relational DBMSs fit operational workloads well, yet a document or key-value store can also serve operational workloads if it meets access patterns and consistency requirements. "Operational" describes the **role and workload**, whereas "relational," "document," and "key-value" describe the **data model**.

### 2.3. Why Avoid Running Very Heavy Reports Arbitrarily on Customer-Facing Databases?

A query scanning millions of orders and aggregating across years can contend for **CPU, memory, I/O, connections, and storage resources** with live checkout operations. Depending on the DBMS and isolation level, it may also affect locks or snapshot retention.

When analytical load grows large, offload work to read replicas, a data warehouse, or a dedicated analytical engine. Read replicas reduce load in some scenarios, though you must still evaluate replication lag, query types, and resources; a replica does not automatically become a cleaned, integrated data warehouse.

## 3. Data Warehouse: Answering Analytical and Reporting Questions

A **data warehouse (DWH)** is a system that gathers, standardizes, and organizes data from one or more sources to support **analysis**, **reporting**, **dashboards**, and business decisions. It focuses on historical exploration, data integration, and producing consistently defined metrics.

Analytical workloads are commonly called **OLAP (Online Analytical Processing)**: querying many records, filtering over time, grouping along analytical dimensions, computing sums/averages, and comparing periods. OLAP is a **workload category**, not the mandatory name of a specific storage product.

### 3.1. From Individual Orders to the Business Picture

An operational database answers:

> "What is the current status of order 101?"

A data warehouse typically answers:

> "On each day of the month, what is the total value of orders in paid status, broken down by sales channel?"

To answer this, a data warehouse may integrate information from order systems, payment gateways, CRM, marketing, and reference tables, while standardizing time zones, currencies, customer IDs, or channel names.

Consider an analytical table `fact_orders` whose **grain** is defined as **one row per order**:

| order_id | order_date | sales_channel | customer_segment | current_status | gross_amount (VND) |
| ---: | --- | --- | --- | --- | ---: |
| 101 | 2026-12-01 | Web | New | paid | 500.000 |
| 102 | 2026-12-01 | App | Returning | cancelled | 200.000 |
| 103 | 2026-12-02 | Web | Returning | paid | 100.000 |

In this example, `gross_amount` is the recorded gross order amount and **is not treated as accounting revenue**. The convention used here counts only orders where `current_status = 'paid'`, without handling refunds, partial payments, or post-order-date status changes. Every real-world metric needs an explicit business definition.

Querying total value of orders currently in `paid` status by **order date**:

```sql
SELECT
    order_date,
    SUM(gross_amount) AS paid_order_value
FROM fact_orders
WHERE current_status = 'paid'
GROUP BY order_date
ORDER BY order_date;
```

Result with the hypothetical dataset:

| order_date | paid_order_value (VND) |
| --- | ---: |
| 2026-12-01 | 500.000 |
| 2026-12-02 | 100.000 |

If order 101 is refunded or adjusted the next day, **the result can change** once warehouse data synchronizes. To report "status exactly as of end-of-day each day," you need state snapshots, change history, or an appropriate temporal model; storing only `current_status` is insufficient to reconstruct past checkpoints.

### 3.2. What Are Fact, Dimension, and Data Mart?

In a relational data warehouse, an analytical model typically includes:

- **Fact table:** stores quantities, monetary amounts, transaction counts, or measurements tied to a defined grain—for example, one row per order or one row per order line item.
- **Dimension table:** describes objects used for filtering or grouping, such as customers, products, dates, locations, and sales channels.
- **Data mart:** an analytical dataset organized for a specific business domain or team, such as revenue, HR, or product.

For instance, if a fact table is at **order-line grain**, summing an `order_total` repeated across every line item can cause **double-counting revenue**. Always verify grain before writing `SUM` or joining tables.

A data warehouse does not strictly require a *star schema*, yet fact and dimension concepts are helpful for organizing clean analytical queries.

### 3.3. Why Warehouse Design Usually Differs from Operational Design

Operational systems typically optimize for small updates, integrity, and key lookups. Analytical systems typically optimize for **large data reads, columnar aggregation, and parallel execution**. Thus, many analytical engines use columnar storage, compression, time partitioning, and distributed execution.

These are **design tendencies**, not rigid laws: operational DBMSs can run analytics too, and warehouses can support updates and transactions depending on the product.

## 4. Data Lake: Storing Diverse Data for Processing and Exploration

A **data lake** is a storage architecture holding datasets in multiple formats, typically on object storage or distributed file infrastructure. It is useful when an organization needs to retain **raw and semi-structured data**, onboard new sources flexibly, or support analytics, data science, and machine learning.

Examples of data stored in a lake:

| Data Type | Examples | Potential Uses |
| --- | --- | --- |
| Structured | CSV or Parquet exports of orders, products, inventory. | Joining and analyzing source data, historical archiving. |
| Semi-structured | JSON logs, `add_to_cart` events, API payloads. | Behavioral analysis, error diagnostics, user journeys. |
| Unstructured | Product images, PDF documents, audio recordings (when permitted). | Search, content extraction, machine learning training. |

Illustrative object layout:

```text
lake/
  raw/
    orders/ingest_date=2026-12-15/part-001.json
    clickstream/event_date=2026-12-14/part-001.json
    products/images/A12.jpg
  standardized/
    orders/order_date=2026-12-14/part-001.parquet
  curated/
    sales/daily_order_value/part-001.parquet
```

These folder names are **illustrative conventions**. Not every storage system has physical directories in the traditional sense; on object storage, they may simply be object key prefixes. Date partitioning only helps if it aligns with read patterns and data scale.

### 4.1. Schema-on-Read vs. Schema-on-Write

A common distinction:

- **Schema-on-write:** data is validated and transformed to match an expected structure before or during writing to a data layer. Tightly governed data warehouses commonly follow this approach.
- **Schema-on-read:** data can be stored raw first; at read time, analytical engines interpret and apply the corresponding schema. Data lakes readily facilitate this pattern.

These are **processing pipeline choices**, not mutually exclusive rules. A data lake can hold tables with strict schema enforcement, while a data warehouse can ingest raw data into staging areas prior to transformation.

**Storing files does not mean you can immediately query them with SQL.** Reading lake data usually requires compute/query engines, format readers, a metadata catalog, and access controls. Across multiple sources, maintaining quality, discoverability, and lineage is essential for a lake to be truly useful.

### 4.2. Is a Data Lake a Place to Dump Everything Indefinitely?

No. You must govern what data is permitted, its sensitivity level, retention period, storage footprint, access permissions, and deletion procedures. "Storing raw" **does not** waive security controls, licensing obligations, or personal-data protections. Without a catalog, conventions, and governance, a data lake can degrade into an untrusted, hard-to-search, costly file dump.

## 5. How the Three Components Work Together in One Architecture

In a retail system, the **operational flow** and **analytical flow** are often separated:

```mermaid
flowchart LR
    A["Retail Application"] -->|Read / write orders| B[("Operational DB")]
    B -->|Batch or CDC| C["Ingest and transform data"]
    C --> D[("Data Warehouse")]
    C --> E[("Data Lake")]
    F["Logs, page views, CSV, other files"] --> E
    E -->|Filter, validate, standardize| G["Lake data processing"]
    G --> D
    D --> H["BI / Dashboards / Reports"]
    E -->|Via suitable engine| I["Data Exploration / ML"]
```

This diagram shows **one possible architecture**: not every system needs all three stores, nor must data pass through a lake before entering a warehouse. You can sync directly from an operational DBMS to a warehouse, use a lake as a raw landing zone, or ingest different datasets along separate paths.

Typical sequence:

1. A customer places an order in the app. The business service validates rules and writes the order to the **operational DB**.
2. An ingestion system captures new orders or status changes from the operational source. If raw audit trails are needed, it can write those records/events to the **data lake**.
3. Processing steps standardize status names, currencies, dates, record types, and deduplicate entries.
4. Validated, modeled data is loaded into the **data warehouse** for reporting.
5. Dashboards query metrics from the warehouse; data scientists can explore historical/raw events via lake query engines.

When an order changes in the operational system, warehouse reports may not update instantaneously. **Freshness** of analytical data depends on frequency, latency, errors, and sync policies of the data pipeline.

## 6. ETL, ELT, Batch, Streaming, and CDC: Where Does Data Flow?

The layer connecting systems is often called a **data pipeline**. These terms describe distinct activities, not interchangeable labels.

| Term | Meaning | Example |
| --- | --- | --- |
| **Extract** | Read data from a source. | Pull order changes from the operational system. |
| **Transform** | Clean, cast types, map codes, deduplicate, standardize, and compute derived values. | Normalize `PAID`/`paid` status; unify currencies. |
| **Load** | Write data into a destination. | Load `fact_orders` into the warehouse. |
| **ETL** | Extract → Transform → Load: transform before loading into the analytical target. | Standardize data in a processing tier, then write reporting tables. |
| **ELT** | Extract → Load → Transform: load data first, transform inside the target platform. | Land staging tables, then run SQL to build analytical tables. |
| **Batch** | Process in scheduled chunks, e.g., every 15 minutes or end of day. | Generate nightly reports. |
| **Streaming** | Process event streams continuously or near-continuously. | Ingest app events in micro-batches as they occur. |
| **CDC (Change Data Capture)** | Capture source changes—inserts, updates, deletes—via logs or equivalent mechanisms. | Detect order 101 moving from `pending` to `paid`. |

**CDC does not automatically guarantee warehouse accuracy.** Pipelines must still handle duplicate events, out-of-order arrivals, deletions, historical backfills, replay errors, and recovery from interruptions. If an order appears twice in a fact table due to a replay, summing revenue will be wrong; you need **idempotency**, stable keys, or proper upsert rules.

### 6.1. Event Time vs. Ingestion Time

Do not confuse:

- **Event time / business time:** when the transaction or event actually occurred.
- **Ingestion time:** when the analytical system received the record.
- **Processing time:** when the compute job processed the record.

For example, an order is placed at 23:58 on Dec 14, yet the analytical pipeline receives it at 00:05 on Dec 15. A report for "orders placed on Dec 14" must group by **order event timestamp** in the agreed business time zone, rather than accidentally grouping by ingestion time.

For late-arriving data or subsequent mutations, reporting architectures may need to **recompute prior windows** or maintain snapshots/history. Any "near real-time reporting" goal must include an allowed lag threshold, correction strategy, and monitoring.

### 6.2. Data Quality in Pipelines

Minimum checks worth considering:

- **Completeness:** are dates, records, customer IDs, or mandatory fields missing?
- **Uniqueness:** are multiple rows for an `order_id` valid updates or duplicate ingestions?
- **Validity:** are monetary amounts unexpectedly negative, statuses outside allowed lists, or dates malformed?
- **Consistency:** do order and payment records share the same ID conventions, currencies, and time zones?
- **Timeliness:** how far behind current time is the latest ingested data; have any runs failed?

Defining whether bad data is dropped, quarantined, or retained with warning flags is part of **pipeline design**, requiring observability and replayability.

## 7. Direct Comparison

| Criterion | Operational Database | Data Warehouse | Data Lake |
| --- | --- | --- | --- |
| **Primary purpose** | Running current business operations. | Consistent analysis and reporting. | Storing and exploring diverse data, including raw. |
| **Typical queries** | Fetch/update a few records by key; execute transactions. | Filter, join, group, aggregate across large datasets. | Read, explore, process files/events; queries depend on engine. |
| **Typical data** | Business entities and current states. | Integrated, standardized, modeled historical data. | CSV, JSON, Parquet, logs, images, other source data. |
| **Structure** | Typically structured with constraints for correctness. | Typically well-defined analytical tables or models. | Ranges from raw to curated; schemas applied per layer. |
| **Updates** | Continuous, many small requests. | Batch, micro-batch, or streaming loads depending on architecture. | Appending files/events; updates/deletes depend on format, engine, and governance. |
| **Freshness** | Serves the state apps must see per consistency contract. | Depends on pipeline schedule and latency; can be near real-time. | Depends on ingestion and processing; no universal guarantee. |
| **Integrity and transactions** | Usually essential for business write operations. | Needs metric accuracy and model rules; transactions vary by engine. | Depends on file/table formats and technology used. |
| **Typical optimizations** | Low operation latency, concurrent writes, selective lookups. | Column scans/reads, aggregations, historical queries. | Storage cost, format flexibility, large-scale processing. |

**Note:** this table describes **common roles**, not hard technical limits. A single product or platform may fulfill multiple roles, but evaluate it realistically by testing queries, load, transactional features, cost, and operational demands.

## 8. Where Do Data Lakehouse and Data Mart Fit?

Two terms frequently appear in modern data architecture:

A **data lakehouse** aims to combine the flexibility and storage economics of a data lake with table management and analytical querying close to a data warehouse. It usually relies on **table formats and metadata** enabling features such as versioning, updates/deletes, schema enforcement, or transactions depending on the technology. Not every folder of Parquet files is automatically a lakehouse, and ACID guarantees must be verified per engine.

A **data mart** is an analytical subset serving a specific department or business domain—such as revenue, HR, or product marts. It can reside inside a data warehouse, be built on a lakehouse, or exist as an independent dataset. A data mart does not become a new operational source of truth merely because a dashboard reads it.

A platform may both retain raw files and expose governed tables for SQL queries; hence **marketing names alone do not define a component's role**. Inspect incoming data, access contracts, update semantics, data quality, and consumers.

## 9. Examples of Architectural Decisions by Scale

### Case A — Small Application, Single Data Source

An appointment-booking app has a few thousand appointments and only needs a daily "bookings per day" report:

- The operational DBMS can handle both booking workflows and periodic aggregation queries.
- Add suitable indexes, measure load, and consider summary tables or a read replica if reports cause contention.
- There is **no compelling reason** to operate both a warehouse and a data lake simultaneously.

### Case B — Omnichannel Retail Enterprise

The system has orders, payments, warehouse inventory, CRM, and ad platforms; leadership needs unified reporting:

- Each operational system keeps responsibility for its own business transactions.
- Pipelines integrate, clean, and standardize codes and measurement units.
- A data warehouse or equivalent analytical platform provides a sound place for shared metric definitions and BI.
- A data lake can be added to store event logs, exploratory datasets, and raw records for auditing or reprocessing.

### Case C — Behavioral Analytics and Multi-Format Data

A team needs to retain clickstream events, text files, images, and partner exports:

- A data lake ingests diverse file types under permission, catalog, and lifecycle rules.
- Analytics or ML teams use suitable engines to clean, transform, and extract features.
- Well-defined metrics needed for recurring reports can be published into curated data marts, a warehouse, or governed lakehouse tables.

In all three cases, weigh **data volume, freshness, accuracy, latency, number of sources, team skills, security, operational cost, and recovery complexity**. Adding a new system always adds synchronization, monitoring, and failure handling.

## 10. Risks to Control When Separating Data Stores

### 10.1. Metric Definitions Must Stay Consistent

"Revenue on Dec 01" can mean several things: gross value of orders **placed** that day, total **payments** collected that day, or **recognized revenue** under accounting policy. These calculations yield different numbers.

If the operational source stores only current status and the warehouse simply copies it, querying by **order date** will not necessarily match **cash collected that day**. Define exact event timestamps, refund/cancellation states, currencies, update lag, and change history.

### 10.2. Security and Access Control

- Grant application, pipeline, and analyst accounts **only needed privileges**; BI accounts should generally not alter operational tables.
- Limit copying personal data across every tier; apply masking, minimization, or sensitive-data handling where required.
- Protect data in transit and at rest; control encryption keys, access logs, and retention periods.
- Never assume encrypted or hashed data is automatically **anonymous**; re-identification risk depends on context.

### 10.3. Lineage and Recoverability

**Data lineage** tracks which source tables, transformations, and runs produced a given table or metric. When reports diverge, teams must be able to trace back to source records, locate bugs, and rerun pipelines.

Useful operational metrics include sync lag, ingested/failed record counts, validation failure rates, retry counts, and last-successful-refresh timestamps. For critical data, define backup and restore procedures at each tier; **a data lake does not automatically substitute for operational database backups and recovery plans**.

### 10.4. Consistency Across Tiers

Warehouses and lakes may contain **copies or snapshots from different points in time** than operational databases. For instance, an order cancellation may be committed in the primary system while the warehouse reflects it minutes later.

Reporting interfaces should show data refresh times or expected lag. Immediate business decisions (such as confirming stock availability at checkout) must rely on an authoritative source and appropriate consistency mechanism, not a delayed analytical copy.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "OLTP is the name of a database product." | OLTP describes a transaction-processing workload; many DBMSs can serve it. |
| "A data warehouse is just a raw copy of the operational DB." | Warehouses typically integrate multiple sources, clean data, define metrics, and organize for analytical queries. |
| "OLAP means data is always real-time." | OLAP describes an analytical workload; freshness depends on pipelines and deployment architecture. |
| "A data lake is a SQL database with predefined tables." | Lakes can hold multi-format files; SQL querying requires engines/table formats and metadata catalogs. |
| "Raw data needs no governance." | Raw data still requires access control, lineage, quality checks, retention, and deletion policies. |
| "Once files are in a lake, SQL can automatically join everything." | You need engines able to read the formats, schemas, catalogs, and coherent join logic. |
| "Adding a data warehouse guarantees error-free reports." | Errors can still stem from KPI definitions, source bugs, duplicate loads, lag, and transformation flaws. |
| "Every project needs OLTP, a warehouse, and a lake from day one." | Architecture should grow with verified needs and operational capacity. |

## 12. Self-Check and Application

**Question 1.** The system just received a payment and must immediately update order status. Which component should take priority?

**Suggested answer:** the relevant service's operational database, using proper transactions and state-transition rules; the analytical warehouse syncs afterward according to the chosen freshness policy.

**Question 2.** Management wants quarterly paid-order totals across three sales channels over three years, with data spread across three separate systems. Which architectural approach fits?

**Suggested answer:** integrate and standardize data from all sources into a data warehouse or equivalent analytical platform; align channel codes, time zones, statuses, currencies, and order deduplication rules before aggregating.

**Question 3.** Analysts want to store millions of JSON `product_view` events, product images, and partner exports for varied exploratory research. What is the data lake's role?

**Suggested answer:** store diverse formats and raw data under governance; later use suitable engines/tools to read, standardize, and promote validated data into curated tables or analytical tools.

**Question 4.** An order is placed on Dec 14, but its CDC event reaches the warehouse on Dec 15. To count orders **by order date**, which date must be used?

**Suggested answer:** the order date from the business field after normalizing time zones; ingestion date only reflects when the pipeline received the record.

**Question 5.** This morning's dashboard is missing recent orders even though the order management page shows them all. What should you check first?

**Suggested answer:** pipeline schedules and status, last sync timestamp, CDC/batch lag, failed/quarantined records, and report filters. Do not rush to edit operational data before finding the root cause.

**Question 6.** The warehouse has two rows per order due to a pipeline replay. Why can total order value be wrong, and how should it be fixed?

**Suggested answer:** `SUM` adds both copies; define grain, unique keys, distinguish valid updates from duplicates, and implement safe repeatable (idempotent) loads.

## Key Takeaways

- **Operational DB:** keeps accurate live state for application workflows; prioritizes transactions, integrity, and frequent reads/writes.
- **Data Warehouse:** turns data into an organized, integrated analytical source with clear metric definitions; prioritizes aggregations, history, and reporting queries.
- **Data Lake:** provides flexible storage for diverse data, including raw data, for processing and exploration; requires query engines, catalogs, and governance.

The relationship among the three is driven by **data flow and usage intent**: business operations generate data, pipelines move it to appropriate storage/query layers, and analytics turn it into insights for decisions. When designing, always ask: **who writes, who reads, how fresh must answers be, which rules define correctness, and how much complexity can the team sustainably operate?**
