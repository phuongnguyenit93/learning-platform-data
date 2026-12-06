# Reading and Writing Multi-Row CSV Record by Record

CSV is commonly used to exchange tabular data: orders, customers, product lists, accounting data, or import/export files from partner systems. When a file has only a few dozen rows, reading everything into a list and processing it can be simple. However, with large files, that approach increases memory usage, makes per-record error control difficult, and undermines stable stream processing.

Jackson CSV provides the `jackson-dataformat-csv` module to map between CSV records and Java types. Two essential APIs for streaming multi-record processing are `MappingIterator<T>` for reading and `SequenceWriter` for writing. They allow applications to process records sequentially without building a collection containing the entire file.

When working with CSV, remember that a logical record does not necessarily correspond to a physical line. A quoted field can contain commas or newline characters. Therefore, let the CSV parser determine record boundaries instead of splitting the file manually with `readLine()` or `split(",")`.

## 1. CSV consists of multiple records and fields

A basic CSV file may have a header and multiple records:

~~~csv
orderId,customer,quantity,unitPrice
ORD-1001,Lan,2,125000.50
ORD-1002,Minh,1,89000.00
ORD-1003,An,4,45000.00
~~~

Each record consists of comma-separated fields. The header describes column names, and subsequent records contain data.

CSV does not have a rich type system like JSON or XML. Essentially, fields are read from text and then converted to Java types according to the schema and target type. For example:

- `orderId` is mapped to `String`.
- `quantity` is converted to `int`.
- `unitPrice` is converted to `BigDecimal`.
- Dates may require a specific format.
- Empty fields need an explicit policy: empty string, null, default value, or validation error.

Do not assume every CSV file uses the same delimiter, encoding, quoting rules, or header. The file contract must define these rules before parsing.

## 2. Why process record by record?

Suppose a file has several million records. Reading everything into `List<OrderRow>` allocates an object for every record and holds them in the heap until processing finishes:

~~~java
List<OrderRow> rows = mapper
    .readerFor(OrderRow.class)
    .with(schema)
    .<OrderRow>readValues(input)
    .readAll();

for (OrderRow row : rows) {
    process(row);
}
~~~

This approach is easy to write, yet has several drawbacks:

- Memory grows proportionally to the number of records.
- Wait time before processing the first record can be long.
- An error in a later record can cause the entire list read operation to fail.
- Difficult to apply backpressure or batch commits.
- Unsuitable for files much larger than available heap.

Reading record by record keeps memory usage nearly independent of total row count, provided the application does not retain already processed records:

~~~text
CSV input
   |
   v
CsvMapper / parser
   |
   v
MappingIterator<OrderRow>
   |
   +--> record 1 --> validate --> process
   |
   +--> record 2 --> validate --> process
   |
   +--> record 3 --> validate --> process
   |
   +--> ...
~~~

Each call to `nextValue()` retrieves the next record. The application can validate, write to a database, emit an event, or write output, and then release references to the previous record.

## 3. Adding the Jackson CSV dependency

With Gradle, declare the CSV module on the same Jackson version line managed by the project:

~~~gradle
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-csv")
}
~~~

If the project does not use a BOM or dependency management, declare a version compatible with `jackson-core`, `jackson-annotations`, and `jackson-databind`. Do not mix different Jackson versions in the same runtime.

Main imports:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;
import com.fasterxml.jackson.databind.MappingIterator;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.SequenceWriter;
~~~

`CsvMapper` extends Databind for the CSV format. It uses `CsvSchema` to define column names, column order, headers, and CSV formatting rules.

## 4. Creating a DTO for a single record

Each CSV record is typically mapped into a Java object. For example:

~~~java
import java.math.BigDecimal;

public class OrderRow {
    private String orderId;
    private String customer;
    private int quantity;
    private BigDecimal unitPrice;

    public String getOrderId() {
        return orderId;
    }

    public void setOrderId(String orderId) {
        this.orderId = orderId;
    }

    public String getCustomer() {
        return customer;
    }

    public void setCustomer(String customer) {
        this.customer = customer;
    }

    public int getQuantity() {
        return quantity;
    }

    public void setQuantity(int quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
~~~

The DTO should reflect the CSV contract, not necessarily a JPA entity. Using an intermediate type decouples parsing and validation from the persistence model. It also prevents CSV fields from directly mutating entities or sensitive properties.

With Java records, Jackson CSV can support records depending on Databind version and creator configuration. If constructor/parameter name or version compatibility issues arise, a JavaBean DTO with getters/setters is a simple and broadly compatible choice.

## 5. Declaring a schema with a header

When a file has a header, the schema must know the header will be read from the first record. A schema can be generated from the DTO:

~~~java
CsvMapper mapper = new CsvMapper();

CsvSchema schema = mapper
    .schemaFor(OrderRow.class)
    .withHeader();
~~~

`schemaFor(OrderRow.class)` creates a schema based on properties recognized by Jackson. `withHeader()` enables using the first row as the header.

Reading the file record by record:

~~~java
try (Reader input = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8)) {

    ObjectReader reader = mapper
        .readerFor(OrderRow.class)
        .with(schema);

    try (MappingIterator<OrderRow> rows = reader.readValues(input)) {
        while (rows.hasNextValue()) {
            OrderRow row = rows.nextValue();
            process(row);
        }
    }
}
~~~

Steps:

1. Open the file with a `Reader` using an agreed encoding, such as UTF-8.
2. Create an `ObjectReader` for the record type.
3. Attach the header-enabled `CsvSchema`.
4. Call `readValues(input)` to obtain a `MappingIterator`.
5. Loop with `hasNextValue()` and `nextValue()`.
6. Finish processing each record before moving to the next.
7. Close the iterator and input when done or upon error.

`MappingIterator` is the key abstraction for reading multiple values from a single source. Do not call `readAll()` when the goal is keeping memory low, as that method materializes records into a collection.

## 6. Using an empty schema when the header dictates column names

If column names in the file are the authoritative source and column order can vary, use an empty schema with header enabled:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();

ObjectReader reader = mapper
    .readerFor(OrderRow.class)
    .with(schema);
~~~

The parser reads the header to map column names to properties. This is useful when files have the same column set yet producers may reorder columns.

Example file A:

~~~csv
orderId,customer,quantity,unitPrice
ORD-1,Lan,2,100.00
~~~

File B:

~~~csv
customer,unitPrice,orderId,quantity
Lan,100.00,ORD-1,2
~~~

With a header-based schema, the parser can map by column name instead of relying on fixed position, provided column names match properties or aliases recognized by Jackson.

If strict control over the column list is needed, declare an explicit schema and validate headers before processing data. Do not rely on a tolerant parser to automatically catch every typo in headers.

## 7. Reading CSV without a header

Some systems export files without a header:

~~~csv
ORD-1001,Lan,2,125000.50
ORD-1002,Minh,1,89000.00
~~~

In this case, column order is part of the contract. Build the schema in the exact order:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("orderId")
    .addColumn("customer")
    .addColumn("quantity")
    .addColumn("unitPrice")
    .build();
~~~

Then read:

~~~java
ObjectReader reader = mapper
    .readerFor(OrderRow.class)
    .with(schema);

try (MappingIterator<OrderRow> rows = reader.readValues(input)) {
    while (rows.hasNextValue()) {
        process(rows.nextValue());
    }
}
~~~

Do not enable `withHeader()` when the file has no header. Enabling it by mistake can cause the first data record to be interpreted as column names and lost from actual data.

Without a header, changing column order is a contract change. Store the file's schema/version in metadata, filenames, or an import manifest to select the right configuration.

## 8. Reading record by record with MappingIterator

`MappingIterator<T>` provides commonly used methods:

| Method | Meaning |
|---|---|
| `hasNextValue()` | Checks whether another readable record exists; may throw `IOException` |
| `nextValue()` | Reads and returns the next record |
| `hasNext()` | Checks whether another element exists per Iterator interface |
| `next()` | Retrieves the next element per Iterator interface |
| `readAll()` | Reads all remaining records into a collection |
| `close()` | Closes the parser/reading resources owned by the iterator |

For streams that may encounter I/O or mapping failures, `hasNextValue()` and `nextValue()` allow handling `IOException` explicitly. Example:

~~~java
try (MappingIterator<OrderRow> rows = reader.readValues(input)) {
    while (rows.hasNextValue()) {
        OrderRow row = rows.nextValue();
        process(row);
    }
}
~~~

If you need to track the processed record count, use a counter incremented after each successfully read record. Do not assume record count equals the physical line count of the file, because fields may contain newlines inside quotes.

## 9. A CSV record is not synonymous with a physical line

CSV allows fields with commas, quotes, and newlines if properly quoted. Example:

~~~csv
id,description,amount
1,"Book, Java edition",100.00
2,"Line one
Line two",200.00
3,"He said ""hello""",50.00
~~~

The second record spans two physical lines yet is a single CSV record. The third record contains quotes escaped by doubling the quote.

Therefore, never do this:

~~~java
// Wrong for general CSV.
String line;
while ((line = bufferedReader.readLine()) != null) {
    String[] columns = line.split(",");
    process(columns);
}
~~~

This code breaks when fields contain commas, quotes, or newlines. It also fails to handle full escaping and encoding rules.

Let `CsvMapper` and the CSV parser manage record boundaries. In logs, distinguish:

- Record index: logical record sequence number in the file.
- Physical line: the text line the parser is reading, if provided by the parser.

When reporting errors, the record index is usually more stable information for CSV file users.

## 10. Checking and validating each record

Successful parsing does not mean business data is valid. After Jackson constructs `OrderRow`, the application must check rules:

~~~java
private void validate(OrderRow row, long recordNumber) {
    if (row.getOrderId() == null || row.getOrderId().isBlank()) {
        throw new InvalidCsvRecordException(
            recordNumber,
            "orderId is required"
        );
    }

    if (row.getQuantity() <= 0) {
        throw new InvalidCsvRecordException(
            recordNumber,
            "quantity must be greater than zero"
        );
    }

    if (row.getUnitPrice() == null
            || row.getUnitPrice().signum() < 0) {
        throw new InvalidCsvRecordException(
            recordNumber,
            "unitPrice must be zero or positive"
        );
    }
}
~~~

Bean Validation can be used:

~~~java
public class OrderRow {
    @NotBlank
    private String orderId;

    @NotBlank
    private String customer;

    @Positive
    private int quantity;

    @NotNull
    @DecimalMin("0.00")
    private BigDecimal unitPrice;

    // Getters and setters.
}
~~~

After parsing, call `Validator.validate(row)` for each record. Jackson CSV does not automatically run Bean Validation merely because a DTO has annotations. The application must invoke the validator or perform validation in a separate step.

When using primitives such as `int`, consider that missing/empty columns may result in default values or coercion errors depending on configuration. For import data that needs to distinguish missing from zero, wrapper `Integer` or `String` DTO fields in a raw parsing step can express intent more clearly.

## 11. Distinguishing empty fields, null, and missing columns

CSV has no uniform null syntax. The following cases may have different meanings:

~~~csv
id,name,comment
1,Lan,
2,Minh,""
3,An,NULL
4,Binh,hello
~~~

Depending on the schema and parser features, a blank field or `""` may map to an empty string, null, or another value. The string `NULL` is usually just literal text unless specified otherwise by the application.

The contract must determine:

- Does an empty field mean an empty string or null?
- Are columns not in the header allowed?
- Are records missing trailing columns accepted?
- Are extra columns rejected or ignored?
- Do values like `NULL`, `N/A`, or `-` carry special conventions?

Jackson CSV has features for handling missing columns, extra columns, blank lines, and empty values. Exact names and behaviors must be checked for the module version in use. Do not enable tolerant features without testing edge cases.

If files come from partners and null semantics matter, normalize via an explicit import layer or keep raw fields as strings and convert according to business rules.

## 12. Streaming writes of multiple records with SequenceWriter

When exporting CSV, there is no need to construct a huge string in memory. `SequenceWriter` writes each object sequentially to a generator.

Create a header-enabled schema:

~~~java
CsvSchema schema = mapper
    .schemaFor(OrderRow.class)
    .withHeader();
~~~

Write each record:

~~~java
try (Writer output = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8);
     SequenceWriter rows = mapper.writer(schema).writeValues(output)) {

    for (OrderRow row : orderRows) {
        rows.write(row);
    }
}
~~~

`writeValues(output)` creates a writer for multiple consecutive root values. Each `write(row)` call lets Jackson write one CSV record per the schema. If the schema has a header, the header is written per schema configuration when the sequence starts.

With a large data source, fetch records by page or batch and write sequentially:

~~~java
try (Writer output = Files.newBufferedWriter(path, StandardCharsets.UTF_8);
     SequenceWriter rows = mapper.writer(schema).writeValues(output)) {

    int page = 0;
    while (true) {
        List<OrderRow> batch = repository.fetchPage(page++, 500);
        if (batch.isEmpty()) {
            break;
        }

        for (OrderRow row : batch) {
            rows.write(row);
        }
    }
}
~~~

The example holds roughly 500 records in memory per batch. Repository paging can be replaced with a cursor/stream if supported by the data layer. Manage database transactions and resources appropriately for the export duration.

### 12.1. Writing all in one call

For small datasets already in a collection, `ObjectWriter` can also write multiple values:

~~~java
mapper.writer(schema).writeValue(output, orderRows);
~~~

This is concise when data is already in memory. When explicit control over fetching and writing each record is needed, `SequenceWriter` expresses the streaming flow more directly.

Do not call `writeValueAsString()` for individual records and join the strings with commas. CSV must manage quotes, escaping, line separators, and headers; let Jackson write all records through the schema.

## 13. Schemas when writing with and without a header

With header:

~~~java
CsvSchema schema = mapper
    .schemaFor(OrderRow.class)
    .withHeader();
~~~

Without header:

~~~java
CsvSchema schema = mapper.schemaFor(OrderRow.class);
~~~

Or declare column order explicitly:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("orderId")
    .addColumn("customer")
    .addColumn("quantity")
    .addColumn("unitPrice")
    .build();
~~~

The schema dictates column order and names. For integration contracts, use an explicit schema so adding a property to a DTO does not accidentally alter CSV output.

If the schema is generated from a class, property order depends on introspection and Jackson configuration. Verify headers and column order via contract tests, especially when files are consumed by other systems.

## 14. Configuring delimiters, quotes, and line separators

CSV commonly uses commas, yet some files use semicolons or tabs. `CsvSchema` can be configured with the appropriate separator:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("orderId")
    .addColumn("customer")
    .addColumn("quantity")
    .setColumnSeparator(';')
    .build()
    .withHeader();
~~~

Quoting/escaping rules and line separators also belong to schema/parser configuration. Jackson CSV provides corresponding schema configuration methods, though exact APIs can vary by version. Check the Javadoc of `CsvSchema` in your dependency and test with actual sample files.

Example CSV using semicolons:

~~~csv
orderId;customer;quantity
ORD-1;Lan;2
ORD-2;Minh;1
~~~

Do not replace commas with semicolons on the CSV string after writing. Field data may contain both characters; the separator must be configured on the parser/writer.

If consumers require CRLF (`\r\n`) or a specific quote style, configure the line separator/quote char on the schema or writer accordingly. Verify both byte output and readability by the consumer's parser.

## 15. Handling errors while reading record by record

Errors can happen at multiple levels:

- CSV syntax errors: unclosed quotes, wrong delimiter, or truncated data.
- Mapping errors: value cannot convert to Java type.
- Validation errors: record parses yet violates business rules.
- Infrastructure errors: stream interrupted or file inaccessible.

When using `MappingIterator`, errors can occur when calling `hasNextValue()` or `nextValue()`. Wrap the loop in appropriate error handling:

~~~java
long recordNumber = 0;

try (MappingIterator<OrderRow> rows = reader.readValues(input)) {
    while (rows.hasNextValue()) {
        OrderRow row = rows.nextValue();
        recordNumber++;

        validate(row, recordNumber);
        process(row);
    }
} catch (IOException exception) {
    throw new CsvImportException(
        "Could not read CSV near record " + (recordNumber + 1),
        exception
    );
}
~~~

`recordNumber + 1` is only an estimate of the record being read if the failure occurs in the parser before `nextValue()` returns. For more accurate reporting, inspect location/line metadata from the exception or parser if provided by your version. Remember that physical line numbers can differ from logical record numbers.

Do not catch an overly broad `Exception` around the whole import and turn everything into "Invalid CSV". An error from `process(row)` could be a database or business error; categorize separately so causes are not misreported.

## 16. Continue or stop when one record fails?

There are two common import policies.

### 16.1. Fail fast

Stop the entire import at the first invalid record:

~~~java
while (rows.hasNextValue()) {
    OrderRow row = rows.nextValue();
    validate(row, recordNumber);
    process(row);
}
~~~

Appropriate when:

- The file is a single logical all-or-nothing transaction.
- Records depend on each other.
- One bad record makes processing remaining records unsafe.
- The import contract requires the entire file to be valid.

If some records were already written to the database before the failure occurred, determine whether the transaction rolls back completely or leaves a partial import state. Streaming reads do not automatically guarantee atomicity.

### 16.2. Continue and collect per-record errors

If business rules allow importing valid records and reporting invalid ones, handle each record individually:

~~~java
List<CsvRowError> errors = new ArrayList<>();
long recordNumber = 0;

try (MappingIterator<OrderRow> rows = reader.readValues(input)) {
    while (rows.hasNextValue()) {
        recordNumber++;

        try {
            OrderRow row = rows.nextValue();
            validate(row, recordNumber);
            process(row);
        } catch (InvalidCsvRecordException exception) {
            errors.add(new CsvRowError(
                recordNumber,
                exception.getMessage()
            ));
        }
    }
}
~~~

This snippet can only continue when the parser remains in a readable state and the error is detected after a record was completely parsed. If CSV syntax is corrupted to the point where the parser cannot determine the next record boundary, do not try to skip arbitrarily.

Do not catch every `IOException` inside the loop body to keep going. Stream read errors or structural parser errors generally require halting the stream. Distinguish validation errors on a parsed object from parser errors that break record boundary synchronization.

For large files, do not store all errors in an unbounded `List`. Write errors to a separate file, a staging database, or cap the number of stored/displayed errors.

## 17. Batch processing and transactions

Processing record by record optimizes memory, yet committing to a database one record per transaction can be costly. Group into small batches:

~~~java
List<OrderRow> batch = new ArrayList<>(500);

while (rows.hasNextValue()) {
    OrderRow row = rows.nextValue();
    validate(row, recordNumber);
    batch.add(row);

    if (batch.size() == 500) {
        importService.saveBatch(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    importService.saveBatch(batch);
}
~~~

Batching balances:

- Memory bounded by batch size.
- Fewer database round-trips.
- Ability to commit per batch.
- Ability to write checkpoints for resuming.

However, committing per batch means an import can finish partially. If whole-file atomicity is required, long-running transactions can hold locks and resources too long; a staging table or stateful import job model is usually better.

A pipeline can have these states:

~~~text
RECEIVED
   |
   v
PARSING
   |
   +--> record valid --> STAGING
   |
   +--> record invalid --> ERROR_REPORT
   |
   v
VALIDATED
   |
   v
COMMIT / PUBLISH
   |
   v
COMPLETED
~~~

Parsing, validation, staging, and committing should have clear boundaries. Do not let reading CSV directly trigger irreversible side effects before knowing whether the file satisfies requirements.

## 18. Writing CSV from streaming data sources

If exported data comes from a database, avoid loading the entire table into a `List`. Use cursors, iterators, or paging:

~~~java
try (Writer output = Files.newBufferedWriter(
        exportPath,
        StandardCharsets.UTF_8);
     SequenceWriter csv = mapper.writer(schema).writeValues(output);
     Stream<OrderRow> source = repository.streamExportRows()) {

    source.forEach(row -> {
        try {
            csv.write(row);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }
    });
}
~~~

This illustrates the data flow, though throwing checked exceptions from lambdas must be translated carefully and handled at the boundary. You can use an iterator loop if you prefer keeping `IOException` in the method signature without wrapping in an unchecked exception.

Also pay attention to repository transactions and cursors. A database stream usually must be consumed while its transaction/session remains open. Never return a stream out and close the transaction before writing CSV.

## 19. Safe file writing and handling mid-way errors

When exporting large files, an error can occur after writing partial output. If writing directly to the destination file, consumers might see an incomplete file.

A safer workflow:

1. Write to a temporary file on the same filesystem.
2. Close `SequenceWriter` and the output stream to flush data.
3. Verify record counts and export status.
4. If successful, rename/move the temporary file to the target name atomically if the filesystem supports it.
5. On failure, delete the temporary file per cleanup policy.

Skeleton example:

~~~java
Path temporary = exportPath.resolveSibling(
    exportPath.getFileName() + ".part"
);

try {
    try (Writer output = Files.newBufferedWriter(
            temporary,
            StandardCharsets.UTF_8);
         SequenceWriter csv = mapper.writer(schema).writeValues(output)) {

        for (OrderRow row : source) {
            csv.write(row);
        }
    }

    Files.move(
        temporary,
        exportPath,
        StandardCopyOption.REPLACE_EXISTING,
        StandardCopyOption.ATOMIC_MOVE
    );
} catch (IOException exception) {
    Files.deleteIfExists(temporary);
    throw new CsvExportException("CSV export failed", exception);
}
~~~

`ATOMIC_MOVE` depends on the filesystem and may not be supported. If unsupported, define an appropriate fallback. Do not delete the old destination file before the new file is complete if you want to keep the active export available to consumers.

For import files, processing results and error reports can be written to temporary files and published alongside a job manifest once complete.

## 20. Streaming does not automatically solve every resource limit

`MappingIterator` and `SequenceWriter` reduce the need to hold all records in the heap, yet the application still needs limits on:

- Maximum file/request size.
- Field length and column count.
- Maximum record count or job duration.
- Batch size.
- Number of stored errors.
- Number of concurrent import/export jobs.
- Read/write throughput and pressure on databases or downstream services.

A single field can contain a massive string; a single record can have very many columns. Record-by-record streaming does not stop a single record from consuming excessive memory.

Control the upload/HTTP layer, parser configuration, and application processing. For untrusted files, enforce time limits, size limits, and appropriate filesystem permissions.

## 21. CSV injection when exporting data for spreadsheets

If a CSV is opened in Excel or a spreadsheet application, fields starting with characters such as `=`, `+`, `-`, or `@` may be interpreted as formulas. This is the CSV/formula injection risk when data contains user-controlled content.

Example field:

~~~csv
customer,comment
Lan,"=HYPERLINK(""https://example.invalid"",""open"")"
~~~

Jackson CSV quotes/escapes per CSV rules; doing so does not necessarily stop spreadsheets from executing formulas. If the file is meant for users to open in spreadsheets, establish a safe export policy per consumer, such as prefixing dangerous values according to a tested convention or exporting in a format that does not execute formulas. Simply adding CSV quotes is not sufficient in every spreadsheet application.

Do not apply this transformation arbitrarily to machine-to-machine integrations, because it alters the data. Clearly determine the file's purpose and separate spreadsheet export profiles/serializers if needed.

## 22. Testing multi-record reading and writing

Test reading multiple records:

~~~java
@Test
void readsCsvRecordsOneByOne() throws Exception {
    CsvMapper mapper = new CsvMapper();
    CsvSchema schema = CsvSchema.emptySchema().withHeader();

    String csv = """
        orderId,customer,quantity,unitPrice
        ORD-1,Lan,2,100.00
        ORD-2,Minh,1,50.00
        """;

    ObjectReader reader = mapper
        .readerFor(OrderRow.class)
        .with(schema);

    List<String> ids = new ArrayList<>();

    try (MappingIterator<OrderRow> rows =
            reader.readValues(new StringReader(csv))) {
        while (rows.hasNextValue()) {
            ids.add(rows.nextValue().getOrderId());
        }
    }

    assertEquals(List.of("ORD-1", "ORD-2"), ids);
}
~~~

Test writing multiple records:

~~~java
@Test
void writesHeaderAndMultipleRecords() throws Exception {
    CsvMapper mapper = new CsvMapper();
    CsvSchema schema = mapper
        .schemaFor(OrderRow.class)
        .withHeader();

    OrderRow first = new OrderRow();
    first.setOrderId("ORD-1");
    first.setCustomer("Lan");
    first.setQuantity(2);
    first.setUnitPrice(new BigDecimal("100.00"));

    OrderRow second = new OrderRow();
    second.setOrderId("ORD-2");
    second.setCustomer("Minh");
    second.setQuantity(1);
    second.setUnitPrice(new BigDecimal("50.00"));

    StringWriter output = new StringWriter();

    try (SequenceWriter rows = mapper.writer(schema).writeValues(output)) {
        rows.write(first);
        rows.write(second);
    }

    String csv = output.toString();
    assertTrue(csv.startsWith("orderId,customer,quantity,unitPrice"));
    assertTrue(csv.contains("ORD-1"));
    assertTrue(csv.contains("ORD-2"));
}
~~~

For contract tests, compare exact CSV content when column order, separator, and line separator are strict requirements. If only substrings are checked, tests may miss swapped columns or malformed records.

Add tests for:

- Missing or misspelled headers.
- Reordered headers.
- Headerless files.
- Fields containing commas, quotes, and newlines.
- Records missing/having extra columns.
- Empty fields, quoted empty strings, and null markers.
- Malformed numeric values.
- Blank lines.
- Incorrect encoding.
- Parser errors mid-file.
- Business processing errors on a record.
- Temporary output files not being published if writing fails.

## 23. Example of a complete record-by-record import service

An import service can combine the reader, validation, batching, and error context:

~~~java
public ImportSummary importFile(Path path) {
    CsvSchema schema = CsvSchema.emptySchema().withHeader();
    ObjectReader reader = csvMapper
        .readerFor(OrderRow.class)
        .with(schema);

    long recordNumber = 0;
    long imported = 0;
    List<CsvRowError> errors = new ArrayList<>();

    try (Reader input = Files.newBufferedReader(
            path,
            StandardCharsets.UTF_8);
         MappingIterator<OrderRow> rows = reader.readValues(input)) {

        while (rows.hasNextValue()) {
            recordNumber++;

            try {
                OrderRow row = rows.nextValue();
                validator.validate(row);
                orderImportService.importOne(row);
                imported++;
            } catch (ConstraintViolationException
                    | InvalidCsvRecordException exception) {
                errors.add(new CsvRowError(
                    recordNumber,
                    exception.getMessage()
                ));
            }
        }

        return new ImportSummary(recordNumber, imported, errors);

    } catch (IOException exception) {
        throw new CsvImportException(
            "Could not read CSV file " + path.getFileName(),
            exception
        );
    }
}
~~~

This is an illustrative skeleton. If `rows.nextValue()` throws a parse/mapping error, the outer `IOException` stops the import; only validation errors caught inside allow continuing. If continuing after mapping errors is desired, verify whether the parser can recover safely at record boundaries. Do not assume every CSV error can skip a single record.

For very large files, replace `List<CsvRowError>` with an error sink or streaming report file. If batch transactions are needed, replace `importOne()` with a staging/batch service and clearly define partial commit handling.

## 24. Common mistakes

### Using readAll() for large files

`readAll()` builds a collection holding every record. Use a `MappingIterator` loop to process record by record.

### Using readLine() and split(",")

This breaks on commas, quotes, and newlines inside fields. Use a CSV parser.

### Confusing records with physical lines

A quoted field can contain newlines. Count logical records via the iterator loop, not by counting `readLine()` calls.

### Enabling header for a headerless file

The first record may be interpreted as column names. Use a headerless schema and declare the exact order.

### Relying on DTO field order without verifying the schema

Adding properties can change CSV output. Use an explicit schema and contract tests.

### Thinking Jackson performs business validation automatically

Jackson only maps data. Invoke Bean Validation or domain logic for each record.

### Swallowing all errors to continue

The parser may lose track of record boundaries. Only continue on errors for records that parsed completely and can be handled safely.

### Holding all errors in memory

Error lists can also grow unbounded. Write errors to a sink or cap their count.

### Failing to close iterators/writers

Parser/generator resources and files can remain open. Use try-with-resources.

### Writing directly to the destination file

Mid-way failures can leave a half-written file. Write to a temporary file and publish once complete.

### Assuming streaming removes all memory limits

A single oversized field or batch can still be too large. Limit files, fields, records, and concurrency.

### Ignoring CSV injection

CSV quoting does not prevent spreadsheets from evaluating formulas. Define safe export profiles per consumer.

## 25. Workflow for reading/writing multi-record CSV

1. Define delimiter, quotes/escaping, encoding, line separator, and null/empty conventions.
2. Determine whether the file has a header and whether headers can be reordered.
3. Create a dedicated DTO for a single CSV record.
4. Declare an explicit `CsvSchema` or generate one from the DTO per contract.
5. Use `CsvMapper` and `ObjectReader` to create a `MappingIterator`.
6. Iterate with `hasNextValue()`/`nextValue()` and process each record.
7. Validate fields and business rules right after parsing.
8. Choose fail-fast or continue-per-record based on parser recovery capability and import policy.
9. Use batching/staging when balancing memory, transactions, and performance.
10. When exporting, use `SequenceWriter` to write each object to a stream.
11. For large files, fetch data by cursor/page instead of materializing the whole collection.
12. Close iterators, writers, and streams using try-with-resources.
13. Write to a temporary file and rename once export finishes.
14. Limit file size, field size, record count, batch size, error count, and concurrency.
15. Test headers, column order, quotes, newlines, nulls, encoding, and mid-file errors.

## 26. Quick reference table

| Need | Approach |
|---|---|
| Read multi-record CSV | `ObjectReader.readValues(...)` |
| Process records sequentially | `MappingIterator<T>` |
| Avoid loading whole file into heap | Do not call `readAll()` |
| Read file with header | `CsvSchema.withHeader()` |
| Read headerless file | Schema declaring column order, without header enabled |
| Header dictates column names | `CsvSchema.emptySchema().withHeader()` |
| Write multiple records | `ObjectWriter.writeValues(...)` and `SequenceWriter` |
| Write header | Schema with `withHeader()` |
| Write in batches | Iterate batches and call `SequenceWriter.write(...)` |
| Handle delimiters | Configure `CsvSchema` |
| Fields with commas/quotes/newlines | Let CSV parser/writer handle quoting |
| Validate each record | Bean Validation or domain validation |
| Report errors by position | Record index and parser location if available |
| Safe file export | Write `.part`, close writer, then move |
| Protect file imports | Limit size, fields, records, and concurrency |

## 27. Conclusion

Reading and writing multi-row CSV record by record enables processing large files with bounded memory and allows controlling validation, errors, and transactions per record or per batch. With Jackson CSV, `CsvMapper` and `CsvSchema` define column mapping; `MappingIterator<T>` reads records sequentially; `SequenceWriter` writes multiple objects sequentially to a stream.

Let the parser manage record boundaries because a single CSV record can span multiple physical lines. Explicitly specify headers, column order, delimiters, quotes, encoding, and null semantics; validate each object after parsing; choose fail-fast or continue policies deliberately; and use batching/staging when managing transactions. On export, write records via `SequenceWriter`, close resources properly, and publish files only after completion. Streaming lowers total memory footprint, yet limits on field sizes, file sizes, batches, and concurrent jobs remain necessary.
