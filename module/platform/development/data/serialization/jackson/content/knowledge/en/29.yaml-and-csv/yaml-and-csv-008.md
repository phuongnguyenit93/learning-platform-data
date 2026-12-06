# Handling Delimiters, Quoting, and Multiline Fields

Delimiters and quote characters determine how a parser understands text data boundaries. In CSV, commas, semicolons, or tabs typically separate columns; double quotes allow a value to contain the delimiter itself, quotes, or newlines without being mistaken for a new column or record. In YAML, structure relies on indentation and indicators such as colons, hyphens, and commas in flow collections; scalars can take plain, quoted, or block forms to represent multiline content.

With Jackson, do not split CSV manually using `split(",")` or split lines using `split("\\n")`. That approach does not understand quote state and corrupts valid data containing commas, quotes, or newlines inside fields. Use `CsvMapper` and `CsvSchema` for CSV, and `YAMLMapper` for YAML, while defining the dialect and representation rules shared by producer and consumer.

## 1. What roles do delimiters and quotes play?

A CSV file typically represents a table as records, each containing multiple fields:

~~~csv
id,name,city
1,Linh,Hanoi
2,Minh,Da Nang
~~~

Commas separate fields; newlines end records. However, real data may contain the delimiter:

~~~csv
id,name,comment
1,Linh,"Hello, team"
~~~

The comma in `"Hello, team"` belongs to the field content because the entire field is quoted.

If a value contains a quote:

~~~csv
id,comment
1,"She said ""Hello"""
~~~

Two consecutive quotes represent a single quote inside the value. If a field contains a newline, quotes wrap the entire field:

~~~csv
id,comment
1,"First line
Second line"
~~~

The newline in the middle of the field does not end the record. The parser must know it is inside a quoted field.

In YAML, structure is not split into columns by delimiters like CSV. Colons create mapping entries, hyphens introduce sequence items, and commas separate elements in flow collections. Quoting and block scalars help YAML distinguish syntax from text content.

## 2. CSV does not have a single dialect

CSV is commonly understood as Comma-Separated Values, yet in practice many variants exist. A file exported according to a locale may use semicolons; another system may use tabs or pipes.

A CSV dialect must define:

| Component | Example | Meaning |
|---|---|---|
| Column separator | `,`, `;`, tab, `|` | Separates fields within a record |
| Quote character | `"` | Encloses fields containing delimiters, quotes, or newlines |
| Quote escaping | `""` or dedicated escape char | Represents quotes inside a field |
| Record separator | CRLF or LF | Terminates a record |
| Header | Present or absent | Whether the first row holds column names or data |
| Null marker | Blank, `\N`, other sentinel | Distinguishes null from empty string if required by contract |
| Character encoding | UTF-8, UTF-8 BOM, other encoding | Decodes bytes into characters |

Do not guess the dialect from the `.csv` extension. Confirm with the producer or integration documentation. If delimiters, quotes, or null markers differ between sides, the same byte stream can be interpreted as different values.

## 3. Common quoting rules in CSV

Under common RFC 4180-style CSV rules, a field must be quoted when it contains a delimiter, quote, or newline character. When a field is quoted with `"`, an inner quote is escaped by doubling it:

~~~csv
id,description
1,"A value, with comma"
2,"He said ""ready"""
3,"Line one
Line two"
~~~

Values after parsing:

| id | description |
|---|---|
| 1 | `A value, with comma` |
| 2 | `He said "ready"` |
| 3 | Two lines of text: `Line one` and `Line two` |

Quotes are file syntax, not characters belonging to the parsed value. A writer may quote all fields or only fields that need it; two byte-different outputs can still represent the same data.

Do not strip quotes manually with replace. Only a CSV parser knows which quotes are syntax and which were escaped as data.

## 4. Distinguishing a record from a physical line

In CSV, one record does not necessarily occupy one physical line. If a field is quoted and contains CR or LF, the parser must keep reading until the closing quote.

~~~csv
ticket_id,subject,details
T-01,Login issue,"User cannot sign in.
Error appears after password submission."
T-02,Export,"CSV output contains ""unexpected"" columns."
~~~

This file has two data records, yet record T-01 spans two physical lines. If code uses `BufferedReader.readLine()` and parses each line independently, the first record will be split in two.

Do not count physical file lines to deduce the number of records. Let the CSV parser manage quote state and record boundaries.

## 5. Why should you not split CSV manually?

The following approach is unsafe:

~~~java
String[] rows = csv.split("\\n");

for (String row : rows) {
    String[] columns = row.split(",");
}
~~~

It fails on:
- Fields with commas inside quotes.
- Fields with newlines inside quotes.
- Quotes escaped by doubling.
- Semicolon or tab delimiters.
- Records ending with CRLF.
- Empty fields at the end of a record.
- Data with whitespace or Unicode characters.
- Dialect-specific blank line or comment rules.

Example:

~~~csv
id,name,notes
1,Linh,"likes tea, coffee"
2,Minh,"first line
second line"
~~~

`split(",")` produces the wrong column count on record 1; `split("\\n")` breaks record 2 into two parts. Use a CSV-aware parser instead of writing custom string-splitting logic.

## 6. Using Jackson's CsvMapper and CsvSchema

Jackson has the `jackson-dataformat-csv` module. `CsvMapper` provides databinding for CSV; `CsvSchema` describes columns, order, headers, and dialect.

Maven:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-csv</artifactId>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-csv")
}
~~~

Manage the module version alongside Jackson Core and Databind using a BOM or dependency management.

Example DTO:

~~~java
public record ContactRow(
    String id,
    String name,
    String notes
) {}
~~~

Create a schema with header:

~~~java
CsvMapper csvMapper = new CsvMapper();

CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("name")
    .addColumn("notes")
    .build()
    .withHeader();
~~~

Reading:

~~~java
List<ContactRow> contacts = csvMapper
    .readerFor(ContactRow.class)
    .with(schema)
    .<ContactRow>readValues(csv)
    .readAll();
~~~

The schema specifies column names and header. Verify column names and strict header policies appropriate for your contract. If reading by fixed positions without a header is required, use a schema without `withHeader()` and declare column order explicitly.

`readAll()` builds the entire list in memory. For large files, use `MappingIterator` and process one record at a time to avoid holding all data simultaneously.

## 7. Configuring delimiters other than comma

If a file uses semicolons:

~~~csv
id;name;notes
1;Linh;"Hello; team"
~~~

Declare the delimiter in the schema:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("name")
    .addColumn("notes")
    .setColumnSeparator(';')
    .build()
    .withHeader();
~~~

If the producer uses tabs:

~~~java
.setColumnSeparator('\t')
~~~

For pipe characters:

~~~java
.setColumnSeparator('|')
~~~

The same schema must be used consistently when reading and writing. Do not let the parser read with semicolons while the writer emits commas unless the contract permits dialect changes.

## 8. Configuring quoting and escaping

The most common quote character is the double quote. It can be declared explicitly:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("comment")
    .setColumnSeparator(',')
    .setQuoteChar('"')
    .build()
    .withHeader();
~~~

Under common CSV conventions, a quote inside a quoted field is represented as two consecutive quotes:

~~~csv
id,comment
1,"He said ""OK"""
~~~

Some systems use a dedicated escape character, such as a backslash. Jackson CSV allows configuring the escape char in versions supporting the corresponding API:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("comment")
    .setQuoteChar('"')
    .setEscapeChar('\\')
    .build()
    .withHeader();
~~~

Only set a dedicated escape char when the producer actually uses that dialect. Backslash escaping is not automatically equivalent to quote doubling. Both sides must agree on how inner quotes are written and read.

Do not enable an arbitrary escape convention just to fix one sample file. First determine whether the file was produced by Excel, a database export, a partner system, or a specific CSV library.

## 9. Formatting record separators

CSV commonly uses CRLF (`\r\n`) or LF (`\n`) as the record separator. Determine the target system's convention, especially when files are imported by legacy tools or run across multiple operating systems.

Jackson CSV allows configuring the line separator in the schema in versions providing that API:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("name")
    .setLineSeparator("\r\n")
    .build()
    .withHeader();
~~~

The record separator does not alter how newlines inside quoted fields are interpreted. The parser must distinguish a newline terminating a record from a newline belonging to a field's value.

When reading, use a parser supporting the producer's dialect rather than normalizing CRLF/LF manually before parsing. Replacing newlines in raw text can alter multiline field content.

## 10. Reading multiline fields with CsvMapper

Example file:

~~~csv
id,title,description
1,Welcome,"First line
Second line
Third line"
2,Notice,"A short description"
~~~

DTO:

~~~java
public record ArticleRow(
    int id,
    String title,
    String description
) {}
~~~

Reading with MappingIterator:

~~~java
try (MappingIterator<ArticleRow> iterator = csvMapper
        .readerFor(ArticleRow.class)
        .with(schema)
        .readValues(inputStream)) {

    while (iterator.hasNextValue()) {
        ArticleRow row = iterator.nextValue();
        process(row);
    }
}
~~~

CsvMapper tracks quote state while reading. Newlines in description do not end the record because the field remains in the quoted state.

Close MappingIterator after reading to release the parser and underlying resources per Jackson's lifecycle. If the input is a caller-owned stream, clearly define who is responsible for closing the stream.

## 11. Writing CSV with delimiters and newlines inside fields

When writing CSV, do not join fields manually with commas. Let CsvMapper quote and escape according to the schema:

~~~java
List<ContactRow> rows = List.of(
    new ContactRow("1", "Linh", "Hello, team"),
    new ContactRow("2", "Minh", "First line\nSecond line"),
    new ContactRow("3", "An", "He said \"ready\"")
);

String csv = csvMapper.writer(schema)
    .writeValueAsString(rows);
~~~

With quote char `"`, an equivalent result may be:

~~~csv
id,name,notes
1,Linh,"Hello, team"
2,Minh,"First line
Second line"
3,An,"He said ""ready"""
~~~

The writer handles fields with delimiters, quotes, or newlines per schema configuration. Exact quoting behavior can vary across writers and libraries, yet when parsed back under the same dialect, field values must be restored accurately. If a consumer requires quoting all fields or has specific rules, test output with that consumer directly.

## 12. Headers and column order

CSV can have a header:

~~~csv
id,name,email
1,Linh,linh@example.test
~~~

Or no header:

~~~csv
1,Linh,linh@example.test
~~~

When a header is present, the schema and parser must agree on how the header is recognized. For header-driven imports, check column names and required columns. If there is no header, column order is a crucial part of the contract.

Headerless schema:

~~~java
CsvSchema schema = CsvSchema.builder()
    .addColumn("id")
    .addColumn("name")
    .addColumn("email")
    .build();
~~~

When the producer changes column order while keeping the header, the parser may need to be configured to reorder by header name if the contract permits. If the consumer relies on column position, reject headers in the wrong order rather than silently mis-mapping data.

Headers must also be checked for duplicate names. Two columns both named `email` can create ambiguous binding. Do not rely on the parser arbitrarily picking the first or last column.

## 13. Empty fields, null, and whitespace

CSV has no uniform null representation across all dialects. The following cases may carry different meanings:

~~~csv
id,name,note
1,Linh,
2,Minh,""
3,An," "
~~~

Depending on the parser and contract:
- An unquoted empty field may map to an empty string or null.
- `""` is a quoted empty string.
- `" "` is a string containing a single space.
- A sentinel such as `\N` may be agreed upon as null.

Do not automatically trim every field. Leading/trailing whitespace can be valid data. If trimming is needed, apply it per property policy after parsing.

If null must be distinguished from empty strings, define an explicit null marker in the dialect and configure the schema accordingly, such as `setNullValue("\\N")` if supported by your API/version. Test both writing and reading so the sentinel is not confused with real text values.

## 14. Unicode characters and UTF-8 BOM

CSV is usually exchanged as bytes. Know whether a file uses UTF-8 or another encoding. If bytes are read using the machine's default charset, the same file can decode differently across environments.

Prefer specifying the charset explicitly:

~~~java
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // Pass Reader to CsvMapper using the appropriate API.
}
~~~

Some UTF-8 files are exported with a leading BOM. A BOM can cause the first column's name to be read with a prepended BOM character, breaking header matching. Handle the BOM at the byte/character boundary per contract before parsing CSV. Do not strip U+FEFF characters everywhere in the data because they can be genuine content elsewhere.

Test with accented Vietnamese names, emoji, and non-ASCII characters to ensure encoding is handled correctly end to end.

## 15. CSV is not a format for representing nested objects

CSV is a tabular format. It has no nested objects or arrays like JSON/YAML. If a DTO has an address object or a List of items, decide how to map them to columns.

Flattening example:

~~~csv
order_id,customer_id,customer_name,item_count
ORD-100,CUS-17,Linh,2
~~~

Or a column containing a JSON string under a dedicated contract:

~~~csv
order_id,metadata
ORD-100,"{""source"":""mobile"",""priority"":true}"
~~~

In the second case, the CSV parser only strips the outer quoting layer. The application must parse the metadata content as JSON in a subsequent step. CSV quoting and JSON escaping are two distinct syntax layers.

Do not stuff a collection into a comma-separated string if element values can also contain commas and there is no clear escaping convention. Flatten into multiple columns/rows or use a structured format like JSON/YAML if nested data is a core requirement.

## 16. YAML uses indicators and indentation instead of column delimiters

YAML is not CSV. Mappings typically use a colon after the key; sequences use hyphens; flow collections use square/curly brackets and commas.

Block style:

~~~yaml
name: Linh
active: true
tags:
  - java
  - jackson
address:
  city: Hanoi
  country: VN
~~~

Flow style:

~~~yaml
user: {name: Linh, active: true}
tags: [java, jackson]
~~~

In YAML, colons separate keys and values in block mappings when in a valid indicator position. Commas separate elements in flow collections. Hash marks start comments when appearing in valid positions. Structure also depends on indentation.

Do not split YAML by commas, colons, or newlines. A colon can appear inside a quoted scalar; newlines can belong to block scalars; indentation determines parent/child relationships. Use a YAML parser to understand structure.

## 17. When should YAML scalars be quoted?

YAML has plain scalars, single-quoted scalars, and double-quoted scalars. If content has characters easily mistaken for indicators or values resembling booleans/numbers/null, quoting makes clear that it is text.

~~~yaml
message: "Status: ready"
label: "yes"
code: "00123"
literal_hash: "name # internal"
single_quote: 'It''s valid'
escaped_text: "Line one\nLine two"
~~~

In single-quoted scalars, an inner single quote is written as two single quotes. In double-quoted scalars, backslash escapes apply, such as `\n`, `\t`, or Unicode escapes.

Plain scalars are convenient for simple values, but strings like `true`, `null`, `00123`, or content containing `: ` and ` #` may be interpreted by the parser according to YAML rules instead of as plain strings. Implicit typing rules can vary by YAML version and parser backend; if guaranteeing a string type is required, quote explicitly.

## 18. Multiline fields in YAML: literal block scalar

Use the `|` indicator to preserve line breaks in content:

~~~yaml
description: |
  First line
  Second line
  Third line
~~~

The scalar value contains the lines of text with line breaks preserved. This is appropriate for multi-paragraph descriptions, email templates, scripts, structured line notes, or content needing exact line breaks when parsed.

YAML strips the block's indentation from the value. Content lines must be indented deeper than the key's position. If indentation is inconsistent, the parser may report an error or misinterpret the structure.

By default, `|` uses clip chomping: retaining a single trailing newline at the end of the scalar. To control trailing newlines, use a chomping indicator.

## 19. Chomping indicators: `|-`, `|`, and `|+`

Chomping decides how trailing newlines and blank lines at the end of a block scalar are handled.

| Syntax | Meaning |
|---|---|
| `|-` | Strip: removes the trailing newline and trailing blank lines |
| `|` with default clip | Keeps one trailing newline |
| `|+` | Keep: preserves the trailing newline and all trailing blank lines |

Strip example:

~~~yaml
script: |-
  echo one
  echo two
~~~

The value ends immediately after `echo two`, with no trailing newline.

Clip example:

~~~yaml
script: |
  echo one
  echo two
~~~

The value has one trailing newline.

Keep example:

~~~yaml
notes: |+
  first paragraph

  second paragraph


~~~

Trailing blank lines are retained per keep rules. Chomping matters when a scalar is a script, file fragment, or content compared byte-by-byte.

If consumers only display text, trailing newline differences may not matter. If the scalar is written to a file or passed to an execution tool, specify the exact newline rule.

## 20. Folded block scalar using `>` to fold lines

The `>` indicator creates a folded scalar. Ordinary line breaks between consecutive lines become spaces, while blank lines typically preserve paragraph breaks.

~~~yaml
description: >
  This is a long description
  that is written across several
  source lines but becomes one
  folded paragraph.
~~~

The parsed value is roughly equivalent to a single-line paragraph with spaces between segments. This is a good choice for long prose wrapped across lines in YAML for readability without turning line breaks into content.

Folded style can be combined with chomping:

~~~yaml
summary: >-
  A paragraph that is folded
  and has no final newline.
~~~

Use `>-` when no trailing newline is wanted. Use `>+` if trailing blank lines must be preserved. Do not use folded style for content where every line break is significant, such as scripts or line-delimited lists; use literal style `|` instead.

## 21. Specifying indentation for block scalars

YAML normally determines block scalar indentation from the first content line. An indentation indicator can be specified explicitly when content starts with blank lines or needs strict control:

~~~yaml
snippet: |2-
    first line
    second line
~~~

The digit `2` specifies the content indentation relative to the key's indentation; the `-` is strip chomping. Exact syntax must follow YAML indentation rules and key positioning.

Do not use tabs to indent YAML structure. YAML requires spaces for indentation. Tabs may appear inside quoted/block content under appropriate rules, but should not be used for mapping or sequence indentation.

## 22. Using YAMLMapper to read and write YAML

Jackson provides the `jackson-dataformat-yaml` module with `YAMLMapper`:

~~~xml
<dependency>
    <groupId>com.fasterxml.jackson.dataformat</groupId>
    <artifactId>jackson-dataformat-yaml</artifactId>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("com.fasterxml.jackson.dataformat:jackson-dataformat-yaml")
}
~~~

Example DTO:

~~~java
public record AppConfig(
    String name,
    String description,
    List<String> tags
) {}
~~~

Reading YAML:

~~~java
YAMLMapper yamlMapper = new YAMLMapper();

AppConfig config = yamlMapper.readValue(yaml, AppConfig.class);
~~~

Writing YAML:

~~~java
String output = yamlMapper.writeValueAsString(config);
~~~

The YAML module uses its backend parser to handle indicators, quoting, indentation, and block scalars. There is no need to manually strip quotes or join lines before calling the mapper.

YAMLMapper still uses Jackson Databind, so annotations such as `@JsonProperty`, `@JsonAlias`, `@JsonIgnore`, and custom modules apply as configured. However, writing YAML does not necessarily preserve the original document's quote style or block style; Jackson converts data by model, rather than acting as a verbatim source-preserving editor.

## 23. Using block scalars in DTOs

Suppose we have YAML:

~~~yaml
name: deployment-guide
description: |
  Step one: prepare the environment.
  Step two: deploy the service.
  Step three: verify the result.
tags:
  - release
  - operations
~~~

DTO:

~~~java
public record GuideConfig(
    String name,
    String description,
    List<String> tags
) {}
~~~

Reading:

~~~java
GuideConfig config =
    yamlMapper.readValue(yaml, GuideConfig.class);
~~~

The description property receives a String containing line breaks. The application does not need to know whether the source used `|` or another scalar form if the parsed semantic value is the same.

When writing the object back to YAML, the writer may pick a different scalar style. If the contract requires literal blocks for human editing, configure the generator appropriately for your version or use a dedicated YAML formatting step; do not assume Databind round-trips preserve `|`, `>`, and chomping indicators.

## 24. Special delimiters in YAML

Certain characters carry syntactic meaning depending on position:

- `:` separates key/value in block mappings when followed by appropriate whitespace.
- `-` introduces a sequence item in block style.
- `,` separates items in flow sequences or flow mappings.
- `[` and `]` enclose flow sequences.
- `{` and `}` enclose flow mappings.
- `#` starts a comment in an appropriate syntactic position.
- `&`, `*`, and `!` relate to anchors, aliases, and tags.
- `|` and `>` start block scalars.
- `---` and `...` are document markers.

Example of values containing colons or hash marks:

~~~yaml
url: "https://example.test/path"
message: "Result: ready # not a comment"
plain_message: Result is ready
~~~

If a plain scalar contains sequences like `: ` or ` #` where the parser sees them as indicators, quote it to avoid ambiguity. For user-supplied data, let the YAML serializer/parser handle escaping; do not manually add/remove quotes with string manipulation.

## 25. CSV and YAML handle multiline differently

| Need | CSV | YAML |
|---|---|---|
| Separating fields | Delimiter such as comma/semicolon/tab | Mapping key/value and collection syntax |
| Values containing delimiters | Quote the entire field | Quote scalar if characters cause ambiguity |
| Quotes inside values | Usually doubled quotes or dialect-specific escape | Single quotes doubled; double quotes use backslash escapes |
| Multiline fields | Quote field; inner newlines are data | Block scalars `|` or `>` |
| Nested structures | No native objects/arrays | Supports nested mappings/sequences |
| Headers | May have a header row | No general tabular header concept |
| Record boundary | Newlines outside quoted fields | Indentation and document structure |

Do not apply CSV rules to YAML. A comma in a YAML flow sequence acts as an element separator, whereas a comma inside a plain scalar in a block context can simply be content. Newlines inside a CSV quoted field do not end the record, whereas newlines in a YAML block scalar are part of the value according to chomping/folding rules.

## 26. Null and empty in CSV/YAML

CSV typically needs a custom convention to distinguish null and empty strings. YAML has explicit null values:

~~~yaml
nickname: null
note: ""
description: |
~~~

These cases are not identical:
- `nickname: null` is an explicit null.
- `note: ""` is an empty string.
- `description: |` with an empty block can produce an empty scalar or newline content depending on chomping and exact structure.
- An omitted property is missing.

In CSV, a blank field may be interpreted as null or an empty string depending on parser/schema. If both must be preserved, define a clear null marker such as `\N` and test with real data.

Do not use the string `"null"` as a null marker if users might enter the word "null" as a valid value, unless the contract defines how to tell them apart.

## 27. Error handling and dialect validation

A file can fail due to syntax or contract violations:
- CSV quoting error: opening quote without a closing quote.
- CSV wrong column count: record has more or fewer fields than the schema.
- CSV missing or duplicate header.
- CSV multiline field improperly quoted.
- YAML invalid indentation.
- YAML scalar unexpectedly resolved as boolean/number/null.
- YAML block scalar using wrong indentation or chomping.
- Data parses yet violates type or business constraints.

Separate three levels:
1. Parse: does the file follow CSV/YAML syntax per parser and dialect?
2. Binding: can columns/keys map into Java types?
3. Validation: do values satisfy business rules?

Error messages should point to the record/field or YAML path when possible. Do not return raw stack traces or sensitive file contents to senders.

## 28. Testing CSV edge cases

A CSV test suite should cover delimiters, quotes, newlines, and empty data:

~~~csv
id,comment
1,"Contains, comma"
2,"Contains ""quoted"" text"
3,"First line
Second line"
4,
5,""
6," leading and trailing "
~~~

Values to verify after parsing:
- Field 1 retains the inner comma.
- Field 2 contains single quotes inside the value.
- Field 3 retains the newline.
- Field 4 follows the null/empty policy.
- Field 5 is an empty string if specified by the dialect.
- Field 6 retains whitespace if no trimming step is applied.

Add tests for semicolon/tab delimiters, CRLF/LF record separators, UTF-8 with/without BOM, reordered headers, duplicate headers, blank trailing fields, unclosed quotes, rows with wrong column counts, and Unicode data.

## 29. Testing YAML quoted and multiline scalars

Fixture:

~~~yaml
title: "Status: ready"
plain_code: "00123"
single_quote: 'It''s a valid scalar'
double_quote: "line one\nline two"
literal: |-
  first line
  second line
folded: >-
  a long paragraph
  continued on the next source line
~~~

Tests should assert Java values after parsing:
- title retains the colon.
- plain_code remains a String, not converted to a number.
- single_quote contains one single quote.
- double_quote has a newline decoded from the escape.
- literal retains line breaks and has no trailing newline due to `|-`.
- folded has spaces between regular lines and no trailing newline due to `>-`.

When comparing YAML outputs, prefer checking semantic values via DTO/JsonNode rather than requiring the writer to preserve original quote styles or indentation, unless formatting is an explicit requirement.

## 30. Choosing the right parser and reading approach

| Situation | Approach |
|---|---|
| Small CSV, fixed schema | CsvMapper with explicit CsvSchema |
| CSV with quoted multiline fields | CsvMapper or standard CSV parser, no manual line splitting |
| Very large CSV | MappingIterator or streaming to process per record |
| CSV delimiter/header varies by source | Identify dialect first, create matching schema |
| Config YAML with nested objects | YAMLMapper binding into DTOs |
| YAML with multiline prose/scripts | Use block scalars `|` or `>` |
| YAML with special scalar forms | Quote explicitly and check types after parsing |
| JSON/YAML with dynamic payloads | Retain subtrees using an appropriate tree model |
| Verbatim formatting preservation needed | Use dedicated format/text-processing tools instead of databind alone |

## 31. Safe integration workflow

When receiving a CSV or YAML file from another system:
1. Verify encoding and file/request byte limits.
2. Identify the exact format and dialect.
3. For CSV, align delimiter, quotes, escaping, line separator, header, and null marker.
4. For YAML, verify indentation, scalar styles, document markers, and parser version.
5. Use CsvMapper/CsvSchema or YAMLMapper instead of manual string splitting.
6. Read quoted multiline fields as part of the record/scalar.
7. Map into DTOs with explicit data types.
8. Distinguish missing, null, empty string, and whitespace.
9. Validate column counts, header names, required fields, and collection limits.
10. Test delimiters, quotes, newlines, Unicode, BOM, and empty data.
11. For large files, use streaming and cap record counts.
12. Write outputs using a writer with the dialect expected by the consumer.

## Conclusion

Delimiters, quoting, and newlines are part of the wire format. In CSV, delimiters separate fields, quotes protect delimiters/quotes/newlines inside values, and a single record can span multiple physical lines. In YAML, structure relies on indicators and indentation; quoted scalars prevent ambiguity, while block scalars `|` preserve line breaks and `>` fold lines into prose.

Use `CsvMapper` with `CsvSchema` to define the CSV dialect and `YAMLMapper` to read/write YAML. Never split CSV manually by commas or newlines, never strip quotes with replace, and never assume YAML block styles survive round-trips. Clearly define encoding, null semantics, headers, delimiters, and multiline rules; then test using fixtures with commas, quotes, newlines, whitespace, and Unicode to ensure data is restored accurately.
