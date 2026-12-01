# Displaying Column Labels and Formatting Results in the Right Layer

## 1. Column Naming Differs from Value Formatting

A `SELECT` query can return prices, dates, quantities, and business attributes. End users typically want to see **"Tên sản phẩm"**, **"Đơn giá"**, **"Ngày nhập kho"** (or "Product name", "Unit price", "Stocked on") instead of technical names like `product_name`, `unit_price`, and `stocked_on`; at the same time, they want to see `890.000 ₫` instead of `890000.00` or `01/11/2026` instead of `2026-11-01`.

These two requirements must be kept separate:

1. **Column label:** the name shown at the top of a result column, typically set in SQL with an `AS` alias. This is **result-column metadata**.
2. **Value formatting:** how a value is presented as a string with thousands separators, currency symbols, date patterns, colors, or localized text. This is primarily the responsibility of the **presentation layer** (UI, reports, file exports).

Example:

~~~sql
SELECT
    product_name AS "Tên sản phẩm",
    unit_price AS "Đơn giá (VND)"
FROM products;
~~~

If the SQL engine supports accented Vietnamese identifiers and standard double quotes, the result gets human-readable column names; yet `unit_price` **remains a numeric type**. Changing the label alone does not insert grouping separators, add the `₫` symbol, or convert numbers into strings.

Separating responsibilities cleanly helps you:

- Preserve the ability to **compute, compare, aggregate, and sort by true values**.
- Support multiple languages and regional conventions (`vi-VN`, `en-US`, …) without rewriting SQL.
- Provide a stable API contract so applications read strongly typed data.
- Avoid duplicating or hardcoding presentation logic inside the database.

This lesson focuses on **column labels in `SELECT`, result value types, and choosing the right layer to format output**.

## 2. Running Sample Dataset

The SQL statements use basic syntax with typed date literals as in PostgreSQL and standard SQL. Some DBMSs write date literals or type declarations differently; the portability section notes what to adjust.

~~~sql
CREATE TABLE products (
    product_id     INTEGER PRIMARY KEY,
    product_name   VARCHAR(100) NOT NULL,
    unit_price     DECIMAL(12, 2) NOT NULL,
    stock_quantity INTEGER NOT NULL,
    stocked_on     DATE NOT NULL,
    category_code  VARCHAR(30) NOT NULL,
    note           VARCHAR(100)
);

INSERT INTO products (
    product_id, product_name, unit_price, stock_quantity,
    stocked_on, category_code, note
)
VALUES
    (101, 'Sổ tay',  45000.00, 12, DATE '2026-10-15', 'STATIONERY', NULL),
    (102, 'Bàn phím', 890000.00, 3, DATE '2026-11-01', 'ELECTRONICS', 'Bảo hành 12 tháng'),
    (103, 'Chuột',   255000.00, 0, DATE '2026-09-30', 'ELECTRONICS', NULL),
    (104, 'Cáp USB', 120000.00, 8, DATE '2026-11-03', 'ELECTRONICS', 'USB-C');
~~~

This dataset highlights three types to pay attention to:

- `unit_price` uses `DECIMAL(12, 2)`: exact decimal values to the declared scale, suitable for monetary examples.
- `stocked_on` uses `DATE`: represents a **calendar date**; it carries no time-of-day or time zone.
- `note` allows `NULL`: a missing note differs from a specific note string.

Baseline query:

~~~sql
SELECT
    product_id,
    product_name,
    unit_price,
    stock_quantity,
    stocked_on,
    category_code,
    note
FROM products
ORDER BY product_id;
~~~

Result (representing missing cells as `NULL` text for readability):

| product_id | product_name | unit_price | stock_quantity | stocked_on | category_code | note |
| ---: | --- | ---: | ---: | --- | --- | --- |
| 101 | Sổ tay | 45000.00 | 12 | 2026-10-15 | STATIONERY | NULL |
| 102 | Bàn phím | 890000.00 | 3 | 2026-11-01 | ELECTRONICS | Bảo hành 12 tháng |
| 103 | Chuột | 255000.00 | 0 | 2026-09-30 | ELECTRONICS | NULL |
| 104 | Cáp USB | 120000.00 | 8 | 2026-11-03 | ELECTRONICS | USB-C |

Row ordering is guaranteed by `ORDER BY product_id`, not by physical row storage. How a SQL client displays numbers, dates, and `NULL` may differ from this table; they remain typed values in the result.

## 3. Setting Column Labels with AS

### 3.1. Syntax and Meaning of Aliases

In the `SELECT` list, use `AS` to assign an alias to a column or expression:

~~~sql
SELECT
    product_id AS id,
    product_name AS name,
    unit_price AS price
FROM products
ORDER BY product_id;
~~~

| id | name | price |
| ---: | --- | ---: |
| 101 | Sổ tay | 45000.00 |
| 102 | Bàn phím | 890000.00 |
| 103 | Chuột | 255000.00 |
| 104 | Cáp USB | 120000.00 |

`id`, `name`, and `price` are **query column labels**. The `products` table still keeps its original column names `product_id`, `product_name`, and `unit_price`. An alias does not alter the table definition or create new columns in the database.

Many SQL engines allow omitting `AS` here:

~~~sql
SELECT product_name name
FROM products;
~~~

Even so, `AS` is clearer and easier to read, especially with complex expressions or aliases close to SQL keywords.

### 3.2. Labeling Computed Expression Columns

The `SELECT` list can contain expressions; assign clear aliases so consumers do not have to rely on DBMS-generated expression names:

~~~sql
SELECT
    product_id,
    product_name,
    unit_price * stock_quantity AS inventory_value
FROM products
ORDER BY product_id;
~~~

| product_id | product_name | inventory_value |
| ---: | --- | ---: |
| 101 | Sổ tay | 540000.00 |
| 102 | Bàn phím | 2670000.00 |
| 103 | Chuột | 0.00 |
| 104 | Cáp USB | 960000.00 |

`inventory_value` remains a **numeric value**, because the input expression performs arithmetic multiplication. That is a meaningful business calculation appropriate to perform in SQL. Displaying it as `2.670.000 ₫` on screen is a separate presentation step.

If you merely write `SELECT unit_price * stock_quantity FROM products`, many DBMSs assign an engine-specific output column name such as the expression text or an auto-generated name. An alias makes the output predictable and easy to access.

### 3.3. Friendly Labels for Ad-Hoc Viewing vs. Stable Names for Machine Reading

When running a manual report for Vietnamese readers, you can use accented labels with spaces:

~~~sql
SELECT
    product_name AS "Tên sản phẩm",
    unit_price AS "Đơn giá",
    stocked_on AS "Ngày nhập kho"
FROM products
ORDER BY product_id;
~~~

Double quotes enclose **identifiers** in standard SQL and PostgreSQL. They are not single quotes for string literals. DBMSs such as MySQL and SQL Server have different identifier-quoting syntax or settings.

For SQL used in applications, APIs, ETL pipelines, or views referenced by multiple systems, stable technical labels are usually better:

~~~sql
SELECT
    product_id,
    product_name,
    unit_price,
    stocked_on
FROM products
ORDER BY product_id;
~~~

Then the application maps them:

| Stable Data Name | Vietnamese UI Label | English UI Label |
| --- | --- | --- |
| `product_name` | Tên sản phẩm | Product name |
| `unit_price` | Đơn giá | Unit price |
| `stocked_on` | Ngày nhập kho | Stocked on |
| `stock_quantity` | Số lượng tồn | Stock quantity |

Changing the UI language does not require renaming database columns or breaking the server's data contract.

### 3.4. Alias Scope

`ORDER BY` can usually reference an alias defined in `SELECT`:

~~~sql
SELECT
    product_name,
    unit_price * stock_quantity AS inventory_value
FROM products
ORDER BY inventory_value DESC, product_name;
~~~

However, in standard SQL, that alias is **not directly available in the same query level's `WHERE` clause**:

~~~sql
-- Not portable; many DBMSs raise an error:
SELECT
    product_name,
    unit_price * stock_quantity AS inventory_value
FROM products
WHERE inventory_value > 1000000;
~~~

To filter, you can repeat the expression:

~~~sql
SELECT
    product_name,
    unit_price * stock_quantity AS inventory_value
FROM products
WHERE unit_price * stock_quantity > 1000000
ORDER BY inventory_value DESC;
~~~

Or compute it in a subquery/CTE and filter in the outer level. Alias scope in `GROUP BY` and `HAVING` also varies across engines; never assume every clause follows the same alias rule.

## 4. SQL Results Have Both Labels and Data Types

A result set is not just display strings. It also carries **column metadata**: column count, labels, data types, and other details exposed by the driver. Example:

~~~sql
SELECT
    product_name AS name,
    unit_price AS price,
    stocked_on AS imported_on,
    unit_price * stock_quantity AS stock_value
FROM products
ORDER BY product_id;
~~~

The output labels are `name`, `price`, `imported_on`, `stock_value`. Regarding types:

| Result Column | Meaning | Value Type to Preserve |
| --- | --- | --- |
| `name` | Product name | String |
| `price` | Unit price | Decimal numeric value |
| `imported_on` | Stocking date | Calendar date |
| `stock_value` | Inventory value | Computed numeric value |
 
Aliasing `unit_price` as `price` **does not turn a number into a string**. Conversely, a formatting function that returns text strips numeric or date semantics from the output:

~~~sql
-- PostgreSQL illustration: TO_CHAR returns formatted text.
SELECT
    product_name,
    TO_CHAR(stocked_on, 'DD/MM/YYYY') AS stocked_on_text
FROM products
ORDER BY product_id;
~~~

Here `stocked_on_text` is text (e.g., `01/11/2026`), unlike the underlying `stocked_on` column of type `DATE`. Putting `date` or `text` in an alias name does not determine the type; **the expression** determines the result data type.

This directly affects filtering, sorting, calculations, time-zone conversion, and mapping into Java or web application types.

## 5. Which Layer Should Format Output?

A common separation of concerns:

~~~text
                 DATABASE
    products.unit_price: DECIMAL(12,2)
    products.stocked_on: DATE
                    |
                    v
                SQL / VIEW
      SELECT needed columns, business
      expressions, stable aliases
                    |
                    v
            SERVICE / API / DTO
      Typed values, category codes,
      business rules, time zones
                    |
                    v
           UI / REPORTS / EXPORT
      Localized labels, currency/date
      formatting, NULL display, units, colors
                    |
                    v
          End user reads output
~~~

| Layer | Responsibility | Example |
| --- | --- | --- |
| Schema / database | Store data with consistent types, constraints, and semantics | `unit_price DECIMAL(12,2)`, `stocked_on DATE` |
| SQL query | Select columns, filter, join, aggregate, compute values, assign aliases | `unit_price * stock_quantity AS inventory_value` |
| Service / API | Shape returned data, DTO mapping, currency codes, business rules, client contract | `unitPrice`, `currencyCode = "VND"` |
| UI / reports | Localize labels; format currency, dates, ratios, units; render missing-value placeholders | "Đơn giá", "890.000 ₫", "01/11/2026" |
| Export pipeline | Format appropriately for the **destination**: human-readable files vs. machine-readable data | Excel with numeric cells and currency format; localized report CSV headers |

This separation is a **design guideline**, not a ban on formatting functions in SQL. A fixed report query whose output is strictly for human viewing or an agreed export specification can format right in SQL once conventions are settled. What to avoid is mixing raw data with presentation strings inside a shared multi-purpose interface.

## 6. Formatting Numbers and Currency

### 6.1. Keep Numeric Values Numeric for Accurate Computation

Query:

~~~sql
SELECT
    product_name,
    unit_price,
    stock_quantity,
    unit_price * stock_quantity AS inventory_value
FROM products
ORDER BY unit_price DESC;
~~~

It returns numeric values that can still be summed, filtered, and sorted:

~~~sql
SELECT
    SUM(unit_price * stock_quantity) AS total_inventory_value
FROM products;
-- 4,170,000.00 numerically; client display may vary.
~~~

The sum is **4,170,000** (540,000 + 2,670,000 + 0 + 960,000); its true nature remains a number, not a string with grouping separators.

A cast like:

~~~sql
-- Avoid for downstream computation pipelines if intended only for formatting:
SELECT CAST(unit_price AS VARCHAR(32)) AS unit_price_text
FROM products;
~~~

converts prices into **character strings**. Sorting with `ORDER BY unit_price_text` typically uses lexicographical string order rather than numeric order.

For instance, `'120000.00'` can sort before `'45000.00'` when compared as text, even though `120000 > 45000`. So to sort by price, use:

~~~sql
SELECT product_name, unit_price
FROM products
ORDER BY unit_price ASC, product_id ASC;
~~~

Filters must likewise use the numeric column:

~~~sql
SELECT product_name, unit_price
FROM products
WHERE unit_price >= 200000
ORDER BY unit_price DESC;
~~~

Never convert prices to strings first and then apply `>` or `<` on strings.

### 6.2. Currency Units and Locale Are Contextual Metadata

A bare number `890000.00` is not enough to know whether to print `890.000 ₫` or `$890,000.00`. You need at least:

- **Currency code**, typically an ISO 4217 code like `VND` or `USD`.
- **Viewer locale**, such as `vi-VN` or `en-US`.
- **Rounding rules**, decimal precision, and the smallest currency unit accepted by business rules.

If all prices are VND, the API contract or domain configuration must state that explicitly. In multi-currency systems, pair amounts with a `currency_code` so units are never lost.

In Java, you can use `NumberFormat` to format by locale:

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

Locale locale = Locale.forLanguageTag("vi-VN");
NumberFormat currencyFormatter = NumberFormat.getCurrencyInstance(locale);
currencyFormatter.setCurrency(Currency.getInstance("VND"));

BigDecimal price = new BigDecimal("890000.00");
String label = currencyFormatter.format(price);

// Example locale-formatted output:
// "890.000 ₫" (symbol/spacing may depend on the environment).
~~~

The value `price` remains a `BigDecimal`; `label` is purely the presentation string. Most business-layer monetary calculations should keep using exact numeric types like `BigDecimal`, rather than parsing `label` back into numbers.

In a JavaScript UI:

~~~javascript
const formatter = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND"
});

const displayPrice = formatter.format(890000);
// Example: "890.000 ₫"
~~~

This JavaScript example uses a number within `Number`'s safe integer range purely to illustrate **display formatting**. For large monetary amounts or strict decimal exactness, do not blindly convert every database `DECIMAL` into a JavaScript `Number` for arithmetic; use an appropriate numeric contract, a dedicated decimal library, or integer minor units per your design.

### 6.3. Rounding: Distinguish Arithmetic from Printing

Sometimes calculations require rounding per business rules, in which case computing in SQL makes sense:

~~~sql
SELECT
    product_name,
    ROUND(unit_price * 0.90, 2) AS discounted_price
FROM products
ORDER BY product_id;
~~~

`discounted_price` remains a numeric value in DBMSs supporting this `ROUND` signature. That differs from a UI printing `890000` as `890.000 ₫`. **Rounding values** affects totals, taxes, and reconciliation, so business rules must be agreed upon. **Formatting displayed digits** must never silently mutate underlying computed values.

## 7. Formatting Dates and Times

### 7.1. DATE Is a Calendar Date, Not a "dd/MM/yyyy" String

With `stocked_on DATE`, SQL stores date information as a typed value:

~~~sql
SELECT
    product_name,
    stocked_on
FROM products
ORDER BY stocked_on ASC, product_id ASC;
~~~

Dates sort in **chronological calendar order**. On the sample data, the chronological order is:

1. Chuột — 2026-09-30
2. Sổ tay — 2026-10-15
3. Bàn phím — 2026-11-01
4. Cáp USB — 2026-11-03

A Vietnamese presentation might render `30/09/2026`, `15/10/2026`, `01/11/2026`, `03/11/2026`. Converting dates to `dd/MM/yyyy` strings and **sorting as strings** breaks calendar order: `'01/11/2026'` sorts before `'30/09/2026'` lexicographically.

In Java, use proper date types and formatters:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalDate stockedOn = LocalDate.of(2026, 11, 1);
DateTimeFormatter formatter = DateTimeFormatter
        .ofPattern("dd/MM/uuuu", Locale.forLanguageTag("vi-VN"));

String displayDate = stockedOn.format(formatter);
// "01/11/2026"
~~~

The query layer returns `DATE`, the service maps it to `LocalDate`, and the presentation layer produces `displayDate`. For APIs, ISO date format `2026-11-01` is normally better as a machine-readable contract because it avoids day/month ambiguity.

### 7.2. DATE, TIMESTAMP, and Time Zones Are Different Concepts

- `DATE` represents a calendar date, not an absolute instant in time.
- `TIME` represents time of day, with time-zone behavior depending on the exact type.
- `TIMESTAMP`/`DATETIME` may represent date and time **without a time zone** depending on the DBMS.
- Time-zone-aware instant types like PostgreSQL `TIMESTAMPTZ` must be interpreted per DBMS rules; storage and display behavior can vary across systems.

For events like "when an order was created", most systems should store a consistent **instant** and display it in the user's time zone. For pure dates like "birth date" or "stocked on date", never casually convert them into timestamps and accidentally shift the calendar day when rendered in another time zone.

If the UI receives a date as `YYYY-MM-DD`, handle it as a **calendar date**. Do not blindly call `new Date(dateString)` and render in the user's local time zone without understanding UTC parsing rules; some parsers shift the displayed date backward or forward by a day in other time zones.

### 7.3. Formatting in SQL Should Be Intentional

PostgreSQL provides:

~~~sql
SELECT
    product_name AS "Sản phẩm",
    TO_CHAR(stocked_on, 'DD/MM/YYYY') AS "Ngày nhập"
FROM products
ORDER BY stocked_on, product_id;
~~~

This is useful for a **one-off human-readable report**. However, `"Ngày nhập"` here is a **string**, and `TO_CHAR` does not share identical syntax across all SQL engines.

If the result feeds an API or downstream date filtering, prefer returning the `DATE` column `stocked_on`. Let the UI format it as `01/11/2026` or `Nov 1, 2026` according to the viewer's locale.

## 8. Status Labels, Business Codes, and NULL

### 8.1. Stable Status Codes, Localized Display Text

Suppose an application needs to show in-stock vs. out-of-stock products. SQL can compute a **semantically meaningful status code**:

~~~sql
SELECT
    product_id,
    product_name,
    CASE
        WHEN stock_quantity = 0 THEN 'OUT_OF_STOCK'
        ELSE 'AVAILABLE'
    END AS availability_code
FROM products
ORDER BY product_id;
~~~

| product_id | product_name | availability_code |
| ---: | --- | --- |
| 101 | Sổ tay | AVAILABLE |
| 102 | Bàn phím | AVAILABLE |
| 103 | Chuột | OUT_OF_STOCK |
| 104 | Cáp USB | AVAILABLE |

The API can expose `availabilityCode`, and the UI maps it:

| Code | Vietnamese | English |
| --- | --- | --- |
| `AVAILABLE` | Còn hàng | In stock |
| `OUT_OF_STOCK` | Hết hàng | Out of stock |

For a single-language Vietnamese report, returning localized wording directly from `CASE` can be fine. For multi-language apps or multiple consumers, stable codes avoid hardcoding display language inside SQL.

`stock_quantity = 0` here is just an example. In a real system, "on sale", "in stock", or "orderable" may depend on reserved stock, listing status, and business policies; never infer it from a single column if the definition is richer.

### 8.2. Displaying NULL Values

~~~sql
SELECT product_id, product_name, note
FROM products
ORDER BY product_id;
~~~

For products 101 and 103, `note IS NULL`. You might want the screen to display **"Chưa có ghi chú"** (or "No note"), yet you should not store that phrase in the database in place of `NULL`. When data is genuinely missing, let `NULL` represent missingness.

In a report query, `COALESCE` can fit well:

~~~sql
SELECT
    product_name AS "Tên sản phẩm",
    COALESCE(note, 'Chưa có ghi chú') AS "Ghi chú"
FROM products
ORDER BY product_id;
~~~

The result contains the substituted text. However, if an API returns `note` with that replacement string, consumers can no longer tell apart a note that **literally says** "Chưa có ghi chú" from a **`NULL` value**. For shared APIs, returning `note: null` and letting the UI render a placeholder is much more transparent.

If business logic defines `NULL` as equivalent to a specific default value, using `COALESCE` in SQL can be the right call. Clearly distinguish **business value rules** from **display text**.

## 9. Should an API Return Display Labels or Typed Data?

Suppose the UI needs to display product 102. There are two interface styles:

**Pre-formatted payload tied to one fixed screen:**

~~~json
{
  "tenSanPham": "Bàn phím",
  "donGia": "890.000 ₫",
  "ngayNhap": "01/11/2026"
}
~~~

This is effortless to drop into a Vietnamese screen, yet `donGia` is already a string; an English UI or a summation task would have to strip formatting, parse locale rules, and recover the numeric value. Changing display labels ends up changing API property names.

**Data payload with an explicit contract:**

~~~json
{
  "productId": 102,
  "productName": "Bàn phím",
  "unitPrice": "890000.00",
  "currencyCode": "VND",
  "stockedOn": "2026-11-01",
  "stockQuantity": 3,
  "note": "Bảo hành 12 tháng"
}
~~~

In the second example, `unitPrice` is serialized as a decimal string **per this API's contract** to preserve exact decimal precision across platforms with different number representations. Another API might choose a JSON number or minor units (`integer`) with an explicit contract. JSON itself lacks dedicated `DECIMAL` or `DATE` types; therefore, the **API schema** must document semantic types and parsing rules for these fields.

From the second payload, every client can independently choose:

- Whether `unitPrice` is labeled "Đơn giá" or "Unit price".
- Whether currency is rendered as `890.000 ₫`, another locale format, or kept raw for machine consumption.
- Whether dates render as `01/11/2026` or `11/01/2026` per user preference.
- Whether `NULL` notes render blank, as a dash, or as "Chưa có ghi chú".

**There is no universal rule that every API must return numbers as strings.** What matters is a consistent contract that preserves data-type semantics, includes unit metadata, and never forces UIs or parsers to reverse-engineer formatted strings.

## 10. Reading Column Labels from a JDBC ResultSet

In Java/JDBC, `ResultSet` reads row data while `ResultSetMetaData` describes result columns. Example:

~~~java
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.Connection;
import java.math.BigDecimal;

String sql = """
    SELECT
        product_id AS id,
        product_name AS name,
        unit_price AS price
    FROM products
    ORDER BY product_id
    """;

try (PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet rs = statement.executeQuery()) {

    ResultSetMetaData metadata = rs.getMetaData();

    for (int column = 1; column <= metadata.getColumnCount(); column++) {
        System.out.println(metadata.getColumnLabel(column));
    }
    // Labels: id, name, price

    while (rs.next()) {
        int id = rs.getInt("id");
        String name = rs.getString("name");
        BigDecimal price = rs.getBigDecimal("price");

        System.out.println(id + " - " + name + " - " + price);
    }
}
~~~

In the snippet above:

- `getColumnLabel(index)` returns the **suggested display label** for the column, typically the `AS` alias if present.
- `getColumnName(index)` relates to the underlying column name, though alias/base-name mapping varies by driver and expression; do not rely on it to deduce physical column names for every query.
- `getBigDecimal("price")` still reads a **decimal number**, not a formatted currency string.
- Aliases are part of the result contract whenever code calls `getString("name")` or `getBigDecimal("price")`. Changing an alias in SQL can break mappers even when table data has not changed.

If the program needs to export a table with Vietnamese headers, map from stable keys `id`, `name`, `price` to presentation headers instead of rewriting SQL per language. The Java/JDBC layer can also format prices with `NumberFormat` or dates with `DateTimeFormatter` at the moment a human-readable report is generated.

## 11. When Is Formatting in SQL Reasonable?

Formatting directly in the database can make sense when the **final output is inherently human-readable text**, such as:

- Ad-hoc reports run directly in an SQL client.
- Dedicated reporting views with a fixed language, unit, and format contract.
- A text export pipeline matching an agreed formatting spec with the receiving system.
- Summaries generated and consumed entirely within a single DBMS dialect.

PostgreSQL example for a purely human-viewed report:

~~~sql
SELECT
    product_name AS "Sản phẩm",
    TO_CHAR(stocked_on, 'DD/MM/YYYY') AS "Ngày nhập",
    TO_CHAR(unit_price, 'FM999G999G990') AS "Đơn giá (VND)"
FROM products
ORDER BY stocked_on ASC, product_id ASC;
~~~

`TO_CHAR` returns a **string**; numeric format markers like `G` can depend on session/database locale settings. When designing shared reports, specify locale, sort order, and output purpose clearly. Avoid taking the formatted `"Đơn giá (VND)"` text output and feeding it into `SUM` or `AVG` in a subsequent step.

When writing SQL for a multilingual application, the better approach is usually:

~~~sql
SELECT
    product_id,
    product_name,
    unit_price,
    stocked_on,
    unit_price * stock_quantity AS inventory_value
FROM products
ORDER BY product_id;
~~~

Then let the UI or reporting engine decide how to display it.

### Excel, CSV, and Machine-Readable Files

For **Excel**, keep currency cells as numeric data and date cells as date data, applying **cell number formats**; that allows users to continue summing, filtering, and sorting with proper types.

For **CSV**, all cells are serialized as text. If the file is meant for machine consumption, prefer a consistent format contract such as:

~~~csv
product_id,product_name,unit_price,currency_code,stocked_on
102,Bàn phím,890000.00,VND,2026-11-01
~~~

If a CSV is a report for a user group and the spec calls for Vietnamese, headers can be "Mã sản phẩm", "Đơn giá (VND)", "Ngày nhập kho" with formatted numbers and dates. In that case, watch out for commas, decimal dots, field delimiters, quotes, and UTF-8 encoding, which CSV importers can interpret differently. Never mix "human-readable" and "machine-readable" contracts without stating so explicitly.

## 12. Portability and Common Pitfalls

### 12.1. Identifier Quoting and Aliases

| DBMS | Example Label with Spaces | Notes |
| --- | --- | --- |
| Standard SQL / PostgreSQL | `AS "Tên sản phẩm"` | Uses double quotes for identifiers |
| MySQL / MariaDB | `AS \`Tên sản phẩm\`` | MySQL uses backticks; SQL modes may allow double quotes |
| SQL Server | `AS [Tên sản phẩm]` | Supports square brackets; double quotes depend on `QUOTED_IDENTIFIER` |
| SQLite | `AS "Tên sản phẩm"` | Supports double quotes for identifiers |

Single quotes `'Tên sản phẩm'` are usually **string literals**, not standard identifier quoting. To avoid quoting everywhere, stable aliases in application SQL normally use `snake_case` or clear unaccented ASCII names.

### 12.2. Dialect-Dependent Number and Date Formatting Functions

| Need | Example Function / Approach | Notes |
| --- | --- | --- |
| Date formatting in PostgreSQL | `TO_CHAR(date_value, 'DD/MM/YYYY')` | Returns text |
| Formatting in SQL Server | `FORMAT(value, format, culture)` or `CONVERT` with style | Dialect-specific syntax, culture, and function cost |
| Formatting in MySQL | `DATE_FORMAT(date_value, format)`, `FORMAT(number, decimals)` | Engine-specific patterns, locale, and return behavior |
| Formatting in SQLite | `strftime(format, date_value)` | Date/time formatting rules depend on SQLite date/time functions |
| Presentation in Java / web | `NumberFormat`, `DateTimeFormatter`, `Intl.NumberFormat` | Independent of SQL dialect, adapts to user locale |

Similarly named functions across two engines do not guarantee identical parameters or outputs. If portability and multiple locales are goals, keep formatting out of SQL. If a report must use a DBMS-specific function, document the dialect and version.

### 12.3. Collation, Time Zones, and Ordering

Formatting is not the same as **comparison rules**. String ordering under `ORDER BY product_name` can vary across collations; changing a display label to Vietnamese does not alter the database collation. If sorting must follow a user's language, explicitly design whether sorting happens in the DB (appropriate collation) or in the UI, especially with server-side pagination.

Likewise, time-zone-aware instants must be converted to the target time zone before formatting as date/time. The exact same instant can be late evening in one country and early next morning in another. Never produce a fixed formatted string in the database and assume it represents every user's local time.

## 13. Common Mistakes and How to Avoid Them

| Pattern | Problem | Better Approach |
| --- | --- | --- |
| `SELECT unit_price AS "890.000 ₫"` | An alias is a **column name**, not number formatting | Use a meaningful alias like `unit_price`; format values in UI |
| `CAST(unit_price AS VARCHAR)` then `ORDER BY` result | Text sorting breaks numeric order | Sort by the numeric `unit_price` column |
| Returning `TO_CHAR(stocked_on, ...)` from every API | Loses date type and hardcodes one format | Return dates per machine contract; format in UI |
| Using the label "Đơn giá" as a shared JSON key | Hard to localize, breaks consumers on label tweaks | Use stable keys; localize labels in UI |
| Converting `DECIMAL` to `FLOAT` for easy formatting | Risks precision loss in monetary math | Keep decimal or defined currency representation |
| Writing `'Chưa có ghi chú'` in place of `NULL` | Loses distinction between missing data and real text | Store `NULL`; UI renders placeholders |
| `SELECT *` then reading columns by index | Schema changes can break mapping | Select explicit columns and aliases |
| Summing strings that already contain currency symbols | Forces re-parsing and breaks across locales | Compute on typed numbers first, format last |
| Sorting dates already converted to `DD/MM/YYYY` | Lexicographical order is not calendar order | Sort by `DATE`/timestamp type |
| Using `AS "Tên sản phẩm"` while mapper reads `product_name` | Result column name changed | Align mapper or keep stable aliases |
| Using UI label text instead of SQL status codes | Text depends on language and is brittle in logic | Return stable codes; UI translates to labels |
| Forcing every date into a UTC timestamp | Calendar dates can shift across time zones | Distinguish `DATE` from absolute instants |

## 14. Practice Exercises

Use the `products` table from section 2. Keep the original sample data intact.

### Exercise 1 — Distinguish Labels from Values

What does the following query change in the table?

~~~sql
SELECT
    product_name AS "Tên sản phẩm",
    unit_price AS "Đơn giá"
FROM products
ORDER BY product_id;
~~~

**Answer:** it changes neither table structure nor stored data. It only changes the **labels of the two result columns**; `unit_price` remains numeric. You cannot infer that the query added thousands separators or currency symbols.

### Exercise 2 — Label a Computable Expression

Retrieve product name, unit price, stock quantity, and inventory value using the alias `inventory_value`. Sort by inventory value descending, breaking ties by `product_id` ascending.

~~~sql
SELECT
    product_name,
    unit_price,
    stock_quantity,
    unit_price * stock_quantity AS inventory_value
FROM products
ORDER BY inventory_value DESC, product_id;
~~~

The product names in order are: **Bàn phím, Cáp USB, Sổ tay, Chuột**. The corresponding inventory values are 2,670,000, 960,000, 540,000, and 0 (still numeric values in the SQL result).

### Exercise 3 — Choose the Formatting Layer

A product has `unit_price = 890000.00` and `stocked_on = DATE '2026-11-01'`. An application has a Vietnamese UI, an English UI, and a partner API. Which option should you choose?

A. Use `TO_CHAR`/formatting functions in every query and return Vietnamese strings to all three consumers.

B. Return typed data with an explicit contract from the backend; let each UI format by locale, while the partner API receives machine-readable data.

**Answer:** B is generally much better. A only makes sense for a fixed report whose output is explicitly specified as Vietnamese text.

### Exercise 4 — Distinguish Numbers from Strings When Sorting

Explain why these two queries can return rows in different orders:

~~~sql
-- Numeric sort:
SELECT product_name, unit_price
FROM products
ORDER BY unit_price ASC;

-- String sort:
SELECT
    product_name,
    CAST(unit_price AS VARCHAR(32)) AS price_text
FROM products
ORDER BY price_text ASC;
~~~

**Answer:** the first compares prices numerically; the second compares strings per text/collation rules. For example, `'120000.00'` can sort before `'45000.00'`, opposite to numeric order. To display formatted prices while sorting properly, keep the numeric column as the sort key.

### Exercise 5 — Designing Multilingual Labels

An API returns:

~~~json
{
  "productName": "Chuột",
  "unitPrice": "255000.00",
  "currencyCode": "VND",
  "stockedOn": "2026-09-30",
  "note": null
}
~~~

Propose Vietnamese and English UI labels for `productName` and `unitPrice`, and explain how `note = null` should be displayed.

**Hint:** Vietnamese UI: "Tên sản phẩm", "Đơn giá"; English UI: "Product name", "Unit price". The `note` field can be shown blank or as "Chưa có ghi chú"/"No note", while the API still returns `null` per contract instead of storing placeholder text in the database.

### Exercise 6 — JDBC Results

Given:

~~~sql
SELECT product_name AS name, unit_price AS price
FROM products
WHERE product_id = 102;
~~~

In JDBC, what two names are used to read the result, and which Java type is appropriate for reading price without losing decimal precision?

**Answer:** access `rs.getString("name")` and `rs.getBigDecimal("price")`. `BigDecimal` is appropriate for the example monetary price; changing aliases to `"Tên sản phẩm"` or `"Đơn giá"` changes the column labels seen by the driver and may require updating mappers.

## 15. Takeaways

**`AS` labels result columns; it does not control how values are formatted.** Keep `DECIMAL` columns numeric for summing, filtering, and sorting; keep `DATE` columns as dates for chronological comparison. Turning numbers into currency strings, dates into regional formats, and status codes into Vietnamese or English text usually belongs to the **presentation layer**. SQL can still compute business expressions, provide stable aliases, and generate text reports when human-readable text is the required final output.

When designing a `SELECT`, ask yourself: **am I naming data, computing a business value, or formatting for a human reader?** That answer decides whether the job belongs to an SQL alias, typed computation in the database/service, or a formatter in the UI and reporting layer.
