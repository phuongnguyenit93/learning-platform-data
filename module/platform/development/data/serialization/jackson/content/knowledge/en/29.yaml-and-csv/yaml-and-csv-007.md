# Reading and Writing Empty and Null Values According to a CSV Schema

CSV is a simple tabular format: each record is a row, and each column is a field separated by a delimiter. Unlike JSON, CSV has no dedicated `null` token. An empty field can be interpreted as an empty string, a null value, missing data, or a default value depending on the file's contract.

When using Jackson CSV, you must explicitly define the data schema: column names and order, column types, headers, how null is represented, how empty fields are handled, and missing column counts. Jackson provides `CsvSchema` to describe table structure, `CsvMapper` to read/write CSV, and `withNullValue()` to configure the string representing a null value.

The critical point is that **CSV does not inherently distinguish null from empty**. If an application needs to preserve those two states distinctly, producer and consumer must agree on a convention, such as using `\N` for null and leaving a blank field for an empty string. The exact same convention must be applied when reading, writing, testing, and exchanging files with external systems.

## 1. CSV has no native null value

JSON can clearly represent three cases:

```json
{
  "nickname": null,
  "comment": "",
  "status": "ACTIVE"
}
```

CSV typically has only text-based fields:

```csv
nickname,comment,status
,,ACTIVE
```

In the CSV row above, the first two fields are both empty. Looking solely at the file, a consumer cannot tell whether the first field is null and the second field is an empty string.

States to distinguish:

| Data state | Meaning in application | Issue when represented in CSV |
|---|---|---|
| Null | No value | CSV has no standard null token |
| Empty string | String value of length 0 | Often also written as a blank field |
| Missing column | Record does not provide that column | Differs from a column present yet blank |
| Whitespace-only | String composed of spaces | May be trimmed depending on parser/configuration |
| Literal sentinel | Actual string matching the null marker, e.g., `\N` | May be mistaken for null without an escape convention |

Therefore, do not let each component guess the meaning of a blank field. Define the rules in the system's CSV contract or schema documentation.

## 2. Jackson CSV: CsvMapper and CsvSchema

Jackson provides the `jackson-dataformat-csv` module. The `CsvMapper` class is the mapper dedicated to CSV; `CsvSchema` describes the names, order, and types of columns.

**Maven:**

```xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-csv</artifactId>
    <version>${jackson.version}</version>
</dependency>
```

**Gradle:**

```groovy
implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-csv:${jacksonVersion}")
```

Use the same Jackson version line as `jackson-core` and `jackson-databind`, or let the Jackson BOM manage dependencies. Avoid mixing incompatible major/minor module versions.

Creating a mapper:

```java
CsvMapper csvMapper = new CsvMapper();
```

Creating a schema:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("name", CsvSchema.ColumnType.STRING)
    .addColumn("comment", CsvSchema.ColumnType.STRING)
    .addColumn("active", CsvSchema.ColumnType.BOOLEAN)
    .build()
    .withHeader();
```

The schema above defines four columns in exact order and specifies that the first line contains the header. `ColumnType` helps Jackson understand how to process a column's value, but it does not replace the data contract's null/empty rules.

## 3. Defining a marker for null with withNullValue()

To distinguish null from an empty string, a dedicated string can be reserved as a marker. For example:

- `\N` represents null.
- An empty field represents an empty string.
- Remaining fields represent actual values.

Jackson CSV supports configuring the marker via `CsvSchema.withNullValue()`:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("name", CsvSchema.ColumnType.STRING)
    .addColumn("comment", CsvSchema.ColumnType.STRING)
    .build()
    .withHeader()
    .withNullValue("\\N");
```

With this schema, the string `\N` is the representation reserved for null values when Jackson reads/writes using the schema. The marker must be agreed upon with other producers and consumers; an external system unaware of this convention may treat `\N` as an ordinary text string.

### 3.1. CSV example distinguishing null and empty

```csv
id,name,comment
1,An,\N
2,Binh,
3,Chi,Hello
```

Meaning per contract:

| id | name | comment in file | Expected Java value |
|---:|---|---|---|
| 1 | An | `\N` | `null` |
| 2 | Binh | blank field | `""` |
| 3 | Chi | `Hello` | `"Hello"` |

This is a clearer representation than using blank fields for both null and empty strings.

### 3.2. The null marker must be a reserved value

If a user genuinely enters the string `\N`, Jackson may interpret it as null according to the schema. Hence, the marker must be reserved in the contract or have a separate escape rule for text values matching the marker.

For example, the contract might specify:

- `\N` is never valid text data; it always means null.
- If the literal string `\N` must be stored, the producer must escape it according to an agreed convention, or use a different representation.

Do not rely on whether a field is quoted or unquoted to distinguish a null marker from a regular string without verifying the behavior of your exact CSV parser/version. Different CSV consumers may normalize quoted and unquoted fields differently.

### 3.3. Choosing an appropriate marker

A marker should:

- Not collide with common valid text values.
- Be easy to spot during visual file inspection.
- Be documented in the schema/interface specification.
- Be used consistently on both read and write sides.
- Have clear handling rules if real data matches the marker.

Systems commonly use `\N`, `NULL`, or a custom sentinel. No single marker is universal across all CSVs; it is part of the application contract.

## 4. Mapping CSV into a POJO with a null marker

DTOs should use reference types for nullable columns:

```java
public class CustomerRow {
    private Integer id;
    private String name;
    private String comment;

    public CustomerRow() {
    }

    public Integer getId() {
        return id;
    }

    public void setId(Integer id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getComment() {
        return comment;
    }

    public void setComment(String comment) {
        this.comment = comment;
    }
}
```

Schema:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("name", CsvSchema.ColumnType.STRING)
    .addColumn("comment", CsvSchema.ColumnType.STRING)
    .build()
    .withHeader()
    .withNullValue("\\N");
```

Reading data:

```java
String csv = """
    id,name,comment
    1,An,\\N
    2,Binh,
    3,Chi,Hello
    """;

MappingIterator<CustomerRow> rows = csvMapper
    .readerFor(CustomerRow.class)
    .with(schema)
    .readValues(csv);

List<CustomerRow> customers = rows.readAll();
```

Under the chosen marker contract, `comment` on the first row is null; the second row is an empty string; the third row is `Hello`.

### 4.1. Why use wrapper types like Integer?

If a column can be null, use `Integer`, `Long`, `Boolean`, or `BigDecimal` instead of primitives `int`, `long`, or `boolean`.

Primitives cannot hold null:

```java
private int age;
```

If input data has no value, a primitive property may keep its default `0` or undergo coercion depending on parser/configuration. This erases the distinction between "no value" and "zero value".

Using a wrapper type:

```java
private Integer age;
```

lets the model represent null. After reading, the application can validate whether null is permitted under the contract.

## 5. Reading CSV into a Map or JsonNode

When the schema changes or the application needs flexible processing, CSV can be read into a Map instead of a fixed DTO:

```java
MappingIterator<Map<String, String>> rows = csvMapper
    .readerFor(Map.class)
    .with(schema)
    .readValues(csv);

List<Map<String, String>> values = rows.readAll();
```

`Map<String, String>` is useful when you want to keep each column's content as text and decide conversion afterward. However, check the null marker behavior for the target type and Jackson version in use; if exact null/empty distinction is required, test directly on Map as well as POJO.

You can convert the Map result to `JsonNode` for tree-style processing:

```java
Map<String, Object> row = csvMapper.convertValue(
    sourceRow,
    new TypeReference<Map<String, Object>>() {}
);

JsonNode node = csvMapper.valueToTree(row);
```

Avoid passing through multiple representations if direct DTO binding is all you need. Maps/trees are useful when schemas are dynamic, keys need normalization, or extension fields must be handled.

## 6. Writing POJOs to CSV and preserving null/empty

When writing CSV, `CsvSchema` also determines the representation of null. Use the same agreed marker:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("name", CsvSchema.ColumnType.STRING)
    .addColumn("comment", CsvSchema.ColumnType.STRING)
    .build()
    .withHeader()
    .withNullValue("\\N");

CustomerRow first = new CustomerRow();
first.setId(1);
first.setName("An");
first.setComment(null);

CustomerRow second = new CustomerRow();
second.setId(2);
second.setName("Binh");
second.setComment("");

String csv = csvMapper.writer(schema)
    .writeValueAsString(List.of(first, second));
```

With marker `\N`, null values are written according to the configured null representation; empty strings are written as empty string values. Verify actual output with your project's exact Jackson CSV version and read it back with the same schema to confirm round-trip behavior.

### 6.1. Writing multiple records with SequenceWriter

For large data or sequential writes to a stream/file, use `SequenceWriter`:

```java
ObjectWriter writer = csvMapper.writer(schema);

try (SequenceWriter sequence = writer.writeValues(outputStream)) {
    for (CustomerRow row : customers) {
        sequence.write(row);
    }
}
```

A header-enabled schema will write the header per writer/schema configuration. `SequenceWriter` writes record by record without combining the entire list into one large object. However, total file limits, record counts, and processing times still must be managed at the application layer.

### 6.2. Do not omit a column just because its value is null

CSV is a column-based format. If a row has null in a column, that column's slot usually still must be preserved with the null marker or an empty field per contract. Dropping the field entirely from the middle of a row shifts subsequent columns out of alignment.

`CsvSchema` defines columns in order. Keep the exact field count and positions for every record, especially when consumers read CSV by position instead of header.

## 7. Distinguishing null, empty, and missing columns

These three cases must be specified separately.

### 7.1. Explicit null with marker

```csv
id,name,comment
1,An,\N
```

`comment` is explicitly sent with the null marker.

### 7.2. Empty field

```csv
id,name,comment
2,Binh,
```

The record has three columns; the `comment` column is present but has no content. Under the chosen contract, this is an empty string.

### 7.3. Missing trailing column

```csv
id,name,comment
3,Chi
```

The record has only two fields, while the schema has three columns. This is a missing trailing column, distinct from a third column that is present yet empty.

Jackson CSV has parser options related to handling missing columns, such as `INSERT_NULLS_FOR_MISSING_COLUMNS` in supporting versions. Default behavior and features can vary by version; explicitly decide whether records shorter than the schema are rejected, padded with null, or leave properties unassigned.

Do not use `withNullValue()` to solve missing columns. A null marker is only the representation of a field holding a sentinel value; it does not determine a record's column count.

### 7.4. Missing column in the middle of a row

CSV uses delimiters to determine position. If a middle column is absent, the producer must still emit the corresponding delimiter so subsequent values do not shift into the wrong column.

For example, with schema `id,name,comment,status`:

```csv
1,An,,ACTIVE
```

`comment` is a blank field, while `status` remains in the fourth column. If the producer removes the delimiter, the parser may assign `ACTIVE` to `comment`, causing data corruption.

## 8. Handling empty strings via parser features

Jackson CSV has parser features affecting how empty fields are handled, such as `EMPTY_STRING_AS_NULL` in supporting versions. This feature can cause empty fields to be interpreted as null.

Example enabling the feature:

```java
CsvMapper mapper = CsvMapper.builder()
    .enable(CsvParser.Feature.EMPTY_STRING_AS_NULL)
    .build();
```

When enabled, check how the feature interacts with `CsvSchema.withNullValue()` and column types on your exact version. If the contract needs to distinguish null from empty strings, do not enable a mapper-wide option that turns all empty fields into null; using a dedicated marker is a clearer way to express intent.

### 8.1. TRIM_SPACES also alters data

The parser feature `TRIM_SPACES` can strip leading/trailing whitespace from fields. This means:

```csv
id,name
1,"  An  "
```

can be read differently depending on whether trim is on or off. A whitespace-only string is not the same as an empty string. If whitespace is meaningful data, do not enable global trimming without a clear requirement.

### 8.2. Parser configuration is a mapper/schema-wide policy

Parser features typically apply at the mapper/parser scope rather than as per-column annotations. If column A needs empty-as-null while column B needs to keep empty strings, a mapper-wide feature may be too broad.

When semantics differ per column:

- Use a uniform explicit null marker if the contract allows.
- Use a custom deserializer/converter for properties needing special rules.
- Read into an intermediate string-based DTO and normalize column by column.
- Separate schemas/mappers by file type if contracts genuinely differ.

## 9. ColumnType and value conversion

`CsvSchema.ColumnType` describes the column kind expected by the CSV mapper. Common kinds include:

| ColumnType | Expected data |
|---|---|
| `STRING` | Text |
| `NUMBER` | Numeric value |
| `BOOLEAN` | Boolean |
| `ARRAY` | Collection content per Jackson's CSV array convention |

Example:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("enabled", CsvSchema.ColumnType.BOOLEAN)
    .addColumn("description", CsvSchema.ColumnType.STRING)
    .build()
    .withHeader()
    .withNullValue("\\N");
```

`ColumnType.NUMBER` is not a business range limit. A number can be syntactically valid yet too large or have unsuitable precision. Use appropriate Java types and post-read validation.

### 9.1. Using wrapper types when columns can be null

```java
public class InventoryRow {
    private Long productId;
    private Integer quantity;
    private Boolean active;
}
```

Wrapper types allow holding null. Using `long`, `int`, or `boolean` can lose null information because primitives have no null state.

### 9.2. Empty numeric fields and null markers

If the `quantity` column can be null, use an explicit null marker:

```csv
productId,quantity
P-01,10
P-02,\N
```

Do not assume an empty numeric field has the same semantics across every parser or coercion configuration. Test `\N`, empty fields, zero, and non-numeric values separately.

## 10. Schema headers, column order, and strictness

Headers enable mapping by column name:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("name")
    .addColumn("comment")
    .build()
    .withHeader()
    .withNullValue("\\N");
```

CSV:

```csv
id,name,comment
1,An,\N
```

When there is no header, the schema must define column order and mapping relies on position. If the producer changes the order, data can be assigned to the wrong properties.

For partner files, establish:

- Whether a header is present.
- Whether headers must match strictly.
- Whether extra columns are allowed.
- Whether missing columns are rejected or filled.
- Whether column order is allowed to change.
- How null markers and empty fields are interpreted.

Options such as strict header handling and parser handling for missing/trailing columns must be configured per contract. Do not turn on lenient mode for all files if the application needs to detect schema drift.

## 11. Controlling null per column

`CsvSchema.withNullValue()` sets the null marker for the schema. In many CSV contracts, a common marker like `\N` is the easiest to exchange.

If a file has different semantics per column, for instance:

- `middleName` empty string is a valid value.
- `birthDate` empty field means null.
- `comment` uses `N/A` to represent not applicable.

then a schema-wide null marker may not suffice. Do not force every column to share one meaning for empty fields.

One approach is reading CSV into an intermediate string-based DTO:

```java
public class RawCustomerRow {
    private String middleName;
    private String birthDate;
    private String comment;
}
```

Then convert per column:

```java
String middleName = raw.getMiddleName();
String birthDate = raw.getBirthDate().isBlank()
    ? null
    : raw.getBirthDate();
String comment = "N/A".equals(raw.getComment())
    ? null
    : raw.getComment();
```

This is a simple illustration; production code must check for null before calling `isBlank()` and define whether to trim. Separating raw parsing from column-level normalization keeps semantics clear, easy to test, and avoids forcing a global parser to guess business rules.

## 12. Null markers and CSV escaping

CSV has quoting/escaping rules for commas, quotes, and newlines inside fields. Example:

```csv
id,comment
1,"Contains, comma"
2,"Contains ""quotes"""
```

Quoting preserves commas and quotes inside a field. However, quoting does not natively create a standard null type. A field quoted as `""` is still typically an empty string under common CSV semantics; do not use quotes to substitute for a null marker unless producer and consumer explicitly agree.

When a null marker can appear as real data, a contract-level escape rule is needed. For example, a contract may reserve `\N` and specify that text values starting with a backslash must be escaped. Jackson CSV cannot infer this business rule unless the application implements it.

Test these cases:

- Null marker `\N`.
- Empty string.
- Literal string `\N` if permitted by the contract.
- String with commas.
- String with quotes.
- String with newlines.
- String with leading/trailing whitespace.

## 13. Reading and writing with the same schema

To avoid losing information on round-trip, use the same schema convention when writing and reading:

```java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id", CsvSchema.ColumnType.NUMBER)
    .addColumn("name", CsvSchema.ColumnType.STRING)
    .addColumn("comment", CsvSchema.ColumnType.STRING)
    .build()
    .withHeader()
    .withNullValue("\\N");

CustomerRow row = new CustomerRow();
row.setId(1);
row.setName("An");
row.setComment(null);

String csv = csvMapper.writer(schema).writeValueAsString(row);

CustomerRow restored = csvMapper.readerFor(CustomerRow.class)
    .with(schema)
    .readValue(csv);
```

If the writer emits `\N` while the reader does not configure the same marker, the value may become a literal string instead of null. Conversely, if the reader reserves `\N` for null while the writer emits literal text `\N` unescaped, data can be lost.

Encapsulate the schema in a shared component:

```java
public final class CustomerCsvFormat {
    private CustomerCsvFormat() {
    }

    public static CsvSchema schema() {
        return CsvSchema.builder()
            .addColumn("id", CsvSchema.ColumnType.NUMBER)
            .addColumn("name", CsvSchema.ColumnType.STRING)
            .addColumn("comment", CsvSchema.ColumnType.STRING)
            .build()
            .withHeader()
            .withNullValue("\\N");
    }
}
```

Internal producers and consumers both call `CustomerCsvFormat.schema()` to prevent configuration drift. For external partners, the schema/marker must be explicitly documented in interface specifications.

## 14. Handling CSV with missing and extra columns

The number of fields in each record must match the schema. Example of a three-column schema:

```csv
id,name,comment
1,An,Hello
2,Binh
```

The second row is missing its final field. This is not the same case as:

```csv
id,name,comment
1,An,Hello
2,Binh,
```

In the second row of the latter example, the `comment` field is present but empty.

Jackson CSV has parser options related to missing columns and trailing columns. Depending on version, you can choose to insert null for missing columns, ignore extra fields, or report an error. Read the Javadoc for your exact version and choose an explicit policy; do not rely on default behavior when files are critical contracts.

For financial imports or identity data, it is usually best to reject records with the wrong column count to avoid shifting data. For extensible feeds with versioned schemas, new columns can be accepted under a managed and documented mechanism.

## 15. Integrating validation after reading CSV

The CSV schema controls column structure and parser conversion. Bean Validation can check Java values after binding:

```java
public class CustomerRow {
    @NotNull
    @Positive
    private Integer id;

    @NotBlank
    @Size(max = 80)
    private String name;

    @Size(max = 500)
    private String comment;
}
```

After reading records:

```java
for (CustomerRow row : rows) {
    Set<ConstraintViolation<CustomerRow>> violations = validator.validate(row);
    if (!violations.isEmpty()) {
        // Record row number and violating fields
    }
}
```

Distinguish the validation layers:

- `CsvSchema`: column names/order/types and null marker.
- CSV parser: CSV syntax, quoting/escaping, column counts, and parser features.
- Bean Validation: null, empty, length, range, and object constraints.
- Domain layer: business rules such as whether a customer ID exists.

Do not use empty/null parser features to replace mandatory validation. For example, if `name` must not be null or blank, use `@NotBlank` and return clear row/column errors.

## 16. Performance and reading large files

For large CSV files, avoid calling `readAll()` if holding all records in memory is unnecessary. Use `MappingIterator` to read sequentially:

```java
try (MappingIterator<CustomerRow> iterator = csvMapper
        .readerFor(CustomerRow.class)
        .with(schema)
        .readValues(inputStream)) {

    long rowNumber = 1; // Header is the first row if schema.withHeader() is used.
    while (iterator.hasNextValue()) {
        CustomerRow row = iterator.nextValue();
        rowNumber++;
        process(row, rowNumber);
    }
}
```

Sequential reading bounds memory for large batches. File size, record count, field length, and processing time still need limits at the import layer.

When writing large files, use `SequenceWriter` and `OutputStream` instead of accumulating all output into one `String`.

## 17. Common mistakes

**Assuming CSV has a standard null literal.** CSV has no universal null token. Define a marker like `\N` in the contract and configure `withNullValue()`.

**Using blank fields for both null and empty strings.** Information is lost. Use a dedicated marker if distinguishing them is required.

**Configuring the null marker on write but forgetting it on read.** Writer and reader must use the same schema/marker.

**Assuming quotes distinguish null and empty.** Quoted empty and unquoted empty are usually both empty fields under common CSV semantics. Do not rely on quotes without checking the parser/contract.

**Using `int` or `boolean` for nullable columns.** Primitives cannot hold null. Use `Integer`/`Boolean` if absent/null must be represented.

**Confusing missing columns with empty fields.** A record shorter than the schema differs from a record with delimiters and blank fields. Define the parser policy for missing/trailing columns.

**Enabling `EMPTY_STRING_AS_NULL` on a shared mapper.** The feature can turn empty values into null broadly and lose meaningful empty strings. Enable only when required by the contract.

**Enabling `TRIM_SPACES` without considering whitespace as data.** Whitespace can carry meaning. Trimming alters data, rather than being merely a display convenience.

**Assuming ColumnType.NUMBER enforces business ranges.** ColumnType describes the column type; use Java types and validation to enforce ranges/precision.

**Not handling marker collisions.** If actual text matches the null marker, the reader may misinterpret it as null. Reserve the marker or define escaping.

**Loading large files into a List/String.** Use `MappingIterator` and `SequenceWriter` for sequential processing when needed.

## 18. Testing null and empty according to the schema

At minimum, test these cases:

| Input field | Expected result under `\N` marker contract |
|---|---|
| `\N` | null |
| Blank field | `""` |
| `hello` | `"hello"` |
| `0` in number column | Number 0 |
| `\N` in number column | null if marker/schema is supported for that column |
| Missing trailing field in row | Per configured missing-column policy |
| Extra field | Per configured strictness policy |
| Spaces-only string | Preserved or trimmed per contract |
| Literal marker in real data | Per escaping/marker-reservation rules |

JUnit example illustrating reading the null marker and empty string differently:

```java
class CustomerCsvTest {
    private final CsvMapper mapper = new CsvMapper();

    private final CsvSchema schema = CsvSchema.builder()
        .addColumn("id", CsvSchema.ColumnType.NUMBER)
        .addColumn("name", CsvSchema.ColumnType.STRING)
        .addColumn("comment", CsvSchema.ColumnType.STRING)
        .build()
        .withHeader()
        .withNullValue("\\N");

    @Test
    void readsNullMarkerAndEmptyStringDifferently() throws Exception {
        String csv = """
            id,name,comment
            1,An,\\N
            2,Binh,
            """;

        List<CustomerRow> rows = mapper.readerFor(CustomerRow.class)
            .with(schema)
            .<CustomerRow>readValues(csv)
            .readAll();

        assertNull(rows.get(0).getComment());
        assertEquals("", rows.get(1).getComment());
    }
}
```

This is a test example for the chosen contract; run it on your actual Jackson CSV version and verify that the parser handles markers/empty values as expected. If a version or target type behaves differently, adjust schema/parser features or use an intermediate DTO to keep semantics explicit.

### 18.1. Round-trip test

```java
@Test
void writesAndReadsNullWithoutLosingEmptyString() throws Exception {
    CustomerRow nullComment = new CustomerRow();
    nullComment.setId(1);
    nullComment.setName("An");
    nullComment.setComment(null);

    CustomerRow emptyComment = new CustomerRow();
    emptyComment.setId(2);
    emptyComment.setName("Binh");
    emptyComment.setComment("");

    String csv = mapper.writer(schema)
        .writeValueAsString(List.of(nullComment, emptyComment));

    List<CustomerRow> restored = mapper.readerFor(CustomerRow.class)
        .with(schema)
        .<CustomerRow>readValues(csv)
        .readAll();

    assertNull(restored.get(0).getComment());
    assertEquals("", restored.get(1).getComment());
}
```

Round-trip testing is essential because a configuration might read a partner's file yet produce a different representation on write. If CSV is exchanged across multiple systems, keep fixtures generated by real producers and test files exported by the application as well.

## 19. Workflow for designing CSV null/empty handling

1. Identify whether each column can accept null, empty string, or whitespace.
2. Identify whether missing fields differ from null/empty.
3. Choose a reserved null marker, such as `\N`, if null must be distinguished from empty.
4. Document the marker in the CSV contract and define handling for literals matching the marker.
5. Declare `CsvSchema` with exact names, order, and `ColumnType` for each column.
6. Use `withHeader()` when files have headers and specify strictness for headers and extra/missing columns.
7. Use `withNullValue()` consistently across reader and writer.
8. Enable empty-as-null or trim-spaces parser features only when explicitly required by the contract.
9. Use wrapper types for nullable columns.
10. Validate ranges, required fields, and lengths after binding; use domain logic for business checks.
11. Use `MappingIterator`/`SequenceWriter` for large files.
12. Test null markers, empty, missing, extra, whitespace, quotes, delimiters, numeric zero, and round-trips on the exact Jackson CSV version.

## Conclusion

CSV has no standard null token, so Jackson needs a convention to distinguish null from empty strings. `CsvSchema.withNullValue()` allows reserving a marker such as `\N`; blank fields can retain empty-string semantics per contract. `CsvSchema` also describes column names, order, and `ColumnType`, while `CsvMapper` reads and writes data according to that schema. Separate null, empty, whitespace, and missing columns; use wrapper types when values can be null; and enable parser features like `EMPTY_STRING_AS_NULL` or `TRIM_SPACES` only when required by the contract. Reader and writer must use the same schema/marker, and round-trip plus missing/extra column cases must be tested to prevent data loss or column shifting.
