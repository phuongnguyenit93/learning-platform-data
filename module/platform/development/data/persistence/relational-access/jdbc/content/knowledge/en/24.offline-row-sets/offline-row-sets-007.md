# Role of WebRowSet in XML Representation

When building **JDBC** applications, we typically read relational data through `Connection`, `PreparedStatement`, and `ResultSet`. However, if you need to **keep a dataset after closing the connection**, exchange it with another component, or save it as an XML document to reopen later, a standard `ResultSet` is unsuitable: it is bound to an active statement and connection.

**`WebRowSet`** addresses part of this need. It is a JDBC RowSet interface that represents tabular data, metadata, and certain RowSet properties/states in **XML structured per the WebRowSet specification**. `WebRowSet` extends `CachedRowSet`, so it can operate in **disconnected** mode: fetch data from the source, store a copy in memory, close the connection, and then iterate over the data or write/read XML.

However, clear distinctions must be made:

- **Offline does not mean zero memory usage.** `WebRowSet` is a RowSet that caches data, not a mechanism for reading millions of rows directly from XML with constant memory.
- **XML does not automatically synchronize the database.** Calling `writeXml` only exports the XML representation; `readXml` only reloads the RowSet. Writing changes back to the database requires a separate synchronization mechanism and an appropriate update contract.
- **XML is not automatically safe to expose publicly.** The document may contain all column values, metadata, and RowSet properties; sensitive data, access permissions, and untrusted XML inputs must be controlled.

This lesson is part of the **Offline Row Sets** chapter of the **JDBC** module and focuses on understanding what `WebRowSet` is, how it is used, and its boundaries compared to `ResultSet` and other RowSet types.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between `ResultSet`, `CachedRowSet`, and `WebRowSet`.
2. Create a `WebRowSet` via `RowSetProvider` without depending on JDK-internal classes.
3. Use `populate(ResultSet)` to capture a data copy from a `PreparedStatement` query.
4. Use `writeXml(OutputStream)` or `writeXml(Writer)` to export a RowSet as XML.
5. Use `readXml(InputStream)` or `readXml(Reader)` to restore a RowSet from XML.
6. Understand the **properties**, **metadata**, **data**, and row-state markers in the XML representation.
7. Read restored data without an open JDBC connection.
8. Distinguish an XML round-trip from database transactions/synchronization.
9. Identify risks related to sensitive data, untrusted XML, memory, and schema changes.

## 2. Where Does WebRowSet Fit in the JDBC Ecosystem?

The JDBC API has two related but distinct data models:

- `ResultSet`: the result of executing a statement; its lifecycle and scrolling/editing capabilities depend on the statement, connection, and driver.
- `RowSet`: a family of interfaces extending tabular dataset usage. Some implementations stay continuously connected, while others keep an in-memory copy for offline work.

Notable interfaces in the RowSet family:

| Interface | Primary Role | Characteristics |
| --- | --- | --- |
| `javax.sql.rowset.JdbcRowSet` | Wraps `ResultSet` usage with RowSet conveniences | Connected to the data source while operating |
| `javax.sql.rowset.CachedRowSet` | Caches a set of rows for use after disconnecting | Disconnected; can edit cached data and sync if properly configured |
| `javax.sql.rowset.WebRowSet` | Adds XML read/write representation to CachedRowSet | Disconnected and XML-capable |
| `javax.sql.rowset.FilteredRowSet` | Allows applying filter conditions on a RowSet | Extends CachedRowSet in the API hierarchy |
| `javax.sql.rowset.JoinRowSet` | Combines data from RowSets per supported capabilities | Suitable for some application-side combination cases |

Key inheritance relationship:

~~~text
ResultSet
   ^
   |
  RowSet
   ^
   |
CachedRowSet
   ^
   |
WebRowSet
~~~

`WebRowSet` is an **interface**, not a Java class you instantiate directly with `new WebRowSet()`. Use `RowSetProvider` and `RowSetFactory` to obtain an implementation:

~~~java
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.WebRowSet;

try (WebRowSet web = RowSetProvider.newFactory().createWebRowSet()) {
    // Use web as a dataset capable of writing/reading XML.
}
~~~

`RowSetProvider` is included in Java SE. When using the Java Platform Module System (JPMS), the application module must declare the appropriate dependencies, such as:

~~~java
module example.jdbc {
    requires java.sql;
    requires java.sql.rowset;
}
~~~

Do not instantiate internal classes like `com.sun.rowset.WebRowSetImpl` directly in application code. `javax.sql.rowset` and `RowSetProvider` form the Java-supported boundary; internal class paths may change or be restricted by the module system.

## 3. Offline Architecture: How Does Data Flow?

~~~mermaid
flowchart TD
    A["Database"] --> B["Connection + PreparedStatement"]
    B --> C["Connected ResultSet"]
    C -->|"WebRowSet.populate(rs)"| D["WebRowSet: cached data"]
    D --> E["Close ResultSet / Statement / Connection"]
    D -->|"writeXml(...)"| F["XML Document"]
    F -->|"readXml(...)"| G["New WebRowSet: cached data"]
    G --> H["Traverse with next/getXxx without DB"]
    G -.->|"Separate sync, if configured"| I["Database"]
~~~

There are four distinct phases:

1. **Query:** The database returns rows through a `ResultSet`.
2. **Disconnect:** `populate(rs)` copies required data and descriptive metadata into `WebRowSet`. Once populated, the connection can be closed.
3. **XML representation:** `writeXml` serializes RowSet state into an XML document matching the API-defined format.
4. **Restoration:** A new `WebRowSet` uses `readXml` to reconstruct the data/metadata and is traversed using familiar JDBC getters.

This differs from exporting data via SQL `SELECT ... FOR XML` or a custom XML builder library. `WebRowSet` has its **own XML schema**, so arbitrary XML cannot simply be loaded with `readXml`.

## 4. Core APIs to Remember

| Component | Method | Function |
| --- | --- | --- |
| Create RowSet | `RowSetProvider.newFactory().createWebRowSet()` | Creates an instance via the standard provider |
| Populate data | `populate(ResultSet)` | Copies rows and metadata from `ResultSet` into the RowSet |
| Export XML | `writeXml(OutputStream)` | Writes XML representation to a byte stream |
| Export XML | `writeXml(Writer)` | Writes XML representation to a character stream |
| Import XML | `readXml(InputStream)` | Restores RowSet from an XML document |
| Import XML | `readXml(Reader)` | Restores from a character stream |
| Traverse data | `beforeFirst()`, `next()`, `getXxx(...)` | Accesses cached data |
| Metadata | `getMetaData()` | Retrieves column names, types, and attributes |
| Read row state | `rowInserted()`, `rowUpdated()`, `rowDeleted()` | Checks row-modification flags where applicable |
| Sync DB | `acceptChanges(...)` | Requests `SyncProvider` to write changes to the data source; **separate from XML** |

`WebRowSet` also provides `writeXml(ResultSet, OutputStream)` and `writeXml(ResultSet, Writer)` overloads. These overloads export from a `ResultSet`. However, **do not assume they stream in constant memory**: `WebRowSet` still carries the caching nature of `CachedRowSet`. If you need to export millions of rows with bounded memory, use a `ResultSet.next()` loop with a dedicated streaming XML writer.

## 5. Complete Example: Reading JDBC Data and Saving as XML

Suppose there is an inventory table (SQL syntax is illustrative; adjust for target DBMS):

~~~sql
CREATE TABLE inventory_items (
    item_id BIGINT PRIMARY KEY,
    item_name VARCHAR(100) NOT NULL,
    available_units INTEGER
);
~~~

Sample data:

~~~sql
INSERT INTO inventory_items (item_id, item_name, available_units)
VALUES
    (1001, 'Keyboard', 12),
    (1002, 'Mouse', NULL),
    (1003, 'Monitor', 7);
~~~

Here `available_units` can be `NULL`. You must distinguish `NULL` from `0` when reading it back.

### 5.1. Exporting a Snapshot to an XML File

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.WebRowSet;

public final class InventoryXmlArchive {
    private final DataSource dataSource;

    public InventoryXmlArchive(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void exportSnapshot(long startId, Path xmlPath)
            throws SQLException, IOException {

        Objects.requireNonNull(xmlPath, "xmlPath");

        String sql = "SELECT item_id, item_name, available_units "
                   + "FROM inventory_items WHERE item_id >= ? "
                   + "ORDER BY item_id";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, startId);

            // Cap row count so WebRowSet does not cache too much.
            ps.setMaxRows(1_000);

            try (ResultSet rs = ps.executeQuery();
                 WebRowSet web =
                         RowSetProvider.newFactory().createWebRowSet()) {

                // Data and metadata are copied into cache.
                web.populate(rs);

                // Content is now owned by WebRowSet.
                // Connection is no longer needed to write XML
                // once populate completes.
                try (OutputStream output =
                             Files.newOutputStream(xmlPath)) {
                    web.writeXml(output);
                }
            }
        }
    }
}
~~~

Usage example:

~~~java
import java.nio.file.Path;
import java.nio.file.Paths;

InventoryXmlArchive archive = new InventoryXmlArchive(dataSource);
Path target = Paths.get("inventory-snapshot.xml");

archive.exportSnapshot(1001L, target);
~~~

**Explanation:**

- `Connection` and `PreparedStatement` are owned by the method and closed via `try-with-resources`.
- `PreparedStatement` uses the `?` placeholder instead of concatenating `startId` into SQL.
- `ps.setMaxRows(1_000)` limits rows retrieved in the example. A `WebRowSet` still stores data in memory; this limit prevents accidentally loading an entire table.
- `web.populate(rs)` creates a copy of data and metadata. Afterward, `web.writeXml(output)` writes the XML document without executing more SQL.
- `OutputStream` is closed within its scope. If an `IOException` or `SQLException` occurs, JDBC resources are also released.
- The example writes directly to the target file; **if writing fails mid-way, the file may be partially written**. For critical data, write to a temporary file in the same directory and publish/rename only after writing succeeds, with a fallback policy if the filesystem does not support atomic moves.

`WebRowSet` does not automatically validate business rules such as `available_units >= 0` or whether `item_name` is valid for your application. It only persists the JDBC data representation. Validation belongs in a separate business or input-validation layer.

### 5.2. If You Only Need XML Without an Offline Snapshot

A design question to ask: **Do you actually need a `WebRowSet`, or just an XML stream?**

- If you need to **send/receive a RowSet with metadata and structure matching the WebRowSet standard**, `WebRowSet` is a reasonable choice.
- If you only want an API returning business XML with a few fields, the WebRowSet format may carry excess metadata and be awkward for non-JDBC clients.
- If you want to export millions of rows, iterate `ResultSet` and write XML in a streaming fashion using StAX/SAX or equivalent; `WebRowSet` caches all fetched data and can exhaust RAM.

## 6. What Does WebRowSet XML Contain?

The document generated by `writeXml` follows the **WebRowSet format** (typically using namespace `http://java.sun.com/xml/ns/jdbc`). Important sections include:

| XML Section | Role |
| --- | --- |
| `webRowSet` | Root element and namespace/schema declarations |
| `properties` | RowSet properties such as SQL-related configuration and state |
| `metadata` | Column count, labels/names, JDBC types, and column descriptors |
| `data` | Rows and column values encoded in WebRowSet format |
| `currentRow` | Representation of an existing data row |
| `insertRow`, `deleteRow`, `modifyRow` | Representations of row modification states per schema/implementation |
| `columnValue` and update value elements | Column values and, in some cases, modification state |

The snippet below illustrates only **the information blocks**, not a complete XML document that can be passed directly into `readXml`:

~~~xml
<webRowSet xmlns="http://java.sun.com/xml/ns/jdbc">
  <properties>...</properties>
  <metadata>...</metadata>
  <data>
    <currentRow>
      <columnValue>1001</columnValue>
      <columnValue>Keyboard</columnValue>
      <columnValue>12</columnValue>
    </currentRow>
  </data>
</webRowSet>
~~~

Real documents contain required elements, properties, and metadata per the WebRowSet schema. **Do not use this abbreviated snippet to test `readXml`.** The right way to create valid XML is letting `writeXml` produce the document and testing round-trip parsing.

### How Does Metadata Help?

If an application simply writes:

~~~xml
<item>
  <id>1001</id>
  <name>Keyboard</name>
</item>
~~~

then that XML conveys values without specifying SQL types, column counts, or RowSet state. Conversely, `WebRowSet` XML is designed to describe **a relational dataset under JDBC conventions**, enabling a compatible `WebRowSet` to reconstruct the rows and access them with `ResultSet` methods.

Metadata is useful when exchanging data between two Java components that both understand WebRowSet. Yet it also makes documents **larger** and exposes database implementation details. If the goal is merely exchanging business data with web/mobile clients, custom contract XML or JSON is usually easier to manage and safer.

### SQL `NULL` Is Not an Empty String

In WebRowSet XML, SQL `NULL` values must be represented according to RowSet XML rules; never assume an empty tag always means `NULL`. For example:

- Column `available_units = 0` is a valid zero.
- Column `available_units = NULL` is SQL null.
- Column `item_name = ""` is an empty string, not equivalent to SQL null.

When reading via JDBC APIs, use the appropriate getter and `wasNull()` when the getter returns a primitive.

~~~java
int units = web.getInt("available_units");
Integer nullableUnits = web.wasNull()
        ? null
        : Integer.valueOf(units);
~~~

Preserving `NULL` semantics is one reason to let `writeXml/readXml` handle the WebRowSet format rather than manually editing XML via string replacements.

## 7. Reading XML and Restoring WebRowSet Offline

Read back a file created by `writeXml` using a new `WebRowSet`:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.SQLException;
import javax.sql.rowset.RowSetProvider;
import javax.sql.rowset.WebRowSet;

public final class InventoryXmlReader {
    public static long readAndPrint(Path xmlPath)
            throws IOException, SQLException {

        try (InputStream input = Files.newInputStream(xmlPath);
             WebRowSet web =
                     RowSetProvider.newFactory().createWebRowSet()) {

            web.readXml(input);
            web.beforeFirst();

            long rowCount = 0L;

            while (web.next()) {
                long id = web.getLong("item_id");
                if (web.wasNull()) {
                    throw new SQLException("item_id is NULL");
                }

                String name = web.getString("item_name");
                if (name == null) {
                    throw new SQLException("item_name is NULL");
                }

                int unitsValue = web.getInt("available_units");
                Integer units = web.wasNull()
                        ? null
                        : Integer.valueOf(unitsValue);

                System.out.println(
                        "item=" + id + " name=" + name
                      + " units=" + units);

                rowCount++;
            }

            return rowCount;
        }
    }
}
~~~

Invocation:

~~~java
Path snapshot = Paths.get("inventory-snapshot.xml");
long count = InventoryXmlReader.readAndPrint(snapshot);
System.out.println("Read " + count + " rows from XML");
~~~

The caller example needs imports for `java.nio.file.Path` and `Paths`. More importantly, `readAndPrint` **has no `DataSource` or `Connection`**: this demonstrates **offline** reading capability.

Still, `web.readXml(input)` must parse and rebuild the RowSet in memory before code traverses rows. Therefore:

- Do not take an arbitrarily large WebRowSet XML file from just any source and assume `readXml` holds only one row at a time.
- For datasets exceeding expected memory limits, switch strategies—such as a streaming XML parser, batching, or a format built for large datasets.
- Do not mistake XML restoration for reconnecting to the database: `readXml` executes no `SELECT` and performs no automatic sync.
- Data from a file may be stale relative to the current database; attach snapshot timestamps and versions if required by business rules.

## 8. `writeXml` and `readXml`: Byte Stream or Character Stream?

`WebRowSet` provides both `OutputStream`/`InputStream` and `Writer`/`Reader` overloads.

~~~java
// Byte streams:
web.writeXml(outputStream);
web.readXml(inputStream);

// Character streams:
web.writeXml(writer);
web.readXml(reader);
~~~

Keep these points in mind:

1. **`OutputStream`/`InputStream`** fit files or network byte streams. They avoid the application picking a character encoding that conflicts with the XML declaration.
2. **`Writer`/`Reader`** require an explicit encoding decision when wrapping an underlying byte stream. For example, `OutputStreamWriter` should specify a charset explicitly instead of relying on the machine's default charset.
3. **Do not manually stitch XML from string fragments** and treat it as WebRowSet XML. The representation includes metadata, properties, and row data, not just column values.
4. **Do not call `writeXml`, continue editing the RowSet, and expect the file to update itself.** The file is a snapshot as of when the write method finished.
5. **Do not mix different XML versions** without testing parser/provider compatibility.

For archived files, manage snapshot version and creation timestamp outside the file—for example via filename, signed manifest, or storage metadata. Do not assume arbitrary business metadata is automatically persisted by `WebRowSet`.

## 9. Row State: What Else Exists Beyond Current Data?

`CachedRowSet` lets you manipulate cached data in memory. Depending on configuration, a row can be marked inserted, updated, or deleted. `WebRowSet` is designed to represent **both content and these modification states** in RowSet XML structure.

A possible workflow:

~~~text
1. Populate rows from database into WebRowSet.
2. Disconnect.
3. Modify values in the RowSet on the Java side.
4. Export RowSet to XML.
5. Import XML into a new WebRowSet.
6. Inspect changes and decide whether to synchronize.
~~~

These states must not be mistaken for a database transaction log:

- `rowInserted()`, `rowUpdated()`, or `rowDeleted()` describe state within the RowSet context.
- They do not prove that an `INSERT`/`UPDATE`/`DELETE` was committed on the server.
- Editing the RowSet **does not immediately send SQL** at `updateRow()`, `insertRow()`, or `deleteRow()` like a direct-write repository.
- Serializing state via XML **does not obligate** another system to accept and apply those changes.

If a formal data synchronization system is needed, you must implement versioning, locking, write authorization, conflict handling, and auditing; `WebRowSet` cannot replace those requirements.

## 10. XML Round-Trip Is Different from `acceptChanges()`

One of the most common misconceptions is treating XML writing/reading as a commit step.

| Operation | What It Affects | Does It Write to DB? |
| --- | --- | --- |
| `populate(rs)` | Caches `ResultSet` data into RowSet | Writes no new data to DB |
| `web.updateXxx(...)`, `updateRow()` | Modifies RowSet cache state | **Not yet** synchronized to DB |
| `web.writeXml(output)` | Exports RowSet state to XML | No |
| `web.readXml(input)` | Reconstructs RowSet from XML | No |
| `web.acceptChanges(...)` | Asks `SyncProvider` to sync changes | Possibly, **if** configured and supported |
| `Connection.commit()` | Commits the connection's transaction | Yes, for changes in that transaction |

Because `WebRowSet` extends `CachedRowSet`, it can use `acceptChanges`. However, synchronizing back to the DB requires conditions such as:

- The RowSet has appropriate table/key metadata and data source configuration.
- A supporting `SyncProvider` is present and configured to identify rows to update.
- Data and schema remain compatible.
- Access permissions allow writes.
- No conflicts with concurrent committed transactions exist, or a conflict-resolution policy is in place.
- Transactions are explicitly coordinated.

If conflicts occur, synchronization may throw `SyncProviderException` and provide a `SyncResolver` for handling as supported by the provider. **Never automatically call `acceptChanges` on user-uploaded XML**, because the XML could declare unauthorized row-modification states.

Practical example: a product snapshot taken Monday is edited offline Tuesday, while prices and product statuses in the DB changed Monday afternoon. Syncing an old snapshot cannot rely solely on RowSet XML; it needs version/timestamp checks or optimistic locking and a conflict policy.

### Choose `CachedRowSet` or `WebRowSet`?

If offline data stays within **the same Java process**, `CachedRowSet` may suffice. Choose `WebRowSet` when you need an **exchangeable/restorable XML representation** of the RowSet. Both are cached data structures, not ORMs and not embedded databases with arbitrary durable storage.

## 11. Is WebRowSet XML a Universal Interchange Format?

Not entirely. `WebRowSet` XML is useful when **both sides understand the Java RowSet contract**, but it is not a universal business XML API.

Factors limiting portability:

1. **JDBC metadata.** A non-Java system may not need or understand SQL type codes, column metadata, or row-state markers.
2. **DBMS-specific types.** `ARRAY`, `STRUCT`, `OTHER` types, or driver-specific data may not round-trip cleanly between providers.
3. **Schema versions.** Renaming or changing a column's type can break mapping on the receiving side.
4. **Size.** XML with verbose metadata and repeated tags is usually much larger than binary formats or dedicated transfer formats.
5. **Business focus.** WebRowSet XML describes tables/cursors, whereas public APIs usually model domain concepts like orders, customers, pagination, permissions, and versions.

For XML exchange with third parties, consider an explicit business schema exporting only authorized fields. Use WebRowSet XML when you genuinely need **RowSet semantics**, not simply because "Web" in the interface name makes it suitable for every website.

### Distinguishing from `SQLXML`

`java.sql.SQLXML` represents **an XML value inside a single SQL column** or XML parameter. `WebRowSet` is **a multi-row/multi-column dataset** capable of serializing to XML. The two concepts are distinct:

~~~text
SQLXML:         XML value stored in one SQL cell
WebRowSet XML:  XML representation of an entire JDBC row set
~~~

Do not call `ResultSet.getSQLXML("payload")` to read a whole WebRowSet document unless the database actually stored that document in an XML column. Likewise, do not assume a `WebRowSet` built from an `SQLXML` column will turn the cell's XML content into separate columns.

## 12. Security: XML Can Contain More Information Than You Expect

`WebRowSet` can embed column data, metadata, and certain RowSet properties into XML. For customer, HR, or transaction data, treat the XML file as **a potentially sensitive data copy**.

### 12.1. Controlling Output Data

- **Query only required columns.** Avoid `SELECT *` if the table has emails, addresses, tokens, internal fields, or unauthorized content.
- **Apply access-control filters directly in the query.** For instance, restrict by tenant, organization, or requester data scope.
- **Do not place credentials into RowSet properties.** If using properties such as URL, username, password, command, or data source name, verify what the format/implementation serializes. Never export XML from a RowSet configured with secrets without inspecting the output.
- **Never log raw XML** or entire RowSet objects. Log only job IDs, row counts, timestamps, checksums, or trace IDs as appropriate.
- **Protect files and transport channels.** Use file permissions, TLS, encryption at rest if required, retention limits, and sharing controls.
- **Verify generated output with tests.** Inject dummy secrets in tests and assert they never appear unexpectedly in XML output.

`writeXml` is a data representation feature, **not encryption or anonymization**.

### 12.2. Do Not Trust Input XML

`readXml` parses an XML document and reconstructs a RowSet. Do not treat it as a safe-by-default API for accepting arbitrary XML files from the Internet.

Risks to evaluate:

| Risk | Control |
| --- | --- |
| Oversized XML causing heavy memory allocation | Enforce input size limits, row/column caps, and resource quotas before processing |
| XML with unexpected structure/metadata | Accept only trusted WebRowSet format; validate columns and types after reading |
| XXE, external entities, or DTDs depending on parser/provider | Evaluate secure XML parser / RowSet provider settings; reject untrusted sources without verified mitigations |
| Data tampered with in transit/storage | Use signatures, authenticated checksums, or trusted storage per threat model |
| Business-invalid values | Validate IDs, nullability, lengths, ranges, enums, and permissions upon import |
| XML carrying modified/deleted row states | Do not auto-sync changes to DB; enforce authorization and conflict checks |
| User-supplied filenames | Restrict allowed directories/paths; never concatenate arbitrary paths |

Basic size check example when reading a system-generated file:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void checkSnapshotSize(Path file) throws IOException {
    long maxBytes = 10L * 1024 * 1024; // Example: 10 MiB.
    long size = Files.size(file);

    if (size > maxBytes) {
        throw new IOException("XML snapshot exceeds allowed limit");
    }
}
~~~

Checking `Files.size` is only a **preliminary screen**: a file could change after the check or arrive from a stream without a known length. For untrusted inputs, cap **actual bytes read**, apply resource quotas, and enforce secure parsing policies rather than checking file metadata alone.

When input lies outside application control, you may choose **not to use `readXml` directly**, using a tightly configured XML parser instead to map into validated business DTOs.

## 13. Memory and Performance: WebRowSet Does Not Replace Streaming

A common mistake is using `WebRowSet` to "avoid holding a connection" and assuming the application is safe from running out of RAM.

~~~mermaid
flowchart LR
    A["ResultSet N rows"] --> B["WebRowSet caches N rows"]
    B --> C["writeXml to file"]
    C --> D["readXml"]
    D --> E["New WebRowSet caches N rows"]
~~~

Both `populate` and `readXml` may allocate data structures for **all rows**. When N is large, memory still scales with N. In addition, XML representation adds metadata and tag/value overhead.

Selection table:

| Problem | Approach |
| --- | --- |
| Tens to a few thousand rows, needing offline handling and RowSet XML exchange | `WebRowSet` is suitable once memory limits are tested |
| Need offline data caching without XML | `CachedRowSet` may be simpler |
| Export millions of rows for a partner to consume XML | `ResultSet` with proper fetch/cursor + streaming XML writer, without buffering everything |
| Complex offline sync with edits/deletes/conflicts | Dedicated sync API, versioning, and explicit transactions |
| Share data over REST with non-JDBC clients | Versioned business DTO/JSON/XML |
| Sensitive datasets | Column minimization, encryption, authorization, auditing, and retention policies |

**Measure peak heap and native memory** on your target database/driver to determine how many rows `WebRowSet` can safely handle. Never set thresholds purely by "row count": 100 rows with huge CLOBs can cost more than thousands of integer rows.

## 14. Round-Trip and Correctness Testing

A solid test suite should use **a test database and the same driver/provider as production**, not just mocked `ResultSet`s:

1. Create fixtures with numeric, text, `NULL`, and Unicode values; commit the fixtures.
2. Query via `PreparedStatement`, populate `WebRowSet`, and write XML.
3. Close all JDBC connections.
4. Create a new `WebRowSet`, read the XML with **no open connection**.
5. Verify row count, expected ordering, column values, and SQL `NULL`s.
6. Compare metadata: column count, column types, and column names/labels.
7. Assert the XML contains no disallowed columns, sensitive data, or dummy credentials.
8. Test error handling when XML is truncated, columns/types change, or size limits are exceeded.
9. Measure time/memory at higher row counts and payload sizes.
10. If offline editing is supported, test row states and **syncing back in a separate transaction**, including conflict cases.

### Example Assertions

~~~java
// After readXml(input) succeeds:
web.beforeFirst();

int rows = 0;
while (web.next()) {
    rows++;

    long id = web.getLong("item_id");
    if (web.wasNull() || id <= 0) {
        throw new AssertionError("Invalid ID");
    }
}

if (rows != 3) {
    throw new AssertionError("Incorrect row count after XML round-trip");
}
~~~

This snippet illustrates checking XML produced from three fixture rows. Replace `rows == 3` with the row count matching your actual test case. Do not treat the test row count as a general limit for every `WebRowSet`.

### Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `readXml` cannot read hand-crafted XML | XML does not conform to WebRowSet structure/schema | Generate a sample with `writeXml` and test round-trip |
| Missing column data | Source query omitted column, alias/metadata changed | Inspect `ResultSetMetaData` before `populate` |
| `getInt` returns `0` when source was `NULL` | Forgot to call `wasNull()` | Check immediately after primitive getters |
| Connection closed before population finished | `populate` did not complete yet | Close connection only after `populate` succeeds |
| Out of memory exporting XML | `WebRowSet` cached too many rows or large values | Limit rows/bytes or switch to streaming |
| Partial XML file | Write failed mid-stream | Write to temp file, verify, then publish |
| XML restored but DB unchanged | `readXml` does not sync the DB | Distinguish importing a snapshot from `acceptChanges` |
| DB sync errors | Missing key/table metadata, permissions, or record conflicts | Inspect `SyncProvider` and transactions |
| XML leaks private info | Exported too many columns or RowSet properties | Minimize data in SQL, inspect output, protect files |

## 15. Practice Exercises

### Exercise 1 — Choosing an Interface

An application needs to fetch 200 product rows, close the database connection, and let an internal screen edit them temporarily in memory without exporting XML. When is `CachedRowSet` enough? When should `WebRowSet` be used?

**Hint:** `WebRowSet` is needed when exchanging/restoring via the WebRowSet XML format is required. If caching stays within the same process, `CachedRowSet` may suffice.

### Exercise 2 — Writing a Round-Trip Program

Write two methods:

- `exportItems(DataSource ds, Path file)`: parameterized query, `populate(rs)`, and `writeXml`.
- `readItems(Path file)`: `readXml`, `beforeFirst`, and iterate rows using `next/getXxx` without a `DataSource`.

Verify `NULL` vs. `0`, row ordering, and Unicode. If no test DB is available, practice the read step from **a valid XML document generated by WebRowSet itself** inside a properly set up test.

### Exercise 3 — Is XML a DB Backup?

You wrote XML containing 100 rows, then deleted those 100 rows from the database. Calling `readXml`—does the database automatically restore them? If not, what additional conditions are needed to sync them back safely?

**Hint:** `readXml` only reconstructs the RowSet in memory. Synchronization requires a provider, metadata/keys, permissions, transactions, and conflict handling; having XML alone cannot restore a table.

### Exercise 4 — Checking Information Leaks

A developer runs `SELECT * FROM users` to produce XML for customers to download; the table contains password hashes, reset tokens, and internal emails. Where is the bug and at which layer should it be fixed?

**Hint:** Restrict columns and rows directly in an authorized query, rather than stripping sensitive strings after `writeXml`. Also inspect serialized properties and metadata.

### Exercise 5 — WebRowSet with One Million Rows

A job exports one million large records through `WebRowSet.populate(rs)` and hits `OutOfMemoryError`. Why won't adding `ps.setFetchSize(500)` necessarily solve the problem?

**Hint:** Fetch size only guides how the driver fetches rows, while `WebRowSet` still **caches all one million rows**. You need a streaming writer, batching, or a different format/processing design.

### Exercise 6 — Offline State and Conflicts

An XML snapshot was generated at 09:00. A user edited a row offline; before the file was received, someone else updated the same row in the DB at 09:30. Should you call `acceptChanges` immediately after `readXml`?

**Hint:** No. You need source verification, write authorization, versioning/optimistic locking, key metadata, and conflict handling. XML does not prove data is still fresh.

---

## 16. WebRowSet Adoption Checklist

- [ ] The actual requirement is an **XML-representable offline RowSet**, not merely business XML export.
- [ ] Instantiated via `RowSetProvider.newFactory().createWebRowSet()`.
- [ ] Uses parameterized `PreparedStatement` and selects **only necessary columns**.
- [ ] `populate(rs)` finishes **before closing** `ResultSet` and connection.
- [ ] Uses appropriate `writeXml/readXml` overloads and closes input/output streams.
- [ ] Tested that XML produced by `writeXml` restores cleanly via `readXml`.
- [ ] Distinguishes SQL `NULL` from `0`/empty string.
- [ ] Does not treat XML as a DB commit or automatic backup/restore mechanism.
- [ ] Enforces row/byte limits and measures memory before using on larger datasets.
- [ ] Controls sensitive data, RowSet properties, file permissions, and untrusted XML inputs.
- [ ] Has a dedicated workflow if offline updates need to synchronize back to the database.
- [ ] Includes tests for schema/version mismatches, parsing errors, dummy sensitive data, and resource cleanup on failure.

**Conclusion:** `WebRowSet` bridges **JDBC's tabular data model** and **a RowSet-aware XML format**, especially helpful when using data after disconnecting or exchanging snapshots between components that understand the WebRowSet standard. It does not replace SQL streaming, does not auto-sync the database, and does not automatically protect XML containing sensitive data. Choose `WebRowSet` when you genuinely need the **XML round-trip of a `CachedRowSet`**, with data scope, security, and resource lifecycles under strict control.
