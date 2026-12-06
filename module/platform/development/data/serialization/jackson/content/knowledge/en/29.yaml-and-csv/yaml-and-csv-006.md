# Declaring Columns, Order, and Header Rows for CSV

CSV is a tabular text format. Each line represents a record, and fields are separated by a delimiter such as a comma or semicolon. CSV does not natively carry metadata about Java property names, data types, or the meaning of each column. Therefore, when using Jackson to read and write CSV, the application needs a schema specifying **which columns exist, what their names are, what order they appear in, and whether the first line is a header**.

In Jackson CSV, the central class is **CsvSchema**. The schema is the contract between Java data and CSV columns. **CsvMapper** uses the schema to serialize objects into CSV rows or deserialize CSV rows into objects. If the schema is unclear, columns can become misaligned, headers can be read as data, values can land in the wrong properties, or consumers may read the file in a different order than the writer.

## 1. CSV is not self-describing like JSON

A JSON object carries property names alongside values:

~~~json
{
  "employeeId": 101,
  "fullName": "Nguyen An",
  "department": "Engineering"
}
~~~

CSV contains only lines and fields:

~~~csv
employeeId,fullName,department
101,Nguyen An,Engineering
~~~

CSV has no standard syntax to state that the first column is employeeId or has Java type long. That information comes from the header row or from a schema supplied by the application.

A CSV file typically has two parts:

1. Header (if present): column names, usually the first line.
2. Data rows: lines of data, each containing fields in column order.

A header is a convention of CSV files, not a mandatory component of every CSV. Some files have no header; consumers must know the schema from documentation, configuration, or column positions.

## 2. Jackson CSV and CsvMapper

Jackson provides the jackson-dataformat-csv module. This module includes CsvMapper, a mapper specialized for the CSV format, along with CsvSchema to describe table structure.

In Maven, add the dependency on the same version line as other Jackson artifacts:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-csv</artifactId>
</dependency>
~~~

If the project manages Jackson via a BOM, let the BOM select the version rather than pinning an individual version on the CSV module. Mixing jackson-dataformat-csv with incompatible Databind/Core versions can cause compile or runtime errors.

Creating a mapper:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;

CsvMapper csvMapper = new CsvMapper();
~~~

Additional Jackson modules can be registered as needed, such as the Java Time module if DTOs contain java.time types:

~~~java
CsvMapper csvMapper = new CsvMapper();
csvMapper.registerModule(new JavaTimeModule());
~~~

CsvMapper still uses Jackson Databind's serializer/deserializer mechanisms and annotations. However, the CSV schema also dictates how properties map to columns.

## 3. CsvSchema is the column contract

A schema describes:

- Each column's name.
- Column order.
- Column types if declared.
- Whether a header is emitted or read.
- Formatting rules such as delimiter, quote, escape, and null marker.

Example of a three-column schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName")
        .addColumn("department")
        .build();
~~~

Columns are added in the order addColumn is called. In the example, the order is employeeId, fullName, department.

When using this schema to write CSV, values are emitted in that order. Thus, column order should be treated as part of the contract, especially for files imported by other systems.

ColumnType.NUMBER tells Jackson the column is treated as numeric data. If no type is specified, the column is typically handled as a string. Type metadata does not replace business validation and does not make CSV a strongly typed format like JSON Schema.

## 4. Declaring headers with withHeader()

If the file needs a header row, enable the header on the schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName")
        .addColumn("department")
        .build()
        .withHeader();
~~~

When serializing an object:

~~~java
public record Employee(
        long employeeId,
        String fullName,
        String department
) {}

Employee employee = new Employee(
        101,
        "Nguyen An",
        "Engineering"
);

String csv = csvMapper.writer(schema)
        .writeValueAsString(employee);
~~~

The CSV looks like:

~~~csv
employeeId,fullName,department
101,Nguyen An,Engineering
~~~

The header takes its names from the columns in the schema. The object's data is written to columns according to that schema.

If withHeader() is not called, the schema does not instruct the writer to emit a header row. The output then contains only the data row:

~~~csv
101,Nguyen An,Engineering
~~~

Choose a header policy for each file type and keep it consistent between producer and consumer.

## 5. Reading CSV with a header

If a CSV file has a header and column names can be discovered from the first line, use an empty schema with header enabled:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();

MappingIterator<Employee> rows = csvMapper
        .readerFor(Employee.class)
        .with(schema)
        .readValues(csv);
~~~

The header row supplies column names to the parser. Jackson can map those names to properties of the target type using Jackson metadata, such as property names or JsonProperty.

Reading rows:

~~~java
List<Employee> employees = new ArrayList<>();

try (MappingIterator<Employee> rows = csvMapper
        .readerFor(Employee.class)
        .with(CsvSchema.emptySchema().withHeader())
        .readValues(csv)) {

    while (rows.hasNextValue()) {
        employees.add(rows.nextValue());
    }
}
~~~

Using MappingIterator is appropriate when a file has many records. It allows reading row by row instead of treating the entire CSV as a single object.

The header must match the DTO contract. If the header uses employee_id while the Java property is employeeId, declare an explicit name mapping, such as JsonProperty("employee_id").

## 6. Reading headerless CSV

If the file has no header, the consumer must know the column order in advance. Use a schema with an explicit column list and without enabling headers:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName")
        .addColumn("department")
        .build();

String csv = """
        101,Nguyen An,Engineering
        102,Tran Binh,Finance
        """;

List<Employee> employees = new ArrayList<>();

try (MappingIterator<Employee> rows = csvMapper
        .readerFor(Employee.class)
        .with(schema)
        .readValues(csv)) {

    while (rows.hasNextValue()) {
        employees.add(rows.nextValue());
    }
}
~~~

Because there are no column names in the file, Jackson relies on the schema to know that the first field is employeeId, the second field is fullName, and the third field is department.

If the writer emits a header while the reader uses a headerless schema, the header row may be read as a data row and cause type-conversion errors. Conversely, if the reader expects a header when the file has none, the first data row may be consumed as column names. Header mode must match on both sides.

## 7. Controlling column order with an explicit schema

The surest way to preserve export order is to build the schema using CsvSchema.builder():

~~~java
CsvSchema exportSchema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("department")
        .addColumn("fullName")
        .build()
        .withHeader();
~~~

Output under this schema will have the order employeeId, department, fullName, even if the field order in the Java class differs:

~~~csv
employeeId,department,fullName
101,Engineering,Nguyen An
~~~

Do not assume Java field declaration order is always the desired CSV order. Refactoring classes, adding properties, or changing introspection can make an auto-generated schema differ from the contract downstream systems expect.

For stable exchange files, declare dedicated export schemas per version or per use case.

## 8. Generating a schema from a POJO with schemaFor()

When you want to use the properties Jackson recognizes on a class, you can generate a schema from the POJO:

~~~java
CsvSchema schema = csvMapper.schemaFor(Employee.class)
        .withHeader();
~~~

This is concise when the CSV schema can follow the class's metadata. It avoids re-declaring each column.

However, if column order and column list are an important contract, explicitly define property order with JsonPropertyOrder or use an explicit schema builder.

Example:

~~~java
@JsonPropertyOrder({
        "employeeId",
        "fullName",
        "department"
})
public record Employee(
        long employeeId,
        String fullName,
        String department
) {}
~~~

Then:

~~~java
CsvSchema schema = csvMapper.schemaFor(Employee.class)
        .withHeader();
~~~

JsonPropertyOrder controls the property order introspected by Jackson. Explicit schemas remain more useful when endpoints need different column subsets or orders for the same class.

## 9. Renaming headers with JsonProperty

Column names in the file do not have to match Java field names. Use JsonProperty to declare the CSV column name:

~~~java
public record Employee(
        @JsonProperty("employee_id")
        long employeeId,

        @JsonProperty("full_name")
        String fullName,

        @JsonProperty("department_name")
        String department
) {}
~~~

A schema generated from the class will use the property names recognized by Jackson. With a hand-written schema, use the exact column names specified by the contract:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employee_id", CsvSchema.ColumnType.NUMBER)
        .addColumn("full_name")
        .addColumn("department_name")
        .build()
        .withHeader();
~~~

Header:

~~~csv
employee_id,full_name,department_name
101,Nguyen An,Engineering
~~~

Renaming a Java property does not necessarily change the CSV name if JsonProperty preserves the contract. Conversely, renaming a header is a contract change requiring compatibility review with consumers.

## 10. Reading flexible headers when input column order varies

Some files created by users or partner systems have the same column names in different orders:

~~~csv
department,employee_id,full_name
Engineering,101,Nguyen An
~~~

If the reader is configured by fixed position, changing the order can put data into the wrong properties. For files with headers, a header-driven schema allows Jackson to use column names rather than relying solely on position:

~~~java
CsvSchema inputSchema = CsvSchema.emptySchema().withHeader();

try (MappingIterator<Employee> rows = csvMapper
        .readerFor(Employee.class)
        .with(inputSchema)
        .readValues(csv)) {

    while (rows.hasNextValue()) {
        Employee employee = rows.nextValue();
        // Process employee.
    }
}
~~~

This is useful when column order is not guaranteed but header names are stable.

If strict control is needed, the application should still validate headers before reading data: whether all required columns are present, whether there are duplicate columns, whether there are unknown columns, and whether names match contract spelling/case. Do not silently accept a file with missing or renamed headers when those fields matter.

## 11. Mapping column names and DTOs

For flexible CSV data, each row can be read into a map:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();

MappingIterator<Map<String, String>> rows = csvMapper
        .readerFor(Map.class)
        .with(schema)
        .readValues(csv);
~~~

Example file:

~~~csv
employee_id,full_name,department
101,Nguyen An,Engineering
102,Tran Binh,Finance
~~~

Each row maps header names to the corresponding column values. This is useful when a file has a varying column set, the target DTO is unknown at compile time, headers must be inspected before mapping to a domain model, or extension columns must be retained.

A Map does not automatically provide business types. CSV values are typically read as text when using a generic map; the application must parse and validate numbers, dates/times, booleans, or enums according to its own schema.

## 12. Declaring column types

CSV is text, yet the schema can give type hints to Jackson. Example:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName", CsvSchema.ColumnType.STRING)
        .addColumn("salary", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();
~~~

Column types help Jackson choose how to handle tokens and represent data. Even so, CSV does not carry self-describing types when handed to other consumers. Another CSV reader might treat all fields as strings.

Therefore, schema types in Jackson must accompany contract documentation. For instance, employeeId must be a positive integer, salary is a decimal with specific precision rules, and startDate follows ISO date format. Successfully parsing a number does not mean that number is valid in the business domain.

## 13. CSV has only one header row

With withHeader(), the header is the first row of the table. Do not repeat the header in the middle of the file unless a legacy format explicitly specifies it.

Example to avoid:

~~~csv
employee_id,full_name
101,Nguyen An
employee_id,full_name
102,Tran Binh
~~~

A repeated header line may be read as an ordinary record and cause an error converting employee_id to a number.

If a file is concatenated from multiple parts, strip duplicate headers during file generation or handle them explicitly before passing the stream to CsvMapper. Do not assume the parser automatically detects repeated header lines.

## 14. Selecting exported columns via schema

A Java class may have more properties than columns in an export file. An explicit schema selects the exact columns belonging to the contract:

~~~java
public class Employee {
    private long id;
    private String name;
    private String department;
    private String internalNote;
    private String accessToken;

    // getters/setters
}
~~~

Export schema:

~~~java
CsvSchema exportSchema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("department")
        .build()
        .withHeader();
~~~

The schema defines the columns the writer will produce. Internal properties such as internalNote or accessToken should not be included in the file merely because they exist on the object. For sensitive data, design an export DTO containing only permitted fields; the schema is a format control layer, not a substitute for data authorization.

## 15. Column names, spaces, and non-standard property names

CSV headers can contain names such as:

~~~csv
Employee ID,Full Name,Department Name
101,Nguyen An,Engineering
~~~

Names with spaces are not valid Java identifiers. They can be mapped using JsonProperty:

~~~java
public record Employee(
        @JsonProperty("Employee ID") long employeeId,
        @JsonProperty("Full Name") String fullName,
        @JsonProperty("Department Name") String department
) {}
~~~

Or declare these names in CsvSchema.builder(). Headers must match the names expected by the schema/metadata exactly; define clear policies for case sensitivity, leading/trailing whitespace, and Unicode characters.

Do not automatically trim or change header casing without explicit rules. Two distinct column names can become ambiguous if normalization is overly broad.

## 16. Delimiters: comma or semicolon

CSV commonly uses commas, yet some environments export using semicolons or tabs. The schema can change the column separator:

~~~java
CsvSchema semicolonSchema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName")
        .addColumn("department")
        .setColumnSeparator(';')
        .build()
        .withHeader();
~~~

Output:

~~~csv
employeeId;fullName;department
101;Nguyen An;Engineering
~~~

Reader and writer must agree on the delimiter. If the writer uses semicolons while the reader uses commas, the parser may treat the entire line as a single column.

Do not choose a delimiter just because current data happens not to contain that character. Text fields can contain commas, semicolons, or tabs; quoting rules still must apply.

## 17. Quoting, escaping, and fields with commas or newlines

CSV needs quoting rules to represent fields containing delimiters, quotes, or newlines. Jackson CSV handles quoting/escaping through its generator based on schema and configuration.

Example data:

~~~java
Employee employee = new Employee(
        101,
        "An, Nguyen",
        "Engineering"
);
~~~

Valid CSV may look like:

~~~csv
employeeId,fullName,department
101,"An, Nguyen",Engineering
~~~

If a field contains quotes, CSV typically doubles quotes inside the field:

~~~csv
101,"An ""AJ"" Nguyen",Engineering
~~~

If a field contains a newline, the entire field must be quoted so the newline is not treated as the end of the record. Do not build CSV using String.join(",") or manual string concatenation; that easily breaks when data has delimiters, quotes, newlines, or escape characters.

Use CsvMapper and a schema so Jackson writes the fields. When reading files from external systems, check the quote/escape convention used by the producer.

## 18. Line endings and encoding

CSV is typically exchanged as UTF-8 text. For data with accented characters (such as Vietnamese), use explicit encoding when writing bytes or reading files. Do not rely on the operating system's default charset.

Example writing UTF-8:

~~~java
byte[] csvBytes = csvMapper.writer(schema)
        .writeValueAsBytes(employees);
~~~

When writing to a file:

~~~java
try (OutputStream output = Files.newOutputStream(path)) {
    csvMapper.writer(schema).writeValue(output, employees);
}
~~~

Jackson handles serialization; the stream/file still must be closed properly using try-with-resources.

Line endings may be LF or CRLF depending on the contract and consumer environment. If a file will be opened by legacy tools, check line-ending requirements and configure the schema/target output accordingly. Do not arbitrarily alter line endings after serialization if doing so could corrupt multiline fields or byte-level signatures.

## 19. Null, empty string, and null markers in CSV

CSV has no universal standard null literal. A blank cell can be interpreted as an empty string, a null value, or missing data depending on the consumer's convention.

Therefore, if null must be distinguished from empty string, both sides must agree on a marker. CsvSchema allows configuring a null value marker, for example:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("nickname")
        .build()
        .withHeader()
        .withNullValue("\\N");
~~~

When using a marker like \N, define how to handle cases where real data literally contains the string \N, and test both directions. Markers are not a universal convention across all CSV consumers; import/export documentation must publish them.

If no null marker is used, document whether a blank cell means null or empty string. Semantics cannot be reliably inferred from plain CSV alone.

## 20. Date/time columns and domain types

Dates and times in CSV are also just text following an agreed format. If a DTO contains LocalDate, Instant, or OffsetDateTime, register the Java Time module and define format/zone explicitly.

Example DTO:

~~~java
public record EmployeeExport(
        long employeeId,
        String fullName,
        LocalDate startDate
) {}
~~~

Mapper:

~~~java
CsvMapper csvMapper = new CsvMapper();
csvMapper.registerModule(new JavaTimeModule());
~~~

Schema with date column as text:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName")
        .addColumn("startDate")
        .build()
        .withHeader();
~~~

If consumers require yyyy-MM-dd, dd/MM/yyyy, or a UTC timestamp, configure the corresponding format via annotations/custom serializers and test the output. Do not let the machine's default locale or timezone determine CSV content.

## 21. Nested columns and export DTOs

CSV is a flat table, whereas Java objects can contain nested objects and collections:

~~~java
public record Address(String city, String country) {}

public record Employee(
        long id,
        String name,
        Address address
) {}
~~~

A nested object does not automatically have a single column representation. Define a flat contract:

~~~java
public record EmployeeCsvRow(
        long id,
        String name,
        String city,
        String country
) {}
~~~

Map from the domain object to the CSV row:

~~~java
EmployeeCsvRow row = new EmployeeCsvRow(
        employee.id(),
        employee.name(),
        employee.address().city(),
        employee.address().country()
);
~~~

If a complex structure must be stored in a single column, choose an explicit encoding such as JSON text inside a CSV field. This is a nested format and consumers must perform an additional parse step; do not implicitly assume CSV understands nested objects.

For public exports, a dedicated DTO keeps the column list stable, avoids leaking internal properties, and decouples the CSV contract from the domain model.

## 22. Writing multiple records and streaming

For large files, avoid assembling the entire CSV in one String unnecessarily. Use SequenceWriter to write sequentially:

~~~java
try (SequenceWriter writer = csvMapper.writer(schema)
        .writeValues(outputStream)) {
    for (Employee employee : employees) {
        writer.write(employee);
    }
}
~~~

With a schema that has a header, the writer emits the header according to configuration when the sequence begins. Verify actual output and do not write a manual header before SequenceWriter, otherwise the file may end up with duplicate headers.

Streaming read:

~~~java
try (MappingIterator<Employee> rows = csvMapper
        .readerFor(Employee.class)
        .with(CsvSchema.emptySchema().withHeader())
        .readValues(inputStream)) {

    while (rows.hasNextValue()) {
        Employee employee = rows.nextValue();
        process(employee);
    }
}
~~~

MappingIterator allows processing record by record and reduces the need to hold the entire file in the heap. Close the iterator/stream properly. If inputs come from large uploads, enforce size limits, row limits, and per-row validation.

## 23. Checking headers before importing

With files from partners or users, never trust that headers are always valid. A validation step should confirm:

- A header is present if required by the contract.
- All required columns appear.
- There are no duplicate headers.
- No column names are misspelled or have unexpected casing.
- Whether unsupported columns are allowed or must be rejected.
- Field count per record matches the schema.
- Headers do not have an unexpected BOM or stray whitespace.

If using an empty schema with header for flexible mapping, the application can read column names from the file, yet contract validation remains the application's responsibility. You can read the header/parse the first row with a parser or a suitable preprocessing step, proceeding to mapping only if the header is valid.

For critical imports, return errors with row numbers and column names so the sender can fix the file. Do not silently shift columns or drop required fields.

## 24. Checking column counts and malformed data

A row with fewer or more fields than the schema may indicate bad data or a sign that the file uses the wrong delimiter. Check cases such as:

- Missing trailing fields on a row.
- Extra fields.
- Blank lines.
- Non-numeric text in numeric fields.
- Malformed dates/times.
- Unclosed quotes.
- Newlines inside quoted fields.
- Duplicate or missing headers.
- Repeated header rows in data.

Not every case throws the same exception. Jackson may report parser or mapping errors depending on error location and configuration. Preserve row/record information in error messages while avoiding logging full sensitive data.

## 25. Fixed schema vs. POJO-inferred schema: how to choose?

| Approach | Strengths | Limitations |
|---|---|---|
| CsvSchema.builder() | Full control over name, order, and type of each column | Schema must be updated when the contract changes |
| schemaFor(MyType.class) | Reuses POJO property metadata | Column order/list depends on introspection and annotations |
| CsvSchema.emptySchema().withHeader() | Flexible when input header dictates column names/positions | Requires header validation and handling missing/extra columns |
| Headerless schema | Fits fixed positional formats | Consumer must know exact column order in advance |

A system often uses multiple schemas: a fixed public export schema per contract; a header-based import schema to accept column orders supplied by partners; a legacy schema for older file versions; and an internal schema for specific jobs/batches.

You do not need to force a single schema across every flow. What matters is that each schema has a clear name/purpose and is tested with corresponding sample files.

## 26. Versioning CSV contracts

CSV lacks a natural `schemaVersion` field like JSON. When the format changes, versioning can be done via export filenames/directories, accompanying metadata, API endpoints/versions, header markers, a separate manifest file, or a version convention in integration documentation.

Example version 1:

~~~csv
employee_id,full_name
101,Nguyen An
~~~

Version 2 adds department:

~~~csv
employee_id,full_name,department
101,Nguyen An,Engineering
~~~

An old reader may not know the new column; a new reader may need defaults for v1 data. Clearly decide whether new columns are accepted, how missing department is interpreted, and whether older consumers reject extra fields.

Do not rename or reorder columns in a headerless file without versioning the contract. With header-based imports, column names tolerate reordering, though they do not automatically solve renames, missing columns, or type changes.

## 27. Complete example: fixed export schema and reading back

DTO:

~~~java
public record EmployeeCsvRow(
        @JsonProperty("employee_id") long employeeId,
        @JsonProperty("full_name") String fullName,
        @JsonProperty("department") String department
) {}
~~~

Export schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employee_id", CsvSchema.ColumnType.NUMBER)
        .addColumn("full_name")
        .addColumn("department")
        .build()
        .withHeader();
~~~

Writing:

~~~java
CsvMapper mapper = new CsvMapper();

List<EmployeeCsvRow> employees = List.of(
        new EmployeeCsvRow(101, "Nguyen An", "Engineering"),
        new EmployeeCsvRow(102, "Tran Binh", "Finance")
);

String csv = mapper.writer(schema)
        .writeValueAsString(employees);
~~~

Expected CSV:

~~~csv
employee_id,full_name,department
101,Nguyen An,Engineering
102,Tran Binh,Finance
~~~

Reading back with a header-enabled schema:

~~~java
List<EmployeeCsvRow> restored = new ArrayList<>();

try (MappingIterator<EmployeeCsvRow> rows = mapper
        .readerFor(EmployeeCsvRow.class)
        .with(CsvSchema.emptySchema().withHeader())
        .readValues(csv)) {

    while (rows.hasNextValue()) {
        restored.add(rows.nextValue());
    }
}
~~~

Tests should verify record counts, values, and row order if file order is significant:

~~~java
assertEquals(2, restored.size());
assertEquals(101L, restored.get(0).employeeId());
assertEquals("Nguyen An", restored.get(0).fullName());
assertEquals("Finance", restored.get(1).department());
~~~

Do not only check that the file is non-empty. Verify the header, column order, and fields with special characters.

## 28. Testing headers and column order

You can inspect the first line of output to verify the contract:

~~~java
String csv = mapper.writer(schema).writeValueAsString(employees);
String header = csv.lines().findFirst().orElseThrow();

assertEquals("employee_id,full_name,department", header);
~~~

This test is appropriate when header and column order are lexical contracts to preserve. For other content tests, read the CSV with the schema and compare each property rather than comparing the entire raw string.

If the delimiter is a semicolon, the header assertion must use the exact delimiter. If column names contain characters requiring quotes, headers may be quoted; in that case, verify via the parser rather than assuming the first line is always a simple unquoted string.

## 29. Common mistakes

| Symptom | Possible cause | Remedy |
|---|---|---|
| Header read as a record | Reader did not enable header | Use a header-enabled schema or strip header per contract |
| First data row lost | Reader expects header but file has none | Use a headerless schema |
| Data lands in wrong properties | Positional schema differs from file order | Use a header-based schema or align order |
| Only one column read | Delimiter configuration mismatch | Check column separator |
| Header does not match DTO | CSV name differs from Java property | Use JsonProperty or schema column names |
| Export order changes | Relying on default introspection | Use schema builder or JsonPropertyOrder |
| Fields with commas shift columns | Manual string joining or wrong quoting | Let CsvMapper handle quoting |
| Null and empty confused | CSV has no standard null literal | Agree on a null marker or blank-cell convention |
| Large file uses excessive heap | Loading whole file into list/string | Use MappingIterator and SequenceWriter |
| Old consumers break after adding a column | CSV contract changed without versioning | Define forward compatibility or version the file |

## 30. Workflow for designing columns and headers

When creating a new CSV contract:

1. Define a DTO/row model containing only fields allowed for export.
2. List exact header names, including casing and spaces.
3. Determine column order per consumer requirements.
4. Choose an explicit schema or generate from a POJO with JsonPropertyOrder.
5. Decide whether the file has a header.
6. Finalize delimiter, quote/escape, line endings, and encoding.
7. Define representations for null, empty string, dates/times, and numbers.
8. If input header order can vary, use a header-driven schema and validate column names.
9. Choose streaming read/write for large files.
10. Write fixture tests for headers, ordering, special characters, missing/extra columns, and file versions.

## 31. Takeaways

In Jackson CSV, CsvSchema is the contract describing column names, order, and formatting rules. CsvMapper uses the schema to write or read rows. withHeader() enables the header row; an empty schema combined with a header is useful when column names/positions come from the file, while the schema builder fits fixed contracts needing strict order control.

Use JsonProperty to map headers differing from Java property names, and JsonPropertyOrder or the schema builder to keep order stable. For headerless CSV, column positions must be strictly agreed upon. CSV does not self-describe types, nulls, or nested objects; specify delimiter, quotes, encoding, null marker, date format, and schema version in the contract. For large files, read with MappingIterator and write with SequenceWriter; always validate headers and data before passing them into business logic.
