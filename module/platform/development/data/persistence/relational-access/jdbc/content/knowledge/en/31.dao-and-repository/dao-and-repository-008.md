# Designing Structured and Explicitly Parameterized Dynamic Queries in JDBC

## 1. The problem: flexible filters with safe, verifiable SQL

In Java applications using **JDBC**, a repository often powers search screens where users toggle multiple filters on and off:

- Filter listings by city.
- Select one or more listing statuses.
- Choose a monthly rent range.
- Search for text within the title.
- Sort by newest or by price.
- Fetch a page of results with a row limit and offset.

Writing a separate hardcoded SQL statement for every filter combination explodes quickly. Yet concatenating user input directly into SQL risks **SQL injection**, misaligned `?` placeholders, missing whitespace, and unmaintainable queries.

An **unsafe** example:

```java
String sql = "SELECT * FROM rental_listings WHERE city = '"
        + cityFromRequest
        + "' ORDER BY "
        + sortFromRequest;
```

Both `cityFromRequest` and `sortFromRequest` can alter SQL syntax. Single quotes break the query; crafted inputs alter filter semantics. Switching `+` for `StringBuilder` **solves nothing** if untrusted values are still interpolated straight into SQL text.

This lesson belongs to the **DAO and Repository** chapter of the **JDBC** module, covering relational database access via drivers, `DataSource`, `PreparedStatement`, and `ResultSet`, practicing parameterized SQL, CRUD, connection management, transactions, batching, error handling, and performance with standard Java APIs.

After this lesson, you can:

1. Model search filters with a strongly typed criteria object and explicit validation rules.
2. Build dynamic SQL from **controlled syntax fragments** instead of arbitrary string interpolation.
3. Pair **every `?` placeholder with a typed argument in exact order**, ensuring complete, accurate binding.
4. Safely handle optional filters, `IN` lists, `LIKE` wildcards, `ORDER BY`, and pagination.
5. Separate DAO/repository, business, and transaction-ownership responsibilities.
6. Design unit tests, integration tests, and measurements for dynamic queries on your target JDBC driver/DB.

**Core principle:** *Dynamic SQL may adapt its structure to business conditions, yet every **data value** from callers must pass through `PreparedStatement` parameters. Every varying **syntax fragment** must come from a controlled set of choices.*

## 2. Separate three kinds of information before building SQL

A search query involves three kinds of information with different trust levels and handling rules:

| Kind | Examples | How to Handle |
|---|---|---|
| **Data values** | `"Hà Nội"`, `15000000`, `"ACTIVE"`, `"100%"` | Pass via `?` placeholders and typed setters |
| **Query structure** | Include/omit `WHERE city = ?`, `IN (?, ?)`, `EXISTS (...)` | Assemble from tested, deterministic code branches |
| **SQL identifiers / keywords** | Table names, sort columns, `ASC`, `DESC` | Pick from an **allowlist** or enum mapped to fixed SQL; never bind with `?` |

A common misconception:

```java
// Not a valid way to choose a sort column.
String sql = """
        SELECT listing_id, title
        FROM rental_listings
        ORDER BY ?
        """;
ps.setString(1, sortColumnFromUser);
```

Placeholders represent **SQL values**, not column names. `ORDER BY ?` does not let callers pick arbitrary columns; many DBs treat it as a constant expression producing no meaningful ordering, or reject it outright.

Similarly:

```sql
SELECT * FROM ? WHERE listing_id = ?
```

does not bind the table name via the first placeholder in standard JDBC. When dynamic table/column selection is truly required, define permitted choices and map them to **application-controlled constant SQL fragments**. Reject out-of-allowlist inputs via validation instead of concatenating HTTP strings into SQL.

### 2.1. Recommended processing flow

```mermaid
flowchart TD
    A["Input from API/service"] --> B["Typed and validated SearchCriteria"]
    B --> C["Query builder with fixed SQL fragments"]
    C --> D["CompiledQuery: SQL + ordered bind list"]
    D --> E["PreparedStatement created on Connection"]
    E --> F["Bind each argument at positions 1..N"]
    F --> G["executeQuery()"]
    G --> H["ResultSet -> DTO"]
    H --> I["Close ResultSet/Statement/Connection by owner"]
```

Treat the **SQL + bind arguments** pair as a single unit. Do not build SQL in one method and separately build an argument array in another with duplicated conditionals: modifying a single branch makes `?` placeholders fall out of sync with setter calls.

## 3. Practice problem: searching rental listings

Assume this **PostgreSQL** table:

```sql
CREATE TABLE rental_listings (
    listing_id   BIGINT PRIMARY KEY,
    title        VARCHAR(200) NOT NULL,
    city         VARCHAR(80) NOT NULL,
    status       VARCHAR(16) NOT NULL
                 CHECK (status IN ('ACTIVE', 'PAUSED', 'RENTED')),
    monthly_rent NUMERIC(12, 2) NOT NULL
                 CHECK (monthly_rent >= 0),
    posted_at    TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_listings_city_status_newest
ON rental_listings (
    city,
    status,
    posted_at DESC,
    listing_id DESC
);
```

This DDL illustrates a specific DBMS. `TIMESTAMPTZ`, index syntax, and query planner behavior vary in MySQL, SQL Server, and Oracle. This index is a **candidate to benchmark**, not a guarantee that every filter combination will be fast.

Sample rows:

```sql
INSERT INTO rental_listings
    (listing_id, title, city, status, monthly_rent, posted_at)
VALUES
    (101, 'Căn hộ gần công viên', 'Hà Nội',
     'ACTIVE', 12000000.00, TIMESTAMPTZ '2026-01-10 09:00:00+07'),
    (102, 'Studio trung tâm', 'Hà Nội',
     'PAUSED', 9000000.00, TIMESTAMPTZ '2026-01-12 10:00:00+07'),
    (103, 'Phòng đầy đủ nội thất', 'Đà Nẵng',
     'ACTIVE', 7000000.00, TIMESTAMPTZ '2026-01-11 08:00:00+07'),
    (104, 'Căn hộ 100% ánh sáng', 'Hà Nội',
     'ACTIVE', 15000000.00, TIMESTAMPTZ '2026-01-13 08:00:00+07');
```

We want to support these optional search criteria:

| Criterion | Expected Java Type | Rules |
|---|---|---|
| City | `String city` | `null`/blank means no filter; otherwise exact match |
| Title substring | `String titleContains` | Literal substring match; `%` and `_` must be escaped |
| Status set | `Set<ListingStatus>` | `null` means no filter; empty set means **no status matches** |
| Minimum rent | `BigDecimal minRent` | Optional; non-negative |
| Maximum rent | `BigDecimal maxRent` | Optional; not below minimum rent |
| Sort order | `SortOrder` enum | Exactly one permitted option |
| Page size | `int limit` | From 1 to 200 |
| Starting offset | `int offset` | Non-negative; can cap to avoid excessive offsets |

The rules for `null`, blank, and empty sets are **explicitly published business contracts**, not automatic JDBC behavior. Another app might reject an empty status set as invalid input, yet should never silently treat an empty set as "all statuses."

## 4. Designing a strongly typed SearchCriteria object

Instead of taking `Map<String, Object>` or opaque string lists, create a criteria object with explicit fields.

```java
public enum ListingStatus {
    ACTIVE,
    PAUSED,
    RENTED
}

public enum SortOrder {
    NEWEST,
    RENT_ASC,
    RENT_DESC
}
```

Both enums are **application-controlled Java types**, never raw SQL strings from requests. The API layer converts user strings to enums and returns 400 if an input is unrecognized.

Search criteria:

```java
import java.math.BigDecimal;
import java.util.Objects;
import java.util.Set;

public record SearchCriteria(
        String city,
        String titleContains,
        Set<ListingStatus> statuses,
        BigDecimal minRent,
        BigDecimal maxRent,
        SortOrder sort,
        int limit,
        int offset
) {
    public SearchCriteria {
        city = normalize(city);
        titleContains = normalize(titleContains);

        // null: no filter; Set.of(): matches no rows.
        statuses = statuses == null ? null : Set.copyOf(statuses);

        Objects.requireNonNull(sort, "sort");

        if (city != null && city.length() > 80) {
            throw new IllegalArgumentException("city too long");
        }
        if (titleContains != null && titleContains.length() > 120) {
            throw new IllegalArgumentException(
                    "titleContains too long");
        }
        if (minRent != null && minRent.signum() < 0) {
            throw new IllegalArgumentException("minRent negative");
        }
        if (maxRent != null && maxRent.signum() < 0) {
            throw new IllegalArgumentException("maxRent negative");
        }
        if (minRent != null && maxRent != null
                && minRent.compareTo(maxRent) > 0) {
            throw new IllegalArgumentException(
                    "minRent greater than maxRent");
        }
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException(
                    "limit must be within 1..200");
        }
        if (offset < 0 || offset > 100_000) {
            throw new IllegalArgumentException(
                    "offset invalid or too large");
        }
    }

    private static String normalize(String text) {
        if (text == null) {
            return null;
        }
        String cleaned = text.trim();
        return cleaned.isEmpty() ? null : cleaned;
    }
}
```

**Key points:**

- `SearchCriteria` is a Java 17+ record—a **pure data carrier** holding no `Connection`, `PreparedStatement`, or JDBC resources.
- `Set.copyOf(statuses)` creates an unmodifiable copy. Callers cannot mutate the set after the repository begins building the query, and `null` elements are rejected.
- Validation runs before opening a connection, keeping invalid requests away from the DB.
- Uses `BigDecimal` instead of `double` for monetary values to avoid binary floating-point rounding errors.
- `offset <= 100_000` is an **illustrative policy**, tuned to real SLAs and scale; deep offsets generally warrant switching to keyset pagination.
- `trim()` is used for this example's input normalization. If business logic requires matching leading/trailing whitespace literally, adjust normalization rules.
- Enums alone do not guarantee users have permission to query every status. Authorization and tenant isolation must still be enforced at the query/service layer.

## 5. The QueryPlan pattern: SQL and parameters always travel together

To avoid "added `?` but forgot to bind," the repository can use an intermediate structure holding:

1. The complete SQL after selecting active predicates.
2. A bind list in **exact placeholder order**.
3. Each bind carrying the right typed JDBC setter.

Java structure example:

```java
private sealed interface SqlArg
        permits TextArg, DecimalArg, IntArg {
    void bind(PreparedStatement ps, int index) throws SQLException;
}

private record TextArg(String value) implements SqlArg {
    @Override
    public void bind(PreparedStatement ps, int index)
            throws SQLException {
        ps.setString(index, value);
    }
}

private record DecimalArg(BigDecimal value) implements SqlArg {
    @Override
    public void bind(PreparedStatement ps, int index)
            throws SQLException {
        ps.setBigDecimal(index, value);
    }
}

private record IntArg(int value) implements SqlArg {
    @Override
    public void bind(PreparedStatement ps, int index)
            throws SQLException {
        ps.setInt(index, value);
    }
}

private record QueryPlan(String sql, List<SqlArg> args) {
    private QueryPlan {
        args = List.copyOf(args);
    }
}
```

These are **nested types inside the repository class**, declared `private`. Required imports are `java.sql.PreparedStatement`, `java.sql.SQLException`, `java.math.BigDecimal`, and `java.util.List`.

Binding loop:

```java
int parameterIndex = 1;

for (SqlArg arg : query.args()) {
    arg.bind(statement, parameterIndex);
    parameterIndex++;
}
```

JDBC parameter indexes are **1-based**, unlike 0-based `List` indexes. Each argument is added to `QueryPlan.args` **at the exact moment** its SQL fragment appends the corresponding `?`.

### 5.1. Why not just use `List<Object>` and `setObject`?

`PreparedStatement.setObject(index, value)` is convenient, yet relying solely on `List<Object>` can become ambiguous for SQL `NULL`, `DECIMAL`, `TIMESTAMP WITH TIME ZONE`, arrays, enums, or DB-specific types.

Typed holders like `TextArg`, `DecimalArg`, and `IntArg` lock down binding decisions when constructing the query. For `NULL`, you can add a dedicated binder:

```java
private record NullArg(int sqlType) implements SqlArg {
    @Override
    public void bind(PreparedStatement ps, int index)
            throws SQLException {
        ps.setNull(index, sqlType);
    }
}
```

To use it, add `NullArg` to `SqlArg`'s `permits` clause. Choose `java.sql.Types` or `JDBCType` matching the schema. Never replace SQL NULL with an empty string or zero if their business meanings differ.

In a small app, direct setters inside the repository are also fine. **The point of QueryPlan is not to build a complex framework**, but to keep SQL structure and binding order centralized, explicit, and testable.

## 6. Complete repository: assembling dynamic SQL from structured fragments

Below is a Java 17+ implementation using `DataSource` and standard JDBC. To keep the example self-contained, it includes the enums, criteria, and binders from Sections 4–5 as **nested types within one class**.

### 6.1. `ListingRepository` code

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLDataException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.StringJoiner;

public final class ListingRepository {
    public enum ListingStatus {
        ACTIVE, PAUSED, RENTED
    }

    public enum SortOrder {
        NEWEST, RENT_ASC, RENT_DESC
    }

    public record SearchCriteria(
            String city,
            String titleContains,
            Set<ListingStatus> statuses,
            BigDecimal minRent,
            BigDecimal maxRent,
            SortOrder sort,
            int limit,
            int offset
    ) {
        public SearchCriteria {
            city = normalize(city);
            titleContains = normalize(titleContains);
            statuses = statuses == null
                    ? null : Set.copyOf(statuses);
            Objects.requireNonNull(sort, "sort");

            if (city != null && city.length() > 80) {
                throw new IllegalArgumentException("city too long");
            }
            if (titleContains != null
                    && titleContains.length() > 120) {
                throw new IllegalArgumentException(
                        "titleContains too long");
            }
            if (minRent != null && minRent.signum() < 0) {
                throw new IllegalArgumentException("minRent negative");
            }
            if (maxRent != null && maxRent.signum() < 0) {
                throw new IllegalArgumentException("maxRent negative");
            }
            if (minRent != null && maxRent != null
                    && minRent.compareTo(maxRent) > 0) {
                throw new IllegalArgumentException(
                        "Invalid rent range");
            }
            if (limit < 1 || limit > 200) {
                throw new IllegalArgumentException(
                        "limit must be within 1..200");
            }
            if (offset < 0 || offset > 100_000) {
                throw new IllegalArgumentException(
                        "offset out of allowed range");
            }
        }

        private static String normalize(String value) {
            if (value == null) {
                return null;
            }
            String trimmed = value.trim();
            return trimmed.isEmpty() ? null : trimmed;
        }
    }

    public record Listing(
            long id,
            String title,
            String city,
            ListingStatus status,
            BigDecimal monthlyRent,
            Instant postedAt
    ) {}

    private sealed interface SqlArg
            permits TextArg, DecimalArg, IntArg {
        void bind(PreparedStatement ps, int index)
                throws SQLException;
    }

    private record TextArg(String value) implements SqlArg {
        @Override
        public void bind(PreparedStatement ps, int index)
                throws SQLException {
            ps.setString(index, value);
        }
    }

    private record DecimalArg(BigDecimal value) implements SqlArg {
        @Override
        public void bind(PreparedStatement ps, int index)
                throws SQLException {
            ps.setBigDecimal(index, value);
        }
    }

    private record IntArg(int value) implements SqlArg {
        @Override
        public void bind(PreparedStatement ps, int index)
                throws SQLException {
            ps.setInt(index, value);
        }
    }

    private record QueryPlan(String sql, List<SqlArg> args) {
        private QueryPlan {
            args = List.copyOf(args);
        }
    }

    private final DataSource dataSource;

    public ListingRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public List<Listing> search(SearchCriteria criteria)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            return search(connection, criteria);
        }
    }

    /**
     * Uses caller-owned Connection.
     * Does not commit, rollback, or close the connection.
     */
    public List<Listing> search(
            Connection connection, SearchCriteria criteria
    ) throws SQLException {
        Objects.requireNonNull(connection, "connection");
        Objects.requireNonNull(criteria, "criteria");

        QueryPlan query = compile(criteria);

        try (PreparedStatement ps =
                     connection.prepareStatement(query.sql())) {
            int parameterIndex = 1;
            for (SqlArg arg : query.args()) {
                arg.bind(ps, parameterIndex++);
            }

            List<Listing> results = new ArrayList<>();
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong("listing_id");
                    if (rs.wasNull()) {
                        throw new SQLDataException(
                                "listing_id is SQL NULL");
                    }

                    String title = rs.getString("title");
                    String city = rs.getString("city");
                    String rawStatus = rs.getString("status");
                    BigDecimal rent =
                            rs.getBigDecimal("monthly_rent");
                    Timestamp posted =
                            rs.getTimestamp("posted_at");

                    if (title == null || city == null
                            || rawStatus == null || rent == null
                            || posted == null) {
                        throw new SQLDataException(
                                "Result missing required column");
                    }

                    ListingStatus status;
                    try {
                        status = ListingStatus.valueOf(rawStatus);
                    } catch (IllegalArgumentException invalid) {
                        throw new SQLDataException(
                                "Invalid listing status",
                                invalid);
                    }

                    results.add(new Listing(
                            id,
                            title,
                            city,
                            status,
                            rent,
                            posted.toInstant()
                    ));
                }
            }
            return List.copyOf(results);
        }
    }

    private static QueryPlan compile(SearchCriteria c) {
        StringBuilder sql = new StringBuilder("""
                SELECT listing_id, title, city, status,
                       monthly_rent, posted_at
                FROM rental_listings
                """);

        List<String> predicates = new ArrayList<>();
        List<SqlArg> args = new ArrayList<>();

        if (c.city() != null) {
            predicates.add("city = ?");
            args.add(new TextArg(c.city()));
        }

        if (c.titleContains() != null) {
            // SQL ESCAPE '!' treats %/_/! in input as literal characters.
            predicates.add("title LIKE ? ESCAPE '!'");
            args.add(new TextArg(
                    "%" + escapeLike(c.titleContains()) + "%"));
        }

        if (c.statuses() != null) {
            if (c.statuses().isEmpty()) {
                // Convention: empty status set -> 0 rows.
                predicates.add("1 = 0");
            } else {
                StringJoiner slots =
                        new StringJoiner(", ", "status IN (", ")");

                // Use enum order, independent of Set iteration order.
                for (ListingStatus status : ListingStatus.values()) {
                    if (c.statuses().contains(status)) {
                        slots.add("?");
                        args.add(new TextArg(status.name()));
                    }
                }
                predicates.add(slots.toString());
            }
        }

        if (c.minRent() != null) {
            predicates.add("monthly_rent >= ?");
            args.add(new DecimalArg(c.minRent()));
        }

        if (c.maxRent() != null) {
            predicates.add("monthly_rent <= ?");
            args.add(new DecimalArg(c.maxRent()));
        }

        if (!predicates.isEmpty()) {
            sql.append("\nWHERE ")
                    .append(String.join(" AND ", predicates));
        }

        // Only fixed fragments permitted by the enum.
        String orderBy = switch (c.sort()) {
            case NEWEST ->
                    "posted_at DESC, listing_id DESC";
            case RENT_ASC ->
                    "monthly_rent ASC, listing_id ASC";
            case RENT_DESC ->
                    "monthly_rent DESC, listing_id DESC";
        };

        sql.append("\nORDER BY ").append(orderBy);

        // LIMIT/OFFSET uses PostgreSQL syntax for this example.
        sql.append("\nLIMIT ? OFFSET ?");
        args.add(new IntArg(c.limit()));
        args.add(new IntArg(c.offset()));

        return new QueryPlan(sql.toString(), args);
    }

    private static String escapeLike(String value) {
        // Must escape the escape character before % and _.
        return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
    }
}
```

This is **one complete class** containing its nested types. If you already created standalone enums/records from Section 4, avoid duplicate top-level types; when using this self-contained version, reference `ListingRepository.SearchCriteria`, `ListingRepository.ListingStatus`, and `ListingRepository.SortOrder`.

### 6.2. Calling the repository

Example querying active listings in Hà Nội priced between 8 and 15 million, sorted ascending by rent:

```java
ListingRepository repository =
        new ListingRepository(configuredDataSource);

var criteria = new ListingRepository.SearchCriteria(
        "Hà Nội",
        null,
        Set.of(ListingRepository.ListingStatus.ACTIVE),
        new BigDecimal("8000000.00"),
        new BigDecimal("15000000.00"),
        ListingRepository.SortOrder.RENT_ASC,
        20,
        0
);

List<ListingRepository.Listing> listings =
        repository.search(criteria);
```

`configuredDataSource` must be created and configured by the application upfront. Calling code needs imports for `java.math.BigDecimal`, `java.util.List`, and `java.util.Set`.

The logical SQL generated:

```sql
SELECT listing_id, title, city, status, monthly_rent, posted_at
FROM rental_listings
WHERE city = ?
  AND status IN (?)
  AND monthly_rent >= ?
  AND monthly_rent <= ?
ORDER BY monthly_rent ASC, listing_id ASC
LIMIT ? OFFSET ?;
```

Bind order:

| JDBC Index | Setter | Example Value |
|---:|---|---|
| 1 | `setString` | `"Hà Nội"` |
| 2 | `setString` | `"ACTIVE"` |
| 3 | `setBigDecimal` | `8000000.00` |
| 4 | `setBigDecimal` | `15000000.00` |
| 5 | `setInt` | `20` |
| 6 | `setInt` | `0` |

Zero raw user inputs are interpolated into SQL structure. Only predefined fragments such as `city = ?`, `status IN (?)`, and `ORDER BY monthly_rent ASC, listing_id ASC` appear in the SQL.

### 6.3. Why does the query builder keep order synchronized?

Look at:

```java
if (c.city() != null) {
    predicates.add("city = ?");
    args.add(new TextArg(c.city()));
}

if (c.minRent() != null) {
    predicates.add("monthly_rent >= ?");
    args.add(new DecimalArg(c.minRent()));
}
```

Every time a predicate adds placeholders, the code immediately adds **matching arguments right alongside it**. When a predicate is skipped, both `?` and its bind vanish together. Maintainers never manually recalculate parameter indexes across dozens of filter combinations.

Even so, tests are still needed when adding multi-placeholder fragments—especially `BETWEEN ? AND ?`, parameterized subqueries, or `OR` groups. A SQL fragment with two `?` placeholders must register **two arguments in order**. Using `List<SqlArg>` does not magically eliminate intra-fragment mismatches.

## 7. Dynamic cases easily mishandled

### 7.1. Optional filters: absent, empty, and real values

If the API defines:

- `city == null`: **no city predicate**.
- `city == ""` or whitespace-only: normalized to `null`.
- `city == "Hà Nội"`: adds `city = ?` and binds the value.

These three states need not mean the same thing for every domain field. For instance, a "sub-code" field might need to search for an actual empty string, requiring different normalization.

For the status set:

- `statuses == null`: no status filter.
- `statuses.isEmpty()`: result must be empty; builder adds `1 = 0`.
- `statuses = Set.of(ACTIVE, PAUSED)`: `status IN (?, ?)` with two binds.

**Do not** accidentally skip empty sets just because a loop adds no `?`: doing so could return **all statuses** instead of zero rows, violating the caller's contract.

### 7.2. SQL NULL needs its own explicit filter state when required

In SQL:

```sql
column_name = NULL
```

is not the proper null check. Checking nulls normally requires:

```sql
column_name IS NULL
```

If a nullable column like `archived_at` needs filtering across "all," "only non-archived," and "only archived," a clear three-state enum beats an ambiguous `Boolean`:

```java
enum ArchivedFilter {
    ALL, ONLY_NOT_ARCHIVED, ONLY_ARCHIVED
}
```

Matching fragments:

```sql
-- ALL: add no predicate.

-- ONLY_NOT_ARCHIVED:
archived_at IS NULL

-- ONLY_ARCHIVED:
archived_at IS NOT NULL
```

These fragments need no placeholders since they carry no bound data value. Filtering by a cutoff timestamp like `archived_at >= ?` does require binding a timestamp. `NULL` filter semantics must be explicit in the search criteria rather than guessed from a Java field being null.

### 7.3. Multiple OR conditions require parentheses

To match titles containing a keyword **or** exact city, while still requiring active status:

```sql
WHERE status = ?
  AND (title LIKE ? ESCAPE '!' OR city = ?)
```

Omitting parentheses:

```sql
WHERE status = ?
  AND title LIKE ? ESCAPE '!'
  OR city = ?
```

accepts listings in that city even when `status` does not match, because `AND` binds tighter than `OR`.

The builder should emit the entire `OR` group as **one parenthesized fragment** with ordered binds instead of joining loose clauses and letting SQL operator precedence surprise you.

### 7.4. BETWEEN and inclusive bounds

The rent filter in our example uses:

```sql
monthly_rent >= ?
AND monthly_rent <= ?
```

which **includes** both minimum and maximum bounds. `BETWEEN ? AND ?` also has inclusive endpoints for typical SQL types, yet makes one-sided ranges awkward. Two independent comparisons handle "min only" and "max only" cleanly.

For timestamps, half-open intervals `created_at >= ? AND created_at < ?` often avoid boundary overlaps across adjacent date ranges; specify boundary semantics and timezones clearly in the API contract.

## 8. Dynamic IN lists: placeholder count must match element count

A dynamic list of values cannot be passed like this:

```java
// Invalid in standard JDBC for arbitrary SQL IN lists.
ps.setString(1, "ACTIVE,PAUSED");
```

with SQL:

```sql
WHERE status IN (?)
```

That single `?` represents **one string value** `"ACTIVE,PAUSED"`, not `"ACTIVE"` and `"PAUSED"`.

The straightforward JDBC approach for small lists:

```sql
WHERE status IN (?, ?)
```

and bind each element with its matching setter. Section 6's builder generates the exact placeholder count from `Set<ListingStatus>`, bounded by the enum.

### 8.1. Empty sets and very large lists

`IN ()` is invalid or inconsistently supported across SQL databases. For empty inputs, pick one explicit policy:

- **Zero results:** emit `1 = 0` or return an empty list without running SQL, when appropriate.
- **No filter:** apply only when the API contract explicitly defines an empty collection as "unfiltered."

Never silently switch from the first policy to the second, as that can create data or authorization bugs.

With thousands of IDs, a massive `IN (?, ?, ...?)` can hit parameter limits, increase parse overhead, and bloat plan caches with distinct shapes. Depending on DB/driver, consider:

- Chunking the list per business constraints.
- Using a **SQL array parameter** if supported by dialect/driver, e.g., `Connection.createArrayOf(...)` bound via `java.sql.Array`.
- Using a temporary or staging table of IDs with `JOIN`/`EXISTS`.
- Using table-valued parameters or equivalent DB features.

Never turn an ID list into `"1,2,3"` and concatenate it into SQL. Having parsed integers in Java does not substitute for placeholders and schema/permission controls.

### 8.2. Choosing deterministic ordering for IN values

`Set` has no guaranteed iteration order by contract. Building SQL from `HashSet` iteration can shuffle bind order across calls. While set membership semantics stay identical, logging, testing, and query plan comparisons suffer.

In our example, the builder iterates `ListingStatus.values()` in enum declaration order and includes matching statuses. Thus `Set.of(PAUSED, ACTIVE)` and `Set.of(ACTIVE, PAUSED)` emit identical SQL structure and bind order.

For lists of `long` IDs, you can sort a copy before binding when order has no business meaning. **Do not** sort when order carries meaning elsewhere, such as preserving user-specified priority.

## 9. LIKE is parameterized yet still interprets wildcards

`PreparedStatement.setString()` stops input from acting as **arbitrary SQL syntax**, yet `LIKE` still interprets pattern wildcards:

- `%`: matches any string of zero or more characters.
- `_`: matches any single character.
- `ESCAPE` character: marks wildcards as literal characters.

Suppose a user searches literally for `"100%"` in titles. Writing only:

```java
ps.setString(1, "%" + titleContains + "%");
```

builds `%100%%`, matching `"1000"` as well as titles containing a percent sign. That is a **search semantics bug**, even without SQL injection.

### 9.1. Escaping wildcard characters in data

Using `!` as the escape character:

```sql
title LIKE ? ESCAPE '!'
```

Java helper:

```java
static String escapeLike(String value) {
    return value.replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

// Input: "100%"
// Bind:  "%100!%%"
String pattern = "%" + escapeLike("100%") + "%";
ps.setString(1, pattern);
```

In SQL supporting `ESCAPE '!'`, `!%` matches literal `%`, while the outer `%`s are **application-added wildcards** allowing substring matches anywhere in the title.

If input contains `!`, escape it to `!!` first; reversing replacement order would double-escape newly inserted escape characters.

### 9.2. LIKE impacts indexes and performance

Leading-wildcard patterns `'%keyword%'` cannot always leverage ordinary B-tree indexes. For large tables and heavy text search, consider full-text search, trigram indexes, or an indexing mechanism suited to your DB/application.

Case sensitivity of `LIKE` depends on DB and collation. PostgreSQL offers `ILIKE`, which is PostgreSQL-specific rather than portable JDBC SQL. Case-insensitive matching requires deciding normalization rules and matching indexes.

**Do not blindly write `LOWER(column) LIKE LOWER(?)`** without measuring index impact; wrapping columns in functions can disable regular indexes unless matching functional indexes exist.

## 10. Dynamic sorting: choose only from an enum/allowlist

Section 6 offers three options:

| `SortOrder` | Allowed SQL |
|---|---|
| `NEWEST` | `ORDER BY posted_at DESC, listing_id DESC` |
| `RENT_ASC` | `ORDER BY monthly_rent ASC, listing_id ASC` |
| `RENT_DESC` | `ORDER BY monthly_rent DESC, listing_id DESC` |

Every `ORDER BY` fragment lives **in code**. Users can never send `"monthly_rent DESC; DROP TABLE ..."` and have it land in SQL.

If an API receives:

```json
{"sort": "rent_ascending"}
```

the controller/service maps `"rent_ascending"` to `SortOrder.RENT_ASC`. Unmapped inputs trigger validation errors or fall back to an **explicitly documented default**. Never try to "strip dangerous characters" from a sort string and interpolate the rest into SQL.

### 10.1. Tie-breakers for deterministic ordering

If 50 listings share the same `monthly_rent`, writing only:

```sql
ORDER BY monthly_rent ASC
```

does not guarantee row order across equal rents. Under offset pagination, tied rows can repeat or disappear between page fetches.

Adding a unique tie-breaker:

```sql
ORDER BY monthly_rent ASC, listing_id ASC
```

yields deterministic ordering over **a fixed dataset**. It does not prevent duplicates/skips if data mutates across requests; that requires snapshot/isolation or pagination design.

### 10.2. Never allow arbitrary column names or indexes

Even passing an integer column index:

```java
sql.append(" ORDER BY ").append(userColumnIndex);
```

gives callers control over sorting expressions/columns and complicates field visibility control. Map vetted choices to explicit fragments. For internal reports needing dynamic columns, define per-permission, per-query allowlists.

## 11. Dynamic pagination: LIMIT/OFFSET and keyset

Section 6's PostgreSQL example uses:

```sql
ORDER BY posted_at DESC, listing_id DESC
LIMIT ? OFFSET ?
```

`limit` and `offset` are bound with `setInt` and validated to prevent oversized requests. Pagination syntax differs across DBs: some use `OFFSET ... FETCH NEXT ...` or DB-specific expressions, and not every syntax position accepts placeholders identically.

For multi-RDBMS support, extract a small **pagination dialect** abstraction with tested implementations. Never concatenate untrusted syntax parts from users. Static dialect SQL strings may vary while pagination numbers remain parameterized where supported.

### 11.1. Drawbacks of large OFFSETs

With `OFFSET 100000`, many DBs must scan or skip through large numbers of rows before returning the next page. As tables grow, deep offsets slow down even for 20-row pages.

For sequential timeline browsing, **keyset pagination** often fits better. PostgreSQL example on `(posted_at, listing_id)` descending:

```sql
SELECT listing_id, title, city, status, monthly_rent, posted_at
FROM rental_listings
WHERE (posted_at, listing_id) < (?, ?)
ORDER BY posted_at DESC, listing_id DESC
LIMIT ?;
```

The first two parameters represent the last row of the previous page (timestamp and ID); the last parameter is the page limit. Active search filters must still be applied along with matching sort order. Never reuse an offset query plan when switching to keyset without updating bind order.

### 11.2. Keyset does not automatically create a consistent snapshot

If listings are inserted, deleted, or have `posted_at` updated while a user pages forward, results can shift. Keyset avoids deep-offset scans and many row-shift duplicates, yet does not provide a frozen snapshot across separate HTTP requests.

When strict point-in-time consistency is required, use suitable DB isolation/snapshots or bookmark data. Never keep a `Connection`/`ResultSet` open indefinitely waiting for a user to click "Next Page."

## 12. DAO, Repository, and transactions: per-layer responsibilities

A module can be organized as:

```text
Controller / API
    |
    v
Validation + SearchCriteria
    |
    v
Service (business rules, authorization)
    |
    v
ListingRepository
    |           |
    |           +-- QueryPlan / SqlArg
    |
    +-- DataSource / Connection
                |
                v
      PreparedStatement -> ResultSet -> Listing DTO
```

**DAO** typically emphasizes data-access mechanics, SQL structure, and row mapping. **Repository** exposes domain-oriented APIs such as `search(criteria)`, `findById(id)`, or `save(listing)`. Names and boundaries vary across projects; what matters is keeping SQL assembly out of controllers and keeping business logic out of repositories.

### 12.1. Two Connection ownership modes

Section 6's repository supports:

```java
repository.search(criteria);
```

where the repository **borrows and closes its own Connection** for a standalone query.

It also supports:

```java
repository.search(existingConnection, criteria);
```

where the caller owns `existingConnection`. The repository **only** creates/closes `PreparedStatement` and `ResultSet`; it never calls `commit()`, `rollback()`, or `close()` on the caller's connection.

This distinction is essential when a service needs multiple reads inside one transaction or mixes dynamic queries with CRUD writes. Never let child repositories open separate connections and assume they share a transaction.

### 12.2. Service-owned transaction example

A service can coordinate as follows (simplified skeleton):

```java
try (Connection connection = dataSource.getConnection()) {
    if (!connection.getAutoCommit()) {
        throw new SQLException(
                "Requires a transaction owner matching pool configuration");
    }

    connection.setAutoCommit(false);

    try {
        // updateRepository.updateSomething(connection, ...);
        List<ListingRepository.Listing> items =
                listingRepository.search(connection, criteria);

        // Business checks over items inside this transaction.
        connection.commit();
        return items;
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This is an **illustrative service method skeleton**, assuming `dataSource`, `listingRepository`, and `criteria` exist. Production code needs connection state restoration policies, handling for unknown `commit()` outcomes, isolation rules, and pool/framework transaction integration. If `commit()` throws a connection error, calling rollback afterward does not prove the transaction rolled back.

For a single standalone `SELECT` needing no snapshot/transaction guarantees, opening a manual transaction is usually unnecessary. Wrapping heavy dynamic reads in idle transactions can hold snapshots/locks longer than needed.

### 12.3. Security predicates must apply before queries execute

Tenant, authorization, and visibility constraints must never be optional caller-skippable filters:

```sql
WHERE tenant_id = ?
  AND visibility = 'PUBLIC'
  -- Append optional search filters only after mandatory predicates.
```

`tenant_id` must come from **server-trusted auth context**, never raw request payloads. The query builder should inject mandatory security predicates where user criteria cannot omit them.

Filtering rows in Java after fetching everything from the DB is not an adequate authorization boundary: unauthorized data has already crossed into application memory. Even with DB row-level security, test against actual DB account permissions and session contexts.

## 13. When queries grow complex: compose fragments without over-engineering a framework

With five filters, a single builder in the repository suffices. Across many screens and filter groups, extract small structured fragments:

```java
record Fragment(String sql, List<SqlArg> args) {
    Fragment {
        args = List.copyOf(args);
    }
}
```

Composition rules:

1. `Fragment.sql` comes solely from **vetted templates/enums**, never user-supplied SQL strings.
2. `Fragment.args` holds the exact binds required by that fragment, in appearance order.
3. Combining fragments always combines **both SQL and args**—never one without the other.
4. `AND`/`OR` groups include parentheses enforcing precedence.
5. One final step appends `ORDER BY`, pagination, and bounds checks.

Conceptual composition:

```text
BASE SELECT
+ required tenant predicate
+ optional city fragment
+ optional status IN fragment
+ optional price range fragments
+ allowlisted ORDER BY
+ pagination fragment
= CompiledQuery(sql, params)
```

Avoid turning search filters into a "mini SQL language" letting callers specify arbitrary operators, column names, JOIN strings, or expressions. The more control callers have over syntax, the harder security, correctness, and performance become to guarantee.

### 13.1. Dynamic JOINs: consider EXISTS to avoid row multiplication

Suppose `listing_photos` holds multiple photos per listing. If the filter is "listings having at least one approved photo," joining all photos is unnecessary:

```sql
SELECT l.listing_id, l.title
FROM rental_listings AS l
WHERE EXISTS (
    SELECT 1
    FROM listing_photos AS p
    WHERE p.listing_id = l.listing_id
      AND p.approved = ?
);
```

`EXISTS` expresses "at least one matching row" without duplicating parent listings per photo. If photo details are also needed, `JOIN` or a follow-up query fits better, requiring explicit cardinality and 1-to-N mapping.

When designing dynamic builders, think about **output cardinality**, not just appending `JOIN` strings. A seemingly minor filter can inflate row counts, break pagination, and skew counts if a join multiplies rows.

### 13.2. Separate page queries from total-count queries

A UI often needs both:

- Page query: `SELECT ... ORDER BY ... LIMIT ? OFFSET ?`.
- Total-count query: `SELECT COUNT(*) ... WHERE ...`.

Both queries share **the same filter predicates**, yet differ in projections, joins, sorting, and pagination. Reuse predicate fragments and ordered binds across two separate query plans. Never use `List.size()` of a 20-row page as the total match count.

When both queries run at slightly different instants, count and page items can diverge slightly under concurrent writes. Strict consistency requires an appropriate transaction/isolation level; never assume two independent queries share a snapshot.

### 13.3. Prevent accidental UPDATE/DELETE without WHERE

Dynamic predicates are not exclusive to `SELECT`. In write statements, omitting an optional filter could produce:

```sql
UPDATE rental_listings
SET status = ?
-- Missing WHERE: updates the entire table!
```

For filtered updates/deletes, enforce **at least one verified key/tenant/owner predicate**; if missing, **refuse to build the query**. Add scope caps and check update counts, though never rely on post-hoc update counts to undo an overly broad SQL write.

`PreparedStatement` protects **parameter values**, not missing business predicates or flawed conditions.

## 14. Performance: dynamic queries create multiple SQL shapes

### 14.1. Each predicate set can produce a distinct query shape

Examples:

```sql
SELECT ... FROM rental_listings WHERE city = ? ORDER BY ...;

SELECT ... FROM rental_listings
WHERE city = ? AND status IN (?, ?) ORDER BY ...;

SELECT ... FROM rental_listings
WHERE monthly_rent >= ? AND monthly_rent <= ?
ORDER BY ...;
```

Each query has a different structure, so the DB creates, caches, and optimizes distinct execution plans. If a builder emits thousands of shapes from unconstrained filter combinations and variable-length `IN` lists, prepared-statement and plan-cache benefits diminish.

However, forcing every filter into one monolithic query like:

```sql
WHERE (? IS NULL OR city = ?)
  AND (? IS NULL OR status = ?)
```

**is not automatically better**. Optional `OR` predicates often prevent optimizers from choosing optimal indexes or yield poor plans across varying filter selectivities. Deciding between **fewer SQL shapes** and **clean, sargable predicates** must rest on real measurements.

### 14.2. Representative data matters more than mock benchmarks

A query that runs fast on an in-memory DB with 100 rows proves nothing about millions of rows skewed across cities, statuses, and prices.

Test on the target engine and driver with:

- Realistic listing volumes, including high-volume and low-volume cities.
- Skewed rent and status distributions.
- Long/short titles and Unicode/`LIKE` edge cases.
- Production-like indexes and optimizer statistics.
- Both common and rare filter combinations.
- Small `LIMIT`s, deep pages, and realistic concurrent users.
- Concurrent inserts/updates/deletes if production workloads include them.

### 14.3. Measure the entire JDBC cycle

For a search request, measure each phase separately:

| Phase | Measurement Point |
|---|---|
| Acquire connection | `DataSource.getConnection()` |
| Compile/prepare/bind | Build `QueryPlan`, `prepareStatement()`, invoke setters |
| Execute | `executeQuery()` |
| Consume | `ResultSet.next()`, getters, `Listing` instantiation |
| Cleanup | Close `ResultSet`, statement, and return connection to pool |
| Total | End-to-end repository call duration |

`executeQuery()` returning a `ResultSet` does not guarantee all rows have arrived in Java. Drivers often stream rows during `next()`; timing only `executeQuery()` can miss most of the cost.

Report p50/p95/p99, error rates, row counts, pool wait times, and DB CPU/I/O under concurrency. Inspect `EXPLAIN`/execution plans on the DB rather than looking solely at Java millisecond timings.

### 14.4. Query plans and data skew

If City A has 1 million listings and City B has 10, the same `city = ?` query may favor different plans. On PostgreSQL and other DBs, prepared-statement strategies, generic vs. custom plans, and column statistics affect performance depending on bind values.

When tuning, benchmark **representative inputs**, not just averages. Never log sensitive production values for profiling; log scenario IDs, query shapes, and permitted aggregate stats.

## 15. Testing dynamic query designs

### 15.1. Unit tests for criteria and query composition

No database is needed to verify structural invariants:

| Case | What to Assert |
|---|---|
| No optional filters | No invalid `WHERE`; includes `ORDER BY` and pagination |
| City only | Includes `city = ?` and one matching city bind |
| Min and max rent | Two placeholders in exact order with `BigDecimal` |
| Only min or only max | No dummy placeholder for missing bound |
| `null` statuses | No status filter |
| Empty status set | Produces non-matching condition, never `IN ()` |
| 2-element status set | `IN (?, ?)` and two binds in deterministic order |
| `titleContains = "100%"` | Pattern escaped properly preserving literal `%` |
| `titleContains` with `_` or `!` | Escaping preserves intended literal match |
| Sort `NEWEST/RENT_ASC/RENT_DESC` | Emits only allowlisted fragments |
| `minRent > maxRent` | Validation rejects before opening connection |
| Limit 0 or > 200 | Validation rejects |
| Negative or huge offset | Validation rejects |
| Input with quotes or SQL-like text | Appears only in binds, never as SQL syntax |

In Section 6, `compile(...)` is private. To unit-test SQL/bind compilation directly, extract it to a **package-private query compiler** with no DB access and inspect its output from same-package tests. Avoid widening public repository internals solely for unit tests; behavior tests against a real DB remain indispensable.

### 15.2. Integration tests with sample data

This requires a real JDBC driver and database:

1. Seed isolated `rental_listings` test data.
2. Call `search(...)` with city `"Hà Nội"` and `statuses = {ACTIVE}`; verify only matching listings return.
3. Specify rent range 10 to 15 million; verify endpoints are inclusive.
4. Search `"100%"` in titles; only rows containing literal `%` should match, not `"1000"`.
5. Pass `titleContains = "' OR 1=1 --"`; verify input does not alter SQL structure or dump the table.
6. Test every sort option; verify tie-breaking by `listing_id`.
7. Fetch page 1 and page 2 over **static** test data; verify no duplicates or gaps under test conditions.
8. Pass `statuses = Set.of()`; verify empty result per contract.
9. With non-matching filters, verify `List.of()` returns rather than throwing on empty `ResultSet`.
10. Insert an out-of-enum status in test DB (if schema permits or via relaxed test table) and verify mapper fails cleanly.
11. Simulate an error during `ResultSet.next()` or column getters; verify statement and connection close.
12. Run inside a caller-owned transaction; verify repository never commits, rolls back, or closes the caller's connection.
13. Verify on your target dialect/driver that `LIMIT ? OFFSET ?`, `LIKE ... ESCAPE '!'`, and timestamp mapping behave as expected.

### 15.3. JUnit 5 result-contract example

Assume a fixture supplying `testDataSource`, seeding Section 3's rows, and cleaning up after each test:

```java
@Test
void activeListingsInHaNoiAreFilteredAndSorted() throws SQLException {
    ListingRepository repo =
            new ListingRepository(testDataSource);

    var criteria = new ListingRepository.SearchCriteria(
            "Hà Nội",
            null,
            Set.of(ListingRepository.ListingStatus.ACTIVE),
            new BigDecimal("10000000"),
            new BigDecimal("15000000"),
            ListingRepository.SortOrder.RENT_ASC,
            20,
            0
    );

    var result = repo.search(criteria);

    assertEquals(List.of(101L, 104L),
            result.stream()
                    .map(ListingRepository.Listing::id)
                    .toList());
}

@Test
void emptyStatusSetMeansNoMatches() throws SQLException {
    ListingRepository repo =
            new ListingRepository(testDataSource);

    var criteria = new ListingRepository.SearchCriteria(
            null, null, Set.of(),
            null, null,
            ListingRepository.SortOrder.NEWEST,
            20, 0
    );

    assertTrue(repo.search(criteria).isEmpty());
}
```

These are **test methods inside a JUnit 5 test class**, using `org.junit.jupiter.api.Test` and static assertions from `org.junit.jupiter.api.Assertions`. Import `java.sql.SQLException`, `java.math.BigDecimal`, `java.util.List`, `java.util.Set`, and inject `testDataSource` from your test setup.

Fixtures must never share data with production. For parallel execution, give each test an isolated schema/key range or controlled reset. Dynamic query tests must assert **returned row data**, not merely that `PreparedStatement.executeQuery()` was invoked.

### 15.4. Never use mocks to claim SQL performance

Mocks can confirm a binder calls `setBigDecimal` at the right index, yet cannot prove PostgreSQL uses an index or returns 100,000 rows within budget. Split testing into:

- **Unit tests:** query compilation, validation, typed binding, error mapping.
- **Integration tests:** SQL dialect, real row results, ordering, escaping, transactions, resource cleanup.
- **Performance/load tests:** execution plans, data distributions, latency/throughput, pools, concurrency.

## 16. Debugging and observing dynamic queries safely

When a query returns no rows or runs slowly, you need to know which **query shape** executed. Yet logging raw SQL with interpolated user values risks leaking sensitive data and misrepresents how the driver actually bound parameters.

Log instead:

- Operation name: `ListingRepository.search`.
- Code-generated query template/shape containing `?` placeholders.
- Bind count and **types**; log actual values only as allowed by security/logging policy.
- Filter presence flags: `hasCity`, `statusCount`, `hasMinRent`, `hasMaxRent`.
- Validated sort enum, limit, and offset.
- Timings for borrow, prepare, execute, consume, and total.
- Row count returned, plus SQLState/vendor code on errors.
- Properly managed request/trace ID.

**Never** log DB passwords, tokens, PII, or full free-text search queries if data policy forbids it. Never log parameter-interpolated SQL strings unless genuinely needed and safeguarded.

A clean query builder also simplifies troubleshooting: `QueryPlan.sql` can be inspected directly in tests while bound arguments remain structured separately.

### 16.1. Common symptom diagnostic table

| Symptom | Likely Cause | Fix |
|---|---|---|
| "No value specified for parameter 3" | Added `?` without binding | Append SQL + args together; test filter combinations |
| "Parameter index out of range" | More binds than placeholders or wrong index | Check fragment/binder and 1-based JDBC indexes |
| Single match from `IN (?)` | Bound CSV string into one placeholder | Emit N `?` placeholders for N items or use supported DB array |
| `IN ()` syntax error | Empty input list | Emit `1=0` or handle per contract |
| Wrong sort order | Used `ORDER BY ?` for column name | Map enum to fixed SQL fragment |
| SQL injection in `ORDER BY` | Concatenated request column string | Allowlist; never concatenate raw input |
| Title search with `%` over-matches | Forgot to escape `LIKE` wildcards | Use `ESCAPE` and escape input properly |
| Duplicate rows across pages | Missing tie-breaker or concurrent edits | Unique tie-breaker, proper pagination/snapshot strategy |
| Total count differs from page rows | Used page size or inconsistent queries | Separate `COUNT(*)` with same predicates; mind isolation |
| Query slows down with optional OR | Less index-friendly SQL, altered plan | Benchmark representative data, check execution plan |
| Cross-tenant data leak | Caller could omit optional tenant predicate | Enforce tenant predicate from trusted auth context |
| Connection leak on mapping error | Missing resource scope | `try-with-resources`, test exception paths |
| Fails on different DB | Used DB-specific `LIMIT`/`ILIKE` | Extract dialect and integration-test each DB |

## 17. Code review checklist for dynamic queries

Before approving a dynamic query in a DAO/repository, check:

1. **Are inputs strongly typed?** Use records/criteria/enums instead of untyped `Map`/`String` bags.
2. **Does every field have clear null/empty rules?** Especially empty collections, open-ended ranges, and SQL NULL checks.
3. **Do all caller-supplied values go through `?`?** No string, money, or timestamp concatenation into SQL.
4. **Do all identifiers/`ORDER BY`/`JOIN` fragments come from allowlists?** Never treat `?` as a table/column binder.
5. **Are SQL and binds constructed together?** Does placeholder ordering match 1-based JDBC indexes?
6. **Does `IN` handle N=0, large N, and deterministic ordering?** Never emit `IN ()` or bind CSV strings.
7. **Does `LIKE` escape wildcards for literal matching?** Tested with `%`, `_`, escape char, and Unicode?
8. **Does pagination ordering have a unique tie-breaker?** Are page limits and deep-offset costs controlled?
9. **Are mandatory tenant/permission/owner predicates enforced?** Never skippable by caller filters.
10. **Does the mapper return DTOs and close `ResultSet`/`Statement` cleanly?** Is repository vs. caller `Connection` ownership clear?
11. **Does each transaction have one owner?** Repositories never self-commit or close caller-provided Connections.
12. **Do key combinations have unit/integration tests?** Verifying returned data, not just SQL strings?
13. **Was performance tested on representative data?** Checked plans, row counts, p95/p99, and concurrent load?
14. **Does logging protect sensitive data?** Observes only query shapes and safe bind metadata?
15. **Is the query builder still readable?** If deeply nested fragments pile up, split repositories or use a vetted query-builder library instead of an untested custom SQL engine.

## 18. Practice exercises

### Exercise 1 — Add a time-range filter

Extend `SearchCriteria` with `postedFrom` and `postedBefore` of type `Instant`. Emit:

```sql
posted_at >= ?
AND posted_at < ?
```

for whichever bounds are present. Use a DB-appropriate timestamp/offset-time binder; never interpolate `Instant.toString()` as SQL text. Test **inclusive-start, exclusive-end** bounds and timezone behavior.

### Exercise 2 — Add an "has approved photo" filter

Add `hasApprovedPhoto` as a three-state enum or `Boolean` with an explicit null contract. Use `EXISTS` or `NOT EXISTS` with a fixed subquery, verifying listings are not duplicated when multiple photos match. If parameterized with `approved = ?`, register its bind with the fragment.

### Exercise 3 — Test adversarial inputs

Search titles with:

```text
' OR 1=1 --
100%
a_b
a!b
"đường Nguyễn Trãi"
```

Verify inputs are treated strictly as data values, `LIKE` preserves literal semantics, and quotes, percent signs, underscores, or Unicode never alter SQL structure.

### Exercise 4 — Compare dynamic SQL vs. optional OR query

On a test DB with hundreds of thousands of skewed listings across cities:

1. Run the builder emitting `WHERE city = ? AND status IN (?, ?)`.
2. Compare against a fixed query using optional predicates `(? IS NULL OR city = ?)`.
3. Measure query plans, actual rows scanned, p95 latency, parse/plan counts, and throughput across hot and cold values.
4. Never draw conclusions from a single city/tenant or a tiny mock DB.

### Exercise 5 — Build a testable query compiler API

Extract `compile(criteria)` into a small package-internal object returning an immutable `QueryPlan`. Add unit tests for combinations:

- No filters, city only, price range only.
- Two/three statuses, empty set, wildcard title inputs.
- All sort enums.
- Valid/invalid pagination bounds.
- Placeholder/bind counts and ordering matching **each fragment's SQL**.

Then run integration tests via `DataSource` on a real DB to ensure the compiler does not merely emit "valid-looking" SQL, but returns the right rows.

## 19. Key takeaways

- **Good dynamic queries combine controlled syntax fragments with an ordered list of bound values.** Never concatenate user input directly into SQL.
- **`PreparedStatement` binds values only—never column names, table names, or SQL keywords.** Use enums/allowlists for sorting and structural choices.
- **Use strongly typed, validated criteria objects**; distinguish `null`, empty strings, empty collections, and SQL NULL explicitly.
- **Every `?` fragment must append its exact matching arguments right away.** JDBC bind indexes start at 1.
- **`IN` requires N placeholders for N values**, unless using DB/driver-supported array or table-valued parameters; avoid `IN ()`.
- **Injection-safe `LIKE` still interprets wildcards**, so escape `%`, `_`, and the escape character for literal substring searches.
- **`ORDER BY` needs a sort allowlist and unique tie-breaker** for stable pagination; deep offsets may require keyset pagination.
- **Repositories manage `ResultSet`/`Statement`, while `Connection`/transaction ownership must be unambiguous** between repository and caller.
- **Enforce authorization/tenant predicates from trusted context**, never letting users opt out via filters.
- **Test SQL shapes, bind ordering, real DB results, resource lifecycles, and performance on representative data.** Mocks never replace integration tests with a real JDBC driver and DBMS.
