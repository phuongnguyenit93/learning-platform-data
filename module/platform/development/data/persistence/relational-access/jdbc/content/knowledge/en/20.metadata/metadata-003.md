# Looking Up Primary Keys, Foreign Keys, and Indexes with JDBC

## 1. Why Read Database Metadata?

In a **JDBC** application, Java can execute SQL via `Connection` and `PreparedStatement` and read rows with `ResultSet`. However, when you need to know **which table has a primary key, which columns reference another table, or which indexes already exist**, you should not guess from column names like `id` or `customer_id`, nor rely on `SELECT *`. This structural information is provided via **`DatabaseMetaData`**.

Practical lookup scenarios include: verifying migrations before deployment, writing schema discovery tools, checking relationships during data imports, detecting schema drift, and verifying indexes supporting a frequent query.

Three object types that are easily confused:

| Object | Meaning | Questions to Answer |
| --- | --- | --- |
| **Primary key** (*PK*) | Constraint uniquely identifying a row and disallowing `NULL` key values. | Does the table have a PK? Which columns make up the PK, and in what order? |
| **Foreign key** (*FK*) | Referential constraint from child table column(s) to a matching key in a parent table. | Which child column references which parent column? What are the update/delete rules? |
| **Index** | Structure helping the DBMS access data by lookup keys; may be unique or non-unique. | What indexes exist, which columns do they cover, and in what order? |

PKs and FKs are **data integrity constraints**; an index is primarily an access structure and sometimes enforces a unique constraint. A non-unique index on `customer_id` **does not automatically create an FK**. Conversely, having an FK does not mean every DBMS automatically creates an index on the referencing column.

```mermaid
flowchart LR
    A[DataSource] --> B[Connection]
    B --> C[DatabaseMetaData]
    C --> D[getPrimaryKeys]
    C --> E[getImportedKeys / getExportedKeys]
    C --> F[getIndexInfo]
    D --> G[PK list and KEY_SEQ]
    E --> H[FK relationships, KEY_SEQ, rules]
    F --> I[Index, ORDINAL_POSITION, NON_UNIQUE]
    G --> J[Verify against schema contract]
    H --> J
    I --> J
```

## 2. Distinguishing `DatabaseMetaData` from `ResultSetMetaData`

`DatabaseMetaData` describes **database/schema/table structure and driver/DBMS capabilities**; it is obtained via `connection.getMetaData()`. Meanwhile, `ResultSetMetaData` describes **the columns of a specific query result**, obtained via `resultSet.getMetaData()`. For example, `SELECT c.id AS customer_id, COUNT(o.id) AS order_count ...` has its own column labels and result types; looking at `ResultSetMetaData` alone cannot deduce all foreign keys or indexes of the underlying tables.

Key JDBC methods to remember:

| Method | Used For | Primary Output |
| --- | --- | --- |
| `getPrimaryKeys(catalog, schema, table)` | Primary key of **a single table**. | One metadata row per PK column, including `COLUMN_NAME`, `KEY_SEQ`, `PK_NAME`. |
| `getImportedKeys(catalog, schema, table)` | FKs **declared by the target table** referencing other tables. | Child/parent column pairs and referential rules. |
| `getExportedKeys(catalog, schema, table)` | FKs **in other tables** referencing the target table's PK. | Relationships pointing into the parent table. |
| `getCrossReference(parentCatalog, parentSchema, parentTable, foreignCatalog, foreignSchema, foreignTable)` | FKs from a **specific** child table to a **specific** parent table. | Relationship between two known tables, if supported by the driver. |
| `getIndexInfo(catalog, schema, table, unique, approximate)` | Indexes of a table. | `INDEX_NAME`, `NON_UNIQUE`, `ORDINAL_POSITION`, `COLUMN_NAME`, `TYPE`, ... |

These calls return a **`ResultSet` containing descriptive rows**; they do not execute user-written CRUD queries. You still need to close the `ResultSet` with `try-with-resources`, handle `SQLException`, and check JDBC driver capabilities when building multi-DBMS tools.

## 3. Example Schema: Parent Tables, Child Tables, and Composite Keys

To illustrate key column ordering clearly, the following PostgreSQL schema is used:

```sql
CREATE SCHEMA IF NOT EXISTS training;

CREATE TABLE training.customers (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE training.purchase_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES training.customers(customer_id)
        ON DELETE RESTRICT
);

CREATE TABLE training.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT fk_items_order FOREIGN KEY (order_id)
        REFERENCES training.purchase_orders(order_id)
        ON DELETE CASCADE
);

CREATE TABLE training.delivery_items (
    delivery_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    CONSTRAINT pk_delivery_items PRIMARY KEY (delivery_id, order_id, line_no),
    CONSTRAINT fk_delivery_order_item FOREIGN KEY (order_id, line_no)
        REFERENCES training.order_items(order_id, line_no)
);

CREATE INDEX idx_orders_customer_created
    ON training.purchase_orders(customer_id, created_at DESC);
```

We have the following relationships:

- `customers` is the parent table of `purchase_orders` via column `customer_id`.
- `purchase_orders` is the parent table of `order_items` via column `order_id`.
- `order_items` has a **composite PK** consisting of `(order_id, line_no)`.
- `delivery_items` uses a **composite FK** `(order_id, line_no)` referencing the same column pair in `order_items`.
- `idx_orders_customer_created` is a multi-column index, independent of whether the table has PK/FK constraints.

This is a PostgreSQL example; system-generated index naming, unique enforcement, and the level of metadata returned by drivers may differ in other DBMSs. In the Java examples, `training`, `order_items`, and `purchase_orders` are lowercase, matching how PostgreSQL handles unquoted identifiers.

## 4. Looking Up Primary Keys via `getPrimaryKeys()`

Reading PK metadata with the standard API:

```java
DatabaseMetaData meta = connection.getMetaData();
String catalog = connection.getCatalog();

try (ResultSet keys = meta.getPrimaryKeys(
        catalog, "training", "order_items")) {
    while (keys.next()) {
        System.out.printf("PK=%s, seq=%d, column=%s%n",
            keys.getString("PK_NAME"),
            keys.getShort("KEY_SEQ"),
            keys.getString("COLUMN_NAME"));
    }
}
```

Important metadata columns:

| `ResultSet` Column | Meaning |
| --- | --- |
| `TABLE_CAT`, `TABLE_SCHEM`, `TABLE_NAME` | Catalog, schema, and table containing the PK. |
| `COLUMN_NAME` | Name of a column belonging to the primary key. |
| `KEY_SEQ` | **1-based sequence number** of the column within the PK; especially important for composite keys. |
| `PK_NAME` | PK constraint name, may be `NULL` if not provided by the driver. |

For `training.order_items`, the expected ordering information is:

| `KEY_SEQ` | `COLUMN_NAME` | `PK_NAME` in the Example |
| --- | --- | --- |
| `1` | `order_id` | `pk_order_items` |
| `2` | `line_no` | `pk_order_items` |

**Do not assume the row order returned by the metadata `ResultSet` is always the key declaration order.** To reconstruct the column list of a composite PK, sort by `KEY_SEQ`, not alphabetically by `COLUMN_NAME` or by table column order.

If `getPrimaryKeys()` returns no rows, that alone is not enough to assert the table truly has no primary key: the table/schema/catalog name may be wrong, or metadata may be restricted by the driver or access privileges. You can use `getTables()` to verify the table exists before drawing conclusions, keeping in mind that `getTables()` takes wildcard **patterns** for schema/table name, unlike the explicit table name parameter of `getPrimaryKeys()`.

## 5. Foreign Keys: Understanding `imported` vs. `exported` Direction

Two methods of `DatabaseMetaData` look similar but return two different perspectives:

```text
customers (PK: customer_id)
          ^
          | FK from purchase_orders.customer_id
purchase_orders (PK: order_id)
          ^
          | FK from order_items.order_id
order_items (composite PK: order_id, line_no)
          ^
          | composite FK from delivery_items.(order_id, line_no)
delivery_items
```

- Call **`getImportedKeys(..., "purchase_orders")`** to find the FK `fk_orders_customer` owned by `purchase_orders`, pointing **to** `customers`.
- Call **`getExportedKeys(..., "customers")`** to find FKs in `purchase_orders` referencing `customers`'s key.
- Call **`getImportedKeys(..., "delivery_items")`** to see **two rows** belonging to the composite FK, corresponding to `KEY_SEQ=1` and `KEY_SEQ=2`.
- Call **`getExportedKeys(..., "order_items")`** to see the composite FK from `delivery_items` pointing into `order_items`'s key.

```java
try (ResultSet keys = meta.getImportedKeys(
        catalog, "training", "delivery_items")) {
    while (keys.next()) {
        System.out.printf("FK=%s, seq=%d: %s.%s -> %s.%s%n",
            keys.getString("FK_NAME"),
            keys.getShort("KEY_SEQ"),
            keys.getString("FKTABLE_NAME"),
            keys.getString("FKCOLUMN_NAME"),
            keys.getString("PKTABLE_NAME"),
            keys.getString("PKCOLUMN_NAME"));
    }
}
```

Roles of foreign key metadata columns:

| Column | Interpretation |
| --- | --- |
| `PKTABLE_CAT`, `PKTABLE_SCHEM`, `PKTABLE_NAME`, `PKCOLUMN_NAME` | Referenced table/column (parent side). |
| `FKTABLE_CAT`, `FKTABLE_SCHEM`, `FKTABLE_NAME`, `FKCOLUMN_NAME` | Referencing table/column (child side). |
| `KEY_SEQ` | 1-based position of a column pair within the FK relationship. |
| `FK_NAME`, `PK_NAME` | Related FK and PK names; may not be provided. |
| `UPDATE_RULE`, `DELETE_RULE` | Action when the parent key is updated/deleted. |
| `DEFERRABILITY` | Whether FK constraint checking can be deferred, if supported. |

Especially for composite FKs, **pair columns accurately by `KEY_SEQ`**. Do not collect child columns and parent columns into two separate lists and sort them alphabetically: doing so can misalign the relationship. When a table has multiple FKs, group constraints by each FK's identifying information, typically the constraint name and related table. If the driver does not provide `FK_NAME`, be careful: you cannot always reconstruct multiple composite FKs reliably from table names alone.

### Update and Delete Rules

`UPDATE_RULE` and `DELETE_RULE` are standard numeric constants in `DatabaseMetaData`, for example:

| JDBC Constant | Common Meaning |
| --- | --- |
| `importedKeyNoAction` | No cascading action; constraint checked per DBMS semantics. |
| `importedKeyRestrict` | Rejects parent operation if it would violate the relationship; check timing may differ from `NO ACTION`. |
| `importedKeyCascade` | Propagates key update/delete along the constraint. |
| `importedKeySetNull` | Sets child table FK to SQL `NULL`, if allowed by the column/constraint. |
| `importedKeySetDefault` | Sets child table FK to its defined default value, if valid. |

In the sample schema, `fk_orders_customer` uses `ON DELETE RESTRICT`, while `fk_items_order` uses `ON DELETE CASCADE`. `getImportedKeys()` helps confirm the policy reported by the driver, but **never modify or delete data** in production just to test it.

## 6. Looking Up Indexes with `getIndexInfo()`

Syntax:

```java
try (ResultSet indexes = meta.getIndexInfo(
        catalog, "training", "purchase_orders", false, false)) {
    while (indexes.next()) {
        short type = indexes.getShort("TYPE");
        if (type == DatabaseMetaData.tableIndexStatistic) {
            continue; // Table statistics row, not an index column.
        }

        System.out.printf("index=%s, col=%s, pos=%d, nonUnique=%s%n",
            indexes.getString("INDEX_NAME"),
            indexes.getString("COLUMN_NAME"),
            indexes.getShort("ORDINAL_POSITION"),
            indexes.getBoolean("NON_UNIQUE"));
    }
}
```

Meaning of the last two boolean arguments:

- `unique=false`: **retrieves both unique and non-unique indexes**. `unique=true`: requests only indexes with unique values as reported by metadata; this does not mean primary keys only.
- `approximate=false`: requests exact statistics if provided by the driver/DBMS; `true` allows approximate statistics. For large tables, exact statistics can be expensive; even with `false`, statistic values remain subject to driver/DBMS limitations.

Columns to understand:

| Column | Meaning |
| --- | --- |
| `INDEX_NAME` | Index name; may be `NULL` for some metadata rows (especially statistics rows). |
| `NON_UNIQUE` | `false` means unique index per metadata, `true` means non-unique. |
| `ORDINAL_POSITION` | 1-based position of the column within the index. |
| `COLUMN_NAME` | Column reported for that position; **may be `NULL`** for expression indexes or depending on the driver. |
| `ASC_OR_DESC` | Sort direction if reported by driver, usually `A` or `D`; may be `NULL`. |
| `TYPE` | Record/index type per constants `tableIndexStatistic`, `tableIndexClustered`, `tableIndexHashed`, `tableIndexOther`. |
| `CARDINALITY`, `PAGES` | Statistics on distinct values/rows, pages, or info suited to the index type; may be unavailable or approximate. |
| `FILTER_CONDITION` | Filter predicate of a partial index, if returned by the driver. |

For index `idx_orders_customer_created`, the **expected** column metadata is `customer_id` at position 1 and `created_at` at position 2; whether the second column's descending direction is recorded depends on the driver. PostgreSQL also creates indexes backing PK/UNIQUE constraints, though you should not assume auto-generated names are identical across all environments.

**Do not equate an index with a key constraint:** `getIndexInfo(..., true, ...)` can return a unique index that is **not a PK**; a non-unique index on FK columns does not prove an FK constraint exists; a real FK may lack a corresponding index on the child table. Nor does the query optimizer necessarily choose an index just because metadata confirms it exists. To evaluate performance, use `EXPLAIN`/DBMS execution tools on the specific SQL query.

## 7. Complete Java Program: Inspecting a Table

The following example combines all three API groups, printing PK info, incoming/outgoing FKs, and indexes. The program uses **Java 17+**, an already-configured `DataSource`, and only reads metadata without modifying data. Change `schema`/`table` at the call site to inspect another table.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

public final class SchemaMetadataExplorer {
    private SchemaMetadataExplorer() {}

    private record PkPart(String name, int sequence, String column) {}

    private record IndexPart(
        String name, int position, String column,
        boolean nonUnique, String direction, String filter
    ) {}

    public static void inspect(DataSource dataSource, String schema, String table)
            throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(schema, "schema");
        Objects.requireNonNull(table, "table");

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            String catalog = connection.getCatalog();

            System.out.printf("DBMS=%s, driver=%s, target=%s.%s%n",
                meta.getDatabaseProductName(), meta.getDriverName(),
                schema, table);

            printPrimaryKeys(meta, catalog, schema, table);
            printForeignKeys(meta, catalog, schema, table, true);
            printForeignKeys(meta, catalog, schema, table, false);
            printIndexes(meta, catalog, schema, table);
        }
    }

    private static void printPrimaryKeys(DatabaseMetaData meta,
            String catalog, String schema, String table) throws SQLException {
        List<PkPart> parts = new ArrayList<>();

        try (ResultSet rs = meta.getPrimaryKeys(catalog, schema, table)) {
            while (rs.next()) {
                parts.add(new PkPart(
                    rs.getString("PK_NAME"),
                    rs.getShort("KEY_SEQ"),
                    rs.getString("COLUMN_NAME")));
            }
        }

        parts.sort(Comparator.comparingInt(PkPart::sequence));
        System.out.println("PRIMARY KEY:");
        if (parts.isEmpty()) {
            System.out.println("  No PK metadata rows received.");
        }
        for (PkPart part : parts) {
            System.out.printf("  name=%s seq=%d column=%s%n",
                part.name(), part.sequence(), part.column());
        }
    }

    private static void printForeignKeys(DatabaseMetaData meta,
            String catalog, String schema, String table, boolean imported)
            throws SQLException {
        System.out.println(imported ? "IMPORTED KEYS:" : "EXPORTED KEYS:");

        try (ResultSet rs = imported
                ? meta.getImportedKeys(catalog, schema, table)
                : meta.getExportedKeys(catalog, schema, table)) {
            boolean any = false;
            while (rs.next()) {
                any = true;
                System.out.printf(
                    "  FK=%s seq=%d %s.%s.%s -> %s.%s.%s " +
                    "updateRule=%d deleteRule=%d%n",
                    rs.getString("FK_NAME"),
                    rs.getShort("KEY_SEQ"),
                    rs.getString("FKTABLE_SCHEM"),
                    rs.getString("FKTABLE_NAME"),
                    rs.getString("FKCOLUMN_NAME"),
                    rs.getString("PKTABLE_SCHEM"),
                    rs.getString("PKTABLE_NAME"),
                    rs.getString("PKCOLUMN_NAME"),
                    rs.getShort("UPDATE_RULE"),
                    rs.getShort("DELETE_RULE"));
            }
            if (!any) {
                System.out.println("  No FK metadata rows received.");
            }
        }
    }

    private static void printIndexes(DatabaseMetaData meta,
            String catalog, String schema, String table) throws SQLException {
        List<IndexPart> indexes = new ArrayList<>();

        // unique=false: inspect both unique and non-unique indexes.
        try (ResultSet rs = meta.getIndexInfo(
                catalog, schema, table, false, false)) {
            while (rs.next()) {
                if (rs.getShort("TYPE") ==
                        DatabaseMetaData.tableIndexStatistic) {
                    continue;
                }
                indexes.add(new IndexPart(
                    rs.getString("INDEX_NAME"),
                    rs.getShort("ORDINAL_POSITION"),
                    rs.getString("COLUMN_NAME"),
                    rs.getBoolean("NON_UNIQUE"),
                    rs.getString("ASC_OR_DESC"),
                    rs.getString("FILTER_CONDITION")));
            }
        }

        indexes.sort(Comparator
            .comparing(IndexPart::name,
                Comparator.nullsLast(String.CASE_INSENSITIVE_ORDER))
            .thenComparingInt(IndexPart::position));

        System.out.println("INDEXES:");
        if (indexes.isEmpty()) {
            System.out.println("  No index metadata rows received.");
        }
        for (IndexPart part : indexes) {
            System.out.printf(
                "  name=%s pos=%d col=%s nonUnique=%s dir=%s filter=%s%n",
                part.name(), part.position(), part.column(),
                part.nonUnique(), part.direction(), part.filter());
        }
    }
}
```

How to call it in an application that has created `dataSource`:

```java
SchemaMetadataExplorer.inspect(dataSource, "training", "order_items");
SchemaMetadataExplorer.inspect(dataSource, "training", "delivery_items");
SchemaMetadataExplorer.inspect(dataSource, "training", "purchase_orders");
```

In the example, `printForeignKeys` only prints each **column pair** returned by metadata without attempting to infer FK structure if `FK_NAME` is missing. To reconstruct composite relationships into Java objects, group properly by constraint identity and sort by `KEY_SEQ`. All reading methods use `try-with-resources` to return resources to the driver/pool.

## 8. Using Metadata to Detect Differences After Migrations

An important reason to look up metadata is to verify the **structural contract** Java code relies on. For `training.order_items`, the application expects PK `(order_id, line_no)` in that exact order. You can write a small check using `getPrimaryKeys()` to prevent deploying the application against an incompatible schema:

```java
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

static void requireOrderItemsPrimaryKey(
        DatabaseMetaData meta, String catalog) throws SQLException {
    Map<Integer, String> ordered = new TreeMap<>();

    try (ResultSet rs = meta.getPrimaryKeys(
            catalog, "training", "order_items")) {
        while (rs.next()) {
            int position = rs.getShort("KEY_SEQ");
            String duplicate = ordered.put(
                position, rs.getString("COLUMN_NAME"));
            if (duplicate != null) {
                throw new SQLException("Duplicate KEY_SEQ in PK metadata");
            }
        }
    }

    List<String> actual = new ArrayList<>(ordered.values());
    List<String> expected = List.of("order_id", "line_no");
    if (!expected.equals(actual)) {
        throw new SQLException(
            "Invalid order_items PK, expected " + expected + ", got " + actual);
    }
}
```

This snippet is an illustrative method placed in a utility class with the corresponding imports. It can be extended similarly to compare FKs by `(FK_NAME, child table, parent table, KEY_SEQ, FKCOLUMN_NAME, PKCOLUMN_NAME)`, and then check indexes by `(INDEX_NAME, ORDINAL_POSITION, COLUMN_NAME, NON_UNIQUE)`.

Distinguish **contract mismatch** from **driver differences**. A driver might omit FK names, omit expression index descriptions, or represent index types differently; do not rush to conclude the schema is wrong just because an optional metadata field is `NULL`. If a constraint is strictly required, verify it using sufficiently reliable information from the target DBMS/driver, or use schema migration tools for additional validation.

## 9. Pitfalls When Working with Catalogs, Schemas, and Indexes

### 9.1. Passing the Right Catalog, Schema, and Table Name

`getPrimaryKeys()`, `getImportedKeys()`, `getExportedKeys()`, and `getIndexInfo()` accept an **explicit table name**. In JDBC, passing `null` for catalog/schema typically means **do not use that criterion to narrow scope**, whereas empty string `""` selects only objects without a catalog/schema. Drivers can vary in how they handle this, so observe values from `connection.getCatalog()`, `connection.getSchema()`, and `getSchemas()`/`getTables()` results in your target environment.

PostgreSQL normally folds **unquoted** identifiers to lowercase; double-quoted identifiers can be case-sensitive. For instance, table `"OrderItems"` cannot be looked up by default using `"orderitems"`. `DatabaseMetaData.storesLowerCaseIdentifiers()`, `storesUpperCaseIdentifiers()`, and `getIdentifierQuoteString()` help identify naming rules, though you still need to use the actual name stored by the DBMS.

### 9.2. Do Not Infer Privileges or Table Existence from Empty Results

A `ResultSet` with no rows can mean the table does not exist, the table lacks the requested constraint type, catalog/schema names do not match, or the driver/privileges do not expose the information. To distinguish these cases, confirm the table via `getTables()` and check the access privileges of the connection account. With `getTables()`, `schemaPattern`/`tableNamePattern` arguments use metadata wildcards; when the real name contains `_` or `%`, escape it properly with `getSearchStringEscape()` if you want an exact match.

### 9.3. Indexes Can Exceed Simple Column Representation

Some indexes use expressions like `lower(email)`, partial predicates like `WHERE active`, or `INCLUDE` columns outside the search key. `getIndexInfo()` is a portable API, but it does not guarantee describing **the full semantics** of every specialized index type. `COLUMN_NAME` may be `NULL`, `FILTER_CONDITION` may not be reported, and column classification depends on the driver. Do not reconstruct exact `CREATE INDEX` statements solely from this minimal set of metadata fields.

### 9.4. Metadata Is Not a Performance Guarantee or Immutable Snapshot

Seeing that an index exists does not tell you whether the DBMS will pick that index for a specific `SELECT`. Use query plans and measurements in an appropriate environment when optimizing. Moreover, migrations may run concurrently or the driver may cache metadata; a result set at a single point in time should not be treated as a guarantee that the schema will not change between inspection and business execution.

### 9.5. Do Not Read Metadata Continuously for Every Data Row

A single call to `getImportedKeys()` or `getIndexInfo()` can cause the driver to query system catalogs. Use them for startup checks, migrations, administrative tools, or caches with clear refresh policies, rather than repeating them inside loops over CRUD records. If caching, invalidate the cache when the schema changes.

## 10. Integration Test Scenarios to Have

| Scenario | What to Verify |
| --- | --- |
| `getPrimaryKeys(..., "order_items")` | Two rows: `order_id` seq 1, `line_no` seq 2. |
| `getPrimaryKeys(..., "customers")` | Single-column PK `customer_id`. |
| `getImportedKeys(..., "purchase_orders")` | FK from `purchase_orders.customer_id` to `customers.customer_id`. |
| `getExportedKeys(..., "customers")` | Sees FK relationship from `purchase_orders` referencing `customers`. |
| `getImportedKeys(..., "delivery_items")` | FK `fk_delivery_order_item` has two column pairs ordered by `KEY_SEQ`. |
| `getIndexInfo(..., "purchase_orders", false, false)` | Includes index `idx_orders_customer_created` with both columns in order. |
| `getIndexInfo(..., "purchase_orders", true, false)` | Do not treat result as a PK list; verify only indexes reported as unique. |
| Lookup with mismatched casing in table/schema name | May return empty; verify DBMS identifier rules. |
| Table without PK or driver omitting FK name | No `NullPointerException`; missing metadata handled cleanly. |
| After adding/dropping an index in test environment | Verify metadata updates accordingly and cache is refreshed if used. |

Tests should run against the application's exact **JDBC driver, DBMS version, and access privileges**. Relying only on output printed by a single driver on a developer machine is not enough to claim a tool works identically across all DBMSs.

## 11. Summary

In JDBC, **`DatabaseMetaData`** is the standard gateway for reading primary keys, foreign keys, and indexes. Use `getPrimaryKeys()` to determine PK columns and `KEY_SEQ`; `getImportedKeys()`/`getExportedKeys()` to determine parent–child relationship direction and FK column pairs; and `getIndexInfo()` to inspect index column order, uniqueness, and index details. Always pass the right catalog/schema/table, close `ResultSet`s, distinguish **constraints from indexes**, and verify driver/DBMS differences before using metadata to make migration or performance decisions.
