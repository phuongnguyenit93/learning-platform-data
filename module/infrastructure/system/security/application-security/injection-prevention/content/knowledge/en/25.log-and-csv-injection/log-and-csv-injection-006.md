# Spreadsheet formula prefix

## Learning Objectives

After this lesson, you can:

- Explain **spreadsheet formula injection** or **CSV formula injection**: text data becoming a formula when imported into a spreadsheet application.
- Recognize prefixes commonly requiring review: `=`, `+`, `-`, `@`; plus tabs, CR/LF, whitespace, and Unicode characters that can affect how importers interpret data.
- Distinguish **CSV quoting/escaping**, which protects column/row structure, from **formula neutralization or XLSX typed string cells**, which keep text as text.
- Explain why prepending `'`, tabs, or spaces does not provide identical guarantees across Excel, LibreOffice, Google Sheets, and all import modes.
- Design exporters with **per-column schemas**, verify data sources and authorization, and separate text, numbers, identifiers, and developer-defined formulas.
- Apply CSV writers, explicit XLSX string cells, validation, and regression tests using JavaScript, Python, and Java examples.
- Detect risks when data from logs, databases, partners, or AI enters files opened by spreadsheets.

This lesson belongs to the **Log and CSV injection** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module examines injection where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Here, the **spreadsheet formula parser** is the primary sink, with the CSV/TSV parser as an earlier layer.

## 1. A text string can become a formula

Example customer report:

~~~csv
customerId,displayName,notes
u_101,An,Khách hàng mới
u_102,=1+2,Đã phản hồi
~~~

To the backend, `=1+2` may be a customer's **literal name**. Yet a spreadsheet app with automatic formula detection may display `3` after opening the CSV, instead of the literal text `=1+2`.

~~~text
Backend stores:
  displayName = "=1+2" (string)

Importer may interpret:
  cell type = FORMULA
  expression = 1+2

Goal:
  cell type = TEXT/STRING
  value = "=1+2"
~~~

The formula `=1+2` is completely benign, used solely to observe **a change in interpretation**. Formulas with external side effects are unnecessary for basic testing.

## 2. Definition and trust boundary

**Spreadsheet formula injection** occurs when untrusted data is placed in a spreadsheet cell and interpreted as **formula source** instead of literal text. In a common flow:

~~~mermaid
flowchart TD
    U["HTTP input / DB / log / partner / AI"] --> D["Untrusted string"]
    D --> E["CSV / TSV / XLSX exporter"]
    E --> P["CSV parser / workbook loader"]
    P --> C{"How is cell type determined?"}
    C -->|"Explicit string or text policy"| T["Literal text"]
    C -->|"Auto-detect formula"| F["Formula engine"]
    F --> R["Result or behavior per engine/policy"]
~~~

The vulnerability is **second-order**: the app stores text safely via prepared SQL statements or JSON, then feeds it into a **second parser** on file export. Conditions and impact depend on the spreadsheet application, version, import options, privileges, warnings, and user actions.

A CSV read strictly by a programmatic data pipeline with no formula engine may not incur this exact risk; examine **who consumes the file**.

## 3. Prefixes to recognize

| Prefix/case | Illustrative benign data | Why it must be reviewed |
| --- | --- | --- |
| Equals `=` | `=1+2` | Standard formula opener |
| Plus `+` | `+1+2` | Some importers treat it as an expression |
| Minus `-` | `-1+2` | Can start an operation; also valid negative numbers |
| At `@` | `@SUM(1,2)` | Depends on grammar/application and input mode |
| Leading space | ` =1+2` | May be trimmed prior to type inference |
| Leading tab | `[TAB]=1+2` | May be skipped or split columns depending on dialect |
| CR/LF | `[CR][LF]=1+2` | Flawed CSV writers may create new rows/cells |
| Invisible/Unicode chars | Fullwidth equals, zero-width | Normalization can alter the leading character |

`[TAB]`, `[CR]`, and `[LF]` describe control characters, not literal strings written to files.

**Do not claim every spreadsheet evaluates all of these patterns.** They are **the set to evaluate and test**. In a numeric column, `-42` can be a legitimate negative number, not an attack.

## 4. CSV parser vs. spreadsheet formula engine

Multiple steps occur:

~~~text
String in DB
     ↓
CSV serializer: commas, quotes, newlines
     ↓
CSV reader: determines cell boundaries
     ↓
Spreadsheet importer: text/number/date/formula
     ↓
Formula engine: evaluates if cell is a formula
~~~

Two separate questions:

1. **Can data split incorrectly into new rows/columns?** Solved by a compliant CSV writer.
2. **Can a cell value be treated as a formula?** Solved by a text-cell policy or typed workbook cells.

A syntactically valid CSV file can still have cells auto-detected as formulas by spreadsheets.

## 5. CSV quoting does not turn a cell into Text type

Consider:

~~~csv
id,name
1,"An, Bình"
2,"=1+2"
3,"Có ""dấu nháy"""
~~~

The outer `"` characters are CSV syntax. Once the CSV parser reads the file, the cell value is `=1+2` — the surrounding quotes are not necessarily part of the data. If the program auto-detects formulas, the value can still become a formula.

Therefore **never treat wrapping `"=1+2"` in double quotes as a guarantee against formula injection**. It protects delimiters and quotes in CSV—an entirely different boundary.

## 6. String-concatenated CSV can create a new cell

A user note:

~~~text
Bình,=1+2
~~~

If the exporter concatenates manually:

~~~js
// UNSAFE for CSV structure.
const line = row.id + "," + row.notes + "\n";
~~~

the output becomes:

~~~csv
u_123,Bình,=1+2
~~~

The comma created an extra column, and the third column starts with `=` even though **the original note did not start with a formula**.

A proper CSV writer keeps the value inside one field:

~~~csv
u_123,"Bình,=1+2"
~~~

**Defense order:** secure cell boundaries with a writer, then protect formula interpretation on **every text cell**. Checking only the first character of raw notes misses CSV structural bugs.

## 7. CSV lacks universal typed cell metadata

CSV fundamentally holds textual rows and fields, with no mandatory metadata such as:

~~~text
column A: STRING
column B: STRING
column C: NUMBER
~~~

Applications opening or importing CSV may infer dates, numbers, formulas, or text. Behavior varies across:

- Excel on double-clicking CSV vs. Data → Import.
- Google Sheets on upload/import.
- LibreOffice Calc with import dialog options.
- Copy/paste from CSV into a spreadsheet.
- Re-exporting, saving as CSV, and reopening.

If strong cell-type control is needed for spreadsheet users, **XLSX with explicit STRING cells** is usually far easier to verify.

## 8. Threat model: data author differs from report viewer

~~~text
Customer edits displayName or notes
    ↓
Backend stores in DB
    ↓
Support staff exports multi-customer data
    ↓
Report opened in spreadsheet
    ↓
Customer input may be parsed as a formula
~~~

Privileges of the data author and the report opener can differ sharply. A string harmless in a web app takes on new meaning inside a spreadsheet.

Impacts may include:

- Distorted displayed values or calculations.
- Compromised report trustworthiness.
- Unexpected external links or interactions.
- In certain engines/options, access to other data or resources.

**Do not assume opening a CSV automatically executes OS code.** Sensitive or legacy features such as DDE may be restricted, require confirmation, or no longer be supported. Verify the exact version and environment.

## 9. Common untrusted data sources

- Customer names, product names, vendor names.
- Phone numbers, postal codes, order IDs.
- Comments, feedback, survey forms, ticket descriptions.
- Upload file metadata, filenames, webhook payloads.
- Request paths, user-agents, error messages recorded in logs.
- CRM data from databases or partners.
- Previously imported data from CSV/Excel.
- AI-generated text or document summaries.
- User-defined column names or dynamic header labels.

**"Data sits in the DB" is not proof of trust.** Its origin may still be external and reused in a different parser.

## 10. Whitespace, control characters, and trimming

A guard checking only `value[0] === "="` misses inputs like:

~~~text
[SPACE]=1+2
[TAB]=1+2
[CR][LF]=1+2
~~~

An importer or pipeline may trim, normalize, split columns/rows, or process multiline text. For fields **not requiring multiline**, rejecting **control characters** by schema is often sensible. For notes requiring newlines, use a proper CSV writer and test in the target importer.

Key questions:

1. Does the importer strip leading whitespace?
2. Is a tab treated as a TSV delimiter?
3. Are newlines inside quoted fields kept within one cell?
4. Is `trim` called before type inference or after the formula guard?
5. Is the file reimported and re-exported across tools?

## 11. Unicode normalization and zero-width characters

Data may contain characters visually similar to equals signs or invisible characters ahead of a formula. A Unicode transformation layer can change the leading character. For example, **fullwidth** forms can map to ASCII equivalents under compatibility normalization.

Principles:

- Specify explicitly where Unicode normalization is applied.
- If using NFKC in a **suspicion-detection step**, avoid silently altering stored raw text.
- Check right before the export sink, after defined transformations.
- Test zero-width characters, leading spaces, and Unicode variants.
- Never claim one regex covers every importer behavior.

When business rules require **preserving raw Unicode verbatim**, exporting typed XLSX string cells is usually cleaner than mutating text in CSV.

## 12. Two boundaries, two test groups

| Group | Property to preserve | Test |
| --- | --- | --- |
| CSV structure | Raw fields never create extra cells/rows | CSV writer → `csv.reader` round-trip |
| Formula safety | Text cells never become formulas | Spreadsheet importer, XLSX STRING type |
| Data fidelity | IDs, phones, Unicode preserved | Text values after import |
| Security policy | Users view only authorized data | Authorization/tenant tests |
| Resource limits | Input cannot generate huge files | Row/column/field-size quotas |

A CSV parser round-trip unit test cannot replace **formula engine** testing; a formula test cannot replace authorization testing.

## 13. Preferred solution for spreadsheet files: XLSX typed STRING

XLSX has structure describing **cell types**. A report can define:

~~~text
customerId  → STRING
displayName → STRING
orderCount  → NUMBER
amount      → NUMBER
~~~

If a customer's name is `=1+2`, the cell must be stored as **STRING**, not a formula. Developer-authored formulas, if needed by the application, belong in a separate API/code path and **never take source from user input**.

Important notes:

1. Libraries may provide `write_string`, `write_number`, `write_formula`, or equivalent APIs.
2. Generic `write` APIs may **infer types**, so verify documentation, version, and actual output.
3. Setting Excel number format `@` alone does not guarantee a formula cell turns into a string cell.
4. **Read back the written file** to verify cell types rather than checking only the input.
5. Keep text identifiers like `00123` or `+849...` as text rather than converting to numbers.

## 14. Python XlsxWriter: explicitly writing cell types

~~~python
import xlsxwriter

workbook = xlsxwriter.Workbook("customers.xlsx")
sheet = workbook.add_worksheet("Customers")

text_format = workbook.add_format({"num_format": "@"})

sheet.write_string(0, 0, "customerId", text_format)
sheet.write_string(0, 1, "displayName", text_format)
sheet.write_string(0, 2, "orderCount", text_format)

sheet.write_string(1, 0, "u_123", text_format)
sheet.write_string(1, 1, "=1+2", text_format)
sheet.write_number(1, 2, 12)

workbook.close()
~~~

Here:

- `write_string` preserves `=1+2` as text.
- `write_number` writes backend-validated numeric values.
- Never call `write_formula` with client/DB/AI-controlled data.
- `num_format: "@"` hints text formatting, yet the essential step remains the **explicit string writer**.
- Library version and output file behavior must be tested; do not generalize blindly across all XLSX libraries.

## 15. Java Apache POI: writing STRING instead of FORMULA

~~~java
import java.io.OutputStream;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

public void writeReport(OutputStream out, String rawUserText)
        throws Exception {

    try (Workbook workbook = new XSSFWorkbook()) {
        Sheet sheet = workbook.createSheet("Customers");

        Row header = sheet.createRow(0);
        header.createCell(0, CellType.STRING)
              .setCellValue("displayName");

        Row data = sheet.createRow(1);
        Cell valueCell = data.createCell(0, CellType.STRING);
        valueCell.setCellValue(rawUserText);

        // Do not call valueCell.setCellFormula(rawUserText).
        workbook.write(out);
    }
}
~~~

For the string `=1+2`, the goal is writing a workbook cell of type **STRING**, not **FORMULA**. If code uses an abstraction that auto-assigns types or an XLSX template containing formulas, trace the actual data flow rather than relying solely on the `setCellValue` name.

## 16. When CSV is unavoidable: protect two separate layers

CSV is reasonable when systems mandate it or downstream machine-to-machine consumers read it strictly as text. If humans **open it in spreadsheets**, ensure:

1. **CSV quoting** guarantees a raw field never spawns extra rows or columns.
2. **Text-cell formula policy** prevents text values from being parsed as formulas by the target importer.

Some workflows prepend an **apostrophe** `'` to text starting like a formula:

~~~text
Raw data:
  =1+2

CSV value with added text marker:
  '=1+2

CSV field after quoting:
  "'=1+2"
~~~

**Limitation:** Some importers treat an apostrophe as a text indicator, while others display it as a literal character or alter it on save/reopen. There is no uniform guarantee across all spreadsheet apps and import modes. For stronger assurance, **use XLSX explicit STRING cells**.

## 17. Apostrophe and CSV quotes are not the same

Three representations:

~~~text
Source business text:
  =1+2

Pure CSV quoting:
  "=1+2"

Text marker in value, then CSV quoting:
  "'=1+2"
~~~

Outer CSV `"` quotes are stripped by the parser when extracting fields. The `'` in the **cell value** is how some importers indicate literal text.

Do not:

- Claim `"=1+2"` is guaranteed to stay text in Excel.
- Claim `"'=1+2"` is guaranteed safe in every Google Sheets/LibreOffice/Excel setup.
- Store the marker inside source data solely for one export path.
- Automatically strip `'` on reimport if you cannot tell original data from an added marker.
- Skip testing when changing spreadsheet apps or versions.

## 18. Tabs/spaces are not a silver bullet

Some older workarounds prepend a tab, space, or newline before `=`:

~~~text
[TAB]=1+2
[SPACE]=1+2
~~~

However:

- **TSV** uses tab as its delimiter.
- Importers may trim spaces prior to type inference.
- Copy/paste may behave differently from File → Open.
- Unquoted newlines can create new rows.
- Markers can change meaning upon re-export.

Never rely on whitespace manipulation as your sole security mechanism. If a field does not need control characters, **schema validation can reject them**; if multiline is needed, use a CSV library and test text interpretation.

## 19. Schema-first: negative numbers differ from minus-prefixed text

Do not treat every `-` and `+` as an attack:

| Column | Data | Contract type | Export method |
| --- | --- | --- | --- |
| `balance` | `-19.5` | Number | Numeric cell |
| `orderCount` | `12` | Integer | Numeric cell |
| `displayName` | `-19.5` | Text | String cell |
| `phone` | `+849...` | Text | String cell |
| `postcode` | `00123` | Text | String cell |
| `invoiceId` | `+123` | Text | String cell |
| `notes` | `=1+2` | Text | String cell |

In CSV, numbers can be auto-converted by spreadsheets; in XLSX, emit typed numeric cells after backend validation. **Never allow users to pass a "number-computing formula" in place of a numeric value.**

CSV can also cause **dropped leading zeros**, rounded long IDs, or text coerced into dates: these are data-integrity issues caused by importer type guessing even without formulas.

## 20. Python `csv.writer`: preserving rows and columns

~~~python
import csv

rows = [
    ["customerId", "displayName", "notes"],
    ["u_123", "An, Bình", 'Có "dấu nháy"'],
    ["u_124", "=1+2", "Text giống công thức"],
]

with open(
    "customers.csv",
    "w",
    encoding="utf-8",
    newline=""
) as stream:
    writer = csv.writer(
        stream,
        dialect="excel",
        quoting=csv.QUOTE_ALL,
        lineterminator="\r\n",
    )
    writer.writerows(rows)
~~~

`csv.writer` keeps commas, quotes, and newlines inside the same field. Yet `=1+2` remains intact **and can still be recognized as a formula by a spreadsheet**. When exporting for staff to open in spreadsheets, add a text-cell policy or use XLSX.

Clearly separate **CSV parser safety** from **spreadsheet interpreter safety**.

## 21. JavaScript example: detecting text that may become a formula

An illustrative policy for **short text fields disallowing control characters**:

~~~js
const FORMULA_START = /^[=+\-@]/u;
const CONTROL = /[\u0000-\u001F\u007F]/u;

function validateText(value) {
  if (typeof value !== "string" ||
      value.length < 1 || value.length > 500 ||
      CONTROL.test(value)) {
    throw new Error("Invalid text field");
  }
  return value;
}

function looksFormulaLike(text) {
  // NFKC only for RISK DETECTION; never alter stored raw text.
  const probe = text.normalize("NFKC")
    .replace(/^[\p{White_Space}\u200B\u2060\uFEFF]*/u, "");

  return FORMULA_START.test(probe);
}

function csvSpreadsheetText(input) {
  const value = validateText(input);

  // Risk-reduction measure for tested importers only.
  // For strong guarantees: export XLSX string cells.
  return looksFormulaLike(value) ? "'" + value : value;
}

function csvQuoted(value) {
  return '"' + value.replace(/"/g, '""') + '"';
}
~~~

Order:

1. Schema validation rejects control characters and oversized input.
2. Detection checks prefixes after select whitespace/Unicode normalization.
3. Apostrophe is prepended **for export output**, without altering raw DB values.
4. CSV quoting runs **after generating the export value**.

**Mandatory caveat:** This Unicode/whitespace set does not cover every interpreter; apostrophes may show, hide, or disappear across save/reopen. This snippet is not a universal protection solution. When business needs require multiline text or byte-for-byte fidelity, choose another design and prefer typed XLSX.

## 22. JavaScript: per-column schema exporter

~~~js
function requireId(value) {
  if (typeof value !== "string" ||
      !/^u_[A-Za-z0-9_-]{1,48}$/u.test(value)) {
    throw new Error("Invalid ID");
  }
  return value;
}

function requireNumber(value) {
  if (typeof value !== "number" ||
      !Number.isFinite(value)) {
    throw new Error("Invalid numeric value");
  }
  return String(value);
}

function exportCustomersCsv(rows) {
  if (!Array.isArray(rows) || rows.length > 10_000) {
    throw new Error("Too many rows");
  }

  const table = [
    ["customerId", "displayName", "orderCount"]
  ];

  for (const row of rows) {
    table.push([
      requireId(row.customerId),
      csvSpreadsheetText(row.displayName),
      requireNumber(row.orderCount)
    ]);
  }

  return table.map(
    cols => cols.map(csvQuoted).join(",")
  ).join("\r\n") + "\r\n";
}
~~~

In production:

- Prefer a maintained CSV library over a hand-rolled writer.
- Header names should be fixed or derived from an explicit schema.
- Never coerce valid numbers into strings routed through the formula guard.
- Disallow exporting secret columns or cross-tenant data.
- For streaming reports, every row/cell must still pass through type policies.
- Downstream importers still require verification.

## 23. Python: a similar per-text-column policy

~~~python
import csv
import unicodedata

LEADS = ("=", "+", "-", "@")
LEADING_IGNORABLE = " \u00a0\u200b\u2060\ufeff"

def exported_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Expected text")
    if not 1 <= len(value) <= 500:
        raise ValueError("Invalid length")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise ValueError("Control character")

    probe = unicodedata.normalize("NFKC", value)
    probe = probe.lstrip(LEADING_IGNORABLE)

    return "'" + value if probe.startswith(LEADS) else value

with open(
    "customers.csv",
    "w",
    encoding="utf-8",
    newline=""
) as out:
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    writer.writerow(["customerId", "displayName"])
    writer.writerow(["u_123", exported_text("=1+2")])
~~~

This is an **illustrative policy**, not a security function proven across all spreadsheets. The JavaScript and Python examples do not even check identical sets of Unicode whitespace. Test the target importer and choose typed XLSX when reliable text preservation is needed.

## 24. CSV round-trip testing differs from formula testing

In Python:

~~~python
import csv
from io import StringIO

buffer = StringIO(newline="")
writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)

writer.writerow(["id", "name"])
writer.writerow(["u_123", 'An, "Bình"'])

buffer.seek(0)
rows = list(csv.reader(buffer))

assert rows == [
    ["id", "name"],
    ["u_123", 'An, "Bình"'],
]
~~~

This test proves **CSV row/field structure** is preserved; it does not prove `=1+2` will be treated as text by Excel, Sheets, or LibreOffice. To prove that, import into the real tool or verify typed string cells in XLSX.

## 25. Round-trip: a marker can change when saved again

A report may travel through:

~~~text
Database raw value
    ↓
CSV export with apostrophe marker
    ↓
User opens in spreadsheet
    ↓
Save As CSV
    ↓
Another system reimports
    ↓
Exported again
~~~

Depending on settings, the spreadsheet may display, preserve, strip, or alter the marker. If a re-exporter assumes text was already handled previously, formula prefixes can resurface.

Design:

- Store the raw business value as the canonical source of truth.
- Apply text-cell policy **on every export** into spreadsheets.
- Never automatically strip apostrophes on reimport if you cannot tell added markers from user-entered characters.
- Test export → import → save → reopen across target apps.
- If marker loss or alteration is unacceptable, **XLSX string typing** is usually preferable to CSV.

## 26. CSV dialects vary by locale and application

| Variant | Common delimiter | Considerations |
| --- | --- | --- |
| Standard CSV | Comma `,` | Data containing commas requires quoting |
| Locale CSV | Semicolon `;` | Semicolons can split cells |
| TSV | Tab | Tabs in text can create columns |
| Pipe-delimited | `|` | Escape according to chosen parser |

Do not try to fix formula injection merely by changing delimiters; the new cell can still start with `=`. For multiline fields, the CSV writer and importer must agree on row/quote semantics. If business fields do not need tab/CR/LF, rejecting them by schema reduces attack surface.

## 27. Header labels and dynamic columns are also spreadsheet cells

An API might let clients customize report labels:

~~~json
{
  "columns": [
    {"key": "displayName", "label": "=1+2"},
    {"key": "orderCount", "label": "Số đơn"}
  ]
}
~~~

Header cells are still **cells** in the spreadsheet file. If raw labels come from users, they must also be kept as text rather than exempted because "they're just headers."

Defenses:

1. Allow only field keys present in the **server schema**.
2. Source header labels from trusted literals or translation tables.
3. If labels are user-editable, treat them as untrusted text.
4. Apply the same policy to summary text, footers, notes, and custom report titles.
5. Disallow raw formula text in headers or formula-driven metadata outside a dedicated, controlled feature.

## 28. Log forging and CSV formula injection can chain together

In the **Log and CSV injection** chapter, distinguish three boundaries:

~~~text
HTTP user-agent / request path / displayName
      ↓
Structured log record
      ↓
Log export to CSV
      ↓
Spreadsheet import + formula engine
~~~

| Flaw | Parser/boundary | Preferred defense |
| --- | --- | --- |
| **Log injection/forging** | Text/control chars corrupt log structure, severity/timestamp | Structured logging, field schemas, newline handling |
| **CSV structure injection** | Delimiters/quotes/newlines create wrong cells/rows | Dialect-compliant CSV writer/quoting |
| **Spreadsheet formula injection** | Text cell value becomes a formula | Typed XLSX STRING or tested CSV text policy |

For example, a log field `userAgent` starting with `=1+2` is not inherently dangerous inside a JSON log. Risk emerges when operations staff exports CSV and opens it in a spreadsheet. Protect **each sink**, rather than filtering data only at log write time.

## 29. AI or partner data is not automatically trustworthy

Suppose an AI returns:

~~~json
{
  "customer": "An",
  "summary": "=1+2",
  "riskScore": 3
}
~~~

The JSON parser keeps `summary` as a string. If an exporter uses an API that infers formulas or exports CSV opened in formula-detecting mode, data gets elevated into another language.

- Keep `summary` as a text cell.
- Validate `riskScore` as numeric per schema.
- Never let a model supply raw Excel formulas executed under another user's privileges.
- Partner imports, webhooks, CMS content, and stored data must undergo the same policy.
- Where legitimate business formulas exist, formulas are defined by reviewed code/documents; untrusted parameters enter only as appropriately typed values.

Prompt injection and spreadsheet formula injection are separate classes, yet can chain within a single report-export workflow.

## 30. When files contain legitimate formulas

A financial spreadsheet may need formulas to sum totals:

~~~text
B2 = 100
B3 = 200
B4 = SUM(B2:B3)   (developer-placed formula)
~~~

You do not have to ban all formulas. Separate:

- **Trusted formulas**: developer-authored with fixed logic, reviewed, validated cell references, and scoped permissions.
- **User data**: text/numbers/IDs placed inside properly typed cells.
- **Workbook structure**: sheets, ranges, and formula templates managed by code.
- **No raw formula API** exposed to clients authorized only for data entry.

If a feature genuinely permits users to write formulas, that is an **intentional expression-execution capability** requiring its own threat model: engine choice, network/feature restrictions, permissions, workbook isolation, resource/time quotas, and mandatory testing.

## 31. JavaScript unit tests for the prefix detector

Using `node:test` with the functions from section 21:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("detects multiple prefixes", () => {
  for (const value of [
    "=1+2",
    "+1+2",
    "-1+2",
    "@SUM(1,2)",
    " =1+2",
    "\u200B=1+2",
    "\uFF1D1+2"
  ]) {
    assert.equal(looksFormulaLike(value), true);
  }
});

test("keeps ordinary text without markers", () => {
  assert.equal(csvSpreadsheetText("An"), "An");
  assert.equal(
    csvSpreadsheetText("Bình, Mai"),
    "Bình, Mai"
  );
});

test("rejects control characters and wrong types", () => {
  for (const value of [
    null, {}, [], 42, "An\nBình", "An\tBình"
  ]) {
    assert.throws(() => csvSpreadsheetText(value));
  }
});

test("CSV quotes commas and double quotes", () => {
  assert.equal(
    csvQuoted('An, "Bình"'),
    '"An, ""Bình"""'
  );
});
~~~

**Important:** Detector tests verify **code policy**, not that an apostrophe will be treated as text by a specific version of Excel or Sheets. Dedicated importer/browser/desktop tests are still needed.

## 32. Unit tests for CSV rows, columns, and round-trips

~~~js
test("keeps one column even when name has a comma", () => {
  const csv = exportCustomersCsv([{
    customerId: "u_123",
    displayName: "An, Bình",
    orderCount: 2
  }]);

  assert.match(csv, /"u_123","An, Bình","2"/);
});

test("marker is placed inside quoted field", () => {
  const csv = exportCustomersCsv([{
    customerId: "u_124",
    displayName: "=1+2",
    orderCount: 1
  }]);

  assert.ok(csv.includes("\"'=1+2\""));
});

test("enforces row limits, types, and quotas", () => {
  assert.throws(() => exportCustomersCsv("not-array"));
  assert.throws(() => exportCustomersCsv([{
    customerId: "u_125",
    displayName: "An",
    orderCount: "12"
  }]));
});
~~~

Regex checks on single lines are helpful, yet **cannot replace CSV parser round-trip tests**: for complex fields, parse the output back with an independent CSV library and assert row/column counts and expected data values.

If an exporter supports multiline text, add tests verifying `\r`/`\n` values are quoted properly; the example in this lesson **intentionally rejects controls** for short text columns.

## 33. Testing typed XLSX after writing to disk

A good regression test should:

~~~text
1. Export XLSX with displayName = "=1+2".
2. Read the workbook back using an XLSX reader library.
3. Verify:
   - cell type = STRING
   - cell value = "=1+2"
   - cell contains no formula source.
4. Open the file in the spreadsheet users actually run.
5. Verify the cell still renders literal text.
6. Save/reopen and check that no formula promotion occurs.
~~~

Also test:

- `+849...` (phone text).
- `00123` (code with leading zero).
- `-19.5` in text columns and numeric columns.
- Vietnamese Unicode.
- Equals-prefixed text with leading whitespace.
- Strings near maximum length.

**Do not inspect only the "Text" display format in the UI:** verify the **serialized cell type** in API tests, then test import behavior in the target app.

## 34. Integration testing in Excel, Sheets, and LibreOffice

Test plans must document the **actual environment**:

1. Application name and version, operating system.
2. Open method: double-click CSV, File → Open/Import, paste, or Google Sheets upload.
3. CSV delimiter: comma/semicolon/tab; quote char; line endings.
4. UTF-8 with/without BOM to ensure accented text reads cleanly.
5. Import options: auto-detecting numbers/dates/formulas vs. forcing a column to Text.
6. Prefixes `=`, `+`, `-`, `@`, and leading whitespace/control variants.
7. How apostrophe markers display and whether they persist across save-as/reopen.
8. Whether XLSX text cells remain text after load/save.
9. Absence of unexpected formula behavior or links.
10. Whether application warnings/security prompts changed after updates.

**No single test PASS applies universally** across all software. Test the **actual importer, version, and workflow** per organizational policy.

## 35. Formula prefix test matrix

| Input/case | Intended type | Expected result |
| --- | --- | --- |
| `=1+2` | Text | Not computed as 3 |
| `+1+2` | Text | Does not become a formula |
| `-1+2` | Text | Does not become a formula |
| `@SUM(1,2)` | Text | Preserved literally per import policy |
| ` =1+2` | Text | Not trimmed into a formula |
| `[TAB]=1+2` | Text/control | Rejected or protected per schema |
| `[CR][LF]=1+2` | Text/control | Does not create new rows/cells |
| `Bình,=1+2` | Text | Single CSV field if source is one value |
| `"=1+2"` | Quoted text | Not confused with CSV quoting |
| `'=1+2` | Text with real apostrophe | Original character not silently stripped |
| Fullwidth equals | Unicode text | Evaluated after transforms per policy |
| `00123` | ID/text | Preserves leading zeros |
| `+849...` | Phone/text | Preserves plus sign |
| `-19.5` | Numeric | Exported as typed negative number |
| `-19.5` | Text | Kept as text, not coerced to number |
| Vietnamese Unicode | Text | Accents preserved |
| Quotes/delimiters/newlines | CSV | Does not alter rows/columns |
| Header label starting with `=` | Text | Does not become a formula |
| Export → reimport | Text | Does not silently lose marker/type |
| Stored log/AI data | Text | Same policy applied as direct input |

Use **benign formulas** for testing rather than executing out-of-system actions or reading real data.

## 36. Controls that are insufficient on their own

| Control | Why insufficient |
| --- | --- |
| CSV-quoting all fields | Preserves only row/column boundaries |
| Blocking only leading `=` | Misses other prefixes and variants |
| Blocking every `-` | Breaks negative numbers, IDs, and valid text |
| Prepending a space | Importers can trim it |
| Prepending a tab | TSV treats it as a delimiter or importers handle differently |
| Prepending apostrophes untested | Display/import/round-trip differ |
| HTML escaping | Spreadsheets are not HTML parsers |
| URL percent-encoding | Not a typed text marker |
| SQL parameterization | Protects SQL sinks only, not CSV exports |
| Renaming `.csv` to `.txt` | Can still be imported into spreadsheets |
| Changing `Content-Type` alone | Assigns no cell types for CSV |
| Setting Text number format | Does not guarantee workbook cell is truly STRING |
| Trusting internal DB/AI/models | Still carries untrusted sources |
| One probe on one machine | Does not prove safety across all importers |

## 37. Export permissions and privacy

An exporter free of formula injection can still fail security if:

- User A exports tenant B's data.
- Reports include unnecessary secrets or tokens.
- Download links are guessable, never expire, or are shared publicly.
- Background workers export data without checking principal/role.
- Export files remain in temporary storage too long or get cached improperly.
- Logs record full sensitive contents of exported files.

Workflow:

1. Authenticate the requester.
2. Check user/tenant/resource/field permissions.
3. Minimize exported data to what is necessary.
4. Validate schemas and data types.
5. Serialize CSV/XLSX safely for the recipient.
6. Enforce access control, retention, and download lifecycles.
7. Redact PII/secrets in logs and telemetry.

**Formula injection prevention does not replace authorization or privacy controls.**

## 38. Quotas, resource limits, and exporter reliability

Beyond formula handling, bound:

- Maximum rows and columns.
- Field length, byte size, and total file size.
- Concurrent report count.
- Streaming CSV to avoid RAM exhaustion when supported.
- Per-column policies for newlines/control characters.
- Link lifetimes, temporary storage, and file access permissions.
- Timeouts, job cancellation, and per-user quotas.
- Never open files containing test inputs using high-privilege automation unnecessarily.
- Never log raw report data on errors.

When multiple export paths exist (HTTP download, email attachment, scheduled report), **the same text-cell policy** must apply consistently everywhere.

## 39. Code review workflow: source → spreadsheet sink

1. Identify **sources**: HTTP, DB, logs, imports, partners, AI.
2. Locate all **export sinks**: CSV/TSV writers, XLSX libraries, report services, email attachments.
3. Classify **column schemas**: text, number, date, ID, phone, generated formula.
4. Check CSV **delimiters/quotes/newlines** and whether writers concatenate raw strings.
5. Check prefixes `=`, `+`, `-`, `@` and leading whitespace/control/Unicode behavior per importer.
6. Verify CSV text policies or XLSX **explicit STRING** writers without auto formula inference.
7. Verify developer-defined formulas are isolated from client data.
8. Check encoding/normalization and transformation order.
9. Test target spreadsheet behavior, including reimport/re-export.
10. Verify export permissions, tenant isolation, download links, and quotas.
11. Write regression tests whenever libraries or target import apps change.
12. Record evidence of **cell types and displayed values**, not just CSV strings.

## 40. Common review mistakes

1. "Data passed validation so it cannot be a formula" — business validation does not preserve text typing in spreadsheets.
2. "CSV is quoted, so injection is impossible" — quoting does not dictate cell types.
3. "Blocking equals alone is enough" — other prefixes and import transformations exist.
4. "Negative numbers are attacks" — valid numeric fields must be written as numbers.
5. "Adding a single quote is always safe" — importers and round-trips differ.
6. "Just prepend a tab" — tabs can be delimiters or get trimmed.
7. "In XLSX files every string is automatically text" — writers can infer formulas.
8. "Changing format to TXT fixes it" — data can still be imported into spreadsheets.
9. "Data in logs is internal" — log fields can originate from external requests.
10. "AI generated the report" — AI output grants no authority to emit executable formulas.
11. "UTF-8 BOM blocks formulas" — BOM aids encoding detection, not formula neutralization.
12. "Fine in Excel means fine in Google Sheets" — engines and import modes differ.
13. "Handled on first export means subsequent exports don't need checks" — reimport/re-export can drop markers.
14. "Formula injection is XSS" — formula engines are not HTML parsers.
15. "No OS execution means zero risk" — corrupted figures and data integrity still matter.

## 41. Practice scenarios

**Scenario A — `DisplayName` equals `=1+2`.** User enters it in a form; staff opens the CSV.

*Analysis:* Data may be parsed as a formula. Use typed XLSX text cells or a CSV policy tested in the importer.

**Scenario B — `Notes` is `Bình,=1+2`.** Backend manually joins fields with commas.

*Analysis:* The comma creates a new column. First use a proper CSV writer, then enforce text typing on every cell.

**Scenario C — Blocking only `=`.** Input `+1+2` passes through.

*Analysis:* Account for multiple prefixes and target app settings; avoid a naive first-character check.

**Scenario D — Balance column `-19.5`.** A guard prepends an apostrophe.

*Analysis:* If the business type is numeric, export a numeric type rather than routing through the string formula guard.

**Scenario E — Phone `+849...`.** When CSV opens, the phone number gets reformatted.

*Analysis:* Phone numbers are text identifiers; export typed strings and test data fidelity.

**Scenario F — Apostrophe disappears after Save As CSV.** On next open, the formula triggers.

*Analysis:* CSV markers are unstable across round-trips. Test the real workflow and prefer XLSX typed text.

**Scenario G — AI summary `=1+2`.** App writes via an API that auto-detects formulas.

*Analysis:* AI output is untrusted text. Use an explicit string writer.

**Scenario H — Log export contains a formula-like user-agent.** Developer assumes structured logs suffice.

*Analysis:* Structured logs do not protect spreadsheet imports. Apply string-cell policy on export.

**Scenario I — User-editable header label.** First CSV row has column name `=1+2`.

*Analysis:* Headers are cells too; restrict labels or protect them as text.

**Scenario J — XLSX sets Text number format, yet cell holds a formula.** Developer assumed format sufficed.

*Analysis:* Check the serialized cell type. String APIs differ from formula APIs.

**Scenario K — CSV serves a machine-to-machine API.** Recipient parses raw strings and never opens spreadsheets.

*Analysis:* Formula engines may not exist in this flow. Define the consumer contract clearly; avoid mutating raw data unnecessarily, while applying appropriate policies if human spreadsheet downloads are added.

**Scenario L — Report contains another tenant's data.** File has valid cell types but broken access control.

*Analysis:* Authorization/privacy failure still exists, independent of formula injection.

## 42. End-of-lesson checklist

- [ ] Identified whether CSV/TSV/XLSX files are consumed by **spreadsheets or machine parsers**.
- [ ] Distinguished **CSV quoting** from **cell typing / formula prevention**.
- [ ] Reviewed `=`, `+`, `-`, `@` prefixes and importer-specific variants.
- [ ] Evaluated whitespace, tabs, CR/LF, Unicode normalization, and transformations.
- [ ] Never concatenated raw data into CSV rows with manual delimiters.
- [ ] CSV writer handles quotes, delimiters, and newlines per a consistent dialect.
- [ ] Text fields, numeric fields, and identifiers have distinct schemas.
- [ ] Phone numbers, ZIPs, and invoice IDs retain text typing without losing signs or leading zeros.
- [ ] For XLSX, used **explicit STRING writers** for untrusted text; never created formulas from strings.
- [ ] For CSV, formula neutralization and text markers are **tested on target importers**.
- [ ] Never treated apostrophes, tabs, or spaces as universal fixes.
- [ ] Never substituted HTML/URL/SQL encoding for cell typing.
- [ ] Headers/footers, metadata, logs, DBs, and AI content are also treated as text inputs.
- [ ] Business formulas are separated from raw data, code-managed, and reviewed.
- [ ] Unit tests cover delimiters, quotes, Unicode, controls, types, and quotas.
- [ ] CSV parser round-trip tests verify no extra cells/rows can be created.
- [ ] Tests verify XLSX stored cell types and real spreadsheets.
- [ ] Tests cover export → open → save → reimport → re-export.
- [ ] Tested on Excel, Google Sheets, LibreOffice, or the exact apps users run.
- [ ] Exports enforce user/tenant/resource/field authorization and data minimization.
- [ ] File downloads/storage, temporary files, and logs have access controls and retention.
- [ ] Bounded rows, columns, field length, file size, and runtime.
- [ ] Regression tests re-run whenever CSV/XLSX libraries, import modes, or spreadsheet versions change.

## 43. Takeaways

- **Spreadsheet formula prefixes** are characters causing **text** to be treated by spreadsheet software as **formulas**, notably `=`, and depending on the environment `+`, `-`, `@`, and leading-cell variants.
- **CSV quoting preserves row/column boundaries; it does not guarantee cells are text.** Two distinct parsers require two layers of defense.
- **Typed XLSX STRING cells** are easier to verify when users primarily open data in spreadsheets.
- Where CSV is unavoidable, combine a **proper CSV writer + formula neutralization / tested text import policy** per text column, understanding the limits of apostrophes, tabs, and round-trips.
- **Schema-first:** negative numbers are numbers when numeric; phone numbers, IDs, and notes must stay text when business rules require.
- **Databases, logs, partner data, and AI outputs** remain untrusted at the spreadsheet export sink, even if safe at earlier parsers.
- Tests must verify **CSV shape, cell types, target importers, reimport/re-export, resource limits, and report access permissions**.
