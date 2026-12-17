# Roles of Designers, Developers, Administrators, and End Users

A Database Management System (**DBMS**) can store millions of records, execute SQL statements, and coordinate many concurrent transactions. However, DBMS software does not decide on its own which data matters to the business, who is permitted to view data, or how an order should change status. That is the job of the people who design, build, operate, and use the system.

In a database project, four common role groups are **database designers**, **developers**, **database administrators (DBAs)**, and **end users**. They perform different tasks, yet all are affected when data is inaccurate, queries are slow, or service goes down.

After this lesson, learners will be able to:

- Distinguish the goals, decisions, and work artifacts of the four role groups.
- Explain how these roles collaborate when building table structures, keys, constraints, queries, and transactions.
- Identify whom to involve when issues arise involving data, performance, access control, or disaster recovery.
- Analyze a realistic scenario to propose clear responsibilities and collaboration steps.

## 1. The Big Picture: Who Does What with the Database?

Consider an online store: customers place orders for products, warehouse staff confirm quantities, accountants review revenue, and the application service records orders. Each party views the same data from a different angle.

| Role | Core Question | Typical Work and Deliverables |
|---|---|---|
| **Database designer** (*data modeler*) | What data must be stored and how should it be organized and linked to preserve meaning? | Entity–relationship models, table or document schemas, keys, constraints, data conventions. |
| **Developer** (*application/database developer*) | How will the application read, write, validate, and process data? | APIs, queries, transaction flows, error handling, connection code, and tests. |
| **Database administrator** (*DBA*) | Is the data system secure, available, performant, and recoverable? | DBMS configuration, technical accounts/privileges, backups, recovery, monitoring, maintenance, and performance support. |
| **End user** | Does the system help complete tasks and provide accurate information? | Entering, looking up, verifying, consuming, or analyzing data; reporting requirements and business bugs. |

These are **roles**, not necessarily four separate individuals. In a small team, one engineer may design the model, write the application, and operate the DBMS. In larger organizations, each role may split further into data architects, database engineers, operations teams, security specialists, and diverse user groups. Regardless of org chart, these responsibilities must be clearly assigned.

```mermaid
flowchart TD
    U["End users: requirements and feedback"] --> D["Designer: data model and rules"]
    U --> P["Developer: features and data access"]
    D <--> P
    D <--> A["DBA: DBMS deployment and operations"]
    P <--> A
    P --> U
    A --> S[("Running database")]
    P --> S
```

This diagram illustrates **two-way collaboration**. User needs initiate design; design guides implementation; operational constraints may require adjusting models or queries; feedback from applications and users continuously improves the system.

## 2. Database Designer: Turning Business Requirements into a Data Model

Designers explore business entities, attributes, and relationships. For example, a store has **customers**, **products**, **orders**, and **order line items**. Each customer can place many orders; one order can contain many line items; one product can appear across many orders.

### 2.1. Three Common Design Levels

1. **Conceptual model:** identifies entities, relationships, and business rules in language easy to discuss with users. For example: "An order belongs to one customer."
2. **Logical model:** defines tables, columns, primary keys, foreign keys, logical data types, and normalization. For example: separating `orders` and `order_items` so order-level info is not repeated on every line item.
3. **Physical design:** translates the schema into a specific DBMS, choosing data types, indexes, and storage settings tailored to query patterns and scale. This step typically requires collaboration with developers and DBAs.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        string email
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime created_at
        string status
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        decimal current_price
        integer stock
    }
    ORDER_ITEMS {
        bigint order_id FK
        bigint product_id FK
        integer quantity
        decimal price_at_order
    }
```

The diagram illustrates core relationships; implementation still requires deciding how to identify each line item—using a composite key or surrogate key—along with additional constraints. Although users often say "an order contains many products," the designer must clarify that **order line item** is the entity recording quantity and unit price at order time.

### 2.2. Design Also Establishes Meaning and Integrity

A sound design answers concrete questions:

- **Identity:** a product has internal ID `product_id`; must product code `sku` also be unique?
- **Links:** should it be possible to create an order for a non-existent customer? Foreign keys help prevent this.
- **Valid values:** must `quantity` be positive; can `price` and `stock` be negative?
- **History:** if product prices change tomorrow, which price should today's order preserve? Typically `price_at_order` must be stored on the line item.
- **Future changes:** how will discontinued products, refunds, or order adjustments be handled without losing history?

Example of part of a product table design in a relational DBMS:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    stock INTEGER NOT NULL DEFAULT 0
        CHECK (stock >= 0)
);
```

The **primary key** identifies each record; `UNIQUE` prevents duplicate SKUs; `NOT NULL` and `CHECK` block certain invalid values. Still, `CHECK (stock >= 0)` **does not automatically solve all overselling scenarios**: how the application updates stock when multiple customers buy concurrently must still be designed carefully.

Designers also need to understand **relational vs. non-relational** models. An application with rich relationships and strict constraints often fits a relational database. Document data whose structure varies by item type may fit a *document database*. Decisions must examine how data is read, updated, linked, consistency needs, and operational capabilities; do not assume non-relational databases lack transactions.

**Responsibility boundary:** designers propose data organization and clarify rules with business owners; they should not guess unconfirmed business policies. Even the best schema still relies on developers using it properly and DBAs keeping operations stable.

## 3. Developer: Turning the Data Model into Application Behavior

Developers build the layer connecting end users and the database. Their work goes beyond calling `SELECT`, `INSERT`, `UPDATE`, or `DELETE`. The goal is ensuring **every business action touches the right records, under the right permissions, in the right order**, even when errors occur or many users act concurrently.

### 3.1. Core Responsibilities

- **Implementing data access:** writing queries, APIs, data-access layers, pagination, filtering, and aggregations aligned with the agreed model.
- **Application-layer authentication and authorization:** verifying who the requester is and whether they are authorized to view/edit a specific resource, even when the DB connection account can access many rows.
- **Input protection:** validating types and value ranges, and using parameterized queries rather than concatenating raw user strings to mitigate SQL injection.
- **Transaction management:** defining which operations must succeed or fail together; handling locks, conflicts, and isolation levels where needed.
- **Connection management:** using connections and connection pools properly, setting timeouts, and closing or returning connections to the pool when finished.
- **Safe evolution:** writing migrations for schema changes, testing functional and concurrent flows, monitoring errors and query times, and partnering with DBAs on optimization.

### 3.2. Example: Handling Two Requests for the Last Item

Suppose only **one** unit of `SP-101` remains in stock. Two customers click order nearly simultaneously. If the application simply runs `SELECT stock`, sees `1`, and decides in two separate processes to create orders, both may proceed based on stale information.

One approach in a relational database is performing a **conditional update inside a transaction**:

```sql
BEGIN;

UPDATE products
SET stock = stock - :quantity
WHERE sku = :sku
  AND stock >= :quantity;

-- Application code must check the updated row count:
-- 0 rows: not found or insufficient stock -> ROLLBACK.
-- 1 row: proceed to create order and order items.

-- INSERT INTO orders (...);
-- INSERT INTO order_items (...);

COMMIT;
```

This is a **workflow outline**, not runnable SQL verbatim: branching decisions belong in application code or appropriate procedures. Developers must validate `:quantity` is a positive integer, check actual modified row counts, roll back on any failure, avoid recording payment/order success before transaction commit, and handle retries idempotently to prevent duplicate orders.

Transactions help satisfy the **ACID** properties: *atomicity*, *consistency*, *isolation*, and *durability*. However, exact isolation levels and concurrent transaction behavior vary across DBMSs; developers must test realistic concurrency scenarios rather than assuming a bare `BEGIN` protects every business rule automatically.

### 3.3. Developer Responsibility for Performance

Suppose an admin page needs a customer's 20 most recent orders. The developer writes a filtered, bounded query:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 20;
```

On large tables, this query may need a matching index, such as on `(customer_id, created_at DESC)`. Designers, developers, and DBAs evaluate together based on execution plans and access frequency: indexes can speed up reads yet consume storage and add update overhead on writes. **Database optimization is collaborative**—responsibility for slow queries cannot simply be handed off solely to the DBA.

## 4. Database Administrator (DBA): Keeping the System Reliable

The DBA is technically responsible for the DBMS environment from deployment through maintenance, monitoring, and incident response. Exact duties vary by organization: some tasks are handled directly by DBAs, others jointly with platform, operations, security teams, or managed database providers.

### 4.1. Typical Task Groups

| Task Group | What the DBA Typically Performs or Coordinates |
|---|---|
| **Installation and configuration** | Selecting versions, configuring memory/connections, provisioning dev, staging, and production environments. |
| **DBMS accounts and privileges** | Creating access roles, enforcing least privilege, managing service accounts, helping protect credentials. |
| **Backup and recovery** | Designing backup schedules, verifying backups, running restore drills, defining acceptable recovery windows and data loss tolerances. |
| **Monitoring and troubleshooting** | Tracking CPU, RAM, disk, connections, slow queries, lock waits, errors, and storage growth. |
| **Performance and scalability** | Analyzing query plans, index health, configuration, partitioning, or read replicas where appropriate. |
| **Updates and availability** | Planning DBMS upgrades, config changes, replication, failover during outages, and service restoration. |

### 4.2. Backup and Recovery: Two Different Questions

The DBA and system owners must clarify:

- **RPO (Recovery Point Objective):** how much data loss (measured in time) can the business tolerate in an outage? For instance, a 15-minute RPO is a *design target*, not an automatic guarantee just because backups are enabled.
- **RTO (Recovery Time Objective):** how quickly must the system be restored after an outage? A 2-hour RTO is meaningful only if actual recovery procedures can achieve it.

Having backups without ever **testing a restore** is not enough to trust that data can be recovered in time. Likewise, **replication** (copying data to standby nodes) helps serve reads or failover during outages, yet accidental deletes or bad updates can also replicate; replication does not replace backups.

### 4.3. DBMS Privileges vs. Application Permissions

Suppose both the e-commerce app and a reporting tool need order data. The DBA can grant the reporting account **read-only** permissions on allowed tables or views, while the application account gets only the privileges needed for its operations.

```sql
-- Illustrative example; syntax and privilege models vary by DBMS.
GRANT SELECT ON orders TO reporting_role;
```

Granting table read access **does not replace filtering sensitive data**. In practice, you may need column-restricted views, row-level security, separated reporting stores, or API-layer access controls. The DBA manages technical DBMS privileges, whereas deciding "can employee A view customer B's orders?" typically requires business rules enforced by developers at the appropriate layer.

**The DBA does not necessarily write all application SQL** and does not decide when customers qualify for refunds. They contribute capabilities, constraints, risk signals, and operational measures so teams can choose the right approach together.

## 5. End Users: Providing Requirements, Creating and Consuming Value

End users interact directly with the application or data to accomplish work. They might not know SQL, yet many critical rules can only be clarified through their domain expertise.

### 5.1. Common User Groups

| User Group | Example in Sales System | Typical Needs and Responsibilities |
|---|---|---|
| **Operational users** | Warehouse staff, cashiers, customer support | Enter and update records properly; spot discrepancies, use assigned features correctly. |
| **Customers / end consumers** | Shoppers on the website | Browse products, place orders, track status, protect personal accounts. |
| **Analysts** | Revenue reporting specialists | Query or review reports, understand metric definitions and data freshness; do not arbitrarily alter source data. |
| **Decision makers** | Store managers | Use data to determine restocking needs, business targets, and rule updates. |

In some organizations, analysts write SQL directly against a data warehouse; in others, users interact only with UI screens. These usage patterns carry different permissions and risks. **Having the technical ability to query data does not mean having permission to view all data.**

### 5.2. How End Users Participate in Design

For example, a request to "view monthly revenue" sounds simple, yet requires clarifying:

- Is **revenue** counted from newly placed orders, paid orders, or delivered orders?
- How are refunded orders accounted for?
- Is reporting grouped by order date, payment date, or revenue recognition date?
- Must numbers update in real time, or is a delay of a few minutes acceptable?

If these questions go unanswered, designers may omit fields or relationships; developers may write syntactically valid queries with the wrong meaning; DBAs may run a stable system whose reports are still unusable. End users or **business owners** are responsible for confirming business definitions, testing features, and reporting anomalous data.

Users also support data quality by entering accurate inputs, avoiding credential sharing, and reporting bugs through proper channels. Still, responsibility for bad data should not be dumped entirely on users: applications must validate inputs and the DBMS must enforce key constraints.

## 6. Collaborating Across the Lifecycle of a Change

Suppose the store wants to add **pre-ordering out-of-stock products**. The new rule impacts how stock is stored and checked, order statuses, reports, and permissions.

| Stage | Lead or Primary Participants | Questions to Resolve |
|---|---|---|
| **1. Requirements definition** | End users/business owners, with designer and developer | When are pre-orders allowed? Do pre-orders count as revenue or reserve inventory? |
| **2. Data design** | Designer, consulting developer and DBA | What new statuses, tables, or constraints are needed? How is legacy order data protected? |
| **3. Feature implementation** | Developer, collaborating with designer | How does the API validate rules, write orders, and handle concurrency? |
| **4. Data deployment** | Developer and DBA following team processes | How to run migrations without downtime, long table locks, or data corruption? |
| **5. Testing and acceptance** | Developer, end users, designer; DBA supports load/recovery | Do regular and pre-orders obey rules? Any reporting or performance impacts? |
| **6. Operations and iteration** | DBA/ops with developer; user feedback | Are there errors, slow queries, storage spikes, or mismatched metrics post-release? |

This table shows **a common division of work**, not a rigid mandate for every company. In small systems, one person may wear multiple hats; when handling sensitive data or strict availability requirements, security, compliance, product, and operations specialists also participate.

### Clarifying Responsibilities Through Failure Scenarios

**Scenario 1: two products appear with the same `sku`.** The designer confirms whether SKUs must be unique per business rules and specifies the constraint; the developer validates inputs and surfaces clear error messages; the DBA helps inspect existing duplicates and safely roll out the constraint; users confirm how duplicate SKUs should be resolved.

**Scenario 2: a customer can view another customer's orders.** This is a high-priority authorization incident. The developer checks resource access controls against authenticated identity and business rules; the DBA checks DBMS permissions and signs of anomalous queries; business owners confirm allowed visibility scope; users report the issue without sharing mistakenly exposed info.

**Scenario 3: reports slow down as data grows.** The developer inspects queries and the volume of data actually needed; the DBA inspects execution plans, indexes, configs, and system load; the designer evaluates the data model and aggregation needs; analysts confirm acceptable freshness and latency. Only with measurements in hand do teams choose fixes like query tuning, indexing, pagination, or offloading analytics.

**Scenario 4: order data is accidentally deleted.** The DBA/ops team triggers data protection and recovery procedures per plan, avoiding ad-hoc actions that destroy forensic evidence; developers help assess affected scope and application impact; designers verify post-restore consistency; business owners validate outcomes. Recoverable timestamps depend on backups, transaction logs, and actual architecture.

## 7. Easily Confused Boundaries

| Common Misconception | More Accurate Understanding |
|---|---|
| "The designer just creates tables and is done." | Design spans the lifecycle: understanding business rules, choosing keys/constraints, evaluating queries, and evolving structures as needs change. |
| "Developers only read and write data." | They are also responsible for app-layer authorization, transactions, error handling, input validation, and performance of app-generated queries. |
| "The DBA will fix every database-related issue." | DBAs support infrastructure and operations; business rule bugs, app queries, and schema design require cross-role collaboration. |
| "If the app requires login, the data is secure." | Authentication only proves identity; **action- and resource-level authorization**, least-privilege DBMS grants, and data protection are also required. |
| "Users do not need to be involved in design." | Only domain experts can confirm key rules and definitions, such as revenue formulas or return policies. |
| "A cloud DBMS handles all DBA work automatically." | Managed services offload some infrastructure tasks, yet teams still decide permissions, retention policies, recoverability, performance, and cost. |

A practical rule is distinguishing **who decides business rules**, **who implements rules in models and code**, and **who ensures the runtime environment executes those rules reliably**. Responsibilities may be shared, but every major decision needs clear ownership.

## 8. Self-Check

**Question 1.** The system needs a new "return reason" field, and certain order types cannot be returned. Who should participate, and in what reasonable order?

**Suggested Answer:** End users/business owners confirm eligibility rules and allowed values; the designer specifies the field, relationships, and constraints; the developer updates UI/API and transactions; the DBA helps deploy the migration and monitor production. End users test and verify the outcome.

**Question 2.** A warehouse employee logs in validly yet accesses the URL for an order belonging to a different branch. Whose responsibility does this bug fall under?

**Suggested Answer:** First check business authorization rules and enforcement code at the application layer; also audit DBMS privileges, access paths, and logs. Business owners, developers, and DBA/security teams must collaborate—authentication alone is never sufficient.

**Question 3.** A database runs daily backups, yet no restore drill has ever been performed. Can you guarantee a 30-minute RTO and at most 5 minutes of data loss?

**Suggested Answer:** No. You must establish RTO/RPO and validate them against backup configuration, transaction logs, restore procedures, and real drills. Daily backups alone, without other measures, cannot guarantee at most 5 minutes of data loss.

**Question 4.** A reporting page loads quickly yet calculates "revenue" by summing all orders, including cancelled ones. Who is responsible for fixing it?

**Suggested Answer:** Business owners/analysts confirm the true definition of revenue; designers check which fields and statuses must be stored; developers fix query logic and tests; DBAs get involved if the fix affects performance or reporting infrastructure. Fast execution does not prove correct results.

## Summary

In a database system, the **designer** defines data structure and rules; the **developer** implements access and update behavior; the **DBA** ensures the DBMS operates securely, performantly, and recoverably; and **end users** supply requirements, generate data, and validate business accuracy.

Whenever working with tables, keys, normalization, SQL, transactions, concurrency control, indexes, or connections, always ask: **who defines the data's meaning, who implements the processing mechanisms, who operates the system, and who verifies the results are right?** Answering those four questions clearly turns a database into a reliable system serving real work.
