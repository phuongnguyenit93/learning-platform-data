# Role of CsvMapper and CsvSchema

Jackson does not only use JSON to exchange data. With the jackson-dataformat-csv module, applications can use the same data-binding ecosystem to read and write CSV data as POJOs, Maps, or other Java types. The two most important components are **CsvMapper** and **CsvSchema**.

CsvMapper is the specialized mapper for the CSV format. It provides the mechanism for selecting serializers/deserializers, converting between CSV rows and Java types, and creating readers/writers for sequential reading and writing. CsvSchema describes the structure of the CSV table: column names and order, column types, headers, delimiters, quote characters, null representation, and other formatting rules.

You can remember their roles as follows:

- **CsvMapper** answers: how does Jackson read or write CSV data, and which Java type does it map to?
- **CsvSchema** answers: which columns exist in the CSV, in what order, and how are they separated/formatted?

The two components work together. The mapper handles data conversion; the schema provides the structural contract of the CSV file.

## 1. How does CSV differ from JSON and YAML?

JSON and YAML represent nested data. An object can contain another object, an array can contain multiple objects, and branches can have varying depths.

CSV typically represents tabular data: each row is a record, and each column is an attribute. Example:

~~~csv
id,name,age
1,An,28
2,Binh,31
~~~

You can view CSV as a table:

| id | name | age |
|---:|---|---:|
| 1 | An | 28 |
| 2 | Binh | 31 |

This structure has several characteristics:

- Data rows generally have the same number of columns.
- Headers may or may not be present.
- Values in CSV are inherently transmitted as text; the schema and target Java type help interpret them.
- CSV lacks general nested object/array structures like JSON.
- Commas, quotes, newlines, and nulls require explicit conventions.

Therefore, when converting a complex Java object to CSV, applications typically need a flat model (flat row DTO). Do not expect CsvMapper to automatically turn arbitrary nested object graphs into multiple relational tables.

## 2. What is CsvMapper?

CsvMapper belongs to the jackson-dataformat-csv module. It inherits Jackson's data-binding model and is configured with a CSV factory to read/write CSV.

It provides the main capabilities:

1. Generating a schema from a Java class.
2. Creating ObjectReader and ObjectWriter bound to a schema.
3. Deserializing CSV rows into POJOs or Maps.
4. Serializing POJOs/Maps into CSV rows.
5. Reading multiple records in a streaming fashion using MappingIterator.
6. Integrating Jackson serializers, deserializers, and modules when custom conversions are needed.

Example of creating a mapper:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;

CsvMapper csvMapper = new CsvMapper();
~~~

CsvMapper is the primary entry point when working with CSV. Having only CsvSchema without a mapper means the application can describe the table structure, but lacks the data-binding mechanism to convert individual records into Java objects.

### 2.1. CsvMapper still uses familiar Jackson concepts

Concepts like ObjectReader, ObjectWriter, MappingIterator, modules, and custom serializers/deserializers play similar roles as when processing JSON. The difference is that readers/writers are configured with a CsvSchema and the parser/generator operates according to CSV rules.

Example:

~~~java
ObjectReader reader = csvMapper
        .readerFor(Person.class)
        .with(schema);

ObjectWriter writer = csvMapper.writer(schema);
~~~

The reader knows the target Java type is Person and knows the CSV structure through the schema. The writer knows how to serialize objects according to the columns described in the schema.

### 2.2. CsvMapper does not decide the table contract by itself

A Java class may have many properties, yet not every property should appear in CSV. The application must decide:
- Which columns are exported.
- Column order.
- Header names.
- Type and format of each column.
- Which fields are allowed to be read from external files.
- Which fields must be recomputed or sourced from the system.

CsvMapper performs mapping according to the chosen configuration and schema. It does not replace designing the data contract.

## 3. What is CsvSchema?

CsvSchema is the structural description of a CSV document or a set of records. A schema can include:

- List of column names.
- Column order.
- ColumnType of each column.
- Whether a header is present.
- Column separator character.
- Quote and escape characters.
- Line separator.
- Null value representation.
- Array element separator in cases where array columns are used.
- Certain header and comment policies depending on the version/module.

Simple schema example:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name", CsvSchema.ColumnType.STRING)
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();
~~~

The schema above describes three columns in the order id, name, age and specifies that the first line is a header.

Data:

~~~csv
id,name,age
1,An,28
2,Binh,31
~~~

The schema does not hold Person objects. It describes how records are laid out in CSV; CsvMapper uses the schema alongside the target Java type to perform the conversion.

## 4. Generating CsvSchema from a Java class

When CSV closely matches a POJO, CsvMapper can infer a schema from the class:

~~~java
public class Person {
    private Long id;
    private String name;
    private Integer age;

    public Person() {
    }

    public Person(Long id, String name, Integer age) {
        this.id = id;
        this.name = name;
        this.age = age;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
~~~

Generating the schema:

~~~java
CsvMapper mapper = new CsvMapper();

CsvSchema schema = mapper
        .schemaFor(Person.class)
        .withHeader();
~~~

schemaFor(Person.class) introspects the properties Jackson recognizes on the class. The result is typically a schema with columns corresponding to serializable properties.

This approach is convenient when:
- The POJO and CSV share the same field names.
- The CSV is a simple internal export.
- You want to avoid repeatedly declaring the column list.

However, do not depend on inferred property order if column order is an important part of an external contract. For CSV exchanged across multiple systems, an explicit schema is easier to control and review.

### 4.1. Auto-generated schemas are not immutable API contracts

If the Java class changes, the schema inferred from the class can also change:
- Adding a property can add a column.
- Renaming a property can rename a column.
- Changing annotations or visibility can alter the property set.
- Changing mapper configuration can alter introspection.

If a CSV file is consumed by external systems or archived long-term, treat the schema as a versioned contract. Consider declaring a separate schema or using a dedicated export DTO so internal class changes do not unintentionally alter the file format.

## 5. Creating an explicit CsvSchema with the builder

The builder is appropriate when exact control over columns and formatting is needed.

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("employeeId", CsvSchema.ColumnType.NUMBER)
        .addColumn("fullName", CsvSchema.ColumnType.STRING)
        .addColumn("department", CsvSchema.ColumnType.STRING)
        .addColumn("salary", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();
~~~

Column names in the schema are wire-format names. They do not have to match Java property names if appropriate annotations or mappings exist.

An explicit schema is useful when:
- Exporting only a subset of a model's properties.
- Requiring a fixed column order.
- Header names must follow partner conventions.
- Separating export schemas from import schemas.
- Preventing added Java fields from accidentally changing the CSV.

### 5.1. Column order matters

In CSV, values have no inline field names if the file has no header. Therefore, column order is a critical part of the contract.

Example schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("name")
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build();
~~~

Headerless data rows must follow that exact order:

~~~csv
An,1,28
Binh,2,31
~~~

If the producer writes id before name while the consumer expects name before id, data can map incorrectly while the file remains syntactically valid CSV.

For headerless files, use an explicit schema and manage versions carefully.

## 6. Headers and headerless CSV

### 6.1. CSV with a header

CSV commonly uses the first line for column names:

~~~csv
id,name,age
1,An,28
2,Binh,31
~~~

You can create a schema with a header:

~~~java
CsvSchema schema = mapper
        .schemaFor(Person.class)
        .withHeader();
~~~

When reading, the header helps the parser identify column names. When writing, the mapper writes the column-name line before the data.

~~~java
String csv = mapper
        .writer(schema)
        .writeValueAsString(people);
~~~

The output looks like:

~~~csv
id,name,age
1,An,28
2,Binh,31
~~~

Headers make files easier to read and reduce consumer dependence on column order, but headers must still be validated. Misspelled, missing, or duplicate column names can still cause errors or unexpected mapping.

### 6.2. Headerless CSV

Some systems require files containing only data records:

~~~csv
1,An,28
2,Binh,31
~~~

Use a headerless schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withoutHeader();
~~~

In this case, the consumer must know the exact column order. Do not read a headerless file with a schema in a different order.

### 6.3. Reading dynamic headers into a Map

If a file has a header and columns can vary, each record can be read into a Map:

~~~java
CsvSchema schema = CsvSchema.emptySchema().withHeader();

MappingIterator<Map<String, String>> iterator = mapper
        .readerFor(Map.class)
        .with(schema)
        .readValues(csvInput);

List<Map<String, String>> rows = iterator.readAll();
~~~

Each Map uses header names as keys. This is flexible for tabular data without a fixed POJO.

However, a Map does not automatically enforce business schema validation. The application must still check required keys, value types, unknown columns, and data limits before use.

## 7. What does ColumnType describe?

CsvSchema can assign types to columns. Common types include:

- STRING: text data.
- NUMBER: numeric data.
- ARRAY: a column representing a set of values using the CSV module's array separator convention.

Example:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("code", CsvSchema.ColumnType.STRING)
        .addColumn("quantity", CsvSchema.ColumnType.NUMBER)
        .addColumn("unitPrice", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();
~~~

ColumnType helps the CSV generator/parser apply appropriate handling for a column, such as quoting rules and representation. However, CSV does not have a rich type system like Java. ColumnType does not replace target Java type checking or business validation.

For example, marking a quantity column as NUMBER does not guarantee every value in that column automatically satisfies quantity > 0. The application must still verify:
- Whether the value parses as an integer.
- Whether it fits within the Java type range.
- Whether it is greater than 0.
- Whether it meets business limits.

Do not use ColumnType as a sole validation layer.

## 8. Column separators

CSV commonly uses commas, but many systems use semicolons or other characters due to regional conventions.

Example using a semicolon:

~~~csv
id;name;age
1;An;28
2;Binh;31
~~~

Creating the schema:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .setColumnSeparator(';')
        .build()
        .withHeader();
~~~

The separator must match between producer and consumer. If the producer uses semicolons while the consumer expects commas, each row may be read as a single column or have the wrong column count.

Do not select a delimiter implicitly based on locale. Specify it explicitly in the contract or file metadata.

## 9. Quoting and escaping

CSV must handle values containing delimiters, quotes, or newlines.

Example:

~~~csv
id,name,note
1,"An, Nguyen","Works in ""Platform"""
2,Binh,"First line
Second line"
~~~

A field containing a comma is enclosed in quotes. Quotes inside a field are escaped according to CSV rules, typically by doubling the quote.

The schema can configure quote char and escape char:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("note")
        .setColumnSeparator(',')
        .setQuoteChar('"')
        .setEscapeChar('"')
        .build()
        .withHeader();
~~~

Do not concatenate CSV manually with commas. Let CsvGenerator handle quoting/escaping because manual logic easily breaks on commas, quotes, newlines, and Unicode.

If producer and consumer use different quoting rules, the same file can be interpreted differently. Test cases containing delimiters, quotes, CR/LF, and empty strings.

## 10. Null, empty string, and missing values

CSV does not have a standard null token like JSON. Different files may use:
- Blank cells.
- Empty strings.
- A sentinel such as \N or NULL.
- Omitted columns or missing trailing cells on a line.

These representations do not necessarily share the same meaning.

CsvSchema can configure a null representation, for example:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .setNullValue("\\N")
        .build()
        .withHeader();
~~~

If using a sentinel like \N, producer and consumer must agree that this string means null. Consider the case where a user genuinely enters the literal string \N; without a dedicated escape rule, valid data could be interpreted as null.

Do not assume every blank cell is null or every "NULL" string is null. Define column-specific rules if you need to distinguish:
- Missing cell.
- Empty field.
- Null sentinel.
- Zero-length string.
- Default value.

After deserialization, validation should confirm required columns have data.

## 11. Array columns in CSV

CSV is a flat table, yet sometimes one column needs to represent a simple list. Jackson CSV supports array columns with a separate in-cell element separator.

Conceptual example:

~~~csv
id,tags
1,java|jackson|csv
2,security|validation
~~~

The schema can declare an array column and separator:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addArrayColumn("tags")
        .setArrayElementSeparator("|")
        .build()
        .withHeader();
~~~

This works only for simple value lists with a clear separator rule. If an element might contain the separator itself, check the module's escaping/encoding capabilities and design the contract accordingly.

For complex nested structures, use JSON/YAML or split into multiple tables with linking keys. Do not stuff object graphs into a CSV cell via manual string concatenation.

## 12. Reading CSV into a POJO with CsvMapper

Full example:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;
import com.fasterxml.jackson.databind.MappingIterator;

import java.util.List;

public class CsvReadExample {

    public static void main(String[] args) throws Exception {
        String csv = """
                id,name,age
                1,An,28
                2,Binh,31
                """;

        CsvMapper mapper = new CsvMapper();

        CsvSchema schema = mapper
                .schemaFor(Person.class)
                .withHeader();

        try (MappingIterator<Person> iterator = mapper
                .readerFor(Person.class)
                .with(schema)
                .readValues(csv)) {

            List<Person> people = iterator.readAll();

            for (Person person : people) {
                System.out.println(
                        person.getId() + " - "
                                + person.getName() + " - "
                                + person.getAge()
                );
            }
        }
    }
}
~~~

Processing flow:
1. Create a CsvMapper.
2. Create a schema matching Person and the header.
3. Create an ObjectReader for type Person.
4. Attach the schema to the reader.
5. Call readValues() to obtain a MappingIterator.
6. Iterate over or read all records.

MappingIterator can be used in streaming mode, so loading the entire file into a List is not required. For large files, process one record at a time and release used references.

### 12.1. Reading with an explicit schema

If column order and names must be fixed:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();

List<Person> people = mapper
        .readerFor(Person.class)
        .with(schema)
        .readValues(csv)
        .readAll();
~~~

An explicit schema clarifies the contract and avoids depending on class introspection.

## 13. Writing POJOs to CSV

Use an ObjectWriter bound to a schema:

~~~java
List<Person> people = List.of(
        new Person(1L, "An", 28),
        new Person(2L, "Binh", 31)
);

CsvMapper mapper = new CsvMapper();

CsvSchema schema = mapper
        .schemaFor(Person.class)
        .withHeader();

String csv = mapper
        .writer(schema)
        .writeValueAsString(people);

System.out.println(csv);
~~~

Or use the schema builder:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name", CsvSchema.ColumnType.STRING)
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();

String csv = mapper.writer(schema).writeValueAsString(people);
~~~

CsvMapper writes the header and rows according to the schema. There is no need to join column names or values manually with StringBuilder.

### 13.1. Exporting a subset of properties

If you do not want to export the entire class, create a dedicated DTO for the file:

~~~java
public record PersonExportRow(
        Long id,
        String displayName,
        Integer age
) {
}
~~~

Create the schema in the exact order:

~~~java
CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("displayName")
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();
~~~

An export DTO controls which fields leave the system and prevents internal properties from accidentally being exported when domain classes gain new fields.

## 14. Reading large files with MappingIterator

For large CSV files, readAll() can load all records into memory. If you only need to process row by row, iterate over MappingIterator:

~~~java
try (MappingIterator<Person> iterator = mapper
        .readerFor(Person.class)
        .with(schema)
        .readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        Person person = iterator.nextValue();

        validate(person);
        importOne(person);
    }
}
~~~

Advantages:
- No need to hold the entire file in a List.
- Can validate and write to the database in batches.
- Reduces heap pressure for large files.
- Can stop early on error according to the import policy.

When writing to a database, batch multiple records together instead of committing line by line. Clearly decide whether the import is file-atomic or allows partial success.

MappingIterator manages sequential reading. The application still needs limits on file size, row count, cell length, and processing time.

## 15. Writing multiple records in streaming mode

For large outputs, write sequentially rather than building a single String holding the entire CSV:

~~~java
try (SequenceWriter writer = mapper
        .writer(schema)
        .writeValues(outputStream)) {

    for (Person person : people) {
        writer.write(person);
    }
}
~~~

SequenceWriter writes each object according to the schema. This is useful when exporting large datasets or streaming responses.

Close the writer/stream properly to flush data and release resources. If the stream belongs to an HTTP framework that manages its lifecycle, follow the framework's conventions to avoid prematurely closing a container-owned stream.

## 16. Controlling headers and schema drift

Headers identify columns by name, but do not automatically guarantee a file complies with the contract.

Cases to check:
- Missing required columns.
- Extra columns outside the contract.
- Misspelled column names.
- Two columns with the same name.
- Changed column order.
- Empty header.
- Headerless file when the consumer expects a header.

CsvSchema has options related to strict headers and column ordering across Jackson CSV versions. When using these options, check the API of your exact jackson-dataformat-csv version and test with files having missing, extra, or reordered headers.

Do not rely on untested default behavior. Define the contract:
- Is a header required?
- Can columns be reordered?
- Are extension columns permitted?
- Which columns are required?
- Are column names case-sensitive?

If schema versioning is needed, include external file metadata, versioned filenames, or a schemaVersion column per system convention. Do not infer versions solely from column counts.

## 17. CsvMapper and YAMLMapper do not replace each other

The YAML and CSV chapters sit in the same Jackson ecosystem, yet the two formats have different structures.

- CSV: uses CsvMapper and CsvSchema; suitable for tabular data.
- YAML: uses YAMLFactory or YAMLMapper from the jackson-dataformat-yaml module; suitable for nested mapping/sequence structures.
- JSON: uses ObjectMapper with the default JsonFactory; suitable for object/array trees and streaming tokens.

YAML mapper example:

~~~java
ObjectMapper yamlMapper = new ObjectMapper(new YAMLFactory());
~~~

YAML does not use CsvSchema. Conversely, CsvMapper does not turn CSV into nested YAML or JSON structures. Choose the mapper by source/target format and design DTOs to fit the structure.

## 18. CSV limitations and modeling nested objects

Suppose we have a class:

~~~java
public class Order {
    private Long id;
    private Customer customer;
    private List<OrderItem> items;
}
~~~

This object has a nested object and a collection. CSV has no general nested representation equivalent to JSON:

~~~json
{
  "id": 100,
  "customer": {
    "id": 5,
    "name": "An"
  },
  "items": [
    {"sku": "A", "quantity": 2},
    {"sku": "B", "quantity": 1}
  ]
}
~~~

There are several modeling approaches:

**Approach 1: Flatten into a single row**

~~~csv
orderId,customerId,customerName,itemCount
100,5,An,2
~~~

Suitable when only a summary is needed.

**Approach 2: One row per order item**

~~~csv
orderId,customerId,customerName,sku,quantity
100,5,An,A,2
100,5,An,B,1
~~~

Suitable when analyzing per item, though order/customer info is repeated.

**Approach 3: Split into multiple files/tables linked by ID**

orders.csv:

~~~csv
orderId,customerId
100,5
~~~

order-items.csv:

~~~csv
orderId,sku,quantity
100,A,2
100,B,1
~~~

Suitable for relational data or multi-table imports/exports. The application must join by keys.

Choose the model based on data consumption needs. If nested structure is essential, JSON or YAML is usually more natural than CSV.

## 19. Handling encoding and line endings

CSV is typically exchanged as text files. Beyond the schema, applications must agree on:
- Charset, usually UTF-8.
- Whether a BOM is present.
- LF or CRLF line endings.
- Delimiter.
- Quote/escape rules.
- Null representation.

Do not read files using the machine's default charset because Windows/Linux environments can differ. Use Readers/Writers or InputStreams/OutputStreams with an explicitly specified charset.

UTF-8 reading example:

~~~java
try (Reader reader = Files.newBufferedReader(
        path,
        StandardCharsets.UTF_8
)) {
    MappingIterator<Person> iterator = mapper
            .readerFor(Person.class)
            .with(schema)
            .readValues(reader);

    // Process iterator per the application's resource contract.
}
~~~

When using streams, ensure the parser/iterator is closed properly and Reader ownership is not closed twice in an error-prone way.

## 20. Validating CSV data before business processing

CsvMapper may successfully deserialize a row, but that does not prove the data is safe or valid.

Examples:
- age parses as an Integer yet is negative.
- quantity is huge and exceeds business limits.
- email has an invalid format.
- customer ID does not exist.
- a permission column was unexpectedly bound into the DTO.
- the file contains an abnormally high row count or cell length.

An import pipeline should follow these steps:

~~~mermaid
flowchart TD
    A[Receive CSV file] --> B[Validate size and encoding]
    B --> C[CsvMapper + CsvSchema read records]
    C --> D[Validate columns and data types]
    D --> E[Bean Validation]
    E --> F[Check business rules and authorization]
    F --> G[Import in batches]
    D -->|Error| H[Record row/column and error code]
    E -->|Error| H
    F -->|Error| H
~~~

For user-uploaded files, do not trust headers, filenames, content types, or cell data. Limit size, row counts, and column lengths, and handle errors according to a clear policy.

## 21. Security notes when exporting CSV for spreadsheets

CSV is often opened in Excel or spreadsheet applications. Cells starting with characters like `=`, `+`, `-`, or `@` may be interpreted as formulas instead of text.

This is the CSV formula injection risk. Quoting/escaping performed by CsvMapper creates valid CSV, but does not necessarily prevent spreadsheets from executing formulas.

If exporting user-controlled data for spreadsheets:
- Identify columns that may contain untrusted text.
- Apply a formula-prefix neutralization policy suited to the target spreadsheet.
- Do not alter original database data solely for export.
- Test with values starting with `=`, `+`, `-`, and `@`.
- Consider generating XLSX with text cell types if tighter cell-type control is required.

Adding a leading single quote or safe prefix can affect data if another system re-imports the file. Treat this as an export policy for spreadsheet users, not a universal rule for machine-to-machine CSV.

## 22. Reusing mappers and schemas

CsvMapper and schemas are typically configured once and reused. Once mapper configuration is complete, do not arbitrarily alter modules or features while multiple threads are using it.

CsvSchema is designed as a reusable structural description. When variants with different headers, delimiters, or null representations are needed, create a new schema from the builder or use the corresponding `with...` methods instead of mutating shared state across requests.

Example separating import/export schemas:

~~~java
CsvSchema importSchema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name")
        .addColumn("age", CsvSchema.ColumnType.NUMBER)
        .build()
        .withHeader();

CsvSchema exportSchema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("displayName")
        .build()
        .withHeader();
~~~

Import and export schemas can differ because input and output have different purposes, field allowlists, and version contracts.

## 23. Required dependencies

To use CsvMapper, the project needs the jackson-dataformat-csv module alongside the corresponding Jackson dependencies.

In Maven, if the Jackson BOM already manages versions, the dependency can be declared as:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-csv</artifactId>
</dependency>
~~~

If not using a BOM, declare the version of jackson-dataformat-csv aligned with jackson-core and jackson-databind. Avoid mixing versions from different lines as it can cause linkage errors or incompatible APIs.

Common imports:

~~~java
import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;
import com.fasterxml.jackson.databind.MappingIterator;
import com.fasterxml.jackson.databind.ObjectReader;
import com.fasterxml.jackson.databind.ObjectWriter;
~~~

## 24. Testing CsvMapper and CsvSchema

Tests should verify both output structure and input reading. Some basic tests:

### 24.1. Writing CSV with a header

~~~java
@Test
void writesPeopleWithHeader() throws Exception {
    CsvMapper mapper = new CsvMapper();

    CsvSchema schema = CsvSchema.builder()
            .addColumn("id", CsvSchema.ColumnType.NUMBER)
            .addColumn("name")
            .addColumn("age", CsvSchema.ColumnType.NUMBER)
            .build()
            .withHeader();

    List<Person> people = List.of(
            new Person(1L, "An", 28),
            new Person(2L, "Binh", 31)
    );

    String csv = mapper.writer(schema).writeValueAsString(people);

    assertTrue(csv.startsWith("id,name,age"));
    assertTrue(csv.contains("1,An,28"));
}
~~~

### 24.2. Reading CSV into a POJO

~~~java
@Test
void readsPeopleFromCsv() throws Exception {
    String csv = """
            id,name,age
            1,An,28
            2,Binh,31
            """;

    CsvMapper mapper = new CsvMapper();

    CsvSchema schema = CsvSchema.builder()
            .addColumn("id", CsvSchema.ColumnType.NUMBER)
            .addColumn("name")
            .addColumn("age", CsvSchema.ColumnType.NUMBER)
            .build()
            .withHeader();

    try (MappingIterator<Person> iterator = mapper
            .readerFor(Person.class)
            .with(schema)
            .readValues(csv)) {

        List<Person> people = iterator.readAll();

        assertEquals(2, people.size());
        assertEquals("An", people.get(0).getName());
        assertEquals(31, people.get(1).getAge());
    }
}
~~~

### 24.3. Reading dynamic headers into a Map

~~~java
@Test
void readsHeaderDrivenRowsAsMaps() throws Exception {
    String csv = """
            code,label
            A,Alpha
            B,Beta
            """;

    CsvMapper mapper = new CsvMapper();
    CsvSchema schema = CsvSchema.emptySchema().withHeader();

    try (MappingIterator<Map<String, String>> iterator = mapper
            .readerFor(Map.class)
            .with(schema)
            .readValues(csv)) {

        List<Map<String, String>> rows = iterator.readAll();

        assertEquals("Alpha", rows.get(0).get("label"));
        assertEquals("B", rows.get(1).get("code"));
    }
}
~~~

### 24.4. Testing special values

Beyond the happy path, test:
- Names or notes containing delimiters.
- Cells containing quotes.
- Cells containing newlines.
- Accented Unicode characters.
- Null sentinels and empty strings.
- Missing or misspelled headers.
- Rows with incorrect column counts.
- Malformed or out-of-range numbers.
- Empty files.
- Files with BOM or differing line endings.
- Columns not allowed for import.

Do not rely solely on snapshot comparison of CSV strings if formatting can vary by line separator. You can re-parse output using the same schema and assert Java values, while keeping dedicated tests for critical headers/delimiters.

## 25. Key points to remember

- CsvMapper is the specialized mapper for CSV in the Jackson ecosystem.
- CsvSchema describes column names, order, and types along with table formatting rules.
- The mapper is responsible for data binding; the schema is responsible for CSV structure.
- Schemas can be generated from POJOs via schemaFor() or declared explicitly via the builder.
- Headers and column order are part of the contract.
- ColumnType assists column handling but does not replace business validation.
- Delimiters, quotes, escaping, null representation, and line endings must match between producer and consumer.
- CSV fits flat records; nested object graphs typically require flattened DTOs or multiple linked tables.
- MappingIterator supports streaming reads of multiple rows; readAll() holds all results in memory.
- SequenceWriter supports writing multiple records sequentially.
- Unknown columns, wrong types, missing columns, and out-of-domain values need explicit policies.
- Ignoring unknown fields does not replace schema checks, Bean Validation, or authorization.
- For large files, limit size, row count, cell length, and process in batches.
- When exporting for spreadsheets, consider CSV formula injection; CSV quoting does not neutralize formulas by itself.
- CsvMapper/CsvSchema are for CSV; YAML uses YAMLFactory/YAMLMapper and does not use CsvSchema.

CsvMapper and CsvSchema complement each other: the mapper provides the conversion mechanism between CSV and Java, while the schema defines how data is organized into columns and rows. When the schema is clearly designed, applications can read and write CSV consistently, control headers and formatting, stream large files, and maintain boundaries between mapping, validation, and business logic.
