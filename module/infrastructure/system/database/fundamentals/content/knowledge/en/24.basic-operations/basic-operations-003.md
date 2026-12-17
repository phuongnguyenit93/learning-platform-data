# Creating a Test Database, Accounts, and Sample Dataset

## 1. Why Do We Need a Test Database Environment?

Before releasing a new ordering feature, a development team needs to test SQL statements, constraints, access privileges, and how the application handles data. Testing directly on the production database can alter real data, affect users, or expose sensitive information. A dedicated test environment lets the team verify database behavior within a controlled scope.

For a test environment to be useful, three components must be prepared:

- **Test database:** a database or instance separated from production data, with schemas and settings suited to the testing goals.
- **Test accounts:** database roles granted privileges matching application, migration, or testing responsibilities.
- **Sample dataset:** synthetic data with valid structure and relationships, sufficient to reproduce scenarios under test.

All three components must work together. A separate database still carries risk if the application connects as a superuser. A least-privilege account still yields flawed tests if the sample data lacks valid foreign keys. A rich dataset copied verbatim from production can expose personal data.

This lesson belongs to the **Basic Operations** chapter of **DATABASE_FUNDAMENTALS**. The curriculum builds a foundation in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexes, and principles for selecting, connecting to, and operating data stores. Accordingly, the content focuses on creating a usable database for development and testing, assigning privileges according to the least-privilege principle, and preparing reproducible sample data.

After this lesson, learners can:

1. Distinguish a test database, a test schema, and an instance/database cluster.
2. Create a dedicated PostgreSQL database for testing.
3. Organize owner roles, runtime roles, migration roles, and login accounts.
4. Grant connection, schema usage, table, and sequence privileges following least privilege.
5. Create a sample schema with primary key, foreign key, unique, and check constraints.
6. Load a sample dataset with stable keys that can be rerun without creating duplicate records.
7. Generate deterministic large datasets to test queries and performance.
8. Verify connections, privileges, data relationships, and query results.
9. Keep credentials safe and clean up the test environment within proper scope.

Command and SQL examples use **PostgreSQL**. Concepts such as environment separation, least privilege, fixture data, and reproducibility also apply to other DBMSs, though the exact syntax for managing users, databases, schemas, and privileges varies.

---

## 2. Understanding Test Environment Scope

### 2.1. Instance, Database, and Schema

In PostgreSQL, these three concepts have distinct scopes:

- **Database server/instance:** the PostgreSQL process or service managing a data cluster.
- **Database:** a logical database inside the cluster, with its own catalogs and namespace for objects.
- **Schema:** a namespace inside a database containing tables, views, sequences, functions, and other objects.

Visualize it as:

~~~text
PostgreSQL server / cluster
|
+-- database: shop_dev
|   +-- schema: shop
|   |   +-- customers
|   |   +-- orders
|   |   +-- order_items
|   +-- schema: reporting
|
+-- database: shop_test
|   +-- schema: shop
|       +-- customers
|       +-- orders
|       +-- order_items
|
+-- database: postgres
~~~

Creating separate schemas within the same database helps separate names and privileges, but does not establish a full database boundary. Schemas still share transactions, database resources, and certain settings. Creating a separate database separates catalogs and logical data more cleanly.

### 2.2. A Separate Database Is Not Necessarily Separate Infrastructure

Two databases in the same PostgreSQL cluster still share:

- Server CPU, RAM, and I/O.
- The PostgreSQL processes and certain cluster-level configurations.
- Role catalogs and other cluster-wide objects.
- Physical storage space of the same cluster, unless different tablespaces are configured.
- Exposure to server or cluster-level failures.

Therefore, a test database within the same cluster fits many functional tests and normal development tasks. For destructive testing, heavy benchmarks, version upgrades, or recovery testing, consider a dedicated PostgreSQL instance/container with independent resource limits and lifecycle.

### 2.3. Choosing Isolation Based on Goal

| Organization Approach | Suitable When | Limitations |
| --- | --- | --- |
| Separate schema | Testing a small group of tables on a shared database | Does not isolate transactions, resources, or database catalogs |
| Separate database in same cluster | Feature development, integration tests, privilege checks | Still shares the server, roles, and resources |
| Separate instance/container | Destructive tests, server configuration, upgrades, heavy load | Requires additional resources and management processes |
| Separate test server | Pre-production testing, operational drills | Higher infrastructure and maintenance costs |

No single option fits every case. Identify the types of bugs you want to catch, required isolation level, lifespan, and operational cost.

### 2.4. Naming the Environment Clearly

Database, role, and schema names should make their purpose obvious. Example:

| Object | Illustrative Name | Purpose |
| --- | --- | --- |
| Database | `shop_test` | Test database for the shop application |
| Owner role | `shop_test_owner` | Owns schemas and objects |
| Runtime role | `shop_test_runtime` | Privileges required by the running application |
| Migrator login | `shop_test_migrator` | Account that runs migrations |
| App login | `shop_test_app` | Account the application connects with |
| Schema | `shop` | Business objects |

Avoid generic names like `test` across multiple projects because it is easy to connect to or drop the wrong database. Never name a test environment identically to production.

---

## 3. Creating a Test Database in PostgreSQL

### 3.1. Preparing Administrative Privileges

Creating roles and databases requires an account with role/database management privileges. In the examples, assume a local PostgreSQL administrative account named `postgres`. This name is common in PostgreSQL installations, though real environments may use a different name.

Connect to an existing administrative database:

~~~bash
psql -h 127.0.0.1 -U postgres -d postgres -W
~~~

Parameters:

- `-h 127.0.0.1`: connect to PostgreSQL on the local machine.
- `-U postgres`: login role name.
- `-d postgres`: target database to open the session in.
- `-W`: prompt interactively for the password.

You cannot create a test database while connected to that database itself. `CREATE DATABASE` must be run from another database and cannot be placed inside an ordinary transaction block.

### 3.2. Creating Roles by Responsibility

Do not use a single superuser account for the application, migrations, and testing. Create non-login group roles first:

~~~sql
CREATE ROLE shop_test_owner NOLOGIN;
CREATE ROLE shop_test_runtime NOLOGIN;
CREATE ROLE shop_test_readonly NOLOGIN;
~~~

Create login-capable roles:

~~~sql
CREATE ROLE shop_test_migrator LOGIN INHERIT;
CREATE ROLE shop_test_app LOGIN INHERIT;
CREATE ROLE shop_test_qa LOGIN INHERIT;

GRANT shop_test_owner TO shop_test_migrator;
GRANT shop_test_runtime TO shop_test_app;
GRANT shop_test_readonly TO shop_test_qa;
~~~

Purpose:

- `shop_test_owner` owns the database/schema and objects created under it. It does not log in directly.
- `shop_test_runtime` represents privileges needed when the application reads/writes data.
- `shop_test_migrator` is the account that runs migrations. It is granted membership in the owner role so it can assume that role during migrations.
- `shop_test_app` is the application account. It receives only runtime privileges.
- `shop_test_readonly` is the read-only privilege group; `shop_test_qa` is the QA account receiving that group.

In PostgreSQL, a role must have the `LOGIN` attribute to be used as a connection account. `CREATE USER` is equivalent to `CREATE ROLE ... LOGIN`. Roles without `LOGIN` are commonly used as permission groups or owners.

Roles are cluster-level objects, not scoped to a single database. If you create multiple test databases in the same cluster, reuse appropriate group roles or name roles by project/run; do not recreate the exact same role names for every database.

Set passwords via the secure prompt inside a `psql` session:

~~~text
\password shop_test_migrator
\password shop_test_app
\password shop_test_qa
~~~

`\password` is a `psql` meta-command, not an SQL statement to embed in a regular SQL script. It prompts for and confirms the password without writing plaintext passwords to command history. Never use production passwords for test roles.

### 3.3. Creating the Database

Create the database with its dedicated owner role:

~~~sql
CREATE DATABASE shop_test
    OWNER shop_test_owner
    TEMPLATE template0
    ENCODING 'UTF8';
~~~

Or use the command-line utility once the owner role exists:

~~~bash
createdb -h 127.0.0.1 -U postgres -O shop_test_owner -T template0 -E UTF8 shop_test
~~~

`template0` creates the database from a clean template, useful when specifying encoding/locale independently of the default template. Database creation is a database-level operation and cannot run inside a normal transaction block.

### 3.4. Restricting Connection Privileges

After creating the database, revoke the default connection privilege from PUBLIC and grant it only to the required roles:

~~~sql
REVOKE CONNECT ON DATABASE shop_test FROM PUBLIC;

GRANT CONNECT ON DATABASE shop_test
TO shop_test_owner, shop_test_runtime, shop_test_readonly;
~~~

The migrator role is granted membership in the owner role, so it can inherit the owner's privileges according to membership settings. The application account inherits runtime privileges; the QA account inherits read-only privileges.

If a testing tool needs to connect with its own role, grant `CONNECT` to that role explicitly. Do not grant broad privileges simply to avoid connection errors.

### 3.5. Connecting to the New Database

Exit the admin session or open a new session:

~~~bash
psql -h 127.0.0.1 -U shop_test_migrator -d shop_test -W
~~~

The migrator account will be used to create schemas and run migrations. The application connects with the runtime role:

~~~bash
psql -h 127.0.0.1 -U shop_test_app -d shop_test -W
~~~

The two accounts serve different purposes. If an application runs with owner or superuser privileges, an SQL bug in the application could cause changes far beyond runtime needs.

---

## 4. Creating Schemas and Granting Least Privileges

### 4.1. Switching to the Owner Role Before Creating Objects

Connect to `shop_test` using the migrator account, then switch to the owner role:

~~~sql
SET ROLE shop_test_owner;

CREATE SCHEMA shop AUTHORIZATION shop_test_owner;
~~~

Using `SET ROLE` ensures objects are created with `shop_test_owner` as owner rather than accidentally owned by the migrator account.

After creating the schema, grant usage to runtime:

~~~sql
GRANT USAGE ON SCHEMA shop TO shop_test_runtime;
~~~

`USAGE` allows a role to reference objects inside the schema when it already holds privileges on those objects themselves. It does not automatically grant SELECT or INSERT on tables.

### 4.2. Privileges on Tables and Sequences

Grant required read/write privileges on existing tables:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA shop
TO shop_test_runtime;
~~~

This applies to tables that exist at the time of execution. If the schema was just created and has no tables yet, it does not grant privileges for future tables; default privileges below handle that case.

Identity columns often rely on internal sequences. Grant appropriate sequence privileges:

~~~sql
GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA shop
TO shop_test_runtime;
~~~

If the application does not need to delete data, omit `DELETE`. If there is a read-only API or QA team, use a dedicated read-only role with `SELECT` rather than granting full write privileges.

### 4.3. Default Privileges for Objects Created in the Future

`GRANT` on existing tables does not automatically apply to tables created later. Set default privileges for the owner role:

~~~sql
ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES
TO shop_test_runtime;

ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT USAGE, SELECT ON SEQUENCES
TO shop_test_runtime;
~~~

Default privileges apply only to objects created by the corresponding role. Therefore, migrations must create tables under `shop_test_owner` for these default privileges to take effect.

When configuration is complete, you can return to the original role:

~~~sql
RESET ROLE;
~~~

### 4.4. Granting Read-Only Privileges When Needed

A QA or reporting team may need to read data without modifying it. The roles `shop_test_readonly` and `shop_test_qa` were created during bootstrap; `CONNECT` on the database was granted in the previous section. Here we grant privileges on the schema and tables:

~~~sql
SET ROLE shop_test_owner;

GRANT USAGE ON SCHEMA shop TO shop_test_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA shop
TO shop_test_readonly;

ALTER DEFAULT PRIVILEGES IN SCHEMA shop
GRANT SELECT ON TABLES TO shop_test_readonly;
RESET ROLE;
~~~

If a read account only needs access to certain tables, grant `SELECT` on those specific tables rather than the whole schema.

### 4.5. Verifying Privileges Using the Actual Account

Do not test privileges solely as a superuser. Connect using the actual role the application will use:

~~~bash
psql -h 127.0.0.1 -U shop_test_app -d shop_test -W
~~~

Then verify:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS current_role,
    session_user AS login_role,
    current_schema() AS current_schema;
~~~

You can use privilege-checking functions:

~~~sql
SELECT
    has_database_privilege(
        current_user,
        current_database(),
        'CONNECT'
    ) AS can_connect,
    has_schema_privilege(
        current_user,
        'shop',
        'USAGE'
    ) AS can_use_shop_schema;
~~~

Verify table privileges once the tables exist:

~~~sql
SELECT
    has_table_privilege(current_user, 'shop.orders', 'SELECT')
        AS can_select,
    has_table_privilege(current_user, 'shop.orders', 'INSERT')
        AS can_insert,
    has_table_privilege(current_user, 'shop.orders', 'DELETE')
        AS can_delete;
~~~

Testing with the real account catches missing or excessive privileges that running queries as superuser would mask.

---

## 5. Managing Connections and Credentials

### 5.1. Using Separate Configuration Per Environment

Applications typically require these connection details:

| Attribute | Test Example | Meaning |
| --- | --- | --- |
| Host | `127.0.0.1` | Database host |
| Port | `5432` | Default PostgreSQL port |
| Database | `shop_test` | Target database |
| Username | `shop_test_app` | Application role |
| Password | Retrieved from secure secret/config | Not written in source code |
| SSL mode | `prefer` or appropriate policy | TLS configuration |

A connection command can supply parameters directly:

~~~bash
psql -h 127.0.0.1 -p 5432 -U shop_test_app -d shop_test -W
~~~

Do not place passwords directly inside commands because they can be saved in shell history, logs, or process listings. In automated environments, use a secret manager or credential mechanism supported by the deployment platform. With `.pgpass`, restrict file read permissions according to OS guidelines.

### 5.2. Separate Configuration, Not Source Code

Application code should read connection settings from the deployment environment. You can provide a secret-free template file:

~~~text
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=shop_test
DB_USER=shop_test_app
DB_PASSWORD=replace_with_local_secret
~~~

This is only an illustrative template. Files containing real passwords must never be committed to Git. Variable names and loading mechanisms depend on the framework; standardize on a single configuration source so the application never hits the wrong database by accident.

One way to guard against environment mix-ups is logging the database name and host at startup (never log the password), while verifying the environment name before allowing destructive data operations.

### 5.3. Authentication and Network

In PostgreSQL, client authentication is configured in `pg_hba.conf`. An example line restricting the application role to connect to the test database from loopback:

~~~text
host    shop_test    shop_test_app    127.0.0.1/32    scram-sha-256
~~~

`scram-sha-256` is the recommended password authentication method for modern PostgreSQL setups. Check the PostgreSQL version, server policy, and other rules in the file; rule order matters.

For network connections, open only necessary addresses and ports, enforce TLS per deployment policy, and do not make test databases publicly accessible without a clear reason. Test databases can still contain valuable source code, configurations, or internal data.

### 5.4. Connection Strings and Target Verification

A general connection URI format:

~~~text
postgresql://shop_test_app@127.0.0.1:5432/shop_test
~~~

Never put real passwords into URIs written in documentation, logs, or repositories. If a password contains special characters, the URI requires proper percent-encoding; better yet, pull secrets from secure configuration instead of manual string concatenation.

Immediately after connecting, confirm the target:

~~~sql
SELECT
    current_database(),
    inet_server_addr(),
    inet_server_port(),
    current_user;
~~~

If the result does not match the intended test database or host, halt operations before running migrations, seeds, or delete statements.

---

## 6. Creating a Sample Schema with Relationships and Constraints

To test a relational database, the sample dataset should contain multiple linked tables rather than one table of independent columns. The example below models a store with customers, products, orders, and order items.

### 6.1. Creating the Customers Table

Run the migration under the owner role:

~~~sql
SET ROLE shop_test_owner;

CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
~~~

Key points:

- The primary key uniquely identifies each customer.
- Email has a unique constraint so two customers cannot share the same email address.
- Required columns use `NOT NULL`.
- Creation timestamp has a default so the application does not have to supply it in every `INSERT`.

### 6.2. Creating the Products Table

~~~sql
CREATE TABLE shop.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
~~~

`sku` is a stable product code. `CHECK` ensures non-negative pricing. Using `NUMERIC` for money avoids binary rounding inaccuracies common with floating-point types.

### 6.3. Creating the Orders Table

~~~sql
CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    test_order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES shop.customers(customer_id),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    ordered_at DATE NOT NULL
);
~~~

The foreign key ensures every order references an existing customer. `CHECK` restricts `status` to the accepted set of codes.

`test_order_code` is a stable fixture code. It lets the seed locate orders across repeated runs without depending on auto-generated identity IDs.

### 6.4. Creating the Order Items Table

~~~sql
CREATE TABLE shop.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES shop.orders(order_id) ON DELETE CASCADE,
    product_id BIGINT NOT NULL
        REFERENCES shop.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);
~~~

One order can contain multiple products; one product can appear in multiple orders. The `order_items` table represents the many-to-many relationship between `orders` and `products`, while storing quantity and unit price at the time of purchase.

`ON DELETE CASCADE` on the `order_items` foreign key means deleting an order also deletes its related line items. This is an intentional business decision; do not use cascade if history or audit trails must be preserved.

After creating the tables, grant privileges on existing objects and exit the owner role:

~~~sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON ALL TABLES IN SCHEMA shop
TO shop_test_runtime;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA shop
TO shop_test_runtime;

GRANT SELECT ON ALL TABLES IN SCHEMA shop
TO shop_test_readonly;

RESET ROLE;
~~~

The default privileges set up earlier will apply to new tables/sequences created by the owner in the future. After this step, open a connection as `shop_test_app` to run the seed and verify actual runtime privileges.

### 6.5. Verifying Created Objects

~~~sql
SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'shop'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
~~~

In `psql`, you can use the meta-command `\dt shop.*` to list tables. Meta-commands work only in `psql`, not as SQL sent via application drivers.

---

## 7. Loading a Reproducible Sample Dataset

### 7.1. Small, Deterministic, and Readable Fixtures

A fixture is a small dataset prepared to test a specific behavior. For example:

- One customer with multiple orders.
- Another customer with no orders yet.
- One paid order.
- One pending order.
- One cancelled order.
- One product appearing in multiple orders.

Use email addresses in test-reserved domains like `example.test`, avoiding real people's addresses.

Load customers:

~~~sql
INSERT INTO shop.customers (email, full_name)
VALUES
    ('lan@example.test', 'Nguyen Thi Lan'),
    ('minh@example.test', 'Tran Quang Minh'),
    ('an@example.test', 'Le Hoang An')
ON CONFLICT (email) DO UPDATE
SET full_name = EXCLUDED.full_name;
~~~

Load products:

~~~sql
INSERT INTO shop.products (sku, product_name, unit_price)
VALUES
    ('SKU-KEYBOARD', 'Ban phim co', 850000.00),
    ('SKU-MOUSE', 'Chuot khong day', 320000.00),
    ('SKU-MONITOR', 'Man hinh 24 inch', 2850000.00)
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    unit_price = EXCLUDED.unit_price;
~~~

`ON CONFLICT` uses stable unique keys to update existing rows. This example treats product names and prices as fixture-owned data; if tests need to preserve manual edits, choose `DO NOTHING` or use a separate fixture table.

### 7.2. Loading Orders Using Stable Business Keys

Do not assume identity IDs always start at 1 or hold identical values across environments. Look up IDs via unique email and use a stable fixture order code:

~~~sql
INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
SELECT
    v.order_code,
    c.customer_id,
    v.status,
    v.ordered_at
FROM (
    VALUES
        ('TEST-1001', 'lan@example.test', 'PAID',      DATE '2026-12-01'),
        ('TEST-1002', 'lan@example.test', 'PENDING',   DATE '2026-12-02'),
        ('TEST-1003', 'minh@example.test', 'CANCELLED', DATE '2026-12-03')
) AS v(order_code, email, status, ordered_at)
JOIN shop.customers AS c
  ON c.email = v.email
WHERE TRUE
ON CONFLICT (test_order_code) DO UPDATE
SET customer_id = EXCLUDED.customer_id,
    status = EXCLUDED.status,
    ordered_at = EXCLUDED.ordered_at;
~~~

The `WHERE TRUE` clause clarifies the boundary of the `SELECT` portion before `ON CONFLICT` in `INSERT ... SELECT`. If a fixture email does not exist, the corresponding row is not created; therefore, verify the expected order count after seeding.

### 7.3. Loading Order Items

~~~sql
INSERT INTO shop.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    v.quantity,
    v.unit_price
FROM (
    VALUES
        ('TEST-1001', 'SKU-KEYBOARD', 1, 850000.00::NUMERIC),
        ('TEST-1001', 'SKU-MOUSE',    2, 320000.00::NUMERIC),
        ('TEST-1002', 'SKU-MONITOR',  1, 2850000.00::NUMERIC),
        ('TEST-1003', 'SKU-MOUSE',    1, 320000.00::NUMERIC)
) AS v(order_code, sku, quantity, unit_price)
JOIN shop.orders AS o
  ON o.test_order_code = v.order_code
JOIN shop.products AS p
  ON p.sku = v.sku
WHERE TRUE
ON CONFLICT (order_id, product_id) DO UPDATE
SET quantity = EXCLUDED.quantity,
    unit_price = EXCLUDED.unit_price;
~~~

The unique constraint on `(order_id, product_id)` prevents the same product from appearing as duplicate lines within one order in this data model. If business rules allow multiple lines of the same SKU with different prices/discounts, adjust the key and order-item model.

### 7.4. Wrapping Seeds in a Transaction

For seed statements that support transactions, execute them inside a single transaction:

~~~sql
BEGIN;

-- INSERT customers
-- INSERT products
-- INSERT orders
-- INSERT order_items

COMMIT;
~~~

If any statement fails before `COMMIT`, run `ROLLBACK` to undo changes within that transaction. Not all database admin operations can run in a transaction; for example, `CREATE DATABASE` is a database-level statement and cannot be placed inside an ordinary transaction block.

### 7.5. Seeds Should Be Rerunnable Without Arbitrary Data Deletion

Idempotency means running the seed multiple times still reaches the desired state without creating duplicate records. Upserting by unique keys achieves this for seed-owned rows.

Do not run `TRUNCATE` on entire tables on every run if the database also contains tester-created data. When refreshing is needed, choose one of these approaches:

- Drop and recreate an ephemeral test database.
- Use transactions and `ROLLBACK` for isolated test cases.
- Delete only fixture rows matching a convention-based identifier, in foreign-key dependency order.
- Provision a separate schema/database for each automated run.

Before any delete operation, verify the connected database and environment. Never run reset commands using generic names or unverified environment variables.

---

## 8. Generating Large Datasets to Test Queries

### 8.1. When Small Fixtures Are Not Enough

Small fixtures are great for testing logic and constraints, but do not represent performance when tables hold hundreds of thousands or millions of rows. To evaluate indexes, execution plans, pagination, or aggregations, you need datasets large enough and distributed close to the target workload.

PostgreSQL provides `generate_series` to generate numeric sequences. Example creating 10,000 test customers:

~~~sql
INSERT INTO shop.customers (email, full_name)
SELECT
    format('customer-%s@example.test', n),
    format('Customer %s', n)
FROM generate_series(1, 10000) AS gs(n)
ON CONFLICT (email) DO NOTHING;
~~~

Use `example.test` addresses to avoid accidentally emailing real people. Names are synthetic data, not personal data taken from production.

### 8.2. Generating 100,000 Orders with Deterministic Distribution

The following example creates stable order codes, distributes customers evenly in a cycle, and spreads three statuses using modulo arithmetic:

~~~sql
INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
SELECT
    format('LOAD-%s', n),
    c.customer_id,
    CASE n % 3
        WHEN 0 THEN 'PAID'
        WHEN 1 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    DATE '2026-01-01' + ((n - 1) % 365)::INTEGER
FROM generate_series(1, 100000) AS gs(n)
JOIN shop.customers AS c
  ON c.email = format(
      'customer-%s@example.test',
      ((n - 1) % 10000) + 1
  )
WHERE TRUE
ON CONFLICT (test_order_code) DO NOTHING;
~~~

Because generation is sequence-based, the data is reproducible from the same inputs. It works well for basic query and index testing, though uniform distributions do not simulate every real workload. If production has large/small tenants, skewed statuses, or highly uneven customer order counts, design benchmark data reflecting that skew.

### 8.3. Creating Order Items for Load Data

You can generate one line item per order to test JOINs and aggregations:

~~~sql
INSERT INTO shop.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    1 + (right(o.test_order_code, 1)::INTEGER % 3),
    p.unit_price
FROM shop.orders AS o
JOIN shop.products AS p
  ON p.sku = CASE
      WHEN right(o.test_order_code, 1)::INTEGER % 3 = 0
          THEN 'SKU-KEYBOARD'
      WHEN right(o.test_order_code, 1)::INTEGER % 3 = 1
          THEN 'SKU-MOUSE'
      ELSE 'SKU-MONITOR'
  END
WHERE o.test_order_code LIKE 'LOAD-%'
ON CONFLICT (order_id, product_id) DO NOTHING;
~~~

This example uses the last digit of the order code to pick a product, producing deterministic results. If the database already contains orders with other formats, only rows prefixed with `LOAD-` are selected.

### 8.4. Updating Statistics After Loading Data

After loading a large volume of data, update statistics so the optimizer has current information:

~~~sql
ANALYZE shop.customers;
ANALYZE shop.products;
ANALYZE shop.orders;
ANALYZE shop.order_items;
~~~

When benchmarking, keep the data generation method, row counts, configuration, and cache state consistent across comparisons. If you alter data or indexes between measurements, document the changes so results remain explainable.

---

## 9. Verifying the Dataset and Database Behavior

### 9.1. Checking Row Counts

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM shop.customers
UNION ALL
SELECT 'products', COUNT(*) FROM shop.products
UNION ALL
SELECT 'orders', COUNT(*) FROM shop.orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM shop.order_items
ORDER BY table_name;
~~~

Compare the results with the expected fixture scale. If the seed uses `ON CONFLICT DO NOTHING`, row counts may exceed the fixture if older data already existed in the database; verify by specific fixture keys rather than relying solely on total counts.

### 9.2. Checking Orders and Totals

~~~sql
SELECT
    o.test_order_code,
    c.full_name,
    o.status,
    o.ordered_at,
    COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS order_total
FROM shop.orders AS o
JOIN shop.customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN shop.order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.test_order_code LIKE 'TEST-%'
GROUP BY
    o.order_id,
    o.test_order_code,
    c.full_name,
    o.status,
    o.ordered_at
ORDER BY o.test_order_code;
~~~

`LEFT JOIN` preserves orders with no line items yet. `COALESCE` returns `0` instead of `NULL` for order totals without items. Line totals are computed from quantity multiplied by the snapshot unit price in `order_items`.

### 9.3. Verifying Foreign Keys and Constraints

Foreign keys prevent orphaned records when constraints are enabled and valid. You can inspect constraint state in the catalog or test an intentional operation inside a dedicated database.

For instance, test inserting an order referencing a non-existent customer inside a transaction and then roll back:

~~~sql
BEGIN;

INSERT INTO shop.orders
    (test_order_code, customer_id, status, ordered_at)
VALUES
    ('TEST-INVALID-FK', -999, 'PENDING', DATE '2026-12-10');

ROLLBACK;
~~~

The `INSERT` must fail due to a foreign key violation; after the error, `psql` may require `ROLLBACK` to exit the aborted transaction state. Never test constraint violations on a shared or production database.

You can test unique and check constraints with similar isolated transaction test cases. The goal is to confirm the database itself enforces invariants rather than relying solely on application-layer validation.

### 9.4. Verifying Queries and Execution Plans

Use the JOIN/aggregate query above to verify results. Once sufficient data is loaded, inspect the plan:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS order_count
FROM shop.orders
WHERE status = 'PAID'
  AND ordered_at >= DATE '2026-06-01'
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 20;
~~~

`EXPLAIN ANALYZE` executes the query, so use it only on safe statements and appropriate test data. `BUFFERS` helps observe buffer activity. Do not judge whether an index is good or bad solely by whether the optimizer chooses it; compare timings, row counts, buffers, and workload.

### 9.5. Negative Privilege Checks

Test both permitted actions and actions that must be denied. For example, the runtime role should not be able to create tables in the business schema if the application does not need to:

~~~sql
CREATE TABLE shop.runtime_should_not_create (
    id INTEGER
);
~~~

When connected as `shop_test_app`, this command must be rejected if the role only has `USAGE` on the schema and not `CREATE`. Afterward, verify no unintended table exists.

A thorough privilege test covers both sides:

- Reading/writing business data succeeds as required.
- Administrative or schema-altering operations are denied for the runtime account.

---

## 10. Testing Transactions and Isolation

### 10.1. Testing Rollback

A test case can temporarily modify data and roll back:

~~~sql
BEGIN;

UPDATE shop.products
SET unit_price = unit_price + 1000
WHERE sku = 'SKU-MOUSE';

SELECT sku, unit_price
FROM shop.products
WHERE sku = 'SKU-MOUSE';

ROLLBACK;
~~~

After `ROLLBACK`, the price returns to its pre-transaction value. This works well for direct SQL testing when all operations support transactions. Test runners can also open a transaction per test and roll back to keep the database clean.

### 10.2. Testing Concurrent Access

To understand concurrency behavior, open two `psql` sessions to the same test database. Session A:

~~~sql
BEGIN;
UPDATE shop.products
SET unit_price = unit_price + 100
WHERE sku = 'SKU-MOUSE';
-- Not committed yet.
~~~

Session B:

~~~sql
BEGIN;
SELECT unit_price
FROM shop.products
WHERE sku = 'SKU-MOUSE';
COMMIT;
~~~

At PostgreSQL's default `READ COMMITTED` isolation level, Session B reads the previously committed version rather than seeing Session A's uncommitted change. Once Session A commits, Session B's next `SELECT` sees the new value.

Actual behavior depends on statement type, isolation level, locks, and execution order. This is a basic MVCC observation example; do not extrapolate every deadlock or serialization failure scenario from two sessions alone.

### 10.3. Cleaning Up Test Cases

For test cases modifying multiple tables, use transactions and rollback where possible. For tests verifying commits, background jobs, or multi-session connections, create data with unique identifiers and implement an exact teardown step.

Do not run `TRUNCATE` across the database between test cases if tests run in parallel. One test could delete data another test is using. Consider per-worker databases, uniquely named schemas, or key-isolated fixtures.

---

## 11. Data Safety and Credentials

### 11.1. Never Copy Production Data Arbitrarily

Production data may contain names, emails, phone numbers, addresses, payment details, or internal data. Putting verbatim copies onto developer machines increases the number of places sensitive data lives.

Prefer synthetic or dummy data. If a copy is needed to reproduce a bug:

1. Obtain approval per organizational policy.
2. Extract only the required fields and scope.
3. Anonymize or pseudonymize before moving it to a test environment.
4. Check data inside logs, export files, backups, and auxiliary tables too.
5. Restrict access permissions and retention duration.
6. Delete the copy once its purpose ends.

Hiding names while keeping emails, phone numbers, or identifiers intact can still identify a person. Evaluate all field combinations and linked data.

### 11.2. Never Use Superuser in Applications

The runtime application only needs privileges to perform business operations. Never grant `SUPERUSER`, `CREATEDB`, `CREATEROLE`, or schema ownership to an application account without a specific evaluated need.

Separate responsibilities:

- Admin/bootstrap account: creates roles and databases.
- Migrator account: alters schemas via migrations.
- Runtime account: reads/writes tables per application functionality.
- Read-only account: runs observational queries or reports if needed.

If the application suffers SQL injection or credential exposure, least privilege limits the blast radius.

### 11.3. Controlling Role and Password Lifecycles

- Use separate passwords for each environment and application.
- Never share a single admin account across multiple people or services.
- Revoke unused roles/logins.
- Rotate credentials per policy.
- Never write passwords, tokens, or connection URIs containing secrets into logs.
- Never commit files containing credentials to Git.
- Restrict secret read access in CI/CD and on developer machines.

A test database is no excuse for weak credentials or sharing production passwords.

### 11.4. Limiting the Impact of Destructive Tests

Some tests require `DROP`, `TRUNCATE`, schema changes, or intentionally failing migrations. Run these only on a dedicated test database/instance. Before destructive operations, confirm:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS role_name,
    inet_server_addr() AS server_address;
~~~

You can add a guard in test scripts refusing to run if the database name does not end with an agreed suffix such as `_test`. This is an extra safeguard, not a replacement for verifying the environment and access privileges.

---

## 12. Cleaning Up and Recreating the Environment

### 12.1. Choosing a Reset Strategy by Database Lifecycle

| Need | Suitable Approach |
| --- | --- |
| Rerunning a single test case | Transaction rollback or teardown by fixture key |
| Refreshing the sample dataset | Seed upsert or deleting exact fixtures |
| Testing migrations from scratch | New ephemeral database running all migrations |
| Destructive testing | Disposable dedicated instance/container |
| Closing a feature branch | Drop the temporary database after confirming exact target |

### 12.2. Dropping a Disposable Test Database

If a database is truly dedicated to testing and has no active sessions, drop it from another database:

~~~bash
dropdb -h 127.0.0.1 -U postgres --if-exists shop_test
~~~

This destroys the entire `shop_test` database. Before running it, confirm the host, database name, account, and that no needed data remains. Never pass a database name variable from untrusted input to this command.

After dropping the database, cluster-level roles still exist. Drop roles only when certain no databases or objects depend on them:

~~~sql
REVOKE shop_test_runtime FROM shop_test_app;
REVOKE shop_test_owner FROM shop_test_migrator;
REVOKE shop_test_readonly FROM shop_test_qa;

DROP ROLE shop_test_app;
DROP ROLE shop_test_migrator;
DROP ROLE shop_test_qa;
DROP ROLE shop_test_runtime;
DROP ROLE shop_test_readonly;
DROP ROLE shop_test_owner;
~~~

`DROP ROLE` fails if a role still owns or is referenced by objects/privileges. Resolve dependencies intentionally; do not blindly use `CASCADE`.

### 12.3. Recreating from Scratch Must Be Reproducible

An environment is reproducible when the procedure is clearly documented:

1. Create roles and the database.
2. Apply migrations in order.
3. Grant schema, table, and sequence privileges.
4. Run seeds/fixtures.
5. Run schema, data, and privilege checks.
6. Record the PostgreSQL version, relevant settings, and results.

If another team member follows the exact same procedure and gets noticeably different results, check input data, versions, timezone, collation, extensions, environment variables, and script ordering.

---

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using the production database to test SQL | Can modify/delete real data | Confirm target and use a separate test database |
| Creating only a test schema in the production database | Lacks desired isolation | Use a separate database/instance based on risk |
| Using superuser as the application account | Application has excessive privileges | Separate owner, migrator, and runtime |
| Granting unnecessary `CREATE` to runtime | Application can alter the schema | Grant only `USAGE` and needed table privileges |
| Granting only on existing tables | Post-migration tables lack runtime privileges | Configure `ALTER DEFAULT PRIVILEGES` |
| Forgetting sequence privileges | `INSERT` into identity/serial columns may fail permissions | Grant appropriate sequence privileges |
| Creating tables under the wrong owner role | Default privileges do not apply as expected | `SET ROLE` owner before migrations |
| Seeding based on fixed auto-increment IDs | Incorrectly linked data across environments | Use stable business/unique keys |
| Non-idempotent seeds | Each run creates duplicate records | Use `ON CONFLICT` and unique constraints |
| Using un-anonymized production data | Personal information leak | Generate synthetic data or verified anonymization |
| Uncontrolled randomness in fixtures | Tests are hard to reproduce | Use fixed data or a deterministic seed |
| Using only a few rows for benchmarks | Results do not reflect real scale | Generate sufficient volume and realistic skew |
| Using shared `TRUNCATE` in parallel tests | Other tests lose data | Isolate databases/schemas or tear down by key |
| Not checking `current_database`/`current_user` | Risk of operating on wrong environment | Verify host, database, and role before operating |
| Storing passwords in scripts or Git | Credential exposure | Use prompts/secret managers, file permissions, and rotation |
| Dropping roles before checking dependencies | Role still owns or is referenced by objects | Check ownership/grants and clean up in order |

---

## 14. Applied Exercises

### Exercise 1 — Choosing Isolation Level

A team only needs to test a `JOIN` query across three tables, with no destructive DDL and no benchmarking.

**Task:** Choose separate schema, separate database, or separate instance. Explain the trade-offs.

**Hint:** A separate schema may suffice if sharing the database is permitted and privileges are controlled. A separate database creates a clearer boundary. A separate instance may be overkill if resource/server isolation is unnecessary.

### Exercise 2 — Role Design

The application needs `SELECT`, `INSERT`, `UPDATE` on the orders table. Migrations need `CREATE`/`ALTER` on tables. QA only needs `SELECT`.

**Task:** Propose group roles and login accounts.

**Hint:** Create `NOLOGIN` owner, runtime, and readonly roles; migrator login allowed to `SET ROLE` owner; app login granted runtime; QA login granted readonly. Do not use superuser.

### Exercise 3 — Checking Default Privileges

A new table was created under the migrator role, and runtime cannot `SELECT` it despite `ALTER DEFAULT PRIVILEGES` configured for the owner.

**Question:** What is the likely cause?

**Hint:** Default privileges apply based on the role that creates the object. If the migration did not `SET ROLE` owner, the object has a different owner and the owner's default privileges did not apply.

### Exercise 4 — Creating Idempotent Fixtures

Create three customers and three products using stable emails/SKUs, running the seed twice.

**Task:** Write `INSERT` with appropriate `ON CONFLICT` clauses and a query proving no duplicate rows exist.

**Hint:** Place `UNIQUE` on email/SKU; use `ON CONFLICT DO UPDATE` or `DO NOTHING` depending on which data the seed owns.

### Exercise 5 — Checking Foreign Keys

Insert an order referencing a non-existent `customer_id`.

**Question:** How must the database respond? Why is application-layer validation not enough?

**Hint:** The `INSERT` is rejected by the foreign key. Database constraints protect invariants even when multiple clients or jobs write data.

### Exercise 6 — Deterministic Load Data

Generate 100,000 orders with three statuses distributed in a repeating pattern.

**Task:** Write a query using `generate_series` and explain why `random()` should not be used if reproducibility is required.

**Hint:** Use modulo on the sequence number to pick status and date; unseeded `random()` can yield different distributions across runs.

### Exercise 7 — Checking Runtime Privileges

The application account can read/write tables but can also create new tables in the schema.

**Question:** Should `CREATE` be kept? How should it be checked and revoked?

**Hint:** If the application does not manage schemas, revoke `CREATE` on the schema from the runtime role; verify with the actual app account.

### Exercise 8 — Parallel Test Cleanup

Two tests run concurrently in the same database. Test A runs `TRUNCATE orders`; Test B is testing a `JOIN` between `orders` and `order_items`.

**Question:** Why is this reset unsafe? Propose two alternatives.

**Hint:** `TRUNCATE` can wipe Test B's data and cause locks. Use transaction rollback, distinct fixture keys, per-worker schemas/databases, or exact teardown.

### Exercise 9 — Diagnosing Wrong Environment

A test script is about to run `DROP TABLE` based on the `DB_NAME` environment variable. Logs show `current_database()` is `shop_prod`.

**Task:** State the right response and safeguards to add.

**Hint:** Stop immediately; do not run `DROP`. Add a test-database allowlist, verify host/database/role, and separate credentials per environment.

### Exercise 10 — Benchmarks and Real Data

An index looks fast on 50 rows but performs poorly in production.

**Question:** What dataset differences in testing can mislead conclusions?

**Hint:** Scale, skew, NULL ratio, distinct value count, column correlation, caching, row width, concurrency, and optimizer statistics.

---

## 15. Test Environment Creation Checklist

| Item | Verification Question |
| --- | --- |
| Goal | Is the environment for unit, integration, migration, or benchmark testing? |
| Isolation | Is a separate schema, database, or instance sufficient? |
| Target | Have host, port, database, and environment been verified? |
| Owner | Is there a dedicated `NOLOGIN` owner role? |
| Migrator | Do migrations run under the right owner role? |
| Runtime | Does the application have only necessary privileges? |
| Read-only | Do QA/reporting have a read-only role when needed? |
| Schema | Are `USAGE` and appropriate object privileges granted? |
| Sequence | Does runtime have sequence privileges needed for identity columns? |
| Default privileges | Will tables/sequences created later inherit the right privileges? |
| Sample schema | Do PK, FK, UNIQUE, CHECK, and NOT NULL reflect business rules? |
| Seed | Do fixtures have stable keys and rerun safely? |
| Load data | Does the dataset have sufficient scale and distribution for measurements? |
| Privacy | Are un-anonymized real data and production secrets excluded? |
| Connection | Does configuration exclude passwords from source code/logs? |
| Validation | Have counts, JOINs, constraints, and privileges been checked with real accounts? |
| Cleanup | Is there an exact and safe reset/teardown method? |
| Reproducibility | Can someone else recreate the environment using the same procedure? |

## 16. Key Takeaways

- A test database enables verifying changes within a controlled scope. Choose a separate schema, database, or instance based on required isolation and risk.
- Separate owner, migrator, runtime, and read-only roles to enforce least privilege. Never use superuser for applications.
- Grant privileges on schemas, tables, and sequences; configure default privileges for objects created in the future.
- Verify host, database, and role before running migrations, seeds, or destructive operations.
- Sample datasets need stable keys, valid constraints, and sufficient data to test relationships. Use unique keys and `ON CONFLICT` so seeds can be rerun safely.
- Small fixtures test logic; large datasets with realistic distributions are needed to evaluate execution plans and performance.
- Never copy production data or credentials into a test environment without proper safeguards.
- A good environment is one that can be recreated, verified, cleaned up, and handed off to another teammate following a clear procedure.

Properly creating a test database, accounts, and sample datasets lets learners practice SQL, keys and constraints, transactions, concurrency, indexes, and database operations without risking business data. This is a foundational skill in the **Basic Operations** chapter of **DATABASE_FUNDAMENTALS**.
