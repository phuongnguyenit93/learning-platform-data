# Export encoding: protecting data when exporting logs, CSV, and spreadsheets

> **Chapter:** Log and CSV injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Export encoding — applying encoding/escaping matched to the output format and the application that will open the file; specifically distinguishing CSV structure from spreadsheet formulas, handling untrusted logs, exporting Unicode data, enforcing access controls, and testing the open–save–reopen lifecycle.

## Learning Objectives

After this lesson, you can:

1. Explain why valid data in a database or log can become an **injection** when exported to CSV and opened in Excel, LibreOffice, or another spreadsheet application.
2. Distinguish **character encoding**, **CSV field quoting**, **spreadsheet formula neutralization**, **HTML/JSON encoding**, and **authorization**; knowing which boundary each mechanism protects.
3. Identify text values that spreadsheets may interpret as formulas, especially when starting with `=`, `+`, `-`, `@`, or leading control/whitespace characters.
4. Export CSV with standard libraries while preserving columns/rows across commas, quotes, newlines, and Unicode characters.
5. Design distinct policies for **machine-readable CSV** versus **CSV opened in spreadsheets**, avoiding blind "escaping" that corrupts data.
6. Implement exports in **Python `csv`**, TypeScript/Node.js, and choose **XLSX with explicitly typed text cells**.
7. Export logs safely without introducing **log forging**, CSV formula injection, or HTML injection in log viewers.
8. Build a test matrix from **raw values → file bytes → parser → spreadsheet → save/reopen**, alongside authorization, resource limits, and integrity controls.

## 1. Why does export encoding belong to injection prevention?

A data source can hold usernames, comments, ticket subjects, log messages, CSV imports, webhooks, or database contents. When a service exports those values, the system crosses **a new interpretation boundary**.

For example, data stored in the database is a string:

```text
=1+1
```

In a JSON API, that is merely a string of characters. In a CSV file opened by a spreadsheet app in auto-detect mode, the cell can be treated as a **formula** instead of text. That is the essence of **CSV/formula injection**.

Similarly:

- A log message containing newlines can make **line-based text logs** appear as multiple distinct events.
- An unescaped comment exported to HTML can become **markup/script**.
- A value placed inside JavaScript in a template can be interpreted as code.
- A CSV field containing a delimiter can shift column counts if exported without proper quoting.

**Export encoding is a context-dependent set of controls**, not a single function to "sanitize every string."

### 1.1. Data flow

```mermaid
flowchart TD
    A["Request / DB / webhook / logs"] --> B["Untrusted data at new sink"]
    B --> C["Schema + authorization + projection"]
    C --> D{"Export format"}
    D --> E["CSV: quoting + spreadsheet policy"]
    D --> F["XLSX: typed text/number/date cells"]
    D --> G["JSON/JSONL: standard serializer"]
    D --> H["HTML: output encoding/sanitization"]
    D --> I["PDF: text API or safe HTML renderer"]
    E --> J["Receiving app: CSV parser or spreadsheet"]
    F --> J
    G --> K["JSON parser/log pipeline"]
    H --> L["HTML/browser parser"]
    I --> M["PDF viewer/renderer"]
```

Each arrow enters a **different parser or execution engine** capable of changing the meaning of data. Protecting data only at the storage layer is not enough.

### 1.2. Distinct objectives

| Objective | Example | Defense |
|---|---|---|
| Preserve bytes/characters | Vietnamese names, emoji | Choose Unicode encoding (typically UTF-8), declare explicitly, test round-trip. |
| Preserve CSV structure | Fields with commas, quotes, newlines | Dialect-compliant CSV writer with proper quoting/escaping. |
| Prevent spreadsheet formulas | Text starting with `=`, `+`, `-`, `@` | Spreadsheet neutralization policy or explicitly typed XLSX text cells. |
| Prevent forged log lines | Log messages with CR/LF/controls | Structured logging; serialize one record per event. |
| Prevent HTML/JS execution | Text in web exports/previews | Contextual encoding, DOM text sinks; never concatenate code. |
| Prevent unauthorized disclosure | Export containing another tenant's data | Authentication, object authorization, permission-based projection. |
| Prevent DoS | Exporting millions of rows | Row/byte/time quotas, streaming/backpressure, and load limits. |

## 2. Distinguishing CSV escaping from CSV formula injection

**CSV (Comma-Separated Values)** represents records as cells separated by a delimiter such as a comma. RFC 4180-style rules wrap fields in double quotes and double internal `"` characters.

Example:

```csv
"customer","note"
"Mai","Hẹn lúc 14:00"
"Anh, Bình","Nói ""đã nhận"""
```

A library like `csv.writer` knows how to extract cells containing delimiters, quotes, or newlines. However, **CSV quoting protects only table structure**, not forcing spreadsheets to render cells as text.

Example file:

```csv
"name","note"
"Mai","=1+1"
```

When a spreadsheet imports CSV, double quotes are **file-format markers**, not quotes preserved inside the cell value. After parsing, the value still starts with `=` and can be recognized by a spreadsheet app as a formula.

**Conclusion:** complete protection for CSV opened by users in spreadsheets requires at least two distinct layers:

1. **CSV quoting** so row/column boundaries are preserved.
2. **Spreadsheet-safe cell policy** so text values are not interpreted as formulas.

### 2.1. Comparison table

| Technique | Protects commas/quotes/newlines in CSV? | Prevents formula interpretation? |
|---|---|---|
| Wrapping CSV fields in `"..."` properly | Yes | **No** guarantee. |
| Doubling `"` inside fields | Yes | **No** guarantee. |
| UTF-8 or BOM | Helps encoding accuracy; insufficient for structure | **No**. |
| HTML escaping (`&lt;`, `&quot;`) | Not CSV quoting | **No**. |
| URL encoding | Not CSV quoting | **No**. |
| Text prefix to neutralize formulas | Does not replace CSV quoting | Can reduce risk **per application**; must test. |
| XLSX explicit text-typed cells | Not applicable to CSV | Stronger control if library writes literal strings properly. |

Never say "we used a CSV library so CSV injection is solved": a CSV writer implements **CSV formatting**, not spreadsheet anti-formula policy.

## 3. Spreadsheet formulas and attack surface

Many spreadsheet programs share formula syntax. Formula cells typically begin with `=`; other leading characters such as `+`, `-`, `@` also appear in CSV/formula-injection threat models because certain apps or import flows can interpret them dangerously.

**Benign** test examples:

```text
=1+1
+1+1
-1+1
@SUM(1,1)
```

Do not infer that **every** spreadsheet application or version treats all four strings identically as formulas. They represent **the input group to test and neutralize per threat model**. Behavior depends on the spreadsheet, version, settings, locale, and how data is imported.

### 3.1. Sources that may contain risky leading data

- Customer or partner names from self-registration accounts.
- Product descriptions, ticket subjects, feedback, and free-text fields.
- Contact addresses, organization names, uploaded filenames.
- Log messages from request paths, user-agents, or event metadata.
- Comments in reports contributed by multiple parties.
- Data previously imported from CSV and later re-exported.

Never assume "values from the database" or "server-written logs" are trusted: **strings can originate from clients and pass through multiple layers**.

### 3.2. Prefixes do not always sit strictly at index 0

Some spreadsheets or import pipelines skip or specially handle **spaces, tabs, CR, LF, control characters, or invisible characters** at the start of a cell. Thus checking only `value[0]` can miss part of the threat model.

Test strings such as:

```text
[space]=1+1
[tab]=1+1
[CR]=1+1
[LF]=1+1
[zero-width]=1+1
```

The bracketed tokens above **describe characters to test**, not literal payloads. Do not assume all of them are trimmed or executed identically across every application. Policy must define which characters are permitted in data, which are rejected or escaped, and **test on target spreadsheets**.

### 3.3. What impact can formula injection have?

Impact depends on available features and security policies of the spreadsheet application, potentially including:

- Altering calculation results or displayed content.
- Creating misleading hyperlinks/prompts or directing viewers to external locations.
- In certain versions, formats, or settings, interacting with linking features, data connections, or extensions.
- Data disclosure or unintended actions **if** the spreadsheet and environment actually permit such paths.

Do not claim every formula injection leads to OS command execution, nor dismiss the risk as "just a cell showing 2." Evaluate the **capabilities of the receiving application** and the privilege level of whoever opens the file.

## 4. Different formats and clients require different policies

CSV **lacks cell-type metadata reliable enough to match XLSX**. When opened in a spreadsheet, the app may guess number/date/formula types; when read by a CSV parser in another program, every value can remain a string.

### 4.1. Machine-readable CSV

The goal is usually **preserving original values verbatim** per schema so partner systems can parse them. For instance, fields containing `=` must retain exact contents because partners need accurate values.

Altering content with a `'` prefix to guard spreadsheets would deliver **modified values** to downstream importers. Therefore:

- Use a standard CSV writer to preserve fields.
- Document the contract, column types, charset, delimiter, quoting, and newlines.
- Label the export as **machine-data**, making no safety claims if opened in spreadsheets with auto-type inference.
- If users might download the file and open it in Excel, provide a **separate spreadsheet export** or typed XLSX option.

### 4.2. Spreadsheet-intended CSV

The goal is protecting openers from text being interpreted as formulas. Because CSV lacks cell types, the application may need to:

- **Neutralize/escape risky text values** using a policy suited to target spreadsheets.
- Quote fields properly with a CSV library.
- Disclose that displayed/canonical values may differ if a prefix is used.
- Test open–save–reopen across Excel, LibreOffice, Google Sheets, or officially supported environments.
- Never place client-chosen formulas or formatting into cell sources.

Do not lump machine export APIs and spreadsheet downloads under one policy without disclosing potential data modifications.

### 4.3. XLSX instead of CSV when type control is needed

XLSX carries cell-type metadata. Values can be written **as literal strings** even when starting with `=`, provided the library and opening app honor recorded types.

This is usually cleaner than "prepending a character in CSV." However, also check:

- Does the library **auto-infer formulas** from strings when assigning values?
- Is the cell recorded with the true string type in the output file?
- Are there hyperlinks, external references, macros, or embedded objects outside policy?
- Test in the target spreadsheet app; never assume all XLSX writers behave identically.

### 4.4. JSON, HTML, and PDF

- **JSON/JSONL:** use standard serializers and proper content types; never concatenate JSON strings manually. JSON strings are data; when embedded into HTML/JavaScript, protect the **HTML/script contexts separately**.
- **HTML preview:** use HTML text/attribute encoding or DOM `textContent`; never assign raw log/CSV fields to `innerHTML`.
- **PDF:** pass text through text-capable PDF generation APIs or sanitized/encoded HTML renderers; PDF output itself does not make untrusted input safe inside an HTML template used to generate it.

This illustrates how the same value can enter **different interpreters/sinks**, requiring tailored controls at each.

## 5. Character encoding: UTF-8 is not an injection-prevention tool

**Character encoding** governs how Unicode maps to bytes, which differs from escaping characters that carry syntactic meaning in CSV, HTML, or formula engines.

### 5.1. Choose charsets explicitly

For modern CSV/JSON, UTF-8 is generally appropriate. When generating files:

- Keep source strings in validated Unicode form.
- Write bytes in UTF-8 and declare charset in metadata where appropriate.
- Avoid ad-hoc encoding conversions that drop characters.
- For multilingual import/export, test accented Vietnamese names, emoji, and non-ASCII characters.
- Use a **UTF-8 BOM** only if required for compatibility with target apps; a BOM does not neutralize formulas or protect CSV structure.

### 5.2. One character can have multiple representations

An accented name may exist in Unicode **composed** or **decomposed** forms. Canonicalization helps comparison and deduplication, yet:

- Never normalize silently on export if the contract requires preserving exact input.
- Never call Unicode normalization a general formula-injection defense.
- When the domain requires normalization, apply it at a defined boundary and then apply **per-sink output protection**.

### 5.3. CSV newlines and record conventions

CSV typically uses CRLF as its record separator in RFC 4180-compatible dialects. A field containing an internal newline must be **quoted**, otherwise it splits into a forged record.

```csv
"ticket_id","message"
"t-001","Dòng đầu
Dòng thứ hai"
```

This can be **one valid record containing a multiline field** to a compliant CSV reader. Yet if viewed in a simple line-based tool, it displays across multiple physical lines. Therefore distinguish:

- **CSV structural correctness**: CSV parsers identify the exact record/field count.
- **Line-oriented log correctness**: one log record must serialize to one physical line (e.g., JSON Lines with newlines escaped inside JSON strings).
- **Spreadsheet interpretation**: after CSV parsing, cell contents may still undergo formula inspection.

Do not "fix" this by stripping all newlines from every piece of data if business logic needs them preserved; normalization/redaction must be an intentional policy.

## 6. Python: exporting structurally valid CSV with the standard library

In Python, the `csv` module handles quoting, escaping, and record delimiters for a chosen dialect. Never build lines via `",".join(values)`, as data can contain commas, quotes, or newlines.

### 6.1. Data-preserving CSV export for machines

```python
import csv
import io
from dataclasses import dataclass

@dataclass(frozen=True)
class TicketRow:
    ticket_id: str
    subject: str
    owner_name: str
    amount_cents: int

HEADERS = ("ticket_id", "subject", "owner_name", "amount_cents")

def machine_csv(rows: list[TicketRow]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(
        out,
        delimiter=",",
        quotechar='"',
        quoting=csv.QUOTE_ALL,
        lineterminator="\r\n",
    )
    writer.writerow(HEADERS)

    for row in rows:
        # Data has been validated and authorized in the service layer.
        writer.writerow([
            row.ticket_id,
            row.subject,
            row.owner_name,
            str(row.amount_cents),
        ])

    return out.getvalue()
```

With `csv.QUOTE_ALL`, both headers and values are quoted; internal quotes are doubled by the writer. A field `"Anh, Bình"` will not split into two columns. `\r\n` acts as the record separator; newlines inside fields remain preserved under quoting.

**What this pattern does not guarantee:** if `row.subject` starts with `=`, a spreadsheet may still treat it as a formula when opened. This pattern fits when **a machine import contract requires exact text preservation** and recipients do not open it in spreadsheets that auto-interpret values as commands.

### 6.2. Writing UTF-8 bytes and proper newlines

When writing to a file with `open`, pass `newline=""` so the `csv` module manages line endings itself:

```python
with open(
    "machine-export.csv",
    "w",
    encoding="utf-8",
    newline="",
) as f:
    writer = csv.writer(
        f, quoting=csv.QUOTE_ALL, lineterminator="\r\n"
    )
    writer.writerow(HEADERS)
    # writer.writerow(...) for each authorized record
```

In web applications, stream through framework-supported response writers/file-like objects rather than buffering giant files entirely in memory via `StringIO`. Streaming must still handle backpressure, client cancellations, quotas, and authorization.

### 6.3. Quoting does not replace typing or validation

`csv.writer` accepts many types and converts them to strings. Never pass ORM entities or complex objects directly, lest secrets leak through `__str__`. Construct export fields explicitly.

In particular, never treat `"000123"` as numeric if it is an identifier with leading zeros. Spreadsheets can coerce `000123` into `123`; this is a **data-integrity issue** even without formulas. When IDs must stay intact, use text-typed XLSX or explicit import policies.

## 7. Spreadsheet-safe CSV: neutralizing risky text values

Because CSV carries no cell types, one application strategy commonly considered is **marking formula-risk strings as text** by prepending a prefix such as a **single quote (apostrophe)** before passing to the CSV writer.

Example of intentional data transformation:

```text
Original value:       =1+1
Value sent to CSV:    '=1+1
Original value:       Mai
Value sent to CSV:    Mai
```

**Warning:** the `'` prefix is a **spreadsheet application convention**, not a standardized CSV mechanism allowing you to claim "every spreadsheet is safe." Some apps/import modes preserve the apostrophe as literal data, some treat it as a text marker, and save–reopen behavior can differ. Test on the apps and lifecycles officially supported by your product. Where explicit string typing is required, prefer **XLSX typed text**.

### 7.1. Illustrative neutralization function

```python
import csv
import io

FORMULA_PREFIXES = ("=", "+", "-", "@")

# Leading characters to include in testing/policy.
# Do not assume every spreadsheet trims this entire group.
LEADING_IGNORABLES = " \t\r\n\v\f\u200b\ufeff"

def spreadsheet_text(value: str) -> str:
    if not isinstance(value, str):
        raise TypeError("Expected text field")

    # Control chars may be rejected/bounded at schema level.
    probe = value.lstrip(LEADING_IGNORABLES)

    if probe.startswith(FORMULA_PREFIXES):
        # Spreadsheet-oriented layer, not CSV escaping.
        return "'" + value

    return value

def spreadsheet_csv(rows: list[TicketRow]) -> str:
    out = io.StringIO(newline="")
    writer = csv.writer(
        out,
        quoting=csv.QUOTE_ALL,
        delimiter=",",
        quotechar='"',
        lineterminator="\r\n",
    )
    writer.writerow(HEADERS)

    for row in rows:
        writer.writerow([
            spreadsheet_text(row.ticket_id),
            spreadsheet_text(row.subject),
            spreadsheet_text(row.owner_name),
            str(row.amount_cents),  # validated integer field
        ])

    return out.getvalue()
```

**Layer-by-layer breakdown:**

1. `spreadsheet_text` applies only to **untrusted text fields** permitted into spreadsheets.
2. `lstrip` here is used solely to **inspect risk signals**, without removing whitespace from exported output. Still, these leading characters are only an illustrative test/policy set, **not guaranteed to catch every string normalized by spreadsheets**.
3. If risky, the function prepends `'` to the **value**. Because that alters bytes and data semantics, avoid it for machine-readable canonical exports requiring exact fidelity.
4. `csv.writer` still quotes/escapes **after** neutralization to preserve rows and columns.
5. `amount_cents` is emitted as a number-like string only because the schema guarantees it is a **backend-validated integer**. If a field can hold raw strings starting with `-`, never route it through the numeric path merely because of the minus sign.
6. The function cannot stop applications from reprocessing `'`, auto-trimming prefixes, or reimporting under another dialect. Test save/reopen and actual import modes.

### 7.2. Do not treat prefix lists as exhaustive

Spreadsheet/CSV imports vary by:

- Excel/LibreOffice/Google Sheets versions and settings.
- Locale, delimiter, character encoding, and date/number detection.
- Leading characters such as tabs, CR, LF, spaces, and invisible Unicode chars.
- Handling of keeping vs. stripping a leading apostrophe.
- Direct open vs. import wizard vs. copy/paste.
- Re-exporting, saving as CSV, editing cells, and reopening.

**Never name a heuristic function `guaranteed_safe_excel` or `sanitize_all`.** Name it to reflect scope, document the policy, and prefer an explicitly typed cell format if high assurance is required.

### 7.3. Should every string be prefixed?

A system might choose to prefix **every text field**, not just strings starting with risky characters, to reduce detection-heuristic misses. However, doing so:

- Modifies all CSV values relative to source data.
- May display visible apostrophes depending on the spreadsheet.
- May affect data if files are reimported into the system.
- Still requires testing prefix handling on target spreadsheets.

This is a **data export contract** decision with no single universal answer. When exact strings and type safety are both required, **XLSX explicit text cells** are usually easier to review.

### 7.4. Values starting with `-` may be valid negative numbers

An amount like `-123` can be a legitimate negative number, whereas a text field starting with `-` falls under formula review. Never prefix values across every column blindly just because `str(value).startswith("-")`.

Separate processing paths:

- **Number/date/boolean:** validate domain types on the backend; export in canonical form or write XLSX number/date cell types.
- **Untrusted text:** pass through the spreadsheet text policy.
- **IDs with leading zeros:** always text; prevent spreadsheets from inferring numbers.
- **Admin-authored values containing real formulas:** permit only inside a dedicated authorized feature, never via free-text fields.

### 7.5. Prepending tabs arbitrarily does not guarantee safety

Some practical notes mention prepending a tab to make spreadsheets treat cells as text, yet tab is also the **delimiter in TSV** and is interpreted differently across spreadsheets. Never apply a "prepend tab is enough" rule to all CSV/TSV files, nor substitute it for quoting and schema validation.

**Save/reopen caveat:** some clients initially import text safely, yet when users edit cells, save CSV, or reimport under a different mode, cell properties can change. When security risk is significant, prefer options that reduce auto-detection reliance such as **XLSX typed text**, paired with target-app testing.

## 8. Excel/XLSX: writing properly typed text cells without accidental formulas

XLSX distinguishes text, number, boolean, date, and formula cells. This is a major advantage when exporting formula-like strings that must retain their original value.

### 8.1. Python `openpyxl`: strings must be string cells

Example **generating a report free of user-entered formulas**:

```python
from openpyxl import Workbook

def build_ticket_workbook(rows: list[TicketRow]) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Tickets"

    ws.append(["ticket_id", "subject", "owner_name", "amount_cents"])

    for row in rows:
        index = ws.max_row + 1

        # Write as text even when the value begins with "=".
        for column, value in enumerate(
            (row.ticket_id, row.subject, row.owner_name), start=1
        ):
            cell = ws.cell(row=index, column=column)
            cell.value = value
            cell.data_type = "s"  # explicit string, not formula

        amount = ws.cell(row=index, column=4)
        amount.value = row.amount_cents  # integer already validated

    return wb

# Save output only after authorization and quota checks.
# wb = build_ticket_workbook(authorized_rows)
# wb.save("/approved/export/tickets.xlsx")
```

**Crucial point:** many spreadsheet libraries auto-infer formulas when assigning strings beginning with `=`. Without controlling cell types, `cell.value = "=1+1"` can turn into a **formula cell**. Assigning `cell.data_type = "s"` **after assigning `value`** instructs `openpyxl` to write a literal string; verify behavior on your exact library version and output files.

Never let callers inject arbitrary workbook formulas, hyperlinks, or external links into a text cell. Nor should you set `data_type = "s"` on numeric fields merely "to be safe," as that corrupts numeric typing.

### 8.2. Test the actual XLSX file after writing

```python
from io import BytesIO
from openpyxl import load_workbook

row = TicketRow(
    ticket_id="000123",
    subject="=1+1",
    owner_name="Mai",
    amount_cents=20000,
)

wb = build_ticket_workbook([row])
buffer = BytesIO()
wb.save(buffer)
buffer.seek(0)

loaded = load_workbook(buffer, data_only=False)
ws = loaded.active

assert ws["A2"].value == "000123"
assert ws["A2"].data_type == "s"
assert ws["B2"].value == "=1+1"
assert ws["B2"].data_type == "s"
assert ws["D2"].value == 20000
assert ws["D2"].data_type == "n"
```

This test verifies the **generated file read back through the library** has the expected data types. Supplement it by opening the file in real spreadsheets, especially if supporting multiple clients or pipelines that convert XLSX ↔ CSV.

### 8.3. Do not confuse formulas with hyperlinks/external links

Even in a text cell, spreadsheet apps may auto-detect URLs and render clickable links per client behavior. Exports should therefore also define:

- Are hyperlink objects permitted?
- Which URL schemes/hosts are allowed?
- Are workbook external references, data connections, macros, or embedded objects permitted?
- Can users alter template workbooks or sheet names?

A properly typed string cell addresses **formula interpretation** at write time, not every feature across XLSX/Office.

## 9. TypeScript/Node.js: building CSV along a defined pipeline

In Node.js, prefer a maintained CSV writer library supporting required dialects, delimiters, and quoting. The example below **shows minimal quoting rules solely for explanation**, rather than advising against battle-tested libraries in large applications.

### 9.1. Separating field validation, spreadsheet policy, and CSV quoting

```ts
type TicketExportRow = {
  ticketId: string;
  subject: string;
  ownerName: string;
  amountCents: number;
};

const HEADERS = [
  "ticket_id",
  "subject",
  "owner_name",
  "amount_cents",
] as const;

function spreadsheetText(value: string): string {
  // Leading chars to review per threat model;
  // must be tested on target spreadsheet applications.
  const probe = value.replace(/^[ \t\r\n\v\f\u200B\uFEFF]+/u, "");
  if (/^[=+\-@]/u.test(probe)) {
    return "'" + value;
  }
  return value;
}

function csvField(value: string): string {
  // RFC-style quoted field: double quotes inside field.
  return '"' + value.replaceAll('"', '""') + '"';
}

function exportSpreadsheetCsv(rows: TicketExportRow[]): string {
  const records: string[][] = [[...HEADERS]];

  for (const row of rows) {
    if (!Number.isSafeInteger(row.amountCents) ||
        row.amountCents < 0 ||
        row.amountCents > 1_000_000_000) {
      throw new Error("Invalid amount");
    }
    if (typeof row.ticketId !== "string" ||
        typeof row.subject !== "string" ||
        typeof row.ownerName !== "string") {
      throw new Error("Invalid row");
    }

    records.push([
      spreadsheetText(row.ticketId),
      spreadsheetText(row.subject),
      spreadsheetText(row.ownerName),
      String(row.amountCents),
    ]);
  }

  return records
    .map((record) => record.map(csvField).join(","))
    .join("\r\n") + "\r\n";
}
```

Key details in this example:

- **Fixed HEADERS** and fixed column count; never put arbitrary keys from client objects into column headers.
- Numbers are validated as `Number` within business bounds; never route raw request strings into numeric columns.
- Text passes through a **spreadsheet-specific policy** before quoting.
- Quoting doubles every `"`; commas/newlines inside text do not shift records when parsed by a compliant CSV reader.
- Add limits on **row count, per-field length, total bytes, and timeouts**, plus streaming for large exports.
- `spreadsheetText` **does not guarantee every spreadsheet stays safe after save/reopen**; test target clients.

### 9.2. HTTP headers when downloading CSV

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="tickets.csv"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

These headers are a **sample for a file containing private data**; caching/retention and disposition policies may vary by product.

**Security notes:**

- `filename` should be server-controlled or sanitized per HTTP header rules if dynamic. Never insert raw user input containing CR/LF into response headers.
- `attachment` instructs browsers to download rather than render inline, yet **does not disable formulas when opened in spreadsheets**.
- `nosniff` mitigates MIME-sniffing risks in browsers, not CSV formula injection.
- CSV contents must be protected by endpoint authentication/authorization or appropriate signed download URLs, not merely by hiding a frontend download button.

### 9.3. Why avoid manual comma concatenation?

```js
// UNSAFE for CSV structure:
const line = row.ticketId + "," + row.subject + "," + row.ownerName;
```

If `row.subject` contains a comma or CR/LF, the exported line breaks structure. That not only corrupts data but can also **shift part of a value into the start of a new field**, placing a formula at the beginning of a cell.

Correct order: apply **typed field policy**, then **CSV quoting**, then byte encoding. Never rely on "we checked the first character of the raw string" while using a broken CSV writer that lets cell boundaries shift.

### 9.4. Never let users choose arbitrary delimiters

Some environments use semicolons `;` or tabs instead of commas, depending on locale/dialect. Letting clients supply arbitrary delimiters means:

- Receiving parsers may infer field boundaries differently from policy.
- A `;`-delimited file may be imported by Excel under a different dialect.
- Special headers or directives can affect auto-detection in some spreadsheets.

Support only a **predefined dialect enum**, and test every option. Never accept raw delimiters or quote characters from requests for downstream tools to guess.

### 9.5. Non-standard CSV directives and metadata

Some spreadsheet applications recognize an opening line such as `sep=,` as a delimiter directive. This is **not universally standard CSV content**. Never place a user-supplied "directive" line ahead of headers; for standard exports, headers and dialects must be server-owned.

If an application must support a vendor-specific variant, define it explicitly in the format contract and test both machine readers and spreadsheets. Never allow a user-controlled first row to alter file interpretation.

## 10. TSV and other delimited variants

**TSV (Tab-Separated Values)** uses tabs as delimiters. Some apps export minimal TSV without consistent support for quoted multiline fields.

Example:

```text
ticket_id<TAB>subject<TAB>owner
t-001<TAB>Mai<TAB>Lan
```

`<TAB>` in this example merely illustrates a tab character, not standardized TSV syntax. If data contains a literal tab or newline, naive TSV creates new fields or records.

### 10.1. Two independent risk layers

1. **Structural injection:** unquoted/unescaped tabs or newlines shift columns and rows.
2. **Spreadsheet formula injection:** a parsed cell begins with a formula-triggering character.

Do not assume switching `,` to `\t` cures CSV injection. Nor should you prepend tabs as a general neutralization trick in **TSV files**, since tab is the delimiter itself.

### 10.2. Choose libraries and dialects with explicit contracts

If an API must emit TSV:

- Document delimiter, quoting/escaping rules, line endings, and charset explicitly.
- Use writers/readers matching that exact dialect.
- When no reliable quoting convention exists, enforce a policy rejecting or encoding tabs and newlines inside fields.
- Round-trip test with tabs, CR/LF, quotes, and Unicode.
- When TSV will be opened in spreadsheets, apply a **separate formula policy** after establishing cell boundaries.

Never call `.tsv` a "safe CSV" merely because some tools auto-detect formulas less often. Risk depends on the receiving app's import/auto-detection behavior.

## 11. Log exports: distinguishing log forging from formula injection

Logs can contain client-derived values such as proxy-supplied IPs, URL paths/queries, user-agents, error messages, or usernames. If an app writes logs by concatenating raw text onto a line, `\r`/`\n` in input can cause **log forging**: one event appears as multiple lines resembling separate events.

When an operator later **exports logs to CSV and opens Excel**, a field starting with `=` can additionally trigger **CSV formula injection**. These are two separate boundaries.

### 11.1. Anti-pattern: plain line-based logging

```python
# AVOID: user_agent may contain CR/LF.
logfile.write(
    timestamp + " " + user_id + " " + user_agent + "\n"
)
```

If `user_agent` contains a newline, data from one request can appear as a second log line. Some collectors or dashboards also interpret markup or ANSI sequences on their own.

### 11.2. Structured JSON Lines

```python
import json

def json_log_line(
    request_id: str,
    event_type: str,
    user_agent: str,
) -> str:
    event = {
        "requestId": request_id,
        "eventType": event_type,
        "userAgent": user_agent,
    }
    return json.dumps(
        event,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ) + "\n"
```

When a string contains CR/LF, `json.dumps` represents them as escape sequences **inside the JSON string**. For a collector reading JSONL properly, each call yields **one JSON record on one physical line**.

**Scope of guarantees:**

- Verify the real logger/transport does not prepend or append raw text around the JSON.
- Never log raw secrets, session tokens, passwords, or entire request bodies; **redaction/data minimization** runs prior to serialization.
- Client-derived values remain untrusted strings after log parsers decode JSON, so never assign them directly to `innerHTML` in dashboards.
- Bound field lengths, total event size, and logging rate to prevent log flooding.
- If a log provider turns `userAgent` into a search query, shell argument, or alert template source, apply defenses for **each new sink**.

### 11.3. Exporting JSONL logs to CSV

Suppose a dashboard lets users select events and download CSV. The pipeline should be:

```mermaid
flowchart LR
    A["Request data"] --> B["Structured JSONL event"]
    B --> C["Authorized log query"]
    C --> D["Export DTO field projection"]
    D --> E["Spreadsheet text policy"]
    E --> F["CSV writer quoting"]
    F --> G["UTF-8 download"]
    G --> H["Spreadsheet import"]
```

A `userAgent` safe to keep as a **JSON string** is not automatically safe to place straight into a **CSV cell**. **Neutralize at the spreadsheet export step**, rather than assuming JSON-escaped logs cannot execute formulas.

### 11.4. Do not render logs as raw HTML

```js
// UNSAFE when logMessage originates from external data.
viewer.innerHTML = logMessage;

// Appropriate when only displaying text.
viewer.textContent = logMessage;
```

Log viewers may use syntax highlighting or rich formatting, yet converting raw log text into HTML requires context-appropriate encoding/sanitization and URL controls. Exporting logs to CSV, HTML, or PDF requires **independent policies for each format**.

### 11.5. Control characters and ANSI sequences

Some log/terminal viewers interpret ANSI escape sequences or control characters, distorting display or spoofing colors/statuses. Structured logging and UIs should:

- Never let raw control characters drive terminal presentation of logs.
- Escape/render control characters in readable form when needed.
- Bound length, events/second, and avoid logging raw binary bytes.
- Never turn log messages into command/HTML/template source.

Do not silently delete all control characters from business data if systems must preserve exact values; at the **log presentation sink**, escaping control chars per policy is appropriate.

## 12. HTML, JSON, and PDF exports: output encoding per target context

Applications often let users download the same report as CSV, XLSX, JSON, HTML, PDF, or email. Data neutralized for CSV **is not proven safe at other sinks**.

### 12.1. HTML export/preview

Example owner name inside an HTML report:

```html
<p>Owner: {{ owner_name }}</p>
```

With a template engine whose **HTML autoescaping** is enabled properly for text nodes, `owner_name` is handled as text without creating elements or event-handler attributes.

In Python, if generating HTML programmatically, use `html.escape` for **quoted text/attribute values** matching the context:

```python
from html import escape

def render_name_as_html_text(name: str) -> str:
    if not isinstance(name, str):
        raise TypeError("Expected name")
    return "<p>Owner: " + escape(name, quote=True) + "</p>"
```

This cannot be reused verbatim when values are placed inside:

- Inline JavaScript.
- URL schemes or path/query fragments.
- CSS source.
- HTML attribute names or event handlers.
- A template engine whose source is client-controlled.

Never construct HTML `onclick="..."` from CSV/log values, because **HTML attribute parsing and JavaScript parsing are two distinct boundaries**. For interactive UIs, keep JavaScript static and use `addEventListener`.

### 12.2. HTML table export with multiple fields

```python
from html import escape

def html_cell(value: str) -> str:
    return "<td>" + escape(value, quote=True) + "</td>"

def html_row(ticket_id: str, subject: str) -> str:
    return "<tr>" + html_cell(ticket_id) + html_cell(subject) + "</tr>"
```

Here names and text are **escaped on output into HTML**. If an HTML table contains dynamic links, URLs must be validated/encoded separately, not merely HTML-escaped. If an HTML file is opened on a privileged origin, XSS can compromise same-origin data and resources. Depending on the product, serve files as downloads with appropriate sandboxing/origin policies for previews.

### 12.3. JSON and JSON Lines

JSON exporters should use the runtime's serializer:

```python
import json

def json_export(rows: list[TicketRow]) -> str:
    data = [
        {
            "ticketId": row.ticket_id,
            "subject": row.subject,
            "ownerName": row.owner_name,
            "amountCents": row.amount_cents,
        }
        for row in rows
    ]
    return json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False,
    )
```

Strings beginning with `=` in JSON remain strings and do not execute in ordinary JSON parsers. **Yet if a downstream system takes JSON and writes CSV/XLSX/HTML**, export policies must still be applied at that later step.

If **embedding JSON into HTML** `<script>` tags or data islands, `json.dumps`/`JSON.stringify` alone does not protect against HTML parsers when data contains `</script>`. Use HTML-safe JSON serialization (e.g., escaping `<` as `\u003c` in JSON source or using a dedicated template helper) and parse with `JSON.parse`, never `eval`.

### 12.4. PDF reports

PDFs may be generated directly via text/drawing APIs or by rendering HTML:

- If using a PDF writer's text API, **never turn user data into arbitrary PDF/JS commands**, attachments, or automatic actions.
- If using an HTML-to-PDF engine, **HTML escaping, URL/resource loading, JavaScript execution, and network/file access** of the renderer require dedicated policies.
- Use only released PDF/HTML templates; never let clients modify template source or invoke OS commands with raw filenames.
- Never embed secrets or unauthorized data just because PDFs seem "non-interactive compared to the web."

Text-only reports can use text-drawing APIs with proper font encoding; where rich HTML is a feature, enforce sanitization and restrict renderer network/file access.

### 12.5. Email exports

In email:

- Plain-text body: no HTML parser in body text, yet **header injection** can occur if `To`/`Subject` are concatenated raw with CR/LF.
- HTML body: encode per HTML context and validate URLs.
- CSV/XLSX attachments: still require formula policies for whoever opens the file.
- Never use user fields as template source, shell commands, or unchecked header filenames.

Never rely on a single generic `escapeEmail` assuming all of the layers above are covered.

## 13. Order of protections and "escaping at the wrong layer" bugs

An export pipeline may follow these steps:

```text
Input / stored data
  -> Parse + type/schema validation
  -> Authentication + tenant/object authorization
  -> Field projection / DTO + data minimization
  -> Determine format and typed fields
  -> Escape/neutralize for the final sink
  -> Format serialization (CSV writer / XLSX writer / JSON...)
  -> Encode bytes + MIME/Content-Disposition
  -> Deliver to authorized recipient
```

### 13.1. Do not double-encode unintentionally

For instance, HTML-escaping `A&B` before writing to CSV produces `A&amp;B` in spreadsheets. That **corrupts data** without providing formula safety.

Likewise, prepending an apostrophe for CSV and saving the prefixed value back into the database causes later exports to repeat prefixes or corrupt business data.

**Design should store canonical data** and perform export transformations on copies/view models at the exact output boundary. Never treat an `alreadyEscaped` field as trusted if reused in a different format.

### 13.2. Problems when neutralizing too late

If code builds CSV records by string concatenation before quoting/escaping, delimiters or newlines can already create **new cells** in bytes. Neutralizing the original string earlier while still letting users break cell boundaries can leave a fragment starting with `=` at the start of a new cell.

Therefore:

1. Parse/validate each **schematized field**.
2. Apply **formula policy per cell value** for spreadsheet exports.
3. Use a **CSV writer** that preserves cell and record boundaries.
4. Test files **after parsing back with a real CSV reader**, not only by unit-testing the neutralization function.

### 13.3. Problems when neutralizing too early

If incoming data is immediately prefixed with `'` on database insert to prevent CSV injection, canonical data is polluted. Machine-data consumers receive unwanted prefixes, or developers later try to "strip prefixes" and accidentally reintroduce formulas into CSV.

**Policies belong at the output boundary**, especially when a system serves multiple formats.

### 13.4. Do not handle structural injection with character blocklists

Characters like commas, double quotes, and newlines **are valid data** in names, descriptions, and logs. Stripping them everywhere to avoid broken CSV destroys information while still failing to stop spreadsheets from inferring formulas.

Use standard parsers/writers for structure. Reject control characters or out-of-contract input types only per an **explicitly defined schema**, not because characters "look dangerous."

### 13.5. Spreadsheet auto-conversion corrupts data even without injection

Values to test:

```text
000123
2026-11-30
1E10
+84901234567
12/05
=1+1
```

Depending on spreadsheet/locale/import mode:

- `000123` can lose leading zeros.
- Date-like strings can be converted into dates.
- `1E10` can become scientific notation.
- Phone numbers starting with `+` can be inferred as numbers/formulas or lose formatting.
- `=1+1` can be interpreted as a formula.

These belong to **export integrity**. When values must remain verbatim text, XLSX typed strings or explicit text imports are far more suitable than CSV type guessing.

## 14. Authorization, data minimization, and download lifecycle

A perfectly encoded export still violates security if it contains unauthorized data. Export permissions are an independent layer from CSV/HTML encoding.

### 14.1. Verify the exact actor and object

Example endpoint:

```text
GET /api/tickets/export?format=csv&status=open
```

The backend must:

1. Authenticate the user/session/token.
2. Determine the tenant from the verified identity.
3. Check whether the user holds **export permission** for that data/field class.
4. Apply filters in a **tenant-scoped database query**.
5. Project only permitted fields, avoiding exporting raw entities with secrets or internal notes.
6. Validate `format` against an enum `csv`/`xlsx`/`json`; never let clients select arbitrary template paths or shell renderers.
7. Apply the format-specific encoder and size limits.
8. Re-verify permissions when downloading asynchronously generated files.

**Never treat a hidden download button** as authorization. Users can call endpoints directly or tamper with query parameters.

### 14.2. Asynchronous export jobs

For large files, services often queue a job and provide a download URL. Define:

- Which user/tenant owns the job, and at what point-in-time snapshot.
- Artifact storage in private buckets, never public by default.
- Expiring, tightly scoped, properly authorized download links.
- Policy when a user's permissions are revoked prior to download.
- Retention cleanup so temporary exports do not linger indefinitely.
- Minimal logging/metrics without secret-bearing URLs or tokens.
- Rate limiting and auditing on export creation and downloads.

Never place raw CSV output in URL queries, browser logs, or exception text. CSVs containing PII remain sensitive data requiring classification and protection even after formula neutralization.

### 14.3. Header filename injection

A dangerous pattern puts a client-entered report title straight into `Content-Disposition`:

```js
// AVOID: rawTitle may contain control characters.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + rawTitle + '.csv"'
);
```

Some HTTP libraries reject newlines in headers, yet you should not rely on a library to clean every filename or header format. Use **server-generated filenames** or proper `filename`/`filename*` encoders, bound length/characters, and test framework behavior.

Separators in URLs, HTTP headers, file paths, and CSV fields follow **different rules**. Never use `csvField` to encode HTTP headers.

## 15. Resource limits: exports must not cause DoS

A table with millions of rows can overload the service if queried and buffered completely as CSV/XLSX in memory before sending.

### 15.1. Quotas to consider

| Resource | Control |
|---|---|
| Row count | Hard cap or background export jobs per policy. |
| Field length | Schema bounds; truncate with marker or reject per business rules. |
| Total bytes | Counting/quota stream that aborts when exceeded. |
| Database | Consistent cursor/pagination, tenant filters, timeouts, and proper indices. |
| Memory | Streamed CSV, write-only XLSX where supported with verified typed cells. |
| CPU | Render/serialization quotas and concurrency limits. |
| Disk | Storage quotas, encrypted temp files when needed, cleanup. |
| Network | Rate limits, backpressure, signed URL/caching policies. |
| Retries | Idempotent export jobs; avoid spawning endless duplicate files. |

A CSV writer serializes quickly, yet querying data or converting to XLSX/PDF remains expensive. Do not leave exports synchronous and unbounded simply because the format looks "simple."

### 15.2. Streaming must not skip final integrity checks

When streaming responses, HTTP headers may already be flushed before the writer hits a bad row. At that point, the service **cannot switch HTTP status from 200 to 4xx** as before headers were sent.

If the product requires **complete file or no file**, consider:

- Validating schemas/permissions before streaming.
- Building temporary files in private storage under quotas and job states.
- Issuing download URLs only after the file is finished and verified.
- Using checksums, row counts, completion markers, or manifests if protocols require them.
- Cleaning up temp files and failing the job if mid-stream errors occur.

For direct streaming, the contract must specify partial-download handling; never treat a truncated final line as a successful export.

### 15.3. Risks when reimporting exported files

Some systems allow downloading CSV, editing in a spreadsheet, and reimporting. Export encoding can **alter data** across steps:

1. File is opened as a spreadsheet.
2. Spreadsheet infers types or formulas.
3. User edits values.
4. File is saved as CSV under a different dialect or encoding.
5. Import API reads the data and may encounter formula-like text or different delimiters.

**Never treat self-exported files as trusted on reimport.** Reimports must still enforce schema validation, authorization, file size limits, and dialect-matched CSV parsing. Any formula-like string after reimport remains **untrusted text** and must never enter execution sinks.

## 16. Export encoding test matrix

Export verification must cover **generated bytes, parser round-trips, real spreadsheets, and open–save–reopen workflows**. Testing `csv.writer` alone does not prove Excel won't evaluate formulas.

| Category | Input or scenario | Expected result |
|---|---|---|
| Ordinary text | `Mai` | Exact string and cell. |
| Comma | `Anh, Bình` | Does not create an extra column. |
| Double quotes | `Nói "đã nhận"` | Quotes doubled; round-trips cleanly. |
| CR/LF inside text | Two lines inside one field | CSV reader still reads exact record/cell count. |
| Equals formula | `=1+1` | Spreadsheet export neutralized/typed text; machine export preserved. |
| Plus/minus formulas | `+1+1`, `-1+1` | Tested per target spreadsheet; typed negative numbers preserved. |
| `@` formula | `@SUM(1,1)` | Passes through spreadsheet text policy. |
| Leading whitespace | Space, tab, CR, LF | Detected per threat-model policy; import modes tested. |
| Invisible Unicode | BOM/zero-width before `=` | Not overlooked when testing spreadsheet normalization. |
| Delimiters near formula | Comma/quote/newline adjacent to formula string | Not pushed into another cell. |
| Leading-zero ID | `000123` | Kept as text if contract requires. |
| Phone number | `+84901234567` | Kept as text; not inferred as formula/number. |
| Date-like string | `2026-11-30` | Not auto-converted when typed as string ID. |
| Unicode | `Đặng`, emoji | Clean UTF-8 round-trip. |
| Save/reopen | Open, Save As CSV, and reopen | No unexpected mutation or formula promotion. |
| XLSX typed text | `=1+1` | String type rather than formula. |
| XLSX typed number | `20000` | Numeric type within valid range. |
| Log with CR/LF | User-agent containing newline | JSONL stays one physical event; no log forging. |
| Formula-like log | Message starting with `=` | Separate cell policy applied when exported to spreadsheet CSV. |
| HTML preview | Text containing markup | Creates no unexpected elements or event handlers. |
| JSON export | Text starting with `=` | JSON string; never evaluated downstream. |
| HTTP download | Report name with CR/LF | Causes no header injection. |
| Cross-tenant | User A requests B's data | No unauthorized data returned. |
| Oversized export | Many rows/long fields | Quotas, streaming, and cleanup operate cleanly. |
| Reimport | File edited in spreadsheet | Import still enforces schema/authorization. |

### 16.1. Python CSV round-trip unit test

Using `TicketRow`, `machine_csv`, and `spreadsheet_csv` from earlier sections:

```python
import csv
import io

rows = [
    TicketRow(
        ticket_id="000123",
        subject="=1+1",
        owner_name='Anh, Bình "B"',
        amount_cents=20000,
    ),
    TicketRow(
        ticket_id="t-002",
        subject="Dòng một\nDòng hai",
        owner_name="Đặng",
        amount_cents=30000,
    ),
]

raw = machine_csv(rows)
machine_records = list(csv.reader(io.StringIO(raw, newline="")))

assert len(machine_records) == 3
assert len(machine_records[1]) == 4
assert machine_records[1][0] == "000123"
assert machine_records[1][1] == "=1+1"
assert machine_records[1][2] == 'Anh, Bình "B"'
assert machine_records[2][1] == "Dòng một\nDòng hai"

sheet_data = spreadsheet_csv(rows)
sheet_records = list(csv.reader(io.StringIO(sheet_data, newline="")))

assert sheet_records[1][1] == "'=1+1"
assert sheet_records[1][2] == 'Anh, Bình "B"'
assert sheet_records[2][1] == "Dòng một\nDòng hai"
```

This test verifies the writer/reader preserves CSV structure and the policy prepended an apostrophe to risky text. **It does not prove every spreadsheet will refrain from evaluating formulas after opening or resaving.** That requires testing in target applications.

### 16.2. Unit tests for prefix detection

```python
def test_formula_prefixes():
    values = [
        "=1+1",
        "+1+1",
        "-1+1",
        "@SUM(1,1)",
        " =1+1",
        "\t=1+1",
        "\n=1+1",
        "\r=1+1",
        "\ufeff=1+1",
        "\u200b=1+1",
    ]
    for value in values:
        transformed = spreadsheet_text(value)
        assert transformed.startswith("'")
        assert transformed[1:] == value

def test_ordinary_text():
    for value in ("Mai", "A&B", "Anh, Bình", "", "Đặng"):
        assert spreadsheet_text(value) == value
```

This test set is an **illustrative heuristic check**, not an exhaustive sweep of every Unicode normalization, import mode, and spreadsheet.

### 16.3. Unit test for a single JSON Lines record

```python
import json

message = "Mozilla/5.0\nINFO fake-event"
line = json_log_line("req-001", "request", message)

assert line.count("\n") == 1
parsed = json.loads(line)
assert parsed["userAgent"] == message
assert parsed["requestId"] == "req-001"
```

Logs still need data minimization, rate/size limits, viewer output encoding, and dedicated policies on CSV export.

### 16.4. Integration tests with real spreadsheets

In an authorized environment, using **benign** data:

1. Call the export API as an authorized user/tenant.
2. Verify HTTP headers, row count, UTF-8, and file bytes.
3. Parse CSV with a standard reader, confirming field/record boundaries.
4. Open the file in supported spreadsheet apps and import modes.
5. Inspect cell types/values, especially `=1+1`, leading-zero IDs, and date-like values.
6. Perform Save As CSV or edit/save per real workflows, then **reopen**.
7. Verify no unintended formulas appear and no forbidden data loss occurs.
8. Test each supported locale and version rather than relying on a single machine.
9. Verify XLSX via `load_workbook(data_only=False)` and inspect cell types.
10. Verify cross-tenant access, sensitive fields, resource limits, and reimport.

**Never use payloads that make network requests, read files, or run commands when testing on real employee workstations.** Benign arithmetic strings suffice to observe formula detection; advanced security tests require isolated environments, explicit authorization, and strict boundaries.

## 17. Practice scenario: exporting tickets and logs for operations

A system has a ticket:

```json
{
  "ticketId": "000123",
  "title": "=1+1",
  "description": "Hẹn, chuyển tiếp\nnhờ kiểm tra",
  "ownerName": "Mai",
  "amountCents": 20000
}
```

`title` and `description` come from the ticket submitter. Operations needs to download the file in Excel; another service needs to ingest CSV as **machine data**.

### 17.1. Flawed approach

```js
const csv = tickets.map(t =>
  [t.ticketId, t.title, t.description, t.ownerName].join(",")
).join("\n");
```

This has at least four bugs:

1. `title` can be interpreted as a formula by spreadsheets.
2. `description` contains commas and newlines that break file structure.
3. Text containing quotes is not dialect-escaped.
4. If the query omits tenant filtering and field permissions, unauthorized data leaks.

### 17.2. Recommended approach

```mermaid
flowchart TD
    A["GET /tickets/export?format=..."] --> B["Authn/Authz + tenant scope"]
    B --> C["Typed DTO and field projection"]
    C --> D{"Format"}
    D -->|"Machine CSV"| E["CSV writer preserving verbatim text"]
    D -->|"Spreadsheet CSV"| F["Formula policy + CSV writer"]
    D -->|"XLSX"| G["Explicit text/numeric cell types"]
    E --> H["File bytes + headers + quotas"]
    F --> H
    G --> H
    H --> I["Authorized/audited download"]
```

**Machine CSV** keeps title `=1+1` as a literal string for programmatic CSV parsers; **Spreadsheet CSV** applies neutralization while disclosing possible prefixing; **XLSX** uses explicit text types to stop user text from becoming formulas.

To preserve `000123` intact in spreadsheets, XLSX typed text gives far stronger control than CSV numeric inference. All options still require authorization and data minimization.

### 17.3. Ticket logs carry separate risks

A log event with a newline-bearing `userAgent` is recorded as a **JSONL structured record**, never concatenated into raw text logs. When operations downloads logs to a spreadsheet, each message value becomes a CSV cell and requires a spreadsheet policy.

When dashboards display logs, use DOM `textContent` or template HTML escaping; never pass raw log bodies to `innerHTML`. If logs contain URLs, enforce a separate URL policy before turning them into links.

### 17.4. Exporting files and reimporting them

If a file is edited and saved in a spreadsheet, the importer must treat it as a **new untrusted source**. Never skip schema validation, authorization, CSV parser checks, or parameterized database writes because the file was "exported by our own system."

## 18. Self-assessment exercises

### Exercise A — Does quoted CSV block formulas?

```csv
"ticket","subject"
"t-1","=1+1"
```

**Answer:** CSV quoting defines field boundaries; after parsing, the cell holds `=1+1`, which a spreadsheet may infer as a formula. Apply a spreadsheet text policy or XLSX typed cells. Never mistake CSV outer quotes for formula quoting.

### Exercise B — Should one export serve both machines and Excel?

An API has partners needing exact canonical strings, alongside staff using Excel.

**Answer:** provide two **export contracts** or explicit formats. Machine CSV preserves verbatim data within CSV structure; spreadsheet downloads use formula neutralization with tested compatibility, or XLSX typed text. Prepending apostrophes breaks machine consumers if both share one file.

### Exercise C — JSONL logs containing CR/LF

A user-agent with newlines is written via `json.dumps` as one JSONL event. Staff opens the dashboard and downloads CSV.

**Answer:** JSON Lines stops forged physical lines in logs; dashboards still need HTML escaping; CSV spreadsheet exports still need formula policies if cells begin with risky characters. Safety at one step is not inherited by downstream sinks.

### Exercise D — Phone numbers and IDs

Values `+84901234567` or `000123` are identifiers, not formulas or numbers for arithmetic.

**Answer:** model them as text and preserve them verbatim in canonical data. When opened in spreadsheets, maintain string typing; XLSX explicit text is usually preferable to CSV type inference.

### Exercise E — Exporting reports from another tenant

CSV is fully quoted and neutralized, yet the route allows querying any tenant ID.

**Answer:** this is an independent authorization flaw. Verify identity, tenant, export permission, object-level access, and field projection before serialization.

### Exercise F — Opens safely initially, yet save/reopen produces a formula

A CSV prefixing rule works on first import, yet when users save and reopen, some values change type.

**Answer:** the policy fails the real workflow. Retest on the target app/locale, consider switching to XLSX typed text or a system-controlled import workflow, and never claim a prefix heuristic covers the full CSV lifecycle.

## 19. Code review checklist: Export encoding

### Data, formats, and permissions

- [ ] Identified the origin of every field: request, database, webhook, CSV import, log, or another service.
- [ ] Data from DBs and logs is still treated as **untrusted at new export sinks**.
- [ ] Schema validation enforces types, lengths, ranges, enums, and field projection.
- [ ] Export queries enforce authentication, tenant scoping, object-level authorization, and export-specific permissions.
- [ ] Never serialize ORM entities, requests, or secret-bearing objects directly.
- [ ] `format`, delimiter, and templates come from server-approved options; clients never dictate executable code.

### CSV and spreadsheets

- [ ] Distinguished **machine-readable CSV** from **CSV downloaded for spreadsheets**.
- [ ] CSV is written with a dialect-compliant writer; never hand-concatenated with commas or tabs.
- [ ] Quotes, delimiters, newlines, and Unicode round-trip accurately through a CSV reader.
- [ ] Formula-risk text values follow a **target-spreadsheet policy**, separate from CSV quoting.
- [ ] Checked `=`, `+`, `-`, `@` and leading whitespace/control characters ahead of formulas.
- [ ] Never claimed apostrophe/tab prefixes or BOM protect every Excel/LibreOffice/Sheets setup.
- [ ] Tested **open → save → reopen** in actually supported apps, locales, and import modes.
- [ ] Numeric and date columns have dedicated validation/types; valid negative numbers are not arbitrarily turned into strings.
- [ ] Leading-zero IDs, phone numbers, and date-like IDs stay text when required by contract.
- [ ] For XLSX, text fields use **explicit string cell types** and are not auto-converted into formulas.
- [ ] Raw input cannot create formulas, hyperlinks, external references, macros, or embedded objects outside policy.
- [ ] If supporting TSV or vendor-specific CSV dialects, delimiters, quotes, and newlines are tested per dialect.

### Logs, HTML, JSON, and resources

- [ ] Logs use structured serialization, preventing CR/LF forging in line-based logs.
- [ ] Logs apply redaction, field/size/rate limits, and omit excess tokens or PII.
- [ ] Exporting logs to CSV still applies spreadsheet formula policies to text cells.
- [ ] Log viewers and HTML reports use output encoding / DOM `textContent`; never parse raw messages as HTML.
- [ ] JSON/JSONL uses standard serializers, never `eval` on receipt; JSON inside `<script>` is HTML-safe-serialized.
- [ ] PDF/HTML renderers restrict file/network resource loading and never execute user-submitted template source.
- [ ] Download `filename` headers are generated/sanitized separately without raw request CR/LF.
- [ ] Row/byte/time/concurrency quotas are enforced; streaming exports handle backpressure and mid-stream failures.
- [ ] Large job artifacts reside in private storage with owner/tenant checks, download permissions, and retention cleanup.
- [ ] Truncated files or incomplete jobs are never marked as successful exports.
- [ ] Reimported files still pass through parsers, schema validation, authorization, and sink protections as new untrusted input.

### Testing and maintenance

- [ ] Unit tests cover CSV structure, formula-like prefixes, Unicode/newlines/quotes, and round-trips.
- [ ] Tests verify XLSX cell types, numeric/text values, and file save/load.
- [ ] Integration tests verify opening and resaving in target spreadsheets.
- [ ] Tests cover HTTP content types, disposition, private caching, and cross-tenant isolation.
- [ ] Tests cover log forging, HTML output encoding, formula injection in log exports, and quotas.
- [ ] Limitations of formula-neutralization heuristics are **explicitly documented**, never treated as absolute protection.
- [ ] When data continues into SQL, LDAP, XPath, shell, templates, HTML, or AI, protections match the **new sink context**.

## 20. Choosing an export approach

| Need | Suitable approach | What to verify |
|---|---|---|
| Machine-readable data | Schema-driven CSV/JSON | CSV quoting, UTF-8, canonical text preserved, authorization. |
| Spreadsheet report with user text | XLSX typed text or spreadsheet-safe CSV | Formula policy, app versions, save/reopen. |
| IDs or phone numbers kept exact | XLSX string cells or explicit Text import | No numeric/date auto-conversion. |
| Logs for SIEM | JSONL/structured logging | One event/record, CR/LF escaped, redaction. |
| Logs opened by staff in Excel | Structured logs → authorized CSV/XLSX export | Formula neutralization/types, CSV quoting, and data permissions. |
| HTML preview page | HTML template autoescape / DOM text | HTML/URL contexts, XSS prevention. |
| PDF report | PDF text API or hardened renderer | No raw HTML/JS execution or external resource access. |
| Large files | Quota-bounded export job + private download | Cleanup, auditing, backpressure, and file completeness. |

No single method fits every format. **CSV is a data interchange format** without cell-type metadata, so **spreadsheet formula and type guessing** must be treated as a dedicated boundary. **XLSX** carries explicit cell types, yet writer libraries still need verification. **JSONL** works well for logs, yet does not protect subsequent HTML/CSV exports.

## Takeaways

**Export encoding keeps untrusted data from becoming interpreted syntax at the receiving end.** For CSV, implement proper **quoting/escaping to preserve rows and columns**, while separately addressing **formula injection when opened in spreadsheets**. CSV double quotes do not automatically turn `=1+1` into safe text across all spreadsheets.

**Distinguish machine exports from spreadsheet exports.** Machine CSV may need verbatim strings; spreadsheet CSV may require a tested neutralization policy per app, whereas XLSX **explicit string cell types** provide clearer type control. Apostrophes, tabs, or UTF-8 BOMs **are not universal guarantees**; test the full open–save–reopen lifecycle.

For logs, structured serialization prevents line forging in compliant log viewers and collectors, yet **exporting logs to CSV or HTML requires applying defenses for each new sink**. Finally, authorization, data minimization, resource limits, and end-to-end testing remain independent of encoding: **a structurally valid export file must never turn data into formulas, executable code, unauthorized content, or unintended mutations.**
